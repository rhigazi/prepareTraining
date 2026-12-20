---
type: Task
title: 'A36: Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling)'
description: 'Eigenständige, strikt entkoppelte Validierungs- und Replay-Pipeline unter vol_pipeline_standalone/: Config-/Schema-Validierung, read-only Dateninventur und Kausalitätsgate, Stresstest/Positionsgrößen-Cap und Circuit Breaker, 6-Schritt-Dry-Run mit deterministischen Exit-Codes, SEC-EDGAR-8-K-2.02-Event-Importer plus manueller News-CSV-Validator, Hybrid-A/B-Replay (News vs. session_proxy) und deterministisches Reporting. Kein Import aus Altcode, keine Änderungen an Core-Dateien oder Alt-Runs, kein neues venv, kein echter Alpha-Vantage-Aufruf in Tests.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Die vollständige Validierungs-, Orchestrator- und Hybrid-News-Replay-Pipeline als **komplett eigenständiges, isoliertes Modul** unter `vol_pipeline_standalone/` neu aufbauen — **ohne jede Abhängigkeit vom bestehenden Code**. Bestehende Kern- und Datenbestände werden ausschließlich lesend über explizite CLI-Parameter referenziert.

**Scope:** AP1–AP4 (Baseline-/Grundlagen-Pipeline). **Nicht in A36, sondern in der Thesis-Roadmap A37–A40:** historische Options-/IV-Datenbeschaffung, IV-Event-Study, Optionsstruktur-/Journal-/Risikosimulation mit QuantLib und Evidenz-Gate zur Smolinski-These. **Out of scope bleiben:** AP5 (eigene RL-/Ablations-Simulation), alte Artefakte (`a29_report.md`, `a29_comparison.png`, `checkpoint.pt`, `train_meta.json`, `v7a/v7b/v7c`), Schreibzugriffe auf `rl_trader/`, `runs/`, `raw_data/`, `prepared_data/`, `production_models/`; GDELT-Importer.

# Thesis-Roadmap & Abgrenzung (Ergänzung 2026-12-20)

A36 liefert nur die entkoppelte Infrastruktur (Config, Inventur, Gates, Dry-Run, News-Overlay, Replay, Reporting) und **keine Evidenz zur These**. Die eigentliche Untersuchung der Smolinski-These („IV-Ramp/IV-Crush, Prozessdisziplin/Law of Large Numbers, Quantify & Qualify + regelbasierter Ausstieg, Stresstesting < 1 %“) liegt in vier Folgeaufgaben:

- **A37 – Daten- & Machbarkeits-Gate (freie Quellen):** Multi-Jahres-OHLCV über Yahoo Finance/`yfinance` (2021-01-01–2026-11-04), historische Earnings-Events über SEC EDGAR 8-K Item `2.02`, **historische EOD-Optionsdaten über DoltHub `post-no-preference/options`** (täglich ab 2019-02-09 inkl. Bid/Ask/IV/Greeks/expired Contracts; Provenienz/Qualität im Gate prüfen; keine OI/Volumen/Intraday), **Alpaca Basic/Indicative ab Feb 2024** als Intraday-/Validierungsergänzung (Bars/Trades/Quotes/Greeks; kein OPRA; 200 Calls/min), aktuelle Optionsketten-Snapshots über Yahoo/CBOE, optionale Alpha-Vantage-Premium-Adapter. CBOE nur VIX/Volumen/Put-Call-Ratios (keine Chains). **Befund:** DoltHub schließt die historische EOD-Lücke 2021–2026; Alpaca liefert ab Feb 2024 5-Minuten-Bars/Quotes für Open-vs-10:30-Gegenprobe. Keine bezahlten Daten.
- **A38 – IV-Event-Study & Regeldefinition:** Quantifizierung von Pre-Earnings-IV-Ramp (~T-14) und Post-Earnings-IV-Crush je Ticker/Quartal/Regime mit DoltHub-EOD-IV ab 2021 (Alpaca Intraday ab Feb 2024 als Gegenprobe; Proxy nur als Vergleich/bei Lücken); Vorschlag: Earnings-Aktienuniversum `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`, Markt-/Regime-Referenzen `SPY, QQQ` (und `DIA` nur als ETF-Referenz), OOT-Ticker `AAPL, AMZN`; Zeitraum 2021-01-01 bis 2026-11-04 mit Splits Explore 2021–2024 / Validierung 2025 / Test 2026-01-01–2026-11-04; Strategien S1 Pre-Earnings IV-Ramp (Long Vol) und S2 Post-Earnings IV-Crush (Short Premium) getrennt.
- **A39 – Optionsstruktur-, Journal- & Risikosimulation (QuantLib):** Einführung von `QuantLib==1.44.1` (BSD-3-Clause, cp39-abi3-manylinux-Wheel, kompatibel mit Python 3.13; **nur** in dieser Thesis-Linie, nicht in A36) für Pricing, Greeks, IV-Inversion und Stress-Repricing; Trade-Journal-Vertrag (Profit Mechanism, Signal Overlay, Structure Overlay, Sequenzieller Zustand, Exploration/Confirmation-/Regime-Tag); Extrem-Move- + IV-Crush-Repricing, Max-Verlust `< 1 %`, Positionsgrößen und Circuit Breaker; Fees/Slippage pro Leg und Mid-vs-Fill.
- **A40 – Evidenz-Gate & Abschlussbericht:** Stichproben-/Power-Gate, Bootstrap-/Permutationstests, Multiple-Testing-Korrektur, chronologische Splits + Out-of-Ticker-Holdout, Stabilität je Ticker/Quartal, abschließendes Urteil je These-Element (gestützt / widerlegt / nicht prüfbar wegen Datenlage).

