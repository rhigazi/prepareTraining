---
type: Feature
title: KO-Dauer je Hebel — Zeit bis zum Knockout über alle Zeitrahmen
description: 'Rein deskriptive Auswertung auf den 27 CSV-Testdaten (9 Ticker × 5Min/15Min/1Hour): hypothetischer Einstieg zum Open jeder Kerze (Long und Short getrennt), reine Preisbarriere mit Abstand 1/Hebel für Hebel 20/30/40/50, gemessen wird die Zeit (Kerzen und Minuten) bis zum ersten Barriere-Bruch inkl. Verteilung und Überlebenskurve.'
status: umgesetzt
priority: hoch
---

# Ziel

Beantworten, wie lange ein Einstieg mit Hebel 20, 30, 40 oder 50 typischerweise bis zum Knockout überlebt — je Zeitrahmen (5Min, 15Min, 1Hour) und Richtung (Long/Short) getrennt. Das ergänzt die bisherige rein distanzbasierte KO-Betrachtung (A14 KO-Disziplin, A26 V9) um die Zeitdimension: Bei gleichem prozentualem Abstand ist ein 1Hour-Barriere zu überleben etwas anderes als im 5Min-Rauschen.

# Umfang

- Daten: alle 27 Rohdateien in `raw_data/` im Projekt-Root (9 Ticker AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V × `5Min`/`15Min`/`1Hour`), nur lesend.
- Einstieg: hypothetisch zum Open jeder Kerze, Long und Short getrennt, je Hebel 20/30/40/50 (8 Kombinationen je Kerze) — keine Strategie-Signale, keine echten Trades.
- KO: reine Preisbarriere, Long bei `Low ≤ Einstieg × (1 − 1/Hebel)`, Short bei `High ≥ Einstieg × (1 + 1/Hebel)`, ab der Einstiegskerze; erste bruchende Kerze entscheidet. Keine Gebühren, kein Spread, kein SL/TP/BE/Trail, keine Zertifikatslogik, keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py`.
- Kennzahlen je Hebel × Zeitrahmen × Richtung: Anzahl Einstiege, KO-Anteil, zensierter Anteil (kein KO bis Datenende), Median/Mittel/p10/p25/p75/p90 der KO-Dauer in Kerzen und Minuten (nur KO-Fälle, so gekennzeichnet), Anteile KO nach ≤1/5/20/60 Kerzen; zusätzlich je Ticker und gepoolt.
- Überlebenskurve (Kaplan-Meier-artig, zensierte Einstiege korrekt behandelt) je Hebel × Zeitrahmen.
- Ablage isoliert in einem neuen Experimentverzeichnis `rl_trader/experiments/<datum>_a30_ko001/` (Skript, Tests, Ergebnis-CSVs, Report, Grafiken); bestehende Runs/Dateien unberührt.

# Abgrenzung

- Keine Handelsstrategie, keine RL-Änderung, keine Live-Orders; ausschließlich deskriptive Statistik auf historischen CSVs.
- Kein Ersatz für die Env-KO-Logik (Zertifikat-Hebel, Puffer, Gebühren) — A30 misst bewusst die isolierte Preisbarriere, damit Hebel/Zeitrahmen vergleichbar werden.
- Keine Parallelität zu laufenden A28/A29-Codeänderungen nötig, da A30 den bestehenden Code nicht verändert (nur lesend nutzt).

# Verweise

- Aufgabe: [/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md](/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md)
- User Story: [/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md](/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md)
- Basis/Vorgänger: [KO-/Hebel-Disziplin/F12 (A14)](/features/f12-rl-v6-ko-disziplin.md), [V9 KO-/Gebühren-Begrenzung/F19 (A26)](/features/f19-experiment-v9-ko-gebuehren-begrenzung.md), [Strategie- & Verhältnis-Optimierung/F22 (A29)](/features/f22-strategie-verhaeltnis-optimierung-reporting.md)
