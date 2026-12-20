"""Hybrid-A/B-News-Replay: Signals-Vertrag, Session-Proxy, Enrichment, Kohorten, Summary."""

from __future__ import annotations

import argparse
import csv
import io
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

from vol_pipeline import config_guard, news_validator

GROUP_KEYS = ("split", "cohort", "context_source")
COHORT_ORDER = (
    "raw_additive_signal",
    "in_context_aligned",
    "out_of_or_against_context",
)
CONTEXT_SOURCE_ORDER = (
    "all",
    "manual_csv",
    "sec_earnings",
    "alphavantage_news",
    "session_proxy",
)
SUMMARY_METRICS = (
    "signal_count",
    "coverage_pct",
    "win_rate",
    "avg_fwd_return_pct",
    "avg_label_max_move_atr",
    "median_holding_bars",
    "gross_pnl_usd",
    "fees_usd",
    "slippage_usd",
    "net_pnl_usd",
    "fee_to_gross_ratio",
    "max_dd_pct",
    "ko_count",
    "ko_rate",
)
SUMMARY_DELTAS = (
    "net_pnl_delta_vs_raw",
    "win_rate_delta_vs_raw",
    "ko_rate_delta_vs_raw",
)
DELTA_METRIC_MAP = (
    ("net_pnl_delta_vs_raw", "net_pnl_usd"),
    ("win_rate_delta_vs_raw", "win_rate"),
    ("ko_rate_delta_vs_raw", "ko_rate"),
)
NUMERIC_OPTIONAL_COLUMNS = (
    "confidence",
    "win",
    "fwd_return_pct",
    "label_max_move_atr",
    "gross_pnl_usd",
    "fees_usd",
    "slippage_usd",
    "net_pnl_usd",
    "holding_bars",
)
SIGNAL_REQUIRED_COLUMNS = ("timestamp", "ticker", "signal")


class ReplayError(Exception):
    def __init__(self, exit_code: int, message: str) -> None:
        self.exit_code = int(exit_code)
        self.public_message = str(message)
        super().__init__(self.public_message)


def _parse_timestamp_explicit(raw: Any) -> pd.Timestamp | None:
    if raw is None:
        return None
    if isinstance(raw, pd.Timestamp):
        if raw.tzinfo is None or pd.isna(raw):
            return None
        return raw.tz_convert("UTC")
    text = str(raw).strip()
    if not text:
        return None
    try:
        parsed = pd.Timestamp(text)
    except (ValueError, TypeError):
        return None
    if pd.isna(parsed) or parsed.tzinfo is None:
        return None
    return parsed.tz_convert("UTC")


def _parse_signal_strict(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, str):
        text = raw.strip()
        if text in ("-1", "0", "1"):
            return int(text)
        return None
    if isinstance(raw, int):
        return raw if raw in (-1, 0, 1) else None
    return None


def _parse_is_ko_values(values: list[Any]) -> tuple[list[float], list[int]]:
    parsed: list[float] = []
    invalid: list[int] = []
    for row_number, raw in enumerate(values, start=1):
        if hasattr(raw, "item") and not isinstance(raw, (str, bytes)):
            try:
                raw = raw.item()
            except (ValueError, TypeError):
                pass
        if raw is None:
            parsed.append(math.nan)
            continue
        if isinstance(raw, bool):
            parsed.append(1.0 if raw else 0.0)
            continue
        if isinstance(raw, (int, float)):
            number = float(raw)
            if math.isnan(number):
                parsed.append(math.nan)
            elif number in (0.0, 1.0):
                parsed.append(number)
            else:
                invalid.append(row_number)
            continue
        text = str(raw).strip().lower()
        if text in ("", "nan"):
            parsed.append(math.nan)
        elif text in ("true", "t", "1", "1.0"):
            parsed.append(1.0)
        elif text in ("false", "f", "0", "0.0"):
            parsed.append(0.0)
        else:
            invalid.append(row_number)
    return parsed, invalid


def _normalize_split_value(value: Any) -> str:
    if value is None:
        return "all"
    try:
        if pd.isna(value):
            return "all"
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or "all"


def _normalize_context_source(value: Any) -> str:
    if value is None:
        return "session_proxy"
    try:
        if pd.isna(value):
            return "session_proxy"
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or "session_proxy"


