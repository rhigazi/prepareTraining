---
type: Task
title: 'A37: Thesis-Datenfundament & Machbarkeits-Gate (freie Quellen: Alpaca Basic, Yahoo Finance, SEC EDGAR)'
description: 'Daten- und Machbarkeits-Gate für die Smolinski-These: freie Quellen für Multi-Jahres-OHLCV (Yahoo Finance/yfinance), historische Earnings-Events (SEC EDGAR 8-K Item 2.02) und historische Optionsdaten (Alpaca Basic/Indicative seit Feb 2024; Yahoo/CBOE nur aktuelle bzw. EOD-Snapshots) prüfen und anbinden. Keine bezahlten Daten; klare Trennung von OPRA und Indicative; Proxy- und Forward-Snapshot-Plan; Point-in-Time-Schutz und Manifest in vol_pipeline_standalone/.'
task_status: geplant
phase: 3 Umsetzung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: Aufgabe angelegt, Planung/Freigabe ausstehend"
---

# Ziel

Das Datenfundament für die Prüfung der Smolinski-These unter `vol_pipeline_standalone/` aufbauen und in einem **Machbarkeits-Gate** dokumentieren, welche These-Teile mit freien Quellen historisch prüfbar sind und welche nur per Proxy oder Forward-Sammlung.

**Abhängigkeit:** baut auf A36 (`vol_pipeline_standalone/`, Zero-Coupling, Reporting-/Manifest-Grundlagen) auf; A36 bleibt unberührt.

# Verbindliche Vorgaben (Projektleitung, 2026-12-20)

## Quellen (nur frei)

- **Alpaca Basic (kostenlos) — primäre historische Optionsquelle ab Feb 2024:**
  - Marktdata-API liefert historische US-Optionsdaten **seit Februar 2024**: Bars, Trades, Quotes, Greeks und Chain-Snapshots (Doku Alpaca „Historical Option Data“).
  - Free-Tier „Basic“ nutzt den **Indicative Pricing Feed** (freie Ableitung des OPRA-Feeds; Quotes sind keine echten OPRA-Quotes, Trades 15 Min verzögert). **OPRA** nur mit kostenpflichtigem Algo Trader Plus ($99/Monat) — **nicht verwenden**.
  - Basic-Limits laut Alpaca-Doku: 200 API-Calls/Minute, historische Daten mit 15-Minuten-Einschränkung. Keys ausschließlich aus `APCA_API_KEY_ID`/`APCA_API_SECRET_KEY` bzw. Colab-Secrets; niemals in Logs/Artefakten. Vor Planung im Gate real prüfen: welcher `feed`-Parameter akzeptiert wird, ob Quotes/Bars/Trades/Greeks/Chain-Snapshots für abgelaufene Kontrakte verfügbar sind (Forenbericht: teils HTTP 404 bei historischen Quotes) und wie Pagination/Limits funktionieren.
  - Ablage der Rohantworten/Caches unter `artifacts/sources/alpaca/` mit Manifest; keine echten API-Aufrufe in Tests (Mock/Fixtures).
- **Yahoo Finance (`yfinance` 0.2.66 bereits installiert):**
  - Multi-Jahres-OHLCV (daily; intraday nur im Yahoo-Rückblickfenster) für Universum; `Ticker.option_chain` liefert **nur aktuelle** Verfallstermine mit `bid`, `ask`, `lastPrice`, `impliedVolatility`, `volume`, `openInterest` (live verifiziert) — keine historischen Optionsketten.
- **SEC EDGAR Submissions-API:** historische 8-K Item `2.02`-Earnings-Events inkl. `acceptanceDateTime` UTC (User-Agent-Pflicht), freie Standardquelle für Earnings-Timing.
- **CBOE/weitere freie EOD-Quelle:** im Feasibility-Gate prüfen, ob eine frei zugängliche historische EOD-Optionskette existiert (Reddit-Hinweis „CBOE EOD free“, CBOE-Seite nennt primär Volumen-Downloads/DataShop — nicht voraussetzen). Nur wenn frei und ToS-konform nutzbar.
- **Nicht erlaubt:** kostenpflichtige Abos (Algo Trader Plus, Polygon/Massive, ThetaData, OptionsDX, CBOE DataShop), Scraping gegen ToS, Secret in Artefakten, erfundene IV-Historie. Bezahlte Anbieter nur als dokumentierte Vergleichsalternative im Bericht.

