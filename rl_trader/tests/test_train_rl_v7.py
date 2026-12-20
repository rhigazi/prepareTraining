"""Train-Wiring und Varianten-Presets der V7-Env (A15.004, Tests T71–T76).

Geprüft wird ``rl_trader/train_rl.py``: die neuen V7-CLI-Flags, die
Preset-Auflösung über ``VARIANT_PRESETS`` (``--variant v7a|v7b|v7c``),
die Weitergabe an die Env (nur Parameter, die ``KOTradingEnv`` kennt) sowie
Smoke-Läufe je Variante mit Artefakten und Flags in ``checkpoint["config"]``
und ``train_meta.json``.

Sentinel-Regel: ``--lev-gate`` und ``--be-trail`` haben den Default ``None``.
Nur dann greift das Preset; ein explizit gesetztes Flag gewinnt immer.
Ohne ``--variant`` und ohne explizite Flags bleibt das Legacy-Verhalten
(``lev_gate=False``, ``be_trail=False``) bestehen.
"""
from __future__ import annotations

import json
import os

import pytest
import torch

import train_rl
from helpers import make_series


def _series_dict():
    series = make_series()
    return {("SYN", "1Hour"): series}


def _run_main(monkeypatch, tmp_path, argv):
    monkeypatch.setattr(train_rl, "RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setattr(train_rl, "build_series", lambda *a, **k: _series_dict())
    monkeypatch.setattr("sys.argv", ["train_rl.py", *argv])
    train_rl.main()


def _smoke_argv(run_name: str, extra=()) -> list:
    return [
        "--profile", "ml4t", "--run-name", run_name, "--env", "ko",
        "--mid-mode", "v6", *extra,
        "--iterations", "1", "--n-envs", "2", "--rollout", "4",
        "--episode-len", "32", "--min-idx", "20", "--timeframes", "1Hour",
    ]


def test_t71_cli_defaults_bleiben_legacy(monkeypatch):
    """T71: Ohne Flags gelten die Legacy-Defaults (kein Gate, kein BE-Trail)."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko"])
    args = train_rl.parse_args()

    assert args.variant is None
    # Sentinel: Preset greift nur, wenn das Flag nicht explizit gesetzt ist.
    assert args.lev_gate is None
    assert args.be_trail is None

    resolved = train_rl.resolve_v7_flags(args)
    assert args.lev_gate is False
    assert args.be_trail is False
    assert resolved["lev_gate"] is False
    assert resolved["be_trail"] is False
    # Schwellen aus der Kalibrierung (A15.003) als CLI-Defaults.
    assert args.gate_high_lev == pytest.approx(80.0)
    assert args.gate_min_ko_atr == pytest.approx(1.0)
    assert args.gate_max_atr_pct == pytest.approx(0.8)
    assert args.gate_max_dist_atr == pytest.approx(3.0)
    assert train_rl.parse_gate_fallback_certs(args.gate_fallback_certs) == (
        pytest.approx(60.0), pytest.approx(30.0))
    assert args.be_trigger_progress == pytest.approx(0.5)
    assert args.be_fee_cover_usd == pytest.approx(20.0)
    assert args.trail_atr == pytest.approx(1.0)


def test_t72_variant_presets_setzen_das_passende_buendel(monkeypatch):
    """T72: ``--variant`` schaltet genau das Bündel aus ``VARIANT_PRESETS`` frei."""
    assert train_rl.VARIANT_PRESETS == {
        "v7a": {"lev_gate": True},
        "v7b": {"be_trail": True},
        "v7c": {"lev_gate": True, "be_trail": True},
        "v8": {"lev_gate": True, "be_trail": True,
               "gate_max_mr_ratio": 2.0, "gate_block_mr_ratio": 2.67,
               "be_trigger_progress": 0.65, "be_fee_cover_usd": 15.0,
               "trail_atr": 1.5},
        "v8a": {"lev_gate": True, "risk_cycle": True,
                "gate_max_mr_ratio": 2.0, "gate_block_mr_ratio": 2.67,
                "be_trail": False},
        "v8b": {"be_trail": True, "be_trigger_progress": 0.65,
                "be_fee_cover_usd": 15.0, "trail_atr": 1.5},
        "v8c": {"lev_gate": True, "be_trail": True, "risk_cycle": True,
                "gate_max_mr_ratio": 2.0, "gate_block_mr_ratio": 2.67,
                "gate_min_ko_atr": 1.0, "gate_max_atr_pct": 0.8,
                "gate_max_dist_atr": 3.0,
                "gate_fallback_certs": (60.0, 30.0),
                "be_trigger_progress": 0.65, "be_fee_cover_usd": 15.0,
                "trail_atr": 1.5},
        "v9": {"v9_filter": True, "v9_block_mr_ratio": 2.67,
               "v9_min_ko_atr": 1.0, "v9_min_expected_net_usd": 20.0,
               "v9_max_trades_per_episode": 0},
    }

    erwartet = {
        "v7a": (True, False),
        "v7b": (False, True),
        "v7c": (True, True),
    }
    for variante, (lev_gate, be_trail) in erwartet.items():
        monkeypatch.setattr("sys.argv",
                            ["train_rl.py", "--env", "ko", "--variant", variante])
        args = train_rl.parse_args()
        train_rl.resolve_v7_flags(args)
        assert args.variant == variante
        assert args.lev_gate is lev_gate
        assert args.be_trail is be_trail


def test_t73_explizite_flags_gewinnen_gegen_preset(monkeypatch):
    """T73: Explizit gesetzte Flags überschreiben Preset und Default."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v7c",
        "--gate-min-ko-atr", "2.5", "--trail-atr", "0.5",
    ])
    args = train_rl.parse_args()
    train_rl.resolve_v7_flags(args)
    assert args.lev_gate is True          # aus Preset v7c
    assert args.be_trail is True          # aus Preset v7c
    assert args.gate_min_ko_atr == pytest.approx(2.5)   # explizit
    assert args.trail_atr == pytest.approx(0.5)         # explizit

    # Explizites ``--lev-gate`` gewinnt auch ohne passendes Preset (v7b).
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v7b", "--lev-gate",
    ])
    args = train_rl.parse_args()
    train_rl.resolve_v7_flags(args)
    assert args.lev_gate is True
    assert args.be_trail is True

    # Sentinel: Ein nicht mehr ``None``-Flag wird vom Preset nicht überschrieben.
    monkeypatch.setattr("sys.argv",
                        ["train_rl.py", "--env", "ko", "--variant", "v7a"])
    args = train_rl.parse_args()
    args.lev_gate = False
    train_rl.resolve_v7_flags(args)
    assert args.lev_gate is False


