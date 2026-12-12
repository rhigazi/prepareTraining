"""A29 Paket 4 (Train): Ratio-Flag, Env-Kwargs, Smoke, Overwrite-Guard.

T29.30–T29.34. Flag-Name: ``--a29-ratio`` (Alias ``--ratio-features``),
Env-Parameter ``ratio_features``. Default aus; Legacy/V6 ohne Flag
unverändert (obs_dim 68).
"""
from __future__ import annotations

import hashlib
import json
import os

import pytest
import torch

import train_rl
from env import KOTradingEnv, TradingEnv
from helpers import make_series


def _series_dict():
    series = make_series()
    return {("SYN", "1Hour"): series}


def _run_main(monkeypatch, tmp_path, argv):
    monkeypatch.setattr(train_rl, "RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setattr(train_rl, "build_series", lambda *a, **k: _series_dict())
    monkeypatch.setattr("sys.argv", ["train_rl.py", *argv])
    train_rl.main()


def _smoke_argv(run_name, extra=()):
    return [
        "--profile", "ml4t", "--run-name", run_name, "--env", "ko",
        "--mid-mode", "v6", "--mid-target-exit", "--mr-only",
        "--iterations", "1", "--n-envs", "2", "--rollout", "4",
        "--episode-len", "32", "--min-idx", "20", "--timeframes", "1Hour",
        "--oot-tickers", "AAPL,AMZN", *extra,
    ]


def test_t2930_cli_default_und_flag(monkeypatch):
    """T29.30: ohne Flag aus, mit --a29-ratio/--ratio-features an; Presets unberührt."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko"])
    assert train_rl.parse_args().a29_ratio is False

    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko", "--a29-ratio"])
    assert train_rl.parse_args().a29_ratio is True

    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko", "--ratio-features"])
    assert train_rl.parse_args().a29_ratio is True

    # Kein Preset schreibt das Flag (Default bleibt aus, explizit bleibt an).
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko", "--variant", "v7a"])
    assert train_rl.parse_args().a29_ratio is False
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v7a", "--a29-ratio"])
    assert train_rl.parse_args().a29_ratio is True


def test_t2931_env_kwargs_und_basis_guard(monkeypatch):
    """T29.31: Ratio landet nur bei unterstützender Env; --env-ko-Guard bleibt."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko", "--a29-ratio"])
    args = train_rl.parse_args()
    assert train_rl.a29_env_kwargs(args, KOTradingEnv) == {"ratio_features": True}
    assert train_rl.a29_env_kwargs(args, TradingEnv) == {}

    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko"])
    args_aus = train_rl.parse_args()
    assert train_rl.a29_env_kwargs(args_aus, KOTradingEnv) == {"ratio_features": False}

    # Ratio ohne --env ko → ValueError mit "--env ko" (wie V6-Guard).
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic", "--a29-ratio"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()
    # Bestehender V6-Guard unverändert.
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic", "--mid-mode", "v6"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


def test_t2932_smoke_artefakte_mit_ratio(monkeypatch, tmp_path):
    """T29.32: Smoke (1 Iteration) erzeugt alle Pflichtartefakte + Meta-Werte."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("a29_smoke", ["--a29-ratio"]))
    run_dir = tmp_path / "runs" / "a29_smoke"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"
    log_text = (run_dir / "training_run.log").read_text()
    assert "A29" in log_text and "ratio_features=True" in log_text
    assert "oot_tickers" in log_text and "AAPL" in log_text and "AMZN" in log_text
    meta = json.loads((run_dir / "train_meta.json").read_text())
    assert meta["oot_tickers"] == ["AAPL", "AMZN"]
    assert meta["timeframes"] == ["1Hour"]


def test_t2933_checkpoint_meta_tragen_ratio_und_dim(monkeypatch, tmp_path):
    """T29.33: Checkpoint/Meta tragen Flag; obs_dim 76 mit, 68 ohne Ratio."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("a29_ratio", ["--a29-ratio"]))
    run_dir = tmp_path / "runs" / "a29_ratio"
    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    assert checkpoint["config"]["a29_ratio"] is True
    assert checkpoint["ratio_features"] is True
    assert checkpoint["obs_dim"] == 76  # ml4t/v6 (68) + Ratio (8)
    assert checkpoint["n_actions"] == 18
    meta = json.loads((run_dir / "train_meta.json").read_text())
    assert meta["a29_ratio"] is True
    assert meta["ratio_features"] is True
    assert meta["obs_dim"] == 76

    _run_main(monkeypatch, tmp_path, _smoke_argv("a29_ohne_ratio"))
    run_dir2 = tmp_path / "runs" / "a29_ohne_ratio"
    checkpoint2 = torch.load(run_dir2 / "checkpoint.pt", weights_only=False)
    assert checkpoint2["config"]["a29_ratio"] is False
    assert checkpoint2["obs_dim"] == 68
    meta2 = json.loads((run_dir2 / "train_meta.json").read_text())
    assert meta2["obs_dim"] == 68


def _sha256(pfad) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def test_t2934_overwrite_guard_train(monkeypatch, tmp_path):
    """T29.34: bestehender a29-Run ohne Flag geschützt (Hashes unverändert)."""
    run_dir = tmp_path / "runs" / "a29_smoke"
    run_dir.mkdir(parents=True)
    checkpoint = run_dir / "checkpoint.pt"
    checkpoint.write_bytes(b"sentinel-checkpoint")
    log = run_dir / "training_run.log"
    log.write_text("sentinel log\n")
    hashes_vorher = (_sha256(checkpoint), _sha256(log))

    with pytest.raises(FileExistsError) as fehler:
        _run_main(monkeypatch, tmp_path, _smoke_argv("a29_smoke", ["--a29-ratio"]))
    assert "allow-run-overwrite" in str(fehler.value)
    assert (_sha256(checkpoint), _sha256(log)) == hashes_vorher

    _run_main(monkeypatch, tmp_path,
              _smoke_argv("a29_smoke", ["--a29-ratio", "--allow-run-overwrite"]))
    assert checkpoint.read_bytes() != b"sentinel-checkpoint"
    assert os.path.isfile(checkpoint)
