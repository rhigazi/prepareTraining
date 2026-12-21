---
type: Tagesplan
title: 'Tagesplan'
stand: 2026-12-21
---

## 2026-12-21

| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | Abnahme A37 (Thesis-Datenfundament) durch Projektleitung | [A37](aufgaben/a37-thesis-datenfundament-machbarkeit.md) | PM | — | — | Abnahme | wartet | Commit 53a17b6; 232 Tests grün; Live-Gate ok; Review/Tester bestanden; zur Abnahme vorgelegt |
| 2 | Abnahme A38 (IV-Event-Study & Regeldefinition) durch Projektleitung | [A38](aufgaben/a38-iv-event-study-regeldefinition.md) | PM | — | — | Abnahme | wartet | Commit 7ff90cb; 180 passed (42 A38); Review PASS; zur Abnahme vorgelegt |
| 3 | A39 Optionsstruktur, Journal & Risikosimulation umsetzen | [A39](aufgaben/a39-optionsstruktur-journal-risikosimulation.md) | coder | 1, 2 | — | Aufgabe-Freigabe | blockiert | freigabe true; Start erst nach Abnahme A37/A38; QuantLib==1.44.1 |
| 4 | A40 Evidenz-Gate, Statistik & Abschlussbericht | [A40](aufgaben/a40-evidenz-gate-abschlussbericht.md) | coder | 2, 3 | — | Aufgabe-Freigabe | blockiert | freigabe true; braucht A38-Regeln und A39-Trades/Journal |
| 5 | Abnahme A26 (V9) durch Projektleitung klären | [A26](aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md) | PM | — | — | Abnahme | wartet | Commit 4411ce9; negatives Kalibrierergebnis; Abnahme ausstehend |
| 6 | Abschluss A28 (Stufe-2-Ergebnisse) klären | [A28](aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md) | PM | — | — | Abnahme | wartet | Status im Review; Abnahme durch Projektleitung ausstehend |
