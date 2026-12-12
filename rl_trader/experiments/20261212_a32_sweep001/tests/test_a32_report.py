"""A32 P1/T4-T8 + Review W1-W3/K1-K4/H1/H3: Tests fuer den Berichtsgenerator.

Die Fixtures spiegeln die echten Artefakt-Strukturen aus A28/A29:
- ``train_meta.json`` mit ``config`` (= vars(args) aus train_rl.py),
- ``eval/eval_metrics.json`` mit ``splits.<split>.aggregate.rl_agent``
  (+ ``by_ticker.rl_agent``) inkl. ``cert_stats`` je Hebel und
  ``exit_reason_counts``,
- ``eval_final/eval_metrics.json`` mit Splits ``test`` + ``oot``.
"""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

import make_a32_report as gen  # noqa: E402


def _cert_stat(leverage, trades, wins=0, kos=0, fees=0.0):
    return {
        "cert_idx": 0,  # wird in den Fixtures bewusst irrefuehrend/vermischt
        "leverage": float(leverage),
        "trades": trades,
        "wins": wins,
        "kos": kos,
        "win_rate": (wins / trades) if trades else 0.0,
        "avg_net_usd": 0.0,
        "avg_holding_bars": 10.0 if trades else 0.0,
        "fees_usd": float(fees),
        "share": 0.0,
    }


def _agg(mean_return=0.01, gross=1000.0, fees=100.0, trade_count=10,
         exit_counts=None, cert_stats=None, ko_count=2, mean_dd=0.03):
    if exit_counts is None:
        exit_counts = {"knockout": ko_count, "close": trade_count - ko_count}
    if cert_stats is None:
        cert_stats = [_cert_stat(80, trade_count, kos=ko_count, fees=fees)]
    return {
        "series_count": 7,
        "mean_return": mean_return,
        "median_return": mean_return,
        "mean_max_drawdown": mean_dd,
        "trade_count": trade_count,
        "win_rate": 0.4,
        "gross_pnl_usd": gross,
        "fees_usd": fees,
        "net_pnl_usd": gross - fees,
        "fee_to_gross": (fees / abs(gross)) if gross else (0.0 if fees == 0 else float("inf")),
        "ko_count": ko_count,
        "ko_rate": (ko_count / trade_count) if trade_count else 0.0,
        "exit_reason_counts": exit_counts,
        "cert_stats": cert_stats,
        "cert_counts": [c.get("trades", 0) for c in cert_stats] if isinstance(cert_stats, list) else [],
    }


def _split(agg, by_ticker=None):
    split = {"aggregate": {"rl_agent": agg}, "series_count": 7}
    if by_ticker is not None:
        split["by_ticker"] = {"rl_agent": by_ticker}
    return split


def _metrics(run_name, val_agg, cert_leverages=(22.0, 30.0, 60.0, 80.0),
             extra_splits=None, by_ticker=None, timeframes=("1Hour",)):
    splits = {"val": _split(val_agg, by_ticker=by_ticker)}
    if extra_splits:
        splits.update(extra_splits)
    return {
        "run_name": run_name,
        "env_type": "ko",
        "profiles": ["ml4t"],
        "timeframes": list(timeframes),
        "oot_tickers": ["AAPL", "AMZN"],
        "cert_leverages": list(cert_leverages),
        "position_size": 200.0,
        "trade_fee": 10.0,
        "splits": splits,
    }


def _meta(run_name, bc_samples=5000, position_size=200.0,
          cert_leverages="22,30,60,80", profile="ml4t", timeframe="1Hour",
          seed=42, iterations=60, **reward):
    cfg = {
        "profile": profile,
        "run_name": run_name,
        "env": "ko",
        "timeframes": timeframe,
        "oot_tickers": "AAPL,AMZN",
        "iterations": iterations,
        "train_frac": 0.7,
        "val_frac": 0.15,
        "position_size": position_size,
        "trade_fee": 10.0,
        "cert_leverages": cert_leverages,
        "ko_penalty": 0.05,
        "ko_event_penalty": 0.5,
        "dd_penalty": 0.10,
        "trade_penalty": 0.01,
        "high_lev_ko_penalty": 0.05,
        "high_lev_threshold": 60.0,
        "bc_samples": bc_samples,
        "bc_epochs": 8,
        "bc_anchor": 0.5,
        "variant": "v8b",
        "seed": seed,
    }
    cfg.update(reward)
    return {
        "run_name": run_name,
        "env_type": "ko",
        "profile_arg": profile,
        "profiles": [profile] if profile != "all_3" else ["ml4t", "baseline", "sma_auto"],
        "timeframes": [timeframe],
        "oot_tickers": ["AAPL", "AMZN"],
        "n_actions": 18,
        "iterations": iterations,
        "config": cfg,
    }


def write_run(runs_dir, name, meta, metrics=None, final_metrics=None):
    run_dir = Path(runs_dir) / name
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "train_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    if metrics is not None:
        eval_dir = run_dir / "eval"
        eval_dir.mkdir(parents=True, exist_ok=True)
        (eval_dir / "eval_metrics.json").write_text(
            json.dumps(metrics), encoding="utf-8")
    if final_metrics is not None:
        final_dir = run_dir / "eval_final"
        final_dir.mkdir(parents=True, exist_ok=True)
        (final_dir / "eval_metrics.json").write_text(
            json.dumps(final_metrics), encoding="utf-8")
    return run_dir


