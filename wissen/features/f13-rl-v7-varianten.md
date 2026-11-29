---
type: Feature
title: RL V7 — Drei Varianten (ATR-Regime-Gate, Break-Even/Trail, Kombination)
description: Drei getrennte Experimente auf Basis von v6_mid_base (A15).
status: umgesetzt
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
- [A16: Test V7A: Hebel- & Regime-Gate](/aufgaben/a16-v7a-hebel-regime-gate.md)
- [A17: Test V7B: Break-Even- & Trailing-Schutz Richtung Mitte](/aufgaben/a17-v7b-break-even-trailing-schutz-richtung-mitte.md)

# Stand

V7A (A16) und V7B (A17) isoliert verifiziert und ausgeführt.

V7A-Run: `rl_trader/runs/v7a_v6mid_1h` (Train + Eval, 100 Iter, Seed 42).
Isoliertes Ergebnis V7A: Test -1.10 % (Net -878 $), OOT-AAPL +13.90 %
(Net +1390 $, MaxDD 6.49 %), KOs 23/70 Test (32.9 %) / 15/38 OOT (39.5 %),
lev_gated 55 Test (78.6 %) / 26 OOT (68.4 %), lev_blocked 0, BE-Stops 0.
NVDA bleibt schwächster Ticker (Test Net -675 $, KO-Rate 70.0 %). Report:
`rl_trader/reports/v7_variants_1h.md` Abschnitt 9.

V7B-Run: `rl_trader/runs/v7b_v6mid_1h` (Train + Eval, 100 Iter, Seed 42).
Isoliertes Ergebnis V7B: Test +0.16 % (Net +127 $), OOT-AAPL +25.59 %
(Net +2559 $, MaxDD 6.41 %), BE-Stops 10/33 OOT (30.3 %), BE-Arming 16/33.
NVDA/V bleiben schwach (Test Net -727 $ / -494 $). Report:
`rl_trader/reports/v7_variants_1h.md` Abschnitt 8.