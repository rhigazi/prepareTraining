"""Fail-closed raw-data inventory and loading for A30b (KO timing experiment).

Mirrors the A30 data rules (``ko001/ko_data.py``) without importing the old
experiment or ``env.py``: raw files live under ``<data_root>/raw_data/*.csv``
named ``<TICKER>_<TIMEFRAME>_tool.csv``. Required columns are ``t,o,h,l``;
``c`` (close) is optional and only used as previous-bar reference for the
causal ATR — without ``c`` the previous open is the documented proxy.
Every transformation step is counted; invalid OHLC(C) aborts fail-closed.
"""

from __future__ import annotations

import hashlib
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


EXPERIMENT_DIR = Path(__file__).resolve().parent

EXPECTED_TICKERS = ("AAPL", "AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V")
EXPECTED_TIMEFRAMES = ("5Min", "15Min", "1Hour")
TIMEFRAME_MINUTES = {"5Min": 5, "15Min": 15, "1Hour": 60}
REQUIRED_COLUMNS = ("t", "o", "h", "l")
OPTIONAL_COLUMNS = ("c",)


def expected_filenames() -> tuple[str, ...]:
    return tuple(
        f"{ticker}_{timeframe}_tool.csv"
        for ticker in EXPECTED_TICKERS
        for timeframe in EXPECTED_TIMEFRAMES
    )


EXPECTED_FILENAMES = expected_filenames()


class KoDataError(ValueError):
    """Unvollstaendige oder ungueltige A30b-Rohdaten."""


@dataclass(frozen=True)
class RawSeries:
    filename: str
    ticker: str
    timeframe: str
    t: pd.DatetimeIndex
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray | None
    rows_raw: int
    rows_dropped_nat: int
    rows_dropped_duplicate_t: int

    @property
    def n_bars(self) -> int:
        return len(self.t)

    @property
    def timeframe_minutes(self) -> int:
        return TIMEFRAME_MINUTES[self.timeframe]

    @property
    def close_source(self) -> str:
        return "c" if self.c is not None else "o_proxy"


@dataclass(frozen=True)
class RawFileInventory:
    filename: str
    ticker: str
    timeframe: str
    rows_raw: int
    rows_dropped_nat: int
    rows_dropped_duplicate_t: int
    n_bars: int
    first_timestamp: pd.Timestamp
    last_timestamp: pd.Timestamp
    sha256: str
    close_source: str = "o_proxy"

    def to_dict(self) -> dict:
        return {
            "filename": self.filename,
            "ticker": self.ticker,
            "timeframe": self.timeframe,
            "rows_raw": self.rows_raw,
            "rows_dropped_nat": self.rows_dropped_nat,
            "rows_dropped_duplicate_t": self.rows_dropped_duplicate_t,
            "n_bars": self.n_bars,
            "first_timestamp": self.first_timestamp.isoformat(),
            "last_timestamp": self.last_timestamp.isoformat(),
            "sha256": self.sha256,
            "close_source": self.close_source,
        }


def parse_key(path: str | Path) -> tuple[str, str]:
    base = os.path.basename(str(path))
    if base.endswith(".csv"):
        base = base[:-4]
    parts = base.split("_")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        raise KoDataError(f"Cannot parse ticker/timeframe from {path}")
    return parts[0], parts[1]


def timeframe_minutes(timeframe: str) -> int:
    try:
        return TIMEFRAME_MINUTES[timeframe]
    except KeyError as error:
        raise KoDataError(
            f"Unbekannter Zeitrahmen: {timeframe!r}; erwartet eine von {EXPECTED_TIMEFRAMES}"
        ) from error


def _raw_dir_under(root: Path) -> Path:
    if root.name == "raw_data" and root.is_dir():
        return root
    raw_dir = root / "raw_data"
    if raw_dir.is_dir():
        return raw_dir
    raise FileNotFoundError(f"raw_data nicht gefunden unter {root}")


def _candidate_data_roots() -> list[Path]:
    rl_trader_dir = EXPERIMENT_DIR.parents[1]
    return [
        rl_trader_dir,
        rl_trader_dir.parent,
        rl_trader_dir.parent / "prepareTraining",
        Path(os.getcwd()),
    ]


