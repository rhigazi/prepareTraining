import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import make_a30_report as report_gen  # noqa: E402


TIMEFRAMES = ("5Min", "15Min", "1Hour")
TF_MINUTES = {"5Min": 5, "15Min": 15, "1Hour": 60}
LEVERAGES = (20, 30, 40, 50)
DIRECTIONS = ("long", "short")

# Handwerte der Fixture (1 Ticker AAA, je Zeitrahmen 10 Bars):
# n_einstiege je Primaergruppe = 10; KO-Anzahl je Richtung/Hebel s. u.
N_KO_LONG = {20: 2, 30: 4, 40: 6, 50: 8}
N_KO_SHORT = {20: 3, 30: 5, 40: 7, 50: 9}
MEDIAN_BARS = {20: 40, 30: 30, 40: 20, 50: 10}
ANTEIL_LE_60_LONG = {20: 0.1, 30: 0.3, 40: 0.4, 50: 0.6}

PRIMARY_FIELDS = [
    "leverage", "timeframe", "direction", "n_einstiege", "n_ko",
    "n_censored", "ko_share", "censored_share", "anteil_ko_le_1",
    "anteil_ko_le_5", "anteil_ko_le_20", "anteil_ko_le_60",
    "bars_to_ko_mean", "bars_to_ko_median", "bars_to_ko_p10",
    "bars_to_ko_p25", "bars_to_ko_p75", "bars_to_ko_p90",
    "elapsed_min_mean", "elapsed_min_median", "elapsed_min_p10",
    "elapsed_min_p25", "elapsed_min_p75", "elapsed_min_p90",
]
BY_TICKER_FIELDS = ["ticker"] + PRIMARY_FIELDS
POOLED_FIELDS = [f for f in PRIMARY_FIELDS if f not in ("ticker", "timeframe")]
PER_ENTRY_FIELDS = [
    "ticker", "timeframe", "entry_idx", "entry_time", "entry_open",
    "direction", "leverage", "barrier_price", "ko", "censored", "ko_idx",
    "ko_time", "bars_to_ko", "elapsed_min", "elapsed_trading_min",
    "obs_bars", "obs_elapsed_min", "obs_trading_min",
]
SURVIVAL_FIELDS = [
    "leverage", "timeframe", "direction", "k", "at_risk", "n_events",
    "n_censored_at_k", "survival",
]
HORIZON_FIELDS = [
    "ticker", "timeframe", "direction", "leverage", "survival_1",
    "survival_5", "survival_20", "survival_60", "median_survival",
]


def n_ko_for(direction, leverage):
    return (N_KO_LONG if direction == "long" else N_KO_SHORT)[leverage]


