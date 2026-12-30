"""T48.01-T48.08: A48 Marktstruktur + SMA(38/80) – Bausteine und Kausalitaet."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a48_marktstruktur_sma004"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from marktstruktur import (  # noqa: E402
    BacktestConfig,
    MarktstrukturConfigError,
    aggregate_backtests,
    aggregate_relevance,
    classify_structure,
    combined_direction,
    concordance_metrics,
    detect_swings,
    evaluate_relevance,
    run_backtest,
    shift_array,
    shuffle_array,
    sma_context,
    swing_labels,
    validate_mode,
    validate_sma_periods,
    validate_swing_k,
    wilson_ci,
)
from a48_experiment import (  # noqa: E402
    check_selection_split,
    judge_hypothesis,
    summarize_negative_control,
)


# ---------------------------------------------------------------------------
# T48.01 Swing-Erkennung kausal, Grenzfaelle, k-Validierung
# ---------------------------------------------------------------------------
def test_t48_01_swing_erkennung_kausal_und_grenzfaelle():
    n = 12
    high = np.zeros(n, dtype=float)
    low = np.zeros(n, dtype=float)
    high[3] = 10.0
    low[8] = -5.0
    sw = detect_swings(high, low, k=2)
    assert list(np.where(sw["swing_high_pivot"])[0]) == [3]
    assert list(np.where(sw["swing_low_pivot"])[0]) == [8]
    # Pivots sind erst k Bars spaeter bestaetigt (kausal).
    assert not sw["confirmed_high"][3]
    assert sw["confirmed_high"][5] and sw["high_pivot_at"][5] == 3
    assert not sw["confirmed_low"][8]
    assert sw["confirmed_low"][10] and sw["low_pivot_at"][10] == 8
    # Ex-post ist die bewusst als Lookahead markierte Variante.
    sw_xp = detect_swings(high, low, k=2, causal=False)
    assert sw_xp["confirmed_high"][3] and sw_xp["confirmed_low"][8]
    # Aenderung von Bar t+1 aendert Swings <= t nicht.
    high2, low2 = high.copy(), low.copy()
    high2[6:] = 99.0
    low2[6:] = -99.0
    sw2 = detect_swings(high2, low2, k=2)
    for key in ("swing_high_pivot", "swing_low_pivot",
                "confirmed_high", "confirmed_low"):
        assert np.array_equal(sw[key][:6], sw2[key][:6]), key
    # Gleichstand zweier Hochs im Fenster ist kein eindeutiger Pivot.
    h_eq = np.zeros(10, dtype=float)
    h_eq[4] = 10.0
    h_eq[6] = 10.0
    sw_eq = detect_swings(h_eq, -np.ones(10), k=2)
    assert not sw_eq["swing_high_pivot"][4]
    assert not sw_eq["swing_high_pivot"][6]
    # Zu kurze Serie -> keine Pivots.
    sw_short = detect_swings([1, 2, 1], [0, 0, 0], k=5)
    assert not sw_short["confirmed_high"].any()
    for bad in (0, 1, 21, True, "5", 5.0):
        with pytest.raises(MarktstrukturConfigError):
            validate_swing_k(bad)


# ---------------------------------------------------------------------------
# T48.02 Struktur-Klassifikation, Musterwechsel vs. Bruch (BOS/CHoCH)
# ---------------------------------------------------------------------------
def _structure_fixture():
    anchors = [(0, 10), (4, 8), (8, 15), (12, 11), (16, 18), (20, 13),
               (24, 17), (28, 9), (32, 12), (36, 7), (40, 10), (44, 5),
               (48, 8), (52, 6)]
    n = 56
    idx = np.arange(n)
    close = np.interp(idx, [a[0] for a in anchors], [a[1] for a in anchors])
    high = close + 0.2
    low = close - 0.2
    return high, low, close


def test_t48_02_struktur_hh_hl_lh_ll_und_wechselmodi():
    high, low, close = _structure_fixture()
    pat = classify_structure(high, low, close, k=2, mode="pattern")
    labels = [e["label"] for e in pat["events"]]
    assert "HH" in labels and "HL" in labels and "LH" in labels and "LL" in labels
    # Musterwechsel: Aufwaertstrend beim bestaetigten HH/HL (Bar 18),
    # Abwaertstrend beim bestaetigten LH/LL (Bar 30).
    assert int(np.where(pat["switch_up"])[0][0]) == 18
    assert int(np.where(pat["switch_down"])[0][0]) == 30
    assert pat["trend"][18] == 1 and pat["trend"][29] == 1 and pat["trend"][30] == -1
    # Bruch/CHoCH: frueherer Wechsel durch Close-Bruch der Swing-Levels.
    brk = classify_structure(high, low, close, k=2, mode="break")
    assert int(np.where(brk["switch_up"])[0][0]) == 15
    assert int(np.where(brk["switch_down"])[0][0]) == 27
    assert brk["trend"][15] == 1 and brk["trend"][27] == -1
    # Validierung Modus.
    with pytest.raises(MarktstrukturConfigError):
        classify_structure(high, low, close, k=2, mode="unbekannt")
    with pytest.raises(MarktstrukturConfigError):
        validate_mode("both")


# ---------------------------------------------------------------------------
# T48.03 SMA(38/80)-Zustand kausal und validiert
# ---------------------------------------------------------------------------
def test_t48_03_sma_zustand_kausal_und_parameter():
    n = 220
    close = 100.0 + 0.5 * np.arange(n)
    high = close + 0.5
    low = close - 0.5
    ctx = sma_context(close, high, low, sma_fast=38, sma_slow=80)
    assert not ctx["valid"][78]
    assert ctx["valid"][79]
    assert np.isnan(ctx["sma_slow"][78])
    assert ctx["trend"][100] == 1
    assert ctx["above_fast"][100]
    assert ctx["spread_pct"][100] > 0.0
    assert np.isfinite(ctx["spread_atr"][100])
    # Kausalitaet: Aenderung von Bar t+1 aendert alle Features <= t nicht.
    t = 150
    c2, h2, l2 = close.copy(), high.copy(), low.copy()
    c2[t + 1:] = 10.0
    h2[t + 1:] = 11.0
    l2[t + 1:] = 9.0
    ctx2 = sma_context(c2, h2, l2, sma_fast=38, sma_slow=80)
    for key in ("sma_fast", "sma_slow", "cross", "trend", "above_fast",
                "above_slow", "spread_pct", "spread_atr"):
        a = np.asarray(ctx[key])[:t + 1]
        b = np.asarray(ctx2[key])[:t + 1]
        assert np.array_equal(a, b, equal_nan=True), key
    # Golden/Death-Cross auf kleinem kontrollierten Verlauf.
    c_small = np.array([10, 10, 10, 10, 10, 9, 8, 7, 6, 7, 8, 9, 10, 11, 12,
                        13, 12, 11, 10, 9], dtype=float)
    sm = sma_context(c_small, sma_fast=2, sma_slow=4)
    assert 1 in sm["cross"] and -1 in sm["cross"]
    # Ungueltige Perioden abgelehnt.
    for fast, slow in ((80, 38), (38, 38), (1, 80), (38, 201), (True, 80)):
        with pytest.raises(MarktstrukturConfigError):
            validate_sma_periods(fast, slow)


# ---------------------------------------------------------------------------
# T48.04 Kombination/Konkordanz und Lead/Lag exakt
# ---------------------------------------------------------------------------
def test_t48_04_konkordanz_widerspruch_lead_lag_exakt():
    struct = np.array([0, 1, 1, 1, -1, -1, 0, -1], dtype=int)
    sma = np.array([0, 1, 1, -1, -1, -1, 1, -1], dtype=int)
    up = np.zeros(8, dtype=bool)
    down = np.zeros(8, dtype=bool)
    up[1] = True
    down[4] = True
    cross = np.zeros(8, dtype=int)
    cross[3] = 1
    cross[5] = -1
    cm = concordance_metrics(struct, sma, structure_switch_up=up,
                             structure_switch_down=down, sma_cross=cross)
    assert cm["n_both_directional"] == 6
    assert cm["n_agree"] == 5
    assert cm["n_disagree"] == 1
    assert cm["concordance_rate"] == pytest.approx(5 / 6)
    assert cm["disagreement_rate"] == pytest.approx(1 / 6)
    assert cm["joint_counts"] == {"up_up": 2, "up_down": 1,
                                  "down_up": 0, "down_down": 3}
    # Struktur +1 bei t=1, naechster Golden-Cross t=3 -> Lead 2 Bars;
    # Struktur -1 bei t=4, naechster Death-Cross t=5 -> Lead 1 Bar.
    assert cm["structure_leads_sma"]["up"]["mean"] == pytest.approx(2.0)
    assert cm["structure_leads_sma"]["down"]["mean"] == pytest.approx(1.0)
    # Kombination nur gleichgerichtete Bars.
    comb = combined_direction(struct, sma)
    assert list(comb) == [0, 1, 1, 0, -1, -1, 0, -1]


# ---------------------------------------------------------------------------
# T48.05 Relevanzstatistik exakt (Treffer/Basis/Lift/PR-AUC)
# ---------------------------------------------------------------------------
def test_t48_05_relevanzstatistik_exakt():
    n = 8
    labels = np.zeros(n, dtype=int)
    labels[4] = 1    # Tief (+1)
    labels[6] = -1   # Hoch (-1)
    evaluated = np.ones(n, dtype=bool)
    sig = np.zeros(n, dtype=int)
    sig[0] = 1
    sig[2] = 1
    sig[3] = -1
    sig[4] = -1
    r = evaluate_relevance(sig, labels, evaluated, horizon=2)
    assert r["n_signals"] == 4
    assert r["n_bull"] == 2 and r["n_bear"] == 2
    assert r["bull_hits"] == 1 and r["bear_hits"] == 1
    assert r["hits"] == 2
    assert r["hit_rate"] == pytest.approx(0.5)
    # Vollstaendiges Zukunftsfenster: n=8, H=2 -> nur Bars 0..5 ausgewertet.
    assert r["n_bars_evaluated"] == 6
    assert r["n_bars_base"] == 2
    assert r["base_bull_hits"] == 0 and r["base_bear_hits"] == 1
    assert r["bull_base_rate"] == pytest.approx(0.0)
    assert r["bear_base_rate"] == pytest.approx(0.5)
    assert r["base_rate"] == pytest.approx(0.25)
    assert r["lift"] == pytest.approx(2.0)
    assert r["pr_auc"] == pytest.approx(0.3958333333333333)
    assert r["hit_rate_ci"]["low"] <= 0.5 <= r["hit_rate_ci"]["high"]
    # PR-AUC exakt mit Tie-Gruppen: perfekte Rangfolge -> 1.0, umgekehrte
    # Rangfolge -> 0.4166..., Ties sind reihenfolgeunabhaengig.
    from marktstruktur import average_precision_binary
    assert average_precision_binary([1, 1, 0, 0], [4, 3, 2, 1]) == pytest.approx(1.0)
    assert average_precision_binary([0, 0, 1, 1], [4, 3, 2, 1]) == pytest.approx(0.4166667, abs=1e-6)
    y_tie = np.array([1, 0, 1, 0], dtype=bool)
    s_tie = np.array([1.0, 1.0, 0.0, 0.0])
    assert average_precision_binary(y_tie, s_tie) == pytest.approx(
        average_precision_binary(y_tie[::-1], s_tie[::-1]))
    assert average_precision_binary(y_tie, s_tie) == pytest.approx(0.5)
    # Aggregation erhaelt Rohzaehler (keine round(rate*n)-Rekonstruktion).
    agg = aggregate_relevance([r, r])
    assert agg["n_signals"] == 8 and agg["hits"] == 4
    assert agg["hit_rate"] == pytest.approx(0.5)
    assert agg["lift"] == pytest.approx(2.0)
    assert agg["pr_auc"] == pytest.approx(0.3958333333333333)
    # 1/3 basis hits darf beim Aggregieren nicht gerundet werden.
    r_round = dict(r)
    r_round["n_bars_base"] = 3
    r_round["base_bull_hits"] = 1
    r_round["base_bear_hits"] = 0
    r_round["bull_base_rate"] = 1 / 3
    r_round["bear_base_rate"] = 0.0
    r_round["n_bull"] = 1
    r_round["n_bear"] = 0
    agg_round = aggregate_relevance([r_round])
    assert agg_round["bull_base_rate"] == pytest.approx(1 / 3)
    ci = wilson_ci(5, 10)
    assert 0.0 <= ci["low"] < 0.5 < ci["high"] <= 1.0
    # Wendepunkt-Label-Funktion liefert gerichtete Labels + Evaluationsmaske.
    close = 100 + 5 * np.sin(np.arange(120) / 6.0)
    high, low = close + 1.0, close - 1.0
    lab, ev = swing_labels(high, low, close)
    assert set(np.unique(lab)).issubset({-1, 0, 1})
    assert ev.any()


# ---------------------------------------------------------------------------
# T48.06 Backtest-Mechanik exakt (Kosten 5+1 bps, Trades, Max DD)
# ---------------------------------------------------------------------------
def test_t48_06_backtest_netto_trades_maxdd_und_kosten():
    n = 6
    close = np.arange(100.0, 106.0)
    high, low = close + 0.5, close - 0.5
    target = np.array([1, 1, 1, 0, 0, 0], dtype=int)
    cfg = BacktestConfig(cost_bps=5.0, slippage_bps=1.0, max_hold_bars=None,
                         atr_stop_mult=0.0)
    res = run_backtest(high, low, close, target, atr=np.ones(n), config=cfg)
    cost = (5.0 + 1.0) / 10_000.0
    expected = (1.0 - cost) * (103.0 / 100.0) * (1.0 - cost) - 1.0
    assert res["net_return"] == pytest.approx(expected)
    assert res["trades"] == 1
    assert res["position_changes"] == 2
    assert res["trades_detail"][0]["exit_reason"] == "target_change"
    assert res["trades_detail"][0]["entry_idx"] == 0
    assert res["trades_detail"][0]["exit_idx"] == 3
    assert res["max_drawdown"] == pytest.approx(cost)
    res2 = run_backtest(high, low, close, target, atr=np.ones(n), config=cfg)
    assert res2["net_return"] == res["net_return"]
    assert res2["trades"] == res["trades"]

    # Flip = Ausstieg + Einstieg (zwei Wechsel) mit 4 Kostenereignissen.
    c_flat = np.full(5, 100.0)
    h_flat, l_flat = c_flat + 0.1, c_flat - 0.1
    tgt_flip = np.array([1, 1, -1, -1, 0], dtype=int)
    r_flip = run_backtest(h_flat, l_flat, c_flat, tgt_flip, atr=np.ones(5), config=cfg)
    assert r_flip["trades"] == 2
    assert r_flip["position_changes"] == 4
    assert r_flip["net_return"] == pytest.approx((1.0 - cost) ** 4 - 1.0)

    # ATR-Stop intrabar (Entry -/+ 2*ATR) ohne Kosten.
    low_stop = l_flat.copy()
    low_stop[1] = 95.0
    cfg_stop = BacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                              max_hold_bars=None, atr_stop_mult=2.0)
    r_stop = run_backtest(h_flat, low_stop, c_flat,
                          np.ones(5, dtype=int), atr=np.ones(5), config=cfg_stop)
    assert r_stop["trades_detail"][0]["exit_reason"] == "atr_stop"
    assert r_stop["trades_detail"][0]["exit_price"] == pytest.approx(98.0)
    assert r_stop["net_return"] == pytest.approx(-0.02)

    # Maximale Haltedauer: Entry t=0, Exit t=2 (max_hold_bars=2).
    cfg_hold = BacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                              max_hold_bars=2, atr_stop_mult=0.0)
    r_hold = run_backtest(high, low, close, np.ones(n, dtype=int),
                          atr=np.ones(n), config=cfg_hold)
    assert r_hold["trades_detail"][0]["exit_reason"] == "max_hold"
    assert r_hold["trades_detail"][0]["exit_idx"] == 2

    # Mehrfach-Trade-Fixture (Verlust vor Gewinn): trade_net muss die
    # individuelle Trade-Rendite relativ zum Equity vor Einstieg sein, nicht
    # das kumulierte Gesamt-Equity - 1.
    c_multi = np.array([100.0, 100.0, 95.0, 95.0, 100.0, 100.0, 110.0, 110.0])
    h_multi, l_multi = c_multi + 0.1, c_multi - 0.1
    tgt_multi = np.array([1, 1, 0, 0, 1, 1, 0, 0], dtype=int)
    r_multi = run_backtest(h_multi, l_multi, c_multi, tgt_multi,
                           atr=np.ones(8), config=cfg)
    cst = (5.0 + 1.0) / 10_000.0
    exp_loss = (1.0 - cst) * 0.95 * (1.0 - cst) - 1.0
    exp_gain = (1.0 - cst) * 1.10 * (1.0 - cst) - 1.0
    assert r_multi["trades"] == 2
    assert r_multi["trades_detail"][0]["net_return"] == pytest.approx(exp_loss)
    assert r_multi["trades_detail"][1]["net_return"] == pytest.approx(exp_gain)
    assert r_multi["hit_rate"] == pytest.approx(0.5)
    assert r_multi["profit_factor"] == pytest.approx(exp_gain / abs(exp_loss))
    assert r_multi["avg_trade_return"] == pytest.approx((exp_loss + exp_gain) / 2.0)
    assert r_multi["net_return"] == pytest.approx(
        (1.0 + exp_loss) * (1.0 + exp_gain) - 1.0)

    # Aggregation und Determinismus.
    agg = aggregate_backtests([res, res])
    assert agg["n_series"] == 2 and agg["total_trades"] == 2
    assert agg["mean_net_return"] == pytest.approx(res["net_return"])


# ---------------------------------------------------------------------------
# T48.07 Leak-Test & Split-Guard
# ---------------------------------------------------------------------------
def test_t48_07_kausalitaet_leaktest_und_split_guard():
    rng = np.random.default_rng(7)
    n = 320
    idx = np.arange(n)
    close = 100 + 4 * np.sin(idx / 15.0) + 1.5 * np.sin(idx / 5.0) + np.cumsum(rng.normal(0, 0.05, n))
    high, low = close + 0.8, close - 0.8
    t = 180
    c2, h2, l2 = close.copy(), high.copy(), low.copy()
    c2[t + 1:] = 5.0
    h2[t + 1:] = 6.0
    l2[t + 1:] = 4.0
    for k in (2, 5):
        for mode in ("pattern", "break"):
            base = classify_structure(high, low, close, k=k, mode=mode)
            mod = classify_structure(h2, l2, c2, k=k, mode=mode)
            assert np.array_equal(base["trend"][:t + 1], mod["trend"][:t + 1])
            assert np.array_equal(base["switch_up"][:t + 1], mod["switch_up"][:t + 1])
            assert np.array_equal(base["switch_down"][:t + 1], mod["switch_down"][:t + 1])
            b_ev = [e for e in base["events"] if e["confirm_idx"] <= t]
            m_ev = [e for e in mod["events"] if e["confirm_idx"] <= t]
            assert b_ev == m_ev
    a = sma_context(close, high, low)
    b = sma_context(c2, h2, l2)
    for key in ("sma_fast", "sma_slow", "cross", "trend", "spread_pct", "spread_atr"):
        assert np.array_equal(np.asarray(a[key])[:t + 1],
                              np.asarray(b[key])[:t + 1], equal_nan=True), key
    comb_a = combined_direction(classify_structure(high, low, close, k=5)["trend"], a["trend"])
    comb_b = combined_direction(classify_structure(h2, l2, c2, k=5)["trend"], b["trend"])
    assert np.array_equal(comb_a[:t + 1], comb_b[:t + 1])
    # Split-Guard: Test/OOT duerfen nie zur Auswahl genutzt werden.
    with pytest.raises(ValueError):
        check_selection_split("test")
    with pytest.raises(ValueError):
        check_selection_split("oot")
    check_selection_split("val")
    check_selection_split("train")
    # select_candidate_on_validation liest nachweislich nur pools["val"]:
    # Pools ohne train/test/oot duerfen nicht scheitern.
    from a48_experiment import SeriesData, select_candidate_on_validation
    m = 140
    idx2 = np.arange(m)
    c_small = 100 + 3 * np.sin(idx2 / 8.0) + 1.5 * np.sin(idx2 / 3.0)
    h_small, l_small = c_small + 0.5, c_small - 0.5
    sdata = SeriesData(
        ticker="TEST", timeframe="5Min", t_ns=idx2, high=h_small,
        low=l_small, close=c_small,
        sma=sma_context(c_small, h_small, l_small, 5, 10))
    series_small = {("TEST", "5Min"): sdata}
    pools_val_only = {"val": [(sdata, 0, m)]}
    sel_small, logs_small = select_candidate_on_validation(
        series_small, pools_val_only, swing_grid=(2,), modes=("pattern",),
        exit_grid=({"max_hold_bars": None, "atr_stop_mult": 0.0},))
    assert sel_small["selection_split"] == "val"
    assert logs_small and logs_small[0]["swing_k"] == 2


# ---------------------------------------------------------------------------
# T48.08 Negativkontrolle
# ---------------------------------------------------------------------------
def test_t48_08_negativkontrolle_shuffle_shift_und_summary():
    arr = np.array([1, 2, 3, 4, 0, -1, -1, 0], dtype=int)
    s1 = shuffle_array(arr, 42)
    s2 = shuffle_array(arr, 42)
    assert np.array_equal(s1, s2)
    assert sorted(s1.tolist()) == sorted(arr.tolist())
    assert not np.array_equal(s1, arr)
    assert list(shift_array(arr, 2, fill=0))[:3] == [0, 0, 1]
    assert list(shift_array(arr, -2, fill=0))[:3] == [3, 4, 0]
    assert list(shift_array(arr, -2, fill=0))[-2:] == [0, 0]
    # Systematischer Vorteil nur wenn BEIDE Kontrollen Baseline schlagen
    # und mindestens eine die saubere Variante erreicht.
    base = {"mean_net_return": 0.0}
    clean = {"mean_net_return": 0.01}
    good = summarize_negative_control(
        clean, {"mean_net_return": 0.002}, {"mean_net_return": 0.001}, base)
    assert good["ok"] is True
    bad = summarize_negative_control(
        clean, {"mean_net_return": 0.02}, {"mean_net_return": 0.02}, base)
    assert bad["ok"] is False
    assert bad["shuffled_systematic_advantage"] is True
    assert bad["shifted_systematic_advantage"] is True
    one = summarize_negative_control(
        clean, {"mean_net_return": 0.05}, {"mean_net_return": -0.01}, base)
    assert one["ok"] is True
