#!/usr/bin/env python3
"""A47: RSI-Divergenzen vor SMA(fast/slow)-Cross – bedingte Relevanz und Backtest.

Alle kausalen Groessen zur Bar ``t`` nutzen ausschliesslich Bars ``<= t``.
Die Ex-post-Auswertung ("Cross in H") ist ausdruecklich als Lookahead/
Theorietest markiert; der kausale Filter nutzt nur bekannte Bars ``<= t``.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, Tuple

import numpy as np

from rsi_divergence import (
    DEFAULT_LABEL_RULE,
    DivergenceConfigError,
    atr_wilder,
    average_precision_binary,
    detect_divergences,
    rsi_wilder,
    sma_crosses,
    swing_labels,
    validate_a46_params,
)

DEFAULT_SMA_FAST = 38
DEFAULT_SMA_SLOW = 80
DEFAULT_HORIZONS = (5, 10, 20, 30, 50)
DEFAULT_EVAL_HORIZON = 6
COST_BPS = 5.0
SLIPPAGE_BPS = 1.0
A47_SMA_MIN = 2
A47_SMA_FAST_MAX = 199
A47_SMA_SLOW_MAX = 200


class CrossFilterConfigError(ValueError):
    """Ungueltige A47-Konfiguration (H, SMA, Regel, Backtest)."""


# ---------------------------------------------------------------------------
# Konfigurationsvalidierung
# ---------------------------------------------------------------------------
def validate_horizon(horizon: Any) -> int:
    if isinstance(horizon, bool) or not isinstance(horizon, int):
        raise CrossFilterConfigError("H muss eine ganze Zahl sein")
    if not (1 <= horizon <= 1000):
        raise CrossFilterConfigError("H muss zwischen 1 und 1000 liegen")
    return horizon


def validate_horizons(horizons: Iterable[Any]) -> Tuple[int, ...]:
    if isinstance(horizons, (str, bytes)) or not isinstance(horizons, Iterable):
        raise CrossFilterConfigError("H-Gitter muss eine Folge ganzer Zahlen sein")
    out = tuple(validate_horizon(h) for h in horizons)
    if not out:
        raise CrossFilterConfigError("H-Gitter darf nicht leer sein")
    if len(set(out)) != len(out):
        raise CrossFilterConfigError("H-Gitter darf keine Duplikate enthalten")
    return out


def validate_sma_periods(sma_fast: Any, sma_slow: Any) -> Tuple[int, int]:
    for name, value in (("sma_fast", sma_fast), ("sma_slow", sma_slow)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise CrossFilterConfigError(f"{name} muss eine ganze Zahl sein")
    if not (A47_SMA_MIN <= sma_fast <= A47_SMA_FAST_MAX):
        raise CrossFilterConfigError(
            f"sma_fast muss zwischen {A47_SMA_MIN} und {A47_SMA_FAST_MAX} liegen")
    if not (A47_SMA_MIN + 1 <= sma_slow <= A47_SMA_SLOW_MAX):
        raise CrossFilterConfigError(
            f"sma_slow muss zwischen {A47_SMA_MIN + 1} und {A47_SMA_SLOW_MAX} liegen")
    if sma_fast >= sma_slow:
        raise CrossFilterConfigError("sma_fast muss kleiner als sma_slow sein")
    return int(sma_fast), int(sma_slow)


def validate_causal_rule(rule: Mapping[str, Any]) -> Dict[str, Any]:
    if not isinstance(rule, Mapping):
        raise CrossFilterConfigError("Regel muss ein Mapping sein")
    allowed = {"max_abs_spread_atr", "max_bars_since_cross", "direction_aware",
               "horizon"}
    unknown = sorted(set(rule) - allowed)
    if unknown:
        raise CrossFilterConfigError(f"Unbekannte Regelfelder: {unknown}")
    out = {
        "max_abs_spread_atr": rule.get("max_abs_spread_atr", None),
        "max_bars_since_cross": rule.get("max_bars_since_cross", None),
        "direction_aware": bool(rule.get("direction_aware", True)),
    }
    horizon = rule.get("horizon", None)
    if horizon is not None:
        out["horizon"] = validate_horizon(horizon)
    spread = out["max_abs_spread_atr"]
    if spread is not None:
        if isinstance(spread, bool) or not isinstance(spread, (int, float)):
            raise CrossFilterConfigError("max_abs_spread_atr muss eine Zahl oder None sein")
        if np.isnan(float(spread)) or float(spread) < 0.0:
            raise CrossFilterConfigError("max_abs_spread_atr muss >= 0 sein")
        out["max_abs_spread_atr"] = float(spread)
    bars = out["max_bars_since_cross"]
    if bars is not None:
        if isinstance(bars, bool) or not isinstance(bars, int):
            raise CrossFilterConfigError("max_bars_since_cross muss eine ganze Zahl oder None sein")
        if bars < 1:
            raise CrossFilterConfigError("max_bars_since_cross muss >= 1 sein")
    if not isinstance(rule.get("direction_aware", True), bool):
        raise CrossFilterConfigError("direction_aware muss bool sein")
    return out


def validate_a47_params(data: Mapping[str, Any]) -> "A47Params":
    if not isinstance(data, Mapping):
        raise CrossFilterConfigError("Parameter muessen ein Mapping sein")
    allowed = {
        "rsi_period", "lookback", "min_gap", "mode", "tolerance",
        "price_tolerance_atr", "atr_period", "sma_fast", "sma_slow",
        "horizon", "rule",
    }
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise CrossFilterConfigError(f"Unbekannte Parameter: {unknown}")
    div_keys = {
        "rsi_period", "lookback", "min_gap", "mode", "tolerance",
        "price_tolerance_atr", "atr_period",
    }
    div_data = {k: v for k, v in data.items() if k in div_keys}
    div_data.setdefault("rsi_period", 14)
    div_data.setdefault("lookback", 20)
    div_data.setdefault("min_gap", 5)
    div_data.setdefault("mode", "regular")
    div_data.setdefault("tolerance", 2.0)
    div_data.setdefault("price_tolerance_atr", 0.0)
    div_data.setdefault("atr_period", 14)
    sma_fast = data.get("sma_fast", DEFAULT_SMA_FAST)
    sma_slow = data.get("sma_slow", DEFAULT_SMA_SLOW)
    try:
        validate_sma_periods(sma_fast, sma_slow)
        cfg = validate_a46_params({**div_data, "sma_fast": sma_fast, "sma_slow": sma_slow})
    except (DivergenceConfigError, ValueError) as exc:
        raise CrossFilterConfigError(str(exc)) from exc
    horizon = validate_horizon(data.get("horizon", 10))
    rule = validate_causal_rule(data.get("rule", {}))
    return A47Params(config=cfg, horizon=horizon, rule=rule)


@dataclass(frozen=True)
class A47Params:
    config: Any
    horizon: int = 10
    rule: Dict[str, Any] = None  # type: ignore[assignment]

    def to_dict(self) -> Dict[str, Any]:
        out = self.config.to_a46_dict()
        out["horizon"] = int(self.horizon)
        out["rule"] = dict(self.rule or {})
        return out


# ---------------------------------------------------------------------------
# Cross-in-H-Fenster (Ex-post-Markierung) und kausale Cross-Features
# ---------------------------------------------------------------------------
def _signal_arrays(signals: Sequence[int] | np.ndarray, cross: Sequence[int] | np.ndarray):
    sig = np.asarray(signals, dtype=int)
    cr = np.asarray(cross, dtype=int)
    if sig.ndim != 1 or cr.ndim != 1 or len(sig) != len(cr):
        raise CrossFilterConfigError("signals und cross muessen gleich lang und eindimensional sein")
    if np.any(~np.isin(sig, (-1, 0, 1))):
        raise CrossFilterConfigError("signals duerfen nur -1, 0, +1 enthalten")
    if np.any(~np.isin(cr, (-1, 0, 1))):
        raise CrossFilterConfigError("cross duerfen nur -1, 0, +1 enthalten")
    return sig, cr


def signal_cross_leads(signals: Sequence[int] | np.ndarray,
                       cross: Sequence[int] | np.ndarray) -> Dict[str, np.ndarray]:
    """Ex-post-Zuordnung Signal -> naechster Cross (``c >= t``).

    ``lead_before_cross = cross_index - signal_index``; ``lead`` ist fuer
    Signale ohne nachfolgenden Cross ``-1``. Fuer Bars ohne Signal ist
    ``lead = -1``. ``next_cross_direction`` traegt die Richtung des naechsten
    Cross (+1 golden, -1 death, 0 keiner).
    """
    sig, cr = _signal_arrays(signals, cross)
    n = len(sig)
    cross_idx = np.where(cr != 0)[0]
    next_idx = np.full(n, -1, dtype=np.int64)
    prev_idx = np.full(n, -1, dtype=np.int64)
    next_dir = np.zeros(n, dtype=np.int8)
    for t in np.where(sig != 0)[0]:
        pos = int(np.searchsorted(cross_idx, t, side="left"))
        if pos < len(cross_idx):
            c = int(cross_idx[pos])
            next_idx[t] = c
            next_dir[t] = int(cr[c])
        pos2 = int(np.searchsorted(cross_idx, t, side="right")) - 1
        if pos2 >= 0:
            prev_idx[t] = int(cross_idx[pos2])
    lead = np.full(n, -1, dtype=np.int64)
    mask = (sig != 0) & (next_idx >= 0)
    idx = np.arange(n)
    lead[mask] = next_idx[mask] - idx[mask]
    return {
        "next_cross_idx": next_idx,
        "prev_cross_idx": prev_idx,
        "next_cross_direction": next_dir,
        "lead": lead,
    }


def cross_in_horizon_mask(signals: Sequence[int] | np.ndarray,
                          cross: Sequence[int] | np.ndarray,
                          horizon: int,
                          direction_matched: bool = False) -> np.ndarray:
    """Bool-Maske: Signal mit Cross in ``0 < lead <= H``.

    Grenzfaelle: Cross auf derselben Bar (``lead = 0``) zaehlt nicht,
    ``lead = H`` zaehlt, ``lead = H + 1`` nicht. Mit ``direction_matched``
    muss die Cross-Richtung zum Signal passen (bull +1/ golden +1,
    bear -1/ death -1).
    """
    h = validate_horizon(horizon)
    sig, cr = _signal_arrays(signals, cross)
    info = signal_cross_leads(sig, cr)
    lead = info["lead"]
    mask = (sig != 0) & (lead > 0) & (lead <= h)
    if direction_matched:
        mask &= (sig * info["next_cross_direction"]) > 0
    return mask


def cross_direction_masks(signals: Sequence[int] | np.ndarray,
                          cross: Sequence[int] | np.ndarray,
                          horizon: int) -> Dict[str, np.ndarray]:
    sig, cr = _signal_arrays(signals, cross)
    base = cross_in_horizon_mask(sig, cr, horizon)
    info = signal_cross_leads(sig, cr)
    return {
        "golden": base & (info["next_cross_direction"] == 1),
        "death": base & (info["next_cross_direction"] == -1),
    }


def cross_horizon_matrix(signals: Sequence[int] | np.ndarray,
                         cross: Sequence[int] | np.ndarray,
                         horizons: Iterable[int]) -> Dict[int, np.ndarray]:
    hs = validate_horizons(horizons)
    return {h: cross_in_horizon_mask(signals, cross, h) for h in hs}


def compute_causal_cross_context(close: Sequence[float] | np.ndarray,
                                 high: Sequence[float] | np.ndarray,
                                 low: Sequence[float] | np.ndarray,
                                 sma_fast: int = DEFAULT_SMA_FAST,
                                 sma_slow: int = DEFAULT_SMA_SLOW,
                                 atr_period: int = 14) -> Dict[str, Any]:
    """Kausale Cross-/Marktfeatures, strikt nur Bars ``<= t``."""
    validate_sma_periods(sma_fast, sma_slow)
    c = np.asarray(close, dtype=float)
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    if not (len(c) == len(h) == len(l)) or c.ndim != 1:
        raise CrossFilterConfigError("high/low/close muessen gleich lang und eindimensional sein")
    atr = atr_wilder(h, l, c, atr_period)
    info = sma_crosses(c, sma_fast, sma_slow)
    cross = info["cross"]
    sma_f = info["sma_fast"]
    sma_s = info["sma_slow"]
    with np.errstate(divide="ignore", invalid="ignore"):
        spread = np.where(np.isfinite(atr) & (atr > 0.0), (sma_f - sma_s) / atr, np.nan)
    n = len(c)
    bars_since = np.full(n, 1000, dtype=np.int64)
    last_dir = np.zeros(n, dtype=np.int8)
    last = -10**9
    cur = 0
    for t in range(n):
        if cross[t] != 0:
            last = t
            cur = int(cross[t])
        bars_since[t] = min(t - last, 1000)
        last_dir[t] = cur
    momentum = np.zeros(n, dtype=float)
    if n > 5:
        momentum[5:] = np.log(np.maximum(c[5:], 1e-12) / np.maximum(c[:-5], 1e-12))
    rsi = rsi_wilder(c, 14)
    return {
        "cross": cross,
        "sma_fast": sma_f,
        "sma_slow": sma_s,
        "atr": atr,
        "spread_atr": spread,
        "bars_since_cross": bars_since,
        "last_cross_direction": last_dir,
        "momentum": momentum,
        "rsi": rsi,
    }


def causal_filter_mask(signals: Sequence[int] | np.ndarray,
                       context: Mapping[str, Any],
                       rule: Mapping[str, Any]) -> np.ndarray:
    """Kausaler Schwellenfilter; nutzt nur Features der Bar ``t`` (<= t)."""
    sig = np.asarray(signals, dtype=int)
    if sig.ndim != 1:
        raise CrossFilterConfigError("signals muss eindimensional sein")
    cfg = validate_causal_rule(rule)
    spread = np.asarray(context["spread_atr"], dtype=float)
    bars_since = np.asarray(context["bars_since_cross"], dtype=int)
    if len(spread) != len(sig) or len(bars_since) != len(sig):
        raise CrossFilterConfigError("Kontextlaenge passt nicht zu signals")
    mask = sig != 0
    # Ohne gueltigen ATR/Spread ist kein kausaler Cross-Kontext bekannt.
    mask &= np.isfinite(spread)
    limit = cfg["max_abs_spread_atr"]
    if limit is not None and np.isfinite(float(limit)):
        mask &= np.abs(spread) <= float(limit)
    max_bars = cfg["max_bars_since_cross"]
    if max_bars is not None:
        mask &= bars_since <= int(max_bars)
    if "horizon" in cfg and cfg["horizon"] is not None:
        mask &= bars_since <= int(cfg["horizon"])
    if cfg["direction_aware"]:
        # Fast < Slow (spread <= 0) -> naechster Cross kann nur golden +1 sein;
        # Fast > Slow (spread >= 0) -> naechster Cross kann nur death -1 sein.
        mask &= ((sig > 0) & (spread <= 0.0)) | ((sig < 0) & (spread >= 0.0))
    return mask


def ex_post_filter_mask(signals: Sequence[int] | np.ndarray,
                        cross: Sequence[int] | np.ndarray,
                        horizon: int,
                        direction_matched: bool = False) -> np.ndarray:
    """Ex-post-Filter (Lookahead): Cross in H tatsaechlich eingetreten."""
    return cross_in_horizon_mask(signals, cross, horizon, direction_matched)


# ---------------------------------------------------------------------------
# Bedingte Relevanzstatistik
# ---------------------------------------------------------------------------
def build_swing_context(high: Sequence[float] | np.ndarray,
                        low: Sequence[float] | np.ndarray,
                        close: Sequence[float] | np.ndarray,
                        horizon: int = DEFAULT_EVAL_HORIZON,
                        label_rule: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise CrossFilterConfigError("Evaluationshorizont muss eine ganze Zahl >= 1 sein")
    rule = dict(DEFAULT_LABEL_RULE)
    if label_rule:
        rule.update(dict(label_rule))
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    c = np.asarray(close, dtype=float)
    n = len(c)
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
        seg = tp[i:end]
        bull_hit[i] = bool(np.any(seg == 1))
        bear_hit[i] = bool(np.any(seg == -1))
    return {
        "eval_mask": evaluated & valid_future,
        "bull_hit": bull_hit,
        "bear_hit": bear_hit,
        "valid_future": valid_future,
        "label_rule": rule,
        "horizon": horizon,
        "n_bars_evaluated": int(np.sum(evaluated & valid_future)),
    }


def group_relevance(high: Sequence[float] | np.ndarray,
                    low: Sequence[float] | np.ndarray,
                    close: Sequence[float] | np.ndarray,
                    signals: Sequence[int] | np.ndarray,
                    mask: Sequence[bool] | np.ndarray,
                    strength: Optional[Sequence[float] | np.ndarray] = None,
                    horizon: int = DEFAULT_EVAL_HORIZON,
                    label_rule: Optional[Mapping[str, Any]] = None,
                    context: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Kennzahlen einer Signalgruppe (``mask`` waehlt aus ``signals``)."""
    sig = np.asarray(signals, dtype=int)
    sel_mask = np.asarray(mask, dtype=bool)
    if sig.ndim != 1 or sel_mask.ndim != 1 or len(sig) != len(sel_mask):
        raise CrossFilterConfigError("signals und mask muessen gleich lang sein")
    if strength is None:
        score_arr = np.ones(len(sig), dtype=float)
    else:
        score_arr = np.asarray(strength, dtype=float)
        if len(score_arr) != len(sig):
            raise CrossFilterConfigError("strength muss dieselbe Laenge haben")
    ctx = context if context is not None else build_swing_context(
        high, low, close, horizon=horizon, label_rule=label_rule)
    valid_future = ctx["valid_future"]
    eval_mask = ctx["eval_mask"]
    bull_hit = ctx["bull_hit"]
    bear_hit = ctx["bear_hit"]

    selected = (sig != 0) & sel_mask & valid_future
    bull_sel = selected & (sig > 0)
    bear_sel = selected & (sig < 0)
    n = int(np.sum(selected))
    n_bull = int(np.sum(bull_sel))
    n_bear = int(np.sum(bear_sel))
    bull_hits = int(np.sum(bull_sel & bull_hit))
    bear_hits = int(np.sum(bear_sel & bear_hit))
    hits = bull_hits + bear_hits
    hit_rate = float(hits / n) if n else 0.0
    bull_hit_rate = float(bull_hits / n_bull) if n_bull else 0.0
    bear_hit_rate = float(bear_hits / n_bear) if n_bear else 0.0

    # Basisrate: ausgewertete Bars ohne jedes Divergenzsignal.
    base_mask = eval_mask & (sig == 0)
    n_base = int(np.sum(base_mask))
    base_bull_hits = int(np.sum(base_mask & bull_hit))
    base_bear_hits = int(np.sum(base_mask & bear_hit))
    base_bull_rate = float(base_bull_hits / n_base) if n_base else 0.0
    base_bear_rate = float(base_bear_hits / n_base) if n_base else 0.0
    if n_bull + n_bear:
        base_rate = (base_bull_rate * n_bull + base_bear_rate * n_bear) / (n_bull + n_bear)
    else:
        base_rate = 0.0
    if base_rate > 0.0:
        lift: Optional[float] = float(hit_rate / base_rate)
    else:
        lift = None if hit_rate == 0.0 else float("inf")

    # PR-AUC innerhalb der Gruppe: Positiv = richtungsgleicher
    # Wendepunkt-Treffer, Score = |Divergenzstaerke| der Gruppensignale.
    y_hit = ((sig > 0) & bull_hit) | ((sig < 0) & bear_hit)
    y_group = y_hit[selected]
    score_group = np.abs(score_arr)[selected]
    pr_auc = average_precision_binary(y_group, score_group)

    n_bars_eval = int(ctx["n_bars_evaluated"])
    return {
        "n": n,
        "n_bars_evaluated": n_bars_eval,
        "n_bars_base": n_base,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "bull_hits": bull_hits,
        "bear_hits": bear_hits,
        "hit_rate": hit_rate,
        "bull_hit_rate": bull_hit_rate,
        "bear_hit_rate": bear_hit_rate,
        "base_rate": float(base_rate),
        "bull_base_rate": float(base_bull_rate),
        "bear_base_rate": float(base_bear_rate),
        "base_bull_hits": base_bull_hits,
        "base_bear_hits": base_bear_hits,
        "lift": lift,
        "pr_auc": float(pr_auc),
    }


