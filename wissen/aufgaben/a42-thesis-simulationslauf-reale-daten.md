---
type: Task
title: 'A42: Thesis-Simulationslauf mit realen Daten (A37-Quellen, A38-Regeln, A39-Simulation)'
description: 'Realer deterministischer Thesis-Simulationslauf: Datenbeschaffung über die A37-Loader (SEC-EDGAR-8-K-2.02-Earnings, Yahoo-OHLCV + CBOE VIX, DoltHub-EOD-Optionsketten, optional Alpaca Indicative) nach vol_pipeline_standalone/artifacts/sources/ und Ausführung von run_thesis_simulation (A39) mit den eingefrorenen A38-Regeln; Artefakte, Coverage-/Lückenbericht und OKF-Dokumentation ohne Secrets und ohne Redistribution.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Einen echten, reproduzierbaren Thesis-Simulationslauf auf realen freien Quellen erzeugen: Daten über die bestehenden A37-Loader beschaffen, mit den eingefrorenen A38-Regeln und der A39-Engine (`run_thesis_simulation` mit QuantLib 1.44.1) simulieren, alle Artefakte/Manifeste erzeugen und Datenlücken sowie Quellgrenzen offen dokumentieren. Der Lauf liefert die empirische Datengrundlage für die abschließende Evidenzprüfung; er ist kein Live-Trading und keine Profitabilitätsbehauptung.

# Verbindliche Vorgaben (Projektleitung, 2026-12-21)

- **Reihenfolge:** A42 startet nach A40 („danach diese Simulation laufen lassen“) als eigene Aufgabe; A38-Regeln und A40-Abgrenzung bleiben unverändert.
- **Keine neuen Komponenten/Abhängigkeiten:** Es werden ausschließlich vorhandene A37-Loader und A39-Module genutzt (QuantLib `1.44.1` ist bereits in `pyproject.toml` gepinnt). Werden bei echten Daten Fehler in A36–A40-Modulen gefunden, werden sie minimal und testgedeckt in dieser Aufgabe behoben und im Log ausgewiesen.
- **Quellen ausschließlich nach A37-Register (`config/data_sources.yaml`):** SEC EDGAR 8-K Item 2.02 (Earnings-Timing, `acceptanceDateTime` UTC), Yahoo Finance Multi-Jahres-OHLCV, CBOE VIX, DoltHub `post-no-preference/options` (primär EOD-Optionsketten, lückenhaft), Alpaca Basic/Indicative nur optional und nur mit vorhandenen Keys in ENV/`.env` (keine Secrets in Dateien/Logs/Artefakten).
- **Studienfenster und Universum aus `config/thesis_rules.yaml`:** `2021-01-01..2026-11-04`; Earnings-Ticker `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`; ETF-Referenzen `SPY, QQQ`; Splits Explore `2021–2024`, Validation `2025`, Test `2026-01-01..2026-11-04`; OOT `AAPL, AMZN`. Regeln und Pre-Registration-Hash nicht ändern.
- **DoltHub-Provenienz:** nur interne Forschung, keine Redistribution der Rohdaten; Abdeckung (0-Zeilen-Tage, Bid/Ask/IV-Qualität) immer prüfen und ausweisen.
- **SEC-Kontakt:** Der SEC-User-Agent muss einen gültigen Kontakt nennen (kein Secret; Platzhalter wird mit HTTP 403 abgelehnt).
- **`artifacts/` ist gitignored:** Roh- und Laufartefakte nicht committen; Kennzahlen, Manifest-Hashes, Coverage/Lücken und Reproduktionskommandos werden im OKF (`wissen/`) versioniert.
- **Schutzgrenzen:** keine Live-Orders; keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; keine Secrets committen.

# Abgrenzung / Nicht-Ziel

- Keine neue Strategie-/Regelentwicklung und keine Parametersuche auf Test/OOT.
- Kein Ersatz für A40 (Evidenz-Gate/Statistik/Abschlussbericht); A42 liefert den realen Daten-/Simulationslauf.
- Kein Erwerb kostenpflichtiger Daten oder neuer API-Keys in dieser Aufgabe; Alpaca bleibt optionale Gegenprobe, falls Keys vorliegen (sonst „nicht verfügbar“ dokumentieren).

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** A37, A38, A39 und **A40 abgeschlossen**. Start nach A40-Abschluss (Projektleitungsvorgabe 2026-12-21).
- **Eigene Session:** `worker-a42`; keine parallelen Schreibzugriffe auf `vol_pipeline_standalone/artifacts/`.
- **Startbedingung:** `freigabe: true` für A42 (per Chat am 2026-12-21 erteilt), A40 abgeschlossen (2026-12-21), Netzwerkzugang zu SEC/Yahoo/DoltHub (Alpaca optional), QuantLib `1.44.1` installiert.
- **Abschluss-Gate:** Lauf-Artefakte + Manifest + OKF-Doku vollständig, Tests grün, Review/Tester PASS, Übergabe an Projektleitung zur Abnahme.

