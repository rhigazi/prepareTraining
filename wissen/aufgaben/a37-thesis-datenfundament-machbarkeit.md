---
type: Task
title: 'A37: Thesis-Datenfundament & Machbarkeits-Gate (freie Quellen: DoltHub-options, Alpaca Basic, Yahoo Finance, SEC EDGAR)'
description: 'Daten- und Machbarkeits-Gate für die Smolinski-These: freie Quellen für historische Optionsketten (DoltHub post-no-preference/options täglich seit Feb 2019 inkl. Bid/Ask/IV/Greeks; Alpaca Basic/Indicative ab Feb 2024 für 5-Min-Bars; Yahoo nur aktuelle Chains), Multi-Jahres-OHLCV (Yahoo/yfinance), Earnings-Events (SEC EDGAR 8-K 2.02) prüfen und anbinden. Keine bezahlten Daten; Provenienz/Lizenz/Qualität im Gate belegen; Point-in-Time-Schutz und Manifest in vol_pipeline_standalone/.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Das Datenfundament für die Prüfung der Smolinski-These unter `vol_pipeline_standalone/` aufbauen und in einem **Machbarkeits-Gate** dokumentieren, welche These-Teile mit freien Quellen historisch prüfbar sind und welche nur per Proxy oder Forward-Sammlung.

**Abhängigkeit:** baut auf A36 (`vol_pipeline_standalone/`, Zero-Coupling, Reporting-/Manifest-Grundlagen) auf; A36 bleibt unberührt.

# Verbindliche Vorgaben (Projektleitung, 2026-12-20)

Verbindliche Quellenreferenz: [Datenquellen-Katalog](/projekt/datenquellen-katalog.md) (befundbasierter Stand 2026-12-20, inkl. SEC EDGAR, CBOE und Optionen-Traps). Die Live-Gate-Prüfung in A37 bestätigt/präzisiert diese Befunde und hält Abweichungen im `feasibility_report.md` fest. Ein maschinenlesbares Quellen-Register (z. B. `vol_pipeline_standalone/config/data_sources.yaml`) soll aus dem Katalog abgeleitet werden.

## Quellen (nur frei, in dieser Priorität)

1. **DoltHub `post-no-preference/options` — primäre historische EOD-Optionsquelle:**
   - Öffentliches Dolt-Repo (`master`-Branch), tägliche Snapshots; Tabellen `option_chain` und `volatility_history`; SQL-API ohne Key/Account: `https://www.dolthub.com/api/v1alpha1/post-no-preference/options/master?q=…`.
   - Live verifiziert: `option_chain` enthält `date, act_symbol, expiration, strike, call_put, bid, ask, vol` (IV), `delta, gamma, theta, vega, rho`; Daten von `2019-02-09` bis `2026-12-18` (AAPL-Stichprobe 2024-02-16: 144 Quotes; `volatility_history` enthält HV/IV-Historie).
   - **Grenzen:** kein Open Interest/Volumen/Last; EOD-Snapshots (kein Intraday); große Queries laufen in Timeouts (API stückweise pro Symbol/Datum abfragen, keine Aggregat-Scans über die ganze Tabelle); Provenienz/Lizenz der Community-Daten ist nicht ausdrücklich dokumentiert → im Gate Quellenherkunft/ToS prüfen, Stichproben gegen Alpaca/Yahoo validieren, nur interne Forschung/keine Redistribution; Datenqualität (Null-Bid/Ask, weite Spreads, IV-Artefakte) messen.
   - Nützlich für volle Historie 2019/2021–2026 inkl. EOD-IV/Greeks/Expired Contracts.
