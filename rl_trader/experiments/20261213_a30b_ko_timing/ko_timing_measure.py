"""KO timing measurement for A30b (package E2), without file access.

Conventions (identical barrier logic to A30 ``ko001``):
entry at open of bar ``i``, pure price barrier ``1/leverage`` (inclusive),
first breaking bar ``j >= i``, ``bars_to_ko = j - i + 1``.

New in A30b — active trading time next to the A30 calendar minutes:
``ko_trading_min = bars_to_ko * timeframe_minutes``,
``ko_trading_hours = ko_trading_min / 60``,
``trading_days_calendar`` = number of distinct UTC dates present in bars
``[i..j]`` (entry day counts as 1, weekends/nights without bars do not),
``trading_days_session = ko_trading_hours / session_hours_per_day`` where
``session_hours_per_day`` is derived per ticker/timeframe from the data
(median bars per present UTC date * timeframe minutes / 60) unless given.
Censored entries (no break until the last bar) carry ``None`` durations and
``obs_*`` observation lengths to the data end.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


LEVERAGES = (20, 30, 40, 50)
DIRECTIONS = ("long", "short")
TIMEFRAME_MINUTES = {"5Min": 5, "15Min": 15, "1Hour": 60}

TIMING_FIELDS = (
    "ticker", "timeframe", "entry_idx", "entry_time", "entry_open",
    "direction", "leverage", "barrier_price",
    "ko", "censored", "ko_idx", "ko_time", "bars_to_ko", "elapsed_min",
    "ko_trading_min", "ko_trading_hours",
    "trading_days_calendar", "trading_days_session", "session_hours_per_day",
    "obs_bars", "obs_elapsed_min", "obs_trading_hours", "obs_trading_days_calendar",
)


def barrier_price(entry, leverage, direction):
    if direction not in DIRECTIONS:
        raise ValueError(f"Unbekannte Richtung {direction!r}; erlaubt: long, short")
    if leverage <= 0:
        raise ValueError(f"Hebel muss positiv sein, nicht {leverage!r}")
    entry_value = float(entry)
    if direction == "long":
        return entry_value * (1 - 1 / leverage)
    return entry_value * (1 + 1 / leverage)


def _as_index(t) -> pd.DatetimeIndex:
    if isinstance(t, pd.DatetimeIndex):
        idx = t
    else:
        idx = pd.to_datetime(list(t), utc=True)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    return idx


def compute_session_hours_per_day(t, timeframe) -> float:
    """Median present bars per UTC date * tf-minutes / 60 (documented method)."""
    if timeframe not in TIMEFRAME_MINUTES:
        raise ValueError(f"Unbekannter Zeitrahmen {timeframe!r}")
    idx = _as_index(t)
    if len(idx) == 0:
        raise ValueError("Keine Zeitstempel zur Session-Ableitung")
    dates = idx.date
    _, counts = np.unique(np.asarray(dates, dtype=object), return_counts=True)
    median_bars = float(np.median(counts.astype(float)))
    return median_bars * TIMEFRAME_MINUTES[timeframe] / 60.0


def date_change_prefix(t) -> np.ndarray:
    """pref[k] = number of date changes in bars 1..k (pref[0]=0)."""
    idx = _as_index(t)
    dates = np.asarray(idx.date, dtype=object)
    changes = np.zeros(len(idx), dtype=int)
    if len(idx) > 1:
        changes[1:] = (dates[1:] != dates[:-1]).astype(int)
    return np.cumsum(changes)


def count_trading_days(prefix, i, j) -> int:
    """Distinct present UTC dates in bars [i..j] inclusive (>=1)."""
    return int(1 + (prefix[j] - prefix[i]))


def elapsed_interval_days(prefix, i, j) -> int:
    """Date changes in (i..j]: 0 if same day. For MFE->KO interval fields."""
    return int(prefix[j] - prefix[i])


class SparseExtremeTable:
    """First-index range arg-extreme (min or max) with O(1) queries.

    Ties resolve to the smaller index, so MFE indices are the *first* bar
    attaining the extreme. ``extreme(l, r)`` returns the extreme value.
    """

    def __init__(self, values, mode: str):
        if mode not in ("min", "max"):
            raise ValueError(f"mode muss 'min' oder 'max' sein, nicht {mode!r}")
        self.values = np.asarray(values, dtype=float)
        self.mode = mode
        n = len(self.values)
        if n == 0:
            raise ValueError("SparseExtremeTable braucht mindestens einen Wert")
        self._logs = np.zeros(n + 1, dtype=int)
        for k in range(2, n + 1):
            self._logs[k] = self._logs[k // 2] + 1
        levels = int(self._logs[n]) + 1
        self._st: list[np.ndarray] = [np.arange(n)]
        for level in range(1, levels):
            prev = self._st[-1]
            span = 1 << (level - 1)
            size = n - (1 << level) + 1
            if size <= 0:
                break
            cand_a = prev[:size]
            cand_b = prev[span:span + size]
            self._st.append(self._better(cand_a, cand_b))

    def _better(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        va = self.values[a]
        vb = self.values[b]
        if self.mode == "min":
            pick_b = vb < va
        else:
            pick_b = vb > va
        # ties: keep the smaller index (a is always <= b in our merges? not
        # guaranteed for overlapping queries, so enforce explicitly)
        tie_b = (vb == va) & (b < a)
        return np.where(pick_b | tie_b, b, a)

    def arg_extreme(self, l: int, r: int) -> int:
        """Index of first extreme in inclusive [l..r]."""
        length = r - l + 1
        k = int(self._logs[length])
        span = 1 << k
        a = int(self._st[k][l])
        b = int(self._st[k][r - span + 1])
        if a == b:
            return a
        va, vb = self.values[a], self.values[b]
        if self.mode == "min":
            if vb < va or (vb == va and b < a):
                return b
            return a
        if vb > va or (vb == va and b < a):
            return b
        return a

    def extreme(self, l: int, r: int) -> float:
        return float(self.values[self.arg_extreme(l, r)])


def build_extreme_tables(h, l) -> dict:
    return {
        "min_low": SparseExtremeTable(np.asarray(l, dtype=float), "min"),
        "max_high": SparseExtremeTable(np.asarray(h, dtype=float), "max"),
    }


def first_breaking_bar(i, barrier, direction, tables, n):
    """Smallest j>=i with low[j]<=barrier (long) / high[j]>=barrier (short), or None."""
    if direction == "long":
        table = tables["min_low"]
        if table.extreme(i, n - 1) > barrier:
            return None
        lo, hi = i, n - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if table.extreme(i, mid) <= barrier:
                hi = mid
            else:
                lo = mid + 1
        return lo
    table = tables["max_high"]
    if table.extreme(i, n - 1) < barrier:
        return None
    lo, hi = i, n - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if table.extreme(i, mid) >= barrier:
            hi = mid
        else:
            lo = mid + 1
    return lo


def measure_timing_entries(t, o, h, l, timeframe, ticker="?",
                           session_hours_per_day=None, extremes=None):
    """Measure KO timing for every entry x direction x leverage of one series."""
    if timeframe not in TIMEFRAME_MINUTES:
        raise ValueError(f"Unbekannter Zeitrahmen {timeframe!r}")
    idx = _as_index(t)
    o = np.asarray(o, dtype=float); h = np.asarray(h, dtype=float); l = np.asarray(l, dtype=float)
    n = len(idx)
    if not (len(o) == len(h) == len(l) == n):
        raise ValueError("t/o/h/l muessen gleich lang sein")
    if n == 0:
        return []
    tf_min = TIMEFRAME_MINUTES[timeframe]
    if session_hours_per_day is None:
        session_hours_per_day = compute_session_hours_per_day(idx, timeframe)
    if not (math.isfinite(session_hours_per_day) and session_hours_per_day > 0):
        raise ValueError(f"session_hours_per_day muss > 0 sein: {session_hours_per_day!r}")
    session_hours_per_day = float(session_hours_per_day)
    if extremes is None:
        extremes = build_extreme_tables(h, l)
    prefix = date_change_prefix(idx)
    t_values = idx.to_numpy()

    records = []
    for i in range(n):
        entry = float(o[i])
        t_i = pd.Timestamp(t_values[i])
        obs_bars = n - i
        obs_bars_trading_hours = obs_bars * tf_min / 60.0
        obs_elapsed_min = (idx[-1] - t_i).total_seconds() / 60.0 + tf_min
        obs_days_calendar = count_trading_days(prefix, i, n - 1)
        for direction in DIRECTIONS:
            for leverage in LEVERAGES:
                barrier = barrier_price(entry, leverage, direction)
                j = first_breaking_bar(i, barrier, direction, extremes, n)
                base = {
                    "ticker": ticker,
                    "timeframe": timeframe,
                    "entry_idx": i,
                    "entry_time": t_i.isoformat(),
                    "entry_open": entry,
                    "direction": direction,
                    "leverage": leverage,
                    "barrier_price": barrier,
                    "obs_bars": obs_bars,
                    "obs_elapsed_min": float(obs_elapsed_min),
                    "obs_trading_hours": float(obs_bars_trading_hours),
                    "obs_trading_days_calendar": obs_days_calendar,
                    "session_hours_per_day": session_hours_per_day,
                }
                if j is None:
                    base.update({
                        "ko": False, "censored": True, "ko_idx": None, "ko_time": None,
                        "bars_to_ko": None, "elapsed_min": None,
                        "ko_trading_min": None, "ko_trading_hours": None,
                        "trading_days_calendar": None, "trading_days_session": None,
                    })
                else:
                    bars = j - i + 1
                    trading_min = bars * tf_min
                    trading_hours = trading_min / 60.0
                    base.update({
                        "ko": True, "censored": False,
                        "ko_idx": int(j),
                        "ko_time": pd.Timestamp(t_values[j]).isoformat(),
                        "bars_to_ko": int(bars),
                        "elapsed_min": float((idx[j] - t_i).total_seconds() / 60.0 + tf_min),
                        "ko_trading_min": int(trading_min),
                        "ko_trading_hours": float(trading_hours),
                        "trading_days_calendar": count_trading_days(prefix, i, j),
                        "trading_days_session": float(trading_hours / session_hours_per_day),
                    })
                records.append({field: base[field] for field in TIMING_FIELDS})
    return records
