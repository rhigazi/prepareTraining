---
type: Task
title: 'A40: Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These'
description: 'Evidenz-Gate und Abschlussbericht zur Smolinski-These: Stichproben-/Power-Regeln, Bootstrap-/Permutationstests, Multiple-Testing-Korrektur, chronologische Splits plus Out-of-Ticker-Holdout, Stabilität je Ticker/Quartal/Regime und klares Urteil je These-Element (gestützt/widerlegt/nicht prüfbar) inkl. Datenlimitationen.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Aus den Event-Study- und Simulationsergebnissen (A38/A39) eine belastbare, gegen Overfitting und Zufallstreffer abgesicherte Evidenzprüfung der Smolinski-These machen und ein abschließendes Urteil dokumentieren.

**Abhängigkeit:** A37 (Daten/Machbarkeit), A38 (Event-Study/Regeln), A39 (Journal/Stress/Simulation). Kein Live-Trading, keine Promotion ohne menschliche Freigabe.

# Inhaltliche Vorgaben

- **These-Elemente getrennt bewerten:**
  1. Systematische Volatilitätsmuster (Pre-Earnings-IV-Ramp / Post-Earnings-IV-Crush)
  2. Prozessdisziplin & Law of Large Numbers (Stichprobenstabilität, kleine Positionsgrößen, Zyklusverteilung)
  3. Empirische Quantifizierung & regelbasierter Ausstieg (Quantify & Qualify, IV-Zeit-Stopp, Underlying-Stopp)
  4. Kontrolliertes Risiko durch Stresstesting (`< 1 %` Extremverlust, Circuit Breaker)
- **Evidenz-Grenze:** `exploration`- und `confirmation`-Trades strikt trennen; Parameter nur auf Explore/Validierung festlegen, auf Test/OOT einfrieren (Pre-Registration-Hash aus A38).
- **Splits:** chronologisch für die primäre EOD-Options-Simulation (DoltHub `2021-01-01–2026-11-04`): Explore `2021-01-01–2024-12-31`, Validierung `2025-01-01–2025-12-31`, Test `2026-01-01–2026-11-04`; Alpaca-Indicative-Intraday ab `2024-02-01` als Gegenprobe (kleinere Stichprobe separat ausweisen). Out-of-Ticker-Holdout `AAPL, AMZN`; kein Tuning auf Test/OOT.
- **Mindeststichprobe (Vorschlag, im Plan final festzulegen):** mindestens 100 Earnings-Events gesamt über das Universum, je Strategie/Split mindestens 30 Trades; unterschritten → Urteil `Datenlage unzureichend`, nicht „bestanden“.
- **Statistik:** kostenbereinigte Erwartungswerte, Trefferquote, Payoff-Ratio, Max Drawdown, KO-/Stop-Raten, Slippage-/Gebührenanteil; Bootstrap-Konfidenzintervalle (95 %), Vorzeichen-/Permutationstest, Multiple-Testing-Korrektur (z. B. Holm/Benjamini-Hochberg) bei Variantenvergleich; keine p-Wert-Jagd.
- **Stabilität:** Ergebnis je Ticker, je Quartal und je Regime; positiver Befund nur aus einzelnen Tickern/Episoden → `nicht robust` / `single-ticker bias`.
- **Datenlimitationen aus A37 explizit ausweisen:** wo keine echte IV-Historie vorlag, nur Proxy-Ergebnisse und getrennte Forward-Snapshot-Perspektive; Element 1 ggf. `nicht historisch prüfbar mit freien Quellen`.

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** **A38 abgeschlossen** (Event-Study + Regeln) und **A39 abgeschlossen** (Trades/Journal/Stress/Summary). **Eigene Session:** ja (`worker-a40`).
- **Nachfolger:** keine; Ergebnisvorlage an Projektleitung/Abnahme.
- **Startbedingung:** `freigabe: true` für A40; A38-/A39-Artefakte vollständig und manifestiert.
- **Abschluss-Gate:** Abschlussbericht mit Urteil je These-Element, Statistik-/OOT-Nachweisen, Datenlimitationen; Abnahme durch Projektleitung.

# Arbeitspakete

1. **Statistik-Modul (`thesis_evidence.py`):** Kennzahlen, Confidence-Intervals, Bootstrap/Permutation, Multiple-Testing-Korrektur, Stichproben-Gate, Stabilitätsmatrix; deterministisch mit Seed.
2. **Urteilslogik:** je These-Element und Strategie ein Urteil `gestützt` / `widerlegt` / `nicht prüfbar (Datenlage)` mit Begründung und Konfidenz; keine Promotion-Empfehlung ohne ausdrückliche menschliche Freigabe.
3. **Abschlussbericht:** `artifacts/thesis/final_report.md` + `final_summary.csv` + `final_manifest.json`; grafische Übersicht (Equity/Netto nach Kosten, Drawdown, Exit-Gründe, IV-/Proxy-Kurven, Coverage); Quellen-/Manifest-Hashes; klare Trennung von Evidenz und Vermutung.
4. **Review-/Übergabe-Checkliste:** Reproduktionskommandos, offene Datenlücken, empfohlene nächste Schritte (z. B. Premium-IV-Daten, längere Forward-Sammlung), Liste aller berührten/geschützten Pfade.

