import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_data as kd  # noqa: E402


def write_file(directory, filename, header="t,o,h,l", rows=()):
    path = Path(directory) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join((header, *rows)) + "\n", encoding="utf-8")
    return path


ROWS = (
    "2026-01-05 09:30:00,100,101,99",
    "2026-01-05 09:35:00,101,102,100",
)


class TestE1Data(unittest.TestCase):
    def test_expected_matrix_is_27(self):
        self.assertEqual(len(kd.EXPECTED_FILENAMES), 27)
        self.assertEqual(len(set(kd.EXPECTED_FILENAMES)), 27)
        self.assertIn("NVDA_1Hour_tool.csv", kd.EXPECTED_FILENAMES)

    def test_resolve_raw_dir_explicit_root_and_raw_dir_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw_data").mkdir()
            self.assertEqual(kd.resolve_raw_dir(root), root / "raw_data")
            self.assertEqual(kd.resolve_raw_dir(root / "raw_data"), root / "raw_data")

    def test_resolve_raw_dir_env_var_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw_data").mkdir()
            with patch.dict("os.environ", {"RL_DATA_ROOT": str(root)}):
                self.assertEqual(kd.resolve_raw_dir(), root / "raw_data")
            with self.assertRaises(FileNotFoundError):
                kd.resolve_raw_dir(root / "nope")

    def test_load_series_counts_nat_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_file(tmp, "AAPL_5Min_tool.csv", rows=(
                "2026-01-05 09:35:00,101,102,100",
                "kein-datum,100,101,99",
                "2026-01-05 09:30:00,100,101,99",
                "2026-01-05 09:35:00,102,103,101",
            ))
            series = kd.load_series(path)
            self.assertEqual(series.rows_raw, 4)
            self.assertEqual(series.rows_dropped_nat, 1)
            self.assertEqual(series.rows_dropped_duplicate_t, 1)
            self.assertEqual(series.n_bars, 2)
            self.assertEqual(series.o[1], 102.0)  # keep=last on duplicate t
            self.assertIsNone(series.c)
            self.assertEqual(series.close_source, "o_proxy")

    def test_load_series_optional_close_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_file(tmp, "AAPL_5Min_tool.csv", header="t,o,h,l,c", rows=(
                "2026-01-05 09:30:00,100,101,99,100.5",
                "2026-01-05 09:35:00,101,102,100,101.5",
            ))
            series = kd.load_series(path)
            self.assertEqual(series.close_source, "c")
            self.assertEqual(list(series.c), [100.5, 101.5])

    def test_load_series_missing_column_and_invalid_ohlc_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = write_file(tmp, "AAPL_5Min_tool.csv", header="t,o,h", rows=(
                "2026-01-05 09:30:00,100,101",
            ))
            with self.assertRaises(kd.KoDataError) as ctx:
                kd.load_series(missing)
            self.assertIn("AAPL_5Min_tool.csv", str(ctx.exception))

            bad = write_file(tmp, "AMZN_5Min_tool.csv", rows=(
                "2026-01-05 09:30:00,100,101,0",
            ))
            with self.assertRaises(kd.KoDataError) as ctx:
                kd.load_series(bad)
            self.assertIn("AMZN_5Min_tool.csv", str(ctx.exception))
            self.assertIn("'l'", str(ctx.exception))

    def test_inventory_subset_and_missing_fails_without_partial_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw_data"
            raw.mkdir()
            write_file(raw, "AAPL_5Min_tool.csv", rows=ROWS)
            entries = kd.inventory_raw_data(raw, ("AAPL_5Min_tool.csv",))
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].n_bars, 2)
            self.assertEqual(len(entries[0].sha256), 64)
            with self.assertRaises(kd.KoDataError):
                kd.inventory_raw_data(raw, ("AAPL_5Min_tool.csv", "AMZN_5Min_tool.csv"))

    def test_inventory_unexpected_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw_data"
            raw.mkdir()
            write_file(raw, "AAPL_5Min_tool.csv", rows=ROWS)
            write_file(raw, "EXTRA_5Min_tool.csv", rows=ROWS)
            with self.assertRaises(kd.KoDataError):
                kd.inventory_raw_data(raw, ("AAPL_5Min_tool.csv",))


if __name__ == "__main__":
    unittest.main()