# Anker-Tabelle im echten Registry-Format (Abschnitt 6 der echten Registry).
_ANCHOR_TABLE = """**1Hour**

| Anker | Val-Netto-Return (Mittel) | Netto-PnL | MaxDD (Mittel) | Win-Rate | Trades | KO | Gebuehren (Gross; Fee/Gross) |
|---|---:|---:|---:|---:|---:|---|---|
| `v8b_bc5k` (5k) | +0.33 % | 229.88 $ | 4.20 % | 35.00 % | 40 | 18 / 45.00 % | 620.00 $ (849.88 $; 0.7295) |
| `v8b_ml4t` (20k) | +2.83 % | 1982.55 $ | 3.86 % | 47.17 % | 53 | 15 / 28.30 % | 910.00 $ (2892.55 $; 0.3146) |

**15Min**

| Anker | Val-Netto-Return (Mittel) | Netto-PnL | MaxDD (Mittel) | Win-Rate | Trades | KO | Gebuehren (Gross; Fee/Gross) |
|---|---:|---:|---:|---:|---:|---|---|
| `v8b_bc5k` (5k) | -0.72 % | -505.24 $ | 2.71 % | 38.24 % | 34 | 6 / 17.65 % | 620.00 $ (114.76 $; 5.4027) |
| `v8b_ml4t` (20k) | -0.98 % | -685.52 $ | 3.74 % | 48.00 % | 50 | 12 / 24.00 % | 880.00 $ (194.48 $; 4.5248) |
"""

_HASH_LINES = """| `env.py` | `%s` |
| `train_rl.py` | `%s` |
| `eval_rl.py` | `%s` |
""" % ("a" * 64, "b" * 64, "c" * 64)


def write_registry(path, expected_names, anchor_table=True):
    lines = ["# synthetische Registry (Fixture)", "",
             "## Hashes", "", _HASH_LINES, ""]
    lines += [f"- `{n}`" for n in expected_names]
    lines.append("")
    lines.append("Externe Anker (nicht neu): `a28t_v8b_bc5k_ml4t_1h`, "
                 "`a28t_v8b_ml4t_1h`, `a28t_v8b_bc5k_ml4t_15m`, "
                 "`a28t_v8b_ml4t_15m`")
    if anchor_table:
        lines += ["", _ANCHOR_TABLE]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _final_metrics(run_name, rows):
    """eval_final aus {(split, ticker|"Aggregat"): (mean_return, trades)}.

    Echte Split-Semantik (Runde 4): test-by_ticker = Pool-Ticker,
    oot-by_ticker = AAPL/AMZN; ("<split>", "Aggregat") speist das
    Split-Aggregat (Default wie bisher _agg()-Default 0.01/10).
    """
    splits = {}
    for split_name in ("test", "oot"):
        agg_mean, agg_trades = rows.get((split_name, "Aggregat"), (0.01, 10))
        agg = _agg(mean_return=agg_mean, trade_count=agg_trades,
                   exit_counts={"close": agg_trades} if agg_trades else {},
                   ko_count=0)
        by_ticker = {}
        for (sp, ticker), (mean_return, trades) in rows.items():
            if sp == split_name and ticker != "Aggregat":
                by_ticker[ticker] = _agg(
                    mean_return=mean_return, trade_count=trades,
                    exit_counts={"close": trades} if trades else {},
                    ko_count=0)
        splits[split_name] = _split(agg, by_ticker=by_ticker)
    metrics = _metrics(run_name, _agg())
    metrics["splits"] = splits
    return metrics


def _section(text, start, end):
    return text.split(start)[1].split(end)[0]


