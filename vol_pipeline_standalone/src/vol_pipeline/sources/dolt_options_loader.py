"""DoltHub-`post-no-preference/options`-Loader: keylose SQL-API, chunked, Manifest."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from vol_pipeline.sources import common

DOLT_API_BASE = (
    "https://www.dolthub.com/api/v1alpha1/post-no-preference/options/master"
)
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_SECONDS = 1.0
DEFAULT_QUERY_LIMIT = 10000
MAX_QUERY_LIMIT = 100000
DEFAULT_ARTIFACT_DIR = "artifacts/sources/dolt_options"

_TICKER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,9}$")

OPTION_COLUMNS = [
    "date",
    "act_symbol",
    "expiration",
    "strike",
    "call_put",
    "bid",
    "ask",
    "vol",
    "delta",
    "gamma",
    "theta",
    "vega",
    "rho",
    "mid",
    "relative_spread",
    "source",
    "quote_type",
    "iv_source",
]

VOLATILITY_COLUMNS = [
    "act_symbol",
    "date",
    "iv_current",
    "iv_1y",
    "iv_2y",
    "hv_current",
    "hv_1y",
    "hv_2y",
    "source",
]


class DoltError(common.SourceError):
    pass


def _validated_ticker(ticker: str) -> str:
    text = str(ticker or "").strip().upper()
    if not _TICKER_RE.fullmatch(text):
        raise DoltError("invalid ticker for DoltHub query", common.SOURCE_CONFIG_EXIT)
    return text


def _validated_date(date: str) -> str:
    if not common.is_valid_iso_date(date):
        raise DoltError("invalid date for DoltHub query (YYYY-MM-DD)", common.SOURCE_CONFIG_EXIT)
    return str(date).strip()


def _validated_limit(limit: Any) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise DoltError(
            "invalid LIMIT for DoltHub query (positive integer required)",
            common.SOURCE_CONFIG_EXIT,
        )
    if limit <= 0 or limit > MAX_QUERY_LIMIT:
        raise DoltError(
            f"invalid LIMIT for DoltHub query (1..{MAX_QUERY_LIMIT} required)",
            common.SOURCE_CONFIG_EXIT,
        )
    return int(limit)


def build_option_chain_query(
    ticker: str, date: str, *, limit: int = DEFAULT_QUERY_LIMIT
) -> str:
    ticker_text = _validated_ticker(ticker)
    date_text = _validated_date(date)
    limit_value = _validated_limit(limit)
    return (
        "SELECT * FROM option_chain "
        f"WHERE act_symbol = '{ticker_text}' AND date = '{date_text}' "
        f"LIMIT {limit_value}"
    )


def build_volatility_history_query(
    ticker: str,
    start_date: str | None = None,
    end_date: str | None = None,
    *,
    limit: int = DEFAULT_QUERY_LIMIT,
) -> str:
    ticker_text = _validated_ticker(ticker)
    if start_date is None or end_date is None:
        default_start, default_end = common.default_study_period()
        if start_date is None:
            start_date = default_start
        if end_date is None:
            end_date = default_end
    clauses = [
        f"act_symbol = '{ticker_text}'",
        f"date >= '{_validated_date(start_date)}'",
        f"date <= '{_validated_date(end_date)}'",
    ]
    limit_value = _validated_limit(limit)
    return (
        "SELECT * FROM volatility_history WHERE "
        + " AND ".join(clauses)
        + f" LIMIT {limit_value}"
    )


def build_dolt_url(sql: str) -> str:
    query = urllib.parse.urlencode({"q": sql})
    return f"{DOLT_API_BASE}?{query}"


def parse_dolt_response(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, Mapping):
        raise DoltError("DoltHub response is not a JSON object")
    status = payload.get("query_execution_status")
    if status is not None and str(status).lower() != "success":
        message = payload.get("query_execution_message") or status
        raise DoltError(f"DoltHub query failed: {common.scrub_text(message)}")
    rows = payload.get("rows")
    if rows is None:
        raise DoltError("DoltHub response missing rows")
    if not isinstance(rows, list):
        raise DoltError("DoltHub rows are not a list")
    return [dict(row) for row in rows if isinstance(row, Mapping)]


def _default_getter_factory(timeout: float) -> Callable[[str, dict[str, str]], bytes]:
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


def _http_status(exc: BaseException) -> int | None:
    if isinstance(exc, urllib.error.HTTPError):
        try:
            return int(exc.code)
        except (TypeError, ValueError):
            return None
    return None


class DoltClient:
    """Schlanker DoltHub-SQL-API-Client mit Retry/Backoff und Timeout."""

    def __init__(
        self,
        *,
        getter: Callable[[str, dict[str, str]], bytes] | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self.timeout = float(timeout)
        self.max_retries = max(0, int(max_retries))
        self.backoff_seconds = max(0.0, float(backoff_seconds))
        self._sleeper = sleeper if sleeper is not None else time.sleep
        self._getter = getter if getter is not None else _default_getter_factory(self.timeout)
        self.request_urls: list[str] = []

    def _get_json(self, url: str) -> dict[str, Any]:
        headers = {
            "User-Agent": "vol-pipeline-standalone/0.1 (research; DoltHub SQL API)",
            "Accept": "application/json",
        }
        last_error: BaseException | None = None
        attempts = self.max_retries + 1
        for attempt in range(attempts):
            self.request_urls.append(url)
            try:
                raw = self._getter(url, headers)
            except Exception as exc:  # noqa: BLE001 - klassifizierter Retry
                last_error = exc
                if attempt + 1 < attempts and _is_retryable(exc):
                    delay = self.backoff_seconds * (2**attempt)
                    if delay > 0.0:
                        self._sleeper(delay)
                    continue
                status = _http_status(exc)
                detail = f"HTTP {status}" if status is not None else "transport error"
                raise DoltError(
                    f"DoltHub request failed ({detail}): "
                    f"{common.scrub_text(str(exc))}"
                ) from None
            try:
                text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                payload = json.loads(text)
            except (UnicodeDecodeError, ValueError):
                if attempt + 1 < attempts:
                    delay = self.backoff_seconds * (2**attempt)
                    if delay > 0.0:
                        self._sleeper(delay)
                    continue
                raise DoltError("DoltHub response is not valid JSON") from None
            if not isinstance(payload, dict):
                raise DoltError("DoltHub response is not a JSON object")
            return payload
        raise DoltError(
            f"DoltHub request failed after retries: {common.scrub_text(str(last_error))}"
        )

    def fetch_option_chain(
        self, ticker: str, date: str, *, limit: int = DEFAULT_QUERY_LIMIT
    ) -> list[dict[str, Any]]:
        sql = build_option_chain_query(ticker, date, limit=limit)
        url = build_dolt_url(sql)
        payload = self._get_json(url)
        return parse_dolt_response(payload)

    def fetch_volatility_history(
        self,
        ticker: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int = DEFAULT_QUERY_LIMIT,
    ) -> list[dict[str, Any]]:
        sql = build_volatility_history_query(
            ticker, start_date, end_date, limit=limit
        )
        payload = self._get_json(build_dolt_url(sql))
        return parse_dolt_response(payload)


def _to_float(value: Any) -> float:
    number = common.parse_float(value)
    return number


def normalize_option_chain(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        bid = _to_float(row.get("bid"))
        ask = _to_float(row.get("ask"))
        call_put = str(row.get("call_put") or "").strip().lower()
        normalized.append(
            {
                "date": common.iso_date_text(row.get("date")),
                "act_symbol": str(row.get("act_symbol") or "").strip().upper(),
                "expiration": common.iso_date_text(row.get("expiration")),
                "strike": _to_float(row.get("strike")),
                "call_put": call_put,
                "bid": bid,
                "ask": ask,
                "vol": _to_float(row.get("vol")),
                "delta": _to_float(row.get("delta")),
                "gamma": _to_float(row.get("gamma")),
                "theta": _to_float(row.get("theta")),
                "vega": _to_float(row.get("vega")),
                "rho": _to_float(row.get("rho")),
                "mid": common.mid_price(bid, ask),
                "relative_spread": common.relative_spread(bid, ask),
                "source": "dolt_options",
                "quote_type": "eod",
                "iv_source": "dolt_vol",
            }
        )
    frame = pd.DataFrame(normalized, columns=OPTION_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(
            ["act_symbol", "date", "expiration", "strike", "call_put"],
            kind="mergesort",
        ).reset_index(drop=True)
    return frame


def normalize_volatility_history(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        normalized.append(
            {
                "act_symbol": str(row.get("act_symbol") or "").strip().upper(),
                "date": common.iso_date_text(row.get("date")),
                "iv_current": _to_float(row.get("iv_current")),
                "iv_1y": _to_float(row.get("iv_1y")),
                "iv_2y": _to_float(row.get("iv_2y")),
                "hv_current": _to_float(row.get("hv_current")),
                "hv_1y": _to_float(row.get("hv_1y")),
                "hv_2y": _to_float(row.get("hv_2y")),
                "source": "dolt_options",
            }
        )
    frame = pd.DataFrame(normalized, columns=VOLATILITY_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["act_symbol", "date"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def load_option_chain(
    client: DoltClient,
    tickers: Sequence[str],
    dates: Sequence[str],
    *,
    limit: int = DEFAULT_QUERY_LIMIT,
) -> pd.DataFrame:
    limit_value = _validated_limit(limit)
    frames: list[pd.DataFrame] = []
    for ticker in sorted({str(item).strip().upper() for item in tickers if str(item).strip()}):
        for date in sorted({str(item).strip() for item in dates if str(item).strip()}):
            rows = client.fetch_option_chain(ticker, date, limit=limit_value)
            frames.append(normalize_option_chain(rows))
    if not frames:
        return pd.DataFrame(columns=OPTION_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    if combined.empty:
        return pd.DataFrame(columns=OPTION_COLUMNS)
    return combined.sort_values(
        ["act_symbol", "date", "expiration", "strike", "call_put"], kind="mergesort"
    ).reset_index(drop=True)


def run_dolt_options_loader(
    out_dir: Path,
    *,
    tickers: Sequence[str],
    dates: Sequence[str],
    client: DoltClient | None = None,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
    include_volatility_history: bool = False,
    volatility_start: str | None = None,
    volatility_end: str | None = None,
    query_limit: int = DEFAULT_QUERY_LIMIT,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Lädt option_chain chunked je Ticker/Datum und schreibt CSV + Manifest."""
    limit_value = _validated_limit(query_limit)
    if client is None:
        if getter is None:
            raise DoltError("Dolt loader requires explicit getter/client (no implicit network)")
        client = DoltClient(
            getter=getter,
            timeout=timeout,
            max_retries=max_retries,
            backoff_seconds=backoff_seconds,
            sleeper=sleeper,
        )
    option_frame = load_option_chain(client, tickers, dates, limit=limit_value)
    frames: dict[str, pd.DataFrame] = {"option_chain.csv": option_frame}
    effective_vol_start = volatility_start
    effective_vol_end = volatility_end
    if include_volatility_history:
        default_start, default_end = common.default_study_period()
        effective_vol_start = volatility_start or default_start
        effective_vol_end = volatility_end or default_end
        history_frames: list[pd.DataFrame] = []
        for ticker in sorted({str(item).strip().upper() for item in tickers if str(item).strip()}):
            rows = client.fetch_volatility_history(
                ticker,
                start_date=effective_vol_start,
                end_date=effective_vol_end,
                limit=limit_value,
            )
            history_frames.append(normalize_volatility_history(rows))
        if history_frames:
            history = pd.concat(history_frames, ignore_index=True)
        else:
            history = pd.DataFrame(columns=VOLATILITY_COLUMNS)
        frames["volatility_history.csv"] = history
    parameters = {
        "query_strategy": "per_act_symbol_date",
        "query_limit": limit_value,
        "tickers": sorted({str(item).strip().upper() for item in tickers}),
        "dates": sorted({str(item).strip() for item in dates}),
        "source": "dolt_options",
        "quote_type": "eod",
        "iv_source": "dolt_vol",
    }
    if include_volatility_history:
        parameters["volatility_history"] = {
            "start": effective_vol_start or "",
            "end": effective_vol_end or "",
        }
    manifest = common.write_source_artifacts(
        out_dir,
        frames,
        source="dolt_options",
        parameters=parameters,
        core_root=core_root,
    )
    return {
        "manifest": manifest,
        "option_chain": option_frame,
        "rows": int(len(option_frame)),
    }


