"""Machbarkeits-Gate (A37): Quellen live/offline prüfen und deterministischen Report schreiben."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from vol_pipeline import config_guard
from vol_pipeline.sources import common
from vol_pipeline.sources import (
    alpaca_options_loader,
    dolt_options_loader,
    realized_vol_proxy,
    sec_earnings_loader,
    yahoo_loader,
)

VERDICT_CHECKABLE = "prüfbar"
VERDICT_PROXY_ONLY = "nur Proxy"
VERDICT_NOT_CHECKABLE = "nicht historisch prüfbar mit freien Quellen"
DEFAULT_ARTIFACT_DIR = "artifacts/thesis/feasibility_report.md"
DEFAULT_SOURCES_DIR = "artifacts/sources"
DEFAULT_SEC_TICKERS = ("AAPL", "AMZN", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V")
DEFAULT_DOLT_DATES = ("2024-10-31", "2024-02-16")
THESIS_ELEMENTS = (
    (
        "1",
        "Systematische Volatilitaetsmuster (Pre-Earnings-IV-Ramp / Post-Earnings-IV-Crush)",
    ),
    (
        "2",
        "Prozessdisziplin & Law of Large Numbers (Stichprobenstabilitaet, kleine Positionsgroessen, Zyklusverteilung)",
    ),
    (
        "3",
        "Empirische Quantifizierung & regelbasierter Ausstieg (Quantify & Qualify, IV-Zeit-Stopp, Underlying-Stopp)",
    ),
    (
        "4",
        "Kontrolliertes Risiko durch Stresstesting (<1 % Extremverlust, Circuit Breaker)",
    ),
)
PROVENANCE_DOLTHUB = (
    "DoltHub post-no-preference/options: oeffentliches Dolt-Repo/SQL-API ohne Key, "
    "taegliche EOD-Snapshots (option_chain, volatility_history). Herkunft, Lizenz und ToS "
    "der Community-Daten sind NICHT ausdruecklich dokumentiert; keine Boersen-/OPRA-Lizenz. "
    "Nur interne Forschung, keine Redistribution; Stichprobenvalidierung gegen Alpaca/Yahoo "
    "und Datenqualitaetsmessung (Null-Bid/Ask, weite Spreads, IV-Artefakte) erforderlich."
)
PROVENANCE_ALPACA = (
    "Alpaca Basic/Indicative: Free-Tier nutzt Indicative Pricing Feed (Ableitung des "
    "OPRA-Feeds, keine echten OPRA-Quotes; Trades 15 Min verzoegert), 200 API-Calls/Minute, "
    "historische Optionsdaten ab Feb 2024. OPRA/Algo Trader Plus (99 USD/Monat) wird nicht "
    "verwendet. Keys nur aus ENV/.env, niemals in Logs/Artefakten."
)
PROVENANCE_YAHOO = (
    "Yahoo Finance: Multi-Jahres-OHLCV ueber die oeffentliche Chart-HTTP-API (yfinance-"
    "kompatible Semantik; direkter urllib-Aufruf wegen bestehendem AST-Import-Guard). "
    "Optionsketten nur aktuell (Forward-Snapshot), keine Historie. Eigener Cache unter "
    "artifacts/sources/yahoo/; keine Schreibzugriffe auf raw_data/prepared_data/runs."
)
PROVENANCE_SEC = (
    "SEC EDGAR Submissions-API: offizielle 8-K-Item-2.02-Filings inkl. acceptanceDateTime "
    "(UTC), User-Agent-Pflicht, CIK-/Ticker-Mapping, Cache; primaere Earnings-Timing-Quelle."
)
PROVENANCE_CBOE = (
    "CBOE frei: VIX-Tageshistorie-CSV ab 1990; keine historischen Optionsketten frei "
    "(DataShop kostenpflichtig). Reddit-Behauptung 'CBOE EOD-Chains frei' ist irrefuehrend."
)
PROVENANCE_POLICY = (
    "Nicht verwendet: kostenpflichtige Datenabos/OPRA, Scraping gegen ToS, Secrets in "
    "Artefakten, erfundene IV-Historie, Flat-Vol-Black-Scholes als Realitaet. Bezahlte "
    "Anbieter (z. B. OPRA, OptionsDX) nur als dokumentierte Alternative, nicht als Quelle."
)


def _fmt(value: Any, digits: int = 6) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return "n/a"
        return f"{value:.{digits}f}"
    return common.scrub_text(value)


def _fmt_pct(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    return f"{value * 100.0:.4f} %"


def _md_cell(value: Any) -> str:
    return _fmt(value).replace("|", "\\|").replace("\n", " ")


def option_quality_metrics(frame: pd.DataFrame | None) -> dict[str, Any]:
    if frame is None or len(frame) == 0:
        return {
            "rows": 0,
            "null_bid": 0,
            "null_ask": 0,
            "invalid_quotes": 0,
            "negative_spreads": 0,
            "iv_column": "",
            "iv_nan": 0,
            "iv_nonpositive": 0,
            "iv_above_500pct": 0,
            "spread_median": None,
            "spread_p90": None,
            "spread_max": None,
            "date_min": "",
            "date_max": "",
            "tickers": [],
            "expirations": 0,
            "strikes": 0,
        }
    data = frame.copy()
    rows = int(len(data))
    bid = pd.to_numeric(data.get("bid"), errors="coerce") if "bid" in data.columns else pd.Series([math.nan] * rows)
    ask = pd.to_numeric(data.get("ask"), errors="coerce") if "ask" in data.columns else pd.Series([math.nan] * rows)
    null_bid = int(bid.isna().sum())
    null_ask = int(ask.isna().sum())
    invalid_quotes = int(
        (bid.isna() | ask.isna() | (bid < 0) | (ask < 0)).sum()
    )
    negative_spreads = int(((ask < bid) & bid.notna() & ask.notna()).sum())
    iv_column = ""
    for candidate in ("vol", "implied_volatility", "iv"):
        if candidate in data.columns:
            iv_column = candidate
            break
    iv_nan = iv_nonpositive = iv_above = 0
    if iv_column:
        iv_values = pd.to_numeric(data[iv_column], errors="coerce")
        iv_nan = int(iv_values.isna().sum())
        finite = iv_values.dropna()
        iv_nonpositive = int((finite <= 0.0).sum())
        iv_above = int((finite > 5.0).sum())
    spreads = pd.Series(
        [
            common.relative_spread(b, a)
            for b, a in zip(bid.tolist(), ask.tolist(), strict=False)
        ],
        dtype="float64",
    )
    valid_spreads = spreads[spreads.apply(lambda v: isinstance(v, float) and math.isfinite(v))]
    spread_median = float(valid_spreads.quantile(0.5)) if not valid_spreads.empty else None
    spread_p90 = float(valid_spreads.quantile(0.9)) if not valid_spreads.empty else None
    spread_max = float(valid_spreads.max()) if not valid_spreads.empty else None
    date_min = date_max = ""
    if "date" in data.columns:
        dates = data["date"].dropna().astype(str)
        dates = dates[dates.str.strip() != ""]
        if not dates.empty:
            date_min = str(dates.min())
            date_max = str(dates.max())
    elif "timestamp" in data.columns:
        stamps = data["timestamp"].dropna().astype(str)
        stamps = stamps[stamps.str.strip() != ""]
        if not stamps.empty:
            date_min = str(stamps.min())
            date_max = str(stamps.max())
    tickers: list[str] = []
    ticker_column = "act_symbol" if "act_symbol" in data.columns else "underlying_symbol"
    if ticker_column in data.columns:
        tickers = sorted(
            {
                str(value).strip().upper()
                for value in data[ticker_column].dropna().tolist()
                if str(value).strip()
            }
        )
    expirations = 0
    if "expiration" in data.columns:
        expirations = int(data["expiration"].dropna().nunique())
    elif "expiration_date" in data.columns:
        expirations = int(data["expiration_date"].dropna().nunique())
    strikes = int(data["strike"].dropna().nunique()) if "strike" in data.columns else 0
    return {
        "rows": rows,
        "null_bid": null_bid,
        "null_ask": null_ask,
        "invalid_quotes": invalid_quotes,
        "negative_spreads": negative_spreads,
        "iv_column": iv_column,
        "iv_nan": iv_nan,
        "iv_nonpositive": iv_nonpositive,
        "iv_above_500pct": iv_above,
        "spread_median": spread_median,
        "spread_p90": spread_p90,
        "spread_max": spread_max,
        "date_min": date_min,
        "date_max": date_max,
        "tickers": tickers,
        "expirations": expirations,
        "strikes": strikes,
    }


def _default_getter(timeout: float = 60.0) -> Callable[[str, dict[str, str]], bytes]:
    def getter(url: str, headers: dict[str, str]) -> bytes:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    return getter


def _noop_sleeper(_seconds: float) -> None:
    return None


def probe_dolthub(
    getter: Callable[[str, dict[str, str]], bytes],
    *,
    ticker: str = "AAPL",
    dates: Sequence[str] = DEFAULT_DOLT_DATES,
    sleeper: Callable[[float], None] | None = None,
    max_retries: int = 2,
    backoff_seconds: float = 0.5,
    timeout: float = 60.0,
) -> dict[str, Any]:
    client = dolt_options_loader.DoltClient(
        getter=getter,
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=backoff_seconds,
        sleeper=sleeper if sleeper is not None else _noop_sleeper,
    )
    ticker_text = str(ticker).strip().upper()
    day_results: list[dict[str, Any]] = []
    frames: list[pd.DataFrame] = []
    total_rows = 0
    for date in sorted({str(item).strip() for item in dates if str(item).strip()}):
        try:
            rows = client.fetch_option_chain(ticker_text, date)
            columns = sorted(rows[0].keys()) if rows else []
            frame = dolt_options_loader.normalize_option_chain(rows)
            frames.append(frame)
            total_rows += int(len(frame))
            day_results.append(
                {
                    "date": date,
                    "status": "ok",
                    "rows": int(len(rows)),
                    "columns": columns,
                    "error": "",
                }
            )
        except Exception as exc:  # noqa: BLE001
            day_results.append(
                {
                    "date": date,
                    "status": "error",
                    "rows": 0,
                    "columns": [],
                    "error": common.scrub_text(exc),
                }
            )
    combined = (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=dolt_options_loader.OPTION_COLUMNS)
    )
    ok_days = [entry for entry in day_results if entry["status"] == "ok" and entry["rows"] > 0]
    status = "ok" if ok_days else ("empty" if any(entry["status"] == "ok" for entry in day_results) else "error")
    return {
        "source": "dolthub",
        "status": status,
        "ticker": ticker_text,
        "dates": day_results,
        "rows": int(total_rows),
        "metrics": option_quality_metrics(combined),
        "frame": combined,
    }


def probe_sec(
    getter: Callable[[str, dict[str, str]], bytes],
    *,
    tickers: Sequence[str],
    user_agent: str,
    out_dir: Path,
    cache_dir: Path | None = None,
    min_interval_seconds: float = 0.2,
    max_archive_files: int = 20,
    start_date: str | None = None,
    end_date: str | None = None,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    try:
        result = sec_earnings_loader.run_sec_earnings_loader(
            out_dir,
            tickers=tickers,
            getter=getter,
            user_agent=user_agent,
            cache_dir=cache_dir,
            min_interval_seconds=min_interval_seconds,
            max_archive_files=max_archive_files,
            start_date=start_date,
            end_date=end_date,
            sleeper=sleeper if sleeper is not None else _noop_sleeper,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "source": "sec_edgar",
            "status": "error",
            "rows": 0,
            "error": common.scrub_text(exc),
            "tickers": sorted({str(item).strip().upper() for item in tickers}),
        }
    frame = result["events"]
    manifest = result.get("manifest", {})
    manifest_params = (
        manifest.get("parameters", {}) if isinstance(manifest, Mapping) else {}
    )
    sessions: dict[str, int] = {}
    if "session" in frame.columns:
        for key, value in frame["session"].value_counts().sort_index().items():
            sessions[str(key)] = int(value)
    timestamps = frame["timestamp"].astype(str) if "timestamp" in frame.columns and not frame.empty else pd.Series([], dtype=str)
    timestamps = timestamps[timestamps.str.strip() != ""]
    return {
        "source": "sec_edgar",
        "status": "ok" if len(frame) > 0 else "empty",
        "rows": int(len(frame)),
        "tickers": sorted({str(item).strip().upper() for item in tickers}),
        "date_min": str(timestamps.min()) if not timestamps.empty else "",
        "date_max": str(timestamps.max()) if not timestamps.empty else "",
        "start_date": str(manifest_params.get("start_date", start_date or "")),
        "end_date": str(manifest_params.get("end_date", end_date or "")),
        "available_at_column": "available_at" in frame.columns,
        "sessions": sessions,
        "stats": result.get("stats", {}),
        "manifest": manifest,
        "error": "",
    }


def probe_cboe(
    getter: Callable[[str, dict[str, str]], bytes],
    *,
    out_dir: Path | None = None,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    try:
        raw = yahoo_loader.fetch_vix_csv(
            getter=getter,
            sleeper=sleeper if sleeper is not None else _noop_sleeper,
        )
        frame = yahoo_loader.normalize_vix_csv(raw)
        manifest: dict[str, Any] = {}
        if out_dir is not None:
            manifest = common.write_source_artifacts(
                out_dir,
                {"vix.csv": frame},
                source="cboe_vix",
                parameters={"url": yahoo_loader.CBOE_VIX_URL, "ticker": "VIX"},
            )
        dates = frame["date"].astype(str) if "date" in frame.columns and not frame.empty else pd.Series([], dtype=str)
        return {
            "source": "cboe_vix",
            "status": "ok" if len(frame) > 0 else "empty",
            "rows": int(len(frame)),
            "date_min": str(dates.min()) if not dates.empty else "",
            "date_max": str(dates.max()) if not dates.empty else "",
            "manifest": manifest,
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "source": "cboe_vix",
            "status": "error",
            "rows": 0,
            "date_min": "",
            "date_max": "",
            "manifest": {},
            "error": common.scrub_text(exc),
        }


def probe_yahoo(
    getter: Callable[[str, dict[str, str]], bytes],
    *,
    ticker: str,
    start: str,
    end: str,
    out_dir: Path | None = None,
    interval: str = "1d",
    adjusted: bool = False,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    try:
        payload = yahoo_loader.fetch_chart_json(
            ticker,
            start=start,
            end=end,
            interval=interval,
            getter=getter,
            sleeper=sleeper if sleeper is not None else _noop_sleeper,
        )
        frame = yahoo_loader.normalize_chart(
            payload, ticker=ticker, timeframe=interval, adjusted=adjusted
        )
        manifest: dict[str, Any] = {}
        if out_dir is not None:
            manifest = common.write_source_artifacts(
                out_dir,
                {"ohlcv.csv": frame},
                source="yahoo",
                parameters={
                    "tickers": [str(ticker).strip().upper()],
                    "start": str(start),
                    "end": str(end),
                    "interval": str(interval),
                    "adjusted": bool(adjusted),
                },
            )
        timestamps = frame["timestamp"].astype(str) if "timestamp" in frame.columns and not frame.empty else pd.Series([], dtype=str)
        return {
            "source": "yahoo",
            "status": "ok" if len(frame) > 0 else "empty",
            "ticker": str(ticker).strip().upper(),
            "rows": int(len(frame)),
            "date_min": str(timestamps.min()) if not timestamps.empty else "",
            "date_max": str(timestamps.max()) if not timestamps.empty else "",
            "manifest": manifest,
            "frame": frame,
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "source": "yahoo",
            "status": "error",
            "ticker": str(ticker).strip().upper(),
            "rows": 0,
            "date_min": "",
            "date_max": "",
            "manifest": {},
            "frame": pd.DataFrame(),
            "error": common.scrub_text(exc),
        }


def _compare_dolt_alpaca(
    dolt_frame: pd.DataFrame | None,
    *,
    instrument: Mapping[str, Any] | None,
    alpaca_bars: pd.DataFrame | None,
) -> dict[str, Any]:
    if dolt_frame is None or dolt_frame.empty:
        return {"status": "unavailable", "reason": "keine DoltHub-Stichprobe"}
    if instrument is None or alpaca_bars is None or alpaca_bars.empty:
        return {"status": "unavailable", "reason": "keine passenden Alpaca-Bars"}
    expiration = str(instrument.get("expiration_date") or "")
    strike = instrument.get("strike")
    side = str(instrument.get("call_put") or "").strip().lower()
    try:
        strike_value = float(strike)
    except (TypeError, ValueError):
        strike_value = math.nan
    candidate = dolt_frame[
        (dolt_frame["expiration"].astype(str) == expiration)
        & (dolt_frame["call_put"].astype(str).str.lower() == side)
    ].copy()
    if not candidate.empty and math.isfinite(strike_value):
        candidate["_strike_diff"] = (
            pd.to_numeric(candidate["strike"], errors="coerce") - strike_value
        ).abs()
        candidate = candidate.sort_values(
            ["_strike_diff", "date"], kind="mergesort"
        )
    elif not candidate.empty:
        candidate = candidate.sort_values(["date", "strike"], kind="mergesort")
    if candidate.empty:
        return {
            "status": "unavailable",
            "reason": f"kein DoltHub-Quote fuer {instrument.get('symbol', '')}",
        }
    row = candidate.iloc[0]
    bars = alpaca_bars.copy()
    instrument_symbol = str(instrument.get("symbol") or "").strip().upper()
    if instrument_symbol and "symbol" in bars.columns:
        bars = bars[bars["symbol"].astype(str).str.upper() == instrument_symbol]
    if bars.empty:
        return {
            "status": "unavailable",
            "reason": f"keine Alpaca-Bars fuer {instrument_symbol or 'Kontrakt'}",
        }
    bars["_ts"] = pd.to_datetime(bars["timestamp"], utc=True, errors="coerce")
    bars = bars.sort_values("_ts", kind="mergesort")
    last_bar = bars.iloc[-1] if not bars.empty else None
    alpaca_close = common.parse_float(last_bar["close"]) if last_bar is not None else math.nan
    dolt_mid = common.parse_float(row.get("mid"))
    dolt_bid = common.parse_float(row.get("bid"))
    dolt_ask = common.parse_float(row.get("ask"))
    diff_abs = alpaca_close - dolt_mid if pd.notna(alpaca_close) and pd.notna(dolt_mid) else math.nan
    diff_pct = diff_abs / dolt_mid if pd.notna(diff_abs) and dolt_mid and dolt_mid > 0 else math.nan
    return {
        "status": "ok",
        "symbol": str(instrument.get("symbol", "")),
        "expiration_date": expiration,
        "strike": strike_value if math.isfinite(strike_value) else None,
        "call_put": side,
        "dolt_date": str(row.get("date", "")),
        "dolt_bid": dolt_bid if pd.notna(dolt_bid) else None,
        "dolt_ask": dolt_ask if pd.notna(dolt_ask) else None,
        "dolt_mid": dolt_mid if pd.notna(dolt_mid) else None,
        "alpaca_last_bar_close": alpaca_close if pd.notna(alpaca_close) else None,
        "alpaca_last_bar_timestamp": (
            str(last_bar.get("timestamp", "")) if last_bar is not None else ""
        ),
        "diff_abs": diff_abs if pd.notna(diff_abs) else None,
        "diff_pct": diff_pct if pd.notna(diff_pct) else None,
        "note": "Stichprobe EOD-Mid (DoltHub) vs. letzter 5-Min-Bar-Close (Alpaca Indicative); kein OPRA-Fill.",
    }


def probe_alpaca(
    *,
    env: Mapping[str, str] | None = None,
    dotenv_path: Path | str | None = None,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    ticker: str = "AAPL",
    expiration_date: str = "2024-03-15",
    bars_start: str = "2024-02-16T14:30:00Z",
    bars_end: str = "2024-02-16T21:00:00Z",
    dolt_frame: pd.DataFrame | None = None,
    underlying_close: float | None = None,
    min_interval_seconds: float = 0.3,
    clock: Callable[[], float] | None = None,
    sleeper: Callable[[float], None] | None = None,
    snapshot_time: str | None = None,
    out_dir: Path | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    ticker_text = str(ticker).strip().upper()
    try:
        key_id, secret_key = alpaca_options_loader.resolve_alpaca_credentials(
            env=env, dotenv_path=dotenv_path
        )
    except common.SourceError as exc:
        return {
            "source": "alpaca_indicative",
            "status": "missing_credentials",
            "error": common.scrub_text(exc),
            "ticker": ticker_text,
            "endpoints": {},
            "comparison": {"status": "unavailable", "reason": "keine Alpaca-Credentials"},
        }
    secrets = (key_id, secret_key)
    if getter is None:
        return {
            "source": "alpaca_indicative",
            "status": "error",
            "error": "kein Getter injiziert",
            "ticker": ticker_text,
            "endpoints": {},
            "comparison": {"status": "unavailable", "reason": "kein Getter"},
        }
    client = alpaca_options_loader.AlpacaClient(
        key_id,
        secret_key,
        getter=getter,
        min_interval_seconds=min_interval_seconds,
        clock=clock,
        sleeper=sleeper if sleeper is not None else _noop_sleeper,
    )
    endpoints: dict[str, dict[str, Any]] = {}
    contracts_frame = pd.DataFrame()
    trades_frame = pd.DataFrame(columns=alpaca_options_loader.TRADE_COLUMNS)
    snapshot_frame = pd.DataFrame(columns=alpaca_options_loader.SNAPSHOT_COLUMNS)
    instrument: dict[str, Any] | None = None
    candidates: list[dict[str, Any]] = []
    try:
        raw_contracts, contracts_payload = client.list_contracts(
            ticker_text,
            status="inactive",
            expiration_date=expiration_date,
            limit=100,
            max_pages=2,
        )
        contracts_frame = alpaca_options_loader.normalize_contracts(raw_contracts)
        sample_keys = sorted(raw_contracts[0].keys()) if raw_contracts else []
        endpoints["contracts"] = {
            "status": "ok" if raw_contracts else "empty",
            "rows": int(len(raw_contracts)),
            "fields": sample_keys,
            "next_page_token_present": bool(contracts_payload.get("next_page_token")),
            "expired_contracts_supported": bool(
                any(str(item.get("status", "")).lower() == "inactive" for item in raw_contracts)
            ),
            "error": "",
        }
        if not contracts_frame.empty:
            calls = contracts_frame[contracts_frame["call_put"] == "call"].copy()
            pool = calls if not calls.empty else contracts_frame.copy()
            pool["_strike"] = pd.to_numeric(pool["strike"], errors="coerce")
            if underlying_close is not None and math.isfinite(float(underlying_close)):
                pool["_dist"] = (pool["_strike"] - float(underlying_close)).abs()
                pool = pool.sort_values(["_dist", "symbol"], kind="mergesort")
            else:
                pool = pool.sort_values(["symbol"], kind="mergesort")
            candidates = pool.head(5).to_dict("records")
    except Exception as exc:  # noqa: BLE001
        endpoints["contracts"] = {
            "status": "error",
            "rows": 0,
            "fields": [],
            "error": common.safe_error_text(exc, secrets),
        }
    bars_frame = pd.DataFrame()
    if candidates:
        attempts = 0
        last_bars_error = ""
        for candidate in candidates:
            candidate_symbol = str(candidate.get("symbol") or "")
            if not candidate_symbol:
                continue
            attempts += 1
            try:
                bars_raw, _ = client.fetch_bars(
                    [candidate_symbol],
                    timeframe="5Min",
                    start=bars_start,
                    end=bars_end,
                    limit=1000,
                    max_pages=2,
                )
            except Exception as exc:  # noqa: BLE001
                last_bars_error = common.safe_error_text(exc, secrets)
                continue
            candidate_bars = alpaca_options_loader.normalize_bars(
                bars_raw,
                timeframe="5Min",
                contract_meta={candidate_symbol: candidate},
            )
            first_bar = None
            for entries in bars_raw.values():
                if entries:
                    first_bar = entries[0]
                    break
            if len(candidate_bars) > 0:
                instrument = candidate
                bars_frame = candidate_bars
                endpoints["bars"] = {
                    "status": "ok",
                    "rows": int(len(candidate_bars)),
                    "fields": sorted(first_bar.keys()) if isinstance(first_bar, Mapping) else [],
                    "feed_parameter": "omitted",
                    "symbol": candidate_symbol,
                    "attempts": attempts,
                    "error": "",
                }
                break
            if instrument is None:
                instrument = candidate
        if "bars" not in endpoints:
            if last_bars_error:
                endpoints["bars"] = {
                    "status": "error",
                    "rows": 0,
                    "fields": [],
                    "feed_parameter": "omitted",
                    "symbol": str(instrument.get("symbol") or "") if instrument else "",
                    "attempts": attempts,
                    "error": last_bars_error,
                }
            else:
                endpoints["bars"] = {
                    "status": "empty",
                    "rows": 0,
                    "fields": [],
                    "feed_parameter": "omitted",
                    "symbol": str(instrument.get("symbol") or "") if instrument else "",
                    "attempts": attempts,
                    "error": "keine Bars fuer Kandidaten",
                }
    symbol = str(instrument.get("symbol")) if instrument else ""
    if symbol:
        try:
            trades_raw, _ = client.fetch_trades(
                [symbol],
                start=bars_start,
                end=bars_end,
                limit=100,
                feed="indicative",
                max_pages=1,
            )
            trades_frame = alpaca_options_loader.normalize_trades(trades_raw)
            first_trade = None
            for entries in trades_raw.values():
                if entries:
                    first_trade = entries[0]
                    break
            endpoints["trades"] = {
                "status": "ok" if len(trades_frame) > 0 else "empty",
                "rows": int(len(trades_frame)),
                "fields": sorted(first_trade.keys()) if isinstance(first_trade, Mapping) else [],
                "feed_parameter": "omitted",
                "error": "",
            }
        except Exception as exc:  # noqa: BLE001
            endpoints["trades"] = {
                "status": "error",
                "rows": 0,
                "fields": [],
                "feed_parameter": "omitted",
                "error": common.safe_error_text(exc, secrets),
            }
    else:
        endpoints["bars"] = {
            "status": "skipped",
            "rows": 0,
            "fields": [],
            "feed_parameter": "omitted",
            "error": "kein Kontrakt ausgewaehlt",
        }
        endpoints["trades"] = {
            "status": "skipped",
            "rows": 0,
            "fields": [],
            "feed_parameter": "omitted",
            "error": "kein Kontrakt ausgewaehlt",
        }
    try:
        snapshot_payload = client.fetch_snapshots(ticker_text, feed="indicative")
        snapshots = snapshot_payload.get("snapshots")
        snapshot_symbols = sorted(snapshots.keys()) if isinstance(snapshots, Mapping) else []
        first_snapshot = None
        if snapshot_symbols and isinstance(snapshots, Mapping):
            first_snapshot = snapshots.get(snapshot_symbols[0])
        snapshot_fields = sorted(first_snapshot.keys()) if isinstance(first_snapshot, Mapping) else []
        if snapshot_time is not None:
            snapshot_frame = alpaca_options_loader.normalize_snapshots(
                snapshot_payload,
                snapshot_time=snapshot_time,
                underlying_symbol=ticker_text,
                feed="indicative",
            )
        endpoints["snapshots"] = {
            "status": "ok" if snapshot_symbols else "empty",
            "rows": int(len(snapshot_symbols)),
            "fields": snapshot_fields,
            "feed": "indicative",
            "greeks_in_basic_snapshot": bool(
                isinstance(first_snapshot, Mapping) and isinstance(first_snapshot.get("greeks"), Mapping)
            ),
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        endpoints["snapshots"] = {
            "status": "error",
            "rows": 0,
            "fields": [],
            "feed": "indicative",
            "error": common.safe_error_text(exc, secrets),
        }
    comparison = _compare_dolt_alpaca(
        dolt_frame,
        instrument=instrument,
        alpaca_bars=bars_frame,
    )
    ok_endpoints = [entry for entry in endpoints.values() if entry.get("status") == "ok"]
    status = "ok" if ok_endpoints else ("empty" if endpoints else "error")
    manifest: dict[str, Any] = {}
    artifacts_written: list[str] = []
    artifact_error = ""
    if out_dir is not None:
        frames: dict[str, pd.DataFrame] = {}
        if not contracts_frame.empty:
            frames["contracts.csv"] = contracts_frame
        frames["bars.csv"] = bars_frame
        if endpoints.get("trades", {}).get("status") in {"ok", "empty"}:
            frames["trades.csv"] = trades_frame
        if snapshot_time is not None and endpoints.get("snapshots", {}).get("status") in {"ok", "empty"}:
            frames["snapshots.csv"] = snapshot_frame
        try:
            manifest = common.write_source_artifacts(
                out_dir,
                frames,
                source="alpaca_indicative",
                parameters={
                    "probe": "live_gate",
                    "ticker": ticker_text,
                    "expiration_date": expiration_date,
                    "bars_start": bars_start,
                    "bars_end": bars_end,
                    "feed": "indicative",
                    "bars_feed_parameter": "omitted",
                    "trades_feed_parameter": "omitted",
                    "snapshot_time": snapshot_time or "",
                    "rate_limit_per_minute": alpaca_options_loader.MAX_REQUESTS_PER_MINUTE,
                },
                core_root=core_root,
            )
            artifacts_written = sorted(frames) + ["manifest.json"]
        except Exception as exc:  # noqa: BLE001
            artifact_error = common.safe_error_text(exc, secrets)
    return {
        "source": "alpaca_indicative",
        "status": status,
        "ticker": ticker_text,
        "expiration_date": expiration_date,
        "selected_symbol": symbol,
        "endpoints": endpoints,
        "comparison": comparison,
        "rate_limit_per_minute": alpaca_options_loader.MAX_REQUESTS_PER_MINUTE,
        "manifest": manifest,
        "artifacts_persisted": bool(manifest),
        "artifacts_written": artifacts_written,
        "artifact_error": artifact_error,
        "error": "",
    }


def _verify_manifest(directory: Path, manifest_name: str = "manifest.json") -> dict[str, Any]:
    manifest_path = directory / manifest_name
    if not manifest_path.is_file():
        return {"present": False, "verified": False, "artifacts": 0, "mismatches": []}
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"present": True, "verified": False, "artifacts": 0, "mismatches": ["manifest unlesbar"]}
    artifacts = payload.get("artifacts") if isinstance(payload, Mapping) else None
    mismatches: list[str] = []
    count = 0
    if isinstance(artifacts, list):
        for entry in artifacts:
            if not isinstance(entry, Mapping):
                continue
            count += 1
            rel = str(entry.get("path", ""))
            file_path = directory / rel
            if not file_path.is_file():
                mismatches.append(f"{rel}: fehlt")
                continue
            actual = common.sha256_file(file_path)
            if actual != str(entry.get("sha256", "")):
                mismatches.append(f"{rel}: sha256 abweichend")
    return {
        "present": True,
        "verified": bool(count > 0 and not mismatches),
        "artifacts": count,
        "mismatches": sorted(mismatches),
        "parameters": payload.get("parameters", {}) if isinstance(payload, Mapping) else {},
    }


def _manifest_source_ohlcv_sha256(manifest_path: Path) -> str | None:
    try:
        payload = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, Mapping):
        return None
    parameters = payload.get("parameters")
    if not isinstance(parameters, Mapping):
        return None
    value = parameters.get("source_ohlcv_sha256")
    return str(value) if value else None


def inspect_source_artifacts(sources_dir: Path | None) -> dict[str, Any]:
    base = Path(sources_dir) if sources_dir is not None else None
    report: dict[str, Any] = {}
    if base is None or not base.is_dir():
        return report
    entries = {
        "dolt_options": base / "dolt_options",
        "alpaca_indicative": base / "alpaca_indicative",
        "yahoo": base / "yahoo",
        "sec_earnings": base / "sec_earnings",
        "cboe_vix": base / "cboe_vix",
        "options_snapshots": base / "options_snapshots",
        "realized_vol_proxy": base / "realized_vol_proxy",
    }
    for name, directory in sorted(entries.items()):
        if not directory.is_dir():
            continue
        info: dict[str, Any] = {
            "present": True,
            "manifest": _verify_manifest(directory),
        }
        if name == "dolt_options":
            csv_path = directory / "option_chain.csv"
            if csv_path.is_file():
                try:
                    frame = pd.read_csv(csv_path)
                    info["rows"] = int(len(frame))
                    info["metrics"] = option_quality_metrics(frame)
                except Exception as exc:  # noqa: BLE001
                    info["error"] = common.scrub_text(exc)
        elif name == "yahoo":
            csv_path = directory / "ohlcv.csv"
            if csv_path.is_file():
                try:
                    frame = pd.read_csv(csv_path)
                    info["rows"] = int(len(frame))
                    if "timestamp" in frame.columns and not frame.empty:
                        stamps = frame["timestamp"].dropna().astype(str)
                        info["date_min"] = str(stamps.min())
                        info["date_max"] = str(stamps.max())
                    if "ticker" in frame.columns:
                        info["tickers"] = sorted(
                            {str(v).strip().upper() for v in frame["ticker"].dropna() if str(v).strip()}
                        )
                except Exception as exc:  # noqa: BLE001
                    info["error"] = common.scrub_text(exc)
        elif name == "sec_earnings":
            csv_path = directory / "earnings_events.csv"
            if csv_path.is_file():
                try:
                    frame = pd.read_csv(csv_path)
                    info["rows"] = int(len(frame))
                    if "session" in frame.columns:
                        info["sessions"] = {
                            str(key): int(value)
                            for key, value in frame["session"].value_counts().sort_index().items()
                        }
                    info["available_at_column"] = "available_at" in frame.columns
                    if "timestamp" in frame.columns and not frame.empty:
                        stamps = frame["timestamp"].dropna().astype(str)
                        info["date_min"] = str(stamps.min())
                        info["date_max"] = str(stamps.max())
                except Exception as exc:  # noqa: BLE001
                    info["error"] = common.scrub_text(exc)
        elif name == "realized_vol_proxy":
            csv_path = directory / "realized_vol_proxy.csv"
            if csv_path.is_file():
                try:
                    frame = pd.read_csv(csv_path)
                    info["rows"] = int(len(frame))
                    info["proxy_not_iv"] = (
                        bool(frame["proxy_not_iv"].astype(str).str.lower().eq("true").all())
                        if "proxy_not_iv" in frame.columns and not frame.empty
                        else False
                    )
                except Exception as exc:  # noqa: BLE001
                    info["error"] = common.scrub_text(exc)
        elif name == "cboe_vix":
            csv_path = directory / "vix.csv"
            if csv_path.is_file():
                try:
                    frame = pd.read_csv(csv_path)
                    info["rows"] = int(len(frame))
                    if "date" in frame.columns and not frame.empty:
                        dates = frame["date"].dropna().astype(str)
                        info["date_min"] = str(dates.min())
                        info["date_max"] = str(dates.max())
                except Exception as exc:  # noqa: BLE001
                    info["error"] = common.scrub_text(exc)
        elif name == "options_snapshots":
            snapshot_files = sorted(directory.glob("*/snapshots.csv"))
            info["rows"] = 0
            for path in snapshot_files:
                try:
                    info["rows"] += int(len(pd.read_csv(path)))
                except Exception:  # noqa: BLE001
                    continue
            info["snapshot_dates"] = [path.parent.name for path in snapshot_files]
        elif name == "alpaca_indicative":
            info["rows"] = 0
            for filename in (
                "bars.csv",
                "contracts.csv",
                "trades.csv",
                "snapshots.csv",
            ):
                path = directory / filename
                if path.is_file():
                    try:
                        info["rows"] += int(len(pd.read_csv(path)))
                    except Exception:  # noqa: BLE001
                        continue
        report[name] = info
    return report


def build_verdicts(
    *,
    dolt_rows: int,
    proxy_rows: int,
    sec_rows: int,
    yahoo_rows: int,
    dolt_status: str,
) -> list[dict[str, str]]:
    def verdict_for(condition_checkable: bool, condition_proxy: bool) -> str:
        if condition_checkable:
            return VERDICT_CHECKABLE
        if condition_proxy:
            return VERDICT_PROXY_ONLY
        return VERDICT_NOT_CHECKABLE

    verdict_1 = verdict_for(dolt_rows > 0, proxy_rows > 0)
    verdict_2 = verdict_for(
        sec_rows > 0 and (dolt_rows > 0 or proxy_rows > 0),
        sec_rows > 0 or proxy_rows > 0,
    )
    verdict_3 = verdict_for(dolt_rows > 0, proxy_rows > 0)
    verdict_4 = verdict_for(
        dolt_rows > 0 and yahoo_rows > 0,
        yahoo_rows > 0 or proxy_rows > 0,
    )
    details = {
        "1": (
            "DoltHub-EOD-Optionen (Bid/Ask/IV/Greeks) 2019-2026 als Langhistorie; "
            "EOD statt Intraday, Community-Provenienz, keine echten OPRA-Fills; "
            "Alpaca-Indicative ab Feb 2024 nur als Gegenprobe. "
            f"(dolt_rows={dolt_rows}, proxy_rows={proxy_rows}, dolt_status={dolt_status})"
        ),
        "2": (
            "SEC-EDGAR-8-K-2.02 liefert Point-in-Time-Earnings-Timing; Stichprobe "
            "~8 Aktien x 23 Quartale begrenzt, LLN erst ueber ausreichende Stichprobe pruefbar. "
            f"(sec_rows={sec_rows}, dolt_rows={dolt_rows}, proxy_rows={proxy_rows})"
        ),
        "3": (
            "Regelbasierter Ausstieg nur tagesweise (EOD) bzw. ab 2024 5-Min-Indicative; "
            "keine echten Intraday-OPRA-Quotes, Mid-Fills nicht garantiert. "
            f"(dolt_rows={dolt_rows}, proxy_rows={proxy_rows})"
        ),
        "4": (
            "Stresstesting kombiniert historische Extrem-Gaps (OHLCV) mit Options-Repricing "
            "(EOD/Proxy); <1-%-Cap ist Modell-/Simulationsannahme, kein Datenproblem. "
            f"(dolt_rows={dolt_rows}, yahoo_rows={yahoo_rows}, proxy_rows={proxy_rows})"
        ),
    }
    verdicts_by_index = {"1": verdict_1, "2": verdict_2, "3": verdict_3, "4": verdict_4}
    return [
        {
            "element": element_id,
            "title": title,
            "verdict": verdicts_by_index[element_id],
            "detail": details[element_id],
        }
        for element_id, title in THESIS_ELEMENTS
    ]


def _format_probe_status(probe: Mapping[str, Any] | None) -> str:
    if not isinstance(probe, Mapping):
        return "nicht geprueft"
    return str(probe.get("status", "unknown"))


def _render_alpaca_section(probe: Mapping[str, Any] | None) -> list[str]:
    lines: list[str] = []
    if not isinstance(probe, Mapping):
        lines.append("- Status: nicht geprueft")
        return lines
    lines.append(f"- Status: {_fmt(probe.get('status'))}")
    lines.append(f"- Ticker: {_fmt(probe.get('ticker'))}, Expiration: {_fmt(probe.get('expiration_date'))}")
    if probe.get("error"):
        lines.append(f"- Fehler (redigiert): {_fmt(probe.get('error'))}")
    endpoints = probe.get("endpoints")
    if isinstance(endpoints, Mapping) and endpoints:
        lines.append("")
        lines.append("| Endpunkt | Status | Zeilen | Felder | Hinweis |")
        lines.append("| --- | --- | --- | --- | --- |")
        hints = {
            "contracts": "expired contracts via status=inactive",
            "bars": "kein feed-Parameter (API lehnt feed ab)",
            "trades": "kein feed-Parameter (API lehnt feed ab); Indicative-Feed im Basic-Pfad",
            "snapshots": "feed=indicative; Basic ohne greeks",
        }
        for name in ("contracts", "bars", "trades", "snapshots"):
            entry = endpoints.get(name)
            if not isinstance(entry, Mapping):
                continue
            fields = ", ".join(str(item) for item in entry.get("fields", []))
            error = str(entry.get("error") or "")
            hint = hints.get(name, "")
            if error:
                hint = f"{hint}; Fehler: {common.scrub_text(error)}"
            lines.append(
                f"| {name} | {_fmt(entry.get('status'))} | {_fmt(entry.get('rows'))} | "
                f"{_md_cell(fields)} | {_md_cell(hint.strip('; '))} |"
            )
    comparison = probe.get("comparison")
    if isinstance(comparison, Mapping):
        lines.append("")
        if comparison.get("status") == "ok":
            lines.append(
                "- Dolt-vs-Alpaca-Stichprobe: "
                f"{_fmt(comparison.get('symbol'))} ({_fmt(comparison.get('expiration_date'))}, "
                f"{_fmt(comparison.get('call_put'))} {_fmt(comparison.get('strike'))}): "
                f"Dolt-Mid={_fmt(comparison.get('dolt_mid'))}, "
                f"Alpaca-5Min-Close={_fmt(comparison.get('alpaca_last_bar_close'))}, "
                f"Diff={_fmt(comparison.get('diff_abs'))} "
                f"({_fmt_pct(comparison.get('diff_pct'))}). "
                f"{_fmt(comparison.get('note'))}"
            )
        else:
            lines.append(
                "- Dolt-vs-Alpaca-Stichprobe: unavailable ("
                + _fmt(comparison.get("reason"))
                + ")"
            )
    return lines


def render_feasibility_report(
    *,
    run_date: str,
    gate_mode: str,
    verdicts: Sequence[Mapping[str, str]],
    live_probes: Mapping[str, Any] | None,
    artifacts: Mapping[str, Any],
    metrics: Mapping[str, Any],
    coverage_notes: Mapping[str, Any] | None = None,
) -> str:
    probes = dict(live_probes or {})
    lines: list[str] = []
    lines.append("# Thesis-Datenfundament & Machbarkeits-Gate (A37)")
    lines.append("")
    lines.append("## Metadaten")
    lines.append("")
    lines.append(f"- run_date: {_fmt(run_date)}")
    lines.append(f"- gate_mode: {_fmt(gate_mode)}")
    lines.append("- quellen_katalog: wissen/projekt/datenquellen-katalog.md (Stand 2026-12-20)")
    lines.append("- determinismus: keine Wall-Clock-Zeitstempel in Fachlogik/Manifest/Report; run_date explizit")
    lines.append("")

    lines.append("## Urteil je These-Element")
    lines.append("")
    lines.append(
        "- Urteilslegende: `prüfbar` / `nur Proxy` / `nicht historisch prüfbar mit freien Quellen`"
    )
    lines.append("")
    lines.append("| Element | These-Element | Urteil | Begruendung |")
    lines.append("| --- | --- | --- | --- |")
    for entry in verdicts:
        lines.append(
            f"| {_md_cell(entry.get('element'))} | {_md_cell(entry.get('title'))} | "
            f"{_md_cell(entry.get('verdict'))} | {_md_cell(entry.get('detail'))} |"
        )
    lines.append("")

    lines.append("## Quellenstatus (Live-Gate)")
    lines.append("")
    dolt = probes.get("dolthub")
    sec = probes.get("sec_edgar")
    cboe = probes.get("cboe_vix")
    yahoo = probes.get("yahoo")
    alpaca = probes.get("alpaca_indicative")
    lines.append("- DoltHub `post-no-preference/options`: Status=" + _fmt(_format_probe_status(dolt)))
    if isinstance(dolt, Mapping):
        lines.append(f"  - Ticker: {_fmt(dolt.get('ticker'))}")
        for day in dolt.get("dates", []) or []:
            lines.append(
                f"  - {_fmt(day.get('date'))}: status={_fmt(day.get('status'))}, "
                f"rows={_fmt(day.get('rows'))}, columns={_md_cell(', '.join(str(c) for c in day.get('columns', [])))}"
                + (f", error={_fmt(day.get('error'))}" if day.get("error") else "")
            )
        if dolt.get("artifacts_persisted"):
            lines.append("  - Artefakte persistiert: dolt_options/option_chain.csv + manifest.json")
    lines.append("- SEC EDGAR 8-K Item 2.02: Status=" + _fmt(_format_probe_status(sec)))
    if isinstance(sec, Mapping):
        lines.append(
            f"  - rows={_fmt(sec.get('rows'))}, date_min={_fmt(sec.get('date_min'))}, "
            f"date_max={_fmt(sec.get('date_max'))}, tickers={_md_cell(', '.join(sec.get('tickers', [])))}"
        )
        lines.append(
            f"  - Studienfenster: {_fmt(sec.get('start_date'))}..{_fmt(sec.get('end_date'))}; "
            f"available_at_column={_fmt(sec.get('available_at_column'))}"
        )
        if sec.get("sessions"):
            lines.append(
                "  - session_counts: "
                + json.dumps(sec.get("sessions"), sort_keys=True, ensure_ascii=False)
            )
        if sec.get("error"):
            lines.append(f"  - Fehler (redigiert): {_fmt(sec.get('error'))}")
    lines.append("- CBOE VIX-Historie: Status=" + _fmt(_format_probe_status(cboe)))
    if isinstance(cboe, Mapping):
        lines.append(
            f"  - rows={_fmt(cboe.get('rows'))}, date_min={_fmt(cboe.get('date_min'))}, "
            f"date_max={_fmt(cboe.get('date_max'))}"
            + (f", error={_fmt(cboe.get('error'))}" if cboe.get("error") else "")
        )
    lines.append("- Yahoo Finance OHLCV: Status=" + _fmt(_format_probe_status(yahoo)))
    if isinstance(yahoo, Mapping):
        lines.append(
            f"  - ticker={_fmt(yahoo.get('ticker'))}, rows={_fmt(yahoo.get('rows'))}, "
            f"date_min={_fmt(yahoo.get('date_min'))}, date_max={_fmt(yahoo.get('date_max'))}"
            + (f", error={_fmt(yahoo.get('error'))}" if yahoo.get("error") else "")
        )
    lines.append("- Alpaca Basic/Indicative (getrennt): Status=" + _fmt(_format_probe_status(alpaca)))
    if isinstance(alpaca, Mapping):
        lines.append(
            f"  - Rate-Limit: <= {_fmt(alpaca.get('rate_limit_per_minute'))} Calls/Minute; "
            "OPRA/bezahlter Feed nicht verwendet"
        )
        if alpaca.get("artifacts_persisted"):
            written = ", ".join(str(item) for item in alpaca.get("artifacts_written", []))
            lines.append(
                f"  - Artefakte persistiert: alpaca_indicative/{{{written}}}"
            )
        elif alpaca.get("artifact_error"):
            lines.append(f"  - Artefaktfehler (redigiert): {_fmt(alpaca.get('artifact_error'))}")
    lines.extend("  " + item if item.strip() else "" for item in _render_alpaca_section(alpaca))
    lines.append("")

    lines.append("## Datenqualitaet (DoltHub-Stichprobe und Optionen)")
    lines.append("")
    lines.append("| Metrik | Wert |")
    lines.append("| --- | --- |")
    metric_order = [
        "rows",
        "null_bid",
        "null_ask",
        "invalid_quotes",
        "negative_spreads",
        "iv_column",
        "iv_nan",
        "iv_nonpositive",
        "iv_above_500pct",
        "spread_median",
        "spread_p90",
        "spread_max",
        "date_min",
        "date_max",
        "expirations",
        "strikes",
    ]
    for key in metric_order:
        lines.append(f"| {key} | {_md_cell(_fmt(metrics.get(key)))} |")
    lines.append(f"| tickers | {_md_cell(', '.join(metrics.get('tickers', [])))} |")
    lines.append("")
    lines.append(
        "- Relative Spreads: `relative_spread=(ask-bid)/mid`; Null-Bid/Ask, negative Spreads "
        "und IV-Artefakte (<=0, >500 %, NaN) werden gezaehlt. DoltHub liefert kein Open Interest/Volumen/Last."
    )
    lines.append(
        "- DoltHub-Abdeckung ist stichprobenartig lueckenhaft: einzelne Handelstage koennen "
        "0 Zeilen liefern, andere Tage volle Ketten; Zeilenzahl je Tag stets pruefen "
        "(die konkreten Live-Stichprobentage stehen unter Quellenstatus)."
    )
    lines.append(
        "- DoltHub-Query-Strategie: chunked per `act_symbol`/`date` (keine Vollscans), "
        f"LIMIT {dolt_options_loader.DEFAULT_QUERY_LIMIT} (max {dolt_options_loader.MAX_QUERY_LIMIT}), "
        "HTTP-Timeout 60 s, bis zu 2 Retries mit Backoff 0.5 s; `volatility_history` ist "
        "standardmaessig auf das Studienfenster begrenzt."
    )
    lines.append(
        "- Alpaca-Befund: /v1beta1/options/bars und /v1beta1/options/trades lehnen den "
        "Parameter `feed` mit HTTP 400 ab; nur Snapshots akzeptieren `feed=indicative`."
    )
    lines.append(
        "- Dolt-vs-Alpaca-Stichprobe siehe Abschnitt Quellenstatus (Alpaca getrennt; "
        "Indicative-Feed, keine echten OPRA-Quotes)."
    )
    lines.append("")

    lines.append("## Provenienz & Lizenz/ToS")
    lines.append("")
    lines.append(f"- {PROVENANCE_DOLTHUB}")
    lines.append(f"- {PROVENANCE_ALPACA}")
    lines.append(f"- {PROVENANCE_YAHOO}")
    lines.append(f"- {PROVENANCE_SEC}")
    lines.append(f"- {PROVENANCE_CBOE}")
    lines.append(f"- {PROVENANCE_POLICY}")
    lines.append("")

    lines.append("## Stichproben- und Zeitabdeckung")
    lines.append("")
    lines.append("- Default-Zeitraum: 2021-01-01 bis 2026-11-04")
    lines.append(
        "- Splits: Explore 2021-01-01..2024-12-31; Validierung 2025-01-01..2025-12-31; "
        "Test 2026-01-01..2026-11-04"
    )
    lines.append(
        "- Universum: Earnings AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V; "
        "ETF-Referenz SPY, QQQ, DIA; VIX als Regime-Kontext; Holdout AAPL, AMZN"
    )
    if coverage_notes:
        for key in sorted(coverage_notes):
            lines.append(f"- {_fmt(key)}: {_fmt(coverage_notes[key])}")
    lines.append("")

    lines.append("## Offline-Artefakte")
    lines.append("")
    if artifacts:
        lines.append("| Quelle | Vorhanden | Rows | Manifest | Manifest verifiziert | Hinweis |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for name in sorted(artifacts):
            info = artifacts[name]
            if not isinstance(info, Mapping):
                continue
            manifest = info.get("manifest") if isinstance(info.get("manifest"), Mapping) else {}
            hint_parts = []
            if info.get("error"):
                hint_parts.append("Fehler: " + str(info.get("error")))
            if info.get("date_min") or info.get("date_max"):
                hint_parts.append(f"{info.get('date_min', '')}..{info.get('date_max', '')}")
            if info.get("sessions"):
                hint_parts.append("sessions=" + json.dumps(info.get("sessions"), sort_keys=True))
            if "available_at_column" in info:
                hint_parts.append(
                    "available_at_column=" + str(info.get("available_at_column")).lower()
                )
            if info.get("tickers"):
                hint_parts.append("tickers=" + ",".join(info.get("tickers", [])))
            if info.get("snapshot_dates"):
                hint_parts.append("dates=" + ",".join(info.get("snapshot_dates", [])))
            manifest_params = (
                manifest.get("parameters") if isinstance(manifest, Mapping) else None
            )
            if isinstance(manifest_params, Mapping):
                if manifest_params.get("start_date") or manifest_params.get("end_date"):
                    hint_parts.append(
                        "window="
                        + str(manifest_params.get("start_date", ""))
                        + ".."
                        + str(manifest_params.get("end_date", ""))
                    )
                if manifest_params.get("query_limit"):
                    hint_parts.append("limit=" + str(manifest_params.get("query_limit")))
                if manifest_params.get("source_ohlcv_sha256"):
                    hint_parts.append(
                        "input_sha256=" + str(manifest_params.get("source_ohlcv_sha256"))[:12]
                    )
            lines.append(
                f"| {_md_cell(name)} | {_fmt(bool(info.get('present')))} | "
                f"{_md_cell(_fmt(info.get('rows')))} | {_fmt(bool(manifest.get('present')))} | "
                f"{_fmt(bool(manifest.get('verified')))} | {_md_cell('; '.join(hint_parts))} |"
            )
    else:
        lines.append("- Keine Offline-Artefakte unter sources_dir gefunden.")
    lines.append("")

    lines.append("## Laufzeit-Hinweis")
    lines.append("")
    lines.append(
        "- Dieser Abschnitt trennt Laufzeit von Fachlogik: `run_date` wird explizit uebergeben, "
        "Manifeste/CSVs enthalten keine Wall-Clock-Zeitstempel; Live-Antworten externer Quellen "
        "koennen sich zwischen Laeufen aendern."
    )
    lines.append("")
    return "\n".join(lines)


def _split_list(value: str | Sequence[str]) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]
    return [str(part).strip() for part in value if str(part).strip()]


def _default_config_path() -> Path | None:
    candidate = Path(__file__).resolve().parents[3] / "config" / "orchestrator_config.yaml"
    return candidate if candidate.is_file() else None


def _resolve_sec_user_agent(
    *,
    env: Mapping[str, str] | None,
    dotenv_path: Path | str | None,
    config: Mapping[str, Any] | None,
    explicit: str | None,
) -> str:
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    env_values = common.resolve_env_values(
        ("SEC_EDGAR_USER_AGENT", "SEC_USER_AGENT"), env=env, dotenv_path=dotenv_path
    )
    for name in ("SEC_EDGAR_USER_AGENT", "SEC_USER_AGENT"):
        if name in env_values:
            return env_values[name]
    if isinstance(config, Mapping):
        try:
            return sec_earnings_loader.sec_edgar_events.resolve_sec_user_agent(dict(config))
        except ValueError:
            pass
    return "vol-pipeline-standalone/0.1 (research; contact: set SEC_USER_AGENT)"


def run_feasibility_gate(
    *,
    out_path: Path,
    run_date: str = "unspecified",
    sources_dir: Path | None = None,
    live: bool = False,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    env: Mapping[str, str] | None = None,
    dotenv_path: Path | str | None = None,
    config: Mapping[str, Any] | None = None,
    sec_user_agent: str | None = None,
    ticker: str = "AAPL",
    dolt_dates: Sequence[str] = DEFAULT_DOLT_DATES,
    sec_tickers: Sequence[str] = DEFAULT_SEC_TICKERS,
    sec_max_archive_files: int = 20,
    sec_start_date: str | None = None,
    sec_end_date: str | None = None,
    yahoo_start: str = "2021-01-01",
    yahoo_end: str = "2026-11-04",
    sec_min_interval_seconds: float = 0.2,
    alpaca_min_interval_seconds: float = 0.3,
    snapshot_time: str | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Prüft Quellen (live oder offline) und schreibt den deterministischen Gate-Report."""
    sources_path = Path(sources_dir) if sources_dir is not None else None
    default_sec_start, default_sec_end = common.default_study_period()
    effective_sec_start = sec_start_date or default_sec_start
    effective_sec_end = sec_end_date or default_sec_end
    effective_snapshot_time = snapshot_time
    if effective_snapshot_time is None and common.is_valid_iso_date(run_date):
        effective_snapshot_time = f"{run_date}T00:00:00Z"
    probes: dict[str, Any] = {}
    if live:
        if getter is None:
            raise common.SourceError(
                "live gate requires explicit getter (no implicit network)",
                common.SOURCE_CONFIG_EXIT,
            )
        effective_sleeper = sleeper if sleeper is not None else _noop_sleeper
        dolt_probe = probe_dolthub(
            getter, ticker=ticker, dates=dolt_dates, sleeper=effective_sleeper
        )
        probes["dolthub"] = {k: v for k, v in dolt_probe.items() if k != "frame"}
        dolt_live_frame = dolt_probe.get("frame")
        if (
            sources_path is not None
            and isinstance(dolt_live_frame, pd.DataFrame)
            and not dolt_live_frame.empty
        ):
            try:
                dolt_manifest = common.write_source_artifacts(
                    sources_path / "dolt_options",
                    {"option_chain.csv": dolt_live_frame},
                    source="dolt_options",
                    parameters={
                        "probe": "live_gate",
                        "query_strategy": "per_act_symbol_date",
                        "query_limit": dolt_options_loader.DEFAULT_QUERY_LIMIT,
                        "timeout_seconds": dolt_options_loader.DEFAULT_TIMEOUT_SECONDS,
                        "max_retries": 2,
                        "backoff_seconds": 0.5,
                        "tickers": [str(ticker).strip().upper()],
                        "dates": sorted({str(item).strip() for item in dolt_dates}),
                        "source": "dolt_options",
                        "quote_type": "eod",
                        "iv_source": "dolt_vol",
                    },
                    core_root=core_root,
                )
                probes["dolthub"]["artifacts_persisted"] = True
                probes["dolthub"]["manifest"] = dolt_manifest
            except Exception as exc:  # noqa: BLE001
                probes["dolthub"]["artifact_error"] = common.scrub_text(exc)
        sec_out = (sources_path / "sec_earnings") if sources_path is not None else None
        if sec_out is None:
            raise common.SourceError(
                "live gate requires sources_dir for SEC cache/manifest",
                common.SOURCE_CONFIG_EXIT,
            )
        user_agent = _resolve_sec_user_agent(
            env=env, dotenv_path=dotenv_path, config=config, explicit=sec_user_agent
        )
        probes["sec_edgar"] = probe_sec(
            getter,
            tickers=sec_tickers,
            user_agent=user_agent,
            out_dir=sec_out,
            min_interval_seconds=sec_min_interval_seconds,
            max_archive_files=sec_max_archive_files,
            start_date=effective_sec_start,
            end_date=effective_sec_end,
            sleeper=effective_sleeper,
        )
        cboe_out = (sources_path / "cboe_vix") if sources_path is not None else None
        probes["cboe_vix"] = probe_cboe(
            getter, out_dir=cboe_out, sleeper=effective_sleeper
        )
        yahoo_out = (sources_path / "yahoo") if sources_path is not None else None
        yahoo_probe = probe_yahoo(
            getter,
            ticker=ticker,
            start=yahoo_start,
            end=yahoo_end,
            out_dir=yahoo_out,
            sleeper=effective_sleeper,
        )
        probes["yahoo"] = {k: v for k, v in yahoo_probe.items() if k != "frame"}
        yahoo_frame = yahoo_probe.get("frame")
        underlying_close = None
        if isinstance(yahoo_frame, pd.DataFrame) and not yahoo_frame.empty:
            matching = yahoo_frame[
                yahoo_frame["timestamp"].astype(str).str.startswith("2024-02-16")
            ]
            if not matching.empty:
                underlying_close = common.parse_float(matching.iloc[-1].get("close"))
        alpaca_out = (
            (sources_path / "alpaca_indicative") if sources_path is not None else None
        )
        alpaca_probe = probe_alpaca(
            env=env,
            dotenv_path=dotenv_path,
            getter=getter,
            ticker=ticker,
            dolt_frame=dolt_probe.get("frame"),
            underlying_close=underlying_close,
            min_interval_seconds=alpaca_min_interval_seconds,
            clock=clock,
            sleeper=effective_sleeper,
            snapshot_time=effective_snapshot_time,
            out_dir=alpaca_out,
            core_root=core_root,
        )
        probes["alpaca_indicative"] = alpaca_probe
    else:
        dolt_probe = {}
        yahoo_probe = {}

    artifacts = inspect_source_artifacts(sources_path)

    offline_dolt_rows = 0
    offline_metrics: dict[str, Any] = {}
    if "dolt_options" in artifacts:
        info = artifacts["dolt_options"]
        offline_dolt_rows = int(info.get("rows") or 0)
        if isinstance(info.get("metrics"), Mapping):
            offline_metrics = dict(info["metrics"])
    live_dolt = probes.get("dolthub")
    live_dolt_rows = int(live_dolt.get("rows") or 0) if isinstance(live_dolt, Mapping) else 0
    dolt_rows = live_dolt_rows if live_dolt_rows > 0 else offline_dolt_rows
    metrics = (
        dict(live_dolt.get("metrics"))
        if isinstance(live_dolt, Mapping) and isinstance(live_dolt.get("metrics"), Mapping) and live_dolt_rows > 0
        else offline_metrics
    )

    offline_yahoo_rows = 0
    if "yahoo" in artifacts:
        offline_yahoo_rows = int(artifacts["yahoo"].get("rows") or 0)
    live_yahoo = probes.get("yahoo")
    live_yahoo_rows = int(live_yahoo.get("rows") or 0) if isinstance(live_yahoo, Mapping) else 0
    yahoo_rows = live_yahoo_rows if live_yahoo_rows > 0 else offline_yahoo_rows

    offline_sec_rows = 0
    if "sec_earnings" in artifacts:
        offline_sec_rows = int(artifacts["sec_earnings"].get("rows") or 0)
    live_sec = probes.get("sec_edgar")
    live_sec_rows = int(live_sec.get("rows") or 0) if isinstance(live_sec, Mapping) else 0
    sec_rows = live_sec_rows if live_sec_rows > 0 else offline_sec_rows

    proxy_rows = 0
    if "realized_vol_proxy" in artifacts:
        proxy_rows = int(artifacts["realized_vol_proxy"].get("rows") or 0)
    proxy_refresh_note = ""
    if sources_path is not None:
        yahoo_csv = sources_path / "yahoo" / "ohlcv.csv"
        current_yahoo_sha = (
            common.sha256_file(yahoo_csv) if yahoo_csv.is_file() else None
        )
        proxy_dir = sources_path / "realized_vol_proxy"
        stored_proxy_sha = _manifest_source_ohlcv_sha256(proxy_dir / "manifest.json")
        needs_refresh = proxy_rows == 0
        if proxy_rows > 0 and current_yahoo_sha is not None:
            if stored_proxy_sha != current_yahoo_sha:
                needs_refresh = True
                proxy_refresh_note = "stale_input_sha256"
        if needs_refresh and current_yahoo_sha is not None and yahoo_csv.is_file():
            try:
                yahoo_df = pd.read_csv(yahoo_csv)
                if len(yahoo_df) >= realized_vol_proxy.DEFAULT_WINDOW:
                    proxy = realized_vol_proxy.compute_realized_vol_proxy(yahoo_df)
                    if not proxy.empty:
                        realized_vol_proxy.write_proxy_artifacts(
                            proxy_dir,
                            proxy,
                            source_ohlcv_sha256=current_yahoo_sha,
                            parameters={
                                "input": yahoo_csv.name,
                                "derived_by": "gate",
                                "refresh_reason": proxy_refresh_note or "missing_or_empty",
                            },
                            core_root=core_root,
                        )
                        artifacts = inspect_source_artifacts(sources_path)
                        proxy_rows = int(len(proxy))
                        proxy_refresh_note = proxy_refresh_note or "derived"
            except Exception:  # noqa: BLE001
                proxy_rows = int(proxy_rows)

    dolt_status = ""
    if isinstance(live_dolt, Mapping):
        dolt_status = str(live_dolt.get("status", ""))
    elif offline_dolt_rows > 0:
        dolt_status = "offline_artifacts"

    verdicts = build_verdicts(
        dolt_rows=dolt_rows,
        proxy_rows=proxy_rows,
        sec_rows=sec_rows,
        yahoo_rows=yahoo_rows,
        dolt_status=dolt_status,
    )
    coverage_notes = {
        "live_gate": "aktiv" if live else "inaktiv (nur Offline-Artefakte)",
        "dolt_sample_dates": ", ".join(sorted({str(item) for item in dolt_dates})),
        "dolt_query_limit": dolt_options_loader.DEFAULT_QUERY_LIMIT,
        "sec_sample_tickers": ", ".join(sorted({str(item).upper() for item in sec_tickers})),
        "sec_studienfenster": f"{effective_sec_start}..{effective_sec_end}",
        "sec_events_im_studienfenster": sec_rows,
        "dolt_rows_verfuegbar": dolt_rows,
        "proxy_rows_verfuegbar": proxy_rows,
        "proxy_refresh": proxy_refresh_note or "keine",
        "yahoo_rows_verfuegbar": yahoo_rows,
    }
    report = render_feasibility_report(
        run_date=run_date,
        gate_mode="live" if live else "offline",
        verdicts=verdicts,
        live_probes=probes,
        artifacts=artifacts,
        metrics=metrics,
        coverage_notes=coverage_notes,
    )
    target = config_guard.assert_writable_target(
        Path(out_path), Path(core_root) if core_root is not None else Path.cwd()
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report, encoding="utf-8", newline="\n")
    return {
        "report": report,
        "verdicts": verdicts,
        "probes": probes,
        "artifacts": artifacts,
        "metrics": metrics,
        "counts": {
            "dolt_rows": dolt_rows,
            "proxy_rows": proxy_rows,
            "sec_rows": sec_rows,
            "yahoo_rows": yahoo_rows,
        },
    }