def load_signals(
    path: Path, *, min_confidence: float | None = None
) -> tuple[pd.DataFrame, dict]:
    signal_path = Path(path)
    if not signal_path.is_file():
        raise ReplayError(10, f"signals file not found: {signal_path.name}")
    try:
        text = signal_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise ReplayError(10, f"signals file unreadable: {signal_path.name}") from None
    if not text.strip():
        raise ReplayError(11, "signals file is empty")

    reader = csv.reader(io.StringIO(text))
    header_row = next(reader, None)
    if header_row is None or not any(cell.strip() for cell in header_row):
        raise ReplayError(11, "signals header is empty")
    header = [cell.strip() for cell in header_row]
    missing = [column for column in SIGNAL_REQUIRED_COLUMNS if column not in header]
    if missing:
        raise ReplayError(
            10, f"signals missing required columns: {', '.join(sorted(missing))}"
        )
    if min_confidence is not None and "confidence" not in header:
        raise ReplayError(1, "--min-confidence requires a confidence column")

    raw_rows: list[tuple[int, dict[str, Any]]] = []
    row_number = 0
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        row_number += 1
        if len(row) < len(header):
            raise ReplayError(11, f"signals row {row_number}: too few fields")
        raw_rows.append(
            (
                row_number,
                {column: row[index] for index, column in enumerate(header)},
            )
        )
    if not raw_rows:
        raise ReplayError(11, "signals file has 0 rows")

    errors: list[str] = []
    records: list[dict[str, Any]] = []
    for row_number, raw in raw_rows:
        timestamp = _parse_timestamp_explicit(raw.get("timestamp"))
        if timestamp is None:
            errors.append(
                f"signals row {row_number}: invalid or naive timestamp"
            )
        ticker = str(raw.get("ticker") or "").strip().upper()
        if not ticker:
            errors.append(f"signals row {row_number}: empty ticker")
        signal = _parse_signal_strict(raw.get("signal"))
        if signal is None:
            errors.append(f"signals row {row_number}: invalid signal value")
        if timestamp is None or not ticker or signal is None:
            continue
        record: dict[str, Any] = {}
        for column in header:
            if column == "timestamp":
                record[column] = timestamp
            elif column == "ticker":
                record[column] = ticker
            elif column == "signal":
                record[column] = int(signal)
            else:
                record[column] = raw.get(column, "")
        records.append(record)
    if errors:
        raise ReplayError(11, "; ".join(sorted(errors)))

    frame = pd.DataFrame(records, columns=header)
    if "is_ko" in frame.columns:
        parsed_is_ko, invalid_is_ko = _parse_is_ko_values(
            frame["is_ko"].tolist()
        )
        if invalid_is_ko:
            raise ReplayError(
                11,
                "signals invalid is_ko value in row(s): "
                + ", ".join(str(row) for row in invalid_is_ko),
            )
        frame["is_ko"] = pd.Series(
            parsed_is_ko, index=frame.index, dtype="float64"
        )
    for column in NUMERIC_OPTIONAL_COLUMNS:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if "split" in frame.columns:
        frame["split"] = [
            _normalize_split_value(value) for value in frame["split"].tolist()
        ]
    else:
        frame["split"] = "all"

    duplicated = frame.duplicated(subset=["ticker", "timestamp"], keep=False)
    if bool(duplicated.any()):
        duplicate_rows = frame[duplicated].sort_values(
            ["ticker", "timestamp"], kind="mergesort"
        )
        first = duplicate_rows.iloc[0]
        raise ReplayError(
            12,
            "signals duplicate (ticker, timestamp): "
            f"{first['ticker']} {first['timestamp'].strftime('%Y-%m-%dT%H:%M:%SZ')}",
        )

    rows_before = int(len(frame))
    nonzero_mask = frame["signal"] != 0
    filtered_zero = int((~nonzero_mask).sum())
    frame = frame.loc[nonzero_mask].copy()

    filtered_confidence = 0
    if min_confidence is not None:
        confidence_values = pd.to_numeric(frame["confidence"], errors="coerce")
        keep_mask = confidence_values.notna() & (
            confidence_values >= float(min_confidence)
        )
        filtered_confidence = int((~keep_mask).sum())
        frame = frame.loc[keep_mask].copy()

    rows_after = int(len(frame))
    frame = frame.sort_values(
        ["timestamp", "ticker"], kind="mergesort"
    ).reset_index(drop=True)
    stats = {
        "rows_before": rows_before,
        "rows_after": rows_after,
        "filtered_zero": filtered_zero,
        "filtered_confidence": filtered_confidence,
    }
    return frame, stats


