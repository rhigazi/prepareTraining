# vol_pipeline_standalone — Standalone Validierungs- und Replay-Pipeline

Dieses Verzeichnis enthält eine vollständig eigenständige, von Altcode entkoppelte
Validierungs-, Orchestrator- und Hybrid-News-Replay-Pipeline (Aufgabe A36). Bestehende
Kern- und Datenbestände werden ausschließlich lesend über `--data-root` referenziert;
es gibt keine Alt-Imports und keine Schreibzugriffe außerhalb erlaubter Zielordner.

## Aufruf

Alle Module sind als Bibliotheksmodule mit `main(argv: list[str] | None = None) -> int`
und als CLI über `python -m vol_pipeline.<modul>` nutzbar. Das Projekt nutzt das
`src`-Layout:

- **Tests:** `python -m pytest -q` (setzt `pythonpath = ["src"]` aus `pyproject.toml`).
- **Direkte `python -m`-Aufrufe ohne Installation:** `PYTHONPATH=src` setzen, z. B.
  `PYTHONPATH=src python -m vol_pipeline.config_guard --config config/orchestrator_config.yaml`.

### Config-Guard

```bash
cd /content/prepareTraining/vol_pipeline_standalone
PYTHONPATH=src python -m vol_pipeline.config_guard \
  --config config/orchestrator_config.yaml \
  [--schema config/orchestrator_config.schema.json] \
  [--contract config/scenario_contract.json]
```

Prüft YAML/JSON, JSON Schema Draft 2020-12 und den Scenario-Contract. Erfolg: Ausgabe
`config_ok` und `config_hash` (deterministischer SHA-256 über kanonisches JSON des
geladenen Config-Objekts). Fehler: Exit `1`, sortierte Fehlerzeilen auf `stderr`, ohne
Secrets und ohne absolute Pfade.

### Dateninventur (read-only)

```bash
PYTHONPATH=src python -m vol_pipeline.data_inventory \
  --config config/orchestrator_config.yaml \
  --data-root /content/prepareTraining \
  [--manifest-out artifacts/inventory_manifest.json]
```

Prüft exakt 27 Raw- und 27 ML4T-Dateien inkl. `5Min`, Pflichtspalten, 18 `feat_*`,
Zeitstempelreihenfolge, Duplikate, NaT/NaN und `meta_t == t`; schreibt optional ein
deterministisches SHA-256-Manifest. Exit `0` OK, `1` Configfehler, `10`/`11`
Datei-/Spalten- bzw. Datenintegritätsfehler.

### Stresstest / Positionsgrößen-Cap

```bash
PYTHONPATH=src python -m vol_pipeline.stress_sizing \
  --config config/orchestrator_config.yaml \
  [--drawdown-pct X] [--loss-per-contract X] \
  [--requested-contracts N] [--json-out artifacts/stress.json]
```

Reiner Rechner ohne Optionspreis-/IV-Modell, keine I/O im Kern. Exit `0` (kein Breach),
`1` (ungültige Eingabe/Config), `20` (Breach).

### 6-Schritt-Dry-Run

```bash
PYTHONPATH=src python -m vol_pipeline.orchestrator_dry_run \
  --config config/orchestrator_config.yaml \
  --data-root /content/prepareTraining \
  --out-dir artifacts/runs/a36-probe \
  [--scenario-summary <csv>] [--run-pytest] \
  [--drawdown-pct X] [--loss-per-contract X] \
  [--signals <csv>] [--news <csv>] [--json]
```

Ein bereits existierendes `--out-dir` (Datei/Verzeichnis) oder ein Ziel unter einem
geschützten Pfad führt sofort zu Exit `12`. Es gibt **kein** `--allow-run-overwrite` /
`--allow-overwrite` (unbekannte Flags → argparse Exit `2`). `--run-pytest` ist nie
Default; ohne Flag wird kein Pytest gestartet. `--json` gibt kompaktes Ergebnis-JSON
ohne Secrets und ohne absolute Pfade aus.

Sechs Schritte, je mit `{step, name, status, exit_code}`:

1. **Config & Schutz:** Config-Guard (Exit `1`), Overwrite-/Protection-Guard (Exit `12`),
   Core-Snapshot **pre** in Speicher (vorhandene Fremdänderungen lösen nicht aus und
   werden nur als `core_pre_dirty_note` dokumentiert).
2. **Inventur & Kausalität:** `run_inventory` gegen `data_root`, read-only (Exit `10`/`11`).
3. **Stresstest & Circuit Breaker:** `compute_stress_sizing` (Exit `20` bei Breach).
4. **Smoke-Replay & Bias/Regression:** deterministischer 1-Iterations-Smoke auf
   `tests/fixtures/smoke/`; optional `--scenario-summary` (Contract-Prüfung, fehlende
   Spalten/0 Zeilen → Exit `30`), `detect_single_ticker_bias` → Exit `50` bei `True`;
   ohne `--scenario-summary` wird der Bias nur als `single_ticker_bias` annotiert (kein
   Exit `50`). Optional `--run-pytest` → Exit `30` bei Rückgabewert ≠ 0.
