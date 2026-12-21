---
type: Task
title: 'A38: IV-Event-Study & Regeldefinition (Pre-Earnings IV-Ramp, Post-Earnings IV-Crush)'
description: 'Event-Study zur Smolinski-These auf dem Datenfundament aus A37: Quantifizierung von IV-/Proxy-Verhalten T-14 bis T+5 um Earnings je Ticker/Quartal/Regime, Expected-Move-/Gap-Kalibrierung und verbindliche Regeldefinition für S1 Pre-Earnings IV-Ramp (Long Vol) und S2 Post-Earnings IV-Crush (Short Premium). Keine Parametersuche auf Test/OOT; Proxy klar von echter IV getrennt.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Die beobachtbaren Volatilitätsmuster der These systematisch messen und daraus **vorab festgelegte, testbare Regeln** für zwei getrennte Strategien ableiten. Kein Live-/Backtest-Ergebnis ohne A37-Datenlage; wenn historische IV fehlt, wird die Event-Study transparent mit dem markierten Proxy durchgeführt und die IV-Hypothese als „nicht historisch prüfbar“ gekennzeichnet.

**Abhängigkeit:** setzt A37 voraus (Daten/Manifeste, Proxy-Modul, Free-Quellen-Gate); nutzt A36-Gates/Reporting. QuantLib wird hier nur verwendet, falls zur IV-Plausibilisierung aus Options-Snapshots nötig (`QuantLib==1.44.1`, nur in Thesis-Linie).

# Vorschlag: Strategien, Strukturen & Regeln (Default, vor Festlegung im Plan zu bestätigen)

## Strategie S1 — Pre-Earnings IV-Ramp (Long Vol)

- **Hypothese:** IV/vorwärtsgerichtete Volatilität steigt typischerweise ~2 Wochen vor Earnings; Ausstieg vor dem Event vermeidet den Crush.
- **Entry:** Fenster `T-14` bis `T-10` vor Earnings; DTE `21–45`; Long **Straddle** oder **Strangle** (Delta je Leg ca. `0.40–0.60` bzw. `0.30–0.40`) oder **Debit Vertical Spread** als definierte Risiko-Vergleichsvariante. Keine naked Shorts.
- **Exit:** spätestens `T-1`/`T-2` vor Earnings; **IV-Zeit-Stopp:** wenn nach `3–5` Handelstagen kein historisch üblicher IV-/Proxy-Anstieg einsetzt, Position sofort schließen (unabhängig vom P&L); zusätzlich **Underlying-Stopp** am Basiswert (technisches/ATR-Niveau), nicht reiner Options-P&L-Stopp.
- **Filter:** Entry nur bei definiertem IV-Rank-/Percentile-Fenster (z. B. IV-Rank `< 50` bzw. unterem Perzentil, in Config änderbar); Regime-Tag zwingend.

## Strategie S2 — Post-Earnings IV-Crush (Short Premium)

- **Hypothese:** Nach der Meldung fällt IV abrupt (IV Crush); Short-Premium-Strukturen profitieren bei definiertem Risiko und Kosten.
- **Entry:** erste handelbare Session nach Earnings-Release (nach Event/Börseneröffnung, kein Antizipieren vor der Meldung); DTE `7–30` (Variantenvergleich `7–14` vs. `21–30`); nur in passendem IV-Rank-/Regime-Fenster.
- **Erlaubte Strukturen:** **Credit Vertical Spread**, **Iron Condor** (definiertes Risiko) zuerst; **Short Straddle/Strangle** nur, wenn der Stresstest in A39 nachweisbar `< 1 %` Portfolioverlust bei Extrem-Move + IV-Schock einhält (ansonsten gesperrt). Keine ungedeckten Risiken ohne Stressnachweis.
- **Exit:** Gewinnziel `50–75 %` des Credits bzw. definiertes Ziel; **Underlying-Stopp** statt Options-P&L-Stopp; Zeit-Exit bei `DTE <= 5` oder vor nächstem Earnings; Thesis-Invalidierung/IV-Zeit-Stopp gemäß Config.
- **Kosten:** Gebühren pro Order/Leg, Slippage, Mid-vs-Fill explizit in jeder Kennzahl.

## Baseline S0

- Kein Trade/Cash sowie Buy-and-Hold des Basiswerts als Referenz; Vergleich nur auf identischen Splits/Tickern.

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** **A37 abgeschlossen** (Datenmanifeste, Proxy-Modul, Machbarkeitsurteil); nutzt außerdem A36-Gates/Reporting. **Eigene Session:** ja (`worker-a38`).
- **Nachfolger:** **A39** (Regel-Config S1/S2 + Event-Study-Erkenntnisse) und **A40** (Event-Study-Ergebnisse). 
- **Startbedingung:** `freigabe: true` für A38; A37-Ergebnis liegt vor (keine parallele Annahme von Datenquellen ohne A37-Gate).
- **Abschluss-Gate:** deterministische Event-Study + validierte `thesis_rules.yaml` (S0/S1/S2, pre-registriert). Erst danach A39/A40 starten (A40 zusätzlich erst nach A39).

# Arbeitspakete

