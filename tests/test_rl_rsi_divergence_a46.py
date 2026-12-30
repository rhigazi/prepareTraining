"""T46.04-T46.08, T46.12: A46 Gitter, Isolation, extensives RL, Split, Negativkontrolle."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a46_rsi_divergence002"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import a46_experiment as exp  # noqa: E402
from rsi_divergence import (  # noqa: E402
    DivergenceConfig,
    DivergenceResult,
    evaluate_divergence,
    validate_a46_params,
)

MINI_CANDIDATES = [
    {"rsi_period": 14, "lookback": 10, "min_gap": 5, "mode": "regular",
     "tolerance": 1.0, "price_tolerance_atr": 0.0, "atr_period": 14,
     "sma_fast": 38, "sma_slow": 80},
    {"rsi_period": 21, "lookback": 20, "min_gap": 5, "mode": "both",
     "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14,
     "sma_fast": 38, "sma_slow": 80},
]


def _make_mini_data(root: Path):
    raw = root / "raw_data"
    raw.mkdir(parents=True)
    for ticker in ("AAPL", "MSFT", "NVDA"):
        for tf in ("15Min", "1Hour"):
            n = 240
            idx = np.arange(n)
            close = 100.0 + 0.02 * idx + 4.0 * np.sin(2 * np.pi * idx / 24.0)
            rng = np.random.default_rng(abs(hash((ticker, tf))) % (2**32))
            close = close + rng.normal(0, 0.2, n)
            high = close + 0.6
            low = close - 0.6
            open_ = np.concatenate([[close[0]], close[:-1]])
            vol = np.full(n, 1000.0)
            df = pd.DataFrame({
                "t": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC").astype(str),
                "o": open_, "h": high, "l": low, "c": close, "v": vol, "vw": close,
            })
            df.to_csv(raw / f"{ticker}_{tf}_tool.csv", index=False)
    return root


@pytest.fixture(scope="module")
def mini_runs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("a46_mini")
    data_root = _make_mini_data(tmp / "data")
    out1 = tmp / "out1"
    out2 = tmp / "out2"
    kwargs = dict(
        data_root=str(data_root), seeds=[7, 8], iterations=1, n_envs=1,
        rollout=8, episode_len=24, bc_samples=8, bc_epochs=1,
        candidates=MINI_CANDIDATES, cost_bps=5.0, slippage_bps=1.0,
        log=lambda *_a, **_k: None,
    )
    res1 = exp.run_experiment(EXP_DIR, out1, **kwargs)
    res2 = exp.run_experiment(EXP_DIR, out2, **kwargs)
    return tmp, out1, out2, res1, res2, data_root


# ---------------------------------------------------------------------------
# T46.04 Parametergitter-Statistik + exakte Fixture
# ---------------------------------------------------------------------------
def test_t46_04_relevanz_fixture_exakte_werte():
    high, low, close = _fixture_series()
    n = len(close)
    signals = np.zeros(n, dtype=int)
    strength = np.zeros(n, dtype=float)
    # Kontrollierte Signale: 3 Treffer (Index 20/40/60) + 2 Fehltreffer.
    from rsi_divergence import swing_labels
    tp, evaluated = swing_labels(high, low, close, 2, 2, 0.2, 14)
    lows = np.where(tp == 1)[0]
    highs = np.where(tp == -1)[0]
    hit_idx = [int(lows[2]), int(lows[3]), int(highs[2])]
    miss_idx = []
    for i in range(20, n - 10):
        if i in hit_idx or tp[i] != 0:
            continue
        if not np.any(tp[i:i + 3] == 1) and not np.any(tp[i:i + 3] == -1):
            miss_idx.append(i)
        if len(miss_idx) >= 2:
            break
    for i in hit_idx:
        signals[i] = 1 if i in set(int(v) for v in lows) else -1
        strength[i] = 2.0
    for i in miss_idx:
        signals[i] = 1
        strength[i] = 1.0
    res = DivergenceResult(
        signals=signals.astype(np.int8), bullish=signals > 0, bearish=signals < 0,
        strength=strength, regular=np.ones(n, dtype=bool),
        pivot_idx=np.full(n, -1, dtype=np.int64), rsi=np.full(n, 50.0),
        config=DivergenceConfig(rsi_period=14, lookback=10, min_gap=5),
    )
    stats = evaluate_divergence(
        high, low, close, horizon=2, divergence=res,
        label_rule={"window_left": 2, "window_right": 2, "min_move_atr": 0.2,
                    "atr_period": 14},
    )
    assert stats["n_signals"] == 5
    assert stats["hits"] == 3
    assert stats["hit_rate"] == pytest.approx(3 / 5)
    assert stats["lift"] is not None and stats["lift"] > 1.0
    assert 0.0 <= stats["pr_auc"] <= 1.0


def _fixture_series(n=120):
    idx = np.arange(n)
    close = 100.0 + 6.0 * np.sin(2.0 * np.pi * idx / 12.0)
    return close + 0.5, close - 0.5, close


def test_t46_04_gitterergebnisse_vollstaendig():
    grid_dir = EXP_DIR / "results" / "grid"
    pooled_path = grid_dir / "grid_pooled.json"
    assert pooled_path.is_file(), "A46-Gitterergebnis fehlt (run_grid.py ausfuehren)"
    data = json.loads(pooled_path.read_text(encoding="utf-8"))
    assert data["n_csv"] == 33
    assert len(data["combos"]) == 30  # 10 Lookbacks x 3 RSI-Perioden
    assert len(data["ranking_validation"]) == 30
    for name, combo in data["combos"].items():
        for key in ("pooled", "pooled_validation", "by_timeframe", "by_ticker",
                    "sma_cross"):
            assert key in combo, f"{name}: {key} fehlt"
        assert set(combo["by_timeframe"]) == {"5Min", "15Min", "1Hour"}
        assert len(combo["by_ticker"]) == 11
        assert combo["params"]["lookback"] in range(10, 101, 10)
        assert combo["params"]["rsi_period"] in (14, 21, 28)
        for metric in ("n_signals", "hit_rate", "base_rate", "lift", "pr_auc"):
            assert metric in combo["pooled"]
    with open(grid_dir / "grid_by_file.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 30 * 33
    with open(grid_dir / "grid_by_timeframe.csv", encoding="utf-8") as fh:
        tf_rows = list(csv.DictReader(fh))
    assert len(tf_rows) == 30 * 3


# ---------------------------------------------------------------------------
# T46.05 Isolation / Overwrite-Guard / A45-Bestand
# ---------------------------------------------------------------------------
def test_t46_05_isolation_und_overwrite_guard(tmp_path):
    assert exp.validate_exp_id("20261230_a46_test001") == "20261230_a46_test001"
    for bad in ("", "../evil", "a/b", "nonexistent", ".."):
        with pytest.raises(exp.IsolationError):
            exp.validate_exp_id(bad)
    target = tmp_path / "existing"
    target.mkdir()
    (target / "file.txt").write_text("x", encoding="utf-8")
    with pytest.raises(exp.IsolationError):
        exp.ensure_output_dir(target, allow_overwrite=False)
    exp.ensure_output_dir(target, allow_overwrite=True)
    snap1 = exp.snapshot_files(EXP_DIR)
    snap2 = exp.snapshot_files(EXP_DIR)
    assert snap1 == snap2
    assert "a46_env.py" in snap1 and "a46_experiment.py" in snap1
    assert "rsi_divergence.py" in snap1
    assert not any(k.startswith(("results/", "reports/", "runs/")) for k in snap1)


def test_t46_05_a45_bestand_unveraendert():
    for rel in ("rl_trader/experiments/20261230_a45_rsi_divergence001",
                "rhcharting_package/rsi_divergence_opt"):
        proc = subprocess.run(
            ["git", "-C", str(REPO), "status", "--porcelain", "--", rel],
            capture_output=True, text=True, check=True,
        )
        assert proc.stdout.strip() == "", f"A45-Bestand veraendert: {rel}: {proc.stdout}"
    a45_manifest = json.loads(
        (REPO / "rhcharting_package" / "rsi_divergence_opt" / "model.json")
        .read_text(encoding="utf-8"))
    assert a45_manifest["version"] == "1.0.0"


# ---------------------------------------------------------------------------
# T46.06 Extensives Setup / Reproduzierbarkeit
# ---------------------------------------------------------------------------
def test_t46_06_extensives_setup_konfiguriert_und_wirksam():
    assert len(exp.DEFAULT_SEEDS) >= 3
    assert exp.ITERATIONS >= 50
    assert len(exp.DEFAULT_CANDIDATES) >= 12
    assert set(exp.GRID_LOOKBACKS) == set(range(10, 101, 10))
    assert len(exp.GRID_RSI_PERIODS) >= 3
    for cand in exp.DEFAULT_CANDIDATES:
        cfg = validate_a46_params(cand)
        assert 10 <= cfg.lookback <= 100
    config = json.loads((EXP_DIR / "config.json").read_text(encoding="utf-8"))
    assert len(config["seeds"]) >= 3
    assert config["rl"]["iterations"] >= 50
    assert len(config["divergence_candidates"]) >= 12


def test_t46_06_mini_lauf_reproduzierbar(mini_runs):
    _, out1, out2, res1, res2, _ = mini_runs
    assert res1["seeds"] == [7, 8]
    assert len(res1["candidates"]) == len(MINI_CANDIDATES)
    assert res1["selected"]["name"] == res2["selected"]["name"]
    assert res1["selected"]["params"] == res2["selected"]["params"]
    for split in ("validation", "test", "oot"):
        assert res1["baseline"][split] == res2["baseline"][split]
        assert res1["selected"][split] == res2["selected"][split]
    assert (out1 / "results.json").is_file()
    assert (out2 / "results.json").is_file()


# ---------------------------------------------------------------------------
# T46.07 Split-Disziplin
# ---------------------------------------------------------------------------
def test_t46_07_auswahl_nur_auf_validation(mini_runs):
    exp.check_selection_split("val")
    for split in ("test", "oot", "train", "VAL"):
        with pytest.raises(ValueError):
            exp.check_selection_split(split)
    scores = {
        "a": {"validation": {"mean_net_return": 0.10, "total_trades": 2,
                             "mean_max_drawdown": 0.1}},
        "b": {"validation": {"mean_net_return": 0.02, "total_trades": 5,
                             "mean_max_drawdown": 0.1}},
    }
    best, metrics = exp.select_best_candidate(scores)
    assert best == "a" and metrics["mean_net_return"] == pytest.approx(0.10)
    with pytest.raises(ValueError):
        exp.select_best_candidate({
            "a": {"split": "test", "validation": {"mean_net_return": 1.0}},
        })
    with pytest.raises(ValueError):
        exp.select_best_candidate({
            "a": {"validation": {"mean_net_return": 0.1},
                  "test": {"mean_net_return": 9.9}},
        })
    _, out1, _, res1, _, _ = mini_runs
    best_json = json.loads((out1 / "best_params.json").read_text(encoding="utf-8"))
    assert best_json["selection_split"] == "val"
    assert best_json["params"] in MINI_CANDIDATES


# ---------------------------------------------------------------------------
# T46.08 Baseline vs. Divergenz + Negativkontrolle
# ---------------------------------------------------------------------------
def test_t46_08_baseline_vs_divergenz_und_negativkontrolle(mini_runs):
    _, out1, _, res1, _, _ = mini_runs
    for block in ("validation", "test", "oot"):
        m = res1["baseline"][block]
        for key in ("mean_net_return", "mean_trades", "mean_max_drawdown", "ko_rate"):
            assert np.isfinite(float(m[key]))
    csv_text = (out1 / "comparison.csv").read_text(encoding="utf-8")
    assert "method,split,mean_net_return" in csv_text
    assert "baseline,test" in csv_text
    assert "negative_shuffled" in csv_text and "negative_shifted" in csv_text
    assert "validation" in csv_text and "oot" in csv_text
    neg = res1["negative_control"]["summary"]
    assert "ok" in neg and "shuffled_mean_net" in neg and "shifted_mean_net" in neg
    base = {"mean_net_return": 0.00}
    clean = {"mean_net_return": 0.03}
    ok_ctrl = exp.summarize_negative_control(
        base, clean, {"mean_net_return": 0.001}, {"mean_net_return": -0.002})
    assert ok_ctrl["ok"] is True
    bad_ctrl = exp.summarize_negative_control(
        base, clean, {"mean_net_return": 0.05}, {"mean_net_return": 0.04})
    assert bad_ctrl["ok"] is False
    report = (out1.parent / "reports" / "a46_experiment_report.md").read_text(encoding="utf-8")
    assert "Negativkontrolle" in report
    assert "ausschließlich auf **Validation**" in report


def test_t46_08_echter_lauf_erfuellt_budget_und_kriterien():
    results_path = EXP_DIR / "results" / "run001" / "results.json"
    assert results_path.is_file(), "A46-RL-Ergebnis fehlt (run_a46.py ausfuehren)"
    data = json.loads(results_path.read_text(encoding="utf-8"))
    assert len(data["seeds"]) >= 3
    assert data["config"]["iterations"] >= 50
    assert len(data["candidates"]) >= 12
    for cand in data["candidates"]:
        assert len(cand["validation_by_seed"]) >= 3
    # Auswahl auf Validation: Gewinner bester mittlerer Val-Net-Return.
    best_val = max(c["validation"]["mean_net_return"] for c in data["candidates"])
    assert data["selected"]["validation"]["mean_net_return"] == pytest.approx(best_val)
    for split in ("validation", "test", "oot"):
        for block in ("baseline", "selected"):
            m = data[block][split]
            assert np.isfinite(float(m["mean_net_return"]))
            assert np.isfinite(float(m["mean_max_drawdown"]))
    assert "summary" in data["negative_control"]
    assert (EXP_DIR / "results" / "run001" / "comparison.csv").is_file()
    assert (EXP_DIR / "results" / "reports" / "a46_experiment_report.md").is_file()


# ---------------------------------------------------------------------------
# T46.12 Determinismus / keine Rohdaten/Secrets
# ---------------------------------------------------------------------------
def test_t46_12_keine_rohdaten_oder_zips_getrackt():
    tracked_raw = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "raw_data"],
        capture_output=True, text=True, check=True).stdout.strip()
    assert tracked_raw == ""
    for path in ("raw_data/AAPL_1Hour_tool.csv",
                 "rhcharting_package/rsi_divergence_opt_v2.zip"):
        proc = subprocess.run(["git", "-C", str(REPO), "check-ignore", path],
                              capture_output=True, text=True)
        assert proc.returncode == 0, f"{path} muss gitignored sein"