5. **Hybrid-Replay & Reporting (Staging):** Signals/News durch Replay/Reporting in ein
   temporäres Staging-Verzeichnis; keine Schreibzugriffe vor bestandenen Preflights.
6. **Core-Post-Hash & Finalisierung:** Core-Snapshot **post**; Änderung während des
   Laufs → Exit `40`, Staging wird verworfen. Sonst wird `out_dir` erst jetzt atomar
   aus dem Staging angelegt/verschoben; falls inzwischen existent → Exit `12`.

### SEC-EDGAR-Importer (8-K Item 2.02)

```bash
PYTHONPATH=src python -m vol_pipeline.sec_edgar_events \
  --config config/orchestrator_config.yaml \
  --tickers AAPL,MSFT \
  --out artifacts/sec_events.csv \
  [--data-root .] [--cache-dir artifacts/cache/sec] \
  [--fixture-dir tests/fixtures/sec]
```

Frei nutzbare SEC-EDGAR-Submissions-API; User-Agent-Pflicht (ENV
`SEC_EDGAR_USER_AGENT` → `SEC_USER_AGENT` → `config.news.sec_user_agent`), Filter auf
`form: 8-K` mit Item `2.02`, `acceptanceDateTime` als UTC-Zeitpunkt; Cache unter dem
konfigurierten SEC-Cache-Verzeichnis, höfliches Rate-Pacing. Der SEC-Cache nutzt
`news.sec_cache_dir` relativ zu `--data-root`; `paths.cache_dir` bleibt der allgemeine
Artefakt-Cache-Root. `--fixture-dir` erlaubt
Offline-Läufe mit gemockten Fixtures (`tests/fixtures/sec/`). Exit `0` OK, `1`
Config/User-Agent, `10` Transport-/Fixture-/Datenfehler.

### Alpha-Vantage-Adapter (optional, Premium)

```bash
PYTHONPATH=src python -m vol_pipeline.av_news_fetcher \
  --config config/orchestrator_config.yaml \
  (--ticker AAPL | --tickers AAPL,MSFT) \
  --out artifacts/av_news.csv
```

Optionaler Adapter; in der Standard-Config ist `news.alphavantage.enabled: false`.
`NEWS_SENTIMENT`/`EARNINGS` sind Premium-Endpoints (Free-Tier: 25 Requests/Tag, 1
Request/Sekunde). Key-Auflösung in Reihenfolge `ALPHA_VANTAGE_API_KEY` →
`ALPHAVANTAGE_API_KEY` → `google.colab.userdata.get("ALPHA_VANTAGE_API_KEY")` (leere
Werte werden übersprungen, niemals geloggt). Kein Bulk-Batching: genau ein Ticker je
Call, bei mehreren Tickern sequenzielle Einzelabfragen. Premium-/Rate-Limit-/Fehler-
oder Netzantworten (`Error Message`, `Information`, `Note`, „premium endpoint“) → Exit
`21` mit generischer, secret-bereinigter Meldung; fehlender Key → Exit `1`. Tests rufen
nie echtes Netz (`http_get` gemockt); Secrets und `apikey=`-URLs erscheinen nie in
Code, Logs, Fehlermeldungen, CSVs, JSONs oder Reports.

### News-Validator

```bash
PYTHONPATH=src python -m vol_pipeline.news_validator \
  --news tests/fixtures/news/valid_news.csv \
  [--signals <csv>] [--last-signal-ts <iso>] \
  [--allow-duplicates] [--json]
```

Fail-closed; es gibt bewusst **kein** `--allow-naive-utc`. Exit `0` OK, `10` Datei/
Pflichtspalte fehlt, `11` leer/ungültige Werte/naive Zeit, `12` Duplikat
`(ticker, timestamp)` (außer `--allow-duplicates`), `13` Lookahead
(`available_at > timestamp`) oder 0 kausale Treffermöglichkeit (News beginnt nach dem
letzten Signal).

### Hybrid-A/B-Replay

```bash
PYTHONPATH=src python -m vol_pipeline.news_ab_replay \
  --signals tests/fixtures/smoke/signals.csv \
  --news tests/fixtures/smoke/news.csv \
  --config config/orchestrator_config.yaml \
  --summary-out artifacts/replay_summary.csv \
  [--by-ticker] [--min-confidence X] [--allow-duplicates]
```

`--news -` steht für „ohne News-Datei“ (nur `session_proxy`). Exit `0` OK, `1`
Argument-/Configfehler (`--min-confidence` ohne `confidence`-Spalte), `10`/`11`/`12`/`13`
wie Validator/Signalvertrag.

