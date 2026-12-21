"""Thesis-Event-Study (A38): Zeitachse, Kennzahlen, Summary, Report, Artefakte."""

from __future__ import annotations

import argparse
import bisect
import copy
import hashlib
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vol_pipeline import __version__, config_guard, thesis_rules
from vol_pipeline.sources import common

DEFAULT_OUT_DIR = "artifacts/thesis"
EVENT_OFFSETS = tuple(range(-14, 6))
IV_SOURCES = (
    "dolt_options_eod",
    "alpaca_indicative",
    "market_iv_snapshot",
    "proxy_not_iv",
    "theoretical_model",
)
EVIDENCE_LEVELS = ("market_iv", "proxy_not_iv", "theoretical_model", "missing")
TIMELINE_COLUMNS = (
    "event_id",
    "ticker",
    "event_timestamp",
    "event_date",
    "t0_date",
    "quarter",
    "split",
    "is_oot_ticker",
    "offset",
    "trading_date",
    "vol_regime",
    "risk_regime",
    "regime",
    "iv_source",
    "evidence_level",
    "iv_value",
    "proxy_value",
    "model_value",
    "underlying_open",
    "underlying_close",
    "gap_pct",
)
EVENTS_COLUMNS = (
    "event_id",
    "ticker",
    "event_timestamp",
    "event_date",
    "t0_date",
    "quarter",
    "split",
    "is_oot_ticker",
    "vol_regime",
    "risk_regime",
    "regime",
    "iv_source",
    "evidence_level",
    "ramp_abs",
    "ramp_rel",
    "ramp_slope_per_day",
    "ramp_positive_days_share",
    "crush_pct",
    "crush_drop_abs",
    "crush_half_life_days",
    "expected_move_pct",
    "realized_move_pct",
    "earnings_gap_pct",
    "realized_vs_expected_ratio",
    "n_obs_pre",
    "n_obs_post",
    "coverage_pre_pct",
    "coverage_post_pct",
)
SUMMARY_COLUMNS = (
    "split",
    "ticker",
    "quarter",
    "regime",
    "iv_source",
    "evidence_level",
    "metric",
    "event_window",
    "n_events",
    "n_obs",
    "coverage_pct",
    "mean",
    "median",
    "p10",
    "p25",
    "p75",
    "p90",
    "min",
    "max",
    "unit",
    "notes",
)
ARTIFACTS = (
    "event_study_summary.csv",
    "event_study_timeline.csv",
    "event_study_events.csv",
    "event_study_report.md",
    "event_study_ramp_curves.png",
    "event_study_crush_distribution.png",
)
MANIFEST_NAME = "event_study_manifest.json"
EVENT_STUDY_TITLE = "# Thesis Event-Study (A38)"
NOTES_SKIPNA = "skipna_without_zero_imputation"

METRIC_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("pre_earnings_ramp_abs", "ramp_abs", "T-14..T-1", "vol_points"),
    ("pre_earnings_ramp_rel", "ramp_rel", "T-14..T-1", "ratio"),
    (
        "pre_earnings_ramp_slope_per_day",
        "ramp_slope_per_day",
        "T-14..T-1",
        "vol_points_per_day",
    ),
    (
        "pre_earnings_ramp_positive_days_share",
        "ramp_positive_days_share",
        "T-14..T-1",
        "ratio",
    ),
    ("post_earnings_crush_pct", "crush_pct", "T-1..T0..T+5", "pct"),
    (
        "post_earnings_crush_drop_abs",
        "crush_drop_abs",
        "T-1..T0..T+5",
        "vol_points",
    ),
    (
        "post_earnings_crush_half_life_days",
        "crush_half_life_days",
        "T-1..T0..T+5",
        "trading_days",
    ),
    ("expected_move_pct", "expected_move_pct", "T-1", "pct"),
    ("realized_move_pct", "realized_move_pct", "T-1..T0", "pct"),
    ("earnings_gap_pct", "earnings_gap_pct", "T-1..T0", "pct"),
    (
        "realized_vs_expected_ratio",
        "realized_vs_expected_ratio",
        "T-1..T0",
        "ratio",
    ),
)
METRIC_NAMES = tuple(spec[0] for spec in METRIC_SPECS)
_METRIC_RANK = {name: index for index, name in enumerate(METRIC_NAMES)}
_EVIDENCE_RANK = {name: index for index, name in enumerate(EVIDENCE_LEVELS)}
_MARKET_SOURCES = frozenset(
    ("dolt_options_eod", "alpaca_indicative", "market_iv_snapshot")
)
_THEORETICAL_SOURCE = "theoretical_model"
_PROXY_SOURCE = "proxy_not_iv"
_SOURCE_ALIASES = {
    "dolt_vol": "dolt_options_eod",
    "dolt_options_eod": "dolt_options_eod",
    "alpaca_indicative": "alpaca_indicative",
    "market_iv_snapshot": "market_iv_snapshot",
    "proxy_not_iv": "proxy_not_iv",
    "theoretical_model": "theoretical_model",
}
_EVIDENCE_VALUE_COLUMN = {
    "market_iv": "iv_value",
    "proxy_not_iv": "proxy_value",
    "theoretical_model": "model_value",
    "missing": None,
}
_SOURCE_FILES = (
    "sec_earnings/earnings_events.csv",
    "yahoo/ohlcv.csv",
    "dolt_options/option_chain.csv",
    "realized_vol_proxy/realized_vol_proxy.csv",
    "cboe_vix/vix.csv",
)
_ABS_UNIX_PATH_RE = re.compile(r"(^|[\s=:'\"(\[{,])/(?:[^\s'\"`,;()\[\]{}]+)")
_ABS_WIN_PATH_RE = re.compile(
    r"(^|[\s=:'\"(\[{,])[A-Za-z]:\\[^\s'\"`,;()\[\]{}]+"
)


class EventStudyError(Exception):
    """Fehler der Event-Study (Exit 1 Regeln/Datenmodus, 10 Quelle, 11 Daten, 12 Pfad)."""

    def __init__(
        self, exit_code: int = 10, message: str = "event study error"
    ) -> None:
        self.exit_code = int(exit_code)
        self.public_message = _scrub_artifact_text(message)
        super().__init__(self.public_message)


# --- Redaktion/Formatierung --------------------------------------------------


def _redact_absolute_paths(text: str) -> str:
    redacted = _ABS_WIN_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", str(text)
    )
    return _ABS_UNIX_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", redacted
    )


def _scrub_artifact_text(text: Any) -> str:
    return _redact_absolute_paths(common.scrub_text(str(text)))


def _redact_paths_in_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _redact_paths_in_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_paths_in_value(item) for item in value]
    if isinstance(value, str):
        return _redact_absolute_paths(value)
    return value


def _sanitize_recursive(value: Any) -> Any:
    # common.scrub_mapping redigiert Secret-Keys/-Zuweisungen; danach Pfade.
    return _redact_paths_in_value(common.scrub_mapping(value))


def _json_safe(value: Any) -> Any:
    if isinstance(value, Mapping):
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


def _value_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    return True


def _finite(value: Any) -> float:
    if value is None or isinstance(value, bool):
        return math.nan
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return math.nan
        try:
            number = float(text)
        except ValueError:
            return math.nan
    else:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return math.nan
    return number if math.isfinite(number) else math.nan


def _safe_ratio(numerator: float, denominator: float) -> float:
    if not math.isfinite(numerator) or not math.isfinite(denominator):
        return math.nan
    if denominator == 0.0:
        return math.nan
    return numerator / denominator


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
    return _scrub_artifact_text(value).replace("|", "\\|").replace("\n", " ")


def _format_meta_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(
            _scrub_artifact_text_json(value), sort_keys=True, ensure_ascii=False
        ).replace("|", "\\|")
    return _format_md_value(value)


def _scrub_artifact_text_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _scrub_artifact_text_json(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_scrub_artifact_text_json(item) for item in value]
    if isinstance(value, str):
        return _scrub_artifact_text(value)
    return value


# --- IV-Quellen & Evidenz ----------------------------------------------------


def normalize_iv_source(raw: Any) -> str:
    """Normalisiert iv_source; dolt_vol -> dolt_options_eod, Unbekanntes -> Fehler(1)."""
    text = str(raw or "").strip().lower()
    if text not in _SOURCE_ALIASES:
        raise EventStudyError(1, "unknown iv_source")
    return _SOURCE_ALIASES[text]


def evidence_level_for_source(source: Any) -> str:
    normalized = normalize_iv_source(source)
    if normalized in _MARKET_SOURCES:
        return "market_iv"
    if normalized == _PROXY_SOURCE:
        return "proxy_not_iv"
    if normalized == _THEORETICAL_SOURCE:
        return "theoretical_model"
    raise EventStudyError(1, "unknown iv_source")


def assert_no_proxy_as_iv(frame: pd.DataFrame) -> None:
    """Harte Trennung: proxy_not_iv darf niemals iv_value/evidence_level=market_iv tragen."""
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return
    src = (
        frame["iv_source"].astype(str)
        if "iv_source" in frame.columns
        else pd.Series([""] * len(frame), index=frame.index)
    )
    ev = (
        frame["evidence_level"].astype(str)
        if "evidence_level" in frame.columns
        else pd.Series([""] * len(frame), index=frame.index)
    )
    has_iv = (
        frame["iv_value"].map(_value_present)
        if "iv_value" in frame.columns
        else pd.Series([False] * len(frame), index=frame.index)
    )
    proxy_mask = (src == _PROXY_SOURCE) | (ev == "proxy_not_iv")
    if bool((proxy_mask & has_iv).any()):
        raise EventStudyError(1, "proxy_not_iv must never be reported as IV")
    if bool(((src == _PROXY_SOURCE) & (ev == "market_iv")).any()):
        raise EventStudyError(1, "proxy_not_iv must never be reported as IV")


# --- Rules-Helfer ------------------------------------------------------------


