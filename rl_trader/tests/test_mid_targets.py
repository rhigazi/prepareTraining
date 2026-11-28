"""Unit-Tests der kausalen Mean-Reversion-Ziele (A13 / P1, Tests T1.1–T1.12).

Geprueft werden die reinen Funktionen aus :mod:`mid_targets`: Fensterstart
``c2`` (vorletzte SMA-Kreuzung), Long-/Short-Mitte zum Gegenextrem, die
Gleichstands-Regel (fruehester Index), inklusive Fenstergrenzen, die
``max_window``-Deckelung und die Lookahead-Freiheit.
"""
from __future__ import annotations

import numpy as np
import pytest

from mid_targets import MidTargets, mr_mid_targets, mr_window_start


def _basis_serie():
    """Kleine Serie mit Kreuzungen bei Index 2 und 5."""
    close = np.full(8, 100.0)
    high = np.array([99.0, 99.0, 105.0, 103.0, 101.0, 104.0, 102.0, 101.0])
    low = np.array([101.0, 101.0, 95.0, 97.0, 99.0, 96.0, 98.0, 99.0])
    cross = np.zeros(8, dtype=np.int8)
    cross[2] = 1
    cross[5] = -1
    return high, low, close, cross


def _referenz(high, low, close, cross, max_window=500):
    """Naive Referenzimplementierung ohne Deques (Oracle fuer T1.12)."""
    n = len(close)
    mid_long = np.full(n, np.nan)
    mid_short = np.full(n, np.nan)
    ext_long = np.full(n, -1, dtype=np.int64)
    ext_short = np.full(n, -1, dtype=np.int64)
    starts = np.full(n, -1, dtype=np.int64)
    valid_long = np.zeros(n, dtype=bool)
    valid_short = np.zeros(n, dtype=bool)

    for t in range(n):
        c2 = mr_window_start(cross, t)
        if c2 is None:
            continue
        start = max(c2, t - max_window + 1)
        starts[t] = start
        hs = high[start:t + 1]
        ls = low[start:t + 1]
        hi = start + int(np.argmax(hs))
        if high[hi] > close[t]:
            valid_long[t] = True
            mid_long[t] = (close[t] + high[hi]) / 2.0
            ext_long[t] = hi
        lo = start + int(np.argmin(ls))
        if low[lo] < close[t]:
            valid_short[t] = True
            mid_short[t] = (close[t] + low[lo]) / 2.0
            ext_short[t] = lo
    return dict(mid_long=mid_long, mid_short=mid_short,
                ext_idx_long=ext_long, ext_idx_short=ext_short,
                window_start=starts, valid_long=valid_long,
                valid_short=valid_short)


def test_t1_1_window_start_zweites_kreuz():
    """T1.1: ``mr_window_start`` liefert die vorletzte Kreuzung ``c2``."""
    _, _, _, cross = _basis_serie()
    assert mr_window_start(cross, 5) == 2
    assert mr_window_start(cross, 6) == 2
    assert mr_window_start(cross, 7) == 2


def test_t1_2_window_start_ohne_fenster():
    """T1.2: Ohne zwei Kreuzungen gibt es kein Fenster (None / ungueltig)."""
    cross = np.array([0, 0, 1, 0, 0], dtype=np.int8)
    assert mr_window_start(cross, 0) is None
    assert mr_window_start(cross, 2) is None
    assert mr_window_start(cross, 4) is None
    assert mr_window_start(np.array([], dtype=np.int8), 0) is None
    assert mr_window_start(cross, -1) is None

    close = np.full(5, 100.0)
    high = np.full(5, 101.0)
    low = np.full(5, 99.0)
    ziele = mr_mid_targets(high, low, close, cross)
    assert not ziele.valid_long.any()
    assert not ziele.valid_short.any()
    assert np.all(ziele.window_start == -1)
    assert np.all(ziele.ext_idx_long == -1)
    assert np.all(ziele.ext_idx_short == -1)
    assert np.isnan(ziele.mid_long).all()
    assert np.isnan(ziele.mid_short).all()