# Arbeitspakete

1. **P1 Inventur/Planung:** Pfade, Quellen-Register, Universum/Zeitraum und bestehende Loader-CLIs prüfen; Netz-/Rate-Limit-Fallstricke, Kontakt-ENV und Schreibziel-Guards dokumentieren. Keine Implementierung an der Engine in diesem Paket.
2. **P2 Earnings + OHLCV + VIX beschaffen:** SEC-8-K-2.02-Events für die 8 Ticker (`2021-01-01..2026-11-04`) nach `artifacts/sources/sec_earnings/`; Yahoo-OHLCV je Ticker und für `SPY, QQQ` inkl. CBOE VIX (`--include-vix`) nach `artifacts/sources/yahoo/`; CSVs, Manifeste, Zeilen und Coverage prüfen.
3. **P3 Optionsquoten DoltHub EOD (optional Alpaca Indicative):** DoltHub stückweise pro Ticker/Datum mit Retry/Backoff und `query-limit`, nach `artifacts/sources/dolt_options/`; Coverage-/Lückenmatrix je Ticker/Tag (0-Zeilen-Tage, Bid/Ask-Spreads, IV-/Greeks-Qualität). Alpaca nur bei vorhandenen ENV/`.env`-Keys, sonst dokumentiert „nicht verfügbar“; keine Secrets ausgeben.
4. **P4 Simulationsläufe:** `run_thesis_simulation` mit `sources_dir=artifacts/sources`, `rules=config/thesis_rules.yaml`, festem `run_date`, `core_root` und Zielordnern unter `artifacts/thesis/simulation_quantlib/` (`pricing_mode="quantlib_theory"`) sowie — soweit Marktquotes vorliegen — `artifacts/thesis/simulation_market_mid/` (`pricing_mode="market_mid"`). Alle A39-Artefakte inkl. Manifest und vier 300-DPI-PNGs erzeugen; zwei frische Läufe auf Byte-Identität der Textartefakte/Manifest-Hashes prüfen.
5. **P5 Auswertung/Doku:** Coverage-/Datenlückenbericht und Laufkennzahlen (`counts`, `skipped`, `exit_status`, Trades/Summary/Stress, keine Profitabilitätsbehauptung) mit Quell-/Artefakt-Hashes und Reproduktionskommandos in `wissen/projekt/thesis-simulation-lauf.md` dokumentieren; Aufgabe, Projekt-Log und Entscheidungslog pflegen; Doku `THESIS_SIMULATION.md`/`README.md` nur bei Bedarf ergänzen.
6. **P6 Review/Tester:** `pytest -q` in `vol_pipeline_standalone` grün, Schutzpfade unverändert, Secret-Scan, Review/Tester-Freigabe; Ergebnisvorlage an die Projektleitung.

# Akzeptanzkriterien (Definition of Done)

