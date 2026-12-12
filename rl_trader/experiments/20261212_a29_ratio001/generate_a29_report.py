#!/usr/bin/env python3
"""generate_a29_report.py - A29-Pflicht-Reporting (Paket 7, F22/F14-Analogie).

Liest ausschließlich eingefrorene Eval-Artefakte (``eval_metrics.json`` sowie
CSV-/Report-Dateien daneben) und schreibt:

* ``reports/a29_report.md``            - Textbericht (deterministisch)
* ``reports/a29_comparison.png``       - 3 Panels, 300 DPI

Fehlende Pflichtartefakte führen zu einem als ``UNVOLLSTÄNDIG`` markierten
Bericht mit Fehlstellenliste und ``–``-Zellen — niemals zu erfundenen Zahlen
oder stillem Erfolg. Schreibzugriffe erfolgen nur auf die beiden
Ausgabepfade; alle Eingaben bleiben unverändert (read-only).

Panel 1: Netto-Equity $ über Zeit je Timeframe (Equity-Kurve aus
``equity_curves.json`` falls vorhanden, sonst aus ``trades_*_rl_agent.csv``
als kumuliertes Netto ab ``initial_cash`` je Serie — achse ist der
Serien-/Exit-Index, keine gemeinsame Kalenderzeit).
Panel 2: Netto-PnL $, Gebuehren $ und Gross $ je Ticker (gruppierte Balken).
Panel 3: Exit-Gruende (MID_EXIT/BE_STOP/KNOCK_OUT/END_OPEN) und
Hebelverteilung (Schein-Anteile, rechte Achse).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
from typing import Dict, List, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SPLITS = ("val", "test", "oot")
TIMEFRAMES = ("1Hour", "15Min", "5Min")
# Test-/Report-Beschriftung der Env-exit_reason-Werte (Paket 5, T29.63).
EXIT_LABELS = {
    "mid_target": "MID_EXIT",
    "be_stop": "BE_STOP",
    "knockout": "KNOCK_OUT",
    "eod": "END_OPEN",
}
EXIT_ORDER = ("MID_EXIT", "BE_STOP", "KNOCK_OUT", "END_OPEN")
PREFERRED_TICKERS = ("AAPL", "AMZN", "NVDA", "GOOG", "V", "MSFT")
DASH = "–"


def map_exit_reason(reason: str) -> str:
    """Env-``exit_reason`` → Report-Label (unbekannte Gründe groß geschrieben)."""
    return EXIT_LABELS.get(str(reason), str(reason).upper())


def format_fee_to_gross(value) -> str:
    """Fee/Gross lesbar: nicht-endliche Werte als ``n/a`` (nie als Zahlwort)."""
    if value is None:
        return "n/a"
    try:
        wert = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if wert != wert or wert in (float("inf"), float("-inf")):
        return "n/a"
    return f"{wert:.2f}"


def _fmt(value, digits: int = 0) -> str:
    if value is None:
        return DASH
    try:
        wert = float(value)
    except (TypeError, ValueError):
        return DASH
    if wert != wert or wert in (float("inf"), float("-inf")):
        return DASH
    return f"{wert:.{digits}f}"


def _ordered_tickers(tickers: Sequence[str]) -> List[str]:
    gesehen = [t for t in PREFERRED_TICKERS if t in tickers]
    rest = [t for t in sorted(tickers) if t not in gesehen]
    return gesehen + rest


def discover_eval_dirs(runs_root: Optional[str] = None,
                       eval_dirs: Optional[Sequence[str]] = None) -> List[str]:
    """Eval-Verzeichnisse unter ``runs_root`` (nur ``a29_*``) in stabiler Reihenfolge."""
    if eval_dirs:
        return [os.path.abspath(str(p)) for p in eval_dirs]
    root = os.path.abspath(str(runs_root)) if runs_root else os.path.join(HERE, "runs")
    gefunden = []
    for path in sorted(glob.glob(os.path.join(root, "a29_*", "eval"))):
        if os.path.isdir(path):
            gefunden.append(path)
    return gefunden


def _load_metrics(eval_dir: str, missing: List[str]) -> Optional[dict]:
    pfad = os.path.join(eval_dir, "eval_metrics.json")
    if not os.path.isfile(pfad):
        missing.append(pfad)
        return None
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def _required_files(metrics: Optional[dict], eval_dir: str) -> List[str]:
    """Pflichtdateien je Split; Rückgabe = erwartete, noch nicht geprüfte Pfade."""
    splits = list((metrics or {}).get("splits", {}).keys()) or list(SPLITS)
    pflicht = [os.path.join(eval_dir, "eval_report.md")]
    for split in splits:
        pflicht.append(os.path.join(eval_dir, f"by_ticker_{split}.csv"))
        pflicht.append(os.path.join(eval_dir, f"by_timeframe_{split}.csv"))
        pflicht.append(os.path.join(eval_dir, f"trades_{split}_rl_agent.csv"))
    return pflicht


def _equity_curves(eval_dir: str, metrics: Optional[dict],
                   initial_cash: float) -> Dict[str, List[float]]:
    """Kurven je Timeframe: ``equity_curves.json`` oder aus Trades kumuliert."""
    pfad = os.path.join(eval_dir, "equity_curves.json")
    if os.path.isfile(pfad):
        with open(pfad, encoding="utf-8") as f:
            roh = json.load(f)
        return {str(k): [float(v) for v in werte] for k, werte in roh.items()}
    # Fallback: kumuliertes Netto aus der OOT- (sonst ersten) Trades-Datei.
    splits = list((metrics or {}).get("splits", {}).keys())
    gewaehlt = next((s for s in ("oot", "test", "val") if s in splits), None)
    kurven: Dict[str, List[float]] = {}
    if not gewaehlt:
        return kurven
    trades_pfad = os.path.join(eval_dir, f"trades_{gewaehlt}_rl_agent.csv")
    if not os.path.isfile(trades_pfad):
        return kurven
    je_tf: Dict[str, List[tuple]] = {}
    with open(trades_pfad, newline="", encoding="utf-8") as f:
        for zeile in csv.DictReader(f):
            try:
                tf = str(zeile["timeframe"])
                idx = int(float(zeile["exit_idx"]))
                netto = float(zeile["net_pnl_usd"])
            except (KeyError, TypeError, ValueError):
                continue
            je_tf.setdefault(tf, []).append((idx, netto))
    for tf, eintraege in je_tf.items():
        eintraege.sort()
        kurve = [float(initial_cash)]
        for _, netto in eintraege:
            kurve.append(kurve[-1] + netto)
        kurven[tf] = kurve
    return kurven


def _agg(metrics: Optional[dict], split: str, art: str, schluessel: str = "") -> dict:
    """Aggregat ``rl_agent`` für Split/Art (``aggregate|by_ticker|by_timeframe``)."""
    if not metrics:
        return {}
    try:
        if art == "aggregate":
            return dict(metrics["splits"][split]["aggregate"].get("rl_agent", {}))
        return dict(metrics["splits"][split][art].get("rl_agent", {}).get(schluessel, {}))
    except (KeyError, TypeError, AttributeError):
        return {}


def _primary_split(metrics: Optional[dict]) -> Optional[str]:
    splits = list((metrics or {}).get("splits", {}).keys())
    for kandidat in ("oot", "test", "val"):
        if kandidat in splits:
            return kandidat
    return splits[0] if splits else None


def _mapped_exit_counts(agg: dict) -> Dict[str, int]:
    """Exit-Zähler auf die vier Report-Labels abgebildet (Summenprobe)."""
    roh = agg.get("exit_reason_counts", {}) if agg else {}
    gemappt: Dict[str, int] = {label: 0 for label in EXIT_ORDER}
    for grund, anzahl in roh.items():
        label = map_exit_reason(str(grund))
        if label in gemappt:
            gemappt[label] += int(anzahl)
    return gemappt


def _cert_shares(agg: dict, leverages: Sequence[float]) -> List[tuple]:
    """(Hebel, Anzahl, Anteil) aus ``cert_counts``/``cert_stats`` des Aggregats."""
    if not agg:
        return []
    counts = list(agg.get("cert_counts", []) or [])
    if not counts and agg.get("cert_stats"):
        counts = [0] * len(agg["cert_stats"])
        for cs in agg["cert_stats"]:
            counts[int(cs["cert_idx"])] = int(cs["trades"])
    gesamt = float(sum(int(c) for c in counts)) if counts else 0.0
    ergebnis = []
    for i, anzahl in enumerate(counts):
        lev = leverages[i] if i < len(leverages) else 0.0
        ergebnis.append((float(lev), int(anzahl),
                         (int(anzahl) / gesamt) if gesamt else 0.0))
    return ergebnis


def _tf_table(metrics: Optional[dict], split: str) -> List[str]:
    zeilen = [f"### Timeframe-Tabelle ({split})", "",
              "| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | "
              "gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | "
              "closed_trade_count | open_at_end_count |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by_tf = ((metrics or {}).get("splits", {}).get(split, {})
             .get("by_timeframe", {}).get("rl_agent", {}))
    for tf in TIMEFRAMES:
        if tf not in by_tf:
            continue
        a = by_tf[tf]
        zeilen.append(
            f"| {tf} | {_fmt(a.get('series_count'))} | {_fmt(a.get('trade_count'))} | "
            f"{_fmt(a.get('net_pnl_usd'))} | {_fmt(a.get('fees_usd'))} | "
            f"{_fmt(a.get('gross_pnl_usd'))} | {format_fee_to_gross(a.get('fee_to_gross'))} | "
            f"{_fmt(a.get('ko_count'))} | {_fmt(a.get('ko_rate'), 3)} | "
            f"{_fmt(a.get('avg_holding_bars'), 1)} | {_fmt(a.get('closed_trade_count'))} | "
            f"{_fmt(a.get('open_at_end_count'))} |")
    if not by_tf:
        zeilen.append(f"| {DASH} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} | "
                      f"{DASH} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
    return zeilen


def _ticker_table(metrics: Optional[dict], split: str,
                  tickers: Sequence[str], titel: str) -> List[str]:
    kopf = titel if titel.startswith("#") else f"### {titel}"
    zeilen = [kopf, "",
              "| ticker | series_count | trade_count | net_pnl_usd | fees_usd | "
              "gross_pnl_usd | fee_to_gross | win_rate | ko_count | "
              "closed_trade_count | open_at_end_count |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for ticker in tickers:
        a = _agg(metrics, split, "by_ticker", ticker)
        if not a:
            zeilen.append(f"| {ticker} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} | "
                          f"{DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
            continue
        zeilen.append(
            f"| {ticker} | {_fmt(a.get('series_count'))} | {_fmt(a.get('trade_count'))} | "
            f"{_fmt(a.get('net_pnl_usd'))} | {_fmt(a.get('fees_usd'))} | "
            f"{_fmt(a.get('gross_pnl_usd'))} | {format_fee_to_gross(a.get('fee_to_gross'))} | "
            f"{_fmt(a.get('win_rate'), 3)} | {_fmt(a.get('ko_count'))} | "
            f"{_fmt(a.get('closed_trade_count'))} | {_fmt(a.get('open_at_end_count'))} |")
    return zeilen


def _make_plot(kurven: Dict[str, List[float]], panel2: List[tuple],
               exit_counts: Dict[str, int], certs: List[tuple],
               png_pfad: str) -> List[str]:
    """3 Panels auf einer Figur (300 DPI); Rückgabe = Achsenbeschriftungen."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    labels: List[str] = []

    ax = axes[0]
    if kurven:
        for tf in TIMEFRAMES:
            if tf in kurven and len(kurven[tf]) > 1:
                werte = kurven[tf]
                ax.plot(range(len(werte)), werte, label=tf, lw=1.6)
                ax.plot(range(len(werte)), werte, lw=0.7, alpha=0.35)
        for tf in sorted(kurven):
            if tf not in TIMEFRAMES and len(kurven[tf]) > 1:
                werte = kurven[tf]
                ax.plot(range(len(werte)), werte, label=tf, lw=1.2)
    ax.set_title("Netto-Equity $ ueber Zeit (Serien-Index)")
    ax.set_xlabel("Serien-/Exit-Index (Bars)")
    ax.set_ylabel("Netto-Equity $")
    ax.grid(alpha=0.3)
    if kurven:
        ax.legend()
    else:
        ax.text(0.5, 0.5, "keine Daten", ha="center", va="center",
                transform=ax.transAxes)
    labels += [ax.get_xlabel(), ax.get_ylabel()]

    ax = axes[1]
    if panel2:
        namen = [p[0] for p in panel2]
        x = list(range(len(panel2)))
        breite = 0.27
        ax.bar([v - breite for v in x], [p[1] for p in panel2], breite, label="Netto-PnL $")
        ax.bar(x, [p[2] for p in panel2], breite, label="Fees $")
        ax.bar([v + breite for v in x], [p[3] for p in panel2], breite, label="Gross $")
        ax.set_xticks(x)
        ax.set_xticklabels(namen, rotation=30, ha="right", fontsize=8)
    ax.set_title("Netto-PnL $ und Gebuehrenlast je Ticker")
    ax.set_xlabel("Ticker")
    ax.set_ylabel("Betrag $")
    ax.grid(axis="y", alpha=0.3)
    if panel2:
        ax.legend(fontsize=8)
    labels += [ax.get_xlabel(), ax.get_ylabel()]

    ax = axes[2]
    counts = [exit_counts.get(label, 0) for label in EXIT_ORDER]
    ax.bar(list(range(len(EXIT_ORDER))), counts, color="#4c78a8", label="Exit-Gruende (Trades)")
    ax.set_xticks(list(range(len(EXIT_ORDER))))
    ax.set_xticklabels(EXIT_ORDER, rotation=20, ha="right", fontsize=8)
    ax.set_title("Exit-Gruende und Hebelverteilung")
    ax.set_xlabel("Exit-Grund / Schein")
    ax.set_ylabel("Trades (Anzahl)")
    ax.grid(axis="y", alpha=0.3)
    if certs:
        anteile = [c[2] * 100.0 for c in certs]
        namen = [f"{c[0]:.0f}x" for c in certs]
        ax2 = ax.twinx()
        ax2.plot(list(range(len(certs))), anteile, color="#e45756", marker="o",
                 label="Schein-Anteil %")
        ax2.set_ylabel("Schein-Anteil %")
        ax2.set_xticks(list(range(len(certs))))
        ax2.set_xticklabels(namen, fontsize=7)
        handles1, labels1 = ax.get_legend_handles_labels()
        handles2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(handles1 + handles2, labels1 + labels2, fontsize=8)
        labels.append(ax2.get_ylabel())
    else:
        ax.text(0.5, 0.5, "keine Daten", ha="center", va="center",
                transform=ax.transAxes)
    labels += [ax.get_xlabel(), ax.get_ylabel()]

    fig.tight_layout()
    os.makedirs(os.path.dirname(os.path.abspath(png_pfad)), exist_ok=True)
    fig.savefig(png_pfad, dpi=300)
    plt.close(fig)
    return labels


