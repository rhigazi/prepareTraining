import csv
import hashlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd


EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import ko_data as kd  # noqa: E402


EXPECTED_TICKERS = ("AAPL", "AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V")
EXPECTED_TIMEFRAMES = ("5Min", "15Min", "1Hour")
EXPECTED_FILENAMES = {
    f"{ticker}_{timeframe}_tool.csv"
    for ticker in EXPECTED_TICKERS
    for timeframe in EXPECTED_TIMEFRAMES
}

MINIMAL_HEADER = "t,o,h,l"
MINIMAL_ROWS = (
    "2026-01-05 09:30:00,11,12,9",
    "2026-01-05 09:35:00,12,13,10",
)


def write_raw_file(directory, filename, header=MINIMAL_HEADER, rows=MINIMAL_ROWS):
    path = Path(directory) / filename
    path.write_text("\n".join((header, *rows)) + "\n", encoding="utf-8")
    return path


def write_complete_fixture(directory, skip=(), extra=()):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for filename in sorted(EXPECTED_FILENAMES):
        if filename not in skip:
            write_raw_file(directory, filename)
    for filename in extra:
        write_raw_file(directory, filename)
    return directory


class KoDataTests(unittest.TestCase):
    def test_t30_01_expected_matrix_and_key_parsing(self):
        self.assertEqual(tuple(kd.EXPECTED_TICKERS), EXPECTED_TICKERS)
        self.assertEqual(tuple(kd.EXPECTED_TIMEFRAMES), EXPECTED_TIMEFRAMES)
        self.assertEqual(len(kd.EXPECTED_FILENAMES), 27)
        self.assertEqual(set(kd.EXPECTED_FILENAMES), EXPECTED_FILENAMES)
        self.assertEqual(
            kd.parse_key("AAPL_5Min_tool.csv"), ("AAPL", "5Min")
        )
        self.assertEqual(kd.parse_key("V_1Hour_tool.csv"), ("V", "1Hour"))

        with tempfile.TemporaryDirectory() as temp_dir:
            raw_dir = write_complete_fixture(Path(temp_dir) / "raw_data")
            entries = kd.inventory_raw_data(raw_dir)

            self.assertEqual(len(entries), 27)
            self.assertEqual(
                {entry.filename for entry in entries}, EXPECTED_FILENAMES
            )
            self.assertEqual(entries[0].filename, "AAPL_5Min_tool.csv")
            aapl_5min = next(
                entry for entry in entries if entry.filename == "AAPL_5Min_tool.csv"
            )
            self.assertEqual(aapl_5min.ticker, "AAPL")
            self.assertEqual(aapl_5min.timeframe, "5Min")
            self.assertEqual(aapl_5min.rows_raw, 2)
            self.assertEqual(aapl_5min.rows_dropped_nat, 0)
            self.assertEqual(aapl_5min.rows_dropped_duplicate_t, 0)
            self.assertEqual(aapl_5min.n_bars, 2)
            self.assertEqual(
                aapl_5min.first_timestamp,
                pd.Timestamp("2026-01-05 09:30:00", tz="UTC"),
            )
            self.assertEqual(
                aapl_5min.last_timestamp,
                pd.Timestamp("2026-01-05 09:35:00", tz="UTC"),
            )
            expected_hash = hashlib.sha256(
                (raw_dir / "AAPL_5Min_tool.csv").read_bytes()
            ).hexdigest()
            self.assertEqual(aapl_5min.sha256, expected_hash)
            self.assertEqual(len(aapl_5min.sha256), 64)

    def test_t30_02_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_dir = write_complete_fixture(
                Path(temp_dir) / "raw_data", skip=("AAPL_5Min_tool.csv",)
            )
            with self.assertRaisesRegex(
                kd.KoDataError, r"AAPL_5Min_tool\.csv"
            ):
                kd.inventory_raw_data(raw_dir)

    def test_t30_03_unexpected_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_dir = write_complete_fixture(
                Path(temp_dir) / "raw_data", extra=("FOO_2Hour_tool.csv",)
            )
            with self.assertRaisesRegex(
                kd.KoDataError, r"FOO_2Hour_tool\.csv"
            ):
                kd.inventory_raw_data(raw_dir)

    def test_t30_04_missing_required_column_fails_closed(self):
        cases = {
            "t": ("o,h,l", "11,12,9"),
            "o": ("t,h,l", "2026-01-05 09:30:00,12,9"),
            "h": ("t,o,l", "2026-01-05 09:30:00,11,9"),
            "l": ("t,o,h", "2026-01-05 09:30:00,11,12"),
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            for missing, (header, row) in cases.items():
                with self.subTest(missing=missing):
                    path = write_raw_file(
                        temp_dir, "AAPL_5Min_tool.csv", header, (row,)
                    )
                    with self.assertRaisesRegex(
                        kd.KoDataError,
                        rf"AAPL_5Min_tool\.csv.*{missing}",
                    ):
                        kd.load_series(path)

    def test_t30_05_column_mapping_with_real_header(self):
        header = (
            "c,h,l,n,o,t,v,vw,RSI(21),SMA(38),SMA(80),CorrectedSig,"
            '"CrossSMA(38,80)"'
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                10, 12, 9, 1, 11, "2026-01-05 09:30:00", 100, 10.5,
                "", "", "", 10, 0,
            ]
        )
        row = buffer.getvalue().strip()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = write_raw_file(temp_dir, "AAPL_5Min_tool.csv", header, (row,))
            series = kd.load_series(path)

            self.assertEqual((series.ticker, series.timeframe), ("AAPL", "5Min"))
            self.assertEqual(list(series.o), [11.0])
            self.assertEqual(list(series.h), [12.0])
            self.assertEqual(list(series.l), [9.0])
            self.assertEqual(
                series.t[0], pd.Timestamp("2026-01-05 09:30:00", tz="UTC")
            )

    def test_t30_06_build_series_transformation_mirrored_and_counted(self):
        rows = (
            "2026-01-05 09:35:00,11,12,9",
            "kein-zeitstempel,11,12,9",
            "2026-01-05 09:30:00,11,12,8",
            "2026-01-05 09:30:00,11,12,7",
            "2026-01-05 09:40:00,11,12,10",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_dir = write_complete_fixture(Path(temp_dir) / "raw_data")
            path = write_raw_file(raw_dir, "AAPL_5Min_tool.csv", rows=rows)

            series = kd.load_series(path)
            self.assertEqual(series.rows_raw, 5)
            self.assertEqual(series.rows_dropped_nat, 1)
            self.assertEqual(series.rows_dropped_duplicate_t, 1)
            self.assertEqual(len(series.t), 3)
            self.assertTrue(all(a < b for a, b in zip(series.t, series.t[1:])))
            self.assertEqual(list(series.l), [7.0, 9.0, 10.0])

            entries = kd.inventory_raw_data(raw_dir)
            entry = next(
                item for item in entries if item.filename == "AAPL_5Min_tool.csv"
            )
            self.assertEqual(entry.rows_raw, 5)
            self.assertEqual(entry.rows_dropped_nat, 1)
            self.assertEqual(entry.rows_dropped_duplicate_t, 1)
            self.assertEqual(entry.n_bars, 3)

    def test_t30_07_invalid_ohlc_fails_closed(self):
        cases = (
            ("o", "2026-01-05 09:30:00,0,12,9", "'o'"),
            ("h", "2026-01-05 09:30:00,11,-1,9", "'h'"),
            ("l", "2026-01-05 09:30:00,11,12,", "'l'"),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            for name, row, column_label in cases:
                with self.subTest(column=name):
                    path = write_raw_file(
                        temp_dir, "AAPL_5Min_tool.csv", rows=(row,)
                    )
                    with self.assertRaisesRegex(
                        kd.KoDataError,
                        rf"AAPL_5Min_tool\.csv.*{column_label}",
                    ):
                        kd.load_series(path)

    def test_t30_08_timeframe_minutes_mapping(self):
        self.assertEqual(
            dict(kd.TIMEFRAME_MINUTES),
            {"5Min": 5, "15Min": 15, "1Hour": 60},
        )
        self.assertEqual(kd.timeframe_minutes("5Min"), 5)
        self.assertEqual(kd.timeframe_minutes("15Min"), 15)
        self.assertEqual(kd.timeframe_minutes("1Hour"), 60)
        with self.assertRaisesRegex(kd.KoDataError, "2Hour"):
            kd.timeframe_minutes("2Hour")

    def test_resolve_raw_dir_explicit_and_env_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_root = Path(temp_dir) / "data_root"
            (data_root / "raw_data").mkdir(parents=True)

            self.assertEqual(
                kd.resolve_raw_dir(data_root), data_root / "raw_data"
            )
            self.assertEqual(
                kd.resolve_raw_dir(data_root / "raw_data"),
                data_root / "raw_data",
            )
            with patch.dict(os.environ, {"RL_DATA_ROOT": str(data_root)}):
                self.assertEqual(kd.resolve_raw_dir(), data_root / "raw_data")
            with patch.dict(os.environ, {"RL_DATA_ROOT": str(data_root)}):
                self.assertEqual(
                    kd.resolve_raw_dir(data_root / "raw_data"),
                    data_root / "raw_data",
                )

            missing_root = Path(temp_dir) / "gibt_es_nicht"
            with self.assertRaisesRegex(
                FileNotFoundError, "gibt_es_nicht"
            ):
                kd.resolve_raw_dir(missing_root)

    def test_resolve_raw_dir_mirrored_candidates_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            fake_experiment = (
                root / "rl_trader" / "experiments" / "20261212_a30_ko001"
            )
            fake_experiment.mkdir(parents=True)
            (root / "raw_data").mkdir()
            (root / "prepared_data").mkdir()
            empty_cwd = root / "leeres_cwd"
            empty_cwd.mkdir()

            env_without_root = {
                key: value
                for key, value in os.environ.items()
                if key != "RL_DATA_ROOT"
            }
            with patch.dict(os.environ, env_without_root, clear=True), \
                    patch.object(kd, "EXPERIMENT_DIR", fake_experiment), \
                    patch("os.getcwd", return_value=str(empty_cwd)):
                self.assertEqual(kd.resolve_raw_dir(), root / "raw_data")

                (root / "prepared_data").rmdir()
                self.assertEqual(kd.resolve_raw_dir(), root / "raw_data")

                (root / "raw_data").rmdir()
                with self.assertRaises(FileNotFoundError):
                    kd.resolve_raw_dir()


if __name__ == "__main__":
    unittest.main()
