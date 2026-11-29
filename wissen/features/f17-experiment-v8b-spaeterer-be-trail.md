---
type: Feature
title: Experiment V8B — Späterer/Moderaterer Break-Even- & Trailing-Schutz
description: V8B als isolierter Lauf auf Basis von v6_mid_base mit späterem/moderaterem BE/Trail-Schutz, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes BE/Trail unnötig zu begrenzen.
status: umgesetzt
priority: hoch
---

# Ziel

Implementieren, testen und evaluieren von Experiment V8B auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8b_v6mid_1h`, um Rückläufer abzusichern, ohne Gewinner wie MSFT durch zu frühes Break-Even/Trailing unnötig zu begrenzen.

# Umfang

- BE/Trail: `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`; `lev_gate=False`.
- Strikter KO-Vorrang und Mid-Target-Vorrang, monotoner Trail.
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, GOOG, V) mit Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, BE-Armed, Fees, Gross, Net, Fee/Gross, Schein-Verteilung.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.

# Aufgaben

- [A24: V8B: Späterer BE/Trail-Schutz](/aufgaben/a24-v8b-spaeterer-be-trail.md)

# Stand

**Umgesetzt (A24).** Run `rl_trader/runs/v8b_v6mid_1h` (Training 100 Iter, Seed 42, + Eval val/test/oot). Report: [V8-Varianten](/rl_trader/reports/v8_variants_1h.md) (Abschnitt 5). Eval-Artefakte: `rl_trader/runs/v8b_v6mid_1h/eval/`. User Story: [US-3](/projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md). Vorgänger: A13–A23.

# Mechanik

V8B nutzt die vorhandene BE/Trail-Infrastruktur ohne Gate und verschiebt nur den Schutz: Arming erst ab **65 %** des Wegs zur Mitte (statt 50 %), Fee-Cover **15 $** (statt 20 $), Trail **1.5 ATR** (statt 1.0). KO- und Mid-Target-Vorrang bleiben strikt, der Trail ist monoton. Alle Trades laufen ohne Hebel-Gate auf 80x; es gibt keine `lev_gated`/`lev_blocked`-Zähler.

# Kernergebnisse (rl_agent)

| Split (Serien) | Return | MaxDD | Trades | Win-Rate | KOs | KO-Rate | BE-Armed | BE-Stops | Net $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val (8) | +1.69 % | 4.16 % | 66 | 39.4 % | 20 | 30.3 % | 12 | 5 | +1349.51 |
| Test (8) | −0.29 % | 5.35 % | 79 | 40.5 % | 25 | 31.6 % | 27 | 10 | −234.14 |
| OOT (1, AAPL) | +21.04 % | 11.53 % | 39 | 43.6 % | 11 | 28.2 % | 13 | 4 | +2103.90 |

**Test je Ticker:** MSFT **+11.11 %** / +1110.54 $ / 0 KOs; NVDA **−11.85 %** / −1185.44 $ / 6 KOs; GOOG **−5.36 %** / −535.87 $ / 6 KOs; V **−4.64 %** / −464.34 $ / 4 KOs; AMZN +8.22 % / +821.54 $; JNJ +2.83 %; DIA −0.61 %; JPM −2.02 %.

**Wirkung:** Die BE-Stop-Quote sinkt gegenüber V7B von 23/73 (31.5 %) auf 10/79 (12.7 %); MSFT-Upside steigt (+1110.54 $ vs. +947 $), aber NVDA verliert deutlich mehr (−1185.44 $ vs. −727 $) und der OOT-MaxDD liegt mit 11.53 % über V7B (6.41 %). Der späte Schutz hilft Trendläufen und schadet volatilen Regimen.

**Vergleich (Test / OOT-Netto):** v6_mid_base −2.02 % / −1211 $ (6 Serien) bzw. OOT +11.93 % / 3579 $ (3 Ticker); V7A −1.10 % / −878 $ bzw. +13.90 % / 1390 $; V7B +0.16 % / +127 $ bzw. +25.59 % / 2559 $; V7C −0.99 % / −596 $ bzw. +6.03 % / 1809 $ (3 Ticker); V8 −1.85 % / −1483 $ bzw. +6.92 % / 692 $; V8A −1.97 % / −1577 $ bzw. +3.76 % / 376 $; **V8B −0.29 % / −234 $ bzw. +21.04 % / 2104 $**.

# Belege

- Report: `rl_trader/reports/v8_variants_1h.md` (Abschnitt 5 V8B, Abschnitt 6 Vergleich, Abschnitt 7 Regime-Notiz, Abschnitt 8 Befund)
- Pflicht-Dokumentation: `rl_trader/reports/abschlussbericht.md` (Experiment F17, Figur `reports/figures/f17_v8b_net_by_ticker.png`)
- Chart-Spec/Generator: `rl_trader/generate_experiment_charts.py` (`F17`, `f17_v8b_net_by_ticker`)
- Daten: `rl_trader/runs/v8b_v6mid_1h/eval/eval_metrics.json`, `by_ticker_{val,test,oot}.csv`, `by_timeframe_{val,test,oot}.csv`, `trades_*`, `eval_report.md`
- Regime-/ATR-Analyse (read-only): `analyze_regime_atr.py --run-name v8b_v6mid_1h --splits test`
