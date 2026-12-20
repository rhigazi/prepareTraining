"""Config-Guard: YAML/JSON laden, JSON-Schema- und Vertragsprüfung, Pfadschutz."""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

DRAFT_2020_12_SCHEMA = "https://json-schema.org/draft/2020-12/schema"

EXPECTED_FEATURE_COLUMNS = (
    "feat_rsi",
    "feat_rsi_diff",
    "feat_stoch_k",
    "feat_stoch_d",
    "feat_stoch_diff",
    "feat_stoch_k_diff",
    "feat_adx",
    "feat_adx_diff",
    "feat_bb_pct_b",
    "feat_bb_bw",
    "feat_bb_bw_diff",
    "feat_bb_dist_mid",
    "feat_mfi",
    "feat_mfi_diff",
    "feat_ret1",
    "feat_ret5",
    "feat_vol20",
    "feat_vol_ratio",
)

EXPECTED_ABORT_CRITERIA = {
    "ABT_INVENTORY": 10,
    "ABT_LEAKAGE": 11,
    "ABT_OVERWRITE": 12,
    "ABT_STRESS_BREACH": 20,
    "ABT_TEST_REGRESSION": 30,
    "ABT_CORE_DRIFT": 40,
    "ABT_SINGLE_TICKER_BIAS": 50,
}

PROTECTED_PATHS = ("rl_trader/runs", "rl_trader/reports", "runs")
WRITE_PROTECTED_PATHS = PROTECTED_PATHS + (
    "raw_data",
    "prepared_data",
    "production_models",
)

REQUIRED_CONTRACT_KEYS = (
    "contract_version",
    "tool_version",
    "artifacts",
    "exit_codes",
    "validator_exit_codes",
    "stress_zones",
    "cohorts",
    "context_sources",
    "source_priority",
    "columns",
    "meta_required_keys",
    "manifest_fields",
    "session_proxy",
    "merge_asof",
    "nan_policy",
    "determinism",
    "core_files",
    "protected_paths",
)

CONTRACT_ARTIFACTS = (
    "scenario_summary.csv",
    "scenario_meta.json",
    "scenario_report.md",
    "scenario_manifest.json",
    "scenario_comparison.png",
)

CONTRACT_NESTED_REQUIRED = {
    "columns": ("news", "signals", "scenario_summary"),
    "stress_zones": ("normal", "caution", "halt"),
    "session_proxy": ("timezone", "weekdays", "session_start", "session_end"),
    "merge_asof": ("direction", "max_lookback_minutes"),
}

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

_ABS_UNIX_PATH_RE = re.compile(r"(?<![\w.])/(?:[^\s'\"`,;()\[\]{}]+)")
_ABS_WIN_PATH_RE = re.compile(r"\b[A-Za-z]:\\[^\s'\"`,;()\[\]{}]+")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


class ConfigError(Exception):
    """Fehler beim Laden oder Prüfen einer Config, eines Schemas oder Vertrags."""


class WritableTargetError(Exception):
    """Schreibziel liegt in einem geschützten Bereich (Exit 12)."""

    exit_code = 12

    def __init__(self, message: str = "write target lies within a protected path") -> None:
        self.public_message = str(message)
        super().__init__(self.public_message)


@dataclass
class ConfigValidationResult:
    ok: bool
    errors: list[str]
    config: dict | None
    config_hash: str | None


def _redact_absolute_paths(text: str) -> str:
    redacted = _ABS_WIN_PATH_RE.sub("<path>", text)
    return _ABS_UNIX_PATH_RE.sub("<path>", redacted)


def _yaml_error_summary(exc: yaml.YAMLError) -> str:
    problem = getattr(exc, "problem", None)
    mark = getattr(exc, "problem_mark", None)
    if problem and mark is not None:
        return _redact_absolute_paths(
            f"{problem} at line {mark.line + 1}, column {mark.column + 1}"
        )
    first_line = str(exc).splitlines()[0] if str(exc) else "YAML parse error"
    return _redact_absolute_paths(first_line)