- **DoltHub `post-no-preference/options` (EOD, ab 2019):** primäre historische Optionsquelle für A38/A39 (Bid/Ask/IV/Greeks/expired Contracts; keine OI/Volumen/Intraday; Provenienz/Lizenz/Qualität im Gate prüfen; Queries stückweise wegen Timeouts).
- **Alpaca Basic (Indicative, kostenlos, ab Feb 2024):** Intraday-/Validierungsergänzung für A38/A39 (Bars/Trades/Quotes/Greeks/Chain-Snapshots; kein OPRA; Indikative Qualität kennzeichnen; Keys nur aus ENV/Colab-Secrets; keine echten Calls in Tests).
- **Daten- und Abhängigkeitsregel für A37–A40:** ausschließlich freie Quellen; Alpha Vantage nur mit seinen freien Endpoints (kein `NEWS_SENTIMENT`/`HISTORICAL_OPTIONS`-Zwang, Premium-Endpoints nur optional gemockt); `yfinance` ist im Environment bereits vorhanden (0.2.66). QuantLib wird in A39 gepinnt und über `pyproject.toml` eingebunden; alle Netzaufrufe sind in Tests gemockt, Secrets/Keys niemals in Artefakten.

# Verbindliche Entscheidungen (Projektleitung, 2026-12-20)

## Isolation & Schutzregeln

- **Zero-Coupling:** Kein `from rl_trader...`, kein Import aus `prepareTraining`, alten `runs/`-Skripten oder Projekt-Modulen. Eigenes Paket unter `vol_pipeline_standalone/src/vol_pipeline/`; Tests laufen aus `vol_pipeline_standalone/` mit `python -m pytest -q` (`pythonpath = ["src"]` in `pyproject.toml`), **kein zwingendes neues venv**.
- **Dependencies:** Nur bereits vorhandene Python-3.13-Pakete nutzen (`pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`); keine neuen Abhängigkeiten.
- **Core-Drift:** Kein `git diff` gegen `HEAD` als Abbruch (Bestand hat bereits `M rl_trader/env.py`). Stattdessen SHA-256-Snapshot der drei Core-Dateien (`rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`) **vor und nach dem Lauf** vergleichen; Änderung während des Laufs → Exit `40`. Vorhandene Fremdänderungen im Bestand nur im Bericht dokumentieren, nicht bestrafen.
- **Overwrite-Guard:** Kein `--allow-run-overwrite`. Existiert das Zielverzeichnis → immer Exit `12`. Schreibzugriffe auf `rl_trader/runs/`, `runs/`, `rl_trader/reports/` hart blockieren.
- **Read-only-Datenzugriff:** Roh- und ML4T-Daten nur lesend über `--data-root` (CLI) referenzieren; keine Schreibzugriffe in `raw_data/`, `prepared_data/`, `runs/`, Manifeste oder Alt-Runs.
- **Secrets:** Key-Auflösung in Reihenfolge `ALPHA_VANTAGE_API_KEY` → `ALPHAVANTAGE_API_KEY` → `google.colab.userdata.get("ALPHA_VANTAGE_API_KEY")`. Niemals Key oder Request-URL mit `apikey=` in Code, Logs, Fehlermeldungen, CSVs, JSONs oder Reports. Kein echter Alpha-Vantage-Aufruf in Tests oder Abnahme.
- **Freigabe-Grenze:** `overwrite_existing_runs: false`; `release_to_prod`/Freigabe nur durch Projektleitung (kein `freigabe: true` durch KI).

## Recherche-Befundbasis (fixiert)

