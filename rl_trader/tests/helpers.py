"""Hilfsmittel für die RL-Charakterisierungstests (A13 / P0).

Die synthetische Serie ist bewusst vollständig deterministisch: gleiche
Eingaben erzeugen byte-gleiche Arrays. Nur so sind Golden-Werte als
Baseline-Freeze sinnvoll.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

RL_TRADER_DIR = Path(__file__).resolve().parents[1]
if str(RL_TRADER_DIR) not in sys.path:
    sys.path.insert(0, str(RL_TRADER_DIR))

from env import (  # noqa: E402
    SeriesData,
    _causal_mid,
    _cross_events,
    _market_features,
    _rolling_mean,
)
from mid_targets import mr_mid_targets  # noqa: E402

START_NS = 1_700_000_000 * 10**9
BAR_NS = 3600 * 10**9


def _signal_arrays(n_bars: int, offset: float):
    """Deterministische Signalfeature-, Raw- und Filt-Arrays einer Profilreihe."""
    i = np.arange(n_bars, dtype=float)
    prob_bull = 0.5 + 0.4 * np.sin((i + 11.0 * offset) / 9.0)
    prob_bear = 0.5 + 0.4 * np.sin((i + 11.0 * offset) / 13.0 + 1.0)
    prob_neutral = np.clip(1.0 - np.abs(prob_bull - prob_bear), 0.0, 1.0)

    idx = np.arange(n_bars)
    raw = np.zeros(n_bars, dtype=np.int8)
    raw[idx % 11 == 2] = 1
    raw[idx % 13 == 7] = -1
    filt = np.zeros(n_bars, dtype=np.int8)
    filt[idx % 17 == 3] = 1
    filt[idx % 23 == 5] = -1

    conf = np.maximum(prob_bear, prob_bull)
    strength = np.abs(prob_bull - prob_bear)
    bars_since = np.full(n_bars, 100.0, dtype=np.float32)
    last = -1000
    for k in range(n_bars):
        if filt[k] != 0:
            last = k
        bars_since[k] = min(k - last, 100)
    bars_norm = np.clip(bars_since / 20.0, 0.0, 1.0)

    feats = np.column_stack([
        prob_bear, prob_neutral, prob_bull,
        raw.astype(np.float32), filt.astype(np.float32),
        conf, bars_norm, strength,
    ]).astype(np.float32)
    return feats, raw, filt


def make_series(n_bars: int = 240,
                profiles: Sequence[str] = ("ml4t",),
                mean_window: int = 20) -> SeriesData:
    """Erzeugt eine deterministische synthetische OHLCV-Serie mit Signalen.

    Preise: Sinus um 100 plus leichter Trend, damit SMA-Crosses und
    Mean-Reversion-Bewegungen entstehen.
    """
    i = np.arange(n_bars, dtype=float)
    close = 100.0 + 3.0 * np.sin(i / 7.0) + 0.02 * i
    high = close + 0.5 + 0.1 * np.sin(i / 3.0)
    low = close - 0.5 - 0.1 * np.cos(i / 5.0)
    open_ = close - 0.1
    volume = 1000.0 + i

    sma38 = _rolling_mean(close, 38)
    sma80 = _rolling_mean(close, 80)
    df = pd.DataFrame({"c": close, "h": high, "l": low})
    sma_cross = _cross_events(sma38 - sma80)
    targets = mr_mid_targets(high, low, close, sma_cross)

    series = SeriesData(
        ticker="SYN",
        timeframe="1Hour",
        t_ns=START_NS + np.arange(n_bars, dtype=np.int64) * BAR_NS,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
        market=_market_features(df),
        sma38=sma38.astype(np.float32),
        sma80=sma80.astype(np.float32),
        mid=_causal_mid(close, mean_window).astype(np.float32),
        sma_cross=sma_cross,
        mid_long=targets.mid_long,
        mid_short=targets.mid_short,
        mid_ext_idx_long=targets.ext_idx_long,
        mid_ext_idx_short=targets.ext_idx_short,
        mid_window_start=targets.window_start,
    )
    for offset, profile in enumerate(profiles):
        feats, raw, filt = _signal_arrays(n_bars, float(offset))
        series.signals[profile] = feats
        series.raw_pred[profile] = raw
        series.filt_pred[profile] = filt
    return series
