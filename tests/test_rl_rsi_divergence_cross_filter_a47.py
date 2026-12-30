"""T47.09-T47.10: A47 Isolation/Overwrite-Guard/Snapshot, Mini-End-to-End-Lauf,
Bericht, OKF und Export-Entscheidung."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a47_rsi_cross_filter003"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import a47_experiment as exp  # noqa: E402
from a47_cross_filter import BacktestConfig  # noqa: E402

MINI_CANDIDATES = [
    {"rsi_period": 14, "lookback": 10, "min_gap": 5, "mode": "regular",
     "tolerance": 1.0, "price_tolerance_atr": 0.0, "atr_period": 14,
     "sma_fast": 38, "sma_slow": 80},
    {"rsi_period": 21, "lookback": 20, "min_gap": 5, "mode": "regular",
     "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14,
     "sma_fast": 38, "sma_slow": 80},
]
MINI_RULES = [
    {"max_abs_spread_atr": None, "max_bars_since_cross": None,
     "direction_aware": True},
    {"max_abs_spread_atr": 2.0, "max_bars_since_cross": None,
     "direction_aware": True},
]


def _make_mini_data(root: Path):
    raw = root / "raw_data"
    raw.mkdir(parents=True)
    for ticker in ("AAPL", "MSFT", "NVDA"):
        for tf in ("15Min", "1Hour"):
            n = 300
            idx = np.arange(n)
            close = (100.0 + 0.03 * idx + 5.0 * np.sin(2 * np.pi * idx / 30.0)
                     + 1.5 * np.sin(2 * np.pi * idx / 11.0))
            rng = np.random.default_rng(abs(hash((ticker, tf))) % (2**32))
            close = close + rng.normal(0, 0.25, n)
            high = close + 0.7
            low = close - 0.7
            open_ = np.concatenate([[close[0]], close[:-1]])
            vol = np.full(n, 1000.0)
            df = pd.DataFrame({
                "t": pd.date_range("2026-01-01", periods=n, freq="h",
                                   tz="UTC").astype(str),
                "o": open_, "h": high, "l": low, "c": close, "v": vol, "vw": close,
            })
            df.to_csv(raw / f"{ticker}_{tf}_tool.csv", index=False)
    return root


@pytest.fixture(scope="module")
def mini_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("a47_mini")
    data_root = _make_mini_data(tmp / "data")
    out_dir = tmp / "out1"
    result = exp.run_experiment(
        EXP_DIR, out_dir, data_root=str(data_root),
        seeds=[42, 43], horizons=(5, 10),
        divergence_candidates=MINI_CANDIDATES,
        rule_grid=MINI_RULES,
        backtest_cfg=BacktestConfig(cost_bps=5.0, slippage_bps=1.0,
                                    max_hold_bars=5, atr_stop_mult=2.0),
        log=lambda *_a, **_k: None,
    )
    return tmp, data_root, out_dir, result


# ---------------------------------------------------------------------------
# T47.09 Isolation & Bestandsschutz
# ---------------------------------------------------------------------------
def test_t47_09_isolation_guard_snapshot_und_bestand(tmp_path):
    assert exp.EXPERIMENT_ID == "20261230_a47_rsi_cross_filter003"
    assert exp.validate_exp_id(exp.EXPERIMENT_ID) == exp.EXPERIMENT_ID
    for bad in ("", "foo", "/abs", "2026/a", "..", "2026_a\\b"):
        with pytest.raises(exp.IsolationError):
            exp.validate_exp_id(bad)

    out = tmp_path / "out"
    out.mkdir()
    (out / "belegt.txt").write_text("x", encoding="utf-8")
    with pytest.raises(exp.IsolationError):
        exp.ensure_output_dir(out)
    exp.ensure_output_dir(out, allow_overwrite=True)  # erlaubt mit Flag

    manifest = exp.write_source_manifest(EXP_DIR, seed=42)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["experiment_id"] == exp.EXPERIMENT_ID
    assert "a47_cross_filter.py" in data["files"]
    assert "a47_experiment.py" in data["files"]
    assert all(len(v) == 64 for v in data["files"].values())
    assert not any(k.startswith("results/") for k in data["files"])

    # A45/A46-Experimente und bestehende RHCharting-Pakete byte-identisch
    # (keine uncommitteten Aenderungen in diesen Pfaden).
    tracked = [
        "rl_trader/experiments/20261230_a45_rsi_divergence001",
        "rl_trader/experiments/20261230_a46_rsi_divergence002",
        "rhcharting_package",
    ]
    status = subprocess.run(
        ["git", "-C", str(REPO), "status", "--porcelain", "--", *tracked],
        capture_output=True, text=True, check=True,
    )
    assert status.stdout.strip() == "", status.stdout
    # v2-Paket unveraendert Version 2.0.0.
    model = json.loads((REPO / "rhcharting_package" / "rsi_divergence_opt_v2"
                        / "model.json").read_text(encoding="utf-8"))
    assert model["version"] == "2.0.0"
    # Neue A47-Experimentmappe importiert keinen A46-Modulcode (nur der
    # mitgefuehrte Kompatibilitaets-Helfer validate_a46_params im Snapshot).
    for name in ("a47_cross_filter.py", "a47_experiment.py", "run_a47.py"):
        text = (EXP_DIR / name).read_text(encoding="utf-8")
        for forbidden in ("a46_experiment", "a46_env", "a46_ppo", "from a46",
                          "import a46"):
            assert forbidden not in text


# ---------------------------------------------------------------------------
# T47.10 End-to-End Mini-Lauf, Bericht, OKF, Export-Entscheidung
# ---------------------------------------------------------------------------
def test_t47_10_mini_lauf_struktur_bericht_und_urteil(mini_run):
    tmp, data_root, out_dir, result = mini_run
    assert result["experiment_id"] == exp.EXPERIMENT_ID
    assert result["config"]["selection_split"] == "val"
    assert result["config"]["horizons"] == [5, 10]
    assert result["config"]["backtest"]["cost_bps"] == 5.0
    assert result["config"]["backtest"]["slippage_bps"] == 1.0
    assert result["data_manifest"]["n_files"] == 6

    # Bedingte Statistik fuer alle H-Gruppen
    stats = result["conditional_stats_overall_selected"]
    for h in (5, 10):
        groups = stats["horizons"][h]["groups"]
        for key in ("cross_in_h", "no_cross_in_h", "all", "baseline",
                    "cross_in_h_direction_matched", "cross_in_h_golden",
                    "cross_in_h_death"):
            assert key in groups
        assert groups["cross_in_h"]["n"] + groups["no_cross_in_h"]["n"] == \
            groups["all"]["n"]
    assert "relevance_by_timeframe" in result["divergence_stats"][0]
    assert "relevance_by_ticker" in result["divergence_stats"][0]
    # Splits in der Statistik vorhanden
    assert set(result["divergence_stats"][0]["relevance_by_split"]) >= {
        "train", "val", "test", "oot"}

    # Backtests: getrennte Verfahren, val/test/oot, Ex-post klar als Lookahead
    bt = result["backtests"]
    for method in ("baseline", "all_divergences", "causal",
                   "ex_post_selected_h", "ex_post_direction_matched",
                   "no_cross_selected_h"):
        assert set(bt[method]) >= {"val", "test", "oot"}
        for split in ("val", "test", "oot"):
            assert "mean_net_return" in bt[method][split]
            assert "total_trades" in bt[method][split]
            assert "mean_max_drawdown" in bt[method][split]
            assert "hit_rate" in bt[method][split]
    assert set(result["ex_post_by_horizon"]) == {5, 10}

    # Auswahl nur Validation + Regel enthaelt H
    assert result["selected"]["validation"]["split"] == "val"
    assert result["selected"]["params"]["rule"]["horizon"] in (5, 10)
    assert result["selected"]["horizon"] == result["selected"]["params"]["horizon"]

    # Negativkontrolle vorhanden und ehrlich flags
    neg = result["negative_control"]
    assert isinstance(neg["summary"]["ok"], bool)
    for key in ("signals_shuffled", "signals_shifted",
                "cross_shuffled_ex_post", "cross_shifted_ex_post"):
        assert "val" in neg[key] and "test" in neg[key]
        assert "mean_net_return" in neg[key]["val"]

    # Urteil explizit
    verdict = result["verdict"]
    assert isinstance(verdict["hypothesis_confirmed"], bool)
    assert isinstance(verdict["export_package_v3"], bool)
    assert len(verdict["lift_by_horizon"]) == 2
    assert verdict["verdict"]
    assert verdict["negative_control_ok"] == neg["summary"]["ok"]

    # Dateien und Bericht
    for name in ("results.json", "selected_params.json", "comparison.csv"):
        assert (out_dir / name).exists()
    report = (out_dir.parent / "reports" / "a47_cross_filter_report.md").read_text(
        encoding="utf-8")
    assert "Ehrliches Urteil" in report
    assert "LOOKAHEAD" in report
    assert "Negativkontrolle" in report
    assert "Reproduktion" in report
    assert "5.0 bps" in report and "1.0 bps" in report
    csv = (out_dir / "comparison.csv").read_text(encoding="utf-8")
    assert "baseline,val" in csv and "causal,oot" in csv

    # Isolationsmanifest im Lauf geschrieben
    assert (EXP_DIR / "source_manifest.json").exists()
    manifest = json.loads((EXP_DIR / "source_manifest.json").read_text(encoding="utf-8"))
    assert manifest["experiment_id"] == exp.EXPERIMENT_ID

    # Export-Entscheidung: bei negativem Urteil kein v3-Paket, v2 bleibt.
    if not verdict["export_package_v3"]:
        assert not (REPO / "rhcharting_package" / "rsi_divergence_cross_opt").exists()
        model = json.loads((REPO / "rhcharting_package" / "rsi_divergence_opt_v2"
                            / "model.json").read_text(encoding="utf-8"))
        assert model["version"] == "2.0.0"


def test_t47_10_ueberschreibt_nicht_ohne_flag(mini_run):
    _, data_root, out_dir, _ = mini_run
    with pytest.raises(exp.IsolationError):
        exp.run_experiment(
            EXP_DIR, out_dir, data_root=str(data_root), seeds=[42],
            horizons=(5,), divergence_candidates=MINI_CANDIDATES[:1],
            rule_grid=MINI_RULES[:1],
            backtest_cfg=BacktestConfig(max_hold_bars=5, atr_stop_mult=2.0),
            log=lambda *_a, **_k: None,
        )


def test_t47_10_okf_dokumentation_vorhanden():
    """OKF-Bündel am Aufgabenende: F36, Aufgabe/Frontmatter, Log, Entscheidung."""
    task = (REPO / "wissen" / "aufgaben"
            / "a47-rsi-divergenzen-vor-sma-cross-backtest.md").read_text(encoding="utf-8")
    assert "task_status: zur Abnahme" in task
    assert "2026-12-30" in task and "# Ergebnisse" in task
    f36 = list((REPO / "wissen" / "features").glob("f36-*.md"))
    assert len(f36) == 1
    f36_text = f36[0].read_text(encoding="utf-8")
    assert "A47" in f36_text and "status: umgesetzt" in f36_text
    features = (REPO / "wissen" / "features.md").read_text(encoding="utf-8")
    assert "**F36:**" in features and "A47" in features
    log = (REPO / "wissen" / "log.md").read_text(encoding="utf-8")
    assert "A47" in log
    decisions = (REPO / "wissen" / "entscheidungen" / "log.md").read_text(encoding="utf-8")
    assert "A47" in decisions
    index = (REPO / "wissen" / "aufgaben" / "index.md").read_text(encoding="utf-8")
    assert "A47" in index
