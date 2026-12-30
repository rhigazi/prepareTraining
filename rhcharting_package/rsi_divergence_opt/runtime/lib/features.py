"""Kausale Feature-Berechnung fuer das RHCharting-Paket rsi_divergence_opt.

Reine Python-Standardbibliothek (keine numpy/PyTorch-Abhaengigkeit).
Alle Features zur Bar i nutzen ausschliesslich Bars <= i.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

FEATURE_COLS = [
    "div_signal", "div_bull", "div_bear", "div_strength_norm", "div_regular",
    "rsi_norm", "ret1", "ret5", "range_norm", "atr_norm", "dist_sma38", "dist_sma80",
]


def rsi_wilder(close: Sequence[float], period: int = 14) -> List[float]:
    n = len(close)
    out = [float("nan")] * n
    if n <= period:
        return out
    gains = [0.0] * (n - 1)
    losses = [0.0] * (n - 1)
    for i in range(n - 1):
        d = close[i + 1] - close[i]
        if d > 0.0:
            gains[i] = d
        elif d < 0.0:
            losses[i] = -d
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    if avg_loss == 0.0:
        out[period] = 100.0 if avg_gain > 0.0 else 50.0
    else:
        out[period] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    for i in range(period + 1, n):
        avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
        if avg_loss == 0.0:
            out[i] = 100.0 if avg_gain > 0.0 else 50.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    return out


def atr_wilder(high: Sequence[float], low: Sequence[float],
               close: Sequence[float], period: int = 14) -> List[float]:
    n = len(close)
    out = [float("nan")] * n
    if n <= period:
        return out
    tr = [0.0] * n
    tr[0] = high[0] - low[0]
    for i in range(1, n):
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1]))
    val = sum(tr[1:period + 1]) / period
    out[period] = val
    for i in range(period + 1, n):
        val = (val * (period - 1) + tr[i]) / period
        out[i] = val
    return out


def _rolling_mean(values: Sequence[float], window: int) -> List[float]:
    n = len(values)
    out = [float("nan")] * n
    total = 0.0
    for i in range(n):
        total += values[i]
        if i >= window:
            total -= values[i - window]
        if i >= window - 1:
            out[i] = total / window
    return out


def _rolling_std(values: Sequence[float], window: int) -> List[float]:
    n = len(values)
    out = [float("nan")] * n
    for i in range(window - 1, n):
        window_vals = values[i - window + 1:i + 1]
        mean = sum(window_vals) / window
        var = sum((v - mean) ** 2 for v in window_vals) / max(window - 1, 1)
        out[i] = math.sqrt(var)
    return out


def _confirmed_pivot(prices: Sequence[float], p: int, left: int,
                     right: int, kind: str) -> bool:
    if p - left < 0 or p + right >= len(prices):
        return False
    window = prices[p - left:p + right + 1]
    if any(not math.isfinite(v) for v in window):
        return False
    if kind == "low":
        return all(prices[p] <= v for v in window) and sum(
            1 for v in window if v == prices[p]) == 1
    return all(prices[p] >= v for v in window) and sum(
        1 for v in window if v == prices[p]) == 1


def detect_divergences(high: Sequence[float], low: Sequence[float],
                       close: Sequence[float],
                       params: Dict[str, object]) -> Dict[str, List]:
    lookback = int(params["lookback"])
    min_gap = int(params["min_gap"])
    mode = str(params["mode"])
    tolerance = float(params["tolerance"])
    price_tolerance_atr = float(params.get("price_tolerance_atr", 0.0))
    atr_period = int(params.get("atr_period", 14))
    rsi_period = int(params["rsi_period"])
    n = len(close)
    rsi = rsi_wilder(close, rsi_period)
    atr = atr_wilder(high, low, close, atr_period)
    signals = [0] * n
    strength = [0.0] * n
    regular = [True] * n
    confirmed_lows: List[int] = []
    confirmed_highs: List[int] = []
    last_signal = -10 ** 9
    for t in range(n):
        p = t - lookback
        if p - lookback >= 0:
            if _confirmed_pivot(low, p, lookback, lookback, "low"):
                confirmed_lows.append(p)
            if _confirmed_pivot(high, p, lookback, lookback, "high"):
                confirmed_highs.append(p)
        if t - last_signal < min_gap:
            continue
        if not math.isfinite(rsi[t]):
            continue
        min_gap_eff = max(min_gap, lookback)
        start = max(0, t - lookback)
        is_new_low = all(math.isfinite(v) for v in low[start:t + 1]) and low[t] == min(low[start:t + 1])
        is_new_high = all(math.isfinite(v) for v in high[start:t + 1]) and high[t] == max(high[start:t + 1])
        ptol = price_tolerance_atr * atr[t] if math.isfinite(atr[t]) else 0.0
        best_dir = 0
        best_strength = 0.0
        best_regular = True
        if is_new_low and confirmed_lows:
            for prev in reversed(confirmed_lows):
                if t - prev < min_gap_eff:
                    continue
                if not math.isfinite(rsi[prev]):
                    break
                if low[t] < low[prev] - ptol and rsi[t] > rsi[prev] + tolerance and mode in ("regular", "both"):
                    cand = rsi[t] - rsi[prev]
                    if abs(cand) > abs(best_strength):
                        best_dir, best_strength, best_regular = 1, cand, True
                if (mode in ("hidden", "both") and low[t] > low[prev] + ptol
                        and rsi[t] < rsi[prev] - tolerance):
                    cand = rsi[t] - rsi[prev]
                    if abs(cand) > abs(best_strength):
                        best_dir, best_strength, best_regular = 1, cand, False
                break
        if is_new_high and confirmed_highs:
            for prev in reversed(confirmed_highs):
                if t - prev < min_gap_eff:
                    continue
                if not math.isfinite(rsi[prev]):
                    break
                if high[t] > high[prev] + ptol and rsi[t] < rsi[prev] - tolerance and mode in ("regular", "both"):
                    cand = rsi[prev] - rsi[t]
                    if abs(cand) > abs(best_strength):
                        best_dir, best_strength, best_regular = -1, cand, True
                if (mode in ("hidden", "both") and high[t] < high[prev] - ptol
                        and rsi[t] > rsi[prev] + tolerance):
                    cand = rsi[prev] - rsi[t]
                    if abs(cand) > abs(best_strength):
                        best_dir, best_strength, best_regular = -1, cand, False
                break
        if best_dir != 0:
            last_signal = t
            signals[t] = best_dir
            strength[t] = best_strength
            regular[t] = best_regular
    return {"signals": signals, "strength": strength, "regular": regular,
            "rsi": rsi, "atr": atr}


def compute_features(o: Sequence[float], h: Sequence[float],
                     l: Sequence[float], c: Sequence[float],
                     v: Sequence[float], div_params: Dict[str, object]) -> List[List[float]]:
    n = len(c)
    div = detect_divergences(h, l, c, div_params)
    signals = div["signals"]
    strength = div["strength"]
    regular = div["regular"]
    rsi = div["rsi"]
    atr_s = div["atr"]
    sma38 = _rolling_mean(c, 38)
    sma80 = _rolling_mean(c, 80)
    ret1 = [0.0] * n
    ret5 = [0.0] * n
    for i in range(n):
        prev = c[i - 1] if i > 0 else c[0]
        prev5 = c[i - 5] if i >= 5 else c[0]
        ret1[i] = math.log(max(c[i], 1e-12) / max(prev, 1e-12)) * 100.0
        ret5[i] = math.log(max(c[i], 1e-12) / max(prev5, 1e-12)) * 100.0
    features: List[List[float]] = []
    for i in range(n):
        atr = atr_s[i] if math.isfinite(atr_s[i]) and atr_s[i] > 0 else float("nan")
        range_norm = (h[i] - l[i]) / max(c[i], 1e-12) * 100.0
        atr_norm = atr / max(c[i], 1e-12) * 100.0 if math.isfinite(atr) else 0.0
        dist38 = (c[i] - sma38[i]) / atr if math.isfinite(atr) and math.isfinite(sma38[i]) else 0.0
        dist80 = (c[i] - sma80[i]) / atr if math.isfinite(atr) and math.isfinite(sma80[i]) else 0.0
        sig = signals[i]
        rsi_norm = rsi[i] / 100.0 if math.isfinite(rsi[i]) else 0.5
        row = [
            float(sig),
            1.0 if sig > 0 else 0.0,
            1.0 if sig < 0 else 0.0,
            min(abs(strength[i]) / 20.0, 1.0),
            1.0 if (sig != 0 and regular[i]) else 0.0,
            rsi_norm,
            ret1[i],
            ret5[i],
            range_norm,
            atr_norm,
            dist38,
            dist80,
        ]
        row = [max(-10.0, min(10.0, float(x))) if math.isfinite(x) else 0.0 for x in row]
        features.append(row)
    return features
