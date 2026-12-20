"""News-Validator: strenge Daten-, Kausalitäts- und Duplikatprüfung für News-CSV/-Frames."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

EXIT_OK = 0
EXIT_FILE_OR_COLUMN = 10
EXIT_LEAKAGE = 11
EXIT_DUPLICATE = 12
EXIT_CAUSALITY = 13

REQUIRED_COLUMNS = ("timestamp", "ticker", "direction")
NEWS_COLUMNS = (
    "timestamp",
    "ticker",
    "direction",
    "sentiment",
    "confidence",
    "event_type",
    "headline",
    "source",
    "available_at",
)
SOURCE_BY_EVENT_TYPE = {
    "earnings_8k": "sec_earnings",
    "alphavantage_news": "alphavantage_news",
}


@dataclass
class ValidationReport:
    exit_code: int
    errors: list[str]
    row_count: int
    duplicate_count: int
    dropped_duplicates: int
    news_frame: pd.DataFrame | None
    summary: dict


@dataclass
class _Collector:
    by_code: dict[int, list[str]] = field(default_factory=dict)

    def add(self, code: int, message: str) -> None:
        self.by_code.setdefault(code, []).append(message)

    def has(self, code: int) -> bool:
        return bool(self.by_code.get(code))

    def errors(self) -> list[str]:
        messages: list[str] = []
        for code in sorted(self.by_code):
            messages.extend(self.by_code[code])
        return sorted(messages)

    def exit_code(self) -> int:
        for code in (
            EXIT_FILE_OR_COLUMN,
            EXIT_LEAKAGE,
            EXIT_DUPLICATE,
            EXIT_CAUSALITY,
        ):
            if self.has(code):
                return code
        return EXIT_OK


def _iso_z(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        return None
    return ts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_timestamp(raw: Any) -> pd.Timestamp | None:
    if raw is None:
        return None
    if isinstance(raw, pd.Timestamp):
        if raw.tzinfo is None:
            return None
        return raw.tz_convert("UTC")
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            ts = pd.Timestamp(text)
        except (ValueError, TypeError):
            return None
        if pd.isna(ts) or ts.tzinfo is None:
            return None
        return ts.tz_convert("UTC")
    try:
        ts = pd.Timestamp(raw)
    except (ValueError, TypeError):
        return None
    if pd.isna(ts) or ts.tzinfo is None:
        return None
    return ts.tz_convert("UTC")


def _parse_direction(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, np.integer)):
        value = int(raw)
        return value if value in (-1, 0, 1) else None
    if isinstance(raw, str):
        text = raw.strip()
        if text in ("-1", "0", "1"):
            return int(text)
    return None


def _parse_optional_float(raw: Any) -> tuple[bool, float]:
    if raw is None:
        return True, math.nan
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return True, math.nan
        try:
            value = float(text)
        except ValueError:
            return False, math.nan
    elif isinstance(raw, (int, float, np.integer, np.floating)):
        if isinstance(raw, bool):
            return False, math.nan
        value = float(raw)
        if math.isnan(value):
            return True, math.nan
    else:
        return False, math.nan
    if math.isnan(value) or math.isinf(value):
        return False, math.nan
    return True, value


def _text(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, float) and math.isnan(raw):
        return ""
    try:
        if pd.isna(raw):
            return ""
    except (TypeError, ValueError):
        pass
    return str(raw).strip()


def source_from_row(row: Any) -> str:
    def _get(key: str) -> Any:
        if isinstance(row, dict):
            return row.get(key)
        try:
            return row[key]
        except (KeyError, IndexError, TypeError):
            return None

    explicit = _text(_get("source"))
    if explicit:
        return explicit
    event_type = _text(_get("event_type"))
    return SOURCE_BY_EVENT_TYPE.get(event_type, "manual_csv")


def _normalize_rows(
    raw_rows: list[tuple[int, dict[str, Any]]],
    collector: _Collector,
    source_label: str | None = None,
) -> list[dict[str, Any]] | None:
    records: list[dict[str, Any]] = []
    label_prefix = f"{source_label}: " if source_label else ""
    parse_failed = False

    for row_number, raw in raw_rows:
        row_errors: list[str] = []

        timestamp = _parse_timestamp(raw.get("timestamp"))
        if timestamp is None:
            row_errors.append(
                f"{label_prefix}row {row_number}: invalid or naive timestamp"
            )

        ticker = _text(raw.get("ticker")).upper()
        if not ticker:
            row_errors.append(f"{label_prefix}row {row_number}: empty ticker")

        direction = _parse_direction(raw.get("direction"))
        if direction is None:
            row_errors.append(f"{label_prefix}row {row_number}: invalid direction")

        sentiment = math.nan
        if "sentiment" in raw:
            ok, sentiment = _parse_optional_float(raw.get("sentiment"))
            if not ok or (not math.isnan(sentiment) and not (-1.0 <= sentiment <= 1.0)):
                row_errors.append(
                    f"{label_prefix}row {row_number}: sentiment out of range [-1, 1]"
                )

        confidence = math.nan
        if "confidence" in raw:
            ok, confidence = _parse_optional_float(raw.get("confidence"))
            if not ok or (not math.isnan(confidence) and not (0.0 <= confidence <= 1.0)):
                row_errors.append(
                    f"{label_prefix}row {row_number}: confidence out of range [0, 1]"
                )

        available_at = pd.NaT
        available_raw = raw.get("available_at")
        if "available_at" in raw and _text(available_raw):
            parsed_available = _parse_timestamp(available_raw)
            if parsed_available is None:
                row_errors.append(
                    f"{label_prefix}row {row_number}: invalid or naive available_at"
                )
            else:
                available_at = parsed_available

        if row_errors:
            parse_failed = True
            for message in row_errors:
                collector.add(EXIT_LEAKAGE, message)
            continue

        assert timestamp is not None and direction is not None
        event_type = _text(raw.get("event_type"))
        explicit_source = _text(raw.get("source"))
        source = explicit_source or SOURCE_BY_EVENT_TYPE.get(event_type, "manual_csv")
        record = {
            "timestamp": timestamp,
            "ticker": ticker,
            "direction": int(direction),
            "sentiment": sentiment,
            "confidence": confidence,
            "event_type": event_type,
            "headline": _text(raw.get("headline")),
            "source": source,
            "available_at": available_at,
        }
        if available_at is not pd.NaT and available_at > timestamp:
            collector.add(
                EXIT_CAUSALITY,
                f"{label_prefix}row {row_number}: available_at after timestamp",
            )
        records.append(record)

    if parse_failed:
        return None
    return records


def _records_to_frame(records: list[dict[str, Any]]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=list(NEWS_COLUMNS))
    frame = pd.DataFrame(records, columns=list(NEWS_COLUMNS))
    frame["direction"] = frame["direction"].astype("int64")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame["available_at"] = pd.to_datetime(frame["available_at"], utc=True)
    return frame


def _build_summary(
    frame: pd.DataFrame | None,
    row_count: int,
    duplicate_count: int,
    dropped_duplicates: int,
    exit_code: int,
) -> dict:
    summary: dict[str, Any] = {
        "exit_code": exit_code,
        "row_count": row_count,
        "retained_rows": len(frame) if frame is not None else 0,
        "duplicate_count": duplicate_count,
        "dropped_duplicates": dropped_duplicates,
        "min_timestamp": None,
        "max_timestamp": None,
        "sources": [],
    }
    if frame is not None and len(frame) > 0:
        summary["min_timestamp"] = _iso_z(frame["timestamp"].min())
        summary["max_timestamp"] = _iso_z(frame["timestamp"].max())
        summary["sources"] = sorted(
            {str(value) for value in frame["source"].tolist() if str(value)}
        )
    return summary


def _deduplicate(
    records: list[dict[str, Any]],
    *,
    allow_duplicates: bool,
    collector: _Collector,
) -> tuple[list[dict[str, Any]], int, int]:
    seen: set[tuple[str, pd.Timestamp]] = set()
    kept: list[dict[str, Any]] = []
    duplicate_count = 0
    dropped = 0
    for index, record in enumerate(records, start=1):
        key = (record["ticker"], record["timestamp"])
        if key in seen:
            duplicate_count += 1
            if allow_duplicates:
                dropped += 1
            else:
                collector.add(
                    EXIT_DUPLICATE,
                    f"row {index}: duplicate (ticker,timestamp) {key[0]} {_iso_z(key[1])}",
                )
                kept.append(record)
            continue
        seen.add(key)
        kept.append(record)
    return kept, duplicate_count, dropped


def load_signals_timestamps(signals_path: Path) -> pd.Series:
    path = Path(signals_path)
    if not path.is_file():
        raise ValueError(f"signals file missing: {path.name}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"signals file unreadable: {exc}") from exc
    if not text.strip():
        raise ValueError("signals file is empty")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header:
        raise ValueError("signals header missing")
    header = [cell.strip() for cell in header]
    if "timestamp" not in header:
        raise ValueError("signals missing column: timestamp")
    ts_index = header.index("timestamp")
    timestamps: list[pd.Timestamp] = []
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        if ts_index >= len(row):
            raise ValueError("signals row missing timestamp")
        parsed = _parse_timestamp(row[ts_index])
        if parsed is None:
            raise ValueError("signals timestamp invalid or naive")
        timestamps.append(parsed)
    if not timestamps:
        raise ValueError("signals file has no rows")
    return pd.Series(pd.DatetimeIndex(timestamps))


def load_latest_signals(signals_path: Path) -> pd.Series:
    return load_signals_timestamps(signals_path)


def _resolve_last_signal_ts(last_signal_ts: Any) -> pd.Timestamp | None:
    if last_signal_ts is None:
        return None
    if isinstance(last_signal_ts, pd.Timestamp):
        return _parse_timestamp(last_signal_ts)
    if isinstance(last_signal_ts, str):
        return _parse_timestamp(last_signal_ts)
    return _parse_timestamp(last_signal_ts)


def _check_zero_hits(
    records: list[dict[str, Any]],
    *,
    signals_path: Path | None,
    last_signal_ts: Any,
    collector: _Collector,
) -> None:
    signal_series: pd.Series | None = None
    if signals_path is not None:
        try:
            signal_series = load_signals_timestamps(signals_path)
        except ValueError as exc:
            collector.add(EXIT_LEAKAGE, str(exc))
    if last_signal_ts is not None:
        parsed = _resolve_last_signal_ts(last_signal_ts)
        if parsed is None:
            collector.add(EXIT_LEAKAGE, "last_signal_ts invalid or naive")
        else:
            if signal_series is None or len(signal_series) == 0:
                signal_series = pd.Series(pd.DatetimeIndex([parsed]))
            else:
                signal_series = pd.concat(
                    [signal_series, pd.Series(pd.DatetimeIndex([parsed]))],
                    ignore_index=True,
                )
    if signal_series is None or len(signal_series) == 0 or not records:
        return
    news_min = min(record["timestamp"] for record in records)
    signal_max = pd.Timestamp(signal_series.max())
    if signal_max.tzinfo is None:
        collector.add(EXIT_LEAKAGE, "signal timestamp naive")
        return
    signal_max = signal_max.tz_convert("UTC")
    if news_min > signal_max:
        collector.add(
            EXIT_CAUSALITY,
            "no causal news match: earliest news timestamp is after last signal",
        )


def validate_news_csv(
    path: Path,
    *,
    signals_path: Path | None = None,
    last_signal_ts: pd.Timestamp | None = None,
    allow_duplicates: bool = False,
) -> ValidationReport:
    csv_path = Path(path)
    collector = _Collector()

    if not csv_path.is_file():
        collector.add(EXIT_FILE_OR_COLUMN, f"news file missing: {csv_path.name}")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    try:
        text = csv_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        collector.add(EXIT_FILE_OR_COLUMN, f"news file unreadable: {exc}")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    if not text.strip():
        collector.add(EXIT_LEAKAGE, "news file is empty")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    reader = csv.reader(io.StringIO(text))
    header_row = next(reader, None)
    if header_row is None or not any(cell.strip() for cell in header_row):
        collector.add(EXIT_LEAKAGE, "news header is empty")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)
    header = [cell.strip() for cell in header_row]
    missing = [column for column in REQUIRED_COLUMNS if column not in header]
    if missing:
        for column in missing:
            collector.add(EXIT_FILE_OR_COLUMN, f"news missing required column: {column}")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    raw_rows: list[tuple[int, dict[str, Any]]] = []
    row_number = 0
    malformed = False
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        row_number += 1
        if len(row) < len(header):
            collector.add(EXIT_LEAKAGE, f"row {row_number}: too few fields")
            malformed = True
            continue
        values = {column: row[index] for index, column in enumerate(header)}
        raw_rows.append((row_number, values))

    if malformed:
        return _field_report(
            collector, row_count=row_number, duplicate_count=0, dropped=0, frame=None
        )
    if row_number == 0:
        collector.add(EXIT_LEAKAGE, "news file has no data rows")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    records = _normalize_rows(raw_rows, collector)
    if records is None:
        return _field_report(
            collector, row_count=row_number, duplicate_count=0, dropped=0, frame=None
        )

    kept, duplicate_count, dropped = _deduplicate(
        records, allow_duplicates=allow_duplicates, collector=collector
    )
    _check_zero_hits(
        kept,
        signals_path=signals_path,
        last_signal_ts=last_signal_ts,
        collector=collector,
    )

    frame = _records_to_frame(kept)
    return _field_report(
        collector,
        row_count=row_number,
        duplicate_count=duplicate_count,
        dropped=dropped,
        frame=frame,
    )


def validate_news_frame(
    df: pd.DataFrame, *, source_label: str | None = None
) -> ValidationReport:
    collector = _Collector()
    if not isinstance(df, pd.DataFrame):
        collector.add(EXIT_FILE_OR_COLUMN, "news frame is not a DataFrame")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        for column in missing:
            collector.add(EXIT_FILE_OR_COLUMN, f"news frame missing required column: {column}")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)
    if len(df) == 0:
        collector.add(EXIT_LEAKAGE, "news frame has no data rows")
        return _field_report(collector, row_count=0, duplicate_count=0, dropped=0, frame=None)

    raw_rows = [
        (index, dict(record)) for index, record in enumerate(df.to_dict("records"), start=1)
    ]
    records = _normalize_rows(raw_rows, collector, source_label=source_label)
    if records is None:
        return _field_report(
            collector, row_count=len(df), duplicate_count=0, dropped=0, frame=None
        )
    kept, duplicate_count, _ = _deduplicate(
        records, allow_duplicates=False, collector=collector
    )
    frame = _records_to_frame(kept)
    return _field_report(
        collector,
        row_count=len(df),
        duplicate_count=duplicate_count,
        dropped=0,
        frame=frame,
    )


def _field_report(
    collector: _Collector,
    *,
    row_count: int,
    duplicate_count: int,
    dropped: int,
    frame: pd.DataFrame | None,
) -> ValidationReport:
    exit_code = collector.exit_code()
    return ValidationReport(
        exit_code=exit_code,
        errors=collector.errors(),
        row_count=row_count,
        duplicate_count=duplicate_count,
        dropped_duplicates=dropped,
        news_frame=frame,
        summary=_build_summary(
            frame, row_count, duplicate_count, dropped, exit_code
        ),
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="news_validator")
    parser.add_argument("--news", required=True, type=Path)
    parser.add_argument("--signals", type=Path, default=None)
    parser.add_argument("--last-signal-ts", default=None)
    parser.add_argument("--allow-duplicates", action="store_true")
    parser.add_argument("--json", action="store_true", dest="json_output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    last_signal_ts: pd.Timestamp | None = None
    if args.last_signal_ts is not None:
        parsed = _parse_timestamp(args.last_signal_ts)
        if parsed is None:
            collector = _Collector()
            collector.add(EXIT_LEAKAGE, "--last-signal-ts invalid or naive")
            report = _field_report(
                collector, row_count=0, duplicate_count=0, dropped=0, frame=None
            )
            return _emit_report(report, args.json_output)
        last_signal_ts = parsed

    report = validate_news_csv(
        args.news,
        signals_path=args.signals,
        last_signal_ts=last_signal_ts,
        allow_duplicates=args.allow_duplicates,
    )
    return _emit_report(report, args.json_output)


def _emit_report(report: ValidationReport, json_output: bool) -> int:
    if json_output:
        payload = {
            "exit_code": report.exit_code,
            "errors": report.errors,
            "summary": report.summary,
        }
        sys.stdout.write(
            json.dumps(
                payload,
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            + "\n"
        )
    else:
        if report.exit_code == EXIT_OK:
            sys.stdout.write(
                f"news_ok rows={report.summary['retained_rows']} "
                f"duplicates_dropped={report.dropped_duplicates}\n"
            )
    for message in report.errors:
        sys.stderr.write(f"{message}\n")
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