def aggregate_group_relevance(items: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(items)
    n = sum(int(r.get("n", 0)) for r in rows)
    n_bull = sum(int(r.get("n_bull", 0)) for r in rows)
    n_bear = sum(int(r.get("n_bear", 0)) for r in rows)
    bull_hits = sum(int(r.get("bull_hits", 0)) for r in rows)
    bear_hits = sum(int(r.get("bear_hits", 0)) for r in rows)
    hits = bull_hits + bear_hits
    n_base = sum(int(r.get("n_bars_base", 0)) for r in rows)
    base_bull_hits = sum(int(r.get("base_bull_hits", 0)) for r in rows)
    base_bear_hits = sum(int(r.get("base_bear_hits", 0)) for r in rows)
    n_bars_eval = sum(int(r.get("n_bars_evaluated", 0)) for r in rows)
    base_bull_rate = float(base_bull_hits / n_base) if n_base else 0.0
    base_bear_rate = float(base_bear_hits / n_base) if n_base else 0.0
    if n_bull + n_bear:
        base_rate = (base_bull_rate * n_bull + base_bear_rate * n_bear) / (n_bull + n_bear)
    else:
        base_rate = 0.0
    hit_rate = float(hits / n) if n else 0.0
    if base_rate > 0.0:
        lift: Optional[float] = float(hit_rate / base_rate)
    else:
        lift = None if hit_rate == 0.0 else float("inf")
    pr_rows = [(float(r.get("pr_auc", 0.0)), int(r.get("n", 0))) for r in rows
               if int(r.get("n", 0)) > 0]
    pr_total = sum(w for _, w in pr_rows)
    weighted_pr = (
        sum(float(p) * w for p, w in pr_rows) / pr_total if pr_total > 0 else 0.0
    )
    return {
        "n_series": len(rows),
        "n": n,
        "n_bars_evaluated": n_bars_eval,
        "n_bars_base": n_base,
        "n_bull": n_bull,
        "n_bear": n_bear,
        "hits": hits,
        "bull_hits": bull_hits,
        "bear_hits": bear_hits,
        "hit_rate": hit_rate,
        "bull_hit_rate": float(bull_hits / n_bull) if n_bull else 0.0,
        "bear_hit_rate": float(bear_hits / n_bear) if n_bear else 0.0,
        "base_rate": float(base_rate),
        "bull_base_rate": base_bull_rate,
        "bear_base_rate": base_bear_rate,
        "base_bull_hits": base_bull_hits,
        "base_bear_hits": base_bear_hits,
        "lift": lift,
        "pr_auc": float(weighted_pr),
    }


_GROUP_KEYS = (
    "cross_in_h", "no_cross_in_h", "all", "cross_in_h_direction_matched",
    "cross_in_h_golden", "cross_in_h_death",
)


def conditional_relevance_series(high: Sequence[float] | np.ndarray,
                                 low: Sequence[float] | np.ndarray,
                                 close: Sequence[float] | np.ndarray,
                                 signals: Sequence[int] | np.ndarray,
                                 strength: Optional[Sequence[float] | np.ndarray],
                                 cross: Sequence[int] | np.ndarray,
                                 horizons: Iterable[int] = DEFAULT_HORIZONS,
                                 eval_horizon: int = DEFAULT_EVAL_HORIZON,
                                 label_rule: Optional[Mapping[str, Any]] = None
                                 ) -> Dict[str, Any]:
    hs = validate_horizons(horizons)
    sig, cr = _signal_arrays(signals, cross)
    ctx = build_swing_context(high, low, close, horizon=eval_horizon, label_rule=label_rule)
    all_mask = sig != 0
    out: Dict[str, Any] = {"horizons": {}, "eval_horizon": eval_horizon,
                           "label_rule": ctx["label_rule"]}
    for h in hs:
        info = signal_cross_leads(sig, cr)
        cross_mask = cross_in_horizon_mask(sig, cr, h)
        dir_mask = cross_in_horizon_mask(sig, cr, h, direction_matched=True)
        direction_masks = cross_direction_masks(sig, cr, h)
        masks = {
            "cross_in_h": cross_mask,
            "no_cross_in_h": all_mask & ~cross_mask,
            "all": all_mask,
            "cross_in_h_direction_matched": dir_mask,
            "cross_in_h_golden": direction_masks["golden"],
            "cross_in_h_death": direction_masks["death"],
        }
        groups = {
            key: group_relevance(high, low, close, sig, mask, strength=strength,
                                 context=ctx)
            for key, mask in masks.items()
        }
        # Basisrate fuer alle Bars (ohne Signal) gilt fuer alle Gruppen.
        groups["baseline"] = group_relevance(
            high, low, close, sig, np.zeros(len(sig), dtype=bool),
            strength=strength, context=ctx)
        all_lift = groups["all"]["lift"]
        cross_lift = groups["cross_in_h"]["lift"]
        lift_delta = (float(cross_lift - all_lift)
                      if cross_lift is not None and all_lift is not None else None)
        lift_ratio = (float(cross_lift / all_lift)
                      if cross_lift is not None and all_lift not in (None, 0.0) else None)
        out["horizons"][h] = {
            "groups": groups,
            "lift_delta_cross_vs_all": lift_delta,
            "lift_ratio_cross_vs_all": lift_ratio,
            "n_lead_available": int(np.sum((sig != 0) & (info["lead"] >= 0))),
        }
    return out


def aggregate_conditional_blocks(blocks: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    items = list(blocks)
    if not items:
        raise CrossFilterConfigError("keine Bloecke zu aggregieren")
    horizons = sorted({int(h) for b in items for h in b["horizons"]})
    out: Dict[str, Any] = {"horizons": {}}
    for h in horizons:
        groups: Dict[str, Any] = {}
        for key in _GROUP_KEYS + ("baseline",):
            rows = []
            for b in items:
                entry = b["horizons"].get(h) or b["horizons"].get(str(h))
                if entry and key in entry["groups"]:
                    rows.append(entry["groups"][key])
            groups[key] = aggregate_group_relevance(rows)
        all_lift = groups["all"]["lift"]
        cross_lift = groups["cross_in_h"]["lift"]
        lift_delta = (float(cross_lift - all_lift)
                      if cross_lift is not None and all_lift is not None else None)
        lift_ratio = (float(cross_lift / all_lift)
                      if cross_lift is not None and all_lift not in (None, 0.0) else None)
        out["horizons"][h] = {
            "groups": groups,
            "lift_delta_cross_vs_all": lift_delta,
            "lift_ratio_cross_vs_all": lift_ratio,
        }
    return out


# ---------------------------------------------------------------------------
# Backtest: identischer Rahmen fuer Ex-post, kausal, Gruppen und Baseline
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BacktestConfig:
    cost_bps: float = COST_BPS
    slippage_bps: float = SLIPPAGE_BPS
    max_hold_bars: int = 10
    atr_stop_mult: float = 2.0
    atr_period: int = 14
    exit_on_opposite_signal: bool = True
    exit_on_cross_against: bool = True

    def validate(self) -> "BacktestConfig":
        for name in ("cost_bps", "slippage_bps"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise CrossFilterConfigError(f"{name} muss eine Zahl sein")
            if not np.isfinite(float(value)) or float(value) < 0.0:
                raise CrossFilterConfigError(f"{name} muss >= 0 sein")
        if isinstance(self.max_hold_bars, bool) or not isinstance(self.max_hold_bars, int):
            raise CrossFilterConfigError("max_hold_bars muss eine ganze Zahl sein")
        if self.max_hold_bars < 1:
            raise CrossFilterConfigError("max_hold_bars muss >= 1 sein")
        if isinstance(self.atr_stop_mult, bool) or not isinstance(self.atr_stop_mult, (int, float)):
            raise CrossFilterConfigError("atr_stop_mult muss eine Zahl sein")
        if not np.isfinite(float(self.atr_stop_mult)) or float(self.atr_stop_mult) < 0.0:
            raise CrossFilterConfigError("atr_stop_mult muss >= 0 sein")
        if isinstance(self.atr_period, bool) or not isinstance(self.atr_period, int):
            raise CrossFilterConfigError("atr_period muss eine ganze Zahl sein")
        if not (2 <= self.atr_period <= 200):
            raise CrossFilterConfigError("atr_period muss zwischen 2 und 200 liegen")
        for name in ("exit_on_opposite_signal", "exit_on_cross_against"):
            if not isinstance(getattr(self, name), bool):
                raise CrossFilterConfigError(f"{name} muss bool sein")
        return self

    @property
    def cost_rate(self) -> float:
        return float(self.cost_bps + self.slippage_bps) / 10_000.0


def run_backtest(high: Sequence[float] | np.ndarray,
                 low: Sequence[float] | np.ndarray,
                 close: Sequence[float] | np.ndarray,
                 entry_signals: Sequence[int] | np.ndarray,
                 cross: Optional[Sequence[int] | np.ndarray] = None,
                 atr: Optional[Sequence[float] | np.ndarray] = None,
                 config: Optional[BacktestConfig] = None,
                 include_trades: bool = True) -> Dict[str, Any]:
    """Deterministischer Long/Short-Backtest mit identischem Rahmen.

    Regeln:
    * Einstieg am Close der Signalbar ``t``, nur wenn flat (Long +1 / Short -1).
    * Positionswechsel kosten ``(cost_bps + slippage_bps)`` bps je Wechsel
      (Einstieg und Ausstieg je einmal; Flip = zwei Wechsel).
    * Ausstieg am Close bei: Gegensignal, Cross gegen Position, Haltedauer
      ``max_hold_bars``, oder intrabar per ATR-Stop (Entry -/+ mult * ATR[t]).
    * Kein Nachziehen des Stops; kein Wiedereinstieg am selben Bar nach Ausstieg.
    """
    cfg = (config or BacktestConfig()).validate()
    c = np.asarray(close, dtype=float)
    h = np.asarray(high, dtype=float)
    l = np.asarray(low, dtype=float)
    sig = np.asarray(entry_signals, dtype=int)
    n = len(c)
    if not (len(h) == len(l) == n) or n == 0:
        raise CrossFilterConfigError("high/low/close muessen gleich lang sein")
    if len(sig) != n:
        raise CrossFilterConfigError("entry_signals muss dieselbe Laenge wie close haben")
    if np.any(~np.isin(sig, (-1, 0, 1))):
        raise CrossFilterConfigError("entry_signals duerfen nur -1, 0, +1 enthalten")
    cr = None if cross is None else np.asarray(cross, dtype=int)
    if cr is not None and (len(cr) != n or np.any(~np.isin(cr, (-1, 0, 1)))):
        raise CrossFilterConfigError("cross muss gleich lang sein und -1/0/+1 enthalten")
    if atr is None:
        atr_arr = atr_wilder(h, l, c, cfg.atr_period)
    else:
        atr_arr = np.asarray(atr, dtype=float)
        if len(atr_arr) != n:
            raise CrossFilterConfigError("atr muss dieselbe Laenge haben")

    cost_rate = cfg.cost_rate
    equity = 1.0
    peak = 1.0
    curve: list[float] = [1.0]
    position = 0
    entry_idx = -10**9
    entry_price = 0.0
    stop_price = float("nan")
    base_equity = 1.0
    equity_before_entry = 1.0
    position_changes = 0
    trades: list[Dict[str, Any]] = []

    def _record_trade(exit_idx: int, exit_price: float, reason: str) -> None:
        nonlocal equity, peak, position, base_equity
        gross = position * (exit_price / entry_price - 1.0)
        realized_before_exit_cost = base_equity * (1.0 + gross)
        equity = realized_before_exit_cost * (1.0 - cost_rate)
        trade_net = float(equity / equity_before_entry - 1.0)
        if include_trades:
            trades.append({
                "entry_idx": int(entry_idx),
                "exit_idx": int(exit_idx),
                "direction": int(position),
                "entry_price": float(entry_price),
                "exit_price": float(exit_price),
                "gross_return": float(gross),
                "net_return": trade_net,
                "exit_reason": reason,
            })
        else:
            trades.append({"net_return": trade_net, "exit_reason": reason})
        peak = max(peak, equity)
        position = 0
        base_equity = equity

    for t in range(n):
        if position == 0 and sig[t] != 0:
            direction = 1 if sig[t] > 0 else -1
            equity_before_entry = equity
            equity *= (1.0 - cost_rate)
            position_changes += 1
            position = direction
            entry_idx = t
            entry_price = float(c[t])
            base_equity = equity
            a_t = float(atr_arr[t]) if np.isfinite(atr_arr[t]) else float("nan")
            if cfg.atr_stop_mult > 0.0 and np.isfinite(a_t) and a_t > 0.0:
                stop_price = entry_price - direction * cfg.atr_stop_mult * a_t
            else:
                stop_price = float("nan")
            peak = max(peak, equity)
            curve.append(equity)
            continue

        if position != 0:
            exit_price: Optional[float] = None
            reason = ""
            if t > entry_idx and np.isfinite(stop_price):
                if position == 1 and l[t] <= stop_price:
                    exit_price = float(stop_price)
                    reason = "atr_stop"
                elif position == -1 and h[t] >= stop_price:
                    exit_price = float(stop_price)
                    reason = "atr_stop"
            if exit_price is None and cfg.exit_on_opposite_signal and sig[t] != 0 and int(np.sign(sig[t])) == -position:
                exit_price = float(c[t])
                reason = "opposite_signal"
            if exit_price is None and cfg.exit_on_cross_against and cr is not None and int(cr[t]) == -position:
                exit_price = float(c[t])
                reason = "cross_against"
            if exit_price is None and t - entry_idx >= cfg.max_hold_bars:
                exit_price = float(c[t])
                reason = "max_hold"
            if exit_price is not None:
                _record_trade(t, exit_price, reason)
                position_changes += 1
                curve.append(equity)
                peak = max(peak, equity)
                continue
            # Mark-to-market fuer Drawdown-Kurve waehrend offener Position.
            mark_equity = base_equity * (1.0 + position * (float(c[t]) / entry_price - 1.0))
            curve.append(mark_equity)
            peak = max(peak, mark_equity)
            continue

        curve.append(equity)
        peak = max(peak, equity)

    # Offene Position am Serienende schliessen (inkl. Ausstiegskosten).
    if position != 0:
        _record_trade(n - 1, float(c[-1]), "end_of_series")
        position_changes += 1
        curve.append(equity)
        peak = max(peak, equity)

    curve_arr = np.asarray(curve, dtype=float)
    if len(curve_arr) > 1:
        running_peak = np.maximum.accumulate(curve_arr)
        dd = 1.0 - curve_arr / np.maximum(running_peak, 1e-12)
        max_dd = float(np.max(dd))
    else:
        max_dd = 0.0
    trade_returns = [float(tr["net_return"]) for tr in trades]
    return {
        "net_return": float(equity - 1.0),
        "trades": len(trades),
        "position_changes": int(position_changes),
        "max_drawdown": max_dd,
        "hit_rate": float(np.mean([r > 0 for r in trade_returns])) if trade_returns else 0.0,
        "avg_trade_return": float(np.mean(trade_returns)) if trade_returns else 0.0,
        "trades_detail": trades if include_trades else [],
        "cost_bps": float(cfg.cost_bps),
        "slippage_bps": float(cfg.slippage_bps),
        "max_hold_bars": int(cfg.max_hold_bars),
        "atr_stop_mult": float(cfg.atr_stop_mult),
    }


def aggregate_backtests(items: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(items)
    if not rows:
        return {
            "n_series": 0, "mean_net_return": 0.0, "median_net_return": 0.0,
            "mean_trades": 0.0, "total_trades": 0, "mean_position_changes": 0.0,
            "total_position_changes": 0, "mean_max_drawdown": 0.0, "hit_rate": 0.0,
        }
    nets = [float(r.get("net_return", 0.0)) for r in rows]
    trades = [int(r.get("trades", 0)) for r in rows]
    changes = [int(r.get("position_changes", 0)) for r in rows]
    dds = [float(r.get("max_drawdown", 0.0)) for r in rows]
    traded = [
        (float(r.get("hit_rate", 0.0)), int(r.get("trades", 0)))
        for r in rows
        if int(r.get("trades", 0)) > 0
    ]
    traded_total = sum(w for _, w in traded)
    hit_weighted = (
        sum(hit * t for hit, t in traded) / traded_total
        if traded_total > 0
        else 0.0
    )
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
    }


def baseline_rsi_signals(rsi: Sequence[float] | np.ndarray,
                         oversold: float = 30.0,
                         overbought: float = 70.0) -> np.ndarray:
    """Baseline ohne Divergenz (Referenz A45/A46): RSI <=30 long, >=70 short."""
    r = np.asarray(rsi, dtype=float)
    out = np.zeros(len(r), dtype=np.int8)
    finite = np.isfinite(r)
    out[finite & (r <= float(oversold))] = 1
    out[finite & (r >= float(overbought))] = -1
    return out
