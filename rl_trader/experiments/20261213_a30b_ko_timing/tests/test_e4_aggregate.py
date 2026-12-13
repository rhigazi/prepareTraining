import sys
import tempfile
import unittest
from pathlib import Path

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_aggregate as agg  # noqa: E402
import run_a30b_timing as runmod  # noqa: E402


def rec(ticker="AAPL", tf="1Hour", direction="long", lev=20, ko=True,
        bars=None, hours=None, days_cal=None, days_sess=None, elapsed=None,
        mfe_pct=2.0, bars_to_mfe=2, hours_to_mfe=2.0, mfe_days_cal=1,
        mfe_days_sess=0.5, bars_mfe_ko=3, hours_mfe_ko=3.0, days_cal_mfe_ko=0,
        days_sess_mfe_ko=0.5, turn=True, bars_mfe_turn=1):
    return {
        "ticker": ticker, "timeframe": tf, "direction": direction, "leverage": lev,
        "session_hours_per_day": 6.0,
        "ko": ko, "censored": not ko,
        "bars_to_ko": bars, "ko_trading_hours": hours,
        "trading_days_calendar": days_cal, "trading_days_session": days_sess,
        "elapsed_min": elapsed,
        "mfe_pct": mfe_pct, "mfe_atr": 1.5,
        "bars_to_mfe": bars_to_mfe, "trading_hours_to_mfe": hours_to_mfe,
        "trading_days_calendar_to_mfe": mfe_days_cal,
        "trading_days_session_to_mfe": mfe_days_sess,
        "bars_mfe_to_ko": bars_mfe_ko if ko else None,
        "trading_hours_mfe_to_ko": hours_mfe_ko if ko else None,
        "trading_days_calendar_mfe_to_ko": days_cal_mfe_ko if ko else None,
        "trading_days_session_mfe_to_ko": days_sess_mfe_ko if ko else None,
        "turn_confirmed": turn,
        "bars_mfe_to_turn": bars_mfe_turn if turn else None,
        "trading_hours_mfe_to_turn": float(bars_mfe_turn) if turn else None,
    }


class TestE4Aggregate(unittest.TestCase):
    def setUp(self):
        self.records = [
            rec(bars=1, hours=1.0, days_cal=1, days_sess=0.25, elapsed=60.0),
            rec(bars=10, hours=10.0, days_cal=2, days_sess=2.0, elapsed=600.0, mfe_pct=4.0, turn=False),
            rec(ko=False, turn=False),
            rec(direction="short", lev=50, bars=100, hours=100.0, days_cal=10,
                days_sess=20.0, elapsed=9000.0, turn=False),
        ]

    def test_primary_denominators_and_shares(self):
        rows = agg.summarize_primary(self.records)
        self.assertEqual(len(rows), 2)
        long20 = [r for r in rows if r["direction"] == "long"][0]
        self.assertEqual(long20["n_einstiege"], 3)
        self.assertEqual(long20["n_ko"], 2)
        self.assertEqual(long20["n_censored"], 1)
        self.assertAlmostEqual(long20["ko_share"], 2 / 3)
        self.assertAlmostEqual(long20["anteil_ko_le_1"], 1 / 3)       # bars<=1, denom all
        self.assertAlmostEqual(long20["anteil_ko_le_20"], 2 / 3)
        self.assertAlmostEqual(long20["anteil_ko_trading_hours_le_1"], 1 / 3)
        self.assertAlmostEqual(long20["anteil_ko_trading_hours_le_24"], 2 / 3)
        self.assertAlmostEqual(long20["anteil_ko_trading_days_calendar_le_1"], 1 / 3)
        self.assertAlmostEqual(long20["anteil_ko_trading_days_session_le_0_5"], 1 / 3)
        self.assertAlmostEqual(long20["anteil_ko_trading_days_session_le_5"], 2 / 3)

    def test_primary_lagewerte_only_ko(self):
        rows = agg.summarize_primary(self.records)
        long20 = [r for r in rows if r["direction"] == "long"][0]
        self.assertAlmostEqual(long20["bars_to_ko_median"], 5.5)      # (1+10)/2, KO only
        self.assertAlmostEqual(long20["ko_trading_hours_median"], 5.5)
        self.assertAlmostEqual(long20["trading_days_calendar_median"], 1.5)
        short50 = [r for r in rows if r["direction"] == "short"][0]
        self.assertEqual(short50["bars_to_ko_median"], 100.0)

    def test_reversal_only_ko_and_turn_share_denominator(self):
        rows = agg.summarize_reversal_primary(self.records)
        long20 = [r for r in rows if r["direction"] == "long"][0]
        self.assertEqual(long20["n_ko"], 2)
        self.assertEqual(long20["n_turn_confirmed_ko"], 1)
        self.assertAlmostEqual(long20["anteil_turn_confirmed_ko"], 0.5)
        self.assertAlmostEqual(long20["mfe_pct_median_ko"], 3.0)      # (2+4)/2 KO only
        self.assertAlmostEqual(long20["bars_mfe_to_ko_median_ko"], 3.0)
        self.assertAlmostEqual(long20["bars_mfe_to_turn_median_turnko"], 1.0)
        short50 = [r for r in rows if r["direction"] == "short"][0]
        self.assertAlmostEqual(short50["anteil_turn_confirmed_ko"], 0.0)
        self.assertIsNone(short50["bars_mfe_to_turn_median_turnko"])

    def test_by_ticker_groups(self):
        rows = agg.summarize_by_ticker(self.records)
        self.assertEqual(len(rows), 2)
        rrows = agg.summarize_reversal_by_ticker(self.records)
        self.assertEqual(len(rrows), 2)
        self.assertEqual(rrows[0]["ticker"], "AAPL")

    def test_no_ko_group_lagewerte_none(self):
        rows = agg.summarize_primary([rec(ko=False, turn=False)])
        self.assertIsNone(rows[0]["bars_to_ko_median"])
        self.assertAlmostEqual(rows[0]["ko_share"], 0.0)


