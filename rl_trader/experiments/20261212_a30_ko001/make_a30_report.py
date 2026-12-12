#!/usr/bin/env python3
"""A30 Paket P6: Report und Grafiken aus den vorhandenen Ergebnis-CSVs.

Dieses Skript liest ausschließlich ``results/*.csv`` und
``data_manifest.json`` (keine Rohdaten, keine Messmodule, keine
Neuberechnung der Kennzahlen). Aus ``a30_per_entry.csv`` wird nur
gezählt (Summenprobe gegen die Summary-CSV). Alle Kennzahlen im
Report stammen direkt aus den Summary-CSVs bzw. dem Manifest.
``run_report`` lässt sich mit alternativen Verzeichnissen aufrufen
(Tests mit Fixtures); der Standard ohne Argumente liest/schreibt
relativ zum Skriptpfad.

Ausgaben relativ zum Skriptpfad: ``reports/a30_ko_report.md`` und
``reports/figs/*.png`` (mind. 200 DPI). Fehlt matplotlib, wird der
Report-Text trotzdem erzeugt und die fehlenden Grafiken werden im
Report als offener Punkt ausgewiesen.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
RESULTS_DIR = SCRIPT_DIR / "results"
MANIFEST_PATH = SCRIPT_DIR / "data_manifest.json"
REPORTS_DIR = SCRIPT_DIR / "reports"
FIGS_DIR = REPORTS_DIR / "figs"
REPORT_PATH = REPORTS_DIR / "a30_ko_report.md"

TIMEFRAME_ORDER = ["5Min", "15Min", "1Hour"]
TIMEFRAME_MINUTES = {"5Min": 5, "15Min": 15, "1Hour": 60}
DIRECTIONS = ["long", "short"]
DIRECTION_LABEL = {"long": "Long", "short": "Short"}
LEVERAGES = [20, 30, 40, 50]
DPI = 300

SUMMARY_PRIMARY_FILE = "a30_summary_primary.csv"
SUMMARY_BY_TICKER_FILE = "a30_summary_by_ticker.csv"
SUMMARY_POOLED_FILE = "a30_summary_pooled_bars.csv"
SURVIVAL_PRIMARY_FILE = "a30_survival_primary.csv"
SURVIVAL_HORIZONS_FILE = "a30_survival_by_ticker_horizons.csv"
PER_ENTRY_FILE = "a30_per_entry.csv"

SUMMARY_PRIMARY = RESULTS_DIR / SUMMARY_PRIMARY_FILE
SUMMARY_BY_TICKER = RESULTS_DIR / SUMMARY_BY_TICKER_FILE
SUMMARY_POOLED = RESULTS_DIR / SUMMARY_POOLED_FILE
SURVIVAL_PRIMARY = RESULTS_DIR / SURVIVAL_PRIMARY_FILE
SURVIVAL_HORIZONS = RESULTS_DIR / SURVIVAL_HORIZONS_FILE
PER_ENTRY = RESULTS_DIR / PER_ENTRY_FILE

FIG_SURVIVAL = "a30_fig_survival.png"
FIG_MEDIAN = "a30_fig_median_bars.png"
FIG_MEDIAN_MINUTES = "a30_fig_median_minutes.png"
FIG_KO_SHARE = "a30_fig_ko_share.png"
FIG_FILES = [FIG_SURVIVAL, FIG_MEDIAN, FIG_MEDIAN_MINUTES, FIG_KO_SHARE]

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    MATPLOTLIB_ERROR = None
except Exception as exc:  # Import-Guard: Report trotzdem erzeugen
    plt = None
    MATPLOTLIB_ERROR = f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Formatierung (deutsch, deterministisch, keine Locale-Abhaengigkeit)
# ---------------------------------------------------------------------------

def _de_thousands(number: int) -> str:
    return f"{number:,}".replace(",", ".")


def fmt_int(value) -> str:
    if value is None or value == "":
        return "—"
    return _de_thousands(int(float(value)))


def _de_decimal(text: str) -> str:
    # text ist en-US (Tausender ',', Dezimal '.'); Tausender '.', Dezimal ','
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_trim(value) -> str:
    """Ganzzahlig ohne, sonst mit getrimmten Dezimalstellen, deutsch."""
    if value is None or value == "":
        return "—"
    v = float(value)
    if v == int(v):
        return _de_thousands(int(v))
    text = f"{v:,.4f}".rstrip("0").rstrip(".")
    return _de_decimal(text)


def fmt_one_decimal(value) -> str:
    if value is None or value == "":
        return "—"
    return _de_decimal(f"{float(value):,.1f}")


def fmt_pct(share) -> str:
    if share is None or share == "":
        return "—"
    return f"{float(share) * 100:.2f}".replace(".", ",") + " %"


# ---------------------------------------------------------------------------
# Laden (nur Ergebnis-CSVs + Manifest)
# ---------------------------------------------------------------------------

def _read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"Ergebnis-CSV fehlt: {path.name} (zuerst run_a30_ko.py ausführen)")
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_inputs(results_dir: Path = RESULTS_DIR,
                manifest_path: Path = MANIFEST_PATH) -> dict:
    results_dir = Path(results_dir)
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest fehlt: {manifest_path.name}")
    with manifest_path.open(encoding="utf-8") as handle:
        manifest = json.load(handle)
    return {
        "manifest": manifest,
        "primary": _read_csv(results_dir / SUMMARY_PRIMARY_FILE),
        "by_ticker": _read_csv(results_dir / SUMMARY_BY_TICKER_FILE),
        "pooled": _read_csv(results_dir / SUMMARY_POOLED_FILE),
        "survival": _read_csv(results_dir / SURVIVAL_PRIMARY_FILE),
        "horizons": _read_csv(results_dir / SURVIVAL_HORIZONS_FILE),
    }


def summenprobe(primary_rows: list[dict], manifest: dict,
                per_entry_path: Path = PER_ENTRY) -> dict:
    """Per-Entry nur zählen und mit Summary-Zählern abgleichen."""
    per_entry_path = Path(per_entry_path)
    if not per_entry_path.is_file():
        raise FileNotFoundError(f"Ergebnis-CSV fehlt: {per_entry_path.name}")
    counts: dict[tuple, dict] = defaultdict(lambda: {"n": 0, "n_ko": 0, "n_censored": 0})
    total = 0
    with per_entry_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            total += 1
            key = (int(row["leverage"]), row["timeframe"], row["direction"])
            counts[key]["n"] += 1
            if row["ko"].strip().lower() in ("true", "1"):
                counts[key]["n_ko"] += 1
            if row["censored"].strip().lower() in ("true", "1"):
                counts[key]["n_censored"] += 1

    mismatches = []
    for row in primary_rows:
        key = (int(row["leverage"]), row["timeframe"], row["direction"])
        got = counts.get(key)
        if got is None:
            mismatches.append(f"{key}: Gruppe fehlt in per_entry")
            continue
        if got["n"] != int(row["n_einstiege"]) or got["n_ko"] != int(row["n_ko"]) or got["n_censored"] != int(row["n_censored"]):
            mismatches.append(
                f"{key}: per_entry n={got['n']}/n_ko={got['n_ko']}/n_censored={got['n_censored']} "
                f"!= summary n_einstiege={row['n_einstiege']}/n_ko={row['n_ko']}/n_censored={row['n_censored']}"
            )
    extra = sorted(set(counts) - {(int(r["leverage"]), r["timeframe"], r["direction"]) for r in primary_rows})
    if extra:
        mismatches.append(f"Zusätzliche Gruppen in per_entry: {extra}")
    expected_total = int(manifest["total_n_bars"]) * len(LEVERAGES) * len(DIRECTIONS)
    if total != expected_total:
        mismatches.append(
            f"Per-Entry-Zeilen {total} != Manifest-Bars×{len(LEVERAGES) * len(DIRECTIONS)} = {expected_total}"
        )
    if mismatches:
        raise RuntimeError("Summenprobe fehlgeschlagen:\n" + "\n".join(mismatches))
    return {"total_rows": total, "groups_checked": len(primary_rows), "expected_total": expected_total}


# ---------------------------------------------------------------------------
# Grafiken
# ---------------------------------------------------------------------------

def _survival_series(survival_rows: list[dict]) -> dict[tuple, list[tuple[int, float]]]:
    series: dict[tuple, list[tuple[int, float]]] = defaultdict(list)
    for row in survival_rows:
        key = (row["timeframe"], row["direction"], int(row["leverage"]))
        series[key].append((int(row["k"]), float(row["survival"])))
    for key in series:
        series[key].sort()
        series[key] = [(0, 1.0)] + series[key]
    return series


def _primary_index(primary_rows: list[dict]) -> dict[tuple, dict]:
    return {(r["timeframe"], r["direction"], int(r["leverage"])): r for r in primary_rows}


def make_fig_survival(series: dict, figs_dir: Path = FIGS_DIR) -> Path:
    figs_dir = Path(figs_dir)
    figs_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, 2, figsize=(16, 11), sharex=True, sharey=True)
    colors = {20: "#1f77b4", 30: "#ff7f0e", 40: "#2ca02c", 50: "#d62728"}
    for row_idx, tf in enumerate(TIMEFRAME_ORDER):
        for col_idx, direction in enumerate(DIRECTIONS):
            ax = axes[row_idx][col_idx]
            for lev in LEVERAGES:
                points = series.get((tf, direction, lev), [])
                if not points:
                    continue
                xs = [p[0] for p in points]
                ys = [p[1] for p in points]
                ax.step(xs, ys, where="post", color=colors[lev], linewidth=1.6, label=f"Hebel {lev}")
            ax.set_title(f"{tf} – {DIRECTION_LABEL[direction]}", fontsize=12)
            ax.set_xlim(0, max((max(p[0] for p in series[key]) for key in series), default=1))
            ax.set_ylim(0, 1.02)
            ax.grid(True, alpha=0.3)
            if row_idx == 2:
                ax.set_xlabel("Kerzen ab Einstieg k")
            if col_idx == 0:
                ax.set_ylabel("Überlebensanteil S(k)")
            for horizon in (1, 5, 20, 60):
                ax.axvline(horizon, color="grey", linewidth=0.6, linestyle=":", alpha=0.7)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.suptitle("Überleben bis zum Knockout (Kaplan-Meier je Primärgruppe)", fontsize=15, y=0.98)
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.94),
               ncol=4, frameon=False, fontsize=11)
    fig.text(
        0.5, 0.01,
        "Vertikale Hilfslinien bei k = 1, 5, 20, 60 Kerzen. Daten: a30_survival_primary.csv (S(0)=1 angesetzt).",
        ha="center", fontsize=9,
    )
    fig.tight_layout(rect=[0, 0.03, 1, 0.90])
    out = figs_dir / FIG_SURVIVAL
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def _grouped_bars(primary_idx: dict, value_field: str, ylabel: str, title: str,
                  value_fmt, footnote: str, filename: str, ylim_top=None,
                  figs_dir: Path = FIGS_DIR) -> Path:
    figs_dir = Path(figs_dir)
    figs_dir.mkdir(parents=True, exist_ok=True)
    colors = {20: "#1f77b4", 30: "#ff7f0e", 40: "#2ca02c", 50: "#d62728"}
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=True)
    width = 0.18
    x_base = list(range(len(TIMEFRAME_ORDER)))
    for ax, direction in zip(axes, DIRECTIONS):
        for i, lev in enumerate(LEVERAGES):
            vals = []
            for tf in TIMEFRAME_ORDER:
                row = primary_idx[(tf, direction, lev)]
                vals.append(float(row[value_field]) * (100 if value_field == "ko_share" else 1)
                            if row[value_field] != "" else float("nan"))
            offsets = [x + (i - 1.5) * width for x in x_base]
            bars = ax.bar(offsets, vals, width=width, color=colors[lev], label=f"Hebel {lev}")
            for rect, v in zip(bars, vals):
                ax.text(rect.get_x() + rect.get_width() / 2, rect.get_height(),
                        value_fmt(v), ha="center", va="bottom", fontsize=8)
        ax.set_title(f"{DIRECTION_LABEL[direction]} (Nenner siehe Tabelle)", fontsize=12)
        ax.set_xticks(x_base)
        ax.set_xticklabels(TIMEFRAME_ORDER)
        ax.set_xlabel("Zeitrahmen")
        ax.grid(True, axis="y", alpha=0.3)
        if ylim_top:
            ax.set_ylim(0, ylim_top)
    axes[0].set_ylabel(ylabel)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.suptitle(title, fontsize=14, y=0.98)
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.93),
               ncol=4, frameon=False, fontsize=11)
    fig.text(0.5, 0.01, footnote, ha="center", fontsize=9, wrap=True)
    fig.tight_layout(rect=[0, 0.06, 1, 0.88])
    out = figs_dir / filename
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def make_figs(data: dict, figs_dir: Path = FIGS_DIR) -> list[str]:
    if plt is None:
        return []
    figs_dir = Path(figs_dir)
    series = _survival_series(data["survival"])
    idx = _primary_index(data["primary"])
    n_values = sorted({int(r["n_einstiege"]) for r in data["primary"]})
    n_text = " / ".join(fmt_int(n) for n in n_values)
    make_fig_survival(series, figs_dir=figs_dir)
    _grouped_bars(
        idx, "bars_to_ko_median",
        "Median der KO-Dauer (Kerzen, nur KO-Fälle)",
        "Median der KO-Dauer in Kerzen je Hebel und Zeitrahmen",
        lambda v: fmt_trim(v),
        f"Wichtig: Die Mediane gelten nur für die KO-Fälle (n_ko je Gruppe in der Primärtabelle;\n"
        f"Nenner n_einstiege je Gruppe: {n_text}). Ohne KO-Anteil nicht interpretieren.",
        FIG_MEDIAN,
        figs_dir=figs_dir,
    )
    _grouped_bars(
        idx, "elapsed_min_median",
        "Median der KO-Dauer (Kalender-Minuten, nur KO-Fälle)",
        "Median der KO-Dauer in Kalender-Minuten je Hebel und Zeitrahmen",
        lambda v: fmt_trim(v),
        f"Wichtig: Kalender-Minuten inkl. Nacht/Wochenende (AN3); Mediane nur für die KO-Fälle\n"
        f"(n_ko je Gruppe in der Primärtabelle; Nenner n_einstiege je Gruppe: {n_text}).",
        FIG_MEDIAN_MINUTES,
        figs_dir=figs_dir,
    )
    _grouped_bars(
        idx, "ko_share",
        "KO-Anteil an allen Einstiegen (%)",
        "KO-Anteil je Hebel und Zeitrahmen",
        lambda v: f"{v:.1f}".replace(".", ",") + " %",
        f"Nenner: n_einstiege je Primärgruppe ({n_text}); der Rest ist bis zum Datenende zensiert.",
        FIG_KO_SHARE,
        ylim_top=110,
        figs_dir=figs_dir,
    )
    return list(FIG_FILES)


# ---------------------------------------------------------------------------
# Report-Text
# ---------------------------------------------------------------------------

def _primary_sorted(rows: list[dict]) -> list[dict]:
    tf_idx = {tf: i for i, tf in enumerate(TIMEFRAME_ORDER)}
    dir_idx = {d: i for i, d in enumerate(DIRECTIONS)}
    return sorted(rows, key=lambda r: (int(r["leverage"]), tf_idx[r["timeframe"]], dir_idx[r["direction"]]))


def _tf_manifest_rows(manifest: dict) -> list[dict]:
    files = manifest["files"]
    rows = []
    for tf in TIMEFRAME_ORDER:
        subset = [f for f in files if f["timeframe"] == tf]
        rows.append({
            "timeframe": tf,
            "tickers": sorted({f["ticker"] for f in subset}),
            "n_bars": sum(int(f["n_bars"]) for f in subset),
            "first": min(f["first_timestamp"] for f in subset),
            "last": max(f["last_timestamp"] for f in subset),
            "dropped_nat": sum(int(f["rows_dropped_nat"]) for f in subset),
            "dropped_dup": sum(int(f["rows_dropped_duplicate_t"]) for f in subset),
        })
    return rows


def _check_monotone(primary: list[dict]) -> dict:
    idx = _primary_index(primary)
    ko_share_rising = True
    median_falling = True
    short_above_long = True
    for tf in TIMEFRAME_ORDER:
        for direction in DIRECTIONS:
            shares = [float(idx[(tf, direction, lev)]["ko_share"]) for lev in LEVERAGES]
            medians = [float(idx[(tf, direction, lev)]["bars_to_ko_median"]) for lev in LEVERAGES]
            if any(b < a for a, b in zip(shares, shares[1:])):
                ko_share_rising = False
            if any(b > a for a, b in zip(medians, medians[1:])):
                median_falling = False
        for lev in LEVERAGES:
            if float(idx[(tf, "short", lev)]["ko_share"]) <= float(idx[(tf, "long", lev)]["ko_share"]):
                short_above_long = False
    return {"ko_share_rising": ko_share_rising, "median_falling": median_falling,
            "short_above_long": short_above_long}


def _hour_vs_5min_faster(primary_idx: dict) -> bool:
    """True nur, wenn 1Hour in Kerzen schneller UND in Minuten langsamer ist (alle 8 Paare)."""
    checks = []
    for lev in LEVERAGES:
        for direction in DIRECTIONS:
            short_tf = primary_idx.get(("5Min", direction, lev))
            hour_tf = primary_idx.get(("1Hour", direction, lev))
            if not short_tf or not hour_tf:
                continue
            fields = ("bars_to_ko_median", "elapsed_min_median")
            if any(short_tf[f] in (None, "") or hour_tf[f] in (None, "")
                   for f in fields):
                continue
            checks.append(
                float(hour_tf["bars_to_ko_median"])
                < float(short_tf["bars_to_ko_median"])
                and float(short_tf["elapsed_min_median"])
                < float(hour_tf["elapsed_min_median"])
            )
    return len(checks) == len(LEVERAGES) * len(DIRECTIONS) and all(checks)


def build_report(data: dict, probe: dict, fig_files: list[str]) -> str:
    manifest = data["manifest"]
    primary = _primary_sorted(data["primary"])
    pooled = sorted(data["pooled"], key=lambda r: (int(r["leverage"]), DIRECTIONS.index(r["direction"])))
    by_ticker_50 = [r for r in data["by_ticker"] if int(r["leverage"]) == 50]
    tf_idx = {tf: i for i, tf in enumerate(TIMEFRAME_ORDER)}
    dir_idx = {d: i for i, d in enumerate(DIRECTIONS)}
    by_ticker_50.sort(key=lambda r: (r["ticker"], tf_idx[r["timeframe"]], dir_idx[r["direction"]]))
    monotonic = _check_monotone(primary)
    min_share_row = min(primary, key=lambda r: float(r["ko_share"]))
    max_share_row = max(primary, key=lambda r: float(r["ko_share"]))

    lines: list[str] = []
    add = lines.append

    manifest_files = manifest.get("files", [])
    n_files = manifest.get("n_files") or len(manifest_files)
    n_tickers = len({f.get("ticker") for f in manifest_files if f.get("ticker")})
    n_timeframes = len(
        {f.get("timeframe") for f in manifest_files if f.get("timeframe")}
    )
    combos_per_bar = len(LEVERAGES) * len(DIRECTIONS)

    add("# A30: Zeit bis zum Knockout je Hebel – Report (P6)")
    add("")
    add(f"Deskriptives Experiment auf allen {fmt_int(n_files)} Rohdateien "
        f"({fmt_int(n_tickers)} Ticker × {fmt_int(n_timeframes)} Zeitrahmen). "
        "Dieser Report (Paket P6) liest ausschließlich die Ergebnis-CSVs in `results/` und "
        "`data_manifest.json`; es wurde nichts neu gemessen. Alle Kennzahlen unten stehen "
        "direkt in den Summary-CSVs, jede Zahl hat ihren Nenner (`n_einstiege` bzw. `n_ko`) dabei.")
    add("")
    add(f"Konfigurationsversion: `{manifest.get('config_version', '')}`; "
        f"Konventionsversion: `{manifest.get('conventions_version', '')}`.")
    add("")

    # 1 Datenlage
    add("## 1. Datenlage")
    add("")
    add(f"- Dateien: **{fmt_int(n_files)}** "
        f"({fmt_int(n_tickers)} Ticker × {fmt_int(n_timeframes)} Zeitrahmen), "
        f"Bars gesamt: **{fmt_int(manifest.get('total_n_bars'))}**, "
        f"Rohzeilen: **{fmt_int(manifest.get('total_rows_raw'))}**.")
    drops_nat = int(manifest.get("total_rows_dropped_nat") or 0)
    drops_dup = int(manifest.get("total_rows_dropped_duplicate_t") or 0)
    drops_note = " (also 0 Drops)" if drops_nat == 0 and drops_dup == 0 else ""
    add(f"- Drops bei der Transformation: `NaT` = **{fmt_int(drops_nat)}**, "
        f"doppelte Zeitstempel = **{fmt_int(drops_dup)}**{drops_note}.")
    add(f"- Per-Entry-Zeilen: **{fmt_int(probe['total_rows'])}** "
        f"(Bars × {fmt_int(combos_per_bar)} Kombinationen aus {fmt_int(len(LEVERAGES))} Hebeln × "
        f"{fmt_int(len(DIRECTIONS))} Richtungen, s. Summenprobe in Abschnitt 6).")
    add("")
    add("| Zeitrahmen | Ticker (Dateien) | Bars | Zeitraum (erster bis letzter Zeitstempel) | Drops NaT/Duplikat |")
    add("|---|---|---|---|---|")
    for row in _tf_manifest_rows(manifest):
        add(f"| {row['timeframe']} | {', '.join(row['tickers'])} | {fmt_int(row['n_bars'])} | "
            f"{row['first']} bis {row['last']} | {fmt_int(row['dropped_nat'])}/{fmt_int(row['dropped_dup'])} |")
    add("")
    add("Die vollständige Dateiliste mit Zeiträumen und SHA-256-Hashes je Datei steht im Anhang (Abschnitt 8), "
        "Quelle ist `data_manifest.json`. **Wichtig für den Zeitrahmen-Vergleich:** Die drei Zeitrahmen "
        "decken unterschiedliche Kalenderzeiträume ab (s. Tabelle oben) – Unterschiede zwischen den "
        "Zeitrahmen sind daher nicht allein ein Zeitrahmen-Effekt, sondern mischen Zeitraum/Regime mit.")
    add("")

    # 2 Methode
    add("## 2. Methode und Konventionen")
    add("")
    add("- **Einstieg:** hypothetisch zum **Open jeder Kerze** (`entry = open[i]`), Long und Short getrennt, "
        "je Hebel 20/30/40/50 (8 Kombinationen je Bar). Keine Strategie-Signale, keine echten Trades.")
    add("- **Reine Preisbarriere** mit Abstand `1/Hebel` (20x: 5 %, 30x: 3,33 %, 40x: 2,5 %, 50x: 2 %), "
        "ohne Gebühren/Spread/SL/TP/BE/Trail und ohne Zertifikatslogik: Long-KO bei `Low ≤ Einstieg × (1 − 1/Hebel)`, "
        "Short-KO bei `High ≥ Einstieg × (1 + 1/Hebel)` (Gleichheit zählt als Bruch).")
    add("- **Erste bruchende Kerze ab Einstiegskerze entscheidet;** `bars_to_ko = j − i + 1` "
        "(Bruch in der Einstiegskerze selbst = 1).")
    add("- **`elapsed_min` = Kalenderzeit** von Kerzenstart des Einstiegs bis zum **Kerzenende der KO-Kerze** "
        "(AN1: `t` = Kerzenstart-Annahme; AN2: Anrechnung am Kerzenende = Obergrenze innerhalb der Kerze, "
        "weil OHLC den Bruchzeitpunkt nicht hergibt). AN3: Kalenderzeit schließt Nacht-/Wochenend-/"
        "Fehlbaren-Lücken ein – Kalender-Mediane enthalten also Tage ohne Handel; als Hilfsspalte existiert "
        "je Einstieg `elapsed_trading_min = bars_to_ko × Zeitrahmen-Minuten` (reine Barzeit ohne Lücken).")
    add("- **Zensur:** Kein Bruch bis zur letzten Bar ⇒ `ko=false`, `censored=true`, Dauerfelder leer; "
        "Beobachtungslänge wird mitgeführt (`obs_bars` inkl. Einstiegskerze). Zensierte Einstiege gehen "
        "nicht in die Perzentile ein, wohl aber in alle Nenner/Anteile.")
    add("- **Lagewerte (Median/Mittel)** gelten **nur für KO-Fälle** (Nenner `n_ko`) und sind nur zusammen "
        "mit dem KO-Anteil (`n_ko/n_einstiege`) interpretierbar. **Anteile ≤1/5/20/60 Kerzen** haben "
        "immer **alle Einstiege** als Nenner (`n_einstiege`).")
    add(f"- **Ebenen:** {fmt_int(len(data['primary']))} Primärgruppen "
        "(Hebel × Zeitrahmen × Richtung, Ticker gepoolt; je Gruppe "
        f"`n_einstiege` in der Tabelle), {fmt_int(len(data['by_ticker']))} Gruppen je Ticker, "
        f"{fmt_int(len(data['pooled']))} gepoolte Kerzen-Gruppen "
        "(Hebel × Richtung über alle Zeitrahmen; Minutenfelder dort bewusst leer, weil Minuten "
        "über Zeitrahmen nicht mischbar sind).")
    add("- **Kaplan-Meier (diskret, Zeitachse = Kerzen ab Einstieg):** "
        "`S(0)=1`, `S(k)=S(k−1)·(1−d(k)/at_risk(k))` mit `at_risk(k)` = Einstiege mit Beobachtungszeit ≥ k; "
        "in `k` zensierte Einstiege bleiben in `k` im Risikoset und werden erst danach entfernt. "
        "Keine Extrapolation über die maximale Beobachtungszeit hinaus.")
    add("- **Überlappende hypothetische Einstiege** (Einstieg an jeder Kerze, dieselben Kursbewegungen "
        "mehrfach gezählt) sind **keine unabhängigen Trades** – die Anteile sind deskriptive "
        "Häufigkeiten über Einstiegspunkte, keine Trefferquoten einer Strategie.")
    add("")

    # 3 Grafiken
    add("## 3. Grafiken")
    add("")
    if plt is not None and fig_files:
        add(f"Alle Grafiken: PNG mit {DPI} DPI in `reports/figs/`.")
        add("")
        add(f"![Überlebenskurven je Zeitrahmen und Richtung](figs/{FIG_SURVIVAL})")
        add("")
        add(f"**Abbildung 1 – `{FIG_SURVIVAL}`:** Überlebenskurven (Kaplan-Meier) in 6 Teilbildern "
            "(3 Zeitrahmen × 2 Richtungen), je 4 Linien für Hebel 20/30/40/50, Daten aus "
            "`a30_survival_primary.csv` (`k` gegen `survival`, `S(0)=1` angesetzt, Hilfslinien bei k=1/5/20/60). "
            "Große `k`-Werte sind dünn besetzt (wenige Einstiege haben so lange Beobachtungszeit) – "
            "die Kurvenenden bei großem `k` nicht überinterpretieren.")
        add("")
        add(f"![Median der KO-Dauer in Kerzen](figs/{FIG_MEDIAN})")
        add("")
        add(f"**Abbildung 2 – `{FIG_MEDIAN}`:** Median der KO-Dauer in Kerzen je Hebel × Zeitrahmen "
            "(Long/Short in zwei Panels, Daten `bars_to_ko_median` aus `a30_summary_primary.csv`). "
            "**Die Mediane gelten nur für KO-Fälle** (Nenner `n_ko` je Gruppe in Abschnitt 4.1) und "
            "müssen neben den KO-Anteilen (Abschnitt 4.1 / Abbildung 4) gelesen werden – ein kleines "
            "Median bei kleinem KO-Anteil beschreibt nur die wenigen schnellen KO-Fälle.")
        add("")
        add(f"![Median der KO-Dauer in Kalender-Minuten](figs/{FIG_MEDIAN_MINUTES})")
        add("")
        add(f"**Abbildung 3 – `{FIG_MEDIAN_MINUTES}`:** Median der KO-Dauer in **Kalender-Minuten** "
            "je Hebel × Zeitrahmen (Long/Short in zwei Panels, Daten `elapsed_min_median` aus "
            "`a30_summary_primary.csv`; AN3: inkl. Nacht/Wochenende). **Nur KO-Fälle** (Nenner "
            "`n_ko` je Gruppe in Abschnitt 4.1); Kerzen- und Minuten-Mediane nicht verwechseln "
            "(Abschnitt 5).")
        add("")
        add(f"![KO-Anteil je Hebel und Zeitrahmen](figs/{FIG_KO_SHARE})")
        add("")
        add(f"**Abbildung 4 – `{FIG_KO_SHARE}`:** KO-Anteil `n_ko/n_einstiege` je Hebel × Zeitrahmen "
            "(Long/Short getrennt; Nenner je Primärgruppe in Abschnitt 4.1). Der Rest ist bis zum "
            "Datenende zensiert, nicht „überlebt für immer“.")
        add("")
    else:
        add("**Offener Punkt: Grafiken fehlen.** `matplotlib` ist in dieser Umgebung nicht verfügbar "
            f"(Importfehler: {MATPLOTLIB_ERROR}); gemäss Paketvorgabe wurde kein stiller Ersatz erzeugt. "
            f"Fehlende Dateien: {', '.join(FIG_FILES)}. Der gesamte Report-Text mit allen Tabellen "
            "liegt vor; die Grafiken bitte in einer Umgebung mit `matplotlib` per "
            "`python3 rl_trader/experiments/20261212_a30_ko001/make_a30_report.py` nachziehen.")
        add("")

    # 4 Tabellen
    add("## 4. Kerntabellen")
    add("")
    add(f"### 4.1 Primär ({fmt_int(len(primary))} Gruppen: Hebel × Zeitrahmen × Richtung, Ticker gepoolt)")
    add("")
    add("Median/Mittel nur über KO-Fälle (Nenner `n_ko`); Anteile ≤1/5/20/60 und KO-/Zensur-Anteile "
        "über alle Einstiege (Nenner `n_einstiege`). Minuten = Kalender-Minuten (`elapsed_min`, s. AN1–AN3).")
    add("")
    add("| Hebel | Zeitrahmen | Richtung | n_einstiege | n_ko | KO-Anteil | zensiert (n / Anteil) | "
        "Median Kerzen (nur KO) | Mittel Kerzen (nur KO) | Median Minuten (nur KO) | Mittel Minuten (nur KO) | "
        "≤1 | ≤5 | ≤20 | ≤60 |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in primary:
        add(f"| {r['leverage']} | {r['timeframe']} | {DIRECTION_LABEL[r['direction']]} | {fmt_int(r['n_einstiege'])} | "
            f"{fmt_int(r['n_ko'])} | {fmt_pct(r['ko_share'])} | {fmt_int(r['n_censored'])} / {fmt_pct(r['censored_share'])} | "
            f"{fmt_trim(r['bars_to_ko_median'])} | {fmt_one_decimal(r['bars_to_ko_mean'])} | "
            f"{fmt_trim(r['elapsed_min_median'])} | {fmt_one_decimal(r['elapsed_min_mean'])} | "
            f"{fmt_pct(r['anteil_ko_le_1'])} | {fmt_pct(r['anteil_ko_le_5'])} | "
            f"{fmt_pct(r['anteil_ko_le_20'])} | {fmt_pct(r['anteil_ko_le_60'])} |")
    add("")
    add("Quelle: `results/a30_summary_primary.csv`.")
    add("")

    add(f"### 4.2 Gepoolte Kerzen-Ebene ({fmt_int(len(pooled))} Gruppen: Hebel × Richtung über alle Zeitrahmen)")
    add("")
    add("Nur Kerzen-Kennzahlen (Minuten über Zeitrahmen nicht mischbar, daher leer). "
        "Median/Mittel nur über KO-Fälle (Nenner `n_ko`).")
    add("")
    add("| Hebel | Richtung | n_einstiege | n_ko | KO-Anteil | zensiert (n / Anteil) | "
        "Median Kerzen (nur KO) | Mittel Kerzen (nur KO) | ≤1 | ≤5 | ≤20 | ≤60 |")
    add("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in pooled:
        add(f"| {r['leverage']} | {DIRECTION_LABEL[r['direction']]} | {fmt_int(r['n_einstiege'])} | {fmt_int(r['n_ko'])} | "
            f"{fmt_pct(r['ko_share'])} | {fmt_int(r['n_censored'])} / {fmt_pct(r['censored_share'])} | "
            f"{fmt_trim(r['bars_to_ko_median'])} | {fmt_one_decimal(r['bars_to_ko_mean'])} | "
            f"{fmt_pct(r['anteil_ko_le_1'])} | {fmt_pct(r['anteil_ko_le_5'])} | "
            f"{fmt_pct(r['anteil_ko_le_20'])} | {fmt_pct(r['anteil_ko_le_60'])} |")
    add("")
    add("Quelle: `results/a30_summary_pooled_bars.csv`. Die Zeitrahmen werden hier über ihre "
        "unterschiedlichen Kalenderzeiträume hinweg gepoolt – als grobe Kerzen-Größe lesen, nicht als kausaler Effekt.")
    add("")

    add("### 4.3 Auszug je Ticker: Hebel 50 (kompakt; vollständig in der CSV)")
    add("")
    n_bt_values = sorted({int(r["n_einstiege"]) for r in by_ticker_50})
    n_bt_text = " / ".join(fmt_int(n) for n in n_bt_values) if n_bt_values else "—"
    add("KO-Anteil und Median-Kerzen (nur KO-Fälle) für Hebel 50 je Ticker × Zeitrahmen × Richtung. "
        f"Je Zeile `n_einstiege` = {n_bt_text} (Bars je Datei, s. Anhang), Nenner `n_ko` in der Tabelle. "
        f"Alle {fmt_int(len(data['by_ticker']))} Gruppen ({fmt_int(len(LEVERAGES))} Hebel) stehen in "
        "`results/a30_summary_by_ticker.csv`; "
        "Überlebens-Horizontwerte je Ticker in `results/a30_survival_by_ticker_horizons.csv`.")
    add("")
    add("| Ticker | Zeitrahmen | Richtung | n_einstiege | n_ko | KO-Anteil | Median Kerzen (nur KO) |")
    add("|---|---|---|---|---|---|---|")
    for r in by_ticker_50:
        add(f"| {r['ticker']} | {r['timeframe']} | {DIRECTION_LABEL[r['direction']]} | {fmt_int(r['n_einstiege'])} | "
            f"{fmt_int(r['n_ko'])} | {fmt_pct(r['ko_share'])} | {fmt_trim(r['bars_to_ko_median'])} |")
    add("")

    # 5 Interpretation
    add("## 5. Interpretation (mit Nennern)")
    add("")
    add("Jede Aussage unten nennt `n_einstiege` und – bei Lagewerten – `n_ko` der jeweiligen Gruppe. "
        "Zeitrahmen-Vergleiche immer mit dem Vorbehalt aus Abschnitt 1 lesen (unterschiedliche "
        "Kalenderzeiträume je Zeitrahmen; Kalender-Minuten inkl. Nacht/Wochenende, AN3).")
    add("")
    for r in primary:
        add(f"- **Hebel {r['leverage']}, {r['timeframe']}, {DIRECTION_LABEL[r['direction']]}:** Von "
            f"{fmt_int(r['n_einstiege'])} Einstiegen kam es bei {fmt_int(r['n_ko'])} zum KO "
            f"({fmt_pct(r['ko_share'])}), {fmt_int(r['n_censored'])} blieben zensiert "
            f"({fmt_pct(r['censored_share'])} von {fmt_int(r['n_einstiege'])}). "
            f"Unter den {fmt_int(r['n_ko'])} KO-Fällen: Median {fmt_trim(r['bars_to_ko_median'])} Kerzen / "
            f"{fmt_trim(r['elapsed_min_median'])} Kalender-Minuten, Mittel "
            f"{fmt_one_decimal(r['bars_to_ko_mean'])} Kerzen / {fmt_one_decimal(r['elapsed_min_mean'])} Minuten. "
            f"KO nach ≤1/5/20/60 Kerzen: {fmt_pct(r['anteil_ko_le_1'])} / {fmt_pct(r['anteil_ko_le_5'])} / "
            f"{fmt_pct(r['anteil_ko_le_20'])} / {fmt_pct(r['anteil_ko_le_60'])} von {fmt_int(r['n_einstiege'])} Einstiegen.")
    add("")
    add("**Querschnitts-Befunde (alle Werte aus Abschnitt 4.1, Nenner dort je Gruppe):**")
    add("")
    if monotonic["ko_share_rising"]:
        add("- Der KO-Anteil (`n_ko`/`n_einstiege`) steigt in jeder Zeitrahmen×Richtungs-Kombination "
            f"mit dem Hebel von {LEVERAGES[0]} auf {LEVERAGES[-1]} "
            f"({fmt_int(len(primary))} Gruppen, Nenner je Gruppe in Tabelle 4.1) – die engere "
            "Barriere wird mechanisch häufiger gebrochen.")
    if monotonic["median_falling"]:
        add("- Der Median der KO-Dauer in Kerzen (nur KO-Fälle, Nenner `n_ko` je Gruppe) fällt in jeder "
            "Zeitrahmen×Richtungs-Kombination mit steigendem Hebel (Tabelle 4.1) – höhere Hebel "
            "knocken, wenn sie knocken, typischerweise in weniger Kerzen.")
    if monotonic["short_above_long"]:
        add(f"- Der Short-KO-Anteil liegt in allen "
            f"{fmt_int(len(LEVERAGES) * len(TIMEFRAME_ORDER))} Hebel×Zeitrahmen-Paaren über dem Long-Anteil "
            "(je Paar Nenner `n_einstiege` in Tabelle 4.1) – im Beobachtungszeitraum brachen die "
            "Aufwärts-Barrieren häufiger als die Abwärts-Barrieren. Das ist eine Aussage über diese "
            "Daten/Zeiträume, keine Richtungs-True-Quote für die Zukunft.")
    add(f"- Kleinster KO-Anteil: Hebel {min_share_row['leverage']}, {min_share_row['timeframe']}, "
        f"{DIRECTION_LABEL[min_share_row['direction']]} mit {fmt_int(min_share_row['n_ko'])} KO von "
        f"{fmt_int(min_share_row['n_einstiege'])} Einstiegen ({fmt_pct(min_share_row['ko_share'])}); "
        f"Median dort {fmt_trim(min_share_row['bars_to_ko_median'])} Kerzen (nur diese "
        f"{fmt_int(min_share_row['n_ko'])} KO-Fälle). Größter KO-Anteil: Hebel {max_share_row['leverage']}, "
        f"{max_share_row['timeframe']}, {DIRECTION_LABEL[max_share_row['direction']]} mit "
        f"{fmt_int(max_share_row['n_ko'])} KO von {fmt_int(max_share_row['n_einstiege'])} Einstiegen "
        f"({fmt_pct(max_share_row['ko_share'])}); Median dort {fmt_trim(max_share_row['bars_to_ko_median'])} Kerzen "
        f"(nur diese {fmt_int(max_share_row['n_ko'])} KO-Fälle).")
    if _hour_vs_5min_faster(_primary_index(primary)):
        add("- Median-Kerzen und Median-Minuten erzählen Verschiedenes (AN3): In 1Hour fällt der "
            "Kerzen-Median gegenüber 5Min (in allen Hebel×Richtungs-Paaren, Nenner `n_ko` in "
            "Tabelle 4.1), während der Kalender-Minuten-Median in 5Min kleiner ist als in 1Hour "
            "(Kalenderzeit inkl. Nacht/Wochenende). Für reine Barzeit die Hilfsspalte "
            "`elapsed_trading_min` je Einstieg heranziehen, nicht die Kalender-Mediane.")
    else:
        add("- Median-Kerzen und Median-Minuten sind getrennt zu lesen (AN3: Kalenderzeit inkl. "
            "Nacht/Wochenende); ein einheitlicher Zeitrahmen-Vorsprung in beiden Einheiten ist "
            "in diesen Daten nicht in allen Hebel×Richtungs-Paaren belegt (Nenner `n_ko` bzw. "
            "`n_einstiege` je Gruppe in Tabelle 4.1). Für reine Barzeit die Hilfsspalte "
            "`elapsed_trading_min` je Einstieg heranziehen.")
    add("")

    # 5.1 Einordnung für A29/A32 (qualitativ, nur aus Tabelle 4.1 belegt; PM-Nachtrag)
    _idx = _primary_index(primary)

    def _row(lev, tf, direction):
        return _idx[(tf, direction, lev)]

    add("### 5.1 Einordnung: Was A30 für Verhältnis-Features/Env (A29/A32) bedeutet — und was nicht")
    add("")
    add("Dieser Abschnitt ist **qualitativ** und nur ein Prüfauftrag an A29/A32; alle Zahlen unten "
        "stammen aus Tabelle 4.1 (`a30_summary_primary.csv`), Nenner jeweils dabei. A30 bleibt "
        "deskriptiv/isoliert und **ändert `env.py`/`train_rl.py`/`eval_rl.py` nicht** (keine "
        "Zertifikatslogik in A30, keine ATR im A30-Datensatz – zu ATR/KO-Puffer-Verhältnissen "
        "gibt es in A30 keine Aussage und keine Zahl).")
    add("")
    add("| Vergleich | n_einstiege | n_ko | KO-Anteil | Median Kerzen (nur KO) | Median Minuten (nur KO) | Anteil KO ≤60 Kerzen |")
    add("|---|---|---|---|---|---|---|")
    for _lev in (20, 50):
        for _tf in ("5Min", "1Hour"):
            for _direction in DIRECTIONS:
                _r = _row(_lev, _tf, _direction)
                add(f"| Hebel {_lev}, {_tf}, {DIRECTION_LABEL[_direction]} | {fmt_int(_r['n_einstiege'])} | "
                    f"{fmt_int(_r['n_ko'])} | {fmt_pct(_r['ko_share'])} | {fmt_trim(_r['bars_to_ko_median'])} | "
                    f"{fmt_trim(_r['elapsed_min_median'])} | {fmt_pct(_r['anteil_ko_le_60'])} |")
    add("")
    _a, _b = _row(20, "5Min", "long"), _row(50, "5Min", "long")
    _c, _d = _row(20, "1Hour", "short"), _row(50, "1Hour", "short")
    if monotonic["ko_share_rising"] and monotonic["median_falling"]:
        add(f"- **Hebel-Wirkung (innerhalb Zeitrahmen×Richtung, aus Tabelle 4.1 belegt):** Mit steigendem "
            f"Hebel steigt der KO-Anteil (`n_ko`/`n_einstiege`), der Anteil KO ≤60 Kerzen steigt und der "
            f"Median in Kerzen (nur KO-Fälle) fällt – z. B. 5Min/Long: Hebel 20 mit {fmt_int(_a['n_ko'])} KO von "
            f"{fmt_int(_a['n_einstiege'])} ({fmt_pct(_a['ko_share'])}; Median {fmt_trim(_a['bars_to_ko_median'])} Kerzen, "
            f"nur diese {fmt_int(_a['n_ko'])} KO-Fälle; ≤60: {fmt_pct(_a['anteil_ko_le_60'])} von {fmt_int(_a['n_einstiege'])}) "
            f"gegenüber Hebel 50 mit {fmt_int(_b['n_ko'])} KO von {fmt_int(_b['n_einstiege'])} "
            f"({fmt_pct(_b['ko_share'])}; Median {fmt_trim(_b['bars_to_ko_median'])} Kerzen, nur diese "
            f"{fmt_int(_b['n_ko'])} KO-Fälle; ≤60: {fmt_pct(_b['anteil_ko_le_60'])} von {fmt_int(_b['n_einstiege'])}). "
            f"Ebenso 1Hour/Short: Hebel 20 {fmt_int(_c['n_ko'])}/{fmt_int(_c['n_einstiege'])} "
            f"({fmt_pct(_c['ko_share'])}; Median {fmt_trim(_c['bars_to_ko_median'])} Kerzen) gegenüber Hebel 50 "
            f"{fmt_int(_d['n_ko'])}/{fmt_int(_d['n_einstiege'])} ({fmt_pct(_d['ko_share'])}; Median "
            f"{fmt_trim(_d['bars_to_ko_median'])} Kerzen) – Nenner `n_ko` jeweils die KO-Fälle des Medians.")
    else:
        add("- **Hebel-Wirkung (aus Tabelle 4.1 ablesen):** KO-Anteil und Median-Kerzen je "
            "Zeitrahmen×Richtung mit ihren Nennern (`n_einstiege`/`n_ko`) vergleichen; eine "
            "einheitliche Monotonie über alle Paare ist in diesen Daten nicht belegt.")
    _le60_checks = []
    for _lev2 in LEVERAGES:
        for _dir2 in DIRECTIONS:
            _r5 = _idx.get(("5Min", _dir2, _lev2))
            _r1 = _idx.get(("1Hour", _dir2, _lev2))
            if _r5 and _r1:
                _le60_checks.append(
                    float(_r1["anteil_ko_le_60"]) > float(_r5["anteil_ko_le_60"])
                )
    if (_hour_vs_5min_faster(_idx)
            and len(_le60_checks) == len(LEVERAGES) * len(DIRECTIONS)
            and all(_le60_checks)):
        add("- **Zeitrahmen-Lesart differenzieren (nicht pauschal „kurz = schnell in Kerzen“):** In "
            "**Kerzen** ist 1Hour schneller als 5Min (Median-Kerzen kleiner, Anteil ≤60 größer, s. Tabelle "
            "oben und Tabelle 4.1, Nenner `n_ko`/`n_einstiege` je Gruppe); in **Kalender-Minuten** ist der "
            "Median in 5Min kleiner als in 1Hour (ebenfalls Tabelle oben). Dazu kommen die unterschiedlichen "
            "Kalenderzeiträume je Zeitrahmen (Abschnitt 1) und AN3 (Kalender- inkl. Nacht/Wochenende). "
            "Für Verhältnis-Features heißt das: Haltedauer/KO-Nähe immer in der Einheit führen, in der "
            "Env/Belohnung rechnet (Kerzen/Schritte vs Minuten), und Zeitrahmen-Effekte nicht ohne "
            "Zeitraum-Vorbehalt übertragen.")
    else:
        add("- **Zeitrahmen-Lesart (vorsichtig):** Kerzen- und Kalender-Minuten-Mediane getrennt "
            "lesen (Nenner `n_ko`/`n_einstiege` je Gruppe, Tabelle 4.1); unterschiedliche "
            "Kalenderzeiträume je Zeitrahmen (Abschnitt 1) und AN3 beachten und keine pauschale "
            "Zeitrahmen-Reihenfolge ohne diese Prüfung auf Verhältnis-Features übertragen.")
    _e = _row(50, "5Min", "short")
    _f = _row(50, "1Hour", "short")
    add(f"- **Prüfauftrag an A29/A32 (Folgerung, keine A30-Messung):** 5Min und hohe Hebel müssen "
        f"kosten- und KO-seitig besonders hart geprüft werden – z. B. Hebel 50/5Min/Short mit "
        f"{fmt_int(_e['n_ko'])} KO von {fmt_int(_e['n_einstiege'])} ({fmt_pct(_e['ko_share'])}; Median "
        f"{fmt_trim(_e['bars_to_ko_median'])} Kerzen / {fmt_trim(_e['elapsed_min_median'])} Kalender-Minuten, "
        f"nur diese {fmt_int(_e['n_ko'])} KO-Fälle; ≤60: {fmt_pct(_e['anteil_ko_le_60'])} von "
        f"{fmt_int(_e['n_einstiege'])}) steht vielen kurzen Haltefenstern in Kalenderzeit und einer hohen "
        "Barfrequenz gegenüber – ob Gebühren/Spread den Restweg fressen, misst A30 nicht (keine Kosten "
        "modelliert) und ist Sache der A29-Ratio-Features (KO-Puffer/ATR, Restweg vs Gebühren, Haltedauer, "
        "Drawdown) bzw. der A32-Sweeps (Stake/Hebel/Reward). Umgekehrt ist auch 1Hour/Hebel 50 in Kerzen "
        f"extrem KO-nah ({fmt_int(_f['n_ko'])}/{fmt_int(_f['n_einstiege'])}, {fmt_pct(_f['ko_share'])}; Median "
        f"{fmt_trim(_f['bars_to_ko_median'])} Kerzen, nur diese {fmt_int(_f['n_ko'])} KO-Fälle; ≤60: "
        f"{fmt_pct(_f['anteil_ko_le_60'])} von {fmt_int(_f['n_einstiege'])}), also in Schritt-Einheiten "
        "ebenfalls besonders hart zu prüfen.")
    add("- **Hebel-Mengen beachten (keine 1:1-Übertragung auf die Scheine):** A30 misst die Hebel "
        "**20/30/40/50** mit reiner Barriere `1/Hebel`; die Env-Zertifikate in A29/A32 verwenden "
        "andere Hebelstufen und Definitionen (Details dort, nicht in A30 gemessen). A30-Werte sind "
        "daher Orientierung/Empirie zur Barriere-Dauer "
        "(Verteilung, keine Zertifikatslogik), keine 1:1-Übertragung auf diese Scheine – auch nicht "
        "für einen zahlenmäßig überlappenden Hebel, weil Env/Zertifikat/Haltedauer/Kosten dort "
        "anders definiert sind.")
    add("- **Was A30 nicht entscheidet:** Promotion-/Auswahlregeln (Netto nach Kosten, Drawdown-Grenze, "
        "OOT-Ticker) sind Sache von A29/A31/A32, nicht von A30. A30 liefert nur die deskriptive "
        "Verteilungsbasis (KO-Anteil, Dauer in Kerzen/Kalender-Minuten, Überleben) für Ratio-"
        " und Sweep-Entscheidungen.")
    add("")

    # 6 Grenzen + Summenprobe
    add("## 6. Grenzen und Summenprobe")
    add("")
    add("- **OHLC statt Tick:** Der Bruchzeitpunkt innerhalb der Kerze ist unbekannt (AN2); "
        "Kerzenzählung ist davon unberührt, Minuten sind Obergrenzen. Was zuerst kam (High oder Low "
        "innerhalb der Kerze) entscheidet hier nicht – es gibt nur eine Richtung je Einstieg.")
    add("- **Reine Barriere ohne Spread/Gebühren/Zertifikatslogik:** Reale KO-Schwellen liegen mit "
        "Spread/Gebühren ungünstiger; die Abstände `1/Hebel` sind hier ausschließlich Preisdistanzen.")
    add("- **AN1–AN3:** `t` = Kerzenstart ist Annahme (`env.py` belegt nur Parsing/Ordnung); eine "
        "Abweichung verschöbe nur `elapsed_min` um einen Zeitrahmen. Kalender- statt Handelsminuten "
        "sind die primäre Lesart – Hilfsspalte `elapsed_trading_min` liegt je Einstieg bei.")
    add("- **Datenende-Zensur:** Späte Einstiege haben kurze Beobachtungszeit. KO-Median und "
        "Median-Überleben sind nur zusammen mit KO-Anteil bzw. zensiertem Anteil interpretierbar; "
        "die Kaplan-Meier-Kurve korrigiert die Zensur, extrapoliert aber nichts über das Datenende hinaus.")
    add("- **Überlappung:** Einstiege an jeder Kerze überlappen stark – Häufigkeiten sind deskriptiv, "
        "keine unabhängigen Stichproben mit Standardfehlern im üblichen Sinn.")
    add("- **Zeiträume je Zeitrahmen verschieden** (Abschnitt 1): Zeitrahmen-Vergleiche mischen "
        f"Regime/Zeitraum mit; Ticker-Auswahl ({fmt_int(n_tickers)} Werte) ist die des Datenbestands, "
        "keine Zufallsstichprobe der Börse.")
    add("")
    add(f"**Summenprobe (vom Generator ausgeführt):** `a30_per_entry.csv` wurde zeilenweise nur gezählt "
        f"({fmt_int(probe['total_rows'])} Zeilen = {fmt_int(probe['expected_total'])} Manifest-Bars × "
        f"{fmt_int(combos_per_bar)}) und je "
        f"Primärgruppe gegen `a30_summary_primary.csv` abgeglichen: {fmt_int(probe['groups_checked'])}/"
        f"{fmt_int(probe['groups_checked'])} Gruppen mit übereinstimmendem `n_einstiege`, `n_ko` und "
        "`n_censored`. Bei Abweichung bricht der Generator fail-closed ab, ohne Report zu schreiben.")
    add("")

    # 7 Reproduzierbarkeit
    add("## 7. Reproduzierbarkeit und Artefakte")
    add("")
    add("Vom Repo-Root (`/content/prepareTraining`) ausführen:")
    add("")
    add("```bash")
    add("PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \\")
    add("  -s rl_trader/experiments/20261212_a30_ko001/tests -p 'test_*.py' -v")
    add("python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py")
    add("python3 rl_trader/experiments/20261212_a30_ko001/make_a30_report.py")
    add("```")
    add("")
    add("`run_a30_ko.py` und `make_a30_report.py` schreiben relativ zu ihrem eigenen Verzeichnis "
        "(nicht zum Aufruf-CWD). Der Report enthält keine Wall-Clock/Absolutpfade und ist bei "
        "gleichen CSVs byte-identisch reproduzierbar (zweimaliger Lauf geprüft, s. Paket-Rückmeldung).")
    add("")
    add("**Artefakte dieses Pakets (P6):**")
    add("")
    add("- `make_a30_report.py` – dieser Generator (liest nur `results/` + `data_manifest.json`).")
    add("- `reports/a30_ko_report.md` – dieser Report.")
    if fig_files:
        for name in fig_files:
            add(f"- `reports/figs/{name}` – Grafik (PNG, {DPI} DPI).")
    else:
        add(f"- Grafiken **fehlen** (offener Punkt, s. Abschnitt 3): {', '.join(FIG_FILES)}.")
    add("")
    add("**Eingangs-Artefakte (P5, unverändert gelesen):**")
    add("")
    add(f"- `results/a30_per_entry.csv` ({fmt_int(probe['total_rows'])} Zeilen, nur gezählt/Summenprobe).")
    add(f"- `results/a30_summary_primary.csv` ({fmt_int(len(data['primary']))} Zeilen).")
    add(f"- `results/a30_summary_by_ticker.csv` ({fmt_int(len(data['by_ticker']))} Zeilen).")
    add(f"- `results/a30_summary_pooled_bars.csv` ({fmt_int(len(data['pooled']))} Zeilen).")
    add(f"- `results/a30_survival_primary.csv` ({fmt_int(len(data['survival']))} Zeilen).")
    add(f"- `results/a30_survival_by_ticker_horizons.csv` ({fmt_int(len(data['horizons']))} Zeilen).")
    add(f"- `data_manifest.json` ({fmt_int(n_files)} Dateien, Hashes/Zeiträume/Zähler).")
    add("")

    # 8 Anhang Manifest
    add("## 8. Anhang: Dateiliste aus dem Manifest (mit SHA-256)")
    add("")
    add("| Datei | Ticker | Zeitrahmen | Bars | Rohzeilen | Drops NaT | Drops Duplikat | Erster Zeitstempel | Letzter Zeitstempel | SHA-256 |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for f in manifest["files"]:
        add(f"| {f['filename']} | {f['ticker']} | {f['timeframe']} | {fmt_int(f['n_bars'])} | {fmt_int(f['rows_raw'])} | "
            f"{fmt_int(f['rows_dropped_nat'])} | {fmt_int(f['rows_dropped_duplicate_t'])} | "
            f"{f['first_timestamp']} | {f['last_timestamp']} | `{f['sha256']}` |")
    add("")
    return "\n".join(lines) + "\n"


def run_report(results_dir: Path = RESULTS_DIR,
               manifest_path: Path = MANIFEST_PATH,
               reports_dir: Path = REPORTS_DIR) -> dict:
    """Report + Grafiken aus vorhandenen CSVs erzeugen (keine Neumessung).

    Standardpfade sind relativ zum Skriptpfad; Tests übergeben
    Fixture-Verzeichnisse. Bei fehlgeschlagener Summenprobe wird
    nichts geschrieben (fail-closed).
    """
    results_dir = Path(results_dir)
    manifest_path = Path(manifest_path)
    reports_dir = Path(reports_dir)
    figs_dir = reports_dir / "figs"
    data = load_inputs(results_dir=results_dir, manifest_path=manifest_path)
    probe = summenprobe(
        data["primary"], data["manifest"], results_dir / PER_ENTRY_FILE
    )
    fig_files = make_figs(data, figs_dir=figs_dir)
    report = build_report(data, probe, fig_files)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "a30_ko_report.md"
    report_path.write_text(report, encoding="utf-8")
    return {"report_path": report_path, "fig_files": fig_files, "probe": probe}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="A30 P6: Report/Grafiken nur aus den P5-Ergebnis-CSVs + Manifest."
    )
    parser.add_argument("--results-dir", type=Path, default=None,
                        help="Standard: results/ relativ zum Skriptpfad (nur für Tests nötig)")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="Standard: data_manifest.json relativ zum Skriptpfad")
    parser.add_argument("--reports-dir", type=Path, default=None,
                        help="Standard: reports/ relativ zum Skriptpfad")
    args = parser.parse_args(argv)

    reports_dir = args.reports_dir if args.reports_dir is not None else REPORTS_DIR
    result = run_report(
        results_dir=args.results_dir if args.results_dir is not None else RESULTS_DIR,
        manifest_path=args.manifest if args.manifest is not None else MANIFEST_PATH,
        reports_dir=reports_dir,
    )
    probe = result["probe"]
    print(f"Report geschrieben: {result['report_path']}")
    if result["fig_files"]:
        for name in result["fig_files"]:
            print(f"Grafik geschrieben: {reports_dir / 'figs' / name} ({DPI} DPI)")
    else:
        print("WARNUNG: matplotlib nicht verfügbar – Grafiken fehlen (offener Punkt im Report).", file=sys.stderr)
    print(f"Summenprobe OK: {probe['total_rows']} Per-Entry-Zeilen, {probe['groups_checked']} Gruppen geprüft.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
