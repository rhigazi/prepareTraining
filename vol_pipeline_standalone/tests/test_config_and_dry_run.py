from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Callable

import pandas as pd
import pytest
import yaml

from vol_pipeline import (
    __version__,
    config_guard,
    data_inventory,
    orchestrator_dry_run,
    stress_sizing,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
CONFIG_PATH = CONFIG_DIR / "orchestrator_config.yaml"
SCHEMA_PATH = CONFIG_DIR / "orchestrator_config.schema.json"
CONTRACT_PATH = CONFIG_DIR / "scenario_contract.json"
SMOKE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "smoke"

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _base_config() -> dict:
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _write_config(tmp_path: Path, config: dict) -> Path:
    path = tmp_path / "config" / "orchestrator_config.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return path


def _validate_mutated(
    tmp_path: Path, mutate: Callable[[dict], None]
) -> config_guard.ConfigValidationResult:
    config = copy.deepcopy(_base_config())
    mutate(config)
    config_path = _write_config(tmp_path, config)
    return config_guard.validate_config_file(
        config_path, schema_path=SCHEMA_PATH, contract_path=CONTRACT_PATH
    )


def test_config_valid_exit0(capsys: pytest.CaptureFixture[str]) -> None:
    result = config_guard.validate_config_file(CONFIG_PATH)
    assert result.ok, result.errors
    assert result.errors == []
    assert result.config is not None
    assert result.config_hash is not None
    assert HEX64.match(result.config_hash)

    exit_code = config_guard.main(["--config", str(CONFIG_PATH)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "config_ok" in captured.out
    assert "config_hash" in captured.out
    assert re.search(r"[0-9a-f]{64}", captured.out)
    assert captured.err == ""


def test_config_hash_deterministic_and_canonical() -> None:
    config = _base_config()
    schema = config_guard.load_schema(SCHEMA_PATH)

    first = config_guard.validate_config(
        config, schema, contract_path=CONTRACT_PATH
    )
    reordered = {key: config[key] for key in reversed(list(config))}
    second = config_guard.validate_config(
        reordered, schema, contract_path=CONTRACT_PATH
    )

    assert first.ok, first.errors
    assert second.ok, second.errors
    assert first.config_hash == second.config_hash

    canonical = json.dumps(
        config,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    assert first.config_hash == hashlib.sha256(canonical).hexdigest()


def test_config_missing_required_exit1(tmp_path: Path) -> None:
    result = _validate_mutated(tmp_path, lambda cfg: cfg.pop("stress"))
    assert not result.ok
    assert any("stress" in error for error in result.errors)


def test_config_invalid_yaml_exit1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    invalid_path = tmp_path / "config" / "invalid.yaml"
    invalid_path.parent.mkdir(parents=True, exist_ok=True)
    invalid_path.write_text("schema_version: [unclosed\n", encoding="utf-8")

    result = config_guard.validate_config_file(
        invalid_path, schema_path=SCHEMA_PATH, contract_path=CONTRACT_PATH
    )
    assert not result.ok
    assert result.errors

    exit_code = config_guard.main(
        [
            "--config",
            str(invalid_path),
            "--schema",
            str(SCHEMA_PATH),
            "--contract",
            str(CONTRACT_PATH),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.err.strip()
    assert "Traceback" not in captured.err
    assert str(tmp_path) not in captured.err


def test_config_prepared_data_trap_schema_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["paths"]["ml4t_source_dir"] = (
            "runs/eval_3ways/_data/prepared_data/ml4t_tol2"
        )

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any(
        "prepared_data" in error or "ml4t_source_dir" in error
        for error in result.errors
    )


def test_config_prepared_data_path_segment_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["paths"]["ml4t_source_dir"] = "prepared_data/ml4t_tol2"

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("prepared_data" in error for error in result.errors)


def test_config_overwrite_true_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["overwrite_existing_runs"] = True

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("overwrite_existing_runs" in error for error in result.errors)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expected_raw_file_count", 26),
        ("expected_raw_file_count", 28),
        ("expected_ml4t_file_count", 26),
        ("expected_ml4t_file_count", 28),
    ],
)
def test_config_wrong_expected_counts_exit1(
    tmp_path: Path, field: str, value: int
) -> None:
    def mutate(cfg: dict) -> None:
        cfg[field] = value

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any(field in error for error in result.errors)


def test_config_feature_count_not_18_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["ml4t"]["expected_feature_count"] = 17

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any(
        "expected_feature_count" in error or "18" in error
        for error in result.errors
    )


def test_config_missing_feature_column_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["ml4t"]["feature_columns"] = cfg["ml4t"]["feature_columns"][:-1]

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("feature_columns" in error for error in result.errors)


def test_config_max_extreme_loss_gt_1_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["stress"]["max_extreme_event_loss_pct"] = 1.01

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any(
        "max_extreme_event_loss_pct" in error for error in result.errors
    )


def test_config_caution_max_dd_pct_rejected(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["stress"]["caution_max_dd_pct"] = 10.0

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("caution_max_dd_pct" in error for error in result.errors)

    schema_text = SCHEMA_PATH.read_text(encoding="utf-8")
    assert "caution_max_dd_pct" not in json.dumps(json.loads(schema_text))


def test_config_abort_criteria_empty_exit1(tmp_path: Path) -> None:
    def mutate(cfg: dict) -> None:
        cfg["abort_criteria"] = {}

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("abort_criteria" in error for error in result.errors)


@pytest.mark.parametrize(
    ("criterion", "value"),
    [
        ("ABT_INVENTORY", 11),
        ("ABT_CORE_DRIFT", 30),
        ("ABT_SINGLE_TICKER_BIAS", 40),
    ],
)
def test_config_abort_criteria_value_mismatch_exit1(
    tmp_path: Path, criterion: str, value: int
) -> None:
    def mutate(cfg: dict) -> None:
        cfg["abort_criteria"][criterion] = value

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any("abort_criteria" in error for error in result.errors)


def test_config_cli_exit_codes_0_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ok_code = config_guard.main(["--config", str(CONFIG_PATH)])
    ok_io = capsys.readouterr()
    assert ok_code == 0
    assert ok_io.err == ""
    assert "config_ok" in ok_io.out
    match = re.search(r"config_hash[=: ]+([0-9a-f]{64})", ok_io.out)
    assert match is not None
    assert str(PROJECT_ROOT) not in ok_io.out

    config = copy.deepcopy(_base_config())
    config["overwrite_existing_runs"] = True
    config_path = _write_config(tmp_path, config)
    error_code = config_guard.main(
        [
            "--config",
            str(config_path),
            "--schema",
            str(SCHEMA_PATH),
            "--contract",
            str(CONTRACT_PATH),
        ]
    )
    error_io = capsys.readouterr()
    assert error_code == 1
    lines = [line for line in error_io.err.splitlines() if line.strip()]
    assert lines
    assert lines == sorted(lines)
    assert any("overwrite_existing_runs" in line for line in lines)
    assert "Traceback" not in error_io.err
    assert str(tmp_path) not in error_io.err
    assert str(PROJECT_ROOT) not in error_io.err


def test_scenario_contract_required_keys(tmp_path: Path) -> None:
    contract = config_guard.load_scenario_contract(CONTRACT_PATH)

    required_top_level = {
        "contract_version",
        "tool_version",
        "artifacts",
        "exit_codes",
        "validator_exit_codes",
        "stress_zones",
        "cohorts",
        "context_sources",
        "source_priority",
        "columns",
        "meta_required_keys",
        "manifest_fields",
        "session_proxy",
        "merge_asof",
        "nan_policy",
        "determinism",
        "core_files",
        "protected_paths",
    }
    assert required_top_level.issubset(contract.keys())
    assert contract["contract_version"] == "1.0"
    assert contract["tool_version"] == __version__

    assert set(contract["artifacts"]) == {
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
        "scenario_comparison.png",
    }
    assert {"normal", "caution", "halt"}.issubset(
        contract["stress_zones"].keys()
    )
    assert contract["cohorts"] == [
        "raw_additive_signal",
        "in_context_aligned",
        "out_of_or_against_context",
    ]
    assert contract["context_sources"] == [
        "all",
        "manual_csv",
        "sec_earnings",
        "alphavantage_news",
        "session_proxy",
    ]
    assert {"news", "signals", "scenario_summary"}.issubset(
        contract["columns"].keys()
    )
    assert contract["session_proxy"]["timezone"] == "America/New_York"
    assert contract["merge_asof"] == {
        "direction": "backward",
        "max_lookback_minutes": 240,
    }
    assert contract["core_files"] == [
        "rl_trader/env.py",
        "rl_trader/train_rl.py",
        "rl_trader/eval_rl.py",
    ]
    assert set(contract["protected_paths"]) == {
        "rl_trader/runs",
        "rl_trader/reports",
        "runs",
    }

    broken = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    broken.pop("core_files")
    broken_path = tmp_path / "broken_contract.json"
    broken_path.write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(config_guard.ConfigError):
        config_guard.load_scenario_contract(broken_path)

    result = config_guard.validate_config_file(
        CONFIG_PATH, contract_path=broken_path
    )
    assert not result.ok
    assert any("core_files" in error for error in result.errors)


def test_resolve_path_and_contains_prepared_data() -> None:
    root = Path("/tmp/example-root")
    assert config_guard.resolve_path(root, "raw_data/AAPL/x.csv") == (
        root / "raw_data" / "AAPL" / "x.csv"
    )
    relative = config_guard.resolve_path(Path("data_root"), "a/b")
    assert relative == Path("data_root/a/b")

    with pytest.raises(config_guard.ConfigError):
        config_guard.resolve_path(root, "/abs/path")
    with pytest.raises(config_guard.ConfigError):
        config_guard.resolve_path(root, "a/../b")

    assert config_guard.contains_prepared_data(
        "runs/eval_3ways/_data/prepared_data/x"
    )
    assert config_guard.contains_prepared_data("prepared_data/file.csv")
    assert not config_guard.contains_prepared_data(
        "runs/eval_3ways/_data/prepared_data_backup/x"
    )
    assert not config_guard.contains_prepared_data("runs/ml4t_tol2/x.csv")


def test_load_config_checked_raises_on_invalid(tmp_path: Path) -> None:
    config = copy.deepcopy(_base_config())
    config["overwrite_existing_runs"] = True
    config_path = _write_config(tmp_path, config)
    with pytest.raises(config_guard.ConfigError):
        config_guard.load_config_checked(
            config_path, schema_path=SCHEMA_PATH, contract_path=CONTRACT_PATH
        )

    loaded = config_guard.load_config_checked(CONFIG_PATH)
    assert loaded == _base_config()


# ---------------------------------------------------------------------------
# T36.02–T36.06 / AP2
# ---------------------------------------------------------------------------

FIXTURE_TICKERS = ["AAPL", "AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"]
FIXTURE_TIMEFRAMES = ["5Min", "15Min", "1Hour"]
SCENARIO_SINGLE = SMOKE_DIR / "scenario_summary_single_ticker.csv"
SCENARIO_MULTI = SMOKE_DIR / "scenario_summary_multi_ticker.csv"


def _make_synthetic_data_root(base: Path) -> Path:
    base = Path(base)
    data_root = base / "data_root"
    raw_dir = data_root / "raw_data"
    ml4t_dir = data_root / "runs" / "eval_3ways" / "_data" / "ml4t_tol2"
    raw_dir.mkdir(parents=True, exist_ok=True)
    ml4t_dir.mkdir(parents=True, exist_ok=True)

    config = _base_config()
    features = list(config["ml4t"]["feature_columns"])
    times = ["2026-07-30 09:30:00", "2026-07-30 09:31:00", "2026-07-30 09:32:00"]

    for ticker in FIXTURE_TICKERS:
        for timeframe in FIXTURE_TIMEFRAMES:
            raw_df = pd.DataFrame(
                {
                    "t": times,
                    "o": [100.0, 100.5, 101.0],
                    "h": [101.0, 101.5, 102.0],
                    "l": [99.0, 99.5, 100.0],
                    "c": [100.5, 101.0, 101.5],
                }
            )
            raw_df.to_csv(
                raw_dir / f"{ticker}_{timeframe}_tool.csv",
                index=False,
                lineterminator="\n",
            )

            ml4t_df = pd.DataFrame(
                {
                    "t": times,
                    "meta_t": times,
                    "meta_ticker": [ticker] * 3,
                    "meta_timeframe": [timeframe] * 3,
                }
            )
            for index, feature in enumerate(features):
                ml4t_df[feature] = [float(index + 1) + row * 0.1 for row in range(3)]
            ml4t_df["label_turn"] = [0, 1, 0]
            ml4t_df["label_max_move_atr"] = [0.5, 0.7, 0.4]
            ml4t_df.to_csv(
                ml4t_dir / f"{ticker}_{timeframe}_tool_prepared.csv",
                index=False,
                lineterminator="\n",
            )

    core_dir = data_root / "rl_trader"
    core_dir.mkdir(parents=True, exist_ok=True)
    (core_dir / "env.py").write_text("# env fixture\n", encoding="utf-8")
    (core_dir / "train_rl.py").write_text("# train fixture\n", encoding="utf-8")
    (core_dir / "eval_rl.py").write_text("# eval fixture\n", encoding="utf-8")
    return data_root


def _mutate_csv(path: Path, mutate: Callable[[pd.DataFrame], pd.DataFrame]) -> None:
    frame = pd.read_csv(path)
    frame = mutate(frame)
    frame.to_csv(path, index=False, lineterminator="\n")


def _file_hash_map(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            result[path.relative_to(root).as_posix()] = data_inventory.sha256_file(path)
    return result


def test_inventory_27_27_ok_manifest(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    config = _base_config()
    result = data_inventory.run_inventory(config, data_root)

    assert result.exit_code == 0, result.errors
    assert result.errors == []
    assert len(result.raw_files) == 27
    assert len(result.ml4t_files) == 27
    assert set(result.tickers_found) == set(FIXTURE_TICKERS)
    assert set(result.timeframes_found) == set(FIXTURE_TIMEFRAMES)
    assert "5Min" in result.timeframes_found
    assert len(result.feature_columns) == 18
    assert all(name.startswith("feat_") for name in result.feature_columns)

    manifest = result.manifest
    files = manifest["files"]
    assert len(files) == 54
    assert [entry["path"] for entry in files] == sorted(
        entry["path"] for entry in files
    )
    assert len(manifest["input_hashes"]) == 54
    assert all(HEX64.match(entry["sha256"]) for entry in files)
    assert all(isinstance(entry["bytes"], int) for entry in files)


def test_inventory_26_files_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    (data_root / "raw_data" / "AAPL_5Min_tool.csv").unlink()
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 10
    assert result.errors == sorted(result.errors)
    assert any("10:" in error for error in result.errors)


def test_inventory_28_files_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    extra = data_root / "raw_data" / "ZZZZ_5Min_tool.csv"
    extra.write_text("t,o,h,l\n2026-07-30 09:30:00,1,2,0.5\n", encoding="utf-8")
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 10
    assert any("10:" in error for error in result.errors)


def test_inventory_missing_5min_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    for path in sorted((data_root / "raw_data").glob("*_5Min_tool.csv")):
        path.unlink()
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 10
    assert any("5Min" in error for error in result.errors)


def test_inventory_missing_raw_column_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = data_root / "raw_data" / "AAPL_5Min_tool.csv"
    _mutate_csv(path, lambda frame: frame.drop(columns=["o"]))
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 10
    assert any("o" in error for error in result.errors)


def test_inventory_missing_feature_column_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = (
        data_root
        / "runs"
        / "eval_3ways"
        / "_data"
        / "ml4t_tol2"
        / "AAPL_5Min_tool_prepared.csv"
    )
    _mutate_csv(path, lambda frame: frame.drop(columns=["feat_rsi"]))
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 10
    assert any("feat_rsi" in error for error in result.errors)


def test_inventory_prepared_data_dir_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    trap_dir = data_root / "prepared_data" / "ml4t_tol2"
    trap_dir.mkdir(parents=True, exist_ok=True)
    config = copy.deepcopy(_base_config())
    config["paths"]["ml4t_source_dir"] = "prepared_data/ml4t_tol2"

    result = data_inventory.run_inventory(config, data_root)
    assert result.exit_code == 10
    assert any("prepared_data" in error for error in result.errors)

    result_direct = data_inventory.run_inventory(
        _base_config(), data_root, ml4t_dir=trap_dir
    )
    assert result_direct.exit_code == 10
    assert any("prepared_data" in error for error in result_direct.errors)


def test_inventory_nat_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = data_root / "raw_data" / "AAPL_5Min_tool.csv"
    _mutate_csv(
        path,
        lambda frame: frame.assign(
            t=["2026-07-30 09:30:00", "NaT", "2026-07-30 09:32:00"]
        ),
    )
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert result.errors


def test_inventory_duplicate_raw_timestamp_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = data_root / "raw_data" / "AAPL_5Min_tool.csv"
    _mutate_csv(
        path,
        lambda frame: frame.assign(
            t=["2026-07-30 09:30:00", "2026-07-30 09:30:00", "2026-07-30 09:32:00"]
        ),
    )
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert any("duplicate" in error.lower() for error in result.errors)


def test_inventory_nonascending_timestamp_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = data_root / "raw_data" / "AAPL_5Min_tool.csv"
    _mutate_csv(
        path,
        lambda frame: frame.assign(
            t=["2026-07-30 09:32:00", "2026-07-30 09:31:00", "2026-07-30 09:30:00"]
        ),
    )
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert any("ascending" in error.lower() for error in result.errors)


def test_inventory_nan_feature_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = (
        data_root
        / "runs"
        / "eval_3ways"
        / "_data"
        / "ml4t_tol2"
        / "AAPL_5Min_tool_prepared.csv"
    )
    frame = pd.read_csv(path)
    frame.loc[1, "feat_rsi"] = float("nan")
    frame.to_csv(path, index=False, lineterminator="\n")
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert any("feat_rsi" in error for error in result.errors)


def test_inventory_meta_t_mismatch_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = (
        data_root
        / "runs"
        / "eval_3ways"
        / "_data"
        / "ml4t_tol2"
        / "AAPL_5Min_tool_prepared.csv"
    )
    frame = pd.read_csv(path)
    frame.loc[1, "meta_t"] = "2026-07-30 09:59:00"
    frame.to_csv(path, index=False, lineterminator="\n")
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert any("meta_t" in error for error in result.errors)


def test_inventory_empty_file_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    (data_root / "raw_data" / "AAPL_5Min_tool.csv").write_text("", encoding="utf-8")
    result = data_inventory.run_inventory(_base_config(), data_root)

    assert result.exit_code == 11
    assert result.errors


def test_inventory_manifest_sorted_relative_deterministic_no_abs_no_time(
    tmp_path: Path,
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    config = _base_config()
    first = data_inventory.run_inventory(config, data_root)
    second = data_inventory.run_inventory(config, data_root)

    assert first.exit_code == 0
    assert first.manifest == second.manifest
    assert data_inventory.manifest_hash(first.manifest) == (
        data_inventory.manifest_hash(second.manifest)
    )

    manifest = first.manifest
    serialized = json.dumps(manifest, sort_keys=True)
    assert str(data_root) not in serialized
    assert str(tmp_path) not in serialized
    assert "timestamp" not in serialized.lower()
    assert "created" not in serialized.lower()
    paths = [entry["path"] for entry in manifest["files"]]
    assert paths == sorted(paths)
    assert all(not Path(entry["path"]).is_absolute() for entry in manifest["files"])
    assert all("\\" not in entry["path"] for entry in manifest["files"])

    manifest_path = tmp_path / "manifest.json"
    data_inventory.write_manifest(manifest, manifest_path)
    text = manifest_path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert "\r" not in text
    assert str(data_root) not in text
    assert json.loads(text) == manifest


def test_inventory_read_only_input_hashes_unchanged(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    before = _file_hash_map(data_root)
    result = data_inventory.run_inventory(_base_config(), data_root)
    assert result.exit_code == 0, result.errors
    after = _file_hash_map(data_root)
    assert before == after


def test_inventory_cli_exit_0_10_11(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ok_root = _make_synthetic_data_root(tmp_path / "ok")
    manifest_out = tmp_path / "inventory_manifest.json"
    code_ok = data_inventory.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--data-root",
            str(ok_root),
            "--manifest-out",
            str(manifest_out),
        ]
    )
    capsys.readouterr()
    assert code_ok == 0
    assert manifest_out.is_file()

    missing_root = _make_synthetic_data_root(tmp_path / "missing")
    (missing_root / "raw_data" / "AAPL_5Min_tool.csv").unlink()
    code_10 = data_inventory.main(
        ["--config", str(CONFIG_PATH), "--data-root", str(missing_root)]
    )
    captured_10 = capsys.readouterr()
    assert code_10 == 10
    assert captured_10.err.strip()

    invalid_root = _make_synthetic_data_root(tmp_path / "invalid")
    invalid_path = (
        invalid_root
        / "runs"
        / "eval_3ways"
        / "_data"
        / "ml4t_tol2"
        / "AAPL_5Min_tool_prepared.csv"
    )
    frame = pd.read_csv(invalid_path)
    frame.loc[0, "feat_vol20"] = float("nan")
    frame.to_csv(invalid_path, index=False, lineterminator="\n")
    code_11 = data_inventory.main(
        ["--config", str(CONFIG_PATH), "--data-root", str(invalid_root)]
    )
    captured_11 = capsys.readouterr()
    assert code_11 == 11
    assert captured_11.err.strip()
    assert str(tmp_path) not in captured_10.err + captured_11.err


# --- T36.03 Stress ---------------------------------------------------------


def test_stress_normal_below_5() -> None:
    assert stress_sizing.dd_zone(4.99) == ("Normal", 1.0)
    assert stress_sizing.dd_zone(-3.0) == ("Normal", 1.0)
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        drawdown_pct=4.99,
    )
    assert result.zone == "Normal"
    assert result.sizing_factor == 1.0
    assert result.breach is False
    assert result.breach_reasons == []
    assert stress_sizing.stress_exit_code(result) == 0


def test_stress_caution_linear() -> None:
    zone, factor = stress_sizing.dd_zone(8.5)
    assert zone == "Caution"
    assert factor == pytest.approx(0.5)
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        drawdown_pct=8.5,
    )
    assert result.zone == "Caution"
    assert result.sizing_factor == pytest.approx(0.5)
    assert result.allowed_contracts == 1
    assert result.breach is False


@pytest.mark.parametrize(
    ("drawdown", "expected_zone", "expected_factor"),
    [
        (5.0, "Caution", 1.0),
        (8.5, "Caution", 0.5),
        (9.0, "Caution", 3.0 / 7.0),
        (12.0, "Halt", 0.0),
    ],
)
def test_stress_caution_boundaries(
    drawdown: float, expected_zone: str, expected_factor: float
) -> None:
    zone, factor = stress_sizing.dd_zone(drawdown)
    assert zone == expected_zone
    assert factor == pytest.approx(expected_factor)


def test_stress_halt_at_12() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        drawdown_pct=12.0,
    )
    assert result.zone == "Halt"
    assert result.sizing_factor == 0.0
    assert result.allowed_contracts == 0
    assert result.breach is True
    assert "HALT_THRESHOLD" in result.breach_reasons
    assert stress_sizing.stress_exit_code(result) == 20


def test_stress_floor_contracts() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=300.0,
        max_extreme_event_loss_pct=1.0,
    )
    assert result.cap_usd == pytest.approx(1000.0)
    assert result.base_max_contracts == 3
    assert result.allowed_contracts == 3
    assert result.max_loss_pct == pytest.approx(0.9)
    assert result.breach is False


def test_stress_strict_cap_exact_equality_reduces() -> None:
    exact_half = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=500.0,
        max_extreme_event_loss_pct=1.0,
    )
    assert exact_half.cap_usd == pytest.approx(1000.0)
    assert exact_half.base_max_contracts == 1
    assert exact_half.allowed_contracts == 1

    exact_single = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=1000.0,
        max_extreme_event_loss_pct=1.0,
    )
    assert exact_single.base_max_contracts == 0
    assert exact_single.allowed_contracts == 0

    config_default = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
    )
    assert config_default.base_max_contracts == 3


def test_stress_single_contract_exceeds_cap_exit20() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=10000.0,
        loss_per_contract_usd=200.0,
        max_extreme_event_loss_pct=1.0,
    )
    assert result.cap_usd == pytest.approx(100.0)
    assert result.allowed_contracts == 0
    assert result.breach is True
    assert "SINGLE_CONTRACT_EXCEEDS_CAP" in result.breach_reasons
    assert stress_sizing.stress_exit_code(result) == 20


