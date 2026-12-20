---
type: Data Source Catalog
title: Datenquellen-Katalog (Vol-/Options-Simulationen)
description: "Wiederverwendbare, festgehaltene Quellen und Befunde für die Volatilitäts-/Options-Simulationen (A36–A40): Priorität, Endpunkte, Zeitabdeckung, Rate-Limits, Grenzen, Secrets, Defaults und Ablageregeln."
tags: [datenquellen, quellen, options, volatilitaet, simulation, thesis, a36, a37, a38, a39, a40]
status: aktuell
generated: { by: "process:master-session", at: "2026-12-20T06:52:42+00:00" }
---

# Zweck

Zentrale, wiederverwendbare Quellenreferenz für die eigenständige Pipeline unter `vol_pipeline_standalone/` (Aufgaben A36–A40). Neue Sessions, Planer und Loader sollen diese Befunde nutzen, statt die Quellen erneut zu recherchieren. **Keine Secrets in dieser Datei** — nur ENV-Variablennamen. Stand der Live-Proben: 2026-12-20; die Live-Befunde aus dem A37-Gate (2026-12-20) sind unten präzisiert.

# Verbindliche Defaults

- **Zeitraum:** `2021-01-01` bis `2026-11-04` (DoltHub-Optionen historisch ab 2019 verfügbar; Alpaca ab Feb 2024 als Intraday-Teilmenge).
- **Splits:** Explore `2021-01-01–2024-12-31` · Validierung `2025-01-01–2025-12-31` · Test `2026-01-01–2026-11-04`.
- **Earnings-Aktien (8):** `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`.
- **Markt-/ETF-Referenzen:** `SPY, QQQ`; `DIA` nur ETF-Referenz; `VIX` als Regime-Kontext.
- **Out-of-Ticker-Holdout:** `AAPL, AMZN` (nicht für Exploration/Tuning).
- **Strategien:** S1 Pre-Earnings IV-Ramp (Long Vol), S2 Post-Earnings IV-Crush (Short Premium), S0 Baseline.
- **Datenregeln:** nur freie Quellen, keine bezahlten Abos, kein Scraping gegen ToS, keine erfundene IV-Historie, keine Secrets in Logs/Artefakten.

# Quellen (Priorität)

## 1. DoltHub `post-no-preference/options` — primäre historische EOD-Optionsquelle

- **Zugang:** öffentliches Dolt-Repo (`master`-Branch), SQL-API **ohne Key/Account**:
  `https://www.dolthub.com/api/v1alpha1/post-no-preference/options/master?q=…`
- **Tabellen:** `option_chain`, `volatility_history`.
- **Spalten `option_chain` (verifiziert):** `date, act_symbol, expiration, strike, call_put, bid, ask, vol` (IV), `delta, gamma, theta, vega, rho`.
- **Verifizierte Abdeckung:** Daten von `2019-02-09` bis `2026-12-18` (Stichprobe AAPL 2024-02-16: 144 Quotes); `volatility_history` enthält HV/IV-Historie.
- **Grenzen:** nur EOD-Snapshots (kein Intraday), kein Open Interest/Volumen/Last-Trade; große Aggregatabfragen laufen in Timeouts → stückweise pro `act_symbol`/`date` abfragen, keine Vollscan-Queries, Retry/Backoff.
- **Abdeckung lückenhaft (A37-Live-Gate):** einzelne Handelstage können **0 Zeilen** liefern, andere die volle Kette — Zeilenzahl je Tag stets prüfen. Stichprobe AAPL 2024-02-16 (144 Zeilen) + 2024-10-31 (110 Zeilen) = 254 Zeilen; Datenqualität der Stichprobe: `null_bid`/`null_ask`/`invalid_quotes`/`negative_spreads` = 0, keine IV-Artefakte (`iv_nan`/`iv_nonpositive`/`iv_above_500pct` = 0), Spread-Median `0.062829`, p90 `0.390000`, max `2.000000`.
- **Abfrage-/Ablageregeln (umgesetzt):** `LIMIT` Default 10000 (max 100000), HTTP-Timeout 60 s, bis zu 2 Retries mit Backoff 0.5 s im Gate; Normalisierung `source=dolt_options`, `quote_type=eod`, `iv_source=dolt_vol`, `mid=(bid+ask)/2`, `relative_spread=(ask-bid)/mid`; Ablage `artifacts/sources/dolt_options/option_chain.csv` + `manifest.json` (gitignored).
- **Provenienz/Lizenz:** Community-Daten, nicht ausdrücklich dokumentiert → im A37-Gate prüfen; Stichproben gegen Alpaca/Yahoo validieren; **nur interne Forschung, keine Redistribution**.