def load_yaml(path: Path) -> dict:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise ConfigError("config file not found or unreadable") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML: {_yaml_error_summary(exc)}") from None
    if not isinstance(data, dict):
        raise ConfigError("config root must be an object")
    return data


def load_json(path: Path) -> Any:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise ConfigError("JSON file not found or unreadable") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"invalid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}"
        ) from None


def load_schema(path: Path) -> dict:
    schema = load_json(path)
    if not isinstance(schema, dict):
        raise ConfigError("schema root must be an object")
    if schema.get("$schema") != DRAFT_2020_12_SCHEMA:
        raise ConfigError("schema must declare $schema draft 2020-12")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError:
        raise ConfigError("invalid JSON schema") from None
    return schema


def validate_scenario_contract(contract: object) -> list[str]:
    if not isinstance(contract, dict):
        return ["scenario contract root must be an object"]

    errors: list[str] = []
    missing = sorted(key for key in REQUIRED_CONTRACT_KEYS if key not in contract)
    if missing:
        errors.append("missing required keys: " + ", ".join(missing))

    if contract.get("contract_version") != "1.0":
        errors.append("contract_version must equal '1.0'")

    artifacts = contract.get("artifacts")
    if not isinstance(artifacts, list):
        errors.append("artifacts must be a list")
    else:
        missing_artifacts = [
            name for name in CONTRACT_ARTIFACTS if name not in artifacts
        ]
        if missing_artifacts:
            errors.append(
                "artifacts missing required names: " + ", ".join(missing_artifacts)
            )

    for section_key, required_keys in CONTRACT_NESTED_REQUIRED.items():
        section = contract.get(section_key)
        if not isinstance(section, dict):
            errors.append(f"{section_key} must be an object")
            continue
        for key in required_keys:
            if key not in section:
                errors.append(f"{section_key}.{key} is required")

    return sorted(dict.fromkeys(errors))


def load_scenario_contract(path: Path) -> dict:
    contract = load_json(path)
    errors = validate_scenario_contract(contract)
    if errors:
        raise ConfigError(
            "invalid scenario contract: " + "; ".join(sorted(errors))
        )
    assert isinstance(contract, dict)
    return contract


def contains_prepared_data(path_str: str) -> bool:
    normalized = str(path_str).replace("\\", "/")
    return any(part == "prepared_data" for part in Path(normalized).parts)


def resolve_path(data_root: Path, rel: str) -> Path:
    if not isinstance(rel, str) or not rel:
        raise ConfigError("path must be a non-empty relative string")
    normalized = rel.replace("\\", "/")
    rel_path = Path(normalized)
    if (
        rel_path.is_absolute()
        or normalized.startswith("/")
        or normalized.startswith("\\")
        or re.match(r"^[A-Za-z]:", normalized)
    ):
        raise ConfigError("path must be relative")
    if any(part == ".." for part in rel_path.parts):
        raise ConfigError("path must not contain '..' segments")
    return Path(data_root) / rel_path


def _resolve_against_core(path_like: Path, core_resolved: Path) -> Path:
    candidate = Path(path_like)
    if candidate.is_absolute():
        return candidate.resolve()
    cwd_resolved = candidate.resolve()
    if cwd_resolved == core_resolved or cwd_resolved.is_relative_to(
        core_resolved
    ):
        return cwd_resolved
    return (core_resolved / candidate).resolve()


def is_protected_path(
    target: Path,
    core_root: Path,
    extra_protected: Iterable[Path] | None = None,
) -> bool:
    core_resolved = Path(core_root).resolve()
    target_resolved = _resolve_against_core(target, core_resolved)

    protected_bases = [
        (core_resolved / rel).resolve() for rel in WRITE_PROTECTED_PATHS
    ]
    if extra_protected is not None:
        for extra in extra_protected:
            protected_bases.append(_resolve_against_core(extra, core_resolved))

    for base in protected_bases:
        if target_resolved == base or target_resolved.is_relative_to(base):
            return True
    return False


