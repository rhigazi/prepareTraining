"""T49.09-T49.10: A49 Isolation/Bestandsschutz, Urteil/Report/Export."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a49_marktstruktur_einstieg006"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from a49_experiment import (  # noqa: E402
    EXPERIMENT_ID,
    IsolationError,
    ensure_output_dir,
    judge_hypothesis,
    snapshot_files,
    validate_exp_id,
    write_source_manifest,
)


def _bt(combo, others=None, buy_hold=0.02, flat=0.0):
    others = others or {}
    def block(v):
        return {s: {"mean_net_return": v} for s in ("val", "test", "oot")}
    return {
        "mtf_confirm": block(combo),
        "same_tf_confirm": block(others.get("same_tf_confirm", 0.01)),
        "buy_hold": block(buy_hold),
        "flat": block(flat),
        "sma_same_tf": block(others.get("sma_same_tf", 0.01)),
        "sma_htf": block(others.get("sma_htf", 0.01)),
        "structure_ltf": block(others.get("structure_ltf", 0.01)),
        "a48_combination": block(others.get("a48_combination", 0.01)),
    }


# ---------------------------------------------------------------------------
# T49.09 Isolation & Bestandsschutz
# ---------------------------------------------------------------------------
def test_t49_09_isolation_overwrite_guard_snapshot_und_bestand():
    assert EXPERIMENT_ID == EXP_DIR.name
    assert validate_exp_id(EXPERIMENT_ID) == EXPERIMENT_ID
    for bad in ("", "../x", "foo", "."):
        with pytest.raises(IsolationError):
            validate_exp_id(bad)
    target = Path(__file__).resolve().parent / "_tmp_a49_out"
    target.mkdir(exist_ok=True)
    (target / "existing.txt").write_text("x", encoding="utf-8")
    try:
        with pytest.raises(IsolationError):
            ensure_output_dir(target, allow_overwrite=False)
        ensure_output_dir(target, allow_overwrite=True)
    finally:
        for p in target.iterdir():
            p.unlink()
        target.rmdir()
    snap = snapshot_files(EXP_DIR)
    for name in ("einstieg.py", "a49_experiment.py", "run_a49.py", "config.json"):
        assert name in snap
    assert all(not k.startswith("results/") and not k.startswith("reports/")
               for k in snap)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "20261230_a49_test"
        tmp.mkdir()
        (tmp / "config.json").write_text("{}\n", encoding="utf-8")
        (tmp / "code.py").write_text("x = 1\n", encoding="utf-8")
        man_path = write_source_manifest(tmp, seed=42)
        man = json.loads(man_path.read_text(encoding="utf-8"))
        assert "config.json" in man["files"] and "code.py" in man["files"]
        assert man["files"] == snapshot_files(tmp)
    # A45-A48, RHCharting und A48-Tests sind byte-identisch.
    expected = json.loads(
        (REPO / "tests" / "a49_bestand_sha256.json").read_text(encoding="utf-8"))
    assert expected
    for rel, digest in expected.items():
        path = REPO / rel
        assert path.is_file(), f"Bestandsdatei fehlt: {rel}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, (
            f"Bestand geaendert: {rel}")
    # config.json ist trotz globaler Ignore-Regel trackbar (nur Parameter).
    # In einem git-archive-Export (kein .git) ist git check-ignore nicht
    # anwendbar; Exit 0/1 werden geprueft, alle anderen Codes toleriert.
    import subprocess
    check = subprocess.run(
        ["git", "check-ignore", "-q",
         str(EXP_DIR / "config.json")], cwd=REPO,
        capture_output=True)
    if check.returncode in (0, 1):
        assert check.returncode == 1, "config.json darf nicht ignoriert sein"


# ---------------------------------------------------------------------------
# T49.10 Urteil, Report, Export-Regel, OKF
# ---------------------------------------------------------------------------
def test_t49_10_urteil_report_exportregel_und_okf():
    rel_pos = {"mtf_confirm": {"lift": 1.5}}
    rel_weak = {"mtf_confirm": {"lift": 0.9}}
    neg_ok = {"ok": True}
    neg_bad = {"ok": False}
    positive = judge_hypothesis(
        rel_pos, _bt(0.03, {k: 0.01 for k in (
            "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
            "a48_combination")}), neg_ok)
    assert positive["relevance_supported"] is True
    assert positive["causal_tradeable_advantage"] is True
    assert positive["export_package"] is True
    assert "bestätigt" in positive["verdict"].lower()
    neg_fail = judge_hypothesis(
        rel_pos, _bt(0.03, {k: 0.01 for k in (
            "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
            "a48_combination")}), neg_bad)
    assert neg_fail["export_package"] is False
    no_edge = judge_hypothesis(
        rel_pos, _bt(-0.01, {k: 0.01 for k in (
            "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
            "a48_combination")}), neg_ok)
    assert no_edge["export_package"] is False
    assert "teilweise" in no_edge["verdict"].lower()
    assert no_edge["answer_hypothesis"] and no_edge["answer_profitability"]
    below_bh = judge_hypothesis(
        rel_pos, _bt(0.03, {k: 0.01 for k in (
            "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
            "a48_combination")}, buy_hold=0.05), neg_ok)
    assert below_bh["main_beats_buy_hold_all_splits"] is False
    assert below_bh["export_package"] is False
    below_baseline = judge_hypothesis(
        rel_pos, _bt(0.03, {"sma_same_tf": 0.05}, buy_hold=0.02), neg_ok)
    assert below_baseline["main_beats_all_baselines_all_splits"] is False
    assert below_baseline["export_package"] is False
    weak = judge_hypothesis(
        rel_weak, _bt(-0.01, {k: 0.01 for k in (
            "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
            "a48_combination")}), neg_ok)
    assert weak["relevance_supported"] is False
    assert weak["export_package"] is False
    assert "nicht bestätigt" in weak["verdict"].lower()
    # KI-Text im Urteil wird aus hit_rate_ci/base_rate abgeleitet.
    rel_ci_cover = {"mtf_confirm": {
        "lift": 1.2, "base_rate": 0.30,
        "hit_rate_ci": {"low": 0.29, "high": 0.38}}}
    j_cover = judge_hypothesis(rel_ci_cover, _bt(-0.01, {k: 0.01 for k in (
        "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
        "a48_combination")}), neg_ok)
    assert j_cover["ci_low_above_base"] is False
    assert "schließt die Basisrate ein" in j_cover["verdict"]
    rel_ci_above = {"mtf_confirm": {
        "lift": 1.2, "base_rate": 0.25,
        "hit_rate_ci": {"low": 0.30, "high": 0.40}}}
    j_above = judge_hypothesis(rel_ci_above, _bt(-0.01, {k: 0.01 for k in (
        "same_tf_confirm", "sma_same_tf", "sma_htf", "structure_ltf",
        "a48_combination")}), neg_ok)
    assert j_above["ci_low_above_base"] is True
    assert "liegt über der Basisrate" in j_above["verdict"]

    results_path = EXP_DIR / "results" / "run001" / "results.json"
    assert results_path.is_file()
    result = json.loads(results_path.read_text(encoding="utf-8"))
    assert result["experiment_id"] == EXPERIMENT_ID
    assert result["data_manifest"]["n_files"] == 33
    assert result["selected"]["selection_split"] == "val"
    assert result["config"]["sma"]["sma5"] == 5
    assert result["config"]["sma"]["sma10"] == 10
    assert result["config"]["sma"]["sma38"] == 38
    assert result["config"]["sma"]["sma80"] == 80
    assert result["config"]["timeframes"] == {"ltf": ["15Min", "5Min"], "htf": "1Hour"}
    assert "answer_hypothesis" in result["verdict"]
    assert "answer_profitability" in result["verdict"]
    assert result["mapping_stats"]["series"] == 22
    assert result["backtests"]["buy_hold"]["val"]["mean_trades"] == 1.0
    report_path = EXP_DIR / "results" / "reports" / "a49_marktstruktur_einstieg_report.md"
    assert report_path.is_file()
    report = report_path.read_text(encoding="utf-8")
    assert result["verdict"]["verdict"] in report
    assert "Einstiegsbestätigung" in report and "Multi-Timeframe" in report
    assert "Reproduktion" in report and "HTF-Mapping" in report
    assert "Profit-Faktor" in report and "mean_profit_factor" in report
    assert "Relevanz Aufwärts/Abwärts" in report
    assert "| train |" in report
    assert "95%-KI" in report
    assert "leak" in report.lower() or "Leak-Test" in report
    new_pkg = REPO / "rhcharting_package" / "marktstruktur_einstieg_opt"
    if result["verdict"]["export_package"]:
        assert new_pkg.is_dir()
    else:
        assert not new_pkg.exists()
        assert (REPO / "rhcharting_package" / "rsi_divergence_opt_v2").is_dir()
    # OKF-Dokumentation liegt vor und verweist auf die A49-Mappe.
    assert (REPO / "wissen" / "features" / "f38-marktstruktur-einstieg-mtf.md").is_file()
    assert "F38:" in (REPO / "wissen" / "features.md").read_text(encoding="utf-8")
    assert "A49" in (REPO / "wissen" / "log.md").read_text(encoding="utf-8")
    assert "A49" in (REPO / "wissen" / "entscheidungen" / "log.md").read_text(encoding="utf-8")
    task_text = (REPO / "wissen" / "aufgaben" /
                 "a49-marktstruktur-einstiegsbestaetigung-higher-timeframe.md").read_text(encoding="utf-8")
    assert "einstieg006" in task_text
    assert "A49" in (REPO / "wissen" / "aufgaben" / "index.md").read_text(encoding="utf-8")
