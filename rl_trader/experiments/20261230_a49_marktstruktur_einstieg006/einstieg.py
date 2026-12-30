#!/usr/bin/env python3
"""A49: Marktstruktur als Einstiegsbestaetigung im uebergeordneten Trend.

Baut auf der validierten A48-Logik (SMA5/SMA10-Segmente + SMA38/80) auf und
ergaenzt:
* Kausales HTF-Mapping: SMA38/80-Trend auf 1Hour wird auf LTF-Zeitstempel
  (5Min/15Min) nur mit abgeschlossenem 1Hour-Bar gemappt (kein Lookahead).
* Einstiegsregel: Long nur bei HTF up + LTF ``switch_up`` aus vorherigem
  bearish (Pullback-Ende), Short nur bei HTF down + LTF ``switch_down`` aus
  vorherigem bullish; kein Einstieg ohne vorherigen Gegenwechsel.
* Entry-Backtest mit Exit-Optionen (entgegengesetzter LTF-Switch,
  HTF-Trendwechsel, ATR-Stop, Max-Haltedauer) und identischen Kosten
  (5 bps + 1 bps pro Positionswechsel).
Die Kernfunktionen (SMAs, Segmente, Struktur, Relevanz, Target-Backtest)
sind eine isolierte Kopie der validierten A48-Mappe.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

DEFAULT_SMA5 = 5
DEFAULT_SMA10 = 10
DEFAULT_SMA38 = 38
DEFAULT_SMA80 = 80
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
EQ_REL_TOL = 1e-12


class MarktstrukturConfigError(ValueError):
    """Ungueltige Parameter im A49-Experiment."""


# ---------------------------------------------------------------------------
# Parameter-Validierung
# ---------------------------------------------------------------------------
def validate_sma_periods(sma5: Any, sma10: Any, sma38: Any, sma80: Any
                         ) -> Tuple[int, int, int, int]:
    vals = (sma5, sma10, sma38, sma80)
    for name, value in zip(("sma5", "sma10", "sma38", "sma80"), vals):
        if isinstance(value, bool) or not isinstance(value, int):
            raise MarktstrukturConfigError(f"{name} muss eine ganze Zahl sein")
    if not (2 <= sma5 < sma10 < sma38 < sma80 <= 200):
        raise MarktstrukturConfigError(
            "SMA-Perioden muessen 2 <= sma5 < sma10 < sma38 < sma80 <= 200 erfuellen")
    return int(sma5), int(sma10), int(sma38), int(sma80)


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


def _price_cmp(curr: float, prev: float) -> int:
    """-1/0/+1 mit definierter EQ-Toleranz."""
    tol = EQ_REL_TOL * max(1.0, abs(float(prev)))
    diff = float(curr) - float(prev)
    if abs(diff) <= tol:
        return 0
    return 1 if diff > 0 else -1


# ---------------------------------------------------------------------------
# Vier SMAs + Crosses (kausal)
# ---------------------------------------------------------------------------
def sma_context(close: Sequence[float] | np.ndarray,
                high: Optional[Sequence[float] | np.ndarray] = None,
                low: Optional[Sequence[float] | np.ndarray] = None,
                sma5: int = DEFAULT_SMA5,
                sma10: int = DEFAULT_SMA10,
                sma38: int = DEFAULT_SMA38,
                sma80: int = DEFAULT_SMA80,
                atr_period: int = DEFAULT_ATR_PERIOD) -> Dict[str, Any]:
    """Kausaler Kontext aller vier SMAs (Bars <= t)."""
    sma5, sma10, sma38, sma80 = validate_sma_periods(sma5, sma10, sma38, sma80)
    c = _as_float_array(close, "close")
    n = len(c)
    s5 = _rolling_mean(c, sma5)
    s10 = _rolling_mean(c, sma10)
    s38 = _rolling_mean(c, sma38)
    s80 = _rolling_mean(c, sma80)
    valid_seg = np.isfinite(s5) & np.isfinite(s10)
    valid_trend = np.isfinite(s38) & np.isfinite(s80)
    seg_state = np.zeros(n, dtype=np.int8)
    cross_seg = np.zeros(n, dtype=np.int8)
    last_seg: Optional[int] = None
    for t in range(n):
        if not valid_seg[t]:
            continue
        if s5[t] > s10[t]:
            s = 1
        elif s5[t] < s10[t]:
            s = -1
        else:
            s = last_seg if last_seg is not None else 0
        # Echter Cross nur zwischen +1 und -1; ein Wechsel 0 -> +/-1
        # (initiale SMA-Gleichheit) ist kein Cross.
        if last_seg in (-1, 1) and s in (-1, 1) and s != last_seg:
            cross_seg[t] = 1 if s > last_seg else -1
        last_seg = s
        seg_state[t] = s
    trend = np.zeros(n, dtype=np.int8)
    cross = np.zeros(n, dtype=np.int8)
    last_trend: Optional[int] = None
    for t in range(n):
        if not valid_trend[t]:
            continue
        if s38[t] > s80[t]:
            tr = 1
        elif s38[t] < s80[t]:
            tr = -1
        else:
            tr = last_trend if last_trend is not None else 0
        if last_trend in (-1, 1) and tr in (-1, 1) and tr != last_trend:
            cross[t] = 1 if tr > last_trend else -1
        last_trend = tr
        trend[t] = tr
    above38 = np.zeros(n, dtype=bool)
    above80 = np.zeros(n, dtype=bool)
    above38[valid_trend] = c[valid_trend] > s38[valid_trend]
    above80[valid_trend] = c[valid_trend] > s80[valid_trend]
    with np.errstate(divide="ignore", invalid="ignore"):
        spread_pct = np.where(valid_trend & (s80 != 0.0), (s38 - s80) / s80, np.nan)
        spread_atr = np.full(n, np.nan, dtype=float)
        if high is not None and low is not None:
            atr = atr_wilder(high, low, c, atr_period)
            spread_atr = np.where(valid_trend & np.isfinite(atr) & (atr > 0.0),
                                  (s38 - s80) / atr, np.nan)
    return {
        "sma5": s5, "sma10": s10, "sma38": s38, "sma80": s80,
        "valid_segment": valid_seg, "valid_trend": valid_trend,
        "segment_state": seg_state, "cross_segment": cross_seg,
        "trend": trend, "cross": cross,
        "above38": above38, "above80": above80,
        "spread_pct": spread_pct, "spread_atr": spread_atr,
        "params": {"sma5": sma5, "sma10": sma10, "sma38": sma38, "sma80": sma80,
                   "atr_period": int(atr_period)},
    }


# ---------------------------------------------------------------------------
# Segmente zwischen SMA5/SMA10-Crosses + kausale Bestaetigung am Cross
# ---------------------------------------------------------------------------
def detect_segments(close: Sequence[float] | np.ndarray,
                    high: Sequence[float] | np.ndarray,
                    low: Sequence[float] | np.ndarray,
                    sma5: int = DEFAULT_SMA5,
                    sma10: int = DEFAULT_SMA10,
                    sma38: int = DEFAULT_SMA38,
                    sma80: int = DEFAULT_SMA80,
                    ctx: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Liefert Segmente, Extrema und Bestaetigung am naechsten Cross.

    ``segments`` enthaelt abgeschlossene Segmente (mit ``confirm_idx``);
    ``current`` ist das noch offene Segment (nicht bestaetigt).
    """
    c = _as_float_array(close, "close")
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    if not (len(c) == len(h) == len(l)):
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    if ctx is None:
        ctx = sma_context(c, h, l, sma5, sma10, sma38, sma80)
    n = len(c)
    segments: List[Dict[str, Any]] = []
    confirmed: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for t in range(n):
        if not ctx["valid_segment"][t]:
            continue
        state = int(ctx["segment_state"][t])
        if state == 0:
            continue
        if current is None:
            current = {"state": state, "start_idx": t}
            continue
        if state != current["state"]:
            start = int(current["start_idx"])
            end = t - 1
            if end < start:
                current = {"state": state, "start_idx": t}
                continue
            if current["state"] == 1:
                rel = int(np.argmax(h[start:end + 1]))
                kind = "high"
                price = float(h[start + rel])
            else:
                rel = int(np.argmin(l[start:end + 1]))
                kind = "low"
                price = float(l[start + rel])
            extreme_idx = start + rel
            seg = {
                "state": int(current["state"]), "kind": kind,
                "start_idx": start, "end_idx": end,
                "extreme_idx": extreme_idx, "extreme_price": price,
                "confirm_idx": int(t), "confirmed": True,
            }
            segments.append(seg)
            confirmed.append({
                "confirm_idx": int(t), "kind": kind, "price": price,
                "extreme_idx": extreme_idx, "start_idx": start, "end_idx": end,
            })
            current = {"state": state, "start_idx": t}
    ongoing = None
    if current is not None:
        start = int(current["start_idx"])
        if current["state"] == 1:
            rel = int(np.argmax(h[start:n]))
            kind = "high"
            price = float(h[start + rel])
        else:
            rel = int(np.argmin(l[start:n]))
            kind = "low"
            price = float(l[start + rel])
        ongoing = {
            "state": int(current["state"]), "kind": kind,
            "start_idx": start, "end_idx": None,
            "extreme_idx": start + rel, "extreme_price": price,
            "confirm_idx": None, "confirmed": False,
        }
    return {
        "ctx": ctx, "segments": segments, "confirmed_extremes": confirmed,
        "current": ongoing,
        "n_segments_confirmed": len(segments),
    }