def test_stress_requested_exceeds_allowed_exit20() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        requested_contracts=5,
    )
    assert result.allowed_contracts == 3
    assert result.breach is True
    assert "REQUESTED_EXCEEDS_ALLOWED" in result.breach_reasons
    assert stress_sizing.stress_exit_code(result) == 20

    ok = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        requested_contracts=3,
    )
    assert ok.breach is False


def test_stress_halt_exit20() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=250.0,
        max_extreme_event_loss_pct=1.0,
        drawdown_pct=15.0,
    )
    assert result.breach is True
    assert stress_sizing.stress_exit_code(result) == 20


def test_stress_input_validation_exit1() -> None:
    with pytest.raises(ValueError):
        stress_sizing.cap_usd(0.0, 1.0)
    with pytest.raises(ValueError):
        stress_sizing.cap_usd(1000.0, 0.0)
    with pytest.raises(ValueError):
        stress_sizing.cap_usd(1000.0, 1.1)
    with pytest.raises(ValueError):
        stress_sizing.dd_zone(float("nan"))
    with pytest.raises(ValueError):
        stress_sizing.compute_stress_sizing(1000.0, 0.0)
    with pytest.raises(ValueError):
        stress_sizing.compute_stress_sizing(1000.0, 10.0, drawdown_pct=float("nan"))
    with pytest.raises(ValueError):
        stress_sizing.compute_stress_sizing(
            1000.0, 10.0, requested_contracts=-1
        )


