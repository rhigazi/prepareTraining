"""Alpaca Basic/Indicative Options-Loader: Contracts, Bars, Trades, Snapshots."""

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

TRADING_BASE_URL = "https://paper-api.alpaca.markets"
DATA_BASE_URL = "https://data.alpaca.markets"
CONTRACTS_PATH = "/v2/options/contracts"
BARS_PATH = "/v1beta1/options/bars"
TRADES_PATH = "/v1beta1/options/trades"
SNAPSHOTS_PATH = "/v1beta1/options/snapshots/{symbol}"

MAX_REQUESTS_PER_MINUTE = 200
MIN_REQUEST_INTERVAL_SECONDS = 60.0 / MAX_REQUESTS_PER_MINUTE
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_SECONDS = 1.0
DEFAULT_ARTIFACT_DIR = "artifacts/sources/alpaca_indicative"

CREDENTIAL_ENV_NAMES = ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")

CONTRACT_COLUMNS = [
    "symbol",
    "underlying_symbol",
    "expiration_date",
    "strike",
    "call_put",
    "style",
    "multiplier",
    "status",
    "tradable",
    "open_interest",
    "close_price",
    "source",
    "quote_type",
]

BAR_COLUMNS = [
    "timestamp",
    "symbol",
    "underlying_symbol",
    "expiration_date",
    "strike",
    "call_put",
    "timeframe",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "trade_count",
    "vwap",
    "source",
    "quote_type",
]

TRADE_COLUMNS = [
    "timestamp",
    "symbol",
    "price",
    "size",
    "exchange",
    "conditions",
    "source",
    "quote_type",
]

SNAPSHOT_COLUMNS = [
    "snapshot_time",
    "underlying_symbol",
    "option_symbol",
    "expiration_date",
    "strike",
    "call_put",
    "bid",
    "ask",
    "mid",
    "relative_spread",
    "last_price",
    "last_size",
    "implied_volatility",
    "delta",
    "gamma",
    "theta",
    "vega",
    "rho",
    "open_interest",
    "volume",
    "source",
    "quote_type",
    "feed",
]

_OCC_RE = re.compile(r"^([A-Z0-9.\-]{1,6})(\d{6})([CP])(\d{8})$")


class AlpacaError(common.SourceError):
    pass


def resolve_alpaca_credentials(
    *,
    env: Mapping[str, str] | None = None,
    dotenv_path: Path | str | None = None,
) -> tuple[str, str]:
    values = common.resolve_env_values(
        CREDENTIAL_ENV_NAMES, env=env, dotenv_path=dotenv_path
    )
    missing = [name for name in CREDENTIAL_ENV_NAMES if name not in values]
    if missing:
        raise AlpacaError(
            "Alpaca credentials missing: " + ", ".join(missing) + " (ENV/.env)",
            common.SOURCE_CONFIG_EXIT,
        )
    return values["APCA_API_KEY_ID"], values["APCA_API_SECRET_KEY"]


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


