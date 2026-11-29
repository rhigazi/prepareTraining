# V7: Drei Varianten auf v6_mid_base (1Hour, ml4t)

## 1. Ziel & Basis

Basis: `v6_mid_base` (Einstieg→Gegenextrem-Mitte, 1Hour, ml4t): OOT **+11.93 %** / Net **3579 $** / MaxDD 12.18 % / KOs 83 (45.4 %) / Test **-2.02 %**. Referenz `v2_ml4t_final`: OOT +6.80 % / 2039 $.

Drei Varianten sollen KO-Rate/MaxDD senken und den Testsplit entlasten, ohne den OOT-Ertrag unnötig zu opfern.

## 2. Varianten

| Variante | Mechanismus | Flags |
|---|---|---|
| v7a_atr_regime_gate | ATR-/Regime-Gating vor Einstieg: 80x nur bei ausreichendem KO-Puffer (KO-Distanz/ATR ≥ 1.0) und keinem überhitzten/erratischen Regime (atr_pct ≤ 0.8, \|dist80\| ≤ 3.0); sonst 60x/30x oder kein Trade | `--variant v7a --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0` |
| v7b_mid_breakeven_trail | Break-Even-/Trailing-Schutz Richtung Mitte (ab 50 % Weg, Cover 20 $, Trail 1.0 ATR) | `--variant v7b --be-fee-cover-usd 20 --trail-atr 1.0` |
| v7c_combined_gate_be | Kombination aus V7A + V7B | `--variant v7c` + beide Flag-Sets |

Gemeinsam: 1Hour, ml4t, V6-Mitte, BC-Warmstart + Anchor, 100 Iterationen, Seed 42. Bestehende Runs unverändert.

## 3. Ergebnisse (Test, 6 Serien)

| Metrik | v6_mid_base | v7a | v7b | v7c |
|---|---:|---:|---:|---:|
| Return | -2.02 % | -0.17 % | **+0.49 %** | -0.17 % |
| MaxDD | 5.95 % | 4.75 % | 4.89 % | **4.75 %** |
| Trades | 66 | 61 | 65 | 61 |
| Win-Rate | 34.8 % | 54.1 % | 49.2 % | **54.1 %** |
| Ø Hold | 15.2 | 15.5 | 12.7 | 15.5 |
| KOs | 27 (40.9 %) | 13 (21.3 %) | 18 (27.7 %) | **13 (21.3 %)** |
| Fees $ | 1050 | 1090 | 1120 | 1090 |
| Gross $ | -161 | 986 | 1417 | 986 |
| Net $ | -1211 | -104 | **+297** | -104 |
| Fee/Gross | 6.51 | 1.11 | 0.79 | 1.11 |
| Mid-Exits | 13 (19.7 %) | 9 (14.8 %) | 9 (13.8 %) | 9 (14.8 %) |
| BE-Stops | 0 | 19 (31.1 %) | 19 (29.2 %) | 19 (31.1 %) |
| Scheine | 80x:66 | 60x:47 / 80x:14 | 80x:65 | 60x:47 / 80x:14 |

## 4. Ergebnisse (OOT, 3 Serien: AAPL, NVDA, MSFT)

| Metrik | v6_mid_base | v7a | v7b | v7c |
|---|---:|---:|---:|---:|
| Return | **+11.93 %** | +7.67 % | +10.44 % | +7.67 % |
| MaxDD | 12.18 % | **8.56 %** | 10.58 % | **8.56 %** |
| Trades | 183 | 171 | 182 | 171 |
| Win-Rate | 32.2 % | 46.2 % | 41.8 % | 46.2 % |
| Ø Hold | 18.2 | 16.1 | 14.5 | 16.1 |
| KOs | 83 (45.4 %) | 70 (40.9 %) | 79 (43.4 %) | 70 (40.9 %) |
| Fees $ | 2830 | 2720 | 2850 | 2720 |
| Gross $ | 6409 | 5020 | 5981 | 5020 |
| Net $ | **3579** | 2300 | 3131 | 2300 |
| Fee/Gross | 0.44 | 0.54 | 0.48 | 0.54 |
| Mid-Exits | 47 (25.7 %) | 29 (17.0 %) | 29 (15.9 %) | 29 (17.0 %) |
| BE-Stops | 0 | 43 (25.1 %) | 43 (23.6 %) | 43 (25.1 %) |
| Scheine | 80x:183 | 60x:129 / 80x:42 | 80x:182 | 60x:129 / 80x:42 |

