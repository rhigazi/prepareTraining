"""Deterministisches Reporting: Summary, Meta, Report, Manifest und Vergleichs-PNG."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from vol_pipeline import __version__, config_guard

DEFAULT_COHORTS = (
    "raw_additive_signal",
    "in_context_aligned",
    "out_of_or_against_context",
)
DEFAULT_CONTEXT_SOURCES = (
    "all",
    "manual_csv",
    "sec_earnings",
    "alphavantage_news",
    "session_proxy",
)
DEFAULT_NAN_POLICY = {
    "csv_nan": "empty",
    "json_nan": None,
    "markdown_nan": "n/a",
    "aggregation": "skipna_without_zero_imputation",
    "missing_metric_column": "NaN",
}
MANIFEST_ARTIFACTS = (
    "scenario_comparison.png",
    "scenario_meta.json",
    "scenario_report.md",
    "scenario_summary.csv",
)
ALL_ARTIFACTS = MANIFEST_ARTIFACTS + ("scenario_manifest.json",)
_SENSITIVE_KEYS = {
    "apikey",
    "api_key",
    "api-key",
    "secret",
    "token",
    "password",
    "alphavantage_api_key",
    "alpha_vantage_api_key",
}
_SECRET_ASSIGN_RE = re.compile(
    r"(?i)\b(apikey|api_key|api-key|secret|token|password)\s*([=:])\s*([^\s,&\"']+)"
)


class ReportingError(Exception):
    def __init__(self, exit_code: int, message: str) -> None:
        self.exit_code = int(exit_code)
        self.public_message = str(message)
        super().__init__(self.public_message)


def _scrub_text(text: str) -> str:
    return _SECRET_ASSIGN_RE.sub(
        lambda match: f"{match.group(1)}{match.group(2)}***", str(text)
    )


def _scrub_data(value: Any) -> Any:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if key_text.lower() in _SENSITIVE_KEYS:
                result[key_text] = "***"
            else:
                result[key_text] = _scrub_data(item)
        return result
    if isinstance(value, (list, tuple)):
        return [_scrub_data(item) for item in value]
    if isinstance(value, str):
        return _scrub_text(value)
    return value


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
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _contract_or_empty(contract: dict | None) -> dict:
    return contract if isinstance(contract, dict) else {}


def _resolve_contract(contract: dict | None) -> dict:
    if isinstance(contract, dict):
        return contract
    default_path = config_guard.DEFAULT_CONFIG_DIR / "scenario_contract.json"
    try:
        return config_guard.load_scenario_contract(default_path)
    except config_guard.ConfigError as exc:
        raise ReportingError(1, f"scenario contract invalid: {exc}") from None


def build_meta(
    config_hash: str,
    input_hashes: Sequence[Mapping[str, Any]],
    counts: Mapping[str, Any],
    source_mix: Mapping[str, Any],
    single_ticker_bias: bool,
    signal_origin: str,
    *,
    contract: dict | None = None,
    core_files: Mapping[str, Any] | None = None,
    core_pre_dirty_note: str = "",
    exit_status: int = 0,
    tool_version: str | None = None,
) -> dict:
    contract_obj = _contract_or_empty(contract)
    normalized_inputs = []
    for entry in list(input_hashes or []):
        if not isinstance(entry, Mapping):
            continue
        normalized_inputs.append(
            {
                "path": str(entry.get("path", "")),
                "sha256": str(entry.get("sha256", "")),
            }
        )
    normalized_inputs.sort(key=lambda item: item["path"])

    normalized_sources = {
        str(key): value for key, value in dict(source_mix or {}).items()
    }
    normalized_counts = {
        str(key): value for key, value in dict(counts or {}).items()
    }
    normalized_core = {
        str(key): str(value) for key, value in dict(core_files or {}).items()
    }
    return {
        "tool_version": tool_version or __version__,
        "config_hash": str(config_hash),
        "input_hashes": normalized_inputs,
        "counts": dict(sorted(normalized_counts.items())),
        "source_mix": dict(sorted(normalized_sources.items())),
        "exit_status": int(exit_status),
        "single_ticker_bias": bool(single_ticker_bias),
        "signal_origin": str(signal_origin),
        "core_files": dict(sorted(normalized_core.items())),
        "core_pre_dirty_note": str(core_pre_dirty_note),
        "nan_policy": contract_obj.get("nan_policy", DEFAULT_NAN_POLICY),
        "cohorts": list(contract_obj.get("cohorts", list(DEFAULT_COHORTS))),
        "context_sources": list(
            contract_obj.get("context_sources", list(DEFAULT_CONTEXT_SOURCES))
        ),
    }


def _summary_columns(summary_df: pd.DataFrame, contract: dict) -> list[str]:
    summary_cfg = (
        contract.get("columns", {}).get("scenario_summary", {})
        if isinstance(contract, dict)
        else {}
    )
    if not summary_cfg:
        return [str(column) for column in summary_df.columns]
    group_keys = list(summary_cfg.get("group_keys", []))
    metrics = list(summary_cfg.get("metrics", {}).keys())
    deltas = list(summary_cfg.get("deltas", {}).keys())
    columns = list(group_keys)
    if "ticker" in summary_df.columns:
        columns.append("ticker")
    columns.extend(metrics)
    columns.extend(deltas)
    return columns


def _format_csv_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.6f}"
    return _scrub_text(str(value))


def _format_md_value(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "true" if value else "false"
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    try:
        if pd.isna(value):
            return "n/a"
    except (TypeError, ValueError):
        pass
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return "n/a"
        return f"{value:.6f}"
    return _scrub_text(str(value)).replace("|", "\\|").replace("\n", " ")


def _order_maps(contract: dict) -> tuple[dict[str, int], dict[str, int]]:
    cohorts = (
        contract.get("cohorts", list(DEFAULT_COHORTS))
        if isinstance(contract, dict)
        else list(DEFAULT_COHORTS)
    )
    sources = (
        contract.get("context_sources", list(DEFAULT_CONTEXT_SOURCES))
        if isinstance(contract, dict)
        else list(DEFAULT_CONTEXT_SOURCES)
    )
    return (
        {str(name): index for index, name in enumerate(cohorts)},
        {str(name): index for index, name in enumerate(sources)},
    )


def _sorted_summary_records(
    summary_df: pd.DataFrame, contract: dict
) -> list[dict[str, Any]]:
    cohort_rank, source_rank = _order_maps(contract)
    records = summary_df.to_dict("records")

    def sort_key(record: dict[str, Any]) -> tuple:
        cohort = str(record.get("cohort", ""))
        source = str(record.get("context_source", ""))
        return (
            str(record.get("split", "")),
            cohort_rank.get(cohort, len(cohort_rank)),
            cohort,
            source_rank.get(source, len(source_rank)),
            source,
            str(record.get("ticker", "")),
        )

    return sorted(records, key=sort_key)


def render_report_markdown(
    summary_df: pd.DataFrame, meta: dict, contract: dict
) -> str:
    contract_obj = _contract_or_empty(contract)
    clean_meta = _scrub_data(_json_safe(meta if isinstance(meta, dict) else {}))
    columns = _summary_columns(summary_df, contract_obj)
    lines: list[str] = ["# Scenario Report", "", "## Meta", ""]
    for key in sorted(clean_meta):
        value = clean_meta[key]
        if isinstance(value, (dict, list)):
            rendered = json.dumps(value, sort_keys=True, ensure_ascii=False)
        else:
            rendered = _format_md_value(value)
        lines.append(f"- `{key}`: {rendered}")
    lines.extend(["", "## Source Mix", ""])
    source_mix = clean_meta.get("source_mix", {})
    if isinstance(source_mix, dict):
        for key in sorted(source_mix):
            lines.append(f"- `{key}`: {_format_md_value(source_mix[key])}")
    lines.extend(["", "## Summary", ""])
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
    for record in _sorted_summary_records(summary_df, contract_obj):
        lines.append(
            "| "
            + " | ".join(
                _format_md_value(record.get(column)) for column in columns
            )
            + " |"
        )
    lines.extend(["", "## Bias/Findings", ""])
    lines.append(
        f"- single_ticker_bias: {_format_md_value(clean_meta.get('single_ticker_bias'))}"
    )
    lines.append(
        f"- core_pre_dirty_note: {_format_md_value(clean_meta.get('core_pre_dirty_note'))}"
    )
    lines.extend(["", "## Determinismus/NaN-Politik", ""])
    lines.append(
        "- CSV: UTF-8, LF, feste Spaltenreihenfolge, Floats mit 6 Nachkommastellen"
    )
    lines.append(
        "- JSON: sortierte Schluessel, 2 Spaces, abschliessender Zeilenumbruch"
    )
    lines.append("- Markdown: LF, feste Abschnittsreihenfolge, NaN als n/a")
    lines.append(
        "- nan_policy: "
        + json.dumps(
            _json_safe(clean_meta.get("nan_policy", {})),
            sort_keys=True,
            ensure_ascii=False,
        )
    )
    lines.append("")
    return "\n".join(lines)


def _write_summary_csv(
    summary_df: pd.DataFrame,
    columns: list[str],
    path: Path,
    contract: dict,
) -> None:
    records = _sorted_summary_records(summary_df, contract)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(columns)
        for record in records:
            writer.writerow(
                [_format_csv_value(record.get(column)) for column in columns]
            )


def _write_json_deterministic(data: Any, path: Path) -> None:
    text = (
        json.dumps(
            _json_safe(data),
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_comparison_png(summary_df: pd.DataFrame, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.figure import Figure

    figure = Figure(figsize=(12, 6), dpi=300)
    axis = figure.add_subplot(111)
    entries: list[tuple[str, Any]] = []
    if summary_df.empty:
        axis.text(0.5, 0.5, "no summary rows", ha="center", va="center")
    else:
        frame = summary_df.copy()
        if {"cohort", "context_source", "net_pnl_usd"}.issubset(frame.columns):
            frame["net_pnl_usd"] = pd.to_numeric(
                frame["net_pnl_usd"], errors="coerce"
            )
            grouped = frame.groupby(
                ["cohort", "context_source"], sort=True, dropna=False
            )["net_pnl_usd"].sum(min_count=1)
            for (cohort, source), value in grouped.items():
                entries.append((f"{cohort}|{source}", value))
        else:
            for index, record in enumerate(frame.to_dict("records")):
                entries.append((f"row {index}", record.get("net_pnl_usd")))
        labels: list[str] = []
        values: list[float] = []
        any_missing = False
        for label, raw_value in entries:
            is_missing = raw_value is None
            if not is_missing:
                try:
                    is_missing = bool(pd.isna(raw_value))
                except (TypeError, ValueError):
                    is_missing = False
            if is_missing:
                any_missing = True
                labels.append(f"{label} (n/a)")
                values.append(0.0)
            else:
                labels.append(label)
                values.append(float(raw_value))
        axis.bar(range(len(values)), values)
        axis.set_xticks(range(len(labels)))
        axis.set_xticklabels(labels, rotation=45, ha="right")
        axis.axhline(0.0, linewidth=0.8)
        if any_missing:
            figure.text(
                0.01,
                0.01,
                "n/a = NaN shown as gap, not zero imputation",
                fontsize=8,
            )
    axis.set_title("Scenario Comparison: net_pnl_usd")
    axis.set_ylabel("net_pnl_usd")
    figure.tight_layout()
    figure.savefig(
        path,
        format="png",
        dpi=300,
        metadata={"Software": "vol_pipeline_standalone"},
    )


def write_reports(
    summary_df: pd.DataFrame,
    *,
    out_dir: Path,
    meta: dict,
    contract: dict | None = None,
    core_root: Path | None = None,
    extra_protected: list[Path] | None = None,
) -> dict:
    target = Path(out_dir)
    try:
        config_guard.assert_writable_target(
            target,
            core_root if core_root is not None else Path.cwd(),
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        raise ReportingError(12, exc.public_message) from None
    if target.exists() or target.is_symlink():
        raise ReportingError(12, "report target directory already exists")
    resolved_contract = _resolve_contract(contract)
    if not isinstance(summary_df, pd.DataFrame):
        raise ReportingError(11, "summary must be a DataFrame")
    if not isinstance(meta, dict):
        raise ReportingError(11, "meta must be an object")
    clean_meta = _scrub_data(_json_safe(meta))
    columns = _summary_columns(summary_df, resolved_contract)
    try:
        target.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        raise ReportingError(12, "report target directory already exists") from None
    except OSError as exc:
        raise ReportingError(12, f"could not create report target: {exc}") from None

    _write_summary_csv(
        summary_df,
        columns,
        target / "scenario_summary.csv",
        resolved_contract,
    )
    _write_json_deterministic(clean_meta, target / "scenario_meta.json")
    report_text = render_report_markdown(
        summary_df, clean_meta, resolved_contract
    )
    (target / "scenario_report.md").write_text(
        report_text, encoding="utf-8", newline="\n"
    )
    _write_comparison_png(summary_df, target / "scenario_comparison.png")

    artifacts = []
    for name in sorted(MANIFEST_ARTIFACTS):
        artifact_path = target / name
        artifacts.append(
            {
                "name": name,
                "sha256": _sha256_file(artifact_path),
                "bytes": int(artifact_path.stat().st_size),
            }
        )
    manifest = {
        "manifest_version": "1.0",
        "config_hash": clean_meta.get("config_hash", ""),
        "input_hashes": clean_meta.get("input_hashes", []),
        "artifacts": artifacts,
        "tool_version": clean_meta.get("tool_version", __version__),
    }
    _write_json_deterministic(manifest, target / "scenario_manifest.json")

    result: dict[str, dict[str, Any]] = {}
    for name in sorted(ALL_ARTIFACTS):
        artifact_path = target / name
        result[name] = {
            "sha256": _sha256_file(artifact_path),
            "bytes": int(artifact_path.stat().st_size),
        }
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="reporting")
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--meta-json", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--contract", type=Path, default=None)
    return parser


def _load_meta(path: Path) -> tuple[int, dict | str]:
    if not path.is_file():
        return 10, f"meta file not found: {path.name}"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return 10, f"meta file unreadable: {path.name}"
    if not text.strip():
        return 11, "meta file is empty"
    try:
        loaded = json.loads(text)
    except ValueError:
        return 11, "meta file is not valid JSON"
    if not isinstance(loaded, dict):
        return 11, "meta file must contain an object"
    return 0, loaded


def _load_summary_csv(path: Path, contract: dict) -> tuple[int, pd.DataFrame | str]:
    if not path.is_file():
        return 10, f"summary file not found: {path.name}"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return 10, f"summary file unreadable: {path.name}"
    if not text.strip():
        return 11, "summary file is empty"
    try:
        frame = pd.read_csv(io.StringIO(text))
    except pd.errors.EmptyDataError:
        return 11, "summary file is empty"
    except (pd.errors.ParserError, ValueError):
        return 11, "summary file is not valid CSV"
    if frame.empty:
        return 11, "summary file has 0 rows"
    summary_cfg = contract.get("columns", {}).get("scenario_summary", {})
    group_keys = list(
        summary_cfg.get("group_keys", ["split", "cohort", "context_source"])
    )
    missing = [column for column in group_keys if column not in frame.columns]
    if missing:
        return 10, "summary missing required columns: " + ", ".join(missing)
    return 0, frame


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        contract = (
            config_guard.load_scenario_contract(args.contract)
            if args.contract is not None
            else config_guard.load_scenario_contract(
                config_guard.DEFAULT_CONFIG_DIR / "scenario_contract.json"
            )
        )
    except (config_guard.ConfigError, OSError) as exc:
        sys.stderr.write(f"contract error: {exc}\n")
        return 1

    meta_code, meta = _load_meta(args.meta_json)
    if meta_code != 0:
        sys.stderr.write(str(meta) + "\n")
        return meta_code
    summary_code, summary = _load_summary_csv(args.summary, contract)
    if summary_code != 0:
        sys.stderr.write(str(summary) + "\n")
        return summary_code
    try:
        reporting_result = write_reports(
            summary,
            out_dir=args.out_dir,
            meta=meta,
            contract=contract,
        )
    except ReportingError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return exc.exit_code
    except Exception:
        sys.stderr.write("reporting failed\n")
        return 1
    sys.stdout.write(f"reporting_ok artifacts={len(reporting_result)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