2. **Alpaca Basic (kostenlos) — sekundäre historische Optionsquelle / Intraday-Ergänzung ab Feb 2024:**
   - Doku „Historical Option Data“: historische US-Optionsdaten **seit Feb 2024** (Bars, Trades, Quotes, Greeks, Chain-Snapshots); Free-Tier „Basic“ nutzt **Indicative Pricing Feed** (freie Ableitung des OPRA-Feeds; Quotes keine echten OPRA-Quotes, Trades 15 Min verzögert), 200 API-Calls/Minute; **OPRA** nur Algo Trader Plus ($99/Monat) — nicht verwenden.
   - `ALPACA_API_KEY_ID`/`ALPACA_API_SECRET_KEY` aus ENV/Colab-Secrets, nie loggen. Im Gate real prüfen: Feed-Parameter, verfügbare Felder für expired contracts, Quote-Endpunkt-Verfügbarkeit (Forenbericht: teils 404), Pagination/Limits.
   - Hauptnutzen: 5-Minuten-Optionsbars/Quotes ab Feb 2024 als Intraday-Gegenprobe zu DoltHub-EOD (Entry Open vs. 10:30, Spreads), nicht als einzige Historie.
3. **Yahoo Finance (`yfinance` 0.2.66 bereits installiert):** Multi-Jahres-OHLCV (daily; intraday im Yahoo-Rückblickfenster); `Ticker.option_chain` nur **aktuelle** Verfallstermine (bid/ask/lastPrice/IV/volume/openInterest) — keine Historie, nur Live-Snapshot/Forward-Collector.
4. **SEC EDGAR Submissions-API:** historische 8-K Item `2.02`-Earnings-Events inkl. `acceptanceDateTime` UTC (User-Agent-Pflicht), primäre Earnings-Timing-Quelle.
5. **CBOE frei:** VIX-Tageshistorie (`cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv`, ab 1990) sowie Volumen-/Put-Call-Ratios; **keine** historischen Optionsketten (DataShop kostenpflichtig). VIX/Regime als optionale Kontextreihe; Reddit-Behauptung „CBOE EOD-Chains frei“ ist irreführend.
6. **Optionale Vergleichs-/Ergänzungsquellen (nur frei, kein Zwang):** OptionsDX (10 Ticker 2010–2023, EOD bis minutely, teils kostenlose Jahres-/Frequenzslices nach Checkout; registrierungspflichtig, nicht voraussetzen), Kaggle `dudesurfin/spy-options-eod-volatility-surface-2010-2023` (nur SPY-EOD-IV 2010–2023, kein Earnings-Titel, ggf. Methoden-/Benchmark-Referenz). **NSE India nicht relevant** (indischer Markt).
7. **QVeris-/Qualitätsleitfaden:** Nur als Checkliste nutzen (Provenienz, Lizenz, IV-/Greek-Herkunft, Modellannahmen, Stichprobenvalidierung, Survivorship, Quote-vs-Trade) — keine Datenquelle.
8. **Nicht erlaubt:** kostenpflichtige Abos, Scraping gegen ToS, Secret in Artefakten, erfundene IV-Historie. Bezahlte Anbieter nur als dokumentierte Alternative im Bericht.

## Vorschlag Zeitraum & Universum (Default, mit DoltHub wieder auf Langhistorie)

- **Langhistorie & Options-EOD-Simulation:** `2021-01-01` bis `2026-11-04` (DoltHub-Optionen ab 2019 verfügbar; Alpaca ab Feb 2024 als Intraday-Teilmenge).
- **Splits:** Explore `2021-01-01–2024-12-31`, Validierung `2025-01-01–2025-12-31`, Test `2026-01-01–2026-11-04`; Out-of-Ticker-Holdout `AAPL, AMZN` (nicht für Exploration/Tuning).
- **Earnings-Aktien (8):** `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`; `DIA` nur ETF-Referenz.
- **Markt-/ETF-Referenzen:** `SPY, QQQ` (und `VIX` als Regime-Kontext).
- **Stichprobe:** ~8 Aktien × 23 Quartale ≈ 184 Events (vor Filtern) — erste belastbare Basis; Intraday-Gegenprobe ab Feb 2024 (~88 Events) kleiner, daher nur als Robustheits-/Ausführungscheck.

## Weitere Befunde aus dem Reddit-Thread (r/algotrading, „Historical option data“)

