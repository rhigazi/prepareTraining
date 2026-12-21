# Thesis-Datenfundament & Machbarkeits-Gate — Betriebsdoku (A37)

Dieses Dokument beschreibt die neuen Quellen-Loader, den Snapshot-Collector, das
Proxy-Modul und den Machbarkeits-Gate-Runner aus **A37** sowie ihre Regeln für
Parameter, Exit-Codes und Artefakte. Der Live-Befund steht im generierten Report
`artifacts/thesis/feasibility_report.md` (gitignored); die Quellenübersicht führt der
[Datenquellen-Katalog](../../wissen/projekt/datenquellen-katalog.md).

## Überblick

| Modul (`src/vol_pipeline/sources/…`) | Zweck | Standard-Ablage |
| --- | --- | --- |
| `dolt_options_loader.py` | DoltHub `post-no-preference/options`, EOD-Optionen (keylos) | `artifacts/sources/dolt_options/` |
| `alpaca_options_loader.py` | Alpaca Basic/Indicative (Contracts, Bars, Trades, Snapshots) | `artifacts/sources/alpaca_indicative/` |
| `yahoo_loader.py` | Yahoo-Chart-OHLCV + optional CBOE-VIX | `artifacts/sources/yahoo/` |
| `sec_earnings_loader.py` | SEC EDGAR 8-K Item 2.02 (Earnings-Timing) | `artifacts/sources/sec_earnings/` |
| `options_snapshot_collector.py` | Forward-Collector aktueller Optionsketten | `artifacts/sources/options_snapshots/<YYYY-MM-DD>/` |
| `realized_vol_proxy.py` | kausaler Realized-Vol-/Gap-Proxy aus OHLCV | `artifacts/sources/realized_vol_proxy/` |
| `thesis_feasibility.py` | Machbarkeits-Gate (offline/live) + Report | `artifacts/thesis/feasibility_report.md` |
| `common.py` | Manifest/SHA-256, Secret-Scrubbing, UTC, `mid`/`relative_spread`, Schreibziel-Guard | — |

Quellen-Register: `config/data_sources.yaml` (aus dem Datenquellen-Katalog abgeleitet,
ohne Secrets). Alle Module sind als CLI über `PYTHONPATH=src python -m vol_pipeline.sources.<modul>`
nutzbar; die Funktionen sind injizierbar (`getter`, `client`, `sleeper`), damit Tests
ohne Netz laufen.

## Gemeinsame Regeln

- **Explizite Parameter:** Jede CLI verlangt ihre Bezugsgrößen ausdrücklich — keine
  impliziten Defaults für Zeitraum, Datum oder Snapshot-Zeit (`--start`/`--end`,
  `--dates`, `--tickers`, `--snapshot-time`). Der Gate-Runner nutzt dokumentierte
  Defaults (Studienfenster `2021-01-01..2026-11-04`, SEC-Ticker-Universum, `run_date`).
- **Exit-Codes:** `0` OK · `1` Config-/Parameterfehler (`SOURCE_CONFIG_EXIT`) ·
  `10` Transport-/Laufzeitfehler (`SOURCE_TRANSPORT_EXIT`) · `12` Schreibziel
  geschützt (`SOURCE_PROTECTED_EXIT`) · `2` argparse (unbekannte/fehlende Flags).
- **Ablage & Manifest:** Jeder Lauf schreibt normalisierte CSV(s) plus `manifest.json`
  mit relativen Pfaden, SHA-256, Dateigröße und Zeilenzahl; keine Wall-Clock-Zeitstempel
  in hash-relevanten Artefakten. Geschützte Pfade (`raw_data`, `prepared_data`,
  `production_models`, `runs`, `rl_trader/runs`, `rl_trader/reports`) werden über den
  Schreibziel-Guard abgelehnt (Exit `12`).
- **Artefakte sind gitignored:** `vol_pipeline_standalone/artifacts/` ist per Root-`.gitignore`
  ausgenommen. Reports und Caches sind Laufzeitergebnisse und werden nicht versioniert.
- **Keine Secrets:** Alpaca-Keys kommen nur aus ENV (`APCA_API_KEY_ID`,
  `APCA_API_SECRET_KEY`) oder einer gitignorierten `.env` (`--dotenv`, `chmod 600`);
  Werte werden nie ausgegeben/loggt (Scrubbing). Der SEC-User-Agent ist kein Secret, muss
  aber einen gültigen Kontakt nennen.

