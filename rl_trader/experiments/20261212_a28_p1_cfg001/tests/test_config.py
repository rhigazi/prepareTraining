import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from config import (
    ConfigError,
    REQUIRED_FIELDS,
    apply_overrides,
    load_config,
    validate_config,
)
from cli import main
from run_isolation import (
    EXPERIMENT_DIR,
    SnapshotIntegrityError,
    SourceManifestIntegrityError,
    build_source_manifest,
    create_run_directory,
    verify_code_snapshot,
    write_source_manifest,
)


def synthetic_config():
    return {
        "tickers": ["AAPL", "AMZN"],
        "holdout_tickers": ["AAPL", "AMZN"],
        "timeframes": ["1Hour", "15Min"],
        "profiles": ["ml4t_opt", "baseline_opt", "sma_auto_opt", "all_3"],
        "episode_len": 32,
        "num_episodes": 4,
        "stake_usd": 200,
        "stake_choices": [50, 100, 200],
        "fee_per_order": 10,
        "leverages": [2, 4],
        "tranche_weights": [0.25, 0.75],
        "fixed_sizing": True,
        "max_drawdown_halt": 0.2,
        "sl_buffer": 0.05,
        "algorithm": "synthetic-algorithm",
        "learning_rate": 0.001,
        "gamma": 0.99,
        "ent_coef": 0.01,
        "bc_warmup_steps": 10,
        "bc_decay": 0.5,
        "reward_net_pnl_after_fees": 1.0,
        "reward_drawdown_ko": 2.0,
        "reward_exit_incentive": 3.0,
        "reward_holding_incentive": 4.0,
        "reward_inactivity_regulation": 5.0,
        "reward_overtrading_regulation": 6.0,
    }


@contextlib.contextmanager
def temporary_runs_root():
    runs_dir = EXPERIMENT_DIR / "runs"
    existed_before = runs_dir.exists()
    runs_dir.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=runs_dir) as temp_dir:
            yield Path(temp_dir)
    finally:
        if not existed_before:
            try:
                runs_dir.rmdir()
            except OSError:
                pass


def replace_test_manifest(contents):
    manifest_path = EXPERIMENT_DIR / "source_manifest.json"
    manifest_path.chmod(0o644)
    manifest_path.write_bytes(contents)
    manifest_path.chmod(0o444)