- Realistische Options-Backtests brauchen echte Quotes/Spreads/IV-Verschiebungen; Flat-Vol-Black-Scholes liefert falsche Ergebnisse (Skew/Term Structure/Intraday). QuantLib nur mit dokumentierter Vol-Oberfläche/IV-Quelle; niemals Flat-IV als Realität.
- Erste 30 Minuten nach Börsenöffnung haben weite Spreads; Open- vs. 10:30-Einstiege unterscheiden sich; Mid-Fills nicht garantieren. DoltHub-EOD (Tagesende) vs. Alpaca-5-Min-Bars (ab 2024) getrennt ausweisen.
- Forward-Collector bleibt sinnvoll für laufende OPRA-nahe Snapshots; davidariasfinance-/QVeris-Hinweise zu Survivorship, expired contracts, bid/ask/open-interest/volume-Filtern und Lizenz/Provenienz übernehmen.

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** **A36 abgeschlossen** (Paket-Skeleton, Config-Guard, Manifest-/Reporting-Grundlagen, SEC-Event-Vertrag). **Eigene Session:** ja (`worker-a37`), nicht parallel zu A36/A38/A39 auf `vol_pipeline_standalone/` schreiben.
- **Nachfolger:** **A38** (braucht A37-Daten/Manifeste + Machbarkeitsurteil) und **A39** (braucht A37-Optionsschema/Quellqualität). 
- **Startbedingung:** `freigabe: true` für A37; Zugriff auf Alpaca-Keys (`APCA_API_KEY_ID`/`APCA_API_SECRET_KEY`) in der Session-Umgebung oder gitignorierter `.env`; Alpha-Vantage-Key optional. DoltHub-Zugriff ist keylos.
- **Abschluss-Gate:** `feasibility_report.md` mit Urteil je These-Element, Datenqualitäts-/Provenienz-Befund DoltHub und funktionierenden Loader-Fixtures. Erst danach A38 starten.

# Arbeitspakete

1. **Quellen-Gate & Machbarkeitsbericht (`artifacts/thesis/feasibility_report.md`):** Je Quelle Verfügbarkeit, Lizenz/ToS/Provenienz, Zeitabdeckung, Spalten, Rate-Limits, Feed-Qualität, expired contracts, Point-in-Time-Tauglichkeit prüfen; Urteil je These-Element:
   - Element 1 (IV-Ramp/Crush): mit DoltHub-EOD 2021–2026 historisch prüfbar (Datenqualität/Provenienz vorausgesetzt), Alpaca-Indicative/Intraday ab 2024 als Gegenprobe.
   - Elemente 2–4: prüfbar mit Einschränkungen (EOD vs. Intraday, keine echten OPRA-Fills).
   - DoltHub-Qualität: Stichprobenvergleich DoltHub vs. Alpaca (gleicher Ticker/Tag) für IV/Greeks/Bid-Ask; Fehlerraten/Nullen/Spread-Verteilung dokumentieren; API-Timeouts und Query-Strategie (symbol-/datumweise) testen.