1. **Event-Study-Engine:** Earnings-Event-Zeitachse `T-14 … T+5`, Kennzahlen Pre-Event-IV-Ramp (absolute/relative Änderung, Steigung, Tragequote), Post-Event-Crush (Drop in %, Halbwertszeit), Expected-Move vs. realisierter Move, Earnings-Gap; je Ticker, Quartal und Regime (`low/high vol`, `risk-on/off`).
2. **Datenmodus-Trennung:** Spalten `iv_source` (`dolt_options_eod`, `alpaca_indicative`, `market_iv_snapshot`, `proxy_not_iv`, `theoretical_model`) und `evidence_level`; niemals Proxy als IV ausgeben; Feasibility-Urteil aus A37 übernehmen. **Zeiträume:** primäre EOD-Options-/IV-Daten DoltHub `2021-01-01–2026-11-04`; Splits Explore `2021-01-01–2024-12-31`, Validierung `2025-01-01–2025-12-31`, Test `2026-01-01–2026-11-04`; Alpaca-Indicative-Intraday ab `2024-02-01` als Gegenprobe; Proxy nur als Vergleich/bei Lücken. Out-of-Ticker-Holdout `AAPL, AMZN`.
3. **Regel-Config:** `config/thesis_rules.yaml` + Schema für S1/S2/S0 mit allen Parametern, Entry-/Exit-Fenstern, Delta-/DTE-Regeln, Filtern, Kostenannahmen; Parameter in Explore festzurren, auf Validierung einfrieren, auf Test/OOT nicht mehr ändern (Pre-Registration-Hash im Manifest).
4. **Statistik-Basis:** Verteilungen (Median/Mittel/Perzentile), Stichprobenzählung je Zelle, Missing-/Coverage-Report; keine Signifikanzbehauptung ohne A40-Gate.
5. **Reporting:** `artifacts/thesis/event_study_summary.csv`, `event_study_report.md`, deterministische 300-DPI-Grafiken (z. B. IV-/Proxy-Kurven um Earnings, Crush-Verteilung).

# Akzeptanzkriterien (Definition of Done)

- `pytest -q` in `vol_pipeline_standalone/` grün inkl. Tests für Event-Zeitachse (T-14/T-1/T0/T+5), Proxy-Kennzeichnung, Regel-Config-Validierung, Pre-Registration-Hash und deterministische Reports.
- Event-Study läuft mit Fixtures vollständig offline; optionaler Lauf mit A37-Datencache ist reproduzierbar und manifestiert.
- S1/S2/S0-Regeln sind vollständig konfigurierbar und in `thesis_rules.yaml` dokumentiert; keine Parameterableitung aus Test/OOT.
- `event_study_report.md` weist je Kennzahl aus: Datenquelle (`market_iv` vs. `proxy_not_iv`), Coverage, Stichprobe, Split, Ticker-/Regime-Aufschlüsselung und klare Limitationen.
- Keine Änderungen an A36-Kernmodulen ohne grüne Regressionstests; keine Altcode-/Core-/Alt-Run-Änderungen.

# Betroffene Dateien

- `vol_pipeline_standalone/src/vol_pipeline/thesis_event_study.py`, `thesis_rules.py`, ggf. `pricing/iv_inversion.py` (nur falls QuantLib für IV-Plausibilisierung benötigt)
- `vol_pipeline_standalone/config/thesis_rules.yaml`, `thesis_rules.schema.json`
- `vol_pipeline_standalone/tests/test_thesis_event_study.py`, Fixtures
- `vol_pipeline_standalone/artifacts/thesis/event_study_*` (generiert)
- Dokumentation nach Umsetzung durch documenter

# Ergebnisse

## 2026-12-20 — Umsetzung, Review, Tests

- **Umsetzung (`coder`):**
  - `vol_pipeline_standalone/src/vol_pipeline/thesis_rules.py`: JSON-Schema-/Semantikprüfung der Regeln (`RulesError` Exit 1, redigierte Fehlertexte), Pre-Registration-Hash `pre_registration_hash` = SHA-256 über kanonisches JSON **ohne `metadata`** (Key-Reihenfolge/Kommentare/Metadata irrelevant), `assert_rules_frozen` für den gefrorenen Hash, `split_for_date`/`split_bounds`/`oot_tickers`, CLI (`rules_ok`, `pre_registration_hash`).
  - `vol_pipeline_standalone/src/vol_pipeline/thesis_event_study.py`: Event-Zeitachse T-14…T+5 auf Basis eines aus OHLCV abgeleiteten Handelskalenders (T0-Regel vor/nach Börsenschluss), Evidenz-/Quellen-Trennung (`market_iv`, `proxy_not_iv`, `theoretical_model`, `missing`), Regime-/Split-/Quartalszuordnung, Kennzahlen (`ramp_abs`, `ramp_rel`, `ramp_slope_per_day`, `ramp_positive_days_share`, `crush_pct`, `crush_drop_abs`, `crush_half_life_days`, `expected_move_pct`, `realized_move_pct`, `earnings_gap_pct`, `realized_vs_expected_ratio`, Coverage), Summary mit Leaf-/Rollup-Zellen und skipna-Statistik, deterministischer Report, 300-DPI-PNGs, Manifest mit Input-/Artefakt-SHA-256, Offline-Loader und Runner `run_event_study` sowie CLI `main` (Exit-Codes `0,1,10,11,12`).
  - `config/thesis_rules.yaml` + `config/thesis_rules.schema.json` (Draft 2020-12, `additionalProperties: false`): Splits (Explore 2021–2024, Validation 2025, Test 2026-01-01…2026-11-04), Universum, Event-Study-Parameter, S0/S1/S2-Regeln; Parameter aus Explore festgezurrt.
  - Fixtures `tests/fixtures/thesis/event_study_{earnings_events,ohlcv,market_iv,proxy,vix}.csv` (synthetischer Kalender), `tests/test_thesis_event_study.py` mit **42 Tests**.