class AlpacaClient:
    """Alpaca-Options-Client mit Basic/Indicative-Pacing (<=200 Calls/Minute)."""

    def __init__(
        self,
        key_id: str,
        secret_key: str,
        *,
        getter: Callable[[str, dict[str, str]], bytes] | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
        min_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS,
        clock: Callable[[], float] | None = None,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        if not str(key_id or "").strip() or not str(secret_key or "").strip():
            raise AlpacaError(
                "Alpaca credentials missing: APCA_API_KEY_ID, APCA_API_SECRET_KEY",
                common.SOURCE_CONFIG_EXIT,
            )
        self._key_id = str(key_id)
        self._secret_key = str(secret_key)
        self.timeout = float(timeout)
        self.max_retries = max(0, int(max_retries))
        self.backoff_seconds = max(0.0, float(backoff_seconds))
        self.min_interval_seconds = max(0.0, float(min_interval_seconds))
        self._clock = clock if clock is not None else time.time
        self._sleeper = sleeper if sleeper is not None else time.sleep
        self._getter = getter if getter is not None else _default_getter_factory(self.timeout)
        self._last_request_at: float | None = None
        self.request_urls: list[str] = []
        self._secrets = (self._key_id, self._secret_key)

    def _headers(self) -> dict[str, str]:
        return {
            "APCA-API-KEY-ID": self._key_id,
            "APCA-API-SECRET-KEY": self._secret_key,
            "Accept": "application/json",
            "User-Agent": "vol-pipeline-standalone/0.1 (research)",
        }

    def _apply_pacing(self) -> None:
        now = float(self._clock())
        last = self._last_request_at
        if last is not None and self.min_interval_seconds > 0.0:
            elapsed = now - last
            if elapsed < self.min_interval_seconds:
                wait = self.min_interval_seconds - elapsed
                self._sleeper(wait)
                advanced = float(self._clock())
                if advanced <= last:
                    advanced = last + wait
                now = advanced
        self._last_request_at = now

    def _request_json(self, url: str, *, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        query = {
            str(key): str(value)
            for key, value in (params or {}).items()
            if value is not None
        }
        full_url = url
        if query:
            full_url = f"{url}?{urllib.parse.urlencode(sorted(query.items()))}"
        headers = self._headers()
        attempts = self.max_retries + 1
        last_error: BaseException | None = None
        for attempt in range(attempts):
            self._apply_pacing()
            self.request_urls.append(full_url)
            try:
                raw = self._getter(full_url, headers)
            except Exception as exc:  # noqa: BLE001 - klassifizierter Retry
                last_error = exc
                if attempt + 1 < attempts and _is_retryable(exc):
                    delay = self.backoff_seconds * (2**attempt)
                    if delay > 0.0:
                        self._sleeper(delay)
                    continue
                status = _http_status(exc)
                detail = f"HTTP {status}" if status is not None else "transport error"
                raise AlpacaError(
                    f"Alpaca request failed ({detail}): "
                    f"{common.safe_error_text(exc, self._secrets)}"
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
                raise AlpacaError("Alpaca response is not valid JSON") from None
            if not isinstance(payload, dict):
                raise AlpacaError("Alpaca response is not a JSON object")
            return payload
        raise AlpacaError(
            "Alpaca request failed after retries: "
            + common.safe_error_text(last_error or "unknown", self._secrets)
        )

    def list_contracts(
        self,
        underlying_symbol: str,
        *,
        status: str = "inactive",
        expiration_date: str | None = None,
        limit: int = 100,
        max_pages: int = 10,
        extra_params: Mapping[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        contracts: list[dict[str, Any]] = []
        page_token: str | None = None
        pages = 0
        first_payload: dict[str, Any] = {}
        while pages < max(1, int(max_pages)):
            params: dict[str, Any] = {
                "underlying_symbols": str(underlying_symbol).strip().upper(),
                "status": status,
                "limit": int(limit),
            }
            if expiration_date:
                params["expiration_date"] = expiration_date
            if page_token:
                params["page_token"] = page_token
            if extra_params:
                for key, value in extra_params.items():
                    if value is not None:
                        params[str(key)] = value
            payload = self._request_json(TRADING_BASE_URL + CONTRACTS_PATH, params=params)
            if pages == 0:
                first_payload = payload
            page = payload.get("option_contracts")
            if page is None:
                page = payload.get("contracts")
            if isinstance(page, list):
                contracts.extend(dict(item) for item in page if isinstance(item, Mapping))
            next_token = payload.get("next_page_token")
            pages += 1
            if not next_token or not page:
                break
            page_token = str(next_token)
        return contracts, first_payload

    def fetch_bars(
        self,
        symbols: Sequence[str] | str,
        *,
        timeframe: str = "5Min",
        start: str,
        end: str,
        limit: int = 1000,
        max_pages: int = 5,
    ) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
        symbol_param = (
            ",".join(str(item).strip().upper() for item in symbols if str(item).strip())
            if not isinstance(symbols, str)
            else str(symbols).strip().upper()
        )
        if not symbol_param:
            raise AlpacaError("Alpaca bars require at least one symbol", common.SOURCE_CONFIG_EXIT)
        bars: dict[str, list[dict[str, Any]]] = {}
        page_token: str | None = None
        pages = 0
        first_payload: dict[str, Any] = {}
        while pages < max(1, int(max_pages)):
            params: dict[str, Any] = {
                "symbols": symbol_param,
                "timeframe": timeframe,
                "start": start,
                "end": end,
                "limit": int(limit),
            }
            # Kein feed-Parameter bei bars (Doku/Live: 400 unexpected query parameter).
            if page_token:
                params["page_token"] = page_token
            payload = self._request_json(DATA_BASE_URL + BARS_PATH, params=params)
            if pages == 0:
                first_payload = payload
            page = payload.get("bars")
            if isinstance(page, Mapping):
                for symbol, entries in page.items():
                    if isinstance(entries, list):
                        bars.setdefault(str(symbol), []).extend(
                            dict(item) for item in entries if isinstance(item, Mapping)
                        )
            next_token = payload.get("next_page_token")
            pages += 1
            if not next_token:
                break
            page_token = str(next_token)
        return bars, first_payload

    def fetch_trades(
        self,
        symbols: Sequence[str] | str,
        *,
        start: str,
        end: str,
        limit: int = 1000,
        feed: str = "indicative",
        max_pages: int = 5,
    ) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
        # Die Alpaca-API lehnt `feed` bei /options/trades als unerwarteten Parameter ab;
        # der Basic-Pfad nutzt ohnehin den Indicative-Feed (Param wird daher nicht gesendet).
        symbol_param = (
            ",".join(str(item).strip().upper() for item in symbols if str(item).strip())
            if not isinstance(symbols, str)
            else str(symbols).strip().upper()
        )
        if not symbol_param:
            raise AlpacaError("Alpaca trades require at least one symbol", common.SOURCE_CONFIG_EXIT)
        trades: dict[str, list[dict[str, Any]]] = {}
        page_token: str | None = None
        pages = 0
        first_payload: dict[str, Any] = {}
        while pages < max(1, int(max_pages)):
            params: dict[str, Any] = {
                "symbols": symbol_param,
                "start": start,
                "end": end,
                "limit": int(limit),
            }
            if page_token:
                params["page_token"] = page_token
            payload = self._request_json(DATA_BASE_URL + TRADES_PATH, params=params)
            if pages == 0:
                first_payload = payload
            page = payload.get("trades")
            if isinstance(page, Mapping):
                for symbol, entries in page.items():
                    if isinstance(entries, list):
                        trades.setdefault(str(symbol), []).extend(
                            dict(item) for item in entries if isinstance(item, Mapping)
                        )
            next_token = payload.get("next_page_token")
            pages += 1
            if not next_token:
                break
            page_token = str(next_token)
        return trades, first_payload

    def fetch_snapshots(
        self, underlying_symbol: str, *, feed: str = "indicative"
    ) -> dict[str, Any]:
        symbol = str(underlying_symbol or "").strip().upper()
        if not symbol:
            raise AlpacaError("Alpaca snapshots require underlying symbol", common.SOURCE_CONFIG_EXIT)
        url = DATA_BASE_URL + SNAPSHOTS_PATH.format(symbol=urllib.parse.quote(symbol, safe=""))
        return self._request_json(url, params={"feed": feed})


def parse_occ_symbol(option_symbol: str) -> dict[str, Any]:
    """Zerlegt ein OCC-Symbol (z. B. AAPL240216C00182500) best effort."""
    text = str(option_symbol or "").strip().upper()
    match = _OCC_RE.fullmatch(text)
    if match is None:
        return {
            "underlying_symbol": "",
            "expiration_date": "",
            "strike": float("nan"),
            "call_put": "",
        }
    root, expiry, side, strike_text = match.groups()
    expiration = f"20{expiry[0:2]}-{expiry[2:4]}-{expiry[4:6]}"
    try:
        strike = int(strike_text) / 1000.0
    except ValueError:
        strike = float("nan")
    return {
        "underlying_symbol": root,
        "expiration_date": expiration,
        "strike": strike,
        "call_put": "call" if side == "C" else "put",
    }


def normalize_contracts(payload: Any) -> pd.DataFrame:
    if isinstance(payload, Mapping):
        raw = payload.get("contracts")
        if raw is None:
            raw = payload.get("option_contracts")
    else:
        raw = payload
    entries = list(raw or []) if isinstance(raw, (list, tuple)) else []
    rows: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        symbol = str(entry.get("symbol") or "").strip().upper()
        parsed = parse_occ_symbol(symbol)
        strike_raw = entry.get("strike_price")
        if strike_raw is None:
            strike_raw = entry.get("strike")
        strike = common.parse_float(strike_raw)
        if pd.isna(strike):
            strike = common.parse_float(parsed.get("strike"))
        underlying = str(
            entry.get("underlying_symbol") or parsed.get("underlying_symbol") or ""
        ).strip().upper()
        expiration = common.iso_date_text(
            entry.get("expiration_date") or parsed.get("expiration_date")
        )
        side = str(entry.get("type") or entry.get("call_put") or parsed.get("call_put") or "")
        side = side.strip().lower()
        if side in {"c", "call"}:
            side = "call"
        elif side in {"p", "put"}:
            side = "put"
        tradable = entry.get("tradable")
        rows.append(
            {
                "symbol": symbol,
                "underlying_symbol": underlying,
                "expiration_date": expiration,
                "strike": strike,
                "call_put": side,
                "style": str(entry.get("style") or "").strip().lower(),
                "multiplier": common.parse_int(entry.get("multiplier"), None),
                "status": str(entry.get("status") or "").strip().lower(),
                "tradable": bool(tradable) if tradable is not None else None,
                "open_interest": common.parse_int(entry.get("open_interest"), None),
                "close_price": common.parse_float(entry.get("close_price")),
                "source": "alpaca_indicative",
                "quote_type": "contract",
            }
        )
    frame = pd.DataFrame(rows, columns=CONTRACT_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["symbol"], kind="mergesort").reset_index(drop=True)
    return frame


def normalize_bars(
    bars_by_symbol: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    timeframe: str = "5Min",
    contract_meta: Mapping[str, Mapping[str, Any]] | None = None,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    meta_lookup = {
        str(key).strip().upper(): value for key, value in (contract_meta or {}).items()
    }
    for symbol in sorted(bars_by_symbol):
        entries = bars_by_symbol.get(symbol) or []
        parsed = parse_occ_symbol(symbol)
        meta = meta_lookup.get(str(symbol).strip().upper(), {})
        underlying = str(
            meta.get("underlying_symbol") or parsed.get("underlying_symbol") or ""
        ).strip().upper()
        expiration = common.iso_date_text(
            meta.get("expiration_date") or parsed.get("expiration_date")
        )
        strike = common.parse_float(meta.get("strike"))
        if pd.isna(strike):
            strike = common.parse_float(parsed.get("strike"))
        side = str(meta.get("call_put") or parsed.get("call_put") or "").strip().lower()
        if side in {"c", "call"}:
            side = "call"
        elif side in {"p", "put"}:
            side = "put"
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            rows.append(
                {
                    "timestamp": common.to_utc_iso(entry.get("t")),
                    "symbol": str(symbol).strip().upper(),
                    "underlying_symbol": underlying,
                    "expiration_date": expiration,
                    "strike": strike,
                    "call_put": side,
                    "timeframe": str(timeframe),
                    "open": common.parse_float(entry.get("o")),
                    "high": common.parse_float(entry.get("h")),
                    "low": common.parse_float(entry.get("l")),
                    "close": common.parse_float(entry.get("c")),
                    "volume": common.parse_float(entry.get("v")),
                    "trade_count": common.parse_int(entry.get("n"), None),
                    "vwap": common.parse_float(entry.get("vw")),
                    "source": "alpaca_indicative",
                    "quote_type": "bar",
                }
            )
    frame = pd.DataFrame(rows, columns=BAR_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["symbol", "timestamp"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def normalize_trades(trades_by_symbol: Mapping[str, Sequence[Mapping[str, Any]]]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for symbol in sorted(trades_by_symbol):
        for entry in trades_by_symbol.get(symbol) or []:
            if not isinstance(entry, Mapping):
                continue
            conditions = entry.get("c")
            if isinstance(conditions, (list, tuple)):
                conditions_text = ";".join(str(item) for item in conditions)
            else:
                conditions_text = str(conditions or "")
            rows.append(
                {
                    "timestamp": common.to_utc_iso(entry.get("t")),
                    "symbol": str(symbol).strip().upper(),
                    "price": common.parse_float(entry.get("p")),
                    "size": common.parse_float(entry.get("s")),
                    "exchange": str(entry.get("x") or ""),
                    "conditions": conditions_text,
                    "source": "alpaca_indicative",
                    "quote_type": "intraday",
                }
            )
    frame = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["symbol", "timestamp"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def normalize_snapshots(
    payload: Mapping[str, Any],
    *,
    snapshot_time: str,
    underlying_symbol: str = "",
    feed: str = "indicative",
) -> pd.DataFrame:
    snapshots = payload.get("snapshots") if isinstance(payload, Mapping) else None
    if not isinstance(snapshots, Mapping):
        snapshots = payload if isinstance(payload, Mapping) else {}
    snapshot_iso = common.to_utc_iso(snapshot_time)
    if not snapshot_iso:
        raise AlpacaError("snapshot_time must be a valid UTC timestamp", common.SOURCE_CONFIG_EXIT)
    rows: list[dict[str, Any]] = []
    for symbol in sorted(snapshots):
        entry = snapshots.get(symbol)
        if not isinstance(entry, Mapping):
            continue
        parsed = parse_occ_symbol(symbol)
        underlying = str(
            entry.get("underlying_symbol")
            or underlying_symbol
            or parsed.get("underlying_symbol")
            or ""
        ).strip().upper()
        expiration = common.iso_date_text(
            entry.get("expiration_date") or parsed.get("expiration_date")
        )
        strike = common.parse_float(entry.get("strike"))
        if pd.isna(strike):
            strike = common.parse_float(parsed.get("strike"))
        side = str(entry.get("call_put") or entry.get("type") or parsed.get("call_put") or "")
        side = side.strip().lower()
        if side in {"c", "call"}:
            side = "call"
        elif side in {"p", "put"}:
            side = "put"
        latest_quote = entry.get("latestQuote")
        if not isinstance(latest_quote, Mapping):
            latest_quote = {}
        latest_trade = entry.get("latestTrade")
        if not isinstance(latest_trade, Mapping):
            latest_trade = {}
        daily_bar = entry.get("dailyBar")
        if not isinstance(daily_bar, Mapping):
            daily_bar = {}
        bid = common.parse_float(latest_quote.get("bp"))
        ask = common.parse_float(latest_quote.get("ap"))
        greeks = entry.get("greeks")
        if not isinstance(greeks, Mapping):
            greeks = {}
        implied = entry.get("impliedVolatility")
        if implied is None:
            implied = entry.get("implied_volatility")
        last_price = latest_trade.get("p")
        if last_price is None:
            last_price = entry.get("close_price")
        if last_price is None:
            last_price = daily_bar.get("c")
        open_interest = entry.get("openInterest")
        if open_interest is None:
            open_interest = entry.get("open_interest")
        volume = daily_bar.get("v")
        if volume is None:
            volume = entry.get("volume")
        rows.append(
            {
                "snapshot_time": snapshot_iso,
                "underlying_symbol": underlying,
                "option_symbol": str(symbol).strip().upper(),
                "expiration_date": expiration,
                "strike": strike,
                "call_put": side,
                "bid": bid,
                "ask": ask,
                "mid": common.mid_price(bid, ask),
                "relative_spread": common.relative_spread(bid, ask),
                "last_price": common.parse_float(last_price),
                "last_size": common.parse_float(latest_trade.get("s")),
                "implied_volatility": common.parse_float(implied),
                "delta": common.parse_float(greeks.get("delta")),
                "gamma": common.parse_float(greeks.get("gamma")),
                "theta": common.parse_float(greeks.get("theta")),
                "vega": common.parse_float(greeks.get("vega")),
                "rho": common.parse_float(greeks.get("rho")),
                "open_interest": common.parse_int(open_interest, None),
                "volume": common.parse_float(volume),
                "source": "alpaca_indicative",
                "quote_type": "intraday",
                "feed": str(feed),
            }
        )
    frame = pd.DataFrame(rows, columns=SNAPSHOT_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["option_symbol"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def run_alpaca_options_loader(
    out_dir: Path,
    *,
    ticker: str,
    start: str,
    end: str,
    client: AlpacaClient,
    symbols: Sequence[str] | None = None,
    expiration_date: str | None = None,
    contract_status: str = "inactive",
    timeframe: str = "5Min",
    include_trades: bool = True,
    include_snapshots: bool = False,
    snapshot_time: str | None = None,
    max_contract_pages: int = 10,
    max_feed_pages: int = 5,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Lädt Contracts/Bars/Trades (Indicative) und schreibt CSV + Manifest."""
    ticker_text = str(ticker).strip().upper()
    contracts_frame = pd.DataFrame(columns=CONTRACT_COLUMNS)
    contract_meta: dict[str, dict[str, Any]] = {}
    if symbols is None:
        raw_contracts, _ = client.list_contracts(
            ticker_text,
            status=contract_status,
            expiration_date=expiration_date,
            max_pages=max_contract_pages,
        )
        contracts_frame = normalize_contracts(raw_contracts)
        for record in contracts_frame.to_dict("records"):
            contract_meta[str(record["symbol"])] = record
        symbol_list = [str(item) for item in contracts_frame["symbol"].tolist()]
    else:
        symbol_list = [str(item).strip().upper() for item in symbols if str(item).strip()]
        for symbol in symbol_list:
            parsed = parse_occ_symbol(symbol)
            contract_meta[symbol] = {
                "symbol": symbol,
                **parsed,
                "call_put": parsed.get("call_put", ""),
            }
    frames: dict[str, pd.DataFrame] = {}
    if not contracts_frame.empty:
        frames["contracts.csv"] = contracts_frame
    bars_by_symbol: dict[str, list[dict[str, Any]]] = {}
    if symbol_list:
        bars_by_symbol, _ = client.fetch_bars(
            symbol_list,
            timeframe=timeframe,
            start=start,
            end=end,
            max_pages=max_feed_pages,
        )
    bars_frame = normalize_bars(
        bars_by_symbol, timeframe=timeframe, contract_meta=contract_meta
    )
    frames["bars.csv"] = bars_frame
    if include_trades and symbol_list:
        trades_by_symbol, _ = client.fetch_trades(
            symbol_list,
            start=start,
            end=end,
            feed="indicative",
            max_pages=max_feed_pages,
        )
        frames["trades.csv"] = normalize_trades(trades_by_symbol)
    if include_snapshots:
        if snapshot_time is None:
            raise AlpacaError(
                "snapshot_time is required with include_snapshots",
                common.SOURCE_CONFIG_EXIT,
            )
        snapshot_payload = client.fetch_snapshots(ticker_text, feed="indicative")
        frames["snapshots.csv"] = normalize_snapshots(
            snapshot_payload,
            snapshot_time=snapshot_time,
            underlying_symbol=ticker_text,
            feed="indicative",
        )
    parameters = {
        "ticker": ticker_text,
        "symbols": symbol_list,
        "start": str(start),
        "end": str(end),
        "timeframe": str(timeframe),
        "contract_status": contract_status,
        "expiration_date": expiration_date or "",
        "feed": "indicative",
        "bars_feed_parameter": "omitted",
        "trades_feed_parameter": "omitted",
        "source": "alpaca_indicative",
        "sample_endpoints": [
            "options/contracts",
            "options/bars",
            "options/trades",
            "options/snapshots",
        ],
    }
    manifest = common.write_source_artifacts(
        out_dir,
        frames,
        source="alpaca_indicative",
        parameters=parameters,
        core_root=core_root,
    )
    return {
        "manifest": manifest,
        "contracts": contracts_frame,
        "bars": bars_frame,
        "rows": int(len(bars_frame)),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="alpaca_options_loader")
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--symbols", default=None)
    parser.add_argument("--expiration-date", default=None)
    parser.add_argument("--contract-status", default="inactive")
    parser.add_argument("--timeframe", default="5Min")
    parser.add_argument("--no-trades", action="store_true")
    parser.add_argument("--include-snapshots", action="store_true")
    parser.add_argument("--snapshot-time", default=None)
    parser.add_argument("--dotenv", type=Path, default=None)
    return parser


def _split_symbols(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        key_id, secret_key = resolve_alpaca_credentials(dotenv_path=args.dotenv)
        client = AlpacaClient(key_id, secret_key, getter=_default_getter_factory(DEFAULT_TIMEOUT_SECONDS))
        result = run_alpaca_options_loader(
            args.out_dir,
            ticker=args.ticker,
            start=args.start,
            end=args.end,
            client=client,
            symbols=_split_symbols(args.symbols),
            expiration_date=args.expiration_date,
            contract_status=args.contract_status,
            timeframe=args.timeframe,
            include_trades=not args.no_trades,
            include_snapshots=args.include_snapshots,
            snapshot_time=args.snapshot_time,
        )
    except common.SourceError as exc:
        sys.stderr.write(
            "alpaca_options error: "
            + common.safe_error_text(exc, ())
            + f" (Exit {exc.exit_code})\n"
        )
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(
            f"alpaca_options error: {common.scrub_text(exc)} (Exit 10)\n"
        )
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"alpaca_options_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
