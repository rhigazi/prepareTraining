"""Train-Wiring und Run-Overwrite-Guard (A13 / P3, Tests T3.1–T3.7).

Geprüft wird ``rl_trader/train_rl.py``: ``ensure_run_dir`` als Ersatz für
``os.makedirs(..., exist_ok=True)``, die neuen V6-CLI-Flags, deren Weitergabe
an die Env (nur Parameter, die ``KOTradingEnv`` wirklich kennt) sowie ein
vollständiger Smoke-Lauf (1 Iteration) auf der deterministischen Serie aus
:mod:`helpers`. Der Legacy-Default (``mid_mode="legacy"``) bleibt unverändert.
"""
from __future__ import annotations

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


def test_t31_ensure_run_dir_legt_neues_verzeichnis_an(tmp_path):
    """T3.1: Fehlendes Verzeichnis wird angelegt und der Pfad zurückgegeben."""
    run_dir = tmp_path / "runs" / "v6_smoke"

    ergebnis = train_rl.ensure_run_dir(str(run_dir))

    assert ergebnis == str(run_dir)
    assert os.path.isdir(run_dir)


def test_t32_ensure_run_dir_bricht_bei_vorhandenem_checkpoint_ab(tmp_path):
    """T3.2: Bestehender Checkpoint verhindert das Überschreiben (Fail-closed)."""
    run_dir = tmp_path / "runs" / "v2_bestand"
    run_dir.mkdir(parents=True)
    checkpoint = run_dir / "checkpoint.pt"
    checkpoint.write_bytes(b"alter-checkpoint")
    log = run_dir / "training_run.log"
    log.write_text("alter Log\n")

    with pytest.raises(FileExistsError) as fehler:
        train_rl.ensure_run_dir(str(run_dir))

    meldung = str(fehler.value)
    assert "checkpoint.pt" in meldung
    assert "nicht überschrieben" in meldung
    assert "allow-run-overwrite" in meldung
    # Bestehende Artefakte bleiben unangetastet.
    assert checkpoint.read_bytes() == b"alter-checkpoint"
    assert log.read_text() == "alter Log\n"


def test_t33_ensure_run_dir_erlaubt_ueberschreiben_mit_flag(tmp_path):
    """T3.3: ``allow_overwrite=True`` lässt ein bestehendes Run-Verzeichnis zu."""
    run_dir = tmp_path / "runs" / "v6_smoke"
    run_dir.mkdir(parents=True)
    (run_dir / "checkpoint.pt").write_bytes(b"alt")

    ergebnis = train_rl.ensure_run_dir(str(run_dir), allow_overwrite=True)

    assert ergebnis == str(run_dir)
    assert os.path.isdir(run_dir)


def test_t34_cli_flags_defaults_und_parsing(monkeypatch):
    """T3.4: Neue Flags mit Legacy-Defaults; Parsing akzeptiert V6-Werte."""
    monkeypatch.setattr("sys.argv", ["train_rl.py"])
    default = train_rl.parse_args()
    assert default.mid_mode == "legacy"
    assert default.mid_target_exit is False
    assert default.mid_ratio_bonus == pytest.approx(0.25)
    assert default.mid_ratio_ref == pytest.approx(1.0)
    assert default.mid_ratio_no_block is False
    assert default.mid_window_max == 500
    assert default.allow_run_overwrite is False

    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--mid-mode", "v6", "--mid-target-exit",
        "--mid-ratio-bonus", "0.35", "--mid-ratio-ref", "1.25",
        "--mid-ratio-no-block", "--mid-window-max", "300",
        "--allow-run-overwrite",
    ])
    v6 = train_rl.parse_args()
    assert v6.mid_mode == "v6"
    assert v6.mid_target_exit is True
    assert v6.mid_ratio_bonus == pytest.approx(0.35)
    assert v6.mid_ratio_ref == pytest.approx(1.25)
    assert v6.mid_ratio_no_block is True
    assert v6.mid_window_max == 300
    assert v6.allow_run_overwrite is True


