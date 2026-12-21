---
type: Task
title: 'A39: Optionsstruktur-, Journal- & Risikosimulation mit QuantLib (Extremstress < 1 %)'
description: 'Optionsstruktur- und Risikosimulation für die Smolinski-These mit QuantLib==1.44.1: Pricing/Greeks/IV-Inversion, Journal-Vertrag nach Smolinski (Profit Mechanism, Signal Overlay, Structure Overlay, Sequenzieller Zustand), strukturierte Exits (IV-Zeit-Stopp, Underlying-Stopp), Mid-vs-Fill/Fees/Slippage pro Leg, Extrem-Move- und IV-Schock-Repricing mit < 1 %-Positionsgrößen-Cap und Drei-Zonen-Circuit-Breaker.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Die Thesis-Elemente 3 und 4 (regelbasierter Ausstieg, kontrolliertes Risiko durch Stresstesting) als deterministische, testbare Simulation mit vollständigem Trade-Journal umsetzen. Optionsbewertung, Greeks, IV-Inversion und Stress-Repricing erfolgen mit **QuantLib 1.44.1**.

**Abhängigkeit:** baut auf A36 (Gates/Replay/Reporting), A37 (Daten/Manifeste) und A38 (Regeln S1/S2) auf.

# Verbindliche Vorgaben

## QuantLib

- Abhängigkeit in `vol_pipeline_standalone/pyproject.toml`: `QuantLib==1.44.1` (BSD-3-Clause; Wheel `cp39-abi3-manylinux_2_24_x86_64.manylinux_2_28_x86_64` verifiziert, kompatibel mit Python 3.13).
- Nur in der Thesis-Linie/A39; A36 bleibt ohne QuantLib. Installation/Aufruf deterministisch, keine Netzaufrufe in Tests; Importfehler fail-closed mit klarer Meldung.
- Annahmen explizit konfigurierbar und dokumentiert: Bewertungsdatum, Verfall, Day-Count, risikofreier Zins, Dividendenrendite, Volatilitätsfläche (Flat-Vol/IV aus Snapshot/Term Structure), Mid vs. Fill. **Wichtig laut Reddit-/Praxis-Befund:** Ein einzelner Flat-IV-Wert (Black-Scholes) ist für Options-Backtests unrealistisch (Skew/Term Structure/Verschiebungen); wo Markt-IV/Quotes vorliegen (Alpaca Indicative ab Feb 2024), müssen diese verwendet und als `alpaca_indicative` gekennzeichnet werden; QuantLib-Modellpreise nur als klar markierte Ergänzung (`quantlib_theory`), nie als echte Fills.
- **Datenquelle:** Optionsquotes/-greeks aus A37: primär DoltHub-EOD (`2021-01-01–2026-11-04`, `source=dolt_options`, Bid/Ask/IV/Greeks, kein OI/Volumen/Intraday) plus Alpaca-Indicative-Intraday/5-Min-Bars (`2024-02-01`+, `source=alpaca_indicative`) als Ausführungs-Gegenprobe (Open vs. 10:30, Spreads). Feed-Qualität (Indicative ≠ OPRA; EOD vs. Intraday), 15-Minuten-Verzögerung und Ausführungsrealität (erste 30 Min weite Spreads; Mid-Fill nicht garantiert) explizit im Journal ausweisen.

## Erlaubte Strukturen (erster Wurf, Erweiterung nur mit Test)

- Long Straddle / Long Strangle (S1, definiertes Risiko)
- Debit Vertical Spread (S1, Vergleich)
- Credit Vertical Spread / Iron Condor (S2, definiertes Risiko)
- Short Straddle / Short Strangle (S2, **nur** wenn Stresstest den `< 1 %`-Cap nachweisbar einhält; sonst Fail-closed-Sperre)

## Journal-Vertrag (Pflichtfelder je Trade)

- **Identität:** `trade_id`, `ticker`, `earnings_date`, `strategy` (`S0/S1/S2`), `pricing_mode` (`market_mid`/`quantlib_theory`), `split`, `evidence_tag` (`exploration`/`confirmation`), `regime_tag`.
- **1. Profit Mechanism:** `profit_mechanism` (`pre_earnings_iv_ramp`, `post_earnings_iv_crush`, `baseline`), Hypothese.
- **2. Signal Overlay:** `signal_timestamp`, `dte`, `iv_rank`/`iv_percentile`/`iv_source`, `expected_move`, Underlying-Status.
- **3. Structure Overlay:** Legs (Call/Put, Strike, Expiry, Delta, Menge), `entry_mid`, `entry_fill`, `exit_mid`, `exit_fill`, `fees_usd` je Leg/Order, `slippage_usd`, `slippage_pct`.
- **4. Sequenzieller Zustand:** `portfolio_phase` (`Normal`/`Caution`/`Halt`), `drawdown_pct`, `open_risk_pct`, Kapital, `exit_reason` (`iv_time_stop`, `underlying_stop`, `target`, `time_exit`, `earnings_exit`, `risk_halt`), `realized_net_pnl_usd`.