## 2. Alpaca Basic/Indicative — sekundäre Optionsquelle / Intraday ab Feb 2024

- **Free-Tier Basic:** Indicative Pricing Feed (Ableitung des OPRA-Feeds; keine echten OPRA-Quotes), Trades laut Doku 15 Min verzögert, **200 API-Calls/Minute**; OPRA nur kostenpflichtig (Algo Trader Plus, 99 $/Monat) → nicht verwenden. Historische Optionsdaten **ab Feb 2024**.
- **Auth-Header:** `APCA-API-KEY-ID`, `APCA-API-SECRET-KEY` (verifizierte ENV-Namen: `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY`; nicht `ALPACA_*`).
- **Live verifizierte Endpunkte (2026-12-20):**
  - `GET https://paper-api.alpaca.markets/v2/options/contracts` → 200; Params u. a. `underlying_symbols`, `status=active|inactive`, `expiration_date`, `limit`; **auch abgelaufene Kontrakte** (z. B. `expiration_date=2024-03-01`, `status=inactive`) liefern 200; Felder u. a. `symbol, expiration_date, strike_price, type, style, multiplier, status, tradable, open_interest, close_price, underlying_symbol`; Pagination `next_page_token`.
  - `GET https://data.alpaca.markets/v1beta1/options/bars` → 200 für historische 5-Min-Bars (abgelaufener Kontrakt, Feb 2024); Params `symbols, timeframe, start, end, limit`; **kein `feed`-Parameter** (führt zu 400 „unexpected query parameter(s): feed“); Bar-Felder `o,h,l,c,v,n,vw,t`.
  - `GET https://data.alpaca.markets/v1beta1/options/trades` → 200 historisch (Felder u. a. `c,p,s,t,x`); **kein `feed`-Parameter** (Live-Befund: führt zu HTTP 400 „unexpected query parameter(s): feed“); der Basic-Pfad nutzt den Indicative-Feed.
  - `GET https://data.alpaca.markets/v1beta1/options/snapshots/{underlying_symbol}` → 200 für aktuelle Chain; Felder `dailyBar, latestQuote, latestTrade, minuteBar, prevDailyBar`; **akzeptiert `feed=indicative`**; **keine `greeks`** im Basic/Indicative-Snapshot; Snapshots abgelaufener Kontrakte leer.
  - `GET https://data.alpaca.markets/v1beta1/options/quotes` → **404**; historische Quote-Route im Basic-Pfad nicht verfügbar.
- **Hauptnutzen:** Intraday-Gegenprobe zu DoltHub-EOD (Entry Open vs. 10:30, Spreads, Liquidität/Trade-Aktivität), nicht als einzige Historie.
- **A37-Live-Stichprobe (AAPL, Verfall 2024-03-15):** Contracts 154 (`status=inactive`), 5-Min-Bars 70, Trades 100, Snapshots 100; Ablage `artifacts/sources/alpaca_indicative/{contracts,bars,trades,snapshots}.csv` + `manifest.json` (gitignored). Dolt-vs-Alpaca-Stichprobe `AAPL240315C00180000` (Call 180): Dolt-Mid `5.875000`, Alpaca-5-Min-Close `5.800000`, Diff `-0.075000` (`-1.2766 %`) — EOD-Mid vs. letzter 5-Min-Bar-Close, kein OPRA-Fill.

## 3. Yahoo Finance (`yfinance` 0.2.66 vorhanden)

- **OHLCV:** Multi-Jahres-Tagesdaten; Intraday nur im Yahoo-Rückblickfenster. **Live-Befund A37:** Stichprobe `AAPL` 1467 Zeilen (`2021-01-04T14:30:00Z..2026-11-04T14:30:00Z`); das Chart-Enddatum wird inklusiv gehalten (Yahoo `period2` sonst exklusiv, Loader addiert bei Tagesdatum 86400 s).
- **OHLC-Semantik (Loader):** Standard unadjustiert (`adjusted=false`); `--adjusted` skaliert O/H/L mit dem Faktor `adj_close/close`, setzt `close=adj_close`, `volume` bleibt Rohvolumen; Zeilen mit fehlenden OHLC-Werten (z. B. Halttage) werden deterministisch verworfen.
- **Umsetzung:** direkter `urllib`-Aufruf der öffentlichen Chart-HTTP-API (yfinance-kompatible Semantik), weil der bestehende AST-Import-Guard einen `yfinance`-Import im Paket verbietet.
- **Optionsketten:** `Ticker.option_chain` nur **aktuelle** Verfallstermine (bid/ask/lastPrice/IV/volume/openInterest) — keine Historie; dient nur als Live-Snapshot/Forward-Collector (`source=yahoo_options`, `feed=yahoo_current`).
- **Ablage:** eigener Cache unter `artifacts/sources/yahoo/` (`ohlcv.csv` + `manifest.json`), Normalisierung UTC/OHLCV/Ticker/Timeframe/adjusted-Flag, SHA-256-Manifest; keine Schreibzugriffe in `raw_data/`, `prepared_data/`, `runs/`.

