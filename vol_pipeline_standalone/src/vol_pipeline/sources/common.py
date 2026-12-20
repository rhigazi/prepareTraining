"""Gemeinsame Helfer der Quellen-Loader: Manifest, Scrubbing, UTC, Quote-Kennzahlen."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from vol_pipeline import config_guard

MANIFEST_VERSION = "1.0"
SOURCE_TRANSPORT_EXIT = 10
SOURCE_CONFIG_EXIT = 1
SOURCE_PROTECTED_EXIT = 12
DEFAULT_STUDY_START = "2021-01-01"
DEFAULT_STUDY_END = "2026-11-04"

_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(?:^|[_\-\s])(?:api[_\-\s]?key|apikey|secret|token|password|"
    r"passwd|credential|key[_\-\s]?id)(?:$|[_\-\s])"
)
_SECRET_ASSIGN_RE = re.compile(
    r"(?i)\b(apca[_-]?api[_-]?(?:key[_-]?id|secret[_-]?key)|"
    r"apikey|api[_-]?key|api-key|secret|token|password|credential)"
    r"\s*([=:])\s*([^\s,&\"']+)"
)


class SourceError(Exception):
    """Fehler eines Quellen-Loaders mit sicherem, redigiertem Text."""

    exit_code = SOURCE_TRANSPORT_EXIT

    def __init__(self, message: str, exit_code: int | None = None) -> None:
        self.public_message = str(message)
        if exit_code is not None:
            self.exit_code = int(exit_code)
        super().__init__(self.public_message)


def _is_sensitive_key(key: Any) -> bool:
    text = str(key).strip()
    if not text:
        return False
    return bool(_SENSITIVE_KEY_RE.search(text))


def scrub_text(text: Any) -> str:
    """Redigiert Secret-Zuweisungen in freiem Text."""
    return _SECRET_ASSIGN_RE.sub(
        lambda match: f"{match.group(1)}{match.group(2)}***", str(text)
    )


def scrub_secret_values(text: Any, secrets: Iterable[Any]) -> str:
    """Ersetzt bekannte Secret-Literale in Text durch '***'."""
    result = scrub_text(text)
    for secret in secrets:
        value = str(secret or "")
        if value:
            result = result.replace(value, "***")
    return result


def scrub_mapping(value: Any, secrets: Iterable[Any] = ()) -> Any:
    """Redigiert Secrets rekursiv in JSON-artigen Strukturen."""
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if _is_sensitive_key(key_text):
                cleaned[key_text] = "***"
            else:
                cleaned[key_text] = scrub_mapping(item, secrets)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [scrub_mapping(item, secrets) for item in value]
    if isinstance(value, str):
        return scrub_secret_values(value, secrets)
    return value


def safe_error_text(exc: BaseException, secrets: Iterable[Any] = ()) -> str:
    """Erzeugt eine redigierte Fehlermeldung ohne Secret-Werte."""
    return scrub_secret_values(str(exc), secrets)


def read_dotenv_values(path: Path | str | None) -> dict[str, str]:
    """Liest KEY=VALUE aus einer .env-Datei, ohne Werte zu loggen."""
    if path is None:
        return {}
    file_path = Path(path)
    try:
        if not file_path.is_file():
            return {}
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    values: dict[str, str] = {}
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", "\""}:
            value = value[1:-1]
        values[key] = value
    return values


def resolve_env_values(
    names: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    dotenv_path: Path | str | None = None,
) -> dict[str, str]:
    """Löst Werte aus ENV auf; .env dient nur als Fallback. Secrets bleiben ungeloggt."""
    import os

    environment: Mapping[str, str] = os.environ if env is None else env
    dotenv = read_dotenv_values(dotenv_path)
    resolved: dict[str, str] = {}
    for name in names:
        value = environment.get(name)
        if value is None or not str(value).strip():
            value = dotenv.get(name)
        if value is not None and str(value).strip():
            resolved[name] = str(value).strip()
    return resolved


def to_utc_timestamp(value: Any) -> pd.Timestamp:
    """Normalisiert einen Zeitwert auf einen UTC-Timestamp (NaT bei Fehler)."""
    if value is None:
        return pd.NaT
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return pd.to_datetime(float(value), unit="s", utc=True)
        parsed = pd.to_datetime(value, utc=True, errors="coerce")
    except (ValueError, TypeError, OverflowError):
        return pd.NaT
    return parsed


def to_utc_iso(value: Any) -> str:
    """Normalisiert einen Zeitwert als ISO-8601-UTC-String (YYYY-MM-DDTHH:MM:SSZ)."""
    parsed = to_utc_timestamp(value)
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_utc_series(values: Any) -> pd.Series:
    """Normalisiert eine Serie auf UTC-ISO-Strings."""
    series = pd.Series(values)
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    return parsed.dt.strftime("%Y-%m-%dT%H:%M:%SZ").fillna("")


def _finite_number(value: Any) -> float:
    if value is None:
        return math.nan
    if isinstance(value, bool):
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
    if not math.isfinite(number):
        return math.nan
    return number


def mid_price(bid: Any, ask: Any) -> float:
    """mid=(bid+ask)/2; NaN falls Bid oder Ask fehlt oder negativ ist."""
    bid_value = _finite_number(bid)
    ask_value = _finite_number(ask)
    if math.isnan(bid_value) or math.isnan(ask_value):
        return math.nan
    if bid_value < 0.0 or ask_value < 0.0:
        return math.nan
    return (bid_value + ask_value) / 2.0


def relative_spread(bid: Any, ask: Any) -> float:
    """relative_spread=(ask-bid)/mid; NaN falls Mid <= 0 oder Quote fehlt."""
    mid = mid_price(bid, ask)
    if math.isnan(mid) or mid <= 0.0:
        return math.nan
    ask_value = _finite_number(ask)
    bid_value = _finite_number(bid)
    if math.isnan(ask_value) or math.isnan(bid_value):
        return math.nan
    return (ask_value - bid_value) / mid


def add_quote_columns(frame: pd.DataFrame, *, bid_col: str = "bid", ask_col: str = "ask") -> pd.DataFrame:
    """Fügt mid und relative_spread deterministisch hinzu."""
    result = frame.copy()
    if bid_col in result.columns and ask_col in result.columns:
        bid_values = result[bid_col]
        ask_values = result[ask_col]
        if not pd.api.types.is_numeric_dtype(bid_values):
            bid_values = pd.to_numeric(bid_values, errors="coerce")
        if not pd.api.types.is_numeric_dtype(ask_values):
            ask_values = pd.to_numeric(ask_values, errors="coerce")
        mids = [
            mid_price(bid, ask)
            for bid, ask in zip(bid_values.tolist(), ask_values.tolist(), strict=False)
        ]
        spreads = [
            relative_spread(bid, ask)
            for bid, ask in zip(bid_values.tolist(), ask_values.tolist(), strict=False)
        ]
        result["mid"] = mids
        result["relative_spread"] = spreads
    return result


def format_csv_value(value: Any) -> str:
    """Deterministische CSV-Zellformatierung (leer bei NaN, 6 Dezimalstellen)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return ""
        return f"{value:.6f}"
    if isinstance(value, pd.Timestamp):
        return to_utc_iso(value)
    return scrub_text(str(value))


