---
type: Feature
title: Experiment V8B — Späterer/Moderaterer Break-Even- & Trailing-Schutz
description: V8B als isolierter Lauf auf Basis von v6_mid_base mit späterem/moderaterem BE/Trail-Schutz, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes BE/Trail unnötig zu begrenzen.
status: offen
priority: hoch
---

# Ziel

Implementieren, testen und evaluieren von Experiment V8B auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8b_v6mid_1h`, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes Break-Even/Trailing unnötig zu begrenzen.

# Umfang

- BE/Trail: be_trigger_progress > 0.5 (z. B. 0.65 oder 0.75), be_fee_cover_usd moderat (Basis 20 $ / 10 $ Gebühren), trail_atr moderat.
- Strikter KO-Vorrang und Mid-Target-Vorrang, monotoner Trail.
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.

# Aufgaben

- [A24: V8B: Späterer BE/Trail-Schutz](/aufgaben/a24-v8b-spaeterer-be-trail.md)

# Stand

Noch nicht gestartet. User Story: [US-3](/projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md). Vorgänger: A13–A23.