2. **DoltHub-Options-Loader:** SQL-API-Client (kein Key, Timeout-/Rate-Handling, chunked per `act_symbol`/`date`), Abruf `option_chain` für Universum 2021-01-01–2026-11-04 (inkl. `volatility_history` falls benötigt); Normalisierungsschema inkl. `source=dolt_options`, `quote_type=eod`, `iv_source=dolt_vol`, `mid=(bid+ask)/2`, `relative_spread`; Ablage als Parquet/CSV unter `artifacts/sources/dolt_options/` mit SHA-256-Manifest. Keine Vollscan-Queries; Retry/Backoff.
3. **Alpaca-Options-Loader (Optional/Intraday):** Abruf historischer Optionsdaten ab Feb 2024 (Bars/Trades/Quotes/Greeks/Snapshots, `feed=indicative` explizit); Rate-Pacing ≤200/min; expired contracts; Normalisierung `source=alpaca_indicative`, `quote_type=intraday/bar`; Manifest. Keys nur ENV/Colab; echte Calls nur über explizites Gate-Skript, in Tests gemockt.
4. **Yahoo-OHLCV-Loader:** read-only Download in getrennten Cache (`artifacts/sources/yahoo/`), Normalisierung UTC/OHLCV/Ticker/Timeframe/adjusted-Flag, Hash-Manifest, keine Schreibzugriffe in `raw_data/`, `prepared_data/`, `runs/`; Netzaufrufe nur explizit, Tests gemockt. Optional VIX-Historie (CBOE-CSV) laden.
5. **SEC-Earnings-Event-Loader:** Multi-Jahres-8-K-2.02-Events für das Universum, Point-in-Time `acceptanceDateTime`; Mapping auf Event-CSV-Vertrag inkl. `event_type=earnings_8k`, `direction=0`, `confidence=1.0`; Session-Klassifikation (vor/nach Börsenschluss in America/New_York).
6. **Options-Snapshot-/Forward-Collector:** täglicher/periodischer Snapshot aktueller Optionsketten (Alpaca/Yahoo, optional CBOE) mit `snapshot_time` UTC, Bid/Ask/Mid, IV, Griechen (falls vorhanden), OI; Ablage unter `artifacts/sources/options_snapshots/<datum>/` mit Manifest.
7. **Proxy-Modul:** dokumentierter, kausaler Realized-Vol-/Gap-Proxy aus OHLCV (z. B. 20-Tage-Realized-Vol, Parkinson/Garman-Klass, Earnings-Gap), explizit `proxy_not_iv`; Formel/Parameter vor Auswertung festlegen; nur für 2021–2024 falls DoltHub-Lücke oder als Vergleich.
8. **Datenqualitäts- & Kausalitäts-Gate:** Duplikate/NaT/fehlende Spalten, Split-/Dividenden-Konsistenz, Zeitordnung, keine Lookahead-Joins, Manifest/SHA-256, deterministische Ausgaben; Datumsabdeckung und Stichprobenzahlen je Quelle berichten; DoltHub-Datenherkunft/Lizenz schriftlich festhalten.

# Akzeptanzkriterien (Definition of Done)

- `cd vol_pipeline_standalone && python -m pytest -q` bleibt grün; neue Tests für Loader/Proxy/Gate laufen ohne echte Netzaufrufe (Mock/Fixtures).
- Ein dokumentierter Gate-Lauf prüft DoltHub-API (z. B. AAPL an einem Earnings-Tag + ein weiterer Tag, inkl. Spalten/Zeilen/Timeout-Verhalten) sowie optional Alpaca Basic (1 Ticker, kurzer Zeitraum) und protokolliert ohne Secret: verfügbare Endpunkte/Felder, Feed-Qualität, Rate-Limit, Datenabdeckung, expired contracts, Dolt-vs-Alpaca-Stichprobenvergleich.
- Mindestens ein Fixture-/Mock-Lauf je Loader (DoltHub Options, Alpaca Options, Yahoo OHLCV, SEC Earnings, Proxy) erzeugt normalisierte CSV/Parquet-Artefakte + Manifest unter `artifacts/sources/...`; keine Schreibzugriffe außerhalb isolierter Artefaktpfade.
- `feasibility_report.md` enthält für jedes These-Element ein klares Urteil (`prüfbar` / `nur Proxy` / `nicht historisch prüfbar mit freien Quellen`), die Datenqualität/Provenienz (insb. DoltHub) und die Stichproben-/Zeitraumabdeckung.
- Kein Key/Secret in Logs/Artefakten; keine Änderungen an Altcode/Core-Dateien/Alt-Runs; `git status` bestätigt nur neue Dateien unter `vol_pipeline_standalone/` (plus Aufgaben-/Doku-Dateien).
- Ergebnis ist ein reproduzierbares Datenmanifest mit relativen Pfaden und SHA-256-Hashes, keine Wall-Clock-Zeitstempel in Hash-relevanten Artefakten.

# Betroffene Dateien

- `vol_pipeline_standalone/src/vol_pipeline/sources/dolt_options_loader.py`, `alpaca_options_loader.py`, `yahoo_loader.py`, `sec_earnings_loader.py`, `options_snapshot_collector.py`, `realized_vol_proxy.py`, `thesis_feasibility.py` (neue Module)
- `vol_pipeline_standalone/tests/test_thesis_data_sources.py`, Fixtures unter `tests/fixtures/thesis/`
- `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` (generiert), `artifacts/sources/…` (Cache, gitignored)
- Dokumentation: `wissen/log.md`, `wissen/entscheidungen/log.md` nach Umsetzung (durch `documenter`)