## DoltHub-Options-Loader (`dolt_options_loader`)

Primäre historische EOD-Optionsquelle (Key/Account nicht nötig).

```bash
cd /content/prepareTraining/vol_pipeline_standalone
PYTHONPATH=src python -m vol_pipeline.sources.dolt_options_loader \
  --tickers AAPL --dates 2024-02-16,2024-10-31 \
  [--include-volatility-history --volatility-start 2021-01-01 --volatility-end 2026-11-04] \
  [--out-dir artifacts/sources/dolt_options] \
  [--timeout 60] [--max-retries 3] [--backoff-seconds 1.0] [--query-limit 10000]
```

- **Pflicht:** `--tickers` (kommagetrennt), `--dates` (kommagetrennt, `YYYY-MM-DD`).
- **Strategie:** chunked pro `act_symbol`/`date` (keine Vollscans); `--query-limit`
  Default `10000`, max `100000`. `volatility_history` ist optional und standardmäßig auf
  das Studienfenster begrenzt.
- **Schema:** `source=dolt_options`, `quote_type=eod`, `iv_source=dolt_vol`,
  `mid=(bid+ask)/2`, `relative_spread=(ask-bid)/mid`.
- **Befund:** Die Abdeckung ist lückenhaft — einzelne Handelstage liefern 0 Zeilen,
  andere die volle Kette. Zeilenzahl je Tag immer prüfen.
- **A42-Hinweis (Bugfix):** Die CLI erzeugte zuvor keinen Getter und endete mit Exit
  `10`; `main()` setzt jetzt `getter=_default_getter_factory(args.timeout)` (Regressionstest
  in `tests/test_thesis_data_sources.py`). Der reale A42-Lauf fragte nur den
  Entry-Date-Scope ab (t0-14 Handelstage und t0 je Event) und weist Coverage/Lücken je
  Ticker/Tag in `coverage_matrix.csv`/`coverage_summary.json` aus.

## Alpaca-Options-Loader (`alpaca_options_loader`)

Sekundäre Intraday-Quelle ab Feb 2024 (Basic/Indicative, ≤ 200 Calls/Minute).

```bash
PYTHONPATH=src python -m vol_pipeline.sources.alpaca_options_loader \
  --ticker AAPL --start 2024-03-01 --end 2024-03-15 \
  [--expiration-date 2024-03-15] [--contract-status inactive] \
  [--symbols AAPL240315C00180000] [--timeframe 5Min] [--no-trades] \
  [--include-snapshots --snapshot-time 2024-03-15T15:30:00Z] \
  [--dotenv .env] [--out-dir artifacts/sources/alpaca_indicative]
```

- **Pflicht:** `--ticker`, `--start`, `--end`. `--include-snapshots` verlangt
  `--snapshot-time`. Keys nur aus ENV/`.env`; fehlen sie → Exit `1`.
- **Endpunkte:** Contracts (`status=inactive` liefert abgelaufene Kontrakte), 5-Min-Bars,
  Trades, Snapshots.
- **Befund:** `bars` und `trades` lehnen den Parameter `feed` mit HTTP 400 ab; nur
  `snapshots` akzeptieren `feed=indicative`. Basic-Snapshots enthalten **keine Greeks**.
  Es sind keine echten OPRA-Quotes (Indicative-Feed, Trades 15 Min verzögert).

## Yahoo-OHLCV- und VIX-Loader (`yahoo_loader`)

```bash
PYTHONPATH=src python -m vol_pipeline.sources.yahoo_loader \
  --ticker AAPL --start 2021-01-01 --end 2026-11-04 \
  [--interval 1d] [--adjusted] [--include-vix] \
  [--out-dir artifacts/sources/yahoo]
```

- **Pflicht:** `--ticker`, `--start`, `--end`. `--include-vix` lädt zusätzlich die freie
  CBOE-VIX-Tageshistorie (`vix.csv` im gleichen Zielordner, Quelle `yahoo_cboe`).
- **A42-Hinweis (Bugfix):** `thesis_event_study.load_event_study_sources` liest VIX
  vorrangig aus `cboe_vix/vix.csv` und fällt sonst auf den A37-Yahoo-Pfad
  `yahoo/vix.csv` zurück (Regressionstest in `tests/test_thesis_event_study.py`).
