"""T48.01-T48.08: A48 (Methoden-Korrektur) SMA5/SMA10-Segmente + SMA38/80."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a48_marktstruktur_sma005"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import marktstruktur as ms  # noqa: E402
from marktstruktur import (  # noqa: E402
    BacktestConfig,
    MarktstrukturConfigError,
    aggregate_backtests,
    aggregate_relevance,
    classify_structure,
    combined_direction,
    concordance_metrics,
    detect_segments,
    evaluate_relevance,
    run_backtest,
    shift_array,
    shuffle_array,
    sma_context,
    swing_labels,
    validate_horizon,
    validate_sma_periods,
    wilson_ci,
)
from a48_experiment import (  # noqa: E402
    check_selection_split,
    judge_hypothesis,
    summarize_negative_control,
)


def _seg_fixture():
    close = np.array([10, 10, 10, 10, 11, 12, 13, 14, 13, 12,
                      11, 10, 11, 12, 13, 14, 15, 14, 13, 12], dtype=float)
    return close + 1.0, close - 1.0, close


# ---------------------------------------------------------------------------
# T48.01 SMA5/SMA10-Segmente, Extrema, Bestaetigung am Cross, Kausalitaet
# ---------------------------------------------------------------------------
def test_t48_01_sma5_sma10_segmente_extrema_und_bestaetigung():
    high, low, close = _seg_fixture()
    ctx = sma_context(close, high, low, 2, 4, 6, 8)
    # Initialer Zustand +1 ab Bar 4 ist kein Cross (0 -> +1 nicht zaehlen).
    assert list(np.where(ctx["cross_segment"] != 0)[0]) == [9, 13, 18]
    assert ctx["cross_segment"][9] == -1 and ctx["cross_segment"][13] == 1
    segs = detect_segments(close, high, low, 2, 4, 6, 8, ctx=ctx)
    finished = segs["segments"]
    assert len(finished) == 3
    # SMA5>SMA10: hoechstes High im Segment, bestaetigt am Death-Cross (Bar 9).
    s1 = finished[0]
    assert (s1["kind"], s1["start_idx"], s1["end_idx"], s1["confirm_idx"]) == (
        "high", 4, 8, 9)
    assert s1["extreme_price"] == pytest.approx(float(np.max(high[4:9])))
    assert s1["extreme_idx"] == 4 + int(np.argmax(high[4:9]))
    # SMA5<SMA10: tiefstes Low im Segment, bestaetigt am Golden-Cross (Bar 13).
    s2 = finished[1]
    assert (s2["kind"], s2["start_idx"], s2["end_idx"], s2["confirm_idx"]) == (
        "low", 9, 12, 13)
    assert s2["extreme_price"] == pytest.approx(float(np.min(low[9:13])))
    assert s2["extreme_idx"] == 9 + int(np.argmin(low[9:13]))
    assert finished[2]["kind"] == "high" and finished[2]["confirm_idx"] == 18
    assert finished[2]["extreme_price"] == pytest.approx(float(np.max(high[13:18])))
    # Laufendes Segment ist nicht bestaetigt (kein confirm_idx).
    assert segs["current"] is not None
    assert segs["current"]["confirmed"] is False
    assert segs["current"]["confirm_idx"] is None
    # Kausalitaet: Aenderung von Bar 10+ aendert das bei Bar 9 bestaetigte
    # Extrem nicht; Aenderung von Bar 18+ aendert bestaetigte Extrema <= 17 nicht.
    h2, l2, c2 = high.copy(), low.copy(), close.copy()
    c2[10:] = 3.0
    h2[10:] = 4.0
    l2[10:] = 2.0
    segs2 = detect_segments(c2, h2, l2, 2, 4, 6, 8)
    assert segs2["confirmed_extremes"][0] == segs["confirmed_extremes"][0]
    h3, l3, c3 = high.copy(), low.copy(), close.copy()
    c3[18:] = 50.0
    h3[18:] = 51.0
    l3[18:] = 49.0
    segs3 = detect_segments(c3, h3, l3, 2, 4, 6, 8)
    assert segs3["confirmed_extremes"][:2] == segs["confirmed_extremes"][:2]
    # Grenzfall: initiale SMA-Gleichheit (0) ist kein Cross (kein Pseudo-Cross
    # 0 -> +1); Segment beginnt trotzdem beim ersten gueltigen +1-Zustand.
    c_eq = np.array([10, 10, 10, 10, 11, 12, 13, 14], dtype=float)
    ctx_eq = sma_context(c_eq, c_eq + 1, c_eq - 1, 2, 4, 6, 8)
    assert ctx_eq["segment_state"][3] == 0
    assert ctx_eq["segment_state"][4] == 1 and ctx_eq["cross_segment"][4] == 0
    assert not ctx_eq["cross_segment"].any()
    # Grenzfall: SMA-Gleichheit im laufenden Aufwaertstrend -> kein Cross,
    # Zustand bleibt bis zum echten Cross erhalten.
    c_mid = np.array([10, 10, 10, 10, 12, 14, 15, 15, 14, 12, 10], dtype=float)
    ctx_mid = sma_context(c_mid, c_mid + 1, c_mid - 1, 2, 4, 6, 8)
    assert ctx_mid["sma5"][8] == ctx_mid["sma10"][8]
    assert ctx_mid["segment_state"][8] == 1 and ctx_mid["cross_segment"][8] == 0
    assert ctx_mid["segment_state"][9] == -1 and ctx_mid["cross_segment"][9] == -1
    # Grenzfall: Segmentlaenge 1 (Cross bei t, naechster Cross bei t+1) wird
    # korrekt als Ein-Bar-Segment erkannt und am Folge-Cross bestaetigt.
    c_one = np.array([10, 10, 10, 10, 23, 5, 6, 24, 23, 10, 7, 11], dtype=float)
    segs_one = detect_segments(c_one, c_one + 1, c_one - 1, 2, 4, 6, 8)
    seg_one = [s for s in segs_one["segments"] if s["start_idx"] == 6]
    assert len(seg_one) == 1
    assert seg_one[0]["end_idx"] == 6 and seg_one[0]["confirm_idx"] == 7
    assert seg_one[0]["kind"] == "low"
    assert seg_one[0]["extreme_idx"] == 6
    assert seg_one[0]["extreme_price"] == pytest.approx(5.0)
    # Parameter-Validierung der vier Perioden (strict aufsteigend).
    assert validate_sma_periods(5, 10, 38, 80) == (5, 10, 38, 80)
    for bad in ((10, 5, 38, 80), (5, 10, 80, 38), (5, 10, 38, 38),
                (1, 10, 38, 80), (5, 10, 38, 201), (True, 10, 38, 80)):
        with pytest.raises(MarktstrukturConfigError):
            validate_sma_periods(*bad)


# ---------------------------------------------------------------------------
# T48.02 Struktur HH/HL/LH/LL/EQ aus benachbarten Segment-Extrema
# ---------------------------------------------------------------------------
def _fake_segments(events, segments=None):
    ctx = {"params": {"sma5": 5, "sma10": 10, "sma38": 38, "sma80": 80}}
    return ctx, {
        "confirmed_extremes": events,
        "segments": segments if segments is not None else [],
        "current": None,
        "ctx": ctx,
    }


def test_t48_02_struktur_hh_hl_lh_ll_eq_und_expost():
    events = [
        {"confirm_idx": 10, "kind": "high", "price": 100.0, "extreme_idx": 8,
         "start_idx": 2, "end_idx": 9},
        {"confirm_idx": 20, "kind": "low", "price": 90.0, "extreme_idx": 18,
         "start_idx": 11, "end_idx": 19},
        {"confirm_idx": 30, "kind": "high", "price": 110.0, "extreme_idx": 28,
         "start_idx": 21, "end_idx": 29},
        {"confirm_idx": 40, "kind": "low", "price": 95.0, "extreme_idx": 38,
         "start_idx": 31, "end_idx": 39},
        {"confirm_idx": 50, "kind": "high", "price": 105.0, "extreme_idx": 48,
         "start_idx": 41, "end_idx": 49},
        {"confirm_idx": 60, "kind": "low", "price": 85.0, "extreme_idx": 58,
         "start_idx": 51, "end_idx": 59},
        {"confirm_idx": 70, "kind": "high", "price": 105.0, "extreme_idx": 68,
         "start_idx": 61, "end_idx": 69},
        {"confirm_idx": 80, "kind": "low", "price": 85.0, "extreme_idx": 78,
         "start_idx": 71, "end_idx": 79},
    ]
    n = 90
    c = np.full(n, 100.0)
    h, l = c + 0.5, c - 0.5
    ctx, segs = _fake_segments(events)
    st = classify_structure(c, h, l, causal=True, ctx=ctx, segments=segs)
    labels = [(e["event_idx"], e["kind"], e["label"]) for e in st["events"]]
    assert labels == [
        (10, "high", "H0"), (20, "low", "L0"), (30, "high", "HH"),
        (40, "low", "HL"), (50, "high", "LH"), (60, "low", "LL"),
        (70, "high", "EQ"), (80, "low", "EQ"),
    ]
    # HH/HL -> Aufwaertstrend ab Bar 40; LH/LL -> Abwaertstrend ab Bar 60;
    # EQ aendert die Richtung nicht (Hysterese).
    assert int(np.where(st["switch_up"])[0][0]) == 40
    assert int(np.where(st["switch_down"])[0][0]) == 60
    assert st["trend"][40] == 1 and st["trend"][59] == 1 and st["trend"][60] == -1
    assert st["trend"][80] == -1
    # Ex-post nutzt den tatsaechlichen Extrempunkt als Ereigniszeit (Lookahead).
    seg_list = [
        {"state": 1 if e["kind"] == "high" else -1, "kind": e["kind"],
         "extreme_idx": e["extreme_idx"], "extreme_price": e["price"],
         "confirm_idx": e["confirm_idx"], "start_idx": e["start_idx"],
         "end_idx": e["end_idx"], "confirmed": True}
        for e in events
    ]
    ctx2, segs2 = _fake_segments(events, seg_list)
    xp = classify_structure(c, h, l, causal=False, ctx=ctx2, segments=segs2)
    assert [e["event_idx"] for e in xp["events"]] == [e["extreme_idx"] for e in events]
    assert int(np.where(xp["switch_up"])[0][0]) == 38
    assert int(np.where(xp["switch_down"])[0][0]) == 58
    # Alte Fenster-Swing-Heuristik ist nicht mehr Teil des Moduls.
    assert not hasattr(ms, "detect_swings")
    assert not hasattr(ms, "DEFAULT_SWING_K")


# ---------------------------------------------------------------------------
# T48.03 SMA(38/80)-Richtung kausal, Cross-Zeitpunkte, Spread, Validierung
# ---------------------------------------------------------------------------
def test_t48_03_sma38_80_richtung_kausal_und_cross():
    n = 220
    close = 100.0 + 0.5 * np.arange(n)
    high, low = close + 0.5, close - 0.5
    ctx = sma_context(close, high, low)
    assert not ctx["valid_trend"][78] and ctx["valid_trend"][79]
    assert np.isnan(ctx["sma80"][78]) and np.isfinite(ctx["sma80"][79])
    assert ctx["trend"][120] == 1 and not ctx["above38"][120] is None
    assert np.isfinite(ctx["spread_pct"][120]) and np.isfinite(ctx["spread_atr"][120])
    assert ctx["spread_pct"][120] > 0.0
    # Kausalitaet: Aenderung von Bar t+1 aendert alle Features <= t nicht.
    t = 150
    c2, h2, l2 = close.copy(), high.copy(), low.copy()
    c2[t + 1:] = 10.0
    h2[t + 1:] = 11.0
    l2[t + 1:] = 9.0
    ctx2 = sma_context(c2, h2, l2)
    for key in ("sma5", "sma10", "sma38", "sma80", "valid_segment",
                "valid_trend", "segment_state", "cross_segment", "trend",
                "cross", "above38", "above80", "spread_pct", "spread_atr"):
        a = np.asarray(ctx[key])[:t + 1]
        b = np.asarray(ctx2[key])[:t + 1]
        assert np.array_equal(a, b, equal_nan=True), key
    # Cross-Zeitpunkte auf kleinem Fixture (Perioden 2/4/6/8).
    _, _, small_close = _seg_fixture()
    sm = sma_context(small_close, small_close + 1, small_close - 1, 2, 4, 6, 8)
    assert sm["trend"][12] == -1 and sm["cross"][12] == -1
    assert sm["trend"][16] == 1 and sm["cross"][16] == 1
    for fast, slow, tf, ts in ((10, 5, 38, 80), (5, 10, 80, 38),
                               (5, 10, 38, 38), (1, 10, 38, 80)):
        with pytest.raises(MarktstrukturConfigError):
            validate_sma_periods(fast, slow, tf, ts)
    with pytest.raises(MarktstrukturConfigError):
        validate_horizon(0)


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
    assert cm["n_agree"] == 5 and cm["n_disagree"] == 1
    assert cm["concordance_rate"] == pytest.approx(5 / 6)
    assert cm["disagreement_rate"] == pytest.approx(1 / 6)
    assert cm["joint_counts"] == {"up_up": 2, "up_down": 1,
                                  "down_up": 0, "down_down": 3}
    assert cm["structure_to_next_sma"]["up"]["mean"] == pytest.approx(2.0)
    assert cm["structure_to_next_sma"]["down"]["mean"] == pytest.approx(1.0)
    # Gegenrichtung: SMA-Cross -> naechstes gleichgerichtetes Strukturereignis
    # (nicht vorzeichenbehaftet). Mit fruehen Crosses t=0 (+1) und t=2 (-1):
    # up -> Struktur up t=1 = 1 Bar; down -> Struktur down t=4 = 2 Bars.
    cross2 = np.zeros(8, dtype=int)
    cross2[0] = 1
    cross2[2] = -1
    cm2 = concordance_metrics(struct, sma, structure_switch_up=up,
                              structure_switch_down=down, sma_cross=cross2)
    assert cm2["sma_to_next_structure"]["n"] == 2
    assert cm2["sma_to_next_structure"]["mean"] == pytest.approx(1.5)
    assert cm2["sma_to_next_structure"]["mean"] >= 0.0
    assert list(combined_direction(struct, sma)) == [0, 1, 1, 0, -1, -1, 0, -1]


# ---------------------------------------------------------------------------
# T48.05 Relevanzstatistik exakt (Treffer/Basis/Lift/PR-AUC, Tie-Gruppen)
# ---------------------------------------------------------------------------
def test_t48_05_relevanzstatistik_exakt():
    n = 8
    labels = np.zeros(n, dtype=int)
    labels[4] = 1
    labels[6] = -1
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
    assert r["n_bars_evaluated"] == 6 and r["n_bars_base"] == 2
    assert r["base_bull_hits"] == 0 and r["base_bear_hits"] == 1
    assert r["bull_base_rate"] == pytest.approx(0.0)
    assert r["bear_base_rate"] == pytest.approx(0.5)
    assert r["base_rate"] == pytest.approx(0.25)
    assert r["lift"] == pytest.approx(2.0)
    assert r["pr_auc"] == pytest.approx(0.3958333333333333)
    assert r["hit_rate_ci"]["low"] <= 0.5 <= r["hit_rate_ci"]["high"]
    # PR-AUC mit Tie-Gruppen: exakt und reihenfolgeunabhaengig.
    assert ms.average_precision_binary([1, 1, 0, 0], [4, 3, 2, 1]) == pytest.approx(1.0)
    assert ms.average_precision_binary([0, 0, 1, 1], [4, 3, 2, 1]) == pytest.approx(0.4166667, abs=1e-6)
    y_tie = np.array([1, 0, 1, 0], dtype=bool)
    s_tie = np.array([1.0, 1.0, 0.0, 0.0])
    assert ms.average_precision_binary(y_tie, s_tie) == pytest.approx(
        ms.average_precision_binary(y_tie[::-1], s_tie[::-1]))
    assert ms.average_precision_binary(y_tie, s_tie) == pytest.approx(0.5)
    agg = aggregate_relevance([r, r])
    assert agg["n_signals"] == 8 and agg["hits"] == 4
    assert agg["hit_rate"] == pytest.approx(0.5)
    assert agg["lift"] == pytest.approx(2.0)
    assert agg["pr_auc"] == pytest.approx(0.3958333333333333)
    # Aufwaerts/Abwaerts getrennt im Aggregat.
    assert agg["bull_hit_rate"] == pytest.approx(0.5)
    assert agg["bear_hit_rate"] == pytest.approx(0.5)
    assert agg["bull_base_rate"] == pytest.approx(0.0)
    assert agg["bear_base_rate"] == pytest.approx(0.5)
    assert agg["bull_lift"] is None
    assert agg["bear_lift"] == pytest.approx(1.0)
    assert agg["pr_auc_bull"] == pytest.approx(0.41666666666666663)
    assert agg["pr_auc_bear"] == pytest.approx(0.375)
    # Basis-Rohzaehler: 1/3 darf nicht auf 0 gerundet werden.
    r_round = dict(r)
    r_round.update({"n_bars_base": 3, "base_bull_hits": 1, "base_bear_hits": 0,
                    "bull_base_rate": 1 / 3, "bear_base_rate": 0.0,
                    "n_bull": 1, "n_bear": 0})
    assert aggregate_relevance([r_round])["bull_base_rate"] == pytest.approx(1 / 3)
    close = 100 + 5 * np.sin(np.arange(120) / 6.0)
    lab, ev = swing_labels(close + 1.0, close - 1.0, close)
    assert set(np.unique(lab)).issubset({-1, 0, 1}) and ev.any()
    ci = wilson_ci(5, 10)
    assert 0.0 <= ci["low"] < 0.5 < ci["high"] <= 1.0


# ---------------------------------------------------------------------------
# T48.06 Backtest-Mechanik exakt inkl. Mehrfach-Trade-Regression
# ---------------------------------------------------------------------------
def test_t48_06_backtest_netto_trades_maxdd_und_regression():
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
    assert res["trades"] == 1 and res["position_changes"] == 2
    assert res["trades_detail"][0]["exit_reason"] == "target_change"
    assert res["trades_detail"][0]["entry_idx"] == 0
    assert res["trades_detail"][0]["exit_idx"] == 3
    assert res["max_drawdown"] == pytest.approx(cost)
    res2 = run_backtest(high, low, close, target, atr=np.ones(n), config=cfg)
    assert res2["net_return"] == res["net_return"] and res2["trades"] == res["trades"]
    # Flip = Ausstieg + Einstieg (zwei Wechsel, vier Kostenereignisse).
    c_flat = np.full(5, 100.0)
    h_flat, l_flat = c_flat + 0.1, c_flat - 0.1
    tgt_flip = np.array([1, 1, -1, -1, 0], dtype=int)
    r_flip = run_backtest(h_flat, l_flat, c_flat, tgt_flip, atr=np.ones(5), config=cfg)
    assert r_flip["trades"] == 2 and r_flip["position_changes"] == 4
    assert r_flip["net_return"] == pytest.approx((1.0 - cost) ** 4 - 1.0)
    # ATR-Stop intrabar exakt zum Stop-Preis (ohne Kosten).
    low_stop = l_flat.copy()
    low_stop[1] = 95.0
    cfg_stop = BacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                              max_hold_bars=None, atr_stop_mult=2.0)
    r_stop = run_backtest(h_flat, low_stop, c_flat, np.ones(5, dtype=int),
                          atr=np.ones(5), config=cfg_stop)
    assert r_stop["trades_detail"][0]["exit_reason"] == "atr_stop"
    assert r_stop["trades_detail"][0]["exit_price"] == pytest.approx(98.0)
    assert r_stop["net_return"] == pytest.approx(-0.02)
    cfg_hold = BacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                              max_hold_bars=2, atr_stop_mult=0.0)
    r_hold = run_backtest(high, low, close, np.ones(n, dtype=int),
                          atr=np.ones(n), config=cfg_hold)
    assert r_hold["trades_detail"][0]["exit_reason"] == "max_hold"
    assert r_hold["trades_detail"][0]["exit_idx"] == 2
    # Regression Review: Mehrfach-Trade (Verlust vor Gewinn), trade_net je Trade.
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
    agg = aggregate_backtests([res, res])
    assert agg["n_series"] == 2 and agg["total_trades"] == 2
    assert agg["mean_net_return"] == pytest.approx(res["net_return"])


# ---------------------------------------------------------------------------
# T48.07 Leak-Test & Split-Guard (nur pools["val"])
# ---------------------------------------------------------------------------
def test_t48_07_kausalitaet_leaktest_und_split_guard():
    rng = np.random.default_rng(7)
    n = 360
    idx = np.arange(n)
    close = 100 + 4 * np.sin(idx / 15.0) + 1.5 * np.sin(idx / 5.0) + np.cumsum(rng.normal(0, 0.05, n))
    high, low = close + 0.8, close - 0.8
    t = 200
    c2, h2, l2 = close.copy(), high.copy(), low.copy()
    c2[t + 1:] = 5.0
    h2[t + 1:] = 6.0
    l2[t + 1:] = 4.0
    ctx_a = sma_context(close, high, low)
    ctx_b = sma_context(c2, h2, l2)
    for key in ("sma5", "sma10", "sma38", "sma80", "segment_state",
                "cross_segment", "trend", "cross", "spread_pct", "spread_atr"):
        assert np.array_equal(np.asarray(ctx_a[key])[:t + 1],
                              np.asarray(ctx_b[key])[:t + 1], equal_nan=True), key
    seg_a = detect_segments(close, high, low, ctx=ctx_a)
    seg_b = detect_segments(c2, h2, l2, ctx=ctx_b)
    ca = [e for e in seg_a["confirmed_extremes"] if e["confirm_idx"] <= t]
    cb = [e for e in seg_b["confirmed_extremes"] if e["confirm_idx"] <= t]
    assert ca == cb
    st_a = classify_structure(close, high, low, ctx=ctx_a, segments=seg_a)
    st_b = classify_structure(c2, h2, l2, ctx=ctx_b, segments=seg_b)
    assert np.array_equal(st_a["trend"][:t + 1], st_b["trend"][:t + 1])
    assert np.array_equal(st_a["switch_up"][:t + 1], st_b["switch_up"][:t + 1])
    assert np.array_equal(st_a["switch_down"][:t + 1], st_b["switch_down"][:t + 1])
    ea = [e for e in st_a["events"] if e["event_idx"] <= t]
    eb = [e for e in st_b["events"] if e["event_idx"] <= t]
    assert ea == eb
    comb_a = combined_direction(st_a["trend"], ctx_a["trend"])
    comb_b = combined_direction(st_b["trend"], ctx_b["trend"])
    assert np.array_equal(comb_a[:t + 1], comb_b[:t + 1])
    # Split-Guard: Test/OOT nie zur Auswahl; Auswahl liest nur pools["val"].
    with pytest.raises(ValueError):
        check_selection_split("test")
    with pytest.raises(ValueError):
        check_selection_split("oot")
    check_selection_split("val")
    check_selection_split("train")
    from a48_experiment import (
        SeriesData,
        evaluate_pool,
        select_candidate_on_validation,
    )
    m = 180
    idx2 = np.arange(m)
    c_small = 100 + 3 * np.sin(idx2 / 8.0) + 1.5 * np.sin(idx2 / 3.0)
    h_small, l_small = c_small + 0.5, c_small - 0.5
    ctx_s = sma_context(c_small, h_small, l_small)
    seg_s = detect_segments(c_small, h_small, l_small, ctx=ctx_s)
    atr_s = ms.atr_wilder(h_small, l_small, c_small, 14)
    sdata = SeriesData(
        ticker="TEST", timeframe="5Min", t_ns=idx2, high=h_small,
        low=l_small, close=c_small, sma=ctx_s, segments=seg_s, atr=atr_s)
    series_small = {("TEST", "5Min"): sdata}
    pools_val_only = {"val": [(sdata, 0, m)]}
    sel_small, logs_small = select_candidate_on_validation(
        series_small, pools_val_only,
        exit_grid=({"max_hold_bars": None, "atr_stop_mult": 0.0},))
    assert sel_small["selection_split"] == "val"
    assert logs_small and logs_small[0]["max_hold_bars"] is None
    # ATR wird aus der Gesamtserie (s.atr) in den Split durchgereicht:
    # sehr kleines ATR -> Stop greift mehrfach, waehrend neu berechnetes ATR
    # (~0,2 aus high-low) nie treffen wuerde.
    n_a = 10
    c_a = np.full(n_a, 100.0)
    h_a, l_a = c_a + 0.1, c_a - 0.1
    ctx_a = sma_context(c_a, h_a, l_a, 2, 4, 6, 8)
    seg_a = detect_segments(c_a, h_a, l_a, 2, 4, 6, 8, ctx=ctx_a)
    s_atr = SeriesData(
        ticker="ATR", timeframe="5Min", t_ns=np.arange(n_a), high=h_a,
        low=l_a, close=c_a, sma=ctx_a, segments=seg_a,
        atr=np.full(n_a, 0.01))
    cfg_atr = BacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                             max_hold_bars=None, atr_stop_mult=2.0)
    res_atr = evaluate_pool(
        [(s_atr, 0, n_a)], {("ATR", "5Min"): np.ones(n_a, dtype=int)}, cfg_atr)
    assert res_atr["total_trades"] > 1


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
