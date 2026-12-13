"""MFE / reversal-window enrichment for A30b (package E3). Retrospective only.

These columns describe the realised path *after* entry (best favourable
extreme, time from extreme to KO, confirmed turn). They are evaluation /
label quantities for ex-post analysis and must never become model features
(no look-ahead): a turn is only *confirmed* at ``turn_idx`` by information
available up to that bar, but ``mfe_idx`` itself is only known in hindsight.

Documented parameterisation (defaults, overridable per run):
- ATR: causal ``ATR(14)`` at the entry bar (mean true range over the last
  up-to-14 bars ending at entry, ``min_periods=1``). TR uses the previous
  close when a ``c`` column exists, else the previous open as proxy.
- A turn after the favourable extreme is confirmed at the first bar ``c``
  in ``(mfe_idx .. end]`` where either
  (a) retracement: adverse move from the extreme >= ``REVERSAL_PCT`` (0.5 %
  of entry) **and** >= ``REVERSAL_ATR_MULT`` (0.5) x ATR-at-entry
  (kind ``"retracement"``; if ATR is unavailable only the % leg applies), or
  (b) ``TURN_K`` (=3) consecutive bars have passed since the extreme without
  a new favourable extreme (kind ``"no_new_extreme_k"``, confirmed at
  ``mfe_idx + TURN_K``).
  Strict-tie note: the MFE index is the *first* bar attaining the extreme,
  so later equal extremes are not "new" extremes. If fewer than K bars
  remain in the window and no retracement occurs, the turn stays
  unconfirmed (data-end edge case) — never counted as a turn.
- Window: ``[i .. ko_idx]`` for KO entries, ``[i .. N-1]`` for censored ones.
"""

from __future__ import annotations

import numpy as np

import ko_timing_measure as tm


ATR_PERIOD = 14
TURN_K = 3
REVERSAL_PCT = 0.005       # 0.5 % of entry
REVERSAL_ATR_MULT = 0.5    # x ATR at entry

REVERSAL_FIELDS = (
    "mfe_idx", "mfe_price", "mfe_pct", "mfe_atr",
    "bars_to_mfe", "trading_min_to_mfe", "trading_hours_to_mfe",
    "trading_days_calendar_to_mfe", "trading_days_session_to_mfe",
    "bars_mfe_to_ko", "trading_hours_mfe_to_ko",
    "trading_days_calendar_mfe_to_ko", "trading_days_session_mfe_to_ko",
    "turn_confirmed", "turn_idx", "turn_kind",
    "bars_mfe_to_turn", "trading_hours_mfe_to_turn",
)


def compute_atr(o, h, l, c=None, period=ATR_PERIOD) -> np.ndarray:
    """Causal ATR at each bar (mean TR over last up-to-``period`` bars)."""
    if period <= 0:
        raise ValueError(f"ATR-Periode muss positiv sein: {period!r}")
    o = np.asarray(o, dtype=float); h = np.asarray(h, dtype=float); l = np.asarray(l, dtype=float)
    ref_source = o if c is None else np.asarray(c, dtype=float)
    n = len(o)
    tr = np.empty(n, dtype=float)
    if n:
        tr[0] = h[0] - l[0]
        if n > 1:
            prev_ref = ref_source[:-1]
            tr[1:] = np.maximum(
                h[1:] - l[1:],
                np.maximum(np.abs(h[1:] - prev_ref), np.abs(l[1:] - prev_ref)),
            )
    cumsum = np.concatenate(([0.0], np.cumsum(tr)))
    atr = np.empty(n, dtype=float)
    for i in range(n):
        start = max(0, i - period + 1)
        atr[i] = (cumsum[i + 1] - cumsum[start]) / (i + 1 - start)
    return atr


def _confirm_turn(mfe_idx, extreme_price, end_idx, direction, entry, atr_entry,
                  arrays, turn_k, reversal_pct, reversal_atr_mult):
    h, l = arrays
    pct_threshold = reversal_pct * entry
    atr_threshold = None
    if atr_entry is not None and np.isfinite(atr_entry) and atr_entry > 0:
        atr_threshold = reversal_atr_mult * float(atr_entry)
    for c in range(mfe_idx + 1, end_idx + 1):
        if direction == "long":
            adverse = extreme_price - float(l[c])
        else:
            adverse = float(h[c]) - extreme_price
        hit_pct = adverse >= pct_threshold
        hit_atr = True if atr_threshold is None else adverse >= atr_threshold
        if hit_pct and hit_atr:
            return True, c, "retracement"
        if c - mfe_idx >= turn_k:
            return True, c, "no_new_extreme_k"
    return False, None, ""


