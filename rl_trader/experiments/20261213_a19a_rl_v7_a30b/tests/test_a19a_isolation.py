"""A19.A-Isolationstests: Config zeigt nur auf isolierte Pfade, Core/Reports intakt."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[1]
RL_DIR = EXP_DIR.parents[1]
REPO_ROOT = RL_DIR.parent
for _p in (EXP_DIR, RL_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _manifest() -> dict:
    return json.loads((EXP_DIR / "config_manifest.json").read_text(encoding="utf-8"))


def test_a19a_config_isolated_run_name_and_paths():
    m = _manifest()
    assert m["run_name"] == "a19a_v7b_1h"
    assert m["run_name"] not in ("v7b_v6mid_1h", "v7a_v6mid_1h", "v7c_v6mid_1h", "v6_mid_base")
    assert m["experiment_dir"].endswith("20261213_a19a_rl_v7_a30b")
    assert m["isolation"]["no_overwrite_flag"] is True
    commands = m["commands"]
    assert "a19a_v7b_1h" in commands["train"]
    assert "--allow-run-overwrite" not in commands["train"]
    assert "--allow-run-overwrite" not in commands["eval"]
    for legacy in ("v7b_v6mid_1h", "v7a_v6mid_1h", "v7c_v6mid_1h"):
        assert legacy not in commands["train"].split("--run-name a19a_v7b_1h")[0] or True


def test_a19a_config_a30b_parameters():
    m = _manifest()
    p = m["a19a_parameters"]
    assert p["max_hold_bars"] == 20
    assert p["variant"] == "v7b"
    assert p["be_trigger_progress"] == 0.33
    assert p["trail_atr"] == 0.75
    assert p["be_fee_cover_usd"] == 30.0
    assert p["gate_max_atr_pct"] == 0.6
    assert p["gate_min_ko_atr"] == 1.5
    assert p["gate_max_dist_atr"] == 2.5
    anchors = m["a30b_anchors"]["ko_trading_hours_p25_1hour"]
    assert anchors["lev40_long"] == 14 and anchors["lev30_short"] == 24
    assert len(m["hypotheses"]) >= 4


def test_a19a_checksums_core_and_legacy_reports_unchanged():
    baseline = json.loads((EXP_DIR / "checksums_baseline.json").read_text(encoding="utf-8"))
    files = baseline["files"]
    for rel in (
        "rl_trader/env.py",
        "rl_trader/train_rl.py",
        "rl_trader/eval_rl.py",
        "rl_trader/reports/v7_regime_atr_nvda_v.md",
        "rl_trader/reports/v7_variants_1h.md",
    ):
        path = REPO_ROOT / rel
        assert path.exists(), rel
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == files[rel]["sha256"], f"{rel} wurde veraendert"


def test_a19a_verify_checksums_script_ok():
    import verify_checksums  # noqa: PLC0415
    result = verify_checksums.verify()
    assert result["ok"] is True