def test_t1_3_window_start_kausal_und_inklusiv():
    """T1.3: Nur Kreuzungen bis ``idx`` zaehlen, ``idx`` selbst eingeschlossen."""
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5, 7]] = [1, -1, 1]
    assert mr_window_start(cross, 4) is None
    assert mr_window_start(cross, 5) == 2
    assert mr_window_start(cross, 6) == 2
    assert mr_window_start(cross, 7) == 5
    assert mr_window_start(cross, 99) == 5


def test_t1_4_long_mitte_und_extremum():
    """T1.4: Long-Mitte = (close + max(high)) / 2 inkl. Extrem-Index."""
    high, low, close, cross = _basis_serie()
    ziele = mr_mid_targets(high, low, close, cross)

    assert isinstance(ziele, MidTargets)
    assert not ziele.valid_long[4]          # erst eine Kreuzung -> kein Fenster
    assert ziele.window_start[5] == 2
    assert ziele.valid_long[5]
    assert ziele.mid_long[5] == pytest.approx(102.5)
    assert int(ziele.ext_idx_long[5]) == 2   # high[2] = 105 ist das Maximum


def test_t1_5_long_ohne_hoch_ueber_close_ungueltig():
    """T1.5: Long ist ungueltig, wenn kein Hoch ueber dem Close liegt."""
    close = np.full(8, 100.0)
    high = np.full(8, 100.0)
    low = np.full(8, 90.0)
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    assert not ziele.valid_long[5]
    assert np.isnan(ziele.mid_long[5])
    assert int(ziele.ext_idx_long[5]) == -1
    assert ziele.valid_short[5]              # Short bleibt unabhaengig gueltig
    assert ziele.mid_short[5] == pytest.approx(95.0)


def test_t1_6_long_gleichstand_fruehester_index():
    """T1.6: Bei gleichem Hoch gewinnt der frueheste Index."""
    close = np.full(8, 100.0)
    high = np.array([100.0, 100.0, 101.0, 105.0, 105.0, 100.0, 100.0, 100.0])
    low = np.full(8, 101.0)
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    assert ziele.valid_long[5]
    assert int(ziele.ext_idx_long[5]) == 3
    assert ziele.mid_long[5] == pytest.approx(102.5)


def test_t1_7_short_mitte_und_extremum():
    """T1.7: Short-Mitte = (close + min(low)) / 2 inkl. Extrem-Index."""
    high, low, close, cross = _basis_serie()
    ziele = mr_mid_targets(high, low, close, cross)

    assert ziele.valid_short[6]
    assert ziele.window_start[6] == 2
    assert ziele.mid_short[6] == pytest.approx(97.5)
    assert int(ziele.ext_idx_short[6]) == 2   # low[2] = 95 ist das Minimum


def test_t1_8_short_ohne_tief_unter_close_ungueltig():
    """T1.8: Short ist ungueltig, wenn kein Tief unter dem Close liegt."""
    close = np.full(8, 100.0)
    high = np.full(8, 105.0)
    low = np.full(8, 100.0)
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    assert not ziele.valid_short[5]
    assert np.isnan(ziele.mid_short[5])
    assert int(ziele.ext_idx_short[5]) == -1
    assert ziele.valid_long[5]               # Long bleibt unabhaengig gueltig
    assert ziele.mid_long[5] == pytest.approx(102.5)


def test_t1_9_short_gleichstand_fruehester_index():
    """T1.9: Bei gleichem Tief gewinnt der frueheste Index."""
    close = np.full(8, 100.0)
    high = np.full(8, 99.0)
    low = np.array([100.0, 100.0, 99.0, 95.0, 95.0, 100.0, 100.0, 100.0])
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    assert ziele.valid_short[5]
    assert int(ziele.ext_idx_short[5]) == 3
    assert ziele.mid_short[5] == pytest.approx(97.5)


