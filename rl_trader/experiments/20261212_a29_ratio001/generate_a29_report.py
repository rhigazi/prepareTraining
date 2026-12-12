#!/usr/bin/env python3
"""generate_a29_report.py - A29-Pflicht-Reporting (Paket 7, F22/F14-Analogie).

Liest ausschließlich eingefrorene Eval-Artefakte (``eval_metrics.json`` sowie
CSV-/Report-Dateien daneben) aus **allen** gefundenen ``a29_*/eval``-Ordnern
und schreibt:

* ``reports/a29_report.md``            - Textbericht (deterministisch)
* ``reports/a29_comparison.png``       - 3 Panels, 300 DPI

Erwartete Splits sind fest ``val,test,oot`` (Review M4) — sie werden nicht
aus den Input-Daten abgeleitet. Fehlende Pflichtartefakte führen zu einem
als ``UNVOLLSTÄNDIG`` markierten Bericht mit Fehlstellenliste und ``–``-Zellen
— niemals zu erfundenen Zahlen oder stillem Erfolg. Schreibzugriffe erfolgen
nur auf die beiden Ausgabepfade; alle Eingaben bleiben unverändert (read-only).
Korrupte JSON-Dateien werden als Fehlstelle geführt statt mit Traceback
abzubrechen (G3).

Aggregationsregeln (Review K1–M3):

* Alle Eval-Ordner werden ausgewertet und je Split/Ticker/Timeframe
  konsolidiert; Zusatzordner sind keine Fehlstelle. Die Datenquelle je
  Timeframe wird im Bericht namentlich ausgewiesen.
* Panel 1: kumuliertes Netto **je Serie** (Ticker+TF, eigener Account) als
  Schritt-Kurven über dem ``exit_idx`` — keine verketteten Fremd-Accounts
  (``equity_curves.json`` des Altformats wird nur noch als Serienkurve mit
  Schlüssel ``Ticker/TF`` gelesen, da ``eval_rl.py`` sie nie schreibt).
* Panel 2: Netto-PnL $, Gebühren $ und Gross $ je **(Ticker, TF)**-Gruppe
  (Summierung aus ``per_series_<split>_rl_agent.csv``, sonst Trades-CSV).
* Panel 3: zwei getrennte Teilachsen — Exit-Balken (Trades) und
  Hebel-Anteile (%) — unbekannte Exit-Gründe landen in „SONSTIGE“ mit
  Fußnote im Panel und eigener Tabellenzeile.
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
EXPECTED_SPLITS = SPLITS
TIMEFRAMES = ("1Hour", "15Min", "5Min")
# Test-/Report-Beschriftung der Env-exit_reason-Werte (Paket 5, T29.63).
EXIT_LABELS = {
    "mid_target": "MID_EXIT",
    "be_stop": "BE_STOP",
    "knockout": "KNOCK_OUT",
    "eod": "END_OPEN",
}
EXIT_ORDER = ("MID_EXIT", "BE_STOP", "KNOCK_OUT", "END_OPEN")
OTHER_LABEL = "SONSTIGE"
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


def _int_or_none(value) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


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
    """Lädt ``eval_metrics.json``; korrupte Dateien werden Fehlstellen (G3)."""
    pfad = os.path.join(eval_dir, "eval_metrics.json")
    if not os.path.isfile(pfad):
        missing.append(pfad)
        return None
    try:
        with open(pfad, encoding="utf-8") as f:
            daten = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as fehler:
        missing.append(f"{pfad} (korrupt: {fehler})")
        return None
    if not isinstance(daten, dict):
        missing.append(f"{pfad} (korrupt: kein JSON-Objekt)")
        return None
    return daten


def _required_files(eval_dir: str) -> List[str]:
    """Pflichtdateien der fest erwarteten Splits val/test/oot (M4)."""
    pflicht = [os.path.join(eval_dir, "eval_report.md")]
    for split in EXPECTED_SPLITS:
        pflicht.append(os.path.join(eval_dir, f"by_ticker_{split}.csv"))
        pflicht.append(os.path.join(eval_dir, f"by_timeframe_{split}.csv"))
        pflicht.append(os.path.join(eval_dir, f"trades_{split}_rl_agent.csv"))
        pflicht.append(os.path.join(eval_dir, f"per_series_{split}_rl_agent.csv"))
    return pflicht


def _agg(metrics: Optional[dict], split: str, art: str, schluessel: str = "") -> dict:
    """Aggregat ``rl_agent`` für Split/Art (``aggregate|by_ticker|by_timeframe``)."""
    if not metrics or not split:
        return {}
    try:
        if art == "aggregate":
            return dict(metrics["splits"][split]["aggregate"].get("rl_agent", {}))
        return dict(metrics["splits"][split][art].get("rl_agent", {}).get(schluessel, {}))
    except (KeyError, TypeError, AttributeError):
        return {}


def _combine_aggs(aggs: Sequence[dict]) -> dict:
    """Mehrere ``rl_agent``-Aggregate konsolidieren (Summen + gewichtete Mittel)."""
    vorhanden = [dict(a) for a in aggs if a]
    if not vorhanden:
        return {}

    def _summe(key: str, als_float: bool = False):
        if not any(key in a for a in vorhanden):
            return None
        werte = [a.get(key) or 0 for a in vorhanden]
        return float(sum(werte)) if als_float else int(sum(int(v) for v in werte))

    def _gewichtet(key: str, gewicht_key: str):
        num = 0.0
        den = 0.0
        for a in vorhanden:
            if a.get(key) is None:
                continue
            w = float(a.get(gewicht_key) or 0)
            num += float(a[key]) * w
            den += w
        return (num / den) if den else None

    ergebnis: Dict[str, object] = {
        "series_count": _summe("series_count"),
        "trade_count": _summe("trade_count"),
        "fees_usd": _summe("fees_usd", True),
        "gross_pnl_usd": _summe("gross_pnl_usd", True),
        "net_pnl_usd": _summe("net_pnl_usd", True),
        "ko_count": _summe("ko_count"),
        "be_stop_count": _summe("be_stop_count"),
        "be_armed_count": _summe("be_armed_count"),
        "mid_exit_count": _summe("mid_exit_count"),
        "closed_trade_count": _summe("closed_trade_count"),
        "open_at_end_count": _summe("open_at_end_count"),
        "close_count": _summe("close_count"),
        "eod_count": _summe("eod_count"),
        "mean_return": _gewichtet("mean_return", "series_count"),
        "mean_max_drawdown": _gewichtet("mean_max_drawdown", "series_count"),
        "mean_sharpe": _gewichtet("mean_sharpe", "series_count"),
        "win_rate": _gewichtet("win_rate", "trade_count"),
        "avg_holding_bars": _gewichtet("avg_holding_bars", "trade_count"),
        "worst_max_drawdown": (max(a["worst_max_drawdown"] for a in vorhanden
                                   if a.get("worst_max_drawdown") is not None)
                               if any(a.get("worst_max_drawdown") is not None
                                      for a in vorhanden) else None),
    }
    trades = int(ergebnis["trade_count"] or 0)
    fees = float(ergebnis["fees_usd"] or 0.0)
    gross = float(ergebnis["gross_pnl_usd"] or 0.0)
    ergebnis["fee_to_gross"] = (fees / abs(gross)) if abs(gross) > 1e-9 else (
        0.0 if fees == 0 else float("inf"))
    ergebnis["ko_rate"] = (int(ergebnis["ko_count"] or 0) / trades) if trades else 0.0
    ergebnis["avg_trade_usd"] = (float(ergebnis["net_pnl_usd"] or 0.0) / trades) if trades else 0.0

    exit_counts: Dict[str, int] = {}
    for a in vorhanden:
        for grund, anzahl in (a.get("exit_reason_counts") or {}).items():
            exit_counts[str(grund)] = exit_counts.get(str(grund), 0) + int(anzahl)
    ergebnis["exit_reason_counts"] = exit_counts
    if ergebnis["mid_exit_count"] is None and exit_counts:
        ergebnis["mid_exit_count"] = exit_counts.get("mid_target", 0)

    # Schein-Verteilung: cert_counts elementweise, cert_stats aus Rohsummen.
    alle_counts: List[List[int]] = []
    for a in vorhanden:
        counts = [int(c) for c in (a.get("cert_counts") or [])]
        alle_counts.append(counts)
    breite = max((len(c) for c in alle_counts), default=0)
    if breite:
        ergebnis["cert_counts"] = [
            sum(c[i] if i < len(c) else 0 for c in alle_counts) for i in range(breite)]
    cert_map: Dict[int, dict] = {}
    for a in vorhanden:
        for cs in a.get("cert_stats") or []:
            key = int(cs.get("cert_idx", 0))
            agg = cert_map.setdefault(key, {
                "cert_idx": key, "leverage": float(cs.get("leverage", 0.0)),
                "trades": 0, "wins": 0, "kos": 0, "net_sum": 0.0,
                "hold_sum": 0.0, "fees_usd": 0.0})
            n = int(cs.get("trades", 0))
            agg["trades"] += n
            agg["wins"] += int(cs.get("wins", 0))
            agg["kos"] += int(cs.get("kos", 0))
            agg["net_sum"] += float(cs.get("avg_net_usd", 0.0) or 0.0) * n
            agg["hold_sum"] += float(cs.get("avg_holding_bars", 0.0) or 0.0) * n
            agg["fees_usd"] += float(cs.get("fees_usd", 0.0) or 0.0)
    cert_stats = []
    for key in sorted(cert_map):
        agg = cert_map[key]
        n = agg["trades"]
        cert_stats.append({
            "cert_idx": key, "leverage": agg["leverage"], "trades": n,
            "wins": agg["wins"], "kos": agg["kos"],
            "win_rate": (agg["wins"] / n) if n else 0.0,
            "avg_net_usd": (agg["net_sum"] / n) if n else 0.0,
            "avg_holding_bars": (agg["hold_sum"] / n) if n else 0.0,
            "fees_usd": agg["fees_usd"],
            "share": (n / trades) if trades else 0.0,
        })
    if cert_stats:
        ergebnis["cert_stats"] = cert_stats
    return ergebnis


def _combined_aggs(runs_data: Sequence[dict], split: str, art: str,
                   schluessel: str = "") -> dict:
    """Konsolidiertes Aggregat über alle Läufe für Split/Art/Schlüssel."""
    return _combine_aggs([
        _agg(run.get("metrics"), split, art, schluessel) for run in runs_data])


def _primary_split(runs_data: Sequence[dict]) -> Optional[str]:
    """Primärer Split für Kennzahlen/Panel-Daten: oot > test > val (über alle Läufe)."""
    vorhanden = set()
    for run in runs_data:
        vorhanden.update(((run.get("metrics") or {}).get("splits", {}) or {}).keys())
    for kandidat in ("oot", "test", "val"):
        if kandidat in vorhanden:
            return kandidat
    return None


def _other_exit_reasons(agg: dict) -> Dict[str, int]:
    """Unbekannte Exit-Gründe (nicht in der Label-Abbildung) mit Zählern."""
    roh = (agg or {}).get("exit_reason_counts") or {}
    return {str(grund): int(anzahl) for grund, anzahl in roh.items()
            if str(grund) not in EXIT_LABELS}


def _mapped_exit_counts(agg: dict) -> Dict[str, int]:
    """Exit-Zähler auf Report-Labels abgebildet; unbekannte Gründe als SONSTIGE.

    Ohne Primär-Aggregat (oder ohne ``exit_reason_counts``) ist das Ergebnis
    leer — die Anzeige nutzt dann „–“ statt erfundener Nullen (M5).
    """
    if not agg or agg.get("exit_reason_counts") is None:
        return {}
    roh = agg.get("exit_reason_counts") or {}
    gemappt: Dict[str, int] = {label: 0 for label in EXIT_ORDER}
    sonstige = 0
    for grund, anzahl in roh.items():
        label = EXIT_LABELS.get(str(grund))
        if label is not None:
            gemappt[label] += int(anzahl)
        else:
            sonstige += int(anzahl)
    if sonstige:
        gemappt[OTHER_LABEL] = sonstige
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


def _series_curves(runs_data: Sequence[dict], prim_split: Optional[str],
                   missing: Optional[List[str]] = None) -> Dict[str, dict]:
    """Kumuliertes Netto je Serie (Ticker/TF) aus der primären Trades-Datei.

    Jede Serie ist ein eigener Account: Kurven starten bei (0, 0) und
    kumulieren nur die Netto-PnL dieser Serie in exit_idx-Reihenfolge (K2).
    ``equity_curves.json`` (Altformat, von ``eval_rl.py`` nie geschrieben)
    wird nur noch gelesen, wenn der Primär-Trades-Fallback keine Daten hat;
    Schlüssel ``Ticker/TF`` bezeichnen dann die Serie.
    """
    kurven: Dict[str, dict] = {}
    if not prim_split:
        return kurven
    for run in runs_data:
        eval_dir = run["eval_dir"]
        metrics = run.get("metrics") or {}
        initial_cash = float(metrics.get("initial_cash", 10000.0) or 10000.0)
        label_run = str(metrics.get("run_name") or os.path.basename(
            os.path.dirname(eval_dir)))
        trades_pfad = os.path.join(eval_dir, f"trades_{prim_split}_rl_agent.csv")
        je_serie: Dict[tuple, List[tuple]] = {}
        if os.path.isfile(trades_pfad):
            with open(trades_pfad, newline="", encoding="utf-8") as f:
                for zeile in csv.DictReader(f):
                    try:
                        ticker = str(zeile["ticker"])
                        tf = str(zeile["timeframe"])
                        idx = int(float(zeile["exit_idx"]))
                        netto = float(zeile["net_pnl_usd"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    je_serie.setdefault((ticker, tf), []).append((idx, netto))
        if je_serie:
            for (ticker, tf), eintraege in sorted(je_serie.items()):
                eintraege.sort()
                punkte = [(0, 0.0)]
                kum = 0.0
                for idx, netto in eintraege:
                    kum += netto
                    punkte.append((idx, kum))
                label = f"{ticker}/{tf}"
                if label in kurven:
                    label = f"{ticker}/{tf} ({label_run})"
                kurven[label] = {"ticker": ticker, "timeframe": tf,
                                 "points": punkte, "final": kum, "run": label_run}
            continue
        # Altformat-Fallback je Lauf.
        pfad = os.path.join(eval_dir, "equity_curves.json")
        if os.path.isfile(pfad):
            try:
                with open(pfad, encoding="utf-8") as f:
                    roh = json.load(f)
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as fehler:
                if missing is not None:
                    missing.append(f"{pfad} (korrupt: {fehler})")
                continue
            if isinstance(roh, dict):
                for schluessel in sorted(roh):
                    werte = [float(v) for v in roh[schluessel]]
                    if "/" in str(schluessel):
                        ticker, tf = str(schluessel).split("/", 1)
                    else:
                        ticker, tf = "", str(schluessel)
                    label = f"{ticker}/{tf}" if ticker else str(schluessel)
                    if label in kurven:
                        label = f"{label} ({label_run})"
                    punkte = [(0, 0.0)] + [(i + 1, v - initial_cash)
                                            for i, v in enumerate(werte)]
                    kurven[label] = {"ticker": ticker, "timeframe": tf,
                                     "points": punkte,
                                     "final": punkte[-1][1] if punkte else 0.0,
                                     "run": label_run}
    return kurven


def _panel2_groups(runs_data: Sequence[dict],
                   prim_split: Optional[str]) -> List[dict]:
    """Panel-2-Gruppen je (Ticker, TF) aus per_series (sonst Trades), konsolidiert."""
    gruppen: Dict[tuple, Dict[str, float]] = {}
    if not prim_split:
        return []
    for run in runs_data:
        eval_dir = run["eval_dir"]
        pfad = os.path.join(eval_dir, f"per_series_{prim_split}_rl_agent.csv")
        felder = ("net_pnl_usd", "fees_usd", "gross_pnl_usd")
        if os.path.isfile(pfad):
            quelle = pfad
        else:
            quelle = os.path.join(eval_dir, f"trades_{prim_split}_rl_agent.csv")
        if not os.path.isfile(quelle):
            continue
        with open(quelle, newline="", encoding="utf-8") as f:
            for zeile in csv.DictReader(f):
                try:
                    ticker = str(zeile["ticker"])
                    tf = str(zeile["timeframe"])
                    werte = {feld: float(zeile.get(feld) or 0.0) for feld in felder}
                except (KeyError, TypeError, ValueError):
                    continue
                eintrag = gruppen.setdefault(
                    (ticker, tf), {"net": 0.0, "fees": 0.0, "gross": 0.0})
                eintrag["net"] += werte["net_pnl_usd"]
                eintrag["fees"] += werte["fees_usd"]
                eintrag["gross"] += werte["gross_pnl_usd"]

    def _sort_key(item):
        ticker, tf = item[0]
        tf_rank = TIMEFRAMES.index(tf) if tf in TIMEFRAMES else len(TIMEFRAMES)
        ticker_rank = (PREFERRED_TICKERS.index(ticker)
                       if ticker in PREFERRED_TICKERS else len(PREFERRED_TICKERS))
        return (tf_rank, ticker_rank, ticker, tf)

    ergebnis = []
    for (ticker, tf), werte in sorted(gruppen.items(), key=_sort_key):
        ergebnis.append({"label": f"{ticker}/{tf}", "ticker": ticker, "timeframe": tf,
                         "net": werte["net"], "fees": werte["fees"],
                         "gross": werte["gross"]})
    return ergebnis


def _tf_table(by_tf: Dict[str, dict], split: str) -> List[str]:
    zeilen = [f"### Timeframe-Tabelle ({split})", "",
              "| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | "
              "gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | "
              "closed_trade_count | open_at_end_count |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    zeige = ["1Hour", "15Min"] + [tf for tf in TIMEFRAMES[2:] if tf in by_tf]
    for tf in zeige:
        a = by_tf.get(tf) or {}
        if not a:
            zeilen.append(f"| {tf} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} | "
                          f"{DASH} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
            continue
        zeilen.append(
            f"| {tf} | {_fmt(a.get('series_count'))} | {_fmt(a.get('trade_count'))} | "
            f"{_fmt(a.get('net_pnl_usd'))} | {_fmt(a.get('fees_usd'))} | "
            f"{_fmt(a.get('gross_pnl_usd'))} | {format_fee_to_gross(a.get('fee_to_gross'))} | "
            f"{_fmt(a.get('ko_count'))} | {_fmt(a.get('ko_rate'), 3)} | "
            f"{_fmt(a.get('avg_holding_bars'), 1)} | {_fmt(a.get('closed_trade_count'))} | "
            f"{_fmt(a.get('open_at_end_count'))} |")
    return zeilen


def _ticker_table(by_ticker: Dict[str, dict], tickers: Sequence[str],
                  titel: str) -> List[str]:
    kopf = titel if titel.startswith("#") else f"### {titel}"
    zeilen = [kopf, "",
              "| ticker | series_count | trade_count | net_pnl_usd | fees_usd | "
              "gross_pnl_usd | fee_to_gross | win_rate | ko_count | "
              "closed_trade_count | open_at_end_count |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for ticker in tickers:
        a = by_ticker.get(ticker) or {}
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


def _make_plot(serien_kurven: Dict[str, dict], panel2: List[dict],
               exit_counts: Dict[str, int], exit_other: Dict[str, int],
               certs: List[tuple], png_pfad: str) -> List[str]:
    """3 Panels (300 DPI); Panel 3 als zwei Teilachsen. Rückgabe: Achsenlabels."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(16, 4.5))
    raster = fig.add_gridspec(1, 4, width_ratios=[1.25, 1.25, 0.95, 0.95])
    ax1 = fig.add_subplot(raster[0, 0])
    ax2 = fig.add_subplot(raster[0, 1])
    ax3 = fig.add_subplot(raster[0, 2])
    ax4 = fig.add_subplot(raster[0, 3])
    labels: List[str] = []

    # Panel 1: kumuliertes Netto je Serie (eigene Accounts, Schritt-Kurven).
    for label in sorted(serien_kurven):
        punkte = serien_kurven[label].get("points") or []
        if len(punkte) > 1:
            xs = [p[0] for p in punkte]
            ys = [p[1] for p in punkte]
            ax1.step(xs, ys, where="post", label=label, lw=1.1)
    ax1.axhline(0.0, color="black", lw=0.8)
    ax1.set_title("Panel 1: kumuliertes Netto je Serie", fontsize=10)
    ax1.set_xlabel("exit_idx je Serie (Bars)")
    ax1.set_ylabel("kumuliertes Netto je Serie $")
    ax1.grid(alpha=0.3)
    if serien_kurven:
        ax1.legend(fontsize=6, loc="best")
    else:
        ax1.text(0.5, 0.5, "keine Daten", ha="center", va="center",
                 transform=ax1.transAxes)
    labels += [ax1.get_xlabel(), ax1.get_ylabel()]

    # Panel 2: je (Ticker, TF)-Gruppe.
    if panel2:
        namen = [eintrag["label"] for eintrag in panel2]
        x = list(range(len(panel2)))
        breite = 0.27
        ax2.bar([v - breite for v in x], [e["net"] for e in panel2], breite, label="Netto-PnL $")
        ax2.bar(x, [e["fees"] for e in panel2], breite, label="Gebühren $")
        ax2.bar([v + breite for v in x], [e["gross"] for e in panel2], breite, label="Gross $")
        ax2.set_xticks(x)
        ax2.set_xticklabels(namen, rotation=30, ha="right", fontsize=8)
        ax2.legend(fontsize=8)
    ax2.set_title("Panel 2: Netto-PnL $ und Gebührenlast je Ticker/Timeframe", fontsize=10)
    ax2.set_xlabel("Ticker/Timeframe")
    ax2.set_ylabel("Betrag $")
    ax2.grid(axis="y", alpha=0.3)
    labels += [ax2.get_xlabel(), ax2.get_ylabel()]

    # Panel 3a: Exit-Gründe (eigene Achse, eigene Beschriftung).
    kategorien = list(EXIT_ORDER)
    if exit_counts.get(OTHER_LABEL):
        kategorien.append(OTHER_LABEL)
    ax3.bar(list(range(len(kategorien))),
            [exit_counts.get(label, 0) for label in kategorien],
            color="#4c78a8", label="Exit-Gründe (Trades)")
    ax3.set_xticks(list(range(len(kategorien))))
    ax3.set_xticklabels(kategorien, rotation=20, ha="right", fontsize=8)
    ax3.set_title("Panel 3a: Exit-Gründe", fontsize=10)
    ax3.set_xlabel("Exit-Grund")
    ax3.set_ylabel("Trades (Anzahl)")
    ax3.grid(axis="y", alpha=0.3)
    if exit_other:
        fussnote = "Sonstige: " + ", ".join(
            f"{grund}={anzahl}" for grund, anzahl in sorted(exit_other.items()))
        ax3.text(0.0, -0.32, fussnote, transform=ax3.transAxes, fontsize=7)
    labels += [ax3.get_xlabel(), ax3.get_ylabel()]

    # Panel 3b: Hebelverteilung (eigene Achse, eigene Beschriftung).
    if certs:
        ax4.bar(list(range(len(certs))), [c[2] * 100.0 for c in certs],
                color="#e45756", label="Schein-Anteil %")
        ax4.set_xticks(list(range(len(certs))))
        ax4.set_xticklabels([f"{c[0]:.0f}x" for c in certs], fontsize=8)
    else:
        ax4.text(0.5, 0.5, "keine Daten", ha="center", va="center",
                 transform=ax4.transAxes)
    ax4.set_title("Panel 3b: Hebelverteilung", fontsize=10)
    ax4.set_xlabel("Schein (Hebel)")
    ax4.set_ylabel("Schein-Anteil %")
    ax4.grid(axis="y", alpha=0.3)
    labels += [ax4.get_xlabel(), ax4.get_ylabel()]

    fig.tight_layout()
    os.makedirs(os.path.dirname(os.path.abspath(png_pfad)), exist_ok=True)
    fig.savefig(png_pfad, dpi=300)
    plt.close(fig)
    return labels


