"""Tests für generate_experiment_charts.py (A21 T21.1–T21.12)."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import matplotlib.image as mpimg
import pytest

RL_DIR = Path(__file__).resolve().parents[1]
FIG_DIR = RL_DIR / "reports" / "figures"

from generate_experiment_charts import (  # noqa: E402
    EXPERIMENTS,
    EXPERIMENT_SLUGS,
    CHARTS,
    CHART_SPECS,
    CHART_PATHS,
    FIGURES_DIR,
    generate_charts,
    parse_experiment_sections,
    validate_report,
    build_report_text,
    write_report,
)

EXPECTED_SCOPE = [
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10",
    "F11", "F12", "F13", "F15", "F17", "F18", "F19",
    "V6_mid_base", "V6_mid_ko_cap", "V6_mid_safe_lev",
    "V7A", "V7B", "V7C", "Regime-ATR",
]

PATH_RE = re.compile(r"^reports/figures/[a-z0-9_]+_[a-z0-9_]+\.png$")


def _names():
    return [str(getattr(e, "name", e.get("name") if isinstance(e, dict) else e)) for e in EXPERIMENTS]


def test_t21_1_catalog_and_naming():
    assert len(EXPERIMENTS) == len(EXPECTED_SCOPE)
    names = _names()
    assert names == EXPECTED_SCOPE
    # chart paths
    for spec in CHARTS:
        p = spec.get("path") if isinstance(spec, dict) else getattr(spec, "path", None)
        assert PATH_RE.match(str(p)), p
    # at least one chart per experiment
    slugs = [s.get("experiment_slug") if isinstance(s, dict) else getattr(s, "experiment_slug", None) for s in CHARTS]
    for name in EXPECTED_SCOPE:
        from generate_experiment_charts import _slug
        assert _slug(name) in slugs


def test_t21_2_figures_dir_and_png(tmp_path):
    out = tmp_path / "figures"
    generate_charts(out)
    assert out.exists()
    pngs = list(out.glob("*.png"))
    assert len(pngs) >= len(EXPERIMENT_SLUGS)
    for p in pngs:
        data = p.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(data) > 0
        img = mpimg.imread(str(p))
        assert img is not None


def test_t21_7_chart_specs_axes_units():
    for spec in CHART_SPECS:
        d = spec if isinstance(spec, dict) else spec.__dict__
        assert d.get("title")
        assert d.get("xlabel")
        assert d.get("ylabel")
        assert d.get("unit") in {"$", "%", "Anzahl", "Bars"}


def test_t21_8_cli_idempotency(tmp_path):
    import subprocess, sys
    out = tmp_path / "figures"
    report = tmp_path / "report.md"
    # run module as script
    cmd = [sys.executable, str(RL_DIR / "generate_experiment_charts.py"),
           "--output-dir", str(out), "--report", str(report)]
    r1 = subprocess.run(cmd, cwd=str(RL_DIR), capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr
    files1 = sorted(p.name for p in out.glob("*.png"))
    hashes1 = {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in out.glob("*.png")}
    r2 = subprocess.run(cmd, cwd=str(RL_DIR), capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    files2 = sorted(p.name for p in out.glob("*.png"))
    hashes2 = {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in out.glob("*.png")}
    assert files1 == files2
    assert hashes1 == hashes2


def test_t21_10_validate_report(tmp_path):
    # valid
    text = build_report_text()
    report = tmp_path / "valid.md"
    report.write_text(text, encoding="utf-8")
    assert validate_report(report) == []
    # invalid
    bad = tmp_path / "bad.md"
    bad.write_text("# nothing here\n", encoding="utf-8")
    assert validate_report(bad) != []


def test_t21_11_one_chart_one_metric():
    for spec in CHART_SPECS:
        d = spec if isinstance(spec, dict) else spec.__dict__
        assert d.get("metric")
        assert d.get("title")
        # no panels key with >1
        panels = d.get("panels", [1])
        assert (isinstance(panels, int) and panels == 1) or len(panels) == 1


def test_t21_3_parse_sections():
    text = build_report_text()
    secs = parse_experiment_sections(text)
    assert len(secs) == len(EXPECTED_SCOPE)
    for sec in secs:
        hs = sec.get("headings") if isinstance(sec, dict) else getattr(sec, "headings", None)
        # normalized
        norms = [_strip_number(h) if False else h for h in hs]
        # strip numbers manually
        def strip(h):
            import re as _re
            m = _re.match(r"^\(\d+\)\s*(.*)$", h.strip())
            return m.group(1).strip() if m else h.strip()
        norms = [strip(h) for h in hs]
        assert norms == ["Ausgangslage & Eingriff", "Wirkungs-Text", "Bild", "Bild-Erklärung"], norms


def test_t21_4_effect_text():
    text = build_report_text()
    secs = parse_experiment_sections(text)
    for sec in secs:
        comps = sec.get("components") if isinstance(sec, dict) else getattr(sec, "components", {})
        wt = comps.get("Wirkungs-Text", "")
        assert re.search(r"positiv|negativ|neutral", wt, re.IGNORECASE)
        assert re.search(r"\d", wt)
        assert re.search(r"PnL|Return|MaxDD|KO-Rate|Trades|Win-Rate|Fees", wt, re.IGNORECASE)


def test_t21_5_image_explanation():
    text = build_report_text()
    secs = parse_experiment_sections(text)
    for sec in secs:
        comps = sec.get("components") if isinstance(sec, dict) else getattr(sec, "components", {})
        be = comps.get("Bild-Erklärung", "")
        assert "Mechanismus" in be
        assert ("Grenze" in be or "Stichprobe" in be or "kein Handelssignal" in be)


def test_t21_6_captions():
    text = build_report_text()
    # scan markdown for images
    for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", text):
        # find caption after
        pass
    assert re.search(r"Run:\s*\S+.*Split:\s*\S+.*Skript:\s*\S+", text, re.IGNORECASE | re.DOTALL)


def test_t21_12_index_count():
    text = build_report_text()
    secs = parse_experiment_sections(text)
    assert len(secs) == len(EXPERIMENTS)


def test_t21_13_f19_v9_net_by_ticker_matches_eval_csv():
    import csv
    from generate_experiment_charts import _CHART_DATA, build_chart_specs
    specs = [s for s in build_chart_specs() if (s.experiment_slug, s.chart) == ("f19", "v9_net_by_ticker")]
    assert len(specs) == 1
    assert specs[0].path == "reports/figures/f19_v9_net_by_ticker.png"
    labels, values = _CHART_DATA[("f19", "v9_net_by_ticker")]
    csv_path = RL_DIR / "runs" / "v9_v6mid_1h" / "eval" / "by_ticker_test.csv"
    if not csv_path.exists():
        pytest.skip("v9 eval-Ergebnis nicht vorhanden (Run-Ordner gitignored)")
    with csv_path.open(newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("method") == "rl_agent"]
    by_ticker = {r["ticker"]: float(r["net_pnl_usd"]) for r in rows}
    assert labels == ["AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"]
    for label, value in zip(labels, values):
        assert value == pytest.approx(by_ticker[label], abs=1e-2)
    assert sum(values) == pytest.approx(-1510.11, abs=2e-2)


def _strip_number(h):
    import re as _re
    m = _re.match(r"^\(\d+\)\s*(.*)$", h.strip())
    return m.group(1).strip() if m else h.strip()
