import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_aggregate as agg  # noqa: E402
import ko_potential_curves as pot  # noqa: E402
import ko_timing_measure as tm  # noqa: E402
import run_a30b_timing as runmod  # noqa: E402


def hours(n, start="2026-01-05 14:00:00"):
    return pd.date_range(start, periods=n, freq="1h", tz="UTC")


def enriched(t, o, h, l, tf="1Hour", c=None):
    recs = tm.measure_timing_entries(t, o, h, l, tf, ticker="TEST",
                                     session_hours_per_day=6.0)
    return pot.enrich_potential(recs, o, h, l, c=c)


def one(records, entry_idx, direction, leverage):
    for r in records:
        if r["entry_idx"] == entry_idx and r["direction"] == direction and r["leverage"] == leverage:
            return r
    raise AssertionError("record not found")


class TestE6PotentialHandCases(unittest.TestCase):
    def test_long_peak_before_ko_with_close_end_price(self):
        # entry0=100, peak high 103 @2, KO @4 (low94 <=95), close[4]=94.5
        n = 6
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 102.0, 103.0, 102.0, 101.0, 100.0])
        l = np.array([99.0, 99.0, 100.0, 99.0, 94.0, 99.0])
        c = np.array([100.0, 101.0, 102.0, 101.0, 94.5, 100.0])
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertTrue(r["ko"])
        self.assertAlmostEqual(r["mfe_underlying_pct"], 3.0)
        self.assertAlmostEqual(r["mfe_leveraged_pct_gross"], 60.0)
        self.assertAlmostEqual(r["ko_dist_pct"], 5.0)
        self.assertAlmostEqual(r["mfe_vs_ko_ratio"], 0.6)
        self.assertAlmostEqual(r["end_result_underlying_pct"], -5.5)
        self.assertAlmostEqual(r["giveback_underlying_pct"], 8.5)
        self.assertAlmostEqual(r["giveback_leveraged_pct_gross"], 170.0)

    def test_short_peak_before_ko(self):
        # entry0=100 short 50x (barrier102, dist2%), trough low97 @2, KO @4 high102.5, close101
        n = 6
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 101.0, 100.0, 101.0, 102.5, 100.0])
        l = np.array([99.0, 98.0, 97.0, 98.0, 99.0, 99.0])
        c = np.array([100.0, 99.0, 98.0, 99.0, 101.0, 100.0])
        r = one(enriched(t, o, h, l, c=c), 0, "short", 50)
        self.assertTrue(r["ko"])
        self.assertAlmostEqual(r["mfe_underlying_pct"], 3.0)
        self.assertAlmostEqual(r["mfe_leveraged_pct_gross"], 150.0)
        self.assertAlmostEqual(r["mfe_vs_ko_ratio"], 1.5)
        self.assertAlmostEqual(r["end_result_underlying_pct"], -1.0)
        self.assertAlmostEqual(r["giveback_underlying_pct"], 4.0)
        self.assertAlmostEqual(r["giveback_leveraged_pct_gross"], 200.0)

    def test_ko_in_entry_bar(self):
        # KO in entry bar itself: window=[0..0], high101 -> mfe 1%, close99 -> end -1%
        t = hours(3)
        o = np.full(3, 100.0)
        h = np.array([101.0, 100.0, 100.0])
        l = np.array([97.0, 99.0, 99.0])  # <=98 barrier 50x long in bar0
        c = np.array([99.0, 100.0, 100.0])
        r = one(enriched(t, o, h, l, c=c), 0, "long", 50)
        self.assertEqual(r["bars_to_ko"], 1)
        self.assertAlmostEqual(r["mfe_underlying_pct"], 1.0)
        self.assertAlmostEqual(r["mfe_leveraged_pct_gross"], 50.0)
        self.assertAlmostEqual(r["mfe_vs_ko_ratio"], 0.5)
        self.assertAlmostEqual(r["giveback_underlying_pct"], 2.0)

    def test_peak_without_giveback_until_ko_close_at_peak(self):
        # peak high103 in KO bar and close103 -> giveback 0 (clipped >=0)
        t = hours(4)
        o = np.full(4, 100.0)
        h = np.array([101.0, 102.0, 103.0, 100.0])
        l = np.array([99.0, 99.0, 94.0, 99.0])  # KO @2 for long20
        c = np.array([100.0, 101.0, 103.0, 100.0])
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertAlmostEqual(r["mfe_underlying_pct"], 3.0)
        self.assertAlmostEqual(r["giveback_underlying_pct"], 0.0)
        self.assertAlmostEqual(r["giveback_leveraged_pct_gross"], 0.0)

    def test_censored_to_data_end_without_close_uses_open_proxy(self):
        # short, no KO (barrier105), trough95 @3, last open98 (c=None proxy)
        t = hours(6)
        o = np.array([100.0, 100.0, 100.0, 100.0, 99.0, 98.0])
        h = np.full(6, 101.0)
        l = np.array([99.0, 97.0, 96.0, 95.0, 97.0, 98.0])
        r = one(enriched(t, o, h, l), 0, "short", 20)
        self.assertTrue(r["censored"])
        self.assertAlmostEqual(r["mfe_underlying_pct"], 5.0)
        self.assertAlmostEqual(r["mfe_leveraged_pct_gross"], 100.0)
        self.assertAlmostEqual(r["end_result_underlying_pct"], 2.0)
        self.assertAlmostEqual(r["giveback_underlying_pct"], 3.0)
        self.assertEqual(r["end_price_source"], "o_proxy")

    def test_horizon_mfe_grows_and_caps_at_ko(self):
        # peak 106 @5, KO @7 (long20 low94). horizon1: high0=101 ->1%; horizon60: window capped at KO ->6%
        n = 10
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 100.0, 100.0, 100.0, 100.0, 106.0, 100.0, 100.0, 100.0, 100.0])
        l = np.full(n, 99.0); l[7] = 94.0
        recs = enriched(t, o, h, l)
        r = one(recs, 0, "long", 20)
        self.assertAlmostEqual(r["mfe_horizon_1_bars_pct"], 1.0)
        self.assertAlmostEqual(r["mfe_horizon_60_bars_pct"], 6.0)
        self.assertAlmostEqual(r["mfe_horizon_240_bars_pct"], 6.0)  # capped at ko_idx, not beyond


