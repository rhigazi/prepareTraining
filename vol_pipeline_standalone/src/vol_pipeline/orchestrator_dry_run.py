"""Deterministischer 6-Schritt-Dry-Run-Orchestrator mit strikten Exit-Codes."""

from __future__ import annotations

import argparse
import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from vol_pipeline import (
    config_guard,
    data_inventory,
    demo_signals,
    news_ab_replay,
    reporting,
    stress_sizing,
)

CORE_FILE_RELPATHS = (
    "rl_trader/env.py",
    "rl_trader/train_rl.py",
    "rl_trader/eval_rl.py",
)

STEP_NAMES = {
    1: "config_and_protection",
    2: "inventory_and_causality",
    3: "stress_and_circuit_breaker",
    4: "smoke_replay_and_bias",
    5: "hybrid_replay_and_reporting",
    6: "core_post_hash_and_finalize",
}


@dataclass
class DryRunResult:
    exit_code: int
    target_dir: Path | None
    steps: list[dict]
    manifest: dict | None
    errors: list[str]


class _DryRunFailure(Exception):
    def __init__(self, exit_code: int, errors: list[str]):
        super().__init__("; ".join(errors))
        self.exit_code = exit_code
        self.errors = [str(error) for error in errors]


def snapshot_core_files(core_root: Path) -> dict[str, str]:
    root = Path(core_root)
    snapshot: dict[str, str] = {}
    for relative in sorted(CORE_FILE_RELPATHS):
        path = root / relative
        if path.is_file():
            snapshot[relative] = data_inventory.sha256_file(path)
        else:
            snapshot[relative] = "MISSING"
    return snapshot


def compare_core_snapshots(
    pre: dict[str, str], post: dict[str, str]
) -> list[str]:
    changed: list[str] = []
    for path in sorted(set(pre) | set(post)):
        if pre.get(path) != post.get(path):
            changed.append(path)
    return changed


def detect_single_ticker_bias(summary_df: pd.DataFrame) -> bool:
    if not isinstance(summary_df, pd.DataFrame):
        return False
    if "ticker" not in summary_df.columns or "net_pnl_usd" not in summary_df.columns:
        return False
    frame = summary_df[["ticker", "net_pnl_usd"]].dropna(subset=["ticker"])
    if frame.empty:
        return False
    frame = frame.copy()
    frame["net_pnl_usd"] = pd.to_numeric(frame["net_pnl_usd"], errors="coerce")
    frame = frame.dropna(subset=["net_pnl_usd"])
    if frame.empty:
        return False
    sums = frame.groupby("ticker", sort=True)["net_pnl_usd"].sum(min_count=1).dropna()
    if sums.empty:
        return False
    total = float(sums.sum())
    positive = sums[sums > 0]
    return bool(total > 0.0 and len(positive) == 1)


def _core_dirty_note(snapshot: dict[str, str]) -> str:
    missing = sorted(path for path, value in snapshot.items() if value == "MISSING")
    if missing:
        return (
            "pre-existing state recorded; missing core files: " + ", ".join(missing)
        )
    return (
        "pre-existing modifications are not penalized; core drift is evaluated "
        "via pre/post SHA-256 only"
    )


def _step_entry(step: int, exit_code: int) -> dict:
    return {
        "step": step,
        "name": STEP_NAMES[step],
        "status": "ok" if exit_code == 0 else "error",
        "exit_code": exit_code,
    }


def _failure_result(
    step: int,
    failure: _DryRunFailure,
    steps: list[dict],
) -> DryRunResult:
    steps.append(_step_entry(step, failure.exit_code))
    return DryRunResult(
        exit_code=failure.exit_code,
        target_dir=None,
        steps=steps,
        manifest=None,
        errors=sorted(dict.fromkeys(failure.errors)),
    )


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except (ValueError, TypeError):
            pass
    return str(value)


