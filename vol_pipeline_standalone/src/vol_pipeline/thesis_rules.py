"""Thesis-Regeln (A38): Schema-/Semantikpruefung, Pre-Registration-Hash, Splits."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from vol_pipeline import config_guard

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
DEFAULT_RULES_PATH = CONFIG_DIR / "thesis_rules.yaml"
DEFAULT_SCHEMA_PATH = CONFIG_DIR / "thesis_rules.schema.json"
SPLIT_ORDER = ("explore", "validation", "test")

_ABS_UNIX_PATH_RE = re.compile(r"(^|[\s=:'\"(\[{,])/(?:[^\s'\"`,;()\[\]{}]+)")
_ABS_WIN_PATH_RE = re.compile(
    r"(^|[\s=:'\"(\[{,])[A-Za-z]:\\[^\s'\"`,;()\[\]{}]+"
)


class RulesError(Exception):
    """Fehler beim Laden oder Pruefen der Thesis-Regeln (Exit-Code 1)."""

    exit_code = 1

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = _redact_absolute_paths(str(message))
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


@dataclass
class RulesValidationResult:
    ok: bool
    errors: list[str]
    config: dict | None
    pre_registration_hash: str | None
    rules_file_sha256: str | None


def _redact_absolute_paths(text: str) -> str:
    redacted = _ABS_WIN_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", str(text)
    )
    return _ABS_UNIX_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", redacted
    )


def _format_schema_error(error: ValidationError) -> str:
    path = ".".join(str(part) for part in error.absolute_path) or "$"
    validator = str(error.validator)
    if validator in {"required", "additionalProperties"}:
        detail = error.message
    elif validator in {"const", "enum"}:
        expected = json.dumps(
            error.validator_value,
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )
        prefix = "must equal" if validator == "const" else "must be one of"
        detail = f"{prefix} {expected}"
    elif validator == "type":
        detail = f"must be of type {error.validator_value}"
    else:
        detail = f"violates constraint '{validator}'"
    return _redact_absolute_paths(f"schema:{path}: {detail}")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_iso_date(value: Any) -> bool:
    text = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def pre_registration_hash(rules: dict) -> str:
    """SHA-256 ueber kanonisches JSON ohne metadata (Key-Reihenfolge/Kommentare egal)."""
    if not isinstance(rules, dict):
        raise RulesError("rules must be an object")
    body = {key: value for key, value in rules.items() if key != "metadata"}
    try:
        canonical = config_guard.canonical_config_json(body)
    except (TypeError, ValueError):
        raise RulesError("rules contain values that cannot be canonicalised") from None
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def assert_rules_frozen(rules: dict, expected_hash: str) -> None:
    """Prueft den Pre-Registration-Hash; Abweichung wirft RulesError(1)."""
    actual = pre_registration_hash(rules)
    if str(expected_hash) != actual:
        raise RulesError("pre-registration hash mismatch")


def _semantic_errors(payload: dict) -> list[str]:
    errors: list[str] = []

    pre_registration = payload.get("pre_registration")
    if isinstance(pre_registration, dict):
        tuning_split = pre_registration.get("tuning_split")
        if tuning_split is not None and tuning_split != "explore":
            errors.append("pre_registration.tuning_split: must equal 'explore'")
        evaluation_splits = pre_registration.get("evaluation_only_splits")
        if isinstance(evaluation_splits, list):
            missing = [
                name
                for name in ("validation", "test")
                if name not in evaluation_splits
            ]
            if missing:
                errors.append(
                    "pre_registration.evaluation_only_splits: must contain "
                    + " and ".join(missing)
                )
            if "explore" in evaluation_splits:
                errors.append(
                    "pre_registration.evaluation_only_splits: must not contain explore"
                )
        oot = pre_registration.get("oot_ticker_holdout")
        if isinstance(oot, list) and any(not isinstance(item, str) for item in oot):
            errors.append(
                "pre_registration.oot_ticker_holdout: entries must be strings"
            )

    splits = payload.get("splits")
    if isinstance(splits, dict):
        parsed: dict[str, tuple[str, str]] = {}
        for name in ("explore", "validation", "test"):
            section = splits.get(name)
            if not isinstance(section, dict):
                continue
            start = section.get("start")
            end = section.get("end")
            if not _is_iso_date(start) or not _is_iso_date(end):
                errors.append(f"splits.{name}: dates must be YYYY-MM-DD")
                continue
            if str(start) > str(end):
                errors.append(f"splits.{name}: start must be <= end")
                continue
            parsed[name] = (str(start), str(end))
        for earlier, later in (("explore", "validation"), ("validation", "test")):
            if earlier in parsed and later in parsed:
                if parsed[earlier][1] >= parsed[later][0]:
                    errors.append(
                        f"splits.{later}.start: must be after splits.{earlier}.end"
                    )

    strategies = payload.get("strategies")
    if isinstance(strategies, dict):
        s1 = strategies.get("S1")
        if isinstance(s1, dict):
            entry = s1.get("entry_window")
            exit_window = s1.get("exit_window")
            entry_start = entry_end = None
            if isinstance(entry, dict):
                entry_start = entry.get("start_offset")
                entry_end = entry.get("end_offset")
                if _is_number(entry_start) and _is_number(entry_end):
                    if entry_start >= entry_end:
                        errors.append(
                            "strategies.S1.entry_window: start_offset must be < end_offset"
                        )
            exit_start = exit_end = None
            if isinstance(exit_window, dict):
                exit_start = exit_window.get("earliest_offset")
                exit_end = exit_window.get("latest_offset")
                if _is_number(exit_start) and _is_number(exit_end):
                    if exit_start >= exit_end:
                        errors.append(
                            "strategies.S1.exit_window: earliest_offset must be < latest_offset"
                        )
            if _is_number(entry_end) and _is_number(exit_start):
                if entry_end >= exit_start:
                    errors.append(
                        "strategies.S1: entry_window must end before exit_window starts"
                    )
            dte = s1.get("dte")
            if isinstance(dte, dict):
                dte_min = dte.get("min")
                dte_max = dte.get("max")
                if _is_number(dte_min) and _is_number(dte_max) and dte_min >= dte_max:
                    errors.append("strategies.S1.dte: min must be < max")
            delta = s1.get("delta")
            if isinstance(delta, dict):
                for prefix in ("long_leg", "strangle_leg"):
                    low = delta.get(f"{prefix}_min")
                    high = delta.get(f"{prefix}_max")
                    if _is_number(low) and _is_number(high) and low >= high:
                        errors.append(
                            f"strategies.S1.delta.{prefix}: min must be < max"
                        )
            time_stop = s1.get("iv_time_stop")
            if isinstance(time_stop, dict):
                low = time_stop.get("after_trading_days_min")
                high = time_stop.get("after_trading_days_max")
                if _is_number(low) and _is_number(high) and low >= high:
                    errors.append(
                        "strategies.S1.iv_time_stop: after_trading_days_min must be < "
                        "after_trading_days_max"
                    )
        s2 = strategies.get("S2")
        if isinstance(s2, dict):
            variants = s2.get("dte_variants")
            if isinstance(variants, list):
                for index, variant in enumerate(variants):
                    if not isinstance(variant, dict):
                        continue
                    low = variant.get("min")
                    high = variant.get("max")
                    if _is_number(low) and _is_number(high) and low >= high:
                        errors.append(
                            f"strategies.S2.dte_variants[{index}]: min must be < max"
                        )
            target = s2.get("profit_target_pct_of_credit")
            if isinstance(target, dict):
                low = target.get("min")
                high = target.get("max")
                if _is_number(low) and _is_number(high) and low >= high:
                    errors.append(
                        "strategies.S2.profit_target_pct_of_credit: min must be < max"
                    )

    return errors


def _build_result(
    errors: list[str],
    payload: Any,
    *,
    rules_file_sha256: str | None = None,
) -> RulesValidationResult:
    unique_errors = sorted(dict.fromkeys(errors))
    config = payload if isinstance(payload, dict) else None
    config_hash: str | None = None
    if config is not None:
        try:
            config_hash = pre_registration_hash(config)
        except RulesError:
            unique_errors = sorted(
                set(unique_errors)
                | {"rules: contains values that cannot be canonically hashed"}
            )
            config_hash = None
    return RulesValidationResult(
        ok=not unique_errors,
        errors=unique_errors,
        config=config,
        pre_registration_hash=config_hash,
        rules_file_sha256=rules_file_sha256,
    )


def validate_rules(
    payload: dict,
    schema: dict,
    *,
    base_dir: Path | None = None,
) -> RulesValidationResult:
    """JSON-Schema- und Semantikpruefung der Thesis-Regeln."""
    del base_dir  # Signaturkompatibilitaet; Pfadpruefung liegt in config_guard.
    if not isinstance(payload, dict):
        return RulesValidationResult(
            False, ["rules: root must be an object"], None, None, None
        )
    if not isinstance(schema, dict):
        return _build_result(["schema: root must be an object"], payload)

    errors: list[str] = []
    try:
        validator = Draft202012Validator(schema)
    except Exception:  # noqa: BLE001 - jsonschema wirft unterschiedliche Typen
        return _build_result(["schema: invalid schema"], payload)
    for schema_error in validator.iter_errors(payload):
        errors.append(_format_schema_error(schema_error))

    errors.extend(_semantic_errors(payload))
    return _build_result(errors, payload)


def _resolve_schema_path(rules_path: Path, schema_path: Path | None) -> Path:
    if schema_path is not None:
        return Path(schema_path)
    sibling = rules_path.parent / "thesis_rules.schema.json"
    if sibling.is_file():
        return sibling
    return DEFAULT_SCHEMA_PATH


def validate_rules_file(
    path: Path | None = None, *, schema_path: Path | None = None
) -> RulesValidationResult:
    rules_path = Path(path) if path is not None else DEFAULT_RULES_PATH
    sha256: str | None = None
    try:
        raw = rules_path.read_bytes()
    except OSError:
        return RulesValidationResult(
            False,
            ["rules: rules file not found or unreadable"],
            None,
            None,
            None,
        )
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        rules = config_guard.load_yaml(rules_path)
    except config_guard.ConfigError as exc:
        return RulesValidationResult(
            False, sorted([f"rules: {exc}"]), None, None, sha256
        )
    resolved_schema_path = _resolve_schema_path(rules_path, schema_path)
    try:
        schema = config_guard.load_schema(resolved_schema_path)
    except config_guard.ConfigError as exc:
        return _build_result(
            [f"schema: {exc}"], rules, rules_file_sha256=sha256
        )
    result = validate_rules(rules, schema, base_dir=rules_path.parent)
    result.rules_file_sha256 = sha256
    return result


def load_rules_checked(
    path: Path | None = None, *, schema_path: Path | None = None
) -> dict:
    result = validate_rules_file(path, schema_path=schema_path)
    if not result.ok or result.config is None:
        message = "; ".join(result.errors) if result.errors else "invalid rules"
        raise RulesError(message)
    return result.config


def split_for_date(date: str, rules: dict) -> str:
    if not _is_iso_date(date):
        raise RulesError("invalid date (YYYY-MM-DD)")
    text = str(date).strip()
    for name, (start, end) in split_bounds(rules).items():
        if start <= text <= end:
            return name
    return "outside"


def split_bounds(rules: dict) -> dict[str, tuple[str, str]]:
    splits = rules.get("splits") if isinstance(rules, dict) else None
    if not isinstance(splits, dict):
        raise RulesError("rules missing splits")
    bounds: dict[str, tuple[str, str]] = {}
    for name in SPLIT_ORDER:
        section = splits.get(name)
        if not isinstance(section, dict):
            raise RulesError(f"rules missing splits.{name}")
        start = section.get("start")
        end = section.get("end")
        if not isinstance(start, str) or not isinstance(end, str):
            raise RulesError(f"rules splits.{name} must have string dates")
        bounds[name] = (start, end)
    return bounds


def oot_tickers(rules: dict) -> tuple[str, ...]:
    pre_registration = (
        rules.get("pre_registration") if isinstance(rules, dict) else None
    )
    if not isinstance(pre_registration, dict):
        raise RulesError("rules missing pre_registration")
    holdout = pre_registration.get("oot_ticker_holdout")
    if not isinstance(holdout, list):
        raise RulesError("rules missing oot_ticker_holdout")
    return tuple(str(item).strip().upper() for item in holdout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.thesis_rules",
        description="Validate thesis rules against schema and pre-registration hash.",
    )
    parser.add_argument("--rules", default=None)
    parser.add_argument("--schema", default=None)
    args = parser.parse_args(argv)
    try:
        result = validate_rules_file(
            Path(args.rules) if args.rules else None,
            schema_path=Path(args.schema) if args.schema else None,
        )
    except Exception:  # noqa: BLE001
        print("rules validation failed", file=sys.stderr)
        return 1
    if (
        result.ok
        and result.pre_registration_hash is not None
        and result.rules_file_sha256 is not None
    ):
        print("rules_ok")
        print(f"pre_registration_hash: {result.pre_registration_hash}")
        print(f"rules_file_sha256: {result.rules_file_sha256}")
        return 0
    for line in sorted(result.errors) or ["rules validation failed"]:
        print(_redact_absolute_paths(line), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