def summary_row(leverage, timeframe, direction, n_einstiege=10):
    minutes = TF_MINUTES[timeframe]
    n_ko = n_ko_for(direction, leverage) * (n_einstiege // 10)
    median_bars = MEDIAN_BARS[leverage]
    le60 = ANTEIL_LE_60_LONG[leverage] + (0.1 if direction == "short" else 0.0)
    return {
        "leverage": leverage,
        "timeframe": timeframe,
        "direction": direction,
        "n_einstiege": n_einstiege,
        "n_ko": n_ko,
        "n_censored": n_einstiege - n_ko,
        "ko_share": n_ko / n_einstiege,
        "censored_share": (n_einstiege - n_ko) / n_einstiege,
        "anteil_ko_le_1": 0.0,
        "anteil_ko_le_5": {20: 0.0, 30: 0.1, 40: 0.2, 50: 0.3}[leverage],
        "anteil_ko_le_20": {20: 0.0, 30: 0.2, 40: 0.3, 50: 0.5}[leverage],
        "anteil_ko_le_60": min(le60, n_ko / n_einstiege),
        "bars_to_ko_mean": median_bars + 2,
        "bars_to_ko_median": median_bars,
        "bars_to_ko_p10": median_bars / 2,
        "bars_to_ko_p25": median_bars * 0.75,
        "bars_to_ko_p75": median_bars * 1.5,
        "bars_to_ko_p90": median_bars * 2,
        "elapsed_min_mean": (median_bars + 2) * minutes,
        "elapsed_min_median": median_bars * minutes,
        "elapsed_min_p10": median_bars * minutes / 2,
        "elapsed_min_p25": median_bars * minutes * 0.75,
        "elapsed_min_p75": median_bars * minutes * 1.5,
        "elapsed_min_p90": median_bars * minutes * 2,
    }


def write_csv(path, fields, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_fixture(root):
    """Mini-'Experimentbaum': 1 Ticker x 3 Zeitrahmen x 10 Bars = 30 Bars.

    Per-Entry = 30 Bars x 8 = 240 Zeilen; Primaergruppen = 24 x 10 Einstiege.
    """
    root = Path(root)
    results_dir = root / "results"
    results_dir.mkdir(parents=True)

    primary_rows = []
    by_ticker_rows = []
    survival_rows = []
    horizon_rows = []
    per_entry_rows = []
    for leverage in LEVERAGES:
        for timeframe in TIMEFRAMES:
            minutes = TF_MINUTES[timeframe]
            for direction in DIRECTIONS:
                row = summary_row(leverage, timeframe, direction)
                primary_rows.append(row)
                by_ticker_rows.append({"ticker": "AAA", **row})
                step = {20: 0.05, 30: 0.1, 40: 0.15, 50: 0.2}[leverage]
                median_survival = ""
                for k in (1, 2, 3):
                    survival = 1 - k * step
                    if median_survival == "" and survival <= 0.5:
                        median_survival = k
                    survival_rows.append({
                        "leverage": leverage,
                        "timeframe": timeframe,
                        "direction": direction,
                        "k": k,
                        "at_risk": 10,
                        "n_events": 1,
                        "n_censored_at_k": 0,
                        "survival": survival,
                    })
                horizon_rows.append({
                    "ticker": "AAA",
                    "timeframe": timeframe,
                    "direction": direction,
                    "leverage": leverage,
                    "survival_1": 1 - step,
                    "survival_5": "",
                    "survival_20": "",
                    "survival_60": "",
                    "median_survival": median_survival,
                })
                for entry_idx in range(10):
                    ko = entry_idx < n_ko_for(direction, leverage)
                    bars = (entry_idx % 5) + 1 if ko else ""
                    per_entry_rows.append({
                        "ticker": "AAA",
                        "timeframe": timeframe,
                        "entry_idx": entry_idx,
                        "entry_time": "2026-01-01 09:30:00+00:00",
                        "entry_open": 100,
                        "direction": direction,
                        "leverage": leverage,
                        "barrier_price": 100 * (1 - 1 / leverage)
                        if direction == "long" else 100 * (1 + 1 / leverage),
                        "ko": str(ko),
                        "censored": str(not ko),
                        "ko_idx": entry_idx if ko else "",
                        "ko_time": "" if not ko else "2026-01-01 10:00:00+00:00",
                        "bars_to_ko": bars,
                        "elapsed_min": bars * minutes if ko else "",
                        "elapsed_trading_min": bars * minutes if ko else "",
                        "obs_bars": 10 - entry_idx,
                        "obs_elapsed_min": (10 - entry_idx) * minutes,
                        "obs_trading_min": (10 - entry_idx) * minutes,
                    })

    pooled_rows = []
    for leverage in LEVERAGES:
        for direction in DIRECTIONS:
            parts = [
                r for r in primary_rows
                if r["leverage"] == leverage and r["direction"] == direction
            ]
            row = summary_row(leverage, "5Min", direction, n_einstiege=30)
            row.pop("timeframe")  # gepoolte Ebene hat kein Zeitrahmen-Feld
            # n_ko/Anteile aus den drei Zeitrahmen-Summanden (je 10 Einstiege).
            row["n_ko"] = sum(int(p["n_ko"]) for p in parts)
            row["n_censored"] = 30 - row["n_ko"]
            row["ko_share"] = row["n_ko"] / 30
            row["censored_share"] = row["n_censored"] / 30
            for field in ("anteil_ko_le_1", "anteil_ko_le_5",
                          "anteil_ko_le_20", "anteil_ko_le_60"):
                row[field] = sum(float(p[field]) for p in parts) / 3
            for field in PRIMARY_FIELDS:
                if field.startswith("elapsed_min"):
                    row[field] = ""
            pooled_rows.append(row)

    write_csv(results_dir / "a30_summary_primary.csv", PRIMARY_FIELDS, primary_rows)
    write_csv(
        results_dir / "a30_summary_by_ticker.csv", BY_TICKER_FIELDS, by_ticker_rows
    )
    write_csv(
        results_dir / "a30_summary_pooled_bars.csv", POOLED_FIELDS, pooled_rows
    )
    write_csv(results_dir / "a30_survival_primary.csv", SURVIVAL_FIELDS, survival_rows)
    write_csv(
        results_dir / "a30_survival_by_ticker_horizons.csv",
        HORIZON_FIELDS,
        horizon_rows,
    )
    write_csv(results_dir / "a30_per_entry.csv", PER_ENTRY_FIELDS, per_entry_rows)

    manifest = {
        "config_version": "a30_ko001-config-v1",
        "conventions_version": "a30_ko001-conventions-v1",
        "n_files": 3,
        "total_n_bars": 30,
        "total_rows_raw": 30,
        "total_rows_dropped_nat": 0,
        "total_rows_dropped_duplicate_t": 0,
        "files": [
            {
                "filename": f"AAA_{tf}_tool.csv",
                "ticker": "AAA",
                "timeframe": tf,
                "rows_raw": 10,
                "n_bars": 10,
                "rows_dropped_nat": 0,
                "rows_dropped_duplicate_t": 0,
                "first_timestamp": "2026-01-01T09:30:00+00:00",
                "last_timestamp": "2026-01-01T10:15:00+00:00",
                "sha256": chr(97 + i) * 64,
            }
            for i, tf in enumerate(TIMEFRAMES)
        ],
    }
    manifest_path = root / "data_manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return results_dir, manifest_path


class A30ReportTests(unittest.TestCase):
    def run_fixture_report(self, root, reports_name="reports"):
        results_dir, manifest_path = write_fixture(root)
        reports_dir = Path(root) / reports_name
        result = report_gen.run_report(
            results_dir=results_dir,
            manifest_path=manifest_path,
            reports_dir=reports_dir,
        )
        return results_dir, manifest_path, reports_dir, result

    def test_report_and_pngs_from_fixture_match_hand_sums(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            results_dir, _manifest, reports_dir, result = self.run_fixture_report(
                temp_dir
            )

            # Summenprobe gegen die Fixture-Per-Entry: 240 Zeilen, 24 Gruppen.
            self.assertEqual(result["probe"]["total_rows"], 240)
            self.assertEqual(result["probe"]["groups_checked"], 24)

            # Unabhaengige Nachzaehlung einer Gruppe aus per_entry.
            with (results_dir / "a30_per_entry.csv").open(
                newline="", encoding="utf-8"
            ) as handle:
                per_entry = list(csv.DictReader(handle))
            gruppe = [
                r for r in per_entry
                if r["leverage"] == "50" and r["timeframe"] == "1Hour"
                and r["direction"] == "short"
            ]
            self.assertEqual(len(gruppe), 10)
            self.assertEqual(sum(r["ko"] == "True" for r in gruppe), 9)

            # MD + alle PNGs entstehen; PNGs tragen die PNG-Signatur.
            report_path = result["report_path"]
            self.assertTrue(report_path.is_file())
            expected_figs = {
                report_gen.FIG_SURVIVAL,
                report_gen.FIG_MEDIAN,
                report_gen.FIG_MEDIAN_MINUTES,
                report_gen.FIG_KO_SHARE,
            }
            self.assertEqual(set(result["fig_files"]), expected_figs)
            for name in expected_figs:
                png = reports_dir / "figs" / name
                self.assertTrue(png.is_file(), name)
                self.assertTrue(png.read_bytes().startswith(b"\x89PNG"), name)
                self.assertGreater(png.stat().st_size, 1000, name)

            # Generator nutzt NBSP vor "%" (Typografie); für die Suche normalisieren.
            text = report_path.read_text(encoding="utf-8").replace("\xa0", " ")
            # Handwerte: Hebel 50/1Hour/Short: 9 KO von 10 (90,00 %),
            # Median 10 Kerzen / 600 Kalender-Minuten (nur die 9 KO-Faelle).
            self.assertIn(
                "Von 10 Einstiegen kam es bei 9 zum KO (90,00 %), "
                "1 blieben zensiert (10,00 % von 10)",
                text,
            )
            self.assertIn(
                "Median 10 Kerzen / 600 Kalender-Minuten", text
            )
            # Handwerte: Hebel 20/5Min/Long: 2 KO von 10 (20,00 %),
            # Median 40 Kerzen / 200 Kalender-Minuten.
            self.assertIn(
                "Von 10 Einstiegen kam es bei 2 zum KO (20,00 %)", text
            )
            self.assertIn("Median 40 Kerzen / 200 Kalender-Minuten", text)
            # Datenlage aus dem Fixture-Manifest (keine Echtzahlen hartcodiert).
            self.assertIn("AAA_5Min_tool.csv", text)
            self.assertIn("a" * 64, text)
            self.assertNotIn("54.000", text)
            self.assertNotIn("432.000", text)

    def test_markdown_deterministic_on_second_run(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            results_dir, manifest_path = write_fixture(Path(temp_dir) / "baum")
            reports1 = Path(temp_dir) / "reports1"
            reports2 = Path(temp_dir) / "reports2"
            result1 = report_gen.run_report(
                results_dir=results_dir,
                manifest_path=manifest_path,
                reports_dir=reports1,
            )
            result2 = report_gen.run_report(
                results_dir=results_dir,
                manifest_path=manifest_path,
                reports_dir=reports2,
            )
            self.assertEqual(
                result1["report_path"].read_bytes(),
                result2["report_path"].read_bytes(),
            )
            self.assertEqual(
                set(result1["fig_files"]), set(result2["fig_files"])
            )

    def test_summenprobe_failure_writes_no_report(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            results_dir, manifest_path = write_fixture(temp_dir)
            per_entry_path = results_dir / "a30_per_entry.csv"
            with per_entry_path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
                fields = list(rows[0].keys())
            # Ein KO-Flag kippen: Summary-Zaehlung stimmt dann nicht mehr.
            for row in rows:
                if row["ko"] == "True":
                    row["ko"] = "False"
                    row["censored"] = "True"
                    break
            write_csv(per_entry_path, fields, rows)

            reports_dir = Path(temp_dir) / "reports"
            with self.assertRaises(RuntimeError):
                report_gen.run_report(
                    results_dir=results_dir,
                    manifest_path=manifest_path,
                    reports_dir=reports_dir,
                )
            self.assertFalse((reports_dir / "a30_ko_report.md").exists())

    def test_missing_matplotlib_still_writes_report_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            results_dir, manifest_path = write_fixture(temp_dir)
            reports_dir = Path(temp_dir) / "reports"
            with mock.patch.object(report_gen, "plt", None):
                result = report_gen.run_report(
                    results_dir=results_dir,
                    manifest_path=manifest_path,
                    reports_dir=reports_dir,
                )
            self.assertEqual(result["fig_files"], [])
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("Offener Punkt: Grafiken fehlen", text)
            self.assertFalse(
                (reports_dir / "figs" / report_gen.FIG_SURVIVAL).exists()
            )


if __name__ == "__main__":
    unittest.main()
