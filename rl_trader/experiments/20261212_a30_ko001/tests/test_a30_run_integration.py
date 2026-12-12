import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_data as kd  # noqa: E402
import run_a30_ko as runner  # noqa: E402


MINI_FILENAME = "AAPL_5Min_tool.csv"
MINI_CONTENT = (
    "t,o,h,l\n"
    "2026-01-05 09:30:00,100,101,99\n"
    "2026-01-05 09:35:00,100,106,94\n"
)
OUTPUT_FILES = (
    "a30_per_entry.csv",
    "a30_summary_primary.csv",
    "a30_summary_by_ticker.csv",
    "a30_summary_pooled_bars.csv",
    "a30_survival_primary.csv",
    "a30_survival_by_ticker_horizons.csv",
)


def write_mini_raw(root):
    """1 Ticker x 1 Zeitrahmen, 2 Bars mit handgerechnetem Bruch (T30.29)."""
    raw_dir = Path(root) / "raw_data"
    raw_dir.mkdir(parents=True)
    (raw_dir / MINI_FILENAME).write_text(MINI_CONTENT, encoding="utf-8")
    return raw_dir


def run_mini(root):
    root = Path(root)
    raw_dir = write_mini_raw(root)
    output_dir = root / "results"
    manifest_path = root / "data_manifest.json"
    result = runner.run_a30(
        raw_dir=raw_dir,
        output_dir=output_dir,
        manifest_path=manifest_path,
        expected_filenames=(MINI_FILENAME,),
    )
    return raw_dir, output_dir, manifest_path, result


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def as_bool(text):
    return text == "True"


