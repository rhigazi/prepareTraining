"""Read-only Dateninventur, Kausalitätsprüfung und SHA-256-Manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import pandas as pd

from vol_pipeline import config_guard


@dataclass
class InventoryResult:
    exit_code: int
    errors: list[str]
    raw_files: list[str]
    ml4t_files: list[str]
    manifest: dict
    tickers_found: list[str]
    timeframes_found: list[str]
    feature_columns: list[str]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def parse_utc_naive(series: pd.Series) -> pd.Series:
    if not isinstance(series, pd.Series):
        series = pd.Series(series)
    if isinstance(series.dtype, pd.DatetimeTZDtype):
        raise ValueError("timezone-aware timestamps are not allowed")
    if getattr(series.dtype, "tz", None) is not None:
        raise ValueError("timezone-aware timestamps are not allowed")
    try:
        parsed = pd.to_datetime(series, errors="raise")
    except (ValueError, TypeError, OverflowError):
        raise ValueError("invalid timestamp") from None
    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        raise ValueError("timezone-aware timestamps are not allowed")
    if getattr(parsed.dtype, "tz", None) is not None:
        raise ValueError("timezone-aware timestamps are not allowed")
    if not pd.api.types.is_datetime64_any_dtype(parsed.dtype):
        raise ValueError("invalid timestamp")
    return parsed


def _error_code(message: str) -> int | None:
    if message.startswith("10:"):
        return 10
    if message.startswith("11:"):
        return 11
    return None


def _check_timestamps(values: pd.Series, label: str) -> tuple[list[str], pd.Series | None]:
    errors: list[str] = []
    try:
        parsed = parse_utc_naive(values)
    except ValueError:
        return [f"11: {label}: invalid or timezone-aware timestamp"], None

    if parsed.isna().any():
        errors.append(f"11: {label}: timestamp contains NaT")
    if parsed.duplicated().any():
        errors.append(f"11: {label}: duplicate timestamp")
    if not parsed.isna().any() and not parsed.is_monotonic_increasing:
        errors.append(f"11: {label}: timestamps are not strictly ascending")
    return errors, parsed


def validate_raw_file(path: Path, required_columns: list[str]) -> list[str]:
    path = Path(path)
    label = path.name
    if not path.is_file():
        return [f"10: {label}: file not found"]
    try:
        frame = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return [f"11: {label}: empty CSV"]
    except UnicodeDecodeError:
        return [f"11: {label}: unreadable CSV encoding"]
    except OSError:
        return [f"10: {label}: unreadable file"]
    if frame.empty:
        return [f"11: {label}: empty CSV"]

    errors: list[str] = []
    for column in sorted(set(required_columns)):
        if column not in frame.columns:
            errors.append(f"10: {label}: missing required column '{column}'")

    if "t" in frame.columns:
        timestamp_errors, _ = _check_timestamps(frame["t"], f"{label}: t")
        errors.extend(timestamp_errors)

    for column in sorted(
        col for col in set(required_columns) if col != "t" and col in frame.columns
    ):
        numeric = pd.to_numeric(frame[column], errors="coerce")
        if frame[column].isna().any() or numeric.isna().any():
            errors.append(
                f"11: {label}: column '{column}' contains NaN or non-numeric values"
            )
    return sorted(dict.fromkeys(errors))


def validate_ml4t_file(path: Path, feature_columns: list[str]) -> list[str]:
    path = Path(path)
    label = path.name
    if not path.is_file():
        return [f"10: {label}: file not found"]
    try:
        frame = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return [f"11: {label}: empty CSV"]
    except UnicodeDecodeError:
        return [f"11: {label}: unreadable CSV encoding"]
    except OSError:
        return [f"10: {label}: unreadable file"]
    if frame.empty:
        return [f"11: {label}: empty CSV"]

    errors: list[str] = []
    required_columns = ["t", *feature_columns]
    for column in sorted(set(required_columns)):
        if column not in frame.columns:
            errors.append(f"10: {label}: missing required column '{column}'")

    parsed_t: pd.Series | None = None
    if "t" in frame.columns:
        timestamp_errors, parsed_t = _check_timestamps(frame["t"], f"{label}: t")
        errors.extend(timestamp_errors)

    for column in sorted(set(feature_columns)):
        if column not in frame.columns:
            continue
        numeric = pd.to_numeric(frame[column], errors="coerce")
        if frame[column].isna().any() or numeric.isna().any():
            errors.append(
                f"11: {label}: feature '{column}' contains NaN or non-numeric values"
            )

    if "meta_t" in frame.columns and parsed_t is not None:
        try:
            parsed_meta_t = parse_utc_naive(frame["meta_t"])
        except ValueError:
            errors.append(
                f"11: {label}: meta_t invalid or timezone-aware timestamp"
            )
        else:
            if parsed_meta_t.isna().any():
                errors.append(f"11: {label}: meta_t contains NaT")
            if not (parsed_meta_t == parsed_t).all():
                errors.append(f"11: {label}: meta_t != t")

    return sorted(dict.fromkeys(errors))


def _normalise_entry_path(
    rel_hint: str, path: Path, data_root_resolved: Path
) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(data_root_resolved).as_posix()
    except ValueError:
        pass
    candidate = Path(str(rel_hint))
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(data_root_resolved).as_posix()
        except ValueError:
            return Path(path).name
    return candidate.as_posix()


def build_manifest(
    file_entries: list[tuple[str, Path]], data_root: Path
) -> dict:
    root_resolved = Path(data_root).resolve()
    entries: list[dict[str, Any]] = []
    for rel_hint, path in file_entries:
        path = Path(path)
        relative = _normalise_entry_path(str(rel_hint), path, root_resolved)
        entries.append(
            {
                "path": relative,
                "sha256": sha256_file(path),
                "bytes": int(path.stat().st_size),
            }
        )
    entries.sort(key=lambda entry: entry["path"])
    input_hashes = [
        {"path": entry["path"], "sha256": entry["sha256"]} for entry in entries
    ]
    return {
        "manifest_version": "1.0",
        "files": entries,
        "input_hashes": input_hashes,
    }


def manifest_hash(manifest: dict) -> str:
    canonical = json.dumps(
        manifest,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_manifest(
    manifest: dict,
    path: Path,
    *,
    core_root: Path | None = None,
    extra_protected: list[Path] | None = None,
) -> None:
    target = config_guard.assert_writable_target(
        Path(path),
        core_root if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    if any(part == ".." for part in target.parts):
        raise ValueError("manifest target must not contain '..' segments")
    target.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(
            manifest,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )
    target.write_text(text, encoding="utf-8", newline="\n")


def _as_data_path(value: Any, data_root: Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return config_guard.resolve_path(data_root, str(value))


def run_inventory(
    config: dict,
    data_root: Path,
    *,
    raw_dir: Path | None = None,
    ml4t_dir: Path | None = None,
) -> InventoryResult:
    data_root = Path(data_root)
    paths_cfg = config.get("paths") if isinstance(config.get("paths"), dict) else {}
    ml4t_rel = paths_cfg.get("ml4t_source_dir", "")
    raw_rel = paths_cfg.get("raw_data_dir", "raw_data")

    if raw_dir is not None:
        raw_path = _as_data_path(raw_dir, data_root)
    else:
        raw_path = _as_data_path(raw_rel, data_root)
    if ml4t_dir is not None:
        ml4t_path = _as_data_path(ml4t_dir, data_root)
    else:
        ml4t_path = _as_data_path(ml4t_rel, data_root)

    if config_guard.contains_prepared_data(str(ml4t_rel)) or (
        config_guard.contains_prepared_data(str(ml4t_path))
    ):
        return InventoryResult(
            exit_code=10,
            errors=[
                "10: ml4t_source_dir must not contain segment 'prepared_data'"
            ],
            raw_files=[],
            ml4t_files=[],
            manifest={},
            tickers_found=[],
            timeframes_found=[],
            feature_columns=[],
        )

    tickers = list(config.get("tickers", []))
    timeframes = list(config.get("timeframes", []))
    raw_cfg = config.get("raw_data") if isinstance(config.get("raw_data"), dict) else {}
    ml4t_cfg = config.get("ml4t") if isinstance(config.get("ml4t"), dict) else {}
    required_raw_columns = list(raw_cfg.get("required_columns", ["t", "o", "h", "l"]))
    feature_columns = list(ml4t_cfg.get("feature_columns", []))
    if not feature_columns:
        feature_columns = list(config_guard.EXPECTED_FEATURE_COLUMNS)
    expected_raw_count = int(
        config.get("expected_raw_file_count", len(tickers) * len(timeframes))
    )
    expected_ml4t_count = int(
        config.get("expected_ml4t_file_count", len(tickers) * len(timeframes))
    )

    expected_raw: dict[str, tuple[str, str]] = {}
    expected_ml4t: dict[str, tuple[str, str]] = {}
    for ticker in tickers:
        for timeframe in timeframes:
            expected_raw[f"{ticker}_{timeframe}_tool.csv"] = (ticker, timeframe)
            expected_ml4t[f"{ticker}_{timeframe}_tool_prepared.csv"] = (
                ticker,
                timeframe,
            )

    errors: list[str] = []

    def discover(
        directory: Path,
        label: str,
        expected: dict[str, tuple[str, str]],
        expected_count: int,
    ) -> tuple[list[tuple[str, Path]], dict[str, list[Path]]]:
        if not directory.exists() or not directory.is_dir():
            errors.append(f"10: {label}: directory not found")
            return [], {}
        all_files = sorted(path for path in directory.rglob("*") if path.is_file())
        by_name: dict[str, list[Path]] = {}
        for file_path in all_files:
            relative_parts = file_path.relative_to(directory).parts
            if len(relative_parts) == 1:
                basename = relative_parts[0]
            elif len(relative_parts) == 2 and relative_parts[0] in tickers:
                basename = relative_parts[1]
            else:
                layout = PurePosixPath(*relative_parts).as_posix()
                errors.append(
                    f"10: {label}: unexpected folder layout '{layout}'"
                )
                continue
            if basename not in expected:
                errors.append(
                    f"10: {label}: unexpected file name '{basename}'"
                )
                continue
            by_name.setdefault(basename, []).append(file_path)

        for basename in sorted(by_name):
            if len(by_name[basename]) > 1:
                errors.append(
                    f"10: {label}: duplicate file name '{basename}'"
                )
        for basename in sorted(expected):
            if basename not in by_name:
                errors.append(
                    f"10: {label}: missing expected file '{basename}'"
                )
        if len(all_files) != expected_count:
            errors.append(
                f"10: {label}: expected {expected_count} files, found {len(all_files)}"
            )

        entries: list[tuple[str, Path]] = []
        for file_path in all_files:
            relative_parts = file_path.relative_to(directory).parts
            if len(relative_parts) == 1:
                basename = relative_parts[0]
            elif len(relative_parts) == 2 and relative_parts[0] in tickers:
                basename = relative_parts[1]
            else:
                continue
            if basename not in expected:
                continue
            relative = _normalise_entry_path(
                basename, file_path, data_root.resolve()
            )
            entries.append((relative, file_path))
        return entries, by_name

    raw_entries, raw_by_name = discover(
        raw_path, "raw_data", expected_raw, expected_raw_count
    )
    ml4t_entries, ml4t_by_name = discover(
        ml4t_path, "ml4t", expected_ml4t, expected_ml4t_count
    )

    for _, file_path in sorted(raw_entries, key=lambda item: item[0]):
        errors.extend(validate_raw_file(file_path, required_raw_columns))
    for _, file_path in sorted(ml4t_entries, key=lambda item: item[0]):
        errors.extend(validate_ml4t_file(file_path, feature_columns))

    tickers_found: set[str] = set()
    timeframes_found: set[str] = set()
    for mapping, found_names in (
        (expected_raw, raw_by_name),
        (expected_ml4t, ml4t_by_name),
    ):
        for basename in found_names:
            ticker, timeframe = mapping[basename]
            tickers_found.add(ticker)
            timeframes_found.add(timeframe)

    unique_errors = sorted(dict.fromkeys(errors))
    if any(_error_code(error) == 10 for error in unique_errors):
        exit_code = 10
    elif any(_error_code(error) == 11 for error in unique_errors):
        exit_code = 11
    else:
        exit_code = 0

    raw_files = sorted(relative for relative, _ in raw_entries)
    ml4t_files = sorted(relative for relative, _ in ml4t_entries)
    manifest = build_manifest(raw_entries + ml4t_entries, data_root)

    return InventoryResult(
        exit_code=exit_code,
        errors=unique_errors,
        raw_files=raw_files,
        ml4t_files=ml4t_files,
        manifest=manifest,
        tickers_found=sorted(tickers_found),
        timeframes_found=sorted(timeframes_found),
        feature_columns=feature_columns,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.data_inventory",
        description="Read-only Inventur über Raw- und ML4T-Dateien.",
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--data-root", default=".")
    parser.add_argument("--manifest-out")
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    schema_candidate = config_path.parent / "orchestrator_config.schema.json"
    contract_candidate = config_path.parent / "scenario_contract.json"
    schema_path = (
        schema_candidate
        if schema_candidate.is_file()
        else config_guard.DEFAULT_CONFIG_DIR / "orchestrator_config.schema.json"
    )
    contract_path = (
        contract_candidate
        if contract_candidate.is_file()
        else config_guard.DEFAULT_CONFIG_DIR / "scenario_contract.json"
    )
    try:
        config = config_guard.load_config_checked(
            config_path, schema_path=schema_path, contract_path=contract_path
        )
    except config_guard.ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    data_root = Path(args.data_root)
    core_root, extra_protected = config_guard.write_guard_from_config(
        config, data_root
    )
    if args.manifest_out:
        try:
            config_guard.assert_writable_target(
                Path(args.manifest_out),
                core_root,
                extra_protected=extra_protected,
            )
        except config_guard.WritableTargetError as exc:
            print(exc.public_message, file=sys.stderr)
            return 12

    result = run_inventory(config, data_root)
    if result.exit_code == 0 and args.manifest_out:
        try:
            write_manifest(
                result.manifest,
                Path(args.manifest_out),
                core_root=core_root,
                extra_protected=extra_protected,
            )
        except config_guard.WritableTargetError as exc:
            print(exc.public_message, file=sys.stderr)
            return 12
        except (OSError, ValueError):
            print("could not write inventory manifest", file=sys.stderr)
            return 1

    if result.exit_code == 0:
        print(
            f"inventory_ok raw={len(result.raw_files)} "
            f"ml4t={len(result.ml4t_files)}"
        )
    else:
        for line in sorted(result.errors):
            print(line, file=sys.stderr)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
