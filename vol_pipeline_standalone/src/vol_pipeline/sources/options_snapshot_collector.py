"""Forward-Collector für aktuelle Optionsketten (Alpaca Snapshots und/oder Yahoo)."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from vol_pipeline.sources import common
from vol_pipeline.sources.alpaca_options_loader import (
    SNAPSHOT_COLUMNS,
    AlpacaClient,
    normalize_snapshots,
    resolve_alpaca_credentials,
)
from vol_pipeline.sources.yahoo_loader import (
    YahooError,
    default_getter,
    fetch_options_json,
)

DEFAULT_ARTIFACT_DIR = "artifacts/sources/options_snapshots"


class SnapshotError(common.SourceError):
    pass


def _parse_yahoo_options_payload(
    payload: Mapping[str, Any],
    *,
    ticker: str,
    snapshot_time: str,
) -> pd.DataFrame:
    option_chain = payload.get("optionChain") if isinstance(payload, Mapping) else None
    if not isinstance(option_chain, Mapping):
        raise SnapshotError("Yahoo options payload missing optionChain")
    error = option_chain.get("error")
    if error:
        raise SnapshotError(f"Yahoo options error: {common.scrub_text(error)}")
    results = option_chain.get("result")
    if not isinstance(results, list) or not results:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    rows: list[dict[str, Any]] = []
    for result in results:
        if not isinstance(result, Mapping):
            continue
        underlying = str(result.get("underlyingSymbol") or ticker or "").strip().upper()
        blocks = result.get("options")
        if not isinstance(blocks, list):
            continue
        for block in blocks:
            if not isinstance(block, Mapping):
                continue
            block_expiry = block.get("expirationDate")
            for side_name, side_value in (("calls", "call"), ("puts", "put")):
                entries = block.get(side_name)
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if not isinstance(entry, Mapping):
                        continue
                    expiration_raw = entry.get("expiration")
                    if expiration_raw is None:
                        expiration_raw = block_expiry
                    expiration = common.utc_date_text(expiration_raw)
                    if not expiration:
                        expiration = common.iso_date_text(expiration_raw)
                    bid = common.parse_float(entry.get("bid"))
                    ask = common.parse_float(entry.get("ask"))
                    rows.append(
                        {
                            "snapshot_time": snapshot_time,
                            "underlying_symbol": underlying,
                            "option_symbol": str(entry.get("contractSymbol") or "").strip().upper(),
                            "expiration_date": expiration,
                            "strike": common.parse_float(entry.get("strike")),
                            "call_put": side_value,
                            "bid": bid,
                            "ask": ask,
                            "mid": common.mid_price(bid, ask),
                            "relative_spread": common.relative_spread(bid, ask),
                            "last_price": common.parse_float(entry.get("lastPrice")),
                            "last_size": float("nan"),
                            "implied_volatility": common.parse_float(
                                entry.get("impliedVolatility")
                            ),
                            "delta": float("nan"),
                            "gamma": float("nan"),
                            "theta": float("nan"),
                            "vega": float("nan"),
                            "rho": float("nan"),
                            "open_interest": common.parse_int(entry.get("openInterest"), None),
                            "volume": common.parse_float(entry.get("volume")),
                            "source": "yahoo_options",
                            "quote_type": "intraday",
                            "feed": "yahoo_current",
                        }
                    )
    frame = pd.DataFrame(rows, columns=SNAPSHOT_COLUMNS)
    if not frame.empty:
        frame = frame.sort_values(["option_symbol"], kind="mergesort").reset_index(
            drop=True
        )
    return frame


def collect_yahoo_snapshots(
    tickers: Sequence[str],
    *,
    snapshot_time: str,
    getter: Callable[[str, dict[str, str]], bytes],
    expiration: str | int | None = None,
) -> pd.DataFrame:
    snapshot_iso = common.to_utc_iso(snapshot_time)
    if not snapshot_iso:
        raise SnapshotError("snapshot_time must be a valid UTC timestamp", common.SOURCE_CONFIG_EXIT)
    frames: list[pd.DataFrame] = []
    for ticker in sorted({str(item).strip().upper() for item in tickers if str(item).strip()}):
        payload = fetch_options_json(ticker, expiration=expiration, getter=getter)
        frames.append(
            _parse_yahoo_options_payload(payload, ticker=ticker, snapshot_time=snapshot_iso)
        )
    if not frames:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    if combined.empty:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    return combined.sort_values(
        ["source", "underlying_symbol", "option_symbol"], kind="mergesort"
    ).reset_index(drop=True)


def collect_alpaca_snapshots(
    underlying_symbols: Sequence[str],
    *,
    snapshot_time: str,
    client: AlpacaClient,
) -> pd.DataFrame:
    snapshot_iso = common.to_utc_iso(snapshot_time)
    if not snapshot_iso:
        raise SnapshotError("snapshot_time must be a valid UTC timestamp", common.SOURCE_CONFIG_EXIT)
    frames: list[pd.DataFrame] = []
    for symbol in sorted({str(item).strip().upper() for item in underlying_symbols if str(item).strip()}):
        payload = client.fetch_snapshots(symbol, feed="indicative")
        frames.append(
            normalize_snapshots(
                payload,
                snapshot_time=snapshot_iso,
                underlying_symbol=symbol,
                feed="indicative",
            )
        )
    if not frames:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    if combined.empty:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    return combined.sort_values(
        ["source", "underlying_symbol", "option_symbol"], kind="mergesort"
    ).reset_index(drop=True)


def run_snapshot_collector(
    out_root: Path,
    *,
    snapshot_time: str,
    yahoo_tickers: Sequence[str] = (),
    alpaca_tickers: Sequence[str] = (),
    alpaca_client: AlpacaClient | None = None,
    getter: Callable[[str, dict[str, str]], bytes] | None = None,
    expiration: str | int | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Schreibt Snapshots unter <out_root>/<YYYY-MM-DD>/ mit Manifest."""
    snapshot_iso = common.to_utc_iso(snapshot_time)
    if not snapshot_iso:
        raise SnapshotError("snapshot_time must be a valid UTC timestamp", common.SOURCE_CONFIG_EXIT)
    yahoo_list = [str(item).strip().upper() for item in yahoo_tickers if str(item).strip()]
    alpaca_list = [str(item).strip().upper() for item in alpaca_tickers if str(item).strip()]
    if not yahoo_list and not alpaca_list:
        raise SnapshotError(
            "at least one yahoo or alpaca ticker is required", common.SOURCE_CONFIG_EXIT
        )
    frames: list[pd.DataFrame] = []
    if yahoo_list:
        if getter is None:
            raise SnapshotError("Yahoo snapshots require explicit getter (no implicit network)")
        try:
            frames.append(
                collect_yahoo_snapshots(
                    yahoo_list,
                    snapshot_time=snapshot_iso,
                    getter=getter,
                    expiration=expiration,
                )
            )
        except YahooError as exc:
            raise SnapshotError(common.scrub_text(exc)) from None
    if alpaca_list:
        if alpaca_client is None:
            raise SnapshotError("Alpaca snapshots require an AlpacaClient")
        frames.append(
            collect_alpaca_snapshots(
                alpaca_list,
                snapshot_time=snapshot_iso,
                client=alpaca_client,
            )
        )
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    if not combined.empty:
        combined = combined.sort_values(
            ["source", "underlying_symbol", "option_symbol"], kind="mergesort"
        ).reset_index(drop=True)
    datum = common.utc_date_text(snapshot_iso)
    out_dir = Path(out_root) / datum
    manifest = common.write_source_artifacts(
        out_dir,
        {"snapshots.csv": combined},
        source="options_snapshots",
        parameters={
            "snapshot_time": snapshot_iso,
            "yahoo_tickers": yahoo_list,
            "alpaca_tickers": alpaca_list,
            "expiration": str(expiration) if expiration is not None else "",
            "feed": "indicative|yahoo_current",
        },
        core_root=core_root,
    )
    return {"manifest": manifest, "snapshots": combined, "out_dir": out_dir, "rows": int(len(combined))}


def _split_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="options_snapshot_collector")
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--snapshot-time", required=True)
    parser.add_argument("--yahoo-tickers", default="")
    parser.add_argument("--alpaca-tickers", default="")
    parser.add_argument("--expiration", default=None)
    parser.add_argument("--dotenv", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        getter = default_getter(30.0)
        alpaca_client = None
        alpaca_tickers = _split_list(args.alpaca_tickers)
        if alpaca_tickers:
            key_id, secret_key = resolve_alpaca_credentials(dotenv_path=args.dotenv)
            alpaca_client = AlpacaClient(key_id, secret_key, getter=getter)
        result = run_snapshot_collector(
            args.out_dir,
            snapshot_time=args.snapshot_time,
            yahoo_tickers=_split_list(args.yahoo_tickers),
            alpaca_tickers=alpaca_tickers,
            alpaca_client=alpaca_client,
            getter=getter,
            expiration=args.expiration,
        )
    except common.SourceError as exc:
        sys.stderr.write(
            f"options_snapshot error: {common.scrub_text(exc)} (Exit {exc.exit_code})\n"
        )
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"options_snapshot error: {common.scrub_text(exc)} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"options_snapshot_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
