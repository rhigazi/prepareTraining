"""Kausaler Realized-Vol-/Gap-Proxy aus OHLCV (explizit kein IV)."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vol_pipeline.sources import common

PROXY_NOT_IV = True
DEFAULT_WINDOW = 20
DEFAULT_MIN_PERIODS = 20
DEFAULT_TRADING_DAYS = 252
DEFAULT_SOURCE = "realized_vol_proxy"
DEFAULT_ARTIFACT_DIR = "artifacts/sources/realized_vol_proxy"

PROXY_COLUMNS = [
    "timestamp",
    "ticker",
    "open",
    "high",
    "low",
    "close",
    "log_return",
    "rv_cc_20",
    "parkinson_20",
    "garman_klass_20",
    "gap_pct",
    "gap_abs_pct",
    "proxy_not_iv",
]

def build_proxy_formula(
    window: int = DEFAULT_WINDOW,
    min_periods: int | None = None,
    annualization: int = DEFAULT_TRADING_DAYS,
) -> dict[str, Any]:
    effective_min_periods = window if min_periods is None else int(min_periods)
    return {
        "proxy_not_iv": True,
        "window": int(window),
        "min_periods": int(effective_min_periods),
        "annualization_days": int(annualization),
        "rv_cc": (
            f"rolling_std(log(close_t/close_{{t-1}}), ddof=1, window={window}, "
            f"min_periods={effective_min_periods}) * sqrt({annualization})"
        ),
        "parkinson": (
            f"sqrt(rolling_mean(ln(high/low)^2, window={window}, "
            f"min_periods={effective_min_periods})/(4*ln(2)) * {annualization})"
        ),
        "garman_klass": (
            "sqrt(rolling_mean(0.5*ln(high/low)^2 - (2*ln(2)-1)*ln(close/open)^2, "
            f"window={window}, min_periods={effective_min_periods}) * {annualization}), "
            "variance floored at 0"
        ),
        "gap": "open_t / close_{t-1} - 1 (nur Vortagesschluss, keine Zukunftswerte)",
        "causality": "rolling nur rueckwaerts bis einschliesslich t; keine negativen Shifts",
    }


PROXY_FORMULA = build_proxy_formula()


class ProxyError(common.SourceError):
    pass


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _compute_single(frame: pd.DataFrame, window: int, min_periods: int, annualization: int) -> pd.DataFrame:
    data = frame.copy()
    open_values = _numeric(data["open"])
    high_values = _numeric(data["high"])
    low_values = _numeric(data["low"])
    close_values = _numeric(data["close"])
    safe_close = close_values.where(close_values > 0)
    log_returns = np.log(safe_close / safe_close.shift(1))
    log_returns = log_returns.replace([np.inf, -np.inf], np.nan)

    rv_cc = log_returns.rolling(window=window, min_periods=min_periods).std(ddof=1) * math.sqrt(
        annualization
    )

    safe_high = high_values.where(high_values > 0)
    safe_low = low_values.where(low_values > 0)
    hl_log = np.log(safe_high / safe_low)
    parkinson_var = (hl_log**2 / (4.0 * math.log(2.0))).rolling(
        window=window, min_periods=min_periods
    ).mean()
    parkinson = np.sqrt(parkinson_var.clip(lower=0.0) * annualization)

    safe_open = open_values.where(open_values > 0)
    co_log = np.log(safe_close / safe_open)
    gk_term = 0.5 * hl_log**2 - (2.0 * math.log(2.0) - 1.0) * co_log**2
    gk_var = gk_term.rolling(window=window, min_periods=min_periods).mean()
    garman_klass = np.sqrt(gk_var.clip(lower=0.0) * annualization)

    gap_pct = open_values / safe_close.shift(1) - 1.0
    data["log_return"] = log_returns
    data["rv_cc_20"] = rv_cc
    data["parkinson_20"] = parkinson
    data["garman_klass_20"] = garman_klass
    data["gap_pct"] = gap_pct
    data["gap_abs_pct"] = gap_pct.abs()
    data["proxy_not_iv"] = True
    return data


def compute_realized_vol_proxy(
    ohlcv: pd.DataFrame,
    *,
    window: int = DEFAULT_WINDOW,
    min_periods: int | None = None,
    annualization: int = DEFAULT_TRADING_DAYS,
    timestamp_col: str = "timestamp",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """Berechnet kausalen RV-/Parkinson-/Garman-Klass-/Gap-Proxy je Ticker."""
    if window < 2:
        raise ProxyError("window must be >= 2", common.SOURCE_CONFIG_EXIT)
    effective_min_periods = window if min_periods is None else int(min_periods)
    if effective_min_periods < 1:
        raise ProxyError("min_periods must be >= 1", common.SOURCE_CONFIG_EXIT)
    if annualization < 1:
        raise ProxyError("annualization must be >= 1", common.SOURCE_CONFIG_EXIT)
    if ohlcv is None or ohlcv.empty:
        return pd.DataFrame(columns=PROXY_COLUMNS)
    required_price_columns = ["open", "high", "low", "close"]
    missing = [column for column in required_price_columns if column not in ohlcv.columns]
    if missing:
        raise ProxyError("missing OHLCV columns: " + ", ".join(missing), common.SOURCE_CONFIG_EXIT)
    data = ohlcv.copy()
    if timestamp_col in data.columns:
        data["_timestamp_sort"] = pd.to_datetime(data[timestamp_col], utc=True, errors="coerce")
    else:
        data["_timestamp_sort"] = list(range(len(data)))
    if ticker_col in data.columns:
        data["ticker"] = data[ticker_col].astype(str).str.strip().str.upper()
    else:
        data["ticker"] = ""
    data = data.sort_values(["ticker", "_timestamp_sort"], kind="mergesort").reset_index(
        drop=True
    )
    output_frames: list[pd.DataFrame] = []
    for _, group in data.groupby("ticker", sort=True, dropna=False):
        group = group.reset_index(drop=True)
        computed = _compute_single(group, window, effective_min_periods, annualization)
        if timestamp_col in computed.columns:
            computed["timestamp"] = common.normalize_utc_series(computed[timestamp_col])
        else:
            computed["timestamp"] = ""
        output_frames.append(computed)
    combined = pd.concat(output_frames, ignore_index=True)
    combined = combined.sort_values(["ticker", "timestamp"], kind="mergesort").reset_index(
        drop=True
    )
    return combined[PROXY_COLUMNS]


def write_proxy_artifacts(
    out_dir: Path,
    proxy_frame: pd.DataFrame,
    *,
    source_ohlcv_sha256: str | None = None,
    parameters: Mapping[str, Any] | None = None,
    window: int | None = None,
    min_periods: int | None = None,
    annualization: int | None = None,
    core_root: Path | None = None,
) -> dict[str, Any]:
    effective_window = DEFAULT_WINDOW if window is None else int(window)
    effective_min_periods = (
        effective_window if min_periods is None else int(min_periods)
    )
    effective_annualization = (
        DEFAULT_TRADING_DAYS if annualization is None else int(annualization)
    )
    params = build_proxy_formula(
        effective_window, effective_min_periods, effective_annualization
    )
    if source_ohlcv_sha256:
        params["source_ohlcv_sha256"] = str(source_ohlcv_sha256)
    if parameters:
        params.update(dict(parameters))
    manifest = common.write_source_artifacts(
        out_dir,
        {"realized_vol_proxy.csv": proxy_frame},
        source=DEFAULT_SOURCE,
        parameters=params,
        core_root=core_root,
    )
    return {"manifest": manifest, "rows": int(len(proxy_frame))}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="realized_vol_proxy")
    parser.add_argument("--ohlcv-csv", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_ARTIFACT_DIR))
    parser.add_argument("--timestamp-col", default="timestamp")
    parser.add_argument("--ticker-col", default="ticker")
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW)
    parser.add_argument("--min-periods", type=int, default=None)
    parser.add_argument("--annualization", type=int, default=DEFAULT_TRADING_DAYS)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        source_path = Path(args.ohlcv_csv)
        frame = pd.read_csv(source_path)
        proxy = compute_realized_vol_proxy(
            frame,
            window=args.window,
            min_periods=args.min_periods,
            annualization=args.annualization,
            timestamp_col=args.timestamp_col,
            ticker_col=args.ticker_col,
        )
        result = write_proxy_artifacts(
            args.out_dir,
            proxy,
            source_ohlcv_sha256=common.sha256_file(source_path),
            parameters={"input": source_path.name},
            window=args.window,
            min_periods=args.min_periods,
            annualization=args.annualization,
        )
    except common.SourceError as exc:
        sys.stderr.write(f"realized_vol_proxy error: {common.scrub_text(exc)} (Exit {exc.exit_code})\n")
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"realized_vol_proxy error: {common.scrub_text(exc)} (Exit 10)\n")
        return common.SOURCE_TRANSPORT_EXIT
    sys.stdout.write(f"realized_vol_proxy_ok rows={result['rows']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