### Demo-Signalgenerator (klar als Demo markiert)

```bash
PYTHONPATH=src python -m vol_pipeline.demo_signals \
  --raw-csv tests/fixtures/smoke/raw/AAPL_5Min_tool.csv \
  --ticker AAPL --timeframe 5Min --out artifacts/demo_signals.csv \
  [--fast 10] [--slow 30]
```

Deterministischer SMA-Cross aus Rohdaten (read-only), Ausgabe mit
`signal_origin="demo_sma_cross"`; auf stdout erscheint der Hinweis
`DEMO SMA-CROSS SIGNALS — kein Handelsedge`. Kein Handelsedge-Versprechen. Exit `0`
OK, `1` ungültige Parameter (`fast >= slow` o. ä.), `10`/`11` Datei-/Datenfehler.

### Reporting

```bash
PYTHONPATH=src python -m vol_pipeline.reporting \
  --summary <scenario_summary.csv> \
  --meta-json <scenario_meta.json> \
  --out-dir <neues_leeres_zielverzeichnis> \
  [--contract config/scenario_contract.json]
```

Schreibt `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`,
`scenario_manifest.json` und `scenario_comparison.png` (300 DPI). Zielverzeichnis
existiert bereits → Exit `12`; Datei-/Spaltenfehler → `10`/`11`; Contract/Argument → `1`.

## Exit-Codes (verbindliche Matrix)

| Code | Konstante | Bedeutung | Typische Auslöser |
|---:|---|---|---|
| 0 | `OK` | Erfolg | alle Prüfungen grün |
| 1 | `ABT_CONFIG` | Config-/Argumentfehler | YAML-/Schema-/Contract-Fehler, fehlende Pflichtfelder, `overwrite_existing_runs != false`, `prepared_data`-Trap, falsche Zähl-/Feature-Werte, `max_extreme_event_loss_pct > 1.0`, leere `abort_criteria`, fehlender AV-Key, ungültige Argumente |
| 2 | (argparse) | CLI-Syntaxfehler | unbekannte Flags, insbesondere existiert **kein** `--allow-run-overwrite` |
| 10 | `ABT_INVENTORY` | Datei-/Spaltenfehler | fehlende/zusätzliche Raw-/ML4T-Datei, fehlende Pflicht-/`feat_*`-Spalte, ML4T-Pfad `prepared_data`, fehlende News-/Signals-/Fixture-Datei, SEC-Transport-/Fixture-Fehler |
| 11 | `ABT_LEAKAGE` | Datenintegrität/Kausalität | leere Datei/0 Zeilen, Duplikat-Timestamp, NaT/ungültige Zeit, NaN in `feat_*`, `meta_t != t`, nicht aufsteigende Zeit, naive News-Zeit, `direction=0.5`, Werte außerhalb der Bereiche |
| 12 | `ABT_OVERWRITE` | Overwrite-/Schutzverletzung | Zielverzeichnis existiert (kein Override), geschützter Pfad, Duplikat `(ticker, timestamp)` in News/Signals (ohne `--allow-duplicates`) |
| 13 | `ABT_CAUSALITY_NEWS` | Lookahead/0-Treffer | Validator: `available_at > timestamp` oder News beginnt nach dem letzten Signal (0 kausale Treffermöglichkeit) |
| 20 | `ABT_STRESS_BREACH` | Stresstest-Breach | Extremlast ≥ Cap, 1 Kontrakt reißt Cap, angeforderte Kontrakte > erlaubt, Drawdown ≥ Halteschwelle (12 %) |
| 21 | `ABT_AV_UNAVAILABLE` | Alpha Vantage nicht nutzbar | Premium-/Rate-Limit-/Fehlerantwort, Netz-/HTTP-Fehler; nur AV-Adapter |
| 30 | `ABT_TEST_REGRESSION` | Test-Regression | `--run-pytest` fehlgeschlagen; ungültige/leere `--scenario-summary` (fehlende Spalten, 0 Zeilen) |
| 40 | `ABT_CORE_DRIFT` | Core-Driftschutz | SHA-256 einer der drei Core-Dateien vor ≠ nach dem Lauf |
| 50 | `ABT_SINGLE_TICKER_BIAS` | Single-Ticker-Bias | positives Netto-PnL ausschließlich auf genau einen Ticker; im Dry-Run bei gesetztem `--scenario-summary` |

**Validator-Exits:** `0` OK, `10` Datei/Pflichtspalte fehlt, `11` leer/ungültige Werte/
naive Zeit, `12` Duplikat `(ticker, timestamp)`, `13` Lookahead/0-Treffer.
Exit-Präzedenz: `10` → `11` → `12` → `13`; die Inventur prüft `10` vor `11`. Der
Dry-Run gibt den ersten Fehler in der Schrittfolge zurück; `40` wird nach Step 5/6 auch
bei sonst grünem Lauf geprüft.

## Datenverträge