def test_t74_v7_env_kwargs_nur_von_der_env_getragene_parameter(monkeypatch):
    """T74: V7-Flags gehen nur als existierende Env-Parameter in ``env_kwargs``."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v7c",
        "--gate-fallback-certs", "60,30", "--be-fee-cover-usd", "25",
    ])
    args = train_rl.parse_args()
    train_rl.resolve_v7_flags(args)

    kw = train_rl.v7_env_kwargs(args, train_rl.KOTradingEnv)
    assert set(kw) == set(train_rl.V7_FLAG_NAMES)
    assert kw["lev_gate"] is True
    assert kw["be_trail"] is True
    assert kw["gate_fallback_certs"] == (pytest.approx(60.0), pytest.approx(30.0))
    assert kw["be_fee_cover_usd"] == pytest.approx(25.0)
    assert train_rl.unused_v7_flags(train_rl.KOTradingEnv) == []

    # Die klassische Env kennt keine V7-Parameter.
    assert train_rl.v7_env_kwargs(args, train_rl.TradingEnv) == {}
    assert set(train_rl.unused_v7_flags(train_rl.TradingEnv)) == set(
        train_rl.V7_FLAG_NAMES)


def test_t75_variante_erfordert_ko_env(monkeypatch):
    """T75: ``--variant`` bzw. V7-Variantenflags verlangen ``--env ko``."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic",
                                     "--variant", "v7a"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()

    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic",
                                     "--lev-gate"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


