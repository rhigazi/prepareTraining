"""T45.04-T45.08, T45.10/11: Isolation, Split-Disziplin, RL-Vergleich, Negativkontrolle."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a45_rsi_divergence001"
if str(EXP_DIR) not in sys.path:
    sys.path.append(str(EXP_DIR))

from a45_experiment import (  # noqa: E402
    IsolationError,
    check_selection_split,
    ensure_output_dir,
    run_experiment,
    select_best_candidate,
    snapshot_files,
    summarize_negative_control,
    validate_exp_id,
    write_source_manifest,
)

MINI_CANDIDATES = [
    {"rsi_period": 14, "lookback": 3, "min_gap": 5, "mode": "regular",
     "tolerance": 1.0, "price_tolerance_atr": 0.0, "atr_period": 14},
    {"rsi_period": 7, "lookback": 2, "min_gap": 4, "mode": "both",
     "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14},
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
    tmp = tmp_path_factory.mktemp("a45_mini")
    data_root = _make_mini_data(tmp / "data")
    out1 = tmp / "out1"
    out2 = tmp / "out2"
    kwargs = dict(
        data_root=str(data_root), seed=7, iterations=1, n_envs=1, rollout=8,
        episode_len=24, bc_samples=8, bc_epochs=1,
        candidates=MINI_CANDIDATES, cost_bps=5.0, slippage_bps=1.0,
        log=lambda *_a, **_k: None,
    )
    res1 = run_experiment(EXP_DIR, out1, **kwargs)
    res2 = run_experiment(EXP_DIR, out2, **kwargs)
    return tmp, out1, out2, res1, res2, data_root


# ---------------------------------------------------------------------------
# T45.04 Split-Disziplin
# ---------------------------------------------------------------------------
def test_t45_04_auswahl_nur_auf_validation():
    check_selection_split("val")
    for split in ("test", "oot", "train", "VAL"):
        with pytest.raises(ValueError):
            check_selection_split(split)
    scores = {
        "a": {"validation": {"mean_net_return": 0.10, "total_trades": 2, "mean_max_drawdown": 0.1}},
        "b": {"validation": {"mean_net_return": 0.02, "total_trades": 5, "mean_max_drawdown": 0.1}},
    }
    best, metrics = select_best_candidate(scores)
    assert best == "a" and metrics["mean_net_return"] == pytest.approx(0.10)
    with pytest.raises(ValueError):
        select_best_candidate({
            "a": {"split": "test", "validation": {"mean_net_return": 1.0}},
        })
    with pytest.raises(ValueError):
        select_best_candidate({
            "a": {"validation": {"mean_net_return": 0.1}, "test": {"mean_net_return": 9.9}},
        })


def test_t45_04_gewaehltes_ist_bestes_auf_validation(mini_runs):
    _, _, _, res, _, _ = mini_runs
    candidate_vals = {c["name"]: c["validation"] for c in res["candidates"]}
    best_val = max(candidate_vals.values(), key=lambda m: (m["mean_net_return"],
                                                           m["total_trades"]))
    sel = res["selected"]
    assert sel["validation"]["mean_net_return"] == pytest.approx(best_val["mean_net_return"])
    assert sel["params"] in [c["params"] for c in res["candidates"]]


# ---------------------------------------------------------------------------
# T45.05 Isolation / Overwrite-Guard / Snapshot
# ---------------------------------------------------------------------------
def test_t45_05_isolation_und_overwrite_guard(tmp_path):
    assert validate_exp_id("20261230_a45_test001") == "20261230_a45_test001"
    for bad in ("", "../evil", "a/b", "nonexistent", ".."):
        with pytest.raises(IsolationError):
            validate_exp_id(bad)
    target = tmp_path / "existing"
    target.mkdir()
    (target / "file.txt").write_text("x", encoding="utf-8")
    with pytest.raises(IsolationError):
        ensure_output_dir(target, allow_overwrite=False)
    ensure_output_dir(target, allow_overwrite=True)
    fresh = ensure_output_dir(tmp_path / "fresh", allow_overwrite=False)
    assert fresh.is_dir()

    snap1 = snapshot_files(EXP_DIR)
    snap2 = snapshot_files(EXP_DIR)
    assert snap1 == snap2 and "a45_env.py" in snap1 and "rsi_divergence.py" in snap1
    assert not any(k.startswith(("results/", "reports/", "tests/")) for k in snap1)
    manifest_path = write_source_manifest(EXP_DIR, seed=42)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["experiment_id"] == EXP_DIR.name
    assert manifest["files"] == snap1


def test_t45_05_bestehende_module_bleiben_unveraendert(mini_runs):
    _, _, _, _, _, _ = mini_runs
    # Kernmodule von rl_trader werden vom Experiment nicht ueberschrieben.
    expected = {
        "rl_trader/env.py": REPO / "rl_trader" / "env.py",
        "rl_trader/train_rl.py": REPO / "rl_trader" / "train_rl.py",
        "rl_trader/eval_rl.py": REPO / "rl_trader" / "eval_rl.py",
    }
    for label, path in expected.items():
        assert path.is_file(), f"{label} fehlt"
    tracked = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--",
                              "rl_trader/env.py", "rl_trader/train_rl.py",
                              "rl_trader/eval_rl.py"],
                             capture_output=True, text=True, check=True).stdout.strip()
    assert tracked == "", f"Bestehende rl_trader-Module wurden veraendert: {tracked}"


# ---------------------------------------------------------------------------
# T45.06 Baseline vs. Divergenz deterministisch inkl. Netto/Trades/DD/KO
# ---------------------------------------------------------------------------
def test_t45_06_baseline_vs_divergenz_deterministisch(mini_runs):
    _, out1, out2, res1, res2, _ = mini_runs
    for split in ("validation", "test", "oot"):
        assert res1["baseline"][split] == res2["baseline"][split]
        assert res1["selected"][split] == res2["selected"][split]
    for block in ("validation", "test", "oot"):
        m = res1["baseline"][block]
        for key in ("mean_net_return", "mean_trades", "mean_max_drawdown", "ko_rate"):
            assert np.isfinite(float(m[key]))
    csv_text = (out1 / "comparison.csv").read_text(encoding="utf-8")
    assert "method,split,mean_net_return" in csv_text
    assert "baseline,test" in csv_text
    assert "negative_shuffled" in csv_text and "negative_shifted" in csv_text
    assert out1.joinpath("results.json").is_file()
    assert out2.joinpath("results.json").is_file()


# ---------------------------------------------------------------------------
# T45.07 Parameter-Suche reproduzierbar + auf Validation
# ---------------------------------------------------------------------------
def test_t45_07_parameter_suche_reproduzierbar(mini_runs):
    _, out1, _, res1, res2, _ = mini_runs
    best_path = out1 / "best_params.json"
    best = json.loads(best_path.read_text(encoding="utf-8"))
    assert best["selection_split"] == "val"
    assert best["seed"] == 7
    assert best["params"] in MINI_CANDIDATES
    assert best["selected_name"] == res2["selected"]["name"]
    assert best["params"] == res2["selected"]["params"]
    assert res1["selected"]["name"] == res2["selected"]["name"]
    # Alle Kandidaten wurden auf Validation dokumentiert.
    assert len(res1["candidates"]) == len(MINI_CANDIDATES)
    for cand in res1["candidates"]:
        assert cand["validation"]["split"] == "val"
        assert "relevance_val" in cand


# ---------------------------------------------------------------------------
# T45.08 Negativkontrolle
# ---------------------------------------------------------------------------
def test_t45_08_negativkontrolle_logik_und_bericht(mini_runs):
    base = {"mean_net_return": 0.00}
    clean = {"mean_net_return": 0.03}
    ok_ctrl = summarize_negative_control(base, clean,
                                         {"mean_net_return": 0.001},
                                         {"mean_net_return": -0.002})
    assert ok_ctrl["ok"] is True
    assert not ok_ctrl["shuffled_systematic_advantage"]
    bad_ctrl = summarize_negative_control(base, clean,
                                          {"mean_net_return": 0.05},
                                          {"mean_net_return": 0.04})
    assert bad_ctrl["ok"] is False
    assert bad_ctrl["shuffled_systematic_advantage"]
    assert bad_ctrl["shifted_systematic_advantage"]
    _, out1, _, res1, _, _ = mini_runs
    neg = res1["negative_control"]
    assert "summary" in neg and "shuffled" in neg and "shifted" in neg
    report = (out1.parent / "reports" / "a45_experiment_report.md").read_text(encoding="utf-8")
    assert "Negativkontrolle" in report and "ausschließlich auf **Validation**" in report


# ---------------------------------------------------------------------------
# T45.10/11 Determinismus + keine Rohdaten/Artefakte im Git
# ---------------------------------------------------------------------------
def test_t45_10_zwei_laeufe_gleiche_ergebnisse(mini_runs):
    _, _, _, res1, res2, _ = mini_runs
    assert res1["selected"]["params"] == res2["selected"]["params"]
    assert res1["negative_control"]["summary"] == res2["negative_control"]["summary"]


def test_t45_11_keine_rohdaten_oder_zips_getrackt():
    tracked_raw = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "raw_data"],
        capture_output=True, text=True, check=True).stdout.strip()
    assert tracked_raw == ""
    for path in ("raw_data/AAPL_1Hour_tool.csv", "rhcharting_package/rsi_divergence_opt.zip"):
        proc = subprocess.run(["git", "-C", str(REPO), "check-ignore", path],
                              capture_output=True, text=True)
        assert proc.returncode == 0, f"{path} muss gitignored sein"