def test_t1_10_fenstergrenzen_inklusiv():
    """T1.10: ``c2`` und ``t`` gehoeren zum Fenster, fruehere Bars nicht."""
    close = np.full(8, 100.0)
    # high[1] liegt vor dem Fenster, high[5] ist die aktuelle Bar ``t``.
    high = np.array([0.0, 999.0, 105.0, 100.0, 100.0, 200.0, 100.0, 100.0])
    # low[1] liegt vor dem Fenster und darf das Short-Ziel nicht beeinflussen.
    low = np.array([100.0, 1.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0])
    cross = np.zeros(8, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    assert ziele.window_start[5] == 2
    assert ziele.valid_long[5]
    assert int(ziele.ext_idx_long[5]) == 5
    assert ziele.mid_long[5] == pytest.approx(150.0)
    assert not ziele.valid_short[5]
    assert int(ziele.ext_idx_short[5]) == -1


def test_t1_11_max_window_deckelt_fenster():
    """T1.11: ``max_window`` kappt den Start auf ``t - max_window + 1``."""
    n = 11
    close = np.full(n, 100.0)
    high = np.full(n, 100.0)
    high[[2, 4, 8, 9, 10]] = [500.0, 400.0, 150.0, 120.0, 110.0]
    low = np.full(n, 100.0)
    low[[2, 9]] = [1.0, 80.0]
    cross = np.zeros(n, dtype=np.int8)
    cross[[2, 5]] = [1, -1]

    gekappt = mr_mid_targets(high, low, close, cross, max_window=3)
    assert gekappt.window_start[10] == 8
    assert int(gekappt.ext_idx_long[10]) == 8      # high[2]/high[4] ignoriert
    assert gekappt.mid_long[10] == pytest.approx(125.0)
    assert int(gekappt.ext_idx_short[10]) == 9     # low[2] ignoriert
    assert gekappt.mid_short[10] == pytest.approx(90.0)

    ungekappt = mr_mid_targets(high, low, close, cross)
    assert ungekappt.window_start[10] == 2
    assert int(ungekappt.ext_idx_long[10]) == 2
    assert int(ungekappt.ext_idx_short[10]) == 2


def test_t1_12_kein_lookahead_und_referenz_konsistenz():
    """T1.12: Vektorisierte Ergebnisse == Referenz und ohne Lookahead."""
    n = 80
    rng = np.random.default_rng(7)
    close = 100.0 + np.cumsum(rng.normal(0.0, 0.5, n))
    high = close + rng.uniform(0.0, 2.0, n)
    low = close - rng.uniform(0.0, 2.0, n)
    cross = np.zeros(n, dtype=np.int8)
    cross[[3, 9, 17, 30, 44, 61]] = [1, -1, 1, -1, 1, -1]

    ziele = mr_mid_targets(high, low, close, cross)
    referenz = _referenz(high, low, close, cross)

    assert ziele.mid_long.shape == (n,)
    assert ziele.valid_long.dtype == np.bool_
    for feld, werte in referenz.items():
        ist = getattr(ziele, feld)
        if ist.dtype == np.bool_:
            np.testing.assert_array_equal(ist, werte)
        elif feld.startswith("mid_"):
            np.testing.assert_allclose(ist, werte, rtol=0.0, atol=0.0, equal_nan=True)
        else:
            np.testing.assert_array_equal(ist, werte)

    # Zukunftsaenderung ab Bar 50 darf die Ziele davor nicht veraendern.
    schnitt = 50
    high2 = high.copy()
    low2 = low.copy()
    close2 = close.copy()
    high2[schnitt:] += 1000.0
    low2[schnitt:] -= 1000.0
    close2[schnitt:] += 500.0
    ziele2 = mr_mid_targets(high2, low2, close2, cross)

    for feld in ("ext_idx_long", "ext_idx_short", "window_start",
                 "valid_long", "valid_short"):
        np.testing.assert_array_equal(getattr(ziele2, feld)[:schnitt],
                                      getattr(ziele, feld)[:schnitt])
    np.testing.assert_allclose(ziele2.mid_long[:schnitt], ziele.mid_long[:schnitt],
                               rtol=0.0, atol=0.0, equal_nan=True)
    np.testing.assert_allclose(ziele2.mid_short[:schnitt], ziele.mid_short[:schnitt],
                               rtol=0.0, atol=0.0, equal_nan=True)