@pytest.mark.parametrize("variante", ["v7a", "v7b", "v7c"])
def test_t76_smoke_je_variante_schreibt_artefakte(monkeypatch, tmp_path, variante):
    """T76: 1 Iteration je Variante erzeugt Artefakte mit Variante + Flags."""
    _run_main(monkeypatch, tmp_path, _smoke_argv(f"v7_{variante}",
                                                 ["--variant", variante]))

    run_dir = tmp_path / "runs" / f"v7_{variante}"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"

    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    log_text = (run_dir / "training_run.log").read_text()
    assert f"V7: variant={variante}" in log_text

    preset = train_rl.VARIANT_PRESETS[variante]
    for flag, wert in preset.items():
        assert checkpoint["config"][flag] is wert
    for flag in set(train_rl.V7_FLAG_NAMES) - set(preset):
        if flag in ("lev_gate", "be_trail"):
            assert checkpoint["config"][flag] is False

    assert checkpoint["config"]["variant"] == variante
    assert checkpoint["config"]["gate_min_ko_atr"] == pytest.approx(1.0)

    meta = json.loads((run_dir / "train_meta.json").read_text())
    assert meta["config"]["variant"] == variante
    for flag, wert in preset.items():
        assert meta["config"][flag] is wert
    assert meta["config"]["gate_fallback_certs"] == [60.0, 30.0]
    assert os.path.isfile(os.path.join(str(run_dir), "learning_curve.png"))


def test_a18_t9_v7c_smoke_schreibt_artefakte_und_flags(monkeypatch, tmp_path):
    """A18.T9: Smoke --variant v7c schreibt Artefakte und Flags."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("v7c_a18", [
        "--variant", "v7c",
        "--gate-min-ko-atr", "1.0", "--gate-max-atr-pct", "0.8",
        "--gate-max-dist-atr", "3.0", "--be-fee-cover-usd", "20",
        "--trail-atr", "1.0", "--be-trigger-progress", "0.5",
    ]))

    run_dir = tmp_path / "runs" / "v7c_a18"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"

    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())

    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v7c"
        assert cfg["lev_gate"] is True
        assert cfg["be_trail"] is True
        assert cfg["gate_min_ko_atr"] == pytest.approx(1.0)
        assert cfg["gate_max_atr_pct"] == pytest.approx(0.8)
        assert cfg["gate_max_dist_atr"] == pytest.approx(3.0)
        assert list(cfg["gate_fallback_certs"]) == [60.0, 30.0]
        assert cfg["be_trigger_progress"] == pytest.approx(0.5)
        assert cfg["be_fee_cover_usd"] == pytest.approx(20.0)
        assert cfg["trail_atr"] == pytest.approx(1.0)

    log_text = (run_dir / "training_run.log").read_text()
    assert "V7: variant=v7c" in log_text
    assert os.path.isfile(os.path.join(str(run_dir), "learning_curve.png"))


def test_a18_t12_combined_run_overwrite_guard(tmp_path):
    """A18.T12: Vorhandener checkpoint.pt in runs/v7c_v6mid_1h bricht ab."""
    run_dir = tmp_path / "runs" / "v7c_v6mid_1h"
    run_dir.mkdir(parents=True)
    (run_dir / "checkpoint.pt").write_bytes(b"alter-checkpoint")

    with pytest.raises(FileExistsError) as fehler:
        train_rl.ensure_run_dir(str(run_dir))

    meldung = str(fehler.value)
    assert "checkpoint.pt" in meldung
    assert "nicht überschrieben" in meldung
    assert "allow-run-overwrite" in meldung
    assert (run_dir / "checkpoint.pt").read_bytes() == b"alter-checkpoint"


# ---------------------------------------------------------------------------
# V8B-Wiring (A24.T12–A24.T15): späterer/moderaterer BE/Trail-Schutz
# ---------------------------------------------------------------------------
def test_a24_t12_v8b_preset_present():
    """A24.T12: ``VARIANT_PRESETS["v8b"]`` bündelt den späteren BE/Trail-Schutz."""
    assert train_rl.VARIANT_PRESETS["v8b"] == {
        "be_trail": True,
        "be_trigger_progress": 0.65,
        "be_fee_cover_usd": 15.0,
        "trail_atr": 1.5,
    }
    # Kein Hebel-Gate im Preset -> ``lev_gate`` bleibt auf dem Default ``False``.
    assert "lev_gate" not in train_rl.VARIANT_PRESETS["v8b"]
    assert "risk_cycle" not in train_rl.VARIANT_PRESETS["v8b"]

    # Die bestehenden Presets bleiben unverändert.
    assert train_rl.VARIANT_PRESETS["v7a"] == {"lev_gate": True}
    assert train_rl.VARIANT_PRESETS["v7b"] == {"be_trail": True}
    assert train_rl.VARIANT_PRESETS["v7c"] == {"lev_gate": True, "be_trail": True}
    assert train_rl.VARIANT_PRESETS["v8a"]["be_trail"] is False


def test_a24_t13_v8b_smoke_schreibt_artefakte_und_flags(monkeypatch, tmp_path):
    """A24.T13: Smoke ``--variant v8b`` schreibt Artefakte und V8B-Schwellen."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("v8b_smoke", ["--variant", "v8b"]))

    run_dir = tmp_path / "runs" / "v8b_smoke"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "learning_curve.png", "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"

    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    log_text = (run_dir / "training_run.log").read_text()
    assert "V8B: later_be_trail=on" in log_text

    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v8b"
        assert cfg["lev_gate"] is False
        assert cfg["be_trail"] is True
        assert cfg["be_trigger_progress"] == pytest.approx(0.65)
        assert cfg["be_fee_cover_usd"] == pytest.approx(15.0)
        assert cfg["trail_atr"] == pytest.approx(1.5)
        # V6-Basis und neutrale Gate-Schwellen bleiben unberührt.
        assert cfg["mid_mode"] == "v6"
        assert cfg["gate_min_ko_atr"] == pytest.approx(1.0)
        assert cfg["risk_cycle"] is False