def pot_record(lev=20, tf="1Hour", direction="long", ko=True, mfe=3.0, bars_to_ko=10):
    dist = 100.0 / lev
    return {
        "ticker": "AAPL", "timeframe": tf, "direction": direction, "leverage": lev,
        "ko": ko, "censored": not ko, "bars_to_ko": bars_to_ko if ko else None,
        "session_hours_per_day": 6.0,
        "mfe_underlying_pct": mfe,
        "mfe_leveraged_pct_gross": lev * mfe,
        "ko_dist_pct": dist,
        "mfe_vs_ko_ratio": mfe / dist,
        "giveback_underlying_pct": 1.0,
        "giveback_leveraged_pct_gross": float(lev),
        **{f"mfe_horizon_{h}_bars_pct": mfe for h in pot.HORIZONS_BARS},
    }


class TestE6Aggregate(unittest.TestCase):
    def test_threshold_shares_denominator_all_entries(self):
        recs = [
            pot_record(mfe=0.4),          # <0.5%
            pot_record(mfe=1.0),          # >=1.0% (>= true), <2%
            pot_record(mfe=3.0, ko=False),  # censored still counts in denominator, reaches thresholds
            pot_record(mfe=5.0),
        ]
        rows = agg.summarize_potential_curves(recs)
        summary = [r for r in rows if r["record_type"] == "summary"][0]
        self.assertEqual(summary["n_einstiege"], 4)
        self.assertEqual(summary["n_ko"], 3)
        self.assertAlmostEqual(summary["anteil_mfe_ge_0_5pct"], 3 / 4)
        self.assertAlmostEqual(summary["anteil_mfe_ge_1_0pct"], 3 / 4)
        self.assertAlmostEqual(summary["anteil_mfe_ge_2_0pct"], 2 / 4)
        self.assertAlmostEqual(summary["anteil_mfe_ge_3_0pct"], 2 / 4)
        # lev20 dist=5%: rel thresholds 1.25/2.5/3.75/5.0
        self.assertAlmostEqual(summary["anteil_mfe_ge_0_25x_ko_dist"], 2 / 4)
        self.assertAlmostEqual(summary["anteil_mfe_ge_0_50x_ko_dist"], 2 / 4)
        self.assertAlmostEqual(summary["anteil_mfe_ge_1_00x_ko_dist"], 1 / 4)

    def test_relative_thresholds_scale_with_leverage(self):
        # lev50 dist=2%: mfe 1.0 reaches 0.5x but not 1.0x; mfe 2.0 reaches 1.0x
        recs = [pot_record(lev=50, mfe=1.0), pot_record(lev=50, mfe=2.0)]
        rows = agg.summarize_potential_curves(recs)
        s = [r for r in rows if r["record_type"] == "summary"][0]
        self.assertAlmostEqual(s["anteil_mfe_ge_0_50x_ko_dist"], 1.0)
        self.assertAlmostEqual(s["anteil_mfe_ge_1_00x_ko_dist"], 0.5)

    def test_no_ko_group_ko_subset_stats_none_all_present(self):
        recs = [pot_record(mfe=2.0, ko=False), pot_record(mfe=4.0, ko=False)]
        rows = agg.summarize_potential_curves(recs)
        s = [r for r in rows if r["record_type"] == "summary"][0]
        self.assertEqual(s["n_ko"], 0)
        self.assertAlmostEqual(s["ko_share"], 0.0)
        self.assertIsNone(s["mfe_underlying_pct_median_ko"])
        self.assertAlmostEqual(s["mfe_underlying_pct_median_all"], 3.0)
        self.assertAlmostEqual(s["mfe_leveraged_pct_gross_median_all"], 60.0)

    def test_time_curve_rows_cum_ko_and_horizon_mean(self):
        recs = [
            pot_record(mfe=3.0, bars_to_ko=1),
            pot_record(mfe=3.0, bars_to_ko=100),
            pot_record(mfe=3.0, ko=False),
        ]
        rows = agg.summarize_potential_curves(recs)
        time_rows = [r for r in rows if r["record_type"] == "time_curve"]
        self.assertEqual(len(time_rows), len(pot.HORIZONS_BARS))
        by_h = {int(r["horizon_bars"]): r for r in time_rows}
        self.assertAlmostEqual(by_h[1]["cum_ko_share"], 1 / 3)
        self.assertAlmostEqual(by_h[5]["cum_ko_share"], 1 / 3)
        self.assertAlmostEqual(by_h[240]["cum_ko_share"], 2 / 3)
        self.assertAlmostEqual(by_h[1]["horizon_trading_hours"], 1.0)  # 1Hour TF

    def test_gross_fields_are_leverage_scaled(self):
        recs = [pot_record(lev=30, mfe=2.0)]
        s = [r for r in agg.summarize_potential_curves(recs) if r["record_type"] == "summary"][0]
        self.assertAlmostEqual(s["mfe_leveraged_pct_gross_median_all"], 60.0)
        self.assertAlmostEqual(s["giveback_leveraged_pct_gross_median_all"], 30.0)
        self.assertAlmostEqual(s["mfe_vs_ko_ratio_median_all"], 2.0 / (100 / 30))


