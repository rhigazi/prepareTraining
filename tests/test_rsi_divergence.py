"""T45.01-T45.03: kausale RSI-Divergenzen, Parameter, Relevanz-Statistik."""
from __future__ import annotations

import numpy as np
import pytest

from rsi_divergence import (
    DivergenceConfig,
    DivergenceConfigError,
    DivergenceResult,
    aggregate_relevance,
    detect_divergences,
    evaluate_divergence,
    rsi_wilder,
    swing_labels,
    validate_params,
)


def _divergence_fixture():
    """Piecewise fallender Trend mit zwei Tiefs: tieferes Tief, hoeherer RSI."""
    segments = [
        (100.0, 100.0, 10),
        (100.0, 90.0, 8),
        (90.0, 97.0, 12),
        (97.0, 89.5, 20),
        (89.5, 94.0, 10),
        (94.0, 89.4, 15),
        (89.4, 95.0, 15),
    ]
    values = []
    for start, end, count in segments:
        values.extend(np.linspace(start, end, count, endpoint=False))
    values.append(95.0)
    close = np.asarray(values, dtype=float)
    high = close + 0.3
    low = close - 0.3
    return high, low, close


# ---------------------------------------------------------------------------
# T45.01 Kausale Divergenz-Erkennung + Leak-Test
# ---------------------------------------------------------------------------
def test_t45_01_bullish_regular_divergence_erkannt():
    high, low, close = _divergence_fixture()
    cfg = DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                           mode="regular", tolerance=0.5)
    res = detect_divergences(high, low, close, cfg)
    bull_idx = np.where(res.bullish)[0]
    assert bull_idx.size >= 1
    assert not res.bearish.any()
    # Bekannte bullische Divergenz am zweiten tieferen Tief (Bar 75).
    assert 75 in set(int(v) for v in bull_idx)
    assert res.signals[75] == 1
    assert res.strength[75] > 0.0
    assert res.pivot_idx[75] >= 0 and res.pivot_idx[75] < 75


def test_t45_01_bearish_regular_divergence_gespiegelt():
    high, low, close = _divergence_fixture()
    mirrored = 200.0 - close
    res = detect_divergences(mirrored + 0.3, mirrored - 0.3, mirrored,
                             DivergenceConfig(rsi_period=14, lookback=3,
                                              min_gap=5, mode="regular",
                                              tolerance=0.5))
    bear_idx = np.where(res.bearish)[0]
    assert bear_idx.size >= 1
    assert not res.bullish.any()
    assert 75 in set(int(v) for v in bear_idx)
    assert res.signals[75] == -1


def test_t45_01_kein_lookahead_aenderung_zukunft_beeinflusst_vergangenheit_nicht():
    high, low, close = _divergence_fixture()
    cfg = DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                           mode="regular", tolerance=0.5)
    base = detect_divergences(high, low, close, cfg)
    cut = 50  # Signal an Bar 49 muss unveraendert bleiben
    high2, low2, close2 = high.copy(), low.copy(), close.copy()
    # Massive Aenderung aller Bars > cut (auch Bar cut+1 direkt nach Signalen).
    high2[cut + 1:] = 250.0
    low2[cut + 1:] = 1.0
    close2[cut + 1:] = 240.0
    changed = detect_divergences(high2, low2, close2, cfg)
    assert np.array_equal(base.signals[:cut + 1], changed.signals[:cut + 1])
    assert np.array_equal(base.strength[:cut + 1], changed.strength[:cut + 1])
    # Einzelne Bar t+1 darf Signal bei t nicht aendern.
    t = 49
    c3 = close.copy()
    c3[t + 1] = c3[t + 1] * 0.5
    h3 = np.maximum(high, c3 + 0.3)
    l3 = np.minimum(low, c3 - 0.3)
    one = detect_divergences(h3, l3, c3, cfg)
    assert one.signals[t] == base.signals[t]
    assert np.array_equal(one.signals[:t + 1], base.signals[:t + 1])


def test_t45_01_rsi_wilder_kausal_und_wertebereich():
    close = np.linspace(100.0, 120.0, 60)
    rsi = rsi_wilder(close, 14)
    assert np.isnan(rsi[:14]).all()
    assert np.isfinite(rsi[14:]).all()
    assert (rsi[14:] >= 0.0).all() and (rsi[14:] <= 100.0).all()
    # Aufwaertstrend -> RSI nahe 100.
    assert rsi[-1] > 90.0


