"""Fail-closed raw-data inventory and loading for A30 (KO duration experiment).

This module mirrors the belegt data rules of ``rl_trader/env.py``
(``_find_data_root``, ``_parse_key`` and the ``build_series`` timestamp
transformation) without importing ``env.py`` at runtime, so the experiment
stays free of any Torch/env dependency. Unlike ``build_series`` every
transformation step is counted instead of silently normalised, and invalid
OHLC values abort with a file-specific error instead of passing through.

Raw files live under ``<data_root>/raw_data/*.csv`` with names
``<TICKER>_<TIMEFRAME>_tool.csv`` and the abbreviations ``t`` (timestamp),
``o`` (open), ``h`` (high) and ``l`` (low) for the only columns A30 needs.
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


def expected_filenames() -> tuple[str, ...]:
    """All expected raw-data filenames of the 9x3 ticker/timeframe matrix."""
    return tuple(
        f"{ticker}_{timeframe}_tool.csv"
        for ticker in EXPECTED_TICKERS
        for timeframe in EXPECTED_TIMEFRAMES
    )


EXPECTED_FILENAMES = expected_filenames()


class KoDataError(ValueError):
    """Unvollständige oder ungültige A30-Rohdaten."""


@dataclass(frozen=True)
class RawSeries:
    """One transformed raw file plus the counts of every dropped row."""

    filename: str
    ticker: str
    timeframe: str
    t: pd.DatetimeIndex
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    rows_raw: int
    rows_dropped_nat: int
    rows_dropped_duplicate_t: int

    @property
    def n_bars(self) -> int:
        return len(self.t)

    @property
    def timeframe_minutes(self) -> int:
        return TIMEFRAME_MINUTES[self.timeframe]


@dataclass(frozen=True)
class RawFileInventory:
    """Manifest entry for one inventoried raw file."""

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
        }


def parse_key(path: str | Path) -> tuple[str, str]:
    """Split ticker/timeframe from a raw filename, as ``env._parse_key`` does."""
    base = os.path.basename(str(path))
    if base.endswith(".csv"):
        base = base[:-4]
    parts = base.split("_")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        raise KoDataError(f"Cannot parse ticker/timeframe from {path}")
    return parts[0], parts[1]


def timeframe_minutes(timeframe: str) -> int:
    """Canonical minutes per timeframe; unknown names fail closed."""
    try:
        return TIMEFRAME_MINUTES[timeframe]
    except KeyError as error:
        raise KoDataError(
            f"Unbekannter Zeitrahmen: {timeframe!r}; "
            f"erwartet eine von {EXPECTED_TIMEFRAMES}"
        ) from error


def _raw_dir_under(root: Path) -> Path:
    if root.name == "raw_data" and root.is_dir():
        return root
    raw_dir = root / "raw_data"
    if raw_dir.is_dir():
        return raw_dir
    raise FileNotFoundError(f"raw_data nicht gefunden unter {root}")


def _candidate_data_roots() -> list[Path]:
    """Mirror of ``env._find_data_root`` candidates, based on this file."""
    rl_trader_dir = EXPERIMENT_DIR.parents[1]
    return [
        rl_trader_dir,
        rl_trader_dir.parent,
        rl_trader_dir.parent / "prepareTraining",
        Path(os.getcwd()),
    ]


def resolve_raw_dir(data_root: str | Path | None = None) -> Path:
    """Resolve ``<data_root>/raw_data`` mirroring ``env._find_data_root``.

    Precedence: explicit ``data_root`` (the ``--data-root`` option of later
    runner scripts; a ``raw_data`` directory itself is also accepted), then
    the ``RL_DATA_ROOT`` environment variable, then the mirrored candidate
    roots. The candidate search first requires ``raw_data`` and
    ``prepared_data`` exactly like ``env.py`` and then falls back to
    ``raw_data`` only, because A30 reads nothing else. If nothing matches,
    fail closed with the searched roots instead of guessing a default.
    """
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
    """Load one raw file with the ``build_series`` transformation, counted.

    Requires the columns ``t,o,h,l`` and mirrors ``env.build_series``:
    parse ``t`` as UTC with ``errors="coerce"``, drop ``NaT`` rows, stable
    sort by ``t`` (``mergesort``), drop duplicate timestamps keeping the
    last row. Afterwards ``o,h,l`` must be finite and ``> 0``; the first
    offending value aborts with filename, column and value.
    """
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
            f"{filename}: fehlende Pflichtspalte(n) {missing}; "
            f"erwartet {list(REQUIRED_COLUMNS)}"
        )

    rows_raw = len(frame)
    work = frame[list(REQUIRED_COLUMNS)].copy()
    work["_t"] = pd.to_datetime(work["t"], utc=True, errors="coerce")
    rows_dropped_nat = int(work["_t"].isna().sum())
    work = work[work["_t"].notna()].sort_values("_t", kind="mergesort")
    before_dedup = len(work)
    work = work.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
    rows_dropped_duplicate_t = before_dedup - len(work)

    if len(work) == 0:
        raise KoDataError(
            f"{filename}: keine gültigen Bars nach Transformation "
            f"(rows_raw={rows_raw}, rows_dropped_nat={rows_dropped_nat})"
        )

    values = {}
    for column in ("o", "h", "l"):
        column_values = pd.to_numeric(work[column], errors="coerce").to_numpy(dtype=float)
        for index, value in enumerate(column_values):
            if not math.isfinite(value) or value <= 0:
                raise KoDataError(
                    f"{filename}: Spalte '{column}' enthält ungültigen Wert "
                    f"{value!r} an Bar-Index {index} (erwartet: endlich und > 0)"
                )
        values[column] = column_values

    return RawSeries(
        filename=filename,
        ticker=ticker,
        timeframe=timeframe,
        t=pd.DatetimeIndex(work["_t"]),
        o=values["o"],
        h=values["h"],
        l=values["l"],
        rows_raw=rows_raw,
        rows_dropped_nat=rows_dropped_nat,
        rows_dropped_duplicate_t=rows_dropped_duplicate_t,
    )


def inventory_raw_data(raw_dir: str | Path) -> list[RawFileInventory]:
    """Inventory the complete expected 9x3 matrix under ``raw_dir``.

    Fail-closed: any missing or unexpected ``*.csv`` file aborts with the
    offending filenames and no partial result. Entries follow the expected
    matrix order (ticker, then timeframes as in ``EXPECTED_TIMEFRAMES``).
    """
    raw_dir = Path(raw_dir)
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"raw_data-Verzeichnis nicht gefunden: {raw_dir}")

    present = {path.name for path in raw_dir.glob("*.csv") if path.is_file()}
    expected = set(EXPECTED_FILENAMES)
    missing = sorted(expected - present)
    unexpected = sorted(present - expected)
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"fehlende Datei(en): {missing}")
        if unexpected:
            details.append(f"unerwartete Datei(en): {unexpected}")
        raise KoDataError(
            f"Inventurfehler in {raw_dir}: " + "; ".join(details)
        )

    entries = []
    for filename in EXPECTED_FILENAMES:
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
            )
        )
    return entries