- **Methodik/Grenzen:** Proxy strikt getrennt (`proxy_not_iv`, `assert_no_proxy_as_iv`; `iv_value` nur bei `market_iv`; Proxy-only-Lauf markiert die IV-Hypothese als „nicht historisch prüfbar mit freien Quellen“ und enthält kein `market_iv`); Test-/OOT-Zeilen werden nur gekennzeichnet und nie zur Parameterableitung verwendet; die Event-Study schreibt die Rules-Datei nicht, ein Lauf bricht bei Hash-Abweichung mit Exit 1 ab. Expected Move transparent als annualisierte IV bzw. Proxy / √252 ohne QuantLib; S0-Kosten bewusst `0.0` (Baseline ohne Transaktionskosten).
- **Tests/Review:** fokussierter Lauf `pytest tests/test_thesis_event_study.py tests/test_thesis_data_sources.py tests/test_config_and_dry_run.py -q` → **180 passed** (davon 42 A38); Review **PASS**; keine echten Netzaufrufe, keine Änderungen an A36-/A37-Dateien.
- **Review-Fix (`coder`):** Pflichtspalte `session` wird auch bei Direktübergabe `earnings=<DataFrame>` in `assign_event_offsets`, `build_event_timeline` und `run_event_study` erzwungen (`EventStudyError(11)`); neuer Test `test_direct_earnings_missing_session_column_rejected`.
- **Offene Punkte/Hinweise:** Keine realen `artifacts/thesis/event_study_*`-Artefakte erzeugt (gitignored); ein optionaler deterministischer Offline-Lauf gegen `artifacts/sources` (Proxy-only, Report weist IV-Grenze aus) steht als Folgeschritt aus. Fixture-Kalender ist synthetisch; echte Markt-IV-Auswertung benötigt A37-Daten. Abnahme durch die Projektleitung am 2026-12-21 per Chat („Abgenommen“).

## 2026-12-21 — Abnahme (Projektleitung)

- **Abnahme:** Die Projektleitung hat A38 am 2026-12-21 per Chat abgenommen („Abgenommen“).
- **Stand:** 180 passed (42 A38), Review PASS (Review-Fix `session`-Pflichtspalte), keine echten Netzaufrufe, keine Änderungen an A36-/A37-Dateien; Commit `7ff90cb`.
- **Folge:** Optionaler deterministischer Offline-Lauf gegen `artifacts/sources` bleibt Folgeschritt; A39/A40 bauen auf den Regeln auf.

# TDD-Plan (A38)

## 1. Scope, Dateigrenzen & Konflikte

- **Neu anlegen:** `vol_pipeline_standalone/src/vol_pipeline/thesis_rules.py`, `thesis_event_study.py`, `config/thesis_rules.yaml`, `config/thesis_rules.schema.json`, `tests/test_thesis_event_study.py`, neue Fixtures `tests/fixtures/thesis/event_study_*` und generierte Artefakte `artifacts/thesis/event_study_*`.
- **Nicht ändern:** A37-Dateien (`sources/realized_vol_proxy.py`, `sources/thesis_feasibility.py`, `sources/common.py`, `config/data_sources.yaml`, `tests/test_thesis_data_sources.py`, bestehende `tests/fixtures/thesis/*`, `artifacts/thesis/feasibility_report.md`) sowie A36-Kernmodule (`reporting.py`, `config_guard.py`, `sec_edgar_events.py`, `stress_sizing.py`, bestehende Tests). Diese nur lesend importieren (`config_guard.load_yaml/load_schema/canonical_config_json/compute_config_hash/assert_writable_target`, `common.*`).
- **Gemeinsames Verzeichnis `artifacts/thesis/`:** nur neue `event_study_*`-Dateien schreiben, bestehende Dateien nie löschen/überschreiben.
- **Kein QuantLib / keine neue Abhängigkeit:** Expected Move wird transparent aus annualisiertem IV/Proxy abgeleitet (Formel unten), Limitation im Report.
- **Konfliktmarkierung:** P1–P6 berühren nacheinander dieselben neuen Dateien → **nicht parallel** vergeben (`coder` sequentiell). Keine Überschneidung mit A36/A37; falls eine Änderung an `reporting.py`/`config_guard.py`/A37-Dateien nötig scheint, abbrechen und an PM melden.

## 2. Daten- & API-Verträge

### 2.1 `config/thesis_rules.yaml` (Schema `thesis_rules.schema.json`, Draft 2020-12, `additionalProperties: false`)

```yaml
schema_version: "1.0"
metadata:                       # NICHT Teil des Pre-Registration-Hash
  title: "..."
  pre_registered_at: "2026-12-20"
  parameter_origin: explore
pre_registration:
  tuning_split: explore
  evaluation_only_splits: [validation, test]
  oot_ticker_holdout: [AAPL, AMZN]
  parameters_frozen_before_validation: true
  hash_algorithm: sha256
  hash_scope: canonical_json_without_metadata
splits:                         # im Schema per const fixiert (== data_sources.yaml)
  explore:    {start: "2021-01-01", end: "2024-12-31"}
  validation: {start: "2025-01-01", end: "2025-12-31"}
  test:       {start: "2026-01-01", end: "2026-11-04"}
universe:
  earnings_tickers: [AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V]
  etf_reference_tickers: [SPY, QQQ]
event_study:
  window_pre: 14
  window_post: 5
  event_type: earnings_8k
  iv_sources_allowed: [dolt_options_eod, alpaca_indicative, market_iv_snapshot, proxy_not_iv, theoretical_model]
  iv_source_priority: [dolt_options_eod, alpaca_indicative, market_iv_snapshot, proxy_not_iv, theoretical_model]
  evidence_levels: [market_iv, proxy_not_iv, theoretical_model, missing]
  proxy_comparison_only: true
  regimes:
    vix_low_max: 20.0
    risk_off_vix_change_5d_pct: 0.10
  statistics:
    percentiles: [10, 25, 50, 75, 90]
strategies:
  S0: {name: Baseline, variants: [cash, buy_and_hold], enabled: true, costs: &costs}
  S1:
    name: Pre-Earnings IV-Ramp
    enabled: true
    structure: [straddle, strangle, debit_vertical_spread]
    entry_window: {start_offset: -14, end_offset: -10}
    exit_window: {earliest_offset: -2, latest_offset: -1}
    dte: {min: 21, max: 45}
    delta: {long_leg_min: 0.30, long_leg_max: 0.60, strangle_leg_min: 0.30, strangle_leg_max: 0.40}
    iv_rank_max: 50.0
    iv_time_stop: {after_trading_days_min: 3, after_trading_days_max: 5, min_ramp_pct: 0.0}
    underlying_stop: {enabled: true, method: atr, atr_window: 14, atr_multiple: 1.5}
    regime_filter: {required: true, allowed_regimes: [low_vol, high_vol]}
    costs: {commission_per_order_usd: 0.65, commission_per_leg_usd: 0.65, slippage_pct_of_mid: 0.01}
  S2:
    name: Post-Earnings IV-Crush
    enabled: true
    structure: [credit_vertical_spread, iron_condor, short_straddle, short_strangle]
    unrestricted_short_premium_requires_stress_gate: true
    entry: {session: first_tradable_after_event, offset: 0, no_anticipation: true}
    dte_variants: [{min: 7, max: 14}, {min: 21, max: 30}]
    profit_target_pct_of_credit: {min: 50, max: 75}
    exit: {dte_exit_max: 5, before_next_earnings: true}
    underlying_stop: {enabled: true, method: atr, atr_window: 14, atr_multiple: 1.5}
    regime_filter: {required: true, allowed_regimes: [low_vol, high_vol]}
    costs: {commission_per_order_usd: 0.65, commission_per_leg_usd: 0.65, slippage_pct_of_mid: 0.01}
```

