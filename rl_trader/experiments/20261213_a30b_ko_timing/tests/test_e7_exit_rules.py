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
import ko_exit_rules as ex  # noqa: E402
import ko_timing_measure as tm  # noqa: E402
import run_a30b_timing as runmod  # noqa: E402


def hours(n, start="2026-01-05 14:00:00"):
    return pd.date_range(start, periods=n, freq="1h", tz="UTC")


def enriched(t, o, h, l, tf="1Hour", c=None):
    recs = tm.measure_timing_entries(t, o, h, l, tf, ticker="TEST",
                                     session_hours_per_day=6.0)
    return ex.enrich_exit_rules(recs, o, h, l, c=c)


def one(records, entry_idx, direction, leverage):
    for r in records:
        if r["entry_idx"] == entry_idx and r["direction"] == direction and r["leverage"] == leverage:
            return r
    raise AssertionError("record not found")


class TestE7HandCases(unittest.TestCase):
    def test_long_giveback_exit_before_ko(self):
        # entry bar0: h100.4 l99.9 (ATR0=0.5 -> amount=max(0.5, 0.25)=0.5)
        # bar1: peak103 (checked vs prev extreme100.4: low100 -> adv0.4 <0.5, no trigger; update 103)
        # bar2: low102.3 -> adv0.7 >=0.5 -> EXIT at 2 @102.3 (+2.3% underlying)
        # KO would be bar5 low94 (barrier95, 20x)
        n = 7
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([100.4, 103.0, 102.8, 102.0, 101.0, 100.0, 100.0])
        l = np.array([99.9, 100.0, 102.3, 101.0, 100.0, 94.0, 99.0])
        c = np.full(n, 100.0)
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertTrue(r["ko"])  # passive path still knocks out later
        self.assertEqual(r["e7_exit_type"], "giveback_exit")
        self.assertEqual(r["e7_exit_idx"], 2)
        self.assertAlmostEqual(r["e7_exit_price"], 102.3)
        self.assertAlmostEqual(r["e7_ret_underlying_pct"], 2.3)
        self.assertAlmostEqual(r["e7_ret_leveraged_pct_gross"], 46.0)
        self.assertAlmostEqual(r["e7_passive_ret_leveraged_pct_gross"], -100.0)
        self.assertEqual(r["e7_bars_held"], 3)

    def test_short_giveback_exit_before_ko(self):
        # entry bar0: l99.6 h100.1 (TR=0.5 -> amount 0.5)
        # bar1: trough97 (check vs prev extreme99.6: high99.9 -> adv0.3 <0.5; update 97)
        # bar2: high97.8 -> adv0.8 >=0.5 -> EXIT @97.8 (+2.2% for short)
        n = 7
        t = hours(n)
        o = np.full(n, 100.0)
        l = np.array([99.6, 97.0, 97.2, 98.0, 99.0, 100.0, 100.0])
        h = np.array([100.1, 99.9, 97.8, 98.5, 99.5, 106.0, 100.0])  # KO @5 short20 barrier105
        c = np.full(n, 100.0)
        r = one(enriched(t, o, h, l, c=c), 0, "short", 20)
        self.assertEqual(r["e7_exit_type"], "giveback_exit")
        self.assertEqual(r["e7_exit_idx"], 2)
        self.assertAlmostEqual(r["e7_exit_price"], 97.8)
        self.assertAlmostEqual(r["e7_ret_underlying_pct"], 2.2)
        self.assertAlmostEqual(r["e7_ret_leveraged_pct_gross"], 44.0)

    def test_trigger_requires_both_percentage_and_atr_legs(self):
        # entry bar0 h101 l99 -> ATR0=2, amount=max(0.5, 1.0)=1.0
        # bar1 peak103 (adv from101 via low100.5 =0.5 <1.0 no trigger), update103
        # bar2 low102.4 adv0.6 >=0.5% but <1.0 ATR -> NO trigger (AND semantics)
        # bar3 low101.9 adv1.1 >=1.0 -> EXIT @3
        n = 7
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 103.0, 102.8, 102.5, 101.0, 100.0, 100.0])
        l = np.array([99.0, 100.5, 102.4, 101.9, 100.0, 94.0, 99.0])
        c = np.full(n, 100.0)
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertEqual(r["e7_exit_type"], "giveback_exit")
        self.assertEqual(r["e7_exit_idx"], 3)
        self.assertAlmostEqual(r["exit_giveback_amount"], 1.0)

    def test_new_extreme_bar_does_not_trigger_against_itself(self):
        # bar1 sets peak103 and its own low is 102.9 (no same-bar trigger);
        # trigger only at bar2 with low102.4 (adv0.6). ATR0=0.5 -> amount0.5
        n = 6
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([100.4, 103.0, 102.8, 102.0, 101.0, 100.0])
        l = np.array([99.9, 102.9, 102.4, 101.0, 99.0, 94.0])
        c = np.full(n, 100.0)
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertEqual(r["e7_exit_idx"], 2)

    def test_ko_before_giveback_trigger_passive_ko_wins(self):
        # entry bar h101/l99 -> ATR0=2, amount=max(0.5, 1.0)=1.0, extreme stays 101.
        # lows drift 100.5/100.3/100.1 (adv 0.5/0.7/0.9 < 1.0, no trigger), KO@4 low97.9 (50x barrier98);
        # the KO bar itself is excluded from the trigger search (KO precedence).
        n = 6
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([101.0, 100.9, 100.8, 100.7, 100.0, 100.0])
        l = np.array([99.0, 100.5, 100.3, 100.1, 97.9, 99.0])
        c = np.full(n, 100.0)
        r = one(enriched(t, o, h, l, c=c), 0, "long", 50)
        self.assertEqual(r["e7_exit_type"], "ko")
        self.assertEqual(r["e7_exit_idx"], 4)
        self.assertAlmostEqual(r["e7_ret_leveraged_pct_gross"], -100.0)
        self.assertAlmostEqual(r["e7_passive_ret_leveraged_pct_gross"], -100.0)

    def test_censored_no_trigger_holds_to_end(self):
        n = 5
        t = hours(n)
        o = np.full(n, 100.0)
        h = np.array([100.4, 100.6, 100.8, 101.0, 101.2])
        l = np.array([99.9, 100.1, 100.3, 100.5, 100.7])
        c = np.array([100.0, 100.2, 100.4, 100.6, 101.0])
        r = one(enriched(t, o, h, l, c=c), 0, "long", 20)
        self.assertTrue(r["censored"])
        self.assertEqual(r["e7_exit_type"], "end")
        self.assertEqual(r["e7_exit_idx"], 4)
        self.assertAlmostEqual(r["e7_ret_underlying_pct"], 1.0)  # close end 101
        self.assertAlmostEqual(r["e7_ret_leveraged_pct_gross"], 20.0)

    def test_defaults_documented(self):
        self.assertEqual(ex.GIVEBACK_PCT, 0.005)
        self.assertEqual(ex.GIVEBACK_ATR_MULT, 0.5)
        self.assertEqual(ex.MAX_HOLD_CANDIDATES, (1, 5, 20, 60, 240))
        self.assertEqual(ex.MAX_HOLD_KO_SHARE_TARGET, 0.20)


