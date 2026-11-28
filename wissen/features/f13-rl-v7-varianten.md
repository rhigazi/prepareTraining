---
type: Feature
title: RL V7 — Drei Varianten (ATR-Regime-Gate, Break-Even/Trail, Kombination)
description: Drei getrennte Experimente auf Basis von v6_mid_base (A15).
status: in Umsetzung
priority: hoch
---

# Ziel

Drei Varianten (V7A, V7B, V7C) auf Basis von v6_mid_base definieren, trainieren und gegeneinander vergleichen, um KO-Rate/MaxDD zu senken und den Testsplit zu entlasten, während OOT-Rendite hoch bleibt.

# Umfang

- V7A (v7a_atr_regime_gate): ATR-/Regime-Gating vor Einstieg — 80x nur bei ausreichendem KO-Puffer (KO-Distanz/ATR) und keinem erratischen/überhitzten Regime; sonst 60x/30x oder kein Trade.
- V7B (v7b_mid_breakeven_trail): Break-Even-/Trailing-Schutz Richtung Mitte (nach Teilweg zur Einstieg-zu-Gegenextrem-Mitte, inkl. 10 $/20 $ Gebühren).
- V7C (v7c_combined_gate_be): Kombination aus V7A + V7B.
- Auswertung auf Test + OOT (AAPL, NVDA, MSFT): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross, Schein-Verteilung, je Ticker.
- Kurze Fehler-/Regime-Notiz zu NVDA, GOOG, V auf Test/OOT.
- Vergleichsreport, Push, Telegram.

# Aufgaben

- [A15: RL V7 — Drei Varianten definieren & durchtesten](/aufgaben/a15-rl-v7-varianten.md)

# Stand

In Umsetzung.