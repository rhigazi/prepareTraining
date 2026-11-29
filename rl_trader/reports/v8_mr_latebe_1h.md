# V8: Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz (v8_mr_latebe_1h)

## 1. Ziel & Basis

Basis: `v6_mid_base` (Einstieg→Gegenextrem-Mitte, 1Hour, ml4t): OOT **+11.93 %** / Net **3579 $** / MaxDD 12.18 % / KOs 83 (45.4 %) / Test **-2.02 %**. V8 verengt das Hebel-/Regime-Gate auf extreme Mean-Reversion-Spitzen (`entry_mr_ratio` / KO-Puffer) statt pauschal auf `atr_pct` und verschiebt Break-Even/Trailing später/weniger aggressiv, um KO-Rate bei NVDA/GOOG/V zu senken und MSFT-Gewinner weniger stark zu begrenzen.

Mechanismus: `80x` nur bei ausreichendem KO-Puffer und nicht extremem `entry_mr_ratio` (Downgrade 80→60 wenn `entry_mr_ratio > gate_max_mr_ratio=2.0`; Block ohne Fallback ab `entry_mr_ratio >= gate_block_mr_ratio=2.67`). BE/Trail später armen (`be_trigger_progress=0.65`), moderaterer Cover (`be_fee_cover_usd=15.0`), weiterer Trail (`trail_atr=1.5`).

Gemeinsam: 1Hour, ml4t, V6-Mitte, BC-Warmstart 20k/8 Epochen + Anchor 0.5, 100 Iterationen, Seed 42. Run-Ordner `rl_trader/runs/v8_mr_latebe_1h` (Train- + Eval-Artefakte). Eval-Splits: val / test / oot (OOT-Ticker = AAPL).

## 2. Ergebnisse (rl_agent)

### Val (8 Serien)

| Metrik | Wert |
|---|---:|
| Return | +0.85 % |
| MaxDD | 2.57 % |
| Trades | 38 |
| Win-Rate | 50.0 % |
| Ø Hold | 20.5 |
| KOs | 11 (28.9 %) |
| Fees $ | 650 |
| Gross $ | 1333 |
| Net $ | 683 |
| Fee/Gross | 0.49 |
| Mid-Exits | 10 (26.3 %) |
| BE-Armed | 13 |
| BE-Stops | 6 (15.8 %) |
| Scheine | 60x:28 / 80x:10 |
| Größen | 50 %:38 |
| lev_gated | 28 (73.7 %) |
| lev_blocked | 27 (71.1 %) |

### Test (8 Serien)

| Metrik | Wert |
|---|---:|
| Return | -1.85 % |
| MaxDD | 4.10 % |
| Trades | 53 |
| Win-Rate | 43.4 % |
| Ø Hold | 15.8 |
| KOs | 12 (22.6 %) |
| Fees $ | 940 |
| Gross $ | -543 |
| Net $ | -1483 |
| Fee/Gross | 1.73 |
| Mid-Exits | 10 (18.9 %) |
| BE-Armed | 20 |
| BE-Stops | 10 (18.9 %) |
| Scheine | 60x:38 / 80x:15 |
| Größen | 50 %:53 |
| lev_gated | 38 (71.7 %) |
| lev_blocked | 29 (54.7 %) |

### OOT (AAPL)

| Metrik | Wert |
|---|---:|
| Return | +6.92 % |
| MaxDD | 7.46 % |
| Trades | 32 |
| Win-Rate | 50.0 % |
| Ø Hold | 19.7 |
| KOs | 7 (21.9 %) |
| Fees $ | 570 |
| Gross $ | 1262 |
| Net $ | 692 |
| Fee/Gross | 0.45 |
| Mid-Exits | 8 (25.0 %) |
| BE-Armed | 14 |
| BE-Stops | 5 (15.6 %) |
| Scheine | 60x:23 / 80x:9 |
| Größen | 50 %:32 |
| lev_gated | 23 (71.9 %) |
| lev_blocked | 22 (68.8 %) |

## 3. Test je Ticker (Net $, rl_agent)

