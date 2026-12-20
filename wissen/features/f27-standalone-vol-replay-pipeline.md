---
type: Feature
title: 'F27: Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling)'
description: Eigenständige Pipeline unter vol_pipeline_standalone/ mit Config-/Schema-/Contract-Validierung, read-only Dateninventur und Kausalitätsgate, Stresstest/Positionsgrößen-Cap und Circuit Breaker, 6-Schritt-Dry-Run mit deterministischen Exit-Codes, SEC-EDGAR-8-K-2.02-Importer, Alpha-Vantage-Adapter, News-Validator, Hybrid-A/B-Replay (News vs. session_proxy) und deterministischem Reporting — ohne Altcode-Imports, ohne Änderungen an Core-/Bestandsdaten, ohne neue Abhängigkeiten.
status: umgesetzt
priority: hoch
---
# Ziel
Die Validierungs-, Orchestrator- und Hybrid-News-Replay-Pipeline als komplett eigenständiges, von Altcode entkoppeltes Modul unter `vol_pipeline_standalone/` bereitstellen. Bestehende Kern- und Datenbestände werden ausschließlich lesend über `--data-root` referenziert; es gibt keine Alt-Imports, keine Schreibzugriffe außerhalb erlaubter Zielordner und keine Änderungen an Core-Dateien oder Alt-Runs. A36 liefert nur die Infrastruktur und **keine Evidenz zur Smolinski-These**.

# Umfang
- **Config-Guard (`config_guard.py`):** YAML/JSON-Laden, JSON Schema Draft 2020-12 und Scenario-Contract (`config/orchestrator_config.yaml`, `orchestrator_config.schema.json`, `scenario_contract.json`); Exit `1`, `prepared_data`-Trap, `overwrite_existing_runs: false`, `max_extreme_event_loss_pct <= 1.0`, `abort_criteria`.
- **Dateninventur & Kausalitätsgate (`data_inventory.py`):** read-only Prüfung von exakt 27 Raw- und 27 ML4T-Dateien inkl. `5Min`, Pflichtspalten, 18 `feat_*` ohne NaNs, Duplikate/NaT/NaN, `meta_t == t`, aufsteigende Zeitstempel; deterministisches SHA-256-Manifest (Exit `10`/`11`).
- **Stresstest & Circuit Breaker (`stress_sizing.py`):** reiner Rechner ohne Optionspreis-/IV-Modell; Positionsgrößen-Cap `< 1 %` (`floor(cap_usd / loss_per_contract)`), Extremlast, Drei-Zonen-Circuit-Breaker `Normal < 5 %`, `Caution 5–12 %` linear, `Halt >= 12 %`; Exit `20` bei Breach.
- **6-Schritt-Dry-Run (`orchestrator_dry_run.py`):** Config-/Schutz-Guard, Inventur, Stresstest, Smoke-Replay/`detect_single_ticker_bias`, Hybrid-Replay/Reporting im Staging, Core-Post-Hash und atomare Finalisierung; Exit-Codes `0, 1, 10, 11, 12, 20, 30, 40, 50` (plus argparse `2`, kein `--allow-run-overwrite`, optional `--run-pytest`, Contract-Prüfung für `--scenario-summary`).
- **SEC-EDGAR-8-K-2.02-Importer (`sec_edgar_events.py`):** Company-Tickers-/CIK-Mapping, Submissions-Abruf, Filter 8-K Item `2.02`, `acceptanceDateTime` → UTC-CSV-Vertrag, User-Agent, Cache, Offline-Fixtures, keine echten Netzaufrufe in Tests.
- **Alpha-Vantage-Adapter (`av_news_fetcher.py`):** optionaler Premium-Adapter (`NEWS_SENTIMENT`/`EARNINGS`), Secret-Fallback `ALPHA_VANTAGE_API_KEY` → `ALPHAVANTAGE_API_KEY` → Colab-Userdata, Einzel-Ticker-Abfragen (kein Bulk-Batching), Premium-/Rate-Limit-/Fehlerantworten → Exit `21` (gemockt), Secret-freie Meldungen.
- **News-Validator (`news_validator.py`):** fail-closed; Exits `0/10/11/12/13`; strenge Ganzzahl-`direction` in `{-1,0,1}`, explizite Zeitzone, Duplikate, Wertebereiche, Lookahead (`available_at > timestamp`) und 0 kausale Treffermöglichkeit.
- **Hybrid-A/B-Replay (`news_ab_replay.py`):** `merge_asof(..., direction="backward")` mit `max_lookback_minutes=240`, Source-Priorität News > `session_proxy`, Kohorten `raw_additive_signal`/`in_context_aligned`/`out_of_or_against_context` je `(cohort, context_source, split)` (optional `--by-ticker`), Deltas, `NaN`-Politik. `session_proxy` = Mo–Fr `09:30–16:00 America/New_York` (DST über `zoneinfo`).
- **Demo-SMA-Signale (`demo_signals.py`):** deterministischer SMA-Cross-Generator aus Rohdaten (read-only), klar als Demo markiert, kein Handelsedge-Versprechen.
- **Deterministisches Reporting (`reporting.py`):** `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json` und 300-DPI-PNG `scenario_comparison.png`; Textartefakte byte-identisch über zwei leere Zielordner, keine Wall-Clock-Zeitstempel/absoluten Pfade, keine Secrets.

