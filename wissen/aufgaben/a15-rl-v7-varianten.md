---
type: Task
title: "A15: RL V7 — Drei Varianten definieren & durchtesten"
description: V7A (ATR-Regime-Gate), V7B (Break-Even/Trail), V7C (Kombination) auf Basis von v6_mid_base.
task_status: in Umsetzung
phase: 3 Umsetzung
priority: hoch
assigned_to: coder
freigabe: true
feature: /features/f13-rl-v7-varianten.md
---

# Ziel

Drei Varianten (V7A, V7B, V7C) auf Basis von v6_mid_base definieren, trainieren und gegeneinander vergleichen, um KO-Rate/MaxDD zu senken und den Testsplit zu entlasten, während OOT-Rendite hoch bleibt.

# Akzeptanzkriterien

- Schritt 0: Ticket in Wissensdatenbank angelegt (dieses Ticket) mit Varianten, Metriken, Referenz (v6_mid_base +11.93 % OOT / 3579 $ Net / -2.02 % Test; v2_ml4t +6.80 % / 2039 $), Telegram.
- Schritt 1: Varianten implementiert (Env/Train-Flags):
  - V7A (v7a_atr_regime_gate): 80x nur bei ausreichendem KO-Puffer (KO-Distanz/ATR) und keinem erratischen/überhitzten Regime; sonst 60x/30x oder kein Trade.
  - V7B (v7b_mid_breakeven_trail): Break-Even-/Trailing-Schutz Richtung Mitte (nach Teilweg, inkl. 10 $/20 $ Gebühren).
  - V7C (v7c_combined_gate_be): Kombination aus V7A + V7B.
- Schritt 2: Training + Eval auf 1Hour (ml4t, 200 $, 10 $/Order) für alle drei Varianten; Auswertung Gesamt + je Ticker (AAPL, NVDA, MSFT): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross, Schein-Verteilung. Fehler-/Regime-Notiz zu NVDA, GOOG, V.
- Schritt 3: Vergleichsreport, Push, Telegram. Bestehende Runs nicht überschreiben (neue Runs v7a_*, v7b_*, v7c_*).

# Testfälle (TDD)

- Smoke: Training einer Variante läuft durch und schreibt Artefakte.
- Regression: P0-P4-Suite (45 Tests) grün.
- Diagnose: Trade-Log-Analyse der v6_mid_base (bereits in A14).

# Kontext

Wieder aufgenommene Anweisung der Projektleitung (A15). Basis: v6_mid_base. Bestehende Runs (v2_* bis v6_*, ko*, *_1h_15m) nicht überschreiben. Telegram via `tools/telegram_send.py`. Basis-Code: `rl_trader/env.py`, `train_rl.py`, `eval_rl.py`, `mid_targets.py`.

# Betroffene Dateien

- `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`
- `rl_trader/runs/v7a_atr_regime_gate`, `v7b_mid_breakeven_trail`, `v7c_combined_gate_be` (neu)
- `rl_trader/reports/v7_variants_1h.md` (neu)
- `wissen/features/f13-rl-v7-varianten.md`, `wissen/aufgaben/a15-rl-v7-varianten.md`

# Ergebnisse

Noch keine.