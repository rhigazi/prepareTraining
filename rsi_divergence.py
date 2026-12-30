#!/usr/bin/env python3
"""Kausale RSI-Divergenz-Erkennung und Relevanz-Statistik (A45).

Alle Signale zur Bar ``t`` verwenden ausschliesslich Bars ``<= t``.
Die Wendepunkt-Labels (``swing_high_low``) sind ausschliesslich fuer die
Statistik/Bewertung gedacht und werden nie zur Signalberechnung genutzt.

Konventionen
------------
* Signal ``+1`` = bullische Divergenz (erwartet Tief-Wendepunkt).
* Signal ``-1`` = baerische Divergenz (erwartet Hoch-Wendepunkt).
* ``0`` = keine Divergenz.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, Tuple

import numpy as np

MODES = ("regular", "hidden", "both")


class DivergenceConfigError(ValueError):
    """Ungueltige Divergenz-Konfiguration."""


A46_LOOKBACK_MIN = 10
A46_LOOKBACK_MAX = 100
A46_SMA_MIN = 2
A46_SMA_FAST_MAX = 199
A46_SMA_SLOW_MAX = 200


@dataclass(frozen=True)
class DivergenceConfig:
    rsi_period: int = 14
    lookback: int = 5
    min_gap: int = 5
    mode: str = "regular"
    tolerance: float = 0.0
    price_tolerance_atr: float = 0.0
    atr_period: int = 14
    sma_fast: int = 38
    sma_slow: int = 80

    def validate(self) -> "DivergenceConfig":
        if isinstance(self.rsi_period, bool) or not isinstance(self.rsi_period, int):
            raise DivergenceConfigError("rsi_period muss eine ganze Zahl sein")
        if not (2 <= self.rsi_period <= 200):
            raise DivergenceConfigError("rsi_period muss zwischen 2 und 200 liegen")
        if isinstance(self.lookback, bool) or not isinstance(self.lookback, int):
            raise DivergenceConfigError("lookback muss eine ganze Zahl sein")
        if not (1 <= self.lookback <= 100):
            raise DivergenceConfigError("lookback muss zwischen 1 und 100 liegen")
        if isinstance(self.min_gap, bool) or not isinstance(self.min_gap, int):
            raise DivergenceConfigError("min_gap muss eine ganze Zahl sein")
        if not (1 <= self.min_gap <= 200):
            raise DivergenceConfigError("min_gap muss zwischen 1 und 200 liegen")
        if self.mode not in MODES:
            raise DivergenceConfigError(f"mode muss in {MODES} liegen")
        if isinstance(self.tolerance, bool) or not isinstance(self.tolerance, (int, float)):
            raise DivergenceConfigError("tolerance muss eine Zahl sein")
        if not np.isfinite(float(self.tolerance)) or not (0.0 <= float(self.tolerance) <= 99.0):
            raise DivergenceConfigError("tolerance muss in [0, 99] liegen")
        if isinstance(self.price_tolerance_atr, bool) or not isinstance(
            self.price_tolerance_atr, (int, float)
        ):
            raise DivergenceConfigError("price_tolerance_atr muss eine Zahl sein")
        if (not np.isfinite(float(self.price_tolerance_atr))
                or not (0.0 <= float(self.price_tolerance_atr) <= 10.0)):
            raise DivergenceConfigError("price_tolerance_atr muss in [0, 10] liegen")
        if isinstance(self.atr_period, bool) or not isinstance(self.atr_period, int):
            raise DivergenceConfigError("atr_period muss eine ganze Zahl sein")
        if not (2 <= self.atr_period <= 200):
            raise DivergenceConfigError("atr_period muss zwischen 2 und 200 liegen")
        if isinstance(self.sma_fast, bool) or not isinstance(self.sma_fast, int):
            raise DivergenceConfigError("sma_fast muss eine ganze Zahl sein")
        if isinstance(self.sma_slow, bool) or not isinstance(self.sma_slow, int):
            raise DivergenceConfigError("sma_slow muss eine ganze Zahl sein")
        if not (A46_SMA_MIN <= self.sma_fast <= A46_SMA_FAST_MAX):
            raise DivergenceConfigError(
                f"sma_fast muss zwischen {A46_SMA_MIN} und {A46_SMA_FAST_MAX} liegen")
        if not (A46_SMA_MIN + 1 <= self.sma_slow <= A46_SMA_SLOW_MAX):
            raise DivergenceConfigError(
                f"sma_slow muss zwischen {A46_SMA_MIN + 1} und {A46_SMA_SLOW_MAX} liegen")
        if self.sma_fast >= self.sma_slow:
            raise DivergenceConfigError("sma_fast muss kleiner als sma_slow sein")
        return self

    def to_dict(self) -> Dict[str, Any]:
        """A45-kompatibles Parameter-Dict (ohne die A46-SMA-Felder)."""
        return {k: getattr(self, k) for k in (
            "rsi_period", "lookback", "min_gap", "mode", "tolerance",
            "price_tolerance_atr", "atr_period")}

    def to_a46_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "DivergenceConfig":
        if not isinstance(data, Mapping):
            raise DivergenceConfigError("Konfiguration muss ein Mapping sein")
        allowed = set(cls.__dataclass_fields__)
        unknown = sorted(set(data) - allowed)
        if unknown:
            raise DivergenceConfigError(f"Unbekannte Konfigurationsfelder: {unknown}")
        return cls(**dict(data)).validate()


def validate_params(data: Mapping[str, Any]) -> DivergenceConfig:
    """Validiert ein Parameter-Mapping und liefert eine gepruefte Config."""
    if not isinstance(data, Mapping):
        raise DivergenceConfigError("Parameter muessen ein Mapping sein")
    allowed = set(DivergenceConfig.__dataclass_fields__)
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise DivergenceConfigError(f"Unbekannte Parameter: {unknown}")
    missing_required = {"rsi_period", "lookback", "min_gap", "mode"}
    absent = sorted(missing_required - set(data))
    if absent:
        raise DivergenceConfigError(f"Pflichtparameter fehlen: {absent}")
    return DivergenceConfig.from_dict(data)


def validate_a46_params(data: Mapping[str, Any]) -> DivergenceConfig:
    """A46-Parameterraum: lookback 10..100, rsi_period variabel, SMA 38/80.

    Die A45-Kompatibilitaet bleibt in :func:`validate_params` erhalten
    (lookback ab 1); A46-Experiment, Gitter und RHCharting-Paket nutzen
    dagegen den deklarierten Bereich 10..100.
    """
    cfg = validate_params(data)
    if not (A46_LOOKBACK_MIN <= cfg.lookback <= A46_LOOKBACK_MAX):
        raise DivergenceConfigError(
            f"lookback muss zwischen {A46_LOOKBACK_MIN} und {A46_LOOKBACK_MAX} liegen")
    return cfg


def _as_float_array(values: Sequence[float] | np.ndarray, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} muss eindimensional sein")
    return arr


def rsi_wilder(close: Sequence[float] | np.ndarray, period: int = 14) -> np.ndarray:
    """Wilder-RSI, kausal berechnet; Warmup-Bars sind ``NaN``."""
    if isinstance(period, bool) or not isinstance(period, int) or period < 2:
        raise ValueError("period muss eine ganze Zahl >= 2 sein")
    c = _as_float_array(close, "close")
    n = len(c)
    out = np.full(n, np.nan, dtype=float)
    if n <= period:
        return out
    delta = np.diff(c)
    gains = np.where(delta > 0.0, delta, 0.0)
    losses = np.where(delta < 0.0, -delta, 0.0)
    avg_gain = float(np.mean(gains[:period]))
    avg_loss = float(np.mean(losses[:period]))
    if avg_loss == 0.0:
        out[period] = 100.0 if avg_gain > 0.0 else 50.0
    else:
        out[period] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    for i in range(period + 1, n):
        avg_gain = (avg_gain * (period - 1) + float(gains[i - 1])) / period
        avg_loss = (avg_loss * (period - 1) + float(losses[i - 1])) / period
        if avg_loss == 0.0:
            out[i] = 100.0 if avg_gain > 0.0 else 50.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    return out


def true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    n = len(close)
    prev = np.concatenate([[close[0]], close[:-1]]) if n else close
    return np.maximum.reduce([high - low, np.abs(high - prev), np.abs(low - prev)])


def atr_wilder(high: Sequence[float] | np.ndarray, low: Sequence[float] | np.ndarray,
               close: Sequence[float] | np.ndarray, period: int = 14) -> np.ndarray:
    """Wilder-ATR, kausal; Warmup-Bars sind ``NaN``."""
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise ValueError("high/low/close muessen gleich lang sein")
    if isinstance(period, bool) or not isinstance(period, int) or period < 2:
        raise ValueError("period muss eine ganze Zahl >= 2 sein")
    n = len(c)
    out = np.full(n, np.nan, dtype=float)
    if n <= period:
        return out
    tr = true_range(h, l, c)
    val = float(np.mean(tr[1:period + 1]))
    out[period] = val
    for i in range(period + 1, n):
        val = (val * (period - 1) + float(tr[i])) / period
        out[i] = val
    return out


def _rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    n = len(values)
    out = np.full(n, np.nan, dtype=float)
    if window <= 0 or n == 0:
        return out
    csum = np.cumsum(np.insert(values.astype(float), 0, 0.0))
    for i in range(n):
        if i + 1 < window:
            out[i] = np.nan
        else:
            out[i] = (csum[i + 1] - csum[i + 1 - window]) / window
    return out


@dataclass
class DivergenceResult:
    signals: np.ndarray        # int8 (-1/0/+1)
    bullish: np.ndarray        # bool
    bearish: np.ndarray        # bool
    strength: np.ndarray       # float, RSI-Abstand (vorzeichenbehaftet)
    regular: np.ndarray        # bool (True=regular, False=hidden)
    pivot_idx: np.ndarray      # int64, Vergleichspivot oder -1
    rsi: np.ndarray            # float
    config: DivergenceConfig

    def as_signal_list(self) -> list[int]:
        return [int(v) for v in self.signals]


def _confirmed_pivot(prices: np.ndarray, p: int, left: int, right: int,
                     kind: str) -> bool:
    if p - left < 0 or p + right >= len(prices):
        return False
    window = prices[p - left:p + right + 1]
    if not np.all(np.isfinite(window)):
        return False
    if kind == "low":
        return bool(np.all(prices[p] <= window) and
                    (np.sum(window == prices[p]) == 1))
    return bool(np.all(prices[p] >= window) and
                (np.sum(window == prices[p]) == 1))


def detect_divergences(high: Sequence[float] | np.ndarray,
                       low: Sequence[float] | np.ndarray,
                       close: Sequence[float] | np.ndarray,
                       config: Optional[DivergenceConfig] = None) -> DivergenceResult:
    """Erkennt regelmaessige/versteckte RSI-Divergenzen strikt kausal.

    Zur Bar ``t`` werden nur Bars ``<= t`` gelesen. Ein frueherer Pivot wird
    erst verwendet, wenn sein rechtes Fenster abgeschlossen ist
    (``p + lookback <= t``); zusaetzlich gilt ``t - p >= min_gap``.
    """
    cfg = (config or DivergenceConfig()).validate()
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise ValueError("high/low/close muessen gleich lang sein")
    n = len(c)
    rsi = rsi_wilder(c, cfg.rsi_period)
    atr = atr_wilder(h, l, c, cfg.atr_period)

    signals = np.zeros(n, dtype=np.int8)
    bullish = np.zeros(n, dtype=bool)
    bearish = np.zeros(n, dtype=bool)
    strength = np.zeros(n, dtype=float)
    regular_flag = np.zeros(n, dtype=bool)
    pivot_idx = np.full(n, -1, dtype=np.int64)

    confirmed_lows: list[int] = []
    confirmed_highs: list[int] = []
    last_signal_idx = -10**9

    for t in range(n):
        if t - last_signal_idx < cfg.min_gap:
            # Trotzdem Pivots weiter bestaetigen (nur kein neues Signal).
            p = t - cfg.lookback
            if p - cfg.lookback >= 0:
                if _confirmed_pivot(l, p, cfg.lookback, cfg.lookback, "low"):
                    confirmed_lows.append(p)
                if _confirmed_pivot(h, p, cfg.lookback, cfg.lookback, "high"):
                    confirmed_highs.append(p)
            continue
        # Neuer bestaetigter Pivot p = t - lookback (nur Bars <= t genutzt).
        p = t - cfg.lookback
        if p - cfg.lookback >= 0:
            if _confirmed_pivot(l, p, cfg.lookback, cfg.lookback, "low"):
                confirmed_lows.append(p)
            if _confirmed_pivot(h, p, cfg.lookback, cfg.lookback, "high"):
                confirmed_highs.append(p)

        if not np.isfinite(rsi[t]):
            continue
        min_gap = max(cfg.min_gap, cfg.lookback)
        # Kandidat: aktuelles Tief/Hoch im kausalen Rueckblickfenster.
        lo_start = max(0, t - cfg.lookback)
        is_new_low = bool(np.all(np.isfinite(l[lo_start:t + 1]))
                          and l[t] == np.min(l[lo_start:t + 1]))
        is_new_high = bool(np.all(np.isfinite(h[lo_start:t + 1]))
                           and h[t] == np.max(h[lo_start:t + 1]))
        ptol = 0.0
        if not np.isfinite(atr[t]):
            ptol = 0.0
        else:
            ptol = float(cfg.price_tolerance_atr) * float(atr[t])

        best_dir = 0
        best_strength = 0.0
        best_regular = True
        best_pivot = -1

        if is_new_low and confirmed_lows:
            for prev in reversed(confirmed_lows):
                if t - prev < min_gap:
                    continue
                if not np.isfinite(rsi[prev]):
                    break
                lower_low = l[t] < l[prev] - ptol
                higher_rsi = rsi[t] > rsi[prev] + cfg.tolerance
                if lower_low and higher_rsi and cfg.mode in ("regular", "both"):
                    cand_dir, cand_strength, cand_reg = 1, rsi[t] - rsi[prev], True
                    if abs(cand_strength) > abs(best_strength):
                        best_dir, best_strength, best_regular, best_pivot = (
                            cand_dir, cand_strength, cand_reg, prev)
                if (cfg.mode in ("hidden", "both") and l[t] > l[prev] + ptol
                        and rsi[t] < rsi[prev] - cfg.tolerance):
                    cand_strength = rsi[prev] - rsi[t]
                    if cand_strength > abs(best_strength):
                        best_dir, best_strength, best_regular, best_pivot = (
                            1, -cand_strength, False, prev)
                break

        if is_new_high and confirmed_highs:
            for prev in reversed(confirmed_highs):
                if t - prev < min_gap:
                    continue
                if not np.isfinite(rsi[prev]):
                    break
                higher_high = h[t] > h[prev] + ptol
                lower_rsi = rsi[t] < rsi[prev] - cfg.tolerance
                if higher_high and lower_rsi and cfg.mode in ("regular", "both"):
                    cand_strength = rsi[prev] - rsi[t]
                    if cand_strength > abs(best_strength):
                        best_dir, best_strength, best_regular, best_pivot = (
                            -1, cand_strength, True, prev)
                if (cfg.mode in ("hidden", "both") and h[t] < h[prev] - ptol
                        and rsi[t] > rsi[prev] + cfg.tolerance):
                    cand_strength = rsi[t] - rsi[prev]
                    if cand_strength > abs(best_strength):
                        best_dir, best_strength, best_regular, best_pivot = (
                            -1, -cand_strength, False, prev)
                break

        if best_dir != 0:
            last_signal_idx = t
            signals[t] = best_dir
            bullish[t] = best_dir > 0
            bearish[t] = best_dir < 0
            strength[t] = best_strength
            regular_flag[t] = best_regular
            pivot_idx[t] = best_pivot

    return DivergenceResult(
        signals=signals,
        bullish=bullish,
        bearish=bearish,
        strength=strength,
        regular=regular_flag,
        pivot_idx=pivot_idx,
        rsi=rsi,
        config=cfg,
    )


# ---------------------------------------------------------------------------
# Turning-Point-Labels (Evaluator, swing_high_low laut RHCharting-Vertrag)
# ---------------------------------------------------------------------------
DEFAULT_LABEL_RULE: Dict[str, Any] = {
    "type": "swing_high_low",
    "window_left": 6,
    "window_right": 6,
    "min_move_atr": 1.5,
    "atr_period": 14,
    "future_horizon_bars": 6,
}


def swing_labels(high: Sequence[float] | np.ndarray,
                 low: Sequence[float] | np.ndarray,
                 close: Sequence[float] | np.ndarray,
                 window_left: int = 6, window_right: int = 6,
                 min_move_atr: float = 1.5, atr_period: int = 14
                 ) -> Tuple[np.ndarray, np.ndarray]:
    """Liefert ``(labels, evaluated)`` gemaess ``swing_high_low``.

    ``labels``: int8 ``-1`` Hoch, ``+1`` Tief, ``0`` neutral.
    ``evaluated``: bool, nur Bars mit vollstaendigem Fenster und gueltigem ATR.
    """
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    if not (len(h) == len(l) == len(c)):
        raise ValueError("high/low/close muessen gleich lang sein")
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
        fut_min_l = float(np.min(fut_l))
        fut_max_h = float(np.max(fut_h))
        drop = h[i] - fut_min_l
        rise = fut_max_h - l[i]
        high_cand = (h[i] == roll_max_h and drop >= min_move_atr * atr[i])
        low_cand = (l[i] == roll_min_l and rise >= min_move_atr * atr[i])
        if high_cand and low_cand:
            if drop / atr[i] > rise / atr[i]:
                labels[i] = -1
            elif rise / atr[i] > drop / atr[i]:
                labels[i] = 1
            else:
                labels[i] = 0
        elif high_cand:
            labels[i] = -1
        elif low_cand:
            labels[i] = 1
    return labels, evaluated


def _future_hit(tp: np.ndarray, idx: int, direction: int, horizon: int) -> bool:
    end = min(len(tp), idx + horizon + 1)
    if idx >= end:
        return False
    return bool(np.any(tp[idx:end] == direction))


def average_precision_binary(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Average Precision ohne sklearn (Ties deterministisch)."""
    y = np.asarray(y_true, dtype=bool)
    s = np.asarray(scores, dtype=float)
    if len(y) == 0 or not y.any():
        return 0.0
    if not (s > 0).any():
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


