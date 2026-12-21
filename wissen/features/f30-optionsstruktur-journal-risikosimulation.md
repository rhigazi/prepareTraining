---
type: Feature
title: 'F30: Optionsstruktur-, Journal- & Risikosimulation mit QuantLib'
description: Deterministische Thesis-Simulation in vol_pipeline_standalone mit QuantLib 1.44.1 (BSM-Pricing/Greeks/IV-Inversion), erlaubten S1/S2-Optionsstrukturen, Smolinski-Journal-Vertrag (50 Pflichtfelder), strukturierten Exits, Extremstress-Repricing, < 1 %-Positionsgrößen-Cap, Circuit Breaker und deterministischen Artefakten.
status: umgesetzt
priority: hoch
---
# Ziel
Die Thesis-Elemente 3 und 4 (regelbasierter Ausstieg, kontrolliertes Risiko durch Stresstesting) als deterministische, testbare Simulation mit vollständigem Trade-Journal umsetzen. Optionsbewertung, Greeks, IV-Inversion und Stress-Repricing erfolgen mit **QuantLib 1.44.1**.

# Umfang
- **Pricing (`pricing/quantlib_pricer.py`):** europäische BSM-Preise, Greeks, IV-Roundtrip, Multi-Leg-Wert/Greeks, Schock-Repricing; QuantLib-Version `1.44.1` fail-closed erzwungen.
- **Strukturen (`thesis_structures.py`):** S1 Long Straddle/Strangle & Debit Vertical, S2 Credit Vertical/Iron Condor/Short Straddle/Short Strangle (Short nur mit bestandenem Stress-Gate); strikte Trennung `market_mid` vs. `quantlib_theory`; Gebühren/Slippage je Leg.
- **Journal & Exits (`thesis_journal.py`):** 50-Pflichtfelder-Vertrag (`config/thesis_journal.schema.json`), fail-closed Validierung, CSV/JSON, `feed_quality`/`execution_warning`, Exit-Regeln (`iv_time_stop` unabhängig vom P&L, `underlying_stop`, `target`, `earnings_exit`, `time_exit`, `risk_halt`).
- **Stress & Sizing (`thesis_stress.py`):** Extrem-Move-Extraktion, 8 Spot-/IV-Schockszenarien, Terminal-Intrinsic, `allowed_contracts` mit `< 1 %`-Cap, 1-Kontrakt-Breach fail-closed, Circuit-Breaker `Normal`/`Caution`/`Halt`, deterministischer Portfolio-Pfad.
- **Simulation (`thesis_simulation.py`):** `run_thesis_simulation(...)` mit Artefakten `thesis_trades.csv/.json`, `thesis_summary.csv`, `thesis_meta.json`, `thesis_report.md`, `thesis_portfolio_path.csv`, vier 300-DPI-PNGs und `thesis_manifest.json` (deterministisch, keine Wall-Clock-Zeit/absoluten Pfade).
- **Doku/Tests:** `docs/THESIS_SIMULATION.md`; **19 Tests** in `tests/test_thesis_pricing_journal_stress.py`, Gesamtsuite **293 passed** (Stand 2026-12-21), keine Netzaufrufe.

# Abgrenzung
- QuantLib ist ausschließlich in der Thesis-Linie/A39 gepinnt; A36-Kernmodule und Bestandsdaten bleiben unverändert.
- Modellpreise (`quantlib_theory`) sind keine echten Fills; Alpaca Indicative ist kein OPRA-Feed, DoltHub EOD kein Intraday.

# Verweise
- Aufgabe: [/aufgaben/a39-optionsstruktur-journal-risikosimulation.md](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md)
- Betriebsdoku: [THESIS_SIMULATION.md](../../vol_pipeline_standalone/docs/THESIS_SIMULATION.md)
- Vorgänger: [F28](/features/f28-thesis-datenfundament-machbarkeits-gate.md), [F29](/features/f29-iv-event-study-regeldefinition.md)
- Folgeaufgabe: [A40](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
