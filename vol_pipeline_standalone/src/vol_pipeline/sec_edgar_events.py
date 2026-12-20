"""SEC-EDGAR-Adapter: CIK-Mapping, 8-K-Item-2.02-Events, Cache, Pacing, CSV-Vertrag."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import os
import re
import sys
import time
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from vol_pipeline import config_guard

DEFAULT_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
DEFAULT_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
NEWS_COLUMNS = (
    "timestamp",
    "ticker",
    "direction",
    "sentiment",
    "event_type",
    "confidence",
    "headline",
)
SEC_TRANSPORT_EXIT = 10

_LAST_REQUEST_AT: float | None = None


class SecError(Exception):
    exit_code = SEC_TRANSPORT_EXIT

    def __init__(self, public_message: str) -> None:
        self.public_message = str(public_message)
        super().__init__(self.public_message)


def _reset_pacing() -> None:
    global _LAST_REQUEST_AT
    _LAST_REQUEST_AT = None


def resolve_sec_user_agent(
    config: dict | None = None, env: Mapping[str, str] | None = None
) -> str:
    environment = os.environ if env is None else env
    for name in ("SEC_EDGAR_USER_AGENT", "SEC_USER_AGENT"):
        value = environment.get(name)
        if value is not None:
            text = str(value).strip()
            if text:
                return text
    if isinstance(config, dict):
        news_cfg = config.get("news")
        if isinstance(news_cfg, dict):
            value = news_cfg.get("sec_user_agent")
            if value is not None:
                text = str(value).strip()
                if text:
                    return text
    raise ValueError(
        "SEC user agent missing (SEC_EDGAR_USER_AGENT/SEC_USER_AGENT/news.sec_user_agent)"
    )


def parse_company_tickers(payload: dict) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("company_tickers payload must be an object")
    mapping: dict[str, str] = {}
    for entry in payload.values():
        if not isinstance(entry, dict):
            continue
        ticker = str(entry.get("ticker") or "").strip().upper()
        cik = entry.get("cik_str")
        if not ticker or cik is None:
            continue
        try:
            cik_int = int(cik)
        except (TypeError, ValueError):
            continue
        mapping[ticker] = str(cik_int).zfill(10)
    return dict(sorted(mapping.items()))


def _parse_acceptance(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_submissions(payload: dict, ticker: str) -> list[dict]:
    if not isinstance(payload, dict):
        raise ValueError("submissions payload must be an object")
    filings = payload.get("filings")
    if not isinstance(filings, dict):
        raise ValueError("submissions payload missing filings")
    recent = filings.get("recent")
    if not isinstance(recent, dict):
        raise ValueError("submissions payload missing filings.recent")
    forms = recent.get("form")
    items_column = recent.get("items")
    acceptance = recent.get("acceptanceDateTime")
    if not all(isinstance(column, list) for column in (forms, items_column, acceptance)):
        raise ValueError("submissions recent missing required columns")

    normalized_ticker = str(ticker).strip().upper()
    events: dict[tuple[str, str], dict] = {}
    count = min(len(forms), len(items_column), len(acceptance))
    for index in range(count):
        form = str(forms[index] or "").strip()
        if form != "8-K":
            continue
        raw_items = items_column[index]
        if raw_items is None:
            continue
        item_tokens = [part.strip() for part in str(raw_items).split(",")]
        if "2.02" not in item_tokens:
            continue
        timestamp = _parse_acceptance(acceptance[index])
        if timestamp is None:
            continue
        key = (normalized_ticker, timestamp)
        if key in events:
            continue
        events[key] = {
            "timestamp": timestamp,
            "ticker": normalized_ticker,
            "direction": 0,
            "sentiment": "",
            "event_type": "earnings_8k",
            "confidence": 1.0,
            "headline": "8-K Item 2.02",
        }
    return sorted(events.values(), key=lambda row: (row["timestamp"], row["ticker"]))


def _default_sec_getter(url: str, headers: dict[str, str]) -> bytes:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _read_cache(cache_path: Path) -> dict | None:
    try:
        if not cache_path.is_file():
            return None
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(payload, dict):
        return payload
    return None


def _apply_pacing(
    min_interval_seconds: float,
    clock: Callable[[], float],
    sleeper: Callable[[float], None],
) -> None:
    global _LAST_REQUEST_AT
    now = float(clock())
    last = _LAST_REQUEST_AT
    if last is not None and min_interval_seconds > 0.0:
        elapsed = now - last
        if elapsed < min_interval_seconds:
            wait = min_interval_seconds - elapsed
            sleeper(wait)
            advanced = float(clock())
            if advanced <= last:
                advanced = last + wait
            now = advanced
    _LAST_REQUEST_AT = now


def _write_cache_atomic(cache_path: Path, payload: dict) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_name(cache_path.name + ".tmp")
    data = (
        json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        + "\n"
    ).encode("utf-8")
    try:
        with tmp_path.open("wb") as handle:
            handle.write(data)
        os.replace(tmp_path, cache_path)
    except OSError as exc:
        tmp_path.unlink(missing_ok=True)
        raise SecError(f"SEC cache write failed: {exc}") from None


def fetch_json_cached(
    url: str,
    cache_path: Path,
    *,
    user_agent: str,
    min_interval_seconds: float = 0.2,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    core_root: Path | None = None,
    extra_protected: Sequence[Path] | None = None,
) -> dict:
    agent = str(user_agent or "").strip()
    if not agent:
        raise ValueError("SEC user agent must not be empty")
    target = config_guard.assert_writable_target(
        Path(cache_path),
        core_root if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    cached = _read_cache(target)
    if cached is not None:
        return cached

    clock_fn = clock if clock is not None else time.time
    sleeper_fn = sleeper if sleeper is not None else time.sleep
    getter_fn = getter if getter is not None else _default_sec_getter

    _apply_pacing(float(min_interval_seconds), clock_fn, sleeper_fn)
    headers = {"User-Agent": agent, "Accept-Encoding": "gzip, deflate"}
    try:
        raw = getter_fn(url, headers)
    except SecError:
        raise
    except Exception as exc:
        raise SecError(f"SEC request failed: {exc}") from None
    if isinstance(raw, str):
        raw_bytes = raw.encode("utf-8")
    else:
        raw_bytes = bytes(raw)
    if raw_bytes.startswith(b"\x1f\x8b"):
        try:
            raw_bytes = gzip.decompress(raw_bytes)
        except OSError:
            raise SecError("SEC response is not valid gzip") from None
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise SecError("SEC response is not valid JSON") from None
    if not isinstance(payload, dict):
        raise SecError("SEC response is not a JSON object")
    _write_cache_atomic(target, payload)
    return payload


def _iso_utc(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, pd.Timestamp):
        if pd.isna(value) or value.tzinfo is None:
            return ""
        return value.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    text = str(value).strip()
    if not text:
        return ""
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    if parsed.tzinfo is None:
        return text
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _cell_float(value: Any, default: float) -> float:
    if value is None:
        return default
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            return float(text)
        except ValueError:
            return math.nan
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    if math.isnan(number):
        return default
    return number


def _cell_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        if isinstance(value, float) and math.isnan(value):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def build_events_dataframe(events: list[dict]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for event in events:
        rows.append(
            {
                "timestamp": _iso_utc(event.get("timestamp")),
                "ticker": str(event.get("ticker") or "").strip().upper(),
                "direction": _cell_int(event.get("direction", 0)),
                "sentiment": _cell_text(event.get("sentiment", "")),
                "event_type": str(event.get("event_type") or "earnings_8k"),
                "confidence": _cell_float(event.get("confidence", 1.0), 1.0),
                "headline": str(event.get("headline") or "8-K Item 2.02"),
            }
        )
    rows.sort(key=lambda row: (row["timestamp"], row["ticker"]))
    if not rows:
        return pd.DataFrame(columns=list(NEWS_COLUMNS))
    frame = pd.DataFrame(rows, columns=list(NEWS_COLUMNS))
    frame["direction"] = frame["direction"].astype("int64")
    frame["confidence"] = frame["confidence"].astype("float64")
    return frame


def _format_float_cell(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return ""
        try:
            value = float(text)
        except ValueError:
            return text
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(number) or math.isinf(number):
        return ""
    return f"{number:.6f}"


def _format_int_cell(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        return value.strip()
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def write_news_csv(
    df: pd.DataFrame,
    path: Path,
    *,
    core_root: Path | None = None,
    extra_protected: Sequence[Path] | None = None,
) -> None:
    target = config_guard.assert_writable_target(
        Path(path),
        core_root if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    rows: list[tuple[str, str, str, str, str, str, str]] = []
    for record in df.to_dict("records"):
        rows.append(
            (
                _iso_utc(record.get("timestamp")),
                str(record.get("ticker") or "").strip().upper(),
                _format_int_cell(record.get("direction")),
                _format_float_cell(record.get("sentiment")),
                _cell_text(record.get("event_type")),
                _format_float_cell(record.get("confidence")),
                _cell_text(record.get("headline")),
            )
        )
    rows.sort(key=lambda row: (row[0], row[1]))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(NEWS_COLUMNS))
        writer.writerows(rows)


def _split_ticker_argument(value: str) -> list[str]:
    return [part.strip().upper() for part in re.split(r"[,;]", value) if part.strip()]


def _fixture_getter(fixture_dir: Path) -> Callable[[str, dict[str, str]], bytes]:
    base = Path(fixture_dir)

    def getter(url: str, headers: dict[str, str]) -> bytes:
        if url == DEFAULT_COMPANY_TICKERS_URL or url.endswith("company_tickers.json"):
            path = base / "company_tickers.json"
        else:
            match = re.search(r"CIK(\d+)\.json", url)
            if match is None:
                raise SecError("SEC fixture URL not supported")
            path = base / f"submissions_CIK{match.group(1)}.json"
        try:
            return path.read_bytes()
        except OSError:
            raise SecError(f"SEC fixture missing: {path.name}") from None

    return getter


def run_sec_import(
    config: dict,
    tickers: Sequence[str] | str,
    out_csv: Path,
    *,
    data_root: Path,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    cache_root: Path | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    fixture_dir: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    try:
        user_agent = resolve_sec_user_agent(config, env)
    except ValueError as exc:
        sys.stderr.write(f"SEC config error: {exc} (Exit 1)\n")
        return 1

    config_obj = config if isinstance(config, dict) else {}
    news_cfg = config_obj.get("news")
    if not isinstance(news_cfg, dict):
        news_cfg = {}
    min_interval = float(news_cfg.get("sec_min_request_interval_seconds", 0.2))

    data_root_path = Path(data_root)
    if cache_root is None:
        rel_cache = str(news_cfg.get("sec_cache_dir") or "artifacts/cache/sec")
        cache_root_path = data_root_path / rel_cache
    else:
        cache_root_path = Path(cache_root)

    core_root, extra_protected = config_guard.write_guard_from_config(
        config_obj, data_root_path
    )
    try:
        config_guard.assert_writable_target(
            Path(out_csv),
            core_root,
            extra_protected=extra_protected,
        )
        config_guard.assert_writable_target(
            cache_root_path,
            core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12

    effective_getter = getter
    if effective_getter is None and fixture_dir is not None:
        effective_getter = _fixture_getter(Path(fixture_dir))

    if isinstance(tickers, str):
        ticker_list = _split_ticker_argument(tickers)
    else:
        ticker_list = [str(item).strip().upper() for item in tickers if str(item).strip()]
    if not ticker_list:
        sys.stderr.write("SEC error: no tickers given (Exit 10)\n")
        return SEC_TRANSPORT_EXIT

    company_cache = cache_root_path / "company_tickers.json"
    try:
        company_payload = fetch_json_cached(
            DEFAULT_COMPANY_TICKERS_URL,
            company_cache,
            user_agent=user_agent,
            min_interval_seconds=min_interval,
            getter=effective_getter,
            sleeper=sleeper,
            clock=clock,
            core_root=core_root,
            extra_protected=extra_protected,
        )
        ticker_to_cik = parse_company_tickers(company_payload)
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    except (SecError, ValueError) as exc:
        sys.stderr.write(f"SEC error: {exc} (Exit 10)\n")
        return SEC_TRANSPORT_EXIT

    missing = [ticker for ticker in ticker_list if ticker not in ticker_to_cik]
    if missing:
        sys.stderr.write(
            f"SEC error: unknown ticker(s): {', '.join(missing)} (Exit 10)\n"
        )
        return SEC_TRANSPORT_EXIT

    events: list[dict] = []
    try:
        for ticker in ticker_list:
            cik = ticker_to_cik[ticker]
            url = DEFAULT_SUBMISSIONS_URL.format(cik=cik)
            cache_path = cache_root_path / f"submissions_CIK{cik}.json"
            payload = fetch_json_cached(
                url,
                cache_path,
                user_agent=user_agent,
                min_interval_seconds=min_interval,
                getter=effective_getter,
                sleeper=sleeper,
                clock=clock,
                core_root=core_root,
                extra_protected=extra_protected,
            )
            events.extend(parse_submissions(payload, ticker))
        frame = build_events_dataframe(events)
        write_news_csv(
            frame,
            Path(out_csv),
            core_root=core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    except (SecError, ValueError) as exc:
        sys.stderr.write(f"SEC error: {exc} (Exit 10)\n")
        return SEC_TRANSPORT_EXIT

    sys.stdout.write(f"sec_edgar_events_ok rows={len(events)}\n")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sec_edgar_events")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--tickers", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--data-root", type=Path, default=Path("."))
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--fixture-dir", type=Path, default=None)
    return parser


def _load_config_file(path: Path) -> dict:
    loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        config = _load_config_file(args.config)
    except Exception as exc:
        sys.stderr.write(f"config error: {exc}\n")
        return 1

    cache_root: Path | None = None
    if args.cache_dir is not None:
        cache_root = args.cache_dir
        if not cache_root.is_absolute():
            cache_root = args.data_root / cache_root

    fixture_dir = args.fixture_dir if args.fixture_dir is not None else None
    return run_sec_import(
        config,
        args.tickers,
        args.out,
        data_root=args.data_root,
        cache_root=cache_root,
        fixture_dir=fixture_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
