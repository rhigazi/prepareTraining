"""E7 causal peak/giveback exit rules + max_hold candidates. Retrospective evaluation.

Causal giveback exit (decision uses only bars up to the trigger bar ``t``):
the running favourable extreme is established from bars ``i..t-1`` (entry
bar included). At each later bar ``t`` the adverse extreme of bar ``t``
(low for long, high for short) is compared with that running extreme
*before* bar ``t`` may update it — the bar that sets a new extreme never
triggers against itself (within-bar order is unknown in OHLC). The exit
triggers when the adverse move from the running extreme reaches
``max(GIVEBACK_PCT * entry, GIVEBACK_ATR_MULT * ATR14(entry))`` (both legs,
as in E3). Exit price is the adverse extreme of the trigger bar (the
observable price at signal time in OHLC data — pessimistic within the bar).

Precedence: for KO entries the search runs over ``t < ko_idx`` only. If the
barrier breaks first (or on the same bar), the entry is classified ``ko``
with certificate result −100 % at the barrier — an exit at the trigger
bar's adverse extreme in the KO bar would already be below the barrier.
Censored entries without a trigger end at the data end (``end``) with the
E6 end price (close, else open proxy).

Passive comparison: KO entries lose 100 % of the (gross) certificate value
at the pure barrier; censored entries keep their end result. The ex-post
MFE leveraged gross value from E6 remains a separately labelled upper
bound only — never a rule input.

``max_hold`` recommendation (documented policy, not an optimum):
candidates are the E6 supports (1/5/20/60/240 bars); recommended is the
largest candidate whose cumulative KO share (``n_ko_by_cap / n_einstiege``)
does not exceed ``MAX_HOLD_KO_SHARE_TARGET`` (20 %); if none qualifies, the
smallest candidate. Horizon MFE fields from E6 (``mfe_horizon_<H>_bars_pct``)
are the capped-window MFEs used for the curve.
"""

from __future__ import annotations

import numpy as np

import ko_reversal as rev


GIVEBACK_PCT = 0.005        # 0.5 % of entry (underlying)
GIVEBACK_ATR_MULT = 0.5     # x causal ATR(14) at entry
MAX_HOLD_CANDIDATES = (1, 5, 20, 60, 240)
MAX_HOLD_KO_SHARE_TARGET = 0.20

EXIT_FIELDS = (
    "exit_giveback_amount",
    "e7_exit_type",
    "e7_exit_idx",
    "e7_exit_price",
    "e7_bars_held",
    "e7_trading_hours_held",
    "e7_ret_underlying_pct",
    "e7_ret_leveraged_pct_gross",
    "e7_passive_ret_underlying_pct",
    "e7_passive_ret_leveraged_pct_gross",
)


def recommend_max_hold(cum_ko_share_by_cap, candidates=MAX_HOLD_CANDIDATES,
                       target=MAX_HOLD_KO_SHARE_TARGET):
    """Largest candidate with cum. KO share <= target; else the smallest candidate."""
    candidates = tuple(sorted(int(c) for c in candidates))
    eligible = [h for h in candidates
                if cum_ko_share_by_cap.get(h) is not None and cum_ko_share_by_cap[h] <= target]
    return max(eligible) if eligible else candidates[0]


def _first_giveback_trigger(i, direction, entry, amount, h_list, l_list, n):
    """First bar t>i (using extreme from bars i..t-1) with adverse >= amount.

    Returns (t, adverse_price) or (None, None). Scans the full series; the
    caller classifies against the entry's KO index (KO precedence)."""
    if direction == "long":
        running = h_list[i]
        for t in range(i + 1, n):
            adverse_price = l_list[t]
            if running - adverse_price >= amount:
                return t, adverse_price
            if h_list[t] > running:
                running = h_list[t]
    else:
        running = l_list[i]
        for t in range(i + 1, n):
            adverse_price = h_list[t]
            if adverse_price - running >= amount:
                return t, adverse_price
            if l_list[t] < running:
                running = l_list[t]
    return None, None


