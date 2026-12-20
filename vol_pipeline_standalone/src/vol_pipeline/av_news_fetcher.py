"""Alpha-Vantage-News-Adapter: Key-Auflösung, Rate-Pacing, Secret-Hygiene, CSV-Vertrag."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from vol_pipeline import config_guard

AV_UNAVAILABLE_MESSAGE = (
    "Alpha Vantage Premium/Rate-Limit oder nicht verfügbar (Exit 21)"
)
NEWS_SENTIMENT_URL = "https://www.alphavantage.co/query"
NEWS_COLUMNS = (
    "timestamp",
    "ticker",
    "direction",
    "sentiment",
    "event_type",
    "confidence",
    "headline",
)
SENTIMENT_LABEL_TO_DIRECTION = {
    "Bullish": 1,
    "Somewhat-Bullish": 1,
    "Neutral": 0,
    "Somewhat-Bearish": -1,
    "Bearish": -1,
}
_ERROR_KEYS = ("Error Message", "Information", "Note")
_RATE_MARKERS = ("premium", "rate limit", "api call frequency", "thank you for using")

_RATE_STATE: dict[str, Any] = {
    "last_request": None,
    "day": None,
    "day_count": 0,
}


class AVUnavailableError(Exception):
    exit_code = 21

    def __init__(self, public_message: str | None = None) -> None:
        self.public_message = public_message or AV_UNAVAILABLE_MESSAGE
        super().__init__(self.public_message)


def _reset_rate_state() -> None:
    _RATE_STATE["last_request"] = None
    _RATE_STATE["day"] = None
    _RATE_STATE["day_count"] = 0


def sanitize_secret(text: str, secret: str | None) -> str:
    result = "" if text is None else str(text)
    if secret:
        result = result.replace(str(secret), "***")
    result = re.sub(r"(?i)apikey=[^&\s]+", "apikey=***", result)
    return result


def _default_colab_getter(key: str) -> str | None:
    userdata = None
    try:
        # Guarded optional runtime import; in Colab ``google.colab.userdata`` exists.
        from google.colab import userdata as colab_userdata

        userdata = colab_userdata
    except Exception:
        userdata = None
    if userdata is None:
        module = sys.modules.get("google.colab")
        if module is None:
            google_pkg = sys.modules.get("google")
            if google_pkg is not None:
                module = getattr(google_pkg, "colab", None)
        if module is None:
            module = sys.modules.get("google.colab.userdata")
        if module is None:
            return None
        userdata = getattr(module, "userdata", None)
        if userdata is None:
            userdata = module
    getter = getattr(userdata, "get", None)
    if getter is None:
        return None
    try:
        value = getter(key)
    except Exception:
        return None
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def resolve_alphavantage_key(
    env: Mapping[str, str] | None = None,
    colab_getter: Callable[[str], str | None] | None = None,
) -> str | None:
    environment = os.environ if env is None else env
    for name in ("ALPHA_VANTAGE_API_KEY", "ALPHAVANTAGE_API_KEY"):
        value = environment.get(name)
        if value is not None:
            text = str(value).strip()
            if text:
                return text
    getter = colab_getter if colab_getter is not None else _default_colab_getter
    try:
        value = getter("ALPHA_VANTAGE_API_KEY")
    except Exception:
        return None
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def assert_single_ticker(ticker: str) -> str:
    if not isinstance(ticker, str):
        raise ValueError("ticker must be a string")
    text = ticker.strip().upper()
    if not text:
        raise ValueError("ticker must not be empty")
    if "," in text or ";" in text or any(char.isspace() for char in text):
        raise ValueError("exactly one ticker per request; batch lists are rejected")
    return text


def build_news_sentiment_url(
    ticker: str,
    api_key: str,
    *,
    time_from: str | None = None,
    time_to: str | None = None,
    limit: int = 50,
) -> str:
    normalized = assert_single_ticker(ticker)
    params = {
        "function": "NEWS_SENTIMENT",
        "tickers": normalized,
        "apikey": api_key,
        "limit": str(int(limit)),
    }
    if time_from:
        params["time_from"] = time_from
    if time_to:
        params["time_to"] = time_to
    return f"{NEWS_SENTIMENT_URL}?{urllib.parse.urlencode(params)}"


def _default_http_get(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "vol-pipeline-standalone/0.1"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _apply_rate_limit(
    api_key: str,
    *,
    clock: Callable[[], float],
    sleeper: Callable[[float], None],
    max_requests_per_minute: int,
    max_requests_per_day: int,
) -> None:
    now = float(clock())
    day = int(now // 86400)
    if _RATE_STATE["day"] != day:
        _RATE_STATE["day"] = day
        _RATE_STATE["day_count"] = 0
    if _RATE_STATE["day_count"] >= max_requests_per_day:
        raise AVUnavailableError(sanitize_secret(AV_UNAVAILABLE_MESSAGE, api_key))
    min_interval = (
        60.0 / float(max_requests_per_minute)
        if max_requests_per_minute and max_requests_per_minute > 0
        else 0.0
    )
    last_request = _RATE_STATE["last_request"]
    if last_request is not None and min_interval > 0.0:
        elapsed = now - float(last_request)
        if elapsed < min_interval:
            wait = min_interval - elapsed
            sleeper(wait)
            advanced = float(clock())
            if advanced <= float(last_request):
                advanced = float(last_request) + wait
            now = advanced
    _RATE_STATE["last_request"] = now
    _RATE_STATE["day_count"] += 1


def _clip_float(raw: Any, lower: float, upper: float) -> float:
    if raw is None:
        return math.nan
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return math.nan
        try:
            value = float(text)
        except ValueError:
            return math.nan
    else:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return math.nan
    if math.isnan(value) or math.isinf(value):
        return math.nan
    return min(max(value, lower), upper)


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame(columns=list(NEWS_COLUMNS))


def fetch_news_sentiment(
    ticker: str,
    api_key: str,
    *,
    http_get: Callable[[str], bytes] | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    max_requests_per_minute: int = 60,
    max_requests_per_day: int = 25,
) -> pd.DataFrame:
    normalized = assert_single_ticker(ticker)
    if not api_key or not str(api_key).strip():
        raise ValueError("Alpha Vantage API key missing")
    if max_requests_per_minute < 1 or max_requests_per_day < 1:
        raise ValueError("rate limit must be positive")
    clock_fn = clock if clock is not None else time.time
    sleeper_fn = sleeper if sleeper is not None else time.sleep
    getter = http_get if http_get is not None else _default_http_get

    _apply_rate_limit(
        api_key,
        clock=clock_fn,
        sleeper=sleeper_fn,
        max_requests_per_minute=max_requests_per_minute,
        max_requests_per_day=max_requests_per_day,
    )

    url = build_news_sentiment_url(normalized, api_key)
    try:
        raw = getter(url)
    except Exception as exc:
        message = sanitize_secret(f"{AV_UNAVAILABLE_MESSAGE}: {exc}", api_key)
        raise AVUnavailableError(message) from None

    try:
        text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
        payload = json.loads(text)
    except Exception:
        raise AVUnavailableError(
            sanitize_secret(f"{AV_UNAVAILABLE_MESSAGE}: ungültige Antwort", api_key)
        ) from None
    if not isinstance(payload, dict):
        raise AVUnavailableError(sanitize_secret(AV_UNAVAILABLE_MESSAGE, api_key))

    for key in _ERROR_KEYS:
        if key in payload and payload[key] not in (None, ""):
            raise AVUnavailableError(sanitize_secret(AV_UNAVAILABLE_MESSAGE, api_key))
    top_level_texts: list[str] = []
    for key, value in payload.items():
        if key == "feed":
            continue
        if key in _ERROR_KEYS or isinstance(value, str):
            top_level_texts.append(str(value).lower())
    if any(
        marker in message
        for message in top_level_texts
        for marker in _RATE_MARKERS
    ):
        raise AVUnavailableError(sanitize_secret(AV_UNAVAILABLE_MESSAGE, api_key))

    feed = payload.get("feed")
    if not isinstance(feed, list):
        raise AVUnavailableError(sanitize_secret(AV_UNAVAILABLE_MESSAGE, api_key))

    records: list[dict[str, Any]] = []
    for article in feed:
        if not isinstance(article, dict):
            continue
        time_published = article.get("time_published")
        if not time_published:
            continue
        try:
            timestamp = pd.Timestamp(
                pd.to_datetime(str(time_published), format="%Y%m%dT%H%M%S", utc=True)
            )
        except (ValueError, TypeError):
            continue
        if pd.isna(timestamp):
            continue
        headline = str(article.get("title") or "").strip()
        ticker_entries = article.get("ticker_sentiment") or []
        if not isinstance(ticker_entries, list):
            continue
        for entry in ticker_entries:
            if not isinstance(entry, dict):
                continue
            entry_ticker = str(entry.get("ticker") or "").strip().upper()
            if entry_ticker != normalized:
                continue
            label = str(entry.get("ticker_sentiment_label") or "").strip()
            direction = int(SENTIMENT_LABEL_TO_DIRECTION.get(label, 0))
            sentiment = _clip_float(entry.get("ticker_sentiment_score"), -1.0, 1.0)
            confidence = _clip_float(entry.get("ticker_relevance_score"), 0.0, 1.0)
            records.append(
                {
                    "timestamp": timestamp,
                    "ticker": normalized,
                    "direction": direction,
                    "sentiment": sentiment,
                    "event_type": "alphavantage_news",
                    "confidence": confidence,
                    "headline": headline,
                }
            )

    if not records:
        return _empty_frame()
    frame = pd.DataFrame(records, columns=list(NEWS_COLUMNS))
    frame["direction"] = frame["direction"].astype("int64")
    frame = frame.sort_values(["timestamp", "ticker"], kind="stable").reset_index(drop=True)
    return frame


def _format_timestamp(value: Any) -> str:
    if value is None:
        return ""
    if pd.isna(value):
        return ""
    if isinstance(value, pd.Timestamp):
        if value.tzinfo is None:
            return value.strftime("%Y-%m-%dT%H:%M:%SZ")
        return value.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    text = str(value).strip()
    if not text:
        return ""
    try:
        ts = pd.Timestamp(text)
    except (ValueError, TypeError):
        return text
    if pd.isna(ts):
        return ""
    if ts.tzinfo is not None:
        ts = ts.tz_convert("UTC")
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def _format_float(value: Any) -> str:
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
    if isinstance(value, bool):
        return str(value)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(number) or math.isinf(number):
        return ""
    return f"{number:.6f}"


def _format_int(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        text = value.strip()
        return text
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def _format_text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def write_av_news_csv(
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
        timestamp = _format_timestamp(record.get("timestamp"))
        ticker = _format_text(record.get("ticker")).upper()
        rows.append(
            (
                timestamp,
                ticker,
                _format_int(record.get("direction")),
                _format_float(record.get("sentiment")),
                _format_text(record.get("event_type")),
                _format_float(record.get("confidence")),
                _format_text(record.get("headline")),
            )
        )
    rows.sort(key=lambda row: (row[0], row[1]))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(NEWS_COLUMNS))
        writer.writerows(rows)


def run_av_fetch(
    config: dict,
    tickers: Sequence[str] | str,
    out_csv: Path,
    *,
    env: Mapping[str, str] | None = None,
    colab_getter: Callable[[str], str | None] | None = None,
    http_get: Callable[[str], bytes] | None = None,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
) -> int:
    config_obj = config if isinstance(config, dict) else {}
    core_root, extra_protected = config_guard.write_guard_from_config(
        config_obj, Path.cwd()
    )
    try:
        config_guard.assert_writable_target(
            Path(out_csv),
            core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12

    api_key = resolve_alphavantage_key(env=env, colab_getter=colab_getter)
    if not api_key:
        sys.stderr.write("Alpha Vantage API key fehlt (Exit 1)\n")
        return 1

    news_cfg = config_obj.get("news") or {}
    av_cfg = (news_cfg.get("alphavantage") or {}) if isinstance(news_cfg, dict) else {}
    max_rpm = int(av_cfg.get("requests_per_minute", 60))
    max_rpd = int(av_cfg.get("requests_per_day", 25))

    if isinstance(tickers, str):
        ticker_list = [tickers]
    else:
        ticker_list = list(tickers)
    if not ticker_list:
        sys.stderr.write("Alpha Vantage: keine Ticker angegeben (Exit 1)\n")
        return 1

    frames: list[pd.DataFrame] = []
    try:
        for candidate in ticker_list:
            try:
                normalized = assert_single_ticker(candidate)
            except (ValueError, TypeError):
                sys.stderr.write(
                    sanitize_secret(
                        "Alpha Vantage: ungültiger Ticker (Einzel-Ticker erforderlich, Exit 1)\n",
                        api_key,
                    )
                )
                return 1
            frames.append(
                fetch_news_sentiment(
                    normalized,
                    api_key,
                    http_get=http_get,
                    sleeper=sleeper,
                    clock=clock,
                    max_requests_per_minute=max_rpm,
                    max_requests_per_day=max_rpd,
                )
            )
        combined = (
            pd.concat(frames, ignore_index=True)
            if frames
            else pd.DataFrame(columns=list(NEWS_COLUMNS))
        )
        write_av_news_csv(
            combined,
            Path(out_csv),
            core_root=core_root,
            extra_protected=extra_protected,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    except AVUnavailableError as exc:
        sys.stderr.write(sanitize_secret(exc.public_message, api_key) + "\n")
        return exc.exit_code
    except Exception as exc:
        sys.stderr.write(
            sanitize_secret(f"{AV_UNAVAILABLE_MESSAGE}: {exc}", api_key) + "\n"
        )
        return 21

    sys.stdout.write(f"av_news_ok rows={len(combined)}\n")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="av_news_fetcher")
    parser.add_argument("--config", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ticker", default=None)
    group.add_argument("--tickers", default=None)
    parser.add_argument("--out", required=True, type=Path)
    return parser


def _load_config_file(path: Path) -> dict:
    loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("config must be a mapping")
    return loaded


def _split_tickers(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,;]", value)]


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        config = _load_config_file(args.config)
    except Exception as exc:
        sys.stderr.write(f"config error: {exc}\n")
        return 1
    tickers = [args.ticker] if args.ticker is not None else _split_tickers(args.tickers)
    return run_av_fetch(config, tickers, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