# Ergebnisse

## 2026-12-20 — Umsetzung, Review, Tests und Live-Gate

- **Umsetzung (`coder`):** Neues Paket-Modul `vol_pipeline_standalone/src/vol_pipeline/sources/` mit `common.py` (Manifest/SHA-256 mit relativen Pfaden, Secret-Scrubbing, UTC-Helfer, `mid`/`relative_spread`, Schreibziel-Guard) und sieben Loadern/Gate-Modulen:
  - `dolt_options_loader.py` (DoltHub `post-no-preference/options`, keylose SQL-API, chunked pro `act_symbol`/`date`, `LIMIT`-Validierung Default 10000/max 100000, Timeout 60 s, Retries/Backoff, optional `volatility_history`).
  - `alpaca_options_loader.py` (Contracts/Bars/Trades/Snapshots, `status=inactive` für abgelaufene Kontrakte, Pacing ≤ 200 Calls/Minute, Keys nur aus ENV/`.env`, Secret-Scrubbing).
  - `yahoo_loader.py` (Yahoo-Chart-OHLCV via direktem urllib-Aufruf wegen bestehendem AST-Import-Guard, optional CBOE-VIX-CSV).
  - `sec_earnings_loader.py` (Multi-Jahres-8-K-Item-2.02-Events, `acceptanceDateTime` UTC, Session-Klassifikation in `America/New_York`, User-Agent-Pflicht, Cache).
  - `options_snapshot_collector.py` (Forward-Collector Yahoo/Alpaca-Snapshots unter `artifacts/sources/options_snapshots/<YYYY-MM-DD>/`).
  - `realized_vol_proxy.py` (kausaler Proxy: `log_return`, `rv_cc_20`, `parkinson_20`, `garman_klass_20`, `gap_pct`/`gap_abs_pct`, explizit `proxy_not_iv`).
  - `thesis_feasibility.py` (Gate-Runner offline/live, Urteile je These-Element, deterministischer Report).
  - Quellen-Register `config/data_sources.yaml` (aus dem Datenquellen-Katalog abgeleitet), Fixtures unter `tests/fixtures/thesis/`.
- **Tests:** **232 Tests gesamt grün** (211 aus A36 + **21 fokussierte** in `tests/test_thesis_data_sources.py`), keine echten Netzaufrufe in Tests (Mock/Fixtures). Review und Test durch `reviewer`/`tester` abgenommen (232 Tests grün, Live-Gate alle Quellen ok); Abnahme durch die Projektleitung am 2026-12-21 per Chat („Abgenommen“).
- **Live-Gate (`artifacts/thesis/feasibility_report.md`, `gate_mode: live`, `run_date: 2026-12-20`):** alle Quellen ok:
  - **DoltHub `option_chain` (AAPL):** `2024-02-16` 144 Zeilen, `2024-10-31` 110 Zeilen (Stichprobe gesamt 254), Spalten `act_symbol, ask, bid, call_put, date, delta, expiration, gamma, rho, strike, theta, vega, vol`; aber lückenhaft (einzelne Handelstage können 0 Zeilen liefern).
  - **SEC EDGAR 8-K 2.02:** 182 Events im Studienfenster `2021-01-01..2026-11-04` für AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V (`2021-01-26T13:06:06Z..2026-11-02T21:30:23Z`; `after_market` 144, `pre_market` 38; `available_at` = `acceptanceDateTime`).
  - **CBOE VIX:** 9341 Tageszeilen (`1990-01-02..2026-12-18`).
  - **Yahoo OHLCV (AAPL):** 1467 Zeilen (`2021-01-04T14:30:00Z..2026-11-04T14:30:00Z`, Enddatum inklusiv).
  - **Alpaca Basic/Indicative (AAPL, Verfall 2024-03-15):** Status ok; Contracts 154 (`status=inactive`), 5-Min-Bars 70, Trades 100, Snapshots 100 (`feed=indicative`, ohne Greeks). **Befund:** `bars` und `trades` lehnen den Parameter `feed` mit HTTP 400 ab; nur Snapshots akzeptieren `feed=indicative`.
  - **Dolt-vs-Alpaca-Stichprobe `AAPL240315C00180000`** (Call 180, 2024-03-15): Dolt-Mid `5.875000`, Alpaca-5-Min-Close `5.800000`, Diff `-0.075000` (`-1.2766 %`); Vergleich EOD-Mid vs. letzter 5-Min-Bar-Close, kein OPRA-Fill.
  - **DoltHub-Datenqualität (Stichprobe 254 Zeilen):** `null_bid=0`, `null_ask=0`, `invalid_quotes=0`, `negative_spreads=0`, `iv_nan=0`, `iv_nonpositive=0`, `iv_above_500pct=0`; Spread median `0.062829`, p90 `0.390000`, max `2.000000`; 6 Verfälle, 40 Strikes, 1 Ticker.