# ---------------------------------------------------------------------------
# Struktur-Klassifikation (HH/HL/LH/LL/EQ) + Richtungssignal
# ---------------------------------------------------------------------------
def classify_structure(close: Sequence[float] | np.ndarray,
                       high: Sequence[float] | np.ndarray,
                       low: Sequence[float] | np.ndarray,
                       sma5: int = DEFAULT_SMA5,
                       sma10: int = DEFAULT_SMA10,
                       sma38: int = DEFAULT_SMA38,
                       sma80: int = DEFAULT_SMA80,
                       causal: bool = True,
                       ctx: Optional[Mapping[str, Any]] = None,
                       segments: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Vergleicht benachbarte bestaetigte Segment-Highs/-Lows.

    Kausal: Ereigniszeitpunkt = Bestaetigungsbar (naechster SMA5/SMA10-Cross).
    Ex-post (``causal=False``): Ereigniszeitpunkt = tatsaechlicher Extrempunkt
    (Lookahead-Obergrenze, nicht handelbar).
    Richtung: HH/HL -> +1, LH/LL -> -1; bei Mischung/EQ/unvollstaendig bleibt
    die vorherige Richtung erhalten (Hysterese, initial 0).
    """
    c = _as_float_array(close, "close")
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    if not (len(c) == len(h) == len(l)):
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    if segments is None:
        segments = detect_segments(c, h, l, sma5, sma10, sma38, sma80, ctx=ctx)
    if ctx is None:
        ctx = segments["ctx"]
    n = len(c)
    raw_events: List[Dict[str, Any]] = []
    if causal:
        for ev in segments["confirmed_extremes"]:
            raw_events.append({
                "event_idx": int(ev["confirm_idx"]),
                "confirm_idx": int(ev["confirm_idx"]),
                "kind": ev["kind"], "price": float(ev["price"]),
                "extreme_idx": int(ev["extreme_idx"]),
                "start_idx": int(ev["start_idx"]), "end_idx": int(ev["end_idx"]),
            })
    else:
        for seg in segments["segments"]:
            raw_events.append({
                "event_idx": int(seg["extreme_idx"]),
                "confirm_idx": int(seg["confirm_idx"]),
                "kind": seg["kind"], "price": float(seg["extreme_price"]),
                "extreme_idx": int(seg["extreme_idx"]),
                "start_idx": int(seg["start_idx"]), "end_idx": int(seg["end_idx"]),
            })
    raw_events.sort(key=lambda e: (e["event_idx"], 0 if e["kind"] == "low" else 1))
    by_time: Dict[int, List[Dict[str, Any]]] = {}
    for ev in raw_events:
        by_time.setdefault(int(ev["event_idx"]), []).append(ev)
    trend = np.zeros(n, dtype=np.int8)
    switch_up = np.zeros(n, dtype=bool)
    switch_down = np.zeros(n, dtype=bool)
    events: List[Dict[str, Any]] = []
    last_high: Optional[float] = None
    last_low: Optional[float] = None
    high_label: Optional[str] = None
    low_label: Optional[str] = None
    current = 0
    for t in range(n):
        for ev in by_time.get(t, []):
            if ev["kind"] == "high":
                if last_high is None:
                    label = "H0"
                else:
                    cmp = _price_cmp(ev["price"], last_high)
                    label = "HH" if cmp > 0 else ("LH" if cmp < 0 else "EQ")
                last_high = ev["price"]
                high_label = label
            else:
                if last_low is None:
                    label = "L0"
                else:
                    cmp = _price_cmp(ev["price"], last_low)
                    label = "HL" if cmp > 0 else ("LL" if cmp < 0 else "EQ")
                last_low = ev["price"]
                low_label = label
            if high_label == "HH" and low_label == "HL":
                new_trend = 1
            elif high_label == "LH" and low_label == "LL":
                new_trend = -1
            else:
                new_trend = current
            if new_trend != current:
                current = new_trend
                if current == 1:
                    switch_up[t] = True
                elif current == -1:
                    switch_down[t] = True
            out_ev = dict(ev)
            out_ev["label"] = label
            events.append(out_ev)
        trend[t] = current
    return {
        "trend": trend, "switch_up": switch_up, "switch_down": switch_down,
        "events": events, "segments": segments, "ctx": ctx,
        "causal": bool(causal),
        "params": ctx["params"],
    }


def combined_direction(structure_trend: Sequence[int] | np.ndarray,
                       sma_trend: Sequence[int] | np.ndarray) -> np.ndarray:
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
        "n": matched, "mean": float(np.mean(arr)),
        "median": float(np.median(arr)),
        "min": int(np.min(arr)), "max": int(np.max(arr)),
    }


def concordance_metrics(structure_trend: Sequence[int] | np.ndarray,
                        sma_trend: Sequence[int] | np.ndarray,
                        structure_switch_up: Optional[Sequence[bool] | np.ndarray] = None,
                        structure_switch_down: Optional[Sequence[bool] | np.ndarray] = None,
                        sma_cross: Optional[Sequence[int] | np.ndarray] = None,
                        valid: Optional[Sequence[bool] | np.ndarray] = None,
                        max_bars: Optional[int] = None) -> Dict[str, Any]:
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
        "n_agree": agree, "n_disagree": disagree,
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
            # Nicht vorzeichenbehaftet: Bars ab t bis zum naechsten
            # gleichgerichteten Gegenereignis (>= 0), keine Lead/Lag-Aussage.
            out["structure_to_next_sma"] = {
                "up": _lead_lag_metrics(up_idx, np.ones(len(up_idx), dtype=int),
                                        cr_bull, np.ones(len(cr_bull), dtype=int),
                                        max_bars=max_bars),
                "down": _lead_lag_metrics(down_idx, -np.ones(len(down_idx), dtype=int),
                                          cr_bear, -np.ones(len(cr_bear), dtype=int),
                                          max_bars=max_bars),
            }
        all_sw = np.concatenate([up_idx, down_idx])
        all_dir = np.concatenate([np.ones(len(up_idx), dtype=int),
                                  -np.ones(len(down_idx), dtype=int)])
        order = np.argsort(all_sw)
        if sma_cross is not None:
            cr = np.asarray(sma_cross, dtype=int)
            cr_idx = np.where(cr != 0)[0]
            out["sma_to_next_structure"] = _lead_lag_metrics(
                cr_idx, cr[cr_idx], all_sw[order], all_dir[order],
                max_bars=max_bars)
    return out


# ---------------------------------------------------------------------------
# Wendepunkt-Labels + Relevanzstatistik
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
    """Average Precision mit Tie-Gruppen (wie A46/A47, reihenfolgeunabhaengig)."""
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
        valid_future[i] = (i + h) < n
        bull_hit[i] = _future_hit(tp, i, 1, h)
        bear_hit[i] = _future_hit(tp, i, -1, h)
    eval_mask = ev & valid_future
    sig_mask = sig != 0
    bull_mask = (sig == 1) & eval_mask
    bear_mask = (sig == -1) & eval_mask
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
    score_bull = np.where((sig == 1) & eval_mask, score, 0.0)
    score_bear = np.where((sig == -1) & eval_mask, score, 0.0)
    y_bull = eval_mask & bull_hit
    y_bear = eval_mask & bear_hit
    pr_bull = average_precision_binary(y_bull, score_bull)
    pr_bear = average_precision_binary(y_bear, score_bear)
    return {
        "horizon": h,
        "n_bars_evaluated": n_bars,
        "n_bars_base": n_base,
        "n_signals": n_signals, "n_bull": n_bull, "n_bear": n_bear,
        "hits": hits, "bull_hits": bull_hits, "bear_hits": bear_hits,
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
        "pr_auc_bull": float(pr_bull), "pr_auc_bear": float(pr_bear),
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
    bull_hit_rate = float(bull_hits / n_bull) if n_bull else 0.0
    bear_hit_rate = float(bear_hits / n_bear) if n_bear else 0.0
    bull_lift = (bull_hit_rate / bull_base) if bull_base > 0 else None
    bear_lift = (bear_hit_rate / bear_base) if bear_base > 0 else None
    weights = [max(int(r.get("n_bars_evaluated", 0)), 1) for r in rows]
    total_w = max(sum(weights), 1)
    weighted_pr = (sum(float(r.get("pr_auc", 0.0)) * w for r, w in zip(rows, weights))
                   / total_w)
    weighted_pr_bull = (sum(float(r.get("pr_auc_bull", 0.0)) * w
                            for r, w in zip(rows, weights)) / total_w)
    weighted_pr_bear = (sum(float(r.get("pr_auc_bear", 0.0)) * w
                            for r, w in zip(rows, weights)) / total_w)
    return {
        "n_series": len(rows),
        "n_bars_evaluated": sum(int(r.get("n_bars_evaluated", 0)) for r in rows),
        "n_bars_base": n_base,
        "n_signals": n_signals, "n_bull": n_bull, "n_bear": n_bear,
        "hits": hits,
        "hit_rate": float(hit_rate),
        "hit_rate_ci": wilson_ci(hits, n_signals),
        "bull_hit_rate": bull_hit_rate,
        "bear_hit_rate": bear_hit_rate,
        "base_rate": float(base_rate),
        "bull_base_rate": float(bull_base),
        "bear_base_rate": float(bear_base),
        "bull_lift": float(bull_lift) if bull_lift is not None else None,
        "bear_lift": float(bear_lift) if bear_lift is not None else None,
        "lift": float(lift) if lift is not None else None,
        "pr_auc": float(weighted_pr),
        "pr_auc_bull": float(weighted_pr_bull),
        "pr_auc_bear": float(weighted_pr_bear),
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
        close_position(n - 1, float(c[-1]), "end_of_series")
        curve.append(equity)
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
        "gross_profit": float(gains),
        "gross_loss": float(abs(losses)),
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
            "hit_rate": 0.0, "profit_factor": None,
            "mean_profit_factor": None,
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
    gains = sum(float(r.get("gross_profit", 0.0)) for r in rows)
    losses = sum(float(r.get("gross_loss", 0.0)) for r in rows)
    pooled_pf = float(gains / losses) if losses > 0.0 else None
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
        "profit_factor": pooled_pf,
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


# ---------------------------------------------------------------------------
# A49: Multi-Timeframe-Mapping (kausal, nur abgeschlossene HTF-Bars)
# ---------------------------------------------------------------------------
TIMEFRAME_NS: Dict[str, int] = {
    "5Min": 5 * 60 * 10**9,
    "15Min": 15 * 60 * 10**9,
    "1Hour": 60 * 60 * 10**9,
}


def map_htf_trend(ltf_t_ns: Sequence[int] | np.ndarray,
                  ltf_timeframe: str,
                  htf_t_ns: Sequence[int] | np.ndarray,
                  htf_trend: Sequence[int] | np.ndarray,
                  htf_valid: Optional[Sequence[bool] | np.ndarray] = None,
                  htf_timeframe: str = "1Hour") -> Dict[str, Any]:
    """Mappt den HTF-Trend kausal auf LTF-Bars.

    Zeitstempel sind Bar-Startzeiten. Ein HTF-Bar ist erst nach seinem Close
    (``htf_t + dauer_htf``) abgeschlossen und darf fuer eine LTF-Entscheidung
    zum Close der LTF-Bar (``ltf_t + dauer_ltf``) verwendet werden. Es wird
    der letzte abgeschlossene HTF-Bar genommen (auch ueber Luecken hinweg:
    letzter bekannter Zustand bleibt gueltig); vor dem ersten abgeschlossenen
    HTF-Bar ist der gemappte Trend 0 (kein Einstieg).
    """
    if ltf_timeframe not in TIMEFRAME_NS:
        raise MarktstrukturConfigError(f"unbekannter LTF-Timeframe: {ltf_timeframe}")
    if htf_timeframe not in TIMEFRAME_NS:
        raise MarktstrukturConfigError(f"unbekannter HTF-Timeframe: {htf_timeframe}")
    lt = np.asarray(ltf_t_ns, dtype="int64")
    ht = np.asarray(htf_t_ns, dtype="int64")
    tr = np.asarray(htf_trend, dtype=np.int8)
    if len(ht) != len(tr):
        raise MarktstrukturConfigError("htf_t_ns und htf_trend muessen gleich lang sein")
    if len(tr) > 0 and np.any(np.diff(ht) < 0):
        raise MarktstrukturConfigError("htf_t_ns muss aufsteigend sortiert sein")
    if len(lt) > 0 and np.any(np.diff(lt) < 0):
        raise MarktstrukturConfigError("ltf_t_ns muss aufsteigend sortiert sein")
    if htf_valid is None:
        valid = np.ones(len(tr), dtype=bool)
    else:
        valid = np.asarray(htf_valid, dtype=bool)
        if len(valid) != len(tr):
            raise MarktstrukturConfigError("htf_valid muss gleich lang sein")
    ltf_dur = TIMEFRAME_NS[ltf_timeframe]
    htf_dur = TIMEFRAME_NS[htf_timeframe]
    decision_time = lt + ltf_dur
    ready_time = ht + htf_dur
    if len(ready_time) == 0:
        idx = np.full(len(lt), -1, dtype=np.int64)
    else:
        idx = np.searchsorted(ready_time, decision_time, side="right") - 1
    mapped = np.zeros(len(lt), dtype=np.int8)
    has_bar = idx >= 0
    if len(tr) > 0:
        ok = has_bar.copy()
        ok[ok] = np.asarray(valid, dtype=bool)[idx[ok]]
        mapped[ok] = tr[idx[ok]]
    return {
        "trend": mapped,
        "htf_index": idx.astype(np.int64),
        "has_completed_bar": has_bar,
        "n_mapped": int(np.sum(has_bar)),
        "n_ltf": int(len(lt)),
        "ltf_timeframe": ltf_timeframe,
        "htf_timeframe": htf_timeframe,
        "gap_policy": "letzter abgeschlossener HTF-Bar bleibt bis zum naechsten gueltig",
    }


def htf_change_events(mapped_trend: Sequence[int] | np.ndarray) -> np.ndarray:
    """Richtungswechsel im gemappten HTF-Trend (nur zwischen +1 und -1)."""
    m = np.asarray(mapped_trend, dtype=int)
    out = np.zeros(len(m), dtype=bool)
    if len(m) > 1:
        out[1:] = (m[1:] != m[:-1]) & (m[1:] != 0) & (m[:-1] != 0)
    return out


def structure_entry_signals(structure: Mapping[str, Any],
                            htf_trend: Sequence[int] | np.ndarray
                            ) -> Dict[str, np.ndarray]:
    """Long nur bei HTF up + switch_up aus vorherigem bearish (-1).

    Short symmetrisch: HTF down + switch_down aus vorherigem bullish (+1).
    Initiale Struktur (0 -> +1/-1) ist kein Einstieg (kein vorheriger
    Gegenwechsel); ebenso kein Einstieg gegen den HTF-Trend.
    """
    trend = np.asarray(structure["trend"], dtype=int)
    n = len(trend)
    htf = np.asarray(htf_trend, dtype=int)
    if len(htf) != n:
        raise MarktstrukturConfigError("htf_trend muss gleich lang sein")
    prev = np.zeros(n, dtype=int)
    if n > 1:
        prev[1:] = trend[:-1]
    switch_up = np.asarray(structure["switch_up"], dtype=bool)
    switch_down = np.asarray(structure["switch_down"], dtype=bool)
    long = switch_up & (prev == -1) & (htf == 1)
    short = switch_down & (prev == 1) & (htf == -1)
    return {"entry_long": long, "entry_short": short}


# ---------------------------------------------------------------------------
# A49: Entry-Backtest mit konfigurierbaren Exits
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EntryBacktestConfig:
    cost_bps: float = COST_BPS
    slippage_bps: float = SLIPPAGE_BPS
    max_hold_bars: Optional[int] = None
    atr_stop_mult: float = 0.0
    atr_period: int = DEFAULT_ATR_PERIOD
    exit_structure_opposite: bool = True
    exit_htf_change: bool = False

    def validate(self) -> "EntryBacktestConfig":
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
        for name in ("exit_structure_opposite", "exit_htf_change"):
            if not isinstance(getattr(self, name), bool):
                raise MarktstrukturConfigError(f"{name} muss bool sein")
        return self

    @property
    def cost_rate(self) -> float:
        return float(self.cost_bps + self.slippage_bps) / 10_000.0


def run_entry_backtest(high: Sequence[float] | np.ndarray,
                       low: Sequence[float] | np.ndarray,
                       close: Sequence[float] | np.ndarray,
                       entry_long: Sequence[bool] | np.ndarray,
                       entry_short: Sequence[bool] | np.ndarray,
                       structure_switch_up: Sequence[bool] | np.ndarray,
                       structure_switch_down: Sequence[bool] | np.ndarray,
                       htf_trend: Sequence[int] | np.ndarray,
                       atr: Optional[Sequence[float] | np.ndarray] = None,
                       config: Optional[EntryBacktestConfig] = None,
                       include_trades: bool = True) -> Dict[str, Any]:
    """Deterministischer Entry-/Exit-Backtest (Long/Short/Flat, Close-Fills).

    Entry nur bei Signal; Exit ueber konfigurierte Regeln:
    * entgegengesetzter LTF-Strukturwechsel (``exit_structure_opposite``),
    * HTF-Trendwechsel gegen die Position (``exit_htf_change``),
    * ATR-Stop (intrabar, exakt zum Stop-Preis) und Max-Haltedauer.
    Ein entgegengesetztes Entry-Signal schliesst eine laufende Position und
    eroeffnet ggf. die Gegenposition (zwei Positionswechsel, doppelte Kosten).
    """
    cfg = (config or EntryBacktestConfig()).validate()
    c = np.asarray(close, dtype=float)
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    n = len(c)
    if not (len(h) == len(l) == n) or n == 0:
        raise MarktstrukturConfigError("high/low/close muessen gleich lang sein")
    el = np.asarray(entry_long, dtype=bool)
    es = np.asarray(entry_short, dtype=bool)
    su = np.asarray(structure_switch_up, dtype=bool)
    sd = np.asarray(structure_switch_down, dtype=bool)
    ht = np.asarray(htf_trend, dtype=int)
    if not all(len(x) == n for x in (el, es, su, sd, ht)):
        raise MarktstrukturConfigError("Signal-Arrays muessen gleich lang sein")
    if np.any((el & es)):
        raise MarktstrukturConfigError("entry_long und entry_short duerfen nicht gleichzeitig true sein")
    if atr is None:
        atr_arr = atr_wilder(h, l, c, cfg.atr_period)
    else:
        atr_arr = np.asarray(atr, dtype=float)
        if len(atr_arr) != n:
            raise MarktstrukturConfigError("atr muss gleich lang sein")
    hchange = htf_change_events(ht)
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

    def open_position(t: int, direction: int) -> None:
        nonlocal equity, base_equity, position, entry_idx, entry_price
        nonlocal stop_price, equity_before_entry, position_changes
        equity_before_entry = equity
        equity *= (1.0 - cost_rate)
        position = int(direction)
        position_changes += 1
        entry_idx = int(t)
        entry_price = float(c[t])
        base_equity = equity
        a_t = float(atr_arr[t]) if np.isfinite(atr_arr[t]) else float("nan")
        if cfg.atr_stop_mult > 0.0 and np.isfinite(a_t) and a_t > 0.0:
            stop_price = entry_price - position * cfg.atr_stop_mult * a_t
        else:
            stop_price = float("nan")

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
            exit_reason: Optional[str] = None
            if position == 1:
                if es[t]:
                    exit_reason = "opposite_entry"
                elif cfg.exit_structure_opposite and sd[t]:
                    exit_reason = "structure_opposite"
                elif cfg.exit_htf_change and hchange[t] and ht[t] == -1:
                    exit_reason = "htf_change"
            elif position == -1:
                if el[t]:
                    exit_reason = "opposite_entry"
                elif cfg.exit_structure_opposite and su[t]:
                    exit_reason = "structure_opposite"
                elif cfg.exit_htf_change and hchange[t] and ht[t] == 1:
                    exit_reason = "htf_change"
            if position != 0 and exit_reason is not None:
                close_position(t, float(c[t]), exit_reason)
            if position == 0:
                if el[t]:
                    open_position(t, 1)
                elif es[t]:
                    open_position(t, -1)
            if (position != 0 and cfg.max_hold_bars is not None
                    and t > entry_idx and t - entry_idx >= cfg.max_hold_bars):
                close_position(t, float(c[t]), "max_hold")
        if position != 0:
            mark = base_equity * (1.0 + position * (float(c[t]) / entry_price - 1.0))
            curve.append(mark)
        else:
            curve.append(equity)
    if position != 0:
        close_position(n - 1, float(c[-1]), "end_of_series")
        curve.append(equity)
    curve_arr = np.asarray(curve, dtype=float)
    running_peak = np.maximum.accumulate(curve_arr)
    dd = 1.0 - curve_arr / np.maximum(running_peak, 1e-12)
    max_dd = float(np.max(dd)) if curve_arr.size > 0 else 0.0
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
        "gross_profit": float(gains),
        "gross_loss": float(abs(losses)),
        "trades_detail": trades if include_trades else [],
        "cost_bps": float(cfg.cost_bps),
        "slippage_bps": float(cfg.slippage_bps),
        "max_hold_bars": cfg.max_hold_bars,
        "atr_stop_mult": float(cfg.atr_stop_mult),
        "exit_structure_opposite": bool(cfg.exit_structure_opposite),
        "exit_htf_change": bool(cfg.exit_htf_change),
    }