def test_a24_t14_v8b_cli_override_gewinnt_gegen_preset(monkeypatch, tmp_path):
    """A24.T14: Explizite BE-Flags überschreiben das v8b-Preset."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v8b",
        "--be-trigger-progress", "0.75", "--be-fee-cover-usd", "18",
        "--trail-atr", "1.2", "--lev-gate",
    ])
    args = train_rl.parse_args()
    train_rl.resolve_v7_flags(args)
    assert args.be_trail is True                      # aus Preset
    assert args.be_trigger_progress == pytest.approx(0.75)   # explizit
    assert args.be_fee_cover_usd == pytest.approx(18.0)      # explizit
    assert args.trail_atr == pytest.approx(1.2)              # explizit
    assert args.lev_gate is True                      # explizit ergänzt

    # Die Overrides landen auch in Config/Meta des Runs.
    _run_main(monkeypatch, tmp_path, _smoke_argv("v8b_override", [
        "--variant", "v8b",
        "--be-trigger-progress", "0.75", "--be-fee-cover-usd", "18",
        "--trail-atr", "1.2", "--lev-gate",
    ]))

    run_dir = tmp_path / "runs" / "v8b_override"
    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v8b"
        assert cfg["be_trail"] is True
        assert cfg["lev_gate"] is True
        assert cfg["be_trigger_progress"] == pytest.approx(0.75)
        assert cfg["be_fee_cover_usd"] == pytest.approx(18.0)
        assert cfg["trail_atr"] == pytest.approx(1.2)


@pytest.mark.parametrize("extra", [
    ["--variant", "v8b"],
    ["--be-trail"],
    ["--be-trigger-progress", "0.65"],
    ["--be-fee-cover-usd", "15"],
    ["--trail-atr", "1.5"],
])
def test_a24_t15_v8b_requires_ko_env(monkeypatch, extra):
    """A24.T15: ``--variant v8b`` bzw. BE-Flags verlangen ``--env ko``."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic", *extra])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


