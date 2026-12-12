import sys
import unittest
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_aggregate as agg  # noqa: E402


# Feldreihenfolge der Summary-Zeilen (Plan §1.2/§1.3, in P3 verriegelt).
COUNTS_AND_SHARES_FIELDS = [
    "n_einstiege",
    "n_ko",
    "n_censored",
    "ko_share",
    "censored_share",
    "anteil_ko_le_1",
    "anteil_ko_le_5",
    "anteil_ko_le_20",
    "anteil_ko_le_60",
]
BARS_LAGE_FIELDS = [
    "bars_to_ko_mean",
    "bars_to_ko_median",
    "bars_to_ko_p10",
    "bars_to_ko_p25",
    "bars_to_ko_p75",
    "bars_to_ko_p90",
]
ELAPSED_LAGE_FIELDS = [
    "elapsed_min_mean",
    "elapsed_min_median",
    "elapsed_min_p10",
    "elapsed_min_p25",
    "elapsed_min_p75",
    "elapsed_min_p90",
]
PRIMARY_FIELDS = (
    ["leverage", "timeframe", "direction"]
    + COUNTS_AND_SHARES_FIELDS
    + BARS_LAGE_FIELDS
    + ELAPSED_LAGE_FIELDS
)
BY_TICKER_FIELDS = (
    ["ticker", "timeframe", "direction", "leverage"]
    + COUNTS_AND_SHARES_FIELDS
    + BARS_LAGE_FIELDS
    + ELAPSED_LAGE_FIELDS
)
POOLED_BARS_FIELDS = (
    ["leverage", "direction"]
    + COUNTS_AND_SHARES_FIELDS
    + BARS_LAGE_FIELDS
    + ELAPSED_LAGE_FIELDS
)


def make_record(
    ticker="AAPL",
    timeframe="5Min",
    direction="long",
    leverage=20,
    bars_to_ko=None,
    elapsed_min=None,
):
    is_ko = bars_to_ko is not None
    return {
        "ticker": ticker,
        "timeframe": timeframe,
        "direction": direction,
        "leverage": leverage,
        "ko": is_ko,
        "censored": not is_ko,
        "bars_to_ko": bars_to_ko,
        "elapsed_min": elapsed_min if is_ko else None,
    }