def generate_a29_report(runs_root: Optional[str] = None,
                        eval_dirs: Optional[Sequence[str]] = None,
                        out_md: Optional[str] = None,
                        out_png: Optional[str] = None,
                        initial_cash: float = 10000.0) -> dict:
    """Erzeugt ``a29_report.md`` + ``a29_comparison.png`` (read-only bzgl. Inputs).

    Es wird der erste gefundene A29-Eval-Ordner ausgewertet (deterministisch
    sortiert); liegen mehrere vor, stammen alle Zahlen aus dem ersten und die
    weiteren werden in der Fehlstellenliste als nicht ausgewertet vermerkt —
    der PM friert je Vergleich einen massgeblichen Lauf ein.
    """
    out_md = os.path.abspath(out_md or os.path.join(HERE, "reports", "a29_report.md"))
    out_png = os.path.abspath(out_png or os.path.join(HERE, "reports", "a29_comparison.png"))
    dirs = discover_eval_dirs(runs_root, eval_dirs)
    missing: List[str] = []
    metrics: Optional[dict] = None
    eval_dir: Optional[str] = None
    if not dirs:
        missing.append(os.path.join(str(runs_root or os.path.join(HERE, "runs")),
                                    "a29_*", "eval", "eval_metrics.json"))
    else:
        eval_dir = dirs[0]
        for extra in dirs[1:]:
            missing.append(f"{extra} (weiterer A29-Eval-Ordner, nicht ausgewertet)")
        metrics = _load_metrics(eval_dir, missing)
        for pfad in _required_files(metrics, eval_dir):
            if not os.path.isfile(pfad):
                missing.append(pfad)
    initial_cash = float((metrics or {}).get("initial_cash", initial_cash))
    kurven = (_equity_curves(eval_dir, metrics, initial_cash)
              if eval_dir else {})
    if eval_dir and not kurven:
        missing.append(os.path.join(eval_dir, "equity_curves.json / trades_*_rl_agent.csv (Panel 1)"))
    complete = not missing

    splits_vorhanden = [s for s in SPLITS if s in ((metrics or {}).get("splits", {}))]
    prim = _primary_split(metrics)
    prim_agg = _agg(metrics, prim, "aggregate") if prim else {}
    leverages = [float(v) for v in (metrics or {}).get("cert_leverages", (22.0, 30.0, 60.0, 80.0))]
    exit_counts = _mapped_exit_counts(prim_agg)
    certs = _cert_shares(prim_agg, leverages)

    # Panel-2-Daten: Ticker-Aggregate des primaeren Splits (deterministisch).
    panel2: List[tuple] = []
    if prim:
        by_ticker = ((metrics or {}).get("splits", {}).get(prim, {})
                     .get("by_ticker", {}).get("rl_agent", {}))
        for ticker in _ordered_tickers(list(by_ticker.keys())):
            a = by_ticker[ticker]
            panel2.append((ticker, float(a.get("net_pnl_usd", 0.0) or 0.0),
                           float(a.get("fees_usd", 0.0) or 0.0),
                           float(a.get("gross_pnl_usd", 0.0) or 0.0)))

    # --- Markdown (deterministisch, ohne Zeitstempel) ---------------------
    run_name = str((metrics or {}).get("run_name", DASH))
    linien: List[str] = ["# A29: Strategie- & Verhaeltnis-Optimierung — Reporting", ""]
    if complete:
        linien += ["Status: vollstaendig (alle Pflichtartefakte vorhanden).", ""]
    else:
        linien += ["Status: UNVOLLSTÄNDIG — fehlende Artefakte siehe Abschnitt "
                   "„Luecken“; fehlende Kennzahlen stehen als „–“ und wurden "
                   "nicht erfunden.", ""]
    linien += [f"- Ausgewerteter Lauf: `{run_name}`",
               f"- Eval-Ordner: `{eval_dir or DASH}`",
               f"- Splits: `{', '.join(splits_vorhanden) if splits_vorhanden else DASH}`",
               f"- OOT-Ticker (Checkpoint): `{', '.join((metrics or {}).get('oot_tickers', [])) or DASH}`",
               f"- Timeframes (Checkpoint): `{', '.join((metrics or {}).get('timeframes') or TIMEFRAMES)}`",
               ""]

    linien += ["## Ausgangslage", "",
               "Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, "
               "`--mid-mode v6 --mid-target-exit --mr-only`). Der A29-Eingriff "
               "haengt acht kausale Verhaeltniswerte an den State "
               "(KO-Puffer/ATR, Restweg zu Mitte in ATR und in Roundtrip-Gebuehren, "
               "SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, "
               "Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand. "
               "Datenquelle fuer `ml4t` ist `runs/eval_3ways/_data/ml4t_tol2/` "
               "mit 18/18 Feature-Spalten je Ticker und Timeframe; "
               "`prepared_data/` enthaelt nur 2/18 dieser Spalten und ist "
               "keine ml4t-Quelle. Zweiter OOT-Ticker neben AAPL ist AMZN "
               "(nur nach Datenverfuegbarkeit).",
               "Offene Luecke: die exakten Hauptlauf-Parameter des "
               "v6_mid_base-Laufs liegen in diesem Repo nicht mehr als Run vor "
               "und werden im Lauf-Manifest festgehalten statt geraten — "
               "siehe Abschnitt „Luecken“.", ""]

    linien += ["## Kernergebnisse", ""]
    bevorzugt = max(certs, key=lambda c: c[1]) if certs else None
    if prim_agg:
        linien += [
            f"- Bevorzugter Schein (meiste Trades): "
            f"{(f'{bevorzugt[0]:.0f}x mit {bevorzugt[1]} Trades' if bevorzugt else DASH)} "
            f"von {len(prim_agg.get('trades', [])) or prim_agg.get('trade_count', DASH)} Trades "
            f"in {prim_agg.get('series_count', DASH)} Serien (Split `{prim}`).",
            f"- Mittlere Haltedauer: {_fmt(prim_agg.get('avg_holding_bars'), 2)} Bars "
            f"(Ø Hold, Nenner: trade_count).",
            f"- Exit an der Mitte (MID_EXIT): {exit_counts['MID_EXIT']} Trades; "
            f"SMA-Cross-Exits: {_fmt((prim_agg.get('exit_reason_counts', {}) or {}).get('sma_cross', 0))} "
            f"(unter `mr_only` wird der SMA-Restweg nur als Merkmal gezeigt, "
            f"kein SMA-Exit ausgeloest).",
            f"- Trade-Frequenz: {_fmt(prim_agg.get('trade_count'))} Trades auf "
            f"{_fmt(prim_agg.get('series_count'))} Serien; "
            f"Win-Rate {_fmt(prim_agg.get('win_rate'), 3)}, "
            f"KO-Rate {_fmt(prim_agg.get('ko_rate'), 3)}.",
            f"- Schein-Verteilung: "
            f"{', '.join(f'{c[0]:.0f}x={c[1]}' for c in certs) if certs else DASH}.",
            ""]
    else:
        linien += [f"- Keine Kennzahlen vorhanden ({DASH}).", ""]

    linien += ["## Vergleich 1Hour vs. 15Min", ""]
    if splits_vorhanden:
        for split in splits_vorhanden:
            linien += _tf_table(metrics, split) + [""]
    else:
        linien += _tf_table(metrics, "") + [""]

    oot_split = "oot" if "oot" in splits_vorhanden else (prim or "")
    linien += _ticker_table(metrics, oot_split, ("AAPL", "AMZN"),
                            "## Out-of-Ticker (AAPL + AMZN)") + [""]
    test_split = "test" if "test" in splits_vorhanden else (prim or "")
    linien += _ticker_table(metrics, test_split, ("NVDA", "GOOG", "V"),
                            "## Einordnung NVDA/GOOG/V") + [""]
    # Closed/Open je Ticker (primaerer Split) mit den exakten Feldnamen.
    linien += ["### Closed/Open je Ticker (closed_trade_count / open_at_end_count)", "",
               "| ticker | series_count | closed_trade_count | open_at_end_count | trade_count |",
               "|---|---|---|---|---|"]
    by_ticker_prim = ((metrics or {}).get("splits", {}).get(prim, {})
                      .get("by_ticker", {}).get("rl_agent", {})) if prim else {}
    for ticker in _ordered_tickers(list(by_ticker_prim.keys())):
        a = by_ticker_prim[ticker]
        linien.append(f"| {ticker} | {_fmt(a.get('series_count'))} | "
                      f"{_fmt(a.get('closed_trade_count'))} | "
                      f"{_fmt(a.get('open_at_end_count'))} | {_fmt(a.get('trade_count'))} |")
    if not by_ticker_prim:
        linien.append(f"| {DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
    linien += ["", "Die Summe `closed_trade_count + open_at_end_count` ergibt je "
               "Ebene die `trade_count`; `open_at_end_count` zaehlt nur "
               "am Serienende offene Trades (exit_reason `eod`).", ""]

    linien += ["### Exit-Gruende (Mapping)", "",
               "| Report-Label | Trades |", "|---|---|"]
    for label in EXIT_ORDER:
        linien.append(f"| {label} | {exit_counts[label]} |")
    linien += ["", f"Gemappte Summe: {sum(exit_counts.values())} Trades "
               f"(Basis: `{prim}`-Aggregat, trade_count "
               f"{_fmt(prim_agg.get('trade_count'))}).", ""]

    linien += ["## Wirkung und Mechanik", "",
               "Verteilung ≠ Kausalität: Eine Verteilung der Scheine, "
               "Haltedauern oder Exit-Gruende aus diesem Bericht beweist "
               "keine Kausalitaet und keine Wirkung der Verhaeltniswerte. "
               "Jede Aussage braucht ihre Nenner — `series_count` (Serien) "
               "und `trade_count` (Trades) stehen in den Tabellen; Prozent- "
               "und Ratenwerte sind nur mit diesen Nennern lesbar. "
               "`mean_return` ist ein Mittel ueber Serien, kein kumulierter "
               "Return. Dass ein Schein haeufiger gewaehlt wird, kann an "
               "Signal, Restweg oder Gebuehrenschwelle liegen — der Bericht "
               "trennt diese Mechanismen nicht und erhebt keinen Anspruch "
               "auf Schein-Genauigkeit aus reinen Verteilungen.", ""]

    linien += ["## Luecken", ""]
    if missing:
        linien += ["Fehlende Pflichtartefakte / Hinweise:", ""]
        for pfad in missing:
            linien.append(f"- `{pfad}`")
        linien += [""]
    else:
        linien += ["Keine Fehlstellen: alle Pflichtartefakte vorhanden.", ""]
    linien += ["Bekannte Grenzen: Panel 1 nutzt den Serien-/Exit-Index je "
               "Timeframe getrennt (keine gemeinsame Kalenderzeit); "
               "Kandidaten-Auswahl (C0/C1) erfolgt nur ueber `val` nach dem "
               "im Manifest angegebenen Verfahren und wird hier nicht "
               "aus Test-/OOT-Werten abgeleitet.", ""]

    os.makedirs(os.path.dirname(out_md), exist_ok=True)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(linien) + "\n")

    achsen = _make_plot(kurven, panel2, exit_counts, certs, out_png)
    return {"complete": complete, "missing": missing, "eval_dir": eval_dir,
            "md": out_md, "png": out_png, "panel_count": 3,
            "axes_labels": achsen, "splits": splits_vorhanden,
            "run_name": run_name}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="A29-Reporting aus Eval-Artefakten erzeugen.")
    p.add_argument("--runs-root", default=os.path.join(HERE, "runs"),
                   help="Wurzel mit a29_*/eval-Verzeichnissen.")
    p.add_argument("--eval-dir", action="append", default=None,
                   help="Expliziter Eval-Ordner (mehrfach moeglich).")
    p.add_argument("--out-md", default=os.path.join(HERE, "reports", "a29_report.md"))
    p.add_argument("--out-png", default=os.path.join(HERE, "reports", "a29_comparison.png"))
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    ergebnis = generate_a29_report(runs_root=args.runs_root,
                                   eval_dirs=args.eval_dir,
                                   out_md=args.out_md, out_png=args.out_png)
    print(f"Bericht: {ergebnis['md']}")
    print(f"Grafik: {ergebnis['png']} (3 Panels, 300 DPI)")
    print(f"Vollstaendig: {ergebnis['complete']} | Fehlstellen: {len(ergebnis['missing'])}")
    return 0 if ergebnis["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
