"""Vertragstests für den realen A42-Thesis-Simulationslauf (T42.1–T42.12).

Die realen Laufartefakte liegen gitignored unter ``artifacts/``. Reine
Artefakt-Checks werden in einem frischen Checkout ohne Artefakte übersprungen;
Konfigurations-, Hash-, Secret- und Doku-Verträge laufen immer. Keine
Netzaufrufe, keine Secret-Werte in Ausgaben oder Assertions.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

from vol_pipeline import thesis_rules
from vol_pipeline.sources import dolt_options_loader
from vol_pipeline.thesis_simulation import (
    MANIFEST_JSON,
    META_JSON,
    PNGS,
    PORTFOLIO_CSV,
    REPORT_MD,
    SUMMARY_CSV,
    TRADES_CSV,
    TRADES_JSON,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
SOURCES_DIR = ARTIFACTS_DIR / "sources"
THESIS_DIR = ARTIFACTS_DIR / "thesis"
SIM_QUANTLIB_DIR = THESIS_DIR / "simulation_quantlib"
SIM_QUANTLIB_REPRO_DIR = THESIS_DIR / "simulation_quantlib_repro"
SIM_MARKET_MID_DIR = THESIS_DIR / "simulation_market_mid"
SIM_MARKET_MID_REPRO_DIR = THESIS_DIR / "simulation_market_mid_repro"

RULES_PATH = PROJECT_ROOT / "config" / "thesis_rules.yaml"
DATA_SOURCES_PATH = PROJECT_ROOT / "config" / "data_sources.yaml"

EXPECTED_RULES_PRE_REGISTRATION_HASH = (
    "7d8b0ca8aafce2d659ec42818f38e0082edd787b3aa9059d26200dfe1c8b8389"
)
EXPECTED_RULES_FILE_SHA256 = (
    "4b870aaac798f2d6702a90f8e985671533f31302b5dde34ca01be1d600af0dc7"
)

EXPECTED_EARNINGS_TICKERS = (
    "AAPL",
    "AMZN",
    "GOOG",
    "JNJ",
    "JPM",
    "MSFT",
    "NVDA",
    "V",
)
EXPECTED_ETFS = ("SPY", "QQQ")
EXPECTED_UNIVERSE = EXPECTED_EARNINGS_TICKERS + EXPECTED_ETFS
STUDY_START = "2021-01-01"
STUDY_END = "2026-11-04"

TEXT_SUFFIXES = {
    ".csv",
    ".json",
    ".md",
    ".txt",
    ".tsv",
    ".yaml",
    ".yml",
    ".log",
}
PROTECTED_PATH_PREFIXES = (
    "rl_trader",
    "raw_data",
    "prepared_data",
    "runs",
    "production_models",
)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SENSITIVE_ENV_KEY = re.compile(
    r"(?i)(?:api[_-]?key|key[_-]?id|secret|token|password|passwd|credential)"
)
_KEY_ASSIGNMENT = re.compile(
    r"\b(APCA_API_KEY_ID|APCA_API_SECRET_KEY)\b"
    r"\s*[\"']?\s*[:=]\s*[\"']?([^\s\"',;\]\)}]+)"
)
_PLACEHOLDER_PARTS = (
    "***",
    "dummy",
    "placeholder",
    "redacted",
    "example",
    "change",
    "your_",
    "<",
    ">",
    "${",
    "...",
    "xxx",
)
_PLACEHOLDER_EXACT = {
    "",
    "required",
    "optional",
    "set",
    "none",
    "null",
    "true",
    "false",
    "env",
    ".env",
    "available",
    "present",
    "value",
    "key",
    "secret",
    "supersecret",
}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(payload, dict), f"{path.name}: JSON-Objekt erwartet"
    return payload


def _read_csv_header(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        return next(reader, [])


def _count_csv_rows(path: Path) -> int:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        next(reader, None)
        return sum(1 for _ in reader)


def _iter_csv_dicts(path: Path) -> Iterator[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            yield row


def _verify_manifest(
    out_dir: Path, manifest_name: str = "manifest.json"
) -> tuple[dict[str, Any], dict[str, str]]:
    manifest_path = out_dir / manifest_name
    assert manifest_path.is_file(), f"Manifest fehlt: {manifest_path}"
    manifest = _load_json(manifest_path)
    assert manifest.get("manifest_version") == "1.0"
    entries = manifest.get("artifacts")
    assert isinstance(entries, list) and entries, f"{manifest_name}: keine Artefakte"
    base = out_dir.resolve()
    hashes: dict[str, str] = {}
    for entry in entries:
        assert isinstance(entry, dict)
        rel_path = entry.get("path")
        digest = entry.get("sha256")
        assert isinstance(rel_path, str) and rel_path, f"{manifest_name}: Pfad fehlt"
        assert isinstance(digest, str) and _HEX64.fullmatch(digest), (
            f"{manifest_name}: ungültiger SHA-256 für {rel_path}"
        )
        target = (out_dir / rel_path).resolve()
        assert target.is_relative_to(base), (
            f"{manifest_name}: Pfad verlässt Artefaktordner: {rel_path}"
        )
        assert target.is_file(), f"{manifest_name}: Artefakt fehlt: {rel_path}"
        assert _sha256_file(target) == digest, (
            f"{manifest_name}: SHA-256-Mismatch für {rel_path}"
        )
        if "bytes" in entry:
            assert int(entry["bytes"]) == target.stat().st_size, (
                f"{manifest_name}: Byte-Größe falsch für {rel_path}"
            )
        hashes[rel_path] = digest
    return manifest, hashes


def _png_phys_dpi(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n"), f"{path.name}: kein PNG-Signature"
    index = 8
    while index + 8 <= len(data):
        length = int.from_bytes(data[index : index + 4], "big")
        kind = data[index + 4 : index + 8]
        if kind == b"pHYs":
            assert length >= 9
            x = int.from_bytes(data[index + 8 : index + 12], "big")
            y = int.from_bytes(data[index + 12 : index + 16], "big")
            unit = data[index + 16]
            assert unit == 1, f"{path.name}: pHYs-Einheit nicht Meter"
            return int(x / 39.3701 + 0.5), int(y / 39.3701 + 0.5)
        index += 12 + length
    raise AssertionError(f"{path.name}: pHYs-Chunk fehlt")


def _date_part(value: Any) -> str:
    return str(value or "").strip()[:10]


def _count_plan_value(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, list):
        if value and all(isinstance(item, Mapping) for item in value):
            if all(isinstance(item.get("dates"), list) for item in value):
                return sum(len(item["dates"]) for item in value)
            return len(value)
        if value and all(isinstance(item, (list, tuple)) for item in value):
            return sum(len(item) for item in value)
        return len(value)
    if isinstance(value, Mapping):
        if isinstance(value.get("dates"), list):
            tickers = value.get("tickers")
            if isinstance(tickers, list):
                return len(value["dates"]) * len(tickers)
            return len(value["dates"])
        if value and all(isinstance(item, (list, tuple)) for item in value.values()):
            return sum(len(item) for item in value.values())
        if value and all(isinstance(item, Mapping) for item in value.values()):
            counts = [_count_plan_value(item) for item in value.values()]
            if all(count is not None for count in counts):
                return sum(int(count) for count in counts if count is not None)
        if value and all(
            isinstance(item, int) and not isinstance(item, bool)
            for item in value.values()
        ):
            return sum(int(item) for item in value.values())
    return None


def _planned_coverage_rows(manifest: Mapping[str, Any]) -> int | None:
    parameters = manifest.get("parameters")
    containers: list[Mapping[str, Any]] = [manifest]
    if isinstance(parameters, Mapping):
        containers.append(parameters)
    keys = (
        "date_plan",
        "dates_by_ticker",
        "date_plan_rows",
        "planned_rows",
        "coverage_plan_rows",
        "total_date_plan_rows",
    )
    for container in containers:
        for key in keys:
            if key in container:
                total = _count_plan_value(container[key])
                if total is not None:
                    return total
    return None


def _read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        if not path.is_file():
            return values
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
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
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _collect_secret_values() -> dict[str, str]:
    """Sammelt sensitive Werte aus ENV/.env; Labels, niemals Werte ausgeben."""
    secrets: dict[str, str] = {}
    for env_path in (REPO_ROOT / ".env", PROJECT_ROOT / ".env"):
        for key, value in _read_dotenv(env_path).items():
            if not value or len(value) < 8:
                continue
            if _SENSITIVE_ENV_KEY.search(key):
                secrets[f"{env_path.relative_to(REPO_ROOT)}:{key}"] = value
    for key, value in os.environ.items():
        if not value or len(value) < 8:
            continue
        if key.startswith(("APCA_", "ALPHA_VANTAGE_")) or (
            _SENSITIVE_ENV_KEY.search(key) and key.upper().endswith("_API_KEY")
        ):
            secrets[f"env:{key}"] = value
    return secrets


def _scan_files() -> list[Path]:
    files: list[Path] = []
    explicit_paths = (
        REPO_ROOT / "wissen" / "projekt" / "thesis-simulation-lauf.md",
        REPO_ROOT / "wissen" / "log.md",
        REPO_ROOT / "wissen" / "entscheidungen" / "log.md",
        REPO_ROOT / "wissen" / "features.md",
        REPO_ROOT
        / "wissen"
        / "features"
        / "f32-thesis-simulationslauf-reale-daten.md",
        REPO_ROOT / "wissen" / "aufgaben" / "index.md",
        PROJECT_ROOT / "docs" / "THESIS_DATA_SOURCES.md",
        PROJECT_ROOT / "docs" / "THESIS_SIMULATION.md",
        PROJECT_ROOT / "src" / "vol_pipeline" / "sources" / "dolt_options_loader.py",
        PROJECT_ROOT / "src" / "vol_pipeline" / "thesis_event_study.py",
        PROJECT_ROOT / "src" / "vol_pipeline" / "thesis_simulation.py",
        PROJECT_ROOT / "tests" / "test_thesis_data_sources.py",
        PROJECT_ROOT / "tests" / "test_thesis_event_study.py",
        PROJECT_ROOT / "tests" / "test_thesis_pricing_journal_stress.py",
        PROJECT_ROOT / "tests" / "test_thesis_real_run_contract.py",
    )
    for path in explicit_paths:
        if path.is_file():
            files.append(path)
    aufgaben_dir = REPO_ROOT / "wissen" / "aufgaben"
    if aufgaben_dir.is_dir():
        files.extend(sorted(aufgaben_dir.glob("a42-*.md")))
    if SOURCES_DIR.is_dir():
        for path in sorted(SOURCES_DIR.rglob("*")):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
                files.append(path)
    if THESIS_DIR.is_dir():
        for sim_dir in sorted(THESIS_DIR.glob("simulation_*")):
            if not sim_dir.is_dir():
                continue
            for path in sorted(sim_dir.rglob("*")):
                if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
                    files.append(path)
    return files


def _looks_like_placeholder(value: str) -> bool:
    cleaned = value.strip().strip("\"'`")
    if not cleaned:
        return True
    lowered = cleaned.lower()
    if lowered in _PLACEHOLDER_EXACT:
        return True
    if any(part in lowered for part in _PLACEHOLDER_PARTS):
        return True
    return len(cleaned) < 8


def _display_path(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _git_changed_paths() -> list[str]:
    """Liefert geänderte/untracked Pfade relativ zur Repo-Wurzel; leer ohne Git."""
    if not (REPO_ROOT / ".git").exists():
        return []
    result = subprocess.run(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "git status fehlgeschlagen: " + (result.stderr or "").strip()
    )
    paths: list[str] = []
    tokens = result.stdout.split("\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if not token or len(token) < 4:
            continue
        status = token[:2]
        paths.append(token[3:])
        if "R" in status or "C" in status:
            if index < len(tokens) and tokens[index]:
                paths.append(tokens[index])
                index += 1
    return paths


def _assert_no_protected_path_changes() -> None:
    changed = []
    for raw_path in _git_changed_paths():
        normalized = raw_path.replace("\\", "/")
        parts = [part for part in normalized.split("/") if part not in ("", ".")]
        if parts and parts[0] in PROTECTED_PATH_PREFIXES:
            changed.append(normalized)
    assert not changed, (
        "Geschützte Pfade wurden geändert: " + ", ".join(sorted(set(changed)))
    )


def _assert_byte_identical_runs(base_dir: Path, repro_dir: Path, mode: str) -> None:
    text_artifacts = (
        TRADES_CSV,
        TRADES_JSON,
        SUMMARY_CSV,
        PORTFOLIO_CSV,
        REPORT_MD,
        META_JSON,
        MANIFEST_JSON,
    )
    for name in (*text_artifacts, *PNGS):
        left = base_dir / name
        right = repro_dir / name
        assert left.is_file(), f"{mode}: {name} fehlt im Basislauf"
        assert right.is_file(), f"{mode}: {name} fehlt im Repro-Lauf"
        assert left.read_bytes() == right.read_bytes(), (
            f"{mode}: nicht byte-identisch: {name}"
        )
    manifest_a, _ = _verify_manifest(base_dir, MANIFEST_JSON)
    manifest_b, _ = _verify_manifest(repro_dir, MANIFEST_JSON)
    hashes_a = {entry["path"]: entry["sha256"] for entry in manifest_a["artifacts"]}
    hashes_b = {entry["path"]: entry["sha256"] for entry in manifest_b["artifacts"]}
    assert hashes_a == hashes_b, f"{mode}: Manifest-Hashes weichen ab"
    assert manifest_a.get("rules_pre_registration_hash") == manifest_b.get(
        "rules_pre_registration_hash"
    )
    params_a = manifest_a.get("parameters") or {}
    params_b = manifest_b.get("parameters") or {}
    assert params_a.get("pricing_mode") == params_b.get("pricing_mode") == mode


# T42.1


def test_a42_source_register_and_universe_contract() -> None:
    """T42.1: Quellen-Register, universelles Studienfenster und DoltHub-Provenienz."""
    assert DATA_SOURCES_PATH.is_file()
    payload = yaml.safe_load(DATA_SOURCES_PATH.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    period = payload["defaults"]["period"]
    assert period["start"] == STUDY_START
    assert period["end"] == STUDY_END
    universe = payload["defaults"]["universe"]
    earnings = list(universe["earnings_tickers"])
    assert len(earnings) == 8
    assert set(earnings) == set(EXPECTED_EARNINGS_TICKERS)
    assert set(EXPECTED_ETFS) <= set(universe["etf_references"])
    sources = payload["sources"]
    required_sources = (
        "dolt_options",
        "alpaca_indicative",
        "yahoo",
        "sec_edgar",
        "cboe_vix",
    )
    for name in required_sources:
        assert name in sources, f"Quelle fehlt im Register: {name}"
        assert sources[name].get("enabled") is True, f"Quelle nicht aktiv: {name}"
    dolt = sources["dolt_options"]
    provenance = dolt["provenance"]
    assert provenance["redistribution"] == "not_allowed"
    assert "dolthub" in str(provenance.get("origin", "")).lower()
    expected_dirs = {
        "dolt_options": "artifacts/sources/dolt_options",
        "alpaca_indicative": "artifacts/sources/alpaca_indicative",
        "yahoo": "artifacts/sources/yahoo",
        "sec_edgar": "artifacts/sources/sec_earnings",
        "cboe_vix": "artifacts/sources/cboe_vix",
    }
    for name, relative in expected_dirs.items():
        assert sources[name].get("artifacts_dir") == relative


# T42.2 + T42.11 (Regeln)


def test_a42_rules_frozen_and_unchanged() -> None:
    """T42.2/T42.11: Pre-Registration-Hash und Datei-SHA256 der A38-Regeln."""
    assert RULES_PATH.is_file()
    assert _sha256_file(RULES_PATH) == EXPECTED_RULES_FILE_SHA256
    rules = thesis_rules.load_rules_checked(RULES_PATH)
    assert (
        thesis_rules.pre_registration_hash(rules)
        == EXPECTED_RULES_PRE_REGISTRATION_HASH
    )


# T42.3 + T42.4 + T42.5 + T42.6 (Artefakte)


def test_a42_source_artifacts_present_and_consistent() -> None:
    """T42.3–T42.6: Quellen-CSV/-Manifeste, DoltHub-Coverage und optionale Alpaca-Quelle."""
    if not SOURCES_DIR.is_dir():
        pytest.skip("artifacts/sources fehlt (frischer Checkout ohne reale Laufartefakte)")

    # SEC-Earnings
    sec_dir = SOURCES_DIR / "sec_earnings"
    sec_manifest, sec_hashes = _verify_manifest(sec_dir)
    assert "earnings_events.csv" in sec_hashes
    sec_csv = sec_dir / "earnings_events.csv"
    sec_header = _read_csv_header(sec_csv)
    for column in ("timestamp", "ticker", "session"):
        assert column in sec_header, f"sec_earnings: Spalte fehlt: {column}"
    sec_rows = list(_iter_csv_dicts(sec_csv))
    assert sec_rows
    sec_tickers = {
        str(row.get("ticker") or "").strip().upper()
        for row in sec_rows
        if str(row.get("ticker") or "").strip()
    }
    assert sec_tickers == set(EXPECTED_EARNINGS_TICKERS)
    sec_dates = [_date_part(row.get("timestamp")) for row in sec_rows]
    assert all(sec_dates), "sec_earnings: leerer Timestamp"
    assert min(sec_dates) >= STUDY_START
    assert max(sec_dates) <= STUDY_END
    assert all(str(row.get("session") or "").strip() for row in sec_rows)
    assert sec_manifest.get("source") == "sec_edgar_earnings"

    # Yahoo OHLCV + VIX
    yahoo_dir = SOURCES_DIR / "yahoo"
    yahoo_manifest, yahoo_hashes = _verify_manifest(yahoo_dir)
    assert {"ohlcv.csv", "vix.csv"} <= set(yahoo_hashes)
    ohlcv_csv = yahoo_dir / "ohlcv.csv"
    ohlcv_header = _read_csv_header(ohlcv_csv)
    for column in ("timestamp", "ticker", "open", "high", "low", "close"):
        assert column in ohlcv_header, f"yahoo/ohlcv.csv: Spalte fehlt: {column}"
    ohlcv_rows = list(_iter_csv_dicts(ohlcv_csv))
    assert ohlcv_rows
    ohlcv_tickers = {
        str(row.get("ticker") or "").strip().upper()
        for row in ohlcv_rows
        if str(row.get("ticker") or "").strip()
    }
    assert ohlcv_tickers == set(EXPECTED_UNIVERSE)
    ohlcv_dates = [_date_part(row.get("timestamp")) for row in ohlcv_rows]
    assert min(ohlcv_dates) >= STUDY_START
    assert max(ohlcv_dates) == STUDY_END
    vix_csv = yahoo_dir / "vix.csv"
    vix_header = _read_csv_header(vix_csv)
    assert "close" in vix_header
    vix_rows = list(_iter_csv_dicts(vix_csv))
    assert vix_rows
    vix_dates = [
        _date_part(row.get("date") or row.get("timestamp")) for row in vix_rows
    ]
    assert max(vix_dates) >= STUDY_END
    assert yahoo_manifest.get("source") == "yahoo_cboe"

    # DoltHub EOD-Optionsketten + Coverage-/Lückenmatrix
    dolt_dir = SOURCES_DIR / "dolt_options"
    dolt_manifest, dolt_hashes = _verify_manifest(dolt_dir)
    assert "option_chain.csv" in dolt_hashes
    assert "coverage_matrix.csv" in dolt_hashes
    chain_csv = dolt_dir / "option_chain.csv"
    chain_header = _read_csv_header(chain_csv)
    missing_columns = [
        column for column in dolt_options_loader.OPTION_COLUMNS if column not in chain_header
    ]
    assert not missing_columns, f"dolt_options/option_chain.csv: Spalten fehlen: {missing_columns}"
    assert _count_csv_rows(chain_csv) > 0
    chain_sources = {
        str(row.get("source") or "").strip()
        for row in _iter_csv_dicts(chain_csv)
        if str(row.get("source") or "").strip()
    }
    assert chain_sources == {"dolt_options"}
    assert dolt_manifest.get("source") == "dolt_options"
    dolt_params = dolt_manifest.get("parameters") or {}
    assert dolt_params.get("source") == "dolt_options"
    dolt_provenance = dolt_params.get("provenance") or dolt_manifest.get("provenance")
    if isinstance(dolt_provenance, Mapping):
        assert dolt_provenance.get("redistribution") == "not_allowed"

    coverage_csv = dolt_dir / "coverage_matrix.csv"
    coverage_header = _read_csv_header(coverage_csv)
    for column in ("ticker", "date", "rows", "spread_median", "iv_nan", "delta_nan"):
        assert column in coverage_header, f"coverage_matrix.csv: Spalte fehlt: {column}"
    coverage_rows = list(_iter_csv_dicts(coverage_csv))
    assert coverage_rows
    coverage_counts = [int(float(row.get("rows") or 0)) for row in coverage_rows]
    assert any(count == 0 for count in coverage_counts), (
        "coverage_matrix.csv muss mindestens einen 0-Zeilen-Tag ausweisen"
    )
    planned_rows = _planned_coverage_rows(dolt_manifest)
    assert planned_rows is not None, (
        "dolt_options/manifest.json muss den date_plan (oder geplante Zeilen) ausweisen"
    )
    assert len(coverage_rows) == planned_rows

    # Optionale Alpaca-Indicative-Quelle
    alpaca_dir = SOURCES_DIR / "alpaca_indicative"
    if alpaca_dir.is_dir():
        alpaca_manifest, alpaca_hashes = _verify_manifest(alpaca_dir)
        for name in ("contracts.csv", "bars.csv", "trades.csv", "snapshots.csv"):
            assert name in alpaca_hashes, f"alpaca_indicative: Artefakt fehlt: {name}"
            assert _count_csv_rows(alpaca_dir / name) > 0
        assert alpaca_manifest.get("source") == "alpaca_indicative"
        alpaca_params = alpaca_manifest.get("parameters") or {}
        assert alpaca_params.get("feed") == "indicative"
        snapshots_header = _read_csv_header(alpaca_dir / "snapshots.csv")
        if "feed" in snapshots_header:
            feeds = {
                str(row.get("feed") or "").strip()
                for row in _iter_csv_dicts(alpaca_dir / "snapshots.csv")
                if str(row.get("feed") or "").strip()
            }
            assert feeds == {"indicative"}


# T42.2 (Secret-Scan)


def test_a42_secret_scan_sources_and_docs() -> None:
    """T42.2: Keine Secrets in Quellen-/Laufartefakten, Aufgaben- oder Projektdoku."""
    secret_values = _collect_secret_values()
    found_secrets: set[str] = set()
    found_assignments: set[str] = set()
    for path in _scan_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        relative = _display_path(path)
        for label, value in secret_values.items():
            if value and value in text:
                found_secrets.add(f"{label} in {relative}")
        for match in _KEY_ASSIGNMENT.finditer(text):
            key_name = match.group(1)
            assigned = match.group(2)
            if _looks_like_placeholder(assigned):
                continue
            found_assignments.add(f"{key_name} in {relative}")
    if found_secrets:
        pytest.fail(
            "Secret-Werte in gescannten Dateien gefunden: "
            + "; ".join(sorted(found_secrets))
        )
    if found_assignments:
        pytest.fail(
            "Echte APCA-Key-Zuweisung in gescannten Dateien gefunden: "
            + "; ".join(sorted(found_assignments))
        )


# T42.7


def test_a42_simulation_artifacts_complete_and_meta() -> None:
    """T42.7: Vollständige quantlib_theory-Artefakte inkl. 300-DPI-PNGs, Meta und Manifest."""
    if not SIM_QUANTLIB_DIR.is_dir():
        pytest.skip("artifacts/thesis/simulation_quantlib fehlt")

    expected_artifacts = (
        TRADES_CSV,
        TRADES_JSON,
        SUMMARY_CSV,
        PORTFOLIO_CSV,
        REPORT_MD,
        META_JSON,
        MANIFEST_JSON,
        *PNGS,
    )
    for name in expected_artifacts:
        assert (SIM_QUANTLIB_DIR / name).is_file(), f"Simulationsartefakt fehlt: {name}"

    manifest, manifest_hashes = _verify_manifest(SIM_QUANTLIB_DIR, MANIFEST_JSON)
    assert manifest.get("source") == "thesis_simulation"
    assert manifest.get("rules_pre_registration_hash") == EXPECTED_RULES_PRE_REGISTRATION_HASH
    manifest_params = manifest.get("parameters") or {}
    assert manifest_params.get("pricing_mode") == "quantlib_theory"
    expected_hashed = {
        TRADES_CSV,
        TRADES_JSON,
        SUMMARY_CSV,
        PORTFOLIO_CSV,
        REPORT_MD,
        META_JSON,
        *PNGS,
    }
    assert expected_hashed <= set(manifest_hashes)

    for name in PNGS:
        assert _png_phys_dpi(SIM_QUANTLIB_DIR / name) == (300, 300)

    meta = _load_json(SIM_QUANTLIB_DIR / META_JSON)
    assert meta.get("pricing_mode") == "quantlib_theory"
    assert meta.get("quantlib_version") == "1.44.1"
    assert str(meta.get("pricing_engine") or "").strip()
    assert meta.get("rules_pre_registration_hash") == EXPECTED_RULES_PRE_REGISTRATION_HASH
    assert isinstance(meta.get("exit_status"), int)
    assert meta.get("exit_status") == 0

    input_hashes = meta.get("input_hashes")
    assert isinstance(input_hashes, list) and input_hashes
    input_labels: dict[str, str] = {}
    for entry in input_hashes:
        assert isinstance(entry, dict)
        label = entry.get("path")
        digest = entry.get("sha256")
        assert isinstance(label, str) and label
        assert isinstance(digest, str) and _HEX64.fullmatch(digest)
        input_labels[label] = digest
    assert {"earnings", "ohlcv", "vix"} <= set(input_labels)
    chain_csv = SOURCES_DIR / "dolt_options" / "option_chain.csv"
    if chain_csv.is_file() and _count_csv_rows(chain_csv) > 0:
        assert "option_chain" in input_labels

    counts = meta.get("counts")
    assert isinstance(counts, dict)
    for key in ("events", "candidates", "trades", "skipped"):
        assert key in counts
        assert isinstance(counts[key], int) and counts[key] >= 0
    assert isinstance(meta.get("skipped"), list)
    stress = meta.get("stress")
    assert isinstance(stress, dict)
    assert stress.get("ex_ante_only_data_until_entry") is True
    assert "max_extreme_event_loss_pct" in stress
    assert isinstance(stress.get("structures"), list)

    trades_header = _read_csv_header(SIM_QUANTLIB_DIR / TRADES_CSV)
    assert "fill_is_theoretical" in trades_header
    assert "pricing_mode" in trades_header
    trade_rows = list(_iter_csv_dicts(SIM_QUANTLIB_DIR / TRADES_CSV))
    assert counts["trades"] == len(trade_rows)
    for row in trade_rows:
        assert str(row.get("pricing_mode") or "").strip() == "quantlib_theory"
        if str(row.get("pricing_mode") or "").strip() == "quantlib_theory":
            assert str(row.get("fill_is_theoretical") or "").strip().lower() == "true"

    report = (SIM_QUANTLIB_DIR / REPORT_MD).read_text(encoding="utf-8")
    assert "Datenqualität" in report or "Datenqualitaet" in report
    assert "Pricing-Modus: quantlib_theory" in report
    assert "keine echten Fills" in report
    skipped_reasons = {
        str(entry.get("reason"))
        for entry in meta["skipped"]
        if isinstance(entry, Mapping) and entry.get("reason")
    }
    if skipped_reasons:
        assert "übersprungen" in report
        for reason in skipped_reasons:
            assert reason in report, f"Report weist skipped-Grund nicht aus: {reason}"


# T42.8


def test_a42_determinism_two_runs_byte_identical() -> None:
    """T42.8: Zwei Läufe je Pricing-Modus liefern byte-identische Textartefakte,
    PNGs und Manifest-Hashes."""
    pairs = (
        (SIM_QUANTLIB_DIR, SIM_QUANTLIB_REPRO_DIR, "quantlib_theory"),
        (SIM_MARKET_MID_DIR, SIM_MARKET_MID_REPRO_DIR, "market_mid"),
    )
    present_pairs = [
        (base_dir, repro_dir, mode)
        for base_dir, repro_dir, mode in pairs
        if base_dir.is_dir() or repro_dir.is_dir()
    ]
    if not present_pairs:
        pytest.skip(
            "simulation_quantlib/_repro und simulation_market_mid/_repro fehlen"
        )
    for base_dir, repro_dir, mode in present_pairs:
        assert base_dir.is_dir(), f"{mode}: Basislauf-Verzeichnis fehlt: {base_dir}"
        assert repro_dir.is_dir(), f"{mode}: Repro-Verzeichnis fehlt: {repro_dir}"
        _assert_byte_identical_runs(base_dir, repro_dir, mode)


# T42.9


def test_a42_market_mid_separation_and_skipped() -> None:
    """T42.9: market_mid nutzt Marktquotes, führt fehlende Quotes als skipped und bleibt getrennt."""
    if not SIM_MARKET_MID_DIR.is_dir():
        pytest.skip("artifacts/thesis/simulation_market_mid fehlt")

    meta = _load_json(SIM_MARKET_MID_DIR / META_JSON)
    assert meta.get("pricing_mode") == "market_mid"
    manifest, manifest_hashes = _verify_manifest(SIM_MARKET_MID_DIR, MANIFEST_JSON)
    assert manifest.get("source") == "thesis_simulation"
    assert manifest.get("rules_pre_registration_hash") == EXPECTED_RULES_PRE_REGISTRATION_HASH
    params = manifest.get("parameters") or {}
    assert params.get("pricing_mode") == "market_mid"
    assert TRADES_CSV in manifest_hashes

    skipped = meta.get("skipped")
    assert isinstance(skipped, list)
    reasons = {
        str(entry.get("reason"))
        for entry in skipped
        if isinstance(entry, Mapping) and entry.get("reason")
    }
    quotes_available = False
    for candidate_path in (
        SOURCES_DIR / "dolt_options" / "option_chain.csv",
        SOURCES_DIR / "alpaca_indicative" / "snapshots.csv",
    ):
        try:
            if candidate_path.is_file() and _count_csv_rows(candidate_path) > 0:
                quotes_available = True
        except OSError:
            continue
    if not quotes_available:
        assert "market_mid_requires_quotes" in reasons

    dolt_chain_csv = SOURCES_DIR / "dolt_options" / "option_chain.csv"
    dolt_quotes_available = (
        dolt_chain_csv.is_file() and _count_csv_rows(dolt_chain_csv) > 0
    )
    coverage_csv = SOURCES_DIR / "dolt_options" / "coverage_matrix.csv"
    coverage_incomplete = False
    if dolt_quotes_available and coverage_csv.is_file():
        coverage_incomplete = any(
            int(float(row.get("rows") or 0)) == 0
            for row in _iter_csv_dicts(coverage_csv)
        )
    if dolt_quotes_available and coverage_incomplete:
        assert "market_mid_requires_quotes" in reasons, (
            "market_mid muss fehlende Dolt-Quotes an Tagen mit unvollständiger "
            "Abdeckung als skipped (market_mid_requires_quotes) ausweisen"
        )

    trades_header = _read_csv_header(SIM_MARKET_MID_DIR / TRADES_CSV)
    assert "pricing_mode" in trades_header
    assert "pricing_source" in trades_header
    assert "exit_pricing_source" in trades_header
    assert "fill_is_theoretical" in trades_header
    for row in _iter_csv_dicts(SIM_MARKET_MID_DIR / TRADES_CSV):
        assert str(row.get("pricing_mode") or "").strip() == "market_mid"
        pricing_source = str(row.get("pricing_source") or "").strip()
        assert pricing_source == "dolt_options", (
            "market_mid muss Entry-Fills aus dolt_options beziehen"
        )
        exit_pricing_source = str(row.get("exit_pricing_source") or "").strip()
        assert exit_pricing_source, "exit_pricing_source fehlt"
        fill_raw = str(row.get("fill_is_theoretical") or "").strip().lower()
        assert fill_raw in {"true", "false"}, (
            f"fill_is_theoretical ungültig: {fill_raw!r}"
        )
        expected_fill_is_theoretical = (
            pricing_source == "quantlib_theory"
            or exit_pricing_source == "quantlib_theory"
        )
        assert (fill_raw == "true") is expected_fill_is_theoretical, (
            "fill_is_theoretical muss konservativ das OR aus Entry- und "
            "Exit-Fill sein"
        )
        legs = json.loads(row.get("legs") or "[]")
        assert isinstance(legs, list)
        for leg in legs:
            # Exit-Fallback darf laut A39 auf quantlib_theory zurückfallen;
            # der Entry-Leg (quote_source) darf das nicht.
            assert leg.get("quote_source") != "quantlib_theory"

    if SIM_QUANTLIB_DIR.is_dir():
        quantlib_meta = _load_json(SIM_QUANTLIB_DIR / META_JSON)
        quantlib_manifest, _ = _verify_manifest(SIM_QUANTLIB_DIR, MANIFEST_JSON)
        assert quantlib_meta.get("pricing_mode") == "quantlib_theory"
        quantlib_params = quantlib_manifest.get("parameters") or {}
        assert quantlib_params.get("pricing_mode") == "quantlib_theory"
        for entry in manifest["artifacts"]:
            path = Path(entry["path"])
            assert ".." not in path.parts
            assert "simulation_quantlib" not in path.parts
        for entry in quantlib_manifest["artifacts"]:
            path = Path(entry["path"])
            assert ".." not in path.parts
            assert "simulation_market_mid" not in path.parts


# T42.10 + T42.12


def test_a42_protected_paths_docs_and_index() -> None:
    """T42.10–T42.12: Regeln/Schutzpfade unverändert, Doku, Aufgabenergebnisse und OKF-Logs."""
    assert RULES_PATH.is_file()
    assert _sha256_file(RULES_PATH) == EXPECTED_RULES_FILE_SHA256
    rules = thesis_rules.load_rules_checked(RULES_PATH)
    assert (
        thesis_rules.pre_registration_hash(rules)
        == EXPECTED_RULES_PRE_REGISTRATION_HASH
    )
    _assert_no_protected_path_changes()

    doc_path = REPO_ROOT / "wissen" / "projekt" / "thesis-simulation-lauf.md"
    assert doc_path.is_file(), "OKF-Laufdoku fehlt: wissen/projekt/thesis-simulation-lauf.md"
    doc_text = doc_path.read_text(encoding="utf-8")
    doc_lower = doc_text.lower()
    required_terms = (
        "quantlib_theory",
        "market_mid",
        "dolthub",
        "redistribution",
        "eod",
        "indicative",
        "proxy",
    )
    missing_terms = [term for term in required_terms if term not in doc_lower]
    assert not missing_terms, f"Begriffe fehlen in der Laufdoku: {missing_terms}"
    assert (
        "keine profitabilitätsbehauptung" in doc_lower
        or "keine profitabilitätsaussage" in doc_lower
    ), "Laufdoku muss eine Profitabilitätsbehauptung ausdrücklich ausschließen"
    assert any(token in doc_lower for token in ("sha-256", "sha256", "hash")), (
        "Laufdoku muss Hashes/SHA-256 ausweisen"
    )

    task_path = (
        REPO_ROOT
        / "wissen"
        / "aufgaben"
        / "a42-thesis-simulationslauf-reale-daten.md"
    )
    assert task_path.is_file()
    task_text = task_path.read_text(encoding="utf-8")
    heading = re.search(r"^#+\s*Ergebnisse\s*$", task_text, re.MULTILINE)
    assert heading is not None, "A42-Aufgabe enthält keinen # Ergebnisse-Abschnitt"
    results = task_text[heading.end() :].strip()
    assert results, "A42-Ergebnisse sind leer"
    assert "_Vom `documenter` zu pflegen._" not in results, (
        "A42-Ergebnisse sind noch Platzhalter"
    )
    assert len(re.sub(r"\s+", " ", results)) >= 30, "A42-Ergebnisse ohne Inhalt"

    project_log = (REPO_ROOT / "wissen" / "log.md").read_text(encoding="utf-8")
    decision_log = (
        REPO_ROOT / "wissen" / "entscheidungen" / "log.md"
    ).read_text(encoding="utf-8")
    assert "A42" in project_log
    assert "A42" in decision_log