# ---------------------------------------------------------------------------
# V8C-Wiring (A25.T13–A25.T15): Kombination V8A-Gate + V8B-BE/Trail
# ---------------------------------------------------------------------------
def test_a25_t13_v8c_smoke_schreibt_artefakte_und_flags(monkeypatch, tmp_path):
    """A25.T13: Smoke ``--variant v8c`` schreibt Artefakte und V8C-Schwellen."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("v8c_smoke", ["--variant", "v8c"]))

    run_dir = tmp_path / "runs" / "v8c_smoke"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "learning_curve.png", "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"

    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    log_text = (run_dir / "training_run.log").read_text()
    assert "V8C: combined_gate_be=on" in log_text

    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v8c"
        assert cfg["lev_gate"] is True
        assert cfg["be_trail"] is True
        assert cfg["risk_cycle"] is True
        # V8A-Gate-Schwellen (gezieltes MR-/KO-Gate).
        assert cfg["gate_max_mr_ratio"] == pytest.approx(2.0)
        assert cfg["gate_block_mr_ratio"] == pytest.approx(2.67)
        assert cfg["gate_min_ko_atr"] == pytest.approx(1.0)
        assert cfg["gate_max_atr_pct"] == pytest.approx(0.8)
        assert cfg["gate_max_dist_atr"] == pytest.approx(3.0)
        assert list(cfg["gate_fallback_certs"]) == [60.0, 30.0]
        # V8B-Später-BE/Trail.
        assert cfg["be_trigger_progress"] == pytest.approx(0.65)
        assert cfg["be_fee_cover_usd"] == pytest.approx(15.0)
        assert cfg["trail_atr"] == pytest.approx(1.5)
        # V6-Basis bleibt unberührt.
        assert cfg["mid_mode"] == "v6"


def test_a25_t14_v8c_cli_flags_werden_aufgeloest(monkeypatch):
    """A25.T14: V8C-CLI-Flags landen in ``args`` und den Env-Kwargs."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v8c",
        "--gate-max-mr-ratio", "2.1", "--gate-block-mr-ratio", "2.8",
        "--be-trigger-progress", "0.7", "--be-fee-cover-usd", "17",
        "--trail-atr", "1.3",
    ])
    args = train_rl.parse_args()
    resolved = train_rl.resolve_v7_flags(args)

    assert args.gate_max_mr_ratio == pytest.approx(2.1)
    assert args.gate_block_mr_ratio == pytest.approx(2.8)
    assert args.be_trigger_progress == pytest.approx(0.7)
    assert args.be_fee_cover_usd == pytest.approx(17.0)
    assert args.trail_atr == pytest.approx(1.3)
    assert resolved["gate_max_mr_ratio"] == pytest.approx(2.1)
    assert resolved["be_trigger_progress"] == pytest.approx(0.7)

    kw = train_rl.v7_env_kwargs(args, train_rl.KOTradingEnv)
    assert set(kw) == set(train_rl.V7_FLAG_NAMES)
    assert kw["lev_gate"] is True
    assert kw["be_trail"] is True
    assert kw["risk_cycle"] is True
    assert kw["gate_max_mr_ratio"] == pytest.approx(2.1)
    assert kw["gate_block_mr_ratio"] == pytest.approx(2.8)
    assert kw["be_trigger_progress"] == pytest.approx(0.7)
    assert kw["be_fee_cover_usd"] == pytest.approx(17.0)
    assert kw["trail_atr"] == pytest.approx(1.3)