- **Quellen vorhanden und belegt:** `artifacts/sources/sec_earnings/`, `yahoo/` (inkl. VIX) und `dolt_options/` enthalten nichtleere CSVs plus Manifeste; optionale Alpaca-Quelle ist entweder gelaufen oder begründet als „nicht verfügbar“ dokumentiert. Zeilenzahlen, Zeitraum, Ticker-Abdeckung, Fehltage/0-Zeilen-Tage und Quellqualität sind ausgewiesen.
- **Simulationslauf real:** Mindestens ein deterministischer `run_thesis_simulation`-Lauf auf den realen Quellen mit `pricing_mode="quantlib_theory"`; `market_mid`-Gegenprobe, soweit Quotes vorliegen (sonst mit `skipped`-Gründen dokumentiert). Alle A39-Artefakte (Trades CSV/JSON, Summary, Portfolio-Pfad, Meta, Report, vier 300-DPI-PNGs, Manifest) liegen vor; `thesis_meta.json` enthält `input_hashes`, `rules_pre_registration_hash`, `pricing_mode`/Engine, `quantlib_version=1.44.1`, `counts`, `stress`, `skipped`, `exit_status`.
- **Reproduzierbarkeit:** Ein zweiter Lauf in ein leeres Zielverzeichnis erzeugt byte-identische CSV-/JSON-/MD-Artefakte und identische Manifest-Hashes.
- **OKF-Doku:** `wissen/projekt/thesis-simulation-lauf.md` enthält Quellen-/Input-Hashes, Konfiguration, Kommandos, Coverage/Lücken, Laufkennzahlen und Artefakt-Hashes; strikte Trennung `market_mid` vs. `quantlib_theory`; Datenlimitationen (EOD statt Intraday, Indicative ≠ OPRA, Proxy ≠ IV, Modellpreis ≠ Fill, DoltHub-Provenienz/keine Redistribution) und keine Profitabilitätsbehauptung.
- **Schutz und Tests:** Keine Secrets in Repo/Artefakten/Doku; `pytest -q` in `vol_pipeline_standalone/` grün (mindestens 293 Tests + neue Testfälle); `git status`/`git diff` bestätigt 0 Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; keine neuen Abhängigkeiten außer dem bestehenden `QuantLib==1.44.1`; `config/thesis_rules.yaml` unverändert.
- **Abschluss:** Review und Tester PASS; Aufgabe auf `task_status: zur Abnahme`; Log/Entscheidungslog/Doku aktualisiert; Übergabe an Projektleitung.

# Testfälle (TDD)

- **T42.1 (Quellen-Inventur):** Quellen-Register, Loader-CLIs, Ticker-/Zeitraum-Parameter und Schreibziel-Guards sind belegt; keine unbekannten Pfade werden erfunden.
- **T42.2 (Keine Secrets):** Ein Secret-Scan über geänderte/erzeugte Textdateien und Doku findet keine Tokens/Keys; Alpaca-Keys stammen nur aus ENV/`.env` und erscheinen nicht in Logs/Artefakten.
- **T42.3 (SEC-Earnings):** `sec_earnings/earnings_events.csv` ist nichtleer, enthält die Pflichtspalten und Events im Studienfenster; Manifest mit SHA-256 vorhanden.
- **T42.4 (OHLCV + VIX):** `yahoo/ohlcv.csv` deckt die 8 Ticker plus `SPY, QQQ` ab; VIX-CSV vorhanden; Zeitraum bis `2026-11-04` belegt; Manifest vorhanden.
- **T42.5 (DoltHub-Coverage):** `dolt_options/option_chain.csv` ist nichtleer; Coverage-/Lückenmatrix je Ticker/Tag ist dokumentiert (inkl. Tage mit 0 Zeilen und Spread-/IV-Qualität).
- **T42.6 (Alpaca optional/fail-closed):** Ohne Keys bleibt Alpaca ungenutzt und wird dokumentiert; mit Keys entstehen keine Secret-Ausgaben und nur erlaubte Endpunkte (`snapshots` mit `feed=indicative`).
- **T42.7 (Simulation vollständig):** `run_thesis_simulation` erzeugt alle erwarteten Artefakte inkl. Manifest und vier 300-DPI-PNGs; `meta` enthält Regeln-/Input-Hashes, QuantLib-Version, Pricing-Modus und Zähler.
- **T42.8 (Determinismus):** Zwei Läufe in leere Zielordner liefern byte-identische Textartefakte und identische Manifest-Hashes.
- **T42.9 (Pricing-Trennung):** `quantlib_theory` markiert `fill_is_theoretical=True`; `market_mid` nutzt ausschließlich Marktquotes und führt fehlende Quotes als `skipped` mit Grund; keine Vermischung der Quellen.
- **T42.10 (Datenlücken sichtbar):** Report/Doku weist Coverage, `skipped`-Gründe, `exit_status` und Datenlimitationen explizit aus; keine erfundenen Werte oder Erfolgsbehauptungen.
- **T42.11 (Schutzpfade/Tests):** `pytest -q` in `vol_pipeline_standalone/` grün; keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; `config/thesis_rules.yaml` byte-identisch.
- **T42.12 (OKF-Abschluss):** `wissen/projekt/thesis-simulation-lauf.md`, Aufgaben-Ergebnisse, Projekt-Log und Entscheidungslog enthalten alle Hashes/Kommandos/Ergebnisse und verweisen auf Manifest/Artefakte; Aufgabe auf `zur Abnahme`.