- Alpha-Vantage-Free-Tier: **25 Requests/Tag, 1 Request/Sekunde**; `NEWS_SENTIMENT` und `EARNINGS` sind **Premium-Endpoints** (Doku + Live-MCP-Aufruf). `EARNINGS_CALENDAR` ist frei, liefert aber nur kommende Termine (kein historischer Backfill). Mehrere `tickers` bedeuten laut Doku „simultaneously mention“ → kein Bulk-Batching mehrerer Ticker.
- Freie Standardquelle für historische Earnings-Events: **SEC EDGAR** (`data.sec.gov/submissions/CIK….json`, User-Agent-Pflicht): 8-K mit Item `2.02`, Zeitpunkt `acceptanceDateTime` (UTC). Verifiziert für AAPL: 8-K Item `2.02`, `2026-07-30T20:30:28Z`.
- Bestand `raw_data/`: exakt **27 CSVs** (9 Ticker × `{5Min, 15Min, 1Hour}`, inkl. `5Min`), Pflichtspalten `t,o,h,l`, 0 NaT, 0 Duplikate, Zeitstempel naiv als UTC zu interpretieren.
- Bestand `runs/eval_3ways/_data/ml4t_tol2/`: exakt **27 Dateien**, je **18 `feat_*`-Spalten** ohne NaNs; nicht mit `prepared_data/` verwechseln (dort andere Spalten).
- `rl_trader/env.py` ist im Ausgangsstand bereits uncommittet geändert — kein Bestandteil dieser Aufgabe.

## Config & Circuit Breaker

- `config/orchestrator_config.yaml` + `config/orchestrator_config.schema.json` (Draft 2020-12) + `config/scenario_contract.json`.
- Schema erzwingt u. a.: `overwrite_existing_runs: false`, `ml4t_source_dir` ohne `prepared_data`, `expected_raw_file_count: 27`, 18 erwartete `feat_*`-Spalten, `max_extreme_event_loss_pct <= 1.0`, `abort_criteria` mit mindestens 1 Eintrag (Config enthält die 7 Kriterien `ABT_INVENTORY`=10, `ABT_LEAKAGE`=11, `ABT_OVERWRITE`=12, `ABT_STRESS_BREACH`=20, `ABT_TEST_REGRESSION`=30, `ABT_CORE_DRIFT`=40, `ABT_SINGLE_TICKER_BIAS`=50).
- **Circuit Breaker (Q8):** `caution_max_dd_pct` aus Schema entfernen. Zonen: `dd < 5 %` → **Normal** (Faktor 1.0); `5 % <= dd < 12 %` → **Caution** (lineare Skalierung von 1.0 bei 5 % auf 0.0 bei 12 %); `dd >= 12 %` → **Halt**.

## Dateninventur, Kausalität & Stresstest

- **Inventur:** Exakt 27 Roh-CSVs und exakt 27 ML4T-Dateien (inkl. `5Min`); fehlende **oder zusätzliche** Dateien → Exit `10`. Roh-Pflichtspalten `t,o,h,l`; Duplikate/NaT → Exit `11`. Alle 27 ML4T-Dateien müssen alle 18 `feat_*`-Spalten ohne NaNs enthalten; fehlende Spalte/NaN → Exit `10`/`11`. Deterministisches SHA-256-Manifest (relative Pfade, sortiert, ohne Wall-Clock-Zeit und absolute Pfade).
- **Kausalität:** Aufsteigende Zeitstempel je Datei, keine Duplikate/NaT, `meta_t == t` falls vorhanden, keine NaNs in Features; kein `bfill`; Overlay nur `merge_asof(..., direction="backward")`. Manipulationstest: Änderung von Zukunftswerten darf das Replay-Ergebnis nicht verändern.
- **Stresstest (`stress_sizing.py`):** Reiner, testbarer Rechner ohne Optionspreis-/IV-Modell. Eingaben: Portfolio-Wert, Extremverlust pro Kontrakt/Struktur, Cap `< 1 %` (`max_extreme_event_loss_pct=1.0`); Ausgaben: erlaubte Kontrakte (`floor(cap_usd / loss_per_contract)`), Verlust-Prozent, Zone Normal/Caution/Halt. Exit `20`, wenn simulierte Extremlast ≥ Cap, 1 Kontrakt den Cap bereits reißt oder Drawdown ≥ Halteschwelle.
- **Dry-Run (`orchestrator_dry_run.py`):** 6-Schritt-Ablauf mit Exit-Codes `0, 1, 10, 11, 12, 20, 30, 40, 50`. Kein rekursives `pytest` als Default (`--run-pytest` optional). Step 4: deterministischer 1-Iterations-Smoke des eigenen Replays auf Fixtures. `detect_single_ticker_bias(summary_df)` löst Exit `50` aus, wenn positives Netto-PnL ausschließlich auf genau einen Ticker entfällt; Dry-Run prüft optional `--scenario-summary` und kennzeichnet den Befund sonst im Report.

## News-/Context-Overlay, Validator & Quellen