def write_tiny_raw(root: Path):
    from datetime import datetime, timedelta

    raw = root / "raw_data"
    raw.mkdir(parents=True)
    for filename, start, last_low in (
        ("AAPL_1Hour_tool.csv", datetime(2026, 1, 5, 14, 30), 96),
        ("NVDA_1Hour_tool.csv", datetime(2026, 1, 6, 14, 30), 49),
    ):
        base = 100 if "AAPL" in filename else 50
        lines = ["t,o,h,l"]
        for i in range(12):
            ts = start + timedelta(hours=i)
            low = last_low if i == 11 and base == 100 else base - 1
            if base == 50 and i == 11:
                low = 49
            lines.append(f"{ts:%Y-%m-%d %H:%M:%S},{base},{base+1},{low}")
        (raw / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return raw


class TestE4RunIntegration(unittest.TestCase):
    def test_run_determinism_and_overwrite_guard(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = write_tiny_raw(root)
            names = ("AAPL_1Hour_tool.csv", "NVDA_1Hour_tool.csv")
            out1, man1 = root / "out1", root / "man1.json"
            out2, man2 = root / "out2", root / "man2.json"
            r1 = runmod.run_a30b(raw, out1, man1, expected_filenames=names)
            r2 = runmod.run_a30b(raw, out2, man2, expected_filenames=names)
            self.assertEqual(r1["n_per_entry"], 12 * 2 * 8)
            self.assertEqual(r1["n_primary"], 8)   # 2 lev? no: 4 lev x 1 TF x 2 dir
            self.assertEqual(r1["n_reversal_primary"], 8)
            for name in ("a30b_summary_primary.csv", "a30b_reversal_summary.csv",
                         "a30b_per_entry.csv"):
                h1 = hashlib.sha256((out1 / name).read_bytes()).hexdigest()
                h2 = hashlib.sha256((out2 / name).read_bytes()).hexdigest()
                self.assertEqual(h1, h2, name)
            self.assertEqual(man1.read_bytes(), man2.read_bytes())
            # overwrite guard: existing outputs without flag -> FileExistsError
            with self.assertRaises(FileExistsError):
                runmod.run_a30b(raw, out1, man1, expected_filenames=names)


if __name__ == "__main__":
    unittest.main()