## Risiko- & Stresstest-Regeln

- **Extrem-Events:** aus Historie je Ticker/Event empirisch bestimmen (größter Earnings-Gap, 99 %-Perzentil, Intraday-High-Low, definierte Schockszenarien); zusätzlich IV-Schock-Szenarien (Crush/Spike).
- **Repricing:** jede Struktur unter Extrem-Spot-Bewegung **und** IV-Schock mit QuantLib neu bewerten; Maximalverlust je Kontrakt/Struktur.
- **Positionsgröße:** `allowed_contracts = floor(portfolio_usd * max_extreme_event_loss_pct / 100 / extreme_loss_per_contract)`; `< 1 %` Portfolioverlust im Extremfall; 1 Kontrakt über Cap → sperren/Exit 20.
- **Circuit Breaker:** `dd < 5 %` Normal, `5–12 %` Caution linear skaliert, `>= 12 %` Halt; Halt blockiert neue Entries bis Review/Reset.
- **Kosten:** Gebühren pro Order/Leg, Spread/Slippage, Mid-vs-Fill; Netto-Kennzahlen immer kostenbereinigt.

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** **A37 abgeschlossen** (Options-/OHLCV-Daten, Manifeste, Quellqualität) und **A38 abgeschlossen** (Regeln S1/S2, Event-Study). Nutzt A36-Gates/Reporting. **Eigene Session:** ja (`worker-a39`).
- **Nachfolger:** **A40** (Evidenz-Gate braucht Trades/Summary/Reporting aus A39).
- **Startbedingung:** `freigabe: true` für A39; `QuantLib==1.44.1` installierbar; A38-Regel-Config eingefroren.
- **Optionale Parallelität:** Nur mit ausdrücklicher PM-Freigabe dürfte eine reine QuantLib-Pricing-Teilaufgabe parallel zu A38 laufen; Default ist strikt sequenziell, um gemeinsame Dateien/Journal-Schema nicht zu zersplittern.
- **Abschluss-Gate:** grüne QuantLib-/Journal-/Stress-Tests + deterministische Artefakte. Danach A40 starten.

# Arbeitspakete

1. **Pricing-Modul (`pricing/quantlib_pricer.py`):** europäische Call/Put-Preise, Greeks, IV-Inversion (Roundtrip-Test), Portfolio-/Multi-Leg-Bewertung, Schockszenarien (Spot, IV); deterministische Referenzwerte in Tests.
2. **Struktur-Engine (`thesis_structures.py`):** Aufbau der erlaubten Long-/Short-Strukturen aus Regel-Config (Strike/Delta/DTE), Entry/Exit-Zeitpunkte, Gebühren-/Slippage-Berechnung pro Leg; `market_mid` vs. `quantlib_theory` strikt getrennt.
3. **Journal & Exits (`thesis_journal.py`):** CSV/JSON-Schema, Schema-Validierung, Exit-Regeln (IV-Zeit-Stopp nach 3–5 Tagen ohne Expansion, Underlying-Stopp, Gewinnziel, Zeit-Exit, Earnings-Exit), Exploration/Confirmation- und Regime-Tags, Preis-/Exit-Historie.
4. **Stresstest & Sizing (`thesis_stress.py`):** Extrem-Move-Extraktion, IV-Schock-Repricing, `allowed_contracts`, `< 1 %`-Cap, Circuit-Breaker-Zonen, Portfolio-Pfad mit Drawdown und offenem Risiko.
5. **Simulation & Reporting:** deterministischer Trade-Simulator über Events/Splits; `thesis_trades.csv`, `thesis_summary.csv`, `thesis_meta.json`, `thesis_report.md`; 300-DPI-Grafiken (Equity, Fees vs. Gross, Exit-Gründe, Drawdown).

# Akzeptanzkriterien (Definition of Done)

