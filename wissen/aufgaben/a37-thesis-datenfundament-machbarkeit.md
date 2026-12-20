---
type: Task
title: 'A37: Thesis-Datenfundament & Machbarkeits-Gate (freie Quellen: Yahoo Finance, SEC EDGAR, Alpha Vantage optional)'
description: 'Daten- und Machbarkeits-Gate für die Smolinski-These: freie Quellen für Multi-Jahres-OHLCV (Yahoo Finance/yfinance), historische Earnings-Events (SEC EDGAR 8-K Item 2.02), aktuelle Options-/IV-Snapshots (Yahoo Finance, optional CBOE/Alpha Vantage nur frei) prüfen und anbinden. Keine bezahlten Daten; keine erfundene IV-Historie; klarer Proxy- und Forward-Snapshot-Plan; Point-in-Time-Schutz und Manifest in vol_pipeline_standalone/.'
task_status: geplant
phase: 3 Umsetzung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: Aufgabe angelegt, Planung/Freigabe ausstehend"
---

# Ziel

Das Datenfundament für die Prüfung der Smolinski-These unter `vol_pipeline_standalone/` aufbauen und in einem **Machbarkeits-Gate** ehrlich dokumentieren, welche These-Teile mit freien Quellen historisch prüfbar sind und welche nur per Proxy oder Forward-Sammlung.

**Abhängigkeit:** baut auf A36 (`vol_pipeline_standalone/`, Zero-Coupling, Reporting-/Manifest-Grundlagen) auf; A36 bleibt unberührt.

# Verbindliche Vorgaben (Projektleitung, 2026-12-20)

## Quellen (nur frei)

- **Underlying-OHLCV:** Yahoo Finance über das bereits installierte `yfinance` (0.2.66) — tägliche Historie mehrjährig; Intraday nur im von Yahoo verfügbaren Rückblickfenster. Kein Upgrade/keine neue Abhängigkeit ohne Freigabe.
- **Earnings-Events:** SEC EDGAR Submissions-API (`data.sec.gov/submissions/CIK….json`, User-Agent-Pflicht), Filter 8-K Item `2.02`, Zeitstempel `acceptanceDateTime` UTC; bestehende Grundidee aus A36 wiederverwenden (keine Änderung an `sec_edgar_events.py`-Vertrag ohne Test).
- **Options-/IV-Quellen (Gate):**
  - Yahoo Finance `Ticker.option_chain` liefert **nur aktuelle** Verfallstermine mit `bid`, `ask`, `lastPrice`, `impliedVolatility`, `volume`, `openInterest` (live verifiziert) — **keine historischen Optionsketten**.
  - CBOE Delayed Quotes / Nasdaq o. ä. nur als frei zugängliche Snapshot-Quellen prüfen.
  - Alpha Vantage nur freie Endpoints; `HISTORICAL_OPTIONS`/`REALTIME_OPTIONS` sind Premium → **nicht voraussetzen**, höchstens optionaler gemockter Adapter.
- **Nicht erlaubt:** kostenpflichtige Datenabos, Scraping gegen ToS, Secret in Artefakten, erfundene/kollektierte IV-Historie ohne Quellnachweis.

## Vorschlag Zeitraum & Universum (Default)

- **Zeitraum:** `2021-01-01` bis `2026-11-04` (Anschluss an Bestandsdaten-Ende).
- **Splits:** Explore/Train `2021-01-01–2024-12-31`; Validierung `2025-01-01–2025-12-31`; Test `2026-01-01–2026-11-04`.
- **Earnings-Aktien (8):** `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V` (bestehende Einzelaktien; `DIA` ist ETF ohne Earnings und bleibt nur Referenz).
- **Markt-/ETF-Referenzen:** `SPY, QQQ` (Regime und 0DTE-Vergleich); `DIA` optional als weitere ETF-Referenz.
- **Out-of-Ticker-Holdout:** `AAPL, AMZN` (bestehender Config-Default; nicht für Parametersuche/Exploration verwenden). Erwartete Ereigniszahl: ca. 8 Aktien × 23 Quartale ≈ 184 Earnings-Events (vor Filtern), ausreichend für erste Evidenz, aber kein Ersatz für echte IV-Historie.

# Arbeitspakete

