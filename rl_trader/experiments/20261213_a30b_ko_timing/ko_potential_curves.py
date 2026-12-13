"""E6 potential metrics: maximal favourable excursion until KO / data end.

For every hypothetical entry the observation window is ``[i .. end_idx]``
with ``end_idx = ko_idx`` for KO entries and ``N-1`` for censored ones
(same barrier logic as A30/E2). Definitions (gross, without costs):

- ``mfe_underlying_pct``: favourable underlying move in % from ``entry_open``
  (long: max high in window; short: min low), clipped at >= 0.
- ``mfe_leveraged_pct_gross = leverage * mfe_underlying_pct`` — a purely
  hypothetical gross certificate value. It is a theoretical upper bound,
  **not** a realisable average certificate return from passive holding
  (no exit timing, no spread/fees, no path effects).
- ``ko_dist_pct = 100 / leverage``; ``mfe_vs_ko_ratio =
  mfe_underlying_pct / ko_dist_pct``.
- Giveback: ``mfe_underlying_pct`` minus the underlying result at the end
  of the window. End price is the close of ``end_idx`` when a ``c`` column
  exists, else the open of ``end_idx`` as documented proxy
  (``end_price_source``). Clipped at >= 0.
  ``giveback_leveraged_pct_gross = leverage * giveback_underlying_pct``.

Horizon MFE (for the time/holding curve): ``mfe_horizon_<H>_bars_pct`` uses
the window ``[i .. min(i+H-1, end_idx)]`` — i.e. potential reached within
H bars, capped at the KO bar. These are aggregate-only intermediates; the
per-entry CSV carries the final-window fields in ``POTENTIAL_FIELDS``.

All values are retrospective evaluation quantities — never model features.
"""

from __future__ import annotations

import numpy as np

import ko_timing_measure as tm


THRESHOLDS_PCT = (0.5, 1.0, 2.0, 3.0)
THRESHOLDS_KO_MULT = (0.25, 0.50, 0.75, 1.00)
HORIZONS_BARS = (1, 5, 20, 60, 240)

POTENTIAL_FIELDS = (
    "mfe_underlying_pct",
    "mfe_leveraged_pct_gross",
    "ko_dist_pct",
    "mfe_vs_ko_ratio",
    "end_price",
    "end_price_source",
    "end_result_underlying_pct",
    "giveback_underlying_pct",
    "giveback_leveraged_pct_gross",
)


def horizon_field(horizon_bars: int) -> str:
    return f"mfe_horizon_{int(horizon_bars)}_bars_pct"


def _favourable_pct(extreme_price, entry, direction):
    if direction == "long":
        move = extreme_price - entry
    else:
        move = entry - extreme_price
    return max(0.0, move / entry * 100.0)


def enrich_potential(records, o, h, l, c=None, extremes=None,
                     horizons=HORIZONS_BARS):
    """Return new records = input records + potential fields (+ horizon intermediates).

    Input records must carry the E2 timing fields (``entry_idx``,
    ``entry_open``, ``direction``, ``leverage``, ``ko``, ``ko_idx``).
    """
    o = np.asarray(o, dtype=float); h = np.asarray(h, dtype=float); l = np.asarray(l, dtype=float)
    n = len(o)
    if extremes is None:
        extremes = tm.build_extreme_tables(h, l)
    end_source = "c" if c is not None else "o_proxy"
    close = np.asarray(c, dtype=float) if c is not None else o

    enriched = []
    for record in records:
        i = int(record["entry_idx"])
        direction = record["direction"]
        leverage = int(record["leverage"])
        entry = float(record["entry_open"])
        end_idx = int(record["ko_idx"]) if record["ko"] else n - 1

        if direction == "long":
            mfe_idx = extremes["max_high"].arg_extreme(i, end_idx)
            extreme_price = float(h[mfe_idx])
        else:
            mfe_idx = extremes["min_low"].arg_extreme(i, end_idx)
            extreme_price = float(l[mfe_idx])
        mfe_pct = _favourable_pct(extreme_price, entry, direction)
        ko_dist = 100.0 / leverage

        end_price = float(close[end_idx])
        if direction == "long":
            end_result = (end_price - entry) / entry * 100.0
        else:
            end_result = (entry - end_price) / entry * 100.0
        giveback = max(0.0, mfe_pct - end_result)

        out = dict(record)
        out.update({
            "mfe_underlying_pct": float(mfe_pct),
            "mfe_leveraged_pct_gross": float(leverage * mfe_pct),
            "ko_dist_pct": float(ko_dist),
            "mfe_vs_ko_ratio": float(mfe_pct / ko_dist),
            "end_price": end_price,
            "end_price_source": end_source,
            "end_result_underlying_pct": float(end_result),
            "giveback_underlying_pct": float(giveback),
            "giveback_leveraged_pct_gross": float(leverage * giveback),
        })
        for horizon in horizons:
            win_end = min(i + int(horizon) - 1, end_idx)
            if direction == "long":
                idx_h = extremes["max_high"].arg_extreme(i, win_end)
                pct_h = _favourable_pct(float(h[idx_h]), entry, direction)
            else:
                idx_h = extremes["min_low"].arg_extreme(i, win_end)
                pct_h = _favourable_pct(float(l[idx_h]), entry, direction)
            out[horizon_field(horizon)] = float(pct_h)
        enriched.append(out)
    return enriched