# Abgrenzung
- **Nicht in A36:** A37 (Options-/IV-Datenfundament), A38 (IV-Event-Study/Regeln), A39 (QuantLib-Risikosimulation), A40 (Evidenz-Gate), AP5 (eigene RL-/Ablations-Simulation), Options-/IV-Journal, GDELT-Importer.
- Keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`, `definitions/**` oder Bestandsaufgaben; kein neues venv, keine neuen Abhängigkeiten (nur vorhandene `pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`).
- Zero-Coupling auch sprachlich: kein Import aus `rl_trader`, `prepareTraining` oder alten Run-Modulen (AST-/Isolationstest).

# Verweise
- Aufgabe: [/aufgaben/a36-standalone-vol-pipeline.md](/aufgaben/a36-standalone-vol-pipeline.md)
- TDD-Plan: `vol_pipeline_standalone/PLAN.md`
- Dokumentation: `vol_pipeline_standalone/README.md` (Aufruf, Exit-Codes, Datenverträge, Proxy-Definition, Quellenstatus, Abgrenzung)
- Datenquellen: [Datenquellen-Katalog](/projekt/datenquellen-katalog.md)
- Folgeaufgaben: [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md), [A38](/aufgaben/a38-iv-event-study-regeldefinition.md), [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md), [A40](/aufgaben/a40-evidenz-gate-abschlussbericht.md)

# Stand & Ergebnisse (2026-12-20, A36)
**Status:** umgesetzt, Review freigabefähig, `zur Abnahme` durch die Projektleitung; die Abnahme steht aus.
**Module/Tests:** 10 Module unter `vol_pipeline_standalone/src/vol_pipeline/`, Config/Schema/Contract, Tests mit Fixtures (`test_config_and_dry_run.py`, `test_news_validator_and_replay.py`, `test_causality_and_isolation.py`), `README.md`, `PLAN.md`.
**Tests:** `cd vol_pipeline_standalone && python -m pytest -q` → **211 passed**, keine Skips/xFails; `-k real_data_root_readonly_optional` → **1 passed** (read-only Probelauf gegen `/content/prepareTraining`, Exit `0`); keine Secrets, kein echtes Netz in Tests, keine Änderungen an Core-/Bestandsdaten.
**Review:** Bericht mit 5 mittleren Befunden M1–M5 und G1/G2; alle behoben (M1 AV-Marker nur Top-Level außerhalb `feed`, M2 Ablehnung von Windows-Drive-Pfaden, M3 zentraler Schreibziel-Guard in allen schreibenden CLIs mit Exit `12`, M4 `is_ko`-bool-Parsing, M5 Contract-Prüfung `--scenario-summary`, G1 guarded `google.colab`-Import, G2 Cache-Pfad-Doku). Re-Review: **freigabefähig**.
**Determinismus:** `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json` byte-identisch über zwei leere Zielordner; PNG separat auf Existenz/DPI `300` geprüft. Siehe Aufgabe [A36](/aufgaben/a36-standalone-vol-pipeline.md).
