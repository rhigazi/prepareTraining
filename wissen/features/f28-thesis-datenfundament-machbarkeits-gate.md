---
type: Feature
title: 'F28: Thesis-Datenfundament & Machbarkeits-Gate (freie Quellen)'
description: Freie Datenquellen für die Smolinski-These anbinden und im Machbarkeits-Gate prüfen — DoltHub-Options-EOD (primär), Alpaca Basic/Indicative (Intraday-Gegenprobe ab Feb 2024), Yahoo-OHLCV, SEC-EDGAR-8-K-2.02, CBOE-VIX, Options-Snapshot-Collector und kausaler Realized-Vol-Proxy; Urteil je These-Element, Provenienz/Qualität und Manifeste in vol_pipeline_standalone/.
status: umgesetzt
priority: hoch
---
# Ziel
Das Datenfundament für die Prüfung der Smolinski-These unter `vol_pipeline_standalone/` bereitstellen und in einem Machbarkeits-Gate belegen, welche These-Teile mit freien Quellen historisch prüfbar sind. Keine bezahlten Daten, keine Secrets in Artefakten, nur interne Forschung.

# Umfang
- **DoltHub-Options-Loader (`sources/dolt_options_loader.py`):** keylose SQL-API `post-no-preference/options`, chunked pro `act_symbol`/`date`, `LIMIT` 10000 (max 100000), Timeout 60 s, Retries/Backoff, optional `volatility_history`; Normalisierung `source=dolt_options`, `quote_type=eod`, `iv_source=dolt_vol`, `mid=(bid+ask)/2`, `relative_spread`.
- **Alpaca-Options-Loader (`sources/alpaca_options_loader.py`):** Contracts (inkl. `status=inactive`), 5-Min-Bars, Trades, Snapshots; Pacing ≤ 200 Calls/Minute; Keys nur aus ENV/`.env` (Scrubbing). Befund: `bars`/`trades` lehnen `feed` mit HTTP 400 ab, nur Snapshots akzeptieren `feed=indicative` (Basic ohne Greeks).
- **Yahoo-OHLCV-Loader (`sources/yahoo_loader.py`):** Chart-API per direktem urllib-Aufruf (AST-Import-Guard), Enddatum inklusiv, `--adjusted`-Semantik (O/H/L skaliert, Volumen roh), optional CBOE-VIX; eigener Cache unter `artifacts/sources/yahoo/`.
- **SEC-Earnings-Loader (`sources/sec_earnings_loader.py`):** Multi-Jahres-8-K-Item-2.02-Events mit `acceptanceDateTime` UTC, Session-Klassifikation in `America/New_York`, User-Agent-Pflicht, Cache. Befund: Config-Platzhalter-User-Agent wird mit HTTP 403 abgelehnt.
- **Snapshot-Collector (`sources/options_snapshot_collector.py`):** aktuelle Optionsketten (Yahoo/Alpaca) unter `artifacts/sources/options_snapshots/<YYYY-MM-DD>/` mit `snapshot_time` UTC und Manifest.
- **Proxy (`sources/realized_vol_proxy.py`):** kausaler Realized-Vol-/Gap-Proxy (`rv_cc_20`, `parkinson_20`, `garman_klass_20`, `gap_pct`), explizit `proxy_not_iv`; Eingabe-Hash im Manifest.
- **Gate-Runner (`sources/thesis_feasibility.py`):** Offline-/Live-Prüfung, Urteil je These-Element, Datenqualitätsmetriken, Provenienz, Zeitabdeckung; deterministischer Report `artifacts/thesis/feasibility_report.md`.
- **Register/Doku:** `config/data_sources.yaml`, `tests/fixtures/thesis/`, Nutzungsdoku `docs/THESIS_DATA_SOURCES.md`.

# Ergebnisse (2026-12-20)
- **Live-Gate:** alle Quellen `ok`; DoltHub-Stichprobe 254 Zeilen (lückenhafte Tagesabdeckung), SEC 182 Events (`2021-01-01..2026-11-04`), CBOE VIX 9341 Zeilen, Yahoo 1467 Zeilen bis inkl. `2026-11-04`, Alpaca Indicative `ok`; Dolt-vs-Alpaca-Stichprobe `AAPL240315C00180000`: `5.875000` vs. `5.800000` (`-1.2766 %`).
- **Urteile:** alle vier These-Elemente `prüfbar` mit Einschränkungen (EOD statt Intraday, keine echten OPRA-Fills, Proxy keine echte IV, keine Feiertagsklassifikation, Earnings-Gap nur Overnight-Gap).
- **Provenienz:** DoltHub-Community-Daten ohne dokumentierte Lizenz/ToS → nur interne Forschung, keine Redistribution.
- **Tests:** 232 grün (211 A36 + 21 fokussiert in `tests/test_thesis_data_sources.py`). Siehe Aufgabe [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md).
- **Abnahme:** Durch die Projektleitung am 2026-12-21 per Chat abgenommen („Abgenommen“); Commit `53a17b6`.

# Abgrenzung
- Keine Änderungen an A36-Modulen oder Altcode; A38 (IV-Event-Study & Regeldefinition) und A39 (Optionsstruktur, Journal & Risikosimulation) bauen auf dem Datenfundament auf.
- Keine bezahlten Abos (OPRA, CBOE DataShop), kein Scraping gegen ToS, keine erfundene IV-Historie.

# Verweise
- Aufgabe: [/aufgaben/a37-thesis-datenfundament-machbarkeit.md](/aufgaben/a37-thesis-datenfundament-machbarkeit.md)
- Betriebsdoku: `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`
- Quellen: [Datenquellen-Katalog](/projekt/datenquellen-katalog.md)
- Folgeaufgaben: [A38](/aufgaben/a38-iv-event-study-regeldefinition.md), [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md), [A40](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
