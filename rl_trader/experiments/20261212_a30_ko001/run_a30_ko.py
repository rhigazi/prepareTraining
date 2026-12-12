"""Voll-Lauf A30 (Paket P5): misst alle Rohdateien und schreibt die CSVs.

Standard: Daten-Root wie in ``ko_data.resolve_raw_dir`` aufgeloest,
Ausgabe nach ``results/`` relativ zu diesem Skript (nicht zum Aufruf-CWD),
Manifest als ``data_manifest.json`` im Experimentverzeichnis. Die
Inventur laeuft vollstaendig vor dem Schreiben (fail-closed, T30.33);
das Manifest enthaelt keine Wall-Clock und keine absoluten Pfade
(Voraussetzung fuer Determinismus, T30.32).

Aufruf (Repo-Root)::

    python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py
    python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py \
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
import ko_measure as km
import ko_survival as survival


EXPERIMENT_DIR = Path(__file__).resolve().parent
CONFIG_VERSION = "a30_ko001-config-v1"
CONVENTIONS_VERSION = "a30_ko001-conventions-v1"

PER_ENTRY_FILENAME = "a30_per_entry.csv"
PRIMARY_FILENAME = "a30_summary_primary.csv"
BY_TICKER_FILENAME = "a30_summary_by_ticker.csv"
POOLED_BARS_FILENAME = "a30_summary_pooled_bars.csv"
SURVIVAL_PRIMARY_FILENAME = "a30_survival_primary.csv"
SURVIVAL_BY_TICKER_HORIZONS_FILENAME = "a30_survival_by_ticker_horizons.csv"

SURVIVAL_PRIMARY_FIELDS = ("leverage", "timeframe", "direction") + survival.KM_FIELDS
SURVIVAL_BY_TICKER_HORIZONS_FIELDS = (
    ("ticker", "timeframe", "direction", "leverage")
    + tuple(f"survival_{horizon}" for horizon in survival.HORIZONS)
    + ("median_survival",)
)


def _inventory(raw_dir, expected_filenames):
    """Inventur der erwarteten Dateien; produktiv exakt die 27er-Matrix."""
    expected_filenames = tuple(expected_filenames)
    if expected_filenames == kd.EXPECTED_FILENAMES:
        return kd.inventory_raw_data(raw_dir)

    raw_dir = Path(raw_dir)
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"raw_data-Verzeichnis nicht gefunden: {raw_dir}")
    present = {path.name for path in raw_dir.glob("*.csv") if path.is_file()}
    expected = set(expected_filenames)
    missing = sorted(expected - present)
    unexpected = sorted(present - expected)
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"fehlende Datei(en): {missing}")
        if unexpected:
            details.append(f"unerwartete Datei(en): {unexpected}")
        raise kd.KoDataError(
            f"Inventurfehler in {raw_dir}: " + "; ".join(details)
        )

    entries = []
    for filename in expected_filenames:
        path = raw_dir / filename
        series = kd.load_series(path)
        entries.append(
            kd.RawFileInventory(
                filename=filename,
                ticker=series.ticker,
                timeframe=series.timeframe,
                rows_raw=series.rows_raw,
                rows_dropped_nat=series.rows_dropped_nat,
                rows_dropped_duplicate_t=series.rows_dropped_duplicate_t,
                n_bars=series.n_bars,
                first_timestamp=series.t[0],
                last_timestamp=series.t[-1],
                sha256=kd._sha256_file(path),
            )
        )
    return entries


def _group_records(records, fields):
    groups = {}
    for record in records:
        key = tuple(record[field] for field in fields)
        groups.setdefault(key, []).append(record)
    return groups


def _survival_rows(records, summary_rows, group_fields, table_fields):
    groups = _group_records(records, group_fields)
    rows = []
    for summary_row in summary_rows:
        key = tuple(summary_row[field] for field in group_fields)
        table = survival.kaplan_meier_table(
            survival.observations_from_records(groups[key])
        )
        if table_fields is None:
            horizons = survival.survival_at_horizons(table)
            row = {field: summary_row[field] for field in group_fields}
            for horizon in survival.HORIZONS:
                row[f"survival_{horizon}"] = horizons[horizon]
            row["median_survival"] = survival.median_survival(table)
            rows.append(row)
        else:
            for km_row in table:
                row = {field: summary_row[field] for field in group_fields}
                row.update(km_row)
                rows.append(row)
    return rows


def _write_csv(path, fieldnames, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _build_manifest(entries):
    return {
        "config_version": CONFIG_VERSION,
        "conventions_version": CONVENTIONS_VERSION,
        "n_files": len(entries),
        "total_rows_raw": sum(entry.rows_raw for entry in entries),
        "total_rows_dropped_nat": sum(
            entry.rows_dropped_nat for entry in entries
        ),
        "total_rows_dropped_duplicate_t": sum(
            entry.rows_dropped_duplicate_t for entry in entries
        ),
        "total_n_bars": sum(entry.n_bars for entry in entries),
        "files": [entry.to_dict() for entry in entries],
    }


def run_a30(raw_dir, output_dir, manifest_path, expected_filenames=kd.EXPECTED_FILENAMES):
    """Inventur, Messung, Aggregation und Schreiben in einem Lauf.

    Die Inventur (und damit jede Validierung der Rohdaten) schlaegt fehl,
    bevor das Ausgabeverzeichnis angelegt oder etwas geschrieben wird.
    ``expected_filenames`` ist nur fuer Tests parametrisierbar; produktiv
    gilt die 27er-Matrix aus ``ko_data``.
    """
    raw_dir = Path(raw_dir)
    entries = _inventory(raw_dir, expected_filenames)

    records = []
    for entry in entries:
        series = kd.load_series(raw_dir / entry.filename)
        records.extend(
            km.measure_entries(
                series.t,
                series.o,
                series.h,
                series.l,
                series.timeframe,
                ticker=series.ticker,
            )
        )

    primary = agg.summarize_primary(records)
    by_ticker = agg.summarize_by_ticker(records)
    pooled_bars = agg.summarize_pooled_bars(records)
    survival_primary = _survival_rows(
        records,
        primary,
        ("leverage", "timeframe", "direction"),
        survival.KM_FIELDS,
    )
    survival_horizons = _survival_rows(
        records,
        by_ticker,
        ("ticker", "timeframe", "direction", "leverage"),
        None,
    )
    manifest = _build_manifest(entries)

    output_dir = Path(output_dir)
    manifest_path = Path(manifest_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / PER_ENTRY_FILENAME, km.PER_ENTRY_FIELDS, records)
    _write_csv(output_dir / PRIMARY_FILENAME, agg.PRIMARY_FIELDS, primary)
    _write_csv(output_dir / BY_TICKER_FILENAME, agg.BY_TICKER_FIELDS, by_ticker)
    _write_csv(output_dir / POOLED_BARS_FILENAME, agg.POOLED_BARS_FIELDS, pooled_bars)
    _write_csv(
        output_dir / SURVIVAL_PRIMARY_FILENAME,
        SURVIVAL_PRIMARY_FIELDS,
        survival_primary,
    )
    _write_csv(
        output_dir / SURVIVAL_BY_TICKER_HORIZONS_FILENAME,
        SURVIVAL_BY_TICKER_HORIZONS_FIELDS,
        survival_horizons,
    )
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")

    return {
        "raw_dir": raw_dir,
        "output_dir": output_dir,
        "manifest_path": manifest_path,
        "n_files": len(entries),
        "n_per_entry": len(records),
        "n_primary": len(primary),
        "n_by_ticker": len(by_ticker),
        "n_pooled_bars": len(pooled_bars),
        "n_survival_primary": len(survival_primary),
        "n_survival_by_ticker_horizons": len(survival_horizons),
        "total_n_bars": manifest["total_n_bars"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="A30-Voll-Lauf: KO-Dauer je Hebel ueber alle Rohdateien."
    )
    parser.add_argument(
        "--data-root",
        default=None,
        help="Daten-Root mit raw_data/ (Standard: Aufloesung wie ko_data).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=EXPERIMENT_DIR / "results",
        help="Ausgabeverzeichnis der CSVs (Standard: results/ neben diesem Skript).",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=EXPERIMENT_DIR / "data_manifest.json",
        help="Pfad des Daten-Manifests (Standard: data_manifest.json im Experimentverzeichnis).",
    )
    args = parser.parse_args(argv)

    try:
        raw_dir = kd.resolve_raw_dir(args.data_root)
        result = run_a30(
            raw_dir=raw_dir,
            output_dir=args.output_dir,
            manifest_path=args.manifest,
        )
    except (kd.KoDataError, FileNotFoundError, ValueError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1

    print(f"Dateien: {result['n_files']}")
    print(f"Per-Entry-Zeilen: {result['n_per_entry']}")
    print(f"Primaer-Summary-Zeilen: {result['n_primary']}")
    print(f"Summary je Ticker-Zeilen: {result['n_by_ticker']}")
    print(f"Gepoolte Summary-Zeilen: {result['n_pooled_bars']}")
    print(f"Survival primaer-Zeilen: {result['n_survival_primary']}")
    print(f"Survival-Horizonte je Ticker-Zeilen: {result['n_survival_by_ticker_horizons']}")
    print(f"Ausgabe: {result['output_dir']}")
    print(f"Manifest: {result['manifest_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
