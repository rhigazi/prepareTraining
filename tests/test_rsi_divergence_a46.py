"""T46.01-T46.03, T46.13: A46 Parameterraum, Kausalitaet, SMA-Cross-Abstaende."""
from __future__ import annotations

import numpy as np
import pytest

from rsi_divergence import (
    DivergenceConfig,
    DivergenceConfigError,
    analyze_sma_cross_distances,
    detect_divergences,
    sma_crosses,
    validate_a46_params,
)


def _a46_series():
    n = 800
    rng = np.random.default_rng(0)
    idx = np.arange(n)
    close = (100 + 6 * np.sin(2 * np.pi * idx / 90)
             + 2 * np.sin(2 * np.pi * idx / 17)
             + np.cumsum(rng.normal(0, 0.25, n)))
    return close + 0.8, close - 0.8, close


def _cfg(lookback=10, rsi_period=14):
    return validate_a46_params({
        "rsi_period": rsi_period, "lookback": lookback, "min_gap": 5,
        "mode": "regular", "tolerance": 1.0, "price_tolerance_atr": 0.0,
        "atr_period": 14, "sma_fast": 38, "sma_slow": 80,
    })


# ---------------------------------------------------------------------------
# T46.01 lookback-Plumbing
# ---------------------------------------------------------------------------
def test_t46_01_lookback_10_bis_100_akzeptiert_und_wirkt():
    high, low, close = _a46_series()
    signals = {}
    for lb in range(10, 101, 10):
        cfg = _cfg(lookback=lb)
        assert cfg.lookback == lb
        res = detect_divergences(high, low, close, cfg)
        assert len(res.signals) == len(close)
        signals[lb] = res.signals
    assert not np.array_equal(signals[10], signals[100])
    # Mindestens zwei Lookbacks erzeugen unterschiedliche Signale.
    assert len({v.tobytes() for v in signals.values()}) >= 2


def test_t46_01_lookback_ungueltig_abgelehnt():
    bad = [9, 0, -1, 101, 150, 10.5, "10", True, None]
    for lb in bad:
        with pytest.raises(DivergenceConfigError):
            _cfg(lookback=lb)


# ---------------------------------------------------------------------------
# T46.02 rsi_period variabel
# ---------------------------------------------------------------------------
def test_t46_02_rsi_period_14_21_x_liefert_unterschiedliche_signale():
    high, low, close = _a46_series()
    r14 = detect_divergences(high, low, close, _cfg(rsi_period=14))
    r21 = detect_divergences(high, low, close, _cfg(rsi_period=21))
    r7 = detect_divergences(high, low, close, _cfg(rsi_period=7))
    assert int((r14.signals != 0).sum()) >= 1
    assert int((r21.signals != 0).sum()) >= 1
    assert not np.array_equal(r14.rsi, r21.rsi)
    assert not np.array_equal(r14.signals, r21.signals)
    assert not np.array_equal(r7.signals, r14.signals)
    assert not np.array_equal(r7.rsi, r14.rsi)


def test_t46_02_rsi_period_ungueltig_abgelehnt():
    for period in (0, 1, -5, 201, 14.0, "14", True, None):
        with pytest.raises(DivergenceConfigError):
            _cfg(rsi_period=period)


# ---------------------------------------------------------------------------
# T46.03 Kausalitaet / Leak-Test ueber Parameterraum
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("lookback", [10, 100])
@pytest.mark.parametrize("rsi_period", [14, 21])
def test_t46_03_aenderung_der_zukunft_aendert_kein_signal_davor(lookback, rsi_period):
    high, low, close = _a46_series()
    cfg = _cfg(lookback=lookback, rsi_period=rsi_period)
    base = detect_divergences(high, low, close, cfg)
    cut = 500
    h2, l2, c2 = high.copy(), low.copy(), close.copy()
    h2[cut + 1:] = 250.0
    l2[cut + 1:] = 1.0
    c2[cut + 1:] = 240.0
    changed = detect_divergences(h2, l2, c2, cfg)
    assert np.array_equal(base.signals[:cut + 1], changed.signals[:cut + 1])
    assert np.array_equal(base.strength[:cut + 1], changed.strength[:cut + 1])
    # Einzelne Bar t+1 darf Feature/Signal bei t nicht veraendern.
    t = 420
    c3 = close.copy()
    c3[t + 1] = c3[t + 1] * 0.5
    h3 = np.maximum(high, c3 + 0.8)
    l3 = np.minimum(low, c3 - 0.8)
    one = detect_divergences(h3, l3, c3, cfg)
    assert one.signals[t] == base.signals[t]


# ---------------------------------------------------------------------------
# T46.13 SMA-Cross-Abstandsstatistik exakt + kausal + konfigurierbar
# ---------------------------------------------------------------------------
def test_t46_13_sma_crosses_exakt_und_sma_perioden_konfigurierbar():
    close = np.asarray([10, 9, 8, 7, 6, 7, 8, 9, 10, 11], dtype=float)
    res = sma_crosses(close, fast=2, slow=4)
    assert res["cross"][6] == 1  # golden cross bei Bar 6
    assert int((res["cross"] != 0).sum()) == 1
    assert res["params"] == {"sma_fast": 2, "sma_slow": 4}
    # Andere Perioden liefern einen anderen Cross-Zeitpunkt (bzw. fruchen).
    res2 = sma_crosses(close, fast=3, slow=5)
    assert res2["params"] == {"sma_fast": 3, "sma_slow": 5}
    with pytest.raises(DivergenceConfigError):
        sma_crosses(close, fast=4, slow=4)
    with pytest.raises(DivergenceConfigError):
        sma_crosses(close, fast=5, slow=4)


