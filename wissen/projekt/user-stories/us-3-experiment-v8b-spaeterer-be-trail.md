---
type: User Story
title: 'US-3: Experiment V8B — Späterer/Moderaterer Break-Even- & Trailing-Schutz'
description: V8B als isolierter Lauf auf Basis von v6_mid_base mit späterem/moderaterem BE/Trail-Schutz, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes BE/Trail unnötig zu begrenzen.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich V8B testen und auswerten lassen, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes Break-Even/Trailing unnötig zu begrenzen.

# Akzeptanzkriterien

- Unit-/Integrationstests für be_stop_price, be_armed, be_stop_hit, Zähler, KO-/Mid-Vorrang, Overwrite-Guard, Legacy-Bit-Identität grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in rl_trader/runs/v8b_v6mid_1h, bestehende Runs unberührt.
- Auswertung Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken.
- Abschlussbericht (rl_trader/reports/v8_variants_1h.md) und Wissensdatenbank mit Text, Chart, Kausal-/Mechanik-Erklärung, Notiz zu NVDA/GOOG/V und Vergleich.
- Push nach GitHub und Telegram-Meldung (oder fehlende config.json dokumentieren).

# Technische Hinweise

- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- BE/Trail: be_trigger_progress > 0.5 (z. B. 0.65 oder 0.75), be_fee_cover_usd moderat (Basis 20 $ / 10 $ Gebühren), trail_atr moderat.
- Strikter KO-Vorrang und Mid-Target-Vorrang, monotoner Trail.
- Run-Name: v8b_v6mid_1h. Overwrite-Guard aktiv.