class KoAggregateTests(unittest.TestCase):
    def test_t30_21_percentiles_and_median_of_ko_durations_1_to_10(self):
        records = [
            make_record(bars_to_ko=bars, elapsed_min=bars * 5)
            for bars in range(1, 11)
        ]

        rows = agg.summarize_primary(records)

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(list(row.keys()), PRIMARY_FIELDS)
        self.assertEqual(row["leverage"], 20)
        self.assertEqual(row["timeframe"], "5Min")
        self.assertEqual(row["direction"], "long")
        self.assertEqual(row["n_einstiege"], 10)
        self.assertEqual(row["n_ko"], 10)
        self.assertEqual(row["n_censored"], 0)
        self.assertAlmostEqual(row["ko_share"], 1.0, places=12)
        self.assertAlmostEqual(row["censored_share"], 0.0, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_1"], 0.1, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_5"], 0.5, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_20"], 1.0, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_60"], 1.0, places=12)

        # Handwerte, lineare Interpolation (numpy.percentile, Methode linear).
        self.assertAlmostEqual(row["bars_to_ko_median"], 5.5, places=12)
        self.assertAlmostEqual(row["bars_to_ko_mean"], 5.5, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p10"], 1.9, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p25"], 3.25, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p75"], 7.75, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p90"], 9.1, places=12)

        # Minuten aus elapsed_min derselben KO-Teilmenge: 5, 10, ..., 50.
        self.assertAlmostEqual(row["elapsed_min_median"], 27.5, places=12)
        self.assertAlmostEqual(row["elapsed_min_mean"], 27.5, places=12)
        self.assertAlmostEqual(row["elapsed_min_p10"], 9.5, places=12)
        self.assertAlmostEqual(row["elapsed_min_p25"], 16.25, places=12)
        self.assertAlmostEqual(row["elapsed_min_p75"], 38.75, places=12)
        self.assertAlmostEqual(row["elapsed_min_p90"], 45.5, places=12)

    def test_t30_22_denominator_and_ko_only_location_values(self):
        records = [
            make_record(bars_to_ko=1, elapsed_min=5),
            make_record(bars_to_ko=5, elapsed_min=25),
            make_record(),
            make_record(),
        ]

        rows = agg.summarize_primary(records)

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["n_einstiege"], 4)
        self.assertEqual(row["n_ko"], 2)
        self.assertEqual(row["n_censored"], 2)
        self.assertAlmostEqual(row["ko_share"], 0.5, places=12)
        self.assertAlmostEqual(row["censored_share"], 0.5, places=12)

        # Lagewerte nur aus den 2 KO-Fällen [1, 5] bzw. [5, 25].
        self.assertAlmostEqual(row["bars_to_ko_median"], 3.0, places=12)
        self.assertAlmostEqual(row["bars_to_ko_mean"], 3.0, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p10"], 1.4, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p25"], 2.0, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p75"], 4.0, places=12)
        self.assertAlmostEqual(row["bars_to_ko_p90"], 4.6, places=12)
        self.assertAlmostEqual(row["elapsed_min_median"], 15.0, places=12)
        self.assertAlmostEqual(row["elapsed_min_mean"], 15.0, places=12)
        self.assertAlmostEqual(row["elapsed_min_p10"], 7.0, places=12)
        self.assertAlmostEqual(row["elapsed_min_p25"], 10.0, places=12)
        self.assertAlmostEqual(row["elapsed_min_p75"], 20.0, places=12)
        self.assertAlmostEqual(row["elapsed_min_p90"], 23.0, places=12)

        # Anteile <= 1/5/20/60 mit Nenner n_einstiege (alle Einstiege).
        self.assertAlmostEqual(row["anteil_ko_le_1"], 0.25, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_5"], 0.5, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_20"], 0.5, places=12)
        self.assertAlmostEqual(row["anteil_ko_le_60"], 0.5, places=12)

    def test_t30_23_group_without_any_ko(self):
        records = [make_record(), make_record(), make_record()]

        rows = agg.summarize_primary(records)

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["n_einstiege"], 3)
        self.assertEqual(row["n_ko"], 0)
        self.assertEqual(row["n_censored"], 3)
        self.assertAlmostEqual(row["ko_share"], 0.0, places=12)
        self.assertAlmostEqual(row["censored_share"], 1.0, places=12)
        for field in (
            "anteil_ko_le_1",
            "anteil_ko_le_5",
            "anteil_ko_le_20",
            "anteil_ko_le_60",
        ):
            self.assertAlmostEqual(row[field], 0.0, places=12)
        for field in BARS_LAGE_FIELDS + ELAPSED_LAGE_FIELDS:
            self.assertIsNone(row[field], field)

    def test_t30_24_grouping_without_mixing_and_deterministic_order(self):
        # Bewusst unsortiert; AAPL/MSFT teilen den Primärschlüssel
        # (Hebel 20, 5Min, long), dürfen aber je Ticker nicht vermischt
        # werden. Primär entsteht erst durch Poolen über die Ticker.
        records = [
            make_record(ticker="MSFT", bars_to_ko=10, elapsed_min=50),
            make_record(ticker="AAPL", bars_to_ko=1, elapsed_min=5),
            make_record(ticker="MSFT"),
            make_record(ticker="AAPL", bars_to_ko=5, elapsed_min=25),
            make_record(
                ticker="AAPL", direction="short", bars_to_ko=2, elapsed_min=10
            ),
            make_record(
                ticker="AAPL", timeframe="15Min", bars_to_ko=4, elapsed_min=60
            ),
            make_record(
                ticker="AAPL", leverage=50, bars_to_ko=2, elapsed_min=10
            ),
        ]

        by_ticker = agg.summarize_by_ticker(records)

        self.assertEqual(len(by_ticker), 5)
        self.assertEqual(list(by_ticker[0].keys()), BY_TICKER_FIELDS)
        self.assertEqual(
            [
                (
                    row["ticker"],
                    row["timeframe"],
                    row["direction"],
                    row["leverage"],
                )
                for row in by_ticker
            ],
            [
                ("AAPL", "5Min", "long", 20),
                ("AAPL", "5Min", "long", 50),
                ("AAPL", "5Min", "short", 20),
                ("AAPL", "15Min", "long", 20),
                ("MSFT", "5Min", "long", 20),
            ],
        )
        aapl_5min_long20 = by_ticker[0]
        self.assertEqual(aapl_5min_long20["n_einstiege"], 2)
        self.assertEqual(aapl_5min_long20["n_ko"], 2)
        self.assertAlmostEqual(
            aapl_5min_long20["bars_to_ko_median"], 3.0, places=12
        )
        msft_5min_long20 = by_ticker[-1]
        self.assertEqual(msft_5min_long20["n_einstiege"], 2)
        self.assertEqual(msft_5min_long20["n_ko"], 1)
        self.assertEqual(msft_5min_long20["n_censored"], 1)
        self.assertAlmostEqual(
            msft_5min_long20["bars_to_ko_median"], 10.0, places=12
        )

        primary = agg.summarize_primary(records)

        self.assertEqual(len(primary), 4)
        self.assertEqual(list(primary[0].keys()), PRIMARY_FIELDS)
        self.assertNotIn("ticker", primary[0])
        self.assertEqual(
            [
                (row["leverage"], row["timeframe"], row["direction"])
                for row in primary
            ],
            [
                (20, "5Min", "long"),
                (20, "5Min", "short"),
                (20, "15Min", "long"),
                (50, "5Min", "long"),
            ],
        )
        pooled_over_tickers = primary[0]
        self.assertEqual(pooled_over_tickers["n_einstiege"], 4)
        self.assertEqual(pooled_over_tickers["n_ko"], 3)
        self.assertEqual(pooled_over_tickers["n_censored"], 1)
        self.assertAlmostEqual(pooled_over_tickers["ko_share"], 0.75, places=12)
        self.assertAlmostEqual(
            pooled_over_tickers["censored_share"], 0.25, places=12
        )
        # KO-Dauern gepoolt [1, 5, 10] -> Median 5, Mittel 16/3.
        self.assertAlmostEqual(
            pooled_over_tickers["bars_to_ko_median"], 5.0, places=12
        )
        self.assertAlmostEqual(
            pooled_over_tickers["bars_to_ko_mean"], 16 / 3, places=12
        )

        # Deterministisch: umgekehrte Eingabereihenfolge, gleiche Ausgabe.
        reversed_records = list(reversed(records))
        self.assertEqual(agg.summarize_by_ticker(reversed_records), by_ticker)
        self.assertEqual(agg.summarize_primary(reversed_records), primary)

    def test_t30_25_pooled_over_timeframes_has_only_bars_location_values(self):
        records = [
            make_record(timeframe="1Hour", bars_to_ko=3, elapsed_min=180),
            make_record(timeframe="5Min", bars_to_ko=1, elapsed_min=5),
            make_record(timeframe="15Min"),
            make_record(
                timeframe="5Min", direction="short", bars_to_ko=2, elapsed_min=10
            ),
        ]

        rows = agg.summarize_pooled_bars(records)

        self.assertEqual(len(rows), 2)
        self.assertEqual(list(rows[0].keys()), POOLED_BARS_FIELDS)
        self.assertEqual(
            [(row["leverage"], row["direction"]) for row in rows],
            [(20, "long"), (20, "short")],
        )
        self.assertNotIn("ticker", rows[0])
        self.assertNotIn("timeframe", rows[0])

        long20 = rows[0]
        self.assertEqual(long20["n_einstiege"], 3)
        self.assertEqual(long20["n_ko"], 2)
        self.assertEqual(long20["n_censored"], 1)
        self.assertAlmostEqual(long20["ko_share"], 2 / 3, places=12)
        self.assertAlmostEqual(long20["censored_share"], 1 / 3, places=12)
        self.assertAlmostEqual(long20["anteil_ko_le_1"], 1 / 3, places=12)
        self.assertAlmostEqual(long20["anteil_ko_le_5"], 2 / 3, places=12)
        self.assertAlmostEqual(long20["anteil_ko_le_20"], 2 / 3, places=12)
        self.assertAlmostEqual(long20["anteil_ko_le_60"], 2 / 3, places=12)

        # Kerzen-Lagewerte aus [1, 3]; Minutenfelder leer statt gemischt.
        self.assertAlmostEqual(long20["bars_to_ko_median"], 2.0, places=12)
        self.assertAlmostEqual(long20["bars_to_ko_mean"], 2.0, places=12)
        self.assertAlmostEqual(long20["bars_to_ko_p10"], 1.2, places=12)
        self.assertAlmostEqual(long20["bars_to_ko_p25"], 1.5, places=12)
        self.assertAlmostEqual(long20["bars_to_ko_p75"], 2.5, places=12)
        self.assertAlmostEqual(long20["bars_to_ko_p90"], 2.8, places=12)
        for field in ELAPSED_LAGE_FIELDS:
            self.assertIsNone(long20[field], field)

        # Deterministisch auch auf der gepoolten Ebene.
        self.assertEqual(
            agg.summarize_pooled_bars(list(reversed(records))), rows
        )


if __name__ == "__main__":
    unittest.main()