# Akzeptanzkriterien (Definition of Done)

- `pytest -q` in `vol_pipeline_standalone/` grün inkl. Tests für Bootstrap/CI, Permutation, Multiple-Testing-Korrektur, Stichproben-Gate, Split-/OOT-Schutz und Urteilslogik (Fixture-Fälle: gestützt, widerlegt, unzureichend, Single-Ticker-Bias).
- `final_report.md` enthält je These-Element ein explizites Urteil mit Datenbasis, Stichprobe, Split, Kosten, Datenlimitation und Quellenreferenzen.
- Statistik reproduzierbar mit festem Seed; zwei Läufe erzeugen byte-identische `final_summary.csv`, `final_manifest.json` und `final_report.md`; Grafik 300 DPI vorhanden.
- Keine Promotion/Änderung an Produktionsmodellen oder Alt-Runs; `git status`/`git diff` bestätigt 0 Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`.
- Doku-Abschluss durch `documenter`; PM legt Ergebnis der Projektleitung zur Abnahme vor.

# Betroffene Dateien

- `vol_pipeline_standalone/src/vol_pipeline/thesis_evidence.py`, `thesis_final_report.py`
- `vol_pipeline_standalone/tests/test_thesis_evidence.py`, Fixtures
- `vol_pipeline_standalone/artifacts/thesis/final_*` (generiert)
- `wissen/log.md`, `wissen/entscheidungen/log.md` (nach Umsetzung)

# Ergebnisse

- **2026-12-21 — Umsetzung (`coder`):**
  - `vol_pipeline_standalone/src/vol_pipeline/thesis_evidence.py`: Kennzahlen
    (Mean/Median, Trefferquote, Payoff-Ratio, Max Drawdown, KO-/Stop-Raten,
    Gebühren-/Slippage-Anteile), Bootstrap-95%-CI, Vorzeichen-/Permutationstest,
    Holm-/BH-Korrektur, Stichproben-Gate (>=100 Earnings-Events, >=30 Trades je
    Strategie/Split), Stabilitätsmatrix je Ticker/Quartal/Regime,
    Single-Ticker-/Episode-Bias, Normalisierung mit Split-/OOT-Schutz
    (`explore`/`validation`/`test`, OOT `AAPL, AMZN` getrennt, Tuning auf Test/OOT
    fail-closed verboten), feste Seeds.
  - `vol_pipeline_standalone/src/vol_pipeline/thesis_final_report.py`: Urteilslogik
    je These-Element 1–4 und Strategie S1/S2 (`gestützt` / `widerlegt` /
    `nicht prüfbar (Datenlage)` mit Begründung, `reason_code`, Konfidenz, Datenbasis,
    Stichprobe, Split, Kosten, Datenlimitation, Quellen); `proxy_not_iv`-only für
    Element 1 → `nicht prüfbar (Datenlage)` mit „nicht historisch prüfbar mit freien
    Quellen“; keine Promotion-Empfehlung; CLI mit Exit-Codes `0,1,10,11,12` und
    geschütztem Ziel-Guard; Artefakte `final_report.md`, `final_summary.csv`,
    `final_manifest.json`, fünf 300-DPI-PNGs (Equity/Netto, Drawdown, Exit-Gründe,
    IV-/Proxy-Kurven, Coverage); Manifest mit SHA-256, Pre-Registration-Hash,
    Eingabe-Hashes und geschützten Pfaden.
  - **Tests:** `tests/test_thesis_evidence.py` mit **15 Tests** (Bootstrap/CI,
    Permutation, Multiple-Testing, Stichproben-Gate, Split-/OOT-Schutz,
    Urteilsfixtures gestützt/widerlegt/unzureichend/Single-Ticker-Bias, Proxy-only,
    Stress-Cap-Breach, Byte-Identität, 300 DPI, CLI) grün; Gesamtsuite
    `python -m pytest -q` **308 passed** (Stand 2026-12-21); keine Änderungen an
    `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`,
    `production_models/**`.
  - **Artefakte (gitignored):** Offline-Fixture-Lauf A38/A39 → A40 erzeugt
    `vol_pipeline_standalone/artifacts/thesis/final_*`; wegen kleiner Fixture-
    Stichprobe ehrlich alle Urteile `nicht prüfbar (Datenlage)` (Sample-Gate
    `4 < 100` Events / `<30` Trades je Split). Reale Daten folgen mit A42.
  - **Doku:** neu `vol_pipeline_standalone/docs/THESIS_EVIDENCE.md`,
    `README.md`-A40-Abschnitt, Feature [F31](features/f31-evidenz-gate-abschlussbericht.md),
    `wissen/features.md`, `wissen/log.md`, `wissen/entscheidungen/log.md`.
- **2026-12-21 — Abnahme (Projektleitung) und Master-Prüfung:** Die Projektleitung hat A40 am 2026-12-21 per Chat als fertig/abgenommen bestätigt („A40 ist fertig“). Master-Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → **308 passed**; Commit `c55b74e` gepusht; `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index, F31/`features.md`, Entscheidungslog und Projekt-Log aktualisiert. Reale Daten folgen mit A42.
