---
type: User Story
title: 'US-4: Experiment V8C — Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail'
description: V8C als isolierter Lauf auf Basis von v6_mid_base, der gezieltes MR-/KO-Gate (V8A) und späteren/moderateren BE/Trail-Schutz (V8B) kombiniert, um MaxDD und KO-Raten zu senken, ohne OOT-Netto und Gewinner-Trades zu stark auszubremsen.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich V8C testen und auswerten lassen, um das Zusammenspiel von gezieltem Gate und späterem Break-Even/Trailing gegen v6_mid_base und die bisherigen Varianten zu bewerten.

# Akzeptanzkriterien

- Kombinations- und Integrations-Tests für das Zusammenspiel beider Mechanismen, Overwrite-Guard, py_compile, P0-Golden sowie die gesamte Testsuite grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in rl_trader/runs/v8c_v6mid_1h, bestehende Runs unberührt.
- Auswertung Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken.
- Abschlussbericht (rl_trader/reports/v8_variants_1h.md) und Wissensdatenbank mit Text, Vergleichsdiagramm, Kausal-/Mechanik-Erklärung, Fehler-/Regime-Notiz zu NVDA/GOOG/V und Gesamtvergleich.
- Push nach GitHub und Telegram-Meldung (oder fehlende config.json dokumentieren).
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

# Technische Hinweise

- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Kombination aus V8A (gezieltes MR-/KO-Gate) und V8B (späterer/moderaterer BE/Trail).
- Run-Name: v8c_v6mid_1h. Overwrite-Guard aktiv.
- Reihenfolge: V8A → V8B → V8C sequenziell. env.py seriell bearbeiten.