- **Semantik:** Das Chart-Enddatum wird inklusiv gehalten (Yahoo `period2` sonst exklusiv).
  Standard ist unadjustiert (`adjusted=false`); `--adjusted` skaliert O/H/L mit dem Faktor
  `adj_close/close`, setzt `close=adj_close` und lässt `volume` unadjustiert (Rohvolumen).
  Zeilen mit fehlenden OHLC-Werten (z. B. Halttage) werden deterministisch verworfen.
- **Umsetzung:** direkter `urllib`-Aufruf (yfinance-kompatible Semantik), weil der
  bestehende AST-Import-Guard einen `yfinance`-Import im Paket verbietet.

## SEC-Earnings-Loader (`sec_earnings_loader`)

Primäre Earnings-Timing-Quelle (8-K Item 2.02, `acceptanceDateTime` UTC).

```bash
PYTHONPATH=src python -m vol_pipeline.sources.sec_earnings_loader \
  --tickers AAPL,AMZN,GOOG,JNJ,JPM,MSFT,NVDA,V \
  [--start-date 2021-01-01 --end-date 2026-11-04] \
  [--config config/orchestrator_config.yaml] [--cache-dir artifacts/sources/sec_earnings/cache] \
  [--max-archive-files 20] [--min-interval-seconds 0.2] \
  [--out-dir artifacts/sources/sec_earnings]
```

- **Pflicht:** `--tickers`. Ohne Zeitraum gilt das Studienfenster `2021-01-01..2026-11-04`.
- **User-Agent:** Pflicht über ENV `SEC_EDGAR_USER_AGENT`/`SEC_USER_AGENT`, `news.sec_user_agent`
  in der Config oder `--sec-user-agent` (nur im Gate-Runner). **Der Config-Platzhalter
  (`contact: set SEC_USER_AGENT`) wird von der SEC mit HTTP 403 abgelehnt** — einen
  gültigen Kontakt setzen.
- **Event-Vertrag:** `event_type=earnings_8k`, `direction=0`, `confidence=1.0`,
  `available_at` = `acceptanceDateTime` (UTC); Session-Klassifikation
  `pre_market`/`during_market`/`after_market`/`non_trading_day` in `America/New_York`.
  Es gibt **keine** NYSE-Feiertagskalender-Klassifikation.

## Snapshot-Collector (`options_snapshot_collector`)

Forward-Collector für aktuelle Optionsketten (Yahoo und/oder Alpaca).

```bash
PYTHONPATH=src python -m vol_pipeline.sources.options_snapshot_collector \
  --snapshot-time 2026-12-20T15:30:00Z \
  --yahoo-tickers AAPL,SPY [--alpaca-tickers AAPL] \
  [--expiration 2026-12-18] [--dotenv .env] \
  [--out-dir artifacts/sources/options_snapshots]
```

- **Pflicht:** `--snapshot-time` (UTC) und mindestens ein Ticker (`--yahoo-tickers` oder
  `--alpaca-tickers`). Alpaca-Snapshots laufen mit `feed=indicative`.
- **Ablage:** `<out-dir>/<YYYY-MM-DD>/snapshots.csv` + `manifest.json` mit
  `snapshot_time`, Ticker-Listen, `feed` (`indicative|yahoo_current`). Spalten umfassen
  Bid/Ask/Mid/`relative_spread`, Last, IV, optionale Greeks (NaN, wo der Feed keine liefert),
  Open Interest und Volumen.

## Proxy-Modul (`realized_vol_proxy`)

Kausaler Realized-Vol-/Gap-Proxy aus OHLCV — ausdrücklich **keine IV** (`proxy_not_iv=true`).

```bash
PYTHONPATH=src python -m vol_pipeline.sources.realized_vol_proxy \
  --ohlcv-csv artifacts/sources/yahoo/ohlcv.csv \
  [--window 20] [--min-periods 20] [--annualization 252] \
  [--timestamp-col timestamp] [--ticker-col ticker] \
  [--out-dir artifacts/sources/realized_vol_proxy]
```