def _has_protected_path_segments(path: Path) -> bool:
    parts = [part.lower() for part in Path(path).parts]
    for index, part in enumerate(parts):
        if part in {"raw_data", "prepared_data", "production_models"}:
            return True
        if part == "runs":
            return True
        if part == "reports" and index > 0 and parts[index - 1] == "rl_trader":
            return True
        if part == "rl_trader" and index + 1 < len(parts):
            if parts[index + 1] in {"env.py", "train_rl.py", "eval_rl.py"}:
                return True
    return False


def assert_writable_target(
    target: Path,
    core_root: Path,
    extra_protected: Iterable[Path] | None = None,
) -> Path:
    target_path = Path(target)
    if is_protected_path(
        target_path, core_root, extra_protected=extra_protected
    ) or _has_protected_path_segments(target_path):
        name = target_path.name or str(target_path)
        raise WritableTargetError(
            f"write target lies within a protected path: {name}"
        )
    return target_path


def write_guard_from_config(
    config: dict, data_root: Path
) -> tuple[Path, list[Path]]:
    base = Path(data_root)
    paths_cfg = (
        config.get("paths")
        if isinstance(config, dict) and isinstance(config.get("paths"), dict)
        else {}
    )
    core_rel = paths_cfg.get("core_root", ".")
    try:
        core_root = (
            resolve_path(base, str(core_rel))
            if isinstance(core_rel, str) and core_rel
            else base
        )
    except ConfigError:
        core_root = base
    extra_protected: list[Path] = []
    for key in ("raw_data_dir", "ml4t_source_dir"):
        value = paths_cfg.get(key)
        if isinstance(value, str) and value:
            try:
                extra_protected.append(resolve_path(base, value))
            except ConfigError:
                continue
    return core_root, extra_protected