def _parse_hhmm(value: str) -> int:
    parts = str(value).strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"invalid session time: {value}")
    hour = int(parts[0])
    minute = int(parts[1])
    if hour < 0 or hour > 24 or minute < 0 or minute >= 60:
        raise ValueError(f"invalid session time: {value}")
    return hour * 60 + minute


def session_proxy_direction(
    timestamps: pd.Series,
    signals: pd.Series,
    *,
    timezone: str = "America/New_York",
    weekdays: tuple[int, ...] = (0, 1, 2, 3, 4),
    session_start: str = "09:30",
    session_end: str = "16:00",
) -> pd.Series:
    if not isinstance(timestamps, pd.Series):
        timestamps = pd.Series(timestamps)
    timestamp_series = pd.to_datetime(timestamps, utc=True)
    if not isinstance(timestamp_series, pd.Series):
        timestamp_series = pd.Series(timestamp_series, index=timestamps.index)
    if not isinstance(signals, pd.Series):
        signal_series = pd.Series(signals, index=timestamps.index)
    else:
        signal_series = signals
        if not signal_series.index.equals(timestamps.index):
            signal_series = signal_series.reindex(timestamps.index)

    local = timestamp_series.dt.tz_convert(ZoneInfo(timezone))
    weekday_ok = local.dt.weekday.isin([int(day) for day in weekdays])
    minutes = local.dt.hour * 60 + local.dt.minute
    start_minute = _parse_hhmm(session_start)
    end_minute = _parse_hhmm(session_end)
    time_ok = (minutes >= start_minute) & (minutes < end_minute)
    inside = (weekday_ok & time_ok).eq(True)
    values = pd.to_numeric(signal_series, errors="coerce")
    result = values.where(inside, 0)
    result = result.where(result.notna(), 0)
    return result.astype("int64").rename("context_direction")


def _normalize_news(
    news_df: pd.DataFrame,
    source_priority: Sequence[str],
) -> pd.DataFrame:
    news = news_df.copy()
    news["timestamp"] = pd.to_datetime(news["timestamp"], utc=True)
    news["ticker"] = news["ticker"].astype(str).str.strip().str.upper()
    news["direction"] = pd.to_numeric(news["direction"], errors="coerce")
    news = news.loc[news["timestamp"].notna() & news["direction"].notna()].copy()
    news["source"] = [
        news_validator.source_from_row(record)
        for record in news.to_dict("records")
    ]
    priority_rank = {
        str(name): index for index, name in enumerate(source_priority)
    }
    news["_source_rank"] = news["source"].map(
        lambda value: priority_rank.get(str(value), len(priority_rank))
    )
    news["_order"] = list(range(len(news)))
    news = news.sort_values(
        ["ticker", "timestamp", "_source_rank", "source", "_order"],
        kind="mergesort",
    )
    news = news.drop_duplicates(subset=["ticker", "timestamp"], keep="first")
    news = news.reset_index(drop=True)
    right = pd.DataFrame(
        {
            "timestamp": news["timestamp"],
            "ticker": news["ticker"],
            "news_direction": news["direction"].astype("int64"),
            "news_source": news["source"].astype(str),
            "news_timestamp": news["timestamp"],
        }
    )
    return right.sort_values(
        ["timestamp", "ticker"], kind="mergesort"
    ).reset_index(drop=True)