## 4. SEC EDGAR Submissions-API — primäre Earnings-Timing-Quelle

- Historische **8-K Item `2.02`**-Earnings-Events inkl. `acceptanceDateTime` (UTC); User-Agent-Pflicht; CIK-/Ticker-Mapping; Cache.
- **User-Agent braucht gültigen Kontakt:** der Config-Platzhalter (`news.sec_user_agent`, Text „contact: set SEC_USER_AGENT“) wird von der SEC mit **HTTP 403** abgelehnt. Der Kontakt wird über ENV `SEC_EDGAR_USER_AGENT`/`SEC_USER_AGENT` (oder Config) gesetzt — kein Secret, aber eine gültige Kontaktangabe.
- Ableitung des Event-Vertrags: `event_type=earnings_8k`, `direction=0`, `confidence=1.0`; Session-Klassifikation vor/nach Börsenschluss in `America/New_York` (keine NYSE-Feiertagskalender-Klassifikation).
- **A37-Live-Stichprobe:** 182 Events im Studienfenster `2021-01-01..2026-11-04` für alle 8 Ticker, `2021-01-26T13:06:06Z..2026-11-02T21:30:23Z`, `after_market` 144, `pre_market` 38, `available_at` = `acceptanceDateTime`; Ablage `artifacts/sources/sec_earnings/earnings_events.csv` + `manifest.json` (cache gitignored).
- In Tests keine Live-Netzaufrufe (Mock/Fixtures).

## 5. CBOE (nur frei)

- **VIX-Tageshistorie:** `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` (ab 1990). **A37-Live-Stichprobe:** 9341 Zeilen (`1990-01-02..2026-12-18`), Ablage `artifacts/sources/cboe_vix/vix.csv` + `manifest.json` (`--include-vix` im Yahoo-Loader legt `vix.csv` zusätzlich im Yahoo-Zielordner ab).
- Zusätzlich Volumen-/Put-Call-Ratios; **keine** historischen Optionsketten frei (DataShop kostenpflichtig). VIX/Regime optional als Kontextreihe.

## 6. Alpha Vantage (optional)

- **Key:** `ALPHA_VANTAGE_API_KEY`; Free-Tier **25 Requests/Tag, 1 Request/Sekunde**; `SYMBOL_SEARCH` live mit 200/10 `bestMatches` bestätigt (Key gültig).
- **Premium/limitiert:** `NEWS_SENTIMENT` und `EARNINGS` sind Premium; `EARNINGS_CALENDAR` frei nur kommende Termine → für historische Earnings nicht verwenden (dafür SEC EDGAR). Kein echter AV-Aufruf in Tests; Fehlerfelder/Premium/Rate-Limit → Exit 21 im News-Fetcher (A36).

## 7. Optionale Vergleichs-/Ergänzungsquellen (nur frei, kein Zwang)

- **OptionsDX:** 10 Ticker 2010–2023, EOD bis minütlich, teils kostenlose Slices nach Checkout; registrierungspflichtig, nicht voraussetzen.
- **Kaggle** `dudesurfin/spy-options-eod-volatility-surface-2010-2023`: nur SPY-EOD-IV 2010–2023, kein Earnings-Titel, ggf. Methoden-/Benchmark-Referenz.
- **QVeris-/Qualitätsleitfaden:** nur Checkliste (Provenienz, Lizenz, IV-/Greek-Herkunft, Modellannahmen, Stichprobenvalidierung, Survivorship, Quote-vs-Trade), keine Datenquelle.
- **NSE India:** nicht relevant (indischer Markt).

## 8. Nicht erlaubt / vermeiden

- Kostenpflichtige Datenabos; Scraping gegen ToS; Secrets in Artefakten/Logs; erfundene IV-Historie; Flat-Vol-Black-Scholes als „Realität“.
- Bezahlte Anbieter nur als dokumentierte Alternative im Bericht.
- Irreführend: „CBOE EOD-Chains frei“ oder „Yahoo historische Optionsketten“ (beides nein).

# Fallstricke & Qualitätsregeln

