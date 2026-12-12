import sys
import unittest
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_survival as km  # noqa: E402


# Beobachtungen aus T30.26: KO@1 x1, KO@2 x2, zensiert@2 x1, KO@3 x1,
# zensiert@4 x1. Format: (beobachtungszeit, ereignis) mit ereignis=True
# fuer KO und False fuer zensiert (Plan §1.3/§2, KM-Eingabe).
T30_26_OBSERVATIONS = [
    (1, True),
    (2, True),
    (2, True),
    (2, False),
    (3, True),
    (4, False),
]


class KoSurvivalTests(unittest.TestCase):
    def _record(self, ko, censored, bars_to_ko, obs_bars):
        # Minimale Per-Entry-Felder (Schema §1.2), die der Helfer liest.
        return {
            "ko": ko,
            "censored": censored,
            "bars_to_ko": bars_to_ko,
            "obs_bars": obs_bars,
        }

    def test_t30_26_kaplan_meier_mini_example_with_censoring(self):
        table = km.kaplan_meier_table(T30_26_OBSERVATIONS)

        self.assertEqual(list(table[0].keys()), list(km.KM_FIELDS))
        self.assertEqual(
            km.KM_FIELDS,
            ("k", "at_risk", "n_events", "n_censored_at_k", "survival"),
        )
        self.assertEqual([row["k"] for row in table], [1, 2, 3, 4])
        # Zensierte@2 sind in k=2 noch im Risikoset (at_risk 5) und erst
        # danach entfernt (at_risk in k=3 nur noch 2).
        self.assertEqual([row["at_risk"] for row in table], [6, 5, 2, 1])
        self.assertEqual([row["n_events"] for row in table], [1, 2, 1, 0])
        self.assertEqual(
            [row["n_censored_at_k"] for row in table], [0, 1, 0, 1]
        )
        for row, expected in zip(table, (5 / 6, 0.5, 0.25, 0.25)):
            with self.subTest(k=row["k"]):
                self.assertAlmostEqual(row["survival"], expected)

    def test_t30_27_all_ko_and_all_censored(self):
        with self.subTest(fall="alle KO"):
            table = km.kaplan_meier_table([(1, True), (2, True), (2, True)])
            self.assertEqual([row["k"] for row in table], [1, 2])
            self.assertEqual([row["at_risk"] for row in table], [3, 2])
            self.assertEqual([row["n_events"] for row in table], [1, 2])
            self.assertEqual(
                [row["n_censored_at_k"] for row in table], [0, 0]
            )
            self.assertAlmostEqual(table[0]["survival"], 2 / 3)
            self.assertAlmostEqual(table[1]["survival"], 0.0)

        with self.subTest(fall="alle zensiert"):
            table = km.kaplan_meier_table([(3, False), (3, False)])
            self.assertEqual([row["k"] for row in table], [1, 2, 3])
            self.assertEqual([row["at_risk"] for row in table], [2, 2, 2])
            self.assertEqual([row["n_events"] for row in table], [0, 0, 0])
            self.assertEqual(
                [row["n_censored_at_k"] for row in table], [0, 0, 2]
            )
            for row in table:
                self.assertAlmostEqual(row["survival"], 1.0)
            self.assertIsNone(km.median_survival(table))

    def test_t30_28_horizons_and_median_survival(self):
        self.assertEqual(km.HORIZONS, (1, 5, 20, 60))

        table = km.kaplan_meier_table(T30_26_OBSERVATIONS)
        horizons = km.survival_at_horizons(table)
        self.assertEqual(set(horizons), {1, 5, 20, 60})
        self.assertAlmostEqual(horizons[1], 5 / 6)
        # Maximale Beobachtungszeit ist 4: S(5) wird nicht fortgeschrieben.
        self.assertIsNone(horizons[5])
        self.assertIsNone(horizons[20])
        self.assertIsNone(horizons[60])

        # Kleinstes k mit S(k) <= 0,5: S(2) = 0,5.
        self.assertEqual(km.median_survival(table), 2)

    def test_empty_input_yields_empty_table_no_horizons_no_median(self):
        table = km.kaplan_meier_table([])
        self.assertEqual(table, [])
        self.assertEqual(
            km.survival_at_horizons(table),
            {1: None, 5: None, 20: None, 60: None},
        )
        self.assertIsNone(km.median_survival(table))

    def test_gap_without_counts_keeps_survival_and_at_risk(self):
        table = km.kaplan_meier_table([(1, True), (3, True)])
        self.assertEqual([row["k"] for row in table], [1, 2, 3])
        self.assertEqual([row["at_risk"] for row in table], [2, 1, 1])
        self.assertEqual([row["n_events"] for row in table], [1, 0, 1])
        self.assertEqual(
            [row["n_censored_at_k"] for row in table], [0, 0, 0]
        )
        for row, expected in zip(table, (0.5, 0.5, 0.0)):
            with self.subTest(k=row["k"]):
                self.assertAlmostEqual(row["survival"], expected)
        self.assertEqual(km.median_survival(table), 1)

    def test_observations_from_records_maps_ko_and_censored(self):
        records = [
            self._record(True, False, 1, 4),
            self._record(True, False, 2, 4),
            self._record(True, False, 2, 4),
            self._record(False, True, None, 2),
            self._record(True, False, 3, 4),
            self._record(False, True, None, 4),
        ]
        observations = km.observations_from_records(records)
        self.assertEqual(observations, T30_26_OBSERVATIONS)

        # Die so abgeleitete Eingabe reproduziert die T30.26-Kurve.
        table = km.kaplan_meier_table(observations)
        self.assertEqual([row["at_risk"] for row in table], [6, 5, 2, 1])
        self.assertEqual(km.median_survival(table), 2)

    def test_invalid_inputs_are_rejected(self):
        for observations in ([(0, True)], [(-3, False)], [(2.5, True)]):
            with self.subTest(observations=observations):
                with self.assertRaises(ValueError):
                    km.kaplan_meier_table(observations)

        with self.assertRaises(ValueError):
            km.survival_at_horizons([], horizons=(0,))

        with self.assertRaises(ValueError):
            km.observations_from_records(
                [self._record(True, False, None, 4)]
            )
        with self.assertRaises(ValueError):
            km.observations_from_records([self._record(True, True, 1, 1)])
        with self.assertRaises(ValueError):
            km.observations_from_records(
                [self._record(False, False, None, 1)]
            )


if __name__ == "__main__":
    unittest.main()