def _event_study_config(rules: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(rules, Mapping):
        raise EventStudyError(1, "invalid rules: root must be an object")
    cfg = rules.get("event_study")
    if not isinstance(cfg, Mapping):
        raise EventStudyError(1, "invalid rules: missing event_study")
    return dict(cfg)


def _window_offsets(rules: Mapping[str, Any]) -> tuple[int, int]:
    cfg = _event_study_config(rules)
    pre = cfg.get("window_pre")
    post = cfg.get("window_post")
    if isinstance(pre, bool) or not isinstance(pre, int) or pre <= 0:
        raise EventStudyError(1, "invalid rules: event_study.window_pre")
    if isinstance(post, bool) or not isinstance(post, int) or post < 0:
        raise EventStudyError(1, "invalid rules: event_study.window_post")
    return pre, post


def _regime_config(rules: Mapping[str, Any]) -> tuple[float, float]:
    cfg = _event_study_config(rules)
    regimes = cfg.get("regimes")
    if not isinstance(regimes, Mapping):
        raise EventStudyError(1, "invalid rules: missing event_study.regimes")
    vix_low_max = _finite(regimes.get("vix_low_max"))
    risk_change = _finite(regimes.get("risk_off_vix_change_5d_pct"))
    if not math.isfinite(vix_low_max) or not math.isfinite(risk_change):
        raise EventStudyError(1, "invalid rules: event_study.regimes")
    return vix_low_max, risk_change


def _source_priority(rules: Mapping[str, Any]) -> list[str]:
    cfg = _event_study_config(rules)
    raw = cfg.get("iv_source_priority")
    if not isinstance(raw, list) or not raw:
        return list(IV_SOURCES)
    priority: list[str] = []
    for item in raw:
        normalized = normalize_iv_source(item)
        if normalized not in priority:
            priority.append(normalized)
    return priority or list(IV_SOURCES)


def _source_rank_map(rules: Mapping[str, Any]) -> dict[str, int]:
    priority = _source_priority(rules)
    return {source: index for index, source in enumerate(priority)}


def _source_rank(source: str, rank_map: Mapping[str, int]) -> int:
    return int(rank_map.get(str(source), len(rank_map) + 1))


# --- Kalender & Offsets ------------------------------------------------------


def build_trading_calendar(ohlcv: pd.DataFrame) -> dict[str, list[str]]:
    """Handelskalender = sortierte distinct Daten je Ticker aus OHLCV."""
    if ohlcv is None:
        return {}
    if not isinstance(ohlcv, pd.DataFrame):
        raise EventStudyError(11, "ohlcv must be a DataFrame")
    if ohlcv.empty:
        return {}
    missing = [column for column in ("timestamp", "ticker") if column not in ohlcv.columns]
    if missing:
        raise EventStudyError(11, "missing OHLCV columns: " + ", ".join(missing))
    parsed = pd.to_datetime(ohlcv["timestamp"], utc=True, errors="coerce")
    frame = pd.DataFrame(
        {
            "ticker": ohlcv["ticker"].astype(str).str.strip().str.upper(),
            "date": parsed.dt.strftime("%Y-%m-%d"),
        }
    )
    frame = frame[frame["date"].notna() & (frame["ticker"] != "")]
    calendar: dict[str, list[str]] = {}
    for ticker, group in frame.groupby("ticker", sort=True):
        calendar[str(ticker)] = sorted(set(group["date"].astype(str)))
    return calendar


def assign_event_offsets(
    events: pd.DataFrame,
    ohlcv: pd.DataFrame,
    *,
    pre: int = 14,
    post: int = 5,
) -> pd.DataFrame:
    """Ordnet jedem Event die Handelstage T-pre..T+post zu (fehlende Raender entfallen)."""
    columns = [
        "event_id",
        "ticker",
        "event_timestamp",
        "event_date",
        "t0_date",
        "offset",
        "trading_date",
    ]
    if pre < 0 or post < 0:
        raise EventStudyError(1, "window offsets must be >= 0")
    if events is None or not isinstance(events, pd.DataFrame):
        raise EventStudyError(11, "events must be a DataFrame")
    if events.empty:
        return pd.DataFrame(columns=columns)
    missing = [
        column
        for column in ("timestamp", "ticker", "session")
        if column not in events.columns
    ]
    if missing:
        raise EventStudyError(11, "missing event columns: " + ", ".join(missing))
    calendar = build_trading_calendar(ohlcv)
    calendar_index = {
        ticker: {date: index for index, date in enumerate(days)}
        for ticker, days in calendar.items()
    }

    prepared: list[tuple[str, str, str, str]] = []
    for _, row in events.iterrows():
        ticker = str(row.get("ticker", "") or "").strip().upper()
        parsed = common.to_utc_timestamp(row.get("timestamp"))
        if not ticker or pd.isna(parsed):
            raise EventStudyError(11, "invalid event timestamp or ticker")
        event_timestamp = parsed.strftime("%Y-%m-%dT%H:%M:%SZ")
        event_date = parsed.strftime("%Y-%m-%d")
        session = str(row.get("session", "") or "").strip().lower()
        prepared.append((ticker, event_timestamp, event_date, session))
    prepared.sort(key=lambda item: (item[1], item[0], item[3]))

    records: list[dict[str, Any]] = []
    for ticker, event_timestamp, event_date, session in prepared:
        days = calendar.get(ticker, [])
        if not days:
            continue
        index_map = calendar_index[ticker]
        if session in {"pre_market", "during_market"} and event_date in index_map:
            t0_date = event_date
        else:
            position = bisect.bisect_right(days, event_date)
            if position >= len(days):
                continue
            t0_date = days[position]
        t0_index = index_map[t0_date]
        event_id = f"{ticker}|{event_timestamp}"
        for offset in range(-int(pre), int(post) + 1):
            position = t0_index + offset
            if 0 <= position < len(days):
                records.append(
                    {
                        "event_id": event_id,
                        "ticker": ticker,
                        "event_timestamp": event_timestamp,
                        "event_date": event_date,
                        "t0_date": t0_date,
                        "offset": int(offset),
                        "trading_date": days[position],
                    }
                )
    if not records:
        return pd.DataFrame(columns=columns)
    frame = pd.DataFrame(records, columns=columns)
    return frame.sort_values(
        ["ticker", "event_timestamp", "event_id", "offset"], kind="mergesort"
    ).reset_index(drop=True)


# --- Option-Chain-Aggregation ------------------------------------------------


def aggregate_market_iv(
    option_chain: pd.DataFrame, rules: Mapping[str, Any]
) -> pd.DataFrame:
    """Median-IV je (date,ticker,iv_source) mit Delta-Band 0.35<=|delta|<=0.65."""
    del rules
    columns = ["date", "ticker", "iv_source", "iv_value"]
    if option_chain is None:
        return pd.DataFrame(columns=columns)
    if not isinstance(option_chain, pd.DataFrame):
        raise EventStudyError(11, "option_chain must be a DataFrame")
    if option_chain.empty:
        return pd.DataFrame(columns=columns)
    ticker_column = (
        "act_symbol"
        if "act_symbol" in option_chain.columns
        else "ticker"
        if "ticker" in option_chain.columns
        else None
    )
    missing = [
        column
        for column in ("date", "vol")
        if column not in option_chain.columns
    ]
    if ticker_column is None:
        missing.append("act_symbol|ticker")
    if "delta" not in option_chain.columns:
        missing.append("delta")
    if missing:
        raise EventStudyError(
            11, "missing option chain columns: " + ", ".join(missing)
        )
    data = pd.DataFrame(
        {
            "date": option_chain["date"].map(common.iso_date_text),
            "ticker": option_chain[ticker_column]
            .astype(str)
            .str.strip()
            .str.upper(),
            "vol": pd.to_numeric(option_chain["vol"], errors="coerce"),
            "delta": pd.to_numeric(option_chain["delta"], errors="coerce"),
        }
    )
    if "iv_source" in option_chain.columns:
        sources = option_chain["iv_source"].tolist()
    else:
        sources = ["dolt_vol"] * len(option_chain)
    data["iv_source"] = [normalize_iv_source(value) for value in sources]
    data = data[
        (data["date"].astype(str) != "")
        & (data["ticker"] != "")
        & data["vol"].map(lambda value: math.isfinite(value) and 0.0 < value <= 5.0)
    ]
    if data.empty:
        return pd.DataFrame(columns=columns)
    records: list[dict[str, Any]] = []
    for (date, ticker, iv_source), group in data.groupby(
        ["date", "ticker", "iv_source"], sort=True
    ):
        delta = group["delta"]
        band_mask = delta.notna() & (delta.abs() >= 0.35) & (delta.abs() <= 0.65)
        selected = group[band_mask] if bool(band_mask.any()) else group
        value = selected["vol"].median(skipna=True)
        if pd.isna(value):
            continue
        records.append(
            {
                "date": date,
                "ticker": ticker,
                "iv_source": iv_source,
                "iv_value": float(value),
            }
        )
    if not records:
        return pd.DataFrame(columns=columns)
    result = pd.DataFrame(records, columns=columns)
    return result.sort_values(
        ["date", "ticker", "iv_source"], kind="mergesort"
    ).reset_index(drop=True)


# --- Vorbereitung der Serien -------------------------------------------------


def _normalize_date_column(series: pd.Series, *, allow_timestamp: bool = False) -> pd.Series:
    if allow_timestamp and series.name == "timestamp":
        parsed = pd.to_datetime(series, utc=True, errors="coerce")
        return parsed.dt.strftime("%Y-%m-%d").fillna("")
    return series.map(common.iso_date_text)


def _prepare_market_iv_input(
    market_iv: pd.DataFrame | None, rules: Mapping[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Teilt market_iv-Input in Markt-/Proxy-/Modell-Serien; Marktquelle per Prioritaet."""
    empty_market = pd.DataFrame(columns=["date", "ticker", "iv_source", "value"])
    empty_proxy = pd.DataFrame(columns=["date", "ticker", "iv_source", "value"])
    empty_model = pd.DataFrame(columns=["date", "ticker", "iv_source", "value"])
    if market_iv is None:
        return empty_market, empty_proxy, empty_model
    if not isinstance(market_iv, pd.DataFrame):
        raise EventStudyError(11, "market_iv must be a DataFrame")
    if market_iv.empty:
        return empty_market, empty_proxy, empty_model
    missing = [
        column
        for column in ("date", "ticker", "iv_source", "iv_value")
        if column not in market_iv.columns
    ]
    if missing:
        raise EventStudyError(
            11, "missing market_iv columns: " + ", ".join(missing)
        )
    frame = pd.DataFrame(
        {
            "date": market_iv["date"].map(common.iso_date_text),
            "ticker": market_iv["ticker"].astype(str).str.strip().str.upper(),
            "raw_source": market_iv["iv_source"],
            "value": pd.to_numeric(market_iv["iv_value"], errors="coerce"),
        }
    )
    frame["iv_source"] = [
        normalize_iv_source(value) for value in frame["raw_source"].tolist()
    ]
    frame["evidence_level"] = [
        evidence_level_for_source(value) for value in frame["iv_source"].tolist()
    ]
    frame = frame[
        (frame["date"].astype(str) != "")
        & (frame["ticker"] != "")
        & frame["value"].map(math.isfinite)
    ]
    if frame.empty:
        return empty_market, empty_proxy, empty_model

    market = frame[frame["evidence_level"] == "market_iv"]
    if not market.empty:
        market = (
            market.groupby(
                ["date", "ticker", "iv_source"], as_index=False, sort=True
            )["value"]
            .median()
            .reset_index(drop=True)
        )
        rank_map = _source_rank_map(rules)
        market["_rank"] = [
            _source_rank(source, rank_map) for source in market["iv_source"]
        ]
        market = (
            market.sort_values(
                ["date", "ticker", "_rank", "iv_source"], kind="mergesort"
            )
            .drop_duplicates(["date", "ticker"], keep="first")
            .drop(columns=["_rank"])
            .reset_index(drop=True)
        )
    else:
        market = empty_market.copy()

    proxy_rows = frame[frame["evidence_level"] == "proxy_not_iv"]
    if not proxy_rows.empty:
        proxy = (
            proxy_rows.groupby(
                ["date", "ticker"], as_index=False, sort=True
            )["value"]
            .median()
            .reset_index(drop=True)
        )
        proxy["iv_source"] = _PROXY_SOURCE
        proxy = proxy[["date", "ticker", "iv_source", "value"]]
    else:
        proxy = empty_proxy.copy()

    model_rows = frame[frame["evidence_level"] == "theoretical_model"]
    if not model_rows.empty:
        model = (
            model_rows.groupby(
                ["date", "ticker", "iv_source"], as_index=False, sort=True
            )["value"]
            .median()
            .reset_index(drop=True)
        )
        model = model.sort_values(
            ["date", "ticker", "iv_source"], kind="mergesort"
        ).drop_duplicates(["date", "ticker"], keep="first")
        model = model[["date", "ticker", "iv_source", "value"]]
    else:
        model = empty_model.copy()

    return (
        market[["date", "ticker", "iv_source", "value"]],
        proxy[["date", "ticker", "iv_source", "value"]],
        model[["date", "ticker", "iv_source", "value"]],
    )


def _validate_proxy_flags(frame: pd.DataFrame, label: str = "proxy") -> None:
    if "proxy_not_iv" not in frame.columns or frame.empty:
        return
    flags = [_as_bool(value) for value in frame["proxy_not_iv"].tolist()]
    if not all(flags):
        raise EventStudyError(11, f"proxy_not_iv must be true in {label}")


def _prepare_proxy_input(proxy: pd.DataFrame | None) -> pd.DataFrame:
    columns = ["date", "ticker", "iv_source", "value"]
    if proxy is None:
        return pd.DataFrame(columns=columns)
    if not isinstance(proxy, pd.DataFrame):
        raise EventStudyError(11, "proxy must be a DataFrame")
    if proxy.empty:
        return pd.DataFrame(columns=columns)
    _validate_proxy_flags(proxy)
    if "ticker" not in proxy.columns:
        raise EventStudyError(11, "missing proxy columns: ticker")
    if "date" in proxy.columns:
        dates = proxy["date"].map(common.iso_date_text)
    elif "timestamp" in proxy.columns:
        dates = _normalize_date_column(
            proxy["timestamp"].rename("timestamp"), allow_timestamp=True
        )
    else:
        raise EventStudyError(11, "missing proxy columns: date|timestamp")
    if "proxy_value" in proxy.columns:
        values = pd.to_numeric(proxy["proxy_value"], errors="coerce")
    elif "rv_cc_20" in proxy.columns:
        values = pd.to_numeric(proxy["rv_cc_20"], errors="coerce")
    else:
        raise EventStudyError(
            11, "missing proxy columns: proxy_value|rv_cc_20"
        )
    frame = pd.DataFrame(
        {
            "date": dates,
            "ticker": proxy["ticker"].astype(str).str.strip().str.upper(),
            "value": values,
        }
    )
    frame = frame[
        (frame["date"].astype(str) != "")
        & (frame["ticker"] != "")
        & frame["value"].map(math.isfinite)
    ]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    grouped = (
        frame.groupby(["date", "ticker"], as_index=False, sort=True)["value"]
        .median()
        .reset_index(drop=True)
    )
    grouped["iv_source"] = _PROXY_SOURCE
    return grouped[columns]


def _prepare_vix(vix: pd.DataFrame | None) -> dict[str, float]:
    if vix is None:
        return {}
    if not isinstance(vix, pd.DataFrame):
        raise EventStudyError(11, "vix must be a DataFrame")
    if vix.empty:
        return {}
    if "close" not in vix.columns:
        raise EventStudyError(11, "missing vix columns: close")
    if "date" in vix.columns:
        dates = vix["date"].map(common.iso_date_text)
    elif "timestamp" in vix.columns:
        dates = _normalize_date_column(
            vix["timestamp"].rename("timestamp"), allow_timestamp=True
        )
    else:
        raise EventStudyError(11, "missing vix columns: date|timestamp")
    values = pd.to_numeric(vix["close"], errors="coerce")
    frame = pd.DataFrame({"date": dates, "close": values})
    frame = frame[
        (frame["date"].astype(str) != "") & frame["close"].map(math.isfinite)
    ]
    if frame.empty:
        return {}
    grouped = frame.groupby("date", sort=True)["close"].median()
    return {str(date): float(value) for date, value in grouped.items()}


def _prepare_ohlcv_lookup(
    ohlcv: pd.DataFrame,
) -> tuple[
    dict[tuple[str, str], tuple[float, float]],
    dict[str, list[str]],
    dict[str, dict[str, int]],
]:
    if ohlcv is None or not isinstance(ohlcv, pd.DataFrame):
        raise EventStudyError(11, "ohlcv must be a DataFrame")
    if ohlcv.empty:
        return {}, {}, {}
    missing = [
        column
        for column in ("timestamp", "ticker", "close")
        if column not in ohlcv.columns
    ]
    if missing:
        raise EventStudyError(11, "missing OHLCV columns: " + ", ".join(missing))
    parsed = pd.to_datetime(ohlcv["timestamp"], utc=True, errors="coerce")
    open_values = (
        pd.to_numeric(ohlcv["open"], errors="coerce")
        if "open" in ohlcv.columns
        else pd.Series([math.nan] * len(ohlcv), index=ohlcv.index)
    )
    frame = pd.DataFrame(
        {
            "timestamp": parsed,
            "ticker": ohlcv["ticker"].astype(str).str.strip().str.upper(),
            "date": parsed.dt.strftime("%Y-%m-%d"),
            "open": open_values,
            "close": pd.to_numeric(ohlcv["close"], errors="coerce"),
        }
    )
    frame = frame[frame["timestamp"].notna() & (frame["ticker"] != "")]
    frame = frame.sort_values(
        ["ticker", "timestamp"], kind="mergesort"
    ).drop_duplicates(["ticker", "date"], keep="last")
    lookup: dict[tuple[str, str], tuple[float, float]] = {}
    calendar: dict[str, list[str]] = {}
    for ticker, group in frame.groupby("ticker", sort=True):
        days = sorted(set(group["date"].astype(str)))
        calendar[str(ticker)] = days
        for _, row in group.iterrows():
            lookup[(str(ticker), str(row["date"]))] = (
                _finite(row["open"]),
                _finite(row["close"]),
            )
    calendar_index = {
        ticker: {date: index for index, date in enumerate(days)}
        for ticker, days in calendar.items()
    }
    return lookup, calendar, calendar_index


# --- Timeline ----------------------------------------------------------------


def _regime_for_event(
    ticker: str,
    t0_date: str,
    calendar: Mapping[str, list[str]],
    calendar_index: Mapping[str, Mapping[str, int]],
    vix_map: Mapping[str, float],
    rules: Mapping[str, Any],
) -> tuple[str, str, str]:
    vix_low_max, risk_threshold = _regime_config(rules)
    days = calendar.get(ticker, [])
    index_map = calendar_index.get(ticker, {})
    if t0_date not in index_map:
        return "unknown", "unknown", "unknown/unknown"
    t0_index = index_map[t0_date]
    t1_index = t0_index - 1
    if t1_index < 0 or t1_index >= len(days):
        return "unknown", "unknown", "unknown/unknown"
    t1_date = days[t1_index]
    if t1_date not in vix_map:
        return "unknown", "unknown", "unknown/unknown"
    vix_value = vix_map[t1_date]
    vol_regime = "low_vol" if vix_value < vix_low_max else "high_vol"
    prior_index = t0_index - 6
    risk_regime = "unknown"
    if 0 <= prior_index < len(days):
        prior_date = days[prior_index]
        prior_value = vix_map.get(prior_date)
        if prior_value is not None and prior_value > 0.0:
            change = vix_value / prior_value - 1.0
            risk_regime = (
                "risk_off" if change >= risk_threshold else "risk_on"
            )
    return vol_regime, risk_regime, f"{vol_regime}/{risk_regime}"


def build_event_timeline(
    events: pd.DataFrame,
    ohlcv: pd.DataFrame,
    *,
    market_iv: pd.DataFrame | None = None,
    proxy: pd.DataFrame | None = None,
    vix: pd.DataFrame | None = None,
    rules: Mapping[str, Any],
) -> pd.DataFrame:
    """Baut die Evidenz-getrennte Event-Zeitachse (T-pre..T+post) um Earnings."""
    pre, post = _window_offsets(rules)
    offsets = assign_event_offsets(events, ohlcv, pre=pre, post=post)
    if offsets.empty:
        return pd.DataFrame(columns=TIMELINE_COLUMNS)

    underlying_map, ohlcv_calendar, ohlcv_index = _prepare_ohlcv_lookup(ohlcv)
    market_frame, proxy_from_market, model_frame = _prepare_market_iv_input(
        market_iv, rules
    )
    proxy_extra = _prepare_proxy_input(proxy)
    if not proxy_extra.empty:
        proxy_frame = pd.concat(
            [
                frame
                for frame in (proxy_from_market, proxy_extra)
                if frame is not None and not frame.empty
            ],
            ignore_index=True,
        )
        proxy_frame = (
            proxy_frame.groupby(["date", "ticker"], as_index=False, sort=True)[
                "value"
            ]
            .median()
            .reset_index(drop=True)
        )
        proxy_frame["iv_source"] = _PROXY_SOURCE
        proxy_frame = proxy_frame[["date", "ticker", "iv_source", "value"]]
    else:
        proxy_frame = proxy_from_market

    vix_map = _prepare_vix(vix)
    market_lookup = {
        (str(row.date), str(row.ticker)): (str(row.iv_source), float(row.value))
        for row in market_frame.itertuples(index=False)
    }
    proxy_lookup = {
        (str(row.date), str(row.ticker)): float(row.value)
        for row in proxy_frame.itertuples(index=False)
    }
    model_lookup = {
        (str(row.date), str(row.ticker)): (str(row.iv_source), float(row.value))
        for row in model_frame.itertuples(index=False)
    }

    event_meta: dict[str, dict[str, Any]] = {}
    for event_id, group in offsets.groupby("event_id", sort=True):
        first = group.iloc[0]
        ticker = str(first["ticker"])
        t0_date = str(first["t0_date"])
        vol_regime, risk_regime, regime = _regime_for_event(
            ticker, t0_date, ohlcv_calendar, ohlcv_index, vix_map, rules
        )
        try:
            split = thesis_rules.split_for_date(t0_date, dict(rules))
            oot = set(thesis_rules.oot_tickers(dict(rules)))
        except thesis_rules.RulesError as exc:
            raise EventStudyError(1, exc.public_message) from None
        timestamp = pd.Timestamp(t0_date)
        event_meta[str(event_id)] = {
            "ticker": ticker,
            "event_timestamp": str(first["event_timestamp"]),
            "event_date": str(first["event_date"]),
            "t0_date": t0_date,
            "quarter": f"{timestamp.year}-Q{timestamp.quarter}",
            "split": split,
            "is_oot_ticker": bool(ticker in oot),
            "vol_regime": vol_regime,
            "risk_regime": risk_regime,
            "regime": regime,
        }

    def underlying_at(ticker: str, date: str) -> tuple[float, float, float]:
        open_price, close_price = underlying_map.get(
            (ticker, date), (math.nan, math.nan)
        )
        index_map = ohlcv_index.get(ticker, {})
        days = ohlcv_calendar.get(ticker, [])
        gap = math.nan
        position = index_map.get(date)
        if position is not None and position > 0:
            previous_date = days[position - 1]
            _, previous_close = underlying_map.get(
                (ticker, previous_date), (math.nan, math.nan)
            )
            base = open_price if math.isfinite(open_price) else close_price
            if math.isfinite(previous_close) and previous_close > 0.0:
                if math.isfinite(base):
                    gap = base / previous_close - 1.0
        return open_price, close_price, gap

    def base_record_for(row: Any) -> dict[str, Any]:
        event_id = str(row.event_id)
        meta = event_meta[event_id]
        ticker = str(row.ticker)
        trading_date = str(row.trading_date)
        open_price, close_price, gap_pct = underlying_at(ticker, trading_date)
        return {
            "event_id": event_id,
            "ticker": ticker,
            "event_timestamp": meta["event_timestamp"],
            "event_date": meta["event_date"],
            "t0_date": meta["t0_date"],
            "quarter": meta["quarter"],
            "split": meta["split"],
            "is_oot_ticker": meta["is_oot_ticker"],
            "offset": int(row.offset),
            "trading_date": trading_date,
            "vol_regime": meta["vol_regime"],
            "risk_regime": meta["risk_regime"],
            "regime": meta["regime"],
            "iv_source": "",
            "evidence_level": "",
            "iv_value": math.nan,
            "proxy_value": math.nan,
            "model_value": math.nan,
            "underlying_open": open_price,
            "underlying_close": close_price,
            "gap_pct": gap_pct,
        }

    offsets_by_event: dict[str, list[Any]] = {}
    for offset_row in offsets.itertuples(index=False):
        offsets_by_event.setdefault(str(offset_row.event_id), []).append(offset_row)

    records: list[dict[str, Any]] = []
    series_event_ids: set[str] = set()
    for row in offsets.itertuples(index=False):
        event_id = str(row.event_id)
        ticker = str(row.ticker)
        trading_date = str(row.trading_date)
        base_record = base_record_for(row)
        market_entry = market_lookup.get((trading_date, ticker))
        if market_entry is not None:
            source, value = market_entry
            record = dict(base_record)
            record.update(
                {
                    "iv_source": source,
                    "evidence_level": "market_iv",
                    "iv_value": value,
                }
            )
            records.append(record)
            series_event_ids.add(event_id)
        proxy_value = proxy_lookup.get((trading_date, ticker))
        if proxy_value is not None:
            record = dict(base_record)
            record.update(
                {
                    "iv_source": _PROXY_SOURCE,
                    "evidence_level": "proxy_not_iv",
                    "proxy_value": float(proxy_value),
                }
            )
            records.append(record)
            series_event_ids.add(event_id)
        model_entry = model_lookup.get((trading_date, ticker))
        if model_entry is not None:
            source, value = model_entry
            record = dict(base_record)
            record.update(
                {
                    "iv_source": source,
                    "evidence_level": "theoretical_model",
                    "model_value": float(value),
                }
            )
            records.append(record)
            series_event_ids.add(event_id)

    # Events ganz ohne Evidenz-Serie bleiben mit evidence_level=missing sichtbar.
    for event_id in sorted(offsets_by_event):
        if event_id in series_event_ids:
            continue
        for offset_row in offsets_by_event[event_id]:
            record = base_record_for(offset_row)
            record.update({"iv_source": "", "evidence_level": "missing"})
            records.append(record)

    if not records:
        return pd.DataFrame(columns=TIMELINE_COLUMNS)
    frame = pd.DataFrame(records, columns=TIMELINE_COLUMNS)
    for column in (
        "iv_value",
        "proxy_value",
        "model_value",
        "underlying_open",
        "underlying_close",
        "gap_pct",
    ):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["offset"] = frame["offset"].astype(int)
    frame["is_oot_ticker"] = frame["is_oot_ticker"].astype(bool)
    frame = frame.sort_values(
        ["ticker", "event_timestamp", "event_id", "offset", "evidence_level", "iv_source"],
        kind="mergesort",
    ).reset_index(drop=True)
    assert_no_proxy_as_iv(frame)
    return frame[list(TIMELINE_COLUMNS)]


# --- Kennzahlen --------------------------------------------------------------


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y"}
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    return bool(value)


def _ols_slope(points: Sequence[tuple[float, float]]) -> float:
    valid = [
        (float(x), float(y))
        for x, y in points
        if math.isfinite(_finite(x)) and math.isfinite(_finite(y))
    ]
    if len(valid) < 2:
        return math.nan
    xs = np.asarray([item[0] for item in valid], dtype=float)
    ys = np.asarray([item[1] for item in valid], dtype=float)
    x_mean = float(xs.mean())
    y_mean = float(ys.mean())
    denominator = float(((xs - x_mean) ** 2).sum())
    if denominator == 0.0:
        return math.nan
    return float(((xs - x_mean) * (ys - y_mean)).sum() / denominator)


def _positive_days_share(
    offset_values: Mapping[int, float], offsets: Sequence[int]
) -> float:
    differences: list[float] = []
    for previous, current in zip(offsets, offsets[1:], strict=False):
        previous_value = offset_values.get(int(previous), math.nan)
        current_value = offset_values.get(int(current), math.nan)
        if math.isfinite(previous_value) and math.isfinite(current_value):
            differences.append(current_value - previous_value)
    if not differences:
        return math.nan
    return sum(1 for difference in differences if difference > 0.0) / len(
        differences
    )


def _crush_half_life(
    offset_values: Mapping[int, float],
    drop_abs: float,
    t1_value: float,
    post: int,
) -> float:
    if not (
        math.isfinite(drop_abs)
        and math.isfinite(t1_value)
    ):
        return math.nan
    threshold = t1_value - 0.5 * drop_abs
    for step in range(1, int(post) + 1):
        value = offset_values.get(step, math.nan)
        if math.isfinite(value) and value >= threshold:
            return float(step)
    return math.nan


def compute_event_metrics(
    timeline: pd.DataFrame, rules: Mapping[str, Any]
) -> pd.DataFrame:
    """Kennzahlen je Event x Evidenz-Serie (Ramp, Crush, Expected/Realized Move, Gap)."""
    if timeline is None or not isinstance(timeline, pd.DataFrame):
        raise EventStudyError(11, "timeline must be a DataFrame")
    if timeline.empty:
        return pd.DataFrame(columns=EVENTS_COLUMNS)
    required = (
        "event_id",
        "ticker",
        "event_timestamp",
        "event_date",
        "t0_date",
        "quarter",
        "split",
        "is_oot_ticker",
        "offset",
        "vol_regime",
        "risk_regime",
        "regime",
        "iv_source",
        "evidence_level",
        "iv_value",
        "proxy_value",
        "model_value",
        "underlying_open",
        "underlying_close",
    )
    missing = [column for column in required if column not in timeline.columns]
    if missing:
        raise EventStudyError(
            11, "missing timeline columns: " + ", ".join(missing)
        )
    assert_no_proxy_as_iv(timeline)
    pre, post = _window_offsets(rules)
    rank_map = _source_rank_map(rules)
    ramp_offsets = list(range(-pre, 0))
    post_offsets = list(range(0, post + 1))

    frame = timeline.copy()
    frame["offset"] = pd.to_numeric(frame["offset"], errors="coerce")
    frame = frame[frame["offset"].notna()].copy()
    frame["offset"] = frame["offset"].astype(int)
    if frame.empty:
        return pd.DataFrame(columns=EVENTS_COLUMNS)

    underlying_by_event: dict[str, tuple[float, float, float]] = {}
    for event_id, group in frame.groupby("event_id", sort=True):
        def _at(offset: int, column: str) -> float:
            rows = group[group["offset"] == offset]
            if rows.empty or column not in rows.columns:
                return math.nan
            values = pd.to_numeric(rows[column], errors="coerce").dropna()
            return float(values.iloc[0]) if not values.empty else math.nan

        close_tm1 = _at(-1, "underlying_close")
        open_t0 = _at(0, "underlying_open")
        close_t0 = _at(0, "underlying_close")
        underlying_by_event[str(event_id)] = (close_tm1, open_t0, close_t0)

    records: list[dict[str, Any]] = []
    for (event_id, evidence_level), group in frame.groupby(
        ["event_id", "evidence_level"], sort=True
    ):
        evidence = str(evidence_level)
        if evidence not in _EVIDENCE_VALUE_COLUMN:
            raise EventStudyError(1, "unknown evidence_level")
        value_column = _EVIDENCE_VALUE_COLUMN[evidence]
        group = group.copy()
        group["_rank"] = [
            _source_rank(str(source), rank_map)
            for source in group["iv_source"].fillna("").astype(str)
        ]
        group = group.sort_values(
            ["offset", "_rank", "iv_source"], kind="mergesort"
        )
        offset_values: dict[int, float] = {}
        if value_column is not None:
            for row in group.itertuples(index=False):
                offset = int(getattr(row, "offset"))
                value = _finite(getattr(row, value_column))
                if offset in offset_values:
                    continue
                if math.isfinite(value):
                    offset_values[offset] = value
        sources = sorted(
            {
                str(source)
                for source in group["iv_source"].tolist()
                if str(source).strip()
            },
            key=lambda source: (_source_rank(source, rank_map), source),
        )
        series_source = sources[0] if sources else ""
        metadata_row = group.iloc[0]
        underlying_close_tm1, underlying_open_t0, underlying_close_t0 = (
            underlying_by_event.get(str(event_id), (math.nan, math.nan, math.nan))
        )

        t_start = offset_values.get(-pre, math.nan)
        t_minus_one = offset_values.get(-1, math.nan)
        t_zero = offset_values.get(0, math.nan)

        if math.isfinite(t_start) and math.isfinite(t_minus_one):
            ramp_abs = t_minus_one - t_start
        else:
            ramp_abs = math.nan
        ramp_rel = _safe_ratio(ramp_abs, t_start)
        slope_points = [
            (float(offset), offset_values[offset])
            for offset in ramp_offsets
            if offset in offset_values
        ]
        ramp_slope = _ols_slope(slope_points)
        positive_share = _positive_days_share(offset_values, ramp_offsets)

        if math.isfinite(t_minus_one) and math.isfinite(t_zero):
            crush_drop = t_minus_one - t_zero
        else:
            crush_drop = math.nan
        crush_pct = _safe_ratio(crush_drop, t_minus_one)
        half_life = _crush_half_life(offset_values, crush_drop, t_minus_one, post)

        if math.isfinite(t_minus_one):
            expected_move = t_minus_one / math.sqrt(252.0)
        else:
            expected_move = math.nan
        if (
            math.isfinite(underlying_close_tm1)
            and underlying_close_tm1 > 0.0
            and math.isfinite(underlying_close_t0)
        ):
            realized_move = abs(underlying_close_t0 / underlying_close_tm1 - 1.0)
            gap_base = (
                underlying_open_t0
                if math.isfinite(underlying_open_t0)
                else underlying_close_t0
            )
            earnings_gap = (
                gap_base / underlying_close_tm1 - 1.0
                if math.isfinite(gap_base)
                else math.nan
            )
        else:
            realized_move = math.nan
            earnings_gap = math.nan
        ratio = _safe_ratio(realized_move, expected_move)

        n_obs_pre = sum(
            1
            for offset in ramp_offsets
            if offset in offset_values and math.isfinite(offset_values[offset])
        )
        n_obs_post = sum(
            1
            for offset in post_offsets
            if offset in offset_values and math.isfinite(offset_values[offset])
        )
        coverage_pre = n_obs_pre / pre * 100.0 if pre > 0 else math.nan
        coverage_post = (
            n_obs_post / (post + 1) * 100.0 if post + 1 > 0 else math.nan
        )

        records.append(
            {
                "event_id": str(event_id),
                "ticker": str(metadata_row["ticker"]),
                "event_timestamp": str(metadata_row["event_timestamp"]),
                "event_date": str(metadata_row["event_date"]),
                "t0_date": str(metadata_row["t0_date"]),
                "quarter": str(metadata_row["quarter"]),
                "split": str(metadata_row["split"]),
                "is_oot_ticker": _as_bool(metadata_row["is_oot_ticker"]),
                "vol_regime": str(metadata_row["vol_regime"]),
                "risk_regime": str(metadata_row["risk_regime"]),
                "regime": str(metadata_row["regime"]),
                "iv_source": series_source,
                "evidence_level": evidence,
                "ramp_abs": ramp_abs,
                "ramp_rel": ramp_rel,
                "ramp_slope_per_day": ramp_slope,
                "ramp_positive_days_share": positive_share,
                "crush_pct": crush_pct,
                "crush_drop_abs": crush_drop,
                "crush_half_life_days": half_life,
                "expected_move_pct": expected_move,
                "realized_move_pct": realized_move,
                "earnings_gap_pct": earnings_gap,
                "realized_vs_expected_ratio": ratio,
                "n_obs_pre": int(n_obs_pre),
                "n_obs_post": int(n_obs_post),
                "coverage_pre_pct": coverage_pre,
                "coverage_post_pct": coverage_post,
            }
        )

    result = pd.DataFrame(records, columns=EVENTS_COLUMNS)
    if result.empty:
        return result
    result["n_obs_pre"] = result["n_obs_pre"].astype(int)
    result["n_obs_post"] = result["n_obs_post"].astype(int)
    result["is_oot_ticker"] = result["is_oot_ticker"].astype(bool)
    for column in (
        "ramp_abs",
        "ramp_rel",
        "ramp_slope_per_day",
        "ramp_positive_days_share",
        "crush_pct",
        "crush_drop_abs",
        "crush_half_life_days",
        "expected_move_pct",
        "realized_move_pct",
        "earnings_gap_pct",
        "realized_vs_expected_ratio",
        "coverage_pre_pct",
        "coverage_post_pct",
    ):
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result.sort_values(
        ["event_timestamp", "ticker", "event_id", "evidence_level", "iv_source"],
        kind="mergesort",
    ).reset_index(drop=True)


# --- Summary -----------------------------------------------------------------


def _split_rank(split: str) -> int:
    return {"explore": 0, "validation": 1, "test": 2, "outside": 3}.get(
        str(split), 100
    )


def _order_all(value: str) -> tuple[int, str]:
    return (1 if str(value) == "ALL" else 0, str(value))


def _summary_sort_key(record: Mapping[str, Any]) -> tuple:
    return (
        _split_rank(record.get("split", "")),
        str(record.get("split", "")),
        _order_all(record.get("ticker", "")),
        _order_all(record.get("quarter", "")),
        _order_all(record.get("regime", "")),
        _EVIDENCE_RANK.get(str(record.get("evidence_level", "")), 99),
        str(record.get("iv_source", "")),
        _METRIC_RANK.get(str(record.get("metric", "")), 99),
    )


def _sorted_summary_records(summary_df: pd.DataFrame) -> list[dict[str, Any]]:
    records = summary_df.to_dict("records")
    return sorted(records, key=_summary_sort_key)


def _summary_sort_frame(summary_df: pd.DataFrame) -> pd.DataFrame:
    if summary_df.empty or not {"split", "ticker", "metric"}.issubset(
        summary_df.columns
    ):
        return summary_df.copy()
    records = _sorted_summary_records(summary_df)
    return pd.DataFrame(records, columns=summary_df.columns)


def summarize_event_study(
    event_metrics: pd.DataFrame, rules: Mapping[str, Any]
) -> pd.DataFrame:
    """Aggregiert Kennzahlen in Leaf-/Rollup-Zellen mit skipna-Statistik."""
    del rules
    if event_metrics is None or not isinstance(event_metrics, pd.DataFrame):
        raise EventStudyError(11, "event_metrics must be a DataFrame")
    if event_metrics.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    required = ("split", "ticker", "quarter", "regime", "iv_source", "evidence_level")
    missing = [column for column in required if column not in event_metrics.columns]
    if missing:
        raise EventStudyError(
            11, "missing event_metrics columns: " + ", ".join(missing)
        )
    frame = event_metrics.copy()
    for column in required:
        frame[column] = frame[column].astype(str)
    for _name, column, _window, _unit in METRIC_SPECS:
        if column not in frame.columns:
            frame[column] = math.nan

    cell_keys: set[tuple[str, str, str, str, str, str]] = set()
    for row in frame[
        [
            "split",
            "ticker",
            "quarter",
            "regime",
            "iv_source",
            "evidence_level",
        ]
    ].itertuples(index=False):
        split, ticker, quarter, regime, iv_source, evidence = row
        cell_keys.add((split, ticker, quarter, regime, iv_source, evidence))
        cell_keys.add((split, ticker, "ALL", regime, iv_source, evidence))
        cell_keys.add((split, "ALL", "ALL", regime, iv_source, evidence))
        cell_keys.add((split, "ALL", "ALL", "ALL", iv_source, evidence))

    records: list[dict[str, Any]] = []
    for split, ticker, quarter, regime, iv_source, evidence in sorted(cell_keys):
        mask = (
            (frame["split"] == split)
            & (frame["iv_source"] == iv_source)
            & (frame["evidence_level"] == evidence)
        )
        if ticker != "ALL":
            mask &= frame["ticker"] == ticker
        if quarter != "ALL":
            mask &= frame["quarter"] == quarter
        if regime != "ALL":
            mask &= frame["regime"] == regime
        subset = frame[mask]
        if subset.empty:
            continue
        n_events = int(len(subset))
        for metric_name, column, event_window, unit in METRIC_SPECS:
            values = pd.to_numeric(subset[column], errors="coerce").to_numpy(
                dtype=float
            )
            valid = values[np.isfinite(values)]
            n_obs = int(valid.size)
            coverage = n_obs / n_events * 100.0 if n_events > 0 else math.nan
            if n_obs > 0:
                mean_value = float(np.mean(valid))
                p10, p25, p50, p75, p90 = (
                    float(value)
                    for value in np.percentile(
                        valid, [10, 25, 50, 75, 90], method="linear"
                    )
                )
                median_value = p50
                min_value = float(np.min(valid))
                max_value = float(np.max(valid))
            else:
                mean_value = median_value = math.nan
                p10 = p25 = p50 = p75 = p90 = math.nan
                min_value = max_value = math.nan
            records.append(
                {
                    "split": split,
                    "ticker": ticker,
                    "quarter": quarter,
                    "regime": regime,
                    "iv_source": iv_source,
                    "evidence_level": evidence,
                    "metric": metric_name,
                    "event_window": event_window,
                    "n_events": n_events,
                    "n_obs": n_obs,
                    "coverage_pct": coverage,
                    "mean": mean_value,
                    "median": median_value,
                    "p10": p10,
                    "p25": p25,
                    "p75": p75,
                    "p90": p90,
                    "min": min_value,
                    "max": max_value,
                    "unit": unit,
                    "notes": NOTES_SKIPNA,
                }
            )
    result = pd.DataFrame(records, columns=SUMMARY_COLUMNS)
    if result.empty:
        return result
    result = _summary_sort_frame(result)
    result["n_events"] = result["n_events"].astype(int)
    result["n_obs"] = result["n_obs"].astype(int)
    for column in (
        "coverage_pct",
        "mean",
        "median",
        "p10",
        "p25",
        "p75",
        "p90",
        "min",
        "max",
    ):
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result[list(SUMMARY_COLUMNS)]


# --- Report ------------------------------------------------------------------


def _render_table(headers: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(_format_md_value(row.get(header)) for header in headers)
            + " |"
        )
    return lines


def _coverage_records(event_metrics: pd.DataFrame) -> list[dict[str, Any]]:
    if event_metrics is None or not isinstance(event_metrics, pd.DataFrame) or event_metrics.empty:
        return []
    frame = event_metrics.copy()
    for column in ("split", "ticker", "quarter"):
        if column not in frame.columns:
            frame[column] = ""
        frame[column] = frame[column].astype(str)
    records: list[dict[str, Any]] = []
    for (split, ticker, quarter), group in frame.groupby(
        ["split", "ticker", "quarter"], sort=True
    ):
        total_values = 0
        valid_values = 0
        for _name, column, _window, _unit in METRIC_SPECS:
            if column not in group.columns:
                total_values += len(group)
                continue
            values = pd.to_numeric(group[column], errors="coerce").to_numpy(
                dtype=float
            )
            total_values += int(values.size)
            valid_values += int(np.isfinite(values).sum())
        missing_values = total_values - valid_values
        coverage = (
            valid_values / total_values * 100.0 if total_values > 0 else math.nan
        )
        unique_events = (
            int(group["event_id"].nunique())
            if "event_id" in group.columns
            else int(len(group))
        )
        records.append(
            {
                "split": split,
                "ticker": ticker,
                "quarter": quarter,
                "n_events": unique_events,
                "n_metric_values": total_values,
                "n_missing_values": missing_values,
                "coverage_pct": coverage,
            }
        )
    records.sort(
        key=lambda record: (
            _split_rank(record["split"]),
            record["split"],
            record["ticker"],
            record["quarter"],
        )
    )
    return records


def render_event_study_report(
    summary_df: pd.DataFrame, event_metrics: pd.DataFrame, meta: dict
) -> str:
    """Rendert den deterministischen Event-Study-Report (feste Abschnittsfolge, LF)."""
    meta_clean = _sanitize_recursive(_json_safe(meta if isinstance(meta, dict) else {}))
    lines: list[str] = [EVENT_STUDY_TITLE, "", "## Meta", ""]
    known_meta_keys = (
        "run_date",
        "splits",
        "universe",
        "oot_ticker_holdout",
        "rules_file_sha256",
        "pre_registration_hash",
        "hash_scope",
        "tool_version",
    )
    for key in known_meta_keys:
        if key in meta_clean:
            lines.append(f"- `{key}`: {_format_meta_value(meta_clean[key])}")
    for key in sorted(set(meta_clean) - set(known_meta_keys)):
        lines.append(f"- `{key}`: {_format_meta_value(meta_clean[key])}")

    evidence_present = set()
    if (
        isinstance(event_metrics, pd.DataFrame)
        and not event_metrics.empty
        and "evidence_level" in event_metrics.columns
    ):
        evidence_present = set(event_metrics["evidence_level"].astype(str))
    has_market = "market_iv" in evidence_present
    has_proxy = "proxy_not_iv" in evidence_present

    lines.extend(["", "## Datenmodus & Feasibility", ""])
    lines.append(
        "- Urteilslegende: prüfbar / nur Proxy / nicht historisch prüfbar mit freien Quellen"
    )
    lines.append(
        "- iv_source: dolt_options_eod, alpaca_indicative, market_iv_snapshot, "
        "proxy_not_iv (Proxy, keine IV), theoretical_model"
    )
    lines.append(
        "- evidence_level: market_iv, proxy_not_iv, theoretical_model, missing"
    )
    lines.append(
        "- proxy_not_iv ist eine realisierte Volatilitaets-/Gap-Kennzahl "
        "und keine implizite Volatilitaet."
    )
    if has_market:
        lines.append(
            "- Feasibility-Urteil: prüfbar "
            "(Markt-IV vorhanden; proxy_not_iv nur Vergleich)"
        )
    elif has_proxy:
        lines.append("- Feasibility-Urteil: nur Proxy")
        lines.append(
            "- IV-Hypothese nicht historisch prüfbar mit freien Quellen; "
            "proxy_not_iv ist keine IV"
        )
    else:
        lines.append(
            "- Feasibility-Urteil: nicht historisch prüfbar mit freien Quellen"
        )
        if not evidence_present:
            lines.append("- Keine Evidenz-Serie vorhanden; keine Kennzahl ableitbar.")
    if "theoretical_model" in evidence_present:
        lines.append(
            "- theoretical_model: Modell-Evidenz, separat von market_iv/"
            "proxy_not_iv ausgewiesen; keine historische Markt-IV."
        )

    lines.extend(["", "## Coverage & Stichprobe", ""])
    coverage_rows = _coverage_records(event_metrics)
    if coverage_rows:
        lines.extend(
            _render_table(
                [
                    "split",
                    "ticker",
                    "quarter",
                    "n_events",
                    "n_metric_values",
                    "n_missing_values",
                    "coverage_pct",
                ],
                coverage_rows,
            )
        )
    else:
        lines.append("- (keine Events)")

    summary_sorted = (
        _summary_sort_frame(summary_df)
        if isinstance(summary_df, pd.DataFrame)
        else pd.DataFrame(columns=SUMMARY_COLUMNS)
    )
    summary_records = (
        summary_sorted.to_dict("records") if not summary_sorted.empty else []
    )
    lines.extend(["", "## Summary je Kennzahl", ""])
    if summary_records:
        lines.extend(_render_table(SUMMARY_COLUMNS, summary_records))
    else:
        lines.append("- (keine Summary-Zeilen)")

    def _breakdown(
        heading: str,
        predicate,
    ) -> None:
        lines.extend(["", heading, ""])
        selected = [record for record in summary_records if predicate(record)]
        if selected:
            lines.extend(_render_table(SUMMARY_COLUMNS, selected))
        else:
            lines.append("- (keine Zeilen)")

    _breakdown(
        "## Ticker-Aufschluesselung",
        lambda record: str(record.get("ticker")) != "ALL"
        and str(record.get("quarter")) == "ALL",
    )
    _breakdown(
        "## Regime-Aufschluesselung",
        lambda record: str(record.get("ticker")) == "ALL"
        and str(record.get("quarter")) == "ALL"
        and str(record.get("regime")) != "ALL",
    )
    _breakdown(
        "## Quartal-Aufschluesselung",
        lambda record: str(record.get("quarter")) != "ALL",
    )

    lines.extend(["", "## Limitationen", ""])
    lines.append(
        "- Community-EOD (DoltHub): Community-Daten ohne Boersen-/OPRA-Lizenz, "
        "EOD statt Intraday, lueckenhaft; Datenqualitaet nicht extern verifiziert."
    )
    lines.append(
        "- Indicative-Feed (Alpaca): Indicative-Feed statt OPRA-Quotes, verzoegert; "
        "nur Gegenprobe ab Feb 2024."
    )
    lines.append(
        "- Proxy: proxy_not_iv ist eine realisierte Volatilitaets-/Gap-Kennzahl, keine IV; "
        "Proxy wird nie als IV berichtet."
    )
    lines.append(
        "- Kleine Stichprobe (begrenzte Ticker/Quartale); keine Signifikanzbehauptung vor A40."
    )
    lines.append(
        "- Keine Test/OOT-Ableitung: Parameter in Explore festgelegt und per "
        "Pre-Registration-Hash eingefroren; Test/OOT nur Bewertung."
    )
    lines.append(
        "- Expected Move approximiert aus annualisiertem IV/Proxy (IV/sqrt(252)), "
        "nicht aus Optionspreisen (kein QuantLib)."
    )

    lines.extend(["", "## Determinismus & NaN-Politik", ""])
    lines.append(
        "- CSV: UTF-8, LF, feste Spaltenreihenfolge, Floats mit 6 Nachkommastellen, "
        "NaN-Werte als leeres Feld"
    )
    lines.append(
        "- Markdown/Report: UTF-8, LF, feste Abschnittsreihenfolge, NaN-Werte als n/a"
    )
    lines.append(
        "- Aggregation: skipna_without_zero_imputation (NaN nie durch 0 ersetzt)"
    )
    lines.append(
        "- Grafiken: Matplotlib Agg, dpi=300, metadata Software=vol_pipeline_standalone, "
        "deterministische Sortierung/Farben"
    )
    lines.append(
        "- Keine Wall-Clock-Zeitstempel; run_date explizit; Manifest mit sortierten Keys, "
        "relativen Pfaden und ohne Selbsthash"
    )
    return _scrub_artifact_text("\n".join(lines) + "\n")


# --- Grafiken ----------------------------------------------------------------


def _evidence_values_by_event(
    frame: pd.DataFrame, evidence: str
) -> dict[str, dict[int, float]]:
    value_column = _EVIDENCE_VALUE_COLUMN.get(evidence)
    if value_column is None or frame.empty:
        return {}
    subset = frame[frame["evidence_level"].astype(str) == evidence]
    if subset.empty:
        return {}
    offsets = pd.to_numeric(subset["offset"], errors="coerce")
    subset = subset.assign(offset_num=offsets).dropna(subset=["offset_num"])
    result: dict[str, dict[int, float]] = {}
    for event_id, group in subset.groupby("event_id", sort=True):
        values: dict[int, float] = {}
        for row in group.itertuples(index=False):
            offset = int(getattr(row, "offset_num"))
            value = _finite(getattr(row, value_column))
            if offset not in values and math.isfinite(value):
                values[offset] = value
        result[str(event_id)] = values
    return result


def _ramp_curve_data(
    timeline: pd.DataFrame,
) -> tuple[dict[str, dict[int, float]], dict[str, int]]:
    curves: dict[str, dict[int, float]] = {}
    counts: dict[str, int] = {}
    if timeline is None or not isinstance(timeline, pd.DataFrame) or timeline.empty:
        return curves, counts
    if "evidence_level" not in timeline.columns or "offset" not in timeline.columns:
        return curves, counts
    for evidence in EVIDENCE_LEVELS:
        series_map = _evidence_values_by_event(timeline, evidence)
        normalized: dict[int, list[float]] = {}
        count = 0
        for values in series_map.values():
            base = values.get(EVENT_OFFSETS[0], math.nan)
            if not math.isfinite(base) or base <= 0.0:
                continue
            count += 1
            for offset, value in values.items():
                if math.isfinite(value):
                    normalized.setdefault(offset, []).append(value / base)
        if count == 0:
            continue
        curves[evidence] = {
            offset: (
                float(np.median(normalized[offset]))
                if offset in normalized and normalized[offset]
                else math.nan
            )
            for offset in EVENT_OFFSETS
        }
        counts[evidence] = count
    return curves, counts


def _crush_groups(event_metrics: pd.DataFrame) -> list[tuple[str, np.ndarray]]:
    groups: list[tuple[str, np.ndarray]] = []
    if (
        event_metrics is None
        or not isinstance(event_metrics, pd.DataFrame)
        or event_metrics.empty
    ):
        return groups
    if (
        "evidence_level" not in event_metrics.columns
        or "crush_pct" not in event_metrics.columns
    ):
        return groups
    for evidence in EVIDENCE_LEVELS:
        subset = event_metrics[
            event_metrics["evidence_level"].astype(str) == evidence
        ]
        if subset.empty:
            continue
        values = pd.to_numeric(subset["crush_pct"], errors="coerce").to_numpy(
            dtype=float
        )
        valid = values[np.isfinite(values)]
        if valid.size:
            groups.append((evidence, valid))
    return groups


def write_event_study_pngs(
    timeline: pd.DataFrame, event_metrics: pd.DataFrame, out_dir: Path
) -> list[str]:
    """Schreibt beide 300-DPI-PNGs deterministisch (Matplotlib Agg)."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.figure import Figure

    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    colors = {
        "market_iv": "#1f77b4",
        "proxy_not_iv": "#d62728",
        "theoretical_model": "#2ca02c",
        "missing": "#7f7f7f",
    }

    ramp_curves, ramp_counts = _ramp_curve_data(timeline)
    ramp_figure = Figure(figsize=(10, 6), dpi=300)
    ramp_axis = ramp_figure.add_subplot(111)
    plotted = False
    for evidence in EVIDENCE_LEVELS:
        if evidence not in ramp_curves:
            continue
        values = [ramp_curves[evidence].get(offset, math.nan) for offset in EVENT_OFFSETS]
        if not any(math.isfinite(value) for value in values):
            continue
        label = evidence
        if evidence == "proxy_not_iv":
            label += " (proxy, not IV)"
        ramp_axis.plot(
            list(EVENT_OFFSETS),
            values,
            marker="o",
            markersize=3,
            linewidth=1.5,
            color=colors.get(evidence, "#333333"),
            label=f"{label} (n={ramp_counts.get(evidence, 0)})",
        )
        plotted = True
    if not plotted:
        ramp_axis.text(0.5, 0.5, "no timeline data", ha="center", va="center")
    ramp_axis.axvline(0.0, color="#555555", linewidth=0.8, linestyle="--")
    ramp_axis.set_xlabel("offset (trading days from T0)")
    ramp_axis.set_ylabel("median normalized value (T-14 = 1.0)")
    ramp_axis.set_title("Pre-Earnings IV/Proxy Ramp by evidence_level")
    ramp_axis.grid(True, color="#dddddd", linewidth=0.5)
    if plotted:
        ramp_axis.legend(loc="best", fontsize=8)
    ramp_figure.tight_layout()
    ramp_name = "event_study_ramp_curves.png"
    ramp_figure.savefig(
        target / ramp_name,
        format="png",
        dpi=300,
        metadata={"Software": "vol_pipeline_standalone"},
    )

    crush_figure = Figure(figsize=(10, 6), dpi=300)
    crush_axis = crush_figure.add_subplot(111)
    groups = _crush_groups(event_metrics)
    if groups:
        positions = list(range(1, len(groups) + 1))
        box = crush_axis.boxplot(
            [values for _, values in groups],
            positions=positions,
            widths=0.5,
            patch_artist=True,
        )
        for patch, (evidence, _values) in zip(box["boxes"], groups, strict=False):
            patch.set_facecolor(colors.get(evidence, "#999999"))
            patch.set_alpha(0.7)
        crush_axis.set_xticks(positions)
        crush_axis.set_xticklabels(
            [f"{evidence} (n={len(values)})" for evidence, values in groups]
        )
    else:
        crush_axis.text(0.5, 0.5, "no crush observations", ha="center", va="center")
    crush_axis.set_ylabel("crush_pct (T-1 -> T0)")
    crush_axis.set_title("Post-Earnings IV-Crush Distribution by evidence_level")
    crush_axis.grid(True, axis="y", color="#dddddd", linewidth=0.5)
    crush_figure.tight_layout()
    crush_name = "event_study_crush_distribution.png"
    crush_figure.savefig(
        target / crush_name,
        format="png",
        dpi=300,
        metadata={"Software": "vol_pipeline_standalone"},
    )
    return [ramp_name, crush_name]


# --- Artefakte & Manifest ----------------------------------------------------


def _write_frame_csv(frame: pd.DataFrame, columns: Sequence[str], path: Path) -> int:
    if frame is None or not isinstance(frame, pd.DataFrame):
        raise EventStudyError(11, "artifact frame must be a DataFrame")
    if not isinstance(columns, Sequence):
        raise EventStudyError(11, "artifact columns must be a sequence")
    work = frame.copy()
    for column in columns:
        if column not in work.columns:
            work[column] = math.nan
    work = work[list(columns)]
    for column in work.columns:
        if work[column].dtype == object or pd.api.types.is_string_dtype(work[column]):
            work[column] = work[column].map(
                lambda value: (
                    _scrub_artifact_text(value)
                    if isinstance(value, str)
                    else value
                )
            )
    common.write_dataframe_csv(work, path)
    return int(len(work))


def write_event_study_artifacts(
    *,
    out_dir: Path,
    summary_df: pd.DataFrame,
    event_metrics: pd.DataFrame,
    timeline: pd.DataFrame,
    report_text: str,
    manifest_fields: Mapping[str, Any] | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Schreibt alle event_study_*-Artefakte deterministisch und liefert das Manifest."""
    target = Path(out_dir)
    try:
        config_guard.assert_writable_target(
            target,
            Path(core_root) if core_root is not None else Path.cwd(),
        )
    except config_guard.WritableTargetError as exc:
        raise EventStudyError(12, exc.public_message) from None
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise EventStudyError(12, "could not create output directory") from None

    _write_frame_csv(summary_df, SUMMARY_COLUMNS, target / "event_study_summary.csv")
    _write_frame_csv(event_metrics, EVENTS_COLUMNS, target / "event_study_events.csv")
    _write_frame_csv(timeline, TIMELINE_COLUMNS, target / "event_study_timeline.csv")
    (target / "event_study_report.md").write_text(
        _scrub_artifact_text(report_text),
        encoding="utf-8",
        newline="\n",
    )
    try:
        write_event_study_pngs(timeline, event_metrics, target)
    except OSError:
        raise EventStudyError(12, "could not write graphics") from None

    artifacts: list[dict[str, Any]] = []
    for name in sorted(ARTIFACTS):
        path = target / name
        if not path.is_file():
            raise EventStudyError(10, f"missing artifact after write: {name}")
        artifacts.append(
            {
                "name": name,
                "sha256": common.sha256_file(path),
                "bytes": int(path.stat().st_size),
            }
        )

    base = copy.deepcopy(dict(manifest_fields or {}))
    manifest: dict[str, Any] = {
        "manifest_version": str(base.pop("manifest_version", "1.0")),
    }
    manifest.update(base)
    manifest["artifacts"] = artifacts
    manifest.setdefault("run_date", "")
    manifest.setdefault("tool_version", __version__)
    manifest = _sanitize_recursive(manifest)
    manifest = {str(key): manifest[key] for key in sorted(manifest)}
    common.write_json_deterministic(manifest, target / MANIFEST_NAME)

    rules_section = manifest.get("rules")
    pre_hash = (
        rules_section.get("pre_registration_hash")
        if isinstance(rules_section, dict)
        else None
    )
    return {
        "artifacts": artifacts,
        "manifest": manifest,
        "pre_registration_hash": pre_hash,
    }


# --- Quellen laden & Runner --------------------------------------------------


def _read_csv_source(
    path: Path,
    label: str,
    required_columns: Sequence[str],
    *,
    required: bool,
) -> pd.DataFrame | None:
    if not path.is_file():
        if required:
            raise EventStudyError(10, f"missing required source: {label}")
        return None
    try:
        frame = pd.read_csv(path)
    except OSError:
        raise EventStudyError(10, f"source unreadable: {label}") from None
    except (
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        UnicodeDecodeError,
        ValueError,
    ):
        raise EventStudyError(11, f"source not valid CSV: {label}") from None
    if frame.empty:
        if required:
            raise EventStudyError(11, f"source has 0 rows: {label}")
        return frame
    missing = [column for column in required_columns if column not in frame.columns]
    if missing:
        raise EventStudyError(
            11, f"missing columns in {label}: " + ", ".join(missing)
        )
    return frame


def load_event_study_sources(sources_dir: Path) -> dict[str, pd.DataFrame]:
    """Liest Pflicht-/Optionsquellen relativ unter sources_dir (offline, read-only)."""
    base = Path(sources_dir)

    earnings = _read_csv_source(
        base / "sec_earnings" / "earnings_events.csv",
        "sec_earnings/earnings_events.csv",
        ("timestamp", "ticker", "session"),
        required=True,
    )
    ohlcv = _read_csv_source(
        base / "yahoo" / "ohlcv.csv",
        "yahoo/ohlcv.csv",
        ("timestamp", "ticker", "high", "low", "close"),
        required=True,
    )
    option_chain = _read_csv_source(
        base / "dolt_options" / "option_chain.csv",
        "dolt_options/option_chain.csv",
        ("date", "vol", "delta"),
        required=False,
    )
    if option_chain is None:
        option_chain = pd.DataFrame(
            columns=["date", "act_symbol", "vol", "delta", "iv_source"]
        )
    elif not option_chain.empty and not (
        "act_symbol" in option_chain.columns or "ticker" in option_chain.columns
    ):
        raise EventStudyError(
            11,
            "missing columns in dolt_options/option_chain.csv: act_symbol|ticker",
        )
    proxy = _read_csv_source(
        base / "realized_vol_proxy" / "realized_vol_proxy.csv",
        "realized_vol_proxy/realized_vol_proxy.csv",
        ("timestamp", "ticker"),
        required=False,
    )
    if proxy is None:
        proxy = pd.DataFrame(
            columns=["timestamp", "ticker", "rv_cc_20", "proxy_not_iv"]
        )
    elif not proxy.empty and not (
        "rv_cc_20" in proxy.columns or "proxy_value" in proxy.columns
    ):
        raise EventStudyError(
            11,
            "missing columns in realized_vol_proxy/realized_vol_proxy.csv: "
            "proxy_value|rv_cc_20",
        )
    elif not proxy.empty:
        _validate_proxy_flags(
            proxy, "realized_vol_proxy/realized_vol_proxy.csv"
        )
    vix = _read_csv_source(
        base / "cboe_vix" / "vix.csv",
        "cboe_vix/vix.csv",
        ("close",),
        required=False,
    )
    vix_label = "cboe_vix/vix.csv"
    if vix is None:
        vix_label = "yahoo/vix.csv"
        vix = _read_csv_source(
            base / "yahoo" / "vix.csv",
            vix_label,
            ("close",),
            required=False,
        )
    if vix is None:
        vix = pd.DataFrame(columns=["date", "timestamp", "close"])
    elif not vix.empty and not (
        "date" in vix.columns or "timestamp" in vix.columns
    ):
        raise EventStudyError(
            11, f"missing columns in {vix_label}: date|timestamp"
        )
    return {
        "earnings": earnings if earnings is not None else pd.DataFrame(),
        "ohlcv": ohlcv if ohlcv is not None else pd.DataFrame(),
        "option_chain": option_chain,
        "proxy": proxy,
        "vix": vix,
    }


def _relative_label(path: Path, core_root: Path) -> str:
    try:
        resolved = Path(path).resolve()
        core = Path(core_root).resolve()
        return resolved.relative_to(core).as_posix()
    except (ValueError, OSError):
        return Path(path).name


def _load_rules_for_run(
    rules: Mapping[str, Any] | None,
    rules_path: Path | None,
) -> tuple[dict[str, Any], str, Path | None, bool]:
    resolved_path = (
        Path(rules_path) if rules_path is not None else thesis_rules.DEFAULT_RULES_PATH
    )
    if rules is None:
        try:
            result = thesis_rules.validate_rules_file(resolved_path)
        except Exception as exc:  # noqa: BLE001
            raise EventStudyError(1, f"invalid rules: {exc}") from None
        if not result.ok or result.config is None:
            message = "; ".join(result.errors) if result.errors else "invalid rules"
            raise EventStudyError(1, "invalid rules: " + message)
        return (
            result.config,
            result.rules_file_sha256 or "",
            resolved_path,
            False,
        )
    if not isinstance(rules, Mapping):
        raise EventStudyError(1, "invalid rules: root must be an object")
    try:
        schema = config_guard.load_schema(thesis_rules.DEFAULT_SCHEMA_PATH)
        result = thesis_rules.validate_rules(dict(rules), schema)
    except Exception as exc:  # noqa: BLE001
        raise EventStudyError(
            1, f"invalid rules: {_scrub_artifact_text(exc)}"
        ) from None
    if not result.ok or result.config is None:
        message = "; ".join(result.errors) if result.errors else "invalid rules"
        raise EventStudyError(1, "invalid rules: " + message)
    # Inline-Regeln: Manifest beschreibt die tatsaechlich verwendete kanonische Form.
    try:
        canonical = config_guard.canonical_config_json(dict(rules))
    except (TypeError, ValueError):
        raise EventStudyError(
            1, "invalid rules: cannot canonicalise inline rules"
        ) from None
    file_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return result.config, file_sha256, None, True


def run_event_study(
    *,
    out_dir: Path,
    run_date: str,
    sources_dir: Path | None = None,
    rules_path: Path | None = None,
    expected_rules_hash: str | None = None,
    earnings: pd.DataFrame | None = None,
    ohlcv: pd.DataFrame | None = None,
    market_iv: pd.DataFrame | None = None,
    proxy: pd.DataFrame | None = None,
    vix: pd.DataFrame | None = None,
    rules: Mapping[str, Any] | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Fuehrt die Event-Study offline/deterministisch aus und schreibt
    alle event_study_*-Artefakte."""
    if not common.is_valid_iso_date(run_date):
        raise EventStudyError(1, "run_date must be YYYY-MM-DD")
    (
        rules_obj,
        rules_file_sha256,
        resolved_rules_path,
        inline_rules,
    ) = _load_rules_for_run(rules, rules_path)
    try:
        pre_hash = thesis_rules.pre_registration_hash(rules_obj)
        if expected_rules_hash is not None:
            thesis_rules.assert_rules_frozen(rules_obj, expected_rules_hash)
    except thesis_rules.RulesError as exc:
        raise EventStudyError(exc.exit_code or 1, exc.public_message) from None

    loaded_sources: dict[str, pd.DataFrame] = {}
    input_hashes: list[dict[str, Any]] = []
    if sources_dir is not None:
        sources_base = Path(sources_dir)
        loaded_sources = load_event_study_sources(sources_base)
        key_by_path = {
            "sec_earnings/earnings_events.csv": "earnings",
            "yahoo/ohlcv.csv": "ohlcv",
            "dolt_options/option_chain.csv": "option_chain",
            "realized_vol_proxy/realized_vol_proxy.csv": "proxy",
            "cboe_vix/vix.csv": "vix",
        }
        for relative in _SOURCE_FILES:
            file_path = sources_base / relative
            if not file_path.is_file():
                continue
            frame = loaded_sources.get(key_by_path.get(relative, ""))
            input_hashes.append(
                {
                    "path": relative,
                    "sha256": common.sha256_file(file_path),
                    "rows": int(len(frame)) if isinstance(frame, pd.DataFrame) else 0,
                }
            )
        input_hashes.sort(key=lambda entry: entry["path"])

    earnings_frame = earnings if earnings is not None else loaded_sources.get("earnings")
    ohlcv_frame = ohlcv if ohlcv is not None else loaded_sources.get("ohlcv")
    if earnings_frame is None:
        raise EventStudyError(10, "missing required source: earnings")
    if ohlcv_frame is None:
        raise EventStudyError(10, "missing required source: ohlcv")
    if not isinstance(earnings_frame, pd.DataFrame) or earnings_frame.empty:
        raise EventStudyError(11, "source has 0 rows: earnings")
    if not isinstance(ohlcv_frame, pd.DataFrame) or ohlcv_frame.empty:
        raise EventStudyError(11, "source has 0 rows: ohlcv")

    if market_iv is None:
        option_chain = loaded_sources.get("option_chain")
        if (
            isinstance(option_chain, pd.DataFrame)
            and not option_chain.empty
        ):
            market_iv_frame = aggregate_market_iv(option_chain, rules_obj)
        else:
            market_iv_frame = pd.DataFrame(
                columns=["date", "ticker", "iv_source", "iv_value"]
            )
    else:
        market_iv_frame = market_iv
    proxy_frame = proxy if proxy is not None else loaded_sources.get("proxy")
    vix_frame = vix if vix is not None else loaded_sources.get("vix")

    timeline = build_event_timeline(
        earnings_frame,
        ohlcv_frame,
        market_iv=market_iv_frame,
        proxy=proxy_frame,
        vix=vix_frame,
        rules=rules_obj,
    )
    events = compute_event_metrics(timeline, rules_obj)
    summary = summarize_event_study(events, rules_obj)

    try:
        splits = thesis_rules.split_bounds(rules_obj)
        oot_list = list(thesis_rules.oot_tickers(rules_obj))
    except thesis_rules.RulesError as exc:
        raise EventStudyError(exc.exit_code or 1, exc.public_message) from None
    universe = rules_obj.get("universe") if isinstance(rules_obj, dict) else {}
    universe_map = universe if isinstance(universe, Mapping) else {}
    pre_registration = (
        rules_obj.get("pre_registration") if isinstance(rules_obj, dict) else {}
    )
    pre_map = pre_registration if isinstance(pre_registration, Mapping) else {}
    metadata = rules_obj.get("metadata") if isinstance(rules_obj, dict) else {}
    metadata_map = metadata if isinstance(metadata, Mapping) else {}

    meta: dict[str, Any] = {
        "run_date": str(run_date),
        "splits": {
            name: {"start": bounds[0], "end": bounds[1]}
            for name, bounds in splits.items()
        },
        "universe": {
            "earnings_tickers": list(universe_map.get("earnings_tickers", [])),
            "etf_reference_tickers": list(
                universe_map.get("etf_reference_tickers", [])
            ),
        },
        "oot_ticker_holdout": oot_list,
        "rules_file_sha256": rules_file_sha256,
        "pre_registration_hash": pre_hash,
        "hash_scope": str(pre_map.get("hash_scope", "")),
        "tool_version": __version__,
    }
    if metadata_map.get("title"):
        meta["rules_title"] = str(metadata_map.get("title"))

    report_text = render_event_study_report(summary, events, meta)

    event_cfg = _event_study_config(rules_obj)
    regime_cfg = (
        event_cfg.get("regimes")
        if isinstance(event_cfg.get("regimes"), Mapping)
        else {}
    )
    stats_cfg = (
        event_cfg.get("statistics")
        if isinstance(event_cfg.get("statistics"), Mapping)
        else {}
    )
    parameters = {
        "window_pre": int(event_cfg.get("window_pre", 14)),
        "window_post": int(event_cfg.get("window_post", 5)),
        "percentiles": [
            int(value) for value in stats_cfg.get("percentiles", [10, 25, 50, 75, 90])
        ],
        "vix_low_max": float(regime_cfg.get("vix_low_max", 20.0)),
        "risk_off_vix_change_5d_pct": float(
            regime_cfg.get("risk_off_vix_change_5d_pct", 0.10)
        ),
    }
    core_root_value = Path(core_root) if core_root is not None else Path.cwd()
    if inline_rules or resolved_rules_path is None:
        manifest_rules_path = "inline_rules"
    else:
        manifest_rules_path = _relative_label(
            resolved_rules_path, core_root_value
        )
    manifest_fields = {
        "manifest_version": "1.0",
        "run_date": str(run_date),
        "rules": {
            "path": manifest_rules_path,
            "file_sha256": rules_file_sha256,
            "pre_registration_hash": pre_hash,
            "hash_scope": str(pre_map.get("hash_scope", "")),
        },
        "parameters": parameters,
        "input_hashes": input_hashes,
        "tool_version": __version__,
    }
    write_result = write_event_study_artifacts(
        out_dir=Path(out_dir),
        summary_df=summary,
        event_metrics=events,
        timeline=timeline,
        report_text=report_text,
        manifest_fields=manifest_fields,
        core_root=core_root_value,
    )
    counts = {
        "earnings_events": int(len(earnings_frame)),
        "timeline_rows": int(len(timeline)),
        "event_series_rows": int(len(events)),
        "unique_events": int(events["event_id"].nunique()) if not events.empty else 0,
        "summary_rows": int(len(summary)),
    }
    return {
        "summary": summary,
        "events": events,
        "timeline": timeline,
        "report": report_text,
        "manifest": write_result["manifest"],
        "artifacts": write_result["artifacts"],
        "counts": counts,
        "pre_registration_hash": pre_hash,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.thesis_event_study",
        description="Run the deterministic thesis IV event study offline.",
    )
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_OUT_DIR))
    parser.add_argument("--run-date", required=True)
    parser.add_argument("--sources-dir", type=Path, default=None)
    parser.add_argument("--rules", type=Path, default=None)
    parser.add_argument("--expected-rules-hash", default=None)
    parser.add_argument("--core-root", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_event_study(
            out_dir=args.out_dir,
            run_date=args.run_date,
            sources_dir=args.sources_dir,
            rules_path=args.rules,
            expected_rules_hash=args.expected_rules_hash,
            core_root=args.core_root,
        )
    except EventStudyError as exc:
        sys.stderr.write(f"event_study error: {_scrub_artifact_text(exc.public_message)}\n")
        return exc.exit_code
    except OSError:
        sys.stderr.write("event_study error: source or target unreadable/unwritable\n")
        return 10
    except Exception:  # noqa: BLE001 - CLI exit ohne Traceback
        sys.stderr.write("event_study error: event study failed\n")
        return 1
    sys.stdout.write(
        f"event_study_ok artifacts={len(result['artifacts'])} "
        f"events={result['counts']['unique_events']}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