## Vorschlag Zeitraum & Universum (Default, mit Alpaca angepasst)

- **Langhistorie (2021-01-01 bis 2026-11-04):** Yahoo-OHLCV + SEC-Earnings für Event-Study mit Realized-Vol-/Gap-Proxy (Elemente 2–4, Proxy-Teil).
- **Options-realistische Simulation (2024-02-01 bis 2026-11-04):** Alpaca-Basic-Indicative-Daten (seit Feb 2024); vorbehaltlich Gate-Bestätigung der verfügbaren Felder/Feed-Qualität.
- **Splits Options-Simulation:** Explore `2024-02-01–2025-09-30`; Validierung `2025-10-01–2026-03-31`; Test `2026-04-01–2026-11-04`.
- **Earnings-Aktien (8):** `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`; `DIA` nur ETF-Referenz.
- **Markt-/ETF-Referenzen:** `SPY, QQQ`.
- **Out-of-Ticker-Holdout:** `AAPL, AMZN` (nicht für Exploration/Tuning).
- **Stichprobenhinweis:** 2024-02 bis 2026-11 ≈ 11 Quartale × 8 Aktien ≈ 88 Events (vor Liquiditätsfiltern). Für belastbare LLN/Evidenz ggf. Universum später erweitern oder Forward-Snapshots sammeln; Gate weist Unterdeckung aus.

## Weitere Befunde aus dem Reddit-Thread (r/algotrading, „Historical option data“)

- Realistische Options-Backtests scheitern an fehlenden echten Intraday-Quotes/Spreads/IV-Verschiebungen; Flat-Vol-Black-Scholes liefert auf Indizes (SPX) unbrauchbare Ergebnisse, da Vol-Oberfläche/Skew und Intraday-Bewegung fehlen. Für uns: QuantLib nur mit dokumentierter Vol-Oberfläche/IV-Quelle, kein einzelner Flat-IV-Wert als „Realität“.
- Genannte Optionen: CBOE EOD (angeblich frei für Tageschluss), Polygon/Massive (~30 $/Monat für 15-min-Snapshots), ThetaData (höhere Qualität, teuer), OptionsDX, eigener Forward-Collector (VPS/Raspberry Pi). Für A37 gilt: **Alpaca Basic ist die freie Hauptquelle; Forward-Collector bleibt sinnvoll für laufende echte OPRA-nahe Snapshots.**
- Ausführungsrealismus: erste 30 Minuten nach Börsenöffnung haben weite Spreads; 10:30-Einstiege vs. Open können Ergebnisse verändern; Mid-Fills sind nicht automatisch realistisch → Fill-/Slippage-Modell in A39.

# Arbeitspakete

1. **Quellen-Gate & Machbarkeitsbericht (`artifacts/thesis/feasibility_report.md`):** für jede Quelle Verfügbarkeit, Lizenz/ToS, Zeitabdeckung, Spalten, Rate-Limits, Feed-Qualität (Indicative vs. OPRA), Point-in-Time-Tauglichkeit prüfen; klares Urteil je These-Element:
   - Element 1 (IV-Ramp/Crush): mit Alpaca Indicative 2024-02–2026-11 teilweise prüfbar (Indicative-Qualität kennzeichnen); davor nur Proxy.
   - Elemente 2–4: prüfbar mit Einschränkungen.
   - Explizit ausweisen, welche Felder/Endpunkte im Basic-Tier tatsächlich liefern (Testskript mit Env-Keys, kein Key-Log).