Schema-Constraints u. a.: `tuning_split` `const: explore`; `evaluation_only_splits` `const: [validation, test]`; Split-Daten/`oot_ticker_holdout` `const`; `window_pre: 14`, `window_post: 5`; `proxy_comparison_only: const true`; Kosten ≥ 0; DTE/Delta/Offset-Bereiche plausibel (`min < max`, `start_offset < end_offset`, Entry vor Exit in S1); Enums für Strukturen/Regime; `additionalProperties: false` überall.

### 2.2 `thesis_rules.py` (Exit-Code 0/1, Fehlertexte redigiert)

- `DEFAULT_RULES_PATH`, `DEFAULT_SCHEMA_PATH` (auf `config/`).
- `class RulesError(Exception)` mit `exit_code` (Default 1).
- `@dataclass RulesValidationResult(ok, errors, config, pre_registration_hash, rules_file_sha256)`.
- `validate_rules(payload: dict, schema: dict, *, base_dir: Path | None = None) -> RulesValidationResult` — JSON-Schema-Prüfung + Semantik (tuning_split nur explore, evaluation_only enthält validation+test, S1-Entry vor Exit, Split-Überlappung/Reihenfolge).
- `validate_rules_file(path: Path | None = None, *, schema_path: Path | None = None) -> RulesValidationResult`.
- `load_rules_checked(path: Path | None = None, *, schema_path: Path | None = None) -> dict` (wirft `RulesError(1)` bei Fehlern).
- `pre_registration_hash(rules: dict) -> str` — `sha256(config_guard.canonical_config_json({k: v for k, v in rules.items() if k != "metadata"}))`, 64 Hex; Format/Kommentare/Key-Reihenfolge/Metadata irrelevant.
- `assert_rules_frozen(rules: dict, expected_hash: str) -> None` — wirft `RulesError(1)` bei Abweichung.
- `split_for_date(date: str, rules: dict) -> str` → `explore|validation|test|outside`.
- `split_bounds(rules: dict) -> dict[str, tuple[str, str]]`; `oot_tickers(rules: dict) -> tuple[str, ...]`.
- `main(argv)` — CLI `--rules --schema`: Ausgabe `rules_ok`, `pre_registration_hash`; Exit 0/1.

### 2.3 `thesis_event_study.py` (Konstanten, Spalten, Formeln)