class A30RunIntegrationTests(unittest.TestCase):
    def test_t30_29_mini_end_to_end_with_hand_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_dir, output_dir, manifest_path, result = run_mini(temp_dir)

            for filename in OUTPUT_FILES:
                self.assertTrue((output_dir / filename).is_file(), filename)
            self.assertTrue(manifest_path.is_file())
            self.assertEqual(result["n_files"], 1)
            self.assertEqual(result["n_per_entry"], 16)

            per_entry = read_csv(output_dir / "a30_per_entry.csv")
            # 2 Bars x 8 Kombinationen; Reihenfolge: entry_idx, long vor
            # short, Hebel aufsteigend.
            self.assertEqual(len(per_entry), 16)
            self.assertEqual(
                [
                    (
                        int(row["entry_idx"]),
                        row["direction"],
                        int(row["leverage"]),
                    )
                    for row in per_entry
                ],
                [
                    (idx, direction, leverage)
                    for idx in (0, 1)
                    for direction in ("long", "short")
                    for leverage in (20, 30, 40, 50)
                ],
            )
            # Handwerte: Einstieg 0 (Open 100) bricht fuer jeden Hebel und
            # beide Richtungen erst in Bar 1 (Low 94 / High 106);
            # Einstieg 1 (Open 100) bricht sofort in Bar 1 selbst.
            for row in per_entry:
                self.assertTrue(as_bool(row["ko"]), row)
                self.assertFalse(as_bool(row["censored"]), row)
            first_long20 = per_entry[0]
            self.assertEqual(first_long20["ticker"], "AAPL")
            self.assertEqual(first_long20["timeframe"], "5Min")
            self.assertAlmostEqual(float(first_long20["barrier_price"]), 95.0)
            self.assertEqual(int(first_long20["ko_idx"]), 1)
            self.assertEqual(int(first_long20["bars_to_ko"]), 2)
            self.assertEqual(int(first_long20["elapsed_min"]), 10)
            self.assertEqual(int(first_long20["elapsed_trading_min"]), 10)
            first_short50 = per_entry[7]
            self.assertAlmostEqual(float(first_short50["barrier_price"]), 102.0)
            self.assertEqual(int(first_short50["bars_to_ko"]), 2)
            last_long50 = per_entry[11]
            self.assertAlmostEqual(float(last_long50["barrier_price"]), 98.0)
            self.assertEqual(int(last_long50["ko_idx"]), 1)
            self.assertEqual(int(last_long50["bars_to_ko"]), 1)
            self.assertEqual(int(last_long50["elapsed_min"]), 5)
            self.assertEqual(int(last_long50["obs_bars"]), 1)

            primary = read_csv(output_dir / "a30_summary_primary.csv")
            self.assertEqual(len(primary), 8)
            for row in primary:
                self.assertEqual(int(row["n_einstiege"]), 2)
                self.assertEqual(int(row["n_ko"]), 2)
                self.assertEqual(int(row["n_censored"]), 0)
                self.assertAlmostEqual(float(row["ko_share"]), 1.0)
                self.assertAlmostEqual(float(row["anteil_ko_le_1"]), 0.5)
                self.assertAlmostEqual(float(row["anteil_ko_le_5"]), 1.0)
                self.assertAlmostEqual(float(row["anteil_ko_le_20"]), 1.0)
                self.assertAlmostEqual(float(row["anteil_ko_le_60"]), 1.0)
                # KO-Dauern [2, 1] Kerzen bzw. [10, 5] Minuten.
                self.assertAlmostEqual(float(row["bars_to_ko_median"]), 1.5)
                self.assertAlmostEqual(float(row["bars_to_ko_mean"]), 1.5)
                self.assertAlmostEqual(float(row["elapsed_min_median"]), 7.5)

            by_ticker = read_csv(output_dir / "a30_summary_by_ticker.csv")
            self.assertEqual(len(by_ticker), 8)
            self.assertTrue(all(row["ticker"] == "AAPL" for row in by_ticker))

            pooled = read_csv(output_dir / "a30_summary_pooled_bars.csv")
            self.assertEqual(len(pooled), 8)
            for row in pooled:
                self.assertAlmostEqual(float(row["bars_to_ko_median"]), 1.5)
                # Minuten ueber Zeitrahmen nicht mischbar: leer (None).
                self.assertEqual(row["elapsed_min_median"], "")

            survival = read_csv(output_dir / "a30_survival_primary.csv")
            self.assertEqual(len(survival), 16)
            long20 = [
                row
                for row in survival
                if row["leverage"] == "20"
                and row["timeframe"] == "5Min"
                and row["direction"] == "long"
            ]
            self.assertEqual([int(row["k"]) for row in long20], [1, 2])
            self.assertEqual([int(row["at_risk"]) for row in long20], [2, 1])
            self.assertEqual([int(row["n_events"]) for row in long20], [1, 1])
            self.assertAlmostEqual(float(long20[0]["survival"]), 0.5)
            self.assertAlmostEqual(float(long20[1]["survival"]), 0.0)

            horizons = read_csv(
                output_dir / "a30_survival_by_ticker_horizons.csv"
            )
            self.assertEqual(len(horizons), 8)
            for row in horizons:
                self.assertAlmostEqual(float(row["survival_1"]), 0.5)
                # Max. Beobachtungszeit ist 2: keine Fortschreibung.
                self.assertEqual(row["survival_5"], "")
                self.assertEqual(row["survival_20"], "")
                self.assertEqual(row["survival_60"], "")
                self.assertEqual(int(row["median_survival"]), 1)

            manifest_text = manifest_path.read_text(encoding="utf-8")
            manifest = json.loads(manifest_text)
            self.assertEqual(manifest["config_version"], runner.CONFIG_VERSION)
            self.assertEqual(
                manifest["conventions_version"], runner.CONVENTIONS_VERSION
            )
            self.assertEqual(manifest["n_files"], 1)
            self.assertEqual(manifest["total_n_bars"], 2)
            self.assertEqual(len(manifest["files"]), 1)
            entry = manifest["files"][0]
            self.assertEqual(entry["filename"], MINI_FILENAME)
            self.assertEqual(entry["ticker"], "AAPL")
            self.assertEqual(entry["timeframe"], "5Min")
            self.assertEqual(entry["rows_raw"], 2)
            self.assertEqual(entry["n_bars"], 2)
            self.assertTrue(entry["first_timestamp"].startswith("2026-01-05T09:30"))
            self.assertTrue(entry["last_timestamp"].startswith("2026-01-05T09:35"))
            self.assertEqual(
                entry["sha256"],
                hashlib.sha256((raw_dir / MINI_FILENAME).read_bytes()).hexdigest(),
            )
            # Keine Wall-Clock und keine absoluten Pfade im Manifest.
            self.assertNotIn("generated_at", manifest)
            self.assertNotIn(str(raw_dir), manifest_text)
            self.assertNotIn(temp_dir, manifest_text)

    def test_t30_30_real_inventory_27_files_x_2000_rows(self):
        raw_dir = kd.resolve_raw_dir()
        entries = kd.inventory_raw_data(raw_dir)

        self.assertEqual(len(entries), 27)
        self.assertEqual(
            {entry.filename for entry in entries}, set(kd.EXPECTED_FILENAMES)
        )
        for entry in entries:
            with self.subTest(filename=entry.filename):
                self.assertEqual(entry.rows_raw, 2000)
                self.assertEqual(entry.n_bars, 2000)
                self.assertEqual(entry.rows_dropped_nat, 0)
                self.assertEqual(entry.rows_dropped_duplicate_t, 0)
                self.assertEqual(len(entry.sha256), 64)
                self.assertEqual(
                    entry.sha256,
                    hashlib.sha256((raw_dir / entry.filename).read_bytes()).hexdigest(),
                )
                series = kd.load_series(raw_dir / entry.filename)
                self.assertEqual(series.n_bars, 2000)
                self.assertTrue(
                    all(a < b for a, b in zip(series.t, series.t[1:]))
                )

    def test_t30_31_summenprobe_summary_gegen_per_entry_fixture(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _raw_dir, output_dir, manifest_path, _result = run_mini(temp_dir)
            per_entry = read_csv(output_dir / "a30_per_entry.csv")
            primary = read_csv(output_dir / "a30_summary_primary.csv")
            by_ticker = read_csv(output_dir / "a30_summary_by_ticker.csv")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            def recompute(rows):
                ko_rows = [row for row in rows if as_bool(row["ko"])]
                n = len(rows)
                result = {
                    "n_einstiege": n,
                    "n_ko": len(ko_rows),
                    "n_censored": sum(
                        1 for row in rows if as_bool(row["censored"])
                    ),
                }
                for threshold in (1, 5, 20, 60):
                    result[f"anteil_ko_le_{threshold}"] = sum(
                        1
                        for row in ko_rows
                        if int(row["bars_to_ko"]) <= threshold
                    ) / n
                return result

            def check(summary_rows, key_fields):
                for row in summary_rows:
                    key = tuple(row[field] for field in key_fields)
                    group = [
                        entry
                        for entry in per_entry
                        if tuple(entry[field] for field in key_fields) == key
                    ]
                    expected = recompute(group)
                    for field, value in expected.items():
                        if field.startswith("anteil"):
                            self.assertAlmostEqual(
                                float(row[field]), value, places=12
                            )
                        else:
                            self.assertEqual(int(row[field]), value, (key, field))

            check(primary, ("leverage", "timeframe", "direction"))
            check(by_ticker, ("ticker", "timeframe", "direction", "leverage"))

            # Primaerwerte = Summe der Tickerwerte je Schluessel.
            for row in primary:
                parts = [
                    item
                    for item in by_ticker
                    if item["leverage"] == row["leverage"]
                    and item["timeframe"] == row["timeframe"]
                    and item["direction"] == row["direction"]
                ]
                for field in ("n_einstiege", "n_ko", "n_censored"):
                    self.assertEqual(
                        int(row[field]),
                        sum(int(part[field]) for part in parts),
                    )

            self.assertEqual(
                len(per_entry), manifest["total_n_bars"] * 8
            )

    def test_t30_32_determinism_two_fixture_runs_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            outputs = []
            for run_name in ("lauf1", "lauf2"):
                root = Path(temp_dir) / run_name
                _raw_dir, output_dir, manifest_path, _result = run_mini(root)
                outputs.append((output_dir, manifest_path))

            (dir1, manifest1), (dir2, manifest2) = outputs
            for filename in OUTPUT_FILES:
                with self.subTest(filename=filename):
                    self.assertEqual(
                        (dir1 / filename).read_bytes(),
                        (dir2 / filename).read_bytes(),
                    )
            self.assertEqual(
                manifest1.read_bytes(), manifest2.read_bytes()
            )

    def test_t30_33_fail_closed_without_partial_summary(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            raw_dir = write_mini_raw(root)
            output_dir = root / "results"
            manifest_path = root / "data_manifest.json"

            with self.assertRaisesRegex(kd.KoDataError, r"MSFT_5Min_tool\.csv"):
                runner.run_a30(
                    raw_dir=raw_dir,
                    output_dir=output_dir,
                    manifest_path=manifest_path,
                    expected_filenames=(MINI_FILENAME, "MSFT_5Min_tool.csv"),
                )

            self.assertFalse(output_dir.exists())
            self.assertFalse((output_dir / "a30_summary_primary.csv").exists())
            self.assertFalse(manifest_path.exists())


if __name__ == "__main__":
    unittest.main()