def test_t46_13_sma_crosses_nur_kausal_aus_bars_bis_t():
    high, low, close = _a46_series()
    base = sma_crosses(close, 38, 80)
    cut = 400
    c2 = close.copy()
    c2[cut + 1:] = 50.0
    changed = sma_crosses(c2, 38, 80)
    assert np.array_equal(base["cross"][:cut + 1], changed["cross"][:cut + 1])
    assert np.array_equal(base["sma_fast"][:cut + 1], changed["sma_fast"][:cut + 1],
                          equal_nan=True)
    assert np.array_equal(base["sma_slow"][:cut + 1], changed["sma_slow"][:cut + 1],
                          equal_nan=True)


def test_t46_13_abstandsstatistik_fixture_exakt():
    n = 20
    cross = np.zeros(n, dtype=int)
    cross[5] = 1
    cross[15] = -1
    signals = np.zeros(n, dtype=int)
    signals[2] = 1   # 3 Bars vor goldenem Cross
    signals[5] = 1   # 0 Bars vor goldenem Cross
    signals[10] = -1  # naechster Cross 5 Bars spaeter, letzter 5 Bars her
    signals[17] = -1  # letzter Cross 2 Bars her, kein naechster Cross
    valid = np.ones(n, dtype=bool)
    res = analyze_sma_cross_distances(signals, cross, valid, proximity=(5, 10, 20))
    assert res["n_crosses"] == 2
    assert res["n_crosses_bull"] == 1
    assert res["n_crosses_bear"] == 1
    assert res["n_signals"] == 4
    assert res["n_bull"] == 2 and res["n_bear"] == 2
    bull = res["bull"]
    assert bull["n_signals"] == 2
    assert bull["lead_before_cross"]["n"] == 2
    assert bull["lead_before_cross"]["median"] == pytest.approx(1.5)
    assert bull["lead_before_cross"]["q1"] == pytest.approx(0.75)
    assert bull["lead_before_cross"]["q3"] == pytest.approx(2.25)
    assert bull["lead_bins"]["0-5"]["count"] == 2
    assert bull["lead_bins"]["6-10"]["count"] == 0
    assert bull["proximity"]["5"]["n"] == 2
    assert bull["proximity"]["5"]["rate"] == pytest.approx(1.0)
    # Basis: alle 20 Bars, naechster/letzter Cross -> 5-Bars-Naehe?
    # Cross bei 5 und 15: Bars mit Abstand <=5 zu einem Cross: 0..10 (11) und 10..20 (11) -> 0..19 alle? t=20 nicht; 17->2, 18->3,19->4 => alle 20.
    assert bull["proximity"]["5"]["base_rate"] == pytest.approx(1.0)
    bear = res["bear"]
    assert bear["lead_before_cross"]["n"] == 1  # nur t=10 hat naechsten Cross
    assert bear["lead_before_cross"]["median"] == pytest.approx(5.0)
    assert bear["lag_since_cross"]["n"] == 2
    assert bear["nearest_distance"]["median"] == pytest.approx(3.5)
    assert bear["lead_bins"]["0-5"]["count"] == 1
    assert bear["lead_bins"]["6-10"]["count"] == 0
    # Richtungsgleiche Crosses: bull nutzt golden (5), bear nutzt death (15).
    assert res["direction_matched"]["bull"]["n_signals"] == 2
    assert res["direction_matched"]["bear"]["n_signals"] == 2
    assert res["direction_matched"]["bear"]["lead_before_cross"]["n"] == 1
    # Basisraten-Vergleich: 10 Bars Naehe (Fenster 5..15 um je 10) deckt alle
    # Bars ab -> Rate 1.0, kein falscher Lift >= 1.
    assert res["all"]["proximity"]["10"]["ratio"] == pytest.approx(1.0)


def test_t46_13_basisrate_vergleich_mit_fernen_signalen():
    n = 100
    cross = np.zeros(n, dtype=int)
    cross[50] = 1
    signals = np.zeros(n, dtype=int)
    signals[10] = 1  # 40 Bars vor Cross -> nicht in ±5
    signals[51] = 1  # 1 Bar nach Cross -> in ±5
    res = analyze_sma_cross_distances(signals, cross, np.ones(n, dtype=bool),
                                      proximity=(5,))
    prox = res["all"]["proximity"]["5"]
    assert prox["n"] == 1 and prox["rate"] == pytest.approx(0.5)
    # Basis: 11 Bars (45..55) von 100 -> 0.11
    assert prox["base_rate"] == pytest.approx(11 / 100)
    assert prox["ratio"] == pytest.approx(0.5 / 0.11)