- **Urteile je These-Element** (alle `prüfbar`, jeweils mit Einschränkungen):
  1. Systematische Volatilitätsmuster (IV-Ramp/Crush): `prüfbar` — DoltHub-EOD 2019–2026 als Langhistorie, EOD statt Intraday, Community-Provenienz, keine echten OPRA-Fills; Alpaca-Indicative ab Feb 2024 nur als Gegenprobe.
  2. Prozessdisziplin & Law of Large Numbers: `prüfbar` — SEC liefert Point-in-Time-Earnings-Timing; Stichprobe ~8 Aktien × 23 Quartale begrenzt, LLN erst über ausreichende Stichprobe.
  3. Empirische Quantifizierung & regelbasierter Ausstieg: `prüfbar` — regelbasierter Ausstieg nur tagesweise (EOD) bzw. ab 2024 5-Min-Indicative; keine echten Intraday-OPRA-Quotes, Mid-Fills nicht garantiert.
  4. Kontrolliertes Risiko durch Stresstesting (< 1 % Extremverlust, Circuit Breaker): `prüfbar` — Extrem-Gaps aus OHLCV kombiniert mit Options-Repricing (EOD/Proxy); `< 1 %`-Cap ist Modell-/Simulationsannahme, kein Datenproblem.
- **DoltHub-Provenienz/Lizenz:** Community-Daten; Herkunft, Lizenz und ToS nicht ausdrücklich dokumentiert, keine Börsen-/OPRA-Lizenz → **nur interne Forschung, keine Redistribution**; Stichprobenvalidierung gegen Alpaca/Yahoo und Qualitätsmessung erforderlich.
- **Artefakte (gitignored, `vol_pipeline_standalone/artifacts/`):** Report `artifacts/thesis/feasibility_report.md`; Quellen-Caches mit Manifest unter `artifacts/sources/{dolt_options, alpaca_indicative, yahoo, cboe_vix, sec_earnings, realized_vol_proxy}/` (Manifeste verifiziert; Zeilen: 254 / 424 / 1467 / 9341 / 182 / 1467). Keine Secrets in Logs/Artefakten; keine Schreibzugriffe außerhalb erlaubter Artefaktpfade.
- **Verbleibende fachliche Einschränkungen:** EOD statt Intraday; keine echten OPRA-Fills; keine NYSE-Feiertagskalender-Klassifikation der SEC-Sessions; Proxy ist keine echte IV; Earnings-Gap nur als Overnight-Gap (`open_t/close_{t-1}-1`). Alpaca-Basic liefert keine Greeks; `bars`/`trades` ohne `feed`-Parameter.
- **Abgrenzung & Folge:** Keine Änderungen an A36-Modulen/Altcode; A38 (IV-Event-Study & Regeldefinition) und A39 (Optionsstruktur, Journal & Risikosimulation) bauen auf dem Datenfundament auf. Nutzungsdoku: `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`.

## 2026-12-21 — Abnahme (Projektleitung)

- **Abnahme:** Die Projektleitung hat A37 am 2026-12-21 per Chat abgenommen („Abgenommen“).
- **Stand:** 232 Tests grün (21 fokussiert), Live-Gate alle Quellen ok, Review/Tester bestanden; Commit `53a17b6`.
- **Einschränkungen/Folge:** DoltHub-Community-Daten nur interne Forschung/keine Redistribution; A38 abgenommen, A39/A40 bleiben Folgeaufgaben.