- **Konstanten:** `DEFAULT_OUT_DIR = "artifacts/thesis"`, `EVENT_OFFSETS = tuple(range(-14, 6))`, `IV_SOURCES`, `EVIDENCE_LEVELS = ("market_iv","proxy_not_iv","theoretical_model","missing")`, `TIMELINE_COLUMNS`, `EVENTS_COLUMNS`, `SUMMARY_COLUMNS`, `ARTIFACTS = ("event_study_summary.csv","event_study_timeline.csv","event_study_events.csv","event_study_report.md","event_study_ramp_curves.png","event_study_crush_distribution.png")` (+ `event_study_manifest.json`).
- `class EventStudyError(Exception)` mit `exit_code` (1 Regeln/Datenmodus, 10 Quelle fehlt/IO, 11 Datenfehler, 12 geschützter Pfad).
- **Quellen-Mapping:** `normalize_iv_source(raw)` mapped `dolt_vol → dolt_options_eod`; `alpaca_indicative → alpaca_indicative`; `market_iv_snapshot → market_iv_snapshot`; `proxy_not_iv → proxy_not_iv`; `theoretical_model → theoretical_model`; Unbekanntes → `EventStudyError(1)`. `evidence_level_for_source`: Marktquellen → `market_iv`, Proxy → `proxy_not_iv`, Modell → `theoretical_model`.
- **Harte Trennung:** Timeline-Zeilen je Evidenz-Serie. `iv_value` ist **nur** bei `evidence_level == "market_iv"` befüllt; `proxy_value` nur bei `proxy_not_iv` (`iv_value` dann zwingend leer); `model_value` nur bei `theoretical_model`. `assert_no_proxy_as_iv(frame)` wirft `EventStudyError(1)`, wenn `iv_source == "proxy_not_iv"` und `iv_value` nicht leer oder `evidence_level == "market_iv"`.
- **T0-/Kalender-Regel:** Handelskalender = sortierte distinct Daten je Ticker aus OHLCV. `t0_date` = Event-Datum, wenn Session `pre_market`/`during_market` und Datum Handelstag; sonst nächster Handelstag strikt danach (`after_market`, `non_trading_day`, Nicht-Handelstag). Offsets `-14..+5` als Indexabstand im Kalender; fehlende Randtage → Zeile entfällt (Coverage sinkt sichtbar).
- **Regime:** `vol_regime` = `low_vol` wenn `vix_close(T-1) < vix_low_max`, sonst `high_vol`; `risk_regime` = `risk_off` wenn 5-Tages-VIX-Veränderung bei T-1 ≥ `risk_off_vix_change_5d_pct`, sonst `risk_on`; VIX fehlt → `unknown`. Kombiniert `regime = f"{vol_regime}/{risk_regime}"`. `quarter` = Kalenderquartal von `t0_date` (`YYYY-Qn`). `split` via `split_for_date(t0_date)`; `is_oot_ticker` aus Rules.
- **Kennzahlen (je Event × Evidenz-Serie; `series` = Wert der Serie an Offset):**
  - `ramp_abs = series(T-1) - series(T-14)`; `ramp_rel = ramp_abs / series(T-14)`; `ramp_slope_per_day` = OLS-Steigung über Offsets `-14..-1`; `ramp_positive_days_share` (Tragequote) = Anteil positiver Tagesdifferenzen in `-14..-1`.
  - `crush_drop_abs = series(T-1) - series(T0)`; `crush_pct = crush_drop_abs / series(T-1)`; `crush_half_life_days` = kleinstes `k ∈ 1..5` mit `series(T0+k) >= series(T-1) - 0.5*crush_drop_abs`, sonst NaN.
  - `earnings_gap_pct = open(T0)/close(T-1) - 1` (Fallback `close(T0)/close(T-1)-1`, wenn `open` fehlt); `realized_move_pct = abs(close(T0)/close(T-1) - 1)`; `expected_move_pct = series(T-1) / sqrt(252)`; `realized_vs_expected_ratio = realized_move_pct / expected_move_pct`.
  - `n_obs_pre`, `n_obs_post`, `coverage_pre_pct` (`n_obs_pre/14*100`), `coverage_post_pct` (`n_obs_post/6*100`); NaN wird übersprungen, nie durch 0 ersetzt.
  - Kausalität: Ramp nur aus Offsets ≤ -1, keine negativen Shifts/Zukunftswerte.

**Spalten (feste Reihenfolge):**

- `event_study_timeline.csv`:
  `event_id,ticker,event_timestamp,event_date,t0_date,quarter,split,is_oot_ticker,offset,trading_date,vol_regime,risk_regime,regime,iv_source,evidence_level,iv_value,proxy_value,model_value,underlying_open,underlying_close,gap_pct`
- `event_study_events.csv`:
  `event_id,ticker,event_timestamp,event_date,t0_date,quarter,split,is_oot_ticker,vol_regime,risk_regime,regime,iv_source,evidence_level,ramp_abs,ramp_rel,ramp_slope_per_day,ramp_positive_days_share,crush_pct,crush_drop_abs,crush_half_life_days,expected_move_pct,realized_move_pct,earnings_gap_pct,realized_vs_expected_ratio,n_obs_pre,n_obs_post,coverage_pre_pct,coverage_post_pct`
- `event_study_summary.csv`:
  `split,ticker,quarter,regime,iv_source,evidence_level,metric,event_window,n_events,n_obs,coverage_pct,mean,median,p10,p25,p75,p90,min,max,unit,notes`
  - Zellen: Leaf `(split,ticker,quarter,regime)` plus Rollups `(split,ticker,ALL,regime)`, `(split,ALL,ALL,regime)`, `(split,ALL,ALL,ALL)`; deterministische Sortierung nach fester Split-Reihenfolge, dann Ticker, Quarter, Regime, Evidence, Metric.
  - Metriken: `pre_earnings_ramp_abs`, `pre_earnings_ramp_rel`, `pre_earnings_ramp_slope_per_day`, `pre_earnings_ramp_positive_days_share`, `post_earnings_crush_pct`, `post_earnings_crush_drop_abs`, `post_earnings_crush_half_life_days`, `expected_move_pct`, `realized_move_pct`, `earnings_gap_pct`, `realized_vs_expected_ratio`; `event_window` fest je Metrik (z. B. `T-14..T-1`, `T-1..T0..T+5`, `T-1..T0`); `unit` ∈ `vol_points|ratio|vol_points_per_day|pct|trading_days`; `notes = "skipna_without_zero_imputation"`.
  - `n_events` = Events der Zelle, `n_obs` = gültige Beobachtungen, `coverage_pct = n_obs/n_events*100` (leere Zelle mit `n_events > 0`, `n_obs = 0` wird mit NaN-Statistiken ausgegeben); Perzentile `[10,25,50,75,90]` linear, `median = p50`.
  - Format wie A36-Reporting: UTF-8, LF, Float 6 Nachkommastellen, NaN leer (CSV) bzw. `n/a` (MD).
- `event_study_report.md` (feste Abschnittsreihenfolge, LF, kein Wall-Clock):
  `# Thesis Event-Study (A38)`, `## Meta` (`run_date`, Splits, Universum, OOT-Holdout, `rules_file_sha256`, `pre_registration_hash`, `hash_scope`, `tool_version`), `## Datenmodus & Feasibility` (Legende `iv_source`/`evidence_level`; A37-Urteilsform `prüfbar`/`nur Proxy`/`nicht historisch prüfbar mit freien Quellen`; bei fehlender Markt-IV explizit „IV-Hypothese nicht historisch prüfbar mit freien Quellen; proxy_not_iv ist keine IV“), `## Coverage & Stichprobe` (Events/Beobachtungen/fehlend je Split/Ticker/Quartal, Coverage), `## Summary je Kennzahl` (Tabelle mit Datenquelle, Coverage, n, Split, Ticker, Regime, Median/Mittel/Perzentile), `## Ticker-Aufschluesselung`, `## Regime-Aufschluesselung`, `## Quartal-Aufschluesselung`, `## Limitationen` (Community-EOD, Indicative-Feed, Proxy≠IV, kleine Stichprobe, keine Signifikanzbehauptung vor A40, keine Test/OOT-Ableitung), `## Determinismus & NaN-Politik`.
