---
type: Feature
title: 'F32: Realer Thesis-Simulationslauf mit freien Quellen (A42)'
description: Deterministischer Thesis-Simulationslauf auf realen freien Quellen (SEC-EDGAR-8-K-2.02-Earnings, Yahoo-OHLCV + CBOE VIX, DoltHub-EOD-Optionsketten, optionale Alpaca-Indicative-Gegenprobe) mit unveränderten A38-Regeln und A39-Engine (QuantLib 1.44.1); Coverage-/Lückenmatrix, getrennte Läufe `quantlib_theory`/`market_mid`, Artefakt-Hashes, Determinismus und Bugfix-Transparenz — keine Profitabilitätsbehauptung.
status: umgesetzt
priority: hoch
---
# Ziel
Den bisher nur mit Fixtures getesteten Thesis-Stack (A37-Datenfundament, A38-Regeln, A39-Simulation) erstmals auf realen freien Quellen ausführen und die empirische Datengrundlage für die Evidenzprüfung reproduzierbar und transparent bereitstellen.

# Umfang
- **Reale Quellen (`vol_pipeline_standalone/artifacts/sources/`, gitignored):** SEC EDGAR 8-K Item 2.02 mit 182 Events (8 Ticker, `after_market` 144 / `pre_market` 38, `2021-01-26..2026-11-02`); Yahoo-OHLCV 14670 Zeilen (10 Ticker inkl. `SPY, QQQ`, je 1467, `2021-01-04..2026-11-04`) plus CBOE VIX 9341 Zeilen in `yahoo/vix.csv` (`1990-01-02..2026-12-18`); DoltHub `post-no-preference/options` EOD mit 42176 Zeilen aus 364 gezielten Ticker-Tag-Abfragen (Entry-Date-Scope t0-14 Handelstage und t0 je Event) → 285 Tage mit Zeilen, 79 Nullzeilen-Tage, 4 ungültige Quotes und 4 negative Spreads, 22 nichtpositive IVs; Alpaca Basic/Indicative optional gelaufen (Contracts 154, Bars 5000, Trades 5000, Snapshots 100, `feed=indicative`), nicht für die Simulation verwendet. Alle Quellen mit Manifest/SHA-256.
- **Simulation `quantlib_theory`:** 182 Events, 1057 Kandidaten, 210 Trades, blocked_entries 847, skipped 1064 (`short_premium_stress_gate` 217, `portfolio_gate` 847), `exit_status=0`, QuantLib `1.44.1`; Portfolio `100000 → 94655.73` USD (−5.34 %), Max Drawdown 11.13 %, Win-Rate 40.95 %, netto −5344.27 USD; Splits 185/21/4, Regime 105/105, Exits `iv_time_stop` 104/`underlying_stop` 48/`time_exit` 32/`target` 26.
- **Simulation `market_mid`:** 182 Events, 701 Kandidaten, 87 Trades, blocked_entries 614, skipped 1187 (`market_mid_requires_quotes` 271, `short_premium_stress_gate` 253, 48 S2-DTE-Strukturfehler, 1 IV-Strukturfehler, `portfolio_gate` 614); Entry strikt Marktquotes (`dolt_options` 87), Exit-Quellen `quantlib_theory` 87 (dokumentierter A39-Exit-Fallback wegen fehlender Tagesquotes außerhalb der Entry-Dates), `exit_status=0`; Portfolio `100000 → 90013.29` USD (−9.99 %), Max Drawdown 10.03 %, Win-Rate 28.74 %, netto −9986.71 USD; Splits 81/6/0, Regime 28/59, Exits `iv_time_stop` 45/`time_exit` 21/`underlying_stop` 15/`target` 6.
- **Determinismus:** je Modus zwei frische Läufe → Textartefakte und PNGs byte-identisch, Manifest-Hashes identisch (`quantlib_theory` `c5ba5c34…a0d40b29`, `market_mid` `df90f2bc…f0b7c3dda`).
- **Bugfixes (testgedeckt):** DoltHub-CLI-Getter (`dolt_options_loader.main`), VIX-Fallback auf `yahoo/vix.csv` (`thesis_event_study.load_event_study_sources`, `cboe_vix` vorrangig), Skip-/Block-Notizen in `skipped`/Report (`thesis_simulation._simulate_one`, Tupelreihenfolge).
- **Doku/Tests:** Lauf-, Coverage- und Hash-Doku `wissen/projekt/thesis-simulation-lauf.md` inkl. Reproduktionskommandos und Datenlimitationen; neue Vertragsdatei `tests/test_thesis_real_run_contract.py` (T42.1–T42.12); Regressionsläufe 22/44/21 passed (`test_thesis_data_sources`, `test_thesis_event_study`, `test_thesis_pricing_journal_stress`).

# Abgrenzung
- **Keine Profitabilitätsbehauptung:** Beide Läufe sind netto negativ, die Stichproben klein (Test 4 bzw. 0 Trades); kein Live-Trading, keine Promotion-Empfehlung.
- **Datenlimitationen:** EOD statt Intraday; Indicative ≠ OPRA; Proxy ≠ IV; Modellpreis ≠ Fill; DoltHub-Provenienz unklar → nur interne Forschung, keine Redistribution; Entry-Date-basierte Quote-Abdeckung mit Exit-Fallback.
- Keine Regel-/Strategieänderung, keine neuen Abhängigkeiten außer `QuantLib==1.44.1`, keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; `artifacts/` bleibt gitignored.

# Verweise
- Aufgabe: [/aufgaben/a42-thesis-simulationslauf-reale-daten.md](/aufgaben/a42-thesis-simulationslauf-reale-daten.md)
- Laufdoku: [/projekt/thesis-simulation-lauf.md](/projekt/thesis-simulation-lauf.md)
- Betriebsdokus: [THESIS_DATA_SOURCES.md](../../vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md), [THESIS_SIMULATION.md](../../vol_pipeline_standalone/docs/THESIS_SIMULATION.md)
- Vorgänger: [F28](/features/f28-thesis-datenfundament-machbarkeits-gate.md), [F29](/features/f29-iv-event-study-regeldefinition.md), [F30](/features/f30-optionsstruktur-journal-risikosimulation.md), [F31](/features/f31-evidenz-gate-abschlussbericht.md)