- **Standardquellen:** (1) **SEC-EDGAR-Importer** für 8-K Item `2.02` → CSV-Vertrag `timestamp,ticker,direction,sentiment?,event_type,confidence,headline?` mit `direction=0` (neutrales Earnings-Event), `event_type=earnings_8k`, `confidence=1.0`, `timestamp=acceptanceDateTime` (UTC), User-Agent konfigurierbar/ENV; Cache lokal unter `artifacts/cache/`; höfliches Rate-Pacing, keine echten Netzaufrufe in Tests. (2) Manuelle News-/Event-CSV (frei befüllbar). (3) **Proxy-Fallback** `session_proxy`.
- **Alpha-Vantage-Adapter (optional, Premium):** `resolve_alphavantage_key()` wie oben; kein Bulk-Batching mehrerer Ticker (je Call genau ein Ticker bzw. klare Einzelabfragen); erkennt `Error Message`/`Information`/`Note` sowie Premium-/Rate-Limit-Antworten → eigener Exit `21`; Secret-freie Fehlermeldungen; Mock-Tests.
- **Validator (`news_validator.py`):** Fail-closed. Pflichtspalten `timestamp,ticker,direction`; `direction` nur ganzzahlig in `{-1,0,1}` (kein stilles `astype(int)`-Truncaten); Zeitstempel müssen explizite Zeitzone (`Z`/Offset) haben (kein `--allow-naive-utc`); leere CSV → Exit `11`; Duplikate `(ticker,timestamp)` → Exit `12` außer explizit `--allow-duplicates`; `sentiment ∈ [-1,1]`, `confidence ∈ [0,1]`; fehlende Datei/Pflichtspalten → Exit `10`; Exit `13` bei `available_at > timestamp` (falls Spalte vorhanden) oder wenn News-CSV zeitlich erst nach dem letzten Signal beginnt (0 kausale Treffermöglichkeit).
- **Proxy (Q17):** `session_proxy` = Mo–Fr `09:30–16:00 America/New_York` (DST über `zoneinfo`); innerhalb der Session `context_direction = signal`, sonst `0`.

## Signale, Kohorten & Replay

- **Signals-CSV:** Pflichtspalten `timestamp, ticker, signal`; `signal=0` wird gefiltert; andere Werte als `-1,0,1` oder Duplikate `(ticker,timestamp)` → Fehler. Optional: `confidence, split, win, fwd_return_pct, label_max_move_atr, gross_pnl_usd, fees_usd, net_pnl_usd, is_ko, holding_bars`. `confidence`-Schwelle filtert nur, wenn Spalte vorhanden; Filterstatistik (vorher/nachher) ausweisen. Fehlende Metrik-Spalten bleiben `NaN`/leer, nie raten (`win` wird nicht aus PnL abgeleitet).
- **Demo-Signalgenerator:** kleiner, klar als Demo markierter SMA-Cross-Generator aus Rohdaten (read-only), nur zur End-to-End-Sichtbarkeit; kein Handelsedge-Versprechen.
- **Hybrid-Replay (`news_ab_replay.py`):** Kausaler `merge_asof(..., direction="backward")` mit `max_lookback_minutes=240`; echte News haben Vorrang, nur bei fehlendem Treffer greift `session_proxy`. Getrennte Ausweisung der `context_source` (`sec_earnings`, `manual_csv`, `alphavantage_news`, `session_proxy`, ggf. `all`). Kohorten `raw_additive_signal`, `in_context_aligned`, `out_of_or_against_context` je `(cohort, context_source, split)` (optional `--by-ticker`); Deltas (`net_pnl_delta_vs_raw`, `win_rate_delta_vs_raw`, `ko_rate_delta_vs_raw`) gegen `raw_additive_signal` derselben `split`-Gruppe. Metriken: `signal_count`, `coverage_pct`, `win_rate`, `avg_fwd_return_pct`, `avg_label_max_move_atr`, `median_holding_bars`, `gross_pnl_usd`, `fees_usd`, `slippage_usd?`, `net_pnl_usd`, `fee_to_gross_ratio`, `max_dd_pct`, `ko_count`, `ko_rate` (nur vorhandene Spalten aggregieren; NaN-Policy dokumentieren).

## Reporting & Determinismus

- `reporting.py` erzeugt ausschließlich aus Replay-Artefakten: `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json` sowie 300-DPI-PNG (`scenario_comparison.png`).
- **Byte-Identität** für `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md` und Manifest bei zwei Läufen in leere Zielverzeichnisse: keine Wall-Clock-Zeitstempel, keine absoluten Pfade, deterministische Sortierung/Formatierung/Hashes. PNG separat auf Existenz, DPI `300` und sinnvolle Größe prüfen.
- Meta enthält Config-Hash, Input-Hashes, Zählwerte, Source-Mix, Exit-Status, Tool-Version; keine Secrets.
- Kein Telegram-/Projekt-Tooling im Code; Benachrichtigung übernimmt PM/Worker nach Abschluss.

# Lieferumfang & Verzeichnisstruktur

