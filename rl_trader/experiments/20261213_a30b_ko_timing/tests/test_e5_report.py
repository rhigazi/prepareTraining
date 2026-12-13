import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import make_a30b_report as report  # noqa: E402


def write_csv(path, fields, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader(); w.writerows(rows)


class TestE5Report(unittest.TestCase):
    def test_report_from_csvs_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"; results.mkdir()
            reports = root / "reports"; reports.mkdir()
            primary_fields = ["leverage", "timeframe", "direction", "n_einstiege", "n_ko",
                              "n_censored", "ko_share", "ko_trading_hours_median",
                              "ko_trading_hours_p25", "ko_trading_hours_p50",
                              "ko_trading_hours_p75", "trading_days_calendar_median",
                              "trading_days_session_median", "anteil_ko_trading_hours_le_8"]
            # p50 alias must not be required; provide canonical fields used by aggregator
            primary_fields = ["leverage", "timeframe", "direction", "n_einstiege", "n_ko",
                              "n_censored", "ko_share", "ko_trading_hours_median",
                              "ko_trading_hours_p25", "ko_trading_hours_p75",
                              "trading_days_calendar_median",
                              "trading_days_session_median", "anteil_ko_trading_hours_le_8"]
            write_csv(results / "a30b_summary_primary.csv", primary_fields, [{
                "leverage": 20, "timeframe": "1Hour", "direction": "long",
                "n_einstiege": 100, "n_ko": 50, "n_censored": 50, "ko_share": 0.5,
                "ko_trading_hours_median": 10.0, "ko_trading_hours_p25": 4.0,
                "ko_trading_hours_p75": 20.0, "trading_days_calendar_median": 2.0,
                "trading_days_session_median": 1.7, "anteil_ko_trading_hours_le_8": 0.3,
            }])
            reversal_fields = ["leverage", "timeframe", "direction", "n_einstiege", "n_ko",
                               "mfe_pct_median_ko", "mfe_atr_median_ko",
                               "bars_to_mfe_median_ko", "trading_hours_to_mfe_median_ko",
                               "trading_hours_mfe_to_ko_median_ko",
                               "trading_hours_mfe_to_ko_p25_ko",
                               "anteil_turn_confirmed_ko"]
            write_csv(results / "a30b_reversal_summary.csv", reversal_fields, [{
                "leverage": 20, "timeframe": "1Hour", "direction": "long",
                "n_einstiege": 100, "n_ko": 50, "mfe_pct_median_ko": 1.5,
                "mfe_atr_median_ko": 0.8, "bars_to_mfe_median_ko": 5.0,
                "trading_hours_to_mfe_median_ko": 5.0,
                "trading_hours_mfe_to_ko_median_ko": 4.0,
                "trading_hours_mfe_to_ko_p25_ko": 2.0,
                "anteil_turn_confirmed_ko": 0.6,
            }])
            by_ticker_fields = ["ticker", "leverage", "timeframe", "direction", "n_einstiege", "n_ko"]
            write_csv(results / "a30b_summary_by_ticker.csv", by_ticker_fields, [{
                "ticker": "AAPL", "leverage": 20, "timeframe": "1Hour", "direction": "long",
                "n_einstiege": 10, "n_ko": 5,
            }])
            rev_ticker_fields = ["ticker", "leverage", "timeframe", "direction", "n_einstiege", "n_ko",
                                 "trading_hours_mfe_to_ko_median_ko"]
            write_csv(results / "a30b_reversal_by_ticker.csv", rev_ticker_fields, [{
                "ticker": "AAPL", "leverage": 20, "timeframe": "1Hour", "direction": "long",
                "n_einstiege": 10, "n_ko": 5, "trading_hours_mfe_to_ko_median_ko": 4.0,
            }])
            pot_fields = ["record_type", "group_level", "ticker", "leverage", "timeframe",
                          "direction", "n_einstiege", "n_ko", "ko_share",
                          "mfe_underlying_pct_median_all", "mfe_underlying_pct_median_ko",
                          "mfe_leveraged_pct_gross_median_all",
                          "giveback_underlying_pct_median_all",
                          "giveback_leveraged_pct_gross_median_all",
                          "mfe_vs_ko_ratio_median_all", "anteil_mfe_ge_1_0pct",
                          "anteil_mfe_ge_2_0pct", "anteil_mfe_ge_0_50x_ko_dist",
                          "anteil_mfe_ge_1_00x_ko_dist", "horizon_bars",
                          "horizon_trading_hours", "mfe_horizon_mean_all", "cum_ko_share"]
            write_csv(results / "a30b_potential_curves.csv", pot_fields, [
                {"record_type": "summary", "group_level": "primary", "ticker": "",
                 "leverage": 20, "timeframe": "1Hour", "direction": "long",
                 "n_einstiege": 100, "n_ko": 50, "ko_share": 0.5,
                 "mfe_underlying_pct_median_all": 2.0, "mfe_underlying_pct_median_ko": 2.5,
                 "mfe_leveraged_pct_gross_median_all": 40.0,
                 "giveback_underlying_pct_median_all": 1.0,
                 "giveback_leveraged_pct_gross_median_all": 20.0,
                 "mfe_vs_ko_ratio_median_all": 0.4, "anteil_mfe_ge_1_0pct": 0.7,
                 "anteil_mfe_ge_2_0pct": 0.5, "anteil_mfe_ge_0_50x_ko_dist": 0.6,
                 "anteil_mfe_ge_1_00x_ko_dist": 0.2, "horizon_bars": "",
                 "horizon_trading_hours": "", "mfe_horizon_mean_all": "", "cum_ko_share": ""},
                {"record_type": "time_curve", "group_level": "primary", "ticker": "",
                 "leverage": 20, "timeframe": "1Hour", "direction": "long",
                 "n_einstiege": 100, "n_ko": 50, "ko_share": 0.5,
                 "mfe_underlying_pct_median_all": "", "mfe_underlying_pct_median_ko": "",
                 "mfe_leveraged_pct_gross_median_all": "",
                 "giveback_underlying_pct_median_all": "",
                 "giveback_leveraged_pct_gross_median_all": "",
                 "mfe_vs_ko_ratio_median_all": "", "anteil_mfe_ge_1_0pct": "",
                 "anteil_mfe_ge_2_0pct": "", "anteil_mfe_ge_0_50x_ko_dist": "",
                 "anteil_mfe_ge_1_00x_ko_dist": "", "horizon_bars": 60,
                 "horizon_trading_hours": 60.0, "mfe_horizon_mean_all": 1.8,
                 "cum_ko_share": 0.3},
            ])
            exit_fields = ["record_type", "group_level", "ticker", "leverage", "timeframe",
                           "direction", "n_einstiege", "n_ko", "ko_share",
                           "recommended_max_hold_bars", "recommended_max_hold_trading_hours",
                           "rec_cum_ko_share", "rec_anteil_ko_avoided_all",
                           "rec_mfe_capped_underlying_median_all",
                           "rec_unused_potential_median_all", "anteil_early_exit_all",
                           "anteil_early_exit_before_ko_ko", "anteil_ko_after_rule_all",
                           "e7_ret_leveraged_median_all",
                           "e7_passive_ret_leveraged_median_all",
                           "paired_diff_leveraged_median_all",
                           "anteil_rule_beats_passive_all",
                           "expost_mfe_leveraged_median_all", "max_hold_bars",
                           "cum_ko_share", "mfe_capped_underlying_median_all"]
            write_csv(results / "a30b_exit_rules.csv", exit_fields, [
                {"record_type": "summary", "group_level": "primary", "ticker": "",
                 "leverage": 20, "timeframe": "1Hour", "direction": "long",
                 "n_einstiege": 100, "n_ko": 50, "ko_share": 0.5,
                 "recommended_max_hold_bars": 60, "recommended_max_hold_trading_hours": 60.0,
                 "rec_cum_ko_share": 0.2, "rec_anteil_ko_avoided_all": 0.3,
                 "rec_mfe_capped_underlying_median_all": 1.5,
                 "rec_unused_potential_median_all": 0.5, "anteil_early_exit_all": 0.6,
                 "anteil_early_exit_before_ko_ko": 0.8, "anteil_ko_after_rule_all": 0.1,
                 "e7_ret_leveraged_median_all": 10.0,
                 "e7_passive_ret_leveraged_median_all": -20.0,
                 "paired_diff_leveraged_median_all": 30.0,
                 "anteil_rule_beats_passive_all": 0.7,
                 "expost_mfe_leveraged_median_all": 40.0, "max_hold_bars": "",
                 "cum_ko_share": "", "mfe_capped_underlying_median_all": ""},
                {"record_type": "max_hold_curve", "group_level": "primary", "ticker": "",
                 "leverage": 20, "timeframe": "1Hour", "direction": "long",
                 "n_einstiege": 100, "n_ko": 50, "ko_share": 0.5,
                 "recommended_max_hold_bars": "", "recommended_max_hold_trading_hours": "",
                 "rec_cum_ko_share": "", "rec_anteil_ko_avoided_all": "",
                 "rec_mfe_capped_underlying_median_all": "",
                 "rec_unused_potential_median_all": "", "anteil_early_exit_all": "",
                 "anteil_early_exit_before_ko_ko": "", "anteil_ko_after_rule_all": "",
                 "e7_ret_leveraged_median_all": "", "e7_passive_ret_leveraged_median_all": "",
                 "paired_diff_leveraged_median_all": "", "anteil_rule_beats_passive_all": "",
                 "expost_mfe_leveraged_median_all": "", "max_hold_bars": 60,
                 "cum_ko_share": 0.2, "mfe_capped_underlying_median_all": 1.5},
            ])
            manifest = {
                "config_version": "a30b-test",
                "conventions_version": "a30b-test",
                "n_files": 1, "total_n_bars": 10,
                "turn": {"turn_k": 3, "reversal_pct": 0.005, "reversal_atr_mult": 0.5, "atr_period": 14},
                "files": [{"filename": "AAPL_1Hour_tool.csv", "ticker": "AAPL",
                           "timeframe": "1Hour", "n_bars": 10,
                           "first_timestamp": "2026-01-05T14:00:00+00:00",
                           "last_timestamp": "2026-01-05T23:00:00+00:00",
                           "session_hours_per_day": 6.0}],
            }
            (root / "data_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            out = report.make_report(results, root / "data_manifest.json", reports)
            self.assertTrue((reports / "a30b_timing_report.md").is_file())
            self.assertTrue((reports / "a30b_timing_overview.png").is_file())
            self.assertGreater((reports / "a30b_timing_overview.png").stat().st_size, 0)
            text = (reports / "a30b_timing_report.md").read_text(encoding="utf-8")
            self.assertIn("Handelsstunden", text)
            self.assertIn("Handelstage", text)
            self.assertIn("50", text)  # denominator n_ko visible
            self.assertIn("max_hold", text)
            self.assertIn("E6: Entscheidungskurven", text)
            self.assertTrue((reports / "a30b_decision_curves.png").is_file())
            self.assertGreater((reports / "a30b_decision_curves.png").stat().st_size, 0)
            self.assertIn("E7: Konkrete Exit- & Haltedauer-Regeln", text)
            self.assertTrue((reports / "a30b_exit_rules_curves.png").is_file())
            self.assertGreater((reports / "a30b_exit_rules_curves.png").stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
