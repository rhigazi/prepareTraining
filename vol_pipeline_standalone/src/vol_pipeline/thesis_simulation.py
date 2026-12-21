"""Deterministische Optionsstruktur-, Journal- und Risikosimulation (A39).

Die Simulation verdrahtet die Bausteine aus A37/A38 und den A39-Modulen:

* ``thesis_rules``          – eingefrorene Regel-Config (S0/S1/S2, Splits)
* ``thesis_structures``     – erlaubte Strukturen, Entry/Exit-Bewertung
* ``thesis_stress``         – Extremstress, < 1 %-Cap, Circuit Breaker, Pfad
* ``thesis_journal``        – Journal-Vertrag, Exit-Regeln, Schema-Prüfung
* ``pricing.quantlib_pricer`` – QuantLib 1.44.1 Pricing/Greeks/IV-Inversion

Alle Artefakte sind deterministisch: keine Wall-Clock-Zeit, keine absoluten
Pfade, feste Spaltenfolgen und kanonisches JSON. ``run_date`` ist ein
übergebener Lauf-Kennung, kein Zeitstempel der Ausführung.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd

import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

from . import config_guard, thesis_event_study, thesis_journal, thesis_rules, thesis_stress
from .pricing.quantlib_pricer import MarketAssumptions, require_quantlib
from .sources import common
from .thesis_structures import (
    PRICING_MODES,
    allowed_structure_types,
    build_structure,
    dte_bounds,
    mark_structure,
    normalize_pricing_source,
    resolve_rules,
)
from . import __version__

TRADES_CSV = "thesis_trades.csv"
TRADES_JSON = "thesis_trades.json"
SUMMARY_CSV = "thesis_summary.csv"
META_JSON = "thesis_meta.json"
REPORT_MD = "thesis_report.md"
MANIFEST_JSON = "thesis_manifest.json"
PORTFOLIO_CSV = "thesis_portfolio_path.csv"
PNGS = (
    "thesis_equity.png",
    "thesis_fees_vs_gross.png",
    "thesis_exit_reasons.png",
    "thesis_drawdown.png",
)
SIMULATION_ARTIFACTS = (
    TRADES_CSV,
    TRADES_JSON,
    SUMMARY_CSV,
    META_JSON,
    REPORT_MD,
    PORTFOLIO_CSV,
    *PNGS,
    MANIFEST_JSON,
)

SUMMARY_COLUMNS = (
    "split",
    "strategy",
    "structure_type",
    "trade_count",
    "win_rate_pct",
    "gross_pnl_usd",
    "fees_usd",
    "slippage_usd",
    "net_pnl_usd",
    "max_drawdown_pct",
    "blocked_entries",
    "halt_blocked",
)

DEFAULT_IV = 0.30
DEFAULT_INITIAL_CAPITAL_USD = 100_000.0
DEFAULT_MAX_EXTREME_EVENT_LOSS_PCT = 1.0
SOFTWARE_METADATA = {"Software": "vol_pipeline_standalone"}


class SimulationError(Exception):
    """Fail-closed Fehler der Thesis-Simulation."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.message = str(message)
        self.exit_code = int(exit_code)

    @property
    def public_message(self) -> str:
        return self.message


@dataclass(frozen=True)
class _Candidate:
    trade_id: str
    structure: Any
    exit_mark: Any
    earnings_date: str
    t0_date: str
    entry_date: str
    exit_date: str
    split: str
    regime_tag: str
    signal_timestamp: str
    iv_rank: float
    iv_percentile: float
    iv_source: str
    expected_move: float
    underlying_status: str
    exit_reason: str
    holding_trading_days: int
    price_history: tuple[dict[str, Any], ...]
    exit_iv: float
    extreme_loss_per_contract_usd: float
    net_pnl_per_contract_usd: float


def _date_text(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) >= 10:
        text = text[:10]
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise SimulationError(f"invalid ISO date: {value!r}", 11) from exc
    return text


def _days_between(first: str, second: str) -> int:
    return (date.fromisoformat(second) - date.fromisoformat(first)).days


def _add_days(value: str, days: int) -> str:
    return (date.fromisoformat(value) + timedelta(days=int(days))).isoformat()


def _finite(value: Any, name: str, *, positive: bool = False) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise SimulationError(f"{name} must be a finite number", 11) from exc
    if not math.isfinite(number) or (positive and number <= 0.0):
        raise SimulationError(f"{name} must be finite{' and > 0' if positive else ''}", 11)
    return number


def _rules_for(rules: Mapping[str, Any] | None, rules_path: Path | None) -> dict[str, Any]:
    if rules is not None:
        if not isinstance(rules, Mapping):
            raise SimulationError("rules must be a mapping", 11)
        return dict(rules)
    path = Path(rules_path) if rules_path is not None else None
    if path is not None and not path.is_file():
        raise SimulationError(f"rules file not found: {path}", 11)
    try:
        return thesis_rules.load_rules_checked(path)
    except Exception as exc:  # RulesError/ConfigError -> fail-closed
        raise SimulationError(f"rules invalid: {exc}", 11) from exc


