---
type: Feature
title: 'F29: IV-Event-Study & Regeldefinition (S0/S1/S2)'
description: Event-Study zum IV-/Proxy-Verhalten T-14 bis T+5 um Earnings (Kennzahlen, Regime, Splits, Coverage) und verbindliche Pre-Registration-Regeln für S0 Baseline, S1 Pre-Earnings IV-Ramp (Long Vol) und S2 Post-Earnings IV-Crush (Short Premium) in vol_pipeline_standalone/; Proxy strikt getrennt, keine Parameterableitung aus Test/OOT.
status: umgesetzt
priority: hoch
---
# Ziel
Die beobachtbaren Volatilitätsmuster der Smolinski-These auf dem Datenfundament aus A37 messen und vorab festgelegte, testbare Regeln für S1 (Pre-Earnings IV-Ramp) und S2 (Post-Earnings IV-Crush) sowie die S0-Baseline definieren. Keine Parametersuche auf Test-/OOT-Daten; Proxy wird transparent als solcher behandelt und nie als Markt-IV ausgegeben.

# Umfang
- **Regeln (`config/thesis_rules.yaml`, `config/thesis_rules.schema.json`, `thesis_rules.py`):** Splits (Explore 2021–2024, Validation 2025, Test 2026-01-01…2026-11-04), Universum, Event-Study-Parameter, S0/S1/S2-Regeln; JSON-Schema- und Semantikprüfung (`RulesError` Exit 1); Pre-Registration-Hash = SHA-256 über kanonisches JSON **ohne `metadata`**; `assert_rules_frozen` prüft `expected_rules_hash`; `split_for_date`/`split_bounds`/`oot_tickers`.
- **Event-Study (`thesis_event_study.py`):** Handelskalender aus OHLCV, T0-Regel (vor/nach Börsenschluss), Offsets T-14…T+5, Evidenz-Trennung (`market_iv`, `proxy_not_iv`, `theoretical_model`, `missing`), Regime-/Split-/Quartalszuordnung; Kennzahlen Ramp (`ramp_abs`, `ramp_rel`, `ramp_slope_per_day`, `ramp_positive_days_share`), Crush (`crush_pct`, `crush_drop_abs`, `crush_half_life_days`), Expected-/Realized-Move, Earnings-Gap, Coverage; Summary mit Leaf-/Rollup-Zellen, deterministischer Report, 300-DPI-PNGs, Manifest mit SHA-256.
- **Offline-Runner/CLI:** `run_event_study` und `main` (Exit-Codes `0,1,10,11,12`), Pflichtquellen `earnings`/`ohlcv`, optionale Markt-IV/Proxy/VIX-Quellen; Fehler ohne Partial-Artefakte; Proxy-only-Lauf markiert IV-Hypothese als „nicht historisch prüfbar mit freien Quellen“.
- **Fixtures/Tests:** `tests/fixtures/thesis/event_study_{earnings_events,ohlcv,market_iv,proxy,vix}.csv` (synthetischer Kalender), **42 Tests** in `tests/test_thesis_event_study.py`; fokussierter Lauf **180 passed**.

# Ergebnisse (2026-12-20)
- **Methodik:** Proxy strikt getrennt (`assert_no_proxy_as_iv`; `iv_value` nur bei `market_iv`); Test-/OOT-Zeilen nur Kennzeichnung, nie Parameterableitung; Expected Move transparent als annualisierte IV bzw. Proxy / √252 ohne QuantLib; S0-Kosten bewusst `0.0`.
- **Review-Fix:** Pflichtspalte `session` wird auch bei Direktübergabe `earnings=<DataFrame>` in `assign_event_offsets`/`build_event_timeline`/`run_event_study` erzwungen (`EventStudyError(11)`, Test `test_direct_earnings_missing_session_column_rejected`).
- **Status:** Umsetzung und Tests abgeschlossen, Review PASS, am 2026-12-21 durch die Projektleitung abgenommen („Abgenommen“); keine realen `artifacts/thesis/event_study_*`-Artefakte erzeugt (gitignored), optionaler Offline-Lauf gegen `artifacts/sources` bleibt Folgeschritt. Siehe Aufgabe [A38](/aufgaben/a38-iv-event-study-regeldefinition.md).

# Abgrenzung
- Kein QuantLib und keine neue Abhängigkeit in A38; Optionsstruktur-/Journal-/Risikosimulation folgt in A39.
- Keine Änderungen an A36-/A37-Modulen oder Bestandsdaten.

# Verweise
- Aufgabe: [/aufgaben/a38-iv-event-study-regeldefinition.md](/aufgaben/a38-iv-event-study-regeldefinition.md)
- Vorgänger: [F28](/features/f28-thesis-datenfundament-machbarkeits-gate.md), [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md)
- Folgeaufgaben: [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md), [A40](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