def enrich_exit_rules(records, o, h, l, c=None, extremes=None,
                      giveback_pct=GIVEBACK_PCT, giveback_atr_mult=GIVEBACK_ATR_MULT):
    """Return new records = input records + EXIT_FIELDS.

    Records must carry E2 timing fields; if present, E6 ``end_price`` /
    ``end_result_underlying_pct`` are reused for censored/passive results.
    The trigger scan is cached per (entry_idx, direction) — amount depends
    only on entry price and ATR at entry, identical across leverages.
    """
    o = np.asarray(o, dtype=float); h = np.asarray(h, dtype=float); l = np.asarray(l, dtype=float)
    n = len(o)
    atr = rev.compute_atr(o, h, l, c=c, period=rev.ATR_PERIOD)
    h_list = h.tolist(); l_list = l.tolist()
    close = np.asarray(c, dtype=float) if c is not None else o
    tf_minutes = {"5Min": 5, "15Min": 15, "1Hour": 60}

    trigger_cache: dict[tuple[int, str], tuple] = {}

    enriched = []
    for record in records:
        i = int(record["entry_idx"])
        direction = record["direction"]
        leverage = int(record["leverage"])
        entry = float(record["entry_open"])
        is_ko = bool(record["ko"])
        ko_idx = int(record["ko_idx"]) if is_ko else None
        tf_min = tf_minutes[record["timeframe"]]

        atr_entry = float(atr[i])
        pct_amount = giveback_pct * entry
        amount = max(pct_amount, giveback_atr_mult * atr_entry) \
            if (np.isfinite(atr_entry) and atr_entry > 0) else pct_amount

        key = (i, direction)
        if key not in trigger_cache:
            trigger_cache[key] = _first_giveback_trigger(
                i, direction, entry, amount, h_list, l_list, n)
        trig_idx, trig_price = trigger_cache[key]

        if is_ko:
            end_price = float(record["end_price"]) if record.get("end_price") is not None else float(close[ko_idx])
            if trig_idx is not None and trig_idx < ko_idx:
                exit_type, exit_idx, exit_price = "giveback_exit", trig_idx, float(trig_price)
            else:
                exit_type, exit_idx, exit_price = "ko", ko_idx, float(record["barrier_price"])
            passive_under = -100.0 / leverage
        else:
            end_price = float(record["end_price"]) if record.get("end_price") is not None else float(close[n - 1])
            if trig_idx is not None:
                exit_type, exit_idx, exit_price = "giveback_exit", trig_idx, float(trig_price)
            else:
                exit_type, exit_idx, exit_price = "end", n - 1, end_price
            if record.get("end_result_underlying_pct") is not None:
                passive_under = float(record["end_result_underlying_pct"])
            elif direction == "long":
                passive_under = (end_price - entry) / entry * 100.0
            else:
                passive_under = (entry - end_price) / entry * 100.0

        if direction == "long":
            ret_under = (exit_price - entry) / entry * 100.0
        else:
            ret_under = (entry - exit_price) / entry * 100.0
        bars_held = int(exit_idx - i + 1)

        out = dict(record)
        out.update({
            "exit_giveback_amount": float(amount),
            "e7_exit_type": exit_type,
            "e7_exit_idx": int(exit_idx),
            "e7_exit_price": float(exit_price),
            "e7_bars_held": bars_held,
            "e7_trading_hours_held": float(bars_held * tf_min / 60.0),
            "e7_ret_underlying_pct": float(ret_under),
            "e7_ret_leveraged_pct_gross": float(leverage * ret_under),
            "e7_passive_ret_underlying_pct": float(passive_under),
            "e7_passive_ret_leveraged_pct_gross": float(leverage * passive_under),
        })
        enriched.append(out)
    return enriched
