---
type: User Story
title: 'US-2: Experiment V8A — Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose'
description: V8A als isolierter Lauf auf Basis von v6_mid_base mit gezieltem MR-/KO-Gate und zustandsbehafteter Risiko-/Zyklus-Diagnose, um KO-Raten bei NVDA/GOOG/V zu senken, ohne OOT-Netto unnötig einzuschränken.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich V8A als isolierten Lauf testen und auswerten lassen, um KO-Raten bei NVDA, GOOG und V gezielt über MR-/KO-Puffer-Logik zu senken, ohne den OOT-Netto-Ertrag unnötig einzuschränken.

# Akzeptanzkriterien

- Unit-/Integrationstests (inkl. Kausalität, Zähler-Reset, Overwrite-Guard, Legacy-Bit-Identität/P0-Golden) grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in rl_trader/runs/v8a_v6mid_1h, bestehende Runs unberührt.
- Auswertung Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken inkl. getrennter Zählung abgeschlossener vs. am Ende offener Positionen.
- Abschlussbericht (rl_trader/reports/v8_variants_1h.md) und Wissensdatenbank mit Text, Chart, Kausal-/Mechanik-Erklärung, Regime-/Risiko-Notiz und Vergleich.
- Push nach GitHub und Telegram-Meldung (oder fehlende config.json dokumentieren).

# Technische Hinweise

- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- MR-/KO-Gate: entry_mr_ratio (Schwelle aus V7-Befunden, z. B. >= 2.67) und ko_dist_atr; keine breite ATR-Downgrade.
- Risiko-/Zyklus-Diagnose: laufende Verlust-/KO-Serie, Abstand zum Equity-Peak bzw. Bars seit Drawdown, getrennte Auswertung KO/Mid-Exit/BE-Stop/offene Positionen (Referenz: stefan-jansen stateful_strategies.ipynb).
- Run-Name: v8a_v6mid_1h. Overwrite-Guard aktiv.