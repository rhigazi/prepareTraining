import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_timing_measure as tm  # noqa: E402


def one(records, entry_idx, direction, leverage):
    for r in records:
        if r["entry_idx"] == entry_idx and r["direction"] == direction and r["leverage"] == leverage:
            return r
    raise AssertionError("record not found")


def hourly(n=30, start="2026-01-05 14:00:00"):
    return pd.date_range(start, periods=n, freq="1h", tz="UTC")


class TestE2Timing(unittest.TestCase):
    def test_barrier_prices(self):
        self.assertAlmostEqual(tm.barrier_price(100.0, 20, "long"), 95.0)
        self.assertAlmostEqual(tm.barrier_price(100.0, 50, "short"), 102.0)
        with self.assertRaises(ValueError):
            tm.barrier_price(100.0, 20, "sideways")

    def test_ko_in_entry_bar_and_trading_time_1h(self):
        t = hourly(10)
        o = np.full(10, 100.0)
        h = np.full(10, 101.0)
        l = np.array([94.0] + [99.0] * 9)  # KO long 20x in entry bar
        recs = tm.measure_timing_entries(t, o, h, l, "1Hour", ticker="TEST",
                                         session_hours_per_day=6.0)
        r = one(recs, 0, "long", 20)
        self.assertTrue(r["ko"])
        self.assertFalse(r["censored"])
        self.assertEqual(r["bars_to_ko"], 1)
        self.assertEqual(r["ko_trading_min"], 60)
        self.assertEqual(r["ko_trading_hours"], 1.0)
        self.assertEqual(r["trading_days_calendar"], 1)
        self.assertAlmostEqual(r["trading_days_session"], 1 / 6)

    def test_trading_minutes_scale_with_timeframe(self):
        # bar 3 (index 3) breaks long 20x from entry 0 -> bars_to_ko=4
        for tf, minutes in (("5Min", 5), ("15Min", 15), ("1Hour", 60)):
            n = 8
            t = pd.date_range("2026-01-05 14:00:00", periods=n,
                              freq=f"{minutes}min", tz="UTC")
            o = np.full(n, 100.0)
            h = np.full(n, 101.0)
            l = np.full(n, 99.0)
            l[3] = 94.0
            recs = tm.measure_timing_entries(t, o, h, l, tf, ticker="TEST",
                                             session_hours_per_day=6.0)
            r = one(recs, 0, "long", 20)
            self.assertEqual(r["bars_to_ko"], 4)
            self.assertEqual(r["ko_trading_min"], 4 * minutes)
            self.assertAlmostEqual(r["ko_trading_hours"], 4 * minutes / 60)

    def test_calendar_days_count_distinct_trading_dates_inclusive(self):
        # 3 bars per day (artificial session): entry Mon, KO Wed -> 3 calendar trading days
        t = pd.to_datetime([
            "2026-01-05 14:00:00", "2026-01-05 15:00:00", "2026-01-05 16:00:00",
            "2026-01-06 14:00:00", "2026-01-06 15:00:00", "2026-01-06 16:00:00",
            "2026-01-07 14:00:00", "2026-01-07 15:00:00", "2026-01-07 16:00:00",
        ], utc=True)
        o = np.full(9, 100.0); h = np.full(9, 101.0); l = np.full(9, 99.0)
        l[6] = 94.0
        recs = tm.measure_timing_entries(t, o, h, l, "1Hour", ticker="TEST",
                                         session_hours_per_day=3.0)
        r = one(recs, 0, "long", 20)
        self.assertEqual(r["bars_to_ko"], 7)
        self.assertEqual(r["trading_days_calendar"], 3)
        self.assertAlmostEqual(r["trading_days_session"], 7 / 3)
        # Fri entry, Mon KO = 2 trading days (weekend not counted)
        t2 = pd.to_datetime([
            "2026-01-09 16:00:00", "2026-01-12 14:00:00", "2026-01-12 15:00:00",
        ], utc=True)
        o2 = np.full(3, 100.0); h2 = np.full(3, 101.0)
        l2 = np.array([99.0, 94.0, 99.0])
        recs2 = tm.measure_timing_entries(t2, o2, h2, l2, "1Hour", ticker="TEST",
                                          session_hours_per_day=6.0)
        self.assertEqual(one(recs2, 0, "long", 20)["trading_days_calendar"], 2)
        # calendar elapsed includes the weekend gap
        self.assertGreater(one(recs2, 0, "long", 20)["elapsed_min"], 60 * 24)

    def test_censored_entry_has_no_ko_durations(self):
        t = hourly(5)
        o = np.full(5, 100.0); h = np.full(5, 101.0); l = np.full(5, 99.0)
        recs = tm.measure_timing_entries(t, o, h, l, "1Hour", ticker="TEST",
                                         session_hours_per_day=6.0)
        r = one(recs, 0, "long", 20)
        self.assertFalse(r["ko"]); self.assertTrue(r["censored"])
        for field in ("ko_idx", "ko_time", "bars_to_ko", "elapsed_min",
                      "ko_trading_min", "ko_trading_hours",
                      "trading_days_calendar", "trading_days_session"):
            self.assertIsNone(r[field], field)
        self.assertEqual(r["obs_bars"], 5)
        self.assertAlmostEqual(r["obs_trading_hours"], 5.0)

    def test_higher_leverage_knocks_out_no_later_on_synthetic(self):
        t = hourly(20)
        o = np.full(20, 100.0); h = np.full(20, 101.0)
        l = np.full(20, 99.0); l[10] = 96.0  # breaks 50x (2%) and 40x (2.5%) at bar 10, not 20x (5%)
        recs = tm.measure_timing_entries(t, o, h, l, "1Hour", ticker="TEST",
                                         session_hours_per_day=6.0)
        self.assertEqual(one(recs, 0, "long", 50)["bars_to_ko"], 11)
        self.assertEqual(one(recs, 0, "long", 40)["bars_to_ko"], 11)
        self.assertFalse(one(recs, 0, "long", 20)["ko"])

    def test_short_breaks_on_high_inclusive(self):
        t = hourly(5)
        o = np.full(5, 100.0); l = np.full(5, 99.0)
        h = np.array([101.0, 102.0, 101.0, 101.0, 101.0])  # = barrier 50x short
        recs = tm.measure_timing_entries(t, o, h, l, "1Hour", ticker="TEST",
                                         session_hours_per_day=6.0)
        r = one(recs, 0, "short", 50)
        self.assertTrue(r["ko"])
        self.assertEqual(r["bars_to_ko"], 2)

    def test_session_hours_from_data_median_bars_per_day(self):
        # 6 bars on day 1, 4 on day 2 (1Hour) -> median 5 bars/day -> 5h
        t = pd.to_datetime([
            "2026-01-05 14:00:00", "2026-01-05 15:00:00", "2026-01-05 16:00:00",
            "2026-01-05 17:00:00", "2026-01-05 18:00:00", "2026-01-05 19:00:00",
            "2026-01-06 14:00:00", "2026-01-06 15:00:00",
            "2026-01-06 16:00:00", "2026-01-06 17:00:00",
        ], utc=True)
        self.assertEqual(tm.compute_session_hours_per_day(t, "1Hour"), 5.0)
        # same bar count/day, but 5Min bars are worth only 5 minutes each
        self.assertAlmostEqual(tm.compute_session_hours_per_day(t, "5Min"), 5 * 5 / 60)

    def test_record_count_matrix(self):
        t = hourly(4)
        recs = tm.measure_timing_entries(t, np.full(4, 100.0), np.full(4, 101.0),
                                         np.full(4, 99.0), "5Min", ticker="TEST")
        self.assertEqual(len(recs), 4 * 2 * 4)


if __name__ == "__main__":
    unittest.main()