- `event_study_manifest.json`: `manifest_version`, `run_date`, `rules {path, file_sha256, pre_registration_hash, hash_scope}`, `parameters` (window, percentiles, regime thresholds), `input_hashes [{path, sha256, rows}]` (relative Pfade), `artifacts [{name, sha256, bytes}]` (ohne Manifest selbst), `tool_version`; sortierte Keys, keine absoluten Pfade, keine Secrets.
- **Grafiken:** `event_study_ramp_curves.png` (Median normalisierte IV-/Proxy-Kurve je Offset und `evidence_level`, klar getrennt beschriftet) und `event_study_crush_distribution.png` (Crush-Verteilung je `evidence_level`), Matplotlib `Agg`, `dpi=300`, `metadata={"Software": "vol_pipeline_standalone"}`, deterministische Sortierung/Farben.

**Funktionen:**

- `build_trading_calendar(ohlcv: pd.DataFrame) -> dict[str, list[str]]`
- `assign_event_offsets(events: pd.DataFrame, ohlcv: pd.DataFrame, *, pre: int = 14, post: int = 5) -> pd.DataFrame`
- `aggregate_market_iv(option_chain: pd.DataFrame, rules: dict) -> pd.DataFrame` (Spalten `date,ticker,iv_source,iv_value`: je `(date,ticker)` Median `vol` mit `0.35 <= abs(delta) <= 0.65`, sonst alle gültigen `vol`, nur `0 < vol <= 5`, `dolt_vol → dolt_options_eod`).
- `build_event_timeline(events, ohlcv, *, market_iv=None, proxy=None, vix=None, rules) -> pd.DataFrame`
- `compute_event_metrics(timeline: pd.DataFrame, rules: dict) -> pd.DataFrame`
- `summarize_event_study(event_metrics: pd.DataFrame, rules: dict) -> pd.DataFrame`
- `render_event_study_report(summary_df, event_metrics, meta: dict) -> str`
- `write_event_study_pngs(timeline, event_metrics, out_dir: Path) -> list[str]`
- `load_event_study_sources(sources_dir: Path) -> dict[str, pd.DataFrame]` — liest `sec_earnings/earnings_events.csv`, `yahoo/ohlcv.csv`, optional `dolt_options/option_chain.csv`, `realized_vol_proxy/realized_vol_proxy.csv`, `cboe_vix/vix.csv`; fehlende optionale Quellen → leere Frames/Proxy-only, fehlende Pflichtquellen (`earnings`, `ohlcv`) → `EventStudyError(10)`.
- `write_event_study_artifacts(...) -> dict` — schreibt deterministisch in bestehendes/neues `out_dir`, prüft `config_guard.assert_writable_target` (Fehler → `EventStudyError(12)`), löscht nichts, liefert `{artifacts, manifest, pre_registration_hash}`.
- `run_event_study(*, out_dir: Path, run_date: str, sources_dir: Path | None = None, rules_path: Path | None = None, expected_rules_hash: str | None = None, earnings=None, ohlcv=None, market_iv=None, proxy=None, vix=None, rules=None, core_root: Path | None = None) -> dict\{summary, events, timeline, report, manifest, artifacts, counts, pre_registration_hash\}`. Bei `expected_rules_hash`-Mismatch `EventStudyError(1)` ohne Artefakte.
- `main(argv)` — CLI `--out-dir --run-date --sources-dir --rules --expected-rules-hash --core-root`; Exit 0/1/10/11/12.

## 3. Neue Fixtures (nur `tests/fixtures/thesis/event_study_*`)

- `event_study_earnings_events.csv` (Spalten wie `sec_earnings`: `timestamp,ticker,direction,sentiment,event_type,confidence,headline,session`; AAPL 2024-02-01 after_market, MSFT 2024-02-15 after_market, AAPL 2024-05-02 after_market, ein pre_market-Event in 2025 für Validation-Split).
- `event_study_ohlcv.csv` (`timestamp,ticker,timeframe,adjusted,open,high,low,close,adj_close,volume,source`; ≥ 25 Handelstage je Event/Fenster, deterministisch, mit known gap/Tages-Move).
- `event_study_market_iv.csv` (`date,ticker,iv_source,iv_value`; `iv_source: dolt_vol` bzw. `dolt_options_eod`, handrechenbare Ramp/Crush-Werte).
- `event_study_proxy.csv` (Format `realized_vol_proxy`, `proxy_not_iv=true`, handrechenbare Werte).
- `event_study_vix.csv` (Format `vix.csv`; Werte um `vix_low_max` und mit 5-Tage-Änderung um `risk_off_vix_change_5d_pct`).

## 4. Testfälle (TDD: zuerst in `tests/test_thesis_event_study.py`)