- **Pflicht:** `--ohlcv-csv`. Fenster Default `20`, Annualisierung `252`.
- **Felder:** `log_return`, `rv_cc_20`, `parkinson_20`, `garman_klass_20`, `gap_pct`,
  `gap_abs_pct`, `proxy_not_iv`. Rolling nur rückwärts bis einschließlich `t` (keine
  negativen Shifts). Der Earnings-Gap ist nur der Overnight-Gap (`open_t/close_{t-1}-1`).
- **Manifest:** enthält den Eingabe-Hash (`input_sha256` des OHLCV-CSV) — ändert sich die
  Eingabe, wird der Proxy im Gate neu abgeleitet.

## Gate-Runner (`thesis_feasibility`)

```bash
PYTHONPATH=src python -m vol_pipeline.sources.thesis_feasibility \
  --run-date 2026-12-20 [--live] \
  [--out artifacts/thesis/feasibility_report.md] \
  [--sources-dir artifacts/sources] \
  [--ticker AAPL] [--dolt-dates 2024-02-16,2024-10-31] \
  [--sec-tickers AAPL,AMZN,GOOG,JNJ,JPM,MSFT,NVDA,V] \
  [--sec-start-date 2021-01-01 --sec-end-date 2026-11-04] \
  [--yahoo-start 2021-01-01 --yahoo-end 2026-11-04] \
  [--snapshot-time 2026-12-20T00:00:00Z] \
  [--config config/orchestrator_config.yaml] [--dotenv .env]
```

- **Modi:** Ohne `--live` prüft das Gate nur die vorhandenen Offline-Artefakte und bleibt
  deterministisch. `--live` fragt alle Quellen real ab (DoltHub-Stichprobe, SEC, CBOE-VIX,
  Yahoo, Alpaca) und persistiert die Stichproben unter `--sources-dir`;
  `--run-date` wird explizit übergeben und landet im Report.
- **Output:** Report mit Urteilslegende, Urteil je These-Element (`prüfbar` / `nur Proxy` /
  `nicht historisch prüfbar mit freien Quellen`), Quellenstatus, Datenqualitätsmetriken,
  Provenienz/Lizenz, Zeitabdeckung, Offline-Artefakt-Übersicht. Erfolgszeile auf stdout:
  `thesis_feasibility_ok dolt=… sec=… cboe=… yahoo=… alpaca=…`.
- **Zugang:** Alpaca-Keys optional aus ENV/`.env`; fehlen sie, wird Alpaca als nicht
  gelaufen/nicht verfügbar ausgewiesen, der übrige Gate-Lauf läuft weiter. SEC braucht
  einen gültigen User-Agent (siehe oben).
- **Ergebnis (2026-12-20, live):** alle Quellen `ok`; alle vier These-Elemente `prüfbar`
  mit Einschränkungen. Details im Report und in [A37](../../wissen/aufgaben/a37-thesis-datenfundament-machbarkeit.md).

## Quellenstatus und Einschränkungen

- **DoltHub `post-no-preference/options`:** EOD-Snapshots (kein Intraday), kein Open
  Interest/Volumen/Last; lückenhafte Tagesabdeckung; Herkunft/Lizenz/ToS nicht
  dokumentiert → **nur interne Forschung, keine Redistribution**.
- **Alpaca Basic/Indicative:** ab Feb 2024, 200 Calls/Minute, keine echten OPRA-Quotes,
  keine Greeks in Snapshots, `feed` nur bei Snapshots.
- **Yahoo Finance:** OHLCV multi-jährig (Enddatum inklusiv), Optionsketten nur aktuell
  (keine Historie).
- **SEC EDGAR:** 8-K 2.02 mit `acceptanceDateTime` UTC, User-Agent-Pflicht; keine
  Feiertagsklassifikation der Sessions.
- **CBOE:** nur VIX-Tageshistorie frei; keine historischen Optionsketten.
- **Proxy:** Realized Vol/Gap ist keine IV; EOD statt Intraday; Mid-Fills sind nicht
  garantiert.

## Tests

```bash
cd /content/prepareTraining/vol_pipeline_standalone
python -m pytest -q                                  # gesamte Suite
python -m pytest -q tests/test_thesis_data_sources.py  # 22 fokussierte A37-Tests (Stand A42)
```

Alle Tests laufen mit Fixtures/Mocks ohne echte Netzaufrufe
(`tests/fixtures/thesis/`).