def _run_timeframes(metrics: Optional[dict]) -> List[str]:
    """Timeframes eines Laufs: Checkpoint-Angabe, sonst Union der by_timeframe-Schlüssel."""
    if not metrics:
        return []
    tfs = metrics.get("timeframes")
    if isinstance(tfs, (list, tuple)) and tfs:
        return [str(tf) for tf in tfs]
    gefunden: set = set()
    for split_block in (metrics.get("splits") or {}).values():
        gefunden.update(((split_block or {}).get("by_timeframe", {})
                         .get("rl_agent", {}) or {}).keys())
    return [tf for tf in TIMEFRAMES if tf in gefunden] + sorted(gefunden - set(TIMEFRAMES))


def generate_a29_report(runs_root: Optional[str] = None,
                        eval_dirs: Optional[Sequence[str]] = None,
                        out_md: Optional[str] = None,
                        out_png: Optional[str] = None,
                        initial_cash: float = 10000.0) -> dict:
    """Erzeugt ``a29_report.md`` + ``a29_comparison.png`` (read-only bzgl. Inputs).

    Alle gefundenen ``a29_*/eval``-Ordner werden konsolidiert ausgewertet
    (K1); Pflicht ist je Ordner das vollständige Set der Splits
    ``val,test,oot`` samt aller Pflichtdateien (M4). Zusatzordner sind
    Datenquellen, keine Fehlstellen.
    """
    out_md = os.path.abspath(out_md or os.path.join(HERE, "reports", "a29_report.md"))
    out_png = os.path.abspath(out_png or os.path.join(HERE, "reports", "a29_comparison.png"))
    dirs = discover_eval_dirs(runs_root, eval_dirs)
    missing: List[str] = []
    not_evaluated: List[str] = []
    runs_data: List[dict] = []

    if not dirs:
        wurzel = str(runs_root or os.path.join(HERE, "runs"))
        missing.append(os.path.join(wurzel, "a29_*", "eval", "eval_metrics.json"))
    for eval_dir in dirs:
        metrics = _load_metrics(eval_dir, missing)
        for pfad in _required_files(eval_dir):
            if not os.path.isfile(pfad):
                missing.append(pfad)
        if metrics is not None:
            splits_drinn = (metrics.get("splits") or {}).keys()
            for split in EXPECTED_SPLITS:
                if split not in splits_drinn:
                    missing.append(
                        f"{eval_dir}: split '{split}' fehlt in eval_metrics.json")
            for tf in _run_timeframes(metrics):
                if tf not in TIMEFRAMES:
                    not_evaluated.append(
                        f"{eval_dir}: Timeframe '{tf}' wird nicht gesondert "
                        "in den Vergleichstabellen ausgewiesen")
        runs_data.append({"eval_dir": eval_dir, "metrics": metrics})

    prim = _primary_split(runs_data)
    prim_agg = _combined_aggs(runs_data, prim, "aggregate") if prim else {}
    leverages: List[float] = []
    for run in runs_data:
        kand = (run.get("metrics") or {}).get("cert_leverages")
        if kand:
            leverages = [float(v) for v in kand]
            break
    if not leverages:
        leverages = [22.0, 30.0, 60.0, 80.0]
    exit_counts = _mapped_exit_counts(prim_agg)
    exit_other = _other_exit_reasons(prim_agg)
    certs = _cert_shares(prim_agg, leverages)
    serien_kurven = _series_curves(runs_data, prim, missing)
    if dirs and prim and not serien_kurven:
        missing.append(os.path.join(
            str(runs_data[0]["eval_dir"]), f"trades_{prim}_rl_agent.csv (Panel 1)"))
    panel2 = _panel2_groups(runs_data, prim)
    complete = not missing

    splits_vorhanden: List[str] = []
    for split in EXPECTED_SPLITS:
        if any(split in (((run.get("metrics") or {}).get("splits") or {}).keys())
               for run in runs_data):
            splits_vorhanden.append(split)
    run_names = [str((run.get("metrics") or {}).get("run_name")
                     or os.path.basename(os.path.dirname(run["eval_dir"])))
                 for run in runs_data]
    tf_quellen: Dict[str, List[str]] = {
        tf: [name for run, name in zip(runs_data, run_names)
             if tf in _run_timeframes(run.get("metrics"))]
        for tf in TIMEFRAMES}

    # --- Markdown (deterministisch, ohne Zeitstempel) ---------------------
    linien: List[str] = ["# A29: Strategie- & Verhältnis-Optimierung — Reporting", ""]
    if complete:
        linien += ["Status: vollständig (alle Pflichtartefakte vorhanden).", ""]
    else:
        linien += ["Status: UNVOLLSTÄNDIG — fehlende Artefakte siehe Abschnitt "
                   "„Lücken“; fehlende Kennzahlen stehen als „–“ und wurden "
                   "nicht erfunden.", ""]
    linien += [f"- Ausgewertete Läufe: `{', '.join(run_names) if run_names else DASH}`",
               f"- Eval-Ordner: `{', '.join(dirs) if dirs else DASH}`",
               f"- Erwartete Splits: `{', '.join(EXPECTED_SPLITS)}`",
               f"- Vorhandene Splits: `{', '.join(splits_vorhanden) if splits_vorhanden else DASH}`",
               f"- OOT-Ticker (Checkpoint): `{', '.join((runs_data[0].get('metrics') or {}).get('oot_tickers', [])) if runs_data else DASH}`",
               ""]

    linien += ["## Datenquellen je Timeframe", "",
               "| timeframe | Läufe (Datenquellen) |", "|---|---|"]
    for tf in TIMEFRAMES:
        quellen = tf_quellen.get(tf) or []
        linien.append(f"| {tf} | {', '.join(quellen) if quellen else DASH} |")
    linien += ["", "Jeder Timeframe wird aus den dort genannten Läufen "
               "konsolidiert (1Hour und 15Min getrennt, keine Vermischung).", ""]

    linien += ["## Ausgangslage", "",
               "Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, "
               "`--mid-mode v6 --mid-target-exit --mr-only`). Der A29-Eingriff "
               "hängt acht kausale Verhältniswerte an den State "
               "(KO-Puffer/ATR, Restweg zur Mitte in ATR und in Roundtrip-Gebühren, "
               "SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, "
               "Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand. "
               "Datenquelle für `ml4t` ist `runs/eval_3ways/_data/ml4t_tol2/` "
               "mit 18/18 Feature-Spalten je Ticker und Timeframe; "
               "`prepared_data/` enthält nur 2/18 dieser Spalten und ist "
               "keine ml4t-Quelle. Zweiter OOT-Ticker neben AAPL ist AMZN "
               "(nur nach Datenverfügbarkeit).",
               "Offene Lücke: die exakten Hauptlauf-Parameter des "
               "v6_mid_base-Laufs liegen in diesem Repo nicht mehr als Run vor "
               "und werden im Lauf-Manifest festgehalten statt geraten — "
               "siehe Abschnitt „Lücken“.", ""]

    linien += ["## Kernergebnisse", ""]
    bevorzugt = max(certs, key=lambda c: c[1]) if certs else None
    if prim_agg:
        linien += [
            f"- Bevorzugter Schein (meiste Trades): "
            f"{(f'{bevorzugt[0]:.0f}x mit {bevorzugt[1]} Trades' if bevorzugt else DASH)} "
            f"von {_fmt(prim_agg.get('trade_count'))} Trades "
            f"in {_fmt(prim_agg.get('series_count'))} Serien (Split `{prim}`).",
            f"- Mittlere Haltedauer: {_fmt(prim_agg.get('avg_holding_bars'), 2)} Bars "
            f"(Ø Hold, Nenner: trade_count).",
            f"- Exit an der Mitte (MID_EXIT): "
            f"{_fmt(exit_counts.get('MID_EXIT')) if exit_counts else DASH} Trades; "
            f"SMA-Cross-Exits: {_fmt((prim_agg.get('exit_reason_counts', {}) or {}).get('sma_cross', 0))} "
            f"(unter `mr_only` wird der SMA-Restweg nur als Merkmal gezeigt, "
            f"kein SMA-Exit ausgelöst).",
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
    for split in EXPECTED_SPLITS:
        by_tf_konsolidiert = {
            tf: _combined_aggs(runs_data, split, "by_timeframe", tf)
            for tf in TIMEFRAMES}
        linien += _tf_table(by_tf_konsolidiert, split) + [""]

    by_ticker_oot = {
        ticker: _combined_aggs(runs_data, "oot", "by_ticker", ticker)
        for ticker in ("AAPL", "AMZN")}
    linien += _ticker_table(by_ticker_oot, ("AAPL", "AMZN"),
                            "## Out-of-Ticker (AAPL + AMZN)") + [""]
    by_ticker_test = {
        ticker: _combined_aggs(runs_data, "test", "by_ticker", ticker)
        for ticker in ("NVDA", "GOOG", "V")}
    linien += _ticker_table(by_ticker_test, ("NVDA", "GOOG", "V"),
                            "## Einordnung NVDA/GOOG/V") + [""]

    # Closed/Open je Ticker (primärer Split, konsolidiert) mit exakten Feldnamen.
    linien += ["### Closed/Open je Ticker (closed_trade_count / open_at_end_count)", "",
               "| ticker | series_count | closed_trade_count | open_at_end_count | trade_count |",
               "|---|---|---|---|---|"]
    by_ticker_prim: Dict[str, dict] = {}
    if prim:
        alle_ticker: set = set()
        for run in runs_data:
            alle_ticker.update(((((run.get("metrics") or {}).get("splits") or {})
                                  .get(prim, {}) or {}).get("by_ticker", {})
                                .get("rl_agent", {}) or {}).keys())
        by_ticker_prim = {
            ticker: _combined_aggs(runs_data, prim, "by_ticker", ticker)
            for ticker in _ordered_tickers(sorted(alle_ticker))}
    for ticker in _ordered_tickers(list(by_ticker_prim.keys())):
        a = by_ticker_prim[ticker]
        linien.append(f"| {ticker} | {_fmt(a.get('series_count'))} | "
                      f"{_fmt(a.get('closed_trade_count'))} | "
                      f"{_fmt(a.get('open_at_end_count'))} | {_fmt(a.get('trade_count'))} |")
    if not by_ticker_prim:
        linien.append(f"| {DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
    linien += ["", "Die Summe `closed_trade_count + open_at_end_count` ergibt je "
               "Ebene die `trade_count`; `open_at_end_count` zählt nur "
               "am Serienende offene Trades (exit_reason `eod`).", ""]

    linien += ["### Exit-Gründe (Mapping)", "",
               "| Report-Label | Trades |", "|---|---|"]
    if exit_counts:
        for label in EXIT_ORDER:
            linien.append(f"| {label} | {exit_counts.get(label, 0)} |")
        if exit_counts.get(OTHER_LABEL):
            namen = ", ".join(sorted(exit_other.keys())) or "unbekannt"
            linien.append(f"| SONSTIGE ({namen}) | {exit_counts[OTHER_LABEL]} |")
        summe_text = str(sum(exit_counts.values()))
    else:
        # M5: ohne Primär-Aggregat „–“ statt erfundener Nullen.
        for label in EXIT_ORDER:
            linien.append(f"| {label} | {DASH} |")
        summe_text = DASH
    linien += ["", f"Gemappte Summe: {summe_text} Trades "
               f"(Basis: `{prim or DASH}`-Aggregat, trade_count "
               f"{_fmt(prim_agg.get('trade_count'))}).", ""]

    linien += ["## Wirkung und Mechanik", "",
               "Verteilung ≠ Kausalität: Eine Verteilung der Scheine, "
               "Haltedauern oder Exit-Gründe aus diesem Bericht beweist "
               "keine Kausalität und keine Wirkung der Verhältniswerte. "
               "Jede Aussage braucht ihre Nenner — `series_count` (Serien) "
               "und `trade_count` (Trades) stehen in den Tabellen; Prozent- "
               "und Ratenwerte sind nur mit diesen Nennern lesbar. "
               "`mean_return` ist ein Mittel über Serien, kein kumulierter "
               "Return. Dass ein Schein häufiger gewählt wird, kann an "
               "Signal, Restweg oder Gebührenschwelle liegen — der Bericht "
               "trennt diese Mechanismen nicht und erhebt keinen Anspruch "
               "auf Schein-Genauigkeit aus reinen Verteilungen.", ""]

    linien += ["## Lücken", ""]
    linien += ["### Fehlstellen", ""]
    if missing:
        for pfad in missing:
            linien.append(f"- `{pfad}`")
    else:
        linien.append("- Keine Fehlstellen: alle Pflichtartefakte vorhanden.")
    linien += ["", "### Nicht ausgewertet / Hinweise", ""]
    if not_evaluated:
        for hinweis in not_evaluated:
            linien.append(f"- `{hinweis}`")
    else:
        linien.append("- Keine Hinweise: alle gefundenen Läufe wurden ausgewertet.")
    linien += ["", "Bekannte Grenzen: Panel 1 zeigt je Serie nur deren eigene "
               "Trades in exit_idx-Reihenfolge (keine gemeinsame Kalenderzeit, "
               "kein Verketten fremder Accounts); Kandidaten-Auswahl (C0/C1) "
               "erfolgt nur über `val` nach dem im Manifest angegebenen "
               "Verfahren und wird hier nicht aus Test-/OOT-Werten abgeleitet.", ""]

    os.makedirs(os.path.dirname(out_md), exist_ok=True)
    kurven_summary = {
        label: {"ticker": daten["ticker"], "timeframe": daten["timeframe"],
                "points": [(int(x), float(y)) for x, y in daten["points"]],
                "final": float(daten["final"]), "run": daten["run"]}
        for label, daten in serien_kurven.items()}
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(linien) + "\n")

    achsen = _make_plot(serien_kurven, panel2, exit_counts, exit_other, certs, out_png)
    return {"complete": complete, "missing": missing,
            "not_evaluated": not_evaluated,
            "eval_dir": dirs[0] if dirs else None, "eval_dirs": dirs,
            "runs": run_names,
            "md": out_md, "png": out_png, "panel_count": 3,
            "axes_labels": achsen, "splits": splits_vorhanden,
            "expected_splits": list(EXPECTED_SPLITS),
            "run_name": ", ".join(run_names) if run_names else DASH,
            "series_curves": kurven_summary,
            "panel2": panel2,
            "exit_counts": exit_counts,
            "exit_other": exit_other,
            "tf_sources": tf_quellen}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="A29-Reporting aus Eval-Artefakten erzeugen.")
    p.add_argument("--runs-root", default=os.path.join(HERE, "runs"),
                   help="Wurzel mit a29_*/eval-Verzeichnissen.")
    p.add_argument("--eval-dir", action="append", default=None,
                   help="Expliziter Eval-Ordner (mehrfach möglich).")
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
    print(f"Vollständig: {ergebnis['complete']} | Fehlstellen: {len(ergebnis['missing'])}")
    return 0 if ergebnis["complete"] else 2


if __name__ == "__main__":
    sys.exit(main())