def enrich_signals(
    signals_df: pd.DataFrame,
    news_df: pd.DataFrame | None,
    *,
    max_lookback_minutes: int = 240,
    direction: str = "backward",
    source_priority: tuple[str, ...] = (
        "manual_csv",
        "sec_earnings",
        "alphavantage_news",
    ),
) -> pd.DataFrame:
    if direction != "backward":
        raise ValueError("only direction='backward' is supported")
    signals = signals_df.copy()
    signals["timestamp"] = pd.to_datetime(signals["timestamp"], utc=True)
    signals["ticker"] = signals["ticker"].astype(str).str.strip().str.upper()
    signals = signals.sort_values(
        ["timestamp", "ticker"], kind="mergesort"
    ).reset_index(drop=True)

    if signals.empty:
        empty = signals.copy()
        empty["context_direction"] = pd.Series(dtype="int64")
        empty["context_source"] = pd.Series(dtype="object")
        empty["news_timestamp"] = pd.Series(dtype="datetime64[ns, UTC]")
        return empty

    if news_df is None or len(news_df) == 0:
        merged = signals.copy()
        proxy = session_proxy_direction(merged["timestamp"], merged["signal"])
        merged["context_direction"] = proxy.to_numpy(dtype="int64")
        merged["context_source"] = "session_proxy"
        merged["news_timestamp"] = pd.Series(
            pd.NaT, index=merged.index, dtype="datetime64[ns, UTC]"
        )
        return merged.reset_index(drop=True)

    right = _normalize_news(news_df, source_priority)
    merged = pd.merge_asof(
        signals,
        right,
        on="timestamp",
        by="ticker",
        direction="backward",
        tolerance=pd.Timedelta(minutes=max_lookback_minutes),
        allow_exact_matches=True,
    )
    news_timestamp = pd.to_datetime(merged["news_timestamp"], utc=True)
    has_news = news_timestamp.notna()
    proxy = session_proxy_direction(merged["timestamp"], merged["signal"])
    context_direction = proxy.astype("int64").reset_index(drop=True)
    if bool(has_news.any()):
        news_direction = pd.to_numeric(
            merged["news_direction"], errors="coerce"
        ).reset_index(drop=True)
        context_direction.loc[has_news.to_numpy()] = news_direction.loc[
            has_news.to_numpy()
        ].astype("int64")
    context_source = pd.Series(
        "session_proxy", index=merged.index, dtype="object"
    )
    if bool(has_news.any()):
        context_source.loc[has_news] = merged.loc[has_news, "news_source"].astype(
            str
        )
    merged["context_direction"] = context_direction.to_numpy(dtype="int64")
    merged["context_source"] = context_source.to_numpy()
    merged["news_timestamp"] = news_timestamp
    merged = merged.drop(columns=["news_direction", "news_source"], errors="ignore")
    return merged.reset_index(drop=True)


def cohort_label(signal: Any, context_direction: Any) -> Any:
    if isinstance(signal, pd.Series) or isinstance(context_direction, pd.Series):
        sig = pd.to_numeric(
            signal if isinstance(signal, pd.Series) else pd.Series(signal),
            errors="coerce",
        )
        ctx = pd.to_numeric(
            context_direction
            if isinstance(context_direction, pd.Series)
            else pd.Series(context_direction, index=sig.index),
            errors="coerce",
        )
        aligned = (ctx == sig) & (ctx != 0) & ctx.notna() & sig.notna()
        labels = [
            "in_context_aligned" if bool(value) else "out_of_or_against_context"
            for value in aligned.tolist()
        ]
        return pd.Series(labels, index=sig.index, dtype="object")
    try:
        sig_value = float(signal)
        ctx_value = float(context_direction)
    except (TypeError, ValueError):
        return "out_of_or_against_context"
    if math.isnan(sig_value) or math.isnan(ctx_value):
        return "out_of_or_against_context"
    if ctx_value == sig_value and ctx_value != 0.0:
        return "in_context_aligned"
    return "out_of_or_against_context"