### Raw-CSV (`raw_data/`)

- Dateiname `<TICKER>_<TF>_tool.csv`; erwartete Vollmenge: **27 Dateien** =
  9 Ticker `AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V` × 3 Timeframes
  `5Min, 15Min, 1Hour` (inkl. `5Min`). Fehlende **oder zusätzliche** Dateien/Spalten
  bzw. unbekannte Namen/falscher Ordner → Exit `10`.
- Pflichtspalten: `t, o, h, l`. `t` ist ein naiver Zeitstempel (als UTC zu
  interpretieren; kein TZ-Offset erlaubt), streng aufsteigend, keine NaT, keine
  Duplikate. `o, h, l` sind numerisch und dürfen keine NaNs enthalten (→ Exit `11`).
- Leere Datei/0 Datenzeilen → Exit `11`. Zusätzliche Spalten werden gelesen, aber nicht
  als Pflichtspalten geprüft. Die Inventur liest ausschließlich read-only.

### ML4T-CSV (`runs/eval_3ways/_data/ml4t_tol2/` bzw. konfigurierter Pfad)

- Dateiname `<TICKER>_<TF>_tool_prepared.csv`; exakt **27 Dateien**, vollständige
  Kombination `tickers × timeframes` inkl. `5Min`.
- Pflicht: Spalte `t` sowie alle **18 `feat_*`-Spalten** aus der Config:
  `feat_rsi, feat_rsi_diff, feat_stoch_k, feat_stoch_d, feat_stoch_diff,
  feat_stoch_k_diff, feat_adx, feat_adx_diff, feat_bb_pct_b, feat_bb_bw,
  feat_bb_bw_diff, feat_bb_dist_mid, feat_mfi, feat_mfi_diff, feat_ret1, feat_ret5,
  feat_vol20, feat_vol_ratio`.
- Fehlende Pflicht-/`feat_*`-Spalte → Exit `10`; NaN/nicht-numerische Werte in den 18
  `feat_*`-Spalten → Exit `11`. `t` muss naiv/UTC-parsbar, aufsteigend, ohne NaT/
  Duplikate sein; falls `meta_t` vorhanden ist, gilt zeilenweise `meta_t == t` (sonst
  Exit `11`).
- Zusätzliche Spalten (`meta_*`, `label_*`, Rohspalten) sind erlaubt und werden
  ignoriert. **`prepared_data/` ist als ML4T-Quelle verboten** (anderer Spaltenvertrag,
  `prepared_data`-Segment im Pfad → fail-closed Exit `10`/Config `1`).

### News-CSV (manuell, SEC, Alpha Vantage)

- Pflichtspalten: `timestamp, ticker, direction`. `timestamp` muss eine **explizite
  Zeitzone** (`Z` oder Offset) tragen; naive Zeitstempel werden streng abgelehnt (→
  Exit `11`, kein `--allow-naive-utc`); Normalisierung auf UTC.
- `direction` muss pro Zeile strikt ganzzahlig in `{-1, 0, 1}` sein (`"1.0"`, `0.5`,
  `True`, leer → Exit `11`; kein stilles `astype(int)`-Truncaten). `ticker` nicht leer,
  Ausgabe uppercase.
- Optional: `sentiment` in `[-1, 1]` (leer/NaN erlaubt), `confidence` in `[0, 1]`,
  `event_type`, `headline`, `source`, `available_at` (falls vorhanden explizite
  Zeitzone und ≤ `timestamp`, sonst Exit `13`).
- Duplikate `(ticker, timestamp)` (UTC-normalisiert) → Exit `12`, außer explizit
  `--allow-duplicates` (deterministisch gewinnt die erste Zeile in Dateireihenfolge,
  verworfene Duplikate werden gezählt). Leere Datei/0 Zeilen → Exit `11`; fehlende
  Datei/Pflichtspalte → Exit `10`. News mit `direction = 0` (z. B. SEC-8-K-Earnings)
  gelten als echter News-Treffer und verdrängen den Proxy.

### Signals-CSV

- Pflichtspalten: `timestamp, ticker, signal`. `timestamp` explizite Zeitzone (`Z`/
  Offset) → UTC; `ticker` nicht leer/uppercase; `signal` strikt ganzzahlig in
  `{-1, 0, 1}`. `signal == 0` wird gefiltert (Filterstatistik
  `rows_before`, `rows_after`, `filtered_zero`, `filtered_confidence`). Duplikate
  `(ticker, timestamp)` → Exit `12`; ungültige Werte/naive Zeit → Exit `11`; fehlende
  Datei/Spalten → Exit `10`.