def test_a25_t15_v8c_flag_override_gewinnt_gegen_preset(monkeypatch, tmp_path):
    """A25.T15: Explizite Flags überschreiben das v8c-Preset."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v8c",
        "--gate-max-mr-ratio", "1.8", "--gate-block-mr-ratio", "2.5",
        "--be-trigger-progress", "0.8", "--be-fee-cover-usd", "12",
        "--trail-atr", "1.9",
    ])
    args = train_rl.parse_args()
    train_rl.resolve_v7_flags(args)
    assert args.lev_gate is True                              # aus Preset
    assert args.be_trail is True                              # aus Preset
    assert args.risk_cycle is True                            # aus Preset
    assert args.gate_max_mr_ratio == pytest.approx(1.8)       # explizit
    assert args.gate_block_mr_ratio == pytest.approx(2.5)     # explizit
    assert args.be_trigger_progress == pytest.approx(0.8)     # explizit
    assert args.be_fee_cover_usd == pytest.approx(12.0)       # explizit
    assert args.trail_atr == pytest.approx(1.9)               # explizit

    # Die Overrides landen auch in Config/Meta des Runs.
    _run_main(monkeypatch, tmp_path, _smoke_argv("v8c_override", [
        "--variant", "v8c",
        "--gate-max-mr-ratio", "1.8", "--gate-block-mr-ratio", "2.5",
        "--be-trigger-progress", "0.8", "--be-fee-cover-usd", "12",
        "--trail-atr", "1.9",
    ]))

    run_dir = tmp_path / "runs" / "v8c_override"
    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v8c"
        assert cfg["lev_gate"] is True
        assert cfg["be_trail"] is True
        assert cfg["gate_max_mr_ratio"] == pytest.approx(1.8)
        assert cfg["gate_block_mr_ratio"] == pytest.approx(2.5)
        assert cfg["be_trigger_progress"] == pytest.approx(0.8)
        assert cfg["be_fee_cover_usd"] == pytest.approx(12.0)
        assert cfg["trail_atr"] == pytest.approx(1.9)


# ---------------------------------------------------------------------------
# V9-Wiring (A26.V9.005, Tests V9.T12–V9.T15 + R5)
# ---------------------------------------------------------------------------
def test_v9_t12_preset_present():
    """V9.T12: ``VARIANT_PRESETS["v9"]`` exakt, ohne Gate-/BE-Keys."""
    assert train_rl.VARIANT_PRESETS["v9"] == {
        "v9_filter": True,
        "v9_block_mr_ratio": 2.67,
        "v9_min_ko_atr": 1.0,
        "v9_min_expected_net_usd": 20.0,
        "v9_max_trades_per_episode": 0,
    }
    verboten = {"lev_gate", "be_trail", "risk_cycle", "trail_atr"}
    for key in train_rl.VARIANT_PRESETS["v9"]:
        assert not key.startswith("gate_")
        assert not key.startswith("be_")
        assert key not in verboten
    # V7/V8-Presets bleiben unverändert.
    assert train_rl.VARIANT_PRESETS["v7a"] == {"lev_gate": True}
    assert train_rl.VARIANT_PRESETS["v7b"] == {"be_trail": True}
    assert train_rl.VARIANT_PRESETS["v7c"] == {"lev_gate": True, "be_trail": True}
    assert train_rl.VARIANT_PRESETS["v8"]["gate_block_mr_ratio"] == 2.67
    assert train_rl.VARIANT_PRESETS["v8a"] == {
        "lev_gate": True, "risk_cycle": True,
        "gate_max_mr_ratio": 2.0, "gate_block_mr_ratio": 2.67,
        "be_trail": False,
    }
    assert train_rl.VARIANT_PRESETS["v8b"] == {
        "be_trail": True, "be_trigger_progress": 0.65,
        "be_fee_cover_usd": 15.0, "trail_atr": 1.5,
    }
    assert train_rl.VARIANT_PRESETS["v8c"]["risk_cycle"] is True


def test_v9_t13_smoke_schreibt_artefakte_und_flags(monkeypatch, tmp_path):
    """V9.T13: Smoke ``--variant v9`` schreibt Artefakte und V9-Werte."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("v9_smoke", ["--variant", "v9"]))
    run_dir = tmp_path / "runs" / "v9_smoke"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "learning_curve.png", "training_run.log"):
        assert (run_dir / name).is_file(), f"{name} fehlt"
    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    log_text = (run_dir / "training_run.log").read_text()
    assert "V9: filter=True" in log_text
    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v9"
        assert cfg["v9_filter"] is True
        assert cfg["v9_block_mr_ratio"] == pytest.approx(2.67)
        assert cfg["v9_min_ko_atr"] == pytest.approx(1.0)
        assert cfg["v9_min_expected_net_usd"] == pytest.approx(20.0)
        assert cfg["v9_max_trades_per_episode"] == 0
        assert cfg["mid_mode"] == "v6"
        assert cfg["lev_gate"] is False
        assert cfg["be_trail"] is False


