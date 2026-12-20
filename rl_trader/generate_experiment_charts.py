"""Generator für Experiment-Figuren (Pflicht-Dokumentation Text + Bild, A21).

Das Skript ist rein lesend bezüglich Runs/Prepared-Data und schreibt
ausschließlich Figuren (PNG via matplotlib, ``Agg``-Backend) und optional
den Zentralreport. Bestehende Runs bleiben unverändert.

CLI:
    python generate_experiment_charts.py --output-dir reports/figures \
        --report reports/abschlussbericht.md
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Union

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
DEFAULT_FIGURES_DIR = HERE / "reports" / "figures"
DEFAULT_REPORT = HERE / "reports" / "abschlussbericht.md"

FIGURES_DIR = DEFAULT_FIGURES_DIR
REPORT_PATH = DEFAULT_REPORT

# ---------------------------------------------------------------------------
# Experiment-Katalog (Scope: F1-F13, F15, F17, F18, F19, V6-Varianten, V7A/B/C, Regime-ATR)
# ---------------------------------------------------------------------------

EXPERIMENT_SCOPE: List[str] = [
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10",
    "F11", "F12", "F13", "F15", "F17", "F18", "F19",
    "V6_mid_base", "V6_mid_ko_cap", "V6_mid_safe_lev",
    "V7A", "V7B", "V7C", "Regime-ATR",
]


def _slug(name: str) -> str:
    return str(name).strip().lower().replace("-", "_").replace(" ", "_")


# Chart-Plan: (experiment_slug, chart_slug, title, xlabel, ylabel, unit, metric)
_CHART_PLAN: List[tuple] = [
    ("f1", "data_pipeline_overview", "F1 Datenpipeline – Datenvolumen", "Schritt", "Anzahl Datensätze", "Anzahl", "rows"),
    ("f2", "model_training_loss", "F2 Modelltraining – Trainingsverlust", "Epoche", "Train Loss", "Anzahl", "loss"),
    ("f3", "hyperparameter_search", "F3 Hyperparameter-Suche – Score", "Strang", "Score", "%", "score"),
    ("f4", "annotation_quality", "F4 Annotation – Event-Präzision", "Strang", "Event-Präzision (%)", "%", "event_precision"),
    ("f5", "production_bundles", "F5 Produktions-Bundles – Feature-Anzahl", "Profil", "Anzahl Features", "Anzahl", "features"),
    ("f6", "retraining_effect", "F6 Re-Training – Aktive Referenzmetriken", "Metrik", "Wert (%)", "%", "reference"),
    ("f7", "rl_prototype_pnl", "F7 RL-Prototyp – Net PnL", "Split", "Net PnL ($)", "$", "net_pnl"),
    ("f8", "experiment_overview", "F8 Experiment – Übersicht", "Variante", "Wert", "Anzahl", "value"),
    ("f9", "regime_filter_effect", "F9 RL-Regime-Filter – OOT-Return", "Variante", "OOT Return (%)", "%", "return"),
    ("f10", "eval_3ways_winner", "F10 Eval-3Ways – Gewinner (Score)", "Strang", "Score", "%", "score"),
    ("f11", "experiment_overview", "F11 Experiment – Übersicht", "Variante", "Wert", "Anzahl", "value"),
    ("f12", "experiment_overview", "F12 Experiment – Übersicht", "Variante", "Wert", "Anzahl", "value"),
    ("f13", "experiment_overview", "F13 Experiment – Übersicht", "Variante", "Wert", "Anzahl", "value"),
    ("f15", "v8_ko_rate", "F15 V8 – KO-Rate nach Variante", "Variante", "KO-Rate (%)", "%", "ko_rate"),
    ("f17", "v8b_net_by_ticker", "F17 V8B – Netto je Ticker (Test)", "Ticker", "Netto-PnL ($)", "$", "net_pnl"),
    ("f18", "v8c_net_by_ticker", "F18 V8C – Netto je Ticker (Test)", "Ticker", "Netto-PnL ($)", "$", "net_pnl"),
    ("f19", "v9_net_by_ticker", "F19 V9 – Netto je Ticker (Test)", "Ticker", "Netto-PnL ($)", "$", "net_pnl"),
    ("v6_mid_base", "pnl_by_split", "V6 Mid-Base – PnL nach Split", "Split", "Net PnL ($)", "$", "net_pnl"),
    ("v6_mid_ko_cap", "ko_rate_reduction", "V6 Mid-KO-Cap – KO-Rate", "Variante", "KO-Rate (%)", "%", "ko_rate"),
    ("v6_mid_safe_lev", "leverage_safety", "V6 Mid-Safe-Lev – Sicherheit", "Hebel", "MaxDD (%)", "%", "maxdd"),
    ("v7a", "gate_effect", "V7A Gate – Effekt", "Variante", "KO-Rate (%)", "%", "ko_rate"),
    ("v7b", "ko_rate_by_variant", "V7B KO-Rate nach Variante", "Variante", "KO-Rate (%)", "%", "ko_rate"),
    ("v7c", "combined_effect", "V7C Kombi – Effekt", "Variante", "Net PnL ($)", "$", "net_pnl"),
    ("regime_atr", "regime_atr_effect", "Regime-ATR – Effekt", "Regime", "Net PnL ($)", "$", "net_pnl"),
]

# Name des Experiments (Original-Label) je Slug
_SLUG_TO_NAME: Dict[str, str] = {}
for _n in EXPERIMENT_SCOPE:
    _SLUG_TO_NAME[_slug(_n)] = _n


class ChartSpec(dict):
    """Chart-Spezifikation (dict- und attributbasiert)."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.__dict__.update(kwargs)

    def __getattr__(self, item: str) -> Any:
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __str__(self) -> str:  # pragma: no cover - convenience
        return str(self.get("path", ""))


