"""Stresstest, Positionsgroessen-Cap und Circuit Breaker (A39).

Bewertet Strukturen unter empirisch abgeleiteten Extrem-Spot-Bewegungen und
IV-Schocks mit QuantLib neu, berechnet den Maximalverlust je Kontrakt,
leitet ``allowed_contracts`` aus dem ``< 1 %``-Cap ab und fuehrt den
Portfolio-Pfad mit Drawdown-Zonen (Normal/Caution/Halt).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from vol_pipeline import stress_sizing
from vol_pipeline.pricing.quantlib_pricer import (
    PRICING_ENGINE,
    MarketAssumptions,
    PricingError,
    reprice_structure_shock,
)
from vol_pipeline.thesis_structures import (
    SHORT_STRESS_GATED_STRUCTURES,
    StructureError,
    ThesisStructure,
)

DEFAULT_IV_CRUSH_PCT = -0.50
DEFAULT_IV_SPIKE_PCT = 1.00


class StressError(Exception):
    """Fail-closed Fehler des Stresstests/Sizings."""

    exit_code = 1

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = str(message)
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


@dataclass(frozen=True)
class ExtremeMoveProfile:
    """Empirische Extrembewegungen je Ticker (Anteile, 0.08 = 8 %)."""

    ticker: str
    max_earnings_gap: float
    p99_gap: float
    p99_intraday_range: float
    extreme_move: float
    event_count: int
    sample_size: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "max_earnings_gap": self.max_earnings_gap,
            "p99_gap": self.p99_gap,
            "p99_intraday_range": self.p99_intraday_range,
            "extreme_move": self.extreme_move,
            "event_count": int(self.event_count),
            "sample_size": int(self.sample_size),
        }


@dataclass(frozen=True)
class Scenario:
    name: str
    spot_shock_pct: float
    iv_shock_pct: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "spot_shock_pct": self.spot_shock_pct,
            "iv_shock_pct": self.iv_shock_pct,
        }


@dataclass
class StressTestResult:
    structure_type: str
    strategy: str
    ticker: str
    pricing_mode: str
    pricing_source: str
    entry_fill_usd: float
    extreme_loss_per_contract_usd: float
    worst_scenario: str
    scenario_results: list[dict[str, Any]] = field(default_factory=list)
    terminal_min_pnl_usd: float = 0.0
    max_loss_method: str = "repricing_plus_terminal_intrinsic"
    unbounded_tail: bool = False
    engine: str = PRICING_ENGINE

    def to_dict(self) -> dict[str, Any]:
        return {
            "structure_type": self.structure_type,
            "strategy": self.strategy,
            "ticker": self.ticker,
            "pricing_mode": self.pricing_mode,
            "pricing_source": self.pricing_source,
            "entry_fill_usd": self.entry_fill_usd,
            "extreme_loss_per_contract_usd": self.extreme_loss_per_contract_usd,
            "worst_scenario": self.worst_scenario,
            "terminal_min_pnl_usd": self.terminal_min_pnl_usd,
            "max_loss_method": self.max_loss_method,
            "unbounded_tail": self.unbounded_tail,
            "engine": self.engine,
            "scenario_results": list(self.scenario_results),
        }


@dataclass
class StressGateResult:
    portfolio_usd: float
    cap_usd: float
    extreme_loss_per_contract_usd: float
    allowed_contracts: int
    max_loss_pct: float
    zone: str
    sizing_factor: float
    drawdown_pct: float
    breach: bool
    breach_reasons: list[str]
    blocked: bool
    exit_code: int
    requested_contracts: int | None = None
    formula: str = (
        "allowed_contracts = floor(portfolio_usd * max_extreme_event_loss_pct "
        "/ 100 / extreme_loss_per_contract)"
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "portfolio_usd": self.portfolio_usd,
            "cap_usd": self.cap_usd,
            "extreme_loss_per_contract_usd": self.extreme_loss_per_contract_usd,
            "allowed_contracts": int(self.allowed_contracts),
            "max_loss_pct": self.max_loss_pct,
            "zone": self.zone,
            "sizing_factor": self.sizing_factor,
            "drawdown_pct": self.drawdown_pct,
            "breach": bool(self.breach),
            "breach_reasons": list(self.breach_reasons),
            "blocked": bool(self.blocked),
            "exit_code": int(self.exit_code),
            "requested_contracts": self.requested_contracts,
            "formula": self.formula,
        }


def _finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StressError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise StressError(f"{name} must be a finite number")
    return number


def _normalize_ohlcv(ohlcv: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if not isinstance(ohlcv, pd.DataFrame) or ohlcv.empty:
        raise StressError("ohlcv must be a non-empty DataFrame", exit_code=10)
    frame = ohlcv.copy()
    if "ticker" in frame.columns:
        frame = frame[
            frame["ticker"].astype(str).str.strip().str.upper() == str(ticker).upper()
        ].copy()
    if frame.empty:
        raise StressError(f"ohlcv has no rows for ticker {ticker}", exit_code=10)
    date_column = "date" if "date" in frame.columns else "timestamp"
    if date_column not in frame.columns:
        raise StressError("ohlcv requires timestamp or date column", exit_code=11)
    if "date" not in frame.columns:
        frame["date"] = (
            pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
            .dt.strftime("%Y-%m-%d")
        )
    else:
        frame["date"] = frame["date"].astype(str).str.slice(0, 10)
    for column in ("open", "high", "low", "close"):
        if column not in frame.columns:
            if column == "open":
                frame["open"] = frame.get("close")
            else:
                raise StressError(f"ohlcv missing column: {column}", exit_code=11)
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["open", "high", "low", "close", "date"])
    frame = frame[frame["close"] > 0.0]
    if frame.empty:
        raise StressError("ohlcv has no valid numeric rows", exit_code=11)
    frame = frame.sort_values("date", kind="mergesort").drop_duplicates(
        "date", keep="last"
    )
    return frame.reset_index(drop=True)


def _event_effective_date(row: Mapping[str, Any], trading_dates: Sequence[str]) -> str | None:
    raw = row.get("timestamp", row.get("event_date", row.get("date")))
    if raw is None or (isinstance(raw, float) and math.isnan(float(raw))):
        return None
    text = str(raw).strip()
    date_text = text[:10]
    if len(date_text) != 10:
        return None
    session = str(row.get("session", "")).strip().lower()
    hour = 0
    try:
        if "T" in text:
            stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if stamp.tzinfo is not None:
                stamp = stamp.astimezone(timezone.utc)
            hour = stamp.hour
    except ValueError:
        hour = 0
    after_close = session == "after_market" or hour >= 20
    for trading_date in trading_dates:
        if after_close:
            if trading_date > date_text:
                return trading_date
        elif trading_date >= date_text:
            return trading_date
    return None


def extract_extreme_moves(
    ohlcv: pd.DataFrame,
    events: pd.DataFrame | None,
    ticker: str,
    *,
    percentile: float = 99.0,
) -> ExtremeMoveProfile:
    """Extrahiert groessten Earnings-Gap, p99-Gap und p99-Intraday-Range."""
    pct = _finite(percentile, "percentile")
    if not (0.0 < pct <= 100.0):
        raise StressError("percentile must be in (0, 100]")
    frame = _normalize_ohlcv(ohlcv, ticker)
    prev_close = frame["close"].shift(1)
    gap = (frame["open"] / prev_close - 1.0).abs()
    intraday = ((frame["high"] - frame["low"]) / prev_close).abs()
    gap_valid = gap.dropna()
    intraday_valid = intraday.dropna()
    if gap_valid.empty:
        raise StressError("not enough OHLCV rows for gap extraction", exit_code=11)
    p99_gap = float(np.percentile(gap_valid.to_numpy(dtype=float), pct))
    p99_intraday = float(
        np.percentile(intraday_valid.to_numpy(dtype=float), pct)
        if not intraday_valid.empty
        else p99_gap
    )

    trading_dates = frame["date"].tolist()
    event_gaps: list[float] = []
    event_count = 0
    if isinstance(events, pd.DataFrame) and not events.empty:
        ticker_events = events.copy()
        ticker_col = (
            "ticker" if "ticker" in ticker_events.columns else None
        )
        if ticker_col is not None:
            ticker_events = ticker_events[
                ticker_events[ticker_col].astype(str).str.strip().str.upper()
                == str(ticker).upper()
            ]
        gap_by_date = {
            str(date): float(value)
            for date, value in zip(frame["date"].tolist(), gap.tolist(), strict=False)
            if math.isfinite(float(value))
        }
        for _, event_row in ticker_events.iterrows():
            effective = _event_effective_date(event_row.to_dict(), trading_dates)
            if effective is None:
                continue
            event_count += 1
            if effective in gap_by_date:
                event_gaps.append(gap_by_date[effective])
    max_earnings_gap = max(event_gaps) if event_gaps else 0.0
    extreme_move = max(max_earnings_gap, p99_gap, p99_intraday)
    if not math.isfinite(extreme_move):
        raise StressError("could not derive finite extreme move", exit_code=11)
    return ExtremeMoveProfile(
        ticker=str(ticker).upper(),
        max_earnings_gap=max_earnings_gap,
        p99_gap=p99_gap,
        p99_intraday_range=p99_intraday,
        extreme_move=extreme_move,
        event_count=event_count,
        sample_size=int(len(frame)),
    )


def build_stress_scenarios(
    profile: ExtremeMoveProfile,
    *,
    iv_crush_pct: float = DEFAULT_IV_CRUSH_PCT,
    iv_spike_pct: float = DEFAULT_IV_SPIKE_PCT,
) -> list[Scenario]:
    """Erzeugt deterministische Spot-/IV-Schockszenarien aus dem Profil."""
    move = _finite(profile.extreme_move, "profile.extreme_move")
    crush = _finite(iv_crush_pct, "iv_crush_pct")
    spike = _finite(iv_spike_pct, "iv_spike_pct")
    if move < 0.0:
        raise StressError("profile.extreme_move must be >= 0")
    if crush > 0.0 or spike < 0.0:
        raise StressError("iv shock signs must be crush <= 0 and spike >= 0")
    specs = [
        ("spot_down_extreme", -move, 0.0),
        ("spot_up_extreme", move, 0.0),
        ("iv_crush", 0.0, crush),
        ("iv_spike", 0.0, spike),
        ("down_and_iv_spike", -move, spike),
        ("up_and_iv_spike", move, spike),
        ("down_and_iv_crush", -move, crush),
        ("up_and_iv_crush", move, crush),
    ]
    return [Scenario(name=name, spot_shock_pct=spot, iv_shock_pct=iv) for name, spot, iv in specs]


def _intrinsic(option_type: str, spot: float, strike: float) -> float:
    if option_type == "call":
        return max(0.0, spot - strike)
    return max(0.0, strike - spot)


def _terminal_value_usd(structure: ThesisStructure, spot: float) -> float:
    multiplier = float(structure.assumptions.multiplier)
    return sum(
        leg.quantity * _intrinsic(leg.option_type, spot, leg.strike) * multiplier
        for leg in structure.legs
    )


def stress_test_structure(
    structure: ThesisStructure,
    profile: ExtremeMoveProfile,
    *,
    iv_crush_pct: float = DEFAULT_IV_CRUSH_PCT,
    iv_spike_pct: float = DEFAULT_IV_SPIKE_PCT,
    scenarios: Sequence[Scenario] | None = None,
) -> StressTestResult:
    """QuantLib-Repricing + Terminal-Intrinsic unter Extrem-Spot/IV-Schocks."""
    if not isinstance(structure, ThesisStructure):
        raise StressError("structure must be a ThesisStructure")
    structure.validate()
    if profile.ticker != structure.ticker:
        raise StressError("profile ticker does not match structure ticker")
    scenario_list = (
        list(scenarios)
        if scenarios is not None
        else build_stress_scenarios(
            profile, iv_crush_pct=iv_crush_pct, iv_spike_pct=iv_spike_pct
        )
    )
    if not scenario_list:
        raise StressError("at least one stress scenario is required")
    scenario_results: list[dict[str, Any]] = []
    pnls: list[tuple[str, float]] = []
    terminal_pnls: list[tuple[str, float]] = []
    for scenario in scenario_list:
        try:
            repriced = reprice_structure_shock(
                structure.legs,
                structure.spot,
                structure.iv_entry,
                structure.assumptions,
                spot_shock_pct=scenario.spot_shock_pct,
                iv_shock_pct=scenario.iv_shock_pct,
            )
        except PricingError as exc:
            raise StressError(exc.public_message, exit_code=11) from None
        pnl = float(repriced["shocked_value_usd"]) - float(structure.entry_fill_usd)
        pnls.append((scenario.name, pnl))
        terminal_spot = float(repriced["shocked_spot"])
        terminal_value = _terminal_value_usd(structure, terminal_spot)
        terminal_pnl = terminal_value - float(structure.entry_fill_usd)
        terminal_pnls.append((f"terminal_{scenario.name}", terminal_pnl))
        scenario_results.append(
            {
                "name": scenario.name,
                "spot_shock_pct": scenario.spot_shock_pct,
                "iv_shock_pct": scenario.iv_shock_pct,
                "shocked_spot": terminal_spot,
                "shocked_volatility": float(repriced["shocked_volatility"]),
                "shocked_value_usd": float(repriced["shocked_value_usd"]),
                "pnl_usd": pnl,
                "terminal_value_usd": terminal_value,
                "terminal_pnl_usd": terminal_pnl,
            }
        )
    unbounded_tail = structure.structure_type in SHORT_STRESS_GATED_STRUCTURES
    if not unbounded_tail:
        # Definierte Risikostrukturen: Terminal-Extrema an Strike-/Randpunkten.
        strikes = sorted({leg.strike for leg in structure.legs})
        min_strike = strikes[0]
        max_strike = strikes[-1]
        grid = sorted(
            {
                max(strikes[0] * 0.01, 1e-6),
                min_strike * 0.5,
                *strikes,
                max_strike * 1.5,
                structure.spot,
            }
        )
        for spot_point in grid:
            terminal_pnls.append(
                (
                    f"terminal_intrinsic_{spot_point:.6f}",
                    _terminal_value_usd(structure, spot_point)
                    - float(structure.entry_fill_usd),
                )
            )
    valid_pnls = pnls + terminal_pnls
    worst_name, worst_pnl = min(valid_pnls, key=lambda item: (item[1], item[0]))
    extreme_loss = max(0.0, -float(worst_pnl))
    method = (
        "repricing_plus_shock_terminal_intrinsic"
        if unbounded_tail
        else "repricing_plus_defined_risk_terminal_intrinsic"
    )
    return StressTestResult(
        structure_type=structure.structure_type,
        strategy=structure.strategy,
        ticker=structure.ticker,
        pricing_mode=structure.pricing_mode,
        pricing_source=structure.pricing_source,
        entry_fill_usd=float(structure.entry_fill_usd),
        extreme_loss_per_contract_usd=extreme_loss,
        worst_scenario=worst_name,
        scenario_results=scenario_results,
        terminal_min_pnl_usd=min(value for _, value in terminal_pnls),
        max_loss_method=method,
        unbounded_tail=unbounded_tail,
    )


def evaluate_stress_gate(
    extreme_loss_per_contract_usd: float,
    *,
    portfolio_usd: float,
    max_extreme_event_loss_pct: float = 1.0,
    drawdown_pct: float = 0.0,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
    requested_contracts: int | None = None,
) -> StressGateResult:
    """Cap-Formel, Caution-Skalierung, Halt-Block und 1-Kontrakt-Breach."""
    loss = _finite(
        extreme_loss_per_contract_usd, "extreme_loss_per_contract_usd"
    )
    if loss <= 0.0:
        raise StressError("extreme_loss_per_contract_usd must be > 0")
    try:
        result = stress_sizing.compute_stress_sizing(
            portfolio_value_usd=portfolio_usd,
            loss_per_contract_usd=loss,
            max_extreme_event_loss_pct=max_extreme_event_loss_pct,
            drawdown_pct=drawdown_pct,
            requested_contracts=requested_contracts,
            caution_start_dd_pct=caution_start_dd_pct,
            halt_dd_pct=halt_dd_pct,
        )
    except (ValueError, TypeError) as exc:
        raise StressError(str(exc)) from None
    blocked = bool(result.breach) or result.allowed_contracts < 1
    exit_code = 20 if blocked or result.breach else 0
    return StressGateResult(
        portfolio_usd=float(portfolio_usd),
        cap_usd=float(result.cap_usd),
        extreme_loss_per_contract_usd=loss,
        allowed_contracts=int(result.allowed_contracts),
        max_loss_pct=float(result.max_loss_pct),
        zone=str(result.zone),
        sizing_factor=float(result.sizing_factor),
        drawdown_pct=float(drawdown_pct),
        breach=bool(result.breach),
        breach_reasons=list(result.breach_reasons),
        blocked=blocked,
        exit_code=exit_code,
        requested_contracts=requested_contracts,
    )


def gate_for_structure(
    structure: ThesisStructure,
    profile: ExtremeMoveProfile,
    *,
    portfolio_usd: float,
    max_extreme_event_loss_pct: float = 1.0,
    drawdown_pct: float = 0.0,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
    requested_contracts: int | None = None,
    iv_crush_pct: float = DEFAULT_IV_CRUSH_PCT,
    iv_spike_pct: float = DEFAULT_IV_SPIKE_PCT,
) -> tuple[StressTestResult, StressGateResult]:
    stress = stress_test_structure(
        structure,
        profile,
        iv_crush_pct=iv_crush_pct,
        iv_spike_pct=iv_spike_pct,
    )
    gate = evaluate_stress_gate(
        stress.extreme_loss_per_contract_usd,
        portfolio_usd=portfolio_usd,
        max_extreme_event_loss_pct=max_extreme_event_loss_pct,
        drawdown_pct=drawdown_pct,
        caution_start_dd_pct=caution_start_dd_pct,
        halt_dd_pct=halt_dd_pct,
        requested_contracts=requested_contracts,
    )
    return stress, gate


def assert_short_structure_allowed(gate: StressGateResult | Mapping[str, Any]) -> None:
    """Fail-closed Sperre fuer Short Straddle/Strangle ohne bestandenen Stress-Gate."""
    if isinstance(gate, StressGateResult):
        blocked = gate.blocked or gate.allowed_contracts < 1 or gate.breach
        reasons = gate.breach_reasons
    else:
        blocked = (
            bool(gate.get("blocked", False))
            or int(gate.get("allowed_contracts", 0) or 0) < 1
            or bool(gate.get("breach", False))
        )
        reasons = list(gate.get("breach_reasons", []))
    if blocked:
        detail = "|".join(str(item) for item in reasons) or "STRESS_CAP_BREACH"
        raise StressError(
            f"short structure blocked by stress gate: {detail}", exit_code=20
        )


def circuit_breaker_zone(
    drawdown_pct: float,
    *,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
) -> tuple[str, float]:
    """Liefert (Normal/Caution/Halt, sizing_factor) ueber A36-Grenzen."""
    try:
        zone, factor = stress_sizing.dd_zone(
            drawdown_pct,
            caution_start_dd_pct=caution_start_dd_pct,
            halt_dd_pct=halt_dd_pct,
        )
    except (ValueError, TypeError) as exc:
        raise StressError(str(exc)) from None
    return str(zone), float(factor)


PORTFOLIO_PATH_COLUMNS = (
    "date",
    "trade_id",
    "action",
    "phase",
    "sizing_factor",
    "drawdown_pct",
    "open_risk_pct",
    "capital_usd",
    "equity_usd",
    "pnl_usd",
    "contracts",
)


def simulate_portfolio_path(
    candidates: Sequence[Mapping[str, Any]],
    *,
    initial_capital_usd: float,
    max_extreme_event_loss_pct: float = 1.0,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Deterministischer Portfolio-Pfad mit Sizing, Drawdown und Halt-Block.

    Jeder Kandidat enthaelt: trade_id, entry_date, exit_date,
    extreme_loss_per_contract_usd, net_pnl_per_contract_usd.
    Die Sizing-Entscheidung faellt am Entry anhand des dann gueltigen
    Drawdowns; Halt blockiert neue Entries, Caution skaliert linear.
    """
    capital = _finite(initial_capital_usd, "initial_capital_usd")
    if capital <= 0.0:
        raise StressError("initial_capital_usd must be > 0")
    prepared: list[dict[str, Any]] = []
    for raw in candidates:
        if not isinstance(raw, Mapping):
            raise StressError("candidate must be a mapping")
        trade_id = str(raw.get("trade_id", "")).strip()
        if not trade_id:
            raise StressError("candidate requires trade_id")
        entry_date = str(raw.get("entry_date", ""))[:10]
        exit_date = str(raw.get("exit_date", ""))[:10]
        if len(entry_date) != 10 or len(exit_date) != 10 or exit_date < entry_date:
            raise StressError(f"invalid entry/exit date for {trade_id}")
        loss = _finite(
            raw.get("extreme_loss_per_contract_usd"),
            "extreme_loss_per_contract_usd",
        )
        pnl = _finite(
            raw.get("net_pnl_per_contract_usd"), "net_pnl_per_contract_usd"
        )
        if loss <= 0.0:
            raise StressError("extreme_loss_per_contract_usd must be > 0")
        prepared.append(
            {
                "trade_id": trade_id,
                "entry_date": entry_date,
                "exit_date": exit_date,
                "loss": loss,
                "pnl": pnl,
                "structure_type": str(raw.get("structure_type", "")),
                "strategy": str(raw.get("strategy", "")),
            }
        )
    prepared.sort(key=lambda item: (item["entry_date"], item["trade_id"]))
    events: list[tuple[str, int, str, dict[str, Any]]] = []
    for item in prepared:
        events.append((item["entry_date"], 1, item["trade_id"], {"kind": "entry", **item}))
        events.append((item["exit_date"], 0, item["trade_id"], {"kind": "exit", **item}))
    events.sort(key=lambda entry: (entry[0], entry[1], entry[2]))

    equity = capital
    peak = capital
    open_risk_usd = 0.0
    open_trades: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    log: list[dict[str, Any]] = []
    blocked_entries = 0
    entered_trades = 0
    max_drawdown_pct = 0.0

    for event_date, _order, _trade_id, payload in events:
        kind = payload["kind"]
        trade_id = payload["trade_id"]
        if kind == "entry":
            drawdown_pct = max(0.0, (peak - equity) / peak * 100.0)
            gate = evaluate_stress_gate(
                payload["loss"],
                portfolio_usd=equity,
                max_extreme_event_loss_pct=max_extreme_event_loss_pct,
                drawdown_pct=drawdown_pct,
                caution_start_dd_pct=caution_start_dd_pct,
                halt_dd_pct=halt_dd_pct,
            )
            allowed = gate.allowed_contracts
            if gate.blocked or allowed < 1:
                blocked_entries += 1
                log.append(
                    {
                        "trade_id": trade_id,
                        "entry_date": payload["entry_date"],
                        "exit_date": payload["exit_date"],
                        "action": "blocked",
                        "contracts": 0,
                        "phase": gate.zone,
                        "drawdown_pct": drawdown_pct,
                        "reasons": list(gate.breach_reasons),
                    }
                )
                rows.append(
                    {
                        "date": event_date,
                        "trade_id": trade_id,
                        "action": "entry_blocked",
                        "phase": gate.zone,
                        "sizing_factor": gate.sizing_factor,
                        "drawdown_pct": drawdown_pct,
                        "open_risk_pct": open_risk_usd / equity * 100.0,
                        "capital_usd": equity,
                        "equity_usd": equity,
                        "pnl_usd": 0.0,
                        "contracts": 0,
                    }
                )
                continue
            contracts = allowed
            trade_loss = contracts * payload["loss"]
            open_risk_usd += trade_loss
            open_trades[trade_id] = {
                **payload,
                "contracts": contracts,
                "phase": gate.zone,
                "sizing_factor": gate.sizing_factor,
                "entry_drawdown_pct": drawdown_pct,
                "entry_capital_usd": equity,
                "entry_open_risk_usd": open_risk_usd,
            }
            entered_trades += 1
            log.append(
                {
                    "trade_id": trade_id,
                    "entry_date": payload["entry_date"],
                    "exit_date": payload["exit_date"],
                    "action": "entered",
                    "contracts": contracts,
                    "phase": gate.zone,
                    "drawdown_pct": drawdown_pct,
                    "reasons": [],
                }
            )
            rows.append(
                {
                    "date": event_date,
                    "trade_id": trade_id,
                    "action": "entry",
                    "phase": gate.zone,
                    "sizing_factor": gate.sizing_factor,
                    "drawdown_pct": drawdown_pct,
                    "open_risk_pct": min(100.0, open_risk_usd / equity * 100.0),
                    "capital_usd": equity,
                    "equity_usd": equity,
                    "pnl_usd": 0.0,
                    "contracts": contracts,
                }
            )
        else:
            opened = open_trades.pop(trade_id, None)
            if opened is None:
                continue
            contracts = int(opened["contracts"])
            pnl_usd = contracts * opened["pnl"]
            open_risk_usd = max(
                0.0, open_risk_usd - contracts * opened["loss"]
            )
            equity_before = equity
            equity += pnl_usd
            peak = max(peak, equity)
            drawdown_pct = max(0.0, (peak - equity) / peak * 100.0)
            max_drawdown_pct = max(max_drawdown_pct, drawdown_pct)
            zone, factor = circuit_breaker_zone(
                drawdown_pct,
                caution_start_dd_pct=caution_start_dd_pct,
                halt_dd_pct=halt_dd_pct,
            )
            rows.append(
                {
                    "date": event_date,
                    "trade_id": trade_id,
                    "action": "exit",
                    "phase": zone,
                    "sizing_factor": factor,
                    "drawdown_pct": drawdown_pct,
                    "open_risk_pct": (
                        min(100.0, open_risk_usd / equity * 100.0)
                        if equity > 0.0
                        else 100.0
                    ),
                    "capital_usd": equity_before,
                    "equity_usd": equity,
                    "pnl_usd": pnl_usd,
                    "contracts": contracts,
                }
            )
            log.append(
                {
                    "trade_id": trade_id,
                    "entry_date": opened["entry_date"],
                    "exit_date": opened["exit_date"],
                    "action": "exited",
                    "contracts": contracts,
                    "pnl_usd": pnl_usd,
                    "phase_after": zone,
                    "drawdown_pct": drawdown_pct,
                }
            )

    if not rows:
        rows.append(
            {
                "date": "",
                "trade_id": "",
                "action": "no_trades",
                "phase": "Normal",
                "sizing_factor": 1.0,
                "drawdown_pct": 0.0,
                "open_risk_pct": 0.0,
                "capital_usd": capital,
                "equity_usd": capital,
                "pnl_usd": 0.0,
                "contracts": 0,
            }
        )
    path = pd.DataFrame(rows, columns=list(PORTFOLIO_PATH_COLUMNS))
    final_equity = float(equity)
    summary = {
        "initial_capital_usd": capital,
        "final_equity_usd": final_equity,
        "total_return_pct": (final_equity / capital - 1.0) * 100.0,
        "max_drawdown_pct": max_drawdown_pct,
        "entered_trades": entered_trades,
        "blocked_entries": blocked_entries,
        "decisions": log,
        "halt_blocked": any(
            entry.get("action") == "blocked" and entry.get("phase") == "Halt"
            for entry in log
        ),
    }
    return path, summary


__all__ = [
    "DEFAULT_IV_CRUSH_PCT",
    "DEFAULT_IV_SPIKE_PCT",
    "PORTFOLIO_PATH_COLUMNS",
    "ExtremeMoveProfile",
    "Scenario",
    "StressError",
    "StressGateResult",
    "StressTestResult",
    "assert_short_structure_allowed",
    "build_stress_scenarios",
    "circuit_breaker_zone",
    "evaluate_stress_gate",
    "extract_extreme_moves",
    "gate_for_structure",
    "simulate_portfolio_path",
    "stress_test_structure",
]