- Optionale Spalten laut Contract: `confidence, split, win, fwd_return_pct,
  label_max_move_atr, gross_pnl_usd, fees_usd, slippage_usd, net_pnl_usd, is_ko,
  holding_bars` sowie unbekannte Zusatzspalten (z. B. `signal_origin`), die erhalten
  bleiben. `--min-confidence X` filtert nur, wenn `confidence` vorhanden ist; fehlt die
  Spalte → Exit `1` (klarer Argumentfehler, keine stille Ignoranz); NaN-Confidence wird
  bei gesetzter Schwelle verworfen. Fehlende Metrik-Spalten bleiben `NaN`/leer und
  werden nie geraten (`win` wird nicht aus `net_pnl_usd` abgeleitet); fehlende
  `split`-Spalte/-Werte werden als `"all"` geführt.

### Summary, Meta, Report und Manifest

Artefakte des Replays/Reportings (Namen aus dem Contract):

- `scenario_summary.csv` — Gruppenschlüssel `split, cohort, context_source`
  (optional `ticker` bei `--by-ticker`), feste Metrik-Spalten `signal_count` (int),
  `coverage_pct`, `win_rate`, `avg_fwd_return_pct`, `avg_label_max_move_atr`,
  `median_holding_bars`, `gross_pnl_usd`, `fees_usd`, `slippage_usd`, `net_pnl_usd`,
  `fee_to_gross_ratio`, `max_dd_pct`, `ko_count`, `ko_rate` sowie Deltas
  `net_pnl_delta_vs_raw`, `win_rate_delta_vs_raw`, `ko_rate_delta_vs_raw`. Sortierung:
  `split` lexikografisch, dann Kohorten-/Source-Festrreihenfolge, dann Ticker.
- `scenario_meta.json` — Pflichtschlüssel `tool_version`, `config_hash`,
  `input_hashes` (relative Pfade, 64-stelliges Lowercase-Hex, sortiert), `counts`
  (`raw_files`, `ml4t_files`, `signals`, `news_events`, `summary_rows`), `source_mix`,
  `exit_status`, `single_ticker_bias`, `signal_origin`, `core_files`,
  `core_pre_dirty_note`, `nan_policy`, `cohorts`, `context_sources`. Keine Zeitstempel,
  absoluten Pfade oder Secrets.
- `scenario_report.md` — feste Abschnitte `# Scenario Report`, `## Meta`,
  `## Source Mix`, `## Summary`, `## Bias/Findings`, `## Determinismus/NaN-Politik`;
  dieselben sortierten Zeilen/Näherungen wie die Summary-CSV, `NaN` als `n/a`.
- `scenario_manifest.json` — `{"manifest_version":"1.0","config_hash":"…",
  "input_hashes":[{"path":"…","sha256":"…"}],"artifacts":[{"name":"…","sha256":"…",
  "bytes":N}],"tool_version":"0.1.0"}`; `input_hashes` und `artifacts` nach Pfad/Namen
  sortiert, **ohne** Selbst-Hash des Manifests und ohne Zeit.
- `scenario_comparison.png` — Agg-Backend, `figsize=(12, 6)`, 300 DPI, Balkendiagramm
  `net_pnl_usd` je `(cohort, context_source)` (NaNs werden nicht als echte 0-Werte
  verschleiert).

## Proxy, Replay und NaN-Politik

- **`session_proxy`:** Mo–Fr (`weekdays: [0,1,2,3,4]`) mit lokaler Wanduhrzeit
  `09:30 <= t < 16:00` in `America/New_York` (`zoneinfo.ZoneInfo`, inklusive
  Sommer-/Winterzeit/DST; 16:00 exklusiv). Innerhalb der Session gilt
  `context_direction = signal`, sonst `0`; Quelle bleibt `session_proxy`.
- **`merge_asof`:** ausschließlich `direction="backward"`, `by="ticker"`,
  `max_lookback_minutes=240` (Differenz `<= 240` inklusiv, `> 240` ausgeschlossen,
  exakte gleiche Zeit inklusiv, Vorwärts-Match nie). Kein `bfill`/`ffill`/Backfill über
  die Zeit.
- **News-Vorrang:** Echte News-Treffer haben Vorrang vor dem Proxy, auch wenn ihre
  `direction == 0` ist (Treffer wird als News gewertet). Mehrere News-Quellen werden pro
  `(ticker, timestamp)` nach Source-Priorität dedupliziert: `manual_csv` →
  `sec_earnings` → `alphavantage_news` (deterministischer Tie-Break). Nur ohne
  News-Treffer im 240-Minuten-Fenster greift `session_proxy`.
- **Kohorten:** `raw_additive_signal` (Baseline, alle Signale, `context_source="all"`,
  `coverage_pct=100.0`), `in_context_aligned` (`context_direction == signal` und
  `context_direction != 0`), `out_of_or_against_context` (`context_direction == 0` oder
  entgegengesetzt). Ausgewiesen je `(split, cohort, context_source)` (optional
  `--by-ticker`); Context-Sources: `all`, `manual_csv`, `sec_earnings`,
  `alphavantage_news`, `session_proxy`.
