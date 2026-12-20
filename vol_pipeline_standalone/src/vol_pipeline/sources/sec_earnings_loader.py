"""SEC-EDGAR-8-K-Item-2.02-Earnings-Loader (Multi-Jahres, UTC, Session-Klassifikation)."""

from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import yaml

from vol_pipeline import config_guard, sec_edgar_events
from vol_pipeline.sources import common

DEFAULT_ARTIFACT_DIR = "artifacts/sources/sec_earnings"
DEFAULT_ARCHIVE_URL = "https://data.sec.gov/submissions/{name}"
NEW_YORK_TZ = ZoneInfo("America/New_York")
EVENT_COLUMNS = list(sec_edgar_events.NEWS_COLUMNS) + ["session", "available_at"]
ARCHIVE_NAME_RE = re.compile(r"^CIK\d{10}-submissions-\d{3}\.json$")


def _default_sec_getter(url: str, headers: dict[str, str]) -> bytes:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def parse_submission_payload(payload: Mapping[str, Any], ticker: str) -> list[dict[str, Any]]:
    """Parst recent- und archive-förmige SEC-Submissions-Payloads über bestehende Helfer."""
    if not isinstance(payload, Mapping):
        return []
    filings = payload.get("filings")
    if isinstance(filings, Mapping) and isinstance(filings.get("recent"), Mapping):
        return sec_edgar_events.parse_submissions(dict(payload), ticker)
    required = ("form", "items", "acceptanceDateTime")
    if all(isinstance(payload.get(key), list) for key in required):
        adapted = {"filings": {"recent": {key: payload.get(key) for key in required}}}
        return sec_edgar_events.parse_submissions(adapted, ticker)
    return []


def classify_session(timestamp: Any) -> str:
    """Klassifiziert einen UTC-Zeitpunkt relativ zum US-Aktienhandel in America/New_York."""
    parsed = common.to_utc_timestamp(timestamp)
    if pd.isna(parsed):
        return "unknown"
    eastern = parsed.tz_convert(NEW_YORK_TZ)
    if eastern.weekday() >= 5:
        return "non_trading_day"
    minutes = eastern.hour * 60 + eastern.minute + eastern.second / 60.0
    if minutes < 9 * 60 + 30:
        return "pre_market"
    if minutes < 16 * 60:
        return "during_market"
    return "after_market"


