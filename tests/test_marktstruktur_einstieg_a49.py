"""T49.01-T49.08: A49 Marktstruktur als Einstiegsbestaetigung im Trend."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a49_marktstruktur_einstieg006"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import einstieg as eg  # noqa: E402
from einstieg import (  # noqa: E402
    BacktestConfig,
    EntryBacktestConfig,
    MarktstrukturConfigError,
    aggregate_backtests,
    aggregate_relevance,
    atr_wilder,
    classify_structure,
    combined_direction,
    detect_segments,
    evaluate_relevance,
    htf_change_events,
    map_htf_trend,
    run_backtest,
    run_entry_backtest,
    shift_array,
    shuffle_array,
    sma_context,
    structure_entry_signals,
    swing_labels,
    validate_horizon,
    validate_sma_periods,
    wilson_ci,
)
import a49_experiment as ex  # noqa: E402
from a49_experiment import (  # noqa: E402
    DEFAULT_EXIT_GRID,
    SeriesData,
    build_series,
    check_selection_split,
    judge_hypothesis,
    select_exit_on_validation,
    summarize_negative_control,
)


def _seg_fixture():
    close = np.array([10, 10, 10, 10, 11, 12, 13, 14, 13, 12,
                      11, 10, 11, 12, 13, 14, 15, 14, 13, 12], dtype=float)
    return close + 1.0, close - 1.0, close


# ---------------------------------------------------------------------------
# T49.01 SMA5/SMA10-Segmente & Struktur kausal
# ---------------------------------------------------------------------------
def test_t49_01_segmente_struktur_kausalitaet_eq():
    high, low, close = _seg_fixture()
    ctx = sma_context(close, high, low, 2, 4, 6, 8)
    assert list(np.where(ctx["cross_segment"] != 0)[0]) == [9, 13, 18]
    segs = detect_segments(close, high, low, 2, 4, 6, 8, ctx=ctx)
    assert len(segs["segments"]) == 3
    s1 = segs["segments"][0]
    assert (s1["kind"], s1["confirm_idx"]) == ("high", 9)
    assert s1["extreme_price"] == pytest.approx(float(np.max(high[4:9])))
    # Kausal: Aenderung nach Bestaetigungsbar aendert bestaetigtes Extrem nicht.
    h2, l2, c2 = high.copy(), low.copy(), close.copy()
    c2[10:] = 3.0
    h2[10:] = 4.0
    l2[10:] = 2.0
    segs2 = detect_segments(c2, h2, l2, 2, 4, 6, 8)
    assert segs2["confirmed_extremes"][0] == segs["confirmed_extremes"][0]
    # Struktur HH/HL/LH/LL/EQ aus synthetischen Ereignissen.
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
    fake_ctx = {"params": {"sma5": 5, "sma10": 10, "sma38": 38, "sma80": 80}}
    segs_fake = {"confirmed_extremes": events, "segments": [], "current": None, "ctx": fake_ctx}
    st = classify_structure(c, h, l, ctx=fake_ctx, segments=segs_fake, causal=True)
    labels = [(e["event_idx"], e["kind"], e["label"]) for e in st["events"]]
    assert labels == [
        (10, "high", "H0"), (20, "low", "L0"), (30, "high", "HH"),
        (40, "low", "HL"), (50, "high", "LH"), (60, "low", "LL"),
        (70, "high", "EQ"), (80, "low", "EQ"),
    ]
    assert st["trend"][40] == 1 and st["trend"][60] == -1 and st["trend"][80] == -1
    # EQ-Grenzfall (Toleranz 1e-12) + Segmentlaenge 1.
    assert eg._price_cmp(100.0, 100.0) == 0
    assert eg._price_cmp(100.0 + 1e-13, 100.0) == 0
    assert eg._price_cmp(100.0 + 1e-6, 100.0) == 1
    c_one = np.array([10, 10, 10, 10, 23, 5, 6, 24, 23, 10, 7, 11], dtype=float)
    segs_one = detect_segments(c_one, c_one + 1, c_one - 1, 2, 4, 6, 8)
    seg_one = [s for s in segs_one["segments"] if s["start_idx"] == 6]
    assert len(seg_one) == 1 and seg_one[0]["confirm_idx"] == 7
    assert seg_one[0]["extreme_price"] == pytest.approx(5.0)
    assert validate_sma_periods(5, 10, 38, 80) == (5, 10, 38, 80)
    for bad in ((10, 5, 38, 80), (5, 10, 38, 38), (1, 10, 38, 80)):
        with pytest.raises(MarktstrukturConfigError):
            validate_sma_periods(*bad)
    with pytest.raises(MarktstrukturConfigError):
        validate_horizon(0)


# ---------------------------------------------------------------------------
# T49.02 HTF-Mapping kausal, Leak-Test, Luecken
# ---------------------------------------------------------------------------
def test_t49_02_htf_mapping_abgeschlossene_bars_leak_luecken():
    # 1Hour-Bars starten 10:00, 11:00, 12:00; 15Min-Bars starten 11:00..12:45.
    hour = 3600 * 10**9
    m15 = 900 * 10**9
    t0 = 10 * hour
    htf_t = np.array([t0, t0 + hour, t0 + 2 * hour], dtype="int64")
    htf_trend = np.array([1, -1, 1], dtype=np.int8)
    ltf_t = np.array([t0 + hour, t0 + hour + m15, t0 + hour + 2 * m15,
                      t0 + hour + 3 * m15, t0 + 2 * hour,
                      t0 + 3 * hour], dtype="int64")
    mp = map_htf_trend(ltf_t, "15Min", htf_t, htf_trend, htf_valid=np.ones(3, dtype=bool))
    # LTF-Close 11:15/11:30/11:45/12:00: 10:00-Bar (endet 11:00) ist bis
    # 11:45 die letzte abgeschlossene; der 11:00-Bar endet exakt 12:00 und darf
    # fuer LTF-Bars ab Close 12:00 gelten (Bar-Start 11:45 -> Close 12:00),
    # der 12:00-Bar (Trend +1, Ende 13:00) erst ab LTF-Close 13:15 (Start 13:00).
    assert list(mp["trend"]) == [1, 1, 1, -1, -1, 1]
    assert list(mp["htf_index"]) == [0, 0, 0, 1, 1, 2]
    # Luecke: fehlender HTF-Bar -> letzter abgeschlossener Zustand bleibt.
    htf_t_gap = np.array([t0, t0 + 3 * hour], dtype="int64")
    htf_tr_gap = np.array([1, -1], dtype=np.int8)
    lt_gap = np.array([t0 + hour, t0 + 2 * hour, t0 + 3 * hour + m15,
                       t0 + 4 * hour], dtype="int64")
    mp_gap = map_htf_trend(lt_gap, "15Min", htf_t_gap, htf_tr_gap)
    assert list(mp_gap["trend"]) == [1, 1, 1, -1]
    # Vor dem ersten abgeschlossenen HTF-Bar -> 0.
    mp_before = map_htf_trend(np.array([t0], dtype="int64"), "15Min", htf_t, htf_trend)
    assert mp_before["trend"][0] == 0 and not mp_before["has_completed_bar"][0]
    # Leak-Test: Aenderung eines spaeteren HTF-Bars (Start 12:00, Trend 1) aendert
    # Signale bei LTF-Bars mit Close <= 12:15 (Index <= 4) nicht.
    htf_alt = htf_trend.copy()
    htf_alt[2] = -1
    mp_alt = map_htf_trend(ltf_t, "15Min", htf_t, htf_alt)
    assert np.array_equal(mp["trend"][:5], mp_alt["trend"][:5])
    # HTF-Wechsel-Ereignis nur zwischen +1 und -1, nicht aus 0.
    assert list(htf_change_events([0, 1, 1, -1, -1, 1])) == [False, False, False, True, False, True]
    # 5Min-Mapping analog (Close 11:05 -> 10:00-Bar endet 11:00 -> 1).
    t5 = np.array([t0 + hour, t0 + hour + 300 * 10**9], dtype="int64")
    mp5 = map_htf_trend(t5, "5Min", htf_t, htf_trend)
    assert list(mp5["trend"]) == [1, 1]
    with pytest.raises(MarktstrukturConfigError):
        map_htf_trend(ltf_t, "2Sec", htf_t, htf_trend)


# ---------------------------------------------------------------------------
# T49.03 Einstiegsregel: Long/Short, kein Einstieg gegen Trend/ohne Gegenwechsel
# ---------------------------------------------------------------------------
def test_t49_03_einstiegsregel_und_grenzfaelle():
    n = 12
    # t=0..1 bearish (-1), t=2..5 bullish (+1, switch_up t=2), t=6..9 bearish
    # (-1, switch_down t=6), t=10..11 bullish (+1, switch_up t=10).
    trend = np.array([-1, -1, 1, 1, 1, 1, -1, -1, -1, -1, 1, 1], dtype=int)
    su = np.zeros(n, dtype=bool)
    sd = np.zeros(n, dtype=bool)
    su[2] = True
    sd[6] = True
    su[10] = True
    struct = {"trend": trend, "switch_up": su, "switch_down": sd}
    htf_up = np.ones(n, dtype=int)
    sig_up = structure_entry_signals(struct, htf_up)
    assert list(np.where(sig_up["entry_long"])[0]) == [2, 10]
    assert not sig_up["entry_short"].any()
    htf_down = -np.ones(n, dtype=int)
    sig_down = structure_entry_signals(struct, htf_down)
    assert list(np.where(sig_down["entry_short"])[0]) == [6]
    assert not sig_down["entry_long"].any()
    # Kein Einstieg gegen HTF-Trend: htf up -> switch_down t=6 kein Long; htf
    # down -> switch_up kein Short.
    htf_zero = np.zeros(n, dtype=int)
    assert not structure_entry_signals(struct, htf_zero)["entry_long"].any()
    # Initiale Struktur (prev 0) ist kein Einstieg, selbst wenn switch_up feuert.
    struct_init = {"trend": np.array([0, 1, 1, 1], dtype=int),
                   "switch_up": np.array([False, True, False, False]),
                   "switch_down": np.zeros(4, dtype=bool)}
    assert not structure_entry_signals(
        struct_init, np.ones(4, dtype=int))["entry_long"].any()
    # HTF-Cross auf derselben Bar: wenn gemappter HTF-Trend am Signalbar bereits
    # up ist, darf der Einstieg erfolgen (erst nach abgeschlossenem HTF-Bar).
    htf_same = np.array([0, 0, 1, 1, 1, 1, -1, -1, -1, -1, 1, 1], dtype=int)
    assert list(np.where(structure_entry_signals(struct, htf_same)["entry_long"])[0]) == [2, 10]
    with pytest.raises(MarktstrukturConfigError):
        structure_entry_signals(struct, np.ones(3, dtype=int))


# ---------------------------------------------------------------------------
# T49.04 Exit-Varianten & Auswahl nur Validation
# ---------------------------------------------------------------------------
def test_t49_04_exit_varianten_und_validation_auswahl():
    # Gitter: 2*2*2*2 = 16 definierte Kombinationen.
    assert len(DEFAULT_EXIT_GRID) == 16
    assert all(set(x) == {"exit_structure_opposite", "exit_htf_change",
                          "max_hold_bars", "atr_stop_mult"} for x in DEFAULT_EXIT_GRID)
    # Exit-Gruende exakt pruefen (flache Preise, eine Position).
    n = 8
    close = np.full(n, 100.0)
    high, low = close + 0.2, close - 0.2
    el = np.zeros(n, dtype=bool)
    el[0] = True
    es = np.zeros(n, dtype=bool)
    su = np.zeros(n, dtype=bool)
    sd = np.zeros(n, dtype=bool)
    htf = np.ones(n, dtype=int)
    base = dict(entry_long=el, entry_short=es, structure_switch_up=su,
                structure_switch_down=sd, htf_trend=htf, atr=np.ones(n),
                include_trades=True)
    # 1) Exit beim entgegengesetzten LTF-Strukturwechsel.
    sd1 = sd.copy()
    sd1[2] = True
    cfg = EntryBacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                              max_hold_bars=None, atr_stop_mult=0.0,
                              exit_structure_opposite=True, exit_htf_change=False)
    r1 = run_entry_backtest(high, low, close, config=cfg,
                            structure_switch_down=sd1, **{k: v for k, v in base.items()
                                                         if k not in ("structure_switch_down",)})
    assert r1["trades_detail"][0]["exit_reason"] == "structure_opposite"
    assert r1["trades_detail"][0]["exit_idx"] == 2
    # 2) Exit beim HTF-Trendwechsel.
    htf2 = htf.copy()
    htf2[3:] = -1
    cfg2 = EntryBacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                               max_hold_bars=None, atr_stop_mult=0.0,
                               exit_structure_opposite=False, exit_htf_change=True)
    r2 = run_entry_backtest(high, low, close, config=cfg2, htf_trend=htf2,
                            **{k: v for k, v in base.items() if k != "htf_trend"})
    assert r2["trades_detail"][0]["exit_reason"] == "htf_change"
    assert r2["trades_detail"][0]["exit_idx"] == 3
    # 3) ATR-Stop intrabar exakt zum Stop-Preis.
    low_stop = low.copy()
    low_stop[1] = 95.0
    cfg3 = EntryBacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                               max_hold_bars=None, atr_stop_mult=2.0,
                               exit_structure_opposite=False, exit_htf_change=False)
    r3 = run_entry_backtest(high, low_stop, close, config=cfg3, **base)
    assert r3["trades_detail"][0]["exit_reason"] == "atr_stop"
    assert r3["trades_detail"][0]["exit_price"] == pytest.approx(98.0)
    # 4) Max-Haltedauer.
    cfg4 = EntryBacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                               max_hold_bars=2, atr_stop_mult=0.0,
                               exit_structure_opposite=False, exit_htf_change=False)
    r4 = run_entry_backtest(high, low, close, config=cfg4, **base)
    assert r4["trades_detail"][0]["exit_reason"] == "max_hold"
    assert r4["trades_detail"][0]["exit_idx"] == 2
    # 5) Kombination: Struktur-Exit zuerst, wenn beide aktiv und gleichzeitig.
    cfg5 = EntryBacktestConfig(cost_bps=0.0, slippage_bps=0.0,
                               max_hold_bars=None, atr_stop_mult=0.0,
                               exit_structure_opposite=True, exit_htf_change=True)
    htf3 = htf.copy()
    htf3[2:] = -1
    sd2 = sd.copy()
    sd2[2] = True
    r5 = run_entry_backtest(
        high, low, close, config=cfg5,
        **{**base, "structure_switch_down": sd2, "htf_trend": htf3})
    assert r5["trades_detail"][0]["exit_reason"] == "structure_opposite"
    # Auswahl nur auf Validation: Split-Guard.
    with pytest.raises(ValueError):
        check_selection_split("test")
    with pytest.raises(ValueError):
        check_selection_split("oot")
    # Kleine Serie, nur val-Pool vorhanden -> Auswahl liest ausschliesslich val.
    m = 160
    idx = np.arange(m)
    c_s = 100 + 3 * np.sin(idx / 8.0) + 1.5 * np.sin(idx / 3.0)
    h_s, l_s = c_s + 0.5, c_s - 0.5
    t_ns = idx * 300 * 10**9
    ctx = sma_context(c_s, h_s, l_s)
    segs = detect_segments(c_s, h_s, l_s, ctx=ctx)
    atr = atr_wilder(h_s, l_s, c_s, 14)
    sdata = SeriesData("TEST", "5Min", t_ns, h_s, l_s, c_s, ctx, segs, atr,
                       htf_mapping={"trend": ctx["trend"]})
    smap = {("TEST", "5Min"): sdata}
    pools_val_only = {"val": [(sdata, 0, m)]}
    grid = ({"exit_structure_opposite": True, "exit_htf_change": False,
             "max_hold_bars": None, "atr_stop_mult": 0.0},
            {"exit_structure_opposite": True, "exit_htf_change": False,
             "max_hold_bars": 20, "atr_stop_mult": 0.0})
    sel, logs = select_exit_on_validation(smap, pools_val_only, exit_grid=grid)
    assert sel["selection_split"] == "val"
    assert len(logs) == 2 and "selection_split" not in logs[0]


# ---------------------------------------------------------------------------
# T49.05 Backtest-Mechanik, Kosten, Mehrfach-Trade-Regression
# ---------------------------------------------------------------------------
def test_t49_05_backtest_mechanik_und_mehrfach_trades():
    n = 8
    close = np.array([100.0, 100.0, 95.0, 95.0, 100.0, 100.0, 110.0, 110.0])
    high, low = close + 0.1, close - 0.1
    el = np.zeros(n, dtype=bool)
    es = np.zeros(n, dtype=bool)
    el[0] = True
    el[4] = True
    su = np.zeros(n, dtype=bool)
    sd = np.zeros(n, dtype=bool)
    sd[2] = True
    sd[6] = True
    htf = np.ones(n, dtype=int)
    cfg = EntryBacktestConfig(cost_bps=5.0, slippage_bps=1.0,
                              max_hold_bars=None, atr_stop_mult=0.0,
                              exit_structure_opposite=True, exit_htf_change=False)
    r = run_entry_backtest(high, low, close, el, es, su, sd, htf,
                           atr=np.ones(n), config=cfg)
    cst = (5.0 + 1.0) / 10_000.0
    exp_loss = (1.0 - cst) * 0.95 * (1.0 - cst) - 1.0
    exp_gain = (1.0 - cst) * 1.10 * (1.0 - cst) - 1.0
    assert r["trades"] == 2 and r["position_changes"] == 4
    assert r["trades_detail"][0]["net_return"] == pytest.approx(exp_loss)
    assert r["trades_detail"][1]["net_return"] == pytest.approx(exp_gain)
    assert r["hit_rate"] == pytest.approx(0.5)
    assert r["profit_factor"] == pytest.approx(exp_gain / abs(exp_loss))
    assert r["avg_trade_return"] == pytest.approx((exp_loss + exp_gain) / 2.0)
    assert r["net_return"] == pytest.approx((1.0 + exp_loss) * (1.0 + exp_gain) - 1.0)
    # Max DD wird aus der Equity-Kurve berechnet (nicht negativ).
    assert 0.0 <= r["max_drawdown"] <= 1.0
    # Determinismus.
    r2 = run_entry_backtest(high, low, close, el, es, su, sd, htf,
                            atr=np.ones(n), config=cfg)
    assert r2["net_return"] == r["net_return"] and r2["trades"] == r["trades"]
    # Flip Long -> Short an einem Bar: zwei Trades, vier Positionswechsel,
    # vier Kostenereignisse.
    c_flat = np.full(5, 100.0)
    h_f, l_f = c_flat + 0.1, c_flat - 0.1
    el2 = np.zeros(5, dtype=bool)
    es2 = np.zeros(5, dtype=bool)
    el2[0] = True
    es2[2] = True
    su2 = np.zeros(5, dtype=bool)
    sd2 = np.zeros(5, dtype=bool)
    sd2[2] = True
    r_flip = run_entry_backtest(h_f, l_f, c_flat, el2, es2, su2, sd2,
                                np.ones(5, dtype=int), atr=np.ones(5), config=cfg)
    assert r_flip["trades"] == 2 and r_flip["position_changes"] == 4
    assert r_flip["net_return"] == pytest.approx((1.0 - cst) ** 4 - 1.0)
    # Entry/Exit am Close der Signalbar (Index 0 Entry, Index 2 Exit).
    assert r["trades_detail"][0]["entry_idx"] == 0
    assert r["trades_detail"][0]["exit_idx"] == 2
    # Doppeltes Long+Short-Signal ist ungueltig.
    bad = el.copy()
    bad[0] = True
    es_bad = np.zeros(n, dtype=bool)
    es_bad[0] = True
    with pytest.raises(MarktstrukturConfigError):
        run_entry_backtest(high, low, close, bad, es_bad, su, sd, htf,
                           atr=np.ones(n), config=cfg)


# ---------------------------------------------------------------------------
# T49.06 Relevanz/Statistik tie-invariant, bull/baer getrennt
# ---------------------------------------------------------------------------
def test_t49_06_relevanzstatistik_und_ties():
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
    assert r["n_signals"] == 4 and r["n_bull"] == 2 and r["n_bear"] == 2
    assert r["hits"] == 2 and r["hit_rate"] == pytest.approx(0.5)
    assert r["n_bars_evaluated"] == 6 and r["n_bars_base"] == 2
    assert r["lift"] == pytest.approx(2.0)
    assert r["pr_auc"] == pytest.approx(0.3958333333333333)
    assert r["hit_rate_ci"]["low"] <= 0.5 <= r["hit_rate_ci"]["high"]
    assert eg.average_precision_binary([1, 1, 0, 0], [4, 3, 2, 1]) == pytest.approx(1.0)
    y_tie = np.array([1, 0, 1, 0], dtype=bool)
    s_tie = np.array([1.0, 1.0, 0.0, 0.0])
    assert eg.average_precision_binary(y_tie, s_tie) == pytest.approx(
        eg.average_precision_binary(y_tie[::-1], s_tie[::-1]))
    agg = aggregate_relevance([r, r])
    assert agg["n_signals"] == 8 and agg["hits"] == 4
    assert agg["lift"] == pytest.approx(2.0)
    assert agg["bull_hit_rate"] == pytest.approx(0.5)
    assert agg["bear_hit_rate"] == pytest.approx(0.5)
    assert agg["bull_lift"] is None and agg["bear_lift"] == pytest.approx(1.0)
    close = 100 + 5 * np.sin(np.arange(120) / 6.0)
    lab, ev = swing_labels(close + 1.0, close - 1.0, close)
    assert set(np.unique(lab)).issubset({-1, 0, 1}) and ev.any()
    ci = wilson_ci(5, 10)
    assert 0.0 <= ci["low"] < 0.5 < ci["high"] <= 1.0


# ---------------------------------------------------------------------------
# T49.07 Leak-Test & Split-Disziplin (HTF + LTF)
# ---------------------------------------------------------------------------
def test_t49_07_leaktest_htf_und_ltf_und_split_guard():
    rng = np.random.default_rng(11)
    n = 420
    idx = np.arange(n)
    # LTF 5Min (Stundenbruchteile) und HTF 1Hour mit 60*12? Einfach 5Min-Schritte
    # fuer LTF und 1Hour = 12 LTF-Bars.
    c = 100 + 4 * np.sin(idx / 18.0) + 1.5 * np.sin(idx / 6.0) + np.cumsum(rng.normal(0, 0.05, n))
    h, l = c + 0.7, c - 0.7
    t5 = 1_700_000_000_000_000_000 + idx * 300 * 10**9
    htf_idx = np.arange(0, n, 12)
    # HTF-Trend kuenstlich mit spaeter Aenderung.
    htf_close = c[htf_idx].copy()
    htf_h, htf_l = htf_close + 1.0, htf_close - 1.0
    htf_a = sma_context(htf_close, htf_h, htf_l, 2, 4, 6, 8)
    mp_a = map_htf_trend(t5, "5Min", t5[htf_idx], htf_a["trend"],
                         htf_a["valid_trend"], "1Hour")
    ctx_a = sma_context(c, h, l)
    seg_a = detect_segments(c, h, l, ctx=ctx_a)
    st_a = classify_structure(c, h, l, ctx=ctx_a, segments=seg_a)
    ent_a = structure_entry_signals(st_a, mp_a["trend"])
    t = 300
    # Aenderung der HTF-Daten nach t (Index > t entspricht spaeteren HTF-Bars)
    # und der LTF-Daten nach t aendert Signale <= t nicht.
    htf_close2 = htf_close.copy()
    htf_close2[(htf_idx > t)] = 1.0
    htf_h2 = htf_h.copy()
    htf_h2[(htf_idx > t)] = 2.0
    htf_l2 = htf_l.copy()
    htf_l2[(htf_idx > t)] = 0.5
    htf_b = sma_context(htf_close2, htf_h2, htf_l2, 2, 4, 6, 8)
    mp_b = map_htf_trend(t5, "5Min", t5[htf_idx], htf_b["trend"],
                         htf_b["valid_trend"], "1Hour")
    c2, h2, l2 = c.copy(), h.copy(), l.copy()
    c2[t + 1:] = 5.0
    h2[t + 1:] = 6.0
    l2[t + 1:] = 4.0
    ctx_b = sma_context(c2, h2, l2)
    seg_b = detect_segments(c2, h2, l2, ctx=ctx_b)
    st_b = classify_structure(c2, h2, l2, ctx=ctx_b, segments=seg_b)
    mp_c = map_htf_trend(t5, "5Min", t5[htf_idx], htf_a["trend"],
                         htf_a["valid_trend"], "1Hour")
    ent_b = structure_entry_signals(st_b, mp_c["trend"])
    assert np.array_equal(mp_a["trend"][:t + 1], mp_b["trend"][:t + 1])
    assert np.array_equal(ent_a["entry_long"][:t + 1], ent_b["entry_long"][:t + 1])
    assert np.array_equal(ent_a["entry_short"][:t + 1], ent_b["entry_short"][:t + 1])
    # Split-Guard: Test/OOT nie zur Auswahl.
    with pytest.raises(ValueError):
        check_selection_split("test")
    with pytest.raises(ValueError):
        check_selection_split("oot")
    check_selection_split("val")
    check_selection_split("train")


# ---------------------------------------------------------------------------
# T49.08 Negativkontrolle deterministisch, Summary-Regel
# ---------------------------------------------------------------------------
def test_t49_08_negativkontrolle_shuffle_shift_summary():
    arr = np.array([1, 2, 3, 4, 0, -1, -1, 0], dtype=int)
    s1 = shuffle_array(arr, 42)
    s2 = shuffle_array(arr, 42)
    assert np.array_equal(s1, s2) and sorted(s1.tolist()) == sorted(arr.tolist())
    assert list(shift_array(arr, 2, fill=0))[:3] == [0, 0, 1]
    assert list(shift_array(arr, -2, fill=0))[:3] == [3, 4, 0]
    base = {"mean_net_return": 0.0}
    clean = {"mean_net_return": 0.01}
    controls_good = {
        "htf_shuffled": {"mean_net_return": 0.002},
        "htf_shifted": {"mean_net_return": 0.001},
        "structure_shuffled": {"mean_net_return": 0.002},
        "structure_shifted": {"mean_net_return": 0.001},
    }
    good = summarize_negative_control(clean, controls_good, base)
    assert good["ok"] is True
    controls_bad = {
        "htf_shuffled": {"mean_net_return": 0.02},
        "htf_shifted": {"mean_net_return": 0.02},
        "structure_shuffled": {"mean_net_return": 0.001},
        "structure_shifted": {"mean_net_return": 0.001},
    }
    bad = summarize_negative_control(clean, controls_bad, base)
    assert bad["ok"] is False
    assert bad["htf_systematic_advantage"] is True
    assert bad["structure_systematic_advantage"] is False
    one = summarize_negative_control(
        clean,
        {**controls_good, "htf_shuffled": {"mean_net_return": 0.05},
         "htf_shifted": {"mean_net_return": -0.01}},
        base)
    assert one["ok"] is True
    # Kleine Fixture fuer evaluate_negative_controls (Kontrolle laeuft deterministisch).
    m = 120
    idx = np.arange(m)
    c_s = 100 + 3 * np.sin(idx / 6.0)
    h_s, l_s = c_s + 0.5, c_s - 0.5
    t_ns = idx * 300 * 10**9
    ctx = sma_context(c_s, h_s, l_s, 2, 4, 6, 8)
    segs = detect_segments(c_s, h_s, l_s, 2, 4, 6, 8, ctx=ctx)
    atr = atr_wilder(h_s, l_s, c_s, 14)
    sdata = SeriesData("TEST", "5Min", t_ns, h_s, l_s, c_s, ctx, segs, atr,
                       htf_mapping={"trend": ctx["trend"]})
    smap = {("TEST", "5Min"): sdata}
    pools = {"train": [(sdata, 0, m)], "val": [(sdata, 0, m)],
             "test": [(sdata, 0, m)], "oot": [(sdata, 0, m)]}
    cfg = EntryBacktestConfig(cost_bps=5.0, slippage_bps=1.0,
                              exit_structure_opposite=True, exit_htf_change=False)
    neg = ex.evaluate_negative_controls(smap, pools, cfg, seeds=(42,), shift_bars=5)
    assert set(neg["controls"]) == {"htf_shuffled", "htf_shifted",
                                    "structure_shuffled", "structure_shifted"}
    assert all(s in neg["clean_mtf_confirm"] for s in ex.SPLIT_NAMES)
    # Per-Seed-Details der geshuffelten Kontrollen (AK je Split und Seed).
    assert set(neg["seed_details"]) == {"htf_shuffled", "structure_shuffled"}
    assert list(neg["seed_details"]["htf_shuffled"]) == list(ex.SPLIT_NAMES)
    row = neg["seed_details"]["htf_shuffled"]["val"][0]
    assert row["seed"] == 42
    assert "mean_net_return" in row and "mean_trades" in row
    # Delta control - clean in der Summary.
    sm = ex.summarize_negative_control(
        {"mean_net_return": 0.01},
        {"htf_shuffled": {"mean_net_return": 0.002},
         "htf_shifted": {"mean_net_return": 0.001},
         "structure_shuffled": {"mean_net_return": 0.0},
         "structure_shifted": {"mean_net_return": -0.01}},
        {"mean_net_return": 0.0})
    assert sm["htf_shuffled_delta_vs_clean"] == pytest.approx(-0.008)
    assert sm["structure_shifted_delta_vs_clean"] == pytest.approx(-0.02)
    assert "delta_definition" in sm
    # Leerer Pool: vollstaendiges Schema inkl. profit_factor/mean_profit_factor.
    empty = aggregate_backtests([])
    assert empty["n_series"] == 0
    assert "profit_factor" in empty and "mean_profit_factor" in empty
    # Relevanz-Schnitt nutzt eval_mask konsistent (nicht evaluierte Signale
    # zaehlen weder in n_signals noch in der PR-AUC).
    labels2 = np.zeros(6, dtype=int)
    labels2[3] = 1
    sig2 = np.zeros(6, dtype=int)
    sig2[0] = 1
    sig2[2] = 1
    ev2 = np.array([False, True, True, True, True, True])
    r2 = evaluate_relevance(sig2, labels2, ev2, horizon=2)
    assert r2["n_signals"] == 1 and r2["n_bull"] == 1