**OOT je Ticker (Net $):**

| Ticker | v6_mid_base | v7a | v7b | v7c |
|---|---:|---:|---:|---:|
| AAPL | +1726 | +1596 | +1125 | +1596 |
| NVDA | +52 | -156 | -245 | -156 |
| MSFT | +1801 | +860 | **+2251** | +860 |

## 5. Vergleich (OOT)

| Variante | Return | Net $ | MaxDD | KOs | KO-Rate | Test Return |
|---|---:|---:|---:|---:|---:|---:|
| v2_ml4t (Legacy) | +6.80 % | 2039 | 6.02 % | 9 | 15.0 % | — |
| v6_mid_base | **+11.93 %** | **3579** | 12.18 % | 83 | 45.4 % | -2.02 % |
| v7a (Gate) | +7.67 % | 2300 | **8.56 %** | 70 | 40.9 % | -0.17 % |
| v7b (BE/Trail) | +10.44 % | 3131 | 10.58 % | 79 | 43.4 % | **+0.49 %** |
| v7c (Kombi) | +7.67 % | 2300 | **8.56 %** | 70 | 40.9 % | -0.17 % |

## 6. Regime-/Fehler-Notiz (NVDA, GOOG, V)

- **NVDA:** In allen Varianten der schwächste Ticker (OOT Net: v6 +52, v7a -156, v7b -245, v7c -156). KO-Rate 53.7–55.4 %. NVDA profitiert weder von BE/Trail noch vom Gate — separate Regime-Analyse (Volatilitäts-Regime, ATR-Perzentil) nötig.
- **GOOG (Test):** v7c/v7a reduzieren KOs (GOOG 4 vs. 7 in v6), aber Net bleibt negativ (-138). V7b verbessert Win-Rate (46.2 %).
- **V (Test):** V bleibt der größte Verlierer (Net -555 in v7c, -629 in v7b). Hohe KO-Rate, niedriger entry_atr_pct. Regime-Filter für V (niedriger ATR, hoher Hold) empfohlen.

## 8. Isolierte V7B-Verifikation (A17, Run `v7b_v6mid_1h`)

Isolierter Lauf mit `be_trail=True`, `lev_gate=False` auf Basis von `v6_mid_base`
(1Hour, ml4t, 200 $, 10 $/Order, Seed 42, 100 Iterationen). Run-Ordner:
`rl_trader/runs/v7b_v6mid_1h` (Train- + Eval-Artefakte, inkl. `eval_metrics.json`,
`by_ticker_*`, `trades_*`). Eval-Splits: val / test / oot (OOT-Ticker = AAPL).

**Aggregat (rl_agent):**

| Split | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | Fees $ | Gross $ | Net $ | Fee/Gross | BE-Armed | BE-Stops | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Val | +2.20 % | 3.37 % | 62 | 43.5 % | 15.4 | 18 | 29.0 % | 9 | 1060 | 2819 | 1759 | 0.38 | 19 | 11 | 80x:62 |
| Test | +0.16 % | 4.92 % | 73 | 45.2 % | 12.8 | 22 | 30.1 % | 9 | 1240 | 1367 | 127 | 0.91 | 32 | 23 | 80x:73 |
| OOT (AAPL) | +25.59 % | 6.41 % | 33 | 54.5 % | 20.5 | 8 | 24.2 % | 7 | 580 | 3139 | 2559 | 0.18 | 16 | 10 | 80x:33 |