def _png_dpi(png_path):
    """DPI aus dem pHYs-Chunk der PNG lesen (Pixel pro Meter -> DPI)."""
    data = Path(png_path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        if kind == b"pHYs":
            x_ppm, y_ppm = struct.unpack(">II", data[pos + 8:pos + 16])
            return round(x_ppm / 39.3701), round(y_ppm / 39.3701)
        pos += 12 + length
    raise AssertionError("kein pHYs-Chunk in PNG")


MANDATORY_SECTIONS = [
    "## 1. Kopf",
    "## 2. Methode",
    "## 3. BC-Kurve",
    "## 4. Stake/Hebel",
    "## 5. Reward",
    "## 6. Profilvergleich",
    "## 7. Bestätigung",
    "## 8. Finale Test/OOT",
    "## 9. Fee/Gross + Exit",
    "## 10. Grenzen",
    "## Anhang",
]


class A32ReportTests(unittest.TestCase):
    def _run_gen(self, runs_dir, registry_path, reports_dir):
        return gen.run_report(runs_dir=Path(runs_dir),
                              registry_path=Path(registry_path),
                              reports_dir=Path(reports_dir))

    # --- T4 ------------------------------------------------------------
    def test_t4_fee_gross_na_when_gross_zero_fees_positive(self):
        self.assertEqual(gen.fee_gross_label(0.0, 40.0), "n/a")
        self.assertEqual(gen.fee_gross_label(0.0, 0.0), "n/a")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            agg = _agg(gross=0.0, fees=40.0, trade_count=2,
                       exit_counts={"close": 2}, ko_count=0,
                       cert_stats=[_cert_stat(22, 2, fees=40.0)])
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            # H1: Assertion auf die Zelle des konkreten Laufs in Abschnitt 9.
            sec9 = _section(text, "## 9. Fee/Gross + Exit", "## 10.")
            rows = [ln for ln in sec9.splitlines()
                    if "a32_s1_bc0_ml4t_1h_s42" in ln]
            self.assertTrue(rows, "keine §9-Zeile fuer den Lauf")
            self.assertIn("| n/a |", rows[0])
            self.assertNotIn("inf", sec9.lower())

    def test_t4_fee_gross_na_and_trade_zero_when_both_zero(self):
        self.assertEqual(gen.fee_gross_label(0.0, 0.0), "n/a")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            agg = _agg(gross=0.0, fees=0.0, trade_count=0, exit_counts={},
                       ko_count=0, cert_stats=[_cert_stat(22, 0)])
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            sec9 = _section(text, "## 9. Fee/Gross + Exit", "## 10.")
            row = [ln for ln in sec9.splitlines()
                   if "a32_s1_bc0_ml4t_1h_s42" in ln and "n/a" in ln]
            self.assertTrue(row, "keine Fee/Gross-Zeile mit n/a fuer den Lauf")
            self.assertIn("| 0 |", row[0])

    def test_t4_negative_gross_uses_abs(self):
        # H1: fee/|gross| bei negativem Gross und fees > 0.
        self.assertEqual(gen.fee_gross_label(-200.0, 50.0), "0.2500")
        self.assertEqual(gen.fee_gross_label(-100.0, 10.0), "0.1000")

    # --- T5 ------------------------------------------------------------
    def test_t5_cert_aggregation_by_leverage_value_not_index(self):
        stats = [
            {**_cert_stat(80, 5, wins=2, kos=1, fees=50.0), "cert_idx": 0},
            {**_cert_stat(22, 3, wins=1, kos=0, fees=30.0), "cert_idx": 1},
            {**_cert_stat(80, 2, wins=0, kos=1, fees=20.0), "cert_idx": 2},
            {**_cert_stat(30, 4, wins=2, kos=0, fees=40.0), "cert_idx": 3},
        ]
        by_lev = gen.aggregate_by_leverage(stats)
        self.assertEqual(set(by_lev), {22, 30, 80})
        self.assertEqual(by_lev[80]["trades"], 7)
        self.assertEqual(by_lev[80]["kos"], 2)
        self.assertEqual(by_lev[22]["trades"], 3)
        self.assertEqual(by_lev[30]["trades"], 4)
        self.assertEqual(by_lev[80]["fees_usd"], 70.0)

    def test_t5_exit_counts_sum_to_trade_count(self):
        agg = _agg(trade_count=10,
                   exit_counts={"knockout": 3, "close": 4, "eod": 3})
        self.assertEqual(gen.exit_total(agg), agg["trade_count"])
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("Exit-Summe", text)
            self.assertIn("10/10", text)

    # --- T6 ------------------------------------------------------------
    def test_t6_missing_artifact_banner_and_named_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", _agg()))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42",
                                 "a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("UNVOLLSTÄNDIG", text)
            self.assertIn("missing: a32_s1_bc2k_ml4t_1h_s42", text)
            self.assertEqual(result["missing"], ["a32_s1_bc2k_ml4t_1h_s42"])

    # --- T7 ------------------------------------------------------------
    def test_t7_markdown_deterministic_png_dpi_and_panel_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", _agg()))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"])
            r1 = self._run_gen(runs, reg, tmp / "rep1")
            r2 = self._run_gen(runs, reg, tmp / "rep2")
            self.assertEqual(r1["report_path"].read_bytes(),
                             r2["report_path"].read_bytes())
            self.assertEqual(len(gen.PANEL_TITLES), 7)
            self.assertEqual([t.split()[0] for t in gen.PANEL_TITLES],
                             list("ABCDEFG"))
            self.assertTrue(r1["fig_path"].is_file())
            self.assertEqual(_png_dpi(r1["fig_path"]), (300, 300))

    # --- T8 (geschaerft H1 + W3) ---------------------------------------
    def test_t8_normal_fixture_all_sections_and_eval_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_1h = _final_metrics("a32_c1_win_ml4t_1h_s42_i100", {
                ("test", "Aggregat"): (-0.0072, 70),
                ("oot", "Aggregat"): (0.2204, 84),
                ("test", "DIA"): (0.01, 20), ("test", "MSFT"): (0.0, 25),
                ("oot", "AAPL"): (0.11, 8), ("oot", "AMZN"): (0.03, 5),
            })
            final_15m = _final_metrics("a32_c1_win_ml4t_15m_s42_i100", {
                ("test", "Aggregat"): (0.0, 0), ("oot", "Aggregat"): (0.0, 0),
                ("test", "DIA"): (0.0, 0),
                ("oot", "AAPL"): (0.025, 4), ("oot", "AMZN"): (0.0025, 1),
            })
            expected = ["a32_s1_bc0_ml4t_1h_s42", "a32_s1_bc2k_ml4t_1h_s42",
                        "a32_s1_bc0_ml4t_15m_s42", "a32_s4_win_baseline_1h_s42",
                        "a32_c1_win_<winprof>_1h_s42_i100",
                        "a32_c1_win_<winprof>_15m_s42_i100"]
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42",
                               _agg(mean_return=-0.01, trade_count=0,
                                    exit_counts={}, ko_count=0,
                                    cert_stats=[_cert_stat(80, 0)])))
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)))
            write_run(runs, "a32_s1_bc0_ml4t_15m_s42",
                      _meta("a32_s1_bc0_ml4t_15m_s42", bc_samples=0,
                            timeframe="15Min"),
                      _metrics("a32_s1_bc0_ml4t_15m_s42",
                               _agg(mean_return=0.03),
                               timeframes=("15Min",)))
            # S4-Lauf (Profilvergleich) + Smoke als entdeckter Zusatzlauf.
            write_run(runs, "a32_s4_win_baseline_1h_s42",
                      _meta("a32_s4_win_baseline_1h_s42", profile="baseline"),
                      _metrics("a32_s4_win_baseline_1h_s42",
                               _agg(mean_return=-0.05)))
            write_run(runs, "a32_smokeP2_ml4t_1h",
                      _meta("a32_smokeP2_ml4t_1h", iterations=3),
                      _metrics("a32_smokeP2_ml4t_1h",
                               _agg(mean_return=0.50)))
            # Final gehoert auf den C1-Bestaetigungssieger (Seed 42, 100 Iter.).
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)),
                      final_metrics=final_1h)
            write_run(runs, "a32_c1_win_ml4t_15m_s42_i100",
                      _meta("a32_c1_win_ml4t_15m_s42_i100", iterations=100,
                            timeframe="15Min"),
                      _metrics("a32_c1_win_ml4t_15m_s42_i100",
                               _agg(mean_return=0.01),
                               timeframes=("15Min",)),
                      final_metrics=final_15m)
            write_registry(reg, expected)
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            for heading in MANDATORY_SECTIONS:
                self.assertIn(heading, text)
            self.assertNotIn("UNVOLLSTÄNDIG", text)
            self.assertEqual(result["missing"], [])
            # W3: §6 zeigt nur _s4_-Laeufe (kein S1, kein Smoke).
            sec6 = _section(text, "## 6. Profilvergleich", "## 7.")
            self.assertIn("a32_s4_win_baseline_1h_s42", sec6)
            self.assertNotIn("a32_s1_bc2k_ml4t_1h_s42", sec6)
            self.assertNotIn("a32_smokeP2_ml4t_1h", sec6)
            # H1: exakte Zahlen + Gewinnernamen je TF im Final-Abschnitt.
            sec8 = _section(text, "## 8. Finale Test/OOT", "## 9.")
            for row in (
                "| 1Hour | test | Aggregat (Pool-Ticker) | -0.72 % | 70 |",
                "| 1Hour | oot | Aggregat | +22.04 % | 84 |",
                "| 1Hour | oot | AAPL | +11.00 % | 8 |",
                "| 1Hour | oot | AMZN | +3.00 % | 5 |",
                "| 15Min | test | Aggregat (Pool-Ticker) | +0.00 % | 0 |",
                "| 15Min | oot | Aggregat | +0.00 % | 0 |",
                "| 15Min | oot | AAPL | +2.50 % | 4 |",
                "| 15Min | oot | AMZN | +0.25 % | 1 |",
                "1Hour: a32_s1_bc2k_ml4t_1h_s42",
                "15Min: a32_s1_bc0_ml4t_15m_s42",
                "1Hour: a32_c1_win_ml4t_1h_s42_i100",
                "15Min: a32_c1_win_ml4t_15m_s42_i100",
            ):
                self.assertIn(row, sec8)
            self.assertIn("trade_penalty", text)
            self.assertIn("Keine Profitabilitätsbehauptung", text)

    # --- W1: Platzhalter / bedingte Laeufe ------------------------------
    def test_w1_placeholder_resolved_by_discovered_c1_win_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_c1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.01, 2), ("test", "AMZN"): (0.01, 2),
                ("oot", "AAPL"): (0.01, 2), ("oot", "AMZN"): (0.01, 2),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)))
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.04)),
                      final_metrics=final_c1)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertNotIn("missing: a32_c1_win_<winprof>", text)
            self.assertNotIn("missing: a32_c1_win_ml4t_1h_s42_i100", text)
            self.assertEqual(result["missing"], [])
            self.assertNotIn("UNVOLLSTÄNDIG", text)

    def test_w1_conditional_hlk_and_s4_ml4t_not_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_c1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.01, 2), ("test", "AMZN"): (0.01, 2),
                ("oot", "AAPL"): (0.01, 2), ("oot", "AMZN"): (0.01, 2),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)))
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)),
                      final_metrics=final_c1)
            # FIX1: explizite S3-Basis mit Teil-Hebelmenge {22,30} ->
            # hlk bleibt bedingt/uebersprungen (keine Basis-Annahme mehr).
            write_run(runs, "a32_s3_dd0_ml4t_1h_s42",
                      _meta("a32_s3_dd0_ml4t_1h_s42",
                            cert_leverages="22,30"),
                      _metrics("a32_s3_dd0_ml4t_1h_s42",
                               _agg(mean_return=-0.01),
                               cert_leverages=(22.0, 30.0)))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_s3_dd0_ml4t_1h_s42",
                                 "a32_s3_hlk0_ml4t_1h_s42",
                                 "a32_s3_hlkx2_ml4t_1h_s42",
                                 "a32_s4_win_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertNotIn("missing: a32_s3_hlk0_ml4t_1h_s42", text)
            self.assertNotIn("missing: a32_s4_win_ml4t_1h_s42", text)
            self.assertIn("a32_s3_hlk0_ml4t_1h_s42", result["conditional"])
            self.assertIn("bedingt", text)
            self.assertNotIn("UNVOLLSTÄNDIG", text)

    def test_w1_unresolved_placeholder_stays_incomplete(self):
        # Zwischenstand: C1-win noch nicht da -> ehrlich unvollstaendig,
        # aber kein erfundener konkreter Name und kein missing-Platzhalter.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.01, 2), ("test", "AMZN"): (0.01, 2),
                ("oot", "AAPL"): (0.01, 2), ("oot", "AMZN"): (0.01, 2),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)),
                      final_metrics=final_s1)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["unresolved"],
                             ["a32_c1_win_<winprof>_1h_s42_i100"])
            self.assertTrue(result["incomplete"])
            self.assertIn("UNVOLLSTÄNDIG", text)
            self.assertNotIn("missing: a32_c1_win_<winprof>", text)

    # --- FIX1: hlk-Bedingtheit haengt an der Hebel*-Basis je TF --------
    def _hlk_fixture(self, tmp, basis_csv, hlk_present=False):
        tmp = Path(tmp)
        runs, reg = tmp / "runs", tmp / "registry.md"
        final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
            ("test", "AAPL"): (0.01, 2), ("test", "AMZN"): (0.01, 2),
            ("oot", "AAPL"): (0.01, 2), ("oot", "AMZN"): (0.01, 2),
        })
        write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                  _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                  _metrics("a32_s1_bc2k_ml4t_1h_s42",
                           _agg(mean_return=0.02)),
                  final_metrics=final_s1)
        expected = ["a32_s1_bc2k_ml4t_1h_s42"]
        if basis_csv is not None:
            certs = tuple(float(v) for v in basis_csv.split(","))
            write_run(runs, "a32_s3_dd0_ml4t_1h_s42",
                      _meta("a32_s3_dd0_ml4t_1h_s42",
                            cert_leverages=basis_csv),
                      _metrics("a32_s3_dd0_ml4t_1h_s42",
                               _agg(mean_return=-0.01),
                               cert_leverages=certs))
            expected.append("a32_s3_dd0_ml4t_1h_s42")
        if hlk_present:
            write_run(runs, "a32_s3_hlk0_ml4t_1h_s42",
                      _meta("a32_s3_hlk0_ml4t_1h_s42",
                            cert_leverages="22,30,60,80"),
                      _metrics("a32_s3_hlk0_ml4t_1h_s42",
                               _agg(mean_return=0.0)))
        expected.append("a32_s3_hlk0_ml4t_1h_s42")
        # Final-Pool ist der C1-Sieger: Lauf mit komplettem eval_final.
        write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                  _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                  _metrics("a32_c1_win_ml4t_1h_s42_i100",
                           _agg(mean_return=0.01)),
                  final_metrics=final_s1)
        expected.append("a32_c1_win_<winprof>_1h_s42_i100")
        write_registry(reg, expected)
        return runs, reg

    def test_hlk_full_basis_missing_is_missing_and_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs, reg = self._hlk_fixture(tmp, "22,30,60,80")
            result = self._run_gen(runs, reg, Path(tmp) / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"],
                             ["a32_s3_hlk0_ml4t_1h_s42"])
            self.assertNotIn("a32_s3_hlk0_ml4t_1h_s42",
                             result["conditional"])
            self.assertTrue(result["incomplete"])
            self.assertIn("missing: a32_s3_hlk0_ml4t_1h_s42", text)
            self.assertIn("UNVOLLSTÄNDIG", text)

    def test_hlk_subset_basis_is_conditional_not_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs, reg = self._hlk_fixture(tmp, "22,30")
            result = self._run_gen(runs, reg, Path(tmp) / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertIn("a32_s3_hlk0_ml4t_1h_s42", result["conditional"])
            self.assertNotIn("a32_s3_hlk0_ml4t_1h_s42",
                             result["unresolved"])
            self.assertNotIn("UNVOLLSTÄNDIG", text)

    def test_hlk_unknown_basis_is_unresolved_and_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs, reg = self._hlk_fixture(tmp, None)
            result = self._run_gen(runs, reg, Path(tmp) / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertIn("a32_s3_hlk0_ml4t_1h_s42", result["unresolved"])
            self.assertNotIn("a32_s3_hlk0_ml4t_1h_s42",
                             result["conditional"])
            self.assertTrue(result["incomplete"])
            self.assertIn("UNVOLLSTÄNDIG", text)

    def test_hlk_present_with_full_basis_is_normal_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs, reg = self._hlk_fixture(tmp, "22,30,60,80",
                                          hlk_present=True)
            result = self._run_gen(runs, reg, Path(tmp) / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertNotIn("a32_s3_hlk0_ml4t_1h_s42",
                             result["conditional"])
            self.assertNotIn("a32_s3_hlk0_ml4t_1h_s42",
                             result["unresolved"])
            self.assertNotIn("UNVOLLSTÄNDIG", text)
            sec5 = _section(text, "## 5. Reward", "## 6.")
            self.assertIn("a32_s3_hlk0_ml4t_1h_s42", sec5)

    def test_w1_concrete_v2_registry_win_missing_is_missing(self):
        # Konkretisierte Registry (v2): echter Profilname, Lauf fehlt -> missing.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.01, 2), ("test", "AMZN"): (0.01, 2),
                ("oot", "AAPL"): (0.01, 2), ("oot", "AMZN"): (0.01, 2),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)),
                      final_metrics=final_s1)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_baseline_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"],
                             ["a32_c1_win_baseline_1h_s42_i100"])
            self.assertIn("UNVOLLSTÄNDIG", text)

    # --- W2: Gewinner-Pool ----------------------------------------------
    def test_w2_winner_pool_excludes_smoke_c1_and_seed7(self):
        def fake_run(name, seed, iterations, mean_return):
            return {"name": name, "timeframe": "1Hour",
                    "config": {"seed": seed, "iterations": iterations},
                    "meta": {},
                    "val_agg": _agg(mean_return=mean_return)}
        runs = [
            fake_run("a32_s1_bc2k_ml4t_1h_s42", 42, 60, 0.02),
            fake_run("a32_c1_ref_ml4t_1h_s7_i100", 7, 100, 0.99),
            fake_run("a32_smokeP2_ml4t_1h", 42, 3, 0.50),
            fake_run("a32_s1_bc10k_ml4t_1h_s42", 7, 60, 0.95),
        ]
        winners = gen.select_winners(runs)
        self.assertEqual(winners["1Hour"]["name"], "a32_s1_bc2k_ml4t_1h_s42")
        for run in runs[1:]:
            self.assertFalse(gen.is_winner_pool(run), run["name"])

    def test_w2_flat_winner_marked_flat(self):
        flat = {"name": "a32_s1_bc0_ml4t_1h_s42", "timeframe": "1Hour",
                "config": {"seed": 42, "iterations": 60}, "meta": {},
                "val_agg": _agg(mean_return=0.0, trade_count=0,
                                exit_counts={}, ko_count=0,
                                cert_stats=[_cert_stat(80, 0)])}
        winners = gen.select_winners([flat])
        self.assertEqual(winners["1Hour"]["name"], "a32_s1_bc0_ml4t_1h_s42")
        self.assertTrue(gen.is_flat(winners["1Hour"]))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs_dir, reg = tmp / "runs", tmp / "registry.md"
            final = _final_metrics("a32_s1_bc0_ml4t_1h_s42", {
                ("test", "AAPL"): (0.0, 0), ("test", "AMZN"): (0.0, 0),
                ("oot", "AAPL"): (0.0, 0), ("oot", "AMZN"): (0.0, 0),
            })
            write_run(runs_dir, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42",
                               _agg(mean_return=0.0, trade_count=0,
                                    exit_counts={}, ko_count=0,
                                    cert_stats=[_cert_stat(80, 0)])),
                      final_metrics=final)
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"])
            result = self._run_gen(runs_dir, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            winner_line = [ln for ln in text.splitlines()
                           if ln.startswith("Gewinner je TF (Validation")]
            self.assertTrue(winner_line)
            self.assertIn("Flat", winner_line[0])

    # --- K1: eval_final-Luecke -------------------------------------------
    def test_k1_missing_eval_final_triggers_incomplete(self):
        # K1 (Final-Pool = C1): Screening-Sieger MIT Final zaehlt nicht;
        # C1-win-Seed-42 ohne eval_final -> benannte Luecke + incomplete.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.09, 9), ("test", "AMZN"): (0.09, 9),
                ("oot", "AAPL"): (0.09, 9), ("oot", "AMZN"): (0.09, 9),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)),
                      final_metrics=final_s1)
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertTrue(result["incomplete"])
            self.assertIn("UNVOLLSTÄNDIG", text)
            sec8 = _section(text, "## 8. Finale Test/OOT", "## 9.")
            self.assertIn("eval_final fehlt fuer C1-Bestaetigungssieger "
                          "a32_c1_win_ml4t_1h_s42_i100", sec8)
            # Screening-Final von +9.00 % darf nicht als Final erscheinen.
            self.assertNotIn("+9.00 %", sec8)

    # --- FIX-Runde 3: Final-Pool = C1-Bestaetigungssieger --------------
    def test_final_c1_winner_final_on_c1_no_gap(self):
        # (a) Screening-Sieger S4 ohne Final, C1-win s42 MIT Final.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_c1 = _final_metrics("a32_c1_win_ml4t_1h_s42_i100", {
                ("test", "Aggregat"): (-0.03, 11),
                ("oot", "Aggregat"): (0.05, 12),
                ("test", "DIA"): (0.0, 1), ("test", "GOOG"): (0.0, 1),
                ("test", "JNJ"): (0.0, 1), ("test", "JPM"): (0.0, 1),
                ("test", "MSFT"): (0.0, 1), ("test", "NVDA"): (0.0, 1),
                ("test", "V"): (0.0, 1),
                ("oot", "AAPL"): (0.13, 7), ("oot", "AMZN"): (0.02, 4),
            })
            write_run(runs, "a32_s4_win_baseline_1h_s42",
                      _meta("a32_s4_win_baseline_1h_s42", profile="baseline"),
                      _metrics("a32_s4_win_baseline_1h_s42",
                               _agg(mean_return=0.05)))
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)),
                      final_metrics=final_c1)
            write_registry(reg, ["a32_s4_win_baseline_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertEqual(result["missing"], [])
            self.assertFalse(result["incomplete"])
            self.assertNotIn("UNVOLLSTÄNDIG", text)
            self.assertFalse(any("C1-Bestaetigungssieger" in g
                                 or "eval_final fehlt" in g
                                 for g in result["gaps"]))
            sec8 = _section(text, "## 8. Finale Test/OOT", "## 9.")
            for row in (
                "| 1Hour | test | Aggregat (Pool-Ticker) | -3.00 % | 11 |",
                "| 1Hour | oot | Aggregat | +5.00 % | 12 |",
                "| 1Hour | oot | AAPL | +13.00 % | 7 |",
                "| 1Hour | oot | AMZN | +2.00 % | 4 |",
                "1Hour: a32_s4_win_baseline_1h_s42",
                "1Hour: a32_c1_win_ml4t_1h_s42_i100",
            ):
                self.assertIn(row, sec8)

    def test_final_only_on_screening_winner_not_used(self):
        # (b) eval_final nur auf Screening-Sieger, C1 ohne -> incomplete,
        # Screening-Finalwerte duerfen nicht als Final-Ergebnis erscheinen.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.09, 9), ("test", "AMZN"): (0.09, 9),
                ("oot", "AAPL"): (0.09, 9), ("oot", "AMZN"): (0.09, 9),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)),
                      final_metrics=final_s1)
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertTrue(result["incomplete"])
            self.assertIn("UNVOLLSTÄNDIG", text)
            self.assertTrue(any("C1-Bestaetigungssieger" in g
                                for g in result["gaps"]))
            sec8 = _section(text, "## 8. Finale Test/OOT", "## 9.")
            self.assertNotIn("+9.00 %", sec8)
            self.assertIn("a32_s1_bc2k_ml4t_1h_s42", sec8)

    def test_final_c1_win_seed42_missing_entirely(self):
        # (c) C1-win-Seed-42 fehlt ganz -> unresolved + incomplete, kein Crash.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            final_s1 = _final_metrics("a32_s1_bc2k_ml4t_1h_s42", {
                ("test", "AAPL"): (0.09, 9), ("test", "AMZN"): (0.09, 9),
                ("oot", "AAPL"): (0.09, 9), ("oot", "AMZN"): (0.09, 9),
            })
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)),
                      final_metrics=final_s1)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("a32_c1_win_<winprof>_1h_s42_i100",
                          result["unresolved"])
            self.assertTrue(result["incomplete"])
            self.assertIn("UNVOLLSTÄNDIG", text)
            self.assertTrue(any("C1-Bestaetigungssieger" in g
                                for g in result["gaps"]))
            sec8 = _section(text, "## 8. Finale Test/OOT", "## 9.")
            self.assertNotIn("+9.00 %", sec8)

    def test_k1_oot_without_amzn_gap(self):
        # (b) oot-by_ticker ohne AMZN -> benannte Luecke + incomplete.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)))
            final = _metrics("a32_c1_win_ml4t_1h_s42_i100", _agg())
            final["splits"] = {
                "test": _split(
                    _agg(mean_return=-0.01, trade_count=5,
                         exit_counts={"close": 5}, ko_count=0),
                    by_ticker={"DIA": _agg(mean_return=0.0, trade_count=5,
                                           exit_counts={"close": 5},
                                           ko_count=0)}),
                "oot": _split(
                    _agg(mean_return=0.04, trade_count=6,
                         exit_counts={"close": 6}, ko_count=0),
                    by_ticker={"AAPL": _agg(mean_return=0.04, trade_count=6,
                                            exit_counts={"close": 6},
                                            ko_count=0)}),
            }
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)),
                      final_metrics=final)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            self.assertTrue(any("oot/AMZN" in g for g in result["gaps"]))
            self.assertTrue(result["incomplete"])

    def test_k1_test_aggregate_missing_gap(self):
        # (c) test-Split vorhanden, aber aggregate.rl_agent fehlt -> Gap.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42",
                               _agg(mean_return=0.02)))
            final = _metrics("a32_c1_win_ml4t_1h_s42_i100", _agg())
            test_split = _split(
                _agg(mean_return=-0.01, trade_count=5,
                     exit_counts={"close": 5}, ko_count=0),
                by_ticker={"DIA": _agg(mean_return=0.0, trade_count=5,
                                       exit_counts={"close": 5},
                                       ko_count=0)})
            test_split["aggregate"] = {}
            final["splits"] = {
                "test": test_split,
                "oot": _split(
                    _agg(mean_return=0.04, trade_count=8,
                         exit_counts={"close": 8}, ko_count=0),
                    by_ticker={
                        "AAPL": _agg(mean_return=0.04, trade_count=4,
                                     exit_counts={"close": 4}, ko_count=0),
                        "AMZN": _agg(mean_return=0.04, trade_count=4,
                                     exit_counts={"close": 4}, ko_count=0)}),
            }
            write_run(runs, "a32_c1_win_ml4t_1h_s42_i100",
                      _meta("a32_c1_win_ml4t_1h_s42_i100", iterations=100),
                      _metrics("a32_c1_win_ml4t_1h_s42_i100",
                               _agg(mean_return=0.01)),
                      final_metrics=final)
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42",
                                 "a32_c1_win_<winprof>_1h_s42_i100"])
            result = self._run_gen(runs, reg, tmp / "reports")
            self.assertTrue(any("test-Aggregat fehlt" in g
                                for g in result["gaps"]))
            self.assertTrue(result["incomplete"])

    # --- K2: externe Ankerwerte ------------------------------------------
    def test_k2_external_anchor_values_parsed_and_shown(self):
        registry_text = "# R\n" + _ANCHOR_TABLE
        anchors = gen.parse_external_anchor_values(registry_text)
        self.assertEqual(len(anchors), 4)
        by_key = {(a["timeframe"], a["bc_samples"]): a for a in anchors}
        self.assertEqual(by_key[("1Hour", 5000)]["val_return_pct"], 0.33)
        self.assertEqual(by_key[("1Hour", 5000)]["trades"], 40)
        self.assertEqual(by_key[("1Hour", 20000)]["val_return_pct"], 2.83)
        self.assertEqual(by_key[("15Min", 5000)]["val_return_pct"], -0.72)
        self.assertEqual(by_key[("15Min", 20000)]["trades"], 50)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", _agg()))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"],
                           anchor_table=True)
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            sec3 = _section(text, "## 3. BC-Kurve", "## 4.")
            self.assertIn("+0.33 %", sec3)
            self.assertIn("+2.83 %", sec3)
            self.assertIn("-0.72 %", sec3)
            self.assertIn("a28t_v8b_bc5k_ml4t_1h", sec3)

    def test_k2_two_anchors_gap_and_incomplete(self):
        # FIX2: nur 2 Anker parsebar (1Hour 5k/20k), 15Min fehlt -> Gap.
        partial = """
**1Hour**

| Anker | Val-Netto-Return (Mittel) | Netto-PnL | MaxDD (Mittel) | Win-Rate | Trades | KO | Gebuehren |
|---|---:|---:|---:|---:|---:|---|---|
| `v8b_bc5k` (5k) | +0.33 % | 229.88 $ | 4.20 % | 35.00 % | 40 | 18 / 45.00 % | 620.00 $ |
| `v8b_ml4t` (20k) | +2.83 % | 1982.55 $ | 3.86 % | 47.17 % | 53 | 15 / 28.30 % | 910.00 $ |
"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", _agg()))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"],
                           anchor_table=False)
            reg.write_text(reg.read_text(encoding="utf-8") + partial,
                           encoding="utf-8")
            result = self._run_gen(runs, reg, tmp / "reports")
            anchor_gaps = [g for g in result["gaps"]
                           if "externe A28-Anker" in g]
            self.assertTrue(anchor_gaps)
            self.assertTrue(any("15Min" in g for g in anchor_gaps))
            self.assertTrue(result["incomplete"])

    def test_k2_four_anchors_no_anchor_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s1_bc0_ml4t_1h_s42",
                      _meta("a32_s1_bc0_ml4t_1h_s42", bc_samples=0),
                      _metrics("a32_s1_bc0_ml4t_1h_s42", _agg()))
            write_registry(reg, ["a32_s1_bc0_ml4t_1h_s42"],
                           anchor_table=True)
            result = self._run_gen(runs, reg, tmp / "reports")
            self.assertFalse(any("externe A28-Anker" in g
                                 for g in result["gaps"]))

    # --- K3: Exit-Summenprobe / cert_stats -------------------------------
    def test_k3_exit_mismatch_marked_and_named_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            agg = _agg(trade_count=10, exit_counts={"close": 9})
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            sec9 = _section(text, "## 9. Fee/Gross + Exit", "## 10.")
            self.assertIn("9/10 ⚠", sec9)
            self.assertIn("a32_s1_bc2k_ml4t_1h_s42", sec9)
            self.assertTrue(any("Exit-Summe 9/10" in g
                                for g in result["gaps"]))

    def test_k3_missing_cert_stats_shown_as_na_fehlt(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            agg = _agg()
            agg["cert_stats"] = None
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("cert_stats fehlt", text)
            self.assertIn("n/a (fehlt)", text)

    def test_k3_cert_entry_without_leverage(self):
        stats = [{"trades": 5, "wins": 1, "kos": 0, "fees_usd": 10.0}]
        self.assertEqual(gen.aggregate_by_leverage(stats), {})
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            agg = _agg(cert_stats=stats)
            write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                      _meta("a32_s1_bc2k_ml4t_1h_s42", bc_samples=2000),
                      _metrics("a32_s1_bc2k_ml4t_1h_s42", agg))
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("ohne leverage", text)
            self.assertIn("n/a (fehlt)", text)

    # --- K4: Ladefehler ---------------------------------------------------
    def test_k4_corrupt_eval_metrics_named_gap_no_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            run_dir = write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                                _meta("a32_s1_bc2k_ml4t_1h_s42",
                                      bc_samples=2000),
                                _metrics("a32_s1_bc2k_ml4t_1h_s42", _agg()))
            (run_dir / "eval" / "eval_metrics.json").write_text(
                "{kaputt", encoding="utf-8")
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("UNVOLLSTÄNDIG", text)
            self.assertIn("Ladefehler", text)
            self.assertIn("a32_s1_bc2k_ml4t_1h_s42", text)
            self.assertTrue(any("a32_s1_bc2k_ml4t_1h_s42" in e
                                and "JSONDecodeError" in e
                                for e in result["load_errors"]))

    def test_k4_corrupt_train_meta_named_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            run_dir = write_run(runs, "a32_s1_bc2k_ml4t_1h_s42",
                                _meta("a32_s1_bc2k_ml4t_1h_s42",
                                      bc_samples=2000),
                                _metrics("a32_s1_bc2k_ml4t_1h_s42", _agg()))
            (run_dir / "train_meta.json").write_text(
                "nicht json", encoding="utf-8")
            write_registry(reg, ["a32_s1_bc2k_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn("Ladefehler", text)
            self.assertTrue(any("train_meta" in e and "JSONDecodeError" in e
                                for e in result["load_errors"]))

    # --- H3: Wortlaut + cert-CSV -----------------------------------------
    def test_h3_hash_wording_and_cert_leverages_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs, reg = tmp / "runs", tmp / "registry.md"
            write_run(runs, "a32_s2_lev22-30_ml4t_1h_s42",
                      _meta("a32_s2_lev22-30_ml4t_1h_s42",
                            cert_leverages="22,30"),
                      _metrics("a32_s2_lev22-30_ml4t_1h_s42", _agg(),
                               cert_leverages=(22.0, 30.0)))
            write_registry(reg, ["a32_s2_lev22-30_ml4t_1h_s42"])
            result = self._run_gen(runs, reg, tmp / "reports")
            text = result["report_path"].read_text(encoding="utf-8")
            self.assertIn(
                "Hashes aus Registry übernommen (Live-Gegenprobe P8/T23)",
                text)
            sec4 = _section(text, "## 4. Stake/Hebel", "## 5.")
            self.assertIn("22,30", sec4)
            self.assertNotIn("[22.0", sec4)


if __name__ == "__main__":
    unittest.main()