def _run_replay_stage(
    signals_path: Path,
    news_path: Path | None,
    config: dict,
) -> tuple[pd.DataFrame, dict]:
    try:
        return news_ab_replay.replay(
            Path(signals_path),
            news_path,
            config=config,
            by_ticker=True,
        )
    except news_ab_replay.ReplayError as exc:
        raise _DryRunFailure(
            exc.exit_code, [f"{exc.exit_code}: {exc.public_message}"]
        ) from None
    except (ValueError, TypeError) as exc:
        raise _DryRunFailure(1, [f"1: replay input: {exc}"]) from None


def _generate_demo_signals(
    smoke_dir: Path, temp_parent: Path
) -> Path:
    raw_path = smoke_dir / "raw" / "AAPL_5Min_tool.csv"
    out_path = temp_parent / "demo_signals.csv"
    try:
        demo_signals.generate_demo_signals(
            raw_path,
            ticker="AAPL",
            timeframe="5Min",
            fast=10,
            slow=30,
            out_csv=out_path,
        )
    except demo_signals.DemoSignalError as exc:
        raise _DryRunFailure(
            exc.exit_code, [f"{exc.exit_code}: {exc.public_message}"]
        ) from None
    except ValueError as exc:
        raise _DryRunFailure(1, [f"1: demo signals input: {exc}"]) from None
    return out_path


def _load_scenario_summary(path: Path, contract: dict) -> pd.DataFrame:
    source = Path(path)
    if not source.is_file():
        raise _DryRunFailure(
            30, [f"30: scenario_summary file not found: {source.name}"]
        )
    try:
        frame = pd.read_csv(source)
    except pd.errors.EmptyDataError:
        raise _DryRunFailure(
            30, [f"30: scenario_summary is empty: {source.name}"]
        ) from None
    except (OSError, UnicodeDecodeError, pd.errors.ParserError):
        raise _DryRunFailure(
            30, [f"30: scenario_summary unreadable: {source.name}"]
        ) from None
    if frame.empty:
        raise _DryRunFailure(
            30, [f"30: scenario_summary has 0 rows: {source.name}"]
        )
    summary_cfg = contract.get("columns", {}).get("scenario_summary", {})
    group_keys = list(
        summary_cfg.get("group_keys", ["split", "cohort", "context_source"])
    )
    metrics = list(summary_cfg.get("metrics", {}).keys())
    deltas = list(summary_cfg.get("deltas", {}).keys())
    required = set(group_keys) | set(metrics) | set(deltas)
    missing = sorted(required - set(frame.columns))
    if missing:
        raise _DryRunFailure(
            30,
            [
                "30: scenario_summary missing required columns: "
                + ", ".join(missing)
            ],
        )
    for column in metrics + deltas:
        raw_values = frame[column]
        coerced = pd.to_numeric(raw_values, errors="coerce")
        non_empty = raw_values.notna()
        if raw_values.dtype == object:
            non_empty = non_empty & (
                raw_values.astype(str).str.strip() != ""
            )
        if bool((non_empty & coerced.isna()).any()):
            raise _DryRunFailure(
                30,
                [
                    f"30: scenario_summary column {column} must be numeric"
                ],
            )
    return frame


def _resolve_config_for_run(
    config_path: Path,
    data_root: Path,
    *,
    config: dict | None,
    schema_path: Path | None,
) -> tuple[dict, dict, str]:
    try:
        if config is None:
            loaded = config_guard.load_yaml(Path(config_path))
        else:
            if not isinstance(config, dict):
                raise _DryRunFailure(1, ["1: config must be an object"])
            loaded = copy.deepcopy(config)
    except config_guard.ConfigError as exc:
        raise _DryRunFailure(1, [f"1: config: {exc}"]) from None

    if schema_path is not None:
        resolved_schema = Path(schema_path)
    else:
        candidate = Path(config_path).parent / "orchestrator_config.schema.json"
        resolved_schema = (
            candidate
            if candidate.is_file()
            else config_guard.DEFAULT_CONFIG_DIR / "orchestrator_config.schema.json"
        )
    contract_candidate = Path(config_path).parent / "scenario_contract.json"
    resolved_contract = (
        contract_candidate
        if contract_candidate.is_file()
        else config_guard.DEFAULT_CONFIG_DIR / "scenario_contract.json"
    )

    try:
        schema = config_guard.load_schema(resolved_schema)
    except config_guard.ConfigError as exc:
        raise _DryRunFailure(1, [f"1: schema: {exc}"]) from None

    validation = config_guard.validate_config(
        loaded,
        schema,
        base_dir=Path(data_root),
        contract_path=resolved_contract,
    )
    if not validation.ok or validation.config is None:
        raise _DryRunFailure(
            1, validation.errors or ["1: config validation failed"]
        )

    try:
        contract = config_guard.load_scenario_contract(resolved_contract)
    except config_guard.ConfigError as exc:
        raise _DryRunFailure(1, [f"1: scenario_contract: {exc}"]) from None

    config_hash = (
        validation.config_hash
        or config_guard.compute_config_hash(validation.config)
    )
    return validation.config, contract, config_hash