- `cd vol_pipeline_standalone && python -m pytest -q` grün inkl. QuantLib-Tests (Put-Call-Parität, Greeks-Plausibilität, IV-Roundtrip, deterministische Referenzpreise, keine Netzaufrufe).
- Journal-Contract vollständig: jeder simulierte Trade enthält alle Pflichtfelder, Exit-Grund und Kosten/Slippage je Leg; Schema-Validierung fail-closed.
- IV-Zeit-Stopp und Underlying-Stopp sind als getestete Regeln implementiert (Fixture: ausbleibende IV-Expansion → sofortiger Exit unabhängig vom P&L).
- Extremstress-Test weist für jede Struktur Maximalverlust und `allowed_contracts` aus; `< 1 %`-Cap und 1-Kontrakt-Breach-Test bestehen; Circuit-Breaker-Zonen `Normal/Caution/Halt` getestet.
- Reproduzierbarkeit: zwei Läufe in leere Zielverzeichnisse erzeugen byte-identische Summary-/Meta-/Journal-/Manifest-Hashes (keine Wall-Clock-Zeit/absoluten Pfade); PNG 300 DPI vorhanden.
- Keine Änderungen an A36-Kernmodulen ohne grüne Regression; keine Altcode-/Core-/Alt-Run-Änderungen; `QuantLib` nur hier gepinnt.

# Betroffene Dateien

- `vol_pipeline_standalone/pyproject.toml` (QuantLib-Pin), `src/vol_pipeline/pricing/quantlib_pricer.py`, `thesis_structures.py`, `thesis_journal.py`, `thesis_stress.py`, `thesis_simulation.py`
- `vol_pipeline_standalone/tests/test_thesis_pricing_journal_stress.py`, Fixtures
- `vol_pipeline_standalone/artifacts/thesis/…` (generiert)
- Dokumentation nach Umsetzung (`documenter`)

# Ergebnisse

- **2026-12-21 — Umsetzung (Commits `29309ff`, `58326eb`):**
  - `pyproject.toml`: `QuantLib==1.44.1` (BSD-3-Clause, nur Thesis-Linie).
  - `src/vol_pipeline/pricing/quantlib_pricer.py`: BSM-Pricing/Greeks, IV-Inversion,
    Multi-Leg-Wert/Greeks und Schock-Repricing mit QuantLib 1.44.1 (fail-closed).
  - `src/vol_pipeline/thesis_structures.py`: erlaubte S1/S2-Strukturen, strikte
    Trennung `market_mid` vs. `quantlib_theory`, Gebühren/Slippage je Leg.
  - `src/vol_pipeline/thesis_journal.py`: Journal-Vertrag mit 50 Pflichtfeldern,
    Schema-Validierung, CSV/JSON-Ausgabe und Exit-Regeln (`iv_time_stop`,
    `underlying_stop`, `target`, `earnings_exit`, `time_exit`, `risk_halt`).
  - `src/vol_pipeline/thesis_stress.py`: Extremstress/Repricing, `allowed_contracts`
    mit `< 1 %`-Cap, Drei-Zonen-Circuit-Breaker und Portfolio-Pfad.
  - `src/vol_pipeline/thesis_simulation.py`: deterministischer Simulator
    `run_thesis_simulation(...)`.
- **Tests:** `tests/test_thesis_pricing_journal_stress.py` mit **19 Tests** grün;
  Gesamtsuite `python -m pytest -q` **293 passed** (Stand 2026-12-21; nach Review-Korrektur).
- **Artefakte (von der Simulation erzeugt, `artifacts/` gitignored):**
  `thesis_trades.csv`, `thesis_trades.json`, `thesis_summary.csv`,
  `thesis_meta.json`, `thesis_report.md`, `thesis_portfolio_path.csv`, vier
  300-DPI-PNGs (`thesis_equity.png`, `thesis_fees_vs_gross.png`,
  `thesis_exit_reasons.png`, `thesis_drawdown.png`) und `thesis_manifest.json`.
- **Doku:** `vol_pipeline_standalone/docs/THESIS_SIMULATION.md` neu,
  `README.md` um A39-Abschnitt ergänzt; Ergebnis-/Feature-/Log-Einträge gepflegt.
- **2026-12-21 — Master:** Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → **293 passed**; `task_status: zur Abnahme` gesetzt; Sperre frei; Push nach GitHub.

## 2026-12-21 — Abnahme (Projektleitung)

- **Abnahme:** Die Projektleitung hat A39 am 2026-12-21 per Chat abgenommen („A39 Abgenommen“). `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index, F30/`features.md`, Entscheidungslog und Projekt-Log aktualisiert.
