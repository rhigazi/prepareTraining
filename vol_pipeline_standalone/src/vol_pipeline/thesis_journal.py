"""Trade-Journal, Schema-Validierung und Exit-Regeln (A39).

Der Journal-Vertrag folgt Smolinski (Identitaet, Profit Mechanism, Signal
Overlay, Structure Overlay, Sequenzieller Zustand). Jeder Trade traegt
Pflichtfelder, Legs inklusive Gebuehren/Slippage je Leg, Exit-Grund und
Preis-/Exit-Historie. Die Validierung ist fail-closed.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from vol_pipeline import config_guard, thesis_rules
from vol_pipeline.thesis_structures import resolve_rules, strategy_config

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
DEFAULT_JOURNAL_SCHEMA_PATH = CONFIG_DIR / "thesis_journal.schema.json"

EXIT_REASONS = (
    "iv_time_stop",
    "underlying_stop",
    "target",
    "time_exit",
    "earnings_exit",
    "risk_halt",
)
PORTFOLIO_PHASES = ("Normal", "Caution", "Halt")
EVIDENCE_TAGS = ("exploration", "confirmation")
PROFIT_MECHANISMS = (
    "pre_earnings_iv_ramp",
    "post_earnings_iv_crush",
    "baseline",
)
EXIT_STOP_JSON_FIELDS = ("legs", "price_history")

TRADE_COLUMNS = (
    "trade_id",
    "ticker",
    "earnings_date",
    "strategy",
    "pricing_mode",
    "pricing_source",
    "split",
    "evidence_tag",
    "regime_tag",
    "feed_quality",
    "execution_warning",
    "profit_mechanism",
    "hypothesis",
    "signal_timestamp",
    "dte",
    "iv_rank",
    "iv_percentile",
    "iv_source",
    "expected_move",
    "underlying_status",
    "structure_type",
    "legs",
    "entry_mid",
    "entry_fill",
    "exit_mid",
    "exit_fill",
    "fees_usd",
    "entry_fees_usd",
    "exit_fees_usd",
    "slippage_usd",
    "slippage_pct",
    "entry_slippage_usd",
    "exit_slippage_usd",
    "fill_is_theoretical",
    "portfolio_phase",
    "drawdown_pct",
    "open_risk_pct",
    "capital_usd",
    "exit_reason",
    "realized_net_pnl_usd",
    "gross_pnl_usd",
    "entry_date",
    "exit_date",
    "holding_trading_days",
    "contracts",
    "exit_pricing_source",
    "price_history",
    "entry_iv",
    "exit_iv",
    "risk_per_contract_usd",
)

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class JournalError(Exception):
    """Fail-closed Fehler des Journals (Exit-Code 11)."""

    exit_code = 11

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = str(message)
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


@dataclass(frozen=True)
class ExitPolicy:
    iv_time_stop_min_days: int = 3
    iv_time_stop_max_days: int = 5
    min_ramp_pct: float = 0.0
    underlying_stop_enabled: bool = True
    underlying_stop_atr_multiple: float = 1.5
    profit_target_pct_of_credit: float = 50.0
    dte_exit_max: int = 5
    before_next_earnings: bool = True
    max_holding_days: int | None = None

    @classmethod
    def from_rules(
        cls, rules: Mapping[str, Any] | None, strategy: str
    ) -> "ExitPolicy":
        resolved = resolve_rules(rules)
        config = strategy_config(resolved, strategy)
        if strategy == "S1":
            stop = config.get("iv_time_stop") if isinstance(config.get("iv_time_stop"), Mapping) else {}
            underlying = config.get("underlying_stop") if isinstance(config.get("underlying_stop"), Mapping) else {}
            exit_window = config.get("exit_window") if isinstance(config.get("exit_window"), Mapping) else {}
            latest_exit = exit_window.get("latest_offset", -1)
            max_holding = None
            try:
                entry_window = config.get("entry_window")
                if not isinstance(entry_window, Mapping):
                    entry_window = {}
                # S1 darf vom fruehesten Entry (T-14) bis zum spaetesten Exit (T-1)
                # gehalten werden. Die Differenz end_offset - latest_offset war
                # negativ und lieferte max_holding_days=1, womit IV-Zeit-Stopp
                # (Tag 3-5) und Exit-Fenster nie erreicht wurden.
                entry_start = entry_window.get("start_offset")
                if isinstance(entry_start, (int, float)) and isinstance(
                    latest_exit, (int, float)
                ):
                    max_holding = max(1, int(latest_exit - entry_start))
            except (AttributeError, TypeError, ValueError):
                max_holding = None
            return cls(
                iv_time_stop_min_days=int(stop.get("after_trading_days_min", 3)),
                iv_time_stop_max_days=int(stop.get("after_trading_days_max", 5)),
                min_ramp_pct=float(stop.get("min_ramp_pct", 0.0)),
                underlying_stop_enabled=bool(underlying.get("enabled", True)),
                underlying_stop_atr_multiple=float(underlying.get("atr_multiple", 1.5)),
                profit_target_pct_of_credit=0.0,
                dte_exit_max=0,
                before_next_earnings=False,
                max_holding_days=max_holding,
            )
        if strategy == "S2":
            target = config.get("profit_target_pct_of_credit")
            target_min = (
                float(target.get("min", 50.0))
                if isinstance(target, Mapping)
                else 50.0
            )
            underlying = config.get("underlying_stop") if isinstance(config.get("underlying_stop"), Mapping) else {}
            exit_cfg = config.get("exit") if isinstance(config.get("exit"), Mapping) else {}
            return cls(
                iv_time_stop_min_days=9999,
                iv_time_stop_max_days=9999,
                min_ramp_pct=0.0,
                underlying_stop_enabled=bool(underlying.get("enabled", True)),
                underlying_stop_atr_multiple=float(underlying.get("atr_multiple", 1.5)),
                profit_target_pct_of_credit=target_min,
                dte_exit_max=int(exit_cfg.get("dte_exit_max", 5)),
                before_next_earnings=bool(exit_cfg.get("before_next_earnings", True)),
            )
        return cls(before_next_earnings=False, dte_exit_max=0)


def evidence_tag_for_split(split: str) -> str:
    text = str(split or "").strip().lower()
    if text == "explore":
        return "exploration"
    if text in {"validation", "test"}:
        return "confirmation"
    raise JournalError(f"split {split!r} is not journal-eligible")


def profit_mechanism_for_strategy(strategy: str) -> str:
    if strategy == "S1":
        return "pre_earnings_iv_ramp"
    if strategy == "S2":
        return "post_earnings_iv_crush"
    if strategy == "S0":
        return "baseline"
    raise JournalError(f"unknown strategy: {strategy}")


def hypothesis_for_strategy(strategy: str) -> str:
    if strategy == "S1":
        return "Pre-Earnings-IV-Ramp: IV steigt vor dem Earnings-Event an."
    if strategy == "S2":
        return "Post-Earnings-IV-Crush: ueberhoehte Event-IV faellt nach dem Event."
    if strategy == "S0":
        return "Baseline ohne Options-Edge."
    raise JournalError(f"unknown strategy: {strategy}")


def _state_value(state: Mapping[str, Any], name: str, default: Any = None) -> Any:
    if isinstance(state, Mapping):
        return state.get(name, default)
    return getattr(state, name, default)


def _finite_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def evaluate_exit(
    state: Mapping[str, Any],
    *,
    strategy: str,
    policy: ExitPolicy | None = None,
    rules: Mapping[str, Any] | None = None,
) -> str | None:
    """Wertet die strukturierten Exit-Regeln deterministisch aus.

    Reihenfolge: risk_halt, iv_time_stop (S1, sofort unabhaengig vom P&L),
    underlying_stop, target, earnings_exit, time_exit.
    """
    if policy is None:
        policy = ExitPolicy.from_rules(rules, strategy)
    phase = str(_state_value(state, "portfolio_phase", "Normal") or "Normal")
    if phase == "Halt":
        return "risk_halt"

    holding = _state_value(state, "holding_trading_days", 0)
    try:
        holding_days = int(holding)
    except (TypeError, ValueError):
        holding_days = 0
    iv_change = _finite_or_none(_state_value(state, "iv_change_pct"))
    if strategy == "S1" and iv_change is not None:
        if (
            policy.iv_time_stop_min_days
            <= holding_days
            <= policy.iv_time_stop_max_days
            and iv_change <= policy.min_ramp_pct
        ):
            return "iv_time_stop"

    if policy.underlying_stop_enabled:
        stop_flag = bool(_state_value(state, "underlying_stop_hit", False))
        if stop_flag:
            return "underlying_stop"
        move_usd = _finite_or_none(_state_value(state, "underlying_move_usd"))
        atr = _finite_or_none(_state_value(state, "atr"))
        if move_usd is not None and atr is not None and atr > 0.0:
            if abs(move_usd) >= policy.underlying_stop_atr_multiple * atr - 1e-12:
                return "underlying_stop"
        move_pct = _finite_or_none(_state_value(state, "underlying_change_pct"))
        stop_pct = _finite_or_none(_state_value(state, "underlying_stop_pct"))
        if move_pct is not None and stop_pct is not None and stop_pct > 0.0:
            if abs(move_pct) >= stop_pct - 1e-12:
                return "underlying_stop"

    pnl_pct_credit = _finite_or_none(_state_value(state, "pnl_pct_of_credit"))
    target = _finite_or_none(_state_value(state, "profit_target_pct"))
    if target is None:
        target = policy.profit_target_pct_of_credit
    if (
        strategy == "S2"
        and pnl_pct_credit is not None
        and target is not None
        and target > 0.0
        and pnl_pct_credit >= target - 1e-12
    ):
        return "target"
    if (
        strategy != "S2"
        and pnl_pct_credit is not None
        and target is not None
        and target > 0.0
        and pnl_pct_credit >= target - 1e-12
    ):
        return "target"

    if policy.before_next_earnings:
        days_to_next = _state_value(state, "days_to_next_earnings")
        if bool(_state_value(state, "at_next_earnings", False)):
            return "earnings_exit"
        if days_to_next is not None and not isinstance(days_to_next, bool):
            try:
                if int(days_to_next) <= 0:
                    return "earnings_exit"
            except (TypeError, ValueError):
                pass

    if bool(_state_value(state, "exit_window_reached", False)):
        return "time_exit"
    dte = _finite_or_none(_state_value(state, "dte"))
    if strategy == "S2" and dte is not None and dte <= policy.dte_exit_max:
        return "time_exit"
    if policy.max_holding_days is not None and holding_days >= policy.max_holding_days:
        return "time_exit"
    return None


def load_journal_schema(path: Path | None = None) -> dict[str, Any]:
    schema_path = Path(path) if path is not None else DEFAULT_JOURNAL_SCHEMA_PATH
    try:
        schema = config_guard.load_schema(schema_path)
    except config_guard.ConfigError as exc:
        raise JournalError(f"journal schema invalid: {exc}") from None
    if not isinstance(schema, dict):
        raise JournalError("journal schema must be an object")
    return schema


def _parse_json_field(record: Mapping[str, Any], name: str) -> Any:
    value = record.get(name)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise JournalError(f"{name} must not be empty")
        try:
            return json.loads(text)
        except ValueError:
            raise JournalError(f"{name} is not valid JSON") from None
    return value


def normalize_trade_record(record: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise JournalError("trade record must be an object")
    normalized = dict(record)
    for field_name in EXIT_STOP_JSON_FIELDS:
        if field_name in normalized:
            normalized[field_name] = _parse_json_field(normalized, field_name)
    return normalized


def validate_trade_record_errors(
    record: Mapping[str, Any],
    *,
    schema: Mapping[str, Any] | None = None,
) -> list[str]:
    """Sammelt alle Vertragsverletzungen (leere Liste = gueltig)."""
    errors: list[str] = []
    if not isinstance(record, Mapping):
        return ["trade record must be an object"]
    try:
        normalized = normalize_trade_record(record)
    except JournalError as exc:
        return [exc.public_message]
    resolved_schema = schema if schema is not None else load_journal_schema()
    try:
        validator = Draft202012Validator(resolved_schema)
    except SchemaError:
        return ["journal schema is invalid"]
    for error in validator.iter_errors(normalized):
        path = ".".join(str(part) for part in error.absolute_path) or "$"
        errors.append(f"schema:{path}: {error.message}")
    legs = normalized.get("legs")
    if isinstance(legs, list):
        for index, leg in enumerate(legs):
            if not isinstance(leg, Mapping):
                errors.append(f"legs.{index}: must be an object")
                continue
            if not isinstance(leg.get("quantity"), int) or isinstance(leg.get("quantity"), bool) or leg.get("quantity") == 0:
                errors.append(f"legs.{index}.quantity: must be a non-zero integer")
            for cost_field in ("fees_usd", "slippage_usd", "slippage_pct"):
                value = _finite_or_none(leg.get(cost_field))
                if value is None or value < 0.0:
                    errors.append(f"legs.{index}.{cost_field}: must be finite and >= 0")
    fees = _finite_or_none(normalized.get("fees_usd"))
    if fees is not None and isinstance(legs, list) and legs:
        leg_fees = sum(
            float(leg.get("fees_usd", 0.0))
            for leg in legs
            if isinstance(leg, Mapping) and _finite_or_none(leg.get("fees_usd")) is not None
        )
        if abs(leg_fees - fees) > 1e-6:
            errors.append("fees_usd: must equal sum of leg fees_usd")
    entry_fees = _finite_or_none(normalized.get("entry_fees_usd"))
    exit_fees = _finite_or_none(normalized.get("exit_fees_usd"))
    if None not in (entry_fees, exit_fees, fees):
        if abs(float(entry_fees) + float(exit_fees) - float(fees)) > 1e-6:
            errors.append("fees_usd: must equal entry_fees_usd + exit_fees_usd")
    slippage = _finite_or_none(normalized.get("slippage_usd"))
    entry_slippage = _finite_or_none(normalized.get("entry_slippage_usd"))
    exit_slippage = _finite_or_none(normalized.get("exit_slippage_usd"))
    if None not in (slippage, entry_slippage, exit_slippage):
        if abs(float(entry_slippage) + float(exit_slippage) - float(slippage)) > 1e-6:
            errors.append("slippage_usd: must equal entry + exit slippage")
    gross = _finite_or_none(normalized.get("gross_pnl_usd"))
    net = _finite_or_none(normalized.get("realized_net_pnl_usd"))
    if None not in (gross, net, fees):
        if abs(float(net) - (float(gross) - float(fees))) > 1e-6:
            errors.append("realized_net_pnl_usd: must equal gross_pnl_usd - fees_usd")
    if normalized.get("pricing_mode") == "quantlib_theory" and normalized.get("fill_is_theoretical") is not True:
        errors.append("fill_is_theoretical: quantlib_theory must be marked theoretical")
    if normalized.get("strategy") == "S0" and normalized.get("profit_mechanism") != "baseline":
        errors.append("profit_mechanism: S0 must be baseline")
    if normalized.get("strategy") == "S1" and normalized.get("profit_mechanism") != "pre_earnings_iv_ramp":
        errors.append("profit_mechanism: S1 must be pre_earnings_iv_ramp")
    if normalized.get("strategy") == "S2" and normalized.get("profit_mechanism") != "post_earnings_iv_crush":
        errors.append("profit_mechanism: S2 must be post_earnings_iv_crush")
    entry_date = str(normalized.get("entry_date", ""))
    exit_date = str(normalized.get("exit_date", ""))
    earnings_date = str(normalized.get("earnings_date", ""))
    for name, value in (
        ("entry_date", entry_date),
        ("exit_date", exit_date),
        ("earnings_date", earnings_date),
    ):
        if not _ISO_DATE_RE.match(value):
            errors.append(f"{name}: must be YYYY-MM-DD")
    if _ISO_DATE_RE.match(entry_date) and _ISO_DATE_RE.match(exit_date):
        if exit_date < entry_date:
            errors.append("exit_date: must be >= entry_date")
    return sorted(set(errors))


def validate_trade_record(
    record: Mapping[str, Any],
    *,
    schema: Mapping[str, Any] | None = None,
) -> None:
    errors = validate_trade_record_errors(record, schema=schema)
    if errors:
        raise JournalError("invalid trade journal record: " + "; ".join(errors))


def validate_trade_records(
    records: Sequence[Mapping[str, Any]],
    *,
    schema: Mapping[str, Any] | None = None,
    require_non_empty: bool = False,
) -> None:
    if not isinstance(records, Sequence) or isinstance(records, (str, bytes)):
        raise JournalError("trade records must be a sequence")
    if require_non_empty and len(records) == 0:
        raise JournalError("trade journal must contain at least one trade")
    resolved_schema = schema if schema is not None else load_journal_schema()
    seen_ids: set[str] = set()
    for index, record in enumerate(records):
        try:
            validate_trade_record(record, schema=resolved_schema)
        except JournalError as exc:
            raise JournalError(f"row {index}: {exc.public_message}") from None
        trade_id = str(record.get("trade_id", ""))
        if trade_id in seen_ids:
            raise JournalError(f"row {index}: duplicate trade_id {trade_id}")
        seen_ids.add(trade_id)


def _json_dumps_canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def serialize_record_for_csv(record: Mapping[str, Any]) -> dict[str, Any]:
    """Serialisiert JSON-Felder kanonisch fuer die CSV-Ausgabe."""
    normalized = normalize_trade_record(record)
    result = dict(normalized)
    for field_name in EXIT_STOP_JSON_FIELDS:
        result[field_name] = _json_dumps_canonical(result.get(field_name))
    for column in TRADE_COLUMNS:
        result.setdefault(column, None)
    return {column: result.get(column) for column in TRADE_COLUMNS}


def trade_record_to_json(record: Mapping[str, Any]) -> dict[str, Any]:
    """Kanonische JSON-Repraesentation (Legs/History als Listen)."""
    normalized = normalize_trade_record(record)
    return {column: normalized.get(column) for column in TRADE_COLUMNS}


def write_journal_csv(records: Sequence[Mapping[str, Any]], path: Path) -> int:
    """Schreibt validiertes Journal deterministisch als CSV."""
    validate_trade_records(records)
    import csv

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(TRADE_COLUMNS))
        for record in records:
            serialized = serialize_record_for_csv(record)
            from vol_pipeline.sources.common import format_csv_value

            writer.writerow(
                [format_csv_value(serialized.get(column)) for column in TRADE_COLUMNS]
            )
    return len(records)


def write_journal_json(records: Sequence[Mapping[str, Any]], path: Path) -> int:
    """Schreibt validiertes Journal deterministisch als JSON-Liste."""
    validate_trade_records(records)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = [trade_record_to_json(record) for record in records]
    text = (
        json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        + "\n"
    )
    target.write_text(text, encoding="utf-8", newline="\n")
    return len(records)


def build_trade_record(
    *,
    trade_id: str,
    structure: Any,
    exit_mark: Any,
    earnings_date: str,
    split: str,
    regime_tag: str,
    signal_timestamp: str,
    iv_rank: float,
    iv_percentile: float,
    iv_source: str,
    expected_move: float,
    underlying_status: str,
    portfolio_phase: str,
    drawdown_pct: float,
    open_risk_pct: float,
    capital_usd: float,
    exit_reason: str,
    entry_date: str,
    exit_date: str,
    holding_trading_days: int,
    contracts: int,
    risk_per_contract_usd: float,
    price_history: Sequence[Mapping[str, Any]],
    exit_iv: float,
) -> dict[str, Any]:
    """Baut einen vollstaendigen Journal-Datensatz aus Struktur + Exit-Mark."""
    if exit_reason not in EXIT_REASONS:
        raise JournalError(f"invalid exit_reason: {exit_reason}")
    if portfolio_phase not in PORTFOLIO_PHASES:
        raise JournalError(f"invalid portfolio_phase: {portfolio_phase}")
    if contracts < 1:
        raise JournalError("contracts must be >= 1")
    # Der Kontraktmultiplikator kommt aus den Annahmen der Struktur; der
    # fruehere Hartcode 100.0 machte Slippage-Quoten bei abweichendem
    # Multiplikator falsch.
    multiplier = float(
        getattr(getattr(structure, "assumptions", None), "multiplier", 100.0)
    )
    legs_payload: list[dict[str, Any]] = []
    if len(structure.legs) != len(exit_mark.legs):
        raise JournalError("structure and exit mark leg counts differ")
    for entry_leg, exit_leg in zip(structure.legs, exit_mark.legs, strict=True):
        if (
            entry_leg.option_type != exit_leg.option_type
            or abs(entry_leg.strike - exit_leg.strike) > 1e-9
            or entry_leg.expiry != exit_leg.expiry
            or entry_leg.quantity != exit_leg.quantity
        ):
            raise JournalError("structure and exit mark legs do not match")
        legs_payload.append(
            {
                "leg_id": entry_leg.leg_id,
                "option_type": entry_leg.option_type,
                "strike": float(entry_leg.strike),
                "expiry": entry_leg.expiry,
                "delta": (
                    float(exit_leg.delta)
                    if exit_leg.delta is not None and math.isfinite(float(exit_leg.delta))
                    else None
                ),
                "quantity": int(entry_leg.quantity * contracts),
                "iv": float(entry_leg.iv),
                "entry_mid": float(entry_leg.mid),
                "entry_fill": float(entry_leg.fill),
                "exit_mid": float(exit_leg.mid),
                "exit_fill": float(exit_leg.fill),
                "fees_usd": float(
                    (entry_leg.fees_usd + exit_leg.fees_usd) * contracts
                ),
                "entry_fees_usd": float(entry_leg.fees_usd * contracts),
                "exit_fees_usd": float(exit_leg.fees_usd * contracts),
                "slippage_usd": float(
                    (entry_leg.slippage_usd + exit_leg.slippage_usd)
                    * contracts
                ),
                "entry_slippage_usd": float(entry_leg.slippage_usd * contracts),
                "exit_slippage_usd": float(exit_leg.slippage_usd * contracts),
                "slippage_pct": (
                    float(
                        (entry_leg.slippage_usd + exit_leg.slippage_usd)
                        / max(
                            1e-12,
                            abs(entry_leg.mid) * multiplier * abs(entry_leg.quantity)
                            + abs(exit_leg.mid) * multiplier * abs(exit_leg.quantity),
                        )
                    )
                ),
                "quote_source": entry_leg.quote_source,
                "exit_quote_source": exit_leg.quote_source,
            }
        )
    entry_fees = float(structure.fees_usd * contracts)
    exit_fees = float(exit_mark.fees_usd * contracts)
    fees_total = entry_fees + exit_fees
    entry_slippage = float(structure.slippage_usd * contracts)
    exit_slippage = float(exit_mark.slippage_usd * contracts)
    slippage_total = entry_slippage + exit_slippage
    gross_mid = sum(
        abs(leg["entry_mid"]) * multiplier * abs(leg["quantity"])
        for leg in legs_payload
    )
    entry_value = float(structure.entry_fill_usd * contracts)
    exit_value = float(exit_mark.value_fill_usd * contracts)
    gross_pnl = exit_value - entry_value
    net_pnl = gross_pnl - fees_total
    entry_mid_value = float(structure.entry_mid_usd * contracts)
    exit_mid_value = float(exit_mark.value_mid_usd * contracts)
    slippage_pct = slippage_total / gross_mid if gross_mid > 0.0 else 0.0
    record = {
        "trade_id": str(trade_id),
        "ticker": structure.ticker,
        "earnings_date": str(earnings_date),
        "strategy": structure.strategy,
        "pricing_mode": structure.pricing_mode,
        "pricing_source": structure.pricing_source,
        "split": str(split),
        "evidence_tag": evidence_tag_for_split(split),
        "regime_tag": str(regime_tag),
        "feed_quality": structure.feed_quality,
        "execution_warning": structure.execution_warning,
        "profit_mechanism": profit_mechanism_for_strategy(structure.strategy),
        "hypothesis": hypothesis_for_strategy(structure.strategy),
        "signal_timestamp": str(signal_timestamp),
        "dte": int(structure.dte),
        "iv_rank": float(iv_rank),
        "iv_percentile": float(iv_percentile),
        "iv_source": str(iv_source),
        "expected_move": float(expected_move),
        "underlying_status": str(underlying_status),
        "structure_type": structure.structure_type,
        "legs": legs_payload,
        "entry_mid": entry_mid_value,
        "entry_fill": entry_value,
        "exit_mid": exit_mid_value,
        "exit_fill": exit_value,
        "fees_usd": fees_total,
        "entry_fees_usd": entry_fees,
        "exit_fees_usd": exit_fees,
        "slippage_usd": slippage_total,
        "slippage_pct": slippage_pct,
        "entry_slippage_usd": entry_slippage,
        "exit_slippage_usd": exit_slippage,
        "fill_is_theoretical": bool(
            structure.fill_is_theoretical or exit_mark.fill_is_theoretical
        ),
        "portfolio_phase": str(portfolio_phase),
        "drawdown_pct": float(drawdown_pct),
        "open_risk_pct": float(open_risk_pct),
        "capital_usd": float(capital_usd),
        "exit_reason": str(exit_reason),
        "realized_net_pnl_usd": float(net_pnl),
        "gross_pnl_usd": float(gross_pnl),
        "entry_date": str(entry_date),
        "exit_date": str(exit_date),
        "holding_trading_days": int(holding_trading_days),
        "contracts": int(contracts),
        "exit_pricing_source": exit_mark.pricing_source,
        "price_history": [dict(item) for item in price_history],
        "entry_iv": float(structure.iv_entry),
        "exit_iv": float(exit_iv),
        "risk_per_contract_usd": float(risk_per_contract_usd),
    }
    validate_trade_record(record)
    return record


__all__ = [
    "DEFAULT_JOURNAL_SCHEMA_PATH",
    "EVIDENCE_TAGS",
    "EXIT_REASONS",
    "PORTFOLIO_PHASES",
    "PROFIT_MECHANISMS",
    "TRADE_COLUMNS",
    "ExitPolicy",
    "JournalError",
    "build_trade_record",
    "evaluate_exit",
    "evidence_tag_for_split",
    "hypothesis_for_strategy",
    "load_journal_schema",
    "normalize_trade_record",
    "profit_mechanism_for_strategy",
    "serialize_record_for_csv",
    "trade_record_to_json",
    "validate_trade_record",
    "validate_trade_record_errors",
    "validate_trade_records",
    "write_journal_csv",
    "write_journal_json",
]
