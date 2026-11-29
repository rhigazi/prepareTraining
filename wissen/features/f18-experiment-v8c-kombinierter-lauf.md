---
type: Feature
title: Experiment V8C — Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail
description: V8C als isolierter Lauf auf Basis von v6_mid_base, der gezieltes MR-/KO-Gate (V8A) und späteren/moderateren BE/Trail-Schutz (V8B) kombiniert.
status: umgesetzt
priority: hoch
---

# Ziel

Testen und evaluieren von V8C (Kombination aus gezieltem Gate und späterem BE/Trail) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8c_v6mid_1h`, ohne bestehende Runs zu überschreiben.

# Umfang

- Kombination aus V8A (gezieltes MR-/KO-Gate) und V8B (späterer/moderaterer BE/Trail).
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.
- Reihenfolge: V8A → V8B → V8C sequenziell. env.py seriell.

# Aufgaben

- [A25: V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail](/aufgaben/a25-v8c-kombinierter-lauf.md)

# Stand

**Umgesetzt (A25.009).** Run `rl_trader/runs/v8c_v6mid_1h` (Training 100 Iter, Seed 42, `--variant v8c`; Eval val/test/oot). Report: [V8-Varianten](/rl_trader/reports/v8_variants_1h.md) (Abschnitt 6 V8C, Abschnitt 7 Vergleich, Abschnitt 8 Regime-Notiz, Abschnitt 9 Befund). Eval-Artefakte: `rl_trader/runs/v8c_v6mid_1h/eval/`. User Story: [US-4](/projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md). Vorgänger: A13–A24.

# Mechanik

V8C aktiviert Gate und späten BE/Trail gleichzeitig: 80x nur bei ausreichendem KO-Puffer; Downgrade 80→60 bei `entry_mr_ratio > 2.0`, Block ab ≥ 2.67 (Fallback 60→30); BE/Trail armiert erst ab **65 %** des Wegs zur Mitte, Cover **15 $**, Trail **1.5 ATR**. Zusätzlich läuft die `risk_cycle`-Diagnose (Verlust-/KO-Serien, Bars seit Equity-Peak) mit, greift aber **nicht blockierend** ein. KO- und Mid-Target-Vorrang bleiben strikt, der Trail ist monoton.

Wichtig: Im Eval-Ergebnis ist V8C **numerisch identisch zu V8**, weil V8 Gate und späten BE/Trail bereits vollständig enthielt; V8C ergänzt nur die diagnostischen `risk_cycle`-Zähler. Der Unterschied zu V8B ist mechanisch: V8B hat kein Gate (alle Trades 80x), V8C stutzt 38/53 Test-Trades auf 60x und blockt 29 Einstiege.

# Kernergebnisse (rl_agent)

| Split (Serien) | Return | MaxDD | Trades | Win-Rate | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | lev_gated | lev_blocked | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val (8) | +0.85 % | 2.57 % | 38 | 50.0 % | 11 | 28.9 % | 10 | 13 | 6 | 28 | 27 | +682.81 | 0.49 |
| Test (8) | −1.85 % | 4.10 % | 53 | 43.4 % | 12 | 22.6 % | 10 | 20 | 10 | 38 | 29 | −1483.45 | 1.73 |
| OOT (1, AAPL) | +6.92 % | 7.46 % | 32 | 50.0 % | 7 | 21.9 % | 8 | 14 | 5 | 23 | 22 | +691.52 | 0.45 |

Test-Details: Gross −543.45 $, Fees 940 $, Scheine 60x:38 / 80x:15, Größen 50 %:53; schlechtester Ticker-MaxDD 5.65 % (JPM). Exit-Verteilung Test: `close` 20 / `knockout` 12 / `mid_target` 10 / `be_stop` 10 / `eod` 1.

**Test je Ticker:** MSFT **−2.47 %** / −246.65 $ / 1 KO / **3 BE-Stops**; NVDA **−1.53 %** / −152.57 $ / **3/4 KOs (75.0 %)** / 10 Blocks; GOOG **−3.47 %** / −346.86 $ / 2 KOs / 5 Blocks; V **−4.20 %** / −419.51 $ / **1 KO** / 4 Blocks; JPM −4.47 % / −447.32 $; AMZN +0.85 % / +85.11 $; DIA +0.31 % / +30.70 $; JNJ +0.14 % / +13.66 $.

**Wirkung:** Das Kernziel „MaxDD/KO senken“ ist erreicht — Test-MaxDD **4.10 %** (schlechtester Ticker 5.65 %) und KO-Rate **22.6 %** gegenüber v6_mid_base (MaxDD 5.95 %, KO-Rate 40.9 %, Test 6 Serien). Der Ertrag leidet jedoch: Test **−1.85 % / −1483.45 $** (Gross −543.45 $, Fee/Gross 1.73), OOT **+6.92 % / +691.52 $** / MaxDD 7.46 %. Das Gate blockt 29 von 53 Test-Einstiegen und stuft 38 weitere auf 60x herab; nur 15 Trades laufen auf 80x. NVDA bleibt trotz 10 Blocks mit 75 % KO-Rate der Problemfall, weil die vier verbleibenden Trades hochvolatil sind (KO-`entry_atr_pct` 0.427 vs. 0.030 Non-KO, `min_ko_dist_atr` 1.328 vs. 2.866).

**Vergleich (Test / OOT-Netto):** v6_mid_base −2.02 % / −1211 $ (6 Serien) bzw. OOT +11.93 % / 3579 $ (3 Ticker); V7A −1.10 % / −878 $ bzw. +13.90 % / 1390 $; V7B +0.16 % / +127 $ bzw. +25.59 % / 2559 $; V7C −0.99 % / −596 $ bzw. +6.03 % / 1809 $ (3 Ticker); V8 −1.85 % / −1483 $ bzw. +6.92 % / 692 $; V8A −1.97 % / −1577 $ bzw. +3.76 % / 376 $; V8B −0.29 % / −234 $ bzw. +21.04 % / 2104 $; **V8C −1.85 % / −1483 $ bzw. +6.92 % / 692 $** (identisch zu V8).

# Belege

- Report: `rl_trader/reports/v8_variants_1h.md` (Abschnitt 6 V8C, Abschnitt 7 Vergleich, Abschnitt 8 Regime-Notiz, Abschnitt 9 Befund)
- Pflicht-Dokumentation: `rl_trader/reports/abschlussbericht.md` (Experiment F18, Figur `reports/figures/f18_v8c_net_by_ticker.png`)
- Chart-Spec/Generator: `rl_trader/generate_experiment_charts.py` (`F18`, `f18_v8c_net_by_ticker`)
- Daten: `rl_trader/runs/v8c_v6mid_1h/eval/eval_metrics.json`, `by_ticker_{val,test,oot}.csv`, `by_timeframe_{val,test,oot}.csv`, `trades_*`, `eval_report.md`
- Regime-/ATR-Analyse (read-only): `analyze_regime_atr.py --run-name v8c_v6mid_1h --splits test`