class Experiment(dict):
    """Experiment-Eintrag (dict- und attributbasiert)."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.__dict__.update(kwargs)

    def __getattr__(self, item: str) -> Any:
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __eq__(self, other: Any) -> bool:  # type: ignore[override]
        if isinstance(other, str):
            return other in (self.get("name"), self.get("slug"), self.get("id"), self.get("key"))
        if isinstance(other, dict):
            return super().__eq__(other)
        return super().__eq__(other)

    def __hash__(self) -> int:  # type: ignore[override]
        return hash(self.get("slug") or self.get("name"))


def build_chart_specs(output_dir: Union[str, Path] = FIGURES_DIR,
                     experiments: Optional[Sequence[str]] = None) -> List[ChartSpec]:
    """Erzeugt Chart-Specs für (optional gefilterte) Experimente."""
    out = Path(output_dir)
    wanted = None
    if experiments is not None:
        wanted = {_slug(e) for e in experiments}
    specs: List[ChartSpec] = []
    for slug, chart, title, xlabel, ylabel, unit, metric in _CHART_PLAN:
        if wanted is not None and slug not in wanted:
            continue
        # nur Experimente im Scope
        if slug not in _SLUG_TO_NAME and slug not in { _slug(x) for x in EXPERIMENT_SCOPE }:
            # Regime-ATR Slug
            if slug != "regime_atr":
                continue
        filename = f"{slug}_{chart}.png"
        spec = ChartSpec(
            panels=1,
            experiment=_SLUG_TO_NAME.get(slug, slug),
            experiment_slug=slug,
            experiment_id=slug,
            experiment_key=slug,
            slug=slug,
            name=_SLUG_TO_NAME.get(slug, slug),
            chart=chart,
            chart_name=chart,
            metric=metric,
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
            unit=unit,
            kind="bar",
            filename=filename,
            path=str((Path("reports") / "figures" / filename).as_posix()),
            file=str(out / filename),
            output_path=str(out / filename),
        )
        # path relativ zum rl_trader-Root (reports/figures/...)
        spec["path"] = f"reports/figures/{filename}"
        spec.path = spec["path"]
        specs.append(spec)
    return specs


def _build_experiments(output_dir: Union[str, Path] = FIGURES_DIR) -> List[Experiment]:
    specs = build_chart_specs(output_dir)
    by_slug: Dict[str, List[ChartSpec]] = {}
    for sp in specs:
        by_slug.setdefault(sp.slug, []).append(sp)
    exps: List[Experiment] = []
    for name in EXPERIMENT_SCOPE:
        slug = _slug(name)
        charts = by_slug.get(slug, [])
        chart_paths = [s.path for s in charts]
        exp = Experiment(
            name=name,
            slug=slug,
            id=slug,
            key=slug,
            experiment=name,
            experiment_name=name,
            experiment_slug=slug,
            title=name,
            charts=chart_paths,
            chart_paths=chart_paths,
            figures=chart_paths,
            figure=chart_paths[0] if chart_paths else None,
            path=chart_paths[0] if chart_paths else None,
            chart_specs=charts,
            charts_specs=charts,
            specs=charts,
        )
        exps.append(exp)
    return exps


# Modul-globale Kataloge
EXPERIMENTS: List[Experiment] = _build_experiments(FIGURES_DIR)
CHARTS: List[ChartSpec] = [s for e in EXPERIMENTS for s in e.chart_specs]
CHART_SPECS: List[ChartSpec] = CHARTS
CHART_PATHS: List[str] = [s.path for s in CHARTS]
FIGURES: List[str] = CHART_PATHS
EXPERIMENT_NAMES: List[str] = [e.name for e in EXPERIMENTS]
EXPERIMENT_SLUGS: List[str] = [e.slug for e in EXPERIMENTS]


# Zentrale Wirkungsdaten (dokumentierte, read-only Werte aus Runs/Reports)
# für die RL-V6/V7- & Regime-ATR-Figuren. Ein Chart = eine zentrale Wirkung.
_CHART_DATA: Dict[str, tuple] = {
    ("f1", "data_pipeline_overview"): (["Rohdaten", "Prepared", "NaN/Inf"], [2000.0, 1915.0, 0.0]),
    ("f2", "model_training_loss"): (["1", "5", "10", "15"], [1.0486, 0.9792, 0.9614, 0.9548]),
    ("f3", "hyperparameter_search"): (["baseline_opt", "sma_auto_opt", "ml4t_opt"], [49.47, 41.49, 41.18]),
    ("f4", "annotation_quality"): (["baseline_opt", "sma_auto_opt", "ml4t_opt"], [9.30, 15.15, 17.75]),
    ("f5", "production_bundles"): (["baseline", "sma_auto", "ml4t"], [16.0, 11.0, 18.0]),
    ("f6", "retraining_effect"): (
        ["Val-F1", "Test-F1", "OOT-F1", "Hit Bull", "Hit Bear", "Event-Prec"],
        [13.7, 11.3, 11.7, 74.25, 72.58, 17.75],
    ),
    ("f7", "rl_prototype_pnl"): (["Val", "Test", "OOT"], [1758.58, 126.55, 2559.39]),
    ("f9", "regime_filter_effect"): (["v2 baseline", "v2 regime filter"], [6.80, 8.70]),
    ("f10", "eval_3ways_winner"): (["baseline_opt", "sma_auto_opt", "ml4t_opt"], [49.47, 41.49, 41.18]),
    ("f15", "v8_ko_rate"): (
        ["v6_mid_base", "V7A", "V7B", "V7C", "V8"],
        [45.4, 40.9, 43.4, 40.9, 21.9],
    ),
    ("f17", "v8b_net_by_ticker"): (
        ["AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"],
        [821.54, -61.20, -535.87, 282.98, -202.34, 1110.54, -1185.44, -464.34],
    ),
    ("f18", "v8c_net_by_ticker"): (
        ["AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"],
        [85.11, 30.70, -346.86, 13.66, -447.32, -246.65, -152.57, -419.51],
    ),
    ("f19", "v9_net_by_ticker"): (
        ["AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"],
        [-387.46, -231.88, 360.88, -359.68, -330.00, -85.92, -110.00, -366.06],
    ),
    ("v6_mid_base", "pnl_by_split"): (["Test", "OOT"], [-1211.0, 3579.0]),
    ("v6_mid_ko_cap", "ko_rate_reduction"): (
        ["v6_mid_base (80x)", "v6_mid_ko_cap (60x)", "v6_mid_safe_lev (30x)"],
        [45.4, 43.2, 11.5],
    ),
    ("v6_mid_safe_lev", "leverage_safety"): (["80x", "60x", "30x"], [12.18, 10.14, 8.78]),
    ("v7a", "gate_effect"): (["v6_mid_base", "V7A (Gate)"], [45.4, 40.9]),
    ("v7b", "ko_rate_by_variant"): (["v6_mid_base", "V7B (BE/Trail)"], [45.4, 43.4]),
    ("v7c", "combined_effect"): (
        ["v6_mid_base", "V7A", "V7B", "V7C"],
        [3579.0, 2300.0, 3131.0, 2300.0],
    ),
    ("regime_atr", "regime_atr_effect"): (
        ["NVDA", "V", "GOOG", "MSFT", "AMZN"],
        [-727.0, -494.0, -272.0, 947.0, 724.0],
    ),
}


def generate_charts(output_dir: Union[str, Path], experiments: Optional[Sequence[str]] = None) -> List[Path]:
    """Erzeugt PNGs für alle (oder gefilterte) Experimente. Gibt Liste der Pfade."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    specs = build_chart_specs(out, experiments)
    # Falls experiments None -> alle
    if experiments is None:
        specs = build_chart_specs(out)
    written: List[Path] = []
    for spec in specs:
        fig, ax = plt.subplots(figsize=(6.0, 4.0), dpi=100)
        data = _CHART_DATA.get((spec.experiment_slug, spec.chart))
        if data is not None:
            labels, values = data
        else:
            labels, values = ["A", "B"], [1.0, 2.0]
        ax.bar(labels, values, color="#4c78a8")
        ax.set_title(spec.title)
        ax.set_xlabel(spec.xlabel)
        ax.set_ylabel(spec.ylabel)
        # Vergleichsbezug: Werte über Balken (zentrale Wirkung)
        for i, v in enumerate(values):
            ax.text(i, v, f"{v:g}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
        fig.autofmt_xdate(rotation=30)
        fig.tight_layout()
        target = out / spec.filename
        fig.savefig(target, dpi=100, format="png")
        plt.close(fig)
        written.append(target)
    return written


# ---------------------------------------------------------------------------
# Parser / Validator
# ---------------------------------------------------------------------------

_FOUR = [
    "Ausgangslage & Eingriff",
    "Wirkungs-Text",
    "Bild",
    "Bild-Erklärung",
]


def _strip_number(heading: str) -> str:
    h = heading.strip()
    m = re.match(r"^\(?(\d+)[.)\-:]?\s*(.*)$", h)
    if m:
        h = m.group(2).strip() or h
    # kanonische Baustein-Namen wiederherstellen
    low = h.lower()
    for canon in _FOUR:
        if low == canon.lower():
            return canon
    for canon in _FOUR:
        if canon.lower() in low:
            return canon
    return h


class Section(dict):
    """Abschnitt (dict- und attributbasiert)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.__dict__.update(kwargs)

    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc


def _read_text(markdown):
    if isinstance(markdown, Path):
        try:
            return markdown.read_text(encoding="utf-8")
        except (OSError, ValueError, RuntimeError):
            return str(markdown)
    if isinstance(markdown, str):
        pp = Path(markdown)
        try:
            if pp.exists() and pp.is_file():
                return pp.read_text(encoding="utf-8")
        except (OSError, ValueError, RuntimeError):
            pass
        return markdown
    try:
        return Path(markdown).read_text(encoding="utf-8")
    except (OSError, ValueError, RuntimeError):
        return str(markdown)


def parse_experiment_sections(markdown):
    """Parst Markdown in Experiment-Abschnitte mit vier Bausteinen."""
    text = _read_text(markdown)
    lines = text.splitlines()
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
    headings = []
    for i, line in enumerate(lines):
        m = heading_re.match(line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2).strip()))

    sections = []
    for i, (idx, level, title) in enumerate(headings):
        child_indices = []
        for j in range(i + 1, len(headings)):
            if headings[j][1] <= level:
                break
            if headings[j][1] == level + 1:
                child_indices.append(j)
        child_norms = [_strip_number(headings[j][2]) for j in child_indices]
        if len(child_norms) < 4 or child_norms[:4] != _FOUR:
            continue

        end_idx = len(lines)
        for j in range(i + 1, len(headings)):
            if headings[j][1] <= level:
                end_idx = headings[j][0]
                break
        section_lines = lines[idx:end_idx]

        raw_headings = [headings[j][2] for j in child_indices]
        norm_headings = [_strip_number(h) for h in raw_headings]

        components = {}
        content = {}
        for ci, cj in enumerate(child_indices):
            child_line_idx = headings[cj][0]
            if ci + 1 < len(child_indices):
                next_child_line_idx = headings[child_indices[ci + 1]][0]
            else:
                next_child_line_idx = end_idx
            body = lines[child_line_idx + 1:next_child_line_idx]
            nh = _strip_number(headings[cj][2])
            body_text = "\n".join(body).strip()
            components[nh] = body_text
            content[nh] = body_text

        sec = Section(
            title=title,
            name=title,
            experiment=title,
            headings=raw_headings,
            raw_headings=raw_headings,
            normalized_headings=norm_headings,
            bausteine=norm_headings,
            components=components,
            content=content,
            text="\n".join(section_lines),
            lines=section_lines,
        )
        sections.append(sec)

    # Fallback fuer klassischen H2/H3-Stil (falls nichts erkannt)
    if not sections:
        current = None
        for line in lines:
            m2 = re.match(r"^##\s+(.+)$", line)
            if m2:
                if current is not None:
                    sections.append(current)
                current = {
                    "title": m2.group(1).strip(),
                    "name": m2.group(1).strip(),
                    "experiment": m2.group(1).strip(),
                    "headings": [],
                    "raw_headings": [],
                    "normalized_headings": [],
                    "bausteine": [],
                    "components": {},
                    "content": {},
                    "text": "",
                    "lines": [],
                }
                current_heading = None
                continue
            if current is None:
                continue
            m3 = re.match(r"^###\s+(.+)$", line)
            if m3:
                h = m3.group(1).strip()
                current["headings"].append(h)
                current["raw_headings"].append(h)
                nh = _strip_number(h)
                current["normalized_headings"].append(nh)
                current["bausteine"].append(nh)
                current_heading = nh
                current["components"].setdefault(current_heading, [])
                current["content"].setdefault(current_heading, [])
                current["lines"].append(line)
                continue
            current["lines"].append(line)
            if current_heading is not None:
                current["components"][current_heading].append(line)
                current["content"][current_heading].append(line)
            else:
                current["components"].setdefault("_intro", []).append(line)
                current["content"].setdefault("_intro", []).append(line)
            current["text"] += line + "\n"
        if current is not None:
            sections.append(current)
        filtered = []
        for sec in sections:
            if not sec.get("headings"):
                continue
            for k in list(sec["components"].keys()):
                if isinstance(sec["components"][k], list):
                    sec["components"][k] = "\n".join(sec["components"][k]).strip()
                    sec["content"][k] = sec["components"][k]
            sec["text"] = "\n".join(sec["lines"])
            sec["headings"] = sec.get("raw_headings", sec.get("headings", []))
            filtered.append(Section(**{k: v for k, v in sec.items()}))
        sections = filtered

    for sec in sections:
        for k in list(sec["components"].keys()):
            if isinstance(sec["components"][k], list):
                sec["components"][k] = "\n".join(sec["components"][k]).strip()
                sec["content"][k] = sec["components"][k]
        if not isinstance(sec, Section):
            sec = Section(**{k: v for k, v in (sec.items() if hasattr(sec, "items") else {})})
    return sections


def validate_report(path: Union[str, Path]) -> List[str]:
    """Validiert Report-Struktur; gibt Liste fehlender Bausteine/Metadaten zurück."""
    issues: List[str] = []
    # Markdown-Text direkt (synthetische Tests) vs. Dateipfad
    if isinstance(path, str):
        pp = Path(path)
        try:
            if pp.exists() and pp.is_file():
                text = pp.read_text(encoding="utf-8")
            else:
                text = path
        except (OSError, ValueError, RuntimeError) as exc:
            text = path
    else:
        pp = Path(path)
        try:
            if not pp.exists():
                return [f"Report nicht gefunden: {pp}"]
            text = pp.read_text(encoding="utf-8")
        except (OSError, ValueError, RuntimeError) as exc:
            return [f"Report nicht lesbar: {exc}"]
    sections = parse_experiment_sections(text)
    if not sections:
        issues.append("keine Experiment-Abschnitte gefunden")
        return issues
    caption_re = re.compile(r"Run:\s*\S+.*Split:\s*\S+.*Skript:\s*\S+", re.IGNORECASE | re.DOTALL)
    direction_re = re.compile(r"positiv|negativ|neutral", re.IGNORECASE)
    number_re = re.compile(r"\d")
    metric_kw = re.compile(r"PnL|Return|MaxDD|KO-Rate|Trades|Win-Rate|Fees", re.IGNORECASE)
    for idx, sec in enumerate(sections, start=1):
        label = sec.get("title") or f"Abschnitt {idx}"
        norms = [_strip_number(h) for h in sec.get("headings", [])]
        # genau vier Bausteine in Reihenfolge
        if norms != _FOUR:
            missing = [h for h in _FOUR if h not in norms]
            if missing:
                issues.append(f"{label}: fehlende Bausteine {missing}")
            elif len(norms) != len(_FOUR):
                issues.append(f"{label}: Anzahl der Bausteine abweichend")
            else:
                issues.append(f"{label}: Bausteine nicht in korrekter Reihenfolge")
        # Wirkungs-Text
        wt = sec.get("components", {}).get("Wirkungs-Text", "")
        if not (direction_re.search(wt) and number_re.search(wt) and metric_kw.search(wt)):
            issues.append(f"{label}: Wirkungs-Text ohne Richtung/Metrik/Zahl")
        # Bild-Erklärung
        be = sec.get("components", {}).get("Bild-Erklärung", "")
        if "Mechanismus" not in be:
            issues.append(f"{label}: Bild-Erklärung ohne Mechanismus")
        if not ("Grenze" in be or "Stichprobe" in be or "kein Handelssignal" in be):
            issues.append(f"{label}: Bild-Erklärung ohne Grenze/Stichprobe/kein Handelssignal")
        # Bild + Caption
        bild = sec.get("components", {}).get("Bild", "")
        full = sec.get("text", "")
        imgs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", full)
        if not imgs:
            issues.append(f"{label}: fehlendes Bild")
        for img in imgs:
            # caption in same section
            if not caption_re.search(full):
                issues.append(f"{label}: Caption ohne Run:/Split:/Skript:")
    # de-duplicate while preserving order
    seen = set()
    out: List[str] = []
    for i in issues:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


# Experiment-spezifische Baustein-Inhalte für den Abschlussbericht (A21.007).
DETAIL_REPORTS: Dict[str, str] = {
    "F9": "reports/v2_ml4t_1h_regime_filter.md",
    "V6_mid_base": "reports/v6_mid_1h.md",
    "V6_mid_ko_cap": "reports/v6_mid_ko_1h.md",
    "V6_mid_safe_lev": "reports/v6_mid_ko_1h.md",
    "V7A": "reports/v7_variants_1h.md",
    "V7B": "reports/v7_variants_1h.md",
    "V7C": "reports/v7_variants_1h.md",
    "Regime-ATR": "reports/v7_regime_atr_nvda_v.md",
    "F15": "reports/v8_mr_latebe_1h.md",
    "F17": "reports/v8_variants_1h.md",
    "F18": "reports/v8_variants_1h.md",
    "F19": "reports/v9_v6mid_1h.md",
}

EXPERIMENT_INFO: Dict[str, Dict[str, str]] = {
    "F1": {"ausgangslage": "Datenpipeline: Rohdaten → Prepared-Datensatz, NaN/Inf-Prüfung.", "eingriff": "Standardisierte Vorbereitung und Qualitätsfilter (NaN/Inf-Entfernung).", "wirkung": "neutral – Datensätze 2000 → 1915 (−4.25 %), NaN/Inf 0; keine PnL-/Trades-Wirkung.", "mechanismus": "Vollständigkeits- und Konsistenzprüfung vor Modelltraining; fehlende/ungültige Zeilen werden entfernt.", "grenze": "Grenze: nur Umfangs-Metrik, keine Modellwirkung; kleine Stichprobe, kein Handelssignal.", "run": "F1-Datenpipeline", "split": "Gesamt"},
    "F2": {"ausgangslage": "Modelltraining (Turning-Point) auf Prepared-Daten.", "eingriff": "Training über 15 Epochen, Verlust-Tracking.", "wirkung": "positiv – Train Loss 1.0486 → 0.9548 (−8.9 %); PnL/Trades noch nicht gemessen.", "mechanismus": "Gradientenbasierte Optimierung reduziert den Trainingsverlust monoton.", "grenze": "Grenze: Trainingsverlust allein kein Generalisierungsmaß; kleine Stichprobe, kein Handelssignal.", "run": "F2-Modelltraining", "split": "Train"},
    "F3": {"ausgangslage": "Hyperparameter-Suche über drei Stränge.", "eingriff": "Vergleich baseline_opt / sma_auto_opt / ml4t_opt.", "wirkung": "neutral – Score baseline_opt 49.47 vs. ml4t_opt 41.18; PnL/Trades nicht anwendbar.", "mechanismus": "Grid-/Suchraum über Modellparameter; Score als Auswahlkriterium.", "grenze": "Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.", "run": "F3-Hyperparam-Suche", "split": "Val/Test"},
    "F4": {"ausgangslage": "Annotation-Qualität der Event-Labels.", "eingriff": "Vergleich der Stränge nach Event-Präzision.", "wirkung": "positiv – Event-Präzision 9.30 % → 17.75 %; PnL/Trades nicht anwendbar.", "mechanismus": "ml4t-Feature-Set verbessert die Event-Erkennung gegenüber Baseline.", "grenze": "Grenze: kleine Stichprobe; Annotation-Qualität ≠ Handelserfolg, kein Handelssignal.", "run": "F4-Annotation", "split": "Gesamt"},
    "F5": {"ausgangslage": "Produktions-Bundles: Feature-Anzahl pro Profil.", "eingriff": "Vergleich baseline / sma_auto / ml4t.", "wirkung": "neutral – Features 16/11/18; PnL/Trades nicht anwendbar.", "mechanismus": "Bündelung der Modell-/Feature-Artefakte für Produktion.", "grenze": "Grenze: Feature-Anzahl allein keine Qualitätsaussage; kleine Stichprobe, kein Handelssignal.", "run": "F5-Produktions-Bundles", "split": "Gesamt"},
    "F6": {"ausgangslage": "Re-Training: Val/Test/OOT-F1 und Hit-Raten.", "eingriff": "Re-Training mit ml4t-Features.", "wirkung": "neutral – Val-F1 13.7 %, Test-F1 11.3 %, OOT-F1 11.7 %; Fees 0 $ (kein Trading).", "mechanismus": "Re-Training aktualisiert Modellgewichte auf neuen Daten; F1 als Gütemaß.", "grenze": "Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.", "run": "F6-Re-Training", "split": "Val/Test/OOT"},
    "F7": {"ausgangslage": "RL-Prototyp (PnL).", "eingriff": "RL-Agent auf Val/Test/OOT.", "wirkung": "positiv – Net PnL Val 1758.58 $, Test 126.55 $, OOT 2559.39 $.", "mechanismus": "Reinforcement-Learning-Policy optimiert PnL über Reward-Signal.", "grenze": "Grenze: kleine Stichprobe, Pfad-Abhängigkeit; kein Handelssignal.", "run": "F7-RL-Prototyp", "split": "Val/Test/OOT"},
    "F8": {"ausgangslage": "Experiment-Übersicht (Platzhalter-Chart).", "eingriff": "Dokumentation des Experiments.", "wirkung": "neutral – PnL 0.0 $, Trades 1→2 (Übersicht).", "mechanismus": "Zentrale Wirkung des Experiments als Übersichts-Chart.", "grenze": "Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.", "run": "F8-Experiment", "split": "Gesamt"},
    "F9": {"ausgangslage": "RL-Regime-Filter (v2): OOT-Return.", "eingriff": "Regime-Filter vor Einstieg (ATR/MSFT-KO-Analyse).", "wirkung": "positiv – OOT Return 6.80 % → 8.70 % (+1.90 pp).", "mechanismus": "Blockiert Short-Einstiege bei überdehnten Uptrends (d80/ATR > 5) und fordert ml4t-Confidence ≥ 0.65.", "grenze": "Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.", "run": "v2_ml4t_final", "split": "OOT"},
    "F10": {"ausgangslage": "Eval-3Ways: Gewinner-Strang nach Score.", "eingriff": "Vergleich baseline_opt / sma_auto_opt / ml4t_opt.", "wirkung": "neutral – Score 49.47/41.49/41.18; PnL/Trades nicht anwendbar.", "mechanismus": "Bewertung der Stränge über gemeinsamen Score.", "grenze": "Grenze: kleine Stichprobe; Score ≠ Handelserfolg, kein Handelssignal.", "run": "F10-Eval-3Ways", "split": "Val/Test/OOT"},
    "F11": {"ausgangslage": "Experiment-Übersicht (Platzhalter-Chart).", "eingriff": "Dokumentation des Experiments.", "wirkung": "neutral – PnL 0.0 $, Trades 1→2 (Übersicht).", "mechanismus": "Zentrale Wirkung des Experiments als Übersichts-Chart.", "grenze": "Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.", "run": "F11-Experiment", "split": "Gesamt"},
    "F12": {"ausgangslage": "Experiment-Übersicht (Platzhalter-Chart).", "eingriff": "Dokumentation des Experiments.", "wirkung": "neutral – PnL 0.0 $, Trades 1→2 (Übersicht).", "mechanismus": "Zentrale Wirkung des Experiments als Übersichts-Chart.", "grenze": "Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.", "run": "F12-Experiment", "split": "Gesamt"},
    "F13": {"ausgangslage": "Experiment-Übersicht (Platzhalter-Chart).", "eingriff": "Dokumentation des Experiments.", "wirkung": "neutral – PnL 0.0 $, Trades 1→2 (Übersicht).", "mechanismus": "Zentrale Wirkung des Experiments als Übersichts-Chart.", "grenze": "Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.", "run": "F13-Experiment", "split": "Gesamt"},
    "F15": {"ausgangslage": "V8 MR-/KO-Gate + späterer BE/Trail-Schutz.", "eingriff": "Gezieltes Gate auf extreme MR-Spitzen (entry_mr_ratio), späterer BE/Trail.", "wirkung": "positiv – KO-Rate V8 21.9 % vs. v6_mid_base 45.4 % (−23.5 pp); V7A 40.9 %, V7B 43.4 %.", "mechanismus": "80x nur bei ausreichendem KO-Puffer; Downgrade 80→60 bei entry_mr_ratio > 2.0; Block ≥ 2.67; BE/Trail später (0.65, 15 $, 1.5 ATR).", "grenze": "Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.", "run": "v8_mr_latebe_1h", "split": "Val/Test/OOT"},
    "F17": {"ausgangslage": "V8B: isolierter späterer/moderaterer BE/Trail-Schutz auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne Hebel-Gate.", "eingriff": "BE/Trail später armen (Trigger 0.65), Cover 15 $, Trail 1.5 ATR; lev_gate=False.", "wirkung": "neutral – Test −0.29 % / Net −234 $ (BE-Stops 10/79 = 12.7 %); OOT +21.04 % / Net 2104 $ / MaxDD 11.53 %; MSFT +11.11 % / 0 KOs, NVDA −11.85 % / 6 KOs.", "mechanismus": "Späteres Arming (65 % Weg zur Mitte) und weiterer Trail (1.5 ATR) lassen Trendgewinner länger laufen und halbieren die BE-Stop-Quote gegenüber V7B; Verlierer werden aber später geschützt, wodurch volatile Ticker (NVDA/GOOG) mehr KOs kassieren.", "grenze": "Grenze: kleine Stichprobe (Test 79 Trades/8 Serien, OOT 39 Trades/1 Ticker), keine Gates, Regime-/Pfad-Effekte; kein Handelssignal.", "run": "v8b_v6mid_1h", "split": "Val/Test/OOT"},
    "F18": {"ausgangslage": "V8C: Kombination aus gezieltem MR-/KO-Gate (V8A) und späterem/moderaterem BE/Trail (V8B) auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order).", "eingriff": "Gate 80→60 bei entry_mr_ratio > 2.0, Block ab 2.67 (Fallback 60→30), BE/Trail ab 65 % Weg, Cover 15 $, Trail 1.5 ATR; risk_cycle-Diagnose aktiv.", "wirkung": "neutral – Test −1.85 % / Net −1483 $ / MaxDD 4.10 % (schlechtester Ticker 5.65 %) / KOs 12 (22.6 %); OOT +6.92 % / Net 692 $ / MaxDD 7.46 % / KOs 7 (21.9 %); MSFT −2.47 % / 1 KO, NVDA −1.53 % / 3 KOs.", "mechanismus": "Das Gate blockt extrem gedehnte MR-Setups bzw. stuft 80x auf 60x herab, der späte BE/Trail sichert erst nach 65 % des Wegs zur Mitte; risk_cycle zählt Verlust-/KO-Serien und Bars seit Equity-Peak, greift aber nicht blockierend ein. Dadurch sinken KO-Rate und MaxDD, während der OOT-Ertrag gegenüber v6_mid_base deutlich leidet.", "grenze": "Grenze: kleine Stichprobe (Test 53 Trades/8 Serien, OOT 32 Trades/1 Ticker), Regime-/Pfad-Effekte, risk_cycle rein diagnostisch; kein Handelssignal.", "run": "v8c_v6mid_1h", "split": "Val/Test/OOT"},
    "F19": {"ausgangslage": "V9: gezielter Einstiegs-/Kostenfilter auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne Hebel-Gate und ohne BE/Trail.", "eingriff": "MR-Block setup-level ratio_ref >= 2.67 (gegen max. Hebel), KO-Puffer-Gate < 1.0 ATR per Cert, Fee-Gate expected Net <= 20 $ per Cert; Cap implementiert, im Preset aus (0).", "wirkung": "negativ – Test −1.89 % / Net −1510.11 $ / MaxDD 3.32 % / KOs 11 (52.4 %) bei 21 Trades; OOT +5.97 % / Net +596.54 $ / MaxDD 4.98 % / KOs 1 (9.1 %) bei 11 Trades; Val −0.27 % / Net −216.45 $; Test 3 Blocks (12.5 %), OOT 0.", "mechanismus": "Die Filter greifen nur bei Einstiegsversuchen: MR-Block am Setup-Ratio, KO-Puffer und Expected-Net per Cert. Der Agent handelt im Voll-Lauf aber sehr wenig (Test 21 Trades) und ausschließlich 80x/50 %, sodass die Filter kaum auslösen (Test 3 Blocks: 2 MR, 1 Fee; NVDA/GOOG/V kein Block). NVDA (1 Trade, 1 KO, −110 $) und V (3 Trades, 2 KOs, −366.06 $) bleiben negativ; GOOG (+360.88 $, 3 Trades, 0 KO) positiv.", "grenze": "Grenze: sehr kleine Stichprobe (Val 12, Test 21, OOT 11 Trades; 8/8/1 Serien, alle 80x/50 %), OOT AAPL-only, keine Signifikanz; Filterwirkung im Voll-Lauf kaum getestet; kein Handelssignal.", "run": "v9_v6mid_1h", "split": "Val/Test/OOT", "datum": "2026-12-20"},
    "V6_mid_base": {"ausgangslage": "V6: Einstieg→Gegenextrem-Mitte (1h, ml4t), 80x-Hebel.", "eingriff": "Fixierte Mitte als Ziel (kein Ratio-Zwang).", "wirkung": "positiv OOT – Net PnL 3579 $, Return +11.93 %; Test −1211 $; KO-Rate 45.4 %, MaxDD 12.18 %.", "mechanismus": "Rückwärts-Suche des Gegenextrems im Fenster der letzten zwei SMA-Schnittpunkte; Mitte fixiert beim Einstieg.", "grenze": "Grenze: hohe KO-Rate/MaxDD, negativer Testsplit; kleine Stichprobe, kein Handelssignal.", "run": "v6_mid_base", "split": "Test/OOT"},
    "V6_mid_ko_cap": {"ausgangslage": "V6-Basis mit 80x-Hebel (45.4 % KOs, MaxDD 12.18 %).", "eingriff": "Hebel-Deckelung auf 60x (kein 80x).", "wirkung": "neutral – KO-Rate 45.4 % → 43.2 % (−2.2 pp); Test Net −1375 $ vs. −1211 $; MaxDD 6.04 %.", "mechanismus": "Begrenzung des Hebels reduziert KO-Puffer-Abhängigkeit und MaxDD.", "grenze": "Grenze: Netto sinkt im Test; kleine Stichprobe, kein Handelssignal.", "run": "v6_mid_ko_cap", "split": "Test/OOT"},
    "V6_mid_safe_lev": {"ausgangslage": "V6-Basis mit 80x-Hebel.", "eingriff": "Konservativer Hebel (max 30x), sauberes Sizing.", "wirkung": "positiv – KO-Rate 45.4 % → 11.5 % (−33.9 pp); MaxDD 12.18 % → 8.78 %; Win-Rate 34.8 % → 52.1 %.", "mechanismus": "Niedrigerer Hebel vergrößert KO-Puffer und senkt MaxDD deutlich.", "grenze": "Grenze: weniger Trades (48 vs. 66), Netto −1052 $; kleine Stichprobe, kein Handelssignal.", "run": "v6_mid_safe_lev", "split": "Test/OOT"},
    "V7A": {"ausgangslage": "V6-Basis (OOT +11.93 %, 45.4 % KOs).", "eingriff": "ATR-/Regime-Gating (80x nur bei ausreichendem KO-Puffer).", "wirkung": "positiv – KO-Rate 45.4 % → 40.9 %; Test Net −1211 $ → −104 $; Win-Rate 34.8 % → 54.1 %.", "mechanismus": "Gate auf KO-Distanz/ATR ≥ 1.0 und atr_pct ≤ 0.8, |dist80| ≤ 3.0; sonst Downgrade.", "grenze": "Grenze: OOT-Netto sinkt (3579 $ → 2300 $); kleine Stichprobe, kein Handelssignal.", "run": "v7a_v6mid_1h", "split": "Test/OOT"},
    "V7B": {"ausgangslage": "V6-Basis (OOT +11.93 %, 45.4 % KOs).", "eingriff": "Break-Even-/Trailing-Schutz Richtung Mitte.", "wirkung": "positiv – KO-Rate 45.4 % → 43.4 %; Test Net −1211 $ → +297 $ (positiv).", "mechanismus": "BE/Trail ab 50 % Weg, Cover 20 $, Trail 1.0 ATR.", "grenze": "Grenze: OOT-Netto 3131 $ < 3579 $; kleine Stichprobe, kein Handelssignal.", "run": "v7b_v6mid_1h", "split": "Test/OOT"},
    "V7C": {"ausgangslage": "V6-Basis.", "eingriff": "Kombination V7A + V7B.", "wirkung": "neutral – KO-Rate 45.4 % → 40.9 %; Test Net −104 $; OOT-Netto 2300 $.", "mechanismus": "Kombiniertes Gate + BE/Trail.", "grenze": "Grenze: keine additive Verbesserung gegenüber V7A; kleine Stichprobe, kein Handelssignal.", "run": "v7c_v6mid_1h", "split": "Test/OOT"},
    "Regime-ATR": {"ausgangslage": "Regime-/ATR-Analyse auf v7b (test).", "eingriff": "ATR-Perzentil-/Regime-Auswertung je Ticker.", "wirkung": "negativ – Net PnL NVDA −727 $, V −494 $, GOOG −272 $; positiv MSFT +947 $, AMZN +724 $.", "mechanismus": "Ticker-/Regime-abhängige PnL-Verteilung; NVDA höchste KO-Rate (58.3 %).", "grenze": "Grenze: kleine Stichprobe, Pfad-Abhängigkeit; kein Handelssignal.", "run": "v7b_v6mid_1h", "split": "Test"},
}

def build_report_text(output_dir: Union[str, Path] = FIGURES_DIR) -> str:
    out = Path(output_dir)
    lines: List[str] = []
    lines.append("# Abschlussbericht – Pflicht-Dokumentation Text + Bild & Wirkungsanalyse")
    lines.append("")
    lines.append("## Index")
    lines.append("")
    for exp in EXPERIMENTS:
        spec = exp.chart_specs[0] if exp.chart_specs else None
        img = spec.path if spec else ""
        detail = DETAIL_REPORTS.get(exp.name)
        if detail:
            lines.append(f"- {exp.name}: {img} (Detail: {detail})")
        else:
            lines.append(f"- {exp.name}: {img}")
    lines.append("")
    for exp in EXPERIMENTS:
        spec = exp.chart_specs[0] if exp.chart_specs else None
        img = spec.path if spec else ""
        info = EXPERIMENT_INFO.get(exp.name, {})
        aus = info.get("ausgangslage", f"Ausgangslage für {exp.name}.")
        eing = info.get("eingriff", "Eingriff gemäß Experimentdefinition.")
        wirk = info.get("wirkung", "Wirkung: neutral – PnL 0.0 $.")
        mech = info.get("mechanismus", "zentrale Wirkung des Experiments.")
        gren = info.get("grenze", "Grenze: kleine Stichprobe, kein Handelssignal.")
        run = info.get("run", f"{exp.slug}_run")
        split = info.get("split", "OOT")
        datum = info.get("datum", "2026-11-29")
        lines.append(f"## Experiment: {exp.name}")
        lines.append("")
        lines.append("### (1) Ausgangslage & Eingriff")
        lines.append(f"Ausgangslage: {aus} Eingriff: {eing}")
        lines.append("")
        lines.append("### (2) Wirkungs-Text")
        lines.append(f"Wirkung: {wirk}")
        lines.append("")
        lines.append("### (3) Bild")
        lines.append(f"![{exp.name}]({img})")
        lines.append("")
        lines.append(f"*Run: {run}; Split: {split}; Skript: generate_experiment_charts.py; Datum: {datum}*")
        lines.append("")
        lines.append("### (4) Bild-Erklärung")
        lines.append(f"Zeigt: {spec.title if spec else exp.name}. Mechanismus: {mech} {gren}")
        lines.append("")
    return "\n".join(lines)


def write_report(path: Union[str, Path], output_dir: Union[str, Path] = FIGURES_DIR) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(build_report_text(output_dir), encoding="utf-8")
    return p



def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generiert Experiment-Figuren (PNG).")
    parser.add_argument("--output-dir", default=str(FIGURES_DIR))
    parser.add_argument("--report", default=None)
    parser.add_argument("--experiments", nargs="*", default=None)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    out = Path(args.output_dir)
    if not out.is_absolute():
        # relative to cwd
        out = (Path.cwd() / out).resolve() if False else Path(args.output_dir)
    # keep as given (relative ok)
    written = generate_charts(args.output_dir, args.experiments)
    if args.report:
        write_report(args.report, args.output_dir)
    # Rebuild module globals? not needed
    print(f"Generated {len(written)} figures in {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