def write_tiny(root: Path):
    from datetime import datetime, timedelta
    raw = root / "raw_data"; raw.mkdir(parents=True)
    for fname, start, base in (("AAPL_1Hour_tool.csv", datetime(2026, 1, 5, 14, 30), 100),
                               ("NVDA_1Hour_tool.csv", datetime(2026, 1, 6, 14, 30), 50)):
        lines = ["t,o,h,l,c"]
        for i in range(12):
            ts = start + timedelta(hours=i)
            low = base - 4 if (base == 100 and i == 11) else base - 1
            lines.append(f"{ts:%Y-%m-%d %H:%M:%S},{base},{base+1},{low},{base}")
        (raw / fname).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return raw


class TestE6RunIntegration(unittest.TestCase):
    def test_determinism_overwrite_guard_and_potential_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = write_tiny(root)
            names = ("AAPL_1Hour_tool.csv", "NVDA_1Hour_tool.csv")
            out1, man1 = root / "o1", root / "m1.json"
            out2, man2 = root / "o2", root / "m2.json"
            runmod.run_a30b(raw, out1, man1, expected_filenames=names)
            runmod.run_a30b(raw, out2, man2, expected_filenames=names)
            for name in ("a30b_potential_curves.csv", "a30b_summary_primary.csv"):
                h1 = hashlib.sha256((out1 / name).read_bytes()).hexdigest()
                h2 = hashlib.sha256((out2 / name).read_bytes()).hexdigest()
                self.assertEqual(h1, h2, name)
            self.assertEqual(man1.read_bytes(), man2.read_bytes())
            rows = list(csv.DictReader((out1 / "a30b_potential_curves.csv").open(encoding="utf-8")))
            self.assertTrue(any(r["record_type"] == "summary" for r in rows))
            self.assertTrue(any(r["record_type"] == "time_curve" for r in rows))
            with self.assertRaises(FileExistsError):
                runmod.run_a30b(raw, out1, man1, expected_filenames=names)


if __name__ == "__main__":
    unittest.main()
