#!/usr/bin/env python3
"""A48: Marktstruktur (HH/HL/LH/LL) kombiniert mit SMA(38/80).

Enthaelt die kausalen Bausteine:
* Swing-Erkennung mit Bestaetigungsverzoegerung ``k`` (linkes/rechtes Fenster),
* Struktur-Klassifikation (HH/HL/LH/LL) und Trendwechsel per Musterwechsel
  oder Bruch des letzten bestaetigten Swing-Levels (BOS/CHoCH),
* kausaler SMA(fast/slow)-Kontext (Lage, Cross, Abstand in %/ATR),
* Konkordanz/Lead-Lag, Relevanzstatistik (Wendepunkt-Labels wie A45/A46),
* deterministischer Backtest mit 5 bps Kommission + 1 bps Slippage.

Alle Berechnungen verwenden ausschliesslich Bars <= t (Leak-Test in den
Tests). Ex-post-Varianten sind explizit als Lookahead-Obergrenze markiert.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

DEFAULT_SWING_K = 5
SWING_K_MIN = 2
SWING_K_MAX = 20
DEFAULT_SWING_GRID = (2, 3, 5, 10)
DEFAULT_SMA_FAST = 38
DEFAULT_SMA_SLOW = 80
DEFAULT_ATR_PERIOD = 14
COST_BPS = 5.0
SLIPPAGE_BPS = 1.0
DEFAULT_HORIZON = 6
DEFAULT_LABEL_RULE: Dict[str, Any] = {
    "type": "swing_high_low",
    "window_left": 6,
    "window_right": 6,
    "min_move_atr": 1.5,
    "atr_period": 14,
    "future_horizon_bars": 6,
}
VALID_MODES = ("pattern", "break")


class MarktstrukturConfigError(ValueError):
    """Ungueltige Parameter im A48-Experiment."""


# ---------------------------------------------------------------------------
# Parameter-Validierung
# ---------------------------------------------------------------------------
def validate_swing_k(k: Any) -> int:
    if isinstance(k, bool) or not isinstance(k, int):
        raise MarktstrukturConfigError("swing_k muss eine ganze Zahl sein")
    if k < SWING_K_MIN or k > SWING_K_MAX:
        raise MarktstrukturConfigError(
            f"swing_k muss zwischen {SWING_K_MIN} und {SWING_K_MAX} liegen")
    return int(k)


def validate_sma_periods(sma_fast: Any, sma_slow: Any) -> Tuple[int, int]:
    for name, value in (("sma_fast", sma_fast), ("sma_slow", sma_slow)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise MarktstrukturConfigError(f"{name} muss eine ganze Zahl sein")
    if sma_fast < 2 or sma_slow > 200 or sma_fast >= sma_slow:
        raise MarktstrukturConfigError(
            "sma_fast >= 2, sma_slow <= 200 und sma_fast < sma_slow erforderlich")
    return int(sma_fast), int(sma_slow)


def validate_mode(mode: Any) -> str:
    if mode not in VALID_MODES:
        raise MarktstrukturConfigError(
            f"mode muss eines von {VALID_MODES} sein: {mode!r}")
    return str(mode)


def validate_horizon(horizon: Any) -> int:
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise MarktstrukturConfigError("horizon muss eine ganze Zahl >= 1 sein")
    return int(horizon)


def _as_float_array(values: Sequence[float] | np.ndarray, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise MarktstrukturConfigError(f"{name} muss eindimensional sein")
    return arr


def _rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    n = len(values)
    out = np.full(n, np.nan, dtype=float)
    if window <= 0 or window > n:
        return out
    valid = np.isfinite(values)
    if not bool(np.all(valid)):
        for i in range(window - 1, n):
            chunk = values[i - window + 1:i + 1]
            if bool(np.all(np.isfinite(chunk))):
                out[i] = float(np.mean(chunk))
        return out
    cs = np.concatenate(([0.0], np.cumsum(values)))
    out[window - 1:] = (cs[window:] - cs[:-window]) / float(window)
    return out


def atr_wilder(high: Sequence[float] | np.ndarray,
               low: Sequence[float] | np.ndarray,
               close: Sequence[float] | np.ndarray,
               period: int = 14) -> np.ndarray:
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    if isinstance(period, bool) or not isinstance(period, int) or period < 1:
        raise MarktstrukturConfigError("atr_period muss >= 1 sein")
    n = len(c)
    tr = np.full(n, np.nan, dtype=float)
    for i in range(n):
        if i == 0:
            tr[i] = h[i] - l[i]
        else:
            prev = c[i - 1]
            tr[i] = max(h[i] - l[i], abs(h[i] - prev), abs(l[i] - prev))
    out = np.full(n, np.nan, dtype=float)
    if n < period:
        return out
    seed = float(np.mean(tr[:period]))
    if np.isfinite(seed):
        out[period - 1] = seed
    for i in range(period, n):
        if np.isfinite(out[i - 1]) and np.isfinite(tr[i]):
            out[i] = (out[i - 1] * (period - 1) + tr[i]) / float(period)
    return out


# ---------------------------------------------------------------------------
# Swing-Erkennung (kausal mit Bestaetigungsbar i+k)
# ---------------------------------------------------------------------------
def detect_swings(high: Sequence[float] | np.ndarray,
                  low: Sequence[float] | np.ndarray,
                  k: int = DEFAULT_SWING_K,
                  causal: bool = True) -> Dict[str, Any]:
    """Erkennt Swing-Highs/Lows ueber ein Fenster ``k`` links/rechts.

    Grenzfall gleicher Hochs/Tiefs: Ein Pivot gilt nur, wenn sein Wert im
    Fenster eindeutig maximal/minimal ist (kein Gleichstand). Ein Pivot ``i``
    ist kausal erst ab Bar ``i+k`` bestaetigt; ``causal=False`` ist die
    ausdrueckliche Ex-post-Lookahead-Variante (Obergrenze).
    """
    k = validate_swing_k(k)
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    if len(h) != len(l):
        raise MarktstrukturConfigError("high und low muessen gleich lang sein")
    n = len(h)
    pivot_high = np.zeros(n, dtype=bool)
    pivot_low = np.zeros(n, dtype=bool)
    confirmed_high = np.zeros(n, dtype=bool)
    confirmed_low = np.zeros(n, dtype=bool)
    high_pivot_at = np.full(n, -1, dtype=int)
    low_pivot_at = np.full(n, -1, dtype=int)
    if n < 2 * k + 1:
        return {
            "k": k, "causal": bool(causal),
            "swing_high_pivot": pivot_high, "swing_low_pivot": pivot_low,
            "confirmed_high": confirmed_high, "confirmed_low": confirmed_low,
            "high_pivot_at": high_pivot_at, "low_pivot_at": low_pivot_at,
        }
    for i in range(k, n - k):
        wh = h[i - k:i + k + 1]
        wl = l[i - k:i + k + 1]
        if not (np.all(np.isfinite(wh)) and np.all(np.isfinite(wl))):
            continue
        if h[i] == np.max(wh) and int(np.sum(wh == h[i])) == 1:
            pivot_high[i] = True
            t_conf = i if not causal else i + k
            confirmed_high[t_conf] = True
            high_pivot_at[t_conf] = i
        if l[i] == np.min(wl) and int(np.sum(wl == l[i])) == 1:
            pivot_low[i] = True
            t_conf = i if not causal else i + k
            confirmed_low[t_conf] = True
            low_pivot_at[t_conf] = i
    return {
        "k": k, "causal": bool(causal),
        "swing_high_pivot": pivot_high, "swing_low_pivot": pivot_low,
        "confirmed_high": confirmed_high, "confirmed_low": confirmed_low,
        "high_pivot_at": high_pivot_at, "low_pivot_at": low_pivot_at,
    }


# ---------------------------------------------------------------------------
# Struktur-Klassifikation (HH/HL/LH/LL) + Wechselmodi
# ---------------------------------------------------------------------------
def classify_structure(high: Sequence[float] | np.ndarray,
                       low: Sequence[float] | np.ndarray,
                       close: Sequence[float] | np.ndarray,
                       k: int = DEFAULT_SWING_K,
                       mode: str = "pattern",
                       causal: bool = True) -> Dict[str, Any]:
    """Klassifiziert bestaetigte Swings und leitet die Trendrichtung ab.

    * ``pattern``: Aufwaertstrend sobald letztes Hoch HH und letztes Tief HL;
      Abwaertstrend bei LH und LL; Wechsel beim reinen Musterwechsel.
    * ``break``: Wechsel erst, wenn der Close das letzte bestaetigte Swing-Hoch
      (nach oben) bzw. Swing-Tief (nach unten) bricht (BOS/CHoCH).
    """
    k = validate_swing_k(k)
    mode = validate_mode(mode)
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    sw = detect_swings(h, l, k, causal=causal)
    n = len(c)
    trend = np.zeros(n, dtype=np.int8)
    switch_up = np.zeros(n, dtype=bool)
    switch_down = np.zeros(n, dtype=bool)
    events: List[Dict[str, Any]] = []
    last_high_price: Optional[float] = None
    last_low_price: Optional[float] = None
    last_high_label: Optional[str] = None
    last_low_label: Optional[str] = None
    current = 0

    for t in range(n):
        if sw["confirmed_high"][t]:
            pivot = int(sw["high_pivot_at"][t])
            price = float(h[pivot])
            if last_high_price is None:
                label = "H0"
            elif price > last_high_price:
                label = "HH"
            elif price < last_high_price:
                label = "LH"
            else:
                label = "EQ"
            last_high_price = price
            if label in ("HH", "LH"):
                last_high_label = label
            events.append({"confirm_idx": t, "pivot_idx": pivot,
                           "kind": "high", "label": label,
                           "price": price})
        if sw["confirmed_low"][t]:
            pivot = int(sw["low_pivot_at"][t])
            price = float(l[pivot])
            if last_low_price is None:
                label = "L0"
            elif price > last_low_price:
                label = "HL"
            elif price < last_low_price:
                label = "LL"
            else:
                label = "EQ"
            last_low_price = price
            if label in ("HL", "LL"):
                last_low_label = label
            events.append({"confirm_idx": t, "pivot_idx": pivot,
                           "kind": "low", "label": label,
                           "price": price})

        if mode == "pattern":
            bull = last_high_label == "HH" and last_low_label == "HL"
            bear = last_high_label == "LH" and last_low_label == "LL"
            if bull and current != 1:
                current = 1
                switch_up[t] = True
            elif bear and current != -1:
                current = -1
                switch_down[t] = True
        else:
            if (last_high_price is not None and np.isfinite(c[t])
                    and c[t] > last_high_price and current != 1):
                current = 1
                switch_up[t] = True
            elif (last_low_price is not None and np.isfinite(c[t])
                  and c[t] < last_low_price and current != -1):
                current = -1
                switch_down[t] = True
        trend[t] = current

    return {
        "k": k, "mode": mode, "causal": bool(causal),
        "trend": trend,
        "switch_up": switch_up,
        "switch_down": switch_down,
        "swings": sw,
        "events": events,
    }


# ---------------------------------------------------------------------------
# SMA(38/80)-Kontext (kausal)
# ---------------------------------------------------------------------------
def sma_context(close: Sequence[float] | np.ndarray,
                high: Optional[Sequence[float] | np.ndarray] = None,
                low: Optional[Sequence[float] | np.ndarray] = None,
                sma_fast: int = DEFAULT_SMA_FAST,
                sma_slow: int = DEFAULT_SMA_SLOW,
                atr_period: int = DEFAULT_ATR_PERIOD) -> Dict[str, Any]:
    fast, slow = validate_sma_periods(sma_fast, sma_slow)
    c = _as_float_array(close, "close")
    n = len(c)
    sma_f = _rolling_mean(c, fast)
    sma_s = _rolling_mean(c, slow)
    valid = np.isfinite(sma_f) & np.isfinite(sma_s)
    cross = np.zeros(n, dtype=np.int8)
    trend = np.zeros(n, dtype=np.int8)
    for t in range(n):
        if not valid[t]:
            continue
        if sma_f[t] > sma_s[t]:
            trend[t] = 1
        elif sma_f[t] < sma_s[t]:
            trend[t] = -1
        if t > 0 and valid[t - 1]:
            prev_diff = sma_f[t - 1] - sma_s[t - 1]
            diff = sma_f[t] - sma_s[t]
            if prev_diff <= 0.0 and diff > 0.0:
                cross[t] = 1
            elif prev_diff >= 0.0 and diff < 0.0:
                cross[t] = -1
    above_fast = np.zeros(n, dtype=bool)
    above_slow = np.zeros(n, dtype=bool)
    above_fast[valid] = c[valid] > sma_f[valid]
    above_slow[valid] = c[valid] > sma_s[valid]
    with np.errstate(divide="ignore", invalid="ignore"):
        spread_pct = np.where(valid & (sma_s != 0.0),
                              (sma_f - sma_s) / sma_s, np.nan)
        spread_atr = np.full(n, np.nan, dtype=float)
        if high is not None and low is not None:
            atr = atr_wilder(high, low, c, atr_period)
            spread_atr = np.where(valid & np.isfinite(atr) & (atr > 0.0),
                                  (sma_f - sma_s) / atr, np.nan)
    return {
        "sma_fast": sma_f, "sma_slow": sma_s, "valid": valid,
        "cross": cross, "trend": trend,
        "above_fast": above_fast, "above_slow": above_slow,
        "spread_pct": spread_pct, "spread_atr": spread_atr,
        "params": {"sma_fast": fast, "sma_slow": slow,
                   "atr_period": int(atr_period)},
    }


def combined_direction(structure_trend: Sequence[int] | np.ndarray,
                       sma_trend: Sequence[int] | np.ndarray) -> np.ndarray:
    """Konkordanzfilter: Richtung nur wenn Struktur und SMA gleichgerichtet."""
    s = np.asarray(structure_trend, dtype=int)
    m = np.asarray(sma_trend, dtype=int)
    if len(s) != len(m):
        raise MarktstrukturConfigError("structure/sma muessen gleich lang sein")
    out = np.zeros(len(s), dtype=np.int8)
    mask = (s != 0) & (s == m)
    out[mask] = s[mask]
    return out


# ---------------------------------------------------------------------------
# Konkordanz & Lead/Lag
# ---------------------------------------------------------------------------
def _lead_lag_metrics(switch_idx: np.ndarray, switch_dir: np.ndarray,
                      other_idx: np.ndarray, other_dir: np.ndarray,
                      max_bars: Optional[int] = None) -> Dict[str, Any]:
    leads: List[int] = []
    matched = 0
    for t, d in zip(switch_idx, switch_dir):
        t = int(t)
        d = int(d)
        pos = int(np.searchsorted(other_idx, t, side="left"))
        found = None
        for j in range(pos, len(other_idx)):
            if int(other_dir[j]) == d:
                found = int(other_idx[j])
                break
        if found is not None:
            lead = found - t
            if max_bars is None or lead <= max_bars:
                leads.append(lead)
                matched += 1
    if not leads:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None}
    arr = np.asarray(leads, dtype=float)
    return {
        "n": matched,
        "mean": float(np.mean(arr)),
        "median": float(np.median(arr)),
        "min": int(np.min(arr)),
        "max": int(np.max(arr)),
    }


def concordance_metrics(structure_trend: Sequence[int] | np.ndarray,
                        sma_trend: Sequence[int] | np.ndarray,
                        structure_switch_up: Optional[Sequence[bool] | np.ndarray] = None,
                        structure_switch_down: Optional[Sequence[bool] | np.ndarray] = None,
                        sma_cross: Optional[Sequence[int] | np.ndarray] = None,
                        valid: Optional[Sequence[bool] | np.ndarray] = None,
                        max_bars: Optional[int] = None) -> Dict[str, Any]:
    """Uebereinstimmung, Widerspruch und Lead/Lag in Bars."""
    s = np.asarray(structure_trend, dtype=int)
    m = np.asarray(sma_trend, dtype=int)
    if len(s) != len(m):
        raise MarktstrukturConfigError("structure/sma muessen gleich lang sein")
    v = (np.ones(len(s), dtype=bool) if valid is None
         else np.asarray(valid, dtype=bool))
    if len(v) != len(s):
        raise MarktstrukturConfigError("valid muss gleich lang sein")
    both = v & (s != 0) & (m != 0)
    n_both = int(np.sum(both))
    agree = int(np.sum(both & (s == m)))
    disagree = n_both - agree
    out: Dict[str, Any] = {
        "n_valid": int(np.sum(v)),
        "n_both_directional": n_both,
        "n_agree": agree,
        "n_disagree": disagree,
        "concordance_rate": float(agree / n_both) if n_both else 0.0,
        "disagreement_rate": float(disagree / n_both) if n_both else 0.0,
        "joint_counts": {
            "up_up": int(np.sum(both & (s == 1) & (m == 1))),
            "up_down": int(np.sum(both & (s == 1) & (m == -1))),
            "down_up": int(np.sum(both & (s == -1) & (m == 1))),
            "down_down": int(np.sum(both & (s == -1) & (m == -1))),
        },
    }
    if structure_switch_up is not None or structure_switch_down is not None:
        up_idx = (np.where(np.asarray(structure_switch_up, dtype=bool))[0]
                  if structure_switch_up is not None else np.array([], dtype=int))
        down_idx = (np.where(np.asarray(structure_switch_down, dtype=bool))[0]
                    if structure_switch_down is not None else np.array([], dtype=int))
        if sma_cross is not None:
            cr = np.asarray(sma_cross, dtype=int)
            if len(cr) != len(s):
                raise MarktstrukturConfigError("sma_cross muss gleich lang sein")
            cr_bull = np.where(cr == 1)[0]
            cr_bear = np.where(cr == -1)[0]
            leads_up = _lead_lag_metrics(up_idx, np.ones(len(up_idx), dtype=int),
                                         cr_bull, np.ones(len(cr_bull), dtype=int),
                                         max_bars=max_bars)
            leads_down = _lead_lag_metrics(down_idx, -np.ones(len(down_idx), dtype=int),
                                           cr_bear, -np.ones(len(cr_bear), dtype=int),
                                           max_bars=max_bars)
            out["structure_leads_sma"] = {"up": leads_up, "down": leads_down}
        all_sw = np.concatenate([up_idx, down_idx])
        all_dir = np.concatenate([np.ones(len(up_idx), dtype=int),
                                  -np.ones(len(down_idx), dtype=int)])
        order = np.argsort(all_sw)
        if sma_cross is not None:
            cr = np.asarray(sma_cross, dtype=int)
            cr_idx = np.where(cr != 0)[0]
            out["sma_leads_structure"] = _lead_lag_metrics(
                cr_idx, cr[cr_idx], all_sw[order], all_dir[order],
                max_bars=max_bars)
    return out


# ---------------------------------------------------------------------------
# Wendepunkt-Labels (swing_high_low wie A45/A46) + Relevanzstatistik
# ---------------------------------------------------------------------------
def swing_labels(high: Sequence[float] | np.ndarray,
                 low: Sequence[float] | np.ndarray,
                 close: Sequence[float] | np.ndarray,
                 window_left: int = 6, window_right: int = 6,
                 min_move_atr: float = 1.5, atr_period: int = 14
                 ) -> Tuple[np.ndarray, np.ndarray]:
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    n = len(c)
    atr = atr_wilder(h, l, c, atr_period)
    labels = np.zeros(n, dtype=np.int8)
    evaluated = np.zeros(n, dtype=bool)
    wl, wr = int(window_left), int(window_right)
    for i in range(wl, n - wr):
        if not np.isfinite(atr[i]) or atr[i] <= 0.0:
            continue
        win_h = h[i - wl:i + wr + 1]
        win_l = l[i - wl:i + wr + 1]
        fut_h = h[i + 1:i + wr + 1]
        fut_l = l[i + 1:i + wr + 1]
        if not (np.all(np.isfinite(win_h)) and np.all(np.isfinite(win_l))
                and np.all(np.isfinite(fut_h)) and np.all(np.isfinite(fut_l))):
            continue
        evaluated[i] = True
        roll_max_h = float(np.max(win_h))
        roll_min_l = float(np.min(win_l))
        drop = h[i] - float(np.min(fut_l))
        rise = float(np.max(fut_h)) - l[i]
        high_cand = (h[i] == roll_max_h and drop >= min_move_atr * atr[i])
        low_cand = (l[i] == roll_min_l and rise >= min_move_atr * atr[i])
        if high_cand and low_cand:
            if drop / atr[i] > rise / atr[i]:
                labels[i] = -1
            elif rise / atr[i] > drop / atr[i]:
                labels[i] = 1
        elif high_cand:
            labels[i] = -1
        elif low_cand:
            labels[i] = 1
    return labels, evaluated


def average_precision_binary(y_true: Sequence[bool] | np.ndarray,
                             scores: Sequence[float] | np.ndarray) -> float:
    """Average Precision ohne sklearn (Tie-Gruppen deterministisch).

    Gleich bewertete Kandidaten werden als eine Schwelle zusammengefasst
    (wie A46/A47), damit das Ergebnis nicht von der Reihenfolge der Ties
    abhaengt.
    """
    y = np.asarray(y_true, dtype=bool)
    s = np.asarray(scores, dtype=float)
    if len(y) == 0 or not bool(np.any(y)):
        return 0.0
    if not bool(np.any(s > 0)):
        return 0.0
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
    total_pos = max(int(y.sum()), 1)
    ap = 0.0
    cum_tp = 0
    cum_fp = 0
    prev_recall = 0.0
    i = 0
    n = len(y_sorted)
    while i < n:
        j = i
        group_pos = 0
        while j < n and s_sorted[j] == s_sorted[i]:
            if y_sorted[j]:
                group_pos += 1
            else:
                cum_fp += 1
            j += 1
        cum_tp += group_pos
        if group_pos:
            precision = cum_tp / max(cum_tp + cum_fp, 1)
            recall = cum_tp / total_pos
            ap += (recall - prev_recall) * precision
            prev_recall = recall
        i = j
    return float(ap)


def _future_hit(tp: np.ndarray, idx: int, direction: int, horizon: int) -> bool:
    end = min(len(tp), idx + horizon + 1)
    if idx >= end:
        return False
    return bool(np.any(tp[idx:end] == direction))


def wilson_ci(k: int, n: int, z: float = 1.96) -> Dict[str, Optional[float]]:
    if n <= 0:
        return {"low": None, "high": None}
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * np.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return {"low": float(max(0.0, center - half)),
            "high": float(min(1.0, center + half))}


def evaluate_relevance(signals: Sequence[int] | np.ndarray,
                       labels: Sequence[int] | np.ndarray,
                       evaluated: Sequence[bool] | np.ndarray,
                       horizon: int = DEFAULT_HORIZON,
                       strength: Optional[Sequence[float] | np.ndarray] = None
                       ) -> Dict[str, Any]:
    """Trefferquote/Basisrate/Lift/PR-AUC fuer Richtungssignale vs. Labels.

    ``signals`` ist eine kausale Ereignisreihe (+1 bullisch/Up-Wechsel,
    -1 baerisch/Down-Wechsel, 0 kein Signal). Treffer: passendes
    Wendepunkt-Label (+1 Tief, -1 Hoch) im Fenster ``[t, t+horizon]``.
    """
    h = validate_horizon(horizon)
    sig = np.asarray(signals, dtype=int)
    tp = np.asarray(labels, dtype=int)
    ev = np.asarray(evaluated, dtype=bool)
    n = len(tp)
    if len(sig) != n or len(ev) != n:
        raise MarktstrukturConfigError("signals/labels/evaluated muessen gleich lang sein")
    if strength is None:
        score = np.abs(sig).astype(float)
    else:
        score = np.abs(np.asarray(strength, dtype=float))
        if len(score) != n:
            raise MarktstrukturConfigError("strength muss gleich lang sein")
    bull_hit = np.zeros(n, dtype=bool)
    bear_hit = np.zeros(n, dtype=bool)
    valid_future = np.zeros(n, dtype=bool)
    for i in range(n):
        # Vollstaendiges Zukunftsfenster [i, i+h] nur wenn i+h < n; sonst
        # wuerde die Basisrate am Serienende verzerrt.
        valid_future[i] = (i + h) < n
        bull_hit[i] = _future_hit(tp, i, 1, h)
        bear_hit[i] = _future_hit(tp, i, -1, h)
    eval_mask = ev & valid_future
    sig_mask = sig != 0
    bull_mask = (sig == 1) & valid_future
    bear_mask = (sig == -1) & valid_future
    n_bars = int(np.sum(eval_mask))
    n_signals = int(np.sum(bull_mask | bear_mask))
    n_bull = int(np.sum(bull_mask))
    n_bear = int(np.sum(bear_mask))
    bull_hits = int(np.sum(bull_mask & bull_hit))
    bear_hits = int(np.sum(bear_mask & bear_hit))
    hits = bull_hits + bear_hits
    no_sig = eval_mask & ~sig_mask
    n_base = int(np.sum(no_sig))
    base_bull_hits = int(np.sum(no_sig & bull_hit))
    base_bear_hits = int(np.sum(no_sig & bear_hit))
    bull_base = base_bull_hits / n_base if n_base else 0.0
    bear_base = base_bear_hits / n_base if n_base else 0.0
    if n_bull + n_bear:
        base_rate = (bull_base * n_bull + bear_base * n_bear) / (n_bull + n_bear)
    else:
        base_rate = 0.0
    hit_rate = hits / n_signals if n_signals else 0.0
    lift = hit_rate / base_rate if base_rate > 0 else None
    score_bull = np.where(sig == 1, score, 0.0)
    score_bear = np.where(sig == -1, score, 0.0)
    y_bull = eval_mask & bull_hit
    y_bear = eval_mask & bear_hit
    pr_bull = average_precision_binary(y_bull, score_bull)
    pr_bear = average_precision_binary(y_bear, score_bear)
    return {
        "horizon": h,
        "n_bars_evaluated": n_bars,
        "n_bars_base": n_base,
        "n_signals": n_signals,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "bull_hits": bull_hits,
        "bear_hits": bear_hits,
        "hit_rate": float(hit_rate),
        "hit_rate_ci": wilson_ci(hits, n_signals),
        "bull_hit_rate": float(bull_hits / n_bull) if n_bull else 0.0,
        "bear_hit_rate": float(bear_hits / n_bear) if n_bear else 0.0,
        "base_rate": float(base_rate),
        "bull_base_rate": float(bull_base),
        "bear_base_rate": float(bear_base),
        "base_bull_hits": int(base_bull_hits),
        "base_bear_hits": int(base_bear_hits),
        "lift": float(lift) if lift is not None else None,
        "pr_auc": float((pr_bull + pr_bear) / 2.0),
        "pr_auc_bull": float(pr_bull),
        "pr_auc_bear": float(pr_bear),
    }


def aggregate_relevance(items: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(items)
    n_signals = sum(int(r.get("n_signals", 0)) for r in rows)
    hits = sum(int(r.get("hits", 0)) for r in rows)
    n_bull = sum(int(r.get("n_bull", 0)) for r in rows)
    n_bear = sum(int(r.get("n_bear", 0)) for r in rows)
    bull_hits = sum(int(r.get("bull_hits", 0)) for r in rows)
    bear_hits = sum(int(r.get("bear_hits", 0)) for r in rows)
    n_base = sum(int(r.get("n_bars_base", 0)) for r in rows)
    base_bull_hits = sum(
        int(r["base_bull_hits"]) if "base_bull_hits" in r else
        int(round(float(r.get("bull_base_rate", 0.0)) * int(r.get("n_bars_base", 0))))
        for r in rows)
    base_bear_hits = sum(
        int(r["base_bear_hits"]) if "base_bear_hits" in r else
        int(round(float(r.get("bear_base_rate", 0.0)) * int(r.get("n_bars_base", 0))))
        for r in rows)
    hit_rate = hits / n_signals if n_signals else 0.0
    bull_base = base_bull_hits / n_base if n_base else 0.0
    bear_base = base_bear_hits / n_base if n_base else 0.0
    base_rate = ((bull_base * n_bull + bear_base * n_bear) / (n_bull + n_bear)
                 if (n_bull + n_bear) else 0.0)
    lift = hit_rate / base_rate if base_rate > 0 else None
    weights = [max(int(r.get("n_bars_evaluated", 0)), 1) for r in rows]
    weighted_pr = (sum(float(r.get("pr_auc", 0.0)) * w for r, w in zip(rows, weights))
                   / max(sum(weights), 1))
    return {
        "n_series": len(rows),
        "n_bars_evaluated": sum(int(r.get("n_bars_evaluated", 0)) for r in rows),
        "n_bars_base": n_base,
        "n_signals": n_signals,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "hit_rate": float(hit_rate),
        "hit_rate_ci": wilson_ci(hits, n_signals),
        "bull_hit_rate": float(bull_hits / n_bull) if n_bull else 0.0,
        "bear_hit_rate": float(bear_hits / n_bear) if n_bear else 0.0,
        "base_rate": float(base_rate),
        "bull_base_rate": float(bull_base),
        "bear_base_rate": float(bear_base),
        "lift": float(lift) if lift is not None else None,
        "pr_auc": float(weighted_pr),
    }


# ---------------------------------------------------------------------------
# Backtest (identischer Rahmen, deterministisch)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BacktestConfig:
    cost_bps: float = COST_BPS
    slippage_bps: float = SLIPPAGE_BPS
    max_hold_bars: Optional[int] = 50
    atr_stop_mult: float = 0.0
    atr_period: int = DEFAULT_ATR_PERIOD

    def validate(self) -> "BacktestConfig":
        for name in ("cost_bps", "slippage_bps"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise MarktstrukturConfigError(f"{name} muss eine Zahl sein")
            if not np.isfinite(float(value)) or float(value) < 0.0:
                raise MarktstrukturConfigError(f"{name} muss >= 0 sein")
        if self.max_hold_bars is not None:
            if isinstance(self.max_hold_bars, bool) or not isinstance(self.max_hold_bars, int):
                raise MarktstrukturConfigError("max_hold_bars muss ganze Zahl oder None sein")
            if self.max_hold_bars < 1:
                raise MarktstrukturConfigError("max_hold_bars muss >= 1 sein")
        if isinstance(self.atr_stop_mult, bool) or not isinstance(self.atr_stop_mult, (int, float)):
            raise MarktstrukturConfigError("atr_stop_mult muss eine Zahl sein")
        if not np.isfinite(float(self.atr_stop_mult)) or float(self.atr_stop_mult) < 0.0:
            raise MarktstrukturConfigError("atr_stop_mult muss >= 0 sein")
        if isinstance(self.atr_period, bool) or not isinstance(self.atr_period, int):
            raise MarktstrukturConfigError("atr_period muss eine ganze Zahl sein")
        if not (2 <= self.atr_period <= 200):
            raise MarktstrukturConfigError("atr_period muss zwischen 2 und 200 liegen")
        return self

    @property
    def cost_rate(self) -> float:
        return float(self.cost_bps + self.slippage_bps) / 10_000.0


def run_backtest(high: Sequence[float] | np.ndarray,
                 low: Sequence[float] | np.ndarray,
                 close: Sequence[float] | np.ndarray,
                 target: Sequence[int] | np.ndarray,
                 atr: Optional[Sequence[float] | np.ndarray] = None,
                 config: Optional[BacktestConfig] = None,
                 include_trades: bool = True) -> Dict[str, Any]:
    """Deterministischer Long/Short/Flat-Backtest auf Ziel-Positionen.

    ``target[t]`` ist die kausal bei Bar ``t`` bekannte Ziel-Position
    (-1/0/+1); umgesetzt wird am Close von ``t`` (nur Bars <= t).
    Jeder Positionswechsel kostet ``(cost_bps + slippage_bps)`` bps; ein Flip
    ist Ausstieg + Einstieg (zwei Wechsel). Optional ATR-Stop intrabar und
    maximale Haltedauer.
    """
    cfg = (config or BacktestConfig()).validate()
    c = np.asarray(close, dtype=float)
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    tgt = np.asarray(target, dtype=int)
    n = len(c)
    if not (len(h) == len(l) == n) or n == 0:
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    if len(tgt) != n or np.any(~np.isin(tgt, (-1, 0, 1))):
        raise MarktstrukturConfigError("target muss gleich lang sein und -1/0/+1 enthalten")
    if atr is None:
        atr_arr = atr_wilder(h, l, c, cfg.atr_period)
    else:
        atr_arr = np.asarray(atr, dtype=float)
        if len(atr_arr) != n:
            raise MarktstrukturConfigError("atr muss gleich lang sein")

    cost_rate = cfg.cost_rate
    equity = 1.0
    base_equity = 1.0
    position = 0
    entry_idx = -10**9
    entry_price = 0.0
    stop_price = float("nan")
    equity_before_entry = 1.0
    position_changes = 0
    trades: List[Dict[str, Any]] = []
    curve: List[float] = [1.0]
    peak = 1.0

    def close_position(t: int, price: float, reason: str) -> None:
        nonlocal equity, base_equity, position, position_changes
        gross = position * (price / entry_price - 1.0)
        equity = base_equity * (1.0 + gross) * (1.0 - cost_rate)
        trade_net = float(equity / equity_before_entry - 1.0)
        if include_trades:
            trades.append({
                "entry_idx": int(entry_idx), "exit_idx": int(t),
                "direction": int(position), "entry_price": float(entry_price),
                "exit_price": float(price), "gross_return": float(gross),
                "net_return": trade_net, "exit_reason": reason,
            })
        else:
            trades.append({"net_return": trade_net, "exit_reason": reason})
        position = 0
        base_equity = equity
        position_changes += 1

    for t in range(n):
        stopped = False
        if position != 0 and t > entry_idx and np.isfinite(stop_price):
            if position == 1 and l[t] <= stop_price:
                close_position(t, float(stop_price), "atr_stop")
                stopped = True
            elif position == -1 and h[t] >= stop_price:
                close_position(t, float(stop_price), "atr_stop")
                stopped = True
        if not stopped:
            desired = int(tgt[t])
            if position != 0 and desired != position:
                close_position(t, float(c[t]), "target_change")
            if position == 0 and desired != 0:
                equity_before_entry = equity
                equity *= (1.0 - cost_rate)
                position = desired
                position_changes += 1
                entry_idx = t
                entry_price = float(c[t])
                base_equity = equity
                a_t = float(atr_arr[t]) if np.isfinite(atr_arr[t]) else float("nan")
                if cfg.atr_stop_mult > 0.0 and np.isfinite(a_t) and a_t > 0.0:
                    stop_price = entry_price - position * cfg.atr_stop_mult * a_t
                else:
                    stop_price = float("nan")
            if (position != 0 and cfg.max_hold_bars is not None
                    and t > entry_idx and t - entry_idx >= cfg.max_hold_bars):
                close_position(t, float(c[t]), "max_hold")
        if position != 0:
            mark = base_equity * (1.0 + position * (float(c[t]) / entry_price - 1.0))
            curve.append(mark)
            peak = max(peak, mark)
        else:
            curve.append(equity)
            peak = max(peak, equity)
        if position != 0:
            peak = max(peak, float(curve[-1]))
    if position != 0:
        close_position(n - 1, float(c[-1]), "end_of_series")
        curve.append(equity)
        peak = max(peak, equity)
    curve_arr = np.asarray(curve, dtype=float)
    if curve_arr.size > 0:
        running_peak = np.maximum.accumulate(curve_arr)
        dd = 1.0 - curve_arr / np.maximum(running_peak, 1e-12)
        max_dd = float(np.max(dd))
    else:
        max_dd = 0.0
    trade_returns = [float(tr["net_return"]) for tr in trades]
    gains = sum(r for r in trade_returns if r > 0)
    losses = sum(r for r in trade_returns if r < 0)
    pf = float(gains / abs(losses)) if losses < 0 else None
    return {
        "net_return": float(equity - 1.0),
        "trades": len(trades),
        "position_changes": int(position_changes),
        "max_drawdown": max_dd,
        "hit_rate": float(np.mean([r > 0 for r in trade_returns])) if trade_returns else 0.0,
        "avg_trade_return": float(np.mean(trade_returns)) if trade_returns else 0.0,
        "profit_factor": pf,
        "trades_detail": trades if include_trades else [],
        "cost_bps": float(cfg.cost_bps),
        "slippage_bps": float(cfg.slippage_bps),
        "max_hold_bars": cfg.max_hold_bars,
        "atr_stop_mult": float(cfg.atr_stop_mult),
    }


def aggregate_backtests(items: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(items)
    if not rows:
        return {
            "n_series": 0, "mean_net_return": 0.0, "median_net_return": 0.0,
            "mean_trades": 0.0, "total_trades": 0, "mean_position_changes": 0.0,
            "total_position_changes": 0, "mean_max_drawdown": 0.0,
            "hit_rate": 0.0, "mean_profit_factor": None,
        }
    nets = [float(r.get("net_return", 0.0)) for r in rows]
    trades = [int(r.get("trades", 0)) for r in rows]
    changes = [int(r.get("position_changes", 0)) for r in rows]
    dds = [float(r.get("max_drawdown", 0.0)) for r in rows]
    traded = [(float(r.get("hit_rate", 0.0)), int(r.get("trades", 0)))
              for r in rows if int(r.get("trades", 0)) > 0]
    traded_total = sum(w for _, w in traded)
    hit_weighted = (sum(h * t for h, t in traded) / traded_total
                    if traded_total > 0 else 0.0)
    pfs = [float(r["profit_factor"]) for r in rows
           if r.get("profit_factor") is not None]
    return {
        "n_series": len(rows),
        "mean_net_return": float(np.mean(nets)),
        "median_net_return": float(np.median(nets)),
        "mean_trades": float(np.mean(trades)),
        "total_trades": int(np.sum(trades)),
        "mean_position_changes": float(np.mean(changes)),
        "total_position_changes": int(np.sum(changes)),
        "mean_max_drawdown": float(np.mean(dds)),
        "hit_rate": float(hit_weighted),
        "mean_profit_factor": float(np.mean(pfs)) if pfs else None,
    }


def shuffle_array(arr: Sequence[Any] | np.ndarray, seed: int) -> np.ndarray:
    a = np.asarray(arr)
    rng = np.random.default_rng(int(seed))
    return a[rng.permutation(len(a))].copy()


def shift_array(arr: Sequence[Any] | np.ndarray, shift: int, fill: Any = 0) -> np.ndarray:
    a = np.asarray(arr)
    out = np.full_like(a, fill)
    s = int(shift)
    if s == 0:
        return a.copy()
    if s > 0:
        if s < len(a):
            out[s:] = a[:-s]
    else:
        s = -s
        if s < len(a):
            out[:-s] = a[s:]
    return out
