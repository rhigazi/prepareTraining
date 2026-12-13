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
- [A18: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing](/aufgaben/a18-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md)
- [A19: Regime- & ATR-Analyse für NVDA und V](/aufgaben/a19-regime-atr-analyse-nvda-v.md)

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

A19 (abgeschlossen): Regime-/ATR-Analyse NVDA/V dokumentiert in Report
Abschnitt 10 und `rl_trader/reports/v7_regime_atr_nvda_v.md`; Analyse-Skript
`rl_trader/analyze_regime_atr.py` (15 Tests). Befunde: NVDA/V KOs konzentrieren
sich in High-Vol-Regimen (ATR-Perzentil 0,64/0,70 vs. 0,41/0,50); 4
Schwellen-Hypothesen für V7A/V7B/V7C.

V7C-Run (A18): `rl_trader/runs/v7c_v6mid_1h` (Train + Eval, 100 Iter, Seed 42,
`--oot-tickers AAPL,NVDA,MSFT`). Beide Flags aktiv (`lev_gate=True`,
`be_trail=True`); Checkpoint/Eval bestätigen Gate- und BE-Schwellen.
Ergebnis: Test -0.99 % (Net -596 $), OOT (3 Ticker) +6.03 %
(Net +1809 $, MaxDD 8.32 %), KOs 62/147 (42.2 %), BE-Stops 32/147 (21.8 %),
Lev-Gated 114/147 (77.6 %), BE-Arming 53/147. NVDA bleibt schwächster OOT-Ticker
(Net -350 $, KO-Rate 57.4 %); V Test Net -610 $. Diagnose: BE/Trail trunciert
MSFT-Gewinner (Net +820 $ vs. V7A +2141 $), KOs sinken nicht (vor BE-Arming).
Report: `rl_trader/reports/v7_variants_1h.md` Abschnitt 9. Tests: 116 passed
(A18.T1–A18.T12 grün).

## A19.A (2026-12-13): Isolierte RL-Neuaufsetzung mit A30/A30b-Parametern

Neuer Lauf `a19a_v7b_1h` in `rl_trader/experiments/20261213_a19a_rl_v7_a30b/`
(100 Iterationen, Seed 42, ml4t/1Hour, 200 $/10 $): v7b-Basis plus
`max_hold_bars=20` (A30b E7-1 Lev20/30), Peak-Schutz `be_trigger_progress=0.33`,
`trail_atr=0.75`, `be_fee_cover_usd=30` (A19-H2) und Regime-Gate
`gate_max_atr_pct=0.6`, `gate_min_ko_atr=1.5`, `gate_max_dist_atr=2.5` (A19-H1).
Core (`env.py`/`train_rl.py`/`eval_rl.py`), Bestands-Runs und Legacy-Reports
SHA-256-unverändert (`checksums_baseline.json` + `verify_checksums.py` im
Experimentordner); Analyse additiv um `hold_vs_a30b_context` erweitert.

Test (rl_agent, Per-Ticker vs. v7b-Legacy): NVDA Net -60 $ statt -727 $,
KO 1/12 = 8,3 % statt 58,3 %, ØHold 10,8 statt 15,2, MaxDD 3,49 % statt 11,35 %;
V Net -429 $ statt -494 $, KO 2/7 = 28,6 % statt 44,4 % (Gross bleibt negativ);
GOOG schlechter (-813 $ statt -272 $); MSFT/AMZN weiter positiv, aber kleiner.
Gesamt-Test KO-Rate 15,0 % (12/80), Fees 1480 $, Fee/Gross 1,00 — weniger KOs
erkauft mit mehr Exits/Gebühren; Serienzahl abweichend (8 vs. 6), Gesamt daher
nur per Ticker vergleichbar. Kleine n (NVDA n=12, V n=7 Test): Risiko-Linse,
keine Einzelfaktor-Attribution (kombinierter Kandidat). Bericht:
`experiments/20261213_a19a_rl_v7_a30b/reports/a19a_comparison_report.md`,
Haltedauer: `a19a_hold_context.md` + `results/a19a_hold_summary.csv`.
Tests: 197 passed (`cd rl_trader && python -m pytest -q`), 6 Experiment-Tests.