def _input_hash_entries(manifest: dict | None) -> list[dict]:
    if not isinstance(manifest, dict):
        return []
    entries = manifest.get("files")
    if not isinstance(entries, list):
        entries = manifest.get("input_hashes", [])
    return [entry for entry in entries if isinstance(entry, dict)]


def run_dry_run(
    config_path: Path,
    data_root: Path,
    out_dir: Path,
    *,
    config: dict | None = None,
    schema_path: Path | None = None,
    scenario_summary: Path | None = None,
    run_pytest: bool = False,
    smoke_fixture_dir: Path | None = None,
    pytest_runner: Callable[[], int] | None = None,
    drawdown_pct: float = 0.0,
    loss_per_contract_usd: float | None = None,
    requested_contracts: int | None = None,
    signals: Path | None = None,
    news: Path | None = None,
) -> DryRunResult:
    steps: list[dict] = []
    temp_parent: Path | None = None
    data_root = Path(data_root)
    out_path = Path(out_dir)

    try:
        # Step 1: Config, Schutz, Overwrite, Core-Snapshot pre
        try:
            config_obj, contract, config_hash = _resolve_config_for_run(
                Path(config_path),
                data_root,
                config=config,
                schema_path=schema_path,
            )
        except _DryRunFailure as failure:
            return _failure_result(1, failure, steps)

        if out_path.exists() or out_path.is_symlink():
            return _failure_result(
                1,
                _DryRunFailure(12, ["12: out_dir already exists"]),
                steps,
            )

        paths_cfg = config_obj.get("paths", {})
        try:
            core_root = config_guard.resolve_path(
                data_root, str(paths_cfg.get("core_root", "."))
            ).resolve()
        except config_guard.ConfigError as exc:
            return _failure_result(
                1, _DryRunFailure(1, [f"1: paths.core_root: {exc}"]), steps
            )

        extra_protected: list[Path] = []
        for key in ("raw_data_dir", "ml4t_source_dir"):
            value = paths_cfg.get(key)
            if isinstance(value, str):
                try:
                    extra_protected.append(
                        config_guard.resolve_path(data_root, value).resolve()
                    )
                except config_guard.ConfigError:
                    continue
        try:
            config_guard.assert_writable_target(
                out_path, core_root, extra_protected=extra_protected
            )
        except config_guard.WritableTargetError as exc:
            return _failure_result(
                1,
                _DryRunFailure(
                    12, [f"12: {exc.public_message}"]
                ),
                steps,
            )

        core_pre = snapshot_core_files(core_root)
        core_note = _core_dirty_note(core_pre)
        steps.append(_step_entry(1, 0))

        # Step 2: Inventur & Kausalität
        inventory = data_inventory.run_inventory(config_obj, data_root)
        if inventory.exit_code != 0:
            return _failure_result(
                2,
                _DryRunFailure(
                    inventory.exit_code,
                    inventory.errors or ["inventory validation failed"],
                ),
                steps,
            )
        steps.append(_step_entry(2, 0))

        # Step 3: Stresstest & Circuit Breaker
        stress_cfg = config_obj.get("stress", {})
        effective_loss = (
            loss_per_contract_usd
            if loss_per_contract_usd is not None
            else stress_cfg.get("loss_per_contract_usd")
        )
        try:
            stress_result = stress_sizing.compute_stress_sizing(
                portfolio_value_usd=stress_cfg.get("portfolio_value_usd"),
                loss_per_contract_usd=effective_loss,
                max_extreme_event_loss_pct=stress_cfg.get(
                    "max_extreme_event_loss_pct", 1.0
                ),
                drawdown_pct=drawdown_pct,
                requested_contracts=requested_contracts,
                caution_start_dd_pct=stress_cfg.get("caution_start_dd_pct", 5.0),
                halt_dd_pct=stress_cfg.get("halt_dd_pct", 12.0),
            )
        except (ValueError, TypeError) as exc:
            return _failure_result(
                3, _DryRunFailure(1, [f"1: stress sizing input: {exc}"]), steps
            )
        if stress_sizing.stress_exit_code(stress_result) == 20:
            return _failure_result(
                3,
                _DryRunFailure(
                    20,
                    [
                        "20: stress breach: "
                        + ", ".join(stress_result.breach_reasons)
                    ],
                ),
                steps,
            )
        steps.append(_step_entry(3, 0))

        # Step 4: Smoke-Replay + Bias + optionaler pytest
        smoke_dir = (
            Path(smoke_fixture_dir)
            if smoke_fixture_dir is not None
            else Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "smoke"
        )
        default_signals = smoke_dir / "signals.csv"
        default_news = smoke_dir / "news.csv"
        try:
            smoke_summary, _ = _run_replay_stage(
                default_signals,
                default_news if default_news.is_file() else None,
                config_obj,
            )
        except _DryRunFailure as failure:
            return _failure_result(4, failure, steps)

        if scenario_summary is not None:
            try:
                scenario_frame = _load_scenario_summary(
                    Path(scenario_summary), contract
                )
            except _DryRunFailure as failure:
                return _failure_result(4, failure, steps)
            bias = detect_single_ticker_bias(scenario_frame)
            if bias:
                return _failure_result(
                    4,
                    _DryRunFailure(
                        50,
                        ["50: single ticker bias in scenario_summary"],
                    ),
                    steps,
                )
        else:
            bias = detect_single_ticker_bias(smoke_summary)

        if run_pytest:
            if pytest_runner is not None:
                try:
                    pytest_code = int(pytest_runner())
                except Exception:
                    pytest_code = 1
            else:
                try:
                    completed = subprocess.run(
                        [sys.executable, "-m", "pytest", "-q"],
                        cwd=str(Path(__file__).resolve().parents[2]),
                        check=False,
                    )
                    pytest_code = int(completed.returncode)
                except (OSError, ValueError):
                    pytest_code = 1
            if pytest_code != 0:
                return _failure_result(
                    4,
                    _DryRunFailure(30, ["30: pytest regression"]),
                    steps,
                )
        steps.append(_step_entry(4, 0))

        # Step 5: Hybrid-Replay & Reporting im Staging
        temp_parent = Path(tempfile.mkdtemp(prefix="vol_pipeline_dry_run_"))
        demo_generated = False
        try:
            if signals is not None:
                step5_signals = Path(signals)
            else:
                step5_signals = _generate_demo_signals(smoke_dir, temp_parent)
                demo_generated = True
            if news is not None:
                step5_news: Path | None = Path(news)
            else:
                step5_news = default_news if default_news.is_file() else None
            step5_summary, step5_meta = _run_replay_stage(
                step5_signals, step5_news, config_obj
            )
        except _DryRunFailure as failure:
            return _failure_result(5, failure, steps)

        if demo_generated:
            signal_origin = "demo_sma_cross"
        else:
            origin = str(step5_meta.get("signal_origin", "")).strip()
            signal_origin = origin if origin and origin != "unknown" else "provided"

        meta = reporting.build_meta(
            config_hash=config_hash,
            input_hashes=_input_hash_entries(inventory.manifest),
            counts={
                "raw_files": len(inventory.raw_files),
                "ml4t_files": len(inventory.ml4t_files),
                "signals": int(step5_meta.get("signal_count", 0)),
                "news_events": int(step5_meta.get("news_count", 0)),
                "summary_rows": int(len(step5_summary)),
            },
            source_mix=step5_meta.get("source_mix", {}),
            single_ticker_bias=bool(bias),
            signal_origin=signal_origin,
            contract=contract,
            core_files=core_pre,
            core_pre_dirty_note=core_note,
            exit_status=0,
        )

        staging = temp_parent / "staging"
        try:
            reporting.write_reports(
                step5_summary,
                out_dir=staging,
                meta=meta,
                contract=contract,
            )
        except reporting.ReportingError as exc:
            return _failure_result(
                5,
                _DryRunFailure(
                    exc.exit_code, [f"{exc.exit_code}: {exc.public_message}"]
                ),
                steps,
            )
        except OSError:
            return _failure_result(
                5,
                _DryRunFailure(12, ["12: could not write staging artifacts"]),
                steps,
            )
        try:
            manifest = json.loads(
                (staging / "scenario_manifest.json").read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            manifest = None
        steps.append(_step_entry(5, 0))

        # Step 6: Core-Post-Hash & Finalisierung
        core_post = snapshot_core_files(core_root)
        changed = compare_core_snapshots(core_pre, core_post)
        if changed:
            return _failure_result(
                6,
                _DryRunFailure(
                    40,
                    [
                        "40: core files changed during run: "
                        + ", ".join(changed)
                    ],
                ),
                steps,
            )
        if out_path.exists() or out_path.is_symlink():
            return _failure_result(
                6,
                _DryRunFailure(12, ["12: out_dir appeared during run"]),
                steps,
            )
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(staging), str(out_path))
        except OSError:
            return _failure_result(
                6,
                _DryRunFailure(12, ["12: could not publish out_dir"]),
                steps,
            )
        steps.append(_step_entry(6, 0))
        return DryRunResult(
            exit_code=0,
            target_dir=out_path,
            steps=steps,
            manifest=manifest,
            errors=[],
        )
    finally:
        if temp_parent is not None and temp_parent.exists():
            shutil.rmtree(temp_parent, ignore_errors=True)