def test_t35_v6_env_kwargs_nur_von_der_env_getragene_parameter(monkeypatch):
    """T3.5: V6-Flags gehen nur als existierende Env-Parameter in ``env_kwargs``."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--mid-mode", "v6",
        "--mid-ratio-bonus", "0.35", "--mid-target-exit",
        "--mid-ratio-no-block", "--mid-ratio-ref", "1.25",
        "--mid-window-max", "300",
    ])
    args = train_rl.parse_args()

    ko_kwargs = train_rl.v6_env_kwargs(args, KOTradingEnv)
    assert ko_kwargs["mid_mode"] == "v6"
    assert ko_kwargs["mid_ratio_no_block"] is True
    # ``--mid-ratio-bonus`` nutzt den bestehenden Env-Parameter ``mr_ratio_bonus``.
    assert ko_kwargs["mr_ratio_bonus"] == pytest.approx(0.35)
    # Restliche Flags bleiben Config-only (kein Env-Parameter vorhanden).
    assert "mid_target_exit" not in ko_kwargs
    assert "mid_ratio_ref" not in ko_kwargs
    assert "mid_window_max" not in ko_kwargs
    assert set(train_rl.unused_v6_flags(KOTradingEnv)) == {
        "mid_target_exit", "mid_ratio_ref", "mid_window_max"}

    # Die klassische Env kennt keine V6-Parameter.
    assert train_rl.v6_env_kwargs(args, TradingEnv) == {}
    assert set(train_rl.unused_v6_flags(TradingEnv)) == set(
        train_rl.V6_FLAG_NAMES)

    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic",
                                     "--mid-mode", "v6"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


def test_t36_smoke_lauf_schreibt_artefakte(monkeypatch, tmp_path):
    """T3.6: 1 Iteration erzeugt Checkpoint, Meta, Lernkurve und Log."""
    _run_main(monkeypatch, tmp_path, [
        "--profile", "ml4t", "--run-name", "v6_smoke", "--env", "ko",
        "--mid-mode", "v6", "--mid-target-exit", "--mid-ratio-no-block",
        "--iterations", "1", "--n-envs", "2", "--rollout", "4",
        "--episode-len", "32", "--min-idx", "20", "--timeframes", "1Hour",
    ])

    run_dir = tmp_path / "runs" / "v6_smoke"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"
    log_text = (run_dir / "training_run.log").read_text()
    assert "V6: mid_mode=v6" in log_text


def test_t37_checkpoint_und_meta_tragen_v6_flags(monkeypatch, tmp_path):
    """T3.7: ``checkpoint``/``train_meta.json`` enthalten V6-Flags und Kerndaten."""
    _run_main(monkeypatch, tmp_path, [
        "--profile", "ml4t", "--run-name", "v6_meta", "--env", "ko",
        "--mid-mode", "v6", "--mid-ratio-bonus", "0.35",
        "--mid-ratio-ref", "1.25", "--mid-window-max", "300",
        "--iterations", "1", "--n-envs", "2", "--rollout", "4",
        "--episode-len", "32", "--min-idx", "20", "--timeframes", "1Hour",
    ])

    run_dir = tmp_path / "runs" / "v6_meta"
    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    assert checkpoint["mid_mode"] == "v6"
    assert checkpoint["config"]["mid_mode"] == "v6"
    assert checkpoint["config"]["mid_ratio_bonus"] == pytest.approx(0.35)
    assert checkpoint["config"]["mid_ratio_ref"] == pytest.approx(1.25)
    assert checkpoint["config"]["mid_window_max"] == 300
    assert checkpoint["config"]["mid_target_exit"] is False
    assert checkpoint["config"]["mid_ratio_no_block"] is False
    assert checkpoint["config"]["allow_run_overwrite"] is False
    assert checkpoint["obs_dim"] == 68  # 1 Profil, V6-Block (+8)
    assert checkpoint["n_actions"] == 18  # 2 + 4 Certs x 2 Größen x 2 Seiten

    meta = json.loads((run_dir / "train_meta.json").read_text())
    assert meta["run_name"] == "v6_meta"
    assert meta["mid_mode"] == "v6"
    assert meta["obs_dim"] == 68
    assert meta["n_actions"] == 18
