---
type: Task
title: 'A38: IV-Event-Study & Regeldefinition (Pre-Earnings IV-Ramp, Post-Earnings IV-Crush)'
description: 'Event-Study zur Smolinski-These auf dem Datenfundament aus A37: Quantifizierung von IV-/Proxy-Verhalten T-14 bis T+5 um Earnings je Ticker/Quartal/Regime, Expected-Move-/Gap-Kalibrierung und verbindliche Regeldefinition für S1 Pre-Earnings IV-Ramp (Long Vol) und S2 Post-Earnings IV-Crush (Short Premium). Keine Parametersuche auf Test/OOT; Proxy klar von echter IV getrennt.'
task_status: geplant
phase: 3 Umsetzung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: Aufgabe angelegt, Planung/Freigabe ausstehend"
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
- Dokumentation nach Umsetzung (`documenter`)

# Ergebnisse

- _Vom `documenter` zu pflegen._