def _display_target_dir(target_dir: Path | None) -> str | None:
    if target_dir is None:
        return None
    path = Path(target_dir)
    if path.is_absolute():
        try:
            return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
        except ValueError:
            return path.name
    return path.as_posix()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.orchestrator_dry_run",
        description="6-Schritt-Dry-Run der Standalone-Pipeline.",
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--scenario-summary")
    parser.add_argument("--run-pytest", action="store_true")
    parser.add_argument("--drawdown-pct", type=float, default=0.0)
    parser.add_argument("--loss-per-contract", type=float)
    parser.add_argument("--signals")
    parser.add_argument("--news")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = run_dry_run(
            Path(args.config),
            Path(args.data_root),
            Path(args.out_dir),
            scenario_summary=Path(args.scenario_summary)
            if args.scenario_summary
            else None,
            run_pytest=args.run_pytest,
            drawdown_pct=args.drawdown_pct,
            loss_per_contract_usd=args.loss_per_contract,
            signals=Path(args.signals) if args.signals else None,
            news=Path(args.news) if args.news else None,
        )
    except Exception:
        print("dry run failed", file=sys.stderr)
        return 1

    if args.json:
        payload = {
            "exit_code": result.exit_code,
            "target_dir": _display_target_dir(result.target_dir),
            "steps": result.steps,
            "manifest": result.manifest,
            "errors": result.errors,
        }
        print(
            json.dumps(
                _json_safe(payload),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        )
    elif result.exit_code == 0:
        print("dry_run_ok")
    else:
        print("dry_run_failed", file=sys.stderr)
        for line in sorted(result.errors):
            print(line, file=sys.stderr)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
