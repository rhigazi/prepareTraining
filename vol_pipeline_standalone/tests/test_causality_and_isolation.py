from __future__ import annotations

import ast
import csv
import re
import sys
import tomllib
from pathlib import Path

import pandas as pd
import pytest

from vol_pipeline import (
    __version__,
    config_guard,
    demo_signals,
    news_ab_replay,
    orchestrator_dry_run,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
TESTS_ROOT = PROJECT_ROOT / "tests"

ALLOWED_THIRD_PARTY = {
    "pandas",
    "numpy",
    "yaml",
    "jsonschema",
    "matplotlib",
    "QuantLib",
    "pytest",
}
ALLOWED_OWN = {"vol_pipeline"}

FORBIDDEN_ALT_ROOTS = {
    "rl_trader",
    "preparetraining",
    "tools",
    "production_common",
    "predict_production",
    "ml4t_features",
    "fib_features",
    "extremes_tool",
    "retrain_production",
    "build_production_bundles",
    "auto_optimize_extremes",
    "annotate_extremes",
    "train_sma5_model",
    "prepare_sma5_data",
    "run_eval_3ways",
}


def _py_files() -> list[Path]:
    files = sorted(SRC_ROOT.rglob("*.py")) + sorted(TESTS_ROOT.rglob("*.py"))
    assert files, "keine Python-Dateien unter src/ und tests/ gefunden"
    return files


def _parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _imports(tree: ast.AST) -> list[tuple[str, ast.AST]]:
    entries: list[tuple[str, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                entries.append((alias.name.split(".")[0], node))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            module = node.module or ""
            entries.append((module.split(".")[0], node))
    return entries


def _guarded_google_colab_imports(tree: ast.AST) -> set[int]:
    """Erlaubt ausschliesslich den optionalen, in try/except gekapselten Colab-Import."""
    allowed: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for statement in node.body:
            for child in ast.walk(statement):
                if isinstance(child, ast.ImportFrom):
                    if (child.module or "") == "google.colab":
                        allowed.add(id(child))
                elif isinstance(child, ast.Import):
                    for alias in child.names:
                        if alias.name == "google.colab":
                            allowed.add(id(child))
    return allowed


def _is_forbidden_alt_root(root: str) -> bool:
    normalized = root.lower()
    return normalized in FORBIDDEN_ALT_ROOTS or normalized.startswith("run_")


def test_ast_no_forbidden_alt_imports() -> None:
    problems: list[str] = []
    for path in _py_files():
        tree = _parse(path)
        for root, node in _imports(tree):
            if _is_forbidden_alt_root(root):
                rel = path.relative_to(PROJECT_ROOT)
                problems.append(f"{rel}:{node.lineno}: verbotener Import '{root}'")
    assert not problems, "\n".join(problems)


def test_ast_only_allowed_third_party_imports() -> None:
    allowed_stdlib = set(sys.stdlib_module_names) | {"__future__"}
    problems: list[str] = []
    scanned_src = set()

    for path in _py_files():
        is_src = path.is_relative_to(SRC_ROOT)
        if is_src:
            scanned_src.add(path.relative_to(SRC_ROOT).as_posix())
        tree = _parse(path)
        guarded_colab = _guarded_google_colab_imports(tree)
        for root, node in _imports(tree):
            if root in allowed_stdlib or root in ALLOWED_OWN:
                continue
            if root == "google" and id(node) in guarded_colab:
                continue
            if root in ALLOWED_THIRD_PARTY:
                if is_src and root == "pytest":
                    rel = path.relative_to(PROJECT_ROOT)
                    problems.append(
                        f"{rel}:{node.lineno}: pytest ist im Produktivcode unzulässig"
                    )
                continue
            rel = path.relative_to(PROJECT_ROOT)
            problems.append(f"{rel}:{node.lineno}: nicht erlaubter Import '{root}'")

    assert not problems, "\n".join(problems)
    assert "vol_pipeline/config_guard.py" in scanned_src
    assert "vol_pipeline/__init__.py" in scanned_src


def _is_sys_path(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "path"
        and isinstance(node.value, ast.Name)
        and node.value.id == "sys"
    )


def test_ast_no_dynamic_import_or_sys_path_manipulation() -> None:
    problems: list[str] = []
    for path in _py_files():
        tree = _parse(path)
        rel = path.relative_to(PROJECT_ROOT)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "importlib" or alias.name.startswith(
                        "importlib."
                    ):
                        problems.append(
                            f"{rel}:{node.lineno}: importlib-Import unzulässig"
                        )
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module == "importlib" or module.startswith("importlib."):
                    problems.append(
                        f"{rel}:{node.lineno}: importlib-Import unzulässig"
                    )
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id == "__import__":
                    problems.append(
                        f"{rel}:{node.lineno}: dynamischer __import__ unzulässig"
                    )
                elif isinstance(func, ast.Attribute):
                    if func.attr in {"__import__", "import_module"}:
                        problems.append(
                            f"{rel}:{node.lineno}: dynamischer Import unzulässig"
                        )
                    if func.attr in {"insert", "append", "extend"} and (
                        _is_sys_path(func.value)
                    ):
                        problems.append(
                            f"{rel}:{node.lineno}: sys.path-Manipulation unzulässig"
                        )
            elif isinstance(node, (ast.Assign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if _is_sys_path(target):
                        problems.append(
                            f"{rel}:{node.lineno}: sys.path-Manipulation unzulässig"
                        )
                    if isinstance(target, ast.Subscript) and _is_sys_path(
                        target.value
                    ):
                        problems.append(
                            f"{rel}:{node.lineno}: sys.path-Manipulation unzulässig"
                        )
            elif isinstance(node, ast.Delete):
                for target in node.targets:
                    if _is_sys_path(target) or (
                        isinstance(target, ast.Subscript)
                        and _is_sys_path(target.value)
                    ):
                        problems.append(
                            f"{rel}:{node.lineno}: sys.path-Manipulation unzulässig"
                        )
    assert not problems, "\n".join(problems)


def test_pyproject_pythonpath_and_dependencies() -> None:
    pyproject_path = PROJECT_ROOT / "pyproject.toml"
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

    pytest_options = data["tool"]["pytest"]["ini_options"]
    assert pytest_options["pythonpath"] == ["src"]
    assert pytest_options["testpaths"] == ["tests"]

    project = data.get("project", {})
    dependencies = list(project.get("dependencies", []))
    optional_dependencies = [
        dep
        for values in project.get("optional-dependencies", {}).values()
        for dep in values
    ]

    allowed = {
        "pandas",
        "numpy",
        "pyyaml",
        "jsonschema",
        "matplotlib",
        "quantlib",
        "pytest",
    }
    for dep in dependencies + optional_dependencies:
        name = re.split(r"[<>=!~\[;\s]", dep.strip(), maxsplit=1)[0].lower()
        assert name in allowed, f"unerlaubte Abhängigkeit: {dep}"
    quantlib_deps = [
        dep.strip()
        for dep in dependencies
        if re.split(r"[<>=!~\[;\s]", dep.strip(), maxsplit=1)[0].lower() == "quantlib"
    ]
    assert quantlib_deps == ["QuantLib==1.44.1"]

    assert project.get("version") in (None, __version__)
    if "version" not in project:
        assert "version" in project.get("dynamic", [])
    assert __version__ == "0.1.0"


def test_protected_path_guard_unit(tmp_path: Path) -> None:
    core_root = tmp_path / "core"
    (core_root / "rl_trader").mkdir(parents=True)

    protected = [
        core_root / "rl_trader" / "runs",
        core_root / "rl_trader" / "runs" / "eval" / "file.csv",
        core_root / "rl_trader" / "reports" / "report.png",
        core_root / "runs",
        core_root / "runs" / "a36" / "artifact.json",
        core_root / "raw_data" / "AAPL_5Min_tool.csv",
        core_root / "prepared_data" / "AAPL.csv",
        core_root / "production_models" / "model.pt",
    ]
    for target in protected:
        assert config_guard.is_protected_path(target, core_root), target

    not_protected = [
        core_root,
        core_root / "vol_pipeline_standalone" / "artifacts",
        core_root / "rl_trader" / "env.py",
        core_root / "runs_other" / "file.csv",
        core_root / "other" / "runs" / "file.csv",
    ]
    for target in not_protected:
        assert not config_guard.is_protected_path(target, core_root), target

    traversal = core_root / "vol_pipeline_standalone" / ".." / "runs" / "x"
    assert config_guard.is_protected_path(traversal, core_root)

    custom_ml4t = core_root / "custom_ml4t"
    assert not config_guard.is_protected_path(custom_ml4t / "f.csv", core_root)
    assert config_guard.is_protected_path(
        custom_ml4t / "f.csv", core_root, extra_protected=[custom_ml4t]
    )


def _subprocess_git_calls(tree: ast.AST) -> list[int]:
    hits: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute):
            continue
        if func.attr not in {"run", "call", "check_call", "check_output", "Popen"}:
            continue
        for arg in ast.walk(node):
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                parts = arg.value.strip().split()
                if parts and parts[0] == "git":
                    hits.append(node.lineno)
                    break
    return hits


def test_no_git_diff_head_usage_in_core_guard() -> None:
    problems: list[str] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(PROJECT_ROOT)
        if re.search(r"\bgit\s+diff\b", text, re.IGNORECASE):
            problems.append(f"{rel}: 'git diff' im Quellcode verboten")
        tree = _parse(path)
        for lineno in _subprocess_git_calls(tree):
            problems.append(f"{rel}:{lineno}: subprocess git-Aufruf verboten")
    assert not problems, "\n".join(problems)


# --- T36.10 Kausalität / Zukunftsinvarianz ----------------------------------


def _causality_enriched(
    signals: pd.DataFrame, news: pd.DataFrame | None
) -> pd.DataFrame:
    return news_ab_replay.enrich_signals(
        signals, news, max_lookback_minutes=240, direction="backward"
    )


def _signals_frame(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    return frame


def _news_frame(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    return frame


def test_future_manipulation_does_not_change_past_enrichment() -> None:
    t0 = pd.Timestamp("2026-07-30T14:00:00Z")
    past_signals = [
        {"timestamp": "2026-07-30T13:00:00Z", "ticker": "AAPL", "signal": 1},
        {"timestamp": "2026-07-30T13:30:00Z", "ticker": "MSFT", "signal": -1},
    ]
    future_signals_base = [
        {"timestamp": "2026-07-30T15:00:00Z", "ticker": "AAPL", "signal": 1},
        {"timestamp": "2026-07-30T15:30:00Z", "ticker": "MSFT", "signal": 1},
    ]
    future_signals_manipulated = [
        {"timestamp": "2026-07-30T15:00:00Z", "ticker": "AAPL", "signal": -1},
        {"timestamp": "2026-07-30T15:30:00Z", "ticker": "MSFT", "signal": -1},
        {"timestamp": "2026-07-30T16:00:00Z", "ticker": "AAPL", "signal": 1},
    ]
    past_news = [
        {
            "timestamp": "2026-07-30T12:50:00Z",
            "ticker": "AAPL",
            "direction": 1,
            "source": "manual_csv",
        },
        {
            "timestamp": "2026-07-30T13:20:00Z",
            "ticker": "MSFT",
            "direction": 0,
            "source": "sec_earnings",
        },
    ]
    future_news_base = [
        {
            "timestamp": "2026-07-30T15:10:00Z",
            "ticker": "AAPL",
            "direction": 1,
            "source": "manual_csv",
        },
        {
            "timestamp": "2026-07-30T16:00:00Z",
            "ticker": "MSFT",
            "direction": 1,
            "source": "alphavantage_news",
        },
    ]
    future_news_manipulated = [
        {
            "timestamp": "2026-07-30T14:05:00Z",
            "ticker": "MSFT",
            "direction": 1,
            "source": "manual_csv",
        },
        {
            "timestamp": "2026-07-30T14:10:00Z",
            "ticker": "AAPL",
            "direction": -1,
            "source": "alphavantage_news",
        },
        {
            "timestamp": "2026-07-31T10:00:00Z",
            "ticker": "AAPL",
            "direction": 1,
            "source": "manual_csv",
        },
    ]

    base = _causality_enriched(
        _signals_frame(past_signals + future_signals_base),
        _news_frame(past_news + future_news_base),
    )
    manipulated = _causality_enriched(
        _signals_frame(past_signals + future_signals_manipulated),
        _news_frame(past_news + future_news_manipulated),
    )

    base_past = base[base["timestamp"] <= t0].sort_values(
        ["timestamp", "ticker"], kind="mergesort"
    ).reset_index(drop=True)
    manipulated_past = manipulated[manipulated["timestamp"] <= t0].sort_values(
        ["timestamp", "ticker"], kind="mergesort"
    ).reset_index(drop=True)
    columns = [
        "timestamp",
        "ticker",
        "signal",
        "context_direction",
        "context_source",
        "news_timestamp",
    ]
    pd.testing.assert_frame_equal(
        base_past[columns], manipulated_past[columns]
    )
    base_cohorts = news_ab_replay.cohort_label(
        base_past["signal"], base_past["context_direction"]
    ).tolist()
    manipulated_cohorts = news_ab_replay.cohort_label(
        manipulated_past["signal"], manipulated_past["context_direction"]
    ).tolist()
    assert base_cohorts == manipulated_cohorts


def _write_signals_and_news(
    tmp_path: Path,
    signals_rows: list[list[str]],
    news_rows: list[list[str]],
) -> tuple[Path, Path]:
    signals_path = tmp_path / "signals.csv"
    news_path = tmp_path / "news.csv"
    with signals_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["timestamp", "ticker", "signal", "split", "win", "net_pnl_usd"]
        )
        writer.writerows(signals_rows)
    with news_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["timestamp", "ticker", "direction", "source"])
        writer.writerows(news_rows)
    return signals_path, news_path


def test_future_manipulation_does_not_change_prefix_summary(
    tmp_path: Path,
) -> None:
    config = {"stress": {"portfolio_value_usd": 100000.0}}
    train_rows = [
        ["2026-07-30T13:00:00Z", "AAPL", "1", "train", "1", "100.0"],
        ["2026-07-30T13:30:00Z", "MSFT", "-1", "train", "0", "-50.0"],
    ]
    future_rows_a = [
        ["2026-07-31T15:00:00Z", "AAPL", "1", "test", "1", "999.0"],
    ]
    future_rows_b = [
        ["2026-07-31T15:00:00Z", "AAPL", "-1", "test", "0", "-999.0"],
        ["2026-07-31T16:00:00Z", "MSFT", "1", "test", "1", "500.0"],
    ]
    past_news = [
        ["2026-07-30T12:50:00Z", "AAPL", "1", "manual_csv"],
        ["2026-07-30T13:20:00Z", "MSFT", "0", "sec_earnings"],
    ]
    future_news_a = [
        ["2026-07-31T14:50:00Z", "AAPL", "1", "manual_csv"],
    ]
    future_news_b = [
        ["2026-07-31T14:50:00Z", "AAPL", "-1", "alphavantage_news"],
        ["2026-07-31T15:30:00Z", "MSFT", "1", "manual_csv"],
    ]

    prefix_dir = tmp_path / "prefix"
    full_dir = tmp_path / "full"
    prefix_dir.mkdir()
    full_dir.mkdir()
    prefix_signals, prefix_news = _write_signals_and_news(
        prefix_dir, train_rows, past_news
    )
    full_signals, full_news = _write_signals_and_news(
        full_dir, train_rows + future_rows_a, past_news + future_news_a
    )
    manipulated_signals, manipulated_news = _write_signals_and_news(
        tmp_path, train_rows + future_rows_b, past_news + future_news_b
    )

    prefix_summary, _ = news_ab_replay.replay(
        prefix_signals, prefix_news, config=config, by_ticker=True
    )
    full_summary, _ = news_ab_replay.replay(
        full_signals, full_news, config=config, by_ticker=True
    )
    manipulated_summary, _ = news_ab_replay.replay(
        manipulated_signals,
        manipulated_news,
        config=config,
        by_ticker=True,
    )

    prefix_train = prefix_summary[
        prefix_summary["split"] == "train"
    ].sort_values(["cohort", "context_source", "ticker"], kind="mergesort")
    full_train = full_summary[
        full_summary["split"] == "train"
    ].sort_values(["cohort", "context_source", "ticker"], kind="mergesort")
    manipulated_train = manipulated_summary[
        manipulated_summary["split"] == "train"
    ].sort_values(["cohort", "context_source", "ticker"], kind="mergesort")

    pd.testing.assert_frame_equal(
        prefix_train.reset_index(drop=True),
        full_train.reset_index(drop=True),
    )
    pd.testing.assert_frame_equal(
        prefix_train.reset_index(drop=True),
        manipulated_train.reset_index(drop=True),
    )


def test_no_bfill_or_fillna_across_time() -> None:
    source = (PROJECT_ROOT / "src" / "vol_pipeline" / "news_ab_replay.py").read_text(
        encoding="utf-8"
    )
    assert not re.search(r"\b(bfill|ffill|backfill|fillna)\b", source, re.I)

    signals = _signals_frame(
        [{"timestamp": "2026-07-30T16:00:00Z", "ticker": "AAPL", "signal": 1}]
    )
    news = _news_frame(
        [
            {
                "timestamp": "2026-07-30T10:00:00Z",
                "ticker": "AAPL",
                "direction": 1,
                "source": "manual_csv",
            },
            {
                "timestamp": "2026-07-30T17:00:00Z",
                "ticker": "AAPL",
                "direction": -1,
                "source": "manual_csv",
            },
        ]
    )
    enriched = _causality_enriched(signals, news)
    row = enriched.iloc[0]
    assert pd.isna(row["news_timestamp"])
    assert row["context_source"] == "session_proxy"
    assert row["context_direction"] == 1


def test_merge_direction_only_backward() -> None:
    signals = _signals_frame(
        [{"timestamp": "2026-07-30T14:00:00Z", "ticker": "AAPL", "signal": 1}]
    )
    future_only = _news_frame(
        [
            {
                "timestamp": "2026-07-30T15:00:00Z",
                "ticker": "AAPL",
                "direction": 1,
                "source": "manual_csv",
            }
        ]
    )
    enriched_future = _causality_enriched(signals, future_only)
    assert pd.isna(enriched_future.iloc[0]["news_timestamp"])
    assert enriched_future.iloc[0]["context_source"] == "session_proxy"

    earlier = _news_frame(
        [
            {
                "timestamp": "2026-07-30T13:00:00Z",
                "ticker": "AAPL",
                "direction": -1,
                "source": "sec_earnings",
            }
        ]
    )
    enriched_earlier = _causality_enriched(signals, earlier)
    assert enriched_earlier.iloc[0]["context_source"] == "sec_earnings"
    assert enriched_earlier.iloc[0]["context_direction"] == -1

    with pytest.raises(ValueError):
        news_ab_replay.enrich_signals(
            signals, earlier, direction="forward"
        )


def test_lookahead_quality_available_at_violation_rejected_exit13(
    tmp_path: Path,
) -> None:
    signals_path = tmp_path / "signals.csv"
    with signals_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["timestamp", "ticker", "signal"])
        writer.writerow(["2026-07-30T14:00:00Z", "AAPL", "1"])
    news_path = tmp_path / "news.csv"
    with news_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["timestamp", "ticker", "direction", "available_at"])
        writer.writerow(
            ["2026-07-30T13:00:00Z", "AAPL", "1", "2026-07-30T13:30:00Z"]
        )

    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.replay(
            signals_path,
            news_path,
            config={"stress": {"portfolio_value_usd": 100000.0}},
        )
    assert exc.value.exit_code == 13


def test_signals_unsorted_input_sorted_no_lookahead(tmp_path: Path) -> None:
    signals_path = tmp_path / "signals_unsorted.csv"
    with signals_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["timestamp", "ticker", "signal"])
        writer.writerow(["2026-07-30T14:30:00Z", "AAPL", "-1"])
        writer.writerow(["2026-07-30T13:00:00Z", "AAPL", "1"])
        writer.writerow(["2026-07-30T14:15:00Z", "MSFT", "1"])

    frame, _ = news_ab_replay.load_signals(signals_path)
    timestamps = frame["timestamp"].tolist()
    assert timestamps == sorted(timestamps)
    assert frame["ticker"].tolist() == ["AAPL", "MSFT", "AAPL"]

    news = _news_frame(
        [
            {
                "timestamp": "2026-07-30T14:10:00Z",
                "ticker": "AAPL",
                "direction": 1,
                "source": "manual_csv",
            }
        ]
    )
    enriched = news_ab_replay.enrich_signals(frame, news, direction="backward")
    assert enriched["timestamp"].tolist() == sorted(enriched["timestamp"].tolist())
    hit_rows = enriched[enriched["news_timestamp"].notna()]
    assert (hit_rows["news_timestamp"] <= hit_rows["timestamp"]).all()
    assert hit_rows["timestamp"].tolist() == [
        pd.Timestamp("2026-07-30T14:30:00Z")
    ]


def _write_demo_raw(path: Path, rows: int) -> None:
    timestamps = pd.date_range(
        "2026-07-30 09:30:00", periods=rows, freq="min"
    )
    prices = []
    for index in range(rows):
        if index < 15:
            price = 100.0
        elif index < 35:
            price = 100.0 - float(index - 14)
        else:
            price = 80.0 + float(index - 34)
        prices.append(price)
    frame = pd.DataFrame(
        {
            "t": [ts.strftime("%Y-%m-%d %H:%M:%S") for ts in timestamps],
            "o": prices,
            "h": [value + 0.2 for value in prices],
            "l": [value - 0.2 for value in prices],
            "c": prices,
        }
    )
    frame.to_csv(path, index=False, lineterminator="\n")


def test_demo_signals_future_row_change_does_not_change_past_signals(
    tmp_path: Path,
) -> None:
    base_raw = tmp_path / "raw_base.csv"
    _write_demo_raw(base_raw, 45)

    extended_raw = tmp_path / "raw_extended.csv"
    _write_demo_raw(extended_raw, 45)
    future_timestamps = pd.date_range(
        "2026-07-30 10:15:00", periods=15, freq="min"
    )
    future_prices = [50.0, 150.0] * 7 + [90.0]
    future_frame = pd.DataFrame(
        {
            "t": [ts.strftime("%Y-%m-%d %H:%M:%S") for ts in future_timestamps],
            "o": future_prices,
            "h": [value + 1.0 for value in future_prices],
            "l": [value - 1.0 for value in future_prices],
            "c": future_prices,
        }
    )
    original = pd.read_csv(extended_raw)
    pd.concat([original, future_frame], ignore_index=True).to_csv(
        extended_raw, index=False, lineterminator="\n"
    )

    base_signals = demo_signals.generate_demo_signals(
        base_raw, ticker="AAPL", timeframe="5Min", fast=5, slow=10
    )
    extended_signals = demo_signals.generate_demo_signals(
        extended_raw, ticker="AAPL", timeframe="5Min", fast=5, slow=10
    )
    cutoff = "2026-07-30T10:14:00Z"
    base_past = base_signals[
        base_signals["timestamp"] <= cutoff
    ].reset_index(drop=True)
    extended_past = extended_signals[
        extended_signals["timestamp"] <= cutoff
    ].reset_index(drop=True)
    assert len(base_past) >= 1
    pd.testing.assert_frame_equal(base_past, extended_past)


def _write_synthetic_tree(data_root: Path) -> None:
    config = config_guard.load_yaml(
        PROJECT_ROOT / "config" / "orchestrator_config.yaml"
    )
    raw_dir = data_root / "raw_data"
    ml4t_dir = data_root / "runs" / "eval_3ways" / "_data" / "ml4t_tol2"
    raw_dir.mkdir(parents=True)
    ml4t_dir.mkdir(parents=True)
    features = list(config["ml4t"]["feature_columns"])
    times = ["2026-07-30 09:30:00", "2026-07-30 09:31:00"]
    for ticker in config["tickers"]:
        for timeframe in config["timeframes"]:
            raw = pd.DataFrame(
                {
                    "t": times,
                    "o": [100.0, 100.5],
                    "h": [101.0, 101.5],
                    "l": [99.0, 99.5],
                }
            )
            raw.to_csv(
                raw_dir / f"{ticker}_{timeframe}_tool.csv",
                index=False,
                lineterminator="\n",
            )
            ml4t = pd.DataFrame(
                {
                    "t": times,
                    "meta_t": times,
                    "meta_ticker": [ticker] * 2,
                    "meta_timeframe": [timeframe] * 2,
                }
            )
            for index, feature in enumerate(features):
                ml4t[feature] = [float(index + 1), float(index + 2)]
            ml4t.to_csv(
                ml4t_dir / f"{ticker}_{timeframe}_tool_prepared.csv",
                index=False,
                lineterminator="\n",
            )
    core_dir = data_root / "rl_trader"
    core_dir.mkdir(parents=True)
    for name in ("env.py", "train_rl.py", "eval_rl.py"):
        (core_dir / name).write_text("# core\n", encoding="utf-8")


def _tree_snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_no_writes_outside_out_dir_and_cache(tmp_path: Path) -> None:
    data_root = tmp_path / "data_root"
    _write_synthetic_tree(data_root)
    before_data = _tree_snapshot(data_root)
    before_tmp = _tree_snapshot(tmp_path)
    out_dir = tmp_path / "out_run"

    result = orchestrator_dry_run.run_dry_run(
        PROJECT_ROOT / "config" / "orchestrator_config.yaml",
        data_root,
        out_dir,
    )

    assert result.exit_code == 0, result.errors
    assert out_dir.is_dir()
    assert _tree_snapshot(data_root) == before_data
    after_tmp = _tree_snapshot(tmp_path)
    new_files = set(after_tmp) - set(before_tmp)
    assert new_files
    assert all(
        name.startswith("out_run/") for name in new_files
    ), sorted(new_files)


# --- Regressionstest M3: zentraler Schreibziel-Guard ------------------------


def test_assert_writable_target_guard(tmp_path: Path) -> None:
    core_root = tmp_path / "core"
    core_root.mkdir()
    allowed = core_root / "vol_pipeline_standalone" / "artifacts" / "out.json"
    assert config_guard.assert_writable_target(allowed, core_root) == allowed

    protected = [
        core_root / "rl_trader" / "runs" / "x.json",
        core_root / "rl_trader" / "reports" / "x.png",
        core_root / "runs" / "x.json",
        core_root / "raw_data" / "x.csv",
        core_root / "prepared_data" / "x.csv",
        core_root / "production_models" / "x.pt",
        core_root / "rl_trader" / "env.py",
        core_root / "vol_pipeline_standalone" / ".." / "runs" / "x.json",
        tmp_path / "other" / "raw_data" / "x.csv",
    ]
    for target in protected:
        with pytest.raises(config_guard.WritableTargetError) as exc:
            config_guard.assert_writable_target(target, core_root)
        assert exc.value.exit_code == 12

    custom = core_root / "custom_ml4t"
    assert config_guard.assert_writable_target(
        core_root / "ok" / "x.json", core_root, extra_protected=[custom]
    )
    with pytest.raises(config_guard.WritableTargetError):
        config_guard.assert_writable_target(
            custom / "x.csv", core_root, extra_protected=[custom]
        )