**Paket P1 — Rules/Schema/Pre-Registration (`thesis_rules.py`):**
1. `test_rules_yaml_valid_and_schema_complete` — `validate_rules_file()` `ok=True`, `errors=[]`, S0/S1/S2 und alle Pflichtfelder vorhanden, `pre_registration_hash` 64-Hex.
2. `test_rules_schema_rejects_missing_unknown_and_invalid_values` — fehlendes S1-Entry-Window, unbekanntes Feld, negative Kosten, `dte.min >= dte.max`, falsches Split-Datum → `ok=False` mit feldbezogenen Fehlern.
3. `test_rules_splits_match_data_sources_and_oot_holdout` — Splits == Explore `2021-01-01..2024-12-31`, Validation `2025-01-01..2025-12-31`, Test `2026-01-01..2026-11-04`; Holdout == `AAPL, AMZN`; `tuning_split == explore`.
4. `test_rules_rejects_tuning_on_test_or_oot` — `tuning_split: test` bzw. `oot`, fehlende `evaluation_only_splits` → Validierungsfehler.
5. `test_pre_registration_hash_deterministic_canonical` — Key-Reihenfolge/Metadata-Änderung/YAML-Kommentare ändern Hash nicht; Hash == `sha256(canonical_json(rules ohne metadata))`.
6. `test_pre_registration_hash_changes_with_any_rule_parameter` — Änderung je S1-Offset, S2-DTE, Kosten, Regime-Schwelle, Split, OOT-Liste → anderer Hash.
7. `test_assert_rules_frozen_rejects_changed_hash` — passender Hash ok; abweichender Hash → `RulesError` mit `exit_code == 1`.
8. `test_split_for_date_boundaries` — `2020-12-31→outside`, `2021-01-01→explore`, `2024-12-31→explore`, `2025-01-01→validation`, `2025-12-31→validation`, `2026-01-01→test`, `2026-11-04→test`, `2026-11-05→outside`.
9. `test_rules_invalid_yaml_missing_schema_and_cli` — kaputtes YAML/fehlendes Schema → `RulesError`; CLI `main(["--rules", ...])` Exit 0/1 und Ausgabe `pre_registration_hash`.

**Paket P2 — Event-Zeitachse & Datenmodus-Trennung (`thesis_event_study.py`):**
10. `test_timeline_offsets_t_minus_14_to_t_plus_5` — Fixture-Event after_market 2024-02-01 → `t0_date=2024-02-02`; Offsets genau `-14..+5`; konkrete Daten für T-14, T-1, T0, T+5 korrekt; keine Wochenendtage/Duplikate.
11. `test_timeline_t0_session_rules` — pre_market/during_market am Handelstag → T0 gleicher Tag; after_market/non_trading_day/Wochenende → nächster Handelstag.
12. `test_timeline_incomplete_window_coverage` — fehlende T-14 bzw. T+5 im Kalender → nur vorhandene Offsets, Coverage korrekt, kein Crash.
13. `test_timeline_joins_market_iv_and_proxy_separately` — Markt-IV (`dolt_vol`→`dolt_options_eod`, `evidence_level=market_iv`, `iv_value` gesetzt, `proxy_value` leer) und Proxy (`proxy_not_iv`, `iv_value` leer, `proxy_value` gesetzt) erscheinen als getrennte Serien-Zeilen.
14. `test_proxy_never_classified_as_market_iv` — Proxy-only-Lauf: alle Zeilen `iv_source=proxy_not_iv`, `evidence_level=proxy_not_iv`, `iv_value` durchgehend NaN/leer; `assert_no_proxy_as_iv()` ok; manipuliertes Frame (Proxy + `iv_value`) → `EventStudyError(1)`.
15. `test_unknown_iv_source_rejected` — `iv_source="made_up"` → `EventStudyError(1)`; `dolt_vol` wird auf `dolt_options_eod` normalisiert.
16. `test_source_priority_selection` — bei mehreren Marktquellen am selben Tag gewinnt `iv_source_priority` deterministisch (`dolt_options_eod` vor `alpaca_indicative`).
17. `test_timeline_causal_no_future_leakage` — Mutation aller Daten nach T0 (bzw. nach jedem Offset) ändert Timeline-Werte und Ramp-Metriken davor nicht.
18. `test_quarter_split_regime_tags` — `quarter` aus `t0_date`, `split` korrekt, `is_oot_ticker` True für AAPL/AMZN, False für MSFT; `vol_regime` an Schwelle `vix_low_max`, `risk_regime` an 5-Tage-Schwelle, fehlende VIX → `unknown`.
19. `test_aggregate_market_iv_daily_delta_filter` — Option-Chain-Fixture: nur `0.35<=|delta|<=0.65`, ungültige `vol<=0`/`>5` ausgeschlossen, Median je `(date,ticker)`, `iv_source=dolt_options_eod`.

**Paket P3 — Kennzahlen:**
20. `test_pre_earnings_ramp_metrics_hand_computed` — lineare Rampe `0.20→0.30`: `ramp_abs=0.10`, `ramp_rel=0.50`, OLS-Slope, `ramp_positive_days_share=1.0`; fallende Serie → negativer Anteil, `ramp_rel` negativ.
21. `test_post_earnings_crush_metrics_hand_computed` — T-1 `0.40`, T0 `0.20` → `crush_pct=0.5`, `crush_drop_abs=0.20`; Erholung auf `0.31` bei T+2 → `crush_half_life_days=2`; ohne Erholung bis T+5 → NaN.
22. `test_expected_move_realized_move_gap` — close(T-1)=100, open(T0)=95, close(T0)=92 → `earnings_gap_pct=-0.05`, `realized_move_pct=0.08`, `expected_move_pct=series(T-1)/sqrt(252)`, Ratio; fehlendes `open` → Fallback auf `close`.
23. `test_metrics_computed_per_evidence_series` — beide Serien vorhanden → je Event zwei Metric-Zeilen mit getrenntem `evidence_level/iv_source`, keine Kreuz-Mischung; zu wenige Beobachtungen → NaN + korrektes `n_obs/coverage`.