def resolve_raw_dir(data_root: str | Path | None = None) -> Path:
    """Resolve ``<data_root>/raw_data`` (explicit > RL_DATA_ROOT > candidates)."""
    if data_root is not None:
        return _raw_dir_under(Path(data_root))
    env_root = os.environ.get("RL_DATA_ROOT")
    if env_root:
        return _raw_dir_under(Path(env_root))
    candidates = _candidate_data_roots()
    for candidate in candidates:
        if (candidate / "raw_data").is_dir() and (candidate / "prepared_data").is_dir():
            return candidate / "raw_data"
    for candidate in candidates:
        if (candidate / "raw_data").is_dir():
            return candidate / "raw_data"
    searched = ", ".join(str(candidate) for candidate in candidates)
    raise FileNotFoundError(
        f"Kein Daten-Root mit raw_data/ gefunden; gesucht unter: {searched}"
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_series(path: str | Path) -> RawSeries:
    path = Path(path)
    filename = path.name
    ticker, timeframe = parse_key(path)
    timeframe_minutes(timeframe)
    try:
        frame = pd.read_csv(path)
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise KoDataError(f"{filename}: Rohdatei konnte nicht gelesen werden: {error}") from error

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise KoDataError(
            f"{filename}: fehlende Pflichtspalte(n) {missing}; erwartet {list(REQUIRED_COLUMNS)}"
        )
    has_close = "c" in frame.columns
    columns = list(REQUIRED_COLUMNS) + (["c"] if has_close else [])

    rows_raw = len(frame)
    work = frame[columns].copy()
    work["_t"] = pd.to_datetime(work["t"], utc=True, errors="coerce")
    rows_dropped_nat = int(work["_t"].isna().sum())
    work = work[work["_t"].notna()].sort_values("_t", kind="mergesort")
    before_dedup = len(work)
    work = work.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
    rows_dropped_duplicate_t = before_dedup - len(work)
    if len(work) == 0:
        raise KoDataError(
            f"{filename}: keine gueltigen Bars nach Transformation "
            f"(rows_raw={rows_raw}, rows_dropped_nat={rows_dropped_nat})"
        )

    values = {}
    for column in ("o", "h", "l") + (("c",) if has_close else ()):
        column_values = pd.to_numeric(work[column], errors="coerce").to_numpy(dtype=float)
        for index, value in enumerate(column_values):
            if not math.isfinite(value) or value <= 0:
                raise KoDataError(
                    f"{filename}: Spalte '{column}' enthaelt ungueltigen Wert "
                    f"{value!r} an Bar-Index {index} (erwartet: endlich und > 0)"
                )
        values[column] = column_values

    return RawSeries(
        filename=filename,
        ticker=ticker,
        timeframe=timeframe,
        t=pd.DatetimeIndex(work["_t"]),
        o=values["o"], h=values["h"], l=values["l"],
        c=values.get("c"),
        rows_raw=rows_raw,
        rows_dropped_nat=rows_dropped_nat,
        rows_dropped_duplicate_t=rows_dropped_duplicate_t,
    )


def inventory_raw_data(
    raw_dir: str | Path,
    expected: tuple[str, ...] = EXPECTED_FILENAMES,
) -> list[RawFileInventory]:
    """Fail-closed inventory of exactly ``expected`` files (default 9x3)."""
    raw_dir = Path(raw_dir)
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"raw_data-Verzeichnis nicht gefunden: {raw_dir}")
    expected = tuple(expected)
    present = {path.name for path in raw_dir.glob("*.csv") if path.is_file()}
    expected_set = set(expected)
    missing = sorted(expected_set - present)
    unexpected = sorted(present - expected_set)
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"fehlende Datei(en): {missing}")
        if unexpected:
            details.append(f"unerwartete Datei(en): {unexpected}")
        raise KoDataError(f"Inventurfehler in {raw_dir}: " + "; ".join(details))

    entries = []
    for filename in expected:
        path = raw_dir / filename
        series = load_series(path)
        entries.append(
            RawFileInventory(
                filename=filename,
                ticker=series.ticker,
                timeframe=series.timeframe,
                rows_raw=series.rows_raw,
                rows_dropped_nat=series.rows_dropped_nat,
                rows_dropped_duplicate_t=series.rows_dropped_duplicate_t,
                n_bars=series.n_bars,
                first_timestamp=series.t[0],
                last_timestamp=series.t[-1],
                sha256=_sha256_file(path),
                close_source=series.close_source,
            )
        )
    return entries