```
vol_pipeline_standalone/
├── pyproject.toml
├── README.md
├── config/
│   ├── orchestrator_config.yaml
│   ├── orchestrator_config.schema.json
│   └── scenario_contract.json
├── src/vol_pipeline/
│   ├── __init__.py
│   ├── config_guard.py
│   ├── data_inventory.py
│   ├── stress_sizing.py
│   ├── orchestrator_dry_run.py
│   ├── sec_edgar_events.py
│   ├── av_news_fetcher.py
│   ├── news_validator.py
│   ├── news_ab_replay.py
│   ├── demo_signals.py
│   └── reporting.py
├── tests/
│   ├── fixtures/
│   ├── test_config_and_dry_run.py
│   ├── test_news_validator_and_replay.py
│   └── test_causality_and_isolation.py
└── artifacts/            # gitignored bzw. isoliert; cache/, runs/, reports/
```

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** keine. **Eigene Session:** ja (`worker-a36`), keine parallele Schreibsession in `vol_pipeline_standalone/`.
- **Nachfolger:** A37 (direkt), mittelbar A38–A40. A36 legt Paket-Skeleton, `pyproject.toml`, Config/Schema, Manifest-/Reporting- und SEC-Event-Grundlagen fest; A37 darf darauf aufbauen, aber A36-Kern-APIs nur mit grünen Regressionstests ändern.
- **Startbedingung:** `freigabe: true` (vorhanden per Nachtrag Mensch), Planung durch `planner`.
- **Abschluss-Gate:** bestandene A36-Tests/Review; danach A37-Session starten.

# Arbeitspakete (Reihenfolge: Test → Minimum → Refactor)

## AP 1 — Konfigurations- & Isolations-Fundament

- `config_guard.py`: YAML/JSON-Laden + Schema-Validierung (Draft 2020-12), harte Fehler mit Exit `1`, Prüfung `overwrite_existing_runs: false` und `ml4t_source_dir` nicht `prepared_data`.
- `tests/test_causality_and_isolation.py`: AST-/Import-Test, dass kein Modul unter `vol_pipeline_standalone/` Altpakete (`rl_trader`, `prepareTraining`, alte Run-Module) importiert; Paketabhängigkeiten nur aus erlaubter Liste.
- Test-first: ungültige Config, fehlende Pflichtfelder, `prepared_data`-Trap, falsche `expected_raw_file_count` → Exit `1`.

## AP 2 — Dateninventur, Stresstest & Dry-Run-Orchestrator

- `data_inventory.py`: read-only Inventur (27 Raw + 27 ML4T inkl. `5Min`, 18 `feat_*`, Duplikate/NaT/Spalten, naive UTC-Rohdaten), deterministisches SHA-256-Manifest.
- `stress_sizing.py`: Positionsgrößen-Cap `< 1 %`, Extremlast, Drei-Zonen-Circuit-Breaker (`Normal < 5`, `Caution 5–12 linear`, `Halt >= 12`).
- `orchestrator_dry_run.py`: 6 Schritte, Exit-Codes `0,1,10,11,12,20,30,40,50`, Overwrite-Guard ohne Override, Core-Hash-Snapshot vor/nach, `detect_single_ticker_bias`, optionaler Smoke (kein Default-`pytest`), `--run-pytest` optional.
- Tests für Inventur, Duplikate/NaT, Stress-Breach, Overwrite, Core-Drift, Single-Ticker-Bias, Happy Path inkl. `--data-root`-Fixture.

## AP 3 — SEC-EDGAR-Importer, Alpha-Vantage-Adapter & News-Gate

- `sec_edgar_events.py`: Company-Tickers/CIK-Mapping + Submissions-Abruf, Filter 8-K Item `2.02`, `acceptanceDateTime` → UTC-CSV-Vertrag, User-Agent, Cache, keine Live-Netzaufrufe in Tests (Mock/Fixture).
- `av_news_fetcher.py`: Secret-Fallback, Einzel-Ticker-Abfrage (kein Bulk-Batching), Fehlerfelder/Premium/Rate-Limit → Exit `21`, Secret-freie Logs.
- `news_validator.py`: Exits `0,10,11,12,13`; strenge Ganzzahl-`direction`, explizite Zeitzone, Duplikate, Wertebereiche, Lookahead-/0-Treffer-Regel.
- `tests/test_news_validator_and_replay.py`: alle Validator-Exits, Secret-Hygiene, gemockter AV-Premium-Fehler.

## AP 4 — Hybrid-A/B-Replay, Reporting & Determinismus

- `news_ab_replay.py`: Signals-Vertrag/Filter, `merge_asof` backward, Source-Priorität News > Proxy, Kohorten, `(cohort, context_source, split)`, optionale Ticker-Aufschlüsselung, Deltas.
- `demo_signals.py`: deterministischer SMA-Cross-Demo-Generator (aus `raw_data` read-only, Fixture-fähig, klar als Demo markiert).
- `reporting.py`: Summary-CSV, Meta-JSON, Markdown-Report, Manifest, 300-DPI-PNG; byte-deterministische Textartefakte.
- Tests: Kausalitäts-Manipulationstest (Zukunftswerte ändern Replay nicht), Kohorten-/Source-Trennung, `NaN`-Politik, Determinismus über zwei leere Zielverzeichnisse, PNG-Existenz/DPI, Single-Ticker-Bias.