def enrich_reversal(records, t, o, h, l, c=None, extremes=None, *,
                    atr_period=ATR_PERIOD, turn_k=TURN_K,
                    reversal_pct=REVERSAL_PCT, reversal_atr_mult=REVERSAL_ATR_MULT):
    """Return new records = timing records + REVERSAL_FIELDS (input untouched)."""
    o = np.asarray(o, dtype=float); h = np.asarray(h, dtype=float); l = np.asarray(l, dtype=float)
    n = len(o)
    if extremes is None:
        extremes = tm.build_extreme_tables(h, l)
    atr = compute_atr(o, h, l, c=c, period=atr_period)
    prefix = tm.date_change_prefix(t)

    enriched = []
    for record in records:
        i = int(record["entry_idx"])
        direction = record["direction"]
        entry = float(record["entry_open"])
        tf_min = tm.TIMEFRAME_MINUTES[record["timeframe"]]
        session_hours = float(record["session_hours_per_day"])
        end_idx = int(record["ko_idx"]) if record["ko"] else n - 1

        if direction == "long":
            mfe_idx = extremes["max_high"].arg_extreme(i, end_idx)
            extreme_price = float(h[mfe_idx])
            favourable = extreme_price - entry
            adverse_series_end = end_idx
        else:
            mfe_idx = extremes["min_low"].arg_extreme(i, end_idx)
            extreme_price = float(l[mfe_idx])
            favourable = entry - extreme_price
            adverse_series_end = end_idx

        mfe_pct = favourable / entry * 100.0
        atr_entry = float(atr[i])
        mfe_atr = favourable / atr_entry if atr_entry > 0 else None

        bars_to_mfe = mfe_idx - i + 1
        trading_min_to_mfe = bars_to_mfe * tf_min
        trading_hours_to_mfe = trading_min_to_mfe / 60.0

        out = dict(record)
        out.update({
            "mfe_idx": int(mfe_idx),
            "mfe_price": extreme_price,
            "mfe_pct": float(mfe_pct),
            "mfe_atr": (float(mfe_atr) if mfe_atr is not None else None),
            "bars_to_mfe": int(bars_to_mfe),
            "trading_min_to_mfe": int(trading_min_to_mfe),
            "trading_hours_to_mfe": float(trading_hours_to_mfe),
            "trading_days_calendar_to_mfe": tm.count_trading_days(prefix, i, mfe_idx),
            "trading_days_session_to_mfe": float(trading_hours_to_mfe / session_hours),
        })

        if record["ko"] and mfe_idx <= end_idx:
            bars_diff = int(end_idx - mfe_idx)
            hours_diff = bars_diff * tf_min / 60.0
            out.update({
                "bars_mfe_to_ko": bars_diff,
                "trading_hours_mfe_to_ko": float(hours_diff),
                "trading_days_calendar_mfe_to_ko": tm.elapsed_interval_days(prefix, mfe_idx, end_idx),
                "trading_days_session_mfe_to_ko": float(hours_diff / session_hours),
            })
        else:
            out.update({
                "bars_mfe_to_ko": None, "trading_hours_mfe_to_ko": None,
                "trading_days_calendar_mfe_to_ko": None,
                "trading_days_session_mfe_to_ko": None,
            })

        confirmed, turn_idx, turn_kind = _confirm_turn(
            mfe_idx, extreme_price, adverse_series_end, direction, entry,
            atr_entry if atr_entry > 0 else None, (h, l),
            turn_k, reversal_pct, reversal_atr_mult,
        )
        if confirmed:
            bars_turn = int(turn_idx - mfe_idx)
            out.update({
                "turn_confirmed": True,
                "turn_idx": int(turn_idx),
                "turn_kind": turn_kind,
                "bars_mfe_to_turn": bars_turn,
                "trading_hours_mfe_to_turn": float(bars_turn * tf_min / 60.0),
            })
        else:
            out.update({
                "turn_confirmed": False, "turn_idx": None, "turn_kind": "",
                "bars_mfe_to_turn": None, "trading_hours_mfe_to_turn": None,
            })
        enriched.append(out)
    return enriched