def _normalize_ohlcv(frame: pd.DataFrame | None) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["ticker", "date", "open", "high", "low", "close"])
    frame = frame.copy()
    if "ticker" not in frame.columns:
        raise SimulationError("ohlcv requires ticker column", 11)
    date_column = "timestamp" if "timestamp" in frame.columns else "date"
    if date_column not in frame.columns:
        raise SimulationError("ohlcv requires timestamp or date column", 11)
    frame["date"] = frame[date_column].astype(str).str[:10]
    for column in ("open", "high", "low", "close"):
        if column not in frame.columns:
            raise SimulationError(f"ohlcv requires {column} column", 11)
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["ticker"] = frame["ticker"].astype(str).str.strip().str.upper()
    frame = frame[frame["close"] > 0.0]
    frame = frame.sort_values(["ticker", "date"], kind="mergesort")
    return frame.drop_duplicates(["ticker", "date"], keep="last").reset_index(drop=True)


def _normalize_events(frame: pd.DataFrame | None) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["timestamp", "ticker", "session"])
    frame = frame.copy()
    for column in ("timestamp", "ticker", "session"):
        if column not in frame.columns:
            raise SimulationError(f"earnings requires {column} column", 11)
    frame["ticker"] = frame["ticker"].astype(str).str.strip().str.upper()
    frame["timestamp"] = frame["timestamp"].astype(str)
    frame["session"] = frame["session"].astype(str)
    frame = frame.sort_values(["timestamp", "ticker"], kind="mergesort")
    return frame.drop_duplicates(["timestamp", "ticker"], keep="last").reset_index(drop=True)


