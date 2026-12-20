"""Yahoo-Finance-OHLCV- und CBOE-VIX-Loader: read-only, getter-injizierbar, Manifest."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from vol_pipeline.sources import common

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
YAHOO_OPTIONS_URL = "https://query2.finance.yahoo.com/v7/finance/options/{ticker}"
CBOE_VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_SECONDS = 1.0
DEFAULT_ARTIFACT_DIR = "artifacts/sources/yahoo"

YAHOO_OHLCV_COLUMNS = [
    "timestamp",
    "ticker",
    "timeframe",
    "adjusted",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "source",
]

VIX_COLUMNS = [
    "timestamp",
    "date",
    "ticker",
    "timeframe",
    "adjusted",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "source",
]


class YahooError(common.SourceError):
    pass


def default_getter(timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Callable[[str, dict[str, str]], bytes]:
    """Oeffentlicher HTTP-Getter-Factory (URL-Opener mit Timeout) fuer CLI/Gate/Collector."""
    def getter(url: str, headers: dict[str, str]) -> bytes:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    return getter


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return int(getattr(exc, "code", 0) or 0) in {408, 425, 429, 500, 502, 503, 504}
    if isinstance(exc, urllib.error.URLError):
        return True
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


def _parse_epoch_and_kind(value: Any) -> tuple[int, bool]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value), False
    text = str(value or "").strip()
    if not text:
        raise YahooError("start/end required for Yahoo chart request", common.SOURCE_CONFIG_EXIT)
    if text.isdigit():
        return int(text), False
    if common.is_valid_iso_date(text):
        parsed = datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return int(parsed.timestamp()), True
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise YahooError(
            "invalid start/end for Yahoo chart request", common.SOURCE_CONFIG_EXIT
        ) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone(timezone.utc)
    midnight = (
        parsed.hour == 0
        and parsed.minute == 0
        and parsed.second == 0
        and parsed.microsecond == 0
    )
    return int(parsed.timestamp()), midnight


def _epoch_seconds(value: Any) -> int:
    epoch, _ = _parse_epoch_and_kind(value)
    return epoch


def build_chart_url(
    ticker: str,
    *,
    start: str,
    end: str,
    interval: str = "1d",
) -> str:
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        raise YahooError("ticker required", common.SOURCE_CONFIG_EXIT)
    period1, _ = _parse_epoch_and_kind(start)
    period2, end_is_midnight = _parse_epoch_and_kind(end)
    if end_is_midnight:
        # Yahoo behandelt period2 exklusiv: Enddatum inklusiv halten.
        period2 += 86400
    params = {
        "period1": period1,
        "period2": period2,
        "interval": str(interval),
        "events": "div,split",
        "includeAdjustedClose": "true",
    }
    encoded = urllib.parse.urlencode(sorted((str(k), str(v)) for k, v in params.items()))
    return YAHOO_CHART_URL.format(ticker=urllib.parse.quote(symbol, safe="")) + "?" + encoded


def build_options_url(ticker: str, *, expiration: str | int | None = None) -> str:
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        raise YahooError("ticker required", common.SOURCE_CONFIG_EXIT)
    base = YAHOO_OPTIONS_URL.format(ticker=urllib.parse.quote(symbol, safe=""))
    if expiration is None:
        return base
    return base + "?" + urllib.parse.urlencode({"date": str(expiration)})


def _request_bytes(
    url: str,
    *,
    getter: Callable[[str, dict[str, str]], bytes],
    timeout: float,
    max_retries: int,
    backoff_seconds: float,
    sleeper: Callable[[float], None] | None = None,
    headers: dict[str, str] | None = None,
) -> bytes:
    effective_sleeper = sleeper if sleeper is not None else time.sleep
    request_headers = headers or {
        "User-Agent": "Mozilla/5.0 (compatible; vol-pipeline-standalone/0.1)",
        "Accept": "application/json, text/csv, text/plain, */*",
    }
    attempts = max(0, int(max_retries)) + 1
    last_error: BaseException | None = None
    for attempt in range(attempts):
        try:
            return getter(url, request_headers)
        except Exception as exc:  # noqa: BLE001 - klassifizierter Retry
            last_error = exc
            if attempt + 1 < attempts and _is_retryable(exc):
                delay = max(0.0, float(backoff_seconds)) * (2**attempt)
                if delay > 0.0:
                    effective_sleeper(delay)
                continue
            status = None
            if isinstance(exc, urllib.error.HTTPError):
                status = int(getattr(exc, "code", 0) or 0)
            detail = f"HTTP {status}" if status is not None else "transport error"
            raise YahooError(
                f"Yahoo/CBOE request failed ({detail}): {common.scrub_text(exc)}"
            ) from None
    raise YahooError(
        f"Yahoo/CBOE request failed after retries: {common.scrub_text(last_error or 'unknown')}"
    )


def _decode_json(raw: bytes | str) -> dict[str, Any]:
    try:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        payload = json.loads(text)
    except (UnicodeDecodeError, ValueError):
        raise YahooError("Yahoo response is not valid JSON") from None
    if not isinstance(payload, dict):
        raise YahooError("Yahoo response is not a JSON object")
    return payload


def fetch_chart_json(
    ticker: str,
    *,
    start: str,
    end: str,
    interval: str = "1d",
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    if getter is None:
        raise YahooError("Yahoo loader requires explicit getter (no implicit network)")
    url = build_chart_url(ticker, start=start, end=end, interval=interval)
    raw = _request_bytes(
        url,
        getter=getter,
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=backoff_seconds,
        sleeper=sleeper if sleeper is not None else time.sleep,
    )
    return _decode_json(raw)


def fetch_options_json(
    ticker: str,
    *,
    expiration: str | int | None = None,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    if getter is None:
        raise YahooError("Yahoo options loader requires explicit getter (no implicit network)")
    url = build_options_url(ticker, expiration=expiration)
    raw = _request_bytes(
        url,
        getter=getter,
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=backoff_seconds,
        sleeper=sleeper if sleeper is not None else time.sleep,
    )
    return _decode_json(raw)


def normalize_chart(
    payload: Mapping[str, Any],
    *,
    ticker: str,
    timeframe: str = "1d",
    adjusted: bool = False,
) -> pd.DataFrame:
    chart = payload.get("chart") if isinstance(payload, Mapping) else None
    if not isinstance(chart, Mapping):
        raise YahooError("Yahoo chart payload missing chart")
    error = chart.get("error")
    if error:
        raise YahooError(f"Yahoo chart error: {common.scrub_text(error)}")
    results = chart.get("result")
    if not isinstance(results, list) or not results:
        raise YahooError("Yahoo chart payload missing result")
    result = results[0]
    if not isinstance(result, Mapping):
        raise YahooError("Yahoo chart result invalid")
    timestamps = result.get("timestamp")
    if not isinstance(timestamps, list):
        raise YahooError("Yahoo chart payload missing timestamps")
    indicators = result.get("indicators")
    if not isinstance(indicators, Mapping):
        indicators = {}
    quotes = indicators.get("quote")
    if not isinstance(quotes, list) or not quotes or not isinstance(quotes[0], Mapping):
        raise YahooError("Yahoo chart payload missing quote indicators")
    quote = quotes[0]
    adj_blocks = indicators.get("adjclose")
    adj_values: list[Any] = []
    if isinstance(adj_blocks, list) and adj_blocks and isinstance(adj_blocks[0], Mapping):
        candidate = adj_blocks[0].get("adjclose")
        if isinstance(candidate, list):
            adj_values = candidate

    def column(name: str) -> list[Any]:
        values = quote.get(name)
        return values if isinstance(values, list) else []

    opens = column("open")
    highs = column("high")
    lows = column("low")
    closes = column("close")
    volumes = column("volume")
    ticker_text = str(ticker or "").strip().upper()
    rows: list[dict[str, Any]] = []
    for index, raw_ts in enumerate(timestamps):
        timestamp = common.to_utc_iso(raw_ts)
        if not timestamp:
            continue
        raw_close = closes[index] if index < len(closes) else None
        adj_close = adj_values[index] if index < len(adj_values) else None
        raw_close_value = common.parse_float(raw_close)
        close_value = raw_close_value
        adj_value = common.parse_float(adj_close)
        apply_factor = (
            bool(adjusted)
            and not pd.isna(adj_value)
            and not pd.isna(raw_close_value)
            and raw_close_value > 0.0
        )
        factor = adj_value / raw_close_value if apply_factor else 1.0
        if apply_factor:
            close_value = adj_value
        open_value = common.parse_float(opens[index] if index < len(opens) else None)
        high_value = common.parse_float(highs[index] if index < len(highs) else None)
        low_value = common.parse_float(lows[index] if index < len(lows) else None)
        volume_value = common.parse_float(volumes[index] if index < len(volumes) else None)
        if any(pd.isna(v) for v in (open_value, high_value, low_value, close_value)):
            # Teilweise fehlende Zeilen (z. B. Halttage) deterministisch verwerfen.
            continue
        if apply_factor:
            # Konsistentes adjustiertes OHLC: Split-/Dividendenfaktor auf O/H/L anwenden;
            # Volumen bleibt unadjustiert (Rohvolumen).
            open_value = open_value * factor
            high_value = high_value * factor
            low_value = low_value * factor
        rows.append(
            {
                "timestamp": timestamp,
                "ticker": ticker_text,
                "timeframe": str(timeframe),
                "adjusted": bool(adjusted),
                "open": open_value,
                "high": high_value,
                "low": low_value,
                "close": close_value,
                "adj_close": adj_value,
                "volume": volume_value,
                "source": "yahoo",
            }
        )
    frame = pd.DataFrame(rows, columns=YAHOO_OHLCV_COLUMNS)
    if not frame.empty:
        frame = frame.drop_duplicates(subset=["ticker", "timestamp"], keep="last")
        frame = frame.sort_values(["ticker", "timestamp"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def normalize_vix_csv(raw: bytes | str) -> pd.DataFrame:
    try:
        text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else str(raw)
    except UnicodeDecodeError:
        raise YahooError("VIX CSV is not UTF-8") from None
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise YahooError("VIX CSV missing header")
    field_map = {str(name).strip().upper(): name for name in reader.fieldnames}
    required = ("DATE", "OPEN", "HIGH", "LOW", "CLOSE")
    missing = [name for name in required if name not in field_map]
    if missing:
        raise YahooError("VIX CSV missing columns: " + ", ".join(missing))
    rows: list[dict[str, Any]] = []
    for record in reader:
        raw_date = record.get(field_map["DATE"])
        date_text = common.iso_date_text(raw_date)
        if not date_text:
            continue
        open_value = common.parse_float(record.get(field_map["OPEN"]))
        high_value = common.parse_float(record.get(field_map["HIGH"]))
        low_value = common.parse_float(record.get(field_map["LOW"]))
        close_value = common.parse_float(record.get(field_map["CLOSE"]))
        if any(pd.isna(v) for v in (open_value, high_value, low_value, close_value)):
            continue
        rows.append(
            {
                "timestamp": f"{date_text}T00:00:00Z",
                "date": date_text,
                "ticker": "VIX",
                "timeframe": "1d",
                "adjusted": False,
                "open": open_value,
                "high": high_value,
                "low": low_value,
                "close": close_value,
                "volume": float("nan"),
                "source": "cboe",
            }
        )
    frame = pd.DataFrame(rows, columns=VIX_COLUMNS)
    if not frame.empty:
        frame = frame.drop_duplicates(subset=["timestamp"], keep="last")
        frame = frame.sort_values(["timestamp"], kind="mergesort").reset_index(drop=True)
    return frame


def fetch_vix_csv(
    *,
    getter: Callable[[str, dict[str, str]], bytes],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
) -> bytes:
    return _request_bytes(
        CBOE_VIX_URL,
        getter=getter,
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=backoff_seconds,
        sleeper=sleeper if sleeper is not None else time.sleep,
        headers={
            "User-Agent": "vol-pipeline-standalone/0.1 (research)",
            "Accept": "text/csv, text/plain, */*",
        },
    )


def run_yahoo_loader(
    out_dir: Path,
    *,
    ticker: str,
    start: str,
    end: str,
    interval: str = "1d",
    adjusted: bool = False,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    include_vix: bool = False,
    vix_csv: bytes | str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    if getter is None:
        raise YahooError("Yahoo loader requires explicit getter (no implicit network)")
    payload = fetch_chart_json(
        ticker,
        start=start,
        end=end,
        interval=interval,
        getter=getter,
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=backoff_seconds,
        sleeper=sleeper,
    )
    ohlcv = normalize_chart(
        payload, ticker=ticker, timeframe=interval, adjusted=adjusted
    )
    frames: dict[str, pd.DataFrame] = {"ohlcv.csv": ohlcv}
    if include_vix:
        raw_vix = vix_csv if vix_csv is not None else fetch_vix_csv(
            getter=getter,
            timeout=timeout,
            max_retries=max_retries,
            backoff_seconds=backoff_seconds,
            sleeper=sleeper,
        )
        frames["vix.csv"] = normalize_vix_csv(raw_vix)
    manifest = common.write_source_artifacts(
        out_dir,
        frames,
        source="yahoo" if not include_vix else "yahoo_cboe",
        parameters={
            "tickers": [str(ticker).strip().upper()],
            "start": str(start),
            "end": str(end),
            "interval": str(interval),
            "adjusted": bool(adjusted),
            "include_vix": bool(include_vix),
        },
        core_root=core_root,
    )
    return {"manifest": manifest, "ohlcv": ohlcv, "rows": int(len(ohlcv))}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="yahoo_loader")
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--interval", default="1d")
    parser.add_argument("--adjusted", action="store_true")
    parser.add_argument("--include-vix", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        getter = default_getter(DEFAULT_TIMEOUT_SECONDS)
        result = run_yahoo_loader(
            args.out_dir,
            ticker=args.ticker,
            start=args.start,
            end=args.end,
            interval=args.interval,
            adjusted=args.adjusted,
            getter=getter,
            include_vix=args.include_vix,
        )
    except common.SourceError as exc:
        sys.stderr.write(f"yahoo error: {common.scrub_text(exc)} (Exit {exc.exit_code})\n")
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"yahoo error: {common.scrub_text(exc)} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"yahoo_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
