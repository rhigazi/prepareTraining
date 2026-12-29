"""Feature pipeline for the turning-point baseline model (16 ATR-normalised features).

The formulas are a self-contained copy of the training pipeline
(``prepareTraining.py`` / ``annotate_extremes.py``).  Every feature is computed
exclusively from OHLCV bars present in the request and is strictly causal:
bar ``i`` only uses bars ``<= i``.
"""

import numpy as np
import talib

FEATURE_COLS = [
    "feat_body_atr",
    "feat_upper_wick_atr",
    "feat_lower_wick_atr",
    "feat_close_pos_in_candle",
    "feat_dist_sma38_atr",
    "feat_dist_sma80_atr",
    "feat_diff_sma38_80_atr",
    "feat_dist_vwap_atr",
    "feat_sma38_slope",
    "feat_rsi21",
    "feat_rsi21_diff",
    "feat_cross_sma",
    "feat_adx14",
    "feat_stoch_k",
    "feat_stoch_d",
    "feat_rel_volume",
]


def compute_features(o, h, l, c, v, vw):
    """Compute the 16 baseline features from bar arrays.

    Parameters are 1-D float arrays of equal length in bar order.  ``vw`` may be
    ``None`` or contain non-finite values; those positions fall back to ``c``
    (documented in ``inputs.notes`` of ``model.json``).  Returns a float64 array
    of shape ``(n, 16)`` in ``FEATURE_COLS`` order.  Warmup/undefined values are
    ``NaN``; callers treat rows containing non-finite values as invalid.
    """
    o = np.asarray(o, dtype=float)
    h = np.asarray(h, dtype=float)
    l = np.asarray(l, dtype=float)
    c = np.asarray(c, dtype=float)
    v = np.asarray(v, dtype=float)
    if vw is None:
        vw_arr = c.copy()
    else:
        vw_arr = np.asarray(vw, dtype=float).copy()
        vw_arr[~np.isfinite(vw_arr)] = c[~np.isfinite(vw_arr)]

    n = len(c)
    if n == 0:
        return np.empty((0, len(FEATURE_COLS)), dtype=float)

    rsi = talib.RSI(c, timeperiod=21)
    sma38 = talib.SMA(c, timeperiod=38)
    sma80 = talib.SMA(c, timeperiod=80)

    cross_sma = np.zeros(n, dtype=int)
    diff = sma38 - sma80
    prev = np.roll(diff, 1)
    prev[0] = np.nan
    up_cross = (diff > 0) & (prev <= 0) & np.isfinite(diff) & np.isfinite(prev)
    down_cross = (diff < 0) & (prev >= 0) & np.isfinite(diff) & np.isfinite(prev)
    cross_sma[up_cross] = 1
    cross_sma[down_cross] = -1

    atr = talib.ATR(h, l, c, timeperiod=14)
    adx = talib.ADX(h, l, c, timeperiod=14)
    stoch_k, stoch_d = talib.STOCH(h, l, c)
    vol_sma20 = talib.SMA(v, timeperiod=20)

    sma38_shifted = np.roll(sma38, 3)
    sma38_shifted[:3] = np.nan
    rsi_shifted = np.roll(rsi, 1)
    rsi_shifted[0] = np.nan

    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        features = np.column_stack([
            (c - o) / atr,
            (h - np.maximum(o, c)) / atr,
            (np.minimum(o, c) - l) / atr,
            (c - l) / (h - l + 1e-8),
            (c - sma38) / atr,
            (c - sma80) / atr,
            (sma38 - sma80) / atr,
            (c - vw_arr) / atr,
            (sma38 - sma38_shifted) / atr,
            rsi,
            rsi - rsi_shifted,
            cross_sma,
            adx,
            stoch_k,
            stoch_d,
            v / vol_sma20,
        ])
    features = np.asarray(features, dtype=float)
    features[~np.isfinite(features)] = np.nan
    return features