class ConfigTests(unittest.TestCase):
    def test_complete_config_json_round_trip(self):
        expected = synthetic_config()
        self.assertEqual(set(expected), REQUIRED_FIELDS)
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(json.dumps(expected), encoding="utf-8")
            self.assertEqual(load_config(config_path), expected)

    def test_published_schema_covers_the_complete_parameter_set(self):
        schema = json.loads(
            (EXPERIMENT_DIR / "config_schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(set(schema["required"]), REQUIRED_FIELDS)
        self.assertEqual(set(schema["properties"]), REQUIRED_FIELDS)
        self.assertFalse(any(
            "minimum" in definition or "maximum" in definition
            for definition in schema["properties"].values()
        ))

    def test_cli_overrides_replace_only_named_fields(self):
        original = synthetic_config()
        result = apply_overrides(
            original,
            [
                "algorithm=ppo-test",
                "num_episodes=9",
                'reward_drawdown_ko=7.25',
            ],
        )
        self.assertEqual(result["algorithm"], "ppo-test")
        self.assertEqual(result["num_episodes"], 9)
        self.assertEqual(result["reward_drawdown_ko"], 7.25)
        self.assertEqual(result["tickers"], original["tickers"])
        self.assertEqual(result["gamma"], original["gamma"])

    def test_cli_entry_point_reports_effective_config(self):
        expected = synthetic_config()
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(json.dumps(expected), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = main([
                    "--config", str(config_path),
                    "--set", "num_episodes=11",
                ])
        self.assertEqual(result["num_episodes"], 11)
        self.assertEqual(json.loads(output.getvalue())["num_episodes"], 11)
        self.assertEqual(result["gamma"], expected["gamma"])

    def test_missing_fields_have_clear_validation_error(self):
        config = synthetic_config()
        del config["fee_per_order"]
        with self.assertRaisesRegex(ConfigError, "fee_per_order"):
            validate_config(config)

    def test_wrong_types_unknown_fields_and_profiles_are_rejected(self):
        config = synthetic_config()
        config["num_episodes"] = True
        with self.assertRaisesRegex(ConfigError, "num_episodes"):
            validate_config(config)

        config = synthetic_config()
        config["unspecified_parameter"] = 1
        with self.assertRaisesRegex(ConfigError, "unspecified_parameter"):
            validate_config(config)

        config = synthetic_config()
        config["profiles"] = ["unknown_profile"]
        with self.assertRaisesRegex(ConfigError, "unknown_profile"):
            validate_config(config)

    def test_each_parameter_rejects_a_wrong_type_or_unsupported_profile(self):
        invalid_values = {
            "tickers": "AAPL",
            "holdout_tickers": "AAPL",
            "timeframes": "1Hour",
            "profiles": ["unsupported-profile"],
            "episode_len": True,
            "num_episodes": True,
            "stake_usd": True,
            "stake_choices": [False],
            "fee_per_order": True,
            "leverages": [False],
            "tranche_weights": [False],
            "fixed_sizing": 1,
            "max_drawdown_halt": True,
            "sl_buffer": True,
            "algorithm": 1,
            "learning_rate": True,
            "gamma": True,
            "ent_coef": True,
            "bc_warmup_steps": True,
            "bc_decay": True,
            "reward_net_pnl_after_fees": True,
            "reward_drawdown_ko": True,
            "reward_exit_incentive": True,
            "reward_holding_incentive": True,
            "reward_inactivity_regulation": True,
            "reward_overtrading_regulation": True,
        }
        self.assertEqual(set(invalid_values), REQUIRED_FIELDS)
        for field, invalid_value in invalid_values.items():
            with self.subTest(field=field):
                config = synthetic_config()
                config[field] = invalid_value
                with self.assertRaisesRegex(ConfigError, field):
                    validate_config(config)

    def test_overrides_reject_unknown_fields_and_invalid_values(self):
        with self.assertRaisesRegex(ConfigError, "not_a_parameter"):
            apply_overrides(synthetic_config(), ["not_a_parameter=1"])
        with self.assertRaisesRegex(ConfigError, "num_episodes"):
            apply_overrides(synthetic_config(), ["num_episodes=true"])


class RunIsolationTests(unittest.TestCase):
    def test_run_snapshot_contains_every_parameter_and_code_manifest(self):
        with temporary_runs_root() as run_root:
            source_manifest_before = (
                EXPERIMENT_DIR / "source_manifest.json"
            ).read_bytes()
            run_path = create_run_directory(
                run_root,
                "run-a",
                synthetic_config(),
            )
            saved_config = json.loads(
                (run_path / "effective_config.json").read_text(encoding="utf-8")
            )
            code_manifest = json.loads(
                (run_path / "code_snapshot_manifest.json").read_text(encoding="utf-8")
            )
            archived = run_path / "code_snapshot"
            config_mode = (run_path / "effective_config.json").stat().st_mode
            required_sources = {
                "config.py",
                "cli.py",
                "run_isolation.py",
                "config_schema.json",
                "write_source_manifest.py",
                "source_manifest.json",
            }
            self.assertTrue(required_sources.issubset(code_manifest["files"]))
            archived_paths = {
                path.relative_to(archived).as_posix()
                for path in archived.rglob("*")
                if path.is_file()
            }
            self.assertEqual(archived_paths, set(code_manifest["files"]))
            for name in required_sources:
                source_bytes = (EXPERIMENT_DIR / name).read_bytes()
                archived_bytes = (archived / name).read_bytes()
                self.assertEqual(archived_bytes, source_bytes)
                self.assertEqual(
                    code_manifest["files"][name],
                    hashlib.sha256(archived_bytes).hexdigest(),
                )
            embedded_source_manifest = json.loads(
                (archived / "source_manifest.json").read_text(encoding="utf-8")
            )
            for name, digest in embedded_source_manifest["files"].items():
                self.assertEqual(
                    code_manifest["files"][name],
                    digest,
                    msg=f"statischer Quellcodehash stimmt nicht für {name}",
                )
            verify_code_snapshot(run_path)
            self.assertEqual(
                (EXPERIMENT_DIR / "source_manifest.json").read_bytes(),
                source_manifest_before,
            )
        self.assertEqual(saved_config, synthetic_config())
        self.assertEqual(set(saved_config), REQUIRED_FIELDS)
        self.assertEqual(config_mode & 0o222, 0)
        self.assertTrue(code_manifest["files"])
        self.assertIn("git_revision", code_manifest)
        self.assertIn("git_worktree_dirty", code_manifest)

    def test_existing_run_aborts_without_changing_existing_bytes(self):
        with temporary_runs_root() as run_root:
            run_path = run_root / "already-used"
            run_path.mkdir(parents=True)
            (run_path / "sentinel.bin").write_bytes(b"preserve these exact bytes")
            (run_path / "effective_config.json").write_bytes(b"old config")
            before = {
                path.relative_to(run_path).as_posix(): path.read_bytes()
                for path in run_path.rglob("*")
                if path.is_file()
            }

            with self.assertRaises(FileExistsError):
                create_run_directory(
                    run_root,
                    run_path.name,
                    synthetic_config(),
                )

            after = {
                path.relative_to(run_path).as_posix(): path.read_bytes()
                for path in run_path.rglob("*")
                if path.is_file()
            }
            self.assertEqual(after, before)

    def test_stale_manifest_aborts_before_staging_and_preserves_bytes(self):
        manifest_path = EXPERIMENT_DIR / "source_manifest.json"
        original_manifest = manifest_path.read_bytes()
        stale = json.loads(original_manifest)
        stale["files"]["config.py"] = "0" * 64
        replace_test_manifest(json.dumps(stale, sort_keys=True).encode("utf-8"))
        try:
            with temporary_runs_root() as run_root:
                sentinel = run_root / "existing.bin"
                sentinel.write_bytes(b"preserve bytes on stale manifest")
                before = sentinel.read_bytes()
                with self.assertRaisesRegex(
                    SourceManifestIntegrityError,
                    "Hashabweichungen",
                ):
                    create_run_directory(
                        run_root,
                        "stale-manifest-run",
                        synthetic_config(),
                    )
                self.assertFalse((run_root / "stale-manifest-run").exists())
                self.assertEqual(list(run_root.iterdir()), [sentinel])
                self.assertEqual(sentinel.read_bytes(), before)
        finally:
            replace_test_manifest(original_manifest)

    def test_missing_and_additional_manifest_sources_fail_closed(self):
        manifest_path = EXPERIMENT_DIR / "source_manifest.json"
        original_manifest = manifest_path.read_bytes()
        manifest = json.loads(original_manifest)
        missing_manifest = dict(manifest)
        missing_manifest["files"] = dict(manifest["files"])
        missing_manifest["files"]["missing_source.py"] = "a" * 64
        extra_source = EXPERIMENT_DIR / "tests" / "temporary_manifest_source.txt"
        try:
            replace_test_manifest(json.dumps(missing_manifest).encode("utf-8"))
            with temporary_runs_root() as run_root:
                with self.assertRaisesRegex(SourceManifestIntegrityError, "fehlende Quellen"):
                    create_run_directory(run_root, "missing-source", synthetic_config())
                self.assertEqual(list(run_root.iterdir()), [])

            replace_test_manifest(original_manifest)
            extra_source.write_bytes(b"synthetic extra source")
            with temporary_runs_root() as run_root:
                with self.assertRaisesRegex(
                    SourceManifestIntegrityError,
                    "zusätzliche Quellen",
                ):
                    create_run_directory(run_root, "additional-source", synthetic_config())
                self.assertEqual(list(run_root.iterdir()), [])
        finally:
            extra_source.unlink(missing_ok=True)
            replace_test_manifest(original_manifest)

    def test_external_absolute_runs_root_is_rejected_without_byte_changes(self):
        with tempfile.TemporaryDirectory() as external_dir:
            external_root = Path(external_dir) / "runs"
            external_root.mkdir()
            sentinel = external_root / "sentinel.bin"
            sentinel.write_bytes(b"external root stays unchanged")
            before = sentinel.read_bytes()
            with self.assertRaisesRegex(ValueError, "within|inside|innerhalb"):
                create_run_directory(external_root, "run-a", synthetic_config())
            self.assertEqual(sentinel.read_bytes(), before)
            self.assertEqual(list(external_root.iterdir()), [sentinel])

    def test_relative_traversal_runs_root_is_rejected_without_byte_changes(self):
        with tempfile.TemporaryDirectory() as external_dir:
            external_root = Path(external_dir) / "escaped"
            external_root.mkdir()
            sentinel = external_root / "sentinel.bin"
            sentinel.write_bytes(b"traversal destination stays unchanged")
            relative_escape = Path(os.path.relpath(external_root, EXPERIMENT_DIR))
            before = sentinel.read_bytes()
            with self.assertRaisesRegex(ValueError, "Traversal|canonical|within|inside|innerhalb"):
                create_run_directory(relative_escape, "run-a", synthetic_config())
            self.assertEqual(sentinel.read_bytes(), before)
            self.assertEqual(list(external_root.iterdir()), [sentinel])

    def test_symlink_runs_root_and_component_are_rejected_without_byte_changes(self):
        with tempfile.TemporaryDirectory() as external_dir:
            external_root = Path(external_dir) / "external"
            external_root.mkdir()
            sentinel = external_root / "sentinel.bin"
            sentinel.write_bytes(b"symlink target stays unchanged")
            before = sentinel.read_bytes()
            with temporary_runs_root() as run_root:
                link_root = run_root / "external-root-link"
                link_component = run_root / "external-component-link"
                try:
                    link_root.symlink_to(external_root, target_is_directory=True)
                    link_component.symlink_to(external_root, target_is_directory=True)
                except (OSError, NotImplementedError) as error:
                    link_root.unlink(missing_ok=True)
                    link_component.unlink(missing_ok=True)
                    self.skipTest(f"Symlinks werden nicht unterstützt: {error}")
                try:
                    for root in (link_root, link_component / "nested"):
                        with self.subTest(root=root):
                            with self.assertRaisesRegex(ValueError, "symlink|Symlink"):
                                create_run_directory(root, "run-a", synthetic_config())
                            self.assertEqual(sentinel.read_bytes(), before)
                            self.assertFalse((external_root / "run-a").exists())
                finally:
                    link_root.unlink(missing_ok=True)
                    link_component.unlink(missing_ok=True)

    def test_cli_external_runs_root_is_rejected_without_byte_changes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            external_root = Path(temp_dir) / "external-runs"
            external_root.mkdir()
            sentinel = external_root / "sentinel.bin"
            sentinel.write_bytes(b"CLI cannot write outside the experiment")
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(json.dumps(synthetic_config()), encoding="utf-8")
            before = sentinel.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main([
                        "--config", str(config_path),
                        "--run-id", "cli-run",
                        "--runs-root", str(external_root),
                    ])
            self.assertEqual(sentinel.read_bytes(), before)
            self.assertEqual(list(external_root.iterdir()), [sentinel])

    def test_publication_race_never_replaces_existing_target_bytes(self):
        with temporary_runs_root() as run_root:
            target = run_root / "racing-run"
            sentinel_bytes = b"concurrent existing target"
            real_publish = __import__("run_isolation")._publish_directory

            def create_target_before_publish(staging_path, run_path):
                run_path.mkdir()
                (run_path / "sentinel.bin").write_bytes(sentinel_bytes)
                real_publish(staging_path, run_path)

            with mock.patch(
                "run_isolation._publish_directory",
                side_effect=create_target_before_publish,
            ):
                with self.assertRaises(FileExistsError):
                    create_run_directory(run_root, "racing-run", synthetic_config())

            self.assertEqual((target / "sentinel.bin").read_bytes(), sentinel_bytes)
            self.assertEqual(
                sorted(path.name for path in run_root.iterdir()),
                ["racing-run"],
            )

    def test_staging_write_error_leaves_no_run_or_staging_and_preserves_bytes(self):
        with temporary_runs_root() as run_root:
            sentinel = run_root / "existing.bin"
            sentinel.write_bytes(b"existing run-root bytes")
            before = sentinel.read_bytes()
            real_writer = __import__("run_isolation")._write_staged_file
            calls = 0

            def fail_after_one_file(path, contents):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("injected snapshot write failure")
                real_writer(path, contents)

            with mock.patch(
                "run_isolation._write_staged_file",
                side_effect=fail_after_one_file,
            ):
                with self.assertRaisesRegex(OSError, "injected"):
                    create_run_directory(run_root, "failed-run", synthetic_config())

            self.assertFalse((run_root / "failed-run").exists())
            self.assertEqual(
                [path.name for path in run_root.iterdir()],
                ["existing.bin"],
            )
            self.assertEqual(sentinel.read_bytes(), before)

    def test_published_snapshot_detects_source_file_deviation(self):
        with temporary_runs_root() as run_root:
            run_path = create_run_directory(run_root, "tamper-check", synthetic_config())
            archived_config = run_path / "code_snapshot" / "config.py"
            archived_config.chmod(0o644)
            archived_config.write_bytes(archived_config.read_bytes() + b"\n# modified\n")
            with self.assertRaisesRegex(SnapshotIntegrityError, "config.py"):
                verify_code_snapshot(run_path)

    def test_distinct_run_ids_create_separate_directories(self):
        with temporary_runs_root() as run_root:
            first = create_run_directory(run_root, "run-a", synthetic_config())
            second = create_run_directory(run_root, "run-b", synthetic_config())
            self.assertNotEqual(first, second)
            self.assertTrue((first / "effective_config.json").is_file())
            self.assertTrue((second / "effective_config.json").is_file())

    def test_manifest_writer_refreshes_hashes_and_git_metadata(self):
        manifest_path = EXPERIMENT_DIR / "source_manifest.json"
        fixture = EXPERIMENT_DIR / "tests" / "temporary_writer_fixture.txt"
        fixture.write_bytes(b"synthetic manifest writer fixture")
        try:
            write_source_manifest()
            generated = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                generated["files"]["tests/temporary_writer_fixture.txt"],
                hashlib.sha256(fixture.read_bytes()).hexdigest(),
            )
            self.assertTrue(
                generated["git_revision"] is None
                or isinstance(generated["git_revision"], str)
            )
            self.assertTrue(
                generated["git_worktree_dirty"] is None
                or isinstance(generated["git_worktree_dirty"], bool)
            )
        finally:
            fixture.unlink(missing_ok=True)
            write_source_manifest()
        current = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertNotIn("tests/temporary_writer_fixture.txt", current["files"])
        self.assertEqual(current["files"], build_source_manifest()["files"])
        self.assertEqual(manifest_path.stat().st_mode & 0o222, 0)


if __name__ == "__main__":
    unittest.main()