# ---------------------------------------------------------------------------
# T45.02 Parameter-Plumbing und Validierung
# ---------------------------------------------------------------------------
def test_t45_02_validierung_lehnt_ungueltige_werte_ab():
    bad_cases = [
        dict(rsi_period=1), dict(rsi_period=True), dict(rsi_period="14"),
        dict(lookback=0), dict(lookback=-2), dict(lookback=1.5),
        dict(min_gap=0), dict(min_gap=True),
        dict(mode="irgendwas"), dict(mode=None),
        dict(tolerance=-1.0), dict(tolerance=100.0), dict(tolerance=float("nan")),
        dict(price_tolerance_atr=-0.1), dict(atr_period=1),
    ]
    base = dict(rsi_period=14, lookback=3, min_gap=5, mode="regular", tolerance=0.0)
    for patch in bad_cases:
        params = dict(base)
        params.update(patch)
        with pytest.raises(DivergenceConfigError):
            validate_params(params)


def test_t45_02_parameter_wirken_nachweisbar():
    high, low, close = _divergence_fixture()
    base_cfg = DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                                mode="regular", tolerance=0.0)
    base = detect_divergences(high, low, close, base_cfg)
    n_base = int((base.signals != 0).sum())
    assert n_base >= 1

    # Hohe Toleranz entfernt alle Signale.
    strict = detect_divergences(
        high, low, close,
        DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                         mode="regular", tolerance=80.0),
    )
    assert int((strict.signals != 0).sum()) < n_base

    # Hidden-Modus unterscheidet sich messbar vom Regular-Modus.
    hidden = detect_divergences(
        high, low, close,
        DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                         mode="hidden", tolerance=0.5),
    )
    assert not np.array_equal(base.signals, hidden.signals)
    assert int((hidden.signals != 0).sum()) >= 0

    # Mode both vereinigt regular + hidden (mindestens regular enthalten).
    both = detect_divergences(
        high, low, close,
        DivergenceConfig(rsi_period=14, lookback=3, min_gap=5,
                         mode="both", tolerance=0.5),
    )
    base_tol = detect_divergences(high, low, close,
                                  DivergenceConfig(rsi_period=14, lookback=3,
                                                   min_gap=5, mode="regular",
                                                   tolerance=0.5))
    mask = base_tol.signals != 0
    assert np.array_equal(both.signals[mask], base_tol.signals[mask])

    # RSI-Periode und Lookback veraendern das Ergebnis.
    diff_rsi = detect_divergences(
        high, low, close,
        DivergenceConfig(rsi_period=7, lookback=3, min_gap=5,
                         mode="regular", tolerance=0.5),
    )
    assert not np.array_equal(diff_rsi.rsi, base_tol.rsi)
    assert not np.array_equal(diff_rsi.strength, base_tol.strength)
    # Lookback und Mindestabstand wirken auf einer verrauschten Serie.
    rng = np.random.default_rng(7)
    noisy = 100.0 + np.cumsum(rng.normal(0.0, 1.0, 120))
    n_high, n_low = noisy + 0.4, noisy - 0.4
    lb2 = detect_divergences(n_high, n_low, noisy,
                             DivergenceConfig(rsi_period=14, lookback=2,
                                              min_gap=5, mode="regular",
                                              tolerance=0.0))
    lb5 = detect_divergences(n_high, n_low, noisy,
                             DivergenceConfig(rsi_period=14, lookback=5,
                                              min_gap=5, mode="regular",
                                              tolerance=0.0))
    assert not np.array_equal(lb2.signals, lb5.signals)
    gap40 = detect_divergences(high, low, close,
                               DivergenceConfig(rsi_period=14, lookback=3,
                                                min_gap=40, mode="regular",
                                                tolerance=0.5))
    assert int((gap40.signals != 0).sum()) < int((base_tol.signals != 0).sum())


# ---------------------------------------------------------------------------
# T45.03 Relevanz-Statistik exakt + Lift ~ 1 ohne Divergenz
# ---------------------------------------------------------------------------
def _tp_fixture(n=120):
    """Saegezahn mit klaren Hochs/Tiefs alle 12 Bars."""
    idx = np.arange(n)
    close = 100.0 + 6.0 * np.sin(2.0 * np.pi * idx / 12.0)
    high = close + 0.5
    low = close - 0.5
    return high, low, close