# Akzeptanzkriterien (Definition of Done)

- `cd vol_pipeline_standalone && python -m pytest -q` ist vollständig grün, inkl. Isolations-/AST-Test und Kausalitäts-/Zukunftsinvarianz-Test.
- Exit-Code-Tests `0,1,10,11,12,20,30,40,50` und Validator-Exits `0,10,11,12,13` bestehen reproduzierbar; AV-Premium-/Rate-Limit-Fall → Exit `21` (gemockt).
- Zweiter Replay-/Dry-Run-Lauf in leeres Zielverzeichnis erzeugt **byte-identische** `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md` und Manifest-Hashes; PNG existiert mit 300 DPI.
- Inventur erkennt 27 Raw- und 27 ML4T-Dateien inkl. `5Min` sowie 18 `feat_*`-Spalten; `prepared_data`-Trap und fehlende/zusätzliche Dateien werden fail-closed abgewiesen.
- Read-only-Probelauf gegen `--data-root /content/prepareTraining` endet mit Exit `0` (soweit Config/Fixture-Bedingungen erfüllt) und verändert keine Bestandsdateien (Hash-/Status-Prüfung, inkl. Bestand `M rl_trader/env.py` unverändert).
- `git status`/`git diff` bestätigt: **0 Änderungen** durch A36 an `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, `raw_data/`, `prepared_data/`, `runs/`, `production_models/` und `rl_trader/reports/`.
- Kein Secret in Code/Logs/Reports/Artefakten; kein echter Alpha-Vantage-Aufruf in Tests/Abnahme.
- README dokumentiert Aufruf, Exit-Codes, Datenverträge, Proxy-Definition, Quellenstatus (SEC frei, Alpha Vantage Premium) und Abgrenzung.

# Testfälle (TDD, Vorschlag für Planner)

- T36.01 Config ungültig / `prepared_data`-Trap → Exit `1`; gültige Config OK.
- T36.02 Inventur 27/27 OK; 26 oder 28 Dateien, fehlende Spalte, Duplikat, NaT, NaN in `feat_*` → Exit `10`/`11`.
- T36.03 Stress: Normal `<5`, Caution `5–12` linear, Halt `>=12`; Cap `<1 %`, `floor`-Kontrakte, 1 Kontrakt über Cap → Exit `20`.
- T36.04 Overwrite bei vorhandenem Zielverzeichnis → Exit `12`; geschützte Pfade immer blockiert.
- T36.05 Core-Hash vor/nach: gleiche Dateien OK; Änderung während des Laufs → Exit `40`; vorhandene `M env.py` allein löst nicht aus.
- T36.06 Smoke/`detect_single_ticker_bias`: ein Ticker positiv → Exit `50`; mehrere Ticker → OK.
- T36.07 Validator: Schema fehlt/leer/ungültige Werte/naive Zeit/`direction=0.5`/Duplikate/`available_at>timestamp`/0 kausale Treffer → `10–13`; gültige CSV → `0`.
- T36.08 AV-Adapter: Mock-Premium-Antwort → Exit `21`; Key aus ENV/Colab-Fallback; Secret nie in Ausgabe.
- T36.09 Replay: `merge_asof` backward + 240 min; News vor Proxy; Kohorten getrennt nach Source/Split; Deltas korrekt; fehlende Metriken `NaN`.
- T36.10 Kausalität: manipulierte Zukunftswerte ändern Ergebnis nicht; Qualitäts-/Lookahead-Test.
- T36.11 Determinismus: 2 Läufe → gleiche SHA-256 für CSV/JSON/MD/Manifest; PNG 300 DPI vorhanden.
- T36.12 Isolation: AST-Scan verbietet Alt-Imports; keine Schreibzugriffe außerhalb des Ziel-`artifacts`-Ordners.

# Kontext

- Grundlage: Smolinski-/Optionsjournal-Leitfaden und darauf aufbauende Pipeline-Spezifikation vom 2026-12-20.
- Recherche 2026-12-20: Alpha-Vantage-Free-Tier 25 Requests/Tag, 1 Request/s; `NEWS_SENTIMENT` und `EARNINGS` sind Premium (Doku + Live-MCP). `EARNINGS_CALENDAR` frei, aber nur kommend. SEC EDGAR Submissions-API frei nutzbar (User-Agent-Pflicht) und historische 8-K-Item-2.02-Events verifiziert.
- Bestandsdaten: 27 Roh-CSVs + 27 ML4T-Dateien inkl. `5Min`, 18 `feat_*`-Spalten; `prepared_data/` hat andere Spalten und ist verbotene ML4T-Quelle.
- Kein `git diff` gegen `HEAD` für Core-Schutz, weil `rl_trader/env.py` bereits fremd geändert ist.
- AP5 und Options-/IV-Journal sind ausdrücklich nicht Teil dieser Aufgabe.

# Betroffene Dateien

- Neu (einziger neuer Codebereich): `vol_pipeline_standalone/**` (Quellen, Config, Schema, Tests, Fixtures, README).
- Aufgabenverwaltung: `wissen/aufgaben/a36-standalone-vol-pipeline.md` (diese Datei); Index-Eintrag siehe Abschnitt „Dokumentation nach Umsetzung“.
- Keine Änderungen an: `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`, bestehenden `definitions/**` oder bestehenden Aufgaben A1–A35.
- Dokumentation nach Umsetzung (durch `documenter`): siehe Abschnitt „Dokumentation nach Umsetzung“.

# Dokumentation nach Umsetzung

- Projekt-Log, Entscheidungslog, ggf. Feature-Übersicht und Aufgabenindex: `wissen/log.md`, `wissen/entscheidungen/log.md`, `wissen/features.md`, `wissen/aufgaben/index.md`.

# Ergebnisse

## 2026-12-20 — Umsetzung, Review und Tests (Runden 1–2)

- **Planung (`planner`):** Granularer TDD-Plan `vol_pipeline_standalone/PLAN.md` (AP1–AP4, T36.01–T36.12, harte Scope-/Isolationsgrenzen, Bestandsaufnahme read-only).
- **Umsetzung (`coder`, Paket 0 + AP1–AP4 + M1–M5-Fixes):** `vol_pipeline_standalone/` mit 10 Modulen unter `src/vol_pipeline/` (`config_guard`, `data_inventory`, `stress_sizing`, `orchestrator_dry_run`, `sec_edgar_events`, `av_news_fetcher`, `news_validator`, `news_ab_replay`, `demo_signals`, `reporting`), Config/Schema/Contract (`config/orchestrator_config.yaml`, `orchestrator_config.schema.json`, `scenario_contract.json`), Tests mit Fixtures (`tests/test_config_and_dry_run.py`, `test_news_validator_and_replay.py`, `test_causality_and_isolation.py`), `README.md`, `pyproject.toml`. Zero-Coupling: kein Import aus Altcode (`rl_trader`, `prepareTraining`, alte Run-Module), kein neues venv, keine neuen Abhängigkeiten (nur vorhandene `pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`).
- **Umgesetzte Funktionen:** Config-Guard (JSON-Schema Draft 2020-12 + Contract, Exit `1`, `prepared_data`-Trap, `overwrite_existing_runs: false`); read-only Dateninventur (27 Raw + 27 ML4T inkl. `5Min`, 18 `feat_*`, Duplikate/NaT/NaN, `meta_t == t`, deterministisches SHA-256-Manifest); Stresstest/Positionsgrößen-Cap `< 1 %` mit Drei-Zonen-Circuit-Breaker (`Normal < 5 %`, `Caution 5–12 %` linear, `Halt >= 12 %`); 6-Schritt-Dry-Run mit Overwrite-/Schutz-Guard, Core-Hash-Snapshot vor/nach, `detect_single_ticker_bias`, optionalem `--run-pytest`, `--scenario-summary`-Contract-Prüfung und Staging-Finalisierung; SEC-EDGAR-Importer (8-K Item `2.02`, `acceptanceDateTime` UTC, User-Agent, Cache, Offline-Fixtures); Alpha-Vantage-Adapter (Secret-Fallback, Einzel-Ticker-Abfragen, Premium-/Rate-Limit → Exit `21`, Secret-freie Meldungen, gemockt); News-Validator (fail-closed, strenge Ganzzahl-`direction`, explizite Zeitzone, Duplikate, Lookahead/0-Treffer); Hybrid-A/B-Replay (`merge_asof` backward, Source-Priorität News > `session_proxy` mit `America/New_York` + DST, Kohorten/Deltas, `NaN`-Politik); Demo-SMA-Signale (read-only, klar als Demo markiert); deterministisches Reporting (`scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json`, 300-DPI-PNG).
- **Exit-Codes:** `0, 1, 10, 11, 12, 13, 20, 21, 30, 40, 50` (plus argparse `2`, u. a. kein `--allow-run-overwrite`); Validator `0/10/11/12/13`; Alpha-Vantage-Premium-/Rate-Limit-Fall → `21` (gemockt).
- **Review (`reviewer`):** Review-Bericht mit 5 mittleren Befunden **M1–M5** und **G1/G2**; alle im Rücklauf durch `coder` behoben:
  - **M1:** Alpha-Vantage-Marker nur auf Top-Level außerhalb des `feed`-Bereichs.
  - **M2:** Windows-Drive-Pfade (z. B. `C:\…`) werden abgelehnt.
  - **M3:** Zentraler Schreibziel-Guard in allen schreibenden CLIs (Exit `12`).
  - **M4:** `is_ko` als bool korrekt geparst.
  - **M5:** Contract-Prüfung für `--scenario-summary`.
  - **G1:** `google.colab`-Import abgesichert (guarded). **G2:** Cache-Pfad-Doku ergänzt.
  - **Re-Review:** freigabefähig.
- **Tests (`coder`/verifiziert):** `cd vol_pipeline_standalone && python -m pytest -q` → **211 passed**, keine Skips/xFails; `-k real_data_root_readonly_optional` → **1 passed** (read-only Probelauf gegen `/content/prepareTraining`, Exit `0`). Keine Änderungen an Core-/Bestandsdaten (`rl_trader/env.py`, `train_rl.py`, `eval_rl.py`, `raw_data/`, `prepared_data/`, `runs/`, `production_models/` unverändert), keine Secrets, kein echtes Netz in Tests.
- **Determinismus:** `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md` und `scenario_manifest.json` sind über zwei Läufe in leere Zielordner byte-identisch; PNG (`scenario_comparison.png`) separat auf Existenz/DPI `300` geprüft.
- **Abgrenzung:** A37–A40 (Options-/IV-Daten, Event-Study, QuantLib-Risikosimulation, Evidenz-Gate) und AP5 sind ausdrücklich nicht Teil von A36; keine Änderung an Bestandsdaten oder Core.
- **Abnahme:** Projektleitung hat A36 am 2026-12-20 per Chat abgenommen („abgenommen“); Umsetzung von A37–A40/AP5 erfolgt in eigenen Aufgaben.

## 2026-12-20 — Abnahme (Projektleitung)

- **Abnahme:** A36 durch die Projektleitung am 2026-12-20 per Chat abgenommen („abgenommen“).
- **Stand:** `vol_pipeline_standalone/` mit 10 Modulen; 211 Tests grün; Review-Befunde M1–M5/G1/G2 behoben, Re-Review freigabefähig; keine Core-/Bestandsdaten-Änderungen, keine Secrets.
- **Commit/Push:** `de6687d` auf `main` nach `prepareTraining` gepusht.
- **Folge:** A37–A40 und AP5 bleiben eigene Aufgaben.

# Nachträge

> **Nachtrag (Mensch, 2026-12-20):** Gemini Referenz https://gemini.google.com/app/75a0ce010b32583b
>
> Grund These :
>
> Eine prägnante Kern-These auf Basis der Ausführungen von Erik Smolinski lautet:
>
> > **„Nachhaltiger Erfolg im Optionshandel beruht nicht auf der Vorhersage von Kursrichtungen oder Unternehmensergebnissen, sondern auf der prozessgesteuerten Ausnutzung berechenbarer Volatilitätsmuster, abgesichert durch mathematisches Stresstesting und getragen vom Gesetz der großen Zahlen.“**
>
> ---
>
> ### Kernelemente und Begründung der These:
>
> 1. **Systematische Volatilitätsmuster statt Richtungsspekulation**:
>    Klassische Prognosen zu Quartalszahlen scheitern oft daran, dass Märkte trotz guter Zahlen fallen können. Der tatsächliche statistische Vorteil liegt im mechanischen Verhalten der impliziten Volatilität (IV) – etwa im planbaren IV-Anstieg etwa zwei Wochen vor der Veröffentlichung oder dem abrupten IV-Verfall (*IV Crush*) direkt nach der Meldung.
>
> 2. **Prozessdisziplin & Entkopplung vom Einzelergebnis**:
>    Ein einzelner Trade ist stark pfadabhängig und anfällig für unvorhersehbare Marktnachrichten. Ein stabiler Ertrag entsteht erst über eine hohe Stichprobenanzahl (*Law of Large Numbers*), indem Trades klein dimensioniert und über den gesamten Earnings-Zyklus verteilt werden.
>
> 3. **Empirische Quantifizierung & Regelbasierter Ausstieg**:
>    Eine erfolgreiche Strategie erfordert das genaue Erfassen historischer Volatilitätsverläufe („Quantify & Qualify“). Bleibt der historisch übliche IV-Anstieg nach wenigen Tagen aus, wird der Trade konsequent geschlossen, anstatt auf eine Wende zu hoffen.
>
> 4. **Kontrolliertes Risiko durch Stresstesting**:
>    Beim Verkauf von Optionen wird Risiko nicht aus Angst vermieden, sondern strikt modelliert. Durch das Simulieren historischer Extrem-Kurssprünge wird die Positionsgröße so berechnet, dass selbst ein historischer Höchstausreißer den Verlust auf unter 1 % des Gesamtportfolios begrenzt.