def _normalize_quotes(frame: pd.DataFrame | None) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame()
    frame = frame.copy()
    renames = {
        "expiration_date": "expiry",
        "expiration": "expiry",
        "call_put": "option_type",
        "vol": "iv",
        "implied_volatility": "iv",
        "act_symbol": "ticker",
        "underlying_symbol": "ticker",
        "snapshot_time": "date",
        "as_of": "date",
    }
    for old, new in renames.items():
        if old in frame.columns and new not in frame.columns:
            frame = frame.rename(columns={old: new})
    for column in ("ticker", "date", "expiry", "option_type", "source"):
        if column not in frame.columns:
            raise SimulationError(f"option quotes require {column} column", 11)
    frame["ticker"] = frame["ticker"].astype(str).str.strip().str.upper()
    frame["date"] = frame["date"].astype(str).str[:10]
    frame["source"] = frame["source"].astype(str)
    frame["source"] = frame["source"].replace({"": "unknown", "nan": "unknown"})
    for column in ("strike", "bid", "ask", "iv", "delta"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(
        ["ticker", "date", "expiry", "option_type", "strike"], kind="mergesort"
    ).reset_index(drop=True)


def _quotes_for(quotes: pd.DataFrame, ticker: str, day: str) -> pd.DataFrame:
    if quotes.empty:
        return quotes
    selected = quotes[(quotes["ticker"] == ticker) & (quotes["date"] == day)]
    return selected.reset_index(drop=True)


def _iv_and_source(
    quotes: pd.DataFrame, vix: pd.DataFrame, ticker: str, day: str
) -> tuple[float, str]:
    chain = _quotes_for(quotes, ticker, day)
    if not chain.empty and "iv" in chain.columns:
        valid = chain[pd.to_numeric(chain["iv"], errors="coerce") > 0.0]
        if not valid.empty:
            median_iv = float(pd.to_numeric(valid["iv"], errors="coerce").median())
            # Provenienz bindet sich an die Zeile nahe dem Median, nicht an die
            # erste Zeile (gemischte Quellen wuerden sonst falsch etikettiert).
            closest = (pd.to_numeric(valid["iv"], errors="coerce") - median_iv).abs().idxmin()
            source = str(valid.at[closest, "source"])
            try:
                source = normalize_pricing_source(source)
            except Exception:
                source = "options_snapshot"
            return median_iv, source
    if vix is not None and not vix.empty:
        subset = vix.copy()
        subset["date"] = subset["date"].astype(str).str[:10]
        matched = subset[subset["date"] == day]
        column = "close" if "close" in subset.columns else "value"
        if not matched.empty and column in matched.columns:
            value = pd.to_numeric(matched[column], errors="coerce").dropna()
            if not value.empty and float(value.iloc[0]) > 0.0:
                return float(value.iloc[0]) / 100.0, "quantlib_theory"
    return DEFAULT_IV, "quantlib_theory"


def _iv_history(
    quotes: pd.DataFrame, ticker: str, as_of: str
) -> tuple[float, float, str]:
    """IV-Rang/Perzentil ausschliesslich aus Daten bis zum Entry-Datum.

    Ohne die ``as_of``-Grenze war ``current`` stets das Maximum der gesamten
    Reihe (Rank 100) und enthieltFuture-Daten (Look-ahead).
    """
    if quotes.empty or "iv" not in quotes.columns:
        return 50.0, 50.0, "quantlib_theory"
    subset = quotes[
        (quotes["ticker"] == ticker) & (quotes["date"] <= str(as_of)[:10])
    ]
    if subset.empty:
        return 50.0, 50.0, "quantlib_theory"
    values = pd.to_numeric(subset["iv"], errors="coerce").dropna()
    values = values[values > 0.0]
    if values.empty:
        return 50.0, 50.0, "quantlib_theory"
    ordered = sorted(float(value) for value in values.tolist())
    current = float(values.iloc[-1])
    below = sum(1 for value in ordered if value <= current)
    rank = 100.0 * below / len(ordered)
    source = str(subset["source"].iloc[0])
    try:
        source = normalize_pricing_source(source)
    except Exception:
        source = "options_snapshot"
    return rank, rank, source


def _calendar(ohlcv: pd.DataFrame, ticker: str) -> list[str]:
    if ohlcv.empty:
        return []
    subset = ohlcv[ohlcv["ticker"] == ticker]
    return sorted(subset["date"].astype(str).unique().tolist())


def _t0_date(event: Mapping[str, Any], calendar: Sequence[str]) -> str | None:
    event_day = str(event["timestamp"])[:10]
    session = str(event["session"])
    if session in {"pre_market", "during_market"} and event_day in calendar:
        return event_day
    for day in calendar:
        if day > event_day:
            return day
    return None


def _next_event_day(t0: str, later_events: Sequence[str]) -> int | None:
    candidates = [day for day in later_events if day > t0]
    if not candidates:
        return None
    return _days_between(t0, min(candidates))


def _atr_usd(ohlcv: pd.DataFrame, ticker: str, day: str, window: int, multiplier: float) -> float:
    subset = ohlcv[ohlcv["ticker"] == ticker]
    subset = subset[subset["date"] <= day].tail(max(2, int(window) + 1))
    if len(subset) < 2:
        return 0.0
    ranges: list[float] = []
    previous_close: float | None = None
    for row in subset.to_dict("records"):
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        true_range = high - low
        if previous_close is not None:
            true_range = max(
                true_range,
                abs(high - previous_close),
                abs(low - previous_close),
            )
        ranges.append(true_range)
        previous_close = close
    if not ranges:
        return 0.0
    return (sum(ranges[-int(window) :]) / len(ranges[-int(window) :])) * multiplier


def _regime(vix: pd.DataFrame, day: str, rules: Mapping[str, Any]) -> str:
    event_cfg = dict(rules.get("event_study") or {})
    regimes = dict(event_cfg.get("regimes") or {})
    low_max = float(regimes.get("vix_low_max", 20.0))
    if vix is None or vix.empty:
        return "low_vol"
    subset = vix.copy()
    subset["date"] = subset["date"].astype(str).str[:10]
    matched = subset[subset["date"] == day]
    if matched.empty:
        matched = subset[subset["date"] <= day].tail(1)
    if matched.empty or "close" not in matched.columns:
        return "low_vol"
    value = pd.to_numeric(matched["close"], errors="coerce").dropna()
    if value.empty:
        return "low_vol"
    return "low_vol" if float(value.iloc[0]) <= low_max else "high_vol"


def _window_offset(rules: Mapping[str, Any], strategy: str, key: str, field: str) -> int:
    cfg = dict((dict(rules.get("strategies") or {}).get(strategy) or {}))
    window = dict(cfg.get(key) or {})
    return int(window.get(field, 0))


def _run_date_checked(run_date: str) -> str:
    return _date_text(run_date)


def _simulate_one(
    *,
    event: Mapping[str, Any],
    strategy: str,
    structure_type: str,
    rules: dict[str, Any],
    ohlcv: pd.DataFrame,
    quotes: pd.DataFrame,
    vix: pd.DataFrame,
    events: pd.DataFrame,
    pricing_mode: str,
    initial_capital_usd: float,
    max_extreme_event_loss_pct: float,
    sequence: int,
) -> tuple[_Candidate | None, dict[str, Any] | None, dict[str, Any] | None]:
    ticker = str(event["ticker"])
    calendar = _calendar(ohlcv, ticker)
    t0 = _t0_date(event, calendar)
    if t0 is None:
        return None, None, None
    split = thesis_rules.split_for_date(t0, rules)
    if split == "outside":
        return None, None, None

    if strategy == "S1":
        entry_offset = _window_offset(rules, strategy, "entry_window", "start_offset")
        exit_offset = _window_offset(rules, strategy, "exit_window", "earliest_offset")
    else:
        entry_offset = 0
        exit_offset = 0
    t0_index = calendar.index(t0)
    entry_index = t0_index + entry_offset
    if entry_index < 0 or entry_index >= len(calendar):
        return None, None, None
    entry_date = calendar[entry_index]
    low, high = dte_bounds(rules, strategy, variant=0)
    dte = int(round((low + high) / 2.0))
    dte = min(max(dte, low), high)
    expiry = _add_days(entry_date, dte)

    daily = ohlcv[ohlcv["ticker"] == ticker].set_index("date")
    spot_entry = _finite(daily.at[entry_date, "close"], "entry close", positive=True)
    iv_entry, iv_source = _iv_and_source(quotes, vix, ticker, entry_date)
    # Die Provenienz bleibt strikt an die tatsaechliche IV-Quelle gebunden;
    # die Historien-Quelle des Rangs wird nicht als IV-Quelle umetikettiert.
    rank, percentile, _rank_source = _iv_history(quotes, ticker, entry_date)
    regime = _regime(vix, t0, rules)
    signal_timestamp = str(event["timestamp"])
    expected_move = 0.0

    entry_chain = _quotes_for(quotes, ticker, entry_date)
    has_bid_ask = (
        not entry_chain.empty
        and "bid" in entry_chain.columns
        and "ask" in entry_chain.columns
        and entry_chain[["bid", "ask"]].notna().all().all()
    )
    mode = pricing_mode
    if mode == "market_mid" and not has_bid_ask:
        return None, {
            "trade_id": f"{ticker}|{signal_timestamp}|{strategy}|{structure_type}|{sequence:04d}",
            "action": "skipped",
            "reason": "market_mid_requires_quotes",
        }, None

    assumptions = MarketAssumptions(valuation_date=entry_date)
    short_gated = structure_type in {"short_straddle", "short_strangle"}
    try:
        structure = build_structure(
            structure_type,
            strategy=strategy,
            ticker=ticker,
            valuation_date=entry_date,
            spot=spot_entry,
            rules=rules,
            expiry=expiry if mode == "quantlib_theory" else None,
            quotes=entry_chain if mode == "market_mid" else None,
            pricing_mode=mode,
            iv=iv_entry if mode == "quantlib_theory" else None,
            assumptions=assumptions,
            for_stress_test=short_gated,
        )
    except Exception as exc:
        return None, {
            "trade_id": f"{ticker}|{signal_timestamp}|{strategy}|{structure_type}|{sequence:04d}",
            "action": "skipped",
            "reason": f"structure_error: {exc}",
        }, None

    ticker_events = events[events["ticker"] == ticker]
    event_days = sorted(str(value)[:10] for value in ticker_events["timestamp"].tolist())
    # Ex-ante: nur Daten bis zum Entry-Datum duerfen das Sizing bestimmen.
    history = ohlcv[(ohlcv["ticker"] == ticker) & (ohlcv["date"] <= entry_date)]
    past_events = ticker_events[
        ticker_events["timestamp"].astype(str).str[:10] <= entry_date
    ]
    profile = thesis_stress.extract_extreme_moves(history, past_events, ticker)
    stress, gate = thesis_stress.gate_for_structure(
        structure,
        profile,
        portfolio_usd=initial_capital_usd,
        max_extreme_event_loss_pct=max_extreme_event_loss_pct,
    )
    trade_id = f"{ticker}|{signal_timestamp}|{strategy}|{structure_type}|{sequence:04d}"
    if short_gated:
        try:
            thesis_stress.assert_short_structure_allowed(gate)
        except thesis_stress.StressError:
            return None, {
                "trade_id": trade_id,
                "action": "blocked",
                "reason": "short_premium_stress_gate",
                "structure_type": structure_type,
                "strategy": strategy,
            }, None
    extreme_loss = float(stress.extreme_loss_per_contract_usd)
    if not math.isfinite(extreme_loss) or extreme_loss <= 0.0:
        return None, {
            "trade_id": trade_id,
            "action": "blocked",
            "reason": "nonpositive_extreme_loss",
            "structure_type": structure_type,
            "strategy": strategy,
        }, None

    policy = thesis_journal.ExitPolicy.from_rules(rules, strategy)
    multiplier = float(assumptions.multiplier)
    atr_window = int(
        dict(dict(rules.get("strategies") or {}).get(strategy) or {}).get("underlying_stop", {}).get("atr_window", 14)
    )
    last_index = min(len(calendar) - 1, entry_index + 30)
    price_history: list[dict[str, Any]] = []
    exit_mark: Any = None
    exit_date = calendar[last_index]
    exit_reason = "time_exit"
    exit_iv = iv_entry
    holding = 0
    # Einheiten konsistent: Handelstage im Kalender, nicht Kalendertage.
    next_event_index: int | None = None
    for other in ticker_events.to_dict("records"):
        other_t0 = _t0_date(other, calendar)
        if other_t0 is None:
            continue
        other_index = calendar.index(other_t0)
        if other_index > t0_index and (
            next_event_index is None or other_index < next_event_index
        ):
            next_event_index = other_index

    for current_index in range(entry_index, last_index + 1):
        day = calendar[current_index]
        spot = _finite(daily.at[day, "close"], "daily close", positive=True)
        day_iv, day_source = _iv_and_source(quotes, vix, ticker, day)
        mark_quotes = _quotes_for(quotes, ticker, day)
        mark_mode = "market_mid" if mode == "market_mid" and not mark_quotes.empty else "quantlib_theory"
        mark = mark_structure(
            structure,
            valuation_date=day,
            spot=spot,
            iv=day_iv,
            quotes=mark_quotes if mark_mode == "market_mid" else None,
            rules=rules,
            pricing_mode=mark_mode,
        )
        holding = current_index - entry_index
        iv_change = (day_iv / iv_entry - 1.0) * 100.0 if iv_entry > 0 else 0.0
        atr = _atr_usd(ohlcv, ticker, day, atr_window, multiplier)
        move_usd = (spot - spot_entry) * multiplier
        move_pct = (spot / spot_entry - 1.0) * 100.0
        pnl_per_unit = (
            mark.value_fill_usd
            - structure.entry_fill_usd
            - structure.fees_usd
            - mark.fees_usd
        )
        pnl_pct = (
            pnl_per_unit / abs(structure.entry_fill_usd) * 100.0
            if abs(structure.entry_fill_usd) > 0.0
            else 0.0
        )
        days_to_next = (
            next_event_index - current_index if next_event_index is not None else None
        )
        state = {
            "portfolio_phase": "Normal",
            "holding_trading_days": holding,
            "iv_change_pct": iv_change,
            "underlying_stop_hit": False,
            "underlying_move_usd": move_usd,
            "atr": atr,
            "underlying_change_pct": move_pct,
            "underlying_stop_pct": None,
            "pnl_pct_of_credit": pnl_pct,
            "profit_target_pct": policy.profit_target_pct_of_credit,
            "at_next_earnings": bool(
                next_event_index is not None and current_index >= next_event_index
            ),
            "days_to_next_earnings": days_to_next,
            "exit_window_reached": (
                current_index >= t0_index + exit_offset if strategy == "S1" else False
            ),
            "dte": _days_between(day, expiry),
        }
        price_history.append(
            {
                "date": day,
                "spot": spot,
                "iv": day_iv,
                "structure_value_usd": mark.value_mid_usd,
                "net_pnl_usd": pnl_per_unit,
                "pricing_mode": mark.pricing_mode,
                "pricing_source": mark.pricing_source,
            }
        )
        exit_mark = mark
        exit_date = day
        exit_iv = day_iv
        reason = thesis_journal.evaluate_exit(state, strategy=strategy, policy=policy)
        if reason is not None:
            exit_reason = reason
            break

    if exit_mark is None:
        return None, {
            "trade_id": trade_id,
            "action": "skipped",
            "reason": "no_exit_mark",
        }, None

    net_per_unit = float(
        exit_mark.value_fill_usd
        - structure.entry_fill_usd
        - structure.fees_usd
        - exit_mark.fees_usd
    )
    candidate = _Candidate(
        trade_id=trade_id,
        structure=structure,
        exit_mark=exit_mark,
        earnings_date=str(event["timestamp"])[:10],
        t0_date=t0,
        entry_date=entry_date,
        exit_date=exit_date,
        split=split,
        regime_tag=regime,
        signal_timestamp=signal_timestamp,
        iv_rank=rank,
        iv_percentile=percentile,
        iv_source=iv_source,
        expected_move=expected_move,
        underlying_status=regime,
        exit_reason=exit_reason,
        holding_trading_days=int(holding),
        price_history=tuple(price_history),
        exit_iv=exit_iv,
        extreme_loss_per_contract_usd=extreme_loss,
        net_pnl_per_contract_usd=net_per_unit,
    )
    stress_entry = {
        "trade_id": trade_id,
        "strategy": strategy,
        "structure_type": structure_type,
        "ticker": ticker,
        "pricing_mode": mode,
        "pricing_source": structure.pricing_source,
        "extreme_loss_per_contract_usd": extreme_loss,
        "allowed_contracts": int(gate.allowed_contracts),
        "zone": gate.zone,
        "worst_scenario": stress.worst_scenario,
        "max_loss_pct": float(gate.max_loss_pct),
    }
    return candidate, None, stress_entry


def _summary_frame(
    records: Sequence[Mapping[str, Any]],
    path: pd.DataFrame,
    portfolio_summary: Mapping[str, Any],
) -> pd.DataFrame:
    grouped: dict[tuple[str, str, str], list[Mapping[str, Any]]] = {}
    for record in records:
        key = (str(record["split"]), str(record["strategy"]), str(record["structure_type"]))
        grouped.setdefault(key, []).append(record)
    max_dd = float(portfolio_summary.get("max_drawdown_pct", 0.0))
    blocked = int(portfolio_summary.get("blocked_entries", 0))
    halted = bool(portfolio_summary.get("halt_blocked", False))
    rows: list[dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        pnls = [float(item["realized_net_pnl_usd"]) for item in items]
        rows.append(
            {
                "split": key[0],
                "strategy": key[1],
                "structure_type": key[2],
                "trade_count": len(items),
                "win_rate_pct": 100.0 * sum(1 for value in pnls if value > 0.0) / len(items),
                "gross_pnl_usd": sum(float(item["gross_pnl_usd"]) for item in items),
                "fees_usd": sum(float(item["fees_usd"]) for item in items),
                "slippage_usd": sum(float(item["slippage_usd"]) for item in items),
                "net_pnl_usd": sum(pnls),
                "max_drawdown_pct": max_dd,
                "blocked_entries": blocked,
                "halt_blocked": halted,
            }
        )
    rows.append(
        {
            "split": "ALL",
            "strategy": "ALL",
            "structure_type": "ALL",
            "trade_count": len(records),
            "win_rate_pct": (
                100.0
                * sum(1 for record in records if float(record["realized_net_pnl_usd"]) > 0.0)
                / len(records)
                if records
                else 0.0
            ),
            "gross_pnl_usd": sum(float(item["gross_pnl_usd"]) for item in records),
            "fees_usd": sum(float(item["fees_usd"]) for item in records),
            "slippage_usd": sum(float(item["slippage_usd"]) for item in records),
            "net_pnl_usd": sum(float(item["realized_net_pnl_usd"]) for item in records),
            "max_drawdown_pct": max_dd,
            "blocked_entries": blocked,
            "halt_blocked": halted,
        }
    )
    return pd.DataFrame(rows, columns=list(SUMMARY_COLUMNS))


def _write_pngs(out_dir: Path, records: Sequence[Mapping[str, Any]], path: pd.DataFrame) -> None:
    for name in PNGS:
        figure = Figure(figsize=(10, 6), dpi=300)
        axis = figure.add_subplot(111)
        if name == "thesis_equity.png":
            equity = path["equity_usd"].tolist()
            axis.plot(range(1, len(equity) + 1), equity, color="#1f77b4", linewidth=1.5)
            axis.set_title("Equity")
            axis.set_xlabel("Portfolio-Schritt")
            axis.set_ylabel("USD")
        elif name == "thesis_fees_vs_gross.png":
            groups = [
                "gross_pnl_usd",
                "fees_usd",
                "slippage_usd",
                "realized_net_pnl_usd",
            ]
            values = [sum(float(record[group]) for record in records) for group in groups]
            axis.bar(range(len(groups)), values, color=["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd"])
            axis.set_xticks(range(len(groups)), groups, rotation=30, ha="right")
            axis.set_title("Fees vs. Gross")
            axis.set_ylabel("USD")
        elif name == "thesis_exit_reasons.png":
            counts: dict[str, int] = {}
            for record in records:
                reason = str(record["exit_reason"])
                counts[reason] = counts.get(reason, 0) + 1
            names = sorted(counts)
            axis.bar(names, [counts[name] for name in names], color="#1f77b4")
            axis.set_title("Exit-Gruende")
            axis.set_ylabel("Trades")
        else:
            drawdown = path["drawdown_pct"].tolist()
            axis.plot(range(1, len(drawdown) + 1), drawdown, color="#d62728", linewidth=1.5)
            axis.set_title("Drawdown")
            axis.set_xlabel("Portfolio-Schritt")
            axis.set_ylabel("%")
        figure.tight_layout()
        target = out_dir / name
        figure.savefig(target, format="png", dpi=300, metadata=SOFTWARE_METADATA)


def _report(
    *,
    run_date: str,
    rules_hash: str,
    records: Sequence[Mapping[str, Any]],
    summary: pd.DataFrame,
    portfolio_summary: Mapping[str, Any],
    stress_entries: Sequence[Mapping[str, Any]],
    skipped: Sequence[Mapping[str, Any]],
    pricing_mode: str,
) -> str:
    lines = [
        "# A39 – Optionsstruktur-, Journal- & Risikosimulation",
        "",
        f"Lauf: {run_date}",
        f"Regel-Pre-Registration-Hash: {rules_hash}",
        f"Pricing-Modus: {pricing_mode}",
        "",
        "## Ergebnis",
        "",
        f"- Trades: {len(records)}",
        f"- Blockierte Entries: {int(portfolio_summary.get('blocked_entries', 0))}",
        f"- Halt-Block: {'ja' if portfolio_summary.get('halt_blocked') else 'nein'}",
        f"- Endkapital USD: {float(portfolio_summary.get('final_equity_usd', 0.0)):.6f}",
        f"- Maximaler Drawdown %: {float(portfolio_summary.get('max_drawdown_pct', 0.0)):.6f}",
        "",
        "## Zusammenfassung je Split/Strategie",
        "",
        "| split | strategy | structure | trades | net USD | fees USD |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for record in summary.to_dict("records"):
        lines.append(
            "| {split} | {strategy} | {structure_type} | {trade_count} | {net_pnl_usd:.6f} | {fees_usd:.6f} |".format(
                split=record["split"],
                strategy=record["strategy"],
                structure_type=record["structure_type"],
                trade_count=int(record["trade_count"]),
                net_pnl_usd=float(record["net_pnl_usd"]),
                fees_usd=float(record["fees_usd"]),
            )
        )
    lines.extend(["", "## Extremstress je Struktur", ""])
    if stress_entries:
        lines.extend(
            [
                "| trade_id | Struktur | MaxVerlust/Kontrakt USD | erlaubt | gehandelt | Szenario | MaxVerlust % |",
                "| --- | --- | ---: | ---: | ---: | --- | ---: |",
            ]
        )
        for entry in stress_entries:
            lines.append(
                f"| {entry['trade_id']} | {entry['structure_type']} | "
                f"{float(entry['extreme_loss_per_contract_usd']):.6f} | "
                f"{int(entry['allowed_contracts'])} | "
                f"{int(entry.get('entered_contracts', 0))} | "
                f"{entry['worst_scenario']} | "
                f"{float(entry['max_loss_pct']):.6f} |"
            )
    else:
        lines.append("_Keine Struktur mit positivem Extremverlust._")
    lines.extend(["", "## Exits und Datenqualität", ""])
    reasons: dict[str, int] = {}
    for record in records:
        reason = str(record["exit_reason"])
        reasons[reason] = reasons.get(reason, 0) + 1
    for reason in sorted(reasons):
        lines.append(f"- {reason}: {reasons[reason]}")
    for entry in skipped:
        lines.append(f"- übersprungen {entry.get('trade_id', '')}: {entry.get('reason', '')}")
    lines.extend(
        [
            "",
            "Mid-vs-Fill, Gebühren und Slippage sind pro Leg im Journal ausgewiesen. "
            "Theoretische QuantLib-Preise sind als `quantlib_theory` markiert und "
            "keine echten Fills. Indicative Quotes sind keine OPRA-Daten; die "
            "erste Handelszeit weite Spreads und 15-Minuten-Verzögerung sind in "
            "`feed_quality`/`execution_warning` dokumentiert.",
            "",
        ]
    )
    return "\n".join(lines)


def run_thesis_simulation(
    *,
    out_dir: Path,
    run_date: str,
    sources_dir: Path | None = None,
    rules: Mapping[str, Any] | None = None,
    rules_path: Path | None = None,
    expected_rules_hash: str | None = None,
    earnings: pd.DataFrame | None = None,
    ohlcv: pd.DataFrame | None = None,
    quotes: pd.DataFrame | None = None,
    vix: pd.DataFrame | None = None,
    alpaca_snapshots: pd.DataFrame | None = None,
    pricing_mode: str = "quantlib_theory",
    initial_capital_usd: float = DEFAULT_INITIAL_CAPITAL_USD,
    max_extreme_event_loss_pct: float = DEFAULT_MAX_EXTREME_EVENT_LOSS_PCT,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Führt die deterministische A39-Simulation aus und schreibt Artefakte."""
    require_quantlib()
    if pricing_mode not in PRICING_MODES:
        raise SimulationError(f"invalid pricing_mode: {pricing_mode}", 11)
    run_date_text = _run_date_checked(run_date)
    resolved_rules = _rules_for(rules, rules_path)
    rules_hash = thesis_rules.pre_registration_hash(resolved_rules)
    if expected_rules_hash is not None and str(expected_rules_hash) != rules_hash:
        thesis_rules.assert_rules_frozen(resolved_rules, str(expected_rules_hash))

    target = Path(out_dir)
    base = Path(core_root) if core_root is not None else Path.cwd()
    config_guard.assert_writable_target(target, base)
    target.mkdir(parents=True, exist_ok=True)

    loaded: dict[str, pd.DataFrame] = {}
    if sources_dir is not None:
        try:
            loaded = thesis_event_study.load_event_study_sources(Path(sources_dir))
        except Exception as exc:
            raise SimulationError(f"sources unreadable: {exc}", 11) from exc
    events = _normalize_events(earnings if earnings is not None else loaded.get("earnings"))
    daily = _normalize_ohlcv(ohlcv if ohlcv is not None else loaded.get("ohlcv"))
    chain = _normalize_quotes(
        quotes if quotes is not None else loaded.get("option_chain")
    )
    if alpaca_snapshots is not None and not alpaca_snapshots.empty:
        alpaca = _normalize_quotes(alpaca_snapshots)
        chain = pd.concat([chain, alpaca], ignore_index=True, sort=False)
    if vix is not None and not vix.empty:
        vix_frame = vix.copy()
    elif loaded.get("vix") is not None:
        vix_frame = loaded["vix"].copy()
    else:
        vix_frame = pd.DataFrame(columns=["date", "close"])
    if "date" not in vix_frame.columns:
        if "timestamp" in vix_frame.columns:
            vix_frame["date"] = vix_frame["timestamp"].astype(str).str[:10]
        else:
            raise SimulationError("vix requires date column", 11)
    vix_frame["date"] = vix_frame["date"].astype(str).str[:10]

    if events.empty:
        raise SimulationError("no earnings events available", 11)
    if daily.empty:
        raise SimulationError("no OHLCV data available", 11)
    if pricing_mode == "market_mid" and chain.empty:
        raise SimulationError("market_mid requires option quotes; mode must be explicit", 11)

    capital = _finite(initial_capital_usd, "initial_capital_usd", positive=True)
    cap_pct = _finite(
        max_extreme_event_loss_pct, "max_extreme_event_loss_pct", positive=True
    )
    candidates: list[_Candidate] = []
    skipped: list[dict[str, Any]] = []
    stress_entries: list[dict[str, Any]] = []
    strategies = dict(resolved_rules.get("strategies") or {})
    sequence = 0
    for event in events.to_dict("records"):
        for strategy in sorted(strategies):
            if strategy == "S0" or not bool(dict(strategies[strategy]).get("enabled", False)):
                continue
            for structure_type in allowed_structure_types(resolved_rules, strategy):
                sequence += 1
                candidate, note, stress_entry = _simulate_one(
                    event=event,
                    strategy=strategy,
                    structure_type=structure_type,
                    rules=resolved_rules,
                    ohlcv=daily,
                    quotes=chain,
                    vix=vix_frame,
                    events=events,
                    pricing_mode=pricing_mode,
                    initial_capital_usd=capital,
                    max_extreme_event_loss_pct=cap_pct,
                    sequence=sequence,
                )
                if note is not None:
                    skipped.append(note)
                if candidate is not None:
                    candidates.append(candidate)
                    if stress_entry is not None:
                        stress_entries.append(stress_entry)

    path, portfolio_summary = thesis_stress.simulate_portfolio_path(
        [
            {
                "trade_id": candidate.trade_id,
                "entry_date": candidate.entry_date,
                "exit_date": candidate.exit_date,
                "structure_type": candidate.structure.structure_type,
                "strategy": candidate.structure.strategy,
                "extreme_loss_per_contract_usd": candidate.extreme_loss_per_contract_usd,
                "net_pnl_per_contract_usd": candidate.net_pnl_per_contract_usd,
            }
            for candidate in candidates
        ],
        initial_capital_usd=capital,
        max_extreme_event_loss_pct=cap_pct,
    )
    decisions = {
        str(entry["trade_id"]): entry
        for entry in portfolio_summary.get("decisions", [])
        if str(entry.get("action", "")) == "entered"
    }
    entry_rows = {
        str(row["trade_id"]): row
        for row in path.to_dict("records")
        if str(row.get("action", "")) == "entry"
    }

    records: list[dict[str, Any]] = []
    for candidate in candidates:
        decision = decisions.get(candidate.trade_id)
        if decision is None or int(decision.get("contracts", 0)) < 1:
            skipped.append(
                {"trade_id": candidate.trade_id, "action": "blocked", "reason": "portfolio_gate"}
            )
            continue
        entry_row = entry_rows.get(candidate.trade_id, {})
        phase = str(entry_row.get("phase", decision.get("phase", "Normal")))
        drawdown = float(entry_row.get("drawdown_pct", decision.get("drawdown_pct", 0.0)))
        open_risk = float(entry_row.get("open_risk_pct", 0.0))
        capital_at_entry = float(entry_row.get("capital_usd", capital))
        contracts = int(decision["contracts"])
        record = thesis_journal.build_trade_record(
            trade_id=candidate.trade_id,
            structure=candidate.structure,
            exit_mark=candidate.exit_mark,
            earnings_date=candidate.earnings_date,
            split=candidate.split,
            regime_tag=candidate.regime_tag,
            signal_timestamp=candidate.signal_timestamp,
            iv_rank=candidate.iv_rank,
            iv_percentile=candidate.iv_percentile,
            iv_source=candidate.iv_source,
            expected_move=candidate.expected_move,
            underlying_status=candidate.underlying_status,
            portfolio_phase=phase,
            drawdown_pct=drawdown,
            open_risk_pct=open_risk,
            capital_usd=capital_at_entry,
            exit_reason=candidate.exit_reason,
            entry_date=candidate.entry_date,
            exit_date=candidate.exit_date,
            holding_trading_days=candidate.holding_trading_days,
            contracts=contracts,
            risk_per_contract_usd=candidate.extreme_loss_per_contract_usd,
            price_history=candidate.price_history,
            exit_iv=candidate.exit_iv,
        )
        records.append(record)
        if (
            candidate.exit_mark.fill_is_theoretical is True
            or candidate.exit_mark.pricing_mode == "quantlib_theory"
        ):
            record["exit_pricing_mode"] = "quantlib_theory"
            record["exit_fill_is_theoretical"] = True
        for entry in stress_entries:
            if entry["trade_id"] == candidate.trade_id:
                # allowed_contracts bleibt das Gate-Ergebnis; entered_contracts
                # ist die tatsaechlich aus dem Portfolio-Pfad gesetzte Menge.
                entry["entered_contracts"] = contracts
                entry["entry_phase"] = phase
    thesis_journal.validate_trade_records(records, require_non_empty=False)

    summary_frame = _summary_frame(records, path, portfolio_summary)
    report_text = _report(
        run_date=run_date_text,
        rules_hash=rules_hash,
        records=records,
        summary=summary_frame,
        portfolio_summary=portfolio_summary,
        stress_entries=stress_entries,
        skipped=skipped,
        pricing_mode=pricing_mode,
    )

    thesis_journal.write_journal_csv(records, target / TRADES_CSV)
    thesis_journal.write_journal_json(records, target / TRADES_JSON)
    common.write_dataframe_csv(summary_frame, target / SUMMARY_CSV)
    common.write_dataframe_csv(path, target / PORTFOLIO_CSV)
    (target / REPORT_MD).write_text(report_text, encoding="utf-8", newline="\n")

    input_hashes: list[dict[str, str]] = []
    for label, frame in (
        ("earnings", events),
        ("ohlcv", daily),
        ("option_chain", chain),
        ("vix", vix_frame),
    ):
        if frame is None or frame.empty:
            continue
        digest = hashlib.sha256(
            "\n".join(sorted(str(value) for value in frame.astype(str).values.ravel().tolist())).encode(
                "utf-8"
            )
        ).hexdigest()
        input_hashes.append({"path": label, "sha256": digest})

    meta: dict[str, Any] = {
        "tool_version": __version__,
        "run_date": run_date_text,
        "manifest_version": "1.0",
        "pricing_mode": pricing_mode,
        "pricing_engine": "quantlib_black_scholes_merton_analytic",
        "quantlib_version": "1.44.1",
        "rules_pre_registration_hash": rules_hash,
        "rules_hash_scope": "canonical_json_without_metadata",
        "input_hashes": input_hashes,
        "counts": {
            "events": int(len(events)),
            "candidates": int(len(candidates)),
            "trades": int(len(records)),
            "blocked_entries": int(portfolio_summary.get("blocked_entries", 0)),
            "skipped": int(len(skipped)),
        },
        "portfolio": {
            key: portfolio_summary.get(key)
            for key in (
                "initial_capital_usd",
                "final_equity_usd",
                "total_return_pct",
                "max_drawdown_pct",
                "entered_trades",
                "blocked_entries",
                "halt_blocked",
            )
        },
        "stress": {
            "ex_ante_only_data_until_entry": True,
            "max_extreme_event_loss_pct": cap_pct,
            "caution_start_dd_pct": 5.0,
            "halt_dd_pct": 12.0,
            "structures": stress_entries,
        },
        "skipped": skipped,
        "source_mix": {
            "dolt_options": int(sum(1 for rec in records if rec.get("pricing_source") == "dolt_options")),
            "alpaca_indicative": int(
                sum(1 for rec in records if rec.get("pricing_source") == "alpaca_indicative")
            ),
            "quantlib_theory": int(
                sum(1 for rec in records if rec.get("pricing_source") == "quantlib_theory")
            ),
        },
        "exit_status": 0,
    }
    common.write_json_deterministic(meta, target / META_JSON)
    _write_pngs(target, records, path)

    artifacts = [
        TRADES_CSV,
        TRADES_JSON,
        SUMMARY_CSV,
        META_JSON,
        REPORT_MD,
        PORTFOLIO_CSV,
        *PNGS,
    ]
    manifest = common.build_manifest(
        target,
        [target / name for name in artifacts],
        source="thesis_simulation",
        parameters={
            "run_date": run_date_text,
            "pricing_mode": pricing_mode,
            "initial_capital_usd": capital,
            "max_extreme_event_loss_pct": cap_pct,
        },
        manifest_name=MANIFEST_JSON,
    )
    manifest["rules_pre_registration_hash"] = rules_hash
    manifest["tool_version"] = __version__
    common.write_json_deterministic(manifest, target / MANIFEST_JSON)

    return {
        "out_dir": str(target),
        "trades": len(records),
        "candidates": len(candidates),
        "blocked_entries": int(portfolio_summary.get("blocked_entries", 0)),
        "summary": summary_frame,
        "portfolio_path": path,
        "portfolio_summary": portfolio_summary,
        "meta": meta,
        "artifacts": sorted(artifacts + [MANIFEST_JSON]),
    }


__all__ = [
    "MANIFEST_JSON",
    "META_JSON",
    "PNGS",
    "PORTFOLIO_CSV",
    "REPORT_MD",
    "SIMULATION_ARTIFACTS",
    "SUMMARY_CSV",
    "SUMMARY_COLUMNS",
    "TRADES_CSV",
    "TRADES_JSON",
    "SimulationError",
    "run_thesis_simulation",
]