def evaluate_divergence(high: Sequence[float] | np.ndarray,
                        low: Sequence[float] | np.ndarray,
                        close: Sequence[float] | np.ndarray,
                        config: Optional[DivergenceConfig] = None,
                        horizon: int = 6,
                        label_rule: Optional[Mapping[str, Any]] = None,
                        divergence: Optional[DivergenceResult] = None) -> Dict[str, Any]:
    """Berechnet Trefferquote, Basisrate, Lift, PR-AUC und Stichproben.

    Wendepunkt-Definition: ``swing_high_low`` (siehe :func:`swing_labels`).
    Ein Divergenzsignal zur Bar ``t`` gilt als Treffer, wenn im Fenster
    ``[t, t+horizon]`` ein passender Wendepunkt liegt (bullisch -> Tief ``+1``,
    baerisch -> Hoch ``-1``).
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise ValueError("horizon muss eine ganze Zahl >= 1 sein")
    rule = dict(DEFAULT_LABEL_RULE)
    if label_rule:
        rule.update(dict(label_rule))
    h = _as_float_array(high, "high")
    l = _as_float_array(low, "low")
    c = _as_float_array(close, "close")
    n = len(c)
    res = divergence if divergence is not None else detect_divergences(h, l, c, config)
    tp, evaluated = swing_labels(
        h, l, c,
        window_left=int(rule["window_left"]),
        window_right=int(rule["window_right"]),
        min_move_atr=float(rule["min_move_atr"]),
        atr_period=int(rule["atr_period"]),
    )

    bull_hit = np.zeros(n, dtype=bool)
    bear_hit = np.zeros(n, dtype=bool)
    valid_future = np.zeros(n, dtype=bool)
    for i in range(n):
        end = min(n, i + horizon + 1)
        valid_future[i] = end > i
        bull_hit[i] = _future_hit(tp, i, 1, horizon)
        bear_hit[i] = _future_hit(tp, i, -1, horizon)

    eval_mask = evaluated & valid_future
    # Fuer Signale am Rand ohne vollstaendiges Label-Fenster zaehlen wir das
    # Fenster, sofern mindestens eine zukuenftige Bar existiert.
    sig_mask = res.signals != 0
    bull_mask = sig_mask & res.bullish & valid_future
    bear_mask = sig_mask & res.bearish & valid_future

    n_bars = int(np.sum(eval_mask))
    n_signals = int(np.sum(bull_mask | bear_mask))
    n_bull = int(np.sum(bull_mask))
    n_bear = int(np.sum(bear_mask))

    bull_hits = int(np.sum(bull_mask & bull_hit))
    bear_hits = int(np.sum(bear_mask & bear_hit))
    hits = bull_hits + bear_hits

    # Basisrate ohne Divergenz: alle ausgewerteten Bars ohne Signal.
    no_sig = eval_mask & ~sig_mask
    n_base_bars = int(np.sum(no_sig))
    base_bull_hits = int(np.sum(no_sig & bull_hit))
    base_bear_hits = int(np.sum(no_sig & bear_hit))
    base_bull_rate = base_bull_hits / n_base_bars if n_base_bars else 0.0
    base_bear_rate = base_bear_hits / n_base_bars if n_base_bars else 0.0
    # Gewichtete Basisrate passend zur Signalrichtung.
    if n_bull + n_bear:
        base_rate = (base_bull_rate * n_bull + base_bear_rate * n_bear) / (n_bull + n_bear)
    else:
        base_rate = 0.0
    hit_rate = hits / n_signals if n_signals else 0.0
    lift = hit_rate / base_rate if base_rate > 0 else (0.0 if hit_rate == 0 else float("inf"))

    # PR-AUC ueber alle ausgewerteten Bars mit gerichtetem Strength-Score.
    score_bull = np.where(sig_mask & res.bullish, np.abs(res.strength), 0.0)
    score_bear = np.where(sig_mask & res.bearish, np.abs(res.strength), 0.0)
    y_bull = eval_mask & bull_hit
    y_bear = eval_mask & bear_hit
    pr_auc_bull = average_precision_binary(y_bull, score_bull)
    pr_auc_bear = average_precision_binary(y_bear, score_bear)
    pr_auc = float((pr_auc_bull + pr_auc_bear) / 2.0)

    return {
        "config": res.config.to_dict(),
        "horizon": horizon,
        "label_rule": rule,
        "n_bars_evaluated": n_bars,
        "n_bars_base": n_base_bars,
        "n_signals": n_signals,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "bull_hits": bull_hits,
        "bear_hits": bear_hits,
        "hit_rate": float(hit_rate),
        "bull_hit_rate": float(bull_hits / n_bull) if n_bull else 0.0,
        "bear_hit_rate": float(bear_hits / n_bear) if n_bear else 0.0,
        "base_rate": float(base_rate),
        "bull_base_rate": float(base_bull_rate),
        "bear_base_rate": float(base_bear_rate),
        "lift": float(lift) if np.isfinite(lift) else None,
        "lift_infinite": bool(not np.isfinite(lift)),
        "pr_auc": pr_auc,
        "pr_auc_bull": float(pr_auc_bull),
        "pr_auc_bear": float(pr_auc_bear),
    }


def aggregate_relevance(results: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Pooll aggregierte Kennzahlen aus mehreren Einzel-Ergebnissen."""
    items = list(results)
    n_signals = sum(int(r.get("n_signals", 0)) for r in items)
    hits = sum(int(r.get("hits", 0)) for r in items)
    n_bull = sum(int(r.get("n_bull", 0)) for r in items)
    n_bear = sum(int(r.get("n_bear", 0)) for r in items)
    bull_hits = sum(int(r.get("bull_hits", 0)) for r in items)
    bear_hits = sum(int(r.get("bear_hits", 0)) for r in items)
    n_base = sum(int(r.get("n_bars_base", 0)) for r in items)
    base_bull_hits = sum(
        int(round(float(r.get("bull_base_rate", 0.0)) * int(r.get("n_bars_base", 0))))
        for r in items
    )
    base_bear_hits = sum(
        int(round(float(r.get("bear_base_rate", 0.0)) * int(r.get("n_bars_base", 0))))
        for r in items
    )
    hit_rate = hits / n_signals if n_signals else 0.0
    if n_base:
        bull_base = base_bull_hits / n_base
        bear_base = base_bear_hits / n_base
    else:
        bull_base = bear_base = 0.0
    base_rate = ((bull_base * n_bull + bear_base * n_bear) / (n_bull + n_bear)
                 if (n_bull + n_bear) else 0.0)
    lift = hit_rate / base_rate if base_rate > 0 else None
    weighted_pr = (sum(float(r.get("pr_auc", 0.0)) * max(int(r.get("n_bars_evaluated", 0)), 1)
                       for r in items)
                   / max(sum(max(int(r.get("n_bars_evaluated", 0)), 1) for r in items), 1))
    return {
        "n_series": len(items),
        "n_bars_evaluated": sum(int(r.get("n_bars_evaluated", 0)) for r in items),
        "n_bars_base": n_base,
        "n_signals": n_signals,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "hit_rate": float(hit_rate),
        "bull_hit_rate": float(bull_hits / n_bull) if n_bull else 0.0,
        "bear_hit_rate": float(bear_hits / n_bear) if n_bear else 0.0,
        "base_rate": float(base_rate),
        "lift": float(lift) if lift is not None else None,
        "pr_auc": float(weighted_pr),
    }


