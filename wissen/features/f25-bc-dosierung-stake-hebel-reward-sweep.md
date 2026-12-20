---
type: Feature
title: 'F25: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte (Sweep + Bericht)'
description: 'Gezielter Parameter-Sweep zu bc_samples-Dosierung, Stake-Stufen, Hebel-Mengen und Reward-Gewichten auf der bestehenden rl_trader-Pipeline (CLI-only, keine Codeänderung), getrennt nach 1Hour/15Min und Profil; Auswahl nur über Validation, final Test/OOT, Bericht mit PNG-Vergleichsgrafik.'
status: umgesetzt
priority: hoch
tags: [rl, sweep, bc, hebel, stake, reward, reporting]
---

# F25 — BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte

## Ziel

Schließt die Parameter-Lücken aus [A28 Stufe 2](f21-rl-mean-reversion-parameter-suche.md) und [A29](f22-strategie-verhaeltnis-optimierung-reporting.md): BC-Dosierungskurve, Stake-Stufen, Hebel-Mengen und Reward-Gewichte systematisch prüfen (Auswahl nur Validation), danach final Test/OOT für die Gewinner und ein konsolidierter Bericht mit PNG.

## Status

umgesetzt — Aufgabe [A32](/aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md) abgeschlossen (P0–P8, Tester PASS MIT HINWEISEN, Protokoll `a32_acceptance.md`); **abgenommen durch die Projektleitung am 2026-12-20**. Ergebnis (keine Profitabilitätsbehauptung): 1Hour-Final Test −0,72 % / OOT +22,04 % bei ~40 % KO; 15Min-Final vollständig FLAT. Keine Überschneidung mit A31 (C1-Auswertung, lesend auf A29-Baum) und A30 (eigener Baum).

## Abgrenzung zu Bestand

- A28 Stufe 2: Presets/LR/Gamma/Ent/BE auf ml4t+baseline/sma/all_3 (Phase A), BC nur 5k/20k/50k an `v8b`/ml4t — hier: volle BC-Kurve + Stake/Hebel/Reward.
- A29: Ratio-Features im State (Baum, zur Abnahme) — hier: keine Env-Änderung, nur CLI-Parameter der bestehenden Pipeline.
- A31: C1-Test/OOT-Auswertung + Diagnose 100 % 80x — hier: neue Trainingsläufe unter `a32_*`, keine C1-Änderung.