- **Deltas:** `*_delta_vs_raw` gegen `raw_additive_signal` derselben `split`-Gruppe
  (und desselben Tickers bei `--by-ticker`), NaN-propagierend; auf der Baseline-Zeile
  `0.0` bei gültiger Metrik, sonst `NaN`. Fehlende `split`-Werte → `"all"`.
- **NaN-Politik:** Aggregationen mit `skipna=True`, aber ohne künstliche
  0-Imputation; fehlende Metrik-Spalten oder Gruppen ohne gültigen Wert bleiben `NaN`
  (`CSV` leer, `JSON` `null`, `Markdown` `n/a`); `signal_count` ist immer die
  Zeilenzahl; `coverage_pct`/`win_rate`/`ko_rate` in Prozent 0–100, `max_dd_pct >= 0`,
  `fee_to_gross_ratio` NaN bei Bruttogewinn ≤ 0.

## Quellenstatus und Secrets

- **SEC EDGAR (Standard, frei):** Submissions-API frei nutzbar; User-Agent ist Pflicht
  (`SEC_EDGAR_USER_AGENT` → `SEC_USER_AGENT` → `config.news.sec_user_agent`), Filter
  auf `8-K` mit Item `2.02`, `acceptanceDateTime` als UTC-Zeitpunkt. Lokaler Cache unter
  `news.sec_cache_dir` (`artifacts/cache/sec`, relativ zu `--data-root`;
  `paths.cache_dir` ist der allgemeine Cache-Root), Rate-Pacing über
  `news.sec_min_request_interval_seconds` (0.2 s). Transport-/Fixture-Fehler → Exit `10`.
- **Manuelle News-CSV:** frei befüllbar, unterliegt strikt dem News-/Validator-Vertrag.
- **Alpha Vantage (nur optionaler Premium-Adapter):** `NEWS_SENTIMENT`/`EARNINGS` sind
  Premium-Endpoints; Standard `news.alphavantage.enabled: false`. Key-Fallback,
  Einzel-Ticker-Calls ohne Bulk-Batching, Exit `21` bei Premium/Rate-Limit/Netz,
  Secret-Bereinigung (`sanitize_secret`, `apikey=***`). In Tests und Abnahme kein
  echter Alpha-Vantage-Aufruf (HTTP-Funktionen gemockt/verboten).
- **Keine bezahlten Pflichtquellen:** Für A36 werden keine kostenpflichtigen Daten
  vorausgesetzt; Alpha Vantage ist ausschließlich optional.
- **Secrets:** Keine API-Keys/Passwörter/Tokens in Code, Logs, Fehlermeldungen, CSVs,
  JSONs, Reports oder Artefakten. CLI-Fehler sind kurz, sortiert, ohne Stacktrace mit
  Secrets und ohne absolute Pfade; Keys werden nie geloggt.

## Determinismus

- **CSV:** UTF-8, LF (`\n`), `quoting=csv.QUOTE_MINIMAL`, feste Spaltenreihenfolge,
  deterministisch sortierte Zeilen, Fließkommazahlen mit 6 Nachkommastellen
  (`f"{v:.6f}"`), `NaN` als leeres Feld, Integer ohne `.0`.
- **JSON:** `json.dumps(..., sort_keys=True, indent=2, ensure_ascii=False,
  allow_nan=False)` + abschließender `\n`; `NaN` → `null`; Hashes 64-stelliges
  Kleinbuchstaben-Hex; keine Wall-Clock-Zeitstempel, keine absoluten Pfade, keine
  Umgebungs-/Secret-Werte.
- **Markdown:** LF, feste Abschnittsreihenfolge, dieselben sortierten Zeilen wie die
  Summary-CSV, identisch gerundete Zahlen, `NaN` als `n/a`.
- **Byte-Identität:** Zwei Läufe in leere Zielverzeichnisse (Replay/Dry-Run) erzeugen
  byte-identische `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md` und
  `scenario_manifest.json` (SHA-256-Vergleich). Das PNG `scenario_comparison.png` wird
  separat auf Existenz, gültige PNG-Signatur, pHYs-DPI `300` und sinnvolle Größe (> 5 KB)
  geprüft und nicht byte-verglichen. `scenario_meta.json`/`scenario_manifest.json`
  enthalten keine Zeitstempel; `tool_version` kommt aus `src/vol_pipeline/__init__.py`.

## Schutzpfade, Overwrite-Guard und Core-Driftschutz

- **Overwrite-Guard:** Existiert `--out-dir` bereits (Datei oder Verzeichnis) → sofort
  Exit `12`. Ein Override-Flag gibt es nicht (unbekannte Flags → Exit `2`). Bei Fehlern
  vor Step 5/6 bzw. bei Core-Drift wird kein Zielverzeichnis angelegt; Staging liegt in
  einem temporären Ordner und wird verworfen.