def exit_record(lev=20, tf="1Hour", direction="long", ko=True, bars_to_ko=10,
                exit_type="giveback_exit", ret_u=2.0, mfe=3.0):
    dist = 100.0 / lev
    passive_u = -dist if ko else 1.0
    horizons = {1: mfe, 5: mfe, 20: mfe, 60: mfe, 240: mfe}
    rec = {
        "ticker": "AAPL", "timeframe": tf, "direction": direction, "leverage": lev,
        "ko": ko, "censored": not ko, "bars_to_ko": bars_to_ko if ko else None,
        "mfe_underlying_pct": mfe,
        "e7_exit_type": exit_type,
        "e7_ret_underlying_pct": ret_u,
        "e7_ret_leveraged_pct_gross": lev * ret_u,
        "e7_passive_ret_underlying_pct": passive_u,
        "e7_passive_ret_leveraged_pct_gross": lev * passive_u,
    }
    for h, v in horizons.items():
        rec[f"mfe_horizon_{h}_bars_pct"] = v
    return rec


class TestE7Aggregate(unittest.TestCase):
    def test_recommendation_largest_cap_under_target(self):
        # 10 entries: cum KO by cap: 1:0%, 5:10%, 20:50%, 60:80%, 240:100% -> rec should be 5
        recs = []
        for bko in [3, 3, 10, 10, 10, 10, 10, 30, 30, 30]:
            recs.append(exit_record(bars_to_ko=bko))
        rows = agg.summarize_exit_rules(recs)
        s = [r for r in rows if r["record_type"] == "summary"][0]
        self.assertEqual(int(s["recommended_max_hold_bars"]), 5)
        self.assertAlmostEqual(s["recommended_max_hold_trading_hours"], 5.0)  # 1Hour
        curve = {int(r["max_hold_bars"]): r for r in rows if r["record_type"] == "max_hold_curve"}
        self.assertAlmostEqual(curve[5]["cum_ko_share"], 0.2)
        self.assertAlmostEqual(curve[20]["cum_ko_share"], 0.7)
        self.assertAlmostEqual(curve[20]["anteil_ko_avoided_all"], 0.3)  # KO after 20: 3/10

    def test_recommendation_helper_fallback_smallest(self):
        self.assertEqual(ex.recommend_max_hold({1: 0.5, 5: 0.9}), 1)
        self.assertEqual(ex.recommend_max_hold({1: 0.01, 5: 0.1, 20: 0.19, 60: 0.5}), 20)

    def test_early_exit_shares_and_paired_diff(self):
        recs = [
            exit_record(ko=True, exit_type="giveback_exit", ret_u=2.0),   # beats passive -100
            exit_record(ko=True, exit_type="ko", ret_u=-5.0),             # passive too
            exit_record(ko=False, exit_type="end", ret_u=1.0),            # passive = rule (end close)
            exit_record(ko=False, exit_type="giveback_exit", ret_u=0.5),  # exit before end, passive would be +1.0 underlying
        ]
        s = [r for r in agg.summarize_exit_rules(recs) if r["record_type"] == "summary"][0]
        self.assertEqual(s["n_einstiege"], 4)
        self.assertEqual(s["n_early_exit"], 2)
        self.assertAlmostEqual(s["anteil_early_exit_all"], 0.5)
        self.assertEqual(s["n_early_exit_before_ko"], 1)
        self.assertAlmostEqual(s["anteil_early_exit_before_ko_ko"], 0.5)  # 1 of 2 KO entries
        self.assertEqual(s["n_ko_after_rule"], 1)
        self.assertAlmostEqual(s["anteil_ko_after_rule_all"], 0.25)
        # paired diffs lev20: [40-(-100)=140, 0, 0, 10-20=-10] -> median (0+0)/2=0
        self.assertAlmostEqual(s["paired_diff_leveraged_median_all"], 0.0)
        self.assertAlmostEqual(s["e7_ret_leveraged_median_all"], 15.0)  # values 40,-100,20,10 -> (10+20)/2

    def test_no_ko_group(self):
        recs = [exit_record(ko=False, exit_type="end", ret_u=1.0),
                exit_record(ko=False, exit_type="giveback_exit", ret_u=0.5)]
        s = [r for r in agg.summarize_exit_rules(recs) if r["record_type"] == "summary"][0]
        self.assertEqual(s["n_ko"], 0)
        self.assertIsNone(s["anteil_early_exit_before_ko_ko"])
        self.assertIsNone(s["paired_diff_leveraged_median_ko"])
        self.assertAlmostEqual(s["anteil_early_exit_all"], 0.5)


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


