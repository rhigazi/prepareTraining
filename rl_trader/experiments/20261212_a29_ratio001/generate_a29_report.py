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

# --- A31 (Pakete 1–6): C1-Zellen Split x TF x Ticker, disjunkt je Lauf -------
A31_TIMEFRAMES = ("1Hour", "15Min")
A31_EXPECTED_TICKERS = {
    "val": ("DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"),
    "test": ("DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"),
    "oot": ("AAPL", "AMZN"),
}
A31_DEFAULT_LEVERAGES = [22.0, 30.0, 60.0, 80.0]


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
        # Deterministisch sortiert (A31 T31.29): umgekehrte CLI-Reihenfolge
        # darf die Ausgabe nicht verändern.
        return sorted(os.path.abspath(str(p)) for p in eval_dirs)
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
                   missing: Optional[List[str]] = None,
                   splits: Optional[Sequence[str]] = None) -> Dict[str, dict]:
    """Kumuliertes Netto je Serie (Ticker/TF) aus der primären Trades-Datei.

    Jede Serie ist ein eigener Account: Kurven starten bei (0, 0) und
    kumulieren nur die Netto-PnL dieser Serie in exit_idx-Reihenfolge (K2).
    ``equity_curves.json`` (Altformat, von ``eval_rl.py`` nie geschrieben)
    wird nur noch gelesen, wenn der Primär-Trades-Fallback keine Daten hat;
    Schlüssel ``Ticker/TF`` bezeichnen dann die Serie.

    A31 (P5): mit ``splits`` werden je Split getrennte Kurven mit Label
    ``<split>:<Ticker>/<TF>`` gebaut (keine verketteten Fremd-Accounts,
    kein Summieren über Splits). Ohne ``splits`` bleibt das Bestands-
    verhalten (nur Primär-Split, Labels ohne Präfix) unverändert.
    """
    kurven: Dict[str, dict] = {}
    split_liste = [prim_split] if splits is None else list(splits)
    if not split_liste or all(not s for s in split_liste):
        return kurven
    for run in runs_data:
        eval_dir = run["eval_dir"]
        metrics = run.get("metrics") or {}
        initial_cash = float(metrics.get("initial_cash", 10000.0) or 10000.0)
        label_run = str(metrics.get("run_name") or os.path.basename(
            os.path.dirname(eval_dir)))
        hat_trades_daten = False
        for split in split_liste:
            if not split:
                continue
            trades_pfad = os.path.join(
                eval_dir, f"trades_{split}_rl_agent.csv")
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
                hat_trades_daten = True
                for (ticker, tf), eintraege in sorted(je_serie.items()):
                    eintraege.sort()
                    punkte = [(0, 0.0)]
                    kum = 0.0
                    for idx, netto in eintraege:
                        kum += netto
                        punkte.append((idx, kum))
                    basis = (f"{ticker}/{tf}" if splits is None
                             else f"{split}:{ticker}/{tf}")
                    label = basis
                    if label in kurven:
                        label = f"{basis} ({label_run})"
                    kurven[label] = {"ticker": ticker, "timeframe": tf,
                                     "split": split, "points": punkte,
                                     "final": kum, "run": label_run}
        if splits is not None or hat_trades_daten:
            continue
        # Altformat-Fallback je Lauf (nur Bestandsverhalten ohne splits).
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
                                     "split": prim_split,
                                     "points": punkte,
                                     "final": punkte[-1][1] if punkte else 0.0,
                                     "run": label_run}
    return kurven


