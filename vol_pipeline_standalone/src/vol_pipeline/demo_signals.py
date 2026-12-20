"""Deterministischer Demo-SMA-Cross-Signalgenerator aus Roh-CSV (read-only)."""

from __future__ import annotations

import argparse
import csv
import io
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from vol_pipeline import config_guard

DEMO_BANNER = "DEMO SMA-CROSS SIGNALS — kein Handelsedge"
SIGNAL_COLUMNS = ("timestamp", "ticker", "signal", "signal_origin")


class DemoSignalError(Exception):
    def __init__(self, exit_code: int, public_message: str) -> None:
        self.exit_code = int(exit_code)
        self.public_message = str(public_message)
        super().__init__(self.public_message)


def _parse_utc_naive(value: str) -> pd.Timestamp | None:
    text = value.strip()
    if not text:
        return None
    try:
        parsed = pd.Timestamp(text)
    except (ValueError, TypeError):
        return None
    if pd.isna(parsed):
        return None
    if parsed.tzinfo is None:
        return parsed.tz_localize("UTC")
    return parsed.tz_convert("UTC")


def _read_raw_csv(raw_csv: Path) -> pd.DataFrame:
    path = Path(raw_csv)
    if not path.is_file():
        raise DemoSignalError(10, f"raw csv not found: {path.name}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise DemoSignalError(10, f"raw csv unreadable: {path.name}") from None
    if not text.strip():
        raise DemoSignalError(11, "raw csv is empty")
    reader = csv.reader(io.StringIO(text))
    header_row = next(reader, None)
    if header_row is None or not any(cell.strip() for cell in header_row):
        raise DemoSignalError(11, "raw csv header is empty")
    header = [cell.strip() for cell in header_row]
    missing = [column for column in ("t", "c") if column not in header]
    if missing:
        raise DemoSignalError(
            10, f"raw csv missing required columns: {', '.join(sorted(missing))}"
        )
    t_index = header.index("t")
    c_index = header.index("c")
    timestamps: list[pd.Timestamp] = []
    closes: list[float] = []
    for row_number, row in enumerate(reader, start=1):
        if not row or not any(cell.strip() for cell in row):
            continue
        if len(row) <= max(t_index, c_index):
            raise DemoSignalError(11, f"raw csv row {row_number} too short")
        parsed_time = _parse_utc_naive(row[t_index])
        if parsed_time is None:
            raise DemoSignalError(
                11, f"raw csv row {row_number} invalid timestamp"
            )
        try:
            close = float(row[c_index].strip())
        except ValueError:
            raise DemoSignalError(11, f"raw csv row {row_number} invalid close") from None
        if math.isnan(close) or math.isinf(close):
            raise DemoSignalError(11, f"raw csv row {row_number} invalid close")
        timestamps.append(parsed_time)
        closes.append(close)
    if not timestamps:
        raise DemoSignalError(11, "raw csv has no data rows")
    frame = pd.DataFrame({"t": timestamps, "c": closes})
    return frame.sort_values("t", kind="mergesort").reset_index(drop=True)


def _write_signals_csv(
    frame: pd.DataFrame,
    path: Path,
    *,
    core_root: Path | None = None,
    extra_protected: list[Path] | None = None,
) -> None:
    target = config_guard.assert_writable_target(
        Path(path),
        core_root if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for record in frame.to_dict("records"):
        rows.append(
            [
                str(record.get("timestamp", "")),
                str(record.get("ticker", "")),
                str(int(record.get("signal", 0))),
                str(record.get("signal_origin", "")),
            ]
        )
    rows.sort(key=lambda row: (row[0], row[1]))
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(SIGNAL_COLUMNS))
        writer.writerows(rows)


def generate_demo_signals(
    raw_csv: Path,
    *,
    ticker: str,
    timeframe: str,
    fast: int = 10,
    slow: int = 30,
    out_csv: Path | None = None,
    core_root: Path | None = None,
    extra_protected: list[Path] | None = None,
) -> pd.DataFrame:
    if (
        not isinstance(fast, int)
        or not isinstance(slow, int)
        or fast <= 0
        or slow <= 0
        or fast >= slow
    ):
        raise ValueError("fast and slow must be positive integers with fast < slow")
    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError("ticker must not be empty")
    if not isinstance(timeframe, str) or not timeframe.strip():
        raise ValueError("timeframe must not be empty")
    normalized_ticker = ticker.strip().upper()
    _ = timeframe.strip()
    if out_csv is not None:
        config_guard.assert_writable_target(
            Path(out_csv),
            core_root if core_root is not None else Path.cwd(),
            extra_protected=extra_protected,
        )

    raw = _read_raw_csv(Path(raw_csv))
    close = raw["c"].astype("float64")
    sma_fast = close.rolling(window=fast, min_periods=fast).mean()
    sma_slow = close.rolling(window=slow, min_periods=slow).mean()
    prev_fast = sma_fast.shift(1)
    prev_slow = sma_slow.shift(1)
    cross_up = (prev_fast <= prev_slow) & (sma_fast > sma_slow)
    cross_down = (prev_fast >= prev_slow) & (sma_fast < sma_slow)

    records: list[dict[str, Any]] = []
    for index in range(len(raw)):
        if bool(cross_up.iloc[index]):
            signal = 1
        elif bool(cross_down.iloc[index]):
            signal = -1
        else:
            continue
        timestamp = raw["t"].iloc[index]
        records.append(
            {
                "timestamp": timestamp.tz_convert("UTC").strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "ticker": normalized_ticker,
                "signal": int(signal),
                "signal_origin": "demo_sma_cross",
            }
        )
    frame = pd.DataFrame(records, columns=list(SIGNAL_COLUMNS))
    if not frame.empty:
        frame = frame.sort_values(
            ["timestamp", "ticker"], kind="mergesort"
        ).reset_index(drop=True)
        frame["signal"] = frame["signal"].astype("int64")
    if out_csv is not None:
        _write_signals_csv(
            frame,
            Path(out_csv),
            core_root=core_root,
            extra_protected=extra_protected,
        )
    return frame


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="demo_signals")
    parser.add_argument("--raw-csv", required=True, type=Path)
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--timeframe", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--fast", type=int, default=10)
    parser.add_argument("--slow", type=int, default=30)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        frame = generate_demo_signals(
            args.raw_csv,
            ticker=args.ticker,
            timeframe=args.timeframe,
            fast=args.fast,
            slow=args.slow,
            out_csv=args.out,
        )
    except config_guard.WritableTargetError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return 12
    except DemoSignalError as exc:
        sys.stderr.write(exc.public_message + "\n")
        return exc.exit_code
    except ValueError as exc:
        sys.stderr.write(f"demo signals input error: {exc}\n")
        return 1
    except Exception:
        sys.stderr.write("demo signals failed\n")
        return 1
    sys.stdout.write(DEMO_BANNER + "\n")
    sys.stdout.write(f"demo_signals_ok rows={len(frame)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
