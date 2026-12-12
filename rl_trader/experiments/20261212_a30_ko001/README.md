# A30: Zeit bis zum Knockout je Hebel (`20261212_a30_ko001`)

Deskriptives Experiment (Pakete P1–P5): hypothetischer Einstieg zum Open
jeder Kerze, Long/Short getrennt, reine Preisbarriere mit Abstand
`1/Hebel` für Hebel 20/30/40/50 auf allen 27 Rohdateien
(9 Ticker × `5Min`/`15Min`/`1Hour` aus `raw_data/` im Projekt-Root).
Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py`; die Module hier
importieren keinen Env-/Torch-Code.

## Startbefehle (Repo-Root `/content/prepareTraining`)

Tests (alle Pakete P1–P5):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/20261212_a30_ko001/tests -p 'test_*.py' -v
```

Voll-Lauf über alle 27 Dateien (Ergebnisse nach `results/` relativ zum
Skript, Manifest `data_manifest.json` in diesem Verzeichnis):

```bash
python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py
# optional mit explizitem Daten-Root (Verzeichnis mit raw_data/):
python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py --data-root <pfad>
```

Der Lauf ist fail-closed: Eine unvollständige Inventur (fehlende oder
zusätzliche Datei, fehlende Pflichtspalte, ungültige OHLC) bricht vor
dem Schreiben von Summary/Report ab — es entstehen keine Teil-Artefakte.

## Ausgaben

- `results/a30_per_entry.csv` — ein Record je Einstieg × Richtung ×
  Hebel (432.000 Zeilen im Vollbestand).
- `results/a30_summary_primary.csv` — Hebel × Zeitrahmen × Richtung (24).
- `results/a30_summary_by_ticker.csv` — zusätzlich je Ticker (216).
- `results/a30_summary_pooled_bars.csv` — Hebel × Richtung über alle
  Zeitrahmen, nur Kerzen-Kennzahlen (8).
- `results/a30_survival_primary.csv` — Kaplan-Meier-Langformat je
  Primärgruppe × Kerze `k`.
- `results/a30_survival_by_ticker_horizons.csv` — Überlebenswerte an
  Horizonten 1/5/20/60 + Median-Überleben je Ticker-Gruppe (216).
- `data_manifest.json` — Dateiliste mit Hash/Zeilen/Zeitraum,
  Konfigurations-/Konventionsversion; keine Wall-Clock, keine absoluten
  Pfade (Determinismus).

## Module

- `ko_data.py` (P1) — Inventur/Guard, Loader (`t,o,h,l`).
- `ko_measure.py` (P2) — Kern-Messfunktion (Barriere, erste bruchende
  Kerze, Zensur, Kalender-/Handelsminuten).
- `ko_aggregate.py` (P3) — Summary-/Perzentil-Aggregation.
- `ko_survival.py` (P4) — diskrete Kaplan-Meier-Kurve.
- `run_a30_ko.py` (P5) — Voll-Lauf + Manifest (dieses Paket).

Report und Grafiken folgen in Paket P6 (liest nur die Ergebnis-CSVs).