**Test je Ticker (Net $, rl_agent):** AMZN +724, DIA -121, GOOG -272, JNJ +276,
JPM -207, MSFT +947, NVDA -727, V -494. KOs: NVDA 7/12 (58.3 %), V 4/9 (44.4 %),
GOOG 3/11 (27.3 %).

**Regime-/Fehler-Notiz (NVDA, GOOG, V):** NVDA bleibt der schwächste Ticker
(Test Net -727 $, KO-Rate 58.3 %, Win-Rate 16.7 %) — BE/Trail greift hier zu spät
bzw. der Hebel von 80x ohne Gate trifft NVDA-Regime voll. V: Test Net -494 $,
KO-Rate 44.4 %. GOOG: Test Net -272 $, Win-Rate 36.4 %. Der Break-Even/Trail-Schutz
verbessert den Testsplit insgesamt (+0.16 %, Net +127 $) und den OOT-AAPL-Ertrag
(+25.59 %, Net +2559 $, MaxDD 6.41 %), senkt aber nicht die NVDA/V-KO-Raten
ausreichend — separate Regime-/Volatilitätsanalyse (ATR-Perzentil) für NVDA und V
empfohlen, analog zur V7A-Empfehlung.

**Vergleich vs. v6_mid_base:** V7B isoliert (be_trail) hält den OOT-AAPL-Ertrag
hoch (+25.59 % vs. v6 +11.93 % im Gesamt-OOT-Bericht, hier OOT=AAPL-only) bei
niedrigerem MaxDD (6.41 % vs. 12.18 %) und 10 BE-Stops (30.3 % der OOT-Trades);
Testsplit dreht ins Plus (+0.16 %, Net +127 $ vs. -2.02 % / -1211 $ in der
A15-Auswertung). BE-Arming 16/33 OOT-Trades (48.5 %). Lev-Gate inaktiv
(lev_gated=0, lev_blocked=0) wie konfiguriert.

## 7. Fazit

- **V7b (Break-Even/Trail)** ist die beste V7-Variante: Testsplit dreht ins Plus (+0.49 %), OOT +10.44 % (Net 3131 $), MaxDD 10.58 %, BE-Stops 23.6 % (43 Trades). MSFT besonders stark (+22.51 % / 2251 $).
- **V7a/V7c (Gate)** senken MaxDD (8.56 %) und KOs (40.9 %), aber OOT-Return sinkt deutlich (+7.67 %, Net 2300 $). Das Gate blockiert zu viele profitable 80x-Setups.
- **Keine Variante übertrifft v6_mid_base** auf OOT-Netto (+11.93 % / 3579 $), aber V7b verbessert Testsplit und MaxDD.
- **Empfehlung:** V7b (BE/Trail) als Basis für weitere Iterationen; Gate-Schwellen neu kalibrieren (weniger restriktiv); NVDA-spezifische Regime-Analyse; Testsplit-Diagnose für V und GOOG.

Quelle: `rl_trader/runs/v7a_atr_regime_gate/eval/`, `v7b_mid_breakeven_trail/eval/`, `v7c_combined_gate_be/eval/`.

## 9. Isolierte V7A-Verifikation (A16, Run `v7a_v6mid_1h`)

Isolierter Lauf mit `lev_gate=True`, `be_trail=False` auf Basis von `v6_mid_base`
(1Hour, ml4t, 200 $, 10 $/Order, Seed 42, 100 Iterationen). Run-Ordner:
`rl_trader/runs/v7a_v6mid_1h` (Train- + Eval-Artefakte, inkl. `eval_metrics.json`,
`by_ticker_*`, `trades_*`). Eval-Splits: val / test / oot (OOT-Ticker = AAPL).

**Aggregat (rl_agent):**