def _load_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


def _collect_known_secrets(
    env: Mapping[str, str] | None, dotenv_path: Path | str | None
) -> tuple[str, ...]:
    values = common.resolve_env_values(
        alpaca_options_loader.CREDENTIAL_ENV_NAMES, env=env, dotenv_path=dotenv_path
    )
    return tuple(v for v in values.values() if v)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="thesis_feasibility")
    parser.add_argument("--out", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--sources-dir", type=Path, default=Path(DEFAULT_SOURCES_DIR))
    parser.add_argument("--run-date", default="unspecified")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--ticker", default="AAPL")
    parser.add_argument("--dolt-dates", default=",".join(DEFAULT_DOLT_DATES))
    parser.add_argument("--sec-tickers", default=",".join(DEFAULT_SEC_TICKERS))
    parser.add_argument("--sec-max-archive-files", type=int, default=20)
    parser.add_argument("--sec-start-date", default=None)
    parser.add_argument("--sec-end-date", default=None)
    parser.add_argument("--yahoo-start", default="2021-01-01")
    parser.add_argument("--yahoo-end", default="2026-11-04")
    parser.add_argument("--snapshot-time", default=None)
    parser.add_argument("--sec-min-interval-seconds", type=float, default=0.2)
    parser.add_argument("--alpaca-min-interval-seconds", type=float, default=0.3)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--dotenv", type=Path, default=None)
    parser.add_argument("--sec-user-agent", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    config_path = args.config if args.config is not None else _default_config_path()
    try:
        config = _load_config(config_path)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"thesis_feasibility config error: {common.scrub_text(exc)} (Exit 1)\n")
        return common.SOURCE_CONFIG_EXIT
    known_secrets = _collect_known_secrets(None, args.dotenv)
    try:
        result = run_feasibility_gate(
            out_path=args.out,
            run_date=args.run_date,
            sources_dir=args.sources_dir,
            live=bool(args.live),
            getter=_default_getter() if args.live else None,
            dotenv_path=args.dotenv,
            config=config,
            sec_user_agent=args.sec_user_agent,
            ticker=args.ticker,
            dolt_dates=_split_list(args.dolt_dates),
            sec_tickers=_split_list(args.sec_tickers),
            sec_max_archive_files=args.sec_max_archive_files,
            sec_start_date=args.sec_start_date,
            sec_end_date=args.sec_end_date,
            yahoo_start=args.yahoo_start,
            yahoo_end=args.yahoo_end,
            sec_min_interval_seconds=args.sec_min_interval_seconds,
            alpaca_min_interval_seconds=args.alpaca_min_interval_seconds,
            snapshot_time=args.snapshot_time,
            sleeper=time.sleep,
        )
    except common.SourceError as exc:
        message = common.scrub_secret_values(common.scrub_text(exc), known_secrets)
        sys.stderr.write(f"thesis_feasibility error: {message} (Exit {exc.exit_code})\n")
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        message = common.scrub_secret_values(common.scrub_text(exc), known_secrets)
        sys.stderr.write(f"thesis_feasibility error: {message} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    probes = result.get("probes", {})
    alpaca_status = "not_run"
    if isinstance(probes.get("alpaca_indicative"), Mapping):
        alpaca_status = str(probes["alpaca_indicative"].get("status", "unknown"))
    dolt_status = "not_run"
    if isinstance(probes.get("dolthub"), Mapping):
        dolt_status = str(probes["dolthub"].get("status", "unknown"))
    sec_status = "not_run"
    if isinstance(probes.get("sec_edgar"), Mapping):
        sec_status = str(probes["sec_edgar"].get("status", "unknown"))
    yahoo_status = "not_run"
    if isinstance(probes.get("yahoo"), Mapping):
        yahoo_status = str(probes["yahoo"].get("status", "unknown"))
    cboe_status = "not_run"
    if isinstance(probes.get("cboe_vix"), Mapping):
        cboe_status = str(probes["cboe_vix"].get("status", "unknown"))
    sys.stdout.write(
        "thesis_feasibility_ok "
        f"dolt={dolt_status} sec={sec_status} cboe={cboe_status} "
        f"yahoo={yahoo_status} alpaca={alpaca_status}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