def _aggregate_metrics(
    group: pd.DataFrame, portfolio_value_usd: float, *, baseline: bool
) -> dict[str, Any]:
    metrics: dict[str, Any] = {name: float("nan") for name in SUMMARY_METRICS}
    metrics["signal_count"] = int(len(group))
    if baseline:
        metrics["coverage_pct"] = 100.0
    elif "context_direction" in group.columns:
        covered = int(group["context_direction"].notna().sum())
        metrics["coverage_pct"] = (
            float(covered) / float(len(group)) * 100.0 if len(group) else float("nan")
        )
    else:
        metrics["coverage_pct"] = 100.0

    def numeric(column: str) -> pd.Series | None:
        if column not in group.columns:
            return None
        return pd.to_numeric(group[column], errors="coerce")

    win_values = numeric("win")
    if win_values is not None and bool(win_values.notna().any()):
        metrics["win_rate"] = float(win_values.mean(skipna=True) * 100.0)

    fwd_values = numeric("fwd_return_pct")
    if fwd_values is not None and bool(fwd_values.notna().any()):
        metrics["avg_fwd_return_pct"] = float(fwd_values.mean(skipna=True))

    atr_values = numeric("label_max_move_atr")
    if atr_values is not None and bool(atr_values.notna().any()):
        metrics["avg_label_max_move_atr"] = float(atr_values.mean(skipna=True))

    holding_values = numeric("holding_bars")
    if holding_values is not None and bool(holding_values.notna().any()):
        metrics["median_holding_bars"] = float(holding_values.median(skipna=True))

    gross_values = numeric("gross_pnl_usd")
    gross_sum: float | None = None
    if gross_values is not None:
        value = gross_values.sum(min_count=1)
        if pd.notna(value):
            gross_sum = float(value)
            metrics["gross_pnl_usd"] = gross_sum

    fees_values = numeric("fees_usd")
    fees_sum: float | None = None
    if fees_values is not None:
        value = fees_values.sum(min_count=1)
        if pd.notna(value):
            fees_sum = float(value)
            metrics["fees_usd"] = fees_sum

    slippage_values = numeric("slippage_usd")
    if slippage_values is not None:
        value = slippage_values.sum(min_count=1)
        if pd.notna(value):
            metrics["slippage_usd"] = float(value)

    net_values = numeric("net_pnl_usd")
    if net_values is not None:
        value = net_values.sum(min_count=1)
        if pd.notna(value):
            metrics["net_pnl_usd"] = float(value)
        ordered_group = group.sort_values("timestamp", kind="mergesort")
        ordered_net = pd.to_numeric(
            ordered_group["net_pnl_usd"], errors="coerce"
        ).dropna()
        if not ordered_net.empty and portfolio_value_usd > 0.0:
            equity = float(portfolio_value_usd) + ordered_net.cumsum()
            running_max = equity.cummax()
            running_max = running_max.where(
                running_max >= float(portfolio_value_usd),
                float(portfolio_value_usd),
            )
            drawdowns = equity - running_max
            worst = float(drawdowns.min())
            metrics["max_dd_pct"] = (
                abs(min(0.0, worst)) / float(portfolio_value_usd) * 100.0
            )

    if (
        gross_sum is not None
        and fees_sum is not None
        and gross_sum > 0.0
    ):
        metrics["fee_to_gross_ratio"] = float(fees_sum) / float(gross_sum)

    if "is_ko" in group.columns:
        raw_ko = group["is_ko"]
        if raw_ko.dtype == bool:
            valid = raw_ko.dropna().astype(float)
            if not valid.empty:
                metrics["ko_count"] = float(valid.sum())
                metrics["ko_rate"] = float(valid.mean() * 100.0)
        else:
            numeric_ko = pd.to_numeric(raw_ko, errors="coerce")
            valid = numeric_ko.dropna()
            if not valid.empty and bool(valid.isin([0, 1]).all()):
                metrics["ko_count"] = float(valid.sum())
                metrics["ko_rate"] = float(valid.mean() * 100.0)

    return metrics