# Betroffene Dateien

- `vol_pipeline_standalone/artifacts/sources/…` (generiert, gitignored)
- `vol_pipeline_standalone/artifacts/thesis/simulation_quantlib/…`, `vol_pipeline_standalone/artifacts/thesis/simulation_market_mid/…` (generiert, gitignored)
- `wissen/projekt/thesis-simulation-lauf.md` (neu: Lauf-, Coverage- und Hash-Doku)
- `wissen/aufgaben/a42-thesis-simulationslauf-reale-daten.md`, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/entscheidungen/log.md`
- `vol_pipeline_standalone/docs/THESIS_SIMULATION.md`/`README.md` nur bei Bedarf; betroffene A36–A39-Module nur bei testgedeckten Fehlerbehebungen
- `config/thesis_rules.yaml` bleibt unverändert

# Ergebnisse

- **2026-12-21 — Umsetzung (`coder`):**
  - **Datenbeschaffung über die A37-Loader (netto, ohne Secrets):**
    - **SEC EDGAR 8-K Item 2.02:** `artifacts/sources/sec_earnings/earnings_events.csv` mit **182 Events** (8 Ticker, `after_market` 144 / `pre_market` 38, `2021-01-26..2026-11-02`), Datei-SHA-256 `9b87f17c…a93bdb`, Manifest `109c1a20…62ddb9b`; gültiger SEC-User-Agent mit Kontakt gesetzt (kein Secret).
    - **Yahoo OHLCV + CBOE VIX:** `artifacts/sources/yahoo/ohlcv.csv` mit **14670 Zeilen** (10 Ticker inkl. `SPY, QQQ`, **je 1467 Zeilen**, `2021-01-04..2026-11-04`), `vix.csv` mit **9341 Zeilen** (`1990-01-02..2026-12-18`); Manifest `6465c040…c9e0e8`.
    - **DoltHub `post-no-preference/options` (EOD):** `artifacts/sources/dolt_options/option_chain.csv` mit **42176 Zeilen** aus **364 gezielten Ticker-Tag-Abfragen** (Entry-Date-Scope: t0-14 Handelstage und t0 für 182 Events) → **285 Tage mit Zeilen, 79 Nullzeilen-Tage**, `missing_raw_files=[]`; 4 ungültige Quotes und 4 negative Spreads, 22 nichtpositive IVs, sonst IV/Delta vollständig; `coverage_matrix.csv`, `coverage_summary.json`, `date_plan.json` erzeugt. Provenienz Community/unklare Lizenz → **nur interne Forschung, keine Redistribution**.
    - **Alpaca Basic/Indicative (optional, mit vorhandenen ENV/`.env`-Keys):** Contracts 154, Bars 5000, Trades 5000, Snapshots 100 (`feed=indicative`, `2024-03-01..2024-03-15`, `AAPL` Verfall `2024-03-15`), keine Secret-Ausgaben; **nicht für die Simulation verwendet**.
  - **Bugfixes (minimal, testgedeckt):** (1) `dolt_options_loader.main()` erzeugte keinen Getter → CLI-Exit 10; Fix `getter=_default_getter_factory(args.timeout)` + Regressionstest. (2) `thesis_event_study.load_event_study_sources` las VIX nur aus `cboe_vix/vix.csv`; Fallback auf den A37-Yahoo-Pfad `yahoo/vix.csv` ergänzt (`cboe_vix` bleibt vorrangig). (3) `thesis_simulation._simulate_one` gab frühe Skip-/Block-Notizen an falscher Tupelposition zurück → `skipped`/Report verloren Einträge; Reihenfolge korrigiert und drei 2-Tupel-Frühruckgaben auf 3 Tupel erweitert. Keine Regel-/Engine-Änderung, keine neuen Abhängigkeiten.
  - **Lauf `quantlib_theory`** (`artifacts/thesis/simulation_quantlib/`, Repro `simulation_quantlib_repro/`): 182 Events, 1057 Kandidaten, **210 Trades**, blocked_entries 847, skipped 1064 (`short_premium_stress_gate` 217, `portfolio_gate` 847); source_mix `quantlib_theory` 210; `exit_status=0`; QuantLib `1.44.1`, Engine `quantlib_black_scholes_merton_analytic`; Portfolio `100000.00 → 94655.73` USD, **−5.34 %**, Max Drawdown **11.13 %**, Win-Rate **40.95 %**, netto −5344.27 USD, fees 2824.90 USD, slippage 2308.51 USD; Splits Explore 185 / Validation 21 / Test 4, Regime 105/105, Exit-Gründe `iv_time_stop` 104, `underlying_stop` 48, `time_exit` 32, `target` 26. Manifest-SHA-256 `c5ba5c34…a0d40b29`.
  - **Lauf `market_mid`** (`artifacts/thesis/simulation_market_mid/`, Repro `simulation_market_mid_repro/`): 182 Events, 701 Kandidaten, **87 Trades**, blocked_entries 614, skipped 1187 (`market_mid_requires_quotes` 271, `short_premium_stress_gate` 253, `structure_error: no expiry within configured DTE range for S2` 48, `structure_error: quote missing usable IV` 1, `portfolio_gate` 614); source_mix `dolt_options` 87 (Entry strikt Marktquotes, Entry-Legs `quote_source=dolt_options`), Exit-Quellen `quantlib_theory` 87 (`exit_pricing_source=quantlib_theory`, A39-Exit-Fallback, da Tagesquotes außerhalb der Entry-Dates fehlen); Trade-`fill_is_theoretical=true` für alle 87 gemäß OR-Semantik aus Entry- und Exit-Fill (Entry-Fill bleibt Marktquote); `exit_status=0`; Portfolio `100000.00 → 90013.29` USD, **−9.99 %**, Max Drawdown **10.03 %**, Win-Rate **28.74 %**, netto −9986.71 USD, fees 568.10 USD, slippage 4227.84 USD; Splits Explore 81 / Validation 6 / Test 0, Regime 28/59, Exit-Gründe `iv_time_stop` 45, `time_exit` 21, `underlying_stop` 15, `target` 6. Manifest-SHA-256 `df90f2bc…f0b7c3dda`.
  - **Determinismus:** Für beide Modi erzeugte je ein zweiter Lauf in ein frisches Zielverzeichnis **byte-identische** Textartefakte und PNGs sowie identische Manifest-Hashes (`quantlib_theory` `c5ba5c34…`, `market_mid` `df90f2bc…`).
  - **Regeln/Schutz:** `config/thesis_rules.yaml` byte-identisch (SHA-256 `4b870aaa…af0dc7`), Pre-Registration-Hash `7d8b0ca8…1c8b8389`, `config/data_sources.yaml` SHA-256 `475efe87…cbdc469`; keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; `artifacts/` gitignored; keine Secrets.
  - **Tests:** Regressionsläufe `tests/test_thesis_data_sources.py` **22 passed**, `tests/test_thesis_event_study.py` **44 passed**, `tests/test_thesis_pricing_journal_stress.py` **21 passed**; neue Vertragsdatei `tests/test_thesis_real_run_contract.py` deckt **T42.1–T42.12** ab (**8 passed**); Gesamtsuite `cd vol_pipeline_standalone && python3 -m pytest -q` **321 passed** (Stand 2026-12-21).
  - **Doku:** neu `wissen/projekt/thesis-simulation-lauf.md` (Quellen-/Input-/Artefakt-Hashes, Konfiguration, Reproduktionskommandos, Coverage-/Lückenmatrix, Kennzahlen getrennt `quantlib_theory`/`market_mid`, Determinismus, Datenlimitationen inkl. EOD statt Intraday, Indicative ≠ OPRA, Proxy ≠ IV, Modellpreis ≠ Fill, DoltHub-Provenienz/keine Redistribution, Bugfix-Transparenz); Feature [F32](/features/f32-thesis-simulationslauf-reale-daten.md), `wissen/features.md`, `wissen/log.md`, `wissen/entscheidungen/log.md`, `wissen/aufgaben/index.md`; `docs/THESIS_DATA_SOURCES.md`/`THESIS_SIMULATION.md` minimal um Bugfix-Hinweise ergänzt.
  - **Abnahme (2026-12-21):** Die Projektleitung hat A42 am 2026-12-21 per Chat abgenommen („A42 ist fertig“). Master-Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → **321 passed**; Commit `e46b10b` gepusht; `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabenindex, F32/`features.md`, Entscheidungslog, Projekt-Log und Tagesplan aktualisiert. **Keine Profitabilitätsbehauptung** (beide Läufe netto negativ, kleine Stichproben, kein Live-Trading).
