"""T48.09-T48.10: A48 (sma005) Isolation/Bestandsschutz, Urteil/Report/Export."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a48_marktstruktur_sma005"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from a48_experiment import (  # noqa: E402
    EXPERIMENT_ID,
    IsolationError,
    ensure_output_dir,
    judge_hypothesis,
    snapshot_files,
    validate_exp_id,
    write_source_manifest,
)


def _bt(combo, struct, sma, buy_hold=0.02, flat=0.0):
    def block(v):
        return {s: {"mean_net_return": v} for s in ("val", "test", "oot")}
    return {
        "combination": block(combo), "structure": block(struct),
        "sma": block(sma), "buy_hold": block(buy_hold), "flat": block(flat),
    }


# ---------------------------------------------------------------------------
# T48.09 Isolation & Bestandsschutz
# ---------------------------------------------------------------------------
def test_t48_09_isolation_overwrite_guard_snapshot_und_bestand():
    assert EXPERIMENT_ID == EXP_DIR.name
    assert validate_exp_id(EXPERIMENT_ID) == EXPERIMENT_ID
    for bad in ("", "../x", "foo", "."):
        with pytest.raises(IsolationError):
            validate_exp_id(bad)
    target = Path(__file__).resolve().parent / "_tmp_a48_out"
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
    for name in ("marktstruktur.py", "a48_experiment.py", "run_a48.py", "config.json"):
        assert name in snap
    assert all(not k.startswith("results/") and not k.startswith("reports/")
               for k in snap)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "20261230_a48_test"
        tmp.mkdir()
        (tmp / "config.json").write_text("{}\n", encoding="utf-8")
        (tmp / "code.py").write_text("x = 1\n", encoding="utf-8")
        man_path = write_source_manifest(tmp, seed=42)
        man = json.loads(man_path.read_text(encoding="utf-8"))
        assert "config.json" in man["files"] and "code.py" in man["files"]
        assert man["files"] == snapshot_files(tmp)
    # A45-A47, RHCharting und der ueberholte Lauf sma004 sind byte-identisch.
    expected = json.loads((REPO / "tests" / "a48_bestand_sha256.json").read_text(encoding="utf-8"))
    assert expected
    for rel, digest in expected.items():
        path = REPO / rel
        assert path.is_file(), f"Bestandsdatei fehlt: {rel}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Bestand geaendert: {rel}"


# ---------------------------------------------------------------------------
# T48.10 Urteil, Report, Export-Regel
# ---------------------------------------------------------------------------
def test_t48_10_urteil_report_und_exportregel():
    rel_pos = {"combination": {"lift": 1.5}}
    neg_ok = {"ok": True}
    neg_bad = {"ok": False}
    positive = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01), neg_ok)
    assert positive["method_proven"] is True
    assert positive["causal_tradeable_advantage"] is True
    assert positive["export_package"] is True
    assert "bestätigt" in positive["verdict"].lower()
    neg_fail = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01), neg_bad)
    assert neg_fail["export_package"] is False
    no_edge = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(-0.01, 0.01, 0.01), neg_ok)
    assert no_edge["export_package"] is False
    assert no_edge["method_proven"] is True
    assert "teilweise" in no_edge["verdict"].lower()
    assert no_edge["answer_method"] and no_edge["answer_profitability"]
    below_bh = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01, buy_hold=0.05), neg_ok)
    assert below_bh["combination_beats_buy_hold_all_splits"] is False
    assert below_bh["export_package"] is False
    weak = judge_hypothesis(
        {"combination": {"lift": 0.9}}, {"concordance_rate": 0.45},
        _bt(-0.01, 0.01, 0.01), neg_ok)
    assert weak["method_proven"] is False and weak["export_package"] is False
    assert "nicht bestätigt" in weak["verdict"].lower()

    results_path = EXP_DIR / "results" / "run001" / "results.json"
    if results_path.is_file():
        result = json.loads(results_path.read_text(encoding="utf-8"))
        assert result["experiment_id"] == EXPERIMENT_ID
        assert result["data_manifest"]["n_files"] == 33
        assert result["selected"]["selection_split"] == "val"
        assert result["config"]["sma"]["sma5"] == 5
        assert result["config"]["sma"]["sma10"] == 10
        assert result["config"]["sma"]["sma38"] == 38
        assert result["config"]["sma"]["sma80"] == 80
        assert "answer_method" in result["verdict"]
        assert "answer_profitability" in result["verdict"]
        report_path = EXP_DIR / "results" / "reports" / "a48_marktstruktur_sma_report.md"
        assert report_path.is_file()
        report = report_path.read_text(encoding="utf-8")
        assert result["verdict"]["verdict"] in report
        assert "bewährt" in report and "gewinnbringend" in report
        assert "Reproduktion" in report and "SMA5/SMA10" in report
        assert "Profit-Faktor" in report and "mean_profit_factor" in report
        assert "Relevanz Aufwärts/Abwärts" in report
        assert "| train |" in report  # Negativkontrolle alle vier Splits
        assert "nicht vorzeichenbehaftet" in report
        assert "binären Score" in report
        assert "Frühindikator-Aussage" in report
        new_pkg = REPO / "rhcharting_package" / "marktstruktur_sma_opt"
        if result["verdict"]["export_package"]:
            assert new_pkg.is_dir()
        else:
            assert not new_pkg.exists()
            assert (REPO / "rhcharting_package" / "rsi_divergence_opt_v2").is_dir()
    # OKF-Dokumentation liegt vor und verweist auf die korrigierte Mappe.
    assert (REPO / "wissen" / "features" / "f37-marktstruktur-sma38-80.md").is_file()
    assert "F37:" in (REPO / "wissen" / "features.md").read_text(encoding="utf-8")
    assert "A48 Methoden-Korrektur" in (REPO / "wissen" / "log.md").read_text(encoding="utf-8")
    assert "Methoden-Korrektur" in (REPO / "wissen" / "entscheidungen" / "log.md").read_text(encoding="utf-8")
    task_text = (REPO / "wissen" / "aufgaben" / "a48-marktstruktur-sma38-80-trendwechsel.md").read_text(encoding="utf-8")
    assert "sma005" in task_text
    assert "A48" in (REPO / "wissen" / "aufgaben" / "index.md").read_text(encoding="utf-8")