def build_summary(
    enriched: pd.DataFrame, *, config: dict, by_ticker: bool = False
) -> pd.DataFrame:
    columns = (
        list(GROUP_KEYS)
        + (["ticker"] if by_ticker else [])
        + list(SUMMARY_METRICS)
        + list(SUMMARY_DELTAS)
    )
    if not isinstance(enriched, pd.DataFrame) or enriched.empty:
        return pd.DataFrame(columns=columns)

    frame = enriched.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame["ticker"] = frame["ticker"].astype(str).str.strip().str.upper()
    if "split" in frame.columns:
        frame["split"] = [
            _normalize_split_value(value) for value in frame["split"].tolist()
        ]
    else:
        frame["split"] = "all"
    if "context_source" not in frame.columns:
        frame["context_source"] = "session_proxy"
    frame["context_source"] = [
        _normalize_context_source(value)
        for value in frame["context_source"].tolist()
    ]
    if "context_direction" not in frame.columns:
        frame["context_direction"] = 0

    stress_cfg = config.get("stress") if isinstance(config, dict) else None
    portfolio = 100000.0
    if isinstance(stress_cfg, dict) and stress_cfg.get("portfolio_value_usd") is not None:
        portfolio = float(stress_cfg["portfolio_value_usd"])

    base_keys = ["split"] + (["ticker"] if by_ticker else [])
    rows: list[dict[str, Any]] = []

    for keys, group in frame.groupby(base_keys, sort=True, dropna=False):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        row: dict[str, Any] = {
            "split": str(key_tuple[0]),
            "cohort": "raw_additive_signal",
            "context_source": "all",
        }
        if by_ticker:
            row["ticker"] = str(key_tuple[1])
        ordered = group.sort_values("timestamp", kind="mergesort")
        row.update(_aggregate_metrics(ordered, portfolio, baseline=True))
        rows.append(row)

    frame["_cohort"] = cohort_label(frame["signal"], frame["context_direction"])
    context_keys = base_keys + ["context_source", "_cohort"]
    for keys, group in frame.groupby(context_keys, sort=True, dropna=False):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        source = str(key_tuple[-2])
        cohort = str(key_tuple[-1])
        row = {
            "split": str(key_tuple[0]),
            "cohort": cohort,
            "context_source": source,
        }
        if by_ticker:
            row["ticker"] = str(key_tuple[1])
        ordered = group.sort_values("timestamp", kind="mergesort")
        row.update(_aggregate_metrics(ordered, portfolio, baseline=False))
        rows.append(row)

    result = pd.DataFrame(rows, columns=columns)
    for delta_column, _ in DELTA_METRIC_MAP:
        result[delta_column] = float("nan")

    raw_lookup: dict[tuple[str, str | None], dict[str, Any]] = {}
    for record in result.to_dict("records"):
        if (
            record.get("cohort") == "raw_additive_signal"
            and record.get("context_source") == "all"
        ):
            key = (
                str(record.get("split")),
                str(record.get("ticker")) if by_ticker else None,
            )
            raw_lookup[key] = {
                metric: record.get(metric) for _, metric in DELTA_METRIC_MAP
            }

    for index, record in result.iterrows():
        key = (
            str(record.get("split")),
            str(record.get("ticker")) if by_ticker else None,
        )
        raw_values = raw_lookup.get(key, {})
        for delta_column, metric in DELTA_METRIC_MAP:
            current = record.get(metric)
            raw_value = raw_values.get(metric, float("nan"))
            if pd.isna(current) or pd.isna(raw_value):
                result.at[index, delta_column] = float("nan")
            else:
                result.at[index, delta_column] = float(current) - float(raw_value)

    cohort_rank = {name: index for index, name in enumerate(COHORT_ORDER)}
    source_rank = {name: index for index, name in enumerate(CONTEXT_SOURCE_ORDER)}
    result["_cohort_rank"] = result["cohort"].map(
        lambda value: cohort_rank.get(str(value), len(cohort_rank))
    )
    result["_source_rank"] = result["context_source"].map(
        lambda value: source_rank.get(str(value), len(source_rank))
    )
    sort_columns = [
        "split",
        "_cohort_rank",
        "cohort",
        "_source_rank",
        "context_source",
    ] + (["ticker"] if by_ticker else [])
    result = (
        result.sort_values(sort_columns, kind="mergesort")
        .drop(columns=["_cohort_rank", "_source_rank"])
        .reset_index(drop=True)
    )
    return result[columns]


def _derive_signal_origin(signals: pd.DataFrame) -> str:
    if "signal_origin" in signals.columns:
        values = [
            str(value).strip()
            for value in signals["signal_origin"].dropna().tolist()
            if str(value).strip()
        ]
        if values:
            return values[0]
    return "unknown"


