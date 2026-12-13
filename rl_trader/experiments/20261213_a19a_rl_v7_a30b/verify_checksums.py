#!/usr/bin/env python3
"""Verifiziert die A19.A-Baseline-Checksums (Zero-Touch-Nachweis).

Core-Dateien (env/train/eval) und die beiden A19-Legacy-Reports muessen
unveraendert sein. analyze_regime_atr.py + dessen Tests duerfen durch
A19.A1/A19.A2 nur additiv erweitert sein (als erlaubt markiert).
Exit 1, sobald eine Muss-Soll-Datei abweicht oder fehlt.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# HERE = <repo>/rl_trader/experiments/20261213_a19a_rl_v7_a30b
RL_DIR = HERE.parents[1]
REPO_ROOT = RL_DIR.parent

MUST_UNCHANGED = [
    "rl_trader/env.py",
    "rl_trader/train_rl.py",
    "rl_trader/eval_rl.py",
    "rl_trader/reports/v7_regime_atr_nvda_v.md",
    "rl_trader/reports/v7_variants_1h.md",
    "rl_trader/experiments/20261213_a30b_ko_timing/reports/a30b_timing_report.md",
]
ALLOWED_CHANGED = {
    "rl_trader/analyze_regime_atr.py",
    "rl_trader/tests/test_analyze_regime_atr.py",
}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(baseline_path: Path | None = None, repo_root: Path | None = None) -> dict:
    baseline_path = baseline_path or (HERE / "checksums_baseline.json")
    repo_root = repo_root or REPO_ROOT
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    files = data.get("files", {})
    rows = []
    ok = True
    for rel, meta in files.items():
        if rel == "rl_trader/runs/":
            rows.append({"file": rel, "status": "info",
                         "detail": meta.get("note", "")})
            continue
        path = repo_root / rel
        if not path.exists():
            rows.append({"file": rel, "status": "FEHLT", "detail": ""})
            if rel in MUST_UNCHANGED:
                ok = False
            continue
        current = sha256_of(path)
        unchanged = current == meta.get("sha256")
        if unchanged:
            status = "OK"
        elif rel in ALLOWED_CHANGED:
            status = "ERLAUBT-GEAENDERT (A19.A1/A2)"
        elif rel in MUST_UNCHANGED:
            status = "VERAENDERT"
            ok = False
        else:
            status = "GEAENDERT"
        rows.append({"file": rel, "status": status,
                     "baseline": meta.get("sha256", "")[:12],
                     "current": current[:12]})
    return {"ok": ok, "rows": rows}


def main(argv=None) -> int:
    result = verify()
    for row in result["rows"]:
        print(f"{row['status']:28s} {row['file']}")
    print("CHECKSUMS:", "OK (Zero-Touch eingehalten)" if result["ok"]
          else "FEHLER (Muss-Datei veraendert/fehlt)")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