- **Geschützte/gesperrte Pfade:** Schreibschutz für `rl_trader/runs`,
  `rl_trader/reports`, `runs` sowie `raw_data`, `prepared_data`, `production_models` und
  `ml4t_source_dir` (dieselbe Exit-`12`-Behandlung). `raw_data/`, `prepared_data/`,
  `runs/`, `production_models/` und `rl_trader/reports/` sind nur lesend zu verwenden.
- **Core-Drift:** Kein `git diff`/`subprocess git` gegen `HEAD` (Bestand kann bereits
  fremd geändert sein). Stattdessen SHA-256-Snapshot der drei Core-Dateien
  `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py` vor und nach dem
  Lauf; nur eine Änderung während des Laufs → Exit `40`, vorhandene Fremdänderungen
  werden nur als `core_pre_dirty_note` dokumentiert und nicht bestraft. Fehlende
  Core-Dateien werden als `MISSING` geführt und deterministisch verglichen.

## Tests und read-only Probelauf

```bash
cd /content/prepareTraining/vol_pipeline_standalone

# Fokussierte TDD-Läufe je Testdatei
python -m pytest -q tests/test_config_and_dry_run.py
python -m pytest -q tests/test_news_validator_and_replay.py
python -m pytest -q tests/test_causality_and_isolation.py

# Gesamtlauf (Akzeptanz-Gate)
python -m pytest -q

# Einzelne CLI-Beispiele (ohne echtes Netz)
PYTHONPATH=src python -m vol_pipeline.config_guard --config config/orchestrator_config.yaml
PYTHONPATH=src python -m vol_pipeline.news_validator --news tests/fixtures/news/valid_news.csv
PYTHONPATH=src python -m vol_pipeline.stress_sizing --config config/orchestrator_config.yaml

# Read-only Probelauf gegen den Bestand (Zielverzeichnis muss neu/leer sein)
PYTHONPATH=src python -m vol_pipeline.data_inventory \
  --config config/orchestrator_config.yaml --data-root /content/prepareTraining
PYTHONPATH=src python -m vol_pipeline.orchestrator_dry_run \
  --config config/orchestrator_config.yaml --data-root /content/prepareTraining \
  --out-dir artifacts/runs/a36-probe --json

# Schutz-/Isolationsprüfung Bestand
git -C /content/prepareTraining status --short -- \
  rl_trader/env.py rl_trader/train_rl.py rl_trader/eval_rl.py \
  raw_data prepared_data runs production_models rl_trader/reports
```

Tests nutzen synthetische Fixtures bzw. `tmp_path`; kein Test startet echtes Netz oder
schreibt außerhalb von `tmp_path`/genehmigter `artifacts`-Zielordner. Die read-only
Probeläufe gegen `/content/prepareTraining` lassen Bestandsdaten und Core-Dateien
unverändert (Hash-/Status-Prüfung; `M rl_trader/env.py` im Ausgangsstand bleibt
unverändert und blockiert nichts).

## Abgrenzung und Roadmap

- **A36 / AP1–AP4:** Config-Guard, read-only Dateninventur/Kausalität, Stresstest/
  Circuit Breaker, 6-Schritt-Dry-Run, SEC-EDGAR-8-K-2.02-Importer, manueller
  News-Validator, optionaler Alpha-Vantage-Adapter, Hybrid-A/B-Replay, Demo-Signale und
  deterministisches Reporting.
