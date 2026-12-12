import sys
import unittest
from datetime import datetime
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_measure as measure  # noqa: E402


# Schema-Reihenfolge aus Plan §1.2 (a30_per_entry.csv).
PER_ENTRY_FIELDS = [
    "ticker",
    "timeframe",
    "entry_idx",
    "entry_time",
    "entry_open",
    "direction",
    "leverage",
    "barrier_price",
    "ko",
    "censored",
    "ko_idx",
    "ko_time",
    "bars_to_ko",
    "elapsed_min",
    "elapsed_trading_min",
    "obs_bars",
    "obs_elapsed_min",
    "obs_trading_min",
]


class KoMeasureTests(unittest.TestCase):
    def _one(self, records, entry_idx, direction, leverage):
        for record in records:
            if (
                record["entry_idx"] == entry_idx
                and record["direction"] == direction
                and record["leverage"] == leverage
            ):
                return record
        self.fail(f"kein Record für entry_idx={entry_idx} {direction}/{leverage}")

    def test_t30_09_barrier_prices_at_entry_100(self):
        expected_long = {20: 95.0, 30: 96.66666666666667, 40: 97.5, 50: 98.0}
        expected_short = {20: 105.0, 30: 103.33333333333333, 40: 102.5, 50: 102.0}
        for leverage, expected in expected_long.items():
            actual = measure.barrier_price(100, leverage, "long")
            self.assertAlmostEqual(actual, expected, delta=expected * 1e-9)
        for leverage, expected in expected_short.items():
            actual = measure.barrier_price(100, leverage, "short")
            self.assertAlmostEqual(actual, expected, delta=expected * 1e-9)

    def test_t30_10_long_boundary_equality_is_ko(self):
        for low, expected_ko in ((95.0, True), (95.01, False)):
            with self.subTest(low=low):
                records = measure.measure_entries([0], [100], [100], [low], "5Min")
                record = self._one(records, 0, "long", 20)
                self.assertEqual(record["ko"], expected_ko)
                if expected_ko:
                    self.assertEqual(record["bars_to_ko"], 1)
                else:
                    self.assertIsNone(record["bars_to_ko"])
                    self.assertTrue(record["censored"])

    def test_t30_11_short_boundary_equality_is_ko(self):
        for leverage, high, expected_ko in (
            (20, 105.0, True),
            (20, 104.99, False),
            (50, 102.0, True),
            (50, 101.99, False),
        ):
            with self.subTest(leverage=leverage, high=high):
                records = measure.measure_entries([0], [100], [high], [100], "5Min")
                record = self._one(records, 0, "short", leverage)
                self.assertEqual(record["ko"], expected_ko)
                if expected_ko:
                    self.assertEqual(record["bars_to_ko"], 1)
                else:
                    self.assertIsNone(record["bars_to_ko"])
                    self.assertTrue(record["censored"])

    def test_t30_12_ko_in_entry_bar_itself(self):
        records = measure.measure_entries(
            [0, 5], [100, 100], [106, 100], [94, 99], "5Min", ticker="AAPL"
        )
        self.assertEqual(len(records), 2 * 8)
        self.assertEqual(list(records[0].keys()), PER_ENTRY_FIELDS)

        long20 = self._one(records, 0, "long", 20)
        self.assertEqual(long20["ticker"], "AAPL")
        self.assertEqual(long20["timeframe"], "5Min")
        self.assertEqual(long20["entry_open"], 100)
        self.assertEqual(long20["barrier_price"], 95.0)
        self.assertTrue(long20["ko"])
        self.assertEqual(long20["ko_idx"], 0)
        self.assertEqual(long20["bars_to_ko"], 1)
        self.assertEqual(long20["elapsed_min"], 5)
        self.assertEqual(long20["elapsed_trading_min"], 5)

        short20 = self._one(records, 0, "short", 20)
        self.assertTrue(short20["ko"])
        self.assertEqual(short20["ko_idx"], 0)
        self.assertEqual(short20["bars_to_ko"], 1)

    def test_t30_13_ko_in_later_bar_is_leverage_specific(self):
        # Plan T30.13 nennt für Hebel 40 "2". Mit der Barriere 97,5 aus
        # T30.09 liegt Low 97,9 in Bar 1 aber oberhalb der Barriere; der
        # Bruch folgt erst in Bar 2, also bars_to_ko = 3 (s. Meldung an PM).
        records = measure.measure_entries(
            [0, 5, 10], [100, 100, 100], [100, 100, 100], [99, 97.9, 94], "5Min"
        )
        self.assertEqual(self._one(records, 0, "long", 50)["bars_to_ko"], 2)
        self.assertEqual(self._one(records, 0, "long", 50)["ko_idx"], 1)
        self.assertEqual(self._one(records, 0, "long", 40)["bars_to_ko"], 3)
        self.assertEqual(self._one(records, 0, "long", 40)["ko_idx"], 2)
        self.assertEqual(self._one(records, 0, "long", 20)["bars_to_ko"], 3)
        self.assertEqual(self._one(records, 0, "long", 20)["ko_idx"], 2)

    def test_t30_14_first_breaking_bar_wins(self):
        records = measure.measure_entries(
            [0, 5, 10, 15],
            [100, 100, 100, 100],
            [100, 100, 100, 100],
            [99, 94, 99, 90],
            "5Min",
        )
        record = self._one(records, 0, "long", 20)
        self.assertEqual(record["ko_idx"], 1)
        self.assertEqual(record["bars_to_ko"], 2)
        self.assertEqual(record["elapsed_min"], 10)

    def test_t30_15_censored_without_ko_until_data_end(self):
        records = measure.measure_entries(
            [0, 15, 30], [100, 100, 100], [100, 100, 100], [99, 99, 99], "15Min"
        )
        record = self._one(records, 0, "long", 20)
        self.assertFalse(record["ko"])
        self.assertTrue(record["censored"])
        self.assertIsNone(record["ko_idx"])
        self.assertIsNone(record["ko_time"])
        self.assertIsNone(record["bars_to_ko"])
        self.assertIsNone(record["elapsed_min"])
        self.assertIsNone(record["elapsed_trading_min"])
        self.assertEqual(record["obs_bars"], 3)
        self.assertEqual(record["obs_elapsed_min"], 45)
        self.assertEqual(record["obs_trading_min"], 45)

    def test_t30_16_entry_in_last_bar(self):
        breaching = measure.measure_entries(
            [0, 5, 10], [100, 100, 100], [100, 100, 100], [99, 99, 94], "5Min"
        )
        record = self._one(breaching, 2, "long", 20)
        self.assertTrue(record["ko"])
        self.assertEqual(record["ko_idx"], 2)
        self.assertEqual(record["bars_to_ko"], 1)
        self.assertEqual(record["obs_bars"], 1)

        non_breaching = measure.measure_entries(
            [0, 5, 10], [100, 100, 100], [100, 100, 100], [99, 99, 99], "5Min"
        )
        record = self._one(non_breaching, 2, "long", 20)
        self.assertFalse(record["ko"])
        self.assertTrue(record["censored"])
        self.assertEqual(record["obs_bars"], 1)
        self.assertEqual(record["obs_elapsed_min"], 5)
        self.assertEqual(record["obs_trading_min"], 5)

    def test_t30_17_elapsed_minutes_per_timeframe_gapless(self):
        for timeframe, minutes, expected in (
            ("5Min", 5, 15),
            ("15Min", 15, 45),
            ("1Hour", 60, 180),
        ):
            with self.subTest(timeframe=timeframe):
                records = measure.measure_entries(
                    [0, minutes, 2 * minutes],
                    [100, 100, 100],
                    [100, 100, 100],
                    [99, 99, 94],
                    timeframe,
                )
                record = self._one(records, 0, "long", 20)
                self.assertEqual(record["bars_to_ko"], 3)
                self.assertEqual(record["elapsed_min"], expected)
                self.assertEqual(record["elapsed_trading_min"], expected)

    def test_t30_18_elapsed_min_is_calendar_time_with_gap(self):
        start = datetime(2026, 1, 5, 9, 30)
        later = datetime(2026, 1, 5, 9, 55)
        records = measure.measure_entries(
            [start, later], [100, 100], [100, 100], [99, 94], "5Min"
        )
        record = self._one(records, 0, "long", 20)
        self.assertEqual(record["bars_to_ko"], 2)
        self.assertEqual(record["elapsed_min"], 30)
        self.assertEqual(record["elapsed_trading_min"], 10)
        self.assertEqual(record["entry_time"], start)
        self.assertEqual(record["ko_time"], later)

    def test_t30_19_entry_price_is_open_not_close(self):
        # Close (hier gedanklich 100) ist kein Parameter der Messfunktion;
        # entschieden wird allein über Open 100 als Einstiegspreis.
        records = measure.measure_entries([0], [100], [100], [96], "5Min")
        long20 = self._one(records, 0, "long", 20)
        self.assertFalse(long20["ko"])
        self.assertTrue(long20["censored"])
        long50 = self._one(records, 0, "long", 50)
        self.assertTrue(long50["ko"])
        self.assertEqual(long50["bars_to_ko"], 1)
        self.assertEqual(long50["ko_idx"], 0)

    def test_t30_20_ko_duration_is_monotone_over_leverage(self):
        # Short/Hebel 50: Plan T30.20 nennt "3". High 102 in Bar 1 erreicht
        # die Barriere 102,0 aber (Gleichheit = KO, T30.11); korrekt ist 2.
        long_records = measure.measure_entries(
            [0, 5, 10, 15, 20],
            [100, 100, 100, 100, 100],
            [100, 100, 100, 100, 100],
            [99, 98.5, 97.8, 96, 94],
            "5Min",
        )
        long_values = [
            self._one(long_records, 0, "long", leverage)["bars_to_ko"]
            for leverage in (20, 30, 40, 50)
        ]
        self.assertEqual(long_values, [5, 4, 4, 3])

        short_records = measure.measure_entries(
            [0, 5, 10, 15, 20],
            [100, 100, 100, 100, 100],
            [101, 102, 103, 106, 110],
            [100, 100, 100, 100, 100],
            "5Min",
        )
        short_values = [
            self._one(short_records, 0, "short", leverage)["bars_to_ko"]
            for leverage in (20, 30, 40, 50)
        ]
        self.assertEqual(short_values, [4, 4, 3, 2])

        for values in (long_values, short_values):
            for earlier, later in zip(values, values[1:]):
                self.assertLessEqual(later, earlier)


if __name__ == "__main__":
    unittest.main()