| Ticker | Net $ | KOs | Win-Rate |
|---|---:|---:|---:|
| AMZN | +85 | 3/8 | 37.5 % |
| DIA | +31 | 0/6 | 66.7 % |
| GOOG | -347 | 2/8 | 25.0 % |
| JNJ | +14 | 1/7 | 57.1 % |
| JPM | -447 | 1/7 | 42.9 % |
| MSFT | -247 | 1/7 | 57.1 % |
| NVDA | -153 | 3/4 | 25.0 % |
| V | -420 | 1/6 | 33.3 % |

## 4. Vergleich vs. v6_mid_base / V7

| Variante | OOT Return | OOT Net $ | OOT MaxDD | OOT KOs | Test Return | Test Net $ |
|---|---:|---:|---:|---:|---:|---:|
| v6_mid_base | +11.93 % | 3579 | 12.18 % | 83 (45.4 %) | -2.02 % | -1211 |
| v7a (Gate) | +7.67 % | 2300 | 8.56 % | 70 (40.9 %) | -0.17 % | -104 |
| v7b (BE/Trail) | +10.44 % | 3131 | 10.58 % | 79 (43.4 %) | +0.49 % | +297 |
| v7c (Kombi) | +7.67 % | 2300 | 8.56 % | 70 (40.9 %) | -0.17 % | -104 |
| **v8 (MR-Gate+late BE)** | **+6.92 %** | **692** | **7.46 %** | **7 (21.9 %)** | **-1.85 %** | **-1483** |

## 5. Regime-/Fehler-Notiz (NVDA, GOOG, V)

- **NVDA:** Test Net -153 $, 3/4 KOs (75 %), Win-Rate 25 %. V8-Gate blockt NVDA (lev_blocked 29 im Test), aber die verbleibenden Trades bleiben volatil. Das gezielte MR-Gate reduziert die KO-Rate nicht ausreichend für NVDA — separate Regime-Analyse (ATR-Perzentil, Volatilitäts-Regime) weiterhin nötig.
- **GOOG (Test):** Net -347 $, 2/8 KOs (25 %), Win-Rate 25 %. Besser als NVDA, aber Net negativ; V8 reduziert KOs gegenüber V6 (GOOG 7→2), aber Gewinne fehlen.
- **V (Test):** Net -420 $, 1/6 KOs (16.7 %), Win-Rate 33.3 %. KO-Rate gesenkt, aber Net negativ; V profitiert vom Gate, nicht vom späteren BE/Trail.
- **MSFT:** Test Net -247 $ (vs. v7b +947 $). Das spätere Arming (0.65) und der weitere Trail (1.5) begrenzen MSFT-Gewinner weniger stark, aber der gezielte MR-Gate blockt viele MSFT-Einstiege (lev_blocked 29). V8 verliert den MSFT-Upside aus V7b.

## 6. Fazit

- V8 senkt die KO-Rate deutlich (OOT 21.9 % vs. v6 45.4 %, v7c 40.9 %) und den MaxDD (OOT 7.46 % vs. v6 12.18 %).
- Der OOT-Netto-Ertrag bricht ein (+6.92 % / 692 $ vs. v6 +11.93 % / 3579 $): Das Gate ist zu restriktiv (lev_blocked 22/32 OOT-Trades), blockt profitable 80x-Setups.
- Testsplit bleibt negativ (-1.85 % / -1483 $), schlechter als v7b (+0.49 % / +297 $).
- **Empfehlung:** Gate-Schwellen neu kalibrieren (gate_block_mr_ratio anheben, z. B. 3.0+), um weniger profitable Setups zu blocken; V7b (BE/Trail) bleibt die beste V7-Basis. V8-Idee (gezieltes MR-Gate) wirkt, aber Schwellen zu streng.

Quelle: `rl_trader/runs/v8_mr_latebe_1h/eval/` (eval_metrics.json, by_ticker_*, trades_*). Lernkurve: `rl_trader/runs/v8_mr_latebe_1h/learning_curve.png`.

![Learning Curve](../runs/v8_mr_latebe_1h/learning_curve.png)