def canonical_config_json(config: dict) -> str:
    return json.dumps(
        config,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def compute_config_hash(config: dict) -> str:
    canonical = canonical_config_json(config)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _format_schema_error(error: ValidationError) -> str:
    path = ".".join(str(part) for part in error.absolute_path) or "$"
    validator = str(error.validator)
    if validator == "required":
        detail = error.message
    elif validator == "additionalProperties":
        detail = error.message
    elif validator == "const":
        expected = json.dumps(
            error.validator_value,
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )
        detail = f"must equal {expected}"
    elif validator == "enum":
        expected = json.dumps(
            error.validator_value,
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )
        detail = f"must be one of {expected}"
    elif validator == "type":
        detail = f"must be of type {error.validator_value}"
    else:
        detail = f"violates constraint '{validator}'"
    return _redact_absolute_paths(f"schema:{path}: {detail}")


def _normalize_posix_rel(value: str) -> str:
    normalized = posixpath.normpath(value.replace("\\", "/"))
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized


def _is_under_protected_relative(rel_value: str, protected: Iterable[str]) -> bool:
    normalized = _normalize_posix_rel(rel_value)
    for protected_rel in protected:
        protected_norm = _normalize_posix_rel(protected_rel)
        if normalized == protected_norm or normalized.startswith(
            protected_norm + "/"
        ):
            return True
    return False


def _build_result(
    errors: list[str], config: dict | None
) -> ConfigValidationResult:
    unique_errors = sorted(dict.fromkeys(errors))
    config_hash: str | None = None
    if isinstance(config, dict):
        try:
            config_hash = compute_config_hash(config)
        except (TypeError, ValueError):
            unique_errors = sorted(
                set(unique_errors)
                | {"config: contains values that cannot be canonically hashed"}
            )
            config_hash = None
    return ConfigValidationResult(
        ok=not unique_errors,
        errors=unique_errors,
        config=config,
        config_hash=config_hash,
    )


def validate_config(
    config: dict,
    schema: dict,
    base_dir: Path | None = None,
    *,
    contract_path: Path | None = None,
) -> ConfigValidationResult:
    if not isinstance(config, dict):
        return ConfigValidationResult(
            False, ["config: root must be an object"], None, None
        )

    errors: list[str] = []

    try:
        validator = Draft202012Validator(schema)
    except Exception:
        errors.append("schema: invalid schema")
        return _build_result(errors, config)

    for schema_error in validator.iter_errors(config):
        errors.append(_format_schema_error(schema_error))

    paths = config.get("paths")
    paths_map = paths if isinstance(paths, dict) else {}
    ml4t = config.get("ml4t")
    ml4t_map = ml4t if isinstance(ml4t, dict) else {}

    if base_dir is not None:
        for key in (
            "raw_data_dir",
            "ml4t_source_dir",
            "core_root",
            "artifacts_dir",
            "cache_dir",
        ):
            value = paths_map.get(key)
            if isinstance(value, str):
                try:
                    resolve_path(Path(base_dir), value)
                except ConfigError as exc:
                    errors.append(f"paths.{key}: {exc}")

    ml4t_rel = paths_map.get("ml4t_source_dir")
    raw_rel = paths_map.get("raw_data_dir")
    artifacts_rel = paths_map.get("artifacts_dir")

    if isinstance(ml4t_rel, str):
        if contains_prepared_data(ml4t_rel):
            errors.append(
                "paths.ml4t_source_dir must not contain segment 'prepared_data'"
            )
        if base_dir is not None:
            try:
                resolved = resolve_path(Path(base_dir), ml4t_rel)
            except ConfigError:
                resolved = None
            if resolved is not None and contains_prepared_data(str(resolved)):
                errors.append(
                    "paths.ml4t_source_dir must not contain segment 'prepared_data'"
                )

    if ml4t_map.get("expected_feature_count") != 18:
        errors.append("ml4t.expected_feature_count must equal 18")

    feature_columns = ml4t_map.get("feature_columns")
    if isinstance(feature_columns, list):
        column_names = [
            column if isinstance(column, str) else "" for column in feature_columns
        ]
        missing_columns = [
            column
            for column in EXPECTED_FEATURE_COLUMNS
            if column not in column_names
        ]
        unexpected_count = sum(
            1 for column in column_names if column not in EXPECTED_FEATURE_COLUMNS
        )
        if len(feature_columns) != len(EXPECTED_FEATURE_COLUMNS):
            errors.append(
                "ml4t.feature_columns must contain exactly 18 expected feat_* columns"
            )
        if missing_columns:
            errors.append(
                "ml4t.feature_columns missing expected columns: "
                + ", ".join(missing_columns)
            )
        if unexpected_count:
            errors.append(
                "ml4t.feature_columns contains unexpected columns"
            )

    tickers = config.get("tickers")
    timeframes = config.get("timeframes")
    if isinstance(tickers, list) and isinstance(timeframes, list):
        expected_product = len(tickers) * len(timeframes)
        for field in (
            "expected_raw_file_count",
            "expected_ml4t_file_count",
        ):
            value = config.get(field)
            if (
                isinstance(value, int)
                and not isinstance(value, bool)
                and value != expected_product
            ):
                errors.append(
                    f"{field} must equal len(tickers) * len(timeframes)"
                )

    if isinstance(raw_rel, str) and isinstance(ml4t_rel, str):
        if _normalize_posix_rel(raw_rel) == _normalize_posix_rel(ml4t_rel):
            errors.append(
                "paths.raw_data_dir and paths.ml4t_source_dir must differ"
            )

    if isinstance(artifacts_rel, str):
        protected_rel = list(WRITE_PROTECTED_PATHS)
        for key in ("raw_data_dir", "ml4t_source_dir"):
            value = paths_map.get(key)
            if isinstance(value, str):
                protected_rel.append(value)
        if _is_under_protected_relative(artifacts_rel, protected_rel):
            errors.append(
                "paths.artifacts_dir must not lie within a protected path"
            )
        if base_dir is not None:
            core_rel = paths_map.get("core_root", ".")
            if not isinstance(core_rel, str):
                core_rel = "."
            try:
                core_root = resolve_path(Path(base_dir), core_rel)
                target = resolve_path(Path(base_dir), artifacts_rel)
            except ConfigError:
                core_root = None
                target = None
            if core_root is not None and target is not None:
                extra_protected: list[Path] = []
                for key in ("raw_data_dir", "ml4t_source_dir"):
                    value = paths_map.get(key)
                    if isinstance(value, str):
                        try:
                            extra_protected.append(
                                resolve_path(Path(base_dir), value)
                            )
                        except ConfigError:
                            continue
                if is_protected_path(
                    target, core_root, extra_protected=extra_protected
                ):
                    errors.append(
                        "paths.artifacts_dir must not lie within a protected path"
                    )

    abort_criteria = config.get("abort_criteria")
    if isinstance(abort_criteria, dict):
        if not abort_criteria:
            errors.append(
                "abort_criteria must declare at least one criterion"
            )
        missing_criteria = sorted(
            key for key in EXPECTED_ABORT_CRITERIA if key not in abort_criteria
        )
        extra_criteria = sorted(
            key for key in abort_criteria if key not in EXPECTED_ABORT_CRITERIA
        )
        if missing_criteria:
            errors.append(
                "abort_criteria missing expected criteria: "
                + ", ".join(missing_criteria)
            )
        if extra_criteria:
            if all(
                _SAFE_NAME_RE.match(str(key)) for key in extra_criteria
            ):
                errors.append(
                    "abort_criteria contains unexpected criteria: "
                    + ", ".join(str(key) for key in extra_criteria)
                )
            else:
                errors.append(
                    "abort_criteria contains unexpected criteria"
                )
        mismatched = [
            key
            for key in sorted(EXPECTED_ABORT_CRITERIA)
            if key in abort_criteria
            and abort_criteria.get(key) != EXPECTED_ABORT_CRITERIA[key]
        ]
        if mismatched:
            errors.append(
                "abort_criteria values must match contract for: "
                + ", ".join(mismatched)
            )

    resolved_contract_path = (
        Path(contract_path)
        if contract_path is not None
        else DEFAULT_CONFIG_DIR / "scenario_contract.json"
    )
    try:
        contract = load_scenario_contract(resolved_contract_path)
    except ConfigError as exc:
        errors.append(f"scenario_contract: {exc}")
    else:
        if contract.get("contract_version") != "1.0":
            errors.append(
                "scenario_contract: contract_version must equal '1.0'"
            )

    return _build_result(errors, config)


def validate_config_file(
    config_path: Path,
    schema_path: Path | None = None,
    contract_path: Path | None = None,
) -> ConfigValidationResult:
    config_path = Path(config_path)
    resolved_schema_path = (
        Path(schema_path)
        if schema_path is not None
        else config_path.parent / "orchestrator_config.schema.json"
    )
    resolved_contract_path = (
        Path(contract_path)
        if contract_path is not None
        else config_path.parent / "scenario_contract.json"
    )

    try:
        config = load_yaml(config_path)
    except ConfigError as exc:
        return ConfigValidationResult(
            False, sorted([f"config: {exc}"]), None, None
        )

    try:
        schema = load_schema(resolved_schema_path)
    except ConfigError as exc:
        return _build_result([f"schema: {exc}"], config)

    base_dir = config_path.resolve().parent.parent
    return validate_config(
        config,
        schema,
        base_dir=base_dir,
        contract_path=resolved_contract_path,
    )


def load_config_checked(
    config_path: Path,
    schema_path: Path | None = None,
    contract_path: Path | None = None,
) -> dict:
    result = validate_config_file(
        config_path, schema_path=schema_path, contract_path=contract_path
    )
    if not result.ok or result.config is None:
        message = "; ".join(result.errors) if result.errors else "invalid config"
        raise ConfigError(message)
    return result.config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.config_guard",
        description="Validate orchestrator config against schema and scenario contract.",
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--schema")
    parser.add_argument("--contract")
    args = parser.parse_args(argv)

    try:
        result = validate_config_file(
            Path(args.config),
            schema_path=Path(args.schema) if args.schema else None,
            contract_path=Path(args.contract) if args.contract else None,
        )
    except Exception:
        print("config validation failed", file=sys.stderr)
        return 1

    if result.ok and result.config_hash is not None:
        print("config_ok")
        print(f"config_hash: {result.config_hash}")
        return 0

    for line in sorted(result.errors) or ["config validation failed"]:
        print(_redact_absolute_paths(line), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