- **EOD vs. Intraday:** DoltHub ist Tagesende; Alpaca 5-Min-Bars erst ab Feb 2024. Nicht vermischen; `quote_type`/`source` im Normalisierungsschema kennzeichnen (`source=dolt_options`, `quote_type=eod`, `iv_source=dolt_vol`; Alpaca `source=alpaca_indicative`).
- **Mid & Spread:** `mid=(bid+ask)/2`, `relative_spread` mitführen; Null-Bid/Ask, weite Spreads, IV-Artefakte messen (A37-Gate).
- **Erste 30 Börsenminuten:** weite Spreads; Open- vs. 10:30-Einstiege unterscheiden; Mid-Fills nicht garantieren.
- **Point-in-Time / Kausalität:** keine Lookahead-Joins; Earnings-Zeitpunkt über `acceptanceDateTime` (UTC) und Session-Klassifikation; Splits/Adjusted-Konsistenz prüfen.
- **Manifest:** relative Pfade + SHA-256, deterministisch, keine Wall-Clock-Zeitstempel in hash-relevanten Artefakten; Rohdaten-Cache gitignored (`vol_pipeline_standalone/artifacts/`).
- **Secrets:** nur ENV oder gitignorierte `.env` (`chmod 600`; Vorlage vorhanden, Werte füllt die Projektleitung); niemals ausgeben/loggen/committen.

# Ablage- und Namenskonventionen (in A37 umgesetzt)

- `vol_pipeline_standalone/artifacts/sources/dolt_options/` — `option_chain.csv` (+ optional `volatility_history.csv`) + Manifest
- `vol_pipeline_standalone/artifacts/sources/alpaca_indicative/` — `contracts.csv`, `bars.csv`, `trades.csv`, `snapshots.csv` + Manifest
- `vol_pipeline_standalone/artifacts/sources/yahoo/` — `ohlcv.csv` (+ optional `vix.csv`) + Manifest
- `vol_pipeline_standalone/artifacts/sources/cboe_vix/` — `vix.csv` + Manifest
- `vol_pipeline_standalone/artifacts/sources/sec_earnings/` — `earnings_events.csv` + Manifest (Cache unter `cache/`)
- `vol_pipeline_standalone/artifacts/sources/realized_vol_proxy/` — `realized_vol_proxy.csv` + Manifest (`input_sha256` des OHLCV)
- `vol_pipeline_standalone/artifacts/sources/options_snapshots/<YYYY-MM-DD>/` — `snapshots.csv` + Manifest
- `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` — Gate-Report (generiert); gesamtes `artifacts/` ist gitignored

# A37-Live-Gate-Ergebnis (2026-12-20)

- **Report:** `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` (`gate_mode: live`, `run_date: 2026-12-20`).
- **Quellenstatus:** alle Quellen `ok` (DoltHub, SEC, CBOE, Yahoo, Alpaca Indicative); Offline-Manifeste verifiziert (dolt_options 254, alpaca_indicative 424, yahoo 1467, cboe_vix 9341, sec_earnings 182, realized_vol_proxy 1467 Zeilen).
- **Urteile je These-Element:** alle vier `prüfbar` mit Einschränkungen (EOD statt Intraday; keine echten OPRA-Fills; Proxy keine echte IV; keine NYSE-Feiertagsklassifikation; Earnings-Gap nur Overnight-Gap).
- **Provenienz DoltHub:** Herkunft/Lizenz/ToS nicht ausdrücklich dokumentiert, keine Börsen-/OPRA-Lizenz → nur interne Forschung, keine Redistribution.
- **Nutzungsdoku:** `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`; Details in [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md).

# Verwandte Dokumente

- [A36: Standalone-Vol-Pipeline](/aufgaben/a36-standalone-vol-pipeline.md)
- [A37: Thesis-Datenfundament & Machbarkeits-Gate](/aufgaben/a37-thesis-datenfundament-machbarkeit.md)
- [A38: IV-Event-Study & Regeldefinition](/aufgaben/a38-iv-event-study-regeldefinition.md)
- [A39: Optionsstruktur, Journal & Risikosimulation](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md)
- [A40: Evidenz-Gate & Abschlussbericht](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
- [Entscheidungslog](/entscheidungen/log.md)
- Betriebsdoku A37: `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`

# Pflege

- Neue Quellen-/Endpoint-Befunde hier ergänzen (mit Datum und ohne Secrets), statt sie nur in Sessions zu halten.
- Die Live-Gate-Ergebnisse aus A37 (`feasibility_report.md`) sind am 2026-12-20 in diesem Katalog präzisiert; künftige Abweichungen wieder im Gate dokumentieren und hier nachziehen.