1. **Quellen-Gate & Machbarkeitsbericht:** Jede Quelle auf Verfügbarkeit, Lizenz/ToS, Zeitabdeckung, Spalten, Rate-Limits, Reproduzierbarkeit und Point-in-Time-Tauglichkeit prüfen. Ergebnis in `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` mit klarem Urteil je These-Element:
   - Element 1 (IV-Ramp/Crush): nur mit echter IV-Historie voll prüfbar; wenn keine freie Historie existiert → `nicht historisch prüfbar mit freien Quellen`, Proxy + Forward-Sammlung.
   - Elemente 2–4: mit OHLCV/Earnings/Proxy und späteren Snapshots prüfbar, mit Einschränkungen.
2. **Yahoo-OHLCV-Loader:** read-only Download in isolierten Cache (`artifacts/sources/yahoo/`), deterministische Normalisierung (`timestamp` UTC, OHLCV, Ticker, Timeframe, adjusted-Flag), Hash-Manifest, keine Schreibzugriffe in `raw_data/`, `prepared_data/`, `runs/`. Netzaufrufe nur explizit über CLI-Flag, in Tests gemockt.
3. **Earnings-Event-Loader:** Multi-Jahres-8-K-2.02-Events für das Universum, Point-in-Time `acceptanceDateTime`; Mapping auf Event-CSV-Vertrag inkl. `event_type=earnings_8k`, `direction=0`, `confidence=1.0`; dokumentieren, ob Event vor/nach Börsenschluss (UTC vs. America/New_York) liegt.
4. **Options-Snapshot-Sammler:** Einmaliger/periodischer Snapshot-Abruf aktueller Optionsketten für das Universum (Yahoo; optional CBOE-Adapter), mit `snapshot_time` UTC, Bid/Ask/Mid, `impliedVolatility`, Greeks (falls vorhanden), Open Interest, Verfallsdatum, Strike, Call/Put; Ablage unter `artifacts/sources/options_snapshots/<datum>/…` mit Manifest. Kein Anspruch auf historische Ketten.
5. **Proxy-Modul:** dokumentierter, kausaler Realized-Vol-/Gap-Proxy aus OHLCV (z. B. 20-Tage-Realized-Vol, Parkinson/Garman-Klass, Earnings-Gap), explizit als `proxy_not_iv` markiert; niemals als IV bezeichnen. Formel/Parameter vor Auswertung festlegen.
6. **Datenqualitäts- & Kausalitäts-Gate:** Duplikate/NaT/fehlende Spalten, Split-/Dividenden-Konsistenz, Zeitordnung, keine Lookahead-Joins, Manifest/SHA-256, deterministische Ausgaben.

# Akzeptanzkriterien (Definition of Done)

- `cd vol_pipeline_standalone && python -m pytest -q` bleibt grün; neue Tests für Loader/Proxy/Gate laufen ohne echte Netzaufrufe (Mock/Fixtures).
- Ein dokumentierter CLI-Lauf kann mindestens für einen Ticker (Fixture oder echter Free-Abruf) OHLCV + SEC-Earnings-Events laden und manifestieren; vollständiger Multi-Ticker-Lauf ist optional und darf nicht in Tests laufen.
- Options-Snapshot-Sammler wurde gegen die Live-Yahoo-Kette (mind. 1 Ticker) einmal manuell verifiziert und schreibt nur in `artifacts/sources/options_snapshots/`.
- `feasibility_report.md` enthält für jedes These-Element ein klares Urteil `prüfbar` / `nur Proxy` / `nicht historisch prüfbar mit freien Quellen` inkl. Quellenangaben, Zeitabdeckung und Limitationen.
- Kein Key/Secret in Logs/Artefakten; keine Änderungen an Altcode/Core-Dateien/Alt-Runs; `git status` bestätigt nur neue Dateien unter `vol_pipeline_standalone/` (plus Aufgaben-/Doku-Dateien).
- Ergebnis ist ein reproduzierbares Datenmanifest mit relativen Pfaden und SHA-256-Hashes, keine Wall-Clock-Zeitstempel in Hash-relevanten Artefakten.

# Betroffene Dateien

- `vol_pipeline_standalone/src/vol_pipeline/sources/yahoo_loader.py`, `sec_earnings_loader.py`, `options_snapshot_collector.py`, `realized_vol_proxy.py`, `thesis_feasibility.py` (neue Module)
- `vol_pipeline_standalone/tests/test_thesis_data_sources.py`, Fixtures unter `tests/fixtures/thesis/`
- `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` (generiert), `artifacts/sources/…` (Cache, gitignored)
- Dokumentation: `wissen/log.md`, `wissen/entscheidungen/log.md` nach Umsetzung (durch `documenter`)

# Ergebnisse

- _Vom `documenter` zu pflegen._
