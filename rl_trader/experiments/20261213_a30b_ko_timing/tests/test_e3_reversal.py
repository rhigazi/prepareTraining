import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_reversal as rev  # noqa: E402
import ko_timing_measure as tm  # noqa: E402


def enriched(t, o, h, l, tf="1Hour", c=None, **kw):
    recs = tm.measure_timing_entries(t, o, h, l, tf, ticker="TEST",
                                     session_hours_per_day=6.0)
    return rev.enrich_reversal(recs, t, o, h, l, c=c, **kw)


def one(records, entry_idx, direction, leverage):
    for r in records:
        if r["entry_idx"] == entry_idx and r["direction"] == direction and r["leverage"] == leverage:
            return r
    raise AssertionError("record not found")


def hours(n, start="2026-01-05 14:00:00"):
    return pd.date_range(start, periods=n, freq="1h", tz="UTC")


class TestE3Reversal(unittest.TestCase):
    def test_atr_causal_at_entry(self):
        # TR: bar0 h-l=2; bar1 max(2, |h-prev_c|, |l-prev_c|)
        o = np.array([100.0, 100.0, 100.0])
        h = np.array([101.0, 102.0, 101.0])
        l = np.array([99.0, 100.0, 99.0])
        c = np.array([100.0, 101.0, 100.0])
        atr = rev.compute_atr(o, h, l, c=c, period=2)
        self.assertAlmostEqual(atr[0], 2.0)
        # TR1 = max(2, |102-100|, |100-100|)=2 -> mean(2,2)=2
        self.assertAlmostEqual(atr[1], 2.0)
        # TR2 = max(2, |101-101|, |99-101|)=2 -> mean(TR1,TR2)=2
        self.assertAlmostEqual(atr[2], 2.0)
        atr14 = rev.compute_atr(o, h, l, c=c)  # period 14 with min_periods=1
        self.assertAlmostEqual(atr14[1], 2.0)

    def test_mfe_long_until_ko_first_tie_and_window(self):
        # entry 0 @100 long 50x barrier 98. PEAK high 106 at idx2 and idx4 (tie -> first idx2), KO at idx6 (low 97)
        n = 8
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 106.0, 104.0, 106.0, 103.0, 101.0, 100.0])
        l = np.array([99.0, 99.0, 100.0, 99.0, 99.0, 98.5, 97.0, 99.0])
        recs = enriched(t, o, h, l)
        r = one(recs, 0, "long", 50)
        self.assertTrue(r["ko"])
        self.assertEqual(r["mfe_idx"], 2)
        self.assertAlmostEqual(r["mfe_pct"], 6.0)
        self.assertEqual(r["bars_to_mfe"], 3)
        self.assertAlmostEqual(r["trading_hours_to_mfe"], 3.0)
        self.assertEqual(r["bars_mfe_to_ko"], 4)  # ko_idx 6 - mfe_idx 2
        # mfe_atr uses causal ATR at entry (TR0 = 101-99=2, only bar0) -> 6/2 = 3
        self.assertAlmostEqual(r["mfe_atr"], 3.0)

    def test_mfe_short_censored_uses_window_to_end(self):
        n = 6
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.full(n, 101.0)
        l = np.array([99.0, 97.0, 95.0, 96.0, 98.0, 99.0])
        recs = enriched(t, o, h, l)
        r = one(recs, 0, "short", 20)  # barrier 105 never reached -> censored
        self.assertTrue(r["censored"])
        self.assertEqual(r["mfe_idx"], 2)
        self.assertAlmostEqual(r["mfe_pct"], 5.0)
        self.assertIsNone(r["bars_mfe_to_ko"])
        self.assertIsNone(r["trading_hours_mfe_to_ko"])

    def test_turn_confirmed_by_k_bars_without_new_extreme(self):
        # peak idx2=106, then gentle drift down (small lows, no 0.5%/0.5ATR retracement? lows 105.5 -> adverse 0.5 < 0.5%*100=0.5? equal -> retracement at first bar.)
        # Use tiny ATR/pct thresholds via kwargs to isolate the K rule: huge thresholds.
        n = 10
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 106.0, 105.0, 105.0, 105.0, 105.0, 104.0, 103.0, 102.0])
        l = np.array([99.0, 99.0, 100.0, 104.0, 104.0, 104.0, 104.0, 100.0, 99.0, 97.0])
        recs = enriched(t, o, h, l, reversal_pct=0.50, reversal_atr_mult=50.0)
        r = one(recs, 0, "long", 50)
        self.assertEqual(r["mfe_idx"], 2)
        self.assertTrue(r["turn_confirmed"])
        self.assertEqual(r["turn_kind"], "no_new_extreme_k")
        self.assertEqual(r["turn_idx"], 5)  # mfe 2 + K 3
        self.assertEqual(r["bars_mfe_to_turn"], 3)

    def test_turn_confirmed_earlier_by_retracement_and_requires_both(self):
        n = 10
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 106.0, 105.0, 104.0, 103.0, 102.0, 101.0, 100.0, 99.0])
        # ATR at entry0 = TR0 = h0-l0. Set l0=99 -> ATR=2. Thresholds: pct 0.5%*100=0.5, atr 0.25*2=0.5 -> max=0.5
        l = np.array([99.0, 99.0, 100.0, 105.8, 105.0, 100.0, 99.0, 97.0, 99.0, 99.0])
        recs = enriched(t, o, h, l, reversal_pct=0.005, reversal_atr_mult=0.25)
        r = one(recs, 0, "long", 50)
        self.assertEqual(r["mfe_idx"], 2)
        # bar3 low 105.8: adverse 0.2 < 0.5 -> no; bar4 low 105.0: adverse 1.0 >= 0.5 -> retracement at 4 (before K at 5)
        self.assertTrue(r["turn_confirmed"])
        self.assertEqual(r["turn_kind"], "retracement")
        self.assertEqual(r["turn_idx"], 4)

    def test_turn_unconfirmed_at_data_end_with_fewer_than_k_bars(self):
        n = 5
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 106.0, 105.5, 105.2])  # peak idx2, only 2 bars after, big thresholds
        l = np.array([99.0, 99.0, 100.0, 105.0, 105.0])
        recs = enriched(t, o, h, l, reversal_pct=0.50, reversal_atr_mult=50.0)
        r = one(recs, 0, "long", 50)
        self.assertEqual(r["mfe_idx"], 2)
        self.assertFalse(r["turn_confirmed"])
        self.assertEqual(r["turn_kind"], "")
        self.assertIsNone(r["turn_idx"])
        self.assertIsNone(r["bars_mfe_to_turn"])
        # entry 3 (window peak at last bar) also unconfirmed
        r3 = one(recs, 3, "long", 20)
        self.assertFalse(r3["turn_confirmed"])

    def test_turn_search_stops_at_ko(self):
        # peak at idx2, KO at idx3 (long 50x barrier 98, low 97 retracement huge) -> turn at KO bar allowed (<=ko_idx), not beyond.
        n = 8
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 106.0, 102.0, 101.0, 101.0, 101.0, 101.0])
        l = np.array([99.0, 99.0, 100.0, 97.0, 99.0, 99.0, 99.0, 99.0])
        recs = enriched(t, o, h, l, reversal_pct=0.005, reversal_atr_mult=0.25)
        r = one(recs, 0, "long", 50)
        self.assertTrue(r["ko"])
        self.assertLessEqual(r["turn_idx"], r["ko_idx"])
        self.assertEqual(r["turn_kind"], "retracement")

    def test_defaults_documented(self):
        self.assertEqual(rev.ATR_PERIOD, 14)
        self.assertEqual(rev.TURN_K, 3)
        self.assertEqual(rev.REVERSAL_PCT, 0.005)
        self.assertEqual(rev.REVERSAL_ATR_MULT, 0.5)


if __name__ == "__main__":
    unittest.main()