def attach_sessions(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    sessions = [classify_session(value) for value in result.get("timestamp", [])]
    result["session"] = sessions
    # Point-in-Time: Verfuegbarkeit fuer Joins ist der acceptanceDateTime-UTC-Zeitpunkt.
    result["available_at"] = result.get("timestamp", pd.Series(dtype=str))
    ordered_columns = [column for column in EVENT_COLUMNS if column in result.columns]
    return result[ordered_columns]


def _valid_archive_name(name: str) -> bool:
    text = str(name or "").strip()
    if not text or Path(text).name != text or "/" in text or "\\" in text or ".." in text:
        return False
    return bool(ARCHIVE_NAME_RE.fullmatch(text))


def collect_events(
    *,
    ticker_to_cik: Mapping[str, str],
    tickers: Sequence[str],
    fetch_payload: Callable[[str, str, str], dict[str, Any]],
    max_archive_files: int = 20,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    default_start, default_end = common.default_study_period()
    window_start = start_date or default_start
    window_end = end_date or default_end
    if not common.is_valid_iso_date(window_start) or not common.is_valid_iso_date(window_end):
        raise common.SourceError(
            "SEC date window invalid (YYYY-MM-DD)", common.SOURCE_CONFIG_EXIT
        )
    if window_start > window_end:
        raise common.SourceError(
            "SEC date window start_date > end_date", common.SOURCE_CONFIG_EXIT
        )
    events: dict[tuple[str, str], dict[str, Any]] = {}
    stats = {
        "tickers": 0,
        "recent_payloads": 0,
        "archive_payloads": 0,
        "archive_files_rejected": 0,
        "events_outside_window": 0,
    }
    for ticker in sorted({str(item).strip().upper() for item in tickers if str(item).strip()}):
        cik = ticker_to_cik.get(ticker)
        if not cik:
            continue
        stats["tickers"] += 1
        url = sec_edgar_events.DEFAULT_SUBMISSIONS_URL.format(cik=cik)
        payload = fetch_payload(url, f"submissions_CIK{cik}.json", "submissions")
        stats["recent_payloads"] += 1
        parsed_events = parse_submission_payload(payload, ticker)
        filings = payload.get("filings") if isinstance(payload, Mapping) else None
        files = filings.get("files") if isinstance(filings, Mapping) else None
        if isinstance(files, list):
            names = []
            for entry in files:
                if isinstance(entry, Mapping) and entry.get("name"):
                    names.append(str(entry["name"]))
                elif isinstance(entry, str) and entry.strip():
                    names.append(entry.strip())
            accepted_names: list[str] = []
            for name in sorted(dict.fromkeys(names)):
                if not _valid_archive_name(name):
                    stats["archive_files_rejected"] += 1
                    continue
                accepted_names.append(name)
            for name in accepted_names[: max(0, int(max_archive_files))]:
                archive_url = DEFAULT_ARCHIVE_URL.format(name=name)
                archive_payload = fetch_payload(archive_url, name, "archive")
                stats["archive_payloads"] += 1
                parsed_events.extend(parse_submission_payload(archive_payload, ticker))
        for event in parsed_events:
            event_timestamp = event.get("timestamp")
            event_date = common.utc_date_text(common.to_utc_timestamp(event_timestamp))
            if not event_date or event_date < window_start or event_date > window_end:
                stats["events_outside_window"] += 1
                continue
            key = (str(event.get("ticker", "")), str(event.get("timestamp", "")))
            if key not in events:
                events[key] = dict(event)
    ordered = sorted(
        events.values(), key=lambda item: (str(item.get("timestamp", "")), str(item.get("ticker", "")))
    )
    return ordered, stats


def run_sec_earnings_loader(
    out_dir: Path,
    *,
    tickers: Sequence[str],
    getter: Callable[[str, dict[str, str]], bytes],
    user_agent: str,
    config: Mapping[str, Any] | None = None,
    cache_dir: Path | None = None,
    min_interval_seconds: float = 0.2,
    max_archive_files: int = 20,
    start_date: str | None = None,
    end_date: str | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Lädt Multi-Jahres-8-K-2.02-Events im Studienfenster inkl. Archivdateien + Manifest."""
    agent = str(user_agent or "").strip()
    if not agent:
        raise sec_edgar_events.SecError("SEC user agent must not be empty")
    default_start, default_end = common.default_study_period()
    window_start = start_date or default_start
    window_end = end_date or default_end
    if not common.is_valid_iso_date(window_start) or not common.is_valid_iso_date(window_end):
        raise common.SourceError(
            "SEC date window invalid (YYYY-MM-DD)", common.SOURCE_CONFIG_EXIT
        )
    if window_start > window_end:
        raise common.SourceError(
            "SEC date window start_date > end_date", common.SOURCE_CONFIG_EXIT
        )
    target_dir = Path(out_dir)
    cache_root = Path(cache_dir) if cache_dir is not None else target_dir / "cache"
    # Schutzprüfung vor jedem Netzschreiben (Cache + Ziel).
    base_core = Path(core_root) if core_root is not None else Path.cwd()
    try:
        config_guard.assert_writable_target(target_dir, base_core)
        config_guard.assert_writable_target(cache_root, base_core)
    except config_guard.WritableTargetError as exc:
        raise common.SourceError(exc.public_message, common.SOURCE_PROTECTED_EXIT) from None

    def fetch_payload(url: str, cache_name: str, _kind: str) -> dict[str, Any]:
        return sec_edgar_events.fetch_json_cached(
            url,
            cache_root / cache_name,
            user_agent=agent,
            min_interval_seconds=float(min_interval_seconds),
            getter=getter,
            sleeper=sleeper,
            clock=clock,
            core_root=base_core,
        )

    company_cache = cache_root / "company_tickers.json"
    try:
        company_payload = sec_edgar_events.fetch_json_cached(
            sec_edgar_events.DEFAULT_COMPANY_TICKERS_URL,
            company_cache,
            user_agent=agent,
            min_interval_seconds=float(min_interval_seconds),
            getter=getter,
            sleeper=sleeper,
            clock=clock,
            core_root=base_core,
        )
        ticker_to_cik = sec_edgar_events.parse_company_tickers(company_payload)
    except (sec_edgar_events.SecError, ValueError) as exc:
        raise common.SourceError(f"SEC error: {common.scrub_text(exc)}") from None

    ticker_list = [str(item).strip().upper() for item in tickers if str(item).strip()]
    missing = [ticker for ticker in ticker_list if ticker not in ticker_to_cik]
    if missing:
        raise common.SourceError(
            "SEC unknown ticker(s): " + ", ".join(sorted(set(missing)))
        )
    events, stats = collect_events(
        ticker_to_cik=ticker_to_cik,
        tickers=ticker_list,
        fetch_payload=fetch_payload,
        max_archive_files=max_archive_files,
        start_date=window_start,
        end_date=window_end,
    )
    frame = sec_edgar_events.build_events_dataframe(events)
    frame = attach_sessions(frame)
    frames = {"earnings_events.csv": frame}
    extra_files: list[str] = []
    try:
        relative_cache = cache_root.resolve().relative_to(target_dir.resolve())
        for cache_file in sorted(cache_root.glob("*.json")):
            extra_files.append((relative_cache / cache_file.name).as_posix())
    except ValueError:
        extra_files = []
    manifest = common.write_source_artifacts(
        target_dir,
        frames,
        source="sec_edgar_earnings",
        parameters={
            "tickers": sorted(set(ticker_list)),
            "event_type": "earnings_8k",
            "direction": 0,
            "confidence": 1.0,
            "session_timezone": "America/New_York",
            "archive_enabled": True,
            "max_archive_files": int(max_archive_files),
            "start_date": window_start,
            "end_date": window_end,
            "date_filter_field": "timestamp (acceptanceDateTime UTC, inklusiv)",
            "available_at_column": "available_at (acceptanceDateTime UTC)",
            "time_source": "acceptanceDateTime UTC",
            "user_agent_configured": True,
            "stats": stats,
        },
        extra_files=extra_files,
        core_root=base_core,
    )
    return {
        "manifest": manifest,
        "events": frame,
        "rows": int(len(frame)),
        "stats": stats,
    }


def load_config(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


def resolve_user_agent(config: Mapping[str, Any] | None = None) -> str:
    return sec_edgar_events.resolve_sec_user_agent(
        dict(config) if isinstance(config, Mapping) else None
    )


def _split_tickers(value: str) -> list[str]:
    return [part.strip().upper() for part in re.split(r"[,;]", value) if part.strip()]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sec_earnings_loader")
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--tickers", required=True)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--max-archive-files", type=int, default=20)
    parser.add_argument("--min-interval-seconds", type=float, default=0.2)
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config) if args.config is not None else {}
        user_agent = resolve_user_agent(config)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"sec_earnings config error: {common.scrub_text(exc)} (Exit 1)\n")
        return common.SOURCE_CONFIG_EXIT
    try:
        result = run_sec_earnings_loader(
            args.out_dir,
            tickers=_split_tickers(args.tickers),
            getter=_default_sec_getter,
            user_agent=user_agent,
            config=config,
            cache_dir=args.cache_dir,
            min_interval_seconds=args.min_interval_seconds,
            max_archive_files=args.max_archive_files,
            start_date=args.start_date,
            end_date=args.end_date,
        )
    except common.SourceError as exc:
        sys.stderr.write(
            f"sec_earnings error: {common.scrub_text(exc)} (Exit {exc.exit_code})\n"
        )
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"sec_earnings error: {common.scrub_text(exc)} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"sec_earnings_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
