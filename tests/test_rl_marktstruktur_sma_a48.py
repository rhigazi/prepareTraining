"""T48.09-T48.10: A48 Isolation/Bestandsschutz und Urteil/Report/Export."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
EXP_DIR = REPO / "rl_trader" / "experiments" / "20261230_a48_marktstruktur_sma004"
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from a48_experiment import (  # noqa: E402
    EXPERIMENT_ID,
    IsolationError,
    ensure_output_dir,
    judge_hypothesis,
    snapshot_files,
    validate_exp_id,
)


def _bt(combo, struct, sma, buy_hold=0.02, flat=0.0):
    def block(v):
        return {s: {"mean_net_return": v} for s in ("val", "test", "oot")}
    return {
        "combination_pattern": block(combo),
        "structure_pattern": block(struct),
        "sma": block(sma),
        "buy_hold": block(buy_hold),
        "flat": block(flat),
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
    # Overwrite-Guard auf nicht leerem Zielordner.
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
    # Snapshot enthaelt Code/Config, aber keine results/reports.
    snap = snapshot_files(EXP_DIR)
    for name in ("marktstruktur.py", "a48_experiment.py", "run_a48.py", "config.json"):
        assert name in snap
    assert all(not k.startswith("results/") and not k.startswith("reports/")
               for k in snap)
    # Manifest wird von write_source_manifest deterministisch erzeugt und
    # enthaelt config.json (im frischen Checkout getrackt).
    import tempfile
    from a48_experiment import write_source_manifest
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "20261230_a48_test"
        tmp.mkdir()
        (tmp / "config.json").write_text("{}\n", encoding="utf-8")
        (tmp / "code.py").write_text("x = 1\n", encoding="utf-8")
        man_path = write_source_manifest(tmp, seed=42)
        man = json.loads(man_path.read_text(encoding="utf-8"))
        assert "config.json" in man["files"] and "code.py" in man["files"]
        assert man["files"] == snapshot_files(tmp)
    # A45-A47 und RHCharting-Bestand sind byte-identisch.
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
    rel_pos = {"combination_pattern": {"lift": 1.5}}
    neg_ok = {"ok": True}
    neg_bad = {"ok": False}
    positive = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01),
        neg_ok, selected_mode="pattern")
    assert positive["method_proven"] is True
    assert positive["causal_tradeable_advantage"] is True
    assert positive["export_package"] is True
    assert "bestätigt" in positive["verdict"].lower()
    # Ohne Bestehen der Negativkontrolle kein Export.
    neg_fail = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01),
        neg_bad, selected_mode="pattern")
    assert neg_fail["export_package"] is False
    # Kein Vorteil gegen Einzelmethoden -> kein Export, klare Antworten.
    no_edge = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(-0.01, 0.01, 0.01),
        neg_ok, selected_mode="pattern")
    assert no_edge["export_package"] is False
    assert no_edge["method_proven"] is True
    assert "teilweise" in no_edge["verdict"].lower()
    assert no_edge["answer_method"]
    assert no_edge["answer_profitability"]
    # Export-Kriterium umfasst auch den Buy-&-Hold-Vergleich.
    below_bh = judge_hypothesis(
        rel_pos, {"concordance_rate": 0.72}, _bt(0.03, 0.01, 0.01, buy_hold=0.05),
        neg_ok, selected_mode="pattern")
    assert below_bh["combination_beats_buy_hold_all_splits"] is False
    assert below_bh["export_package"] is False
    # Fehlende Konkordanz/Relevanz -> Methode nicht bestaetigt.
    weak = judge_hypothesis(
        {"combination_pattern": {"lift": 0.9}}, {"concordance_rate": 0.45},
        _bt(-0.01, 0.01, 0.01), neg_ok, selected_mode="pattern")
    assert weak["method_proven"] is False and weak["export_package"] is False
    assert "nicht bestätigt" in weak["verdict"].lower()

    # Vorhandener Lauf: Report/Ergebnis konsistent (sobald erzeugt).
    results_path = EXP_DIR / "results" / "run001" / "results.json"
    if results_path.is_file():
        result = json.loads(results_path.read_text(encoding="utf-8"))
        assert result["experiment_id"] == EXPERIMENT_ID
        assert result["data_manifest"]["n_files"] == 33
        assert result["selected"]["selection_split"] == "val"
        assert "answer_method" in result["verdict"]
        assert "answer_profitability" in result["verdict"]
        report_path = EXP_DIR / "results" / "reports" / "a48_marktstruktur_sma_report.md"
        assert report_path.is_file()
        report = report_path.read_text(encoding="utf-8")
        assert result["verdict"]["verdict"] in report
        assert "bewährt" in report and "gewinnbringend" in report
        assert "Reproduktion" in report
        # Export-Regel: nur bei bestaetigtem Vorteil neues Paket; sonst Bestand.
        new_pkg = REPO / "rhcharting_package" / "marktstruktur_sma_opt"
        if result["verdict"]["export_package"]:
            assert new_pkg.is_dir()
        else:
            assert not new_pkg.exists()
            assert (REPO / "rhcharting_package" / "rsi_divergence_opt_v2").is_dir()
    # OKF-Dokumentation liegt vor.
    assert (REPO / "wissen" / "features" / "f37-marktstruktur-sma38-80.md").is_file()
    assert "F37:" in (REPO / "wissen" / "features.md").read_text(encoding="utf-8")
    assert "A48 umgesetzt" in (REPO / "wissen" / "log.md").read_text(encoding="utf-8")
    assert "2026-12-30: A48 umgesetzt" in (REPO / "wissen" / "entscheidungen" / "log.md").read_text(encoding="utf-8")
    task_text = (REPO / "wissen" / "aufgaben" / "a48-marktstruktur-sma38-80-trendwechsel.md").read_text(encoding="utf-8")
    assert "Umsetzung (coder" in task_text and "F37" in task_text
    assert "A48" in (REPO / "wissen" / "aufgaben" / "index.md").read_text(encoding="utf-8")
