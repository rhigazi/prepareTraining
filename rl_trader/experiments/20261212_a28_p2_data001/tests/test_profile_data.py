import sys
import tempfile
import unittest
from pathlib import Path
import ast
import hashlib
import json
from unittest.mock import patch


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import profile_data as p2  # noqa: E402
import write_source_manifest as manifest_writer  # noqa: E402


class FeatureFrame:
    def __init__(self, columns, csv_text="fixture\n"):
        self.columns = list(columns)
        self.csv_text = csv_text

    def copy(self):
        return FeatureFrame(self.columns, self.csv_text)

    def to_csv(self, index=False):
        return self.csv_text


def valid_frame(profile):
    return FeatureFrame(
        list(p2.RAW_REQUIRED_COLUMNS) + list(p2.PROFILE_FEATURES[profile])
    )


class ProfileDataTests(unittest.TestCase):
    def test_profile_aliases_map_to_model_profile_names(self):
        self.assertEqual(p2.resolve_profiles(["ml4t_opt"]), ("ml4t",))
        self.assertEqual(p2.resolve_profiles(["baseline_opt"]), ("baseline",))
        self.assertEqual(p2.resolve_profiles(["sma_auto_opt"]), ("sma_auto",))

    def test_all_three_profiles_require_their_full_feature_lists(self):
        self.assertEqual(
            p2.resolve_profiles(["all_3"]),
            ("ml4t", "baseline", "sma_auto"),
        )
        for profile in p2.PROFILE_FEATURES:
            p2.validate_profile_features(profile, p2.PROFILE_FEATURES[profile])

    def test_missing_required_feature_fails_closed(self):
        missing = p2.PROFILE_FEATURES["ml4t"][:-1]
        with self.assertRaisesRegex(p2.ProfileDataError, "feat_vol_ratio"):
            p2.validate_profile_features("ml4t_opt", missing)
        with self.assertRaisesRegex(p2.ProfileDataError, "Profilquelle"):
            p2.validate_profile_features(
                "baseline_opt", p2.PROFILE_FEATURES["baseline"], source_available=False
            )

    def test_all_three_validation_rejects_missing_profile_and_feature(self):
        frames = {profile: valid_frame(profile) for profile in p2.PROFILE_FEATURES}
        del frames["sma_auto"]
        with self.assertRaisesRegex(p2.ProfileDataError, "sma_auto"):
            p2.validate_profile_frames("all_3", frames)

        frames["sma_auto"] = FeatureFrame(p2.PROFILE_FEATURES["sma_auto"][:-1])
        with self.assertRaisesRegex(p2.ProfileDataError, "feat_mfi_diff"):
            p2.validate_profile_frames("all_3", frames)

    def test_profile_schema_snapshots_match_declared_feature_counts(self):
        snapshot = p2._read_json(p2.SCHEMA_SNAPSHOT_PATH)
        for profile, features in p2.PROFILE_FEATURES.items():
            self.assertEqual(
                snapshot["profiles"][profile]["feature_count_declared"], len(features)
            )

    def test_chronological_splits_are_disjoint_and_70_15_15(self):
        timestamps = list(range(100))
        split = p2.split_timeline(timestamps)
        self.assertEqual(
            (len(split.train), len(split.val), len(split.test)), (70, 15, 15)
        )
        self.assertLess(split.train[-1], split.val[0])
        self.assertLess(split.val[-1], split.test[0])
        self.assertFalse(set(split.train) & set(split.val))
        self.assertFalse(set(split.val) & set(split.test))
        self.assertEqual(p2.split_timeline(timestamps, 0.6, 0.2).metadata["fractions"],
                         {"train": 0.6, "val": 0.2, "test": 0.2})

    def test_invalid_or_duplicate_split_timestamps_are_rejected(self):
        with self.assertRaisesRegex(p2.ProfileDataError, "streng aufsteigend"):
            p2.split_timeline([1, 2, 2, 3])
        with self.assertRaisesRegex(p2.ProfileDataError, "streng aufsteigend"):
            p2.split_timeline([1, 3, 2, 4])
        with self.assertRaises(p2.ProfileDataError):
            p2.split_timeline([1, 2], 0.7, 0.15)

    def test_holdout_tickers_are_excluded_from_all_training_splits(self):
        timelines = {
            ("AAPL", "1Hour"): list(range(100)),
            ("AMZN", "1Hour"): list(range(100)),
            ("DIA", "1Hour"): list(range(100)),
        }
        plans = p2.build_split_plans(timelines, holdout_tickers=("AAPL", "AMZN"))
        self.assertEqual(set(plans), set(timelines))
        self.assertEqual(plans[("AAPL", "1Hour")].split, "holdout")
        self.assertEqual(plans[("AMZN", "1Hour")].split, "holdout")
        self.assertEqual(plans[("DIA", "1Hour")].split, "chronological")
        self.assertFalse({"AAPL", "AMZN"} & p2.training_tickers(plans))
        dia = plans[("DIA", "1Hour")].metadata["indices"]
        self.assertEqual(dia["train"][1], dia["val"][0])
        self.assertEqual(dia["val"][1], dia["test"][0])

    def test_oot_rule_selects_aapl_and_amzn_by_coverage_only(self):
        matrix = complete_coverage(("AAPL", "AMZN", "DIA"))
        self.assertEqual(
            p2.select_oot_tickers(matrix, p2.PROFILE_NAMES, p2.TIMEFRAMES),
            ("AAPL", "AMZN"),
        )

    def test_oot_rule_uses_alphabetical_complete_non_aapl_fallback(self):
        matrix = complete_coverage(("AAPL", "DIA", "GOOG", "JNJ"))
        matrix["AMZN"]["1Hour"]["ml4t_opt"] = False
        self.assertEqual(
            p2.select_oot_tickers(matrix, p2.PROFILE_NAMES, p2.TIMEFRAMES),
            ("AAPL", "DIA"),
        )
        matrix["AAPL"]["15Min"]["baseline_opt"] = False
        with self.assertRaisesRegex(p2.ProfileDataError, "AAPL"):
            p2.select_oot_tickers(matrix, p2.PROFILE_NAMES, p2.TIMEFRAMES)

    def test_oot_coverage_needs_each_profile_and_timeframe(self):
        matrix = complete_coverage(("AAPL", "AMZN", "DIA"))
        matrix["AMZN"]["15Min"]["sma_auto_opt"] = False
        self.assertEqual(
            p2.select_oot_tickers(matrix, p2.PROFILE_NAMES, p2.TIMEFRAMES),
            ("AAPL", "DIA"),
        )

    def test_coverage_matrix_fails_closed_on_missing_duplicate_or_invalid_records(self):
        records = [
            {"ticker": "AAPL", "timeframe": "1Hour", "profile": "ml4t_opt",
             "available": True},
        ]
        matrix = p2.build_coverage_matrix(records, tickers=("AAPL",))
        self.assertTrue(matrix["AAPL"]["1Hour"]["ml4t_opt"])
        self.assertFalse(matrix["AAPL"]["1Hour"]["all_3"])
        self.assertFalse(matrix["AAPL"]["15Min"]["ml4t_opt"])
        with self.assertRaisesRegex(p2.ProfileDataError, "Doppelter"):
            p2.build_coverage_matrix(records + records, tickers=("AAPL",))
        with self.assertRaises(p2.ProfileDataError):
            p2.build_coverage_matrix(
                [dict(records[0], available="yes")], tickers=("AAPL",)
            )
        with self.assertRaisesRegex(p2.ProfileDataError, "je Profilabhängigkeit"):
            p2.build_coverage_matrix(
                [{"ticker": "AAPL", "timeframe": "1Hour", "profile": "all_3",
                  "available": True}],
                tickers=("AAPL",),
            )

    def test_inventory_coverage_is_metadata_only_and_unverified_by_default(self):
        matrix = p2.inventory_coverage_matrix()
        self.assertEqual(set(matrix), set(p2.INVENTORY_TICKERS))
        self.assertEqual(set(matrix["AAPL"]), {"1Hour", "15Min"})
        self.assertTrue(
            all(
                available is False
                for ticker in matrix.values()
                for timeframe in ticker.values()
                for available in timeframe.values()
            )
        )

    def test_manifest_contains_coverage_splits_profiles_and_holdout_metadata(self):
        coverage = complete_coverage(("AAPL", "AMZN", "DIA"))
        plans = p2.build_split_plans(
            {
                (ticker, timeframe): list(range(20))
                for ticker in ("AAPL", "AMZN", "DIA")
                for timeframe in p2.TIMEFRAMES
            },
            holdout_tickers=("AAPL", "AMZN"),
        )
        manifest = p2.build_manifest(
            profiles=("all_3",),
            timeframes=p2.TIMEFRAMES,
            coverage=coverage,
            split_plans=plans,
            holdout_tickers=("AAPL", "AMZN"),
        )
        self.assertEqual(manifest["profiles"]["all_3"], list(p2.PROFILE_NAMES))
        self.assertIn("coverage_matrix", manifest)
        self.assertEqual(manifest["holdout"]["tickers"], ["AAPL", "AMZN"])
        self.assertIn("splits", manifest)

    def test_future_bar_perturbation_does_not_change_earlier_state(self):
        close = [10.0, 11.0, 12.0, 11.0, 13.0, 14.0]
        high = [value + 1 for value in close]
        low = [value - 1 for value in close]
        original = p2.build_causal_state(close, high, low, window=3)
        close[-1] = 1000.0
        high[-1] = 1100.0
        low[-1] = 900.0
        perturbed = p2.build_causal_state(close, high, low, window=3)
        for key in original:
            self.assertEqual(original[key][:-1], perturbed[key][:-1])

    def test_feature_generator_adapter_uses_new_unique_targets_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            package_root = Path(temp_dir)
            parent = package_root / "generated"
            parent.mkdir()
            raw = FeatureFrame(p2.RAW_REQUIRED_COLUMNS)
            generators = {
                profile: (lambda frame, name=profile: valid_frame(name))
                for profile in p2.PROFILE_FEATURES
            }
            with patch.object(p2, "EXPERIMENT_DIR", package_root):
                result = p2.generate_profile_artifacts(
                    "baseline_opt", raw, "fixture001", generators
                )
                self.assertEqual(
                    (result / "baseline.csv").read_text(encoding="utf-8"), "fixture\n"
                )
                existing = result / "baseline.csv"
                existing.write_text("preserve\n", encoding="utf-8")
                calls = []

                def should_not_run(frame):
                    calls.append(frame)
                    return valid_frame("baseline")

                with self.assertRaises(FileExistsError):
                    p2.generate_profile_artifacts(
                        "baseline_opt", raw, "fixture001",
                        {"baseline": should_not_run},
                    )
                self.assertEqual(calls, [])
                self.assertEqual(existing.read_text(encoding="utf-8"), "preserve\n")

    def test_generator_adapter_rejects_incomplete_feature_output_before_artifact_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            package_root = Path(temp_dir)
            (package_root / "generated").mkdir()
            raw = FeatureFrame(p2.RAW_REQUIRED_COLUMNS)
            incomplete = FeatureFrame(p2.PROFILE_FEATURES["ml4t"][:-1])
            with patch.object(p2, "EXPERIMENT_DIR", package_root):
                with self.assertRaisesRegex(p2.ProfileDataError, "feat_vol_ratio"):
                    p2.generate_profile_artifacts(
                        "ml4t_opt", raw, "fixture002", {"ml4t": lambda _: incomplete}
                    )
            self.assertFalse((package_root / "generated" / "fixture002").exists())

    def test_all_three_generator_artifacts_require_and_write_each_dependency(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            package_root = Path(temp_dir)
            (package_root / "generated").mkdir()
            raw = FeatureFrame(p2.RAW_REQUIRED_COLUMNS)
            generators = {
                profile: (lambda frame, name=profile: valid_frame(name))
                for profile in p2.PROFILE_FEATURES
            }
            with patch.object(p2, "EXPERIMENT_DIR", package_root):
                result = p2.generate_profile_artifacts(
                    "all_3", raw, "fixture003", generators
                )
            self.assertEqual(
                {path.name for path in result.iterdir()},
                {"ml4t.csv", "baseline.csv", "sma_auto.csv"},
            )

    def test_package_has_no_p1_import_or_destructive_generation_call(self):
        source = (EXPERIMENT_DIR / "profile_data.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported_modules = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertNotIn("run_isolation", imported_modules)
        self.assertNotIn("prepare_profile_data", source)
        self.assertNotIn("run_eval_3ways", source)
        self.assertNotIn("rmtree", source)

    def test_hash_manifest_matches_all_package_and_read_only_source_hashes(self):
        manifest_path = EXPERIMENT_DIR / manifest_writer.MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest, manifest_writer.build_manifest())
        repository_root = EXPERIMENT_DIR.parents[2]
        for relative, details in manifest["read_only_generator_apis"].items():
            contents = (repository_root / relative).read_bytes()
            self.assertEqual(hashlib.sha256(contents).hexdigest(), details["sha256"])

    def test_inventory_metadata_leaves_profile_coverage_open_unverified(self):
        metadata = p2.load_inventory_metadata()
        self.assertEqual(len(metadata["tickers"]), 9)
        self.assertEqual(metadata["timeframes"], ["1Hour", "15Min"])
        for profile in ("ml4t_opt", "sma_auto_opt", "all_3"):
            self.assertEqual(
                metadata["profile_status"][profile]["status"], "open_unverified"
            )


def complete_coverage(tickers):
    tickers = set(tickers) | set(p2.INVENTORY_TICKERS)
    return {
        ticker: {
            timeframe: {profile: True for profile in p2.PROFILE_COVERAGE_NAMES}
            for timeframe in p2.TIMEFRAMES
        }
        for ticker in tickers
    }


if __name__ == "__main__":
    unittest.main()
