---
type: Feature
title: Experiment V8C — Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail
description: V8C als isolierter Lauf auf Basis von v6_mid_base, der gezieltes MR-/KO-Gate (V8A) und späteren/moderateren BE/Trail-Schutz (V8B) kombiniert.
status: offen
priority: hoch
---

# Ziel

Testen und evaluieren von V8C (Kombination aus gezieltem Gate und späterem BE/Trail) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8c_v6mid_1h`, ohne bestehende Runs zu überschreiben.

# Umfang

- Kombination aus V8A (gezieltes MR-/KO-Gate) und V8B (späterer/moderaterer BE/Trail).
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.
- Reihenfolge: V8A → V8B → V8C sequenziell. env.py seriell.

# Aufgaben

- [A25: V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail](/aufgaben/a25-v8c-kombinierter-lauf.md)

# Stand

Noch nicht gestartet. User Story: [US-4](/projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md). Vorgänger: A13–A24.