# ---------------------------------------------------------------------------
# A46: SMA(fast/slow)-Crossovers und Abstandsanalyse zu RSI-Divergenzen
# ---------------------------------------------------------------------------
def sma_crosses(close: Sequence[float] | np.ndarray,
                fast: int = 38, slow: int = 80) -> Dict[str, Any]:
    """Kausale SMA-Crossovers (SMA fast/slow), nur Bars <= t.

    ``cross[t] = +1`` (golden cross: fast wechselt ueber slow),
    ``-1`` (death cross: fast wechselt unter slow), sonst ``0``.
    Warmup-Bars (unvollstaendige SMAs) sind nie Cross.
    """
    for name, value in (("fast", fast), ("slow", slow)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise DivergenceConfigError(f"sma_{name} muss eine ganze Zahl sein")
    if (fast < A46_SMA_MIN or fast > A46_SMA_FAST_MAX
            or slow < A46_SMA_MIN + 1 or slow > A46_SMA_SLOW_MAX
            or fast >= slow):
        raise DivergenceConfigError(
            "sma_fast muss in [2, 199], sma_slow in [3, 200] und "
            "sma_fast < sma_slow sein")
    c = _as_float_array(close, "close")
    n = len(c)
    sma_f = _rolling_mean(c, fast)
    sma_s = _rolling_mean(c, slow)
    cross = np.zeros(n, dtype=np.int8)
    for t in range(1, n):
        if not (np.isfinite(sma_f[t - 1]) and np.isfinite(sma_s[t - 1])
                and np.isfinite(sma_f[t]) and np.isfinite(sma_s[t])):
            continue
        prev_diff = sma_f[t - 1] - sma_s[t - 1]
        diff = sma_f[t] - sma_s[t]
        if prev_diff <= 0.0 and diff > 0.0:
            cross[t] = 1
        elif prev_diff >= 0.0 and diff < 0.0:
            cross[t] = -1
    valid = np.isfinite(sma_f) & np.isfinite(sma_s)
    return {"cross": cross, "sma_fast": sma_f, "sma_slow": sma_s,
            "valid": valid, "params": {"sma_fast": fast, "sma_slow": slow}}


def _summary_stats(values: Sequence[float]) -> Dict[str, Any]:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return {"n": 0, "mean": None, "median": None, "q1": None, "q3": None,
                "iqr": None, "p10": None, "p25": None, "p50": None,
                "p75": None, "p90": None}
    q = np.percentile(arr, [10, 25, 50, 75, 90])
    return {
        "n": int(arr.size),
        "mean": float(np.mean(arr)),
        "median": float(q[2]),
        "q1": float(q[1]),
        "q3": float(q[3]),
        "iqr": float(q[3] - q[1]),
        "p10": float(q[0]),
        "p25": float(q[1]),
        "p50": float(q[2]),
        "p75": float(q[3]),
        "p90": float(q[4]),
    }


_LEAD_BINS = ((0, 5, "0-5"), (6, 10, "6-10"), (11, 20, "11-20"),
              (21, None, ">20"))


def _bin_counts(values: Sequence[float]) -> Dict[str, Dict[str, Any]]:
    arr = np.asarray(values, dtype=float)
    total = int(arr.size)
    out: Dict[str, Dict[str, Any]] = {}
    for lo, hi, label in _LEAD_BINS:
        if hi is None:
            count = int(np.sum(arr >= lo)) if total else 0
        else:
            count = int(np.sum((arr >= lo) & (arr <= hi))) if total else 0
        out[label] = {"count": count, "rate": float(count / total) if total else 0.0}
    return out


def _distance_block(signal_idx: np.ndarray, cross_idx: np.ndarray,
                    sign: np.ndarray, valid_idx: np.ndarray,
                    proximity: Sequence[int]) -> Dict[str, Any]:
    """Abstandsblock fuer eine Signalgruppe (kausal berechnete Cross-Reihe).

    Fuer jedes Signal ``t`` wird ex-post der naechste Cross ``c >= t``
    (``lead_before_cross = c - t``, positiv = Divergenz vor dem Cross) und
    der letzte Cross ``c <= t`` (``lag_since_cross = t - c``) bestimmt.
    Die Basisrate wird ueber alle gueltigen Bars mit demselben
    Cross-Fenster gemessen.
    """
    def _next_cross(t: int, idxs: np.ndarray):
        pos = int(np.searchsorted(idxs, t, side="left"))
        return int(idxs[pos]) if pos < len(idxs) else None

    def _prev_cross(t: int, idxs: np.ndarray):
        pos = int(np.searchsorted(idxs, t, side="right")) - 1
        return int(idxs[pos]) if pos >= 0 else None

    leads, lags, nearest = [], [], []
    for k, t in enumerate(signal_idx):
        nxt = _next_cross(int(t), cross_idx)
        prv = _prev_cross(int(t), cross_idx)
        if nxt is not None:
            leads.append(nxt - int(t))
        if prv is not None:
            lags.append(int(t) - prv)
        dists = []
        if nxt is not None:
            dists.append(abs(nxt - int(t)))
        if prv is not None:
            dists.append(abs(int(t) - prv))
        if dists:
            nearest.append(min(dists))

    # Basis fuer alle gueltigen Bars (inkl. Bars ohne Signal).
    base_nearest, base_leads = [], []
    for t in valid_idx:
        nxt = _next_cross(int(t), cross_idx)
        prv = _prev_cross(int(t), cross_idx)
        dists = []
        if nxt is not None:
            base_leads.append(nxt - int(t))
            dists.append(abs(nxt - int(t)))
        if prv is not None:
            dists.append(abs(int(t) - prv))
        if dists:
            base_nearest.append(min(dists))

    prox = {}
    for k in proximity:
        k = int(k)
        if nearest:
            rate = float(sum(1 for d in nearest if d <= k) / len(nearest))
        else:
            rate = 0.0
        base_rate = (float(sum(1 for d in base_nearest if d <= k) / len(base_nearest))
                     if base_nearest else 0.0)
        prox[str(k)] = {
            "n": int(sum(1 for d in nearest if d <= k)),
            "rate": rate,
            "base_rate": base_rate,
            "ratio": float(rate / base_rate) if base_rate > 0 else None,
        }
    return {
        "n_signals": int(len(signal_idx)),
        "n_with_cross": int(len(nearest)),
        "lead_before_cross": _summary_stats(leads),
        "lag_since_cross": _summary_stats(lags),
        "nearest_distance": _summary_stats(nearest),
        "lead_bins": _bin_counts(leads),
        "proximity": prox,
        "base_n_bars": int(len(valid_idx)),
        "base_lead_before_cross": _summary_stats(base_leads),
        "base_lead_bins": _bin_counts(base_leads),
        "base_nearest_distance": _summary_stats(base_nearest),
    }


def analyze_sma_cross_distances(signals: Sequence[int] | np.ndarray,
                                cross: Sequence[int] | np.ndarray,
                                valid: Optional[Sequence[bool] | np.ndarray] = None,
                                proximity: Sequence[int] = (5, 10, 20)
                                ) -> Dict[str, Any]:
    """Abstandsstatistik zwischen Divergenz-Signalen und SMA-Crossovers.

    Die Cross-Reihe muss kausal berechnet sein (siehe :func:`sma_crosses`);
    die Zuordnung Signal -> naechster/vorheriger Cross ist eine erlaubte
    Ex-post-Auswertung. Getrennt nach bullisch/baerisch sowie
    richtungsgleichem Cross (bull->golden +1, bear->death -1).
    """
    sig = np.asarray(signals, dtype=int)
    cr = np.asarray(cross, dtype=int)
    if sig.ndim != 1 or cr.ndim != 1 or len(sig) != len(cr):
        raise ValueError("signals und cross muessen gleich lang und eindimensional sein")
    n = len(cr)
    valid_mask = (np.ones(n, dtype=bool) if valid is None
                  else np.asarray(valid, dtype=bool))
    if len(valid_mask) != n:
        raise ValueError("valid muss dieselbe Laenge haben")
    valid_idx = np.where(valid_mask)[0]
    cross_idx_all = np.where(cr != 0)[0]
    cross_idx_bull = np.where(cr == 1)[0]
    cross_idx_bear = np.where(cr == -1)[0]
    sig_idx = np.where(sig != 0)[0]
    bull_idx = np.where(sig > 0)[0]
    bear_idx = np.where(sig < 0)[0]
    blocks = {
        "all": _distance_block(sig_idx, cross_idx_all, sig[sig_idx], valid_idx, proximity),
        "bull": _distance_block(bull_idx, cross_idx_all, sig[bull_idx], valid_idx, proximity),
        "bear": _distance_block(bear_idx, cross_idx_all, sig[bear_idx], valid_idx, proximity),
        "direction_matched": {
            "bull": _distance_block(bull_idx, cross_idx_bull, sig[bull_idx],
                                    valid_idx, proximity),
            "bear": _distance_block(bear_idx, cross_idx_bear, sig[bear_idx],
                                    valid_idx, proximity),
        },
    }
    blocks.update({
        "n_bars": int(n),
        "n_bars_valid": int(len(valid_idx)),
        "n_crosses": int(len(cross_idx_all)),
        "n_crosses_bull": int(len(cross_idx_bull)),
        "n_crosses_bear": int(len(cross_idx_bear)),
        "n_signals": int(len(sig_idx)),
        "n_bull": int(len(bull_idx)),
        "n_bear": int(len(bear_idx)),
        "proximity_bars": [int(k) for k in proximity],
        "lead_bin_definition": [
            {"label": label, "min": lo, "max": hi}
            for lo, hi, label in _LEAD_BINS
        ],
    })
    return blocks


def aggregate_sma_cross_blocks(blocks: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Aggregiert Signal-/Basis-Zaehler fuer gepoolte Abstandsaussagen.

    Fuer exakte Pool-Mediane werden die Rohverteilungen nicht mitgefuehrt;
    gepoolt werden Treffer/Quoten, Basisraten und gewichtete Summen. Die
    Einzelberichte bleiben in ``per_file`` erhalten.
    """
    items = list(blocks)
    out: Dict[str, Any] = {
        "n_series": len(items),
        "n_bars": sum(int(b.get("n_bars", 0)) for b in items),
        "n_bars_valid": sum(int(b.get("n_bars_valid", 0)) for b in items),
        "n_crosses": sum(int(b.get("n_crosses", 0)) for b in items),
        "n_crosses_bull": sum(int(b.get("n_crosses_bull", 0)) for b in items),
        "n_crosses_bear": sum(int(b.get("n_crosses_bear", 0)) for b in items),
        "n_signals": sum(int(b.get("n_signals", 0)) for b in items),
        "n_bull": sum(int(b.get("n_bull", 0)) for b in items),
        "n_bear": sum(int(b.get("n_bear", 0)) for b in items),
        "proximity": {},
    }
    prox_keys = set()
    for b in items:
        for group in ("all", "bull", "bear"):
            prox_keys.update((b.get(group) or {}).get("proximity", {}).keys())
    for key in sorted(prox_keys, key=int):
        entry = {}
        for group in ("all", "bull", "bear"):
            n_sig = 0
            n_hit = 0
            base_n = 0
            base_hit = 0
            for b in items:
                blk = (b.get(group) or {}).get("proximity", {}).get(key)
                if not blk:
                    continue
                n_sig += int((b.get(group) or {}).get("n_signals", 0))
                n_hit += int(blk.get("n", 0))
                base = (b.get(group) or {}).get("base_n_bars", 0)
                base_n += int(base)
                base_hit += float(blk.get("base_rate", 0.0)) * int(base)
            rate = float(n_hit / n_sig) if n_sig else 0.0
            base_rate = float(base_hit / base_n) if base_n else 0.0
            entry[group] = {
                "n": n_hit, "n_signals": n_sig, "rate": rate,
                "base_rate": base_rate,
                "ratio": float(rate / base_rate) if base_rate > 0 else None,
            }
        out["proximity"][key] = entry
    return out