def _split_list(value: str | Sequence[str]) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]
    return [str(part).strip() for part in value if str(part).strip()]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dolt_options_loader")
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--tickers", required=True)
    parser.add_argument("--dates", required=True)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--max-retries", type=int, default=DEFAULT_MAX_RETRIES)
    parser.add_argument("--backoff-seconds", type=float, default=DEFAULT_BACKOFF_SECONDS)
    parser.add_argument("--query-limit", type=int, default=DEFAULT_QUERY_LIMIT)
    parser.add_argument("--include-volatility-history", action="store_true")
    parser.add_argument("--volatility-start", default=None)
    parser.add_argument("--volatility-end", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_dolt_options_loader(
            args.out_dir,
            tickers=_split_list(args.tickers),
            dates=_split_list(args.dates),
            getter=_default_getter_factory(args.timeout),
            timeout=args.timeout,
            max_retries=args.max_retries,
            backoff_seconds=args.backoff_seconds,
            query_limit=args.query_limit,
            include_volatility_history=args.include_volatility_history,
            volatility_start=args.volatility_start,
            volatility_end=args.volatility_end,
        )
    except common.SourceError as exc:
        sys.stderr.write(f"dolt_options error: {common.scrub_text(exc)} (Exit {exc.exit_code})\n")
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"dolt_options error: {common.scrub_text(exc)} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"dolt_options_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