**Paket P4 — Summary, Report, Grafiken, Manifest:**
24. `test_summary_statistics_coverage_and_rollups` — synthetische Events über 2 Ticker/2 Regime/2 Splits/2 Quartale: `mean/median/p10/p25/p75/p90/min/max/n_events/n_obs/coverage_pct` exakt; NaN übersprungen (nicht 0); Zelle mit `n_events>0,n_obs=0` vorhanden mit NaN-Statistiken; Leaf- und Rollup-Zeilen (`ALL`) vollständig und deterministisch sortiert; Spaltenreihenfolge == `SUMMARY_COLUMNS`.
25. `test_report_sections_disclosures_and_nan` — alle Pflichtabschnitte vorhanden; je Kennzahl Datenquelle (`market_iv` vs `proxy_not_iv`), Coverage, Stichprobe, Split, Ticker-/Regime-/Quartal-Aufschlüsselung, Limitationen; NaN als `n/a`; kein CRLF.
26. `test_report_marks_proxy_only_as_not_checkable` — Proxy-only: Text enthält `proxy_not_iv`, `nicht historisch prüfbar mit freien Quellen`, keine Kennzahl-Zeile mit `market_iv`; mit Markt-IV `markt_iv`/`prüfbar`-Urteil sichtbar.
27. `test_deterministic_reports_and_manifest` — zwei Läufe in verschiedene tmp-Verzeichnisse (gleiches `run_date`): CSV/MD/Manifest/PNG byte-identisch; Manifest listet alle Artefakte mit `sha256/bytes`, `rules.pre_registration_hash`, `input_hashes` (relativ), keine absoluten Pfade/Wall-Clock; `artifacts/thesis/feasibility_report.md` bleibt unberührt.
28. `test_png_graphics_300_dpi_and_deterministic` — beide PNGs vorhanden, PNG-Magic, `pHYs`-DPI gerundet 300, >5 KB, byte-identisch bei Wiederholung.
29. `test_output_protected_path_and_secret_scrubbing` — Ziel unter geschütztem Pfad (`rl_trader/reports`/`raw_data`) → `EventStudyError(12)`; Artefakttexte enthalten keine tmp-Absolutpfade und kein Dummy-Secret.

**Paket P5 — Offline-Runner/CLI & AK-Abschluss:**
30. `test_offline_fixture_run_event_study_end_to_end` — Fixtures in tmp-`sources_dir` (`sec_earnings/earnings_events.csv`, `yahoo/ohlcv.csv`, `dolt_options/option_chain.csv`, `realized_vol_proxy/realized_vol_proxy.csv`, `cboe_vix/vix.csv`) → `run_event_study(..., expected_rules_hash=<hash>)` fehlerfrei; alle `event_study_*`-Artefakte vorhanden; Summary enthält Explore-Zellen mit `split=explore`, `is_oot_ticker=True` für AAPL / `False` für MSFT, Markt-IV- und Proxy-Zeilen getrennt; Wiederholung deterministisch.
31. `test_offline_proxy_only_run_reports_limitation` — `sources_dir` ohne Dolt-Optionen aber mit Proxy: Lauf erfolgreich, ausschließlich `evidence_level=proxy_not_iv`, Report markiert IV-Hypothese als „nicht historisch prüfbar mit freien Quellen“, kein `market_iv`.
32. `test_offline_run_missing_required_sources_and_bad_columns` — fehlende `earnings`/`ohlcv` → `EventStudyError(10)` ohne Partial-Artefakte; fehlende Pflichtspalten → `EventStudyError(11)`.
33. `test_run_rejects_pre_registration_hash_mismatch` — falscher `expected_rules_hash` → `EventStudyError(1)`, `out_dir` bleibt leer.
34. `test_no_parameter_derivation_from_test_or_oot` — `thesis_event_study` schreibt die Rules-Datei nicht (Inhalt/Hash vor/nach Lauf identisch), Test-/OOT-Zeilen erhalten `split=test`/`is_oot_ticker=True`, werden aber nie zur Schwellen-/Parameterableitung verwendet (Rules-Hash im Manifest == gefrorener Hash).
35. `test_cli_offline_exit_codes_and_outputs` — `main([...])` mit Fixtures Exit 0 und `event_study_report.md`; ungültige Rules Exit 1; fehlende Quelle Exit 10.

## 5. Umsetzungsreihenfolge für `coder` (Red-Green-Refactor, sequentiell)

- **P0 (Setup, Fixtures):** neue Fixtures `event_study_*` anlegen; noch keine Module. Prüfen: bestehende `tests/test_thesis_data_sources.py` bleiben grün.
- **P1 (Rules):** Tests 1–9 schreiben (rot) → `config/thesis_rules.schema.json`, `config/thesis_rules.yaml`, `src/vol_pipeline/thesis_rules.py` minimal implementieren → grün → Refactor (Fehlertexte redigiert, Hash-Doku).
- **P2 (Timeline/Modus):** Tests 10–19 schreiben (rot) → Konstanten, Kalender/T0, IV-Aggregation, Join/Trennung, `assert_no_proxy_as_iv`, Regime/Split/Quarter in `thesis_event_study.py` → grün → Refactor.
- **P3 (Metriken):** Tests 20–23 schreiben (rot) → `compute_event_metrics` (Ramp/Crush/Expected-Move/Gap, Serien-Isolation, Coverage) → grün → Refactor.
- **P4 (Summary/Report/Artefakte):** Tests 24–29 schreiben (rot) → `summarize_event_study` (Leaf/Rollups, Statistik, Sortierung), `render_event_study_report`, `write_event_study_pngs`, `write_event_study_artifacts` (Manifest, Protected-Path, Scrubbing) → grün → Refactor.
- **P5 (Runner/CLI/Offline):** Tests 30–35 schreiben (rot) → `load_event_study_sources`, `run_event_study`, `main` → grün → Refactor.
- **P6 (Abschluss):** fokussierte Tests `python3 -m pytest tests/test_thesis_event_study.py tests/test_thesis_data_sources.py tests/test_config_and_dry_run.py -q` (grün); optionaler deterministischer Offline-Lauf gegen `artifacts/sources` erzeugt `artifacts/thesis/event_study_*` (Proxy-only, Report weist IV-Grenze aus); keine Änderung an A36/A37-Dateien; Übergabe an `reviewer`/`documenter` (Doku in `# Ergebnisse` durch `documenter`).