def test_stress_cli_exit_0_20(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    json_out = tmp_path / "stress.json"
    code_ok = stress_sizing.main(
        ["--config", str(CONFIG_PATH), "--json-out", str(json_out)]
    )
    captured_ok = capsys.readouterr()
    assert code_ok == 0
    assert json_out.is_file()
    ok_data = json.loads(json_out.read_text(encoding="utf-8"))
    assert ok_data["zone"] == "Normal"
    assert ok_data["breach"] is False
    assert "\r" not in json_out.read_text(encoding="utf-8")
    assert "Normal" in captured_ok.out or "zone" in captured_ok.out

    code_20 = stress_sizing.main(
        ["--config", str(CONFIG_PATH), "--drawdown-pct", "12"]
    )
    captured_20 = capsys.readouterr()
    assert code_20 == 20
    assert "Halt" in captured_20.out or "HALT" in captured_20.out

    code_1 = stress_sizing.main(
        ["--config", str(CONFIG_PATH), "--loss-per-contract", "-5"]
    )
    captured_1 = capsys.readouterr()
    assert code_1 == 1
    assert captured_1.err.strip()
    assert "Traceback" not in captured_1.err


def test_stress_result_to_dict_rounding() -> None:
    result = stress_sizing.compute_stress_sizing(
        portfolio_value_usd=100000.0,
        loss_per_contract_usd=300.0,
        max_extreme_event_loss_pct=1.0,
        drawdown_pct=9.0,
    )
    data = stress_sizing.stress_result_to_dict(result)
    assert set(data) == {
        "zone",
        "sizing_factor",
        "cap_usd",
        "base_max_contracts",
        "allowed_contracts",
        "max_loss_pct",
        "breach",
        "breach_reasons",
    }
    assert data["zone"] == "Caution"
    assert data["sizing_factor"] == pytest.approx(round(3.0 / 7.0, 6))
    assert data["cap_usd"] == pytest.approx(1000.0)
    assert isinstance(data["breach_reasons"], list)
    json.dumps(data)


# --- T36.04 Dry-Run Overwrite/Protected --------------------------------


def test_dry_run_existing_out_dir_exit12(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    for existing_kind in ("dir", "file"):
        out_dir = tmp_path / f"existing_{existing_kind}"
        if existing_kind == "dir":
            out_dir.mkdir()
        else:
            out_dir.write_text("keep", encoding="utf-8")
        result = orchestrator_dry_run.run_dry_run(
            CONFIG_PATH, data_root, out_dir
        )
        assert result.exit_code == 12
        assert result.target_dir is None
        assert result.steps[-1]["step"] == 1
        assert result.steps[-1]["exit_code"] == 12
        if existing_kind == "file":
            assert out_dir.read_text(encoding="utf-8") == "keep"


@pytest.mark.parametrize("flag", ["--allow-run-overwrite", "--allow-overwrite"])
def test_dry_run_no_allow_overwrite_cli_flag(
    tmp_path: Path, flag: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        orchestrator_dry_run.main(
            [
                "--config",
                str(CONFIG_PATH),
                "--data-root",
                str(tmp_path / "data"),
                "--out-dir",
                str(tmp_path / "out"),
                flag,
            ]
        )
    assert exc_info.value.code == 2
    capsys.readouterr()


@pytest.mark.parametrize(
    "relative_or_absolute",
    [
        "rl_trader/runs/out",
        "rl_trader/reports/out",
        "runs/out",
        "raw_data/out",
        "prepared_data/out",
        "production_models/out",
        "runs/eval_3ways/_data/ml4t_tol2/out",
        "vol_pipeline_standalone/../runs/traversal_out",
    ],
)
def test_dry_run_protected_paths_exit12(
    tmp_path: Path, relative_or_absolute: str
) -> None:
    data_root = tmp_path / "data_root"
    data_root.mkdir(parents=True, exist_ok=True)
    out_dir = data_root / relative_or_absolute
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 12
    assert result.target_dir is None
    assert not out_dir.exists()


def test_dry_run_protected_absolute_path_exit12(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = data_root.resolve() / "runs" / "absolute_out"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 12
    assert result.target_dir is None
    assert not out_dir.exists()


def test_dry_run_does_not_write_on_early_error(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    (data_root / "raw_data" / "AAPL_5Min_tool.csv").unlink()
    out_dir = tmp_path / "out_early"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 10
    assert result.target_dir is None
    assert not out_dir.exists()


# --- T36.05 Core-Hash ----------------------------------------------------


def test_core_snapshot_deterministic_sorted(tmp_path: Path) -> None:
    core_root = tmp_path / "core"
    (core_root / "rl_trader").mkdir(parents=True)
    (core_root / "rl_trader" / "env.py").write_text("env\n", encoding="utf-8")
    (core_root / "rl_trader" / "train_rl.py").write_text(
        "train\n", encoding="utf-8"
    )
    (core_root / "rl_trader" / "eval_rl.py").write_text("eval\n", encoding="utf-8")

    first = orchestrator_dry_run.snapshot_core_files(core_root)
    second = orchestrator_dry_run.snapshot_core_files(core_root)
    assert first == second
    assert list(first) == sorted(first)
    assert set(first) == {
        "rl_trader/env.py",
        "rl_trader/train_rl.py",
        "rl_trader/eval_rl.py",
    }
    assert all(HEX64.match(value) for value in first.values())


def test_core_compare_same_ok() -> None:
    snapshot = {
        "rl_trader/env.py": "a" * 64,
        "rl_trader/eval_rl.py": "b" * 64,
        "rl_trader/train_rl.py": "c" * 64,
    }
    assert orchestrator_dry_run.compare_core_snapshots(snapshot, dict(snapshot)) == []


def test_core_drift_during_run_exit40(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_drift"
    pre = {
        "rl_trader/env.py": "a" * 64,
        "rl_trader/eval_rl.py": "b" * 64,
        "rl_trader/train_rl.py": "c" * 64,
    }
    post = dict(pre)
    post["rl_trader/env.py"] = "d" * 64
    calls = {"count": 0}

    def fake_snapshot(core_root: Path) -> dict[str, str]:
        calls["count"] += 1
        return dict(pre) if calls["count"] == 1 else dict(post)

    monkeypatch.setattr(orchestrator_dry_run, "snapshot_core_files", fake_snapshot)
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)

    assert result.exit_code == 40
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 6
    assert result.steps[-1]["exit_code"] == 40
    assert any("rl_trader/env.py" in error for error in result.errors)


def test_existing_modified_env_does_not_abort(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    env_path = data_root / "rl_trader" / "env.py"
    env_path.write_text("# extern veraendert vor dem Lauf\n", encoding="utf-8")
    out_dir = tmp_path / "out_env_modified"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)

    assert result.exit_code == 0, result.errors
    assert out_dir.is_dir()
    meta = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    assert "core_pre_dirty_note" in meta
    assert meta["core_pre_dirty_note"]
    report = (out_dir / "scenario_report.md").read_text(encoding="utf-8")
    assert str(meta["core_pre_dirty_note"]) in report


def test_core_missing_file_compare_deterministic(tmp_path: Path) -> None:
    core_root = tmp_path / "only_env"
    (core_root / "rl_trader").mkdir(parents=True)
    (core_root / "rl_trader" / "env.py").write_text("env\n", encoding="utf-8")
    snapshot = orchestrator_dry_run.snapshot_core_files(core_root)
    assert snapshot["rl_trader/env.py"] != "MISSING"
    assert snapshot["rl_trader/train_rl.py"] == "MISSING"
    assert snapshot["rl_trader/eval_rl.py"] == "MISSING"

    pre = {
        "rl_trader/env.py": "1" * 64,
        "rl_trader/eval_rl.py": "MISSING",
        "rl_trader/train_rl.py": "2" * 64,
    }
    post = {
        "rl_trader/env.py": "3" * 64,
        "rl_trader/eval_rl.py": "4" * 64,
        "rl_trader/train_rl.py": "2" * 64,
    }
    changed = orchestrator_dry_run.compare_core_snapshots(pre, post)
    assert changed == ["rl_trader/env.py", "rl_trader/eval_rl.py"]
    assert changed == sorted(changed)


# --- T36.06 Smoke/Bias/Pytest/Exit-Matrix/Determinismus ----------------


def test_smoke_fixtures_exist() -> None:
    expected = [
        SMOKE_DIR / "raw" / "AAPL_5Min_tool.csv",
        SMOKE_DIR / "signals.csv",
        SMOKE_DIR / "news.csv",
        SMOKE_DIR / "scenario_summary_single_ticker.csv",
        SMOKE_DIR / "scenario_summary_multi_ticker.csv",
    ]
    for path in expected:
        assert path.is_file(), path


def test_detect_single_ticker_bias_true() -> None:
    frame = pd.DataFrame(
        {
            "ticker": ["AAPL", "AAPL", "MSFT", "MSFT", "V"],
            "net_pnl_usd": [10.0, 5.0, -2.0, float("nan"), 0.0],
        }
    )
    assert orchestrator_dry_run.detect_single_ticker_bias(frame) is True


def test_detect_single_ticker_bias_false_multiple_tickers() -> None:
    frame = pd.DataFrame(
        {
            "ticker": ["AAPL", "MSFT"],
            "net_pnl_usd": [10.0, 5.0],
        }
    )
    assert orchestrator_dry_run.detect_single_ticker_bias(frame) is False


def test_detect_single_ticker_bias_false_zero_or_negative() -> None:
    zero = pd.DataFrame(
        {"ticker": ["AAPL", "MSFT"], "net_pnl_usd": [0.0, -5.0]}
    )
    negative = pd.DataFrame(
        {"ticker": ["AAPL", "MSFT"], "net_pnl_usd": [-10.0, -5.0]}
    )
    net_negative = pd.DataFrame(
        {"ticker": ["AAPL", "MSFT"], "net_pnl_usd": [10.0, -20.0]}
    )
    assert orchestrator_dry_run.detect_single_ticker_bias(zero) is False
    assert orchestrator_dry_run.detect_single_ticker_bias(negative) is False
    assert orchestrator_dry_run.detect_single_ticker_bias(net_negative) is False


def test_detect_single_ticker_bias_false_without_ticker_column() -> None:
    frame = pd.DataFrame({"net_pnl_usd": [10.0, 20.0]})
    assert orchestrator_dry_run.detect_single_ticker_bias(frame) is False
    empty = pd.DataFrame({"ticker": [], "net_pnl_usd": []})
    assert orchestrator_dry_run.detect_single_ticker_bias(empty) is False


def test_dry_run_scenario_summary_bias_exit50(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_bias"
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        scenario_summary=SCENARIO_SINGLE,
    )
    assert result.exit_code == 50
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 4
    assert result.steps[-1]["exit_code"] == 50


def test_dry_run_scenario_summary_multi_ticker_exit0(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_multi"
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        scenario_summary=SCENARIO_MULTI,
    )
    assert result.exit_code == 0, result.errors
    assert out_dir.is_dir()
    meta = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    assert meta["single_ticker_bias"] is False


def test_dry_run_without_scenario_summary_annotates_bias_not_exit50(
    tmp_path: Path,
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_no_scenario"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 0, result.errors
    meta = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    assert "single_ticker_bias" in meta
    assert isinstance(meta["single_ticker_bias"], bool)
    assert meta["single_ticker_bias"] is True


def test_dry_run_default_does_not_invoke_pytest(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_default_pytest"
    called = {"value": False}

    def forbidden_runner() -> int:
        called["value"] = True
        raise AssertionError("pytest_runner darf ohne --run-pytest nicht laufen")

    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        pytest_runner=forbidden_runner,
    )
    assert result.exit_code == 0, result.errors
    assert called["value"] is False


def test_dry_run_run_pytest_failure_exit30(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_pytest_fail"
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        run_pytest=True,
        pytest_runner=lambda: 1,
    )
    assert result.exit_code == 30
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 4
    assert result.steps[-1]["exit_code"] == 30


def test_dry_run_run_pytest_success_exit0(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_pytest_ok"
    called = {"value": False}

    def ok_runner() -> int:
        called["value"] = True
        return 0

    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        run_pytest=True,
        pytest_runner=ok_runner,
    )
    assert result.exit_code == 0, result.errors
    assert called["value"] is True
    assert out_dir.is_dir()


def _parse_png_phys_dpi(png_bytes: bytes) -> float:
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    index = png_bytes.find(b"pHYs")
    assert index != -1
    chunk = png_bytes[index + 4 : index + 13]
    x_ppm = int.from_bytes(chunk[0:4], "big")
    unit = chunk[8]
    assert unit == 1
    return x_ppm * 0.0254


def test_dry_run_happy_path_exit0_all_artifacts(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_happy"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)

    assert result.exit_code == 0, result.errors
    assert result.target_dir == out_dir
    assert out_dir.is_dir()
    expected_artifacts = {
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
        "scenario_comparison.png",
    }
    assert {path.name for path in out_dir.iterdir()} == expected_artifacts
    assert [step["step"] for step in result.steps] == [1, 2, 3, 4, 5, 6]
    assert all(step["exit_code"] == 0 for step in result.steps)

    summary_path = out_dir / "scenario_summary.csv"
    summary_text = summary_path.read_text(encoding="utf-8")
    assert "\r" not in summary_text
    summary = pd.read_csv(summary_path)
    contract = config_guard.load_scenario_contract(CONTRACT_PATH)
    summary_cfg = contract["columns"]["scenario_summary"]
    for key in summary_cfg["group_keys"]:
        assert key in summary.columns
    for metric in summary_cfg["metrics"]:
        assert metric in summary.columns
    for delta in summary_cfg["deltas"]:
        assert delta in summary.columns
    assert len(summary) > 0

    meta = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    for key in contract["meta_required_keys"]:
        assert key in meta
    assert meta["tool_version"] == __version__
    assert meta["exit_status"] == 0
    assert meta["config_hash"] == config_guard.compute_config_hash(_base_config())
    assert meta["counts"]["raw_files"] == 27
    assert meta["counts"]["ml4t_files"] == 27
    assert meta["counts"]["signals"] > 0
    assert meta["counts"]["news_events"] > 0
    assert meta["counts"]["summary_rows"] == len(summary)
    assert isinstance(meta["source_mix"], dict)
    assert len(meta["input_hashes"]) == 54
    input_paths = [entry["path"] for entry in meta["input_hashes"]]
    assert input_paths == sorted(input_paths)
    assert all(HEX64.match(entry["sha256"]) for entry in meta["input_hashes"])
    assert all(not Path(path).is_absolute() for path in input_paths)
    assert isinstance(meta["single_ticker_bias"], bool)
    assert meta["signal_origin"]

    report_text = (out_dir / "scenario_report.md").read_text(encoding="utf-8")
    assert "\r" not in report_text
    for heading in (
        "# Scenario Report",
        "## Meta",
        "## Source Mix",
        "## Summary",
        "## Bias/Findings",
        "## Determinismus/NaN-Politik",
    ):
        assert heading in report_text

    manifest = json.loads(
        (out_dir / "scenario_manifest.json").read_text(encoding="utf-8")
    )
    assert set(manifest) == {
        "manifest_version",
        "config_hash",
        "input_hashes",
        "artifacts",
        "tool_version",
    }
    assert manifest["manifest_version"] == "1.0"
    assert manifest["tool_version"] == __version__
    assert manifest["config_hash"] == meta["config_hash"]
    assert manifest["input_hashes"] == meta["input_hashes"]
    artifact_names = [entry["name"] for entry in manifest["artifacts"]]
    assert artifact_names == sorted(artifact_names)
    assert artifact_names == [
        "scenario_comparison.png",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_summary.csv",
    ]
    for entry in manifest["artifacts"]:
        artifact_path = out_dir / entry["name"]
        assert artifact_path.is_file()
        assert artifact_path.stat().st_size == entry["bytes"]
        assert data_inventory.sha256_file(artifact_path) == entry["sha256"]
    assert result.manifest == manifest

    png_path = out_dir / "scenario_comparison.png"
    png_bytes = png_path.read_bytes()
    assert len(png_bytes) > 5 * 1024
    dpi = _parse_png_phys_dpi(png_bytes)
    assert round(dpi) == 300

    for text_artifact in (
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
    ):
        content = (out_dir / text_artifact).read_text(encoding="utf-8")
        assert str(tmp_path) not in content
        assert str(data_root) not in content
        assert "\r" not in content


def test_dry_run_inventory_missing_exit10(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    (data_root / "raw_data" / "AAPL_5Min_tool.csv").unlink()
    out_dir = tmp_path / "out_inv10"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 10
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 2


def test_dry_run_inventory_invalid_exit11(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    path = (
        data_root
        / "runs"
        / "eval_3ways"
        / "_data"
        / "ml4t_tol2"
        / "AAPL_5Min_tool_prepared.csv"
    )
    frame = pd.read_csv(path)
    frame.loc[0, "feat_rsi"] = float("nan")
    frame.to_csv(path, index=False, lineterminator="\n")
    out_dir = tmp_path / "out_inv11"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_dir)
    assert result.exit_code == 11
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 2


def test_dry_run_config_invalid_exit1(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_cfg1"
    config = copy.deepcopy(_base_config())
    config["overwrite_existing_runs"] = True
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH, data_root, out_dir, config=config
    )
    assert result.exit_code == 1
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 1
    assert result.errors

    invalid_yaml = tmp_path / "config" / "invalid.yaml"
    invalid_yaml.parent.mkdir(parents=True, exist_ok=True)
    invalid_yaml.write_text("schema_version: [unclosed\n", encoding="utf-8")
    yaml_result = orchestrator_dry_run.run_dry_run(
        invalid_yaml, data_root, tmp_path / "out_cfg_yaml"
    )
    assert yaml_result.exit_code == 1
    assert not (tmp_path / "out_cfg_yaml").exists()


def test_dry_run_stress_breach_exit20(tmp_path: Path) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_stress20"
    config = copy.deepcopy(_base_config())
    config["stress"]["loss_per_contract_usd"] = 2000.0
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH, data_root, out_dir, config=config
    )
    assert result.exit_code == 20
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 3
    assert result.steps[-1]["exit_code"] == 20


def test_dry_run_two_runs_byte_identical_text_artifacts(
    tmp_path: Path,
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_one = tmp_path / "out_run_one"
    out_two = tmp_path / "out_run_two"
    first = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_one)
    second = orchestrator_dry_run.run_dry_run(CONFIG_PATH, data_root, out_two)
    assert first.exit_code == 0, first.errors
    assert second.exit_code == 0, second.errors

    for name in (
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
    ):
        assert (out_one / name).read_bytes() == (out_two / name).read_bytes(), name


def test_dry_run_cli_json_and_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    out_dir = tmp_path / "out_cli"
    code_ok = orchestrator_dry_run.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--data-root",
            str(data_root),
            "--out-dir",
            str(out_dir),
            "--json",
        ]
    )
    captured_ok = capsys.readouterr()
    assert code_ok == 0
    payload = json.loads(captured_ok.out)
    assert payload["exit_code"] == 0
    assert payload["steps"]
    assert str(tmp_path) not in captured_ok.out
    assert str(data_root) not in captured_ok.out

    code_20 = orchestrator_dry_run.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--data-root",
            str(data_root),
            "--out-dir",
            str(tmp_path / "out_cli_20"),
            "--drawdown-pct",
            "12",
            "--json",
        ]
    )
    captured_20 = capsys.readouterr()
    assert code_20 == 20
    payload_20 = json.loads(captured_20.out)
    assert payload_20["exit_code"] == 20
    assert str(tmp_path) not in captured_20.out


def test_real_data_root_readonly_optional(tmp_path: Path) -> None:
    real_root = Path("/content/prepareTraining")
    raw_dir = real_root / "raw_data"
    ml4t_dir = real_root / "runs" / "eval_3ways" / "_data" / "ml4t_tol2"
    if not (raw_dir.is_dir() and ml4t_dir.is_dir()):
        return
    before = _file_hash_map(real_root / "rl_trader")
    before.update(
        {
            f"raw_data/{path.name}": data_inventory.sha256_file(path)
            for path in raw_dir.glob("*.csv")
        }
    )
    before.update(
        {
            f"ml4t/{path.name}": data_inventory.sha256_file(path)
            for path in ml4t_dir.glob("*.csv")
        }
    )
    out_dir = tmp_path / "out_real_probe"
    result = orchestrator_dry_run.run_dry_run(CONFIG_PATH, real_root, out_dir)
    assert result.exit_code == 0, result.errors
    after = _file_hash_map(real_root / "rl_trader")
    after.update(
        {
            f"raw_data/{path.name}": data_inventory.sha256_file(path)
            for path in raw_dir.glob("*.csv")
        }
    )
    after.update(
        {
            f"ml4t/{path.name}": data_inventory.sha256_file(path)
            for path in ml4t_dir.glob("*.csv")
        }
    )
    assert before == after
    meta = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    assert meta["counts"]["raw_files"] == 27
    assert meta["counts"]["ml4t_files"] == 27


# --- Regressionstests Reviewer-Befunde M2/M3/M5 -----------------------------


@pytest.mark.parametrize(
    "field",
    [
        "raw_data_dir",
        "ml4t_source_dir",
        "core_root",
        "artifacts_dir",
        "cache_dir",
    ],
)
def test_config_windows_drive_path_rejected_all_fields(
    tmp_path: Path, field: str, capsys: pytest.CaptureFixture[str]
) -> None:
    def mutate(cfg: dict) -> None:
        cfg["paths"][field] = "C:/tmp/data"

    result = _validate_mutated(tmp_path, mutate)
    assert not result.ok
    assert any(field in error or "paths" in error for error in result.errors)

    config = copy.deepcopy(_base_config())
    config["paths"][field] = "C:/tmp/data"
    schema = config_guard.load_schema(SCHEMA_PATH)
    schema_only = config_guard.validate_config(config, schema)
    assert not schema_only.ok

    config_path = _write_config(tmp_path, config)
    exit_code = config_guard.main(
        [
            "--config",
            str(config_path),
            "--schema",
            str(SCHEMA_PATH),
            "--contract",
            str(CONTRACT_PATH),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.err.strip()
    capsys.readouterr()


def test_data_inventory_cli_protected_manifest_out_exit12(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_root = tmp_path / "data_root"
    data_root.mkdir()
    protected = data_root / "raw_data" / "manifest.json"
    exit_code = data_inventory.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--data-root",
            str(data_root),
            "--manifest-out",
            str(protected),
        ]
    )
    assert exit_code == 12
    assert not protected.exists()
    capsys.readouterr()

    with pytest.raises(config_guard.WritableTargetError) as exc:
        data_inventory.write_manifest({"files": []}, protected, core_root=data_root)
    assert exc.value.exit_code == 12
    assert not protected.exists()

    core_file = data_root / "rl_trader" / "env.py"
    core_file.parent.mkdir(parents=True, exist_ok=True)
    core_file.write_text("# unchanged\n", encoding="utf-8")
    exit_core = data_inventory.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--data-root",
            str(data_root),
            "--manifest-out",
            str(core_file),
        ]
    )
    assert exit_core == 12
    assert core_file.read_text(encoding="utf-8") == "# unchanged\n"
    capsys.readouterr()


def test_stress_sizing_cli_protected_json_out_exit12(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    protected = tmp_path / "raw_data" / "stress.json"
    exit_code = stress_sizing.main(
        [
            "--config",
            str(CONFIG_PATH),
            "--json-out",
            "raw_data/stress.json",
        ]
    )
    assert exit_code == 12
    assert not protected.exists()
    capsys.readouterr()


@pytest.mark.parametrize(
    "missing_column",
    ["max_dd_pct", "ko_rate_delta_vs_raw", "win_rate"],
)
def test_dry_run_scenario_summary_missing_contract_column_exit30(
    tmp_path: Path, missing_column: str
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    frame = pd.read_csv(SCENARIO_MULTI).drop(columns=[missing_column])
    summary_path = tmp_path / f"summary_missing_{missing_column}.csv"
    frame.to_csv(summary_path, index=False, lineterminator="\n")
    out_dir = tmp_path / f"out_missing_{missing_column}"
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        scenario_summary=summary_path,
    )
    assert result.exit_code == 30
    assert result.target_dir is None
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 4
    assert result.steps[-1]["exit_code"] == 30


def test_dry_run_scenario_summary_non_numeric_metric_exit30(
    tmp_path: Path,
) -> None:
    data_root = _make_synthetic_data_root(tmp_path)
    frame = pd.read_csv(SCENARIO_MULTI)
    frame["win_rate"] = frame["win_rate"].astype(object)
    frame.loc[0, "win_rate"] = "not-a-number"
    summary_path = tmp_path / "summary_bad_numeric.csv"
    frame.to_csv(summary_path, index=False, lineterminator="\n")
    out_dir = tmp_path / "out_bad_numeric"
    result = orchestrator_dry_run.run_dry_run(
        CONFIG_PATH,
        data_root,
        out_dir,
        scenario_summary=summary_path,
    )
    assert result.exit_code == 30
    assert not out_dir.exists()
    assert result.steps[-1]["step"] == 4
