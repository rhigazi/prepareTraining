"""A30b report (package E5): reads ONLY the generated CSVs + manifest.

Generates ``reports/a30b_timing_report.md`` and
``reports/a30b_timing_overview.png`` (300 DPI). No re-measurement: every
number comes from ``results/*.csv`` / ``data_manifest.json`` and carries
its denominator (``n_einstiege`` for shares, ``n_ko`` for KO-only
location values, confirmed-KO subset for turn lags).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


EXPERIMENT_DIR = Path(__file__).resolve().parent
TF_ORDER = ("5Min", "15Min", "1Hour")
DIRECTIONS = ("long", "short")
LEVERAGES = (20, 30, 40, 50)
HELDOUT_TICKERS = ("AAPL", "NVDA", "GOOG", "V")

PRIMARY_FILENAME = "a30b_summary_primary.csv"
BY_TICKER_FILENAME = "a30b_summary_by_ticker.csv"
REVERSAL_FILENAME = "a30b_reversal_summary.csv"
REVERSAL_BY_TICKER_FILENAME = "a30b_reversal_by_ticker.csv"
PER_ENTRY_FILENAME = "a30b_per_entry.csv"
POTENTIAL_FILENAME = "a30b_potential_curves.csv"
EXIT_FILENAME = "a30b_exit_rules.csv"


def _read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _f(row, field):
    value = row.get(field)
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt(value, digits=1):
    if value is None:
        return "–"
    text = f"{float(value):.{digits}f}"
    return text.replace(".", ",").rstrip("0").rstrip(",") if digits else text


def _pct(value, digits=2):
    if value is None:
        return "–"
    return f"{float(value) * 100:.{digits}f}".replace(".", ",") + " %"


def _int(value):
    if value is None:
        return "–"
    return f"{int(float(value)):,}".replace(",", ".")


def _median(values):
    vals = [float(v) for v in values if v is not None and v != ""]
    return float(np.median(vals)) if vals else None


def _key(row):
    return (int(float(row["leverage"])), row["timeframe"], row["direction"])


def _sort_rows(rows):
    order = {tf: i for i, tf in enumerate(TF_ORDER)}
    return sorted(rows, key=lambda r: (order.get(r["timeframe"], 99),
                                       r["direction"], int(float(r["leverage"]))))


def _make_figure(primary_by_key, reversal_by_key, path):
    fig, axes = plt.subplots(3, 2, figsize=(12, 10), sharex=True)
    x = np.arange(len(LEVERAGES))
    width = 0.35
    for row_idx, tf in enumerate(TF_ORDER):
        for col_idx, direction in enumerate(DIRECTIONS):
            ax = axes[row_idx][col_idx]
            to_mfe, mfe_to_ko = [], []
            for lev in LEVERAGES:
                rev = reversal_by_key.get((lev, tf, direction), {})
                to_mfe.append(_f(rev, "trading_hours_to_mfe_median_ko"))
                mfe_to_ko.append(_f(rev, "trading_hours_mfe_to_ko_median_ko"))
            def clean(vals):
                return [0.0 if v is None else v for v in vals]
            ax.bar(x - width / 2, clean(to_mfe), width, label="bis MFE (Median, nur KO)")
            ax.bar(x + width / 2, clean(mfe_to_ko), width, label="MFE -> KO (Median, nur KO)")
            ax.set_xticks(x, [str(v) for v in LEVERAGES])
            ax.set_title(f"{tf} · {direction}")
            ax.set_ylabel("Handelsstunden")
            ax.grid(axis="y", alpha=0.3)
    axes[0][0].legend(fontsize=8)
    for ax in axes[-1]:
        ax.set_xlabel("Hebel")
    fig.suptitle("A30b: Handelsstunden bis MFE und von MFE bis KO (Median, nur KO-Fälle)")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def _make_decision_figure(potential_rows, path):
    """E6 figure: leverage curve, threshold curve, holding-time curve.

    Rows: (1) median MFE (underlying, all entries) over leverage with KO
    share on twin axis, (2) reachability shares over underlying %
    thresholds, (3) mean horizon MFE over trading hours. Columns are the
    timeframes; direction is encoded by colour/position or linestyle.
    """
    summary = {(int(float(r["leverage"])), r["timeframe"], r["direction"]): r
               for r in potential_rows
               if r.get("record_type") == "summary" and r.get("group_level") == "primary"}
    time_rows = [r for r in potential_rows if r.get("record_type") == "time_curve"]
    fig, axes = plt.subplots(3, 3, figsize=(15, 13))
    thresh_fields = ["anteil_mfe_ge_0_5pct", "anteil_mfe_ge_1_0pct",
                     "anteil_mfe_ge_2_0pct", "anteil_mfe_ge_3_0pct"]
    thresh_x = [0.5, 1.0, 2.0, 3.0]
    for col_idx, tf in enumerate(TF_ORDER):
        # Row 1: potential vs leverage
        ax = axes[0][col_idx]
        x = np.arange(len(LEVERAGES))
        width = 0.35
        for j, direction in enumerate(DIRECTIONS):
            vals = [_f(summary.get((lev, tf, direction), {}),
                       "mfe_underlying_pct_median_all") for lev in LEVERAGES]
            ax.bar(x + (j - 0.5) * width, [0.0 if v is None else v for v in vals],
                   width, label=direction)
        ax.set_xticks(x, [str(v) for v in LEVERAGES])
        ax.set_title(f"{tf}: Potenzial vs. Hebel")
        ax.set_ylabel("Med. MFE Basiswert % (alle Einstiege)")
        ax.grid(axis="y", alpha=0.3)
        ax2 = ax.twinx()
        for direction, marker in (("long", "o"), ("short", "s")):
            vals = []
            for lev in LEVERAGES:
                share = _f(summary.get((lev, tf, direction), {}), "ko_share")
                vals.append(None if share is None else share * 100)
            ax2.plot(x, vals, marker=marker, linestyle="--", label=f"KO {direction} %")
        ax2.set_ylabel("KO-Anteil % (von n_einstiege)")
        # Row 2: threshold reachability
        ax = axes[1][col_idx]
        for lev in LEVERAGES:
            for direction, ls in (("long", "-"), ("short", "--")):
                row = summary.get((lev, tf, direction), {})
                ys = []
                for field in thresh_fields:
                    v = _f(row, field)
                    ys.append(None if v is None else v * 100)
                ax.plot(thresh_x, ys, marker="o", linestyle=ls,
                        label=f"{lev}x {direction}")
        ax.set_title(f"{tf}: Erreichbarkeit (Anteil von n_einstiege)")
        ax.set_xlabel("Basiswert-Schwelle %")
        ax.set_ylabel("Anteil %")
        ax.grid(alpha=0.3)
        # Row 3: holding-time curve
        ax = axes[2][col_idx]
        for lev in (20, 50):
            for direction, ls in (("long", "-"), ("short", "--")):
                pts = [r for r in time_rows
                       if int(float(r["leverage"])) == lev and r["timeframe"] == tf
                       and r["direction"] == direction]
                pts.sort(key=lambda r: float(r["horizon_trading_hours"] or 0))
                xs = [_f(r, "horizon_trading_hours") for r in pts]
                ys = [_f(r, "mfe_horizon_mean_all") for r in pts]
                ax.plot(xs, ys, marker="o", linestyle=ls, label=f"{lev}x {direction}")
        ax.set_xscale("log")
        ax.set_title(f"{tf}: Mittl. MFE ueber Haltedauer")
        ax.set_xlabel("Handelsstunden (Horizont)")
        ax.set_ylabel("Mittl. MFE Basiswert % (alle)")
        ax.grid(alpha=0.3, which="both")
    axes[0][0].legend(fontsize=8, title="Richtung")
    axes[1][0].legend(fontsize=7, ncol=2, title="Hebel x Richtung")
    axes[2][0].legend(fontsize=8, title="Hebel x Richtung")
    fig.suptitle("A30b-E6: Entscheidungskurven Maximal-Potenzial bis KO (ohne Kosten, Brutto-Obergrenzen)")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def _make_exit_figure(exit_rows, path):
    """E7 figure: cum. KO over max_hold caps, capped-MFE over caps, paired rule advantage."""
    curve = [r for r in exit_rows if r.get("record_type") == "max_hold_curve"]
    summary = {(int(float(r["leverage"])), r["timeframe"], r["direction"]): r
               for r in exit_rows
               if r.get("record_type") == "summary" and r.get("group_level") == "primary"}
    fig, axes = plt.subplots(3, 3, figsize=(15, 13))
    for col_idx, tf in enumerate(TF_ORDER):
        for row_idx, (field, ylabel) in enumerate((
            ("cum_ko_share", "Kumul. KO-Anteil % (von n_einstiege)"),
            ("mfe_capped_underlying_median_all", "Med. gedeckeltes MFE Basis % (alle)"),
        )):
            ax = axes[row_idx][col_idx]
            for lev in LEVERAGES:
                for direction, ls in (("long", "-"), ("short", "--")):
                    pts = [r for r in curve
                           if int(float(r["leverage"])) == lev and r["timeframe"] == tf
                           and r["direction"] == direction]
                    pts.sort(key=lambda r: float(r["max_hold_bars"] or 0))
                    xs = [_f(r, "max_hold_bars") for r in pts]
                    ys = [_f(r, field) for r in pts]
                    ys = [None if v is None else v * (100 if row_idx == 0 else 1) for v in ys]
                    ax.plot(xs, ys, marker="o", linestyle=ls, label=f"{lev}x {direction}")
            ax.set_xscale("log")
            ax.set_title(f"{tf}: {ylabel.split('(')[0].strip()}")
            ax.set_ylabel(ylabel)
            ax.grid(alpha=0.3, which="both")
        axes[0][col_idx].set_xlabel("max_hold Kerzen (Stützstellen)")
        axes[1][col_idx].set_xlabel("max_hold Kerzen (Stützstellen)")
        ax = axes[2][col_idx]
        x = np.arange(len(LEVERAGES)); width = 0.35
        for j, direction in enumerate(DIRECTIONS):
            vals = [_f(summary.get((lev, tf, direction), {}),
                       "paired_diff_leveraged_median_all") for lev in LEVERAGES]
            ax.bar(x + (j - 0.5) * width, [0.0 if v is None else v for v in vals],
                   width, label=direction)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(x, [str(v) for v in LEVERAGES])
        ax.set_title(f"{tf}: Rule-Vorteil vs. passiv (Median, Hebel-%)")
        ax.set_xlabel("Hebel")
        ax.set_ylabel("Med. gepaarte Differenz Hebel-% (alle)")
        ax.grid(axis="y", alpha=0.3)
    axes[0][0].legend(fontsize=7, ncol=2, title="Hebel x Richtung")
    axes[2][0].legend(fontsize=8, title="Richtung")
    fig.suptitle("A30b-E7: max_hold-Kurven & kausale Giveback-Exits (brutto, ohne Kosten)")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def _oot_section(results_dir, reversal_by_ticker):
    """Out-of-ticker check: held-out tickers vs rest.

    Preferred source is the per-entry CSV (pooled medians over KO entries);
    fallback is the median of ticker medians from the by-ticker reversal
    summary, explicitly labelled as such.
    """
    per_entry = Path(results_dir) / PER_ENTRY_FILENAME
    lines = [
        "Verglichen werden die zurückgehaltenen Ticker "
        + ", ".join(HELDOUT_TICKERS)
        + " gegen die übrigen Ticker (AMZN, DIA, JNJ, JPM, MSFT — "
          "maßgeblich ist die Ticker-Spalte je Zeile). "
          "Kenngröße: `trading_hours_mfe_to_ko`, nur KO-Fälle.",
        "",
    ]
    if per_entry.is_file() and per_entry.stat().st_size > 0:
        pooled: dict[tuple, list] = {}
        with per_entry.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if str(row.get("ko")).lower() != "true":
                    continue
                held = row["ticker"] in HELDOUT_TICKERS
                key = (row["timeframe"], row["direction"], held)
                pooled.setdefault(key, []).append(row.get("trading_hours_mfe_to_ko"))
        lines.append("Quelle: `a30b_per_entry.csv`, gepoolte Mediane über KO-Fälle (Nenner je Zelle angegeben).")
        lines.append("")
        lines.append("| TF | Richtung | Median MFE->KO Handelsstunden (Held-out, nKO) | Median MFE->KO Handelsstunden (Rest, nKO) |")
        lines.append("|---|---|---:|---:|")
        for tf in TF_ORDER:
            for direction in DIRECTIONS:
                h = pooled.get((tf, direction, True), [])
                r = pooled.get((tf, direction, False), [])
                lines.append(
                    f"| {tf} | {direction} | {_fmt(_median(h))} ({_int(len(h))}) "
                    f"| {_fmt(_median(r))} ({_int(len(r))}) |")
        return lines
    lines.append("Fallback (keine `a30b_per_entry.csv`): Median der Ticker-Mediane aus "
                 "`a30b_reversal_by_ticker.csv` je TF × Richtung.")
    lines.append("")
    lines.append("| TF | Richtung | Held-out (Ticker-Mediane) | Rest (Ticker-Mediane) |")
    lines.append("|---|---|---:|---:|")
    for tf in TF_ORDER:
        for direction in DIRECTIONS:
            held_vals = [_f(r, "trading_hours_mfe_to_ko_median_ko") for r in reversal_by_ticker
                         if r["timeframe"] == tf and r["direction"] == direction
                         and r["ticker"] in HELDOUT_TICKERS and _f(r, "n_ko")]
            rest_vals = [_f(r, "trading_hours_mfe_to_ko_median_ko") for r in reversal_by_ticker
                         if r["timeframe"] == tf and r["direction"] == direction
                         and r["ticker"] not in HELDOUT_TICKERS and _f(r, "n_ko")]
            lines.append(f"| {tf} | {direction} | {_fmt(_median(held_vals))} | {_fmt(_median(rest_vals))} |")
    return lines


def make_report(results_dir, manifest_path, reports_dir):
    results_dir = Path(results_dir); reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    primary = _sort_rows(_read_csv(results_dir / PRIMARY_FILENAME))
    reversal = _sort_rows(_read_csv(results_dir / REVERSAL_FILENAME))
    by_ticker = _read_csv(results_dir / BY_TICKER_FILENAME) \
        if (results_dir / BY_TICKER_FILENAME).is_file() else []
    reversal_by_ticker = _read_csv(results_dir / REVERSAL_BY_TICKER_FILENAME) \
        if (results_dir / REVERSAL_BY_TICKER_FILENAME).is_file() else []
    potential_rows = _read_csv(results_dir / POTENTIAL_FILENAME) \
        if (results_dir / POTENTIAL_FILENAME).is_file() else []
    exit_rows = _read_csv(results_dir / EXIT_FILENAME) \
        if (results_dir / EXIT_FILENAME).is_file() else []
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    primary_by_key = {_key(r): r for r in primary}
    reversal_by_key = {_key(r): r for r in reversal}
    _make_figure(primary_by_key, reversal_by_key, reports_dir / "a30b_timing_overview.png")

    lines = []
    lines.append("# A30b: KO-Handelszeiten & Peak-/Reversal-Fenster (ko_timing) – Report (E5)")
    lines.append("")
    lines.append(f"Konfigurationsversion: `{manifest.get('config_version')}`; "
                 f"Konventionsversion: `{manifest.get('conventions_version')}`. "
                 "Dieser Report liest ausschliesslich die Ergebnis-CSVs und das Manifest; "
                 "es wurde nichts neu gemessen. Jede Kennzahl fuehrt ihren Nenner "
                 "(`n_einstiege` fuer Anteile, `n_ko` fuer Lagewerte nur ueber KO-Faelle).")
    lines.append("")

    # 1 Datenlage
    lines.append("## 1. Datenlage")
    lines.append("")
    files = manifest.get("files", [])
    lines.append(f"- Dateien: **{manifest.get('n_files', len(files))}**, Bars gesamt: "
                 f"**{_int(manifest.get('total_n_bars'))}**, Rohzeilen: **{_int(manifest.get('total_rows_raw'))}**, "
                 f"Drops NaT/Duplikat: **{manifest.get('total_rows_dropped_nat', 0)}/{manifest.get('total_rows_dropped_duplicate_t', 0)}**.")
    lines.append("")
    lines.append("| Zeitrahmen | Ticker (Dateien) | Bars | Zeitraum (erster bis letzter Zeitstempel) | Drops NaT/Duplikat |")
    lines.append("|---|---|---:|---|---:|")
    for tf in TF_ORDER:
        tfiles = [f for f in files if f["timeframe"] == tf]
        if not tfiles:
            continue
        tickers = ", ".join(f["ticker"] for f in tfiles)
        bars = sum(int(f["n_bars"]) for f in tfiles)
        first = min(f["first_timestamp"] for f in tfiles)
        last = max(f["last_timestamp"] for f in tfiles)
        drops = f"{sum(int(f.get('rows_dropped_nat',0)) for f in tfiles)}/{sum(int(f.get('rows_dropped_duplicate_t',0)) for f in tfiles)}"
        lines.append(f"| {tf} | {tickers} | {_int(bars)} | {first} bis {last} | {drops} |")
    lines.append("")
    lines.append("**Wichtig:** Die Zeitrahmen decken unterschiedliche Kalenderzeitraeume ab "
                 "(5Min ab 2026-09-29, 15Min ab 2026-07-20, 1Hour ab 2025-09-17, jeweils bis 2026-11-04) "
                 "— Unterschiede zwischen Zeitrahmen mischen Zeitraum/Regime mit und sind kein reiner TF-Effekt.")
    lines.append("")

    # 2 Methode
    turn = manifest.get("turn", {})
    atr_info = manifest.get("atr", {})
    lines.append("## 2. Methode und Konventionen")
    lines.append("")
    lines.append("- **Einstieg:** hypothetisch zum Open jeder Kerze, Long/Short getrennt, Hebel 20/30/40/50, "
                 "reine Preisbarriere `1/Hebel` (Long: `low <= entry*(1-1/Hebel)`; Short: `high >= entry*(1+1/Hebel)`, Gleichheit zaehlt). "
                 "Keine Gebuehren/Spread/SL/TP/Zertifikatslogik; keine Aenderung an `env.py`/`train_rl.py`/`eval_rl.py`.")
    lines.append("- **Kerzen:** `bars_to_ko = ko_idx - entry_idx + 1` (KO in der Einstiegskerze = 1).")
    lines.append("- **Handelsminuten/-stunden:** `ko_trading_min = bars_to_ko * TF-Minuten` (5/15/60), "
                 "`ko_trading_hours = ko_trading_min / 60`. Aktive Handelszeit ohne Nacht-/Wochenendluecken.")
    lines.append("- **Handelstage (kalendarisch):** `trading_days_calendar` = Anzahl eindeutiger UTC-Daten vorhandener Bars in `[entry..ko]` "
                 "(Einstiegstag zaehlt als 1; Wochenende ohne Bars zaehlt nicht).")
    lines.append(f"- **Handelstage (Session-normiert):** `trading_days_session = ko_trading_hours / session_hours_per_day`. "
                 f"`session_hours_per_day` je Ticker/TF aus den Daten: {manifest.get('session_hours_per_day_method', 'Median Bars je UTC-Datum * TF-Minuten / 60')} "
                 "(Werte im Manifest, Feld `session_hours_per_day`).")
    lines.append("- **Kalender-Minuten:** `elapsed_min` wie in A30 (inkl. Nacht/Wochenende) bleibt Vergleichswert, damit die Abweichung "
                 "Kalenderzeit vs. aktive Handelszeit sichtbar bleibt.")
    lines.append(f"- **MFE (retrospektiv):** guenstigstes Extrem im Fenster `[entry..ko_idx]` (KO) bzw. `[entry..Datenende]` (zensiert): "
                 "Long = hoechstes High, Short = tiefstes Low, erster Index bei Gleichstand. `mfe_pct` in %, "
                 f"`mfe_atr` normiert durch kausalen ATR({atr_info.get('period')} am Einstieg ({atr_info.get('method', '')}). "
                 "`bars_to_mfe`/`trading_hours_to_mfe` ab Einstieg bis zum Extrem (inklusive Kerzenzaehlung wie `bars_to_ko`).")
    lines.append("- **Reversal-Fenster:** `bars_mfe_to_ko = ko_idx - mfe_idx` (Intervall, 0 moeglich), entsprechend Handelsstunden- und "
                 "Tage-Intervallfelder (kalendarisch = Datumswechsel in `(mfe..ko]`, 0 am selben Tag). Nur KO-Faelle.")
    lines.append(f"- **Bestaetigter Wendepunkt (retrospektive Auswertung, KEIN Feature):** "
                 f"K={turn.get('turn_k')} Folgekerzen ohne neues guenstiges Extrem ODER Ruecklauf vom Extrem >= "
                 f"{turn.get('reversal_pct')} x Entry UND >= {turn.get('reversal_atr_mult')} x ATR(Einstieg) "
                 f"({turn.get('rule', '')}). Am Datenende mit weniger als K Folgekerzen bleibt der Turn unbestaetigt. "
                 "Die Suche endet an `ko_idx` — Turns nach dem KO zaehlen nicht.")
    lines.append("- **Nenner:** Anteile immer ueber `n_einstiege`; Lagewerte nur ueber KO-Faelle (`n_ko`), Turn-Lags nur ueber "
                 "bestaetigte KO-Faelle. Zensierte Faelle bleiben zensiert. Ueberlappende hypothetische Einstiege sind deskriptiv, "
                 "keine unabhaengigen Trades. OHLC statt Tick: Bruchzeitpunkt/Minuten sind Obergrenzen innerhalb der Kerze.")
    lines.append("")

    # 3 Grafik
    lines.append("## 3. Grafik")
    lines.append("")
    lines.append("![Handelsstunden bis MFE und MFE bis KO](a30b_timing_overview.png)")
    lines.append("")
    lines.append("**Abbildung 1 – `a30b_timing_overview.png`:** Je TF × Richtung (6 Teilbilder) gruppierte Balken je Hebel: "
                 "Median Handelsstunden Einstieg->MFE und MFE->KO, nur KO-Faelle (Nenner je Gruppe in den Tabellen 4/5). "
                 "Mediansummanden sind nicht additiv — die Balken sind getrennt zu lesen, ihre Summe ist kein exakter Median bis KO.")
    lines.append("")

    # 4 Kerntabellen Handelszeiten
    lines.append("## 4. Kerntabellen Handelszeiten (24 Primaergruppen)")
    lines.append("")
    lines.append("Median/p25/p75 nur KO-Faelle; Anteile ueber alle Einstiege. Quelle: `a30b_summary_primary.csv`.")
    lines.append("")
    lines.append("| Hebel | TF | Richtung | n | nKO | KO-Anteil | Med. Handelsstunden | p25–p75 Handelsstunden | Med. Kalendertage | Med. Sessiontage | Anteil KO <=8h | Anteil KO <=1 Kalendertag |")
    lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in primary:
        lines.append(
            f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_einstiege'))} "
            f"| {_int(_f(r,'n_ko'))} | {_pct(_f(r,'ko_share'))} | {_fmt(_f(r,'ko_trading_hours_median'))} "
            f"| {_fmt(_f(r,'ko_trading_hours_p25'))}–{_fmt(_f(r,'ko_trading_hours_p75'))} "
            f"| {_fmt(_f(r,'trading_days_calendar_median'))} | {_fmt(_f(r,'trading_days_session_median'), 2)} "
            f"| {_pct(_f(r,'anteil_ko_trading_hours_le_8'))} | {_pct(_f(r,'anteil_ko_trading_days_calendar_le_1'))} |")
    lines.append("")

    # 5 Reversal
    lines.append("## 5. Kerntabelle Peak-/Reversal-Fenster (nur KO-Fälle)")
    lines.append("")
    lines.append("Alle Lagewerte nur KO-Faelle (Nenner `n_ko` je Zeile); Turn-Anteil bezogen auf `n_ko`. Quelle: `a30b_reversal_summary.csv`.")
    lines.append("")
    lines.append("| Hebel | TF | Richtung | nKO | Med. MFE % | Med. MFE in ATR | Med. Kerzen bis MFE | Med. Handelsstunden bis MFE | Med. Handelsstunden MFE->KO | p25 MFE->KO | Turn bestaetigt (Anteil von nKO) | davon Retracement (nKO) |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in reversal:
        lines.append(
            f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_ko'))} "
            f"| {_fmt(_f(r,'mfe_pct_median_ko'), 2)} | {_fmt(_f(r,'mfe_atr_median_ko'), 2)} "
            f"| {_fmt(_f(r,'bars_to_mfe_median_ko'))} | {_fmt(_f(r,'trading_hours_to_mfe_median_ko'))} "
            f"| {_fmt(_f(r,'trading_hours_mfe_to_ko_median_ko'))} | {_fmt(_f(r,'trading_hours_mfe_to_ko_p25_ko'))} "
            f"| {_pct(_f(r,'anteil_turn_confirmed_ko'))} | {_int(_f(r,'n_turn_retracement_ko'))} |")
    lines.append("")

    # 6 OOT
    lines.append("## 6. Ticker-Einordnung & Out-of-Ticker-Check")
    lines.append("")
    lines.extend(_oot_section(results_dir, reversal_by_ticker))
    lines.append("")
    if by_ticker:
        lines.append("Ticker-Details (216 Gruppen) stehen in `a30b_summary_by_ticker.csv` / "
                     "`a30b_reversal_by_ticker.csv` (je Gruppe `n_einstiege`/`n_ko` als Nenner). "
                     "Der OOT-Vergleich oben duerfte keine gegensaetzliche Zeitstruktur zeigen: "
                     "das MFE->KO-Fenster muss in beiden Ticker-Mengen in derselben Groessenordnung liegen, "
                     "sonst ist die Exit-Regel tickerabhaengig und nicht uebertragbar.")
        lines.append("")

    # 7 max_hold & Exit
    lines.append("## 7. Empfehlungen: max_hold & Exit nach dem Peak (Kandidaten, keine Strategie-Aussage)")
    lines.append("")
    lines.append("Ableitung aus den gemessenen Verteilungen (Tabelle 4/5):")
    lines.append("- **Kandidat `max_hold` (Handelsstunden):** `ko_trading_hours_p25` je Gruppe — wer bei diesem Wert hart aussteigt, "
                 "haette bei rund einem Viertel der eventualen KO-Faelle schon vor dem KO geschlossen (p25 der KO-Verteilung, "
                 "Nenner `n_ko`); der Median (`ko_trading_hours_median`) ist die weichere Obergrenze (Haelfte). "
                 "Als CT (Kalendertage) gilt `trading_days_calendar_p25` analog. Welcher Perzentilwert taugt, entscheidet die "
                 "Env-/Kostenrechnung (A29/A32), nicht A30b.")
    lines.append("- **Exit nach dem Peak:** Das verbleibende Fenster MFE->KO ist die Obergrenze fuer einen verzögerten Exit nach dem "
                 "Extrem: `trading_hours_mfe_to_ko_p25_ko` (25 % der KO-Faelle knocken schon innerhalb dieses Fensters nach dem Peak) "
                 "ist die enge, der Median die weiche Kandidaten-Schranke fuer ein Exit-Limit nach bestaetigtem Turn. "
                 "Ein Exit muss am Turn-Bestaetigungsbalken (`bars_mfe_to_turn`, in der Reversal-CSV) ansetzen koennen — "
                 "das MFE selbst ist retrospektiv und kein handelbares Signal.")
    lines.append("")
    lines.append("| Hebel | TF | Richtung | nKO | Kandidat max_hold p25 (Handelsstunden) | Median bis KO (Handelsstunden) | Kandidat Exit-Fenster nach Peak p25 MFE->KO (Handelsstunden) | Median MFE->KO (Handelsstunden) |")
    lines.append("|---:|---|---|---:|---:|---:|---:|---:|")
    for r in primary:
        rev_r = reversal_by_key.get(_key(r), {})
        lines.append(
            f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_ko'))} "
            f"| {_fmt(_f(r,'ko_trading_hours_p25'))} | {_fmt(_f(r,'ko_trading_hours_median'))} "
            f"| {_fmt(_f(rev_r,'trading_hours_mfe_to_ko_p25_ko'))} | {_fmt(_f(rev_r,'trading_hours_mfe_to_ko_median_ko'))} |")
    lines.append("")

    # 8 E6 Entscheidungskurven
    if potential_rows:
        pot_primary = _sort_rows([r for r in potential_rows
                                  if r.get("record_type") == "summary"
                                  and r.get("group_level") == "primary"])
        pot_ticker = [r for r in potential_rows
                      if r.get("record_type") == "summary"
                      and r.get("group_level") == "by_ticker"]
        pot_time = [r for r in potential_rows if r.get("record_type") == "time_curve"]
        _make_decision_figure(potential_rows, reports_dir / "a30b_decision_curves.png")
        pot_info = manifest.get("potential_e6", {})
        lines.append("## 8. E6: Entscheidungskurven — Maximal-Potenzial bis KO (ohne Kosten) & Realitätscheck")
        lines.append("")
        lines.append("Fenster je Einstieg: `[entry..ko_idx]` bei KO, `[entry..Datenende]` bei Zensur. "
                     "`mfe_underlying_pct` = maximaler günstiger Basiswert-Ausschlag in % ab Entry-Open (Long: max High, Short: min Low, ≥0). "
                     "`mfe_leveraged_pct_gross = Hebel × mfe_underlying_pct` ist eine **theoretische Brutto-Obergrenze ohne Kosten/Spread/Exit-Timing** — "
                     "kein realisierbarer Durchschnitts-Scheinwert bei passivem Halten bis zum KO (dort ist der Schein an der reinen Barriere wertlos). "
                     f"Endpreis für Giveback: {pot_info.get('end_price', 'Close/Proxy des End-Bars laut Manifest')}. "
                     "Alle Lagewerte unten sind getrennt als **alle Einstiege** (Nenner `n_einstiege`) und **nur KO-Fälle** (Nenner `n_ko`) ausgewiesen; "
                     "Schwellen-Anteile immer über `n_einstiege`. Zeitrahmen decken unterschiedliche Kalenderzeiträume ab (Abschnitt 1) — "
                     "keine Kosten, keine Spreads, keine Zertifikatslogik in E6.")
        lines.append("")
        lines.append("![E6 Entscheidungskurven](a30b_decision_curves.png)")
        lines.append("")
        lines.append("**Abbildung 2 – `a30b_decision_curves.png` (300 DPI):** Reihe 1: medianes MFE (Basiswert %, alle Einstiege) über dem Hebel "
                     "(Balken je Richtung) plus KO-Anteil (Linien, % von `n_einstiege`). Reihe 2: Anteil der Einstiege (% von `n_einstiege`), die mindestens "
                     "die Basiswert-Schwelle erreichen (Linien Hebel × Richtung). Reihe 3: mittleres Horizont-MFE (alle) über Handelsstunden "
                     "(nur Hebel 20/50 zur Lesbarkeit; alle Hebel stehen als Kurvenpunkte in der CSV, kumulierte KO-Anteile in Tabelle E6-3).")
        lines.append("")
        lines.append("### E6-1: Potenzial & Giveback je Primärgruppe (24)")
        lines.append("")
        lines.append("| Hebel | TF | Richtung | n | nKO | KO-Anteil | Med. MFE Basis % (alle) | Med. MFE Basis % (nur KO) | Med. MFE brutto Hebel-% (alle) | Med. Giveback Basis % (alle) | Med. Giveback brutto Hebel-% (alle) | Med. Verhältnis MFE/KO-Distanz (alle) |")
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in pot_primary:
            lines.append(
                f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_einstiege'))} "
                f"| {_int(_f(r,'n_ko'))} | {_pct(_f(r,'ko_share'))} | {_fmt(_f(r,'mfe_underlying_pct_median_all'), 2)} "
                f"| {_fmt(_f(r,'mfe_underlying_pct_median_ko'), 2)} | {_fmt(_f(r,'mfe_leveraged_pct_gross_median_all'), 1)} "
                f"| {_fmt(_f(r,'giveback_underlying_pct_median_all'), 2)} | {_fmt(_f(r,'giveback_leveraged_pct_gross_median_all'), 1)} "
                f"| {_fmt(_f(r,'mfe_vs_ko_ratio_median_all'), 2)} |")
        lines.append("")
        lines.append("### E6-2: Erreichbarkeit (Anteil von `n_einstiege`, bei dem das MFE die Schwelle bis KO/Datenende erreicht)")
        lines.append("")
        lines.append("| Hebel | TF | Richtung | n | >=1,0 % Basis | >=2,0 % Basis | >=0,50× KO-Distanz | >=1,00× KO-Distanz |")
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|")
        for r in pot_primary:
            lines.append(
                f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_einstiege'))} "
                f"| {_pct(_f(r,'anteil_mfe_ge_1_0pct'))} | {_pct(_f(r,'anteil_mfe_ge_2_0pct'))} "
                f"| {_pct(_f(r,'anteil_mfe_ge_0_50x_ko_dist'))} | {_pct(_f(r,'anteil_mfe_ge_1_00x_ko_dist'))} |")
        lines.append("")
        lines.append("### E6-3: Zeitkurve (mittleres Horizont-MFE und kumulierter KO-Anteil, Nenner `n_einstiege`)")
        lines.append("")
        lines.append("| TF | Richtung | Horizont Kerzen | Horizont Handelsstunden | n | Mittl. MFE % Lev20 (alle) | Mittl. MFE % Lev50 (alle) | Kumul. KO % Lev20 | Kumul. KO % Lev50 |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        time_by_key = {(int(float(r["leverage"])), r["timeframe"], r["direction"],
                        int(float(r["horizon_bars"]))): r
                       for r in pot_time if r.get("horizon_bars") not in (None, "")}
        horizons = sorted({int(float(r["horizon_bars"])) for r in pot_time
                           if r.get("horizon_bars") not in (None, "")})
        for tf in TF_ORDER:
            for direction in DIRECTIONS:
                for horizon in horizons:
                    r20 = time_by_key.get((20, tf, direction, horizon), {})
                    r50 = time_by_key.get((50, tf, direction, horizon), {})
                    lines.append(
                        f"| {tf} | {direction} | {horizon} | {_fmt(_f(r20,'horizon_trading_hours'))} "
                        f"| {_int(_f(r20,'n_einstiege'))} | {_fmt(_f(r20,'mfe_horizon_mean_all'), 2)} "
                        f"| {_fmt(_f(r50,'mfe_horizon_mean_all'), 2)} | {_pct(_f(r20,'cum_ko_share'))} "
                        f"| {_pct(_f(r50,'cum_ko_share'))} |")
        lines.append("")
        if pot_ticker:
            vals = [_f(r, "mfe_underlying_pct_median_all") for r in pot_ticker
                    if int(float(r["leverage"])) == 50 and r["timeframe"] == "1Hour"
                    and r["direction"] == "short"]
            if vals:
                lines.append(f"Ticker-Übersicht (216 Gruppen in `a30b_potential_curves.csv`, `group_level=by_ticker`): "
                             f"Für 50x/1Hour/Short reicht der Median des MFE (Basiswert %, alle Einstiege) über die 9 Ticker "
                             f"von {_fmt(min(vals), 2)} % bis {_fmt(max(vals), 2)} % (Nenner je Ticker `n_einstiege` in der CSV).")
                lines.append("")
        lines.append("**Realitätscheck:** Passives Halten bis zum KO endet an der reinen Barriere (Basiswert −`100/Hebel` % zum Entry) — "
                     "die Brutto-MFE-Werte oben wären nur mit aktivem Exit am günstigsten Punkt realisierbar und sind deshalb Obergrenzen, "
                     "keine Erwartungswerte. Der Giveback zeigt, wie viel vom Peak bis KO/Datenende wieder verloren geht; "
                     "hohe Ziel-Schwellen (E6-2) werden umso seltener erreicht und dort, wo sie erreicht werden, typischerweise "
                     "erst nach längerer Haltedauer mit gleichzeitig steigendem kumulierten KO-Anteil (E6-3).")
        lines.append("")

    # 9 E7 Exit- & Haltedauer-Regeln
    if exit_rows:
        exit_primary = _sort_rows([r for r in exit_rows
                                   if r.get("record_type") == "summary"
                                   and r.get("group_level") == "primary"])
        _make_exit_figure(exit_rows, reports_dir / "a30b_exit_rules_curves.png")
        e7_info = manifest.get("exit_e7", {})
        lines.append("## 9. E7: Konkrete Exit- & Haltedauer-Regeln für A29/A32")
        lines.append("")
        lines.append(f"**Kausale Giveback-Regel (brutto, ohne Kosten/Spreads):** Das laufende günstige Extrem wird nur aus Kerzen bis `t-1` gebildet; "
                     f"am Balken `t` löst ein Rücklauf vom Extrem ≥ `{e7_info.get('giveback_pct')}` × Entry **und** ≥ `{e7_info.get('giveback_atr_mult')}` × ATR14(Einstieg) "
                     f"den Exit zum ungünstigsten Preis des Trigger-Balkens aus (Long: Low, Short: High — OHLC-konservativ). "
                     "Der KO-Balken ist von der Suche ausgenommen (KO hat Vorrang; passiver KO = −100 % Brutto-Scheinwert an der reinen Barriere). "
                     "Zensierte Fälle ohne Trigger enden am Datenende. **max_hold-Policy:** größte Stützstelle (1/5/20/60/240 Kerzen) mit kumuliertem "
                     f"KO-Anteil ≤ `{e7_info.get('max_hold_ko_share_target')}` (Anteil von `n_einstiege`), sonst kleinste Stützstelle — eine dokumentierte "
                     "Kandidaten-Policy für A29/A32, kein Optimalitätsnachweis. Alle Anteile über `n_einstiege`, KO-Teilmengen-Nenner (`n_ko`) explizit benannt.")
        lines.append("")
        lines.append("![E7 Exit- und Haltedauer-Kurven](a30b_exit_rules_curves.png)")
        lines.append("")
        lines.append("**Abbildung 3 – `a30b_exit_rules_curves.png` (300 DPI):** Reihe 1–2: kumulierter KO-Anteil bzw. medianes gedeckeltes MFE "
                     "(Basiswert %, alle) über den max_hold-Stützstellen je Hebel × Richtung. Reihe 3: mediane gepaarte Differenz "
                     "Giveback-Regel minus passiv (Brutto Hebel-%) je Hebel.")
        lines.append("")
        lines.append("### E7-1: Entscheidungsmatrix max_hold (Primärgruppen)")
        lines.append("")
        lines.append("| Hebel | TF | Richtung | n | nKO | Empfohlene max_hold Kerzen | = Handelsstunden | Kumul. KO bei Cap | Vermiedene KO (Anteil von n) | Med. gedeckeltes MFE Basis % bei Cap (alle) | Median ungenutztes Potenzial Basis % (alle) |")
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in exit_primary:
            lines.append(
                f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_einstiege'))} "
                f"| {_int(_f(r,'n_ko'))} | {_int(_f(r,'recommended_max_hold_bars'))} "
                f"| {_fmt(_f(r,'recommended_max_hold_trading_hours'))} | {_pct(_f(r,'rec_cum_ko_share'))} "
                f"| {_pct(_f(r,'rec_anteil_ko_avoided_all'))} | {_fmt(_f(r,'rec_mfe_capped_underlying_median_all'), 2)} "
                f"| {_fmt(_f(r,'rec_unused_potential_median_all'), 2)} |")
        lines.append("")
        lines.append("### E7-2: Kausale Giveback-Regel vs. passives Halten (brutto, ohne Kosten)")
        lines.append("")
        lines.append("| Hebel | TF | Richtung | n | Early-Exit Anteil (von n) | Early vor KO (Anteil von nKO) | KO nach Regel (von n) | Med. Ergebnis Regel Hebel-% (alle) | Med. Ergebnis passiv Hebel-% (alle) | Med. gepaarte Diff. Hebel-% (alle) | Regel schlägt passiv (von n) | Ex-post Obergrenze Med. Hebel-% (alle, nur Referenz) |")
        lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in exit_primary:
            lines.append(
                f"| {_int(_f(r,'leverage'))} | {r['timeframe']} | {r['direction']} | {_int(_f(r,'n_einstiege'))} "
                f"| {_pct(_f(r,'anteil_early_exit_all'))} | {_pct(_f(r,'anteil_early_exit_before_ko_ko'))} "
                f"| {_pct(_f(r,'anteil_ko_after_rule_all'))} | {_fmt(_f(r,'e7_ret_leveraged_median_all'), 1)} "
                f"| {_fmt(_f(r,'e7_passive_ret_leveraged_median_all'), 1)} "
                f"| {_fmt(_f(r,'paired_diff_leveraged_median_all'), 1)} "
                f"| {_pct(_f(r,'anteil_rule_beats_passive_all'))} | {_fmt(_f(r,'expost_mfe_leveraged_median_all'), 1)} |")
        lines.append("")
        lines.append("**Risiko-Hinweis:** Höchste Hebel und 1Hour/Short bleiben auch mit Regel die KO-gefährdetsten Gruppen (siehe Tabellen: "
                     "hoher `n_ko`-Anteil, frühe Caps, großer Abstand zur ex-post Obergrenze). Die Giveback-Ergebnisse sind Brutto-Werte — "
                     "Gebühren/Spreads würden frühe Exits belasten und sind in A29/A32 zu modellieren, nicht hier. "
                     "Zeitrahmen decken unterschiedliche Kalenderzeiträume ab (Abschnitt 1); max_hold-/Exit-Werte sind je TF getrennt zu übernehmen, "
                     "nicht über Zeitrahmen zu mitteln. Die Regeln sind Kandidaten für A29/A32-Tests (kausal, nur Information bis `t`), keine validierte Strategie.")
        lines.append("")

    # 10 Grenzen & Repro
    lines.append("## 10. Grenzen und Reproduzierbarkeit")
    lines.append("")
    lines.append("- OHLC statt Tick, reine Barriere ohne Spread/Gebuehren/Zertifikatslogik, ueberlappende Einstiege, "
                 "unterschiedliche Zeitraume je TF, Datenende-Zensur (s. Abschnitt 2). Retrospektive MFE-/Turn-Spalten sind "
                 "Auswertung/Labels — niemals Modell-Features (Look-Ahead-Verbot).")
    lines.append("- Artefakte: `results/a30b_per_entry.csv`, `a30b_summary_primary.csv`, `a30b_summary_by_ticker.csv`, "
                 "`a30b_reversal_summary.csv`, `a30b_reversal_by_ticker.csv`, `a30b_potential_curves.csv` (E6), "
                 "`a30b_exit_rules.csv` (E7), `data_manifest.json`, `reports/a30b_timing_report.md`, "
                 "`reports/a30b_timing_overview.png`, `reports/a30b_decision_curves.png` (E6), "
                 "`reports/a30b_exit_rules_curves.png` (E7).")
    lines.append("- Befehle (Repo-Root `prepareTraining`):")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \\")
    lines.append("  -s rl_trader/experiments/20261213_a30b_ko_timing/tests -p 'test_*.py' -v")
    lines.append("python3 rl_trader/experiments/20261213_a30b_ko_timing/run_a30b_timing.py")
    lines.append("python3 rl_trader/experiments/20261213_a30b_ko_timing/make_a30b_report.py")
    lines.append("```")
    lines.append("")
    lines.append("Zweiter Lauf in ein separates `--output-dir`/`--manifest` erzeugt byte-identische CSVs/Manifest "
                 "(Determinismus-Test in `tests/test_e4_aggregate.py`); ohne `--overwrite` bricht der Lauf "
                 "mit `FileExistsError` ab, statt Artefakte zu ueberschreiben.")
    lines.append("")

    report_path = reports_dir / "a30b_timing_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"report": report_path, "figure": reports_dir / "a30b_timing_overview.png"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="A30b-Report aus den Ergebnis-CSVs erzeugen.")
    parser.add_argument("--results-dir", type=Path, default=EXPERIMENT_DIR / "results")
    parser.add_argument("--manifest", type=Path, default=EXPERIMENT_DIR / "data_manifest.json")
    parser.add_argument("--reports-dir", type=Path, default=EXPERIMENT_DIR / "reports")
    args = parser.parse_args(argv)
    try:
        out = make_report(args.results_dir, args.manifest, args.reports_dir)
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    print(f"Report: {out['report']}")
    print(f"Grafik: {out['figure']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
