"""Vollständiges A28-Konfigurationsschema ohne erfundene Standardwerte."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping


KNOWN_PROFILES = (
    "ml4t_opt",
    "baseline_opt",
    "sma_auto_opt",
    "all_3",
)

STRING_LIST_FIELDS = (
    "tickers",
    "holdout_tickers",
    "timeframes",
)
INTEGER_FIELDS = (
    "episode_len",
    "num_episodes",
    "bc_warmup_steps",
)
NUMBER_FIELDS = (
    "stake_usd",
    "fee_per_order",
    "max_drawdown_halt",
    "sl_buffer",
    "learning_rate",
    "gamma",
    "ent_coef",
    "bc_decay",
    "reward_net_pnl_after_fees",
    "reward_drawdown_ko",
    "reward_exit_incentive",
    "reward_holding_incentive",
    "reward_inactivity_regulation",
    "reward_overtrading_regulation",
)
NUMBER_LIST_FIELDS = (
    "stake_choices",
    "leverages",
    "tranche_weights",
)
BOOLEAN_FIELDS = (
    "fixed_sizing",
)
STRING_FIELDS = (
    "algorithm",
)
REQUIRED_FIELDS = frozenset(
    STRING_LIST_FIELDS
    + ("profiles",)
    + INTEGER_FIELDS
    + NUMBER_FIELDS
    + NUMBER_LIST_FIELDS
    + BOOLEAN_FIELDS
    + STRING_FIELDS
)


class ConfigError(ValueError):
    """Fehlerhafte oder unvollständige A28-Konfiguration."""


def _reject_json_constant(value: str) -> None:
    raise ConfigError(f"Ungültiger JSON-Zahlenwert: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ConfigError(f"Doppeltes Config-Feld: {key}")
        result[key] = value
    return result


def validate_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Validiert alle dokumentierten A28-Felder, ohne Zahlenbereiche festzulegen."""
    if not isinstance(config, Mapping):
        raise ConfigError("Die Config muss ein JSON-Objekt sein.")

    provided = set(config)
    unknown = sorted(provided - REQUIRED_FIELDS)
    missing = sorted(REQUIRED_FIELDS - provided)
    if unknown:
        raise ConfigError(f"Unbekannte Config-Felder: {', '.join(unknown)}")
    if missing:
        raise ConfigError(f"Erforderliche Config-Felder fehlen: {', '.join(missing)}")

    validated = dict(config)
    for field in STRING_LIST_FIELDS:
        value = validated[field]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ConfigError(f"{field} muss eine Liste aus Textwerten sein.")

    profiles = validated["profiles"]
    if not isinstance(profiles, list) or not all(
        isinstance(item, str) for item in profiles
    ):
        raise ConfigError("profiles muss eine Liste aus Textwerten sein.")
    unknown_profiles = sorted(set(profiles) - set(KNOWN_PROFILES))
    if unknown_profiles:
        raise ConfigError(
            "Unbekannte profiles: " + ", ".join(unknown_profiles)
        )

    for field in INTEGER_FIELDS:
        value = validated[field]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"{field} muss eine Ganzzahl sein.")

    for field in NUMBER_FIELDS:
        _validate_number(field, validated[field])

    for field in NUMBER_LIST_FIELDS:
        value = validated[field]
        if not isinstance(value, list):
            raise ConfigError(f"{field} muss eine Liste aus Zahlen sein.")
        for item in value:
            _validate_number(field, item)

    for field in BOOLEAN_FIELDS:
        if not isinstance(validated[field], bool):
            raise ConfigError(f"{field} muss ein boolescher Wert sein.")

    for field in STRING_FIELDS:
        if not isinstance(validated[field], str):
            raise ConfigError(f"{field} muss ein Textwert sein.")

    return validated


def _validate_number(field: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{field} muss eine Zahl sein.")
    if not math.isfinite(value):
        raise ConfigError(f"{field} muss eine endliche Zahl sein.")


def load_config(path: str | Path) -> dict[str, Any]:
    """Liest und validiert eine JSON-Config."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
        parsed = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_json_constant,
        )
    except ConfigError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ConfigError(f"Config konnte nicht gelesen werden: {error}") from error
    return validate_config(parsed)


def apply_overrides(
    config: Mapping[str, Any],
    assignments: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Wendet FIELD=JSON-WERT-Overrides in Reihenfolge an (letzter Wert gewinnt)."""
    effective = validate_config(config)
    for assignment in assignments:
        field, separator, raw_value = assignment.partition("=")
        if not separator or not field:
            raise ConfigError(
                f"Ungültiger Override {assignment!r}; erwartet wird FIELD=JSON-WERT."
            )
        if field not in REQUIRED_FIELDS:
            raise ConfigError(f"Unbekanntes Override-Feld: {field}")
        try:
            value = json.loads(raw_value, parse_constant=_reject_json_constant)
        except json.JSONDecodeError:
            value = raw_value
        effective[field] = value
    return validate_config(effective)


def config_json(config: Mapping[str, Any]) -> str:
    """Serialisiert die vollständige validierte Config deterministisch."""
    return json.dumps(
        validate_config(config),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        allow_nan=False,
    ) + "\n"
