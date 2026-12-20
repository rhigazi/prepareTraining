---
type: Feature
title: Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/
description: Diagnostische Auswertung der eingefrorenen A29-C1-Läufe auf test/oot je Timeframe/Ticker (80x-Konzentration, 0 BE-Stops, Fees/DD/KO) mit aktualisiertem A29-Bericht + Grafik; Übernahme der Baum-Module nach rl_trader/ nur mit gesondertem Gate 2.
status: umgesetzt
priority: hoch
---

# Ziel

Aus den vorhandenen C1-Artefakten (`a29_c1_1h`, `a29_c1_15m`) eine belastbare test-/oot-Diagnose je Timeframe und Ticker erstellen (AAPL/AMZN im OOT, vorhandene Ticker inkl. NVDA/GOOG/V im Test), die Auffälligkeiten aus Paket 6 (100 % 80x, 0 BE-Stops) erklären und Bericht/Grafik aktualisieren — ohne neue Läufe, ohne Parameterdrehung nach test/oot.

# Umfang

- Kennzahlen je Split (`test`, `oot`) × Timeframe × Ticker aus den Eval-Artefakten (Return/MaxDD/Trades/Win/ØHold/KOs/KO-Rate/MID_EXIT/BE_STOP/Fees/Gross/Net/Fee-Gross/Schein-Verteilung/closed vs. open_at_end).
- Diagnose: 80x-Konzentration + 0 BE-Stops → Wirkung auf Drawdown/KO-Rate/Gebührenlast (20 $ Round-Trip), AAPL vs. AMZN; 1Hour-vs.-15Min-Vergleich vor dem Hintergrund der val-Werte (+2.146,69 $ vs. −349,18 $).
- Aktualisierter Bericht + 300-DPI-Grafik im A29-Baum mit den vier Pflichtbausteinen (Ausgangslage & Eingriff, Wirkungs-Text, Bild mit Einheiten/Vergleich, Mechanik-Erklärung); Lücken offen.
- Optional/nur mit Gate 2: Übernahme der Baum-Module nach `rl_trader/` (Zielpfade prüfen, additiv/seriell, volle Suite + py_compile grün).

# Abgrenzung

- Keine neuen Trainings-/Evaluationsläufe und keine Auswahl nach test/oot — A31 wertet nur den eingefrorenen Stand aus.
- Die Übernahme nach `rl_trader/` ist nicht Teil der Auswertungs-Freigabe: Sie braucht ein gesondertes Gate 2 (ausdrückliche PM-/Projektleitungs-Freigabe + Kollisionsfreiheit zu A26/A28/A30-Änderungen an `env.py`/`train_rl.py`/`eval_rl.py`).
- A29 selbst steht zur Abnahme; A31 ändert die A29-Artefakte im Baum nur berichtsseitig (keine Überschreibung der Run-Artefakte).

# Verweise

- Aufgabe: [/aufgaben/a31-c1-auswertung-test-oot-uebernahme.md](/aufgaben/a31-c1-auswertung-test-oot-uebernahme.md)
- User Story: [/projekt/user-stories/us-10-c1-auswertung-test-oot.md](/projekt/user-stories/us-10-c1-auswertung-test-oot.md)
- Vorgänger: [A29/F22](/features/f22-strategie-verhaeltnis-optimierung-reporting.md), [Pflicht-Doku F14/A21](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Datenbasis: `rl_trader/experiments/20261212_a29_ratio001/` (Manifest `A29_PAKET6_MANIFEST.md`, Läufe `runs/a29_c1_1h`, `runs/a29_c1_15m`, Generator `generate_a29_report.py`)
