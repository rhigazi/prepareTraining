"""Full run A30b (E4): measure all raw files, write CSVs + manifest.

Fail-closed: the raw-data inventory runs completely before anything is
written. Overwrite guard: if any target file exists and ``--overwrite`` is
not given, the run aborts with ``FileExistsError`` before writing.
Outputs are written relative to this script (or ``--output-dir``), the
manifest carries no wall-clock and no absolute paths (determinism).

    python3 rl_trader/experiments/20261213_a30b_ko_timing/run_a30b_timing.py
    python3 rl_trader/experiments/20261213_a30b_ko_timing/run_a30b_timing.py \
        --data-root <pfad-mit-raw_data>
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import ko_aggregate as agg
import ko_data as kd
import ko_exit_rules as exitrules
import ko_potential_curves as pot
import ko_reversal as rev
import ko_timing_measure as tm


EXPERIMENT_DIR = Path(__file__).resolve().parent
CONFIG_VERSION = "a30b_ko_timing-config-v1"
CONVENTIONS_VERSION = "a30b_ko_timing-conventions-v1"

PER_ENTRY_FILENAME = "a30b_per_entry.csv"
PRIMARY_FILENAME = "a30b_summary_primary.csv"
BY_TICKER_FILENAME = "a30b_summary_by_ticker.csv"
REVERSAL_FILENAME = "a30b_reversal_summary.csv"
REVERSAL_BY_TICKER_FILENAME = "a30b_reversal_by_ticker.csv"
POTENTIAL_FILENAME = "a30b_potential_curves.csv"
EXIT_FILENAME = "a30b_exit_rules.csv"
OUTPUT_FILENAMES = (
    PER_ENTRY_FILENAME, PRIMARY_FILENAME, BY_TICKER_FILENAME,
    REVERSAL_FILENAME, REVERSAL_BY_TICKER_FILENAME, POTENTIAL_FILENAME,
    EXIT_FILENAME,
)
PER_ENTRY_FIELDS = (
    tm.TIMING_FIELDS + rev.REVERSAL_FIELDS + pot.POTENTIAL_FIELDS
    + tuple(pot.horizon_field(h) for h in pot.HORIZONS_BARS)
    + exitrules.EXIT_FIELDS
)


def _write_csv(path, fieldnames, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _build_manifest(entries, session_by_file):
    return {
        "config_version": CONFIG_VERSION,
        "conventions_version": CONVENTIONS_VERSION,
        "n_files": len(entries),
        "total_rows_raw": sum(e.rows_raw for e in entries),
        "total_rows_dropped_nat": sum(e.rows_dropped_nat for e in entries),
        "total_rows_dropped_duplicate_t": sum(e.rows_dropped_duplicate_t for e in entries),
        "total_n_bars": sum(e.n_bars for e in entries),
        "atr": {"period": rev.ATR_PERIOD,
                "method": "causal mean TR over last up-to-period bars ending at entry; "
                          "prev close if c present, else prev open proxy; min_periods=1"},
        "turn": {"turn_k": rev.TURN_K, "reversal_pct": rev.REVERSAL_PCT,
                 "reversal_atr_mult": rev.REVERSAL_ATR_MULT,
                 "rule": "retracement >= reversal_pct*entry AND >= reversal_atr_mult*ATR(entry), "
                         "or turn_k bars without new favourable extreme; data-end <k unconfirmed"},
        "session_hours_per_day_method": "median bars per present UTC date * timeframe_minutes / 60, per ticker/timeframe",
        "session_hours_per_day": session_by_file,
        "thresholds": {
            "bars": list(agg.BARS_THRESHOLDS),
            "trading_hours": list(agg.HOURS_THRESHOLDS),
            "trading_days_calendar": list(agg.DAYS_CAL_THRESHOLDS),
            "trading_days_session": list(agg.DAYS_SESS_THRESHOLDS),
        },
        "potential_e6": {
            "thresholds_pct": list(pot.THRESHOLDS_PCT),
            "thresholds_ko_mult": list(pot.THRESHOLDS_KO_MULT),
            "horizons_bars": list(pot.HORIZONS_BARS),
            "end_price": "close[end_idx] if c column present, else open[end_idx] proxy (per-entry end_price_source)",
            "gross_note": "mfe_leveraged_pct_gross/giveback_leveraged_pct_gross are hypothetical gross upper bounds without costs/spread/exit timing, not realisable averages",
            "window": "[entry..ko_idx] for KO entries, [entry..N-1] for censored entries; horizon MFE capped at ko_idx",
        },
        "exit_e7": {
            "giveback_pct": exitrules.GIVEBACK_PCT,
            "giveback_atr_mult": exitrules.GIVEBACK_ATR_MULT,
            "rule": "causal: adverse move from running extreme (bars i..t-1) at bar t >= max(giveback_pct*entry, giveback_atr_mult*ATR14(entry)); "
                    "exit price = adverse extreme of trigger bar; KO bar excluded (KO precedence, passive KO = -100% gross certificate)",
            "max_hold_candidates_bars": list(exitrules.MAX_HOLD_CANDIDATES),
            "max_hold_ko_share_target": exitrules.MAX_HOLD_KO_SHARE_TARGET,
            "max_hold_rule": "largest candidate with cumulative KO share <= target, else smallest candidate",
            "gross_note": "all E7 returns are gross without fees/spread; ex-post MFE is a labelled upper bound only, never a rule input",
        },
        "outputs": list(OUTPUT_FILENAMES),
        "files": [e.to_dict() for e in entries],
    }


def run_a30b(raw_dir, output_dir, manifest_path,
             expected_filenames=kd.EXPECTED_FILENAMES, overwrite=False):
    raw_dir = Path(raw_dir)
    output_dir = Path(output_dir)
    manifest_path = Path(manifest_path)
    targets = [output_dir / name for name in OUTPUT_FILENAMES] + [manifest_path]
    if not overwrite:
        existing = [str(p) for p in targets if p.exists()]
        if existing:
            raise FileExistsError(
                "Zielartefakte existieren bereits (Overwrite-Guard, --overwrite noetig): "
                + ", ".join(sorted(existing)))

    entries = kd.inventory_raw_data(raw_dir, tuple(expected_filenames))

    records = []
    session_by_file = {}
    for entry in entries:
        series = kd.load_series(raw_dir / entry.filename)
        session_hours = tm.compute_session_hours_per_day(series.t, series.timeframe)
        session_by_file[entry.filename] = session_hours
        extremes = tm.build_extreme_tables(series.h, series.l)
        timing = tm.measure_timing_entries(
            series.t, series.o, series.h, series.l, series.timeframe,
            ticker=series.ticker, session_hours_per_day=session_hours,
            extremes=extremes)
        reversed_records = rev.enrich_reversal(
            timing, series.t, series.o, series.h, series.l, c=series.c,
            extremes=extremes)
        potential_records = pot.enrich_potential(
            reversed_records, series.o, series.h, series.l, c=series.c,
            extremes=extremes)
        records.extend(exitrules.enrich_exit_rules(
            potential_records, series.o, series.h, series.l, c=series.c,
            extremes=extremes))

    primary = agg.summarize_primary(records)
    by_ticker = agg.summarize_by_ticker(records)
    reversal_primary = agg.summarize_reversal_primary(records)
    reversal_by_ticker = agg.summarize_reversal_by_ticker(records)
    potential_curves = agg.summarize_potential_curves(records)
    exit_rules = agg.summarize_exit_rules(records)
    manifest = _build_manifest(entries, session_by_file)

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / PER_ENTRY_FILENAME, PER_ENTRY_FIELDS, records)
    _write_csv(output_dir / PRIMARY_FILENAME, agg.PRIMARY_FIELDS, primary)
    _write_csv(output_dir / BY_TICKER_FILENAME, agg.BY_TICKER_FIELDS, by_ticker)
    _write_csv(output_dir / REVERSAL_FILENAME, agg.REVERSAL_PRIMARY_FIELDS, reversal_primary)
    _write_csv(output_dir / REVERSAL_BY_TICKER_FILENAME, agg.REVERSAL_BY_TICKER_FIELDS, reversal_by_ticker)
    _write_csv(output_dir / POTENTIAL_FILENAME, agg.POTENTIAL_CURVE_FIELDS, potential_curves)
    _write_csv(output_dir / EXIT_FILENAME, agg.EXIT_RULE_FIELDS, exit_rules)
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")

    return {
        "raw_dir": raw_dir, "output_dir": output_dir, "manifest_path": manifest_path,
        "n_files": len(entries), "n_per_entry": len(records),
        "n_primary": len(primary), "n_by_ticker": len(by_ticker),
        "n_reversal_primary": len(reversal_primary),
        "n_reversal_by_ticker": len(reversal_by_ticker),
        "n_potential_curves": len(potential_curves),
        "n_exit_rules": len(exit_rules),
        "total_n_bars": manifest["total_n_bars"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="A30b-Voll-Lauf: KO-Handelszeiten & Peak-/Reversal-Fenster.")
    parser.add_argument("--data-root", default=None,
                        help="Daten-Root mit raw_data/ (Standard: wie ko_data).")
    parser.add_argument("--output-dir", type=Path, default=EXPERIMENT_DIR / "results",
                        help="Ausgabeverzeichnis (Standard: results/ neben diesem Skript).")
    parser.add_argument("--manifest", type=Path, default=EXPERIMENT_DIR / "data_manifest.json",
                        help="Manifest-Pfad (Standard: data_manifest.json im Experimentverzeichnis).")
    parser.add_argument("--overwrite", action="store_true",
                        help="Existierende Zielartefakte explizit ueberschreiben.")
    args = parser.parse_args(argv)
    try:
        raw_dir = kd.resolve_raw_dir(args.data_root)
        result = run_a30b(raw_dir=raw_dir, output_dir=args.output_dir,
                          manifest_path=args.manifest, overwrite=args.overwrite)
    except (kd.KoDataError, FileNotFoundError, FileExistsError, ValueError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    print(f"Dateien: {result['n_files']}")
    print(f"Per-Entry-Zeilen: {result['n_per_entry']}")
    print(f"Primaer-Zeilen: {result['n_primary']}")
    print(f"Je-Ticker-Zeilen: {result['n_by_ticker']}")
    print(f"Reversal primaer-Zeilen: {result['n_reversal_primary']}")
    print(f"Reversal je Ticker-Zeilen: {result['n_reversal_by_ticker']}")
    print(f"Potential-Curves-Zeilen (E6): {result['n_potential_curves']}")
    print(f"Exit-Rules-Zeilen (E7): {result['n_exit_rules']}")
    print(f"Ausgabe: {result['output_dir']}")
    print(f"Manifest: {result['manifest_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
