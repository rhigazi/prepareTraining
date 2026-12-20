# A36 — Granularer TDD-Umsetzungsplan `vol_pipeline_standalone/`

Datum: 2026-12-20 · Rolle: `planner` · Grundlage: `wissen/aufgaben/a36-standalone-vol-pipeline.md` (AP1–AP4, T36.01–T36.12) und Entscheidungslog ab A36 (2026-12-20).

## 1. Ziel, Scope und harte Grenzen

Ziel ist eine vollständig eigenständige, strikt entkoppelte Validierungs-, Orchestrator- und Hybrid-News-Replay-Pipeline unter `vol_pipeline_standalone/`. Bestehende Kern- und Datenbestände werden ausschließlich lesend über CLI-Parameter (`--data-root`, `--core-root` bzw. Config-Pfade relativ zu `--data-root`) referenziert.

**Nicht Teil von A36:** AP5, Options-/IV-Journal, GDELT-Importer, alte Artefakte (`a29_*`, `checkpoint.pt`, `train_meta.json`, `v7a/v7b/v7c`), Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`, `rl_trader/reports/**`, `definitions/**`, bestehenden Aufgaben A1–A35. Der einzige neue Codebereich ist `vol_pipeline_standalone/**`; der `documenter` pflegt danach `wissen/`.

**Bestand (rein lesend geprüft, 2026-12-20):**

- `raw_data/`: exakt 27 CSVs (9 Ticker `AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V` × `{5Min, 15Min, 1Hour}`), Spalten u. a. `c,h,l,n,o,t,v,vw,…`; `t` naiv (`2026-07-30 17:15:00`) → als UTC zu interpretieren.
- `runs/eval_3ways/_data/ml4t_tol2/`: exakt 27 Dateien (`<TICKER>_<TF>_tool_prepared.csv`), je 18 `feat_*`-Spalten (`feat_rsi, feat_rsi_diff, feat_stoch_k, feat_stoch_d, feat_stoch_diff, feat_stoch_k_diff, feat_adx, feat_adx_diff, feat_bb_pct_b, feat_bb_bw, feat_bb_bw_diff, feat_bb_dist_mid, feat_mfi, feat_mfi_diff, feat_ret1, feat_ret5, feat_vol20, feat_vol_ratio`), dazu `t`, `meta_t`, `meta_ticker`, `meta_timeframe`, `meta_open/high/low/close`, `label_turn`, `label_max_move_atr`.
- `prepared_data/` hat andere Spalten und ist **verbotene** ML4T-Quelle.
- Core-Dateien: `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`; `rl_trader/env.py` ist im Ausgangsstand bereits fremd geändert (`M`) → kein `git diff` gegen `HEAD`.
- Vorhandene Laufzeitpakete: Python 3.13, `pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`. Keine neuen Abhängigkeiten, kein venv, kein echter Netzaufruf, kein Telegram-/Projekt-Tooling im Code.

## 2. Verzeichnis- und Dateistruktur (verbindlich)

```
vol_pipeline_standalone/
├── PLAN.md                         # dieser Plan (planner)
├── pyproject.toml                  # [tool.pytest.ini_options] pythonpath = ["src"], testpaths = ["tests"]
├── README.md                       # Aufruf, Exit-Codes, Datenverträge, Proxy, Quellenstatus, Abgrenzung
├── config/
│   ├── orchestrator_config.yaml
│   ├── orchestrator_config.schema.json   # JSON Schema Draft 2020-12
│   └── scenario_contract.json
├── src/vol_pipeline/
│   ├── __init__.py                 # __version__ = "0.1.0" (einzige Versionsquelle)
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
│   │   ├── smoke/                  # winzige Fixtures für Dry-Run-Step-4 (raw/signals/news/Summaries)
│   │   ├── sec/                    # company_tickers.json, submissions_CIK….json (gemockt)
│   │   ├── av/                     # Premium-/Rate-Limit-/OK-Antworten (gemockt)
│   │   └── news/                   # gültige Beispiel-News-CSV
│   ├── test_config_and_dry_run.py
│   ├── test_news_validator_and_replay.py
│   └── test_causality_and_isolation.py
└── artifacts/                      # zur Laufzeit, nicht committet: cache/, runs/<run-id>/, reports/
```

Keine weiteren Testmodule/Conftest-Dateien nötig; Test-Fixture-Funktionen werden je Testdatei lokal definiert, gemeinsame synthetische 27/27-Dateibäume entstehen in `tmp_path` über einen lokalen Helper. Statische Fixtures unter `tests/fixtures/` werden mit LF, UTF-8 ohne BOM und deterministisch sortiert abgelegt.

## 3. Gemeinsame Konventionen, Exit-Codes und Dateiformate

### 3.1 Exit-Codes

| Code | Konstante | Bedeutung | Auslöser |
|---:|---|---|---|
| 0 | `OK` | Erfolg | alle Prüfungen grün |
| 1 | `ABT_CONFIG` | Config-/Argumentfehler | Schema-/YAML-Fehler, fehlende Pflichtfelder, `overwrite_existing_runs != false`, `prepared_data`-Trap, falsche Zählwerte/Feature-Anzahl, `max_extreme_event_loss_pct > 1.0`, leere `abort_criteria`, fehlender AV-Key (CLI) |
| 10 | `ABT_INVENTORY` | Datei-/Spaltenfehler | fehlende/zusätzliche Raw- oder ML4T-Datei, fehlende Pflichtspalte, fehlende `feat_*`-Spalte, ML4T-Pfad `prepared_data` bei Inventur, News-Datei/Pflichtspalte fehlt |
| 11 | `ABT_LEAKAGE` | Datenintegrität/Kausalität | leere Datei/CSV, Duplikat-Timestamp, NaT/ungültiger Zeitstempel, NaN in `feat_*`, `meta_t != t`, nicht aufsteigende Zeitstempel, ungültige News-/Signalwerte (inkl. naives News-Datum, `direction=0.5`) |
| 12 | `ABT_OVERWRITE` | Overwrite-/Schutzverletzung | Zielverzeichnis existiert (kein Override), geschützter Pfad, Duplikat `(ticker,timestamp)` in News/Signals |
| 13 | `ABT_CAUSALITY_NEWS` | Lookahead/0-Treffer | Validator: `available_at > timestamp` oder News beginnt nach letztem Signal (0 kausale Treffermöglichkeit) |
| 20 | `ABT_STRESS_BREACH` | Stresstest-Breach | Extremlast ≥ Cap, 1 Kontrakt reißt Cap, Drawdown ≥ Halteschwelle (12 %) |
| 21 | `ABT_AV_UNAVAILABLE` | Alpha Vantage nicht nutzbar | Premium-/Rate-Limit-/Fehlerantwort (`Error Message`/`Information`/`Note`), Netz-/HTTP-Fehler; nur AV-Adapter |
| 30 | `ABT_TEST_REGRESSION` | Test-Regression | `--run-pytest` fehlgeschlagen; optionale Summary-Prüfung gegen Contract fehlgeschlagen |
| 40 | `ABT_CORE_DRIFT` | Core-Driftschutz | SHA-256 einer der drei Core-Dateien vor ≠ nach dem Lauf |
| 50 | `ABT_SINGLE_TICKER_BIAS` | Single-Ticker-Bias | positives Netto-PnL ausschließlich auf genau einen Ticker; im Dry-Run bei gesetztem `--scenario-summary` |
| 2 | (argparse) | CLI-Syntax | unbekannte Flags, insbesondere existiert **kein** `--allow-run-overwrite` |

**Validator-Exits:** `0` OK, `10` Datei/Pflichtspalte fehlt, `11` leer/ungültige Werte/naive Zeit, `12` Duplikat `(ticker,timestamp)`, `13` Lookahead/0-Treffer. Dry-Run gibt den ersten festgestellten Fehler in der Schrittfolge zurück; `40` wird nach Step 5/6 auch bei sonst grünem Lauf geprüft.

### 3.2 Config `config/orchestrator_config.yaml` (verbindliche Felder)

```yaml
schema_version: "1.0"
overwrite_existing_runs: false
release_to_prod: false
expected_raw_file_count: 27
expected_ml4t_file_count: 27
tickers: [AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V]
timeframes: [5Min, 15Min, 1Hour]
paths:
  raw_data_dir: raw_data
  ml4t_source_dir: runs/eval_3ways/_data/ml4t_tol2
  core_root: .
  artifacts_dir: vol_pipeline_standalone/artifacts
  cache_dir: vol_pipeline_standalone/artifacts/cache
raw_data:
  required_columns: [t, o, h, l]
  timestamp_policy: naive_utc
ml4t:
  expected_feature_count: 18
  feature_prefix: feat_
  feature_columns:
    - feat_rsi
    - feat_rsi_diff
    - feat_stoch_k
    - feat_stoch_d
    - feat_stoch_diff
    - feat_stoch_k_diff
    - feat_adx
    - feat_adx_diff
    - feat_bb_pct_b
    - feat_bb_bw
    - feat_bb_bw_diff
    - feat_bb_dist_mid
    - feat_mfi
    - feat_mfi_diff
    - feat_ret1
    - feat_ret5
    - feat_vol20
    - feat_vol_ratio
  forbidden_path_segments: [prepared_data]
stress:
  portfolio_value_usd: 100000.0
  loss_per_contract_usd: 250.0
  max_extreme_event_loss_pct: 1.0
  caution_start_dd_pct: 5.0
  halt_dd_pct: 12.0
replay:
  merge_direction: backward
  max_lookback_minutes: 240
  session_proxy:
    timezone: America/New_York
    weekdays: [0, 1, 2, 3, 4]
    session_start: "09:30"
    session_end: "16:00"
  news_source_priority: [manual_csv, sec_earnings, alphavantage_news]
  cohorts: [raw_additive_signal, in_context_aligned, out_of_or_against_context]
news:
  sec_user_agent: "vol-pipeline-standalone/0.1 (research; contact: set SEC_USER_AGENT)"
  sec_cache_dir: artifacts/cache/sec
  sec_min_request_interval_seconds: 0.2
  alphavantage:
    enabled: false
    requests_per_minute: 60
    requests_per_day: 25
abort_criteria:
  ABT_INVENTORY: 10
  ABT_LEAKAGE: 11
  ABT_OVERWRITE: 12
  ABT_STRESS_BREACH: 20
  ABT_TEST_REGRESSION: 30
  ABT_CORE_DRIFT: 40
  ABT_SINGLE_TICKER_BIAS: 50
```

Alle `paths.*` sind **relativ** zu `--data-root` (Default `.`) aufzulösen; in Artefakten erscheinen nur relative POSIX-Pfade. Es gibt kein Feld `caution_max_dd_pct`.

### 3.3 JSON Schema `orchestrator_config.schema.json` (Draft 2020-12)

- `$schema`: `https://json-schema.org/draft/2020-12/schema`; `type: "object"`; `additionalProperties: false`; `required` = alle Top-Level-Felder oben (`schema_version`, `overwrite_existing_runs`, `release_to_prod`, `expected_raw_file_count`, `expected_ml4t_file_count`, `tickers`, `timeframes`, `paths`, `raw_data`, `ml4t`, `stress`, `replay`, `news`, `abort_criteria`).
- `schema_version: {"const": "1.0"}`.
- `overwrite_existing_runs: {"const": false}`; `release_to_prod: {"const": false}`.
- `expected_raw_file_count`/`expected_ml4t_file_count`: `{"const": 27}`.
- `tickers`: Array, `minItems: 9`, `maxItems: 9`, `uniqueItems: true`, Items `pattern: "^[A-Z]{1,5}$"`.
- `timeframes`: `const`-ähnlich via `minItems/maxItems: 3`, `uniqueItems: true`, `contains` je `5Min`, `15Min`, `1Hour` bzw. `enum`-Items + Test auf Vollständigkeit.
- `paths`: Objekt mit `required` allen 5 Schlüsseln, `additionalProperties: false`; alle Pfade `type: string`, `minLength: 1`; `ml4t_source_dir` mit `pattern: "^(?!.*(?:^|/)prepared_data(?:/|$)).*$"` (kein Segment `prepared_data`); relative Pfade (`not: {pattern: "^/"}`); keine `..`-Segmente (`pattern: "^(?!.*(?:^|/)\\.\\.(?:/|$)).*$"`).
- `raw_data`: `required` alle; `required_columns: {"const": ["t","o","h","l"]}`; `timestamp_policy: {"const": "naive_utc"}`; `additionalProperties: false`.
- `ml4t`: `expected_feature_count: {"const": 18}`; `feature_prefix: {"const": "feat_"}`; `feature_columns`: `type: array`, `minItems: 18`, `maxItems: 18`, `uniqueItems: true`, Items `pattern: "^feat_[a-z0-9_]+$"`; `forbidden_path_segments: {"const": ["prepared_data"]}`; `additionalProperties: false`.
- `stress`: `required` alle 5; `additionalProperties: false` (**enthält ausdrücklich kein `caution_max_dd_pct`**); `portfolio_value_usd: {"type":"number", "exclusiveMinimum": 0}`; `loss_per_contract_usd: {"type":"number", "exclusiveMinimum": 0}`; `max_extreme_event_loss_pct: {"type":"number", "exclusiveMinimum": 0, "maximum": 1.0}`; `caution_start_dd_pct: {"const": 5.0}`; `halt_dd_pct: {"const": 12.0}`.
- `replay`: `merge_direction: {"const": "backward"}`; `max_lookback_minutes: {"const": 240}`; `session_proxy`: Objekt `additionalProperties: false`, `required` alle, `timezone: {"const": "America/New_York"}`, `weekdays: {"const": [0,1,2,3,4]}`, `session_start: {"const": "09:30"}`, `session_end: {"const": "16:00"}`; `news_source_priority`: `minItems: 3`, `uniqueItems: true`, Items `enum: ["manual_csv","sec_earnings","alphavantage_news"]`; `cohorts`: `const: ["raw_additive_signal","in_context_aligned","out_of_or_against_context"]`.
- `news`: `sec_user_agent: {"type":"string","minLength":8}`; `sec_cache_dir` relativer String; `sec_min_request_interval_seconds: {"type":"number","minimum":0.1}`; `alphavantage`: Objekt `additionalProperties: false`, `enabled: {"type":"boolean"}`, `requests_per_minute: {"const": 60}`, `requests_per_day: {"const": 25}`.
- `abort_criteria`: `type: object`, `minProperties: 1`, `propertyNames: {"pattern": "^ABT_[A-Z_]+$"}`, `additionalProperties: {"type":"integer","enum":[1,10,11,12,13,20,21,30,40,50]}`. (Die 7 konkreten Kriterien samt Werten stehen in der Config; Schema prüft mindestens 1 Eintrag und erlaubt nur diese Codes.)
- Semantische Zusatzprüfungen im `config_guard` (über Schema hinaus): aufgelöster `paths.ml4t_source_dir` enthält kein Segment `prepared_data`; `feature_columns` sind exakt die 18 erwarteten Namen; `expected_raw_file_count == len(tickers)*len(timeframes)`; `raw_data_dir != ml4t_source_dir`; `artifacts_dir` liegt nicht in geschützten Pfaden; `scenario_contract.json` ladbar und `contract_version == "1.0"`.

### 3.4 `config/scenario_contract.json` (maschinenlesbarer Vertrag)

Enthält:

- `contract_version: "1.0"`, `tool_version: "0.1.0"`.
- `artifacts`: Namen `scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json`, `scenario_comparison.png`.
- `exit_codes`, `validator_exit_codes` (wie Tabelle 3.1), `stress_zones` (`normal: {"upper_exclusive":5.0}`, `caution: {"lower_inclusive":5.0,"upper_exclusive":12.0,"linear":true}`, `halt: {"lower_inclusive":12.0}`).
- `cohorts`, `context_sources: ["all","manual_csv","sec_earnings","alphavantage_news","session_proxy"]`, `source_priority`.
- `columns.news`, `columns.signals`, `columns.scenario_summary` (Gruppenschlüssel `split,cohort,context_source`, optional `ticker`; Metriknamen und Typen aus 5.9), `meta_required_keys`, `manifest_fields`.
- `session_proxy` (`timezone`, `weekdays`, `session_start`, `session_end`), `merge_asof` (`direction: backward`, `max_lookback_minutes: 240`), `nan_policy`, `determinism`, `core_files` (`rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`), `protected_paths` (`rl_trader/runs`, `rl_trader/reports`, `runs`).

`config_guard.load_scenario_contract(path)` lädt und prüft die Pflichtschlüssel; `reporting`/`news_ab_replay` verwenden die Spaltenlisten daraus als Quelle.

### 3.5 Deterministische Formatierung

- CSV (Summary, Manifest-nahe Daten, News/Signals-Ausgaben): UTF-8, LF (`lineterminator="\n"`), `quoting=csv.QUOTE_MINIMAL`, feste Spaltenreihenfolge, Zeilen deterministisch sortiert; Fließkommazahlen auf 6 Nachkommastellen formatiert (`f"{v:.6f}"`), `NaN` als leeres Feld; Integer ohne `.0`.
- JSON: `json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)` + abschließender `\n`; `NaN` → `null`; Hashwerte 64-stelliges Kleinbuchstaben-Hex; keine Wall-Clock-Zeitstempel, keine absoluten Pfade, keine Umgebungs-/Secret-Werte.
- Markdown: LF, feste Abschnittsreihenfolge, dieselben sortierten Zeilen wie Summary-CSV, Zahlen identisch gerundet, `NaN` als `n/a`.
- Manifest: `{"manifest_version":"1.0","config_hash":"…","input_hashes":[{"path":"...","sha256":"..."}],"artifacts":[{"name":"...","sha256":"...","bytes":N}],"tool_version":"0.1.0"}`; `input_hashes` und `artifacts` nach Pfad/Namen sortiert, **ohne** Selbst-Hash des Manifests und ohne Zeit; `scenario_meta.json` enthält `config_hash`, `input_hashes`, Zählwerte, `source_mix`, `exit_status`, `tool_version`, `single_ticker_bias`, `signal_origin` und keine Secrets.
- PNG: Agg-Backend, `figsize=(12, 6)`, `dpi=300`, `savefig(..., dpi=300)`; separat auf Existenz, gültige PNG-Signatur, pHYs-DPI 300 und sinnvolle Dateigröße (> 5 KB) prüfen (kein Byte-Vergleich).

## 4. Modulschnittstellen & Datenverträge

Alle Module sind reine Bibliotheksmodule mit `main(argv: list[str] | None = None) -> int`-CLI-Einstieg; Fehler werden als Exit-Code plus klare, secret-freie Meldung auf `stderr` geliefert (nie Stacktrace mit Secrets). Jedes Modul definiert `if __name__ == "__main__": raise SystemExit(main())`.

### 4.1 `config_guard.py`

- `class ConfigError(Exception)`; `class ConfigValidationResult(dataclass)`: `ok: bool`, `errors: list[str]`, `config: dict | None`, `config_hash: str | None` (SHA-256 über kanonisches JSON des geladenen Config-Objekts mit `sort_keys=True`, `separators=(",",":")`).
- `load_yaml(path: Path) -> dict`; `load_json(path: Path) -> Any`.
- `load_schema(path: Path) -> dict`; prüft `$schema`-Draft 2020-12, nutzt `jsonschema.Draft202012Validator`.
- `validate_config(config: dict, schema: dict, base_dir: Path | None = None) -> ConfigValidationResult`: Schema-Validierung + semantische Checks aus 3.3; `base_dir` optional für Pfadprüfungen; sammelt alle Fehler deterministisch sortiert.
- `validate_config_file(config_path: Path, schema_path: Path | None = None, contract_path: Path | None = None) -> ConfigValidationResult`.
- `load_config_checked(config_path: Path, schema_path: Path | None = None) -> dict` (praktischer Wrapper, wirft `ConfigError` bei nicht-ok).
- `contains_prepared_data(path_str: str) -> bool` (prüft `Path(path_str).parts` auf `prepared_data`).
- `resolve_path(data_root: Path, rel: str) -> Path` (rein relativ auflösend, `resolve()` nur zur Schutzprüfung).
- `is_protected_path(target: Path, core_root: Path) -> bool`: wahr, wenn `target.resolve()` gleich/unterhalb von `(core_root/rel).resolve()` für `rel` in `rl_trader/runs`, `rl_trader/reports`, `runs` liegt; zusätzlich Schreibschutz für `raw_data`, `prepared_data`, `production_models`, `ml4t_source_dir` (dieselbe Exit-12-Behandlung).
- CLI: `python -m vol_pipeline.config_guard --config <yaml> [--schema <json>] [--contract <json>]`; Exit `0`/`1`; druckt bei Erfolg `config_ok` und `config_hash`, bei Fehler sortierte Fehlerzeilen ohne Secrets.

### 4.2 `data_inventory.py`

Datenverträge:

- **Raw-CSV:** Pflichtspalten `t, o, h, l`; `t` parsebar als naives Datum (kein TZ-Offset), aufsteigend streng, keine NaT, keine Duplikate; `o,h,l` numerisch, keine NaNs in Pflichtspalten (NaN → Exit 11). Dateiname `<TICKER>_<TF>_tool.csv`.
- **ML4T-CSV:** Dateiname `<TICKER>_<TF>_tool_prepared.csv`; Pflicht: `t`, alle 18 `feat_*`-Spalten aus Config (fehlende Spalte → Exit 10), keine NaNs in den 18 `feat_*`-Spalten (NaN → Exit 11), `t` aufsteigend/keine Duplikate/keine NaT (→ 11), falls `meta_t` vorhanden: `meta_t == t` zeilenweise (→ 11). Zusätzliche Spalten (`meta_*`, `label_*`, Rohspalten) sind erlaubt und werden ignoriert.
- **Inventurregel:** Exakt `expected_raw_file_count` (27) Raw-Dateien und 27 ML4T-Dateien, vollständige Kombination `tickers × timeframes` inkl. `5Min`; fehlende **oder zusätzliche** Dateien (26/28), unbekannte Namen oder falscher Ordner → Exit `10`. Lesen ausschließlich read-only (`pandas.read_csv`), keine Schreibzugriffe.

APIs:

- `@dataclass InventoryResult`: `exit_code: int`, `errors: list[str]`, `raw_files: list[str]`, `ml4t_files: list[str]`, `manifest: dict`, `tickers_found: list[str]`, `timeframes_found: list[str]`, `feature_columns: list[str]`.
- `parse_utc_naive(series: pd.Series) -> pd.Series` (naives `pd.to_datetime`, bei TZ-Aware Input Fehler; dient als gemeinsame Zeitbasis).
- `validate_raw_file(path: Path, required_columns: list[str]) -> list[str]` (Fehlercodes intern 10/11).
- `validate_ml4t_file(path: Path, feature_columns: list[str]) -> list[str]`.
- `sha256_file(path: Path) -> str` (chunked, 64 hex).
- `build_manifest(file_entries: list[tuple[str, Path]], data_root: Path) -> dict`: Einträge `{"path": "<relativer POSIX-Pfad unter data_root>", "sha256": "...", "bytes": N}` sortiert nach `path`; keine absoluten Pfade, keine Zeit. `manifest_hash(manifest) -> str` über kanonisches JSON.
- `run_inventory(config: dict, data_root: Path, *, raw_dir: Path | None = None, ml4t_dir: Path | None = None) -> InventoryResult`: prüft zuerst `contains_prepared_data` auf ML4T-Pfad (→ 10), dann Dateilisten/Spalten/Inhalte; Exit-Präzedenz: 10 vor 11; sammelt alle Meldungen deterministisch sortiert.
- `write_manifest(manifest: dict, path: Path) -> None` (nur Zielpfad innerhalb des erlaubten Ausgabeordners; deterministische JSON-Formatierung; Aufrufer stellt Overwrite-Guard sicher).
- CLI: `python -m vol_pipeline.data_inventory --config <yaml> --data-root <dir> [--manifest-out <path>]`; Exit `0/1/10/11` (Configfehler → 1).

### 4.3 `stress_sizing.py`

Reiner Rechner ohne Optionspreis-/IV-Modell, keine I/O, keine Zufallszahlen.

- `@dataclass StressResult`: `zone: Literal["Normal","Caution","Halt"]`, `sizing_factor: float`, `cap_usd: float`, `base_max_contracts: int`, `allowed_contracts: int`, `max_loss_pct: float`, `breach: bool`, `breach_reasons: list[str]`.
- `cap_usd(portfolio_value_usd: float, max_extreme_event_loss_pct: float) -> float` = `portfolio_value_usd * max_extreme_event_loss_pct / 100.0`; Validierung: Portfolio > 0, `0 < pct <= 1.0` (sonst `ValueError`/Exit 1).
- `dd_zone(drawdown_pct: float, caution_start_dd_pct: float = 5.0, halt_dd_pct: float = 12.0) -> tuple[str, float]`:
  - `dd < 5.0` → `("Normal", 1.0)`
  - `5.0 <= dd < 12.0` → `("Caution", (12.0 - dd) / (12.0 - 5.0))`, geklemmt auf `[0.0, 1.0]`; linear 1.0 bei 5 % → 0.0 bei 12 % (bei 5 % Grenzwert Faktor 1.0, bei 8.5 % 0.5, bei 9 % 3/7)
  - `dd >= 12.0` → `("Halt", 0.0)`
  - negative Drawdowns werden als `0.0` (Normal) behandelt; ungültige Werte (`NaN`) → `ValueError`.
- `compute_stress_sizing(portfolio_value_usd: float, loss_per_contract_usd: float, max_extreme_event_loss_pct: float = 1.0, drawdown_pct: float = 0.0, requested_contracts: int | None = None, caution_start_dd_pct: float = 5.0, halt_dd_pct: float = 12.0) -> StressResult`:
  - `loss_per_contract_usd > 0`; `base_max_contracts = floor(cap_usd / loss_per_contract_usd)`; strikte `< Cap`-Korrektur: solange `base_max_contracts > 0` und `base_max_contracts * loss_per_contract_usd >= cap_usd - 1e-12`, dekrementieren (deckt exakte Cap-Treffer ab; Beispiel Cap 1000, Loss 300 → 3; Loss 1000 → 0).
  - `allowed_contracts = floor(base_max_contracts * sizing_factor)` (in `Halt` → 0).
  - `max_loss_pct = allowed_contracts * loss_per_contract_usd / portfolio_value_usd * 100.0`.
  - `breach = True` wenn (a) `zone == "Halt"`, (b) `loss_per_contract_usd >= cap_usd` (1 Kontrakt reißt Cap), (c) `requested_contracts` gesetzt und `requested_contracts * loss_per_contract_usd >= cap_usd` bzw. `requested_contracts > allowed_contracts`, (d) `max_loss_pct >= max_extreme_event_loss_pct`; `breach_reasons` deterministisch sortierte Codes (`HALT_THRESHOLD`, `SINGLE_CONTRACT_EXCEEDS_CAP`, `REQUESTED_EXCEEDS_ALLOWED`, `LOAD_AT_OR_ABOVE_CAP`).
- `stress_result_to_dict(result) -> dict` (JSON-sicher, gerundet on output).
- `stress_exit_code(result: StressResult) -> int` → `20` bei `breach`, sonst `0`.
- CLI: `python -m vol_pipeline.stress_sizing --config <yaml> [--drawdown-pct X] [--loss-per-contract X] [--requested-contracts N] [--json-out <path>]`; Exit `0/1/20`.

### 4.4 `orchestrator_dry_run.py`

- `@dataclass DryRunResult`: `exit_code: int`, `target_dir: Path | None`, `steps: list[dict]`, `manifest: dict | None`, `errors: list[str]`.
- `snapshot_core_files(core_root: Path) -> dict[str, str]`: für `["rl_trader/env.py","rl_trader/train_rl.py","rl_trader/eval_rl.py"]` jeweils SHA-256. Fehlende Datei wird als `"MISSING:<sha256-empty>"` bzw. Wert `None`? Festgelegt: `{"rl_trader/env.py": "<sha256>" | "MISSING"}`; Vergleich rein pre/post, vorhandene Fremdänderung egal.
- `compare_core_snapshots(pre: dict[str, str], post: dict[str, str]) -> list[str]`: deterministische Liste geänderter/verschwundener/neu erschienener Pfade; leer = ok.
- `detect_single_ticker_bias(summary_df: pd.DataFrame) -> bool`: Input benötigt Spalte `ticker` und `net_pnl_usd`; fehlt `ticker` → `False`; `net_pnl_usd` numerisch (NaN-Werte ignoriert, `sum(min_count=1)` je Ticker; Ticker ohne gültige Werte zählen nicht); `True` gdw. Gesamtsumme > 0 und **genau ein** Ticker eine positive Summe (`> 0`) hat (alle anderen `<= 0`); mehrere positive Ticker oder keiner → `False`.
- `run_dry_run(config_path: Path, data_root: Path, out_dir: Path, *, config: dict | None = None, schema_path: Path | None = None, scenario_summary: Path | None = None, run_pytest: bool = False, smoke_fixture_dir: Path | None = None, pytest_runner: Callable[[], int] | None = None) -> DryRunResult`: injizierbare Hooks erleichtern Tests (`pytest_runner` statt Subprocess im Test; `snapshot_core_files` per Monkeypatch für Drift-Test). Es wird **nie** automatisch pytest gestartet; nur `--run-pytest`.
- Overwrite-/Schutzprüfung: `out_dir` existiert bereits (Datei oder Verzeichnis) → sofort Exit `12`; `out_dir` auf geschütztem Pfad (4.1) → Exit `12`; CLI kennt kein `--allow-overwrite`/`--allow-run-overwrite` (unbekannte Flags → argparse Exit 2). Kein Schreiben vor bestandenen Preflights; Schreibzugriffe nur unter `out_dir` (Bei `--smoke`/Replay werden temporäre Hilfsdaten im Speicher oder in `tempfile` gehalten; `artifacts/cache` nur bei explizitem SEC/AV-Cache).
- **6 Schritte** (jeder Schritt protokolliert `{step: n, name, status, exit_code}`):
  1. **Config & Schutz:** `load_config_checked` mit Schema/Contract (Exit 1), Pfad-/Overwrite-/Protection-Guard (Exit 12), Core-Snapshot **pre** (in Speicher; vorhandene Fremdänderung wird nur als `core_pre_dirty_note` im Meta/Report dokumentiert, löst nicht aus).
  2. **Inventur & Kausalität:** `run_inventory` gegen `data_root` inkl. 27/27, `5Min`, 18 `feat_*`, Manifest (Exit 10/11); Lesen ausschließlich read-only.
  3. **Stresstest & Circuit Breaker:** `compute_stress_sizing` mit Config-Werten (optional `--drawdown-pct`, `--loss-per-contract`); Exit 20 bei Breach.
  4. **Smoke-Replay + Bias/Regression:** deterministischer 1-Iterations-Smoke des eigenen Replays auf `tests/fixtures/smoke/` (tiny signals/news, feste Fixture-Dateien, keine echten Daten); optional `--scenario-summary` laden und per Contract prüfen (fehlende Spalten/Schema → Exit 30, 0 Zeilen → 30): `detect_single_ticker_bias(summary)` → bei `True` Exit `50`. Ohne `--scenario-summary`: Bias auf Smoke-Summary berechnen und nur als `single_ticker_bias: true` im Report/Meta kennzeichnen (kein Exit 50). `--run-pytest`: `pytest_runner`/`python -m pytest -q` im Standalone-Root; Rückgabewert ≠ 0 → Exit `30`. Default: kein pytest.
  5. **Hybrid-Replay & Reporting (Staging):** Demo-Signale (oder `--signals <csv>` optional) + Smoke/News (bzw. `--news <csv>`) durch `news_ab_replay` + `reporting.write_artifacts` in ein temporäres Staging-Verzeichnis unterhalb eines temporären Elternordners; `merge_asof(backward, max_lookback_minutes=240)`, Kohorten/Deltas, Summary/Meta/Report/Manifest/PNG. Schreibfehler außerhalb erlaubter Pfade → Abbruch ohne Zielanlage.
  6. **Core-Post-Hash & Finalisierung:** Core-Snapshot **post**; `compare_core_snapshots(pre, post)` nicht leer → Exit `40` (Staging wird verworfen, Zielverzeichnis bleibt unangetastet). Sonst `out_dir` atomar anlegen/verschieben (falls inzwischen existent → Exit 12); Manifest inkl. finalem `exit_status=0`; Rückgabe Exit `0`.
- CLI: `python -m vol_pipeline.orchestrator_dry_run --config <yaml> --data-root <dir> --out-dir <dir> [--scenario-summary <csv>] [--run-pytest] [--drawdown-pct X] [--loss-per-contract X] [--signals <csv>] [--news <csv>] [--json]`; Exit laut Tabelle; `--json` gibt kompaktes Ergebnis-JSON ohne Secrets/absolute Pfade aus.

### 4.5 `sec_edgar_events.py`

- `DEFAULT_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"`; `DEFAULT_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"`.
- `resolve_sec_user_agent(config: dict | None = None, env: Mapping[str,str] | None = None) -> str`: Reihenfolge ENV `SEC_EDGAR_USER_AGENT` → `SEC_USER_AGENT` → `config["news"]["sec_user_agent"]`; leer/fehlend → `ValueError`/Exit 1; nie Secrets.
- `parse_company_tickers(payload: dict) -> dict[str,str]`: mappt Ticker (uppercase) → 10-stellige CIK (`str(cik_str).zfill(10)`), deterministisch sortiert.
- `parse_submissions(payload: dict, ticker: str) -> list[dict]`: liest `filings.recent` (`form`, `items`, `acceptanceDateTime`); filtert `form == "8-K"` und Item-Liste enthält exakt `2.02` (Split an `,`, trim, `"2.02" in items`, nicht Substring `12.02`); `acceptanceDateTime` ISO mit `Z` → UTC; Ergebniszeilen `{timestamp, ticker, direction: 0, sentiment: "", event_type: "earnings_8k", confidence: 1.0, headline: "8-K Item 2.02"}` sortiert `(timestamp, ticker)`, dedupliziert `(ticker,timestamp)`.
- `fetch_json_cached(url: str, cache_path: Path, *, user_agent: str, min_interval_seconds: float = 0.2, getter: Callable[[str, dict[str,str]], bytes] | None = None, sleeper: Callable[[float], None] | None = None, clock: Callable[[], float] | None = None) -> dict`: injizierbarer `getter` (Default `urllib.request.urlopen`), Header `{"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"}`; Cache-Hit wenn Datei existiert und JSON parsebar (kein Netz); Cache-Schreiben atomar (tmp + replace) nur unter `cache_dir`; Rate-Pacing ≥ `min_interval_seconds` je Prozess (modulweiter Zeitstempel, injizierbar); HTTP-/Netzfehler → typisierter Fehler mit Exit `21`? Für SEC definiert Plan: Netzfehler/Datei-Fehler → `SecError` mit Exit 10/11 bzw. ohne Netz in Tests; keine echten Aufrufe. Kein Cache-Schreiben außerhalb `news.sec_cache_dir`.
- `build_events_dataframe(events: list[dict]) -> pd.DataFrame` mit Spalten `timestamp, ticker, direction, sentiment, event_type, confidence, headline` in dieser Reihenfolge; `timestamp` als ISO-8601-UTC-String `YYYY-MM-DDTHH:MM:SSZ`, `direction=int(0)`, `confidence=float(1.0)`, `sentiment=""`, `event_type="earnings_8k"`, `headline="8-K Item 2.02"`.
- `write_news_csv(df: pd.DataFrame, path: Path) -> None` deterministisch (3.5), Zeilen sortiert `(timestamp, ticker)`.
- `run_sec_import(config: dict, tickers: list[str], out_csv: Path, *, data_root: Path, getter=None, cache_root: Path | None = None, sleeper=None, clock=None) -> int`: Ticker→CIK-Mapping über Cache, je Ticker Submissions-Abruf (Fixtures/Mocks in Tests), Events filtern, CSV schreiben; Exit `0` OK, `1` Config/User-Agent fehlt, `10` unbekannter Ticker/fehlendes Payload/Spalten, `21` Netz-/HTTP-Fehler? (SEC-Fehler als `10`, AV `21`; festgelegt: SEC-Transport → `10`, AV → `21`).
- CLI: `python -m vol_pipeline.sec_edgar_events --config <yaml> --tickers AAPL,MSFT --out <csv> --data-root <dir> [--cache-dir <dir>] [--fixture-dir <dir>]` (Tests nutzen `getter`-Injection oder `--fixture-dir`, nie echtes Netz).

### 4.6 `av_news_fetcher.py`

- `class AVUnavailableError(Exception)` mit Attribut `exit_code = 21`, `public_message` (secret-frei).
- `resolve_alphavantage_key(env: Mapping[str,str] | None = None, colab_getter: Callable[[str], str] | None = None) -> str | None`: Reihenfolge `ALPHA_VANTAGE_API_KEY` → `ALPHAVANTAGE_API_KEY` → `google.colab.userdata.get("ALPHA_VANTAGE_API_KEY")` (Import/Fehler abgefangen); leere Werte überspringen; Rückgabe `None` wenn nichts; niemals loggen.
- `sanitize_secret(text: str, secret: str | None) -> str`: ersetzt Secret-Vorkommen und `apikey=[^&\s]+` durch `apikey=***`; wird auf jede Fehlermeldung/Logzeile/Exception angewandt.
- `assert_single_ticker(ticker: str) -> str`: trim/uppercase; leer, Komma, Semikolon oder Leerzeichen in Tickerliste → `ValueError` (kein Bulk-Batching, je Call genau ein Ticker).
- `build_news_sentiment_url(ticker: str, api_key: str, *, time_from: str | None = None, time_to: str | None = None, limit: int = 50) -> str` (nur intern, URL wird nie geloggt/gespeichert).
- `fetch_news_sentiment(ticker: str, api_key: str, *, http_get: Callable[[str], bytes] | None = None, sleeper=None, clock=None, max_requests_per_minute: int = 60, max_requests_per_day: int = 25) -> pd.DataFrame`: genau ein Ticker; Rate-Pacing 1 s zwischen Calls und Tageszähler (max 25) → Überschreitung `AVUnavailableError(21)`; Antwort-JSON: wenn Schlüssel `Error Message`, `Information`, `Note` oder Text Premium/Rate-Limit/„premium endpoint“ enthält → `AVUnavailableError(21)` mit generischer Meldung („Alpha Vantage Premium/Rate-Limit oder nicht verfügbar (Exit 21)“), Secret bereinigt; `feed` normalisieren: `time_published` `%Y%m%dT%H%M%S` → UTC `Z`, Zeilen je Ticker-Eintrag (`ticker_sentiment` mit `ticker == angefragter Ticker`) → Spalten `timestamp, ticker, direction, sentiment, event_type, confidence, headline`; `direction` Mapping `{Bullish:1, Somewhat-Bullish:1, Neutral:0, Somewhat-Bearish:-1, Bearish:-1}` sonst 0; `sentiment = clip(ticker_sentiment_score, -1, 1)`, `confidence = clip(ticker_relevance_score, 0, 1)`, `event_type="alphavantage_news"`, `headline` getrimmt; deterministisch sortiert `(timestamp, ticker)`.
- `write_av_news_csv(df, path)` deterministisch; Ausgabevalidierung durch `news_validator` im Aufrufer.
- `run_av_fetch(config, tickers, out_csv, *, env=None, colab_getter=None, http_get=None, sleeper=None, clock=None) -> int`: Key fehlt → Exit `1`; Premium-/Rate-Limit-/Netzfehler → Exit `21`; Tickerliste mit >1 Ticker wird intern sequenziell je einzelnem Call abgefragt (kein Query-Batching), jeder Call mit Einzel-Ticker-URL; Erfolg `0`. Tests rufen **nie** echtes Netz (`http_get` gemockt; Default-`http_get` wirft in Tests durch Monkeypatch).
- CLI: `python -m vol_pipeline.av_news_fetcher --config <yaml> --ticker AAPL --out <csv> [--tickers AAPL,MSFT]`; Ausgaben/Fehler secret-frei; Exit `0/1/21`.

### 4.7 `news_validator.py`

- `@dataclass ValidationReport`: `exit_code: int`, `errors: list[str]`, `row_count: int`, `duplicate_count: int`, `dropped_duplicates: int`, `news_frame: pd.DataFrame | None`, `summary: dict`.
- `validate_news_csv(path: Path, *, signals_path: Path | None = None, last_signal_ts: pd.Timestamp | None = None, allow_duplicates: bool = False) -> ValidationReport`:
  - Datei fehlt / nicht lesbar / Pflichtspalte aus `timestamp,ticker,direction` fehlt → `10` (CSV-Header leer/nur Whitespace → `11`, Datei existiert aber leer/0 Bytes → `11`).
  - 0 Datenzeilen → `11`.
  - `timestamp`: muss nach Parse eine explizite Zeitzone tragen (`Z` oder Offset; naive Strings ablehnen, kein `--allow-naive-utc`); Fehler → `11`; Normalisierung auf UTC (`pd.Timestamp` tz=UTC, ISO-Ausgabe mit `Z`).
  - `direction`: pro Zeile strikt ganzzahlig in `{-1,0,1}`; akzeptiert nur String `-1`/`0`/`1` oder int-Typ ohne Nachkommastellen; `0.5`, `"0.5"`, `"1.0"`, `True`, leer → `11` (kein `astype(int)`-Truncaten).
  - `sentiment` (falls vorhanden): numerisch in `[-1,1]`, leer erlaubt (NaN), sonst `11`; `confidence` (falls vorhanden): numerisch in `[0,1]`, leer erlaubt, sonst `11`; `ticker`: nicht leer, uppercase normalisiert; `event_type/headline/source`: Strings; `available_at` (falls vorhanden): explizite TZ, parsebar, sonst `11`.
  - Duplikate `(ticker, timestamp)` (UTC-normalisiert): ohne `--allow-duplicates` → `12`; mit `--allow-duplicates`: deterministisch erste Zeile in Dateireihenfolge behalten, Rest verwerfen, `dropped_duplicates` zählen, Exit `0` (sofern sonst ok).
  - Lookahead: falls `available_at` vorhanden und `available_at > timestamp` → `13` (alle Verletzungen melden, Exit 13); `--allow-duplicates` ändert das nicht.
  - 0 kausale Treffer: falls `signals_path` oder `last_signal_ts` übergeben: wenn `min(news.timestamp) > max(signal.timestamp)` (News beginnt zeitlich nach dem letzten Signal) → `13`; leere Signale → `11`.
  - Exit-Präzedenz: `10` (Datei/Spalten) → `11` (leer/Werte) → `12` (Duplikate) → `13` (Lookahead/0-Treffer); sammelt Meldungen sortiert.
- `load_latest_signals`/`load_signals_timestamps(signals_path: Path) -> pd.Series` nur intern für 0-Treffer-Prüfung (liest `timestamp`, validiert parsebar mit TZ; Fehler → `11`).
- `validate_news_frame(df: pd.DataFrame, *, source_label: str | None = None) -> ValidationReport` (gleiche Wertregeln für In-Memory-Frames aus SEC/AV; Duplikate → 12).
- `source_from_row(row) -> str`: explizite `source`-Spalte, sonst `event_type == "earnings_8k"` → `sec_earnings`, `event_type == "alphavantage_news"` → `alphavantage_news`, sonst `manual_csv`.
- CLI: `python -m vol_pipeline.news_validator --news <csv> [--signals <csv>] [--last-signal-ts <iso>] [--allow-duplicates] [--json]`; Exit `0/10/11/12/13`; **kein** `--allow-naive-utc`.

### 4.8 `news_ab_replay.py`

**Signals-Vertrag:** Pflichtspalten `timestamp, ticker, signal` (Reihenfolge egal, Ausgabe normalisiert); `timestamp` explizite TZ (`Z`/Offset) → UTC; `ticker` nicht leer uppercase; `signal` ganzzahlig in `{-1,0,1}`; `signal == 0` wird gefiltert (Filterstatistik `rows_before`, `rows_after`, `filtered_zero`, `filtered_confidence` vor/nach). Duplikate `(ticker,timestamp)` → Exit `12`; ungültige Werte/naive Zeit → `11`; fehlende Datei/Spalten → `10`. Optional: `confidence, split, win, fwd_return_pct, label_max_move_atr, gross_pnl_usd, fees_usd, net_pnl_usd, is_ko, holding_bars` plus unbekannte Zusatzspalten (z. B. `signal_origin`), die unverändert erhalten bleiben. `confidence`-Schwelle (`--min-confidence X`) filtert nur, wenn Spalte vorhanden; Filterstatistik vorher/nachher ausweisen; fehlt Spalte, wird mit Exit `1`/Hinweis abgelehnt? Festgelegt: `--min-confidence` ohne `confidence`-Spalte → Exit `1` (klarer Argumentfehler), keine stille Ignoranz. Fehlende Metrik-Spalten bleiben `NaN`/leer, nie raten (`win` wird nicht aus `net_pnl_usd` abgeleitet; `split` fehlt → `"all"`? Festgelegt: fehlende `split`-Spalte wird als `"all"` behandelt und im Report vermerkt; vorhandene leere `split`-Werte → `"all"`).

APIs:

- `load_signals(path: Path, *, min_confidence: float | None = None) -> tuple[pd.DataFrame, dict]`: validiert, filtert `signal == 0` und optional `confidence >= threshold` (NaN confidence wird bei gesetzter Schwelle verworfen), sortiert stabil `(timestamp, ticker)`; Rückgabe `(signals_df, filter_stats)`; Exits über `ReplayError(exit_code, message)`.
- `session_proxy_direction(timestamps: pd.Series, signals: pd.Series, *, timezone: str = "America/New_York", weekdays: tuple[int,...] = (0,1,2,3,4), session_start: str = "09:30", session_end: str = "16:00") -> pd.Series`: Eingabe UTC-Timestamps (tz-aware); `tz_convert(ZoneInfo(timezone))`; `weekday()` in `weekdays` (Mo=0…Fr=4) und lokale Uhrzeit `session_start <= t.time() < session_end` (09:30 inklusiv, 16:00 exklusiv); innerhalb Session `context_direction = signal`, sonst `0`. DST via `zoneinfo.ZoneInfo`; Sommer-/Winterzeit wird korrekt über lokale Wanduhr geprüft (z. B. 13:30Z im Juli = 09:30 EDT → Session; 14:30Z im Januar = 09:30 EST → Session; 13:30Z im Januar = 08:30 EST → außerhalb).
- `enrich_signals(signals_df: pd.DataFrame, news_df: pd.DataFrame | None, *, max_lookback_minutes: int = 240, direction: str = "backward", source_priority: tuple[str,...] = ("manual_csv","sec_earnings","alphavantage_news")) -> pd.DataFrame`: pro Ticker `pd.merge_asof(signals.sort_values("timestamp"), news.sort_values("timestamp"), on="timestamp", by="ticker", direction="backward", tolerance=pd.Timedelta(minutes=max_lookback_minutes), allow_exact_matches=True)`; nur echte News-Zeilen mit `available_at` unberücksichtigt für Matching? (Validator garantiert `available_at <= timestamp`; Matching nutzt `timestamp` als Informationszeitpunkt, zusätzlich wird `available_at <= signal.timestamp` erzwungen, falls Spalte vorhanden: effektives News-Zeitfeld = `max(timestamp, available_at)`; da validiert `available_at <= timestamp`, bleibt Match-Zeitfeld `timestamp`). Trefferbegrenzung inklusiv: Differenz `<= 240 min` zählt, `> 240 min` kein Treffer. Priorität: mehrere News-Quellen werden vorher pro `(ticker,timestamp)` nach `source_priority` dedupliziert (erste Priorität gewinnt; deterministischer Tie-break Quellname); **echte News haben Vorrang** vor Proxy, auch wenn News-`direction == 0` (Treffer wird als News gewertet, nicht als Proxy); nur wenn kein News-Treffer im 240-min-Fenster: `context_direction = session_proxy_direction(...)`, `context_source = "session_proxy"`; bei News: `context_direction = news.direction`, `context_source = source_from_row` (`manual_csv`, `sec_earnings`, `alphavantage_news`). Ausgabe enthält zusätzlich `context_direction`, `context_source` (boolesche/string-Spalten), `news_timestamp` (NaT wenn kein Treffer); kein `bfill`, kein `ffill`, keine globale Statistik, die Zukunft nutzt.
- `cohort_label(signal: pd.Series, context_direction: pd.Series) -> str`: `in_context_aligned` wenn `context_direction == signal` und `context_direction != 0`; sonst `out_of_or_against_context` (d. h. `context_direction == 0` oder entgegengesetzt). Kohorten-Namen aus Contract; Baseline `raw_additive_signal` wird in `build_summary` separat erzeugt.
- `build_summary(enriched: pd.DataFrame, *, config: dict, by_ticker: bool = False) -> pd.DataFrame`: erzeugt Zeilen je `(split, cohort, context_source[, ticker])`:
  - `raw_additive_signal`: alle Signale (Baseline, `context_source="all"`, `context_direction=NaN` intern), unabhängig vom News-/Proxy-Kontext.
  - Kontextzeilen: je `context_source` (`manual_csv`, `sec_earnings`, `alphavantage_news`, `session_proxy`) und Kohorte `in_context_aligned`/`out_of_or_against_context`, getrennt nach `split` (fehlend → `"all"`), optional je Ticker bei `--by-ticker`.
  - **Metriken** (Spaltenreihenfolge fix, nur vorhandene Quellspalten aggregieren, fehlende/alle-NaN → `NaN`, kein Ersatz durch 0): `signal_count` (int), `coverage_pct` (Baseline `100.0`, Kontextgruppe: Anteil Zeilen mit nicht-null `context_direction` / `signal_count` * 100), `win_rate` (`mean(win) * 100` über nicht-null `win`, nicht aus PnL abgeleitet), `avg_fwd_return_pct` (mean `fwd_return_pct`), `avg_label_max_move_atr` (mean `label_max_move_atr`), `median_holding_bars` (median `holding_bars`), `gross_pnl_usd` (Summe, `min_count=1`), `fees_usd` (Summe, `min_count=1`), `slippage_usd` (Summe falls Spalte vorhanden, sonst `NaN`; Spalte in Summary immer enthalten), `net_pnl_usd` (Summe, `min_count=1`), `fee_to_gross_ratio` (`sum(fees_usd)/sum(gross_pnl_usd)` wenn `sum(gross_pnl_usd) > 0`, sonst `NaN`), `max_dd_pct` (aus kumuliertem `net_pnl_usd` sortiert nach `timestamp` je Gruppe: `min(equity - running_max) / portfolio_value_usd * 100` mit `equity = cumsum(net_pnl_usd)` und Start `portfolio_value_usd` aus `config["stress"]["portfolio_value_usd"]`; alle `net_pnl_usd` NaN → `NaN`), `ko_count` (`sum(is_ko)` falls Spalte vorhanden und bool/0/1, sonst `NaN`), `ko_rate` (`mean(is_ko) * 100`, sonst `NaN`).
  - **NaN-Politik:** Aggregationen `skipna=True`, aber ohne künstliche 0; Gruppen mit keiner gültigen Metrik bleiben `NaN`; `signal_count` immer int aus Zeilenzahl; fehlende Metrikspalten erzeugen NaN-Spalte; `win_rate`/`ko_rate` in Prozent 0–100, `coverage_pct` 0–100, `max_dd_pct` ≥ 0 (Prozent), `fee_to_gross_ratio` dimensionslos (NaN wenn Bruttogewinn ≤ 0).
  - **Deltas:** `net_pnl_delta_vs_raw = net_pnl_usd - net_pnl_usd(raw_additive_signal derselben split-Gruppe [und desselben Tickers bei --by-ticker, context_source="all"])`; analog `win_rate_delta_vs_raw`, `ko_rate_delta_vs_raw`; Delta-Operation NaN-propagierend (wenn eine Seite NaN → NaN); auf Baseline-Zeile selbst `0.0` bei gültiger Metrik, sonst NaN. Vergleich nur innerhalb derselben `split`-Gruppe.
  - **Sortierung:** `split` lexikografisch, danach `cohort` in fester Reihenfolge `["raw_additive_signal","in_context_aligned","out_of_or_against_context"]`, danach `context_source` in fester Reihenfolge `["all","manual_csv","sec_earnings","alphavantage_news","session_proxy"]`, danach `ticker` lexikografisch; feste Spaltenreihenfolge: Gruppenschlüssel (`split`, `cohort`, `context_source`, optional `ticker`) + Metriken + Deltas.
- `replay(signals_path: Path, news_path: Path | None, *, config: dict, min_confidence: float | None = None, by_ticker: bool = False, allow_duplicates: bool = False) -> tuple[pd.DataFrame, dict]`: orchestriert Validator/Signals/Proxy/Enrichment/Summary; Rückgabe `(summary_df, metadata)` inkl. Source-Mix (Zähler je `context_source`), Filterstatistik, Zeilenzahlen; Exits als `ReplayError` (10/11/12/13/1). Ohne `news_path`: nur Proxy (source_mix `session_proxy`).
- `write_summary_csv(summary_df: pd.DataFrame, path: Path) -> None`: deterministisch 3.5.
- CLI: `python -m vol_pipeline.news_ab_replay --signals <csv> --news <csv|-> --config <yaml> --summary-out <csv> [--by-ticker] [--min-confidence X] [--allow-duplicates]`; Exit `0/1/10/11/12/13`.

### 4.9 `demo_signals.py`

- `generate_demo_signals(raw_csv: Path, *, ticker: str, timeframe: str, fast: int = 10, slow: int = 30, out_csv: Path | None = None) -> pd.DataFrame`: liest Roh-CSV read-only (`t`, `c`/`o`/`h`/`l`, Pflicht `t,c`; fehlende Spalte `10`, ungültig `11`); `t` naiv UTC → ISO `...Z`; sortiert nach `t`; berechnet `SMA_fast = rolling(fast, min_periods=fast).mean()` und `SMA_slow` backward-only; `signal=1` bei Crossing `fast_prev <= slow_prev und fast > slow`, `-1` bei `fast_prev >= slow_prev und fast < slow`; emittiert nur Crossing-Zeilen mit Spalten `timestamp,ticker,signal,signal_origin` wobei `signal_origin="demo_sma_cross"` (zusätzliche, offen dokumentierte Markierung; kein Handelsedge-Versprechen); `fast >= slow` oder `<= 0` → `ValueError`/Exit 1; deterministisch sortiert. `out_csv` schreibt deterministisch 3.5. Keine Schreibzugriffe auf `raw_csv`/`raw_data`.
- CLI: `python -m vol_pipeline.demo_signals --raw-csv <csv> --ticker AAPL --timeframe 5Min --out <csv> [--fast 10 --slow 30]`; druckt Banner `DEMO SMA-CROSS SIGNALS — kein Handelsedge` auf stdout; Exit `0/1/10/11`.

### 4.10 `reporting.py`

- `write_reports(summary_df: pd.DataFrame, *, out_dir: Path, meta: dict) -> dict`: erwartet existierendes/anzulegendes nicht geschütztes Zielverzeichnis (Aufrufer prüft Overwrite-Guard; `out_dir` muss leer/nicht existieren → sonst `ReportingError(12)`), schreibt genau:
  1. `scenario_summary.csv` — Spalten laut Contract, sortiert, deterministisch 3.5.
  2. `scenario_meta.json` — Pflichtschlüssel `tool_version`, `config_hash`, `input_hashes` (sortiert, relative Pfade, 64-hex), `counts` (`raw_files`, `ml4t_files`, `signals`, `news_events`, `summary_rows`), `source_mix`, `exit_status`, `single_ticker_bias`, `signal_origin`, `core_files` + `core_pre_dirty_note`, `nan_policy`, `cohorts`, `context_sources`; keine Zeit/absoluten Pfade/Secrets; deterministisch 3.5.
  3. `scenario_report.md` — feste Abschnitte (`# Scenario Report`, `## Meta`, `## Source Mix`, `## Summary`, `## Bias/Findings`, `## Determinismus/NaN-Politik`), Summary-Tabelle sortiert/gerundet, `n/a` für NaN, deterministic 3.5.
  4. `scenario_manifest.json` — Hashes/Bytes von summary/meta/report/png (Namen sortiert), `config_hash`, `input_hashes`, `tool_version`, `manifest_version`; kein Selbst-Hash, keine Zeit.
  5. `scenario_comparison.png` — Balkendiagramm `net_pnl_usd` je `(cohort, context_source)` (NaN als 0-Lücke nicht verschleiert: Hinweis/Label), Agg-Backend, 300 DPI, `figsize=(12,6)`, `bbox_inches` fest, ohne Zeit-/Pfad-Metadaten.
  Rückgabe `dict` mit Artefaktnamen → `{"sha256":..., "bytes":...}` (PNG-Hash informativ; Determinismus-Garantie nur für Textartefakte).
- `build_meta(...) -> dict` als reine Funktion, `render_report_markdown(summary_df, meta, contract) -> str` (testbar ohne Dateisystem, deterministisch).
- CLI: `python -m vol_pipeline.reporting --summary <csv> --meta-json <json> --out-dir <dir> [--contract <json>]`; Exit `0/1/10/11/12` (Ziel existiert → 12).

## 5. Fixtures und Teststrategie

### 5.1 Fixture-Konventionen (vorab festzulegen, gemeinsam genutzt)

- **Kein Zugriff auf echte Bestandsdaten in Unit-Tests.** Alle Unit-/Exit-Tests nutzen synthetische Mini-Dateien in `tmp_path` oder statische Mini-Fixtures unter `tests/fixtures/`.
- **Synthetischer 27/27-Baum:** Helper-Funktion in `test_config_and_dry_run.py` erzeugt unter `tmp_path/data_root`:
  `raw_data/<T>/<T>_<TF>_tool.csv` (Spalten `t,o,h,l`, wenige Zeilen, `t` naiv, aufsteigend) und
  `runs/eval_3ways/_data/ml4t_tol2/<T>_<TF>_tool_prepared.csv` (Spalten `t,meta_t,meta_ticker,meta_timeframe` + 18 `feat_*` + `label_turn,label_max_move_atr`, keine NaNs, `meta_t==t`) für 9 Ticker × 3 Zeitframes; dazu `rl_trader/{env.py,train_rl.py,eval_rl.py}` mit Dummy-Inhalt (für Core-Snapshot) und ggf. `prepared_data/`-Trap.
- **Smoke-Fixtures `tests/fixtures/smoke/`:** `raw/AAPL_5Min_tool.csv` (kleine Kursreihe mit mindestens einem SMA-Cross), `signals.csv` (mehrere Ticker/Zeitpunkte/Splits, teils fehlende Metrik-Spalten), `news.csv` (explizite TZ, gemischte Quellen/Typen), `scenario_summary_single_ticker.csv` (nur AAPL positives `net_pnl_usd`), `scenario_summary_multi_ticker.csv` (AAPL + MSFT positiv). Dry-Run-Step 4/5 referenziert diese Dateien relativ zu `vol_pipeline_standalone/tests/fixtures/smoke/` (Fallback: eingebettete identische Mini-Frames, falls Verzeichnis fehlt? Festgelegt: Pfadauflösung über `Path(__file__).resolve().parents[2] / "tests/fixtures/smoke"`; Test prüft Existenz).
- **SEC-Fixtures `tests/fixtures/sec/`:** `company_tickers.json` (AAPL CIK 320193, MSFT 789019), `submissions_CIK0000320193.json` mit `form: "8-K"`, `items: "2.02"` und `acceptanceDateTime: "2026-07-30T20:30:28Z"`, plus Negativfälle (`10-Q`, `8-K` Item `2.05`, `items: "12.02"`).
- **AV-Fixtures `tests/fixtures/av/`:** `premium_information.json` (`{"Information":"Thank you for using Alpha Vantage! ... premium endpoint ..."}`), `premium_note.json` (`{"Note":"... API call frequency ..."}`), `error_message.json` (`{"Error Message":"Invalid API call ..."}`), `ok_news_sentiment.json` (kleine `feed`-Liste mit `time_published`, `title`, `ticker_sentiment`), `rate_limit.json`.
- **News-Fixtures `tests/fixtures/news/`:** `valid_news.csv` mit expliziten `Z`/Offset-Zeitstempeln und gültigen `direction`-Werten.

### 5.2 Zuordnung Testdateien ↔ Testfälle T36.01–T36.12

**`tests/test_config_and_dry_run.py`**

- **T36.01 (Config → Exit 1):** `test_config_valid_exit0`, `test_config_missing_required_exit1`, `test_config_invalid_yaml_exit1`, `test_config_prepared_data_trap_schema_exit1` (Pfad `runs/.../prepared_data/...`), `test_config_prepared_data_path_segment_exit1`, `test_config_overwrite_true_exit1`, `test_config_wrong_expected_counts_exit1`, `test_config_feature_count_not_18_exit1`, `test_config_missing_feature_column_exit1`, `test_config_max_extreme_loss_gt_1_exit1`, `test_config_caution_max_dd_pct_rejected`, `test_config_abort_criteria_empty_exit1`, `test_config_abort_criteria_value_mismatch_exit1`, `test_config_cli_exit_codes_0_1`, `test_scenario_contract_required_keys`.
- **T36.02 (Inventur → Exit 10/11):** `test_inventory_27_27_ok_manifest`, `test_inventory_26_files_exit10`, `test_inventory_28_files_exit10`, `test_inventory_missing_5min_exit10`, `test_inventory_missing_raw_column_exit10`, `test_inventory_missing_feature_column_exit10`, `test_inventory_prepared_data_dir_exit10` (falls direkt aufgerufen), `test_inventory_nat_exit11`, `test_inventory_duplicate_raw_timestamp_exit11`, `test_inventory_nonascending_timestamp_exit11`, `test_inventory_nan_feature_exit11`, `test_inventory_meta_t_mismatch_exit11`, `test_inventory_empty_file_exit11`, `test_inventory_manifest_sorted_relative_deterministic_no_abs_no_time`, `test_inventory_read_only_input_hashes_unchanged`, `test_inventory_cli_exit_0_10_11`.
- **T36.03 (Stress → Exit 20):** `test_stress_normal_below_5`, `test_stress_caution_linear`, `test_stress_caution_boundaries` (5.0 → 1.0, 8.5 → 0.5, 9.0 → 3/7, 12.0 → Halt), `test_stress_halt_at_12`, `test_stress_floor_contracts`, `test_stress_strict_cap_exact_equality_reduces`, `test_stress_single_contract_exceeds_cap_exit20`, `test_stress_requested_exceeds_allowed_exit20`, `test_stress_halt_exit20`, `test_stress_input_validation_exit1`, `test_stress_cli_exit_0_20`.
- **T36.04 (Overwrite/Protected → Exit 12):** `test_dry_run_existing_out_dir_exit12`, `test_dry_run_no_allow_overwrite_cli_flag` (argparse Exit 2 / Flag existiert nicht), `test_dry_run_protected_paths_exit12` (parametrisiert `rl_trader/runs`, `rl_trader/reports`, `runs`, `raw_data`, `prepared_data`, `production_models`, `ml4t_source_dir`, absolute/`..`-Traversal), `test_dry_run_does_not_write_on_early_error`.
- **T36.05 (Core-Hash → Exit 40):** `test_core_snapshot_deterministic_sorted`, `test_core_compare_same_ok`, `test_core_drift_during_run_exit40` (Monkeypatch `snapshot_core_files` liefert pre/post unterschiedlich oder mutiert Temp-Core zwischen Step 5 und 6), `test_existing_modified_env_does_not_abort` (Core-Fixture mit fremd geändertem `env.py`, pre == post → Exit 0, Note im Meta/Report), `test_core_missing_file_compare_deterministic`.
- **T36.06 (Smoke/Bias → Exit 50/30):** `test_detect_single_ticker_bias_true`, `test_detect_single_ticker_bias_false_multiple_tickers`, `test_detect_single_ticker_bias_false_zero_or_negative`, `test_detect_single_ticker_bias_false_without_ticker_column`, `test_dry_run_scenario_summary_bias_exit50`, `test_dry_run_scenario_summary_multi_ticker_exit0`, `test_dry_run_without_scenario_summary_annotates_bias_not_exit50`, `test_dry_run_default_does_not_invoke_pytest`, `test_dry_run_run_pytest_failure_exit30` (injizierter `pytest_runner` → 1), `test_dry_run_run_pytest_success_exit0` (Runner → 0), `test_dry_run_happy_path_exit0_all_artifacts` (synthetischer 27/27-Baum), `test_dry_run_inventory_missing_exit10`, `test_dry_run_inventory_invalid_exit11`, `test_dry_run_config_invalid_exit1`, `test_dry_run_stress_breach_exit20`, `test_dry_run_two_runs_byte_identical_text_artifacts` (T36.11-Anteil), `test_real_data_root_readonly_optional` (nur wenn `/content/prepareTraining/raw_data` + `runs/eval_3ways/_data/ml4t_tol2` existieren; Exit 0, Hash-Snapshot von Core/raw/ml4t vor/nach unverändert, bestehende `M rl_trader/env.py` löst nicht aus).

**`tests/test_news_validator_and_replay.py`**

- **T36.07 (Validator → 0/10/11/12/13):** `test_validator_valid_exit0`, `test_validator_missing_file_exit10`, `test_validator_missing_required_column_exit10` (parametrisiert `timestamp`,`ticker`,`direction`), `test_validator_empty_file_exit11`, `test_validator_header_only_exit11`, `test_validator_invalid_direction_float_exit11` (`0.5`,`1.0`,`"0.5"`), `test_validator_direction_out_of_range_exit11` (`2`), `test_validator_naive_timestamp_exit11`, `test_validator_naive_wrapper_not_supported` (CLI ohne `--allow-naive-utc`), `test_validator_sentiment_range_exit11`, `test_validator_confidence_range_exit11`, `test_validator_duplicate_ticker_timestamp_exit12`, `test_validator_allow_duplicates_ok`, `test_validator_available_at_after_timestamp_exit13`, `test_validator_news_after_last_signal_exit13` (`--signals`/`--last-signal-ts`), `test_validator_no_match_ok_if_overlap_exists`, `test_validator_cli_exit_codes_0_10_11_12_13`.
- **T36.08 (SEC/AV → Exit 21, Key-Fallback, Secret-Hygiene):** `test_resolve_alphavantage_key_env_priority`, `test_resolve_alphavantage_key_colab_fallback` (gemocktes `google.colab.userdata`), `test_resolve_alphavantage_key_none`, `test_av_premium_information_exit21`, `test_av_premium_note_rate_limit_exit21`, `test_av_error_message_exit21`, `test_av_missing_key_exit1`, `test_av_single_ticker_only_rejects_comma_or_batch`, `test_av_no_bulk_batching_each_call_single_ticker` (gemockter `http_get` prüft URL/Tickeranzahl), `test_av_secret_never_in_logs_errors_csv` (`caplog`/`capsys` + Fehlertext + Ausgabe-CSV), `test_av_sanitize_secret_removes_apikey`, `test_av_network_error_exit21_mocked`, `test_av_no_real_network_guard` (Monkeypatch verbietet `urlopen`, Tests bestehen), `test_sec_parse_company_tickers_cik_zfill`, `test_sec_parse_submissions_filters_8k_202`, `test_sec_events_csv_contract_and_sorted_utc` (`timestamp,ticker,direction,sentiment,event_type,confidence,headline`; `direction=0`, `event_type=earnings_8k`, `confidence=1.0`, `acceptanceDateTime` UTC), `test_sec_user_agent_from_env_or_config`, `test_sec_cache_read_write_only_in_cache_dir`, `test_sec_rate_pacing_injected_sleeper`, `test_sec_import_no_real_network_mocked`.
- **T36.09 (Replay → Kohorten/Source/Deltas/NaN):** `test_signals_filter_signal_zero_stats`, `test_signals_min_confidence_filters_and_stats`, `test_signals_invalid_direction_exit11`, `test_signals_duplicate_exit12`, `test_signals_missing_columns_exit10`, `test_missing_metric_columns_stay_nan_no_win_derivation`, `test_merge_asof_backward_240_boundary` (240 min Match, 241 min kein Match, exakte gleiche Zeit Match, vorwärts nie), `test_news_takes_precedence_over_proxy`, `test_news_direction_zero_still_counts_as_news_source`, `test_proxy_session_weekday_in_window`, `test_proxy_session_outside_window_zero`, `test_proxy_session_dst_summer_winter` (`zoneinfo`), `test_proxy_weekend_zero`, `test_cohorts_separated_by_source_and_split`, `test_by_ticker_breakdown`, `test_deltas_vs_raw_same_split_only`, `test_metrics_values_and_fee_to_gross_ratio`, `test_optional_columns_only_existing_and_slippage_contract`, `test_summary_deterministic_sorting_and_columns`, `test_replay_cli_exits_0_1_10_11_12_13`.
- **T36.11 (Reporting/Determinismus-Teil):** `test_reporting_two_runs_byte_identical_summary_meta_report_manifest`, `test_reporting_no_wall_clock_or_absolute_paths_or_secrets`, `test_reporting_summary_csv_float_format_and_nan_empty`, `test_reporting_meta_required_keys_hashes_and_source_mix`, `test_reporting_manifest_hashes_match_files_sorted`, `test_reporting_png_exists_valid_signature_dpi_300_size`, `test_reporting_markdown_sections_and_n_a`, `test_reporting_target_exists_exit12`, `test_reporting_secret_scrub_guard`, `test_reporting_cli_exit_codes`, `test_demo_signals_deterministic_sma_cross`, `test_demo_signals_demo_marker_and_readonly_raw`, `test_demo_signals_invalid_inputs_exit1_10_11`.

**`tests/test_causality_and_isolation.py`**

- **T36.10 (Kausalität/Zukunftsinvarianz):** `test_future_manipulation_does_not_change_past_enrichment` (Signale bis Cutoff t0 mit manipulierten/zukünftigen News-/Signaleinträgen > t0 vs. unverändert: `context_direction`, `context_source`, Kohorte für alle Zeilen ≤ t0 identisch), `test_future_manipulation_does_not_change_prefix_summary` (Replay nur auf Prefix ≤ t0 vs. Voll-Lauf, Metriken der Prefix-Gruppen für ≤ t0-Zeilen identisch; Gruppenaggregate über volle Zukunft werden nicht verglichen), `test_no_bfill_or_fillna_across_time` (Quellcode/AST/Verhalten: kein `bfill`, `backfill`, `ffill` im Replay; Lücken bleiben 0/Proxy/NaN), `test_merge_direction_only_backward` (kein Forward-Match bei zukünftiger News), `test_lookahead_quality_available_at_violation_rejected_exit13` (Validator im Replay-Pfad), `test_signals_unsorted_input_sorted_no_lookahead`, `test_demo_signals_future_row_change_does_not_change_past_signals`.
- **T36.12 (Isolation/Importe/Schreibgrenzen):** `test_ast_no_forbidden_alt_imports` (scannt alle `.py` unter `vol_pipeline_standalone/src` und `tests`: verbotene Roots `rl_trader`, `prepareTraining`, `run_eval_3ways`, `production_common`, `predict_production`, alte Run-/Feature-Module, `tools`), `test_ast_only_allowed_third_party_imports` (Whitelist stdlib + `pandas,numpy,yaml,jsonschema,matplotlib,pytest`; `PIL` nicht im Produktivcode), `test_ast_no_dynamic_import_or_sys_path_manipulation` (kein `__import__`, kein `importlib.import_module`, kein `sys.path.insert/append`), `test_no_writes_outside_out_dir_and_cache` (Snapshot aller Dateien/Hashes unter synthetischem `data_root` und CWD vor/nach Dry-Run; nur `out_dir` neu; fremde Bestandsdateien unverändert), `test_protected_path_guard_unit`, `test_pyproject_pythonpath_and_dependencies` (`pythonpath=["src"]`, nur erlaubte Pakete), `test_no_git_diff_head_usage_in_core_guard` (kein `git diff`/`subprocess git` im Core-Guard; nur SHA-256).

## 6. Arbeitspakete, Reihenfolge und Parallelisierung

Jedes Paket folgt strikt TDD: **Test schreiben → rot laufen lassen → Minimum implementieren → grün → Refactor** (danach fokussierte Tests + direkt betroffene Nachbartests). Prioritäten: AP1/P0/P1 **hoch**, AP2 **hoch**, AP3 **hoch**, AP4 **hoch**; Reihenfolge folgt Abhängigkeiten.

### Paket 0 — Skeleton & Schnittstellen-Freeze (Coder A, ~klein)

- Dateien: `pyproject.toml`, `src/vol_pipeline/__init__.py` (`__version__ = "0.1.0"`), leere Verzeichnisse/Fixtures-Gerüst, `config/orchestrator_config.yaml`, `config/orchestrator_config.schema.json`, `config/scenario_contract.json`.
- Tests zuerst: `test_config_valid_exit0`, `test_scenario_contract_required_keys`, `test_pyproject_pythonpath_and_dependencies` (in `test_config_and_dry_run.py`/`test_causality_and_isolation.py`).
- Ergebnis: gemeinsame Contracts stehen; danach können Coder B (AP3) und Coder A (AP2) parallel starten. **Ohne Paket 0 keine parallele Beauftragung.**

### Paket 1 — AP1 Config-Guard & Isolation (Coder A, hoch)

- Dateien: `config_guard.py`, `tests/test_config_and_dry_run.py` (T36.01-Teil), `tests/test_causality_and_isolation.py` (T36.12-Teil), `README.md` (Skeleton mit Exit-Code-Tabelle/Datenverträgen).
- Test-first: alle T36.01- und T36.12-AST/Konfig-Tests rot, dann `config_guard` minimal, dann semantische Checks/Refactor. Enthält `contains_prepared_data`, `is_protected_path`, Config-Hash, Contract-Loader.
- Überschneidung/Konflikt: `config/*`, `config_guard.py`, beide Testdateien, `README.md` nur Coder A. `tests/test_news_validator_and_replay.py` bleibt für Coder B reserviert.

### Paket 2 — AP2 Dateninventur, Stress, Dry-Run-Orchestrator (Coder A, hoch)

- Dateien: `data_inventory.py`, `stress_sizing.py`, `orchestrator_dry_run.py`, `tests/test_config_and_dry_run.py` (T36.02–T36.06, T36.11-Dry-Run-Teil), `tests/fixtures/smoke/**`.
- Reihenfolge: 2a `stress_sizing` T36.03 (reine Tests zuerst) → 2b `data_inventory` T36.02 (27/27-Generator, Manifest) → 2c `orchestrator_dry_run` T36.04/05/06 + Exit-Matrix 0/1/10/11/12/20/30/40/50 + Happy Path + 6 Schritte. Kein Default-`pytest`, `pytest_runner` injizierbar.
- Tests, die auf AP3-Module angewiesen sind (News-Validator/Replay im Dry-Run Step 5): Dry-Run Step 5 nutzt zunächst Smoke-Fixtures und ruft die Modulschnittstellen `news_ab_replay.replay`/`reporting.write_reports`; falls AP3 parallel noch nicht fertig, implementiert Coder A den Dry-Run gegen die in diesem Plan definierten Signaturen und integriert erst nach AP3-Abschluss vollständig grün (Integrationspaket 4). Kein gleichzeitiges Editieren von AP3-Dateien.

### Paket 3 — AP3 SEC-EDGAR, Alpha-Vantage, News-Validator (Coder B, hoch, **parallel zu Paket 2**)

- Startbedingung: Paket 0 abgeschlossen (pyproject + Config/Contract vorhanden); arbeitet in getrennten Dateien; kein Edit an `config/**`, `config_guard.py`, `pyproject.toml`, `README.md`, `test_config_and_dry_run.py`, `test_causality_and_isolation.py`.
- Dateien: `sec_edgar_events.py`, `av_news_fetcher.py`, `news_validator.py`, `tests/test_news_validator_and_replay.py` (nur AP3-Abschnitte T36.07/T36.08), `tests/fixtures/sec/**`, `tests/fixtures/av/**`, `tests/fixtures/news/**`.
- Reihenfolge: 3a `news_validator` T36.07 (alle Exits 0/10/11/12/13, strenge Regeln) → 3b `av_news_fetcher` T36.08 (Key-Fallback, Single-Ticker, Exit 21 gemockt, Secret-Hygiene) → 3c `sec_edgar_events` (CIK-Mapping, 8-K-Item-2.02, CSV-Vertrag, Cache/UA/Pacing, Mock/Fixture).
- Keine echten Netzaufrufe; `http_get`/`getter` injizierbar; Tests monkeypatchen `urllib` zusätzlich als Guard.

### Paket 4 — AP4 Hybrid-A/B-Replay, Demo-Signale, Reporting, Determinismus (ein Coder, hoch, **nach AP2 und AP3**)

- Empfehlung: Coder B (besitzt bereits `test_news_validator_and_replay.py` und AP3-Module); alternativ Coder A nach vollständigem AP2/AP3-Abschluss. Nur **ein** Coder gleichzeitig, da `test_news_validator_and_replay.py` und `test_causality_and_isolation.py` erweitert werden.
- Dateien: `news_ab_replay.py`, `demo_signals.py`, `reporting.py`, `tests/test_news_validator_and_replay.py` (T36.09/T36.11), `tests/test_causality_and_isolation.py` (T36.10-Ergänzung), `tests/fixtures/smoke/*` ggf. konsistent nutzen (Änderungen nur nach Absprache; A ist dann fertig).
- Reihenfolge: 4a `demo_signals` (T36.11-Teil) → 4b `news_ab_replay` T36.09 (Signals-Vertrag, Proxy/DST, `merge_asof` 240, Source-Priorität, Kohorten, Deltas, NaN-Politik) → 4c `reporting` T36.11 (Summary/Meta/Report/Manifest/PNG 300 DPI, Byte-Determinismus) → 4d `orchestrator_dry_run`-Integration (Step 4/5 an echte Module, Exit-Matrix end-to-end, `--scenario-summary`, Single-Ticker-Bias, optionaler Real-Data-Probelauf) → 4e Kausalitäts-/Isolationstests T36.10/T36.12 vollständig, Refactor.

### Paket 5 — README & Abschlussprüfung (Coder A oder nach Absprache, hoch)

- Datei: `README.md` (nur ein Schreiber; Coder A, nachdem AP4 abgeschlossen ist): Aufrufbeispiele, Exit-Codes 0/1/10/11/12/13/20/21/30/40/50, Datenverträge (Raw/ML4T/News/Signals/Summary), Proxy-Definition inkl. DST, Quellenstatus (SEC frei/UA-Pflicht, Alpha Vantage Premium/optional), Determinismus-/NaN-Politik, Abgrenzung A37–A40/AP5, keine Secrets.
- Abschlusskommandos (5.3/7); Prüfung `git status`/`git diff` auf 0 Änderungen an Bestandsdaten/Core.

### Parallelitätsmatrix & Dateikollisionen

| Phase | Coder A | Coder B | Kollisionsfrei? |
|---|---|---|---|
| 0–1 | Paket 0 + AP1 | wartet (liest Plan) | ja (einziger Schreiber) |
| 2 | AP2 (`data_inventory`, `stress_sizing`, `orchestrator_dry_run`, `test_config_and_dry_run`, `fixtures/smoke`) | AP3 (`sec_edgar`, `av_fetcher`, `news_validator`, `test_news_validator_and_replay`, `fixtures/sec|av|news`) | **ja**, disjunkte Dateien; gemeinsame `config/**`/`pyproject`/`__init__`/`README`/`test_causality_and_isolation` sind eingefroren und werden von B nicht angefasst. Fokussierte Tests getrennt ausführen (`pytest -q tests/test_config_and_dry_run.py` bzw. `tests/test_news_validator_and_replay.py`), voller Lauf nach beiden. |
| 4 | — (oder wartet) | AP4 (`news_ab_replay`, `demo_signals`, `reporting`, beide Testdateien) | ja (nur ein Schreiber; AP2/AP3 abgeschlossen) |
| 5 | README + Abschluss | — | ja |

**Konfliktregel:** Aufgaben mit gemeinsamen Dateien werden nie parallel vergeben. Falls AP2 und AP3 parallel laufen, gilt für `tests/fixtures/` die Unterordner-Ownership (`smoke` = A; `sec/av/news` = B) und für `tests/*.py` die Datei-Ownership; `config/**`, `pyproject.toml`, `src/vol_pipeline/__init__.py` sind ab Paket 0 eingefroren (Änderungen nur durch A mit Ansage). Der Dry-Run-Integrationslauf (Step 5 mit echten News-/Replay-Modulen) ist Bestandteil von Paket 4 und wird nicht parallel zu AP3 getestet.

## 7. Konkrete Prüf- und Akzeptanzkommandos

Voraussetzung: `cd /content/prepareTraining/vol_pipeline_standalone` (kein venv, vorhandene Pakete). Kein Test startet echtes Netz; kein Test schreibt außerhalb `tmp_path`/genehmigter `artifacts`-Zielordner.

```bash
cd /content/prepareTraining/vol_pipeline_standalone

# Fokussierte TDD-Läufe je Phase / Paket
python -m pytest -q tests/test_config_and_dry_run.py
python -m pytest -q tests/test_news_validator_and_replay.py
python -m pytest -q tests/test_causality_and_isolation.py

# Gesamtlauf (Akzeptanz-Gate)
python -m pytest -q

# Einzelne Exit-/Kernkommandos (CLI-Beispiele, ohne Netz)
python -m vol_pipeline.config_guard --config config/orchestrator_config.yaml
python -m vol_pipeline.news_validator --news tests/fixtures/news/valid_news.csv
python -m vol_pipeline.orchestrator_dry_run --config config/orchestrator_config.yaml --data-root /content/prepareTraining --out-dir artifacts/runs/a36-probe --json

# Deterministischer Wiederholungslauf in leeres Zielverzeichnis (zweiter Lauf -> byte-identische Textartefakte)
# (Test test_dry_run_two_runs_byte_identical_text_and_reporting_two_runs_byte_identical_* prüft SHA-256)

# Schutz-/Isolationsprüfung Bestand
git -C /content/prepareTraining status --short -- rl_trader/env.py rl_trader/train_rl.py rl_trader/eval_rl.py raw_data prepared_data runs production_models rl_trader/reports
```

Akzeptanzkriterien (Definition of Done) aus der Aufgabe sind vollständig abgedeckt: grüner Gesamtlauf inkl. AST-/Isolationstest und Kausalitäts-/Zukunftsinvarianztest; Exit-Code-Tests `0,1,10,11,12,20,30,40,50`, Validator `0,10,11,12,13`, AV-Exit `21` gemockt; zweiter Replay-/Dry-Run-Lauf byte-identisch (`scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, Manifest-Hashes) und PNG mit 300 DPI; Inventur 27 Raw/27 ML4T inkl. `5Min` und 18 `feat_*`, `prepared_data`-Trap fail-closed; read-only Probelauf gegen `--data-root /content/prepareTraining` Exit 0 und keinerlei Änderungen an Bestands-Core/-Daten (inkl. unverändertem `M rl_trader/env.py`); keine Secrets in Code/Logs/Reports/Artefakten und kein echter Alpha-Vantage-Aufruf; README vollständig.

## 8. Annahmen / bewusst getroffene Detailfestlegungen (keine offenen Rückfragen)

1. `scenario_meta.json`/`scenario_manifest.json` enthalten **keine** Zeitstempel; `tool_version` kommt aus `__init__.py`; PNG wird nicht byte-verglichen.
2. `coverage_pct` der Baseline `raw_additive_signal` = `100.0`; Kontextgruppen = Anteil Zeilen mit gesetztem `context_direction` / `signal_count` * 100.
3. Grenze `max_lookback_minutes=240`: Differenz `<= 240 min` inklusiv, `> 240 min` ausgeschlossen; `merge_asof` nur `direction="backward"`, `by="ticker"`.
4. `session_proxy`: Mo–Fr, `09:30 <= lokale NY-Uhrzeit < 16:00`, DST via `zoneinfo.ZoneInfo("America/New_York")`; Wochenende/außerhalb → `context_direction=0`, Quelle bleibt `session_proxy`.
5. News-Treffer mit `direction=0` (SEC-8-K-Earnings) gilt als echter News-Treffer und verdrängt Proxy.
6. Fehlende `split`-Spalte/-Werte werden als `"all"` geführt; fehlende Metriken bleiben `NaN` (nie 0, nie aus PnL abgeleitet).
7. Stress: strikte `< Cap`-Korrektur nach `floor`, `Halt` → `allowed_contracts=0` und Breach; `requested_contracts > allowed_contracts` oder 1 Kontrakt ≥ Cap → Breach.
8. `direction`/`timestamp`-Prüfungen sind streng (kein Truncaten, keine naive News-Zeit, kein `--allow-naive-utc`); `--allow-duplicates` ist die einzige Duplikat-Ausnahme (erste Zeile gewinnt, deterministisch gezählt).
9. SEC-Fehler im Transport/Fixture → Exit `10` (Datenquelle nicht verfügbar), Alpha-Vantage-Premium/Rate-Limit/Netz → Exit `21`; fehlender AV-Key → Exit `1`.
10. Dry-Run schreibt bei Fehlern in Steps 1–4/6 kein Zielverzeichnis; `out_dir` wird erst nach Core-Post-Check atomar publiziert. `--run-pytest` ist nie Default.
