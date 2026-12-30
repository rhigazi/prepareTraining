"""T47.01-T47.08: A47 Lead-Fenster, kausale Cross-Bestimmung, bedingte
Statistik, H-Gitter, Backtest-Mechanik, Ex-post vs. kausal, Split-Disziplin,
Negativkontrolle."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a47_rsi_cross_filter003"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from a47_cross_filter import (  # noqa: E402
    BacktestConfig,
    CrossFilterConfigError,
    DEFAULT_HORIZONS,
    aggregate_backtests,
    aggregate_group_relevance,
    baseline_rsi_signals,
    build_swing_context,
    causal_filter_mask,
    compute_causal_cross_context,
    conditional_relevance_series,
    cross_direction_masks,
    cross_in_horizon_mask,
    ex_post_filter_mask,
    group_relevance,
    run_backtest,
    signal_cross_leads,
    validate_a47_params,
    validate_causal_rule,
    validate_horizon,
    validate_horizons,
    validate_sma_periods,
)
from a47_experiment import (  # noqa: E402
    check_selection_split,
    select_best_candidate,
    summarize_negative_control,
)


def _series(n=400, seed=0):
    rng = np.random.default_rng(seed)
    idx = np.arange(n)
    close = (100 + 5 * np.sin(2 * np.pi * idx / 70)
             + 1.5 * np.sin(2 * np.pi * idx / 17)
             + np.cumsum(rng.normal(0, 0.15, n)))
    return close + 0.8, close - 0.8, close


# ---------------------------------------------------------------------------
# T47.01 Lead-/Cross-in-H-Fenster
# ---------------------------------------------------------------------------
def test_t47_01_lead_und_cross_in_horizon_grenzfaelle():
    n = 30
    cross = np.zeros(n, dtype=int)
    cross[10] = 1
    cross[20] = -1
    signals = np.zeros(n, dtype=int)
    signals[10] = 1   # lead 0 -> zaehlt nicht
    signals[9] = 1    # lead 1
    signals[5] = 1    # lead 5 = H -> zaehlt
    signals[4] = 1    # lead 6 = H+1 -> zaehlt nicht
    signals[15] = -1  # lead 5, naechster Cross death
    signals[25] = -1  # kein naechster Cross -> lead -1

    info = signal_cross_leads(signals, cross)
    assert info["lead"][9] == 1
    assert info["lead"][5] == 5
    assert info["lead"][4] == 6
    assert info["lead"][10] == 0
    assert info["lead"][25] == -1
    assert info["next_cross_direction"][15] == -1
    assert info["next_cross_direction"][9] == 1

    mask5 = cross_in_horizon_mask(signals, cross, 5)
    assert not mask5[10]   # k=0
    assert not mask5[4]    # k=H+1
    assert mask5[9]        # k=1
    assert mask5[5]        # k=H
    assert mask5[15]
    assert not mask5[25]
    assert not mask5[0]

    # H=6 nimmt lead 6 auf, lead 0 bleibt ausgeschlossen.
    mask6 = cross_in_horizon_mask(signals, cross, 6)
    assert mask6[4] and not mask6[10]
    # Richtungsgleich: bull+1 nur golden+1, bear-1 nur death-1.
    dm = cross_in_horizon_mask(signals, cross, 5, direction_matched=True)
    assert dm[9] and dm[5] and dm[15]
    cross[15] = 0
    cross[20] = 1  # naechster Cross waere golden -> passt nicht zu bear-1
    assert not cross_in_horizon_mask(signals, cross, 5, direction_matched=True)[15]
    # Golden/Death getrennt
    n = 30
    cr = np.zeros(n, dtype=int); cr[10] = 1; cr[20] = -1
    sg = np.zeros(n, dtype=int); sg[8] = 1; sg[18] = -1
    dirs = cross_direction_masks(sg, cr, 5)
    assert dirs["golden"][8] and not dirs["golden"][18]
    assert dirs["death"][18] and not dirs["death"][8]


# ---------------------------------------------------------------------------
# T47.02 Kausale Cross-Bestimmung & Parametervalidierung
# ---------------------------------------------------------------------------
def test_t47_02_cross_kausal_und_sma_konfigurierbar():
    high, low, close = _series(n=420, seed=1)
    ctx = compute_causal_cross_context(close, high, low, sma_fast=20, sma_slow=50)
    cut = 250
    c2, h2, l2 = close.copy(), high.copy(), low.copy()
    c2[cut + 1:] = 40.0
    h2[cut + 1:] = 41.0
    l2[cut + 1:] = 39.0
    ctx2 = compute_causal_cross_context(c2, h2, l2, sma_fast=20, sma_slow=50)
    assert np.array_equal(ctx["cross"][:cut + 1], ctx2["cross"][:cut + 1])
    assert np.array_equal(ctx["sma_fast"][:cut + 1], ctx2["sma_fast"][:cut + 1],
                          equal_nan=True)
    assert np.array_equal(ctx["sma_slow"][:cut + 1], ctx2["sma_slow"][:cut + 1],
                          equal_nan=True)
    assert np.array_equal(ctx["bars_since_cross"][:cut + 1],
                          ctx2["bars_since_cross"][:cut + 1])
    # Einzelne Bar t+1 aendert Cross/Feature bei t nicht.
    t = 200
    c3 = close.copy(); c3[t + 1] *= 0.5
    h3 = np.maximum(high, c3 + 0.8); l3 = np.minimum(low, c3 - 0.8)
    ctx3 = compute_causal_cross_context(c3, h3, l3, sma_fast=20, sma_slow=50)
    assert ctx["cross"][t] == ctx3["cross"][t]
    assert ctx["spread_atr"][t] == pytest.approx(ctx3["spread_atr"][t], nan_ok=True)
    # Andere SMA-Perioden liefern andere Cross-Reihe.
    ctx_alt = compute_causal_cross_context(close, high, low, sma_fast=5, sma_slow=10)
    assert not np.array_equal(ctx["cross"], ctx_alt["cross"])
    assert np.any(ctx_alt["cross"] != 0)
    # Ungueltige SMA-Parameter
    for fast, slow in ((10, 10), (11, 10), (1, 10), (2, 201), (True, 80),
                       (38.0, 80), (38, "80")):
        with pytest.raises(CrossFilterConfigError):
            validate_sma_periods(fast, slow)


def test_t47_02_ungueltige_konfiguration_abgelehnt():
    for bad in (0, -1, True, 1.5, "5", None):
        with pytest.raises(CrossFilterConfigError):
            validate_horizon(bad)
    with pytest.raises(CrossFilterConfigError):
        validate_horizons([])
    with pytest.raises(CrossFilterConfigError):
        validate_horizons([5, 5])
    with pytest.raises(CrossFilterConfigError):
        validate_horizons("5,10")
    with pytest.raises(CrossFilterConfigError):
        validate_causal_rule({"max_abs_spread_atr": -1.0})
    with pytest.raises(CrossFilterConfigError):
        validate_causal_rule({"max_bars_since_cross": 0})
    with pytest.raises(CrossFilterConfigError):
        validate_causal_rule({"unbekannt": 1})
    with pytest.raises(CrossFilterConfigError):
        validate_a47_params({"horizon": 0})
    with pytest.raises(CrossFilterConfigError):
        validate_a47_params({"sma_fast": 80, "sma_slow": 38})
    with pytest.raises(CrossFilterConfigError):
        validate_a47_params({"lookback": 9})
    with pytest.raises(CrossFilterConfigError):
        validate_a47_params({"extra": 1})


# ---------------------------------------------------------------------------
# T47.03 Bedingte Statistik exakt
# ---------------------------------------------------------------------------
def _controlled_prices_and_signals():
    """Kontrollierte Fixture: genau ein Tief-Swing (+1) bei Bar 10 und ein
    Hoch-Swing (-1) bei Bar 20 (label_rule: 1-links/1-rechts, min_move 0.5 ATR)."""
    n = 40
    close = np.full(n, 100.0)
    high = np.full(n, 100.1)
    low = np.full(n, 99.9)
    # Tief-Swing bei 10: tiefstes Low, deutliche Aufwaertsbewegung in Bar 11.
    low[10] = 90.0
    high[10] = 100.2  # verhindert einen Fehl-Hoch-Swing bei Bar 9
    low[11] = 99.0
    # Hoch-Swing bei 20: hoechstes High, deutliche Abwaertsbewegung in Bar 21.
    high[20] = 110.0
    low[20] = 99.0
    low[21] = 99.0
    # Signale: 9/19 treffen (Cross in H exakt), 5/15 verfehlen.
    signals = np.zeros(n, dtype=int)
    signals[9] = 1
    signals[19] = -1
    signals[5] = 1
    signals[15] = -1
    strength = np.full(n, 2.0)
    return high, low, close, signals, strength


def test_t47_03_bedingte_statistik_fixture_exakte_werte():
    high, low, close, signals, strength = _controlled_prices_and_signals()
    rule = {"window_left": 1, "window_right": 1, "min_move_atr": 0.5,
            "atr_period": 2}
    cross = np.zeros(len(close), dtype=int)
    cross[11] = 1   # 2 Bars nach Signal 9
    cross[21] = -1  # 2 Bars nach Signal 19
    stats = conditional_relevance_series(
        high, low, close, signals, strength, cross, horizons=(2,),
        eval_horizon=1, label_rule=rule)
    groups = stats["horizons"][2]["groups"]

    cross_g = groups["cross_in_h"]
    assert cross_g["n"] == 2
    assert cross_g["n_bull"] == 1 and cross_g["n_bear"] == 1
    assert cross_g["hits"] == 2
    assert cross_g["hit_rate"] == pytest.approx(1.0)
    assert cross_g["bull_base_rate"] == pytest.approx(1 / 33)
    assert cross_g["bear_base_rate"] == pytest.approx(1 / 33)
    assert cross_g["base_rate"] == pytest.approx(1 / 33)
    assert cross_g["lift"] == pytest.approx(33.0)
    assert cross_g["pr_auc"] == pytest.approx(1.0)

    no_cross = groups["no_cross_in_h"]
    assert no_cross["n"] == 2
    assert no_cross["hits"] == 0
    assert no_cross["hit_rate"] == 0.0
    assert no_cross["lift"] == 0.0
    assert no_cross["pr_auc"] == pytest.approx(0.0)

    all_g = groups["all"]
    assert all_g["n"] == 4
    assert all_g["hits"] == 2
    assert all_g["hit_rate"] == pytest.approx(0.5)
    assert all_g["lift"] == pytest.approx(16.5)
    assert all_g["pr_auc"] == pytest.approx(0.5)

    baseline = groups["baseline"]
    assert baseline["n"] == 0
    assert baseline["bull_base_rate"] == pytest.approx(1 / 33)
    assert baseline["bear_base_rate"] == pytest.approx(1 / 33)
    assert baseline["n_bars_base"] == 33
    assert stats["horizons"][2]["lift_delta_cross_vs_all"] == pytest.approx(16.5)
    assert stats["horizons"][2]["lift_ratio_cross_vs_all"] == pytest.approx(2.0)

    # Aggregation erhaelt die exakten Raten aus Rohzaehlern.
    agg = aggregate_group_relevance([cross_g, cross_g])
    assert agg["n"] == 4 and agg["hits"] == 4
    assert agg["hit_rate"] == pytest.approx(1.0)
    assert agg["lift"] == pytest.approx(33.0)
    assert agg["pr_auc"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# T47.04 H-Gitter & Parameter wirken
# ---------------------------------------------------------------------------
def test_t47_04_h_grid_und_parameter_wirkung():
    assert DEFAULT_HORIZONS == (5, 10, 20, 30, 50)
    assert validate_horizons([50, 5, 10, 20, 30]) == (50, 5, 10, 20, 30)

    high, low, close, signals, strength = _controlled_prices_and_signals()
    rule = {"window_left": 1, "window_right": 1, "min_move_atr": 0.5,
            "atr_period": 2}
    cross = np.zeros(len(close), dtype=int)
    cross[11] = 1
    cross[21] = -1
    stats = conditional_relevance_series(
        high, low, close, signals, strength, cross, horizons=(1, 2, 3),
        eval_horizon=1, label_rule=rule)
    # Signals 9/19 haben lead 2 -> H=1 nicht, H=2/3 ja.
    assert stats["horizons"][1]["groups"]["cross_in_h"]["n"] == 0
    assert stats["horizons"][2]["groups"]["cross_in_h"]["n"] == 2
    assert stats["horizons"][3]["groups"]["cross_in_h"]["n"] == 2

    # RSI-/Lookback-Parameter veraendern Signale und Statistik.
    high, low, close = _series(n=500, seed=2)
    p1 = validate_a47_params({"rsi_period": 14, "lookback": 10, "sma_fast": 38,
                              "sma_slow": 80, "horizon": 10,
                              "rule": {"max_abs_spread_atr": 1.0}})
    p2 = validate_a47_params({"rsi_period": 28, "lookback": 60, "sma_fast": 10,
                              "sma_slow": 30, "horizon": 20,
                              "rule": {"max_abs_spread_atr": 0.5}})
    assert p1.to_dict()["rsi_period"] == 14 and p2.to_dict()["lookback"] == 60
    assert p1.config.sma_fast == 38 and p2.config.sma_slow == 30
    from rsi_divergence import detect_divergences
    s1 = detect_divergences(high, low, close, p1.config).signals
    s2 = detect_divergences(high, low, close, p2.config).signals
    assert not np.array_equal(s1, s2)
    c1 = compute_causal_cross_context(close, high, low, 38, 80)["cross"]
    c2 = compute_causal_cross_context(close, high, low, 10, 30)["cross"]
    assert not np.array_equal(c1, c2)
    # Validierung wirkt auch ueber validate_a47_params.
    with pytest.raises(CrossFilterConfigError):
        validate_a47_params({"sma_fast": 100, "sma_slow": 80})


# ---------------------------------------------------------------------------
# T47.05 Backtest-Mechanik exakt
# ---------------------------------------------------------------------------
def test_t47_05_backtest_exakte_netto_returns_trades_maxdd_kosten():
    n = 30
    close = np.arange(100.0, 130.0)
    high = close + 0.5
    low = close - 0.5
    signals = np.zeros(n, dtype=int)
    signals[0] = 1
    cfg = BacktestConfig(cost_bps=5.0, slippage_bps=1.0, max_hold_bars=2,
                         atr_stop_mult=0.0)
    res = run_backtest(high, low, close, signals, atr=np.ones(n), config=cfg)
    cost = (5.0 + 1.0) / 10_000.0
    gross = 102.0 / 100.0 - 1.0
    expected_equity = (1.0 - cost) * (1.0 + gross) * (1.0 - cost)
    assert res["net_return"] == pytest.approx(expected_equity - 1.0)
    assert res["trades"] == 1
    assert res["position_changes"] == 2
    assert res["trades_detail"][0]["exit_reason"] == "max_hold"
    assert res["trades_detail"][0]["entry_idx"] == 0
    assert res["trades_detail"][0]["exit_idx"] == 2
    # Max DD entsteht unmittelbar durch die Einstiegskosten.
    assert res["max_drawdown"] == pytest.approx(cost)
    # Determinismus
    res2 = run_backtest(high, low, close, signals, atr=np.ones(n), config=cfg)
    assert res2["net_return"] == res["net_return"]
    assert res2["trades"] == res["trades"]

    # Short-Fixture mit Gegensignal-Ausstieg und Flips
    close_s = np.full(10, 100.0)
    close_s[1:] = [99, 98, 97, 98, 99, 100, 99, 98, 97]
    signals_s = np.zeros(10, dtype=int)
    signals_s[0] = -1
    signals_s[1] = 1   # Gegensignal -> Ausstieg bei Bar 1
    cfg2 = BacktestConfig(cost_bps=5.0, slippage_bps=1.0, max_hold_bars=10,
                          atr_stop_mult=0.0)
    r_short = run_backtest(close_s + 0.2, close_s - 0.2, close_s, signals_s,
                           cross=None, atr=np.ones(10), config=cfg2)
    # Bar 0 Short-Einstieg, Bar 1 Gegensignal beendet Short; kein
    # Wiedereinstieg im selben Bar -> 1 Trade, danach flat.
    assert r_short["trades"] == 1
    assert r_short["trades_detail"][0]["exit_reason"] == "opposite_signal"
    assert r_short["trades_detail"][0]["exit_idx"] == 1
    assert r_short["trades_detail"][0]["direction"] == -1

    # ATR-Stop intrabar
    close_a = np.full(10, 100.0)
    high_a = close_a + 0.1
    low_a = close_a - 0.1
    low_a[1] = 95.0
    sig_a = np.zeros(10, dtype=int)
    sig_a[0] = 1
    atr_a = np.full(10, 1.0)
    cfg3 = BacktestConfig(cost_bps=0.0, slippage_bps=0.0, max_hold_bars=10,
                          atr_stop_mult=2.0)
    r_stop = run_backtest(high_a, low_a, close_a, sig_a, atr=atr_a, config=cfg3)
    assert r_stop["trades_detail"][0]["exit_reason"] == "atr_stop"
    assert r_stop["trades_detail"][0]["exit_price"] == pytest.approx(98.0)
    assert r_stop["net_return"] == pytest.approx(-0.02)

    # Cross gegen Position beendet Trade
    cross_c = np.zeros(10, dtype=int); cross_c[1] = -1
    r_cross = run_backtest(high_a, low_a, close_a, sig_a, cross=cross_c,
                           atr=atr_a, config=cfg3)
    # ATR-Stop greift hier zuerst (niedriges Low in Bar 1); ohne Stop:
    cfg4 = BacktestConfig(cost_bps=0.0, slippage_bps=0.0, max_hold_bars=10,
                          atr_stop_mult=0.0)
    r_cross2 = run_backtest(high_a, low_a, close_a, sig_a, cross=cross_c,
                            atr=atr_a, config=cfg4)
    assert r_cross2["trades_detail"][0]["exit_reason"] == "cross_against"
    assert r_cross2["trades_detail"][0]["net_return"] == pytest.approx(0.0)

    # Baseline RSI-Signale
    rsi = np.array([20.0, 50.0, 80.0, np.nan])
    b = baseline_rsi_signals(rsi)
    assert list(b) == [1, 0, -1, 0]


# ---------------------------------------------------------------------------
# T47.06 Ex-post vs. kausal (Leak-Test)
# ---------------------------------------------------------------------------
def test_t47_06_expost_nutzt_zukunft_kausal_nicht():
    high, low, close = _series(n=420, seed=3)
    ctx = compute_causal_cross_context(close, high, low)
    n = len(close)
    signals = np.zeros(n, dtype=int)
    t = 200
    signals[t] = 1
    # Ex-post: Zukunftsaenderung (Cross nach t) aendert die Maske bei t.
    cross_a = np.zeros(n, dtype=int); cross_a[t + 5] = 1
    cross_b = np.zeros(n, dtype=int); cross_b[t + 50] = 1
    assert bool(ex_post_filter_mask(signals, cross_a, 10)[t]) is True
    assert not ex_post_filter_mask(signals, cross_b, 10)[t]
    # Kausal: nur Bars <= t; Aenderung von t+1 aendert Maske bei t nicht.
    rule = {"max_abs_spread_atr": 10.0, "max_bars_since_cross": None,
            "direction_aware": False, "horizon": 50}
    c1 = close.copy(); h1 = high.copy(); l1 = low.copy()
    base_ctx = compute_causal_cross_context(close, high, low)
    base_mask = causal_filter_mask(signals, base_ctx, rule)
    c1[t + 1:] = 30.0; h1[t + 1:] = 31.0; l1[t + 1:] = 29.0
    mod_ctx = compute_causal_cross_context(c1, h1, l1)
    mod_mask = causal_filter_mask(signals, mod_ctx, rule)
    assert base_mask[t] == mod_mask[t]
    assert np.array_equal(base_mask[:t + 1], mod_mask[:t + 1])
    # Kausale Features bei t sind ebenfalls identisch.
    for key in ("spread_atr", "bars_since_cross", "last_cross_direction",
                "momentum", "rsi"):
        a = np.asarray(base_ctx[key])[:t + 1]
        b = np.asarray(mod_ctx[key])[:t + 1]
        assert np.array_equal(a, b, equal_nan=True), key
    # Fehlende/ungueltige Cross-Information (ATR NaN) -> kein kausaler Eintrag.
    ctx_nan = dict(base_ctx)
    ctx_nan["spread_atr"] = np.full(n, np.nan)
    assert not causal_filter_mask(signals, ctx_nan, rule).any()


# ---------------------------------------------------------------------------
# T47.07 Split-Disziplin
# ---------------------------------------------------------------------------
def test_t47_07_auswahl_nur_validation_guard():
    with pytest.raises(ValueError):
        check_selection_split("test")
    with pytest.raises(ValueError):
        check_selection_split("oot")
    check_selection_split("val")
    scores = {
        "cand_a": {"split": "val", "validation": {
            "mean_net_return": 0.02, "total_trades": 5, "mean_max_drawdown": 0.1}},
        "cand_b": {"split": "val", "validation": {
            "mean_net_return": 0.01, "total_trades": 9, "mean_max_drawdown": 0.05}},
    }
    name, metrics = select_best_candidate(scores)
    assert name == "cand_a"
    assert metrics["mean_net_return"] == 0.02
    # Test/OOT-Metriken duerfen nicht in die Auswahl gelangen.
    with pytest.raises(ValueError):
        select_best_candidate({"bad": {"split": "test", "validation": {
            "mean_net_return": 0.99}}})
    with pytest.raises(ValueError):
        select_best_candidate({"bad": {"test_metrics": {"mean_net_return": 1.0},
                                       "mean_net_return": 0.01}})
    with pytest.raises(ValueError):
        select_best_candidate({"bad": {"oot": {"mean_net_return": 1.0},
                                       "mean_net_return": 0.01}})
    assert select_best_candidate(scores)[0] == "cand_a"


# ---------------------------------------------------------------------------
# T47.08 Negativkontrolle
# ---------------------------------------------------------------------------
def test_t47_08_negativkontrolle_systematisch_vs_ok():
    base = {"mean_net_return": 0.0}
    clean = {"mean_net_return": 0.05}
    ok = summarize_negative_control(
        base, clean, {"mean_net_return": 0.001}, {"mean_net_return": 0.002})
    assert ok["ok"] is True
    assert not ok["shuffled_systematic_advantage"]
    assert not ok["shifted_systematic_advantage"]
    # Nur eine Kontrolle besser reicht nicht (nicht systematisch).
    only_shuf = summarize_negative_control(
        base, clean, {"mean_net_return": 0.03}, {"mean_net_return": 0.0})
    assert only_shuf["ok"] is True
    # Beide Kontrollen schlagen Baseline klar und erreichen clean -> nicht ok.
    bad = summarize_negative_control(
        base, {"mean_net_return": 0.02},
        {"mean_net_return": 0.03}, {"mean_net_return": 0.04})
    assert bad["ok"] is False
    assert bad["shuffled_systematic_advantage"] is True
    assert bad["shifted_systematic_advantage"] is True


# ---------------------------------------------------------------------------
# Review-Nachtrag: Aggregation ohne Trades/Signale (Serien ohne Trades nicht
# mit Gewicht 1 als Fehltreffer zaehlen; PR-AUC nicht mit n=0 verwaessern)
# ---------------------------------------------------------------------------
def test_aggregate_backtests_ohne_trades():
    rows = [
        {"net_return": 0.01, "trades": 2, "hit_rate": 0.5,
         "position_changes": 2, "max_drawdown": 0.0},
        {"net_return": 0.02, "trades": 1, "hit_rate": 1.0,
         "position_changes": 1, "max_drawdown": 0.0},
        {"net_return": 0.0, "trades": 0, "hit_rate": 0.0,
         "position_changes": 0, "max_drawdown": 0.0},
    ]
    agg = aggregate_backtests(rows)
    assert agg["total_trades"] == 3
    assert agg["hit_rate"] == pytest.approx(2.0 / 3.0)


def test_aggregate_group_relevance_ohne_signale():
    rows = [
        {"n": 10, "n_bull": 5, "n_bear": 5, "bull_hits": 3, "bear_hits": 2,
         "n_bars_base": 100, "base_bull_hits": 30, "base_bear_hits": 30,
         "n_bars_evaluated": 100, "pr_auc": 0.4},
        {"n": 0, "n_bull": 0, "n_bear": 0, "bull_hits": 0, "bear_hits": 0,
         "n_bars_base": 0, "base_bull_hits": 0, "base_bear_hits": 0,
         "n_bars_evaluated": 0, "pr_auc": 1.0},
    ]
    agg = aggregate_group_relevance(rows)
    assert agg["pr_auc"] == pytest.approx(0.4)