class TestE7RunIntegration(unittest.TestCase):
    def test_determinism_overwrite_guard_and_exit_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = write_tiny(root)
            names = ("AAPL_1Hour_tool.csv", "NVDA_1Hour_tool.csv")
            out1, man1 = root / "o1", root / "m1.json"
            out2, man2 = root / "o2", root / "m2.json"
            runmod.run_a30b(raw, out1, man1, expected_filenames=names)
            runmod.run_a30b(raw, out2, man2, expected_filenames=names)
            for name in ("a30b_exit_rules.csv", "a30b_potential_curves.csv"):
                h1 = hashlib.sha256((out1 / name).read_bytes()).hexdigest()
                h2 = hashlib.sha256((out2 / name).read_bytes()).hexdigest()
                self.assertEqual(h1, h2, name)
            self.assertEqual(man1.read_bytes(), man2.read_bytes())
            rows = list(csv.DictReader((out1 / "a30b_exit_rules.csv").open(encoding="utf-8")))
            self.assertTrue(any(r["record_type"] == "summary" for r in rows))
            self.assertTrue(any(r["record_type"] == "max_hold_curve" for r in rows))
            with self.assertRaises(FileExistsError):
                runmod.run_a30b(raw, out1, man1, expected_filenames=names)


if __name__ == "__main__":
    unittest.main()
