# A30b: KO-Handelszeiten & Peak-/Reversal-Fenster (`20261213_a30b_ko_timing`)

Isolierte Erweiterung von A30 (`ko001`): zusätzlich zu Kerzen und
Kalender-Minuten werden **Handelsminuten/-stunden und Handelstage**
(kalendarisch + session-normiert) bis zum KO gemessen, dazu
**MFE- (günstigstes Extrem) Timing** und das **Reversal-Fenster
MFE → KO** inkl. bestätigtem Wendepunkt — als Entscheidungsbasis für
`max_hold`-Obergrenzen und frühzeitige Peak-Exits.

Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py`; keine
Überschreibung bestehender Artefakte (Overwrite-Guard ohne
`--overwrite` → `FileExistsError`).

## Startbefehle (Repo-Root `/content/prepareTraining`)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/20261213_a30b_ko_timing/tests -p 'test_*.py' -v

python3 rl_trader/experiments/20261213_a30b_ko_timing/run_a30b_timing.py
python3 rl_trader/experiments/20261213_a30b_ko_timing/make_a30b_report.py
```

## Festlegungen (parameterisiert, im Manifest dokumentiert)

- Barriere wie A30: Long `low <= entry*(1-1/Hebel)`, Short
  `high >= entry*(1+1/Hebel)`, Hebel 20/30/40/50, Einstieg Open jeder Kerze.
- `ko_trading_min = bars_to_ko * TF-Minuten`, `ko_trading_hours = /60`.
- `trading_days_calendar`: eindeutige UTC-Daten vorhandener Bars in
  `[entry..ko]` (Einstiegstag = 1). `trading_days_session =
  ko_trading_hours / session_hours_per_day`; Session-Stunden je
  Ticker/TF = Median Bars je vorhandenem UTC-Datum × TF-Minuten / 60.
- ATR(14) kausal am Einstieg (TR mit Vorher-Close falls `c` vorhanden,
  sonst Vorher-Open-Proxy; `min_periods=1`).
- Wendepunkt bestätigt bei Rücklauf ≥ 0,5 % vom Entry **und**
  ≥ 0,5×ATR(Einstieg) vom Extrem, oder nach K=3 Kerzen ohne neues
  Extrem. Datenende mit <K Folgekerzen = unbestätigt. Suche endet am KO.
- Alle MFE-/Turn-Spalten sind **retrospektive Auswertung** — niemals
  Modell-Features (Look-Ahead-Verbot).

## Ausgaben

- `results/a30b_per_entry.csv` — je Einstieg × Richtung × Hebel (432.000 Zeilen im Vollbestand)
- `results/a30b_summary_primary.csv` — Hebel × TF × Richtung (24), Handelszeit-Verteilungen
- `results/a30b_summary_by_ticker.csv` — zusätzlich je Ticker (216)
- `results/a30b_reversal_summary.csv` — MFE/Reversal/Turn je Primärgruppe (24, nur KO-Nenner)
- `results/a30b_reversal_by_ticker.csv` — Reversal je Ticker (216)
- `data_manifest.json` — Inventur (Hash/Zähler/Zeitraum), Session-Stunden je Datei, Turn-/ATR-Parameter; keine Wall-Clock/absolute Pfade
- `reports/a30b_timing_report.md` + `reports/a30b_timing_overview.png` (300 DPI, E5)

## Module

- `ko_data.py` (E1) — Inventur/Guard, Loader (`t,o,h,l`, optional `c`)
- `ko_timing_measure.py` (E2) — KO + Handelszeiten, Sparse-RMQ (erste bruchende Kerze)
- `ko_reversal.py` (E3) — ATR, MFE, Reversal-Fenster, Wendepunkt
- `ko_aggregate.py` + `run_a30b_timing.py` (E4) — Summaries, Voll-Lauf, Determinismus-Guard
- `make_a30b_report.py` (E5) — Report/Grafik nur aus CSVs + Manifest
- `ko_potential_curves.py` (E6) — Maximal-Potenzial bis KO/Datenende
  (`mfe_underlying_pct`, Brutto-Hebelwert `L×MFE` als hypothetische
  Obergrenze ohne Kosten, `mfe_vs_ko_ratio`, Giveback vs. Endpreis
  Close/Proxy, Schwellen-Erreichbarkeit, Horizont-MFE für Zeitkurven);
  Ausgabe `results/a30b_potential_curves.csv` (Summary 24+216 und
  Time-Curve-Punkte), Report-§8 + `reports/a30b_decision_curves.png`

## E7: Exit- & Haltedauer-Regeln (kausal, brutto ohne Kosten)

- **Giveback-Exit:** Läuft das Basiswert-Extrem seit Einstieg und fällt der
  Kurs am Balken `t` um ≥0,5 % vom Entry **und** ≥0,5×ATR14(Einstieg) vom
  laufenden Extrem (nur Kerzen bis `t−1` fürs Extrem) zurück, Exit zum
  ungünstigsten Preis des Trigger-Balkens. KO-Balken ausgenommen (KO hat
  Vorrang, passiv −100 % brutto). Zensiert ohne Trigger = bis Datenende.
- **max_hold-Kandidat:** größte Stützstelle (1/5/20/60/240 Kerzen) mit
  kumuliertem KO-Anteil ≤20 % von `n_einstiege` (Policy, kein Optimum).
- Ausgabe `results/a30b_exit_rules.csv` (Summary 24+216 mit Empfehlung,
  Kurvenpunkte primär), Report-§9, `reports/a30b_exit_rules_curves.png`.
  Alle Regeln nur Information bis `t`; E6-MFE nur als ex-post
  Obergrenze-Referenz, niemals als Regel-Input.

## E6: Entscheidungskurven (ohne Kosten)

Fenster `[entry..ko_idx]` (KO) bzw. `[entry..N-1]` (zensiert).
`giveback_*` = MFE minus Basiswert-Ergebnis am Fensterende (Endpreis =
Close der Endkerze, sonst Open-Proxy, je Eintrag `end_price_source`).
Lagewerte getrennt für **alle** Einstiege (`_all`, Nenner `n_einstiege`)
und **nur KO** (`_ko`, Nenner `n_ko`); Schwellen-Anteile über
`n_einstiege`. Brutto-Werte sind theoretische Obergrenzen — passives
Halten bis zum KO endet an der reinen Barriere (−100/Leverage % Basis).
