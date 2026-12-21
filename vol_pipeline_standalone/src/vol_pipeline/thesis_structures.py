"""Struktur-Engine der Thesis-Simulation (A39).

Baut die erlaubten Optionsstrukturen aus der eingefrorenen Regel-Config
(S1: Long Straddle/Strangle/ Debit Vertical; S2: Credit Vertical, Iron Condor,
Short Straddle/Strangle). ``market_mid`` nutzt ausschliesslich marktliche
Quotes (Alpaca Indicative oder DoltHub-EOD) und kennzeichnet die Quelle;
``quantlib_theory`` nutzt QuantLib-Modellpreise und ist nie ein echter Fill.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import pandas as pd

from vol_pipeline import thesis_rules
from vol_pipeline.pricing.quantlib_pricer import (
    DEFAULT_DAY_COUNT,
    MarketAssumptions,
    OptionSpec,
    PricingError,
    implied_volatility,
    option_greeks,
    price_option,
    require_quantlib,
)

PRICING_MODES = ("market_mid", "quantlib_theory")
SHORT_STRESS_GATED_STRUCTURES = ("short_straddle", "short_strangle")
ALLOWED_STRUCTURES = {
    "S1": ("long_straddle", "long_strangle", "debit_vertical_spread"),
    "S2": (
        "credit_vertical_spread",
        "iron_condor",
        "short_straddle",
        "short_strangle",
    ),
    "S0": (),
}
_CONFIG_ALIASES = {
    "straddle": "long_straddle",
    "strangle": "long_strangle",
}


class StructureError(Exception):
    """Fail-closed Fehler der Struktur-Engine."""

    exit_code = 1

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = str(message)
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


@dataclass
class StructureLeg:
    option_type: str
    strike: float
    expiry: str
    quantity: int
    delta: float | None = None
    iv: float = 0.30
    bid: float | None = None
    ask: float | None = None
    mid: float = 0.0
    fill: float | None = None
    fees_usd: float = 0.0
    slippage_usd: float = 0.0
    slippage_pct: float = 0.0
    quote_source: str = ""
    leg_id: str = ""

    def validate(self) -> None:
        if self.option_type not in {"call", "put"}:
            raise StructureError("leg option_type must be call or put")
        for name in ("strike", "iv", "mid"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise StructureError(f"leg {name} must be a finite number")
        if self.strike <= 0.0:
            raise StructureError("leg strike must be > 0")
        if self.iv <= 0.0:
            raise StructureError("leg iv must be > 0")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int) or self.quantity == 0:
            raise StructureError("leg quantity must be a non-zero integer")


@dataclass
class StructureMark:
    date: str
    spot: float
    iv: float
    pricing_mode: str
    pricing_source: str
    value_mid_usd: float
    value_fill_usd: float
    fees_usd: float
    slippage_usd: float
    slippage_pct: float
    fill_is_theoretical: bool
    execution_warning: str
    legs: list[StructureLeg] = field(default_factory=list)

    def validate(self) -> None:
        if self.pricing_mode not in PRICING_MODES:
            raise StructureError("invalid pricing_mode")
        for name in (
            "spot",
            "iv",
            "value_mid_usd",
            "value_fill_usd",
            "fees_usd",
            "slippage_usd",
            "slippage_pct",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise StructureError(f"mark {name} must be finite")
        if not self.legs:
            raise StructureError("mark must contain legs")
        for leg in self.legs:
            leg.validate()


@dataclass
class ThesisStructure:
    structure_type: str
    strategy: str
    ticker: str
    valuation_date: str
    expiry: str
    spot: float
    pricing_mode: str
    pricing_source: str
    legs: list[StructureLeg]
    entry_mid_usd: float
    entry_fill_usd: float
    fees_usd: float
    slippage_usd: float
    slippage_pct: float
    fill_is_theoretical: bool
    feed_quality: str
    execution_warning: str
    assumptions: MarketAssumptions
    dte: int
    iv_entry: float
    contracts: int = 1

    @property
    def is_short_premium(self) -> bool:
        return self.entry_fill_usd < 0.0

    def validate(self) -> None:
        if self.pricing_mode not in PRICING_MODES:
            raise StructureError("invalid pricing_mode")
        if self.strategy not in ALLOWED_STRUCTURES:
            raise StructureError("invalid strategy")
        if self.structure_type not in ALLOWED_STRUCTURES[self.strategy]:
            raise StructureError(
                f"structure {self.structure_type} not allowed for {self.strategy}"
            )
        if not self.legs:
            raise StructureError("structure must contain legs")
        for leg in self.legs:
            leg.validate()
        if self.contracts < 1:
            raise StructureError("contracts must be >= 1")
        if self.pricing_mode == "quantlib_theory" and not self.fill_is_theoretical:
            raise StructureError("quantlib_theory fills must be marked theoretical")
        if self.pricing_mode == "market_mid":
            if self.pricing_source not in {
                "alpaca_indicative",
                "dolt_options",
                "market_iv_snapshot",
                "options_snapshot",
            }:
                raise StructureError(
                    "market_mid requires a market quote pricing_source"
                )

    def scaled(self, contracts: int) -> "ThesisStructure":
        if isinstance(contracts, bool) or not isinstance(contracts, int) or contracts < 1:
            raise StructureError("contracts must be a positive integer")
        result = copy.deepcopy(self)
        result.contracts = contracts
        result.legs = [
            replace(
                leg,
                quantity=leg.quantity * contracts,
                fees_usd=leg.fees_usd * contracts,
                slippage_usd=leg.slippage_usd * contracts,
            )
            for leg in self.legs
        ]
        result.entry_mid_usd = self.entry_mid_usd * contracts
        result.entry_fill_usd = self.entry_fill_usd * contracts
        result.fees_usd = self.fees_usd * contracts
        result.slippage_usd = self.slippage_usd * contracts
        return result


# --- Regel- und Config-Zugriff ------------------------------------------------


def resolve_rules(rules: Mapping[str, Any] | None) -> dict[str, Any]:
    if rules is None:
        try:
            return thesis_rules.load_rules_checked()
        except thesis_rules.RulesError as exc:
            raise StructureError(f"invalid rules: {exc.public_message}") from None
    if not isinstance(rules, Mapping):
        raise StructureError("rules must be a mapping")
    return dict(rules)


def strategy_config(rules: Mapping[str, Any], strategy: str) -> dict[str, Any]:
    strategies = rules.get("strategies") if isinstance(rules, Mapping) else None
    if not isinstance(strategies, Mapping) or not isinstance(strategies.get(strategy), Mapping):
        raise StructureError(f"rules missing strategies.{strategy}")
    return dict(strategies[strategy])


def normalize_structure_type(value: Any, strategy: str | None = None) -> str:
    text = str(value or "").strip().lower()
    text = _CONFIG_ALIASES.get(text, text)
    if strategy is not None:
        if strategy not in ALLOWED_STRUCTURES:
            raise StructureError(f"unknown strategy: {strategy}")
        if text not in ALLOWED_STRUCTURES[strategy]:
            raise StructureError(
                f"structure {text} not allowed for {strategy}"
            )
    elif not any(text in values for values in ALLOWED_STRUCTURES.values()):
        raise StructureError(f"unknown structure type: {text}")
    return text


def allowed_structure_types(
    rules: Mapping[str, Any] | None, strategy: str
) -> list[str]:
    resolved = resolve_rules(rules)
    config = strategy_config(resolved, strategy)
    configured = config.get("structure")
    if configured is None:
        return list(ALLOWED_STRUCTURES[strategy])
    if not isinstance(configured, list):
        raise StructureError("strategy structure must be a list")
    result: list[str] = []
    for item in configured:
        structure_type = normalize_structure_type(item, strategy)
        if structure_type not in result:
            result.append(structure_type)
    return result


def cost_config(rules: Mapping[str, Any] | None, strategy: str) -> dict[str, float]:
    resolved = resolve_rules(rules)
    config = strategy_config(resolved, strategy)
    costs = config.get("costs") if isinstance(config.get("costs"), Mapping) else {}
    defaults = {
        "commission_per_order_usd": 0.65 if strategy in {"S1", "S2"} else 0.0,
        "commission_per_leg_usd": 0.65 if strategy in {"S1", "S2"} else 0.0,
        "slippage_pct_of_mid": 0.01 if strategy in {"S1", "S2"} else 0.0,
    }
    result: dict[str, float] = {}
    for key, default in defaults.items():
        raw = costs.get(key, default)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(float(raw)):
            raise StructureError(f"invalid cost parameter: {key}")
        value = float(raw)
        if value < 0.0:
            raise StructureError(f"cost parameter must be >= 0: {key}")
        result[key] = value
    return result


def dte_bounds(rules: Mapping[str, Any] | None, strategy: str, variant: int = 0) -> tuple[int, int]:
    resolved = resolve_rules(rules)
    config = strategy_config(resolved, strategy)
    if strategy == "S1":
        dte = config.get("dte")
        if isinstance(dte, Mapping):
            low = int(dte.get("min", 21))
            high = int(dte.get("max", 45))
            return low, high
        return 21, 45
    if strategy == "S2":
        variants = config.get("dte_variants")
        if isinstance(variants, list) and variants:
            index = max(0, min(int(variant), len(variants) - 1))
            chosen = variants[index]
            if isinstance(chosen, Mapping):
                return int(chosen.get("min", 7)), int(chosen.get("max", 14))
        return 7, 14
    return 0, 0


def delta_targets(
    rules: Mapping[str, Any] | None, strategy: str, structure_type: str
) -> list[tuple[str, int, float]]:
    """Liefert (option_type, signed_quantity, target_abs_delta) je Leg."""
    resolved = resolve_rules(rules)
    config = strategy_config(resolved, strategy)
    s1_delta = (
        config.get("delta")
        if isinstance(config.get("delta"), Mapping)
        else {}
    )
    long_mid = 0.50
    strangle_target = 0.35
    if s1_delta:
        low = float(s1_delta.get("long_leg_min", 0.30))
        high = float(s1_delta.get("long_leg_max", 0.60))
        long_mid = (low + high) / 2.0
        s_low = float(s1_delta.get("strangle_leg_min", 0.30))
        s_high = float(s1_delta.get("strangle_leg_max", 0.40))
        strangle_target = (s_low + s_high) / 2.0
    if structure_type == "long_straddle":
        return [("call", 1, long_mid), ("put", 1, long_mid)]
    if structure_type == "long_strangle":
        return [("call", 1, strangle_target), ("put", 1, strangle_target)]
    if structure_type == "debit_vertical_spread":
        short_target = max(0.05, long_mid - 0.20)
        return [("call", 1, long_mid), ("call", -1, short_target)]
    if structure_type == "credit_vertical_spread":
        return [("put", -1, 0.30), ("put", 1, 0.15)]
    if structure_type == "iron_condor":
        return [
            ("put", -1, 0.20),
            ("put", 1, 0.10),
            ("call", -1, 0.20),
            ("call", 1, 0.10),
        ]
    if structure_type == "short_straddle":
        return [("call", -1, 0.50), ("put", -1, 0.50)]
    if structure_type == "short_strangle":
        return [("call", -1, 0.35), ("put", -1, 0.35)]
    raise StructureError(f"unknown structure type: {structure_type}")


# --- Quote-Normalisierung -----------------------------------------------------


def _finite_float(value: Any) -> float:
    if value is None or isinstance(value, bool):
        return math.nan
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def _normalize_quotes(quotes: pd.DataFrame, ticker: str, valuation_date: str) -> pd.DataFrame:
    if not isinstance(quotes, pd.DataFrame) or quotes.empty:
        raise StructureError("market_mid requires non-empty option quotes", exit_code=11)
    frame = quotes.copy()
    rename: dict[str, str] = {}
    if "act_symbol" in frame.columns and "ticker" not in frame.columns:
        rename["act_symbol"] = "ticker"
    if "expiration" in frame.columns and "expiry" not in frame.columns:
        rename["expiration"] = "expiry"
    if "call_put" in frame.columns and "option_type" not in frame.columns:
        rename["call_put"] = "option_type"
    if "vol" in frame.columns and "iv" not in frame.columns:
        rename["vol"] = "iv"
    if rename:
        frame = frame.rename(columns=rename)
    if "date" not in frame.columns and "as_of" in frame.columns:
        frame["date"] = frame["as_of"]
    required = {"option_type", "strike", "expiry"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise StructureError(
            "option quotes missing columns: " + ", ".join(missing), exit_code=11
        )
    frame["option_type"] = frame["option_type"].map(
        lambda value: str(value).strip().lower()
    )
    frame = frame[frame["option_type"].isin(["call", "put"])].copy()
    if "ticker" in frame.columns:
        frame = frame[
            frame["ticker"].astype(str).str.strip().str.upper() == str(ticker).upper()
        ].copy()
    if "date" in frame.columns:
        frame["date"] = frame["date"].astype(str).str.slice(0, 10)
        dated = frame[frame["date"] == str(valuation_date)]
        if not dated.empty:
            frame = dated
        else:
            raise StructureError(
                f"no option quotes for date {valuation_date}", exit_code=10
            )
    frame["expiry"] = frame["expiry"].astype(str).str.slice(0, 10)
    for column in ("strike", "bid", "ask", "iv", "delta"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if "source" not in frame.columns:
        raise StructureError("option quotes missing source column", exit_code=11)
    frame["source"] = frame["source"].astype(str).str.strip().str.lower()
    if frame["source"].eq("").any() or frame["source"].eq("nan").any():
        raise StructureError("option quotes contain empty source", exit_code=11)
    return frame.reset_index(drop=True)


def normalize_pricing_source(source: Any) -> str:
    text = str(source or "").strip().lower()
    if "alpaca" in text or text == "indicative":
        return "alpaca_indicative"
    if "dolt" in text:
        return "dolt_options"
    if "snapshot" in text:
        return "market_iv_snapshot"
    if "quantlib" in text or "theory" in text:
        return "quantlib_theory"
    raise StructureError(f"unsupported quote source: {source!r}", exit_code=11)


def _source_warning(pricing_source: str) -> tuple[str, str]:
    if pricing_source == "alpaca_indicative":
        return (
            "indicative_not_opra",
            "Alpaca Indicative (kein OPRA), 15-Minuten-Verzoegerung, "
            "Mid-Fill nicht garantiert; erste 30 Handelsminuten weite Spreads",
        )
    if pricing_source == "dolt_options":
        return (
            "eod_not_intraday",
            "DoltHub-Options-EOD (kein Intraday/OI/Volumen), "
            "Mid-Fill nicht garantiert; erste 30 Handelsminuten nicht abgedeckt",
        )
    if pricing_source == "quantlib_theory":
        return (
            "theoretical_model",
            "QuantLib-Modellpreis (QuantLib 1.44.1), kein echter ausfuehrbarer Fill",
        )
    return (
        "snapshot_quote",
        "Options-Snapshot; Mid-Fill nicht garantiert",
    )


def _calc_dte(valuation_date: str, expiry: str) -> int:
    try:
        start = pd.Timestamp(valuation_date)
        end = pd.Timestamp(expiry)
    except (ValueError, TypeError):
        raise StructureError("invalid valuation_date or expiry") from None
    days = int((end.normalize() - start.normalize()).days)
    if days <= 0:
        raise StructureError("expiry must be after valuation_date")
    return days


def _select_expiry(
    frame: pd.DataFrame,
    *,
    valuation_date: str,
    strategy: str,
    rules: dict[str, Any],
    expiry: str | None,
    dte_variant: int,
) -> tuple[str, int]:
    expiries = sorted({str(value) for value in frame["expiry"].tolist()})
    if not expiries:
        raise StructureError("option quotes contain no expiries", exit_code=11)
    if expiry is not None:
        chosen = str(expiry)[:10]
        if chosen not in expiries:
            raise StructureError(
                f"requested expiry {chosen} not found in option quotes",
                exit_code=10,
            )
        dte = _calc_dte(valuation_date, chosen)
        if rules:
            low, high = dte_bounds(rules, strategy, variant=dte_variant)
            if not (low <= dte <= high):
                raise StructureError(
                    f"expiry DTE {dte} outside configured range {low}-{high}",
                    exit_code=11,
                )
        return chosen, dte
    if strategy == "S2":
        variants = strategy_config(rules, strategy).get("dte_variants")
        bounds: list[tuple[int, int]] = []
        if isinstance(variants, list) and variants:
            for item in variants:
                if isinstance(item, Mapping):
                    bounds.append((int(item.get("min", 7)), int(item.get("max", 14))))
        if not bounds:
            bounds = [dte_bounds(rules, strategy, variant=dte_variant)]
    else:
        bounds = [dte_bounds(rules, strategy, variant=dte_variant)]
    candidates: list[tuple[float, int, str]] = []
    for candidate in expiries:
        try:
            dte = _calc_dte(valuation_date, candidate)
        except StructureError:
            continue
        for low, high in bounds:
            if low <= dte <= high:
                candidates.append((abs(dte - (low + high) / 2.0), dte, candidate))
    if not candidates:
        raise StructureError(
            f"no expiry within configured DTE range for {strategy}",
            exit_code=10,
        )
    candidates.sort()
    _, dte, chosen = candidates[0]
    return chosen, dte


def _row_iv(row: Mapping[str, Any], assumptions: MarketAssumptions, spot: float) -> float:
    iv = _finite_float(row.get("iv"))
    if math.isfinite(iv) and iv > 0.0:
        return iv
    mid_bid = _finite_float(row.get("bid"))
    mid_ask = _finite_float(row.get("ask"))
    if math.isfinite(mid_bid) and math.isfinite(mid_ask) and mid_ask >= 0.0 and mid_bid >= 0.0:
        mid = (mid_bid + mid_ask) / 2.0
        if mid > 0.0:
            spec = OptionSpec(
                option_type=str(row.get("option_type")),
                strike=float(row.get("strike")),
                expiry=str(row.get("expiry")),
            )
            try:
                return implied_volatility(mid, spec, spot, assumptions)
            except PricingError as exc:
                raise StructureError(exc.public_message, exit_code=11) from None
    raise StructureError("quote missing usable IV", exit_code=11)


def _row_delta(row: Mapping[str, Any], assumptions: MarketAssumptions, spot: float) -> float:
    delta = _finite_float(row.get("delta"))
    if math.isfinite(delta):
        return delta
    iv = _row_iv(row, assumptions, spot)
    spec = OptionSpec(
        option_type=str(row.get("option_type")),
        strike=float(row.get("strike")),
        expiry=str(row.get("expiry")),
    )
    try:
        return float(option_greeks(spec, spot, iv, assumptions)["delta"])
    except PricingError as exc:
        raise StructureError(exc.public_message, exit_code=11) from None


def _select_leg_quote(
    frame: pd.DataFrame,
    *,
    option_type: str,
    target_delta: float,
    expiry: str,
    spot: float,
    assumptions: MarketAssumptions,
    used_strikes: set[float] | None = None,
    strike_min: float | None = None,
    strike_max: float | None = None,
    strike_equal: float | None = None,
) -> Mapping[str, Any]:
    subset = frame[
        (frame["option_type"] == option_type) & (frame["expiry"] == expiry)
    ].copy()
    if strike_equal is not None:
        subset = subset[(subset["strike"] - strike_equal).abs() < 1e-9]
    if strike_min is not None:
        subset = subset[subset["strike"] > strike_min + 1e-9]
    if strike_max is not None:
        subset = subset[subset["strike"] < strike_max - 1e-9]
    subset = subset[subset["strike"].map(lambda value: math.isfinite(float(value)))]
    if subset.empty:
        raise StructureError(
            f"no quote for {option_type} expiry {expiry}", exit_code=10
        )
    if target_delta >= 0.4999 and strike_equal is None and strike_min is None and strike_max is None:
        # ATM: Strike nahe Spot, deterministisch ueber Strike sortiert.
        subset["_distance"] = (subset["strike"] - spot).abs()
        subset = subset.sort_values(["_distance", "strike", "source"], kind="mergesort")
        return subset.iloc[0].to_dict()
    scored: list[tuple[float, float, int]] = []
    for index, row in subset.iterrows():
        delta = _row_delta(row.to_dict(), assumptions, spot)
        score = abs(abs(delta) - target_delta)
        scored.append((score, float(row["strike"]), int(index)))
    scored.sort()
    for _score, _strike, index in scored:
        row = subset.loc[index].to_dict()
        if used_strikes is not None and float(row["strike"]) in used_strikes:
            continue
        return row
    raise StructureError("no suitable quote for leg selection", exit_code=10)


def _fill_price(
    mid: float,
    bid: float | None,
    ask: float | None,
    quantity: int,
    slippage_pct: float,
    *,
    side: str,
) -> float:
    if side == "entry":
        if quantity > 0:
            base = ask if ask is not None and math.isfinite(ask) else mid
            return max(base, mid * (1.0 + slippage_pct))
        base = bid if bid is not None and math.isfinite(bid) else mid
        return min(base, mid * (1.0 - slippage_pct))
    if quantity > 0:
        base = bid if bid is not None and math.isfinite(bid) else mid
        return min(base, mid * (1.0 - slippage_pct))
    base = ask if ask is not None and math.isfinite(ask) else mid
    return max(base, mid * (1.0 + slippage_pct))


# --- Strukturaufbau -----------------------------------------------------------


def _validate_assumptions_compat(
    assumptions: MarketAssumptions,
    valuation_date: str,
) -> MarketAssumptions:
    if not isinstance(assumptions, MarketAssumptions):
        raise StructureError("assumptions must be MarketAssumptions")
    try:
        assumptions.validate()
    except PricingError as exc:
        raise StructureError(exc.public_message) from None
    if assumptions.valuation_date != str(valuation_date):
        raise StructureError(
            "assumptions.valuation_date must match valuation_date"
        )
    return assumptions


def _gate_is_blocked(stress_gate: Any) -> tuple[bool, str]:
    if stress_gate is None:
        return True, "STRESS_GATE_MISSING"
    if isinstance(stress_gate, Mapping):
        allowed = int(stress_gate.get("allowed_contracts", 0) or 0)
        breach = bool(stress_gate.get("breach", False))
        blocked = bool(stress_gate.get("blocked", False))
        reasons = list(stress_gate.get("breach_reasons", []))
        if blocked:
            return True, "STRESS_GATE_BLOCKED"
        if allowed < 1 or breach:
            return True, "|".join(str(item) for item in reasons) or "SINGLE_CONTRACT_EXCEEDS_CAP"
        return False, ""
    allowed = int(getattr(stress_gate, "allowed_contracts", 0) or 0)
    breach = bool(getattr(stress_gate, "breach", False))
    blocked = bool(getattr(stress_gate, "blocked", False))
    if blocked or allowed < 1 or breach:
        reasons = list(getattr(stress_gate, "breach_reasons", []) or [])
        return True, "|".join(str(item) for item in reasons) or "SINGLE_CONTRACT_EXCEEDS_CAP"
    return False, ""


def build_structure(
    structure_type: str,
    *,
    strategy: str,
    ticker: str,
    valuation_date: str,
    spot: float,
    rules: Mapping[str, Any] | None = None,
    expiry: str | None = None,
    quotes: pd.DataFrame | None = None,
    pricing_mode: str = "market_mid",
    iv: float | None = None,
    assumptions: MarketAssumptions | None = None,
    risk_free_rate: float = 0.04,
    dividend_yield: float = 0.0,
    day_count: str = DEFAULT_DAY_COUNT,
    dte_variant: int = 0,
    stress_gate: Any = None,
    for_stress_test: bool = False,
) -> ThesisStructure:
    """Baut eine erlaubte Struktur (1 Struktur-Einheit) deterministisch."""
    resolved_rules = resolve_rules(rules)
    structure_type = normalize_structure_type(structure_type, strategy)
    if strategy not in ALLOWED_STRUCTURES:
        raise StructureError(f"unknown strategy: {strategy}")
    configured = allowed_structure_types(resolved_rules, strategy)
    if structure_type not in configured:
        raise StructureError(
            f"structure {structure_type} is disabled by rules for {strategy}"
        )
    if pricing_mode not in PRICING_MODES:
        raise StructureError(f"invalid pricing_mode: {pricing_mode}")
    if structure_type in SHORT_STRESS_GATED_STRUCTURES and not for_stress_test:
        blocked, reason = _gate_is_blocked(stress_gate)
        if blocked:
            raise StructureError(
                f"short structure {structure_type} blocked by stress gate: {reason}",
                exit_code=20,
            )
    spot_value = _finite_float(spot)
    if not math.isfinite(spot_value) or spot_value <= 0.0:
        raise StructureError("spot must be a finite number > 0")
    if assumptions is None:
        assumptions = MarketAssumptions(
            valuation_date=str(valuation_date),
            risk_free_rate=float(risk_free_rate),
            dividend_yield=float(dividend_yield),
            day_count=str(day_count),
        )
    assumptions = _validate_assumptions_compat(assumptions, str(valuation_date))
    costs = cost_config(resolved_rules, strategy)
    legs_plan = delta_targets(resolved_rules, strategy, structure_type)

    if pricing_mode == "market_mid":
        if quotes is None:
            raise StructureError(
                "market_mid requires option quotes; quantlib_theory must be explicit",
                exit_code=10,
            )
        frame = _normalize_quotes(quotes, ticker, str(valuation_date))
        chosen_expiry, dte = _select_expiry(
            frame,
            valuation_date=str(valuation_date),
            strategy=strategy,
            rules=resolved_rules,
            expiry=expiry,
            dte_variant=dte_variant,
        )
        # QuantLib wird fuer Delta-Fallback bei Quotes ohne Greeks benoetigt.
        require_quantlib()
        leg_rows: list[Mapping[str, Any]] = []
        used_strikes: set[float] = set()
        if structure_type in {"long_straddle", "short_straddle"}:
            calls = frame[
                (frame["option_type"] == "call") & (frame["expiry"] == chosen_expiry)
            ]
            puts = frame[
                (frame["option_type"] == "put") & (frame["expiry"] == chosen_expiry)
            ]
            common = sorted(
                set(calls["strike"].dropna().tolist()) & set(puts["strike"].dropna().tolist()),
                key=lambda value: (abs(float(value) - spot_value), float(value)),
            )
            if not common:
                raise StructureError("straddle requires matching call/put strike", exit_code=10)
            atm_strike = float(common[0])
            for option_type, _qty, target in legs_plan:
                leg_rows.append(
                    _select_leg_quote(
                        frame,
                        option_type=option_type,
                        target_delta=target,
                        expiry=chosen_expiry,
                        spot=spot_value,
                        assumptions=assumptions,
                        strike_equal=atm_strike,
                    )
                )
        else:
            previous: dict[str, float] = {}
            for option_type, _qty, target in legs_plan:
                lower_bound = None
                upper_bound = None
                if structure_type == "debit_vertical_spread":
                    if option_type == "call" and "call" in previous and target < 0.45:
                        lower_bound = previous["call"]
                elif structure_type == "credit_vertical_spread":
                    if option_type == "put" and "put" in previous:
                        upper_bound = previous["put"] if target < 0.25 else None
                        if target < 0.25:
                            # long put wing must be below short put strike
                            pass
                elif structure_type == "iron_condor":
                    if option_type == "put" and target < 0.15 and "put" in previous:
                        upper_bound = previous["put"]
                    if option_type == "call" and target < 0.15 and "call" in previous:
                        lower_bound = previous["call"]
                row = _select_leg_quote(
                    frame,
                    option_type=option_type,
                    target_delta=target,
                    expiry=chosen_expiry,
                    spot=spot_value,
                    assumptions=assumptions,
                    used_strikes=used_strikes,
                    strike_min=lower_bound if option_type == "call" else None,
                    strike_max=upper_bound if option_type == "put" else None,
                )
                leg_rows.append(row)
                used_strikes.add(float(row["strike"]))
                previous[option_type] = float(row["strike"])
            # Strukturelle Strike-Ordnung fail-closed pruefen.
            _assert_strike_order(structure_type, legs_plan, leg_rows)
        build_market = True
    else:
        if expiry is None:
            raise StructureError("quantlib_theory requires expiry", exit_code=1)
        chosen_expiry = str(expiry)[:10]
        dte = _calc_dte(str(valuation_date), chosen_expiry)
        if resolved_rules:
            low, high = dte_bounds(resolved_rules, strategy, variant=dte_variant)
            if not (low <= dte <= high):
                raise StructureError(
                    f"expiry DTE {dte} outside configured range {low}-{high}",
                    exit_code=11,
                )
        require_quantlib()
        key_fragment = {
            "long_straddle": ["long_call", "long_put"],
            "long_strangle": ["long_call", "long_put"],
            "debit_vertical_spread": ["long_call", "short_call"],
            "credit_vertical_spread": ["short_put", "long_put"],
            "iron_condor": ["short_put", "long_put", "short_call", "long_call"],
            "short_straddle": ["short_call", "short_put"],
            "short_strangle": ["short_call", "short_put"],
        }[structure_type]
        leg_rows = []
        for index, (option_type, quantity, target_delta) in enumerate(legs_plan):
            otm_shift = max(0.0, 0.5 - target_delta)
            if option_type == "call":
                target_strike = spot_value * (1.0 + otm_shift * 0.40)
            else:
                target_strike = spot_value * (1.0 - otm_shift * 0.40)
            if abs(target_delta - 0.5) < 1e-6:
                target_strike = spot_value
            strike = round(target_strike, 2)
            if quantity < 0:
                strike = max(strike, 0.01)
            if structure_type in {"credit_vertical_spread"} and index == 0:
                strike = round(spot_value * 0.95, 2)
            if structure_type == "credit_vertical_spread" and index == 1:
                strike = round(spot_value * 0.90, 2)
            if structure_type == "iron_condor":
                strike = round(
                    spot_value
                    * {
                        0: 0.95,
                        1: 0.90,
                        2: 1.05,
                        3: 1.10,
                    }[index],
                    2,
                )
            if structure_type == "debit_vertical_spread":
                strike = round(spot_value * (1.0 if index == 0 else 1.05), 2)
            leg_iv = _finite_float(iv)
            if not math.isfinite(leg_iv) or leg_iv <= 0.0:
                raise StructureError("quantlib_theory requires positive iv")
            leg_rows.append(
                {
                    "option_type": option_type,
                    "strike": strike,
                    "expiry": chosen_expiry,
                    "iv": leg_iv,
                    "delta": None,
                    "bid": math.nan,
                    "ask": math.nan,
                    "source": "quantlib_theory",
                    "_key": key_fragment[index],
                }
            )
        build_market = False

    legs: list[StructureLeg] = []
    for index, ((option_type, quantity, _target), row) in enumerate(
        zip(legs_plan, leg_rows, strict=True)
    ):
        strike = float(row["strike"])
        expiry_text = str(row.get("expiry", chosen_expiry))[:10]
        leg_iv = _row_iv(row, assumptions, spot_value) if build_market else float(row.get("iv", iv))
        if not math.isfinite(leg_iv) or leg_iv <= 0.0:
            raise StructureError("leg iv must be > 0")
        spec = OptionSpec(option_type=option_type, strike=strike, expiry=expiry_text)
        delta_value = None
        if build_market:
            delta_value = _row_delta(row, assumptions, spot_value)
            bid = _finite_float(row.get("bid"))
            ask = _finite_float(row.get("ask"))
            if not (math.isfinite(bid) and math.isfinite(ask)) or bid < 0.0 or ask < 0.0:
                raise StructureError("market_mid requires finite bid/ask", exit_code=11)
            if ask + 1e-12 < bid:
                raise StructureError("market_mid quote with ask < bid", exit_code=11)
            mid = (bid + ask) / 2.0
            if mid < 0.0:
                raise StructureError("market_mid quote with negative mid", exit_code=11)
            bid_opt: float | None = bid
            ask_opt: float | None = ask
            source = normalize_pricing_source(row.get("source"))
            if source == "quantlib_theory":
                raise StructureError(
                    "market_mid must not use quantlib_theory quotes", exit_code=11
                )
        else:
            try:
                mid = price_option(spec, spot_value, leg_iv, assumptions)
                greeks = option_greeks(spec, spot_value, leg_iv, assumptions)
            except PricingError as exc:
                raise StructureError(exc.public_message, exit_code=11) from None
            delta_value = float(greeks["delta"])
            bid_opt = None
            ask_opt = None
            source = "quantlib_theory"
        fill = _fill_price(
            mid, bid_opt, ask_opt, quantity, costs["slippage_pct_of_mid"], side="entry"
        )
        slippage_leg = abs(fill - mid) * float(assumptions.multiplier) * abs(quantity)
        legs.append(
            StructureLeg(
                leg_id=f"L{index + 1}",
                option_type=option_type,
                strike=strike,
                expiry=expiry_text,
                quantity=quantity,
                delta=delta_value,
                iv=leg_iv,
                bid=bid_opt,
                ask=ask_opt,
                mid=mid,
                fill=fill,
                slippage_usd=slippage_leg,
                quote_source=source,
            )
        )

    leg_count = len(legs)
    per_order = costs["commission_per_order_usd"]
    per_leg = costs["commission_per_leg_usd"]
    total_fees = per_order + per_leg * leg_count
    for leg in legs:
        leg.fees_usd = per_leg + per_order / leg_count

    multiplier = float(assumptions.multiplier)
    entry_mid = sum(leg.quantity * leg.mid * multiplier for leg in legs)
    entry_fill = sum(leg.quantity * float(leg.fill) * multiplier for leg in legs)
    slippage_usd = sum(leg.slippage_usd for leg in legs)
    gross_mid = sum(abs(leg.mid) * multiplier * abs(leg.quantity) for leg in legs)
    slippage_pct = slippage_usd / gross_mid if gross_mid > 0.0 else 0.0
    for leg in legs:
        leg.slippage_pct = (
            leg.slippage_usd / (abs(leg.mid) * multiplier * abs(leg.quantity))
            if leg.mid > 0.0 and leg.quantity != 0
            else 0.0
        )

    if build_market:
        pricing_source = normalize_pricing_source(leg_rows[0].get("source"))
        feed_quality, execution_warning = _source_warning(pricing_source)
        fill_is_theoretical = False
    else:
        pricing_source = "quantlib_theory"
        feed_quality, execution_warning = _source_warning(pricing_source)
        fill_is_theoretical = True

    weighted_iv = (
        sum(abs(leg.quantity) * leg.iv for leg in legs)
        / sum(abs(leg.quantity) for leg in legs)
    )
    structure = ThesisStructure(
        structure_type=structure_type,
        strategy=strategy,
        ticker=str(ticker).strip().upper(),
        valuation_date=str(valuation_date),
        expiry=chosen_expiry,
        spot=spot_value,
        pricing_mode=pricing_mode,
        pricing_source=pricing_source,
        legs=legs,
        entry_mid_usd=entry_mid,
        entry_fill_usd=entry_fill,
        fees_usd=total_fees,
        slippage_usd=slippage_usd,
        slippage_pct=slippage_pct,
        fill_is_theoretical=fill_is_theoretical,
        feed_quality=feed_quality,
        execution_warning=execution_warning,
        assumptions=assumptions,
        dte=dte,
        iv_entry=weighted_iv,
    )
    structure.validate()
    return structure


def _assert_strike_order(
    structure_type: str,
    legs_plan: Sequence[tuple[str, int, float]],
    leg_rows: Sequence[Mapping[str, Any]],
) -> None:
    strikes = [float(row["strike"]) for row in leg_rows]
    if structure_type == "debit_vertical_spread":
        long_k, short_k = strikes
        if short_k <= long_k:
            raise StructureError(
                "debit vertical requires short strike above long strike",
                exit_code=11,
            )
    elif structure_type == "credit_vertical_spread":
        short_k, long_k = strikes
        if long_k >= short_k:
            raise StructureError(
                "credit put spread requires long strike below short strike",
                exit_code=11,
            )
    elif structure_type == "iron_condor":
        short_put, long_put, short_call, long_call = strikes
        if not (long_put < short_put < short_call < long_call):
            raise StructureError(
                "iron condor requires long_put < short_put < short_call < long_call",
                exit_code=11,
            )


def structure_to_dict(structure: ThesisStructure) -> dict[str, Any]:
    """Serialisiert Struktur-Metadaten ohne Annahmen-Callable-Objekte."""
    return {
        "structure_type": structure.structure_type,
        "strategy": structure.strategy,
        "ticker": structure.ticker,
        "valuation_date": structure.valuation_date,
        "expiry": structure.expiry,
        "spot": structure.spot,
        "pricing_mode": structure.pricing_mode,
        "pricing_source": structure.pricing_source,
        "entry_mid_usd": structure.entry_mid_usd,
        "entry_fill_usd": structure.entry_fill_usd,
        "fees_usd": structure.fees_usd,
        "slippage_usd": structure.slippage_usd,
        "slippage_pct": structure.slippage_pct,
        "fill_is_theoretical": structure.fill_is_theoretical,
        "feed_quality": structure.feed_quality,
        "execution_warning": structure.execution_warning,
        "dte": structure.dte,
        "iv_entry": structure.iv_entry,
        "contracts": structure.contracts,
        "legs": [
            {
                "leg_id": leg.leg_id,
                "option_type": leg.option_type,
                "strike": leg.strike,
                "expiry": leg.expiry,
                "quantity": leg.quantity,
                "delta": leg.delta,
                "iv": leg.iv,
                "bid": leg.bid,
                "ask": leg.ask,
                "mid": leg.mid,
                "fill": leg.fill,
                "fees_usd": leg.fees_usd,
                "slippage_usd": leg.slippage_usd,
                "slippage_pct": leg.slippage_pct,
                "quote_source": leg.quote_source,
            }
            for leg in structure.legs
        ],
    }


# --- Exit-Bewertung -----------------------------------------------------------


def mark_structure(
    structure: ThesisStructure,
    *,
    valuation_date: str,
    spot: float,
    iv: float,
    quotes: pd.DataFrame | None = None,
    rules: Mapping[str, Any] | None = None,
    pricing_mode: str | None = None,
    assumptions: MarketAssumptions | None = None,
) -> StructureMark:
    """Bewertet eine bestehende Struktur am Exit-Datum (marktlich oder Theorie)."""
    if pricing_mode is None:
        pricing_mode = "market_mid" if quotes is not None else "quantlib_theory"
    if pricing_mode not in PRICING_MODES:
        raise StructureError("invalid pricing_mode")
    spot_value = _finite_float(spot)
    if not math.isfinite(spot_value) or spot_value <= 0.0:
        raise StructureError("spot must be > 0")
    iv_value = _finite_float(iv)
    if not math.isfinite(iv_value) or iv_value <= 0.0:
        raise StructureError("iv must be > 0")
    resolved_rules = resolve_rules(rules)
    costs = cost_config(resolved_rules, structure.strategy)
    base_assumptions = assumptions or replace(
        structure.assumptions, valuation_date=str(valuation_date)
    )
    if base_assumptions.valuation_date != str(valuation_date):
        base_assumptions = replace(
            base_assumptions, valuation_date=str(valuation_date)
        )
    frame: pd.DataFrame | None = None
    if pricing_mode == "market_mid":
        if quotes is None:
            raise StructureError("market_mid exit requires quotes", exit_code=10)
        frame = _normalize_quotes(quotes, structure.ticker, str(valuation_date))
    legs: list[StructureLeg] = []
    sources: list[str] = []
    for leg in structure.legs:
        spec = OptionSpec(leg.option_type, leg.strike, leg.expiry)
        row: Mapping[str, Any] | None = None
        if frame is not None:
            subset = frame[
                (frame["option_type"] == leg.option_type)
                & (frame["expiry"] == leg.expiry)
                & ((frame["strike"] - leg.strike).abs() < 1e-9)
            ]
            if not subset.empty:
                subset = subset.sort_values(
                    ["source", "bid", "ask"], kind="mergesort"
                )
                row = subset.iloc[0].to_dict()
        if row is not None and frame is not None:
            leg_iv = _row_iv(row, base_assumptions, spot_value)
            delta_value = _row_delta(row, base_assumptions, spot_value)
            bid = _finite_float(row.get("bid"))
            ask = _finite_float(row.get("ask"))
            if not (math.isfinite(bid) and math.isfinite(ask)) or bid < 0.0 or ask < 0.0:
                raise StructureError("market_mid exit requires finite bid/ask", exit_code=11)
            if ask + 1e-12 < bid:
                raise StructureError("market_mid exit quote with ask < bid", exit_code=11)
            mid = (bid + ask) / 2.0
            source = normalize_pricing_source(row.get("source"))
            if source == "quantlib_theory":
                raise StructureError("market_mid exit must not use theory quote")
            fill = _fill_price(
                mid, bid, ask, leg.quantity, costs["slippage_pct_of_mid"], side="exit"
            )
            bid_opt: float | None = bid
            ask_opt: float | None = ask
        else:
            leg_iv = iv_value
            try:
                price = price_option(spec, spot_value, leg_iv, base_assumptions)
                greeks = option_greeks(spec, spot_value, leg_iv, base_assumptions)
            except PricingError as exc:
                raise StructureError(exc.public_message, exit_code=11) from None
            mid = price
            delta_value = float(greeks["delta"])
            source = "quantlib_theory"
            bid_opt = None
            ask_opt = None
            fill = _fill_price(
                mid,
                None,
                None,
                leg.quantity,
                costs["slippage_pct_of_mid"],
                side="exit",
            )
        multiplier = float(base_assumptions.multiplier)
        slippage_leg = abs(fill - mid) * multiplier * abs(leg.quantity)
        legs.append(
            StructureLeg(
                leg_id=leg.leg_id,
                option_type=leg.option_type,
                strike=leg.strike,
                expiry=leg.expiry,
                quantity=leg.quantity,
                delta=delta_value,
                iv=leg_iv,
                bid=bid_opt,
                ask=ask_opt,
                mid=mid,
                fill=fill,
                slippage_usd=slippage_leg,
                slippage_pct=(
                    abs(fill - mid) / mid if mid > 0.0 else 0.0
                ),
                quote_source=source,
            )
        )
        sources.append(source)
    leg_count = len(legs)
    total_fees = costs["commission_per_order_usd"] + costs["commission_per_leg_usd"] * leg_count
    for leg in legs:
        leg.fees_usd = (
            costs["commission_per_leg_usd"]
            + costs["commission_per_order_usd"] / leg_count
        )
    value_mid = sum(leg.quantity * leg.mid * float(base_assumptions.multiplier) for leg in legs)
    value_fill = sum(
        leg.quantity * float(leg.fill) * float(base_assumptions.multiplier) for leg in legs
    )
    slippage_usd = sum(leg.slippage_usd for leg in legs)
    gross_mid = sum(
        abs(leg.mid) * float(base_assumptions.multiplier) * abs(leg.quantity)
        for leg in legs
    )
    slippage_pct = slippage_usd / gross_mid if gross_mid > 0.0 else 0.0
    all_market = all(source != "quantlib_theory" for source in sources)
    if all_market:
        pricing_source = normalize_pricing_source(sources[0])
        feed_quality, execution_warning = _source_warning(pricing_source)
    else:
        pricing_source = "quantlib_theory"
        feed_quality, execution_warning = _source_warning(pricing_source)
    mark = StructureMark(
        date=str(valuation_date),
        spot=spot_value,
        iv=iv_value,
        pricing_mode="market_mid" if all_market else "quantlib_theory",
        pricing_source=pricing_source,
        value_mid_usd=value_mid,
        value_fill_usd=value_fill,
        fees_usd=total_fees,
        slippage_usd=slippage_usd,
        slippage_pct=slippage_pct,
        fill_is_theoretical=not all_market,
        execution_warning=execution_warning,
        legs=legs,
    )
    mark.validate()
    return mark


__all__ = [
    "ALLOWED_STRUCTURES",
    "PRICING_MODES",
    "SHORT_STRESS_GATED_STRUCTURES",
    "StructureError",
    "StructureLeg",
    "StructureMark",
    "ThesisStructure",
    "allowed_structure_types",
    "build_structure",
    "cost_config",
    "delta_targets",
    "dte_bounds",
    "mark_structure",
    "normalize_pricing_source",
    "normalize_structure_type",
    "resolve_rules",
    "strategy_config",
    "structure_to_dict",
]