def test_v9_t14_cli_override_und_env_kwargs(monkeypatch):
    """V9.T14: Explizite V9-Flags gewinnen; Env-Weitergabe nur unterstützter Params."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v9",
        "--v9-block-mr-ratio", "3.5", "--v9-min-ko-atr", "1.5",
        "--v9-min-expected-net-usd", "35",
        "--v9-max-trades-per-episode", "2",
    ])
    args = train_rl.parse_args()
    resolved = train_rl.resolve_v9_flags(args)
    assert args.v9_filter is True                      # aus Preset
    assert args.v9_block_mr_ratio == pytest.approx(3.5)          # explizit
    assert args.v9_min_ko_atr == pytest.approx(1.5)              # explizit
    assert args.v9_min_expected_net_usd == pytest.approx(35.0)   # explizit
    assert args.v9_max_trades_per_episode == 2                   # explizit
    assert resolved["v9_block_mr_ratio"] == pytest.approx(3.5)

    kw = train_rl.v9_env_kwargs(args, train_rl.KOTradingEnv)
    assert set(kw) == set(train_rl.V9_FLAG_NAMES)
    assert kw["v9_filter"] is True
    assert kw["v9_block_mr_ratio"] == pytest.approx(3.5)
    assert kw["v9_min_ko_atr"] == pytest.approx(1.5)
    assert kw["v9_min_expected_net_usd"] == pytest.approx(35.0)
    assert kw["v9_max_trades_per_episode"] == 2
    assert train_rl.unused_v9_flags(train_rl.KOTradingEnv) == []
    # Die klassische Env kennt keine V9-Parameter.
    assert train_rl.v9_env_kwargs(args, train_rl.TradingEnv) == {}
    assert set(train_rl.unused_v9_flags(train_rl.TradingEnv)) == set(
        train_rl.V9_FLAG_NAMES)


@pytest.mark.parametrize("extra", [
    ["--variant", "v9"],
    ["--v9-filter"],
    ["--v9-block-mr-ratio", "3"],
    ["--v9-min-ko-atr", "1.0"],
    ["--v9-min-expected-net-usd", "20"],
    ["--v9-max-trades-per-episode", "2"],
])
def test_v9_t15_requires_ko_env(monkeypatch, extra):
    """V9.T15: ``--variant v9`` bzw. V9-Flags verlangen ``--env ko``."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "classic", *extra])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


def test_v9_t15_requires_ko_env_default_env(monkeypatch):
    """V9.T15: Auch ohne ``--env`` (Default classic) scheitert ``v9``."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--variant", "v9"])
    with pytest.raises(ValueError, match="--env ko"):
        train_rl.main()


def test_v9_r5_overwrite_guard(tmp_path):
    """R5: bestehender ``checkpoint.pt`` wird ohne Flag nicht überschrieben."""
    run_dir = tmp_path / "runs" / "v9_v6mid_1h"
    run_dir.mkdir(parents=True)
    checkpoint = run_dir / "checkpoint.pt"
    checkpoint.write_bytes(b"alter-v9-checkpoint")
    with pytest.raises(FileExistsError) as fehler:
        train_rl.ensure_run_dir(str(run_dir))
    meldung = str(fehler.value)
    assert "checkpoint.pt" in meldung
    assert "nicht überschrieben" in meldung
    assert "allow-run-overwrite" in meldung
    assert checkpoint.read_bytes() == b"alter-v9-checkpoint"
    # Mit Flag ist der Lauf erlaubt (Guard greift nicht).
    assert train_rl.ensure_run_dir(str(run_dir), allow_overwrite=True) == str(run_dir)