def write_dataframe_csv(frame: pd.DataFrame, path: Path) -> None:
    """Schreibt ein DataFrame deterministisch als CSV (UTF-8, LF, feste Spaltenfolge)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    columns = [str(column) for column in frame.columns]
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(columns)
        for record in frame.to_dict("records"):
            writer.writerow(
                [format_csv_value(record.get(column)) for column in columns]
            )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            return _json_safe(value.item())
        except (TypeError, ValueError):
            pass
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return scrub_text(str(value))


def write_json_deterministic(data: Any, path: Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = scrub_mapping(_json_safe(data))
    text = (
        json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        + "\n"
    )
    target.write_text(text, encoding="utf-8", newline="\n")


def build_manifest(
    out_dir: Path,
    artifact_paths: Sequence[Path] | Mapping[str, Path],
    *,
    source: str,
    parameters: Mapping[str, Any] | None = None,
    rows_by_path: Mapping[str, int] | None = None,
    manifest_name: str = "manifest.json",
) -> dict:
    """Erzeugt ein deterministisches Manifest mit relativen Pfaden und SHA-256."""
    base = Path(out_dir)
    base_resolved = base.resolve()
    if isinstance(artifact_paths, Mapping):
        entries = sorted((str(key), Path(value)) for key, value in artifact_paths.items())
    else:
        entries = []
        for path in artifact_paths:
            resolved = Path(path).resolve()
            if not resolved.is_relative_to(base_resolved):
                raise ValueError("manifest artifact lies outside out_dir")
            entries.append((resolved.relative_to(base_resolved).as_posix(), Path(path)))
        entries.sort()
    artifacts: list[dict[str, Any]] = []
    rows_lookup = dict(rows_by_path or {})
    for rel_path, path in entries:
        rel_text = rel_path.replace("\\", "/")
        if rel_text == manifest_name:
            continue
        rel_parts = Path(rel_text).parts
        if not rel_text or rel_text.startswith("/") or rel_text.startswith("\\") or ".." in rel_parts:
            raise ValueError("manifest paths must be relative and inside out_dir")
        resolved = Path(path).resolve()
        expected = (base_resolved / rel_text).resolve()
        if not resolved.is_relative_to(base_resolved) or resolved != expected:
            raise ValueError("manifest artifact path escapes out_dir or mismatches relative path")
        if not Path(path).is_file():
            raise SourceError(f"artifact missing for manifest: {rel_text}")
        entry: dict[str, Any] = {
            "path": rel_text,
            "sha256": sha256_file(Path(path)),
            "bytes": Path(path).stat().st_size,
        }
        if rel_text in rows_lookup:
            entry["rows"] = int(rows_lookup[rel_text])
        artifacts.append(entry)
    artifacts.sort(key=lambda item: item["path"])
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "source": str(source),
        "parameters": _json_safe(dict(parameters or {})),
        "artifacts": artifacts,
    }
    return scrub_mapping(manifest)


def write_source_artifacts(
    out_dir: Path,
    frames: Mapping[str, pd.DataFrame],
    *,
    source: str,
    parameters: Mapping[str, Any] | None = None,
    extra_files: Sequence[str] = (),
    core_root: Path | None = None,
    extra_protected: Sequence[Path] | None = None,
    manifest_name: str = "manifest.json",
) -> dict:
    """Schreibt normierte CSVs + Manifest an einen geschützten Artefaktpfad."""
    target_dir = config_guard.assert_writable_target(
        Path(out_dir),
        Path(core_root) if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    artifact_paths: dict[str, Path] = {}
    rows_by_path: dict[str, int] = {}
    for filename in sorted(frames):
        frame = frames[filename]
        path = target_dir / filename
        write_dataframe_csv(frame, path)
        artifact_paths[filename] = path
        rows_by_path[filename] = int(len(frame))
    for rel_name in sorted(extra_files):
        path = target_dir / rel_name
        if not path.is_file():
            continue
        rel_posix = path.relative_to(target_dir).as_posix()
        artifact_paths[rel_posix] = path
    manifest = build_manifest(
        target_dir,
        artifact_paths,
        source=source,
        parameters=parameters,
        rows_by_path=rows_by_path,
        manifest_name=manifest_name,
    )
    write_json_deterministic(manifest, target_dir / manifest_name)
    return manifest


def dataframe_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return frame.to_dict("records")


def parse_float(value: Any) -> float:
    return _finite_number(value)


def parse_int(value: Any, default: int | None = None) -> int | None:
    if value is None:
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            number = float(text)
        except ValueError:
            return default
    else:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return default
    if not math.isfinite(number):
        return default
    return int(number)


def default_study_period() -> tuple[str, str]:
    """Liest den Default-Studienzeitraum aus config/data_sources.yaml (Fallback Konstanten)."""
    config_path = Path(__file__).resolve().parents[3] / "config" / "data_sources.yaml"
    try:
        payload = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        period = payload["defaults"]["period"]
        start = str(period["start"]).strip()
        end = str(period["end"]).strip()
        if is_valid_iso_date(start) and is_valid_iso_date(end) and start <= end:
            return start, end
    except Exception:  # noqa: BLE001 - Fallback auf feste Defaults
        pass
    return DEFAULT_STUDY_START, DEFAULT_STUDY_END


def utc_date_text(value: Any) -> str:
    parsed = to_utc_timestamp(value)
    if pd.isna(parsed):
        return ""
    return parsed.strftime("%Y-%m-%d")


def is_valid_iso_date(value: Any) -> bool:
    text = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def iso_date_text(value: Any) -> str:
    """Normalisiert ein Datum (YYYY-MM-DD) ohne Zeitzonenverschiebung."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if is_valid_iso_date(text):
        return text
    try:
        parsed = pd.to_datetime(text, errors="coerce")
    except (TypeError, ValueError):
        return ""
    if pd.isna(parsed):
        return ""
    if getattr(parsed, "tzinfo", None) is not None:
        parsed = parsed.tz_convert(timezone.utc)
    return parsed.strftime("%Y-%m-%d")