def test_t45_03_relevanz_statistik_exakte_werte():
    high, low, close = _tp_fixture()
    n = len(close)
    tp, evaluated = swing_labels(high, low, close, window_left=2, window_right=2,
                                 min_move_atr=0.2, atr_period=14)
    # Signale: 3 sichere Treffer (direkt am Tief/nahe Tief) + 2 Fehltreffer.
    lows = np.where(np.isin(tp, [1]))[0]
    highs = np.where(tp == -1)[0]
    assert len(lows) >= 4 and len(highs) >= 4
    hit_idx = [int(lows[2]), int(lows[3]), int(highs[2])]
    miss_idx = []
    # Bars mitten zwischen Hoch und Tief suchen (kein passender TP im Fenster).
    for i in range(20, n - 10):
        if i in hit_idx or tp[i] != 0:
            continue
        window = tp[i:i + 3]
        if not np.any(window == 1) and not np.any(window == -1):
            miss_idx.append(i)
        if len(miss_idx) >= 2:
            break
    assert len(miss_idx) >= 2

    signals = np.zeros(n, dtype=np.int8)
    strength = np.zeros(n, dtype=float)
    for i in hit_idx:
        direction = 1 if i in set(int(v) for v in lows) else -1
        signals[i] = direction
        strength[i] = 2.0
    for i in miss_idx:
        signals[i] = 1
        strength[i] = 1.0

    res = DivergenceResult(
        signals=signals,
        bullish=signals > 0,
        bearish=signals < 0,
        strength=strength,
        regular=np.ones(n, dtype=bool),
        pivot_idx=np.full(n, -1, dtype=np.int64),
        rsi=np.full(n, 50.0),
        config=DivergenceConfig(rsi_period=14, lookback=2, min_gap=1),
    )
    stats = evaluate_divergence(
        high, low, close, horizon=2, divergence=res,
        label_rule={"window_left": 2, "window_right": 2, "min_move_atr": 0.2,
                    "atr_period": 14},
    )
    assert stats["n_signals"] == 5
    assert stats["hits"] == 3
    assert stats["n_bull"] == 4
    assert stats["n_bear"] == 1
    assert stats["bull_hits"] == 2
    assert stats["bear_hits"] == 1
    assert stats["hit_rate"] == pytest.approx(3 / 5)
    # Basisrate: richtungsgewichtet (bull -> Tief +1, bear -> Hoch -1) auf
    # ausgewerteten Bars ohne Signal.
    no_sig = evaluated.copy()
    no_sig[signals != 0] = False
    base_bull = sum(
        1 for i in range(n)
        if no_sig[i] and np.any(tp[i:min(n, i + 3)] == 1)
    ) / int(no_sig.sum())
    base_bear = sum(
        1 for i in range(n)
        if no_sig[i] and np.any(tp[i:min(n, i + 3)] == -1)
    ) / int(no_sig.sum())
    assert stats["bull_base_rate"] == pytest.approx(base_bull)
    assert stats["bear_base_rate"] == pytest.approx(base_bear)
    base_rate = (base_bull * 4 + base_bear * 1) / 5
    assert stats["base_rate"] == pytest.approx(base_rate)
    assert stats["lift"] == pytest.approx((3 / 5) / base_rate)
    assert 0.0 <= stats["pr_auc"] <= 1.0


def test_t45_03_ohne_zusammenhang_lift_nahe_eins():
    high, low, close = _tp_fixture(n=360)
    n = len(close)
    rng = np.random.default_rng(42)
    tp, evaluated = swing_labels(high, low, close, window_left=2, window_right=2,
                                 min_move_atr=0.2, atr_period=14)
    # Signale zufaellig unabhaengig von der Wendepunkt-Verteilung platzieren.
    candidates = np.where((np.arange(n) >= 20) & (np.arange(n) < n - 5))[0]
    chosen = rng.choice(candidates, size=60, replace=False)
    signals = np.zeros(n, dtype=np.int8)
    signals[chosen] = 1
    res = DivergenceResult(
        signals=signals, bullish=signals > 0, bearish=signals < 0,
        strength=np.where(signals != 0, 1.0, 0.0), regular=np.ones(n, dtype=bool),
        pivot_idx=np.full(n, -1, dtype=np.int64), rsi=np.full(n, 50.0),
        config=DivergenceConfig(lookback=2, min_gap=1),
    )
    stats = evaluate_divergence(
        high, low, close, horizon=2, divergence=res,
        label_rule={"window_left": 2, "window_right": 2, "min_move_atr": 0.2,
                    "atr_period": 14},
    )
    assert stats["n_signals"] == 60
    assert stats["lift"] is not None
    assert 0.6 <= stats["lift"] <= 1.4


def test_t45_03_aggregation_poollt_zaehler_korrekt():
    r1 = {"n_signals": 4, "hits": 2, "n_bull": 3, "n_bear": 1,
          "bull_hits": 1, "bear_hits": 1, "n_bars_evaluated": 100,
          "n_bars_base": 96, "bull_base_rate": 0.1, "bear_base_rate": 0.05,
          "pr_auc": 0.4}
    r2 = {"n_signals": 6, "hits": 3, "n_bull": 4, "n_bear": 2,
          "bull_hits": 2, "bear_hits": 1, "n_bars_evaluated": 100,
          "n_bars_base": 94, "bull_base_rate": 0.2, "bear_base_rate": 0.1,
          "pr_auc": 0.6}
    agg = aggregate_relevance([r1, r2])
    assert agg["n_signals"] == 10
    assert agg["hits"] == 5
    assert agg["hit_rate"] == pytest.approx(0.5)
    assert agg["lift"] is not None and agg["lift"] > 0
    assert agg["pr_auc"] == pytest.approx(0.5)