2. **Alpaca-Options-Loader:** Abruf historischer Optionsdaten (Bars/Trades/Quotes/Greeks/Chain-Snapshots, je nach Gate-Verfügbarkeit) für das Universum 2024-02–2026-11; `feed=indicative` explizit; Pagination/Rate-Pacing (<=200/min); Expired Contracts berücksichtigen; Normalisierung auf eigenes Schema (`timestamp`, `ticker`, `contract_symbol`, `expiry`, `strike`, `option_type`, `bid`, `ask`, `mid`, `last`, `volume`, `open_interest`, `implied_volatility`, `delta`, `gamma`, `theta`, `vega`, `feed_quality`); Manifest mit SHA-256.
3. **Yahoo-OHLCV-Loader:** read-only Download in getrennten Cache (`artifacts/sources/yahoo/`), Normalisierung UTC/OHLCV/Ticker/Timeframe/adjusted-Flag, Hash-Manifest, keine Schreibzugriffe in `raw_data/`, `prepared_data/`, `runs/`. Netzaufrufe nur explizit, in Tests gemockt.
4. **SEC-Earnings-Event-Loader:** Multi-Jahres-8-K-2.02-Events für das Universum, Point-in-Time `acceptanceDateTime`; Mapping auf Event-CSV-Vertrag inkl. `event_type=earnings_8k`, `direction=0`, `confidence=1.0`; Session-Klassifikation (vor/nach Börsenschluss in America/New_York).
5. **Options-Snapshot-/Forward-Collector:** täglicher/periodischer Snapshot aktueller Optionsketten (Alpaca/Yahoo, optional CBOE) mit `snapshot_time` UTC, Bid/Ask/Mid, IV, Griechen (falls vorhanden), OI; Ablage unter `artifacts/sources/options_snapshots/<datum>/` mit Manifest. Kein Anspruch auf historische Ketten vor Start; dient als wachsende OPRA-nahe Ergänzung.
6. **Proxy-Modul:** dokumentierter, kausaler Realized-Vol-/Gap-Proxy aus OHLCV (z. B. 20-Tage-Realized-Vol, Parkinson/Garman-Klass, Earnings-Gap), explizit `proxy_not_iv`; Formel/Parameter vor Auswertung festlegen.
7. **Datenqualitäts- & Kausalitäts-Gate:** Duplikate/NaT/fehlende Spalten, Split-/Dividenden-Konsistenz, Zeitordnung, keine Lookahead-Joins, Manifest/SHA-256, deterministische Ausgaben; Datumsabdeckung und Stichprobenzahlen je Quelle berichten.

# Akzeptanzkriterien (Definition of Done)

- `cd vol_pipeline_standalone && python -m pytest -q` bleibt grün; neue Tests für Loader/Proxy/Gate laufen ohne echte Netzaufrufe (Mock/Fixtures).
- Ein dokumentierter Gate-Lauf prüft Alpaca Basic mit Env-Keys (z. B. 1 Ticker, kurzer Zeitraum) und protokolliert ohne Secret: verfügbare Endpunkte/Felder, Feed-Qualität, Rate-Limit, Datenabdeckung seit Feb 2024 und Gültigkeit für expired contracts.
- Mindestens ein Fixture-/Mock-Lauf je Loader (Alpaca Options, Yahoo OHLCV, SEC Earnings, Proxy) erzeugt normalisierte CSV/Parquet-Artefakte + Manifest unter `artifacts/sources/...`; keine Schreibzugriffe außerhalb isolierter Artefaktpfade.
- `feasibility_report.md` enthält für jedes These-Element ein klares Urteil (`prüfbar` / `nur Proxy` / `nicht historisch prüfbar mit freien Quellen`), die Indicative-Qualität und die Stichproben-/Zeitraumabdeckung.
- Kein Key/Secret in Logs/Artefakten; keine Änderungen an Altcode/Core-Dateien/Alt-Runs; `git status` bestätigt nur neue Dateien unter `vol_pipeline_standalone/` (plus Aufgaben-/Doku-Dateien).
- Ergebnis ist ein reproduzierbares Datenmanifest mit relativen Pfaden und SHA-256-Hashes, keine Wall-Clock-Zeitstempel in Hash-relevanten Artefakten.

# Betroffene Dateien

- `vol_pipeline_standalone/src/vol_pipeline/sources/alpaca_options_loader.py`, `yahoo_loader.py`, `sec_earnings_loader.py`, `options_snapshot_collector.py`, `realized_vol_proxy.py`, `thesis_feasibility.py` (neue Module)
- `vol_pipeline_standalone/tests/test_thesis_data_sources.py`, Fixtures unter `tests/fixtures/thesis/`
- `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` (generiert), `artifacts/sources/…` (Cache, gitignored)
- Dokumentation: `wissen/log.md`, `wissen/entscheidungen/log.md` nach Umsetzung (durch `documenter`)

# Ergebnisse

- _Vom `documenter` zu pflegen._
