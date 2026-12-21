"""Deterministische Optionsbewertung mit QuantLib 1.44.1 (A39).

Kapselt ausschliesslich die QuantLib-Aufrufe fuer europaeische Optionen,
Greeks, IV-Inversion und Schock-Repricing. Die Annahmen (Bewertungsdatum,
Day-Count, Zins, Dividende, Multiplikator) sind explizit konfigurierbar.
Fehlt QuantLib oder ist die Version falsch, wird fail-closed mit einer klaren
Meldung abgebrochen.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

REQUIRED_QUANTLIB_VERSION = "1.44.1"
DEFAULT_DAY_COUNT = "Actual/365 (Fixed)"
PRICING_ENGINE = "quantlib_black_scholes_merton_analytic"
IV_MIN = 1e-4
IV_MAX = 5.0

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DAY_COUNTS = {
    "Actual/365 (Fixed)": "Actual365Fixed",
    "Actual/365": "Actual365Fixed",
    "Actual/360": "Actual360",
}


class PricingError(Exception):
    """Fail-closed Fehler der QuantLib-Bewertung (Exit-Code 1)."""

    exit_code = 1

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = str(message)
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


def _import_quantlib() -> Any:
    """Kapselt den QuantLib-Import, damit Tests den Fehlerfall simulieren koennen."""
    try:
        import QuantLib as ql  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001 - ImportError/OSError je nach Wheel
        raise PricingError(
            "QuantLib 1.44.1 is required for thesis pricing; install it with "
            "`pip install QuantLib==1.44.1`"
        ) from None
    version = str(getattr(ql, "__version__", ""))
    if version != REQUIRED_QUANTLIB_VERSION:
        raise PricingError(
            f"QuantLib {REQUIRED_QUANTLIB_VERSION} is required, found {version or 'unknown'}"
        )
    return ql


_quantlib_cache: tuple[Any, str] | None = None


def require_quantlib() -> Any:
    """Liefert das QuantLib-Modul oder bricht fail-closed ab."""
    global _quantlib_cache
    if _quantlib_cache is not None:
        return _quantlib_cache[0]
    ql = _import_quantlib()
    _quantlib_cache = (ql, REQUIRED_QUANTLIB_VERSION)
    return ql


def quantlib_version() -> str:
    """Version des geladenen QuantLib-Moduls (fail-closed ohne Installation)."""
    return str(getattr(require_quantlib(), "__version__", ""))


def _finite(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PricingError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise PricingError(f"{name} must be a finite number")
    return number


def _positive(value: Any, name: str) -> float:
    number = _finite(value, name)
    if number <= 0.0:
        raise PricingError(f"{name} must be > 0")
    return number


def _non_negative(value: Any, name: str) -> float:
    number = _finite(value, name)
    if number < 0.0:
        raise PricingError(f"{name} must be >= 0")
    return number


def _parse_iso_date(value: Any, name: str) -> date:
    text = str(value or "").strip()
    if not _ISO_DATE_RE.match(text):
        raise PricingError(f"{name} must be YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise PricingError(f"{name} must be a valid calendar date") from None


def _ql_date(ql: Any, value: date) -> Any:
    return ql.Date(value.day, value.month, value.year)


def normalize_option_type(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"call", "c", "ce"}:
        return "call"
    if text in {"put", "p", "pe"}:
        return "put"
    raise PricingError("option_type must be call or put")


@dataclass(frozen=True)
class MarketAssumptions:
    """Explizite Black-Scholes-Merton-Annahmen fuer QuantLib."""

    valuation_date: str
    risk_free_rate: float = 0.04
    dividend_yield: float = 0.0
    day_count: str = DEFAULT_DAY_COUNT
    multiplier: float = 100.0

    def validate(self) -> None:
        _parse_iso_date(self.valuation_date, "valuation_date")
        _finite(self.risk_free_rate, "risk_free_rate")
        _finite(self.dividend_yield, "dividend_yield")
        _positive(self.multiplier, "multiplier")
        if self.day_count not in _DAY_COUNTS:
            raise PricingError(
                "unsupported day_count; allowed: " + ", ".join(sorted(_DAY_COUNTS))
            )


@dataclass(frozen=True)
class OptionSpec:
    """Europaeische Plain-Vanilla-Option."""

    option_type: str
    strike: float
    expiry: str

    def validate(self) -> None:
        normalize_option_type(self.option_type)
        _positive(self.strike, "strike")
        _parse_iso_date(self.expiry, "expiry")


def _leg_field(leg: Any, name: str, default: Any = None) -> Any:
    if isinstance(leg, Mapping):
        if name in leg:
            return leg[name]
        return default
    return getattr(leg, name, default)


def _spec_from_leg(leg: Any) -> OptionSpec:
    option_type = _leg_field(leg, "option_type", _leg_field(leg, "call_put"))
    strike = _leg_field(leg, "strike")
    expiry = _leg_field(leg, "expiry", _leg_field(leg, "expiration"))
    spec = OptionSpec(option_type=normalize_option_type(option_type), strike=float(strike), expiry=str(expiry))
    spec.validate()
    return spec


def _time_to_expiry_years(ql: Any, assumptions: MarketAssumptions, expiry: str) -> float:
    val_date = _parse_iso_date(assumptions.valuation_date, "valuation_date")
    exp_date = _parse_iso_date(expiry, "expiry")
    if exp_date <= val_date:
        raise PricingError("expiry must be after valuation_date")
    day_counter = getattr(ql, _DAY_COUNTS[assumptions.day_count])()
    return float(
        day_counter.yearFraction(_ql_date(ql, val_date), _ql_date(ql, exp_date))
    )


def _build_process(
    ql: Any,
    assumptions: MarketAssumptions,
    spot: float,
    volatility: float,
) -> Any:
    val_date = _parse_iso_date(assumptions.valuation_date, "valuation_date")
    ql.Settings.instance().evaluationDate = _ql_date(ql, val_date)
    day_counter = getattr(ql, _DAY_COUNTS[assumptions.day_count])()
    calendar = ql.NullCalendar()
    spot_handle = ql.QuoteHandle(ql.SimpleQuote(float(spot)))
    risk_free = ql.YieldTermStructureHandle(
        ql.FlatForward(
            _ql_date(ql, val_date),
            float(assumptions.risk_free_rate),
            day_counter,
        )
    )
    dividend = ql.YieldTermStructureHandle(
        ql.FlatForward(
            _ql_date(ql, val_date),
            float(assumptions.dividend_yield),
            day_counter,
        )
    )
    volatility_handle = ql.BlackVolTermStructureHandle(
        ql.BlackConstantVol(
            _ql_date(ql, val_date),
            calendar,
            float(volatility),
            day_counter,
        )
    )
    return ql.BlackScholesMertonProcess(
        spot_handle, dividend, risk_free, volatility_handle
    )


def _build_option(ql: Any, spec: OptionSpec, assumptions: MarketAssumptions, process: Any) -> Any:
    payoff = ql.PlainVanillaPayoff(
        ql.Option.Call if normalize_option_type(spec.option_type) == "call" else ql.Option.Put,
        float(spec.strike),
    )
    expiry_date = _parse_iso_date(spec.expiry, "expiry")
    exercise = ql.EuropeanExercise(_ql_date(ql, expiry_date))
    option = ql.EuropeanOption(payoff, exercise)
    option.setPricingEngine(ql.AnalyticEuropeanEngine(process))
    return option


def _validated_inputs(
    spec: OptionSpec,
    spot: Any,
    volatility: Any,
    assumptions: MarketAssumptions,
) -> tuple[OptionSpec, float, float]:
    if not isinstance(assumptions, MarketAssumptions):
        raise PricingError("assumptions must be a MarketAssumptions instance")
    assumptions.validate()
    try:
        spec.validate()
    except PricingError:
        raise
    spot_value = _positive(spot, "spot")
    vol_value = _positive(volatility, "volatility")
    if vol_value <= 0.0:
        raise PricingError("volatility must be > 0")
    return spec, spot_value, vol_value


def price_option(
    spec: OptionSpec,
    spot: float,
    volatility: float,
    assumptions: MarketAssumptions,
) -> float:
    """Europaeischer Call/Put-Preis (pro Underlying-Einheit) via QuantLib."""
    ql = require_quantlib()
    spec, spot_value, vol_value = _validated_inputs(spec, spot, volatility, assumptions)
    _time_to_expiry_years(ql, assumptions, spec.expiry)
    process = _build_process(ql, assumptions, spot_value, vol_value)
    option = _build_option(ql, spec, assumptions, process)
    price = float(option.NPV())
    if not math.isfinite(price):
        raise PricingError("QuantLib returned a non-finite price")
    return price


def option_greeks(
    spec: OptionSpec,
    spot: float,
    volatility: float,
    assumptions: MarketAssumptions,
) -> dict[str, float]:
    """QuantLib-Greeks: delta, gamma, vega je 1.0 Vol, theta je Jahr, rho je 1.0 Zins."""
    ql = require_quantlib()
    spec, spot_value, vol_value = _validated_inputs(spec, spot, volatility, assumptions)
    t_years = _time_to_expiry_years(ql, assumptions, spec.expiry)
    process = _build_process(ql, assumptions, spot_value, vol_value)
    option = _build_option(ql, spec, assumptions, process)
    values = {
        "price": float(option.NPV()),
        "delta": float(option.delta()),
        "gamma": float(option.gamma()),
        "vega": float(option.vega()),
        "theta_per_year": float(option.theta()),
        "theta_per_day": float(option.theta()) / 365.0,
        "rho": float(option.rho()),
    }
    for key, value in values.items():
        if not math.isfinite(value):
            raise PricingError(f"QuantLib returned non-finite greek: {key}")
    result = {key: values[key] for key in sorted(values)}
    result["expiry_years"] = t_years
    return result


def implied_volatility(
    price: float,
    spec: OptionSpec,
    spot: float,
    assumptions: MarketAssumptions,
    *,
    accuracy: float = 1e-8,
    max_iterations: int = 200,
    min_vol: float = IV_MIN,
    max_vol: float = IV_MAX,
) -> float:
    """IV-Inversion via QuantLib; unloesbare Preise brechen fail-closed ab."""
    ql = require_quantlib()
    spec.validate()
    assumptions.validate()
    spot_value = _positive(spot, "spot")
    target = _finite(price, "price")
    if target < 0.0:
        raise PricingError("price must be >= 0")
    _time_to_expiry_years(ql, assumptions, spec.expiry)
    process = _build_process(ql, assumptions, spot_value, 0.20)
    option = _build_option(ql, spec, assumptions, process)
    try:
        iv = float(
            option.impliedVolatility(
                target,
                process,
                float(accuracy),
                int(max_iterations),
                float(min_vol),
                float(max_vol),
            )
        )
    except RuntimeError:
        raise PricingError("implied volatility could not be solved") from None
    if not math.isfinite(iv) or iv <= 0.0:
        raise PricingError("implied volatility could not be solved")
    return iv


def price_leg(
    leg: Any,
    spot: float,
    volatility: float,
    assumptions: MarketAssumptions,
) -> float:
    """Preis einer Options-Leg (pro Einheit, ohne Quantity/Multiplikator)."""
    spec = _spec_from_leg(leg)
    return price_option(spec, spot, volatility, assumptions)


def structure_value_usd(
    legs: Sequence[Any],
    spot: float,
    volatility: float | Mapping[int, float],
    assumptions: MarketAssumptions,
) -> float:
    """Signierter Positionswert (USD): Summe qty * Preis * Multiplikator."""
    if not isinstance(assumptions, MarketAssumptions):
        raise PricingError("assumptions must be a MarketAssumptions instance")
    assumptions.validate()
    spot_value = _positive(spot, "spot")
    if not legs:
        raise PricingError("structure must contain at least one leg")
    total = 0.0
    for index, leg in enumerate(legs):
        quantity = _finite(_leg_field(leg, "quantity", 1), "quantity")
        if quantity == 0.0:
            raise PricingError("leg quantity must be non-zero")
        if isinstance(volatility, Mapping):
            base_vol = volatility.get(index, volatility.get(str(index), _leg_field(leg, "iv", 0.30)))
        else:
            base_vol = _leg_field(leg, "iv", volatility) if _leg_field(leg, "iv") is not None else volatility
        leg_vol = _positive(base_vol, "volatility")
        price = price_leg(leg, spot_value, leg_vol, assumptions)
        total += quantity * price * float(assumptions.multiplier)
    if not math.isfinite(total):
        raise PricingError("non-finite structure value")
    return total


def structure_greeks(
    legs: Sequence[Any],
    spot: float,
    volatility: float | Mapping[int, float],
    assumptions: MarketAssumptions,
) -> dict[str, float]:
    """Aggregierte Greeks einer Multi-Leg-Struktur (quantity-gewichtet)."""
    assumptions.validate()
    if not legs:
        raise PricingError("structure must contain at least one leg")
    totals = {"price": 0.0, "delta": 0.0, "gamma": 0.0, "vega": 0.0, "theta_per_year": 0.0, "theta_per_day": 0.0, "rho": 0.0}
    for index, leg in enumerate(legs):
        quantity = _finite(_leg_field(leg, "quantity", 1), "quantity")
        if isinstance(volatility, Mapping):
            base_vol = volatility.get(index, volatility.get(str(index), _leg_field(leg, "iv", 0.30)))
        else:
            base_vol = _leg_field(leg, "iv", volatility) if _leg_field(leg, "iv") is not None else volatility
        greeks = option_greeks(_spec_from_leg(leg), float(spot), float(base_vol), assumptions)
        for key in totals:
            totals[key] += quantity * greeks[key]
    if not math.isfinite(totals["price"]):
        raise PricingError("non-finite structure greeks")
    return {key: totals[key] for key in sorted(totals)}


def reprice_structure_shock(
    legs: Sequence[Any],
    spot: float,
    volatility: float,
    assumptions: MarketAssumptions,
    *,
    spot_shock_pct: float = 0.0,
    iv_shock_pct: float = 0.0,
    iv_shock_abs: float = 0.0,
) -> dict[str, Any]:
    """Bewertet eine Struktur unter Spot- und IV-Schock mit QuantLib neu."""
    assumptions.validate()
    spot_value = _positive(spot, "spot")
    base_vol = _positive(volatility, "volatility")
    spot_pct = _finite(spot_shock_pct, "spot_shock_pct")
    iv_pct = _finite(iv_shock_pct, "iv_shock_pct")
    iv_abs = _finite(iv_shock_abs, "iv_shock_abs")
    shocked_spot = spot_value * (1.0 + spot_pct)
    if shocked_spot <= 0.0:
        raise PricingError("shocked spot must be > 0")
    shocked_vols: dict[int, float] = {}
    for index, leg in enumerate(legs):
        leg_iv = _leg_field(leg, "iv")
        leg_base_vol = _positive(leg_iv, "leg volatility") if leg_iv is not None else base_vol
        shocked_iv = leg_base_vol * (1.0 + iv_pct) + iv_abs
        shocked_vols[index] = max(IV_MIN, shocked_iv)
    base_value = structure_value_usd(legs, spot_value, base_vol, assumptions)
    shocked_value = structure_value_usd(legs, shocked_spot, shocked_vols, assumptions)
    return {
        "spot": spot_value,
        "volatility": base_vol,
        "spot_shock_pct": spot_pct,
        "iv_shock_pct": iv_pct,
        "iv_shock_abs": iv_abs,
        "shocked_spot": shocked_spot,
        "shocked_volatility": max(IV_MIN, base_vol * (1.0 + iv_pct) + iv_abs),
        "base_value_usd": base_value,
        "shocked_value_usd": shocked_value,
        "delta_value_usd": shocked_value - base_value,
        "engine": PRICING_ENGINE,
    }