def _panel2_groups(runs_data: Sequence[dict],
                   prim_split: Optional[str],
                   splits: Optional[Sequence[str]] = None) -> List[dict]:
    """Panel-2-Gruppen je (Ticker, TF) aus per_series (sonst Trades), konsolidiert.

    A31 (P5): mit ``splits`` Gruppen je ``<split>:<Ticker>/<TF>`` getrennt
    nach Split; ohne ``splits`` bleibt das Bestandsverhalten (nur
    Primär-Split, Labels ohne Präfix) unverändert.
    """
    gruppen: Dict[tuple, Dict[str, float]] = {}
    split_liste = [prim_split] if splits is None else list(splits)
    if not split_liste or all(not s for s in split_liste):
        return []
    for run in runs_data:
        eval_dir = run["eval_dir"]
        for split in split_liste:
            if not split:
                continue
            pfad = os.path.join(eval_dir, f"per_series_{split}_rl_agent.csv")
            felder = ("net_pnl_usd", "fees_usd", "gross_pnl_usd")
            if os.path.isfile(pfad):
                quelle = pfad
            else:
                quelle = os.path.join(eval_dir, f"trades_{split}_rl_agent.csv")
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
                    schluessel = ((ticker, tf) if splits is None
                                  else (split, ticker, tf))
                    eintrag = gruppen.setdefault(
                        schluessel, {"net": 0.0, "fees": 0.0, "gross": 0.0})
                    eintrag["net"] += werte["net_pnl_usd"]
                    eintrag["fees"] += werte["fees_usd"]
                    eintrag["gross"] += werte["gross_pnl_usd"]

    def _sort_key(item):
        if splits is None:
            ticker, tf = item[0]
            split = prim_split or ""
        else:
            split, ticker, tf = item[0]
        split_rank = SPLITS.index(split) if split in SPLITS else len(SPLITS)
        tf_rank = TIMEFRAMES.index(tf) if tf in TIMEFRAMES else len(TIMEFRAMES)
        ticker_rank = (PREFERRED_TICKERS.index(ticker)
                       if ticker in PREFERRED_TICKERS else len(PREFERRED_TICKERS))
        return (split_rank, tf_rank, ticker_rank, ticker, tf)

    ergebnis = []
    for schluessel, werte in sorted(gruppen.items(), key=_sort_key):
        if splits is None:
            ticker, tf = schluessel
            split = prim_split or ""
            label = f"{ticker}/{tf}"
        else:
            split, ticker, tf = schluessel
            label = f"{split}:{ticker}/{tf}"
        ergebnis.append({"label": label, "ticker": ticker, "timeframe": tf,
                         "split": split,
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
    ax2.set_xlabel("Split: Ticker/Timeframe"
                   if any(":" in e.get("label", "") for e in panel2)
                   else "Ticker/Timeframe")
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


def _a31_run_name(run: dict) -> str:
    metrics = run.get("metrics") or {}
    return str(metrics.get("run_name")
               or os.path.basename(os.path.dirname(run.get("eval_dir") or "")))


def _a31_disjoint_tf(metrics: Optional[dict]):
    """(TF, disjunkt?) eines Laufs: einstufig nur bei genau einem TF in
    deklarierter Angabe *und* in den by_timeframe-Schlüsseln (A31 P1)."""
    if not metrics:
        return None, False
    deklariert = metrics.get("timeframes")
    deklariert = [str(tf) for tf in deklariert] if isinstance(
        deklariert, (list, tuple)) else []
    tatsaechlich: set = set()
    for split_block in (metrics.get("splits") or {}).values():
        tatsaechlich.update(((split_block or {}).get("by_timeframe", {})
                             .get("rl_agent", {}) or {}).keys())
    if len(deklariert) == 1 and (not tatsaechlich
                                 or tatsaechlich == {deklariert[0]}):
        return deklariert[0], True
    if not deklariert and len(tatsaechlich) == 1:
        return next(iter(tatsaechlich)), True
    return None, False


def _a31_derive_cells(runs_data: Sequence[dict]):
    """Disjunkte A31-Zellen (Split x TF des Laufs x Ticker) nur aus C1-Läufen.

    Gibt (zellen, tf_aggregate, hinweise, vorhandene_ticker, timeframes)
    zurück. Zellen-Schlüssel sind Tupel `(split, tf, ticker)`; fehlende
    Zellen sind `{}` (Lücke, nicht 0). Nicht-C1- und Mehr-TF-Läufe werden
    als Hinweise gelistet, nie still summiert (A31 P1, T31.01–T31.06).
    """
    hinweise: List[str] = []
    c1_lauefe = []
    for run in runs_data:
        metrics = run.get("metrics")
        if metrics is None:
            continue
        name = _a31_run_name(run)
        if metrics.get("a29_ratio") is not True:
            hinweise.append(
                f"Nicht-C1-Lauf (Hinweis): {name} (eval {run.get('eval_dir')}) "
                f"mit a29_ratio={metrics.get('a29_ratio')!r} wird in den "
                "A31-Abschnitten nicht summiert, nur gelistet")
            continue
        tf, disjunkt = _a31_disjoint_tf(metrics)
        if not disjunkt:
            hinweise.append(
                f"Mehr-TF-Lauf (Lücke): {name} ist nicht einstufig/disjunkt "
                f"(timeframes={metrics.get('timeframes')!r}) – A31-Zellen "
                "dieses Laufs werden als Lücke geführt, nicht still falsch "
                "zugeordnet")
            continue
        c1_lauefe.append({"eval_dir": run["eval_dir"], "metrics": metrics,
                          "tf": tf, "run_name": name})

    gesammelt: Dict[tuple, List[dict]] = {}
    tf_gesammelt: Dict[tuple, List[dict]] = {}
    vorhanden: Dict[str, set] = {split: set() for split in SPLITS}
    tfs_vorhanden: set = set()
    for lauf in c1_lauefe:
        tf = lauf["tf"]
        tfs_vorhanden.add(tf)
        for split in SPLITS:
            # T31.28: fehlt die Pflichtdatei by_ticker_<split>.csv dieses
            # Laufs, werden dessen Zellen/Aggregate für diesen Split als
            # Lücke geführt (übrige Splits bleiben lesbar).
            if not os.path.isfile(os.path.join(
                    lauf["eval_dir"], f"by_ticker_{split}.csv")):
                hinweise.append(
                    f"Fehlende Zelle (Lücke): by_ticker_{split}.csv fehlt "
                    f"in Lauf {lauf['run_name']} – {split}-Zellen dieses "
                    "Laufs als Lücke geführt, übrige Splits bleiben")
                continue
            by_ticker = (((lauf["metrics"].get("splits") or {}).get(split, {})
                          or {}).get("by_ticker", {}).get("rl_agent", {}) or {})
            for ticker, agg in by_ticker.items():
                if agg:
                    gesammelt.setdefault((split, tf, str(ticker)), []).append(agg)
                    vorhanden[split].add(str(ticker))
            tf_agg = _agg(lauf["metrics"], split, "by_timeframe", tf)
            if tf_agg:
                tf_gesammelt.setdefault((split, tf), []).append(tf_agg)

    tf_liste = list(A31_TIMEFRAMES)
    for tf in TIMEFRAMES:
        if tf in tfs_vorhanden and tf not in tf_liste:
            tf_liste.append(tf)
    for tf in sorted(tfs_vorhanden):
        if tf not in tf_liste:
            tf_liste.append(tf)

    zellen: Dict[tuple, dict] = {}
    for split in SPLITS:
        universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden[split]
        for tf in tf_liste:
            for ticker in _ordered_tickers(sorted(universum)):
                schluessel = (split, tf, ticker)
                aggs = gesammelt.get(schluessel) or []
                zellen[schluessel] = _combine_aggs(aggs) if aggs else {}

    tf_aggregate: Dict[tuple, dict] = {}
    for split in SPLITS:
        for tf in tf_liste:
            aggs = tf_gesammelt.get((split, tf)) or []
            tf_aggregate[(split, tf)] = _combine_aggs(aggs) if aggs else {}

    # Lückenhinnerweise und Pool-Fremdkörper (deterministische Reihenfolge).
    for split in SPLITS:
        for tf in tf_liste:
            universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden[split]
            for ticker in _ordered_tickers(sorted(universum)):
                if not zellen.get((split, tf, ticker)):
                    hinweise.append(
                        f"Fehlende Zelle (Lücke): {split}/{tf}/{ticker} "
                        f"(Split/Ticker: {split}/{ticker}) – alle Werte "
                        f"„{DASH}“, nicht 0")
    for ticker in ("AAPL", "AMZN"):
        if ticker in vorhanden.get("test", set()):
            hinweise.append(
                f"OOT-Ticker im test-Pool: {ticker} auf test entdeckt – "
                "Zelle bleibt sichtbar, nicht still verworfen")

    # Summenproben je vorhandener Zelle; gespeicherte Werte bleiben sichtbar.
    for split in SPLITS:
        for tf in tf_liste:
            universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden[split]
            for ticker in _ordered_tickers(sorted(universum)):
                zelle = zellen.get((split, tf, ticker)) or {}
                if not zelle:
                    continue
                trade = zelle.get("trade_count")
                closed = zelle.get("closed_trade_count")
                offen = zelle.get("open_at_end_count")
                if (trade is not None and closed is not None
                        and offen is not None
                        and int(closed) + int(offen) != int(trade)):
                    hinweise.append(
                        "Summenprobe fehlgeschlagen: "
                        "closed_trade_count+open_at_end_count ≠ trade_count "
                        f"für {split}/{tf}/{ticker} "
                        f"({int(closed)}+{int(offen)} ≠ {int(trade)}) – "
                        "gespeicherte Werte bleiben unverändert sichtbar")
                counts = zelle.get("cert_counts")
                if counts and trade is not None:
                    summe = sum(int(c) for c in counts)
                    if summe != int(trade):
                        hinweise.append(
                            "Summenprobe fehlgeschlagen: cert_counts-Summe "
                            f"≠ trade_count für {split}/{tf}/{ticker} "
                            f"({summe} ≠ {int(trade)}) – gespeicherte "
                            "Werte bleiben unverändert sichtbar")
                gross = zelle.get("gross_pnl_usd")
                fees = zelle.get("fees_usd")
                netto = zelle.get("net_pnl_usd")
                if None not in (gross, fees, netto):
                    if abs((float(gross) - float(fees)) - float(netto)) > 0.01:
                        hinweise.append(
                            "Summenprobe fehlgeschlagen: gross−fees ≠ net "
                            f"für {split}/{tf}/{ticker} "
                            f"(gross {float(gross):.2f} $ − fees "
                            f"{float(fees):.2f} $ ≠ net {float(netto):.2f} $) "
                            "– gespeicherte Werte bleiben unverändert sichtbar")
    return zellen, tf_aggregate, hinweise, vorhanden, tf_liste, c1_lauefe


def _a31_agg_hinweise(zellen: Dict[tuple, dict], tf_aggregate: Dict[tuple, dict],
                      vorhanden: Dict[str, set], tf_liste: Sequence[str]) -> List[str]:
    """T31.09: Summe der Ticker-Zellen je Split×TF gegen das by_timeframe-Aggregat."""
    hinweise: List[str] = []
    for split in SPLITS:
        for tf in tf_liste:
            agg = tf_aggregate.get((split, tf)) or {}
            if not agg:
                continue
            universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden.get(split, set())
            teil: Dict[str, float] = {}
            vollstaendig = True
            for ticker in universum:
                zelle = zellen.get((split, tf, ticker)) or {}
                if not zelle:
                    continue
                for feld in ("net_pnl_usd", "gross_pnl_usd", "fees_usd", "trade_count"):
                    if zelle.get(feld) is None:
                        vollstaendig = False
                    else:
                        teil[feld] = teil.get(feld, 0.0) + float(zelle[feld])
            if not vollstaendig:
                continue
            abweichungen = []
            for feld, label in (("net_pnl_usd", "Netto"), ("gross_pnl_usd", "Gross"),
                                ("fees_usd", "Fees")):
                if agg.get(feld) is not None and feld in teil:
                    if abs(teil[feld] - float(agg[feld])) > 0.01:
                        abweichungen.append(
                            f"{label} {teil[feld]:.2f} $ (Zellen-Summe) ≠ "
                            f"{float(agg[feld]):.2f} $ (Split×TF-Aggregat)")
            if agg.get("trade_count") is not None and "trade_count" in teil:
                if int(teil["trade_count"]) != int(agg["trade_count"]):
                    abweichungen.append(
                        f"Trades {int(teil['trade_count'])} (Zellen-Summe) ≠ "
                        f"{int(agg['trade_count'])} (Split×TF-Aggregat)")
            if abweichungen:
                hinweise.append(
                    f"Aggregat-Gegenprobe (Lücke): Summe der Ticker-Zellen "
                    f"{split}/{tf} ≠ Split×TF-Aggregat ({'; '.join(abweichungen)}) "
                    "– kein Ausgleich, gespeicherte Werte bleiben")
    return hinweise


def _a31_csv_hinweise(c1_lauefe: Sequence[dict],
                      zellen: Dict[tuple, dict]) -> List[str]:
    """CSV-Gegenproben (T31.10): trades_/per_series_-Summen gegen die JSON-Zelle.

    Fehlende Datei/Spalte oder Abweichung wird als Gegenprobe-Lücke
    benannt – die JSON-Werte der Matrix bleiben unverändert.
    """
    hinweise: List[str] = []
    for lauf in c1_lauefe:
        eval_dir = lauf["eval_dir"]
        lauf_tf = lauf["tf"]
        for split in SPLITS:
            # --- trades_<split>_rl_agent.csv --------------------------------
            pfad = os.path.join(eval_dir, f"trades_{split}_rl_agent.csv")
            if not os.path.isfile(pfad):
                hinweise.append(
                    f"Gegenprobe (Lücke): {pfad} fehlt – JSON-Werte bleiben, "
                    "Gegenprobe als solche beschriftet")
            else:
                try:
                    with open(pfad, newline="", encoding="utf-8") as f:
                        reader = csv.DictReader(f)
                        felder = reader.fieldnames or []
                        gruppen: Dict[tuple, dict] = {}
                        for zeile in reader:
                            try:
                                ticker = str(zeile["ticker"])
                                ztf = str(zeile.get("timeframe") or lauf_tf)
                                netto = float(zeile["net_pnl_usd"])
                                gross = float(zeile["gross_pnl_usd"])
                                fees = float(zeile["fees_usd"])
                            except (KeyError, TypeError, ValueError):
                                continue
                            g = gruppen.setdefault(
                                (ztf, ticker),
                                {"n": 0, "net": 0.0, "gross": 0.0, "fees": 0.0,
                                 "wins": 0, "hold_summe": 0.0, "hold_n": 0})
                            g["n"] += 1
                            g["net"] += netto
                            g["gross"] += gross
                            g["fees"] += fees
                            if netto > 0:
                                g["wins"] += 1
                            if "holding_bars" in felder:
                                try:
                                    g["hold_summe"] += float(zeile.get("holding_bars") or 0.0)
                                    g["hold_n"] += 1
                                except (TypeError, ValueError):
                                    pass
                except OSError as fehler:
                    hinweise.append(
                        f"Gegenprobe (Lücke): {pfad} nicht lesbar ({fehler}) "
                        "– JSON-Werte bleiben")
                    felder = []
                    gruppen = {}
                pflicht_spalten = ("ticker", "timeframe", "net_pnl_usd",
                                   "gross_pnl_usd", "fees_usd")
                fehlend = [s for s in pflicht_spalten if s not in felder]
                if fehlend:
                    hinweise.append(
                        f"Gegenprobe (Lücke): {pfad} Spalte(n) "
                        f"{', '.join(fehlend)} fehlt/fehlen – JSON-Werte bleiben")
                else:
                    for spalte in ("holding_bars", "exit_reason"):
                        if spalte not in felder:
                            hinweise.append(
                                f"Gegenprobe (Lücke): {pfad} Spalte {spalte} "
                                "fehlt – Teilgegenprobe nicht möglich, "
                                "JSON-Werte bleiben")
                    for (ztf, ticker), g in sorted(gruppen.items()):
                        zelle = zellen.get((split, ztf, ticker)) or {}
                        if not zelle:
                            continue
                        probleme = []
                        if zelle.get("trade_count") is not None and g["n"] != int(zelle["trade_count"]):
                            probleme.append(
                                f"Trade-Zahl CSV {g['n']} ≠ JSON {int(zelle['trade_count'])}")
                        for feld, csv_feld in (("net_pnl_usd", "net"),
                                               ("gross_pnl_usd", "gross"),
                                               ("fees_usd", "fees")):
                            if zelle.get(feld) is not None and abs(
                                    g[csv_feld] - float(zelle[feld])) > 0.01:
                                probleme.append(
                                    f"{feld} CSV {g[csv_feld]:.2f} $ ≠ "
                                    f"JSON {float(zelle[feld]):.2f} $")
                        if (g["n"] and zelle.get("win_rate") is not None
                                and "holding_bars" in felder):
                            csv_win = g["wins"] / g["n"]
                            if abs(csv_win - float(zelle["win_rate"])) > 0.001:
                                probleme.append(
                                    f"Winrate CSV {csv_win:.3f} ≠ JSON "
                                    f"{float(zelle['win_rate']):.3f}")
                        if (g["hold_n"] and zelle.get("avg_holding_bars") is not None):
                            csv_hold = g["hold_summe"] / g["hold_n"]
                            if abs(csv_hold - float(zelle["avg_holding_bars"])) > 0.05:
                                probleme.append(
                                    f"Ø Hold CSV {csv_hold:.1f} Bars ≠ JSON "
                                    f"{float(zelle['avg_holding_bars']):.1f} Bars")
                        if probleme:
                            hinweise.append(
                                f"Gegenprobe (Lücke): trades_{split}_rl_agent.csv "
                                f"{split}/{ztf}/{ticker}: {'; '.join(probleme)} "
                                "– JSON-Werte bleiben")
            # --- per_series_<split>_rl_agent.csv -----------------------------
            pfad2 = os.path.join(eval_dir, f"per_series_{split}_rl_agent.csv")
            if not os.path.isfile(pfad2):
                hinweise.append(
                    f"Gegenprobe (Lücke): {pfad2} fehlt – JSON-Werte bleiben, "
                    "Gegenprobe als solche beschriftet")
            else:
                try:
                    with open(pfad2, newline="", encoding="utf-8") as f:
                        reader2 = csv.DictReader(f)
                        felder2 = reader2.fieldnames or []
                        gruppen2: Dict[tuple, dict] = {}
                        for zeile in reader2:
                            try:
                                ticker = str(zeile["ticker"])
                                ztf = str(zeile.get("timeframe") or lauf_tf)
                                ret = float(zeile["total_return"])
                            except (KeyError, TypeError, ValueError):
                                continue
                            g = gruppen2.setdefault(
                                (ztf, ticker),
                                {"n": 0, "ret_summe": 0.0, "dd_summe": 0.0,
                                 "dd_max": None, "net": 0.0, "gross": 0.0,
                                 "fees": 0.0, "money_n": 0})
                            g["n"] += 1
                            g["ret_summe"] += ret
                            if "max_drawdown" in felder2:
                                try:
                                    dd = float(zeile.get("max_drawdown") or 0.0)
                                except (TypeError, ValueError):
                                    dd = 0.0
                                g["dd_summe"] += dd
                                g["dd_max"] = dd if g["dd_max"] is None else max(g["dd_max"], dd)
                            if "net_pnl_usd" in felder2:
                                try:
                                    g["net"] += float(zeile.get("net_pnl_usd") or 0.0)
                                    g["gross"] += float(zeile.get("gross_pnl_usd") or 0.0)
                                    g["fees"] += float(zeile.get("fees_usd") or 0.0)
                                    g["money_n"] += 1
                                except (TypeError, ValueError):
                                    pass
                except OSError as fehler:
                    hinweise.append(
                        f"Gegenprobe (Lücke): {pfad2} nicht lesbar ({fehler}) "
                        "– JSON-Werte bleiben")
                    felder2 = []
                    gruppen2 = {}
                if "ticker" not in felder2 or "total_return" not in felder2:
                    hinweise.append(
                        f"Gegenprobe (Lücke): {pfad2} Spalte(n) ticker/"
                        "total_return fehlt/fehlen – JSON-Werte bleiben")
                else:
                    if "max_drawdown" not in felder2:
                        hinweise.append(
                            f"Gegenprobe (Lücke): {pfad2} Spalte max_drawdown "
                            "fehlt – Teilgegenprobe nicht möglich, "
                            "JSON-Werte bleiben")
                    for (ztf, ticker), g in sorted(gruppen2.items()):
                        zelle = zellen.get((split, ztf, ticker)) or {}
                        if not zelle or not g["n"]:
                            continue
                        probleme = []
                        if zelle.get("mean_return") is not None:
                            csv_ret = g["ret_summe"] / g["n"]
                            if abs(csv_ret - float(zelle["mean_return"])) > 0.0001:
                                probleme.append(
                                    f"Return CSV {csv_ret * 100:.2f} % ≠ JSON "
                                    f"{float(zelle['mean_return']) * 100:.2f} %")
                        if "max_drawdown" in felder2:
                            if zelle.get("mean_max_drawdown") is not None:
                                csv_dd = g["dd_summe"] / g["n"]
                                if abs(csv_dd - float(zelle["mean_max_drawdown"])) > 0.0001:
                                    probleme.append(
                                        f"Ø MaxDD CSV {csv_dd * 100:.2f} % ≠ JSON "
                                        f"{float(zelle['mean_max_drawdown']) * 100:.2f} %")
                            if (g["dd_max"] is not None
                                    and zelle.get("worst_max_drawdown") is not None
                                    and abs(g["dd_max"] - float(zelle["worst_max_drawdown"])) > 0.0001):
                                probleme.append(
                                    f"Worst MaxDD CSV {g['dd_max'] * 100:.2f} % ≠ "
                                    f"JSON {float(zelle['worst_max_drawdown']) * 100:.2f} %")
                        if g["money_n"]:
                            for feld, csv_feld in (("net_pnl_usd", "net"),
                                                   ("gross_pnl_usd", "gross"),
                                                   ("fees_usd", "fees")):
                                if zelle.get(feld) is not None and abs(
                                        g[csv_feld] - float(zelle[feld])) > 0.01:
                                    probleme.append(
                                        f"{feld} CSV {g[csv_feld]:.2f} $ ≠ "
                                        f"JSON {float(zelle[feld]):.2f} $")
                        if probleme:
                            hinweise.append(
                                f"Gegenprobe (Lücke): per_series_{split}_rl_agent.csv "
                                f"{split}/{ztf}/{ticker}: {'; '.join(probleme)} "
                                "– JSON-Werte bleiben")
    return hinweise


def _fmt_usd2(value) -> str:
    if value is None:
        return DASH
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return DASH


def _fmt_pct(value) -> str:
    """Anteil (Fraktion) als Prozentpunkte mit Einheit, z. B. ``-5.00 %``."""
    if value is None:
        return DASH
    try:
        return f"{float(value) * 100:.2f} %"
    except (TypeError, ValueError):
        return DASH


def _a31_fee_gross(zelle: dict) -> str:
    """Fee/Gross (T31.11): 0 Trades → „–“, Gross 0/Fees>0 → n/a, Gross 0/Fees 0 → 0.00."""
    if not zelle:
        return DASH
    trade = zelle.get("trade_count")
    gross = zelle.get("gross_pnl_usd")
    fees = zelle.get("fees_usd")
    if trade is None or int(trade) == 0 or gross is None or fees is None:
        return DASH
    if abs(float(gross)) <= 1e-9:
        return "0.00" if float(fees) == 0.0 else "n/a"
    return f"{float(fees) / abs(float(gross)):.2f}"


def _a31_rate3(zelle: dict, feld: str, neu_ko: bool = False) -> str:
    if not zelle:
        return DASH
    trade = zelle.get("trade_count")
    if trade is None or int(trade) == 0:
        return DASH
    if neu_ko:
        ko = zelle.get("ko_count")
        if ko is None:
            return DASH
        return f"{int(ko) / int(trade):.3f}"
    wert = zelle.get(feld)
    if wert is None:
        return DASH
    try:
        return f"{float(wert):.3f}"
    except (TypeError, ValueError):
        return DASH


def _a31_hold(zelle: dict) -> str:
    if not zelle:
        return DASH
    trade = zelle.get("trade_count")
    wert = zelle.get("avg_holding_bars")
    if trade is None or int(trade) == 0 or wert is None:
        return DASH
    try:
        return f"{float(wert):.1f}"
    except (TypeError, ValueError):
        return DASH


def _a31_cert_counts(zelle: dict) -> str:
    if not zelle:
        return DASH
    counts = zelle.get("cert_counts")
    if not counts:
        return DASH
    return "/".join(str(int(c)) for c in counts)


def _a31_cert_shares(zelle: dict) -> str:
    """Schein-Anteile mit Nenner trade_count (T31.12); 0 Trades → „–“."""
    if not zelle:
        return DASH
    counts = zelle.get("cert_counts")
    trade = zelle.get("trade_count")
    if not counts or trade is None or int(trade) == 0:
        return DASH
    return ("/".join(f"{int(c) / int(trade) * 100:.2f}" for c in counts)
            + f" % (Nenner {int(trade)})")


def _a31_matrix_lines(zellen: Dict[tuple, dict],
                      tf_aggregate: Dict[tuple, dict],
                      vorhanden: Dict[str, set],
                      tf_liste: Sequence[str]) -> List[str]:
    """Kennzahlenmatrix je Split (val Referenz, test, oot) + Split×TF-Aggregate."""
    linien = ["## A31-Kennzahlenmatrix (Split × TF × Ticker)", "",
              "Jede Zelle ist disjunkt je Lauf (Split × TF des Laufs × Ticker) "
              "aus `eval_metrics.json` abgeleitet; TF-übergreifende Zeilen "
              "gibt es in dieser Matrix nicht. Fehlende Zellen/Felder stehen "
              "als „–“ und werden nicht mit 0 gefüllt; eine gespeicherte 0 "
              "bleibt 0. $-Werte mit 2 Nachkommastellen, Raten mit 3, "
              "Prozentwerte mit 2 Nachkommastellen und Einheit %.", ""]
    for split in SPLITS:
        universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden.get(split, set())
        ticker_reihe = _ordered_tickers(sorted(universum))
        linien += [f"### A31-Kennzahlenmatrix ({split}) – $/Zähler", "",
                   "| timeframe | ticker | series_count | trade_count | "
                   "net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | "
                   "fee_to_gross | closed_trade_count | open_at_end_count |",
                   "|---|---|---|---|---|---|---|---|---|---|"]
        for tf in tf_liste:
            for ticker in ticker_reihe:
                zelle = zellen.get((split, tf, ticker)) or {}
                linien.append(
                    f"| {tf} | {ticker} | {_fmt(zelle.get('series_count'))} | "
                    f"{_fmt(zelle.get('trade_count'))} | "
                    f"{_fmt_usd2(zelle.get('net_pnl_usd'))} | "
                    f"{_fmt_usd2(zelle.get('gross_pnl_usd'))} | "
                    f"{_fmt_usd2(zelle.get('fees_usd'))} | "
                    f"{_a31_fee_gross(zelle)} | "
                    f"{_fmt(zelle.get('closed_trade_count'))} | "
                    f"{_fmt(zelle.get('open_at_end_count'))} |")
        linien += ["", f"### A31-Kennzahlenmatrix ({split}) – Raten/Verteilung", "",
                   "| timeframe | ticker | return_% | maxdd_mean_% | "
                   "maxdd_worst_% | win_rate | avg_holding_bars (Bars) | "
                   "ko_count | ko_rate | mid_exit_count | be_stop_count | "
                   "cert_counts (22x/30x/60x/80x) | "
                   "cert_shares_% (Nenner trade_count) |",
                   "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for tf in tf_liste:
            for ticker in ticker_reihe:
                zelle = zellen.get((split, tf, ticker)) or {}
                if not zelle:
                    linien.append(
                        f"| {tf} | {ticker} | {DASH} | {DASH} | {DASH} | {DASH} | "
                        f"{DASH} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} | {DASH} |")
                    continue
                linien.append(
                    f"| {tf} | {ticker} | {_fmt_pct(zelle.get('mean_return'))} | "
                    f"{_fmt_pct(zelle.get('mean_max_drawdown'))} | "
                    f"{_fmt_pct(zelle.get('worst_max_drawdown'))} | "
                    f"{_a31_rate3(zelle, 'win_rate')} | {_a31_hold(zelle)} | "
                    f"{_fmt(zelle.get('ko_count'))} | "
                    f"{_a31_rate3(zelle, '', neu_ko=True)} | "
                    f"{_fmt(zelle.get('mid_exit_count'))} | "
                    f"{_fmt(zelle.get('be_stop_count'))} | "
                    f"{_a31_cert_counts(zelle)} | {_a31_cert_shares(zelle)} |")
    # G1 (Rücklauf): die Fee/Gross-Fußnote steht nur EINMAL nach allen
    # Split-Blöcken (unten), nicht je Split und nicht doppelt.
    linien += ["", "Hinweis zu Fee/Gross: Bei Gross ≤ 0 $ ist Fee/Gross "
               "rechnerisch, nicht interpretierbar (Fußnote zu "
               "`fee_to_gross`); Gross = 0 $ und Fees > 0 $ wird als "
               "`n/a` gezeigt, 0 Trades als „–“.", "",
               "### A31 Split×TF-Aggregate (C1 disjunkt)", "",
               "| split | timeframe | series_count | trade_count | "
               "net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | "
               "fee_to_gross | return_% | maxdd_mean_% | maxdd_worst_% |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
    for split in SPLITS:
        for tf in tf_liste:
            agg = tf_aggregate.get((split, tf)) or {}
            linien.append(
                f"| {split} | {tf} | {_fmt(agg.get('series_count'))} | "
                f"{_fmt(agg.get('trade_count'))} | "
                f"{_fmt_usd2(agg.get('net_pnl_usd'))} | "
                f"{_fmt_usd2(agg.get('gross_pnl_usd'))} | "
                f"{_fmt_usd2(agg.get('fees_usd'))} | {_a31_fee_gross(agg)} | "
                f"{_fmt_pct(agg.get('mean_return'))} | "
                f"{_fmt_pct(agg.get('mean_max_drawdown'))} | "
                f"{_fmt_pct(agg.get('worst_max_drawdown'))} |")
    return linien


def _a31_quellen_lines() -> List[str]:
    """Quellen-Legende je Kennzahl (T31.10)."""
    return ["### Quellen-Legende (A31-Kennzahlenmatrix)", "",
            "- Return % / MaxDD (Ø und Worst): `eval_metrics.json: "
            "splits.<split>.by_ticker.rl_agent.<ticker>.mean_return`, "
            "`.mean_max_drawdown`, `.worst_max_drawdown` "
            "(Gegenprobe `per_series_<split>_rl_agent.csv`: `total_return`, "
            "`max_drawdown`)",
            "- Trades/Serien: `.trade_count` / `.series_count` in "
            "`eval_metrics.json: splits.<split>.by_ticker.rl_agent` "
            "(Nenner jeder Rate)",
            "- Winrate / Ø Haltedauer: `.win_rate`, `.avg_holding_bars` "
            "(Gegenprobe `trades_<split>_rl_agent.csv` mit "
            "`net_pnl_usd > 0` bzw. `holding_bars`)",
            "- KO / KO-Rate: `.ko_count`; KO-Rate neu gerechnet als "
            "`ko_count/trade_count` (gespeicherte `.ko_rate` nur "
            "Gegenprobe; Nenner 0 → „–“)",
            "- MID_EXIT / BE_STOP: `.mid_exit_count` (Fallback "
            "`exit_reason_counts[mid_target]`), `.be_stop_count`, "
            "Gegenprobe `exit_reason_counts` und "
            "`trades_<split>_rl_agent.csv: exit_reason`",
            "- Fees/Gross/Net ($): `.fees_usd`, `.gross_pnl_usd`, "
            "`.net_pnl_usd` in `eval_metrics.json: "
            "splits.<split>.by_ticker.rl_agent`; Probe "
            "`gross − fees = net` je Zelle (Abweichung → Lücke, "
            "keine Korrektur)",
            "- Fee/Gross: neu gerechnet `fees_usd/abs(gross_pnl_usd)` "
            "aus denselben Feldern (Gross ≤ 0 → Fußnote; Gross = 0 → "
            "`n/a` bzw. `0.00`; 0 Trades → „–“)",
            "- Schein-Verteilung: `cert_counts` und `cert_stats` "
            "(`cert_stats[].share`) in `eval_metrics.json: "
            "splits.<split>.by_ticker.rl_agent`; A31-Anteile mit "
            "Nenner `trade_count`",
            "- closed / open_at_end: `.closed_trade_count`, "
            "`.open_at_end_count` (Gegenprobe `eod_count` / "
            "`exit_reason=eod` in `trades_<split>_rl_agent.csv`); "
            "Summe muss `trade_count` ergeben",
            "- Split×TF-Aggregate: `eval_metrics.json: "
            "splits.<split>.by_timeframe.rl_agent.<timeframe>`",
            "- Gegenproben: `trades_<split>_rl_agent.csv` und "
            "`per_series_<split>_rl_agent.csv` (Summen/Mittel gegen "
            "die JSON-Zelle; fehlende Datei/Spalte → Gegenprobe ist "
            "Lücke, JSON-Werte bleiben)", ""]


def _a31_proben_lines(hinweise: Sequence[str]) -> List[str]:
    """Gegenproben-Vermerke unter der Matrix (Abweichungen als Lücke)."""
    linien = ["### Gegenproben & Summenproben (A31)", ""]
    relevant = [h for h in hinweise
                if h.startswith(("Gegenprobe", "Summenprobe",
                                 "Aggregat-Gegenprobe"))]
    if relevant:
        for hinweis in relevant:
            linien.append(f"- {hinweis}")
    else:
        linien.append("- Alle geprüften Summen- und CSV-Gegenproben ohne "
                      "Abweichung; eine fehlende Gegenprobe-Quelldatei wäre "
                      "oben als Lücke benannt.")
    return linien


def _a31_exit_hinweise(zellen: Dict[tuple, dict],
                       vorhanden: Dict[str, set],
                       tf_liste: Sequence[str]) -> List[str]:
    """T31.18: Summe der exit_reason_counts je Zelle gegen trade_count."""
    hinweise: List[str] = []
    for split in SPLITS:
        universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden.get(split, set())
        for tf in tf_liste:
            for ticker in _ordered_tickers(sorted(universum)):
                zelle = zellen.get((split, tf, ticker)) or {}
                if not zelle:
                    continue
                trade = zelle.get("trade_count")
                counts = zelle.get("exit_reason_counts") or {}
                if trade is not None and counts:
                    summe = sum(int(v) for v in counts.values())
                    if summe != int(trade):
                        detail = ", ".join(f"{g}={int(counts[g])}"
                                            for g in sorted(counts))
                        hinweise.append(
                            "Exit-Summenprobe fehlgeschlagen: "
                            "exit_reason_counts-Summe ≠ trade_count für "
                            f"{split}/{tf}/{ticker} ({summe} ≠ {int(trade)}; "
                            f"{detail}) – MID/BE-Zähler bleiben sichtbar")
                elif trade is not None and int(trade) > 0 and not counts:
                    hinweise.append(
                        "Exit-Summenprobe nicht prüfbar (Lücke): "
                        f"exit_reason_counts fehlt für {split}/{tf}/{ticker} "
                        f"bei {int(trade)} Trades – MID/BE-Zähler bleiben sichtbar")
    return hinweise


def _a31_cert80(zelle: dict, leverages: Sequence[float]) -> Optional[int]:
    if not zelle:
        return None
    counts = zelle.get("cert_counts")
    if not counts:
        return None
    try:
        idx = [float(v) for v in leverages].index(80.0)
    except (TypeError, ValueError):
        idx = 3
    if idx >= len(counts):
        return None
    return int(counts[idx])


def _a31_ko_text(zelle: dict) -> str:
    if not zelle:
        return DASH
    trade = zelle.get("trade_count")
    ko = zelle.get("ko_count")
    if trade is None or int(trade) == 0 or ko is None:
        return DASH
    return f"{int(ko)}/{int(trade)} = {int(ko) / int(trade) * 100:.2f} %"


def _a31_signed_usd(value) -> str:
    if value is None:
        return DASH
    try:
        return f"{float(value):+.2f} $"
    except (TypeError, ValueError):
        return DASH


def _a31_oot_tf_summen(zellen: Dict[tuple, dict],
                       tf_liste: Sequence[str]):
    """TF-übergreifende OOT-Summen (M1, Rücklauf): nur vollständig ausweisen.

    Vollständig heißt: für BEIDE Ticker (AAPL, AMZN) ist jeder TF aus
    ``tf_liste`` als Zelle vorhanden und ``net_pnl_usd``/``trade_count``/
    ``ko_count`` sind jeweils nicht None. Sonst ``(False, {})`` – die
    Aufrufer zeigen dann „keine Angabe“ statt einer Teilsumme.
    """
    if not tf_liste:
        return False, {}
    summen: Dict[str, dict] = {}
    for ticker in ("AAPL", "AMZN"):
        netto = trade_summe = ko_summe = 0.0
        for tf in tf_liste:
            zelle = zellen.get(("oot", tf, ticker)) or {}
            if not zelle or any(
                    zelle.get(feld) is None
                    for feld in ("net_pnl_usd", "trade_count", "ko_count")):
                return False, {}
            netto += float(zelle["net_pnl_usd"])
            trade_summe += float(zelle["trade_count"])
            ko_summe += float(zelle["ko_count"])
        summen[ticker] = {"net_pnl_usd": netto,
                          "trade_count": int(trade_summe),
                          "ko_count": int(ko_summe)}
    return True, summen


def _a31_diagnose_a_lines(zellen: Dict[tuple, dict],
                          vorhanden: Dict[str, set],
                          tf_liste: Sequence[str],
                          leverages: Sequence[float],
                          hinweise: Sequence[str]) -> List[str]:
    """Diagnose (a): 80x/BE mit Nennern auf test/oot, AAPL-vs.-AMZN-Gegenprobe."""
    linien = ["## A31 Diagnose (a): 80x-Konzentration & BE-Stops auf test/oot", "",
              "Vergleichsmaßstab ist ein nominaler Round-Trip 20 $ "
              "(10 $/Order × 2), fee_basis 2. "
              "Jeder Fees/Trade-Wert ist ein Ist-Wert aus den Artefakten "
              "(`fees_usd/trade_count`) und wird niemals auf 20 $ normiert; "
              "Abweichungen vom Nominalwert werden in der Tabelle markiert.", "",
              "| split | timeframe | ticker | Trades (Nenner) | "
              "80x (Zähler/Nenner) | 80x-Anteil | BE_STOP (Zähler/Nenner) | "
              "KO-Rate | MaxDD Ø/Worst % | Fees/Trade $ |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    be_ohne_angabe: List[str] = []
    fee_abweichungen: List[str] = []
    for split in ("test", "oot"):
        universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden.get(split, set())
        for tf in tf_liste:
            for ticker in _ordered_tickers(sorted(universum)):
                zelle = zellen.get((split, tf, ticker)) or {}
                trade = zelle.get("trade_count") if zelle else None
                hat_trades = bool(zelle) and trade is not None and int(trade) > 0
                c80 = _a31_cert80(zelle, leverages)
                c80_str = (f"{c80}/{int(trade)}"
                           if hat_trades and c80 is not None else DASH)
                anteil_str = (f"{c80 / int(trade) * 100:.2f} %"
                              if hat_trades and c80 is not None else DASH)
                be = zelle.get("be_stop_count") if zelle else None
                if zelle and be is None:
                    be_ohne_angabe.append(f"{split}/{tf}/{ticker}")
                    be_str = f"{DASH} (keine Angabe)"
                elif hat_trades:
                    be_str = f"{int(be)}/{int(trade)}"
                else:
                    be_str = DASH
                ko_str = _a31_ko_text(zelle) if hat_trades else DASH
                fees = zelle.get("fees_usd") if zelle else None
                if hat_trades and fees is not None:
                    pro_trade = float(fees) / int(trade)
                    fee_str = f"{pro_trade:.2f} $"
                    if abs(pro_trade - 20.0) > 0.005:
                        fee_str += " (Abweichung zu 20 $ nominal)"
                        fee_abweichungen.append(
                            f"{split}/{tf}/{ticker} Ist-Wert "
                            f"{pro_trade:.2f} $/Trade statt nominal 20 $")
                else:
                    fee_str = DASH
                linien.append(
                    f"| {split} | {tf} | {ticker} | {_fmt(trade)} | "
                    f"{c80_str} | {anteil_str} | {be_str} | {ko_str} | "
                    f"{_fmt_pct(zelle.get('mean_max_drawdown'))} / "
                    f"{_fmt_pct(zelle.get('worst_max_drawdown'))} | {fee_str} |")
    linien += ["", "### AAPL vs. AMZN auf oot (Gegenprobe)", ""]

    def _vergleich(a: dict, b: dict) -> str:
        def _rate(z: dict):
            t = z.get("trade_count")
            k = z.get("ko_count")
            if t is None or int(t) == 0 or k is None:
                return None
            return int(k) / int(t)
        ra, rb = _rate(a), _rate(b)
        if ra is None or rb is None:
            return "keine Angabe zur KO-Rate"
        if ra > rb:
            return "AAPL hat die höhere KO-Rate"
        if rb > ra:
            return "AMZN hat die höhere KO-Rate"
        return "beide haben die gleiche KO-Rate"

    for tf in tf_liste:
        aapl = zellen.get(("oot", tf, "AAPL")) or {}
        amzn = zellen.get(("oot", tf, "AMZN")) or {}
        if aapl and amzn:
            linien.append(
                f"- OOT {tf}: AAPL Netto {_a31_signed_usd(aapl.get('net_pnl_usd'))} "
                f"({_fmt(aapl.get('trade_count'))} Trades, KO-Rate "
                f"{_a31_ko_text(aapl)}), AMZN Netto "
                f"{_a31_signed_usd(amzn.get('net_pnl_usd'))} "
                f"({_fmt(amzn.get('trade_count'))} Trades, KO-Rate "
                f"{_a31_ko_text(amzn)}) – {_vergleich(aapl, amzn)}.")
        else:
            fehlt = "AAPL" if not aapl else "AMZN"
            linien.append(
                f"- OOT {tf}: AAPL/AMZN-Vergleich nicht möglich ({fehlt} "
                f"fehlt als Zelle) – keine Angabe statt Hochrechnung.")
    # TF-übergreifende Summe (M1): nur bei vollständigen Zellen beider
    # TFs/Ticker, ausdrücklich beschriftet (keine TF-Zelle); sonst keine
    # Teilsumme, sondern „keine Angabe“ wie im per-TF-Zweig oben.
    summen_vollstaendig, summen = _a31_oot_tf_summen(zellen, tf_liste)
    if summen_vollstaendig:
        linien.append(
            "- OOT TF-übergreifend (Summe beider TFs, als TF-übergreifend "
            f"beschriftet): AAPL Netto {_a31_signed_usd(summen['AAPL']['net_pnl_usd'])} "
            f"({summen['AAPL']['trade_count']} Trades, KO-Rate "
            f"{_a31_ko_text(summen['AAPL'])}), AMZN Netto "
            f"{_a31_signed_usd(summen['AMZN']['net_pnl_usd'])} "
            f"({summen['AMZN']['trade_count']} Trades, KO-Rate "
            f"{_a31_ko_text(summen['AMZN'])}) – "
            f"{_vergleich(summen['AAPL'], summen['AMZN'])}.")
    else:
        linien.append("- OOT TF-übergreifend: AAPL/AMZN-Vergleich nicht "
                      "möglich – keine Angabe (mindestens eine TF-Zelle fehlt) "
                      "statt Hochrechnung.")
    linien += [""]
    if be_ohne_angabe:
        linien.append(
            "BE_STOP ohne Angabe (keine Angabe zu BE_STOP): "
            + ", ".join(be_ohne_angabe)
            + " – dort steht „keine Angabe“, nicht 0.")
    else:
        linien.append("Zu BE_STOP liegt für alle vorhandenen test/oot-Zellen "
                      "eine Angabe vor (gespeicherte 0 bleibt 0).")
    linien += [""]
    if fee_abweichungen:
        linien.append(
            "Abweichung vom nominalen Round-Trip 20 $ (Ist-Werte): "
            + "; ".join(fee_abweichungen) + ".")
    else:
        linien.append("Kein Fees/Trade-Wert der vorhandenen test/oot-Zellen "
                      "weicht vom nominalen Round-Trip 20 $ ab.")
    linien += ["", "Exit-Summenprobe je Zelle "
               "(`mid_target`/`be_stop`/`knockout`/`close`/`eod` gegen "
               "`trade_count`):"]
    exit_hinweise = [h for h in hinweise if h.startswith("Exit-Summenprobe")]
    if exit_hinweise:
        for hinweis in exit_hinweise:
            linien.append(f"- {hinweis}")
    else:
        linien.append("- Ohne Meldung für alle Zellen mit "
                      "`exit_reason_counts`.")
    linien += ["",
               "Gleichzeitiges Auftreten statt Kausalität: 80x-Anteil, "
               "BE_STOP, Drawdown, KO-Rate und Gebührenlast werden je Zelle "
               "gemeinsam berichtet – das beschreibt gleichzeitiges "
               "Auftreten in derselben Zelle. Verteilung ≠ Kausalität: "
               "Aus diesen Verteilungen folgt kein Kausalnachweis und "
               "keine Wirkursache.", "",
               "Kontext ohne Wirkungsbehauptung: Ohne `--be-trail` ist "
               "BE_STOP = 0 erwartbar (Manifest §5.4); das ist Kontext "
               "zur Mechanik, keine gemessene Wirkung in diesen Zellen. "
               "Fehlende BE-Angaben stehen als „– (keine Angabe)“ und "
               "werden nicht als 0 gelesen.", ""]
    return linien


def _a31_diagnose_b_lines(zellen: Dict[tuple, dict],
                          tf_aggregate: Dict[tuple, dict],
                          vorhanden: Dict[str, set],
                          tf_liste: Sequence[str]) -> List[str]:
    """Diagnose (b): TF-Vergleich vor dem val-C1-Anker + Ticker-Einordnung."""
    linien = ["## A31 Diagnose (b): Timeframe- & Ticker-Vergleich", "",
              "Der val-Anker ist ein Netto-$ (kein Return %); jede Zeile nennt "
              "ihre Einheit. Die Auswahl (C0/C1, Timeframe) folgt allein dem "
              "vorregistrierten val-Verfahren – es erfolgt keine Auswahl "
              "und keine Parameteränderung nach test/oot.", "",
              "### val-Anker je Timeframe (Referenz, Netto-$)", ""]
    anker: Dict[str, object] = {}
    for tf in tf_liste:
        agg = tf_aggregate.get(("val", tf)) or {}
        anker[tf] = agg.get("net_pnl_usd") if agg else None
        linien.append(
            f"- val-Anker {tf}: Netto {_a31_signed_usd(agg.get('net_pnl_usd'))} "
            f"({_fmt(agg.get('trade_count'))} Trades, KO-Rate "
            f"{_a31_ko_text(agg)})")
    if ("1Hour" in anker and "15Min" in anker
            and anker["1Hour"] is not None and anker["15Min"] is not None):
        delta = float(anker["1Hour"]) - float(anker["15Min"])
        linien.append(
            f"- Δ val (1Hour − 15Min): Netto {_a31_signed_usd(delta)} "
            "(1Hour minus 15Min, mit Vorzeichen)")
    else:
        linien.append("- Δ val (1Hour − 15Min): keine Angabe "
                      "(mindestens ein val-Anker fehlt)")
    linien += ["", "### test/oot je Timeframe (Gegenüberstellung)", "",
               "| split | timeframe | Netto $ | Gross $ | Fees $ | Trades | "
               "KO-Rate |", "|---|---|---|---|---|---|---|"]
    for split in ("test", "oot"):
        for tf in tf_liste:
            agg = tf_aggregate.get((split, tf)) or {}
            linien.append(
                f"| {split} | {tf} | {_fmt_usd2(agg.get('net_pnl_usd'))} | "
                f"{_fmt_usd2(agg.get('gross_pnl_usd'))} | "
                f"{_fmt_usd2(agg.get('fees_usd'))} | "
                f"{_fmt(agg.get('trade_count'))} | {_a31_ko_text(agg)} |")
    linien += ["", "Es erfolgt keine Auswahl und keine Parameteränderung "
               "nach test/oot (kein Fischen auf den finalen Splits); die "
               "Gegenüberstellung dient nur der Diagnose.", "",
               "### OOT TF×Ticker (AAPL/AMZN je TF getrennt)", "",
               "| timeframe | ticker | Netto $ | Trades | KO-Rate |",
               "|---|---|---|---|---|"]
    for tf in tf_liste:
        for ticker in ("AAPL", "AMZN"):
            zelle = zellen.get(("oot", tf, ticker)) or {}
            linien.append(
                f"| {tf} | {ticker} | {_fmt_usd2(zelle.get('net_pnl_usd'))} | "
                f"{_fmt(zelle.get('trade_count'))} | {_a31_ko_text(zelle)} |")
    # TF-übergreifende Summe (M1): nur bei vollständigen Zellen beider
    # TFs/Ticker, ausdrücklich beschriftet (keine TF-Zelle); sonst keine
    # Teilsumme, sondern „keine Angabe (mindestens eine TF-Zelle fehlt)“.
    summen_vollstaendig_b, summen_b = _a31_oot_tf_summen(zellen, tf_liste)
    if summen_vollstaendig_b:
        summen_texte = [
            f"{ticker} Netto {_a31_signed_usd(summen_b[ticker]['net_pnl_usd'])}"
            for ticker in ("AAPL", "AMZN")]
        tf_summen_block = [
            "", "TF-übergreifend (Summe beider TFs, als TF-übergreifend "
            f"beschriftet): {summen_texte[0]}, {summen_texte[1]}. "
            "Maßgeblich getrennt bleiben die vier TF×Ticker-Zellen oben.", ""]
    else:
        tf_summen_block = [
            "", "TF-übergreifend: keine Angabe "
            "(mindestens eine TF-Zelle fehlt) – keine Angabe statt "
            "Hochrechnung. Maßgeblich getrennt bleiben die vier "
            "TF×Ticker-Zellen oben.", ""]
    linien += tf_summen_block + [
               "### Risikoticker auf test (NVDA/GOOG/V)", "",
               "| timeframe | ticker | Trades | KO-Rate | MaxDD Ø/Worst % | "
               "Fees/Trade $ |", "|---|---|---|---|---|---|"]
    risiko = []
    for tf in tf_liste:
        for ticker in ("NVDA", "GOOG", "V"):
            zelle = zellen.get(("test", tf, ticker)) or {}
            trade = zelle.get("trade_count")
            fees = zelle.get("fees_usd")
            if zelle and trade is not None and int(trade) > 0 and fees is not None:
                fee_str = f"{float(fees) / int(trade):.2f} $"
            else:
                fee_str = DASH
            linien.append(
                f"| {tf} | {ticker} | {_fmt(trade)} | {_a31_ko_text(zelle)} | "
                f"{_fmt_pct(zelle.get('mean_max_drawdown'))} / "
                f"{_fmt_pct(zelle.get('worst_max_drawdown'))} | {fee_str} |")
            ko = zelle.get("ko_count")
            if (zelle and trade is not None and int(trade) > 0 and ko is not None):
                risiko.append((int(ko) / int(trade), ticker, tf,
                               int(ko), int(trade)))
    if risiko:
        max_rate = max(r[0] for r in risiko)
        gewinner = [r for r in risiko if r[0] == max_rate]
        nennung = ", ".join(
            f"{r[1]} ({r[2]}, {r[3]}/{r[4]} = {r[0] * 100:.2f} %)"
            for r in gewinner)
        linien.append(
            f"- Rechnerisch höchste KO-Rate unter NVDA/GOOG/V auf test: "
            f"{nennung} – aus den Daten gerechnet, keine Auswahl.")
    else:
        linien.append("- Rechnerisch höchste KO-Rate unter NVDA/GOOG/V auf "
                      "test: keine Angabe (keine Zelle mit Trades).")
    uebrige = _ordered_tickers(sorted(
        set(vorhanden.get("test", set())) - {"NVDA", "GOOG", "V"}))
    linien.append(
        "- Übrige vorhandene test-Ticker "
        f"({', '.join(uebrige) if uebrige else 'keine'}) stehen vollständig "
        "in der Kennzahlenmatrix oben.")
    linien += [""]
    return linien


def _a31_check_output_paths(out_md: str, out_png: str,
                            dirs: Sequence[str],
                            runs_root: Optional[str]) -> None:
    """T31.30: Ausgabe darf nicht in einem Eingabe-eval/ oder unter runs/
    liegen – Fehler vor jeder Schreiboperation (Eingaben bleiben gleich)."""
    roots: List[str] = []

    def _add_wurzel(pfad: str) -> None:
        wurzel = os.path.realpath(str(pfad))
        if wurzel not in roots:
            roots.append(wurzel)

    _add_wurzel(runs_root if runs_root else os.path.join(HERE, "runs"))
    _add_wurzel(os.path.join(HERE, "runs"))
    eval_dirs = [os.path.realpath(str(d)) for d in dirs]
    for eval_dir in eval_dirs:
        # Nur bei der festen Struktur <runs>/<lauf>/eval ist der Großvater
        # eine runs-Wurzel; direkt übergebene Ordner (z. B. leerer Testordner)
        # dürfen keine Wurzel erfinden.
        if os.path.basename(eval_dir) == "eval":
            _add_wurzel(os.path.dirname(os.path.dirname(eval_dir)))
    for ausgabe in (out_md, out_png):
        ziel = os.path.realpath(str(ausgabe))
        for eval_dir in eval_dirs:
            try:
                gemeinsam = os.path.commonpath([ziel, eval_dir])
            except ValueError:
                gemeinsam = ""
            if gemeinsam == eval_dir:
                raise ValueError(
                    f"Ausgabepfad {ziel} liegt in einem Eingabe-eval/-Ordner "
                    f"({eval_dir}) – Abbruch vor jeder Schreiboperation")
        for wurzel in roots:
            try:
                gemeinsam = os.path.commonpath([ziel, wurzel])
            except ValueError:
                gemeinsam = ""
            if gemeinsam == wurzel:
                raise ValueError(
                    f"Ausgabepfad {ziel} liegt unter runs/ ({wurzel}) – "
                    "Abbruch vor jeder Schreiboperation")


def _a31_ausgangslage_lines() -> List[str]:
    """Pflichtbaustein 1: Ausgangslage & Eingriff (P6)."""
    return ["## A31 Ausgangslage & Eingriff", "",
            "Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, "
            "`--mid-mode v6 --mid-target-exit --mr-only`); der A29-Eingriff "
            "hängt acht kausale Verhältniswerte an den State (KO-Puffer/ATR, "
            "Restweg zur Mitte in ATR und in Roundtrip-Gebühren, SMA-Restweg, "
            "Restweg minus PnL, Haltedauer, Drawdown, Mitte-Fortschritt); "
            "Scheine 22x/30x/60x/80x bleiben Bestand.",
            "Vorregistriert und unverändert: BC-Warmstart `--bc-samples 20000 "
            "--bc-epochs 8 --bc-anchor 0.5`, `--a29-ratio` nur für C1, "
            "Seed 42, 100 Iterationen je C1-Lauf, OOT-Ticker AAPL+AMZN; "
            "keine Neuauswahl und keine Parameteränderung nach Sichtung "
            "von test/oot.",
            "R31.0-Status: Wiederherstellung der C1-Artefakte durch exakte "
            "Replikation nach Manifest-Abschnitt 2.1/2.3/2.4 (Smoke, "
            "Training, Eval); der Abgleich gegen die eingefrorenen Werte "
            "in Manifest §5.1 steht in §8 mit MATCH (alle 6 "
            "Split-Aggregate exakt) – dieser Bericht ersetzt die "
            "Frozen-Werte in §5.1/§8 nicht und rechnet nur mit den "
            "vorliegenden Eval-Artefakten.",
            "A31 selbst führt keine Trainingsläufe aus und verändert keine "
            "Parameter: Die Abschnitte unten sind eine rein diagnostische "
            "Auswertung der eingefrorenen C1-Eval-Artefakte auf val "
            "(Referenz), test und oot.", ""]


def _a31_wirkung_lines(tf_aggregate: Dict[tuple, dict],
                       tf_liste: Sequence[str]) -> List[str]:
    """Pflichtbaustein 2: Wirkungs-Text je Split×TF aus dem Netto-Vorzeichen."""
    linien = ["## A31 Wirkung auf test/oot", "",
              "Wirkungs-Text (nur Vorzeichen des jeweiligen "
              "Split×TF-Aggregats, mit Nennern in Klammern):"]
    for split in ("test", "oot"):
        for tf in tf_liste:
            agg = tf_aggregate.get((split, tf)) or {}
            netto = agg.get("net_pnl_usd")
            trades = _fmt(agg.get("trade_count"))
            if netto is None:
                linien.append(
                    f"- {split}/{tf} (Split×TF-Aggregat, {trades} Trades): "
                    f"Netto {DASH} – keine Angabe, keine Wirkungsaussage.")
            elif float(netto) > 0:
                linien.append(
                    f"- {split}/{tf} (Split×TF-Aggregat, {trades} Trades): "
                    f"Netto {_a31_signed_usd(netto)} – C1 hat auf diesem "
                    "Split×TF-Aggregat geholfen.")
            elif float(netto) < 0:
                linien.append(
                    f"- {split}/{tf} (Split×TF-Aggregat, {trades} Trades): "
                    f"Netto {_a31_signed_usd(netto)} – C1 hat auf diesem "
                    "Split×TF-Aggregat geschadet.")
            else:
                linien.append(
                    f"- {split}/{tf} (Split×TF-Aggregat, {trades} Trades): "
                    f"Netto {_a31_signed_usd(netto)} – C1 hat auf diesem "
                    "Split×TF-Aggregat weder geholfen noch geschadet.")
    linien += ["", "Die Vorzeichen stammen aus den jeweiligen "
               "Split×TF-Aggregaten (kein Fischen, keine Auswahl nach "
               "test/oot); die Ticker-Ebene steht in der Matrix oben.", ""]
    return linien


def _a31_bild_lines(tf_aggregate: Dict[tuple, dict],
                    prim: Optional[str],
                    tf_liste: Sequence[str]) -> List[str]:
    """Pflichtbaustein 3: Bild mit Einheiten/Vergleichsbezug (val-Anker)."""
    def _anker(tf: str) -> str:
        agg = tf_aggregate.get(("val", tf)) or {}
        return _a31_signed_usd(agg.get("net_pnl_usd"))
    anker_texte = ", ".join(
        f"{tf} {_anker(tf)}" for tf in tf_liste if tf in A31_TIMEFRAMES)
    return ["## A31 Bild mit Einheiten & Vergleichsbezug", "",
            "Das Bild `a29_comparison.png` (300 DPI, 3 Panels) zeigt "
            "Panel 1 als kumuliertes Netto je Serie in $ über exit_idx "
            "(Bars), Panel 2 Netto-PnL $, Gebühren $ und Gross $ je "
            "Gruppe `<split>:<Ticker>/<TF>` in $, Panel 3 Exit-Gründe "
            "in Trades (Anzahl) und Schein-Anteil in %. Achsen mit "
            "Einheiten: $, %, Trades, Bars.",
            f"Vergleichsbezug val-Anker (Netto-$): {anker_texte}. "
            "Panels 1–2 sind auf test und oot getrennt erweitert; "
            "Panel 3 behält den Primär-Split.",
            f"Panel 3: Basis-Split `{prim or DASH}` – Panel 3 behält den "
            "Primär-Split (oot > test > val); die test-Werte stehen "
            "zusätzlich in den Tabellen (die Grafikbasis wird benannt, "
            "nicht verschwiegen).", ""]


def _a31_mechanik_lines(zellen: Dict[tuple, dict],
                        vorhanden: Dict[str, set],
                        tf_liste: Sequence[str],
                        leverages: Sequence[float]) -> List[str]:
    """Pflichtbaustein 4: Bild-/Mechanik-Erklärung (gleichzeitiges Auftreten)."""
    vorhanden_zellen = []
    hundert_be_null = 0
    for split in ("test", "oot"):
        universum = set(A31_EXPECTED_TICKERS.get(split, ())) | vorhanden.get(split, set())
        for tf in tf_liste:
            for ticker in _ordered_tickers(sorted(universum)):
                zelle = zellen.get((split, tf, ticker)) or {}
                trade = zelle.get("trade_count")
                if not zelle or trade is None or int(trade) == 0:
                    continue
                vorhanden_zellen.append(zelle)
                c80 = _a31_cert80(zelle, leverages)
                be = zelle.get("be_stop_count")
                if c80 is not None and c80 == int(trade) and be is not None and int(be) == 0:
                    hundert_be_null += 1
    return ["## A31 Bild-/Mechanik-Erklärung", "",
            f"Gleichzeitig beobachtet (keine Ursache): In {hundert_be_null} "
            f"von {len(vorhanden_zellen)} test/oot-Zellen mit Trades "
            "beträgt der 80x-Anteil 100.00 % bei BE_STOP = 0 – Drawdown, "
            "KO-Rate und Fees/Trade stehen in derselben Zeile der "
            "Diagnose (a). Das beschreibt gleichzeitiges Auftreten von "
            "Konzentration und Verlustquellen, ohne dass daraus eine "
            "Ursache folgt.",
            "Zur Mechanik: Die Scheinwahl wird bei dieser Policy vom "
            "BC-Anker (`bc_anchor=0.5`) bzw. der Regel-Policy dominiert "
            "(Manifest §5.4) – die Ratio-Features ändern die Verteilung "
            "hier nicht nachweislich. Konzentriert sich die Wahl auf "
            "80x, treffen KO-Exits und die Ist-Gebührenlast (nominal "
            "20 $ Round-Trip je Trade, Ist-Werte in der Diagnose) die "
            "Zellen gemeinsam mit den dort gezeigten DD-/KO-Werten; "
            "MID_EXIT-Ziele können Gewinne begrenzen. Das ist eine "
            "Beschreibung des Zusammenspiels, kein Kausalnachweis aus "
            "der Verteilung.",
            "BE-Mechanik: Ohne `--be-trail` wird kein BE-Stop "
            "ausgelöst (BE_STOP = 0 ist hier erwartbar, Manifest §5.4) "
            "– ein nicht vorhandener BE-Stop kann einen Trade nicht "
            "vor KO schützen; ob ein BE-Stop geholfen hätte, misst "
            "dieser Bericht nicht. Grenzen der Aussage: Reine "
            "Verteilungen beweisen keine Ursache; Fees sind Ist-Werte "
            "(kein 20-$-Soll in den Zellen); jede Zelle hat nur wenige "
            "Serien (`series_count` steht in der Matrix).", ""]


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
    _a31_check_output_paths(out_md, out_png, dirs, runs_root)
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

    # A31 (P1): disjunkte C1-Zellen; Hinweise ändern `complete`/`missing`
    # des Bestands nicht (Pflichtartefakt-Lücken laufen über `missing`).
    (a31_zellen, a31_tf_agg, a31_hinweise, a31_ticker_vorhanden,
     a31_tfs, a31_c1_lauefe) = _a31_derive_cells(runs_data)
    a31_hinweise = (list(a31_hinweise)
                    + _a31_agg_hinweise(a31_zellen, a31_tf_agg,
                                          a31_ticker_vorhanden, a31_tfs)
                    + _a31_csv_hinweise(a31_c1_lauefe, a31_zellen)
                    + _a31_exit_hinweise(a31_zellen, a31_ticker_vorhanden,
                                         a31_tfs))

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

    # A31 (P5, F1): Panels 1–2 split-erweitert (test/oot, getrennt), Panel 3
    # behält den Primär-Split. Die Bestands-Schlüssel `series_curves`/
    # `panel2` im Rückgabedict bleiben unverändert (T29.67/T29.68).
    # M2 (Rücklauf): die A31-Plotdaten kommen nur aus den gefilterten
    # C1-Läufen (`a31_c1_lauefe`: a29_ratio=True + disjunkt), nicht aus
    # allen runs_data – ein mitentdeckter C0-Lauf darf die A31-Grafik
    # nicht verfälschen (Bestandsschlüssel oben bleiben unberührt).
    a31_plot_splits = [s for s in ("test", "oot") if s in splits_vorhanden]
    if not a31_plot_splits and prim:
        a31_plot_splits = [prim]
    serien_kurven_a31 = (_series_curves(a31_c1_lauefe, prim, None,
                                        splits=a31_plot_splits)
                         if a31_plot_splits else {})
    panel2_a31 = (_panel2_groups(a31_c1_lauefe, prim, splits=a31_plot_splits)
                  if a31_plot_splits else [])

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

    linien += _a31_ausgangslage_lines() + [""]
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

    linien += _a31_matrix_lines(a31_zellen, a31_tf_agg,
                                  a31_ticker_vorhanden, a31_tfs) + [""]
    linien += _a31_quellen_lines() + [""]
    linien += _a31_proben_lines(a31_hinweise) + [""]
    linien += _a31_diagnose_a_lines(a31_zellen, a31_ticker_vorhanden, a31_tfs,
                                    leverages, a31_hinweise) + [""]
    linien += _a31_diagnose_b_lines(a31_zellen, a31_tf_agg,
                                    a31_ticker_vorhanden, a31_tfs) + [""]
    linien += _a31_wirkung_lines(a31_tf_agg, a31_tfs) + [""]
    linien += _a31_bild_lines(a31_tf_agg, prim, a31_tfs) + [""]
    linien += _a31_mechanik_lines(a31_zellen, a31_ticker_vorhanden, a31_tfs,
                                  leverages) + [""]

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
    linien += ["", "### A31-Lücken und -Hinweise", ""]
    if a31_hinweise:
        for hinweis in a31_hinweise:
            linien.append(f"- {hinweis}")
    else:
        linien.append("- Keine A31-Lücken: alle erwarteten Zellen vorhanden "
                      "und alle Summenproben ohne Abweichung.")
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
    kurven_summary_a31 = {
        label: {"ticker": daten["ticker"], "timeframe": daten["timeframe"],
                "split": daten.get("split"),
                "points": [(int(x), float(y)) for x, y in daten["points"]],
                "final": float(daten["final"]), "run": daten["run"]}
        for label, daten in serien_kurven_a31.items()}
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(linien) + "\n")

    achsen = _make_plot(serien_kurven_a31, panel2_a31, exit_counts, exit_other,
                        certs, out_png)
    return {"complete": complete, "missing": missing,
            "not_evaluated": not_evaluated,
            "eval_dir": dirs[0] if dirs else None, "eval_dirs": dirs,
            "runs": run_names,
            "md": out_md, "png": out_png, "panel_count": 3,
            "axes_labels": achsen, "splits": splits_vorhanden,
            "expected_splits": list(EXPECTED_SPLITS),
            "run_name": ", ".join(run_names) if run_names else DASH,
            "series_curves": kurven_summary,
            "a31_cells": {f"{s}|{tf}|{t}": dict(c)
                          for (s, tf, t), c in a31_zellen.items()},
            "a31_tf_aggs": {f"{s}|{tf}": dict(c)
                            for (s, tf), c in a31_tf_agg.items()},
            "a31_hints": list(a31_hinweise),
            "a31_gaps": list(a31_hinweise),
            "series_curves_a31": kurven_summary_a31,
            "panel2_a31": panel2_a31,
            "panel3_basis_split": prim,
            "primary_split": prim,
            "a31_plot_splits": list(a31_plot_splits),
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