| Split | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | Fees $ | Gross $ | Net $ | Fee/Gross | BE-Armed | BE-Stops | Scheine | lev_gated | lev_blocked | lev_gated_rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | +1.87 % | 3.86 % | 58 | 43.1 % | 23.4 | 16 | 27.6 % | 14 | 1000 | 2498 | 1498 | 0.40 | 0 | 0 | 60x:46 / 80x:12 | 46 | 0 | 79.3 % |
| Test | -1.10 % | 5.10 % | 70 | 37.1 % | 19.2 | 23 | 32.9 % | 18 | 1170 | 292 | -878 | 4.01 | 0 | 0 | 60x:55 / 80x:15 | 55 | 0 | 78.6 % |
| OOT (AAPL) | +13.90 % | 6.49 % | 38 | 36.8 % | 28.0 | 15 | 39.5 % | 12 | 610 | 2000 | 1390 | 0.30 | 0 | 0 | 60x:26 / 80x:12 | 26 | 0 | 68.4 % |

**Test je Ticker (Net $, rl_agent):** AMZN +466, DIA -336, GOOG -798, JNJ -195,
JPM -284, MSFT +1490, NVDA -675, V -546. KOs: NVDA 7/10 (70.0 %), GOOG 5/11
(45.5 %), V 3/9 (33.3 %), MSFT 0/8 (0 %).

**Val je Ticker (Net $, rl_agent):** AMZN +543, DIA -151, GOOG +254, JNJ +928,
JPM +117, MSFT -159, NVDA +196, V -229. KOs: NVDA 5/12 (41.7 %), MSFT 4/8
(50.0 %), V 0/6 (0 %).

**Regime-/Fehler-Notiz (NVDA, GOOG, V):** NVDA bleibt der schwächste Ticker
(Test Net -675 $, KO-Rate 70.0 %, Win-Rate 10.0 %, 9/10 Trades auf 60x, 7 KOs
auf 60x) — das Gate senkt den Hebel nur dort, wo es auslöst, aber NVDA-Trades
laufen überwiegend auf 60x und werden trotzdem geknockt; Regime-/Volatilitäts-
Analyse (ATR-Perzentil) für NVDA nötig. GOOG: Test Net -798 $, KO-Rate 45.5 %,
Win-Rate 18.2 %, 10/11 auf 60x, 5 KOs. V: Test Net -546 $, KO-Rate 33.3 %,
Win-Rate 33.3 %, 8/9 auf 60x, 3 KOs. Das Gate reduziert die 80x-Nutzung
(21.4 % Test) und senkt MaxDD (Test 5.10 %, OOT 6.49 %) gegenüber v6_mid_base
(OOT 12.18 %), aber der Netto-Ertrag auf OOT-AAPL bleibt hinter dem
v6_mid_base-Aggregat zurück. BE-Stops 0 wie konfiguriert (be_trail=False);
lev_blocked=0 (kein Trade vollständig blockiert — Fallback 60→30 immer greift).

**Vergleich vs. v6_mid_base:** V7A isoliert (lev_gate) verbessert den Testsplit
(-1.10 % vs. -2.02 %, Net -878 $ vs. -1211 $) und senkt MaxDD (Test 5.10 %,
OOT 6.49 %) sowie KO-Rate (Test 32.9 %, OOT 39.5 %). OOT-AAPL-Ertrag +13.90 %
(Net +1390 $, 38 Trades) liegt über der A15-v7a-Aggregat-Auswertung (+7.67 %,
Net 2300 $, 3 Ticker) auf AAPL-Basis, ist aber nicht direkt vergleichbar mit
dem v6_mid_base-OOT-Aggregat (+11.93 %, Net 3579 $, 3 Ticker AAPL/NVDA/MSFT),
da OOT hier nur AAPL umfasst. Lev-Gate aktiv: lev_gated 55 Test (78.6 %) /
26 OOT (68.4 %), lev_blocked=0, Fallback 60x (78.6 % Test) / 80x (21.4 % Test).

Quelle: `rl_trader/runs/v7a_v6mid_1h/` (train_meta.json, eval/eval_metrics.json,
eval/eval_report.md, by_ticker_*.csv, trades_*_rl_agent.csv).