def replay(
    signals_path: Path,
    news_path: Path | None,
    *,
    config: dict,
    min_confidence: float | None = None,
    by_ticker: bool = False,
    allow_duplicates: bool = False,
) -> tuple[pd.DataFrame, dict]:
    signals, filter_stats = load_signals(
        Path(signals_path), min_confidence=min_confidence
    )

    resolved_news_path: Path | None
    if news_path is None or str(news_path) == "-":
        resolved_news_path = None
    else:
        resolved_news_path = Path(news_path)

    news_frame: pd.DataFrame | None = None
    if resolved_news_path is not None:
        last_signal_ts = (
            signals["timestamp"].max() if len(signals) > 0 else None
        )
        report = news_validator.validate_news_csv(
            resolved_news_path,
            last_signal_ts=last_signal_ts,
            allow_duplicates=allow_duplicates,
        )
        if report.exit_code != 0:
            message = "; ".join(report.errors) or "news validation failed"
            raise ReplayError(report.exit_code, message)
        news_frame = report.news_frame

    replay_cfg = config.get("replay", {}) if isinstance(config, dict) else {}
    max_lookback = int(replay_cfg.get("max_lookback_minutes", 240))
    priority = tuple(
        replay_cfg.get(
            "news_source_priority",
            ("manual_csv", "sec_earnings", "alphavantage_news"),
        )
    )
    enriched = enrich_signals(
        signals,
        news_frame,
        max_lookback_minutes=max_lookback,
        direction="backward",
        source_priority=priority,
    )
    summary = build_summary(enriched, config=config, by_ticker=by_ticker)

    source_mix = {name: 0 for name in CONTEXT_SOURCE_ORDER}
    if "context_source" in enriched.columns and len(enriched) > 0:
        counts = enriched["context_source"].astype(str).value_counts()
        for name, count in counts.items():
            source_mix[str(name)] = int(count)
    source_mix["all"] = int(len(enriched))
    metadata = {
        "filter_stats": dict(filter_stats),
        "signal_count": int(len(signals)),
        "news_count": int(len(news_frame)) if news_frame is not None else 0,
        "enriched_rows": int(len(enriched)),
        "source_mix": dict(sorted(source_mix.items())),
        "signal_origin": _derive_signal_origin(signals),
        "by_ticker": bool(by_ticker),
    }
    return summary, metadata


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
    return str(value)


def write_summary_csv(
    summary_df: pd.DataFrame,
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
    columns = [str(column) for column in summary_df.columns]
    cohort_rank = {name: index for index, name in enumerate(COHORT_ORDER)}
    source_rank = {name: index for index, name in enumerate(CONTEXT_SOURCE_ORDER)}

    def sort_key(record: dict[str, Any]) -> tuple:
        return (
            str(record.get("split", "")),
            cohort_rank.get(str(record.get("cohort", "")), len(cohort_rank)),
            str(record.get("cohort", "")),
            source_rank.get(
                str(record.get("context_source", "")), len(source_rank)
            ),
            str(record.get("context_source", "")),
            str(record.get("ticker", "")),
        )

    rows = sorted(summary_df.to_dict("records"), key=sort_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(columns)
        for record in rows:
            writer.writerow(
                [_format_csv_value(record.get(column)) for column in columns]
            )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="news_ab_replay")
    parser.add_argument("--signals", required=True, type=Path)
    parser.add_argument("--news", default=None)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--summary-out", required=True, type=Path)
    parser.add_argument("--by-ticker", action="store_true")
    parser.add_argument("--min-confidence", type=float, default=None)
    parser.add_argument("--allow-duplicates", action="store_true")
    return parser


def _load_config(path: Path) -> dict:
    loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        config = _load_config(args.config)
    except Exception as exc:
        sys.stderr.write(f"config error: {exc}\n")
        return 1
    news_path = None if args.news in (None, "-") else Path(args.news)
    core_root, extra_protected = config_guard.write_guard_from_config(
        config, Path.cwd()
    )
    try:
        config_guard.assert_writable_target(
            Path(args.summary_out),
            core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    try:
        summary, _ = replay(
            args.signals,
            news_path,
            config=config,
            min_confidence=args.min_confidence,
            by_ticker=args.by_ticker,
            allow_duplicates=args.allow_duplicates,
        )
        write_summary_csv(
            summary,
            args.summary_out,
            core_root=core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    except ReplayError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return exc.exit_code
    except Exception:
        sys.stderr.write("replay failed\n")
        return 1
    sys.stdout.write(f"replay_ok rows={len(summary)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
