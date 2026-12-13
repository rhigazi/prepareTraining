"""A19.A-Report-Smoke: fehlender Run bleibt dokumentierte Luecke (kein Absturz)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[1]


def test_a19a_report_missing_run_is_gap_not_crash(tmp_path):
    out = tmp_path / "report.md"
    hold_csv = tmp_path / "hold.csv"
    cmd = [sys.executable, str(EXP_DIR / "make_a19a_report.py"),
           "--run-name", "a19a_missing_test_run",
           "--runs-root", str(tmp_path / "runs"),
           "--output", str(out), "--hold-csv", str(hold_csv)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    txt = out.read_text(encoding="utf-8")
    assert "Luecke" in txt
    assert "-727" in txt  # Legacy-NVDA-Test-Net bleibt Referenz
    assert "max_hold" in txt
    assert "Giveback" in txt
    assert hold_csv.exists()


def test_a19a_report_real_run_if_present():
    run_dir = EXP_DIR.parents[1] / "runs" / "a19a_v7b_1h"
    if not (run_dir / "eval" / "eval_metrics.json").exists():
        return  # Lauf optional; Lueckenpfad deckt der Smoke-Test oben ab.
    import make_a19a_report  # noqa: PLC0415
    txt = make_a19a_report.build_report("a19a_v7b_1h")
    assert "NVDA" in txt and "A30b" in txt
    assert "-727" in txt