- **Nicht Teil von A36:** AP5 (eigene RL-/Ablations-Simulation), Options-/IV-Journal und
  alte Artefakte (`a29_*`, `checkpoint.pt`, `train_meta.json`, `v7a/v7b/v7c`), GDELT-
  Importer sowie Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`,
  `runs/**`, `production_models/**`, `rl_trader/reports/**` und `definitions/**`.
  A36 liefert nur die entkoppelte Infrastruktur und keine Evidenz zur Smolinski-These.
- **Thesis-Roadmap A37–A40:** A37 Daten- und Machbarkeits-Gate mit freien Quellen
  (Yahoo Finance/`yfinance`-OHLCV, SEC-EDGAR-8-K-2.02, DoltHub-Options-EOD als primäre
  historische Optionsquelle, Alpaca Basic als Intraday-/Validierungsergänzung, CBOE
  nur VIX/Volumen/Put-Call-Ratios, optionale Alpha-Vantage-Premium-Adapter); A38
  IV-Event-Study (Pre-Earnings-IV-Ramp, Post-Earnings-IV-Crush, Splits/Out-of-Ticker);
  A39 Optionsstruktur-/Journal-/Risikosimulation mit QuantLib inklusive
  Stress-Repricing und Positionsgrößen; A40 Evidenz-Gate mit Stichproben-/Power-,
  Bootstrap-/Permutationstests und abschließender These-Bewertung. QuantLib ist nicht
  Teil von A36.
- **Zero-Coupling:** Kein Import aus `rl_trader`, `prepareTraining`, alten
  Run-/Feature-Modulen oder `tools`; keine dynamischen Importe/`sys.path`-Manipulation.
  Der AST-/Isolationstest prüft alle `.py` unter `src/` und `tests/` gegen verbotene
  Alt-Roots und eine Whitelist (stdlib plus `pandas`, `numpy`, `PyYAML`, `jsonschema`,
  `matplotlib`; `pytest` nur in Tests).
- **Abhängigkeiten/Umgebung:** Nur bereits vorhandene Python-3.13-Pakete; keine neuen
  Abhängigkeiten, kein verpflichtendes venv, kein echter Netzaufruf in Tests, kein
  Telegram-/Projekt-Tooling im Pipeline-Code.

## A39 — Thesis-Optionssimulation, Journal & Risikosteuerung

Ergänzend zur A36-Infrastruktur (deren Abhängigkeitsaussage unverändert bleibt) liefert
A39 die Thesis-Linie in `vol_pipeline_standalone`:

- **Abhängigkeit:** `QuantLib==1.44.1` (BSD-3-Clause), ausschließlich in der
  Thesis-Linie/A39 in `pyproject.toml` gepinnt; `require_quantlib()` bricht bei
  fehlender/falscher Version fail-closed ab, Tests ohne Netz.
- **Module:** `pricing/quantlib_pricer.py` (BSM-Preise/Greeks/IV-Inversion/
  Schock-Repricing), `thesis_structures.py` (S1/S2-Strukturen, `market_mid` vs.
  `quantlib_theory`, Gebühren/Slippage je Leg), `thesis_journal.py` (Journal-Vertrag mit
  50 Pflichtfeldern, Schema-Validierung, Exit-Regeln), `thesis_stress.py` (Extremstress,
  `allowed_contracts` mit `< 1 %`-Cap, Circuit Breaker, Portfolio-Pfad),
  `thesis_simulation.py` (`run_thesis_simulation(...)`, deterministische Artefakte:
  `thesis_trades.csv/.json`, `thesis_summary.csv`, `thesis_meta.json`,
  `thesis_report.md`, `thesis_portfolio_path.csv`, vier 300-DPI-PNGs,
  `thesis_manifest.json`; `artifacts/` ist gitignored).
- **Doku:** [docs/THESIS_SIMULATION.md](docs/THESIS_SIMULATION.md) — Aufrufbeispiel,
  Ein-/Ausgaben, Grenzen von `market_mid`/`quantlib_theory` (Indicative ≠ OPRA,
  Theorie ≠ Fill), Journal-/Exit-Vertrag, Stress-/Sizing-Regeln und Determinismus.
- **Tests:** `cd vol_pipeline_standalone && python -m pytest -q tests/test_thesis_pricing_journal_stress.py`
  (19 Tests) bzw. `python -m pytest -q` (293 Tests, Stand 2026-12-21).

## A40 — Evidenz-Gate, Statistik & Abschlussbericht

Ergänzend zur A39-Simulation liefert A40 die abschließende Evidenzprüfung der
Smolinski-These:

- **Module:** `thesis_evidence.py` (kostenbereinigte Kennzahlen, Bootstrap-95%-CI,
  Vorzeichen-/Permutationstest, Holm-/BH-Korrektur, Stichproben-Gate mit mindestens
  100 Earnings-Events und 30 Trades je Strategie/Split, Stabilitätsmatrix je
  Ticker/Quartal/Regime, Single-Ticker-Bias, strikte Explore-/Bestätigungs-/OOT-Trennung)
  und `thesis_final_report.py` (`run_thesis_final_report(...)` und CLI
  `python -m vol_pipeline.thesis_final_report`; Urteile `gestützt` / `widerlegt` /
  `nicht prüfbar (Datenlage)` je These-Element 1–4 und Strategie S1/S2).
- **Artefakte (gitignored):** `final_report.md`, `final_summary.csv`,
  `final_manifest.json` und fünf 300-DPI-PNGs (`final_equity.png`,
  `final_drawdown.png`, `final_exit_reasons.png`, `final_iv_proxy_curves.png`,
  `final_coverage.png`); feste Seeds, zwei Läufe sind byte-identisch. Keine Promotion-
  Empfehlung ohne menschliche Freigabe; keine Änderung an Produktionsmodellen/Alt-Runs.
- **Doku:** [docs/THESIS_EVIDENCE.md](docs/THESIS_EVIDENCE.md) — Aufrufbeispiel,
  Statistik-/Urteilsregeln, Stichproben-Gate, Split-/OOT-Schutz, Datenlimitationen und
  Artefaktvertrag.
- **Tests:** `cd vol_pipeline_standalone && python -m pytest -q tests/test_thesis_evidence.py`
  (15 Tests) bzw. `python -m pytest -q` (308 Tests, Stand 2026-12-21).
