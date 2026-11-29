# Regime- & ATR-Analyse — Run `v7b_v6mid_1h`

## 1. Dateninventur

- val: present=True, missing=[]
- test: present=True, missing=[]

## 2. Kennzahlen je Ticker (rl_agent)

### val

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NVDA | -3.84 | 7.96 | 12 | 16.7 | 11.0 | 6 | 50.0 | 0 | 180 | -204 | -384 | 0.88 |
| V | 2.71 | 3.37 | 7 | 57.1 | 20.0 | 0 | 0.0 | 2 | 140 | 411 | 271 | 0.34 |
| GOOG | 4.38 | 3.00 | 8 | 50.0 | 17.9 | 4 | 50.0 | 1 | 120 | 558 | 438 | 0.22 |
| MSFT | -1.03 | 3.78 | 8 | 25.0 | 10.4 | 2 | 25.0 | 0 | 140 | 37 | -103 | 3.76 |
| AMZN | 7.85 | 3.13 | 9 | 55.6 | 15.2 | 1 | 11.1 | 2 | 170 | 955 | 785 | 0.18 |
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |

### test

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NVDA | -7.27 | 11.35 | 12 | 16.7 | 15.2 | 7 | 58.3 | 2 | 170 | -557 | -727 | 0.31 |
| V | -4.94 | 6.21 | 9 | 33.3 | 9.6 | 4 | 44.4 | 1 | 140 | -354 | -494 | 0.40 |
| GOOG | -2.72 | 5.43 | 11 | 36.4 | 8.5 | 3 | 27.3 | 2 | 190 | -82 | -272 | 2.32 |
| MSFT | 9.47 | 2.68 | 9 | 88.9 | 11.9 | 0 | 0.0 | 6 | 180 | 1127 | 947 | 0.16 |
| AMZN | 7.24 | 3.53 | 10 | 50.0 | 11.8 | 2 | 20.0 | 2 | 180 | 904 | 724 | 0.20 |
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |

## 3. NVDA: ATR-Perzentil-Verteilung (KO vs. Non-KO)

### val

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 3 | 1 | 0.333 | 10.7 | -18 |
| [0.25, 0.50) | 2 | 1 | 0.500 | 18.0 | -65 |
| [0.50, 0.75) | 6 | 3 | 0.500 | 9.3 | -15 |
| [0.75, 1.00) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.00, ∞) | 1 | 1 | 1.000 | 8.0 | -110 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 2 | 0 | 0.000 | 9.5 | -128 |
| [2.0, 3.0) | 4 | 4 | 1.000 | 9.8 | -110 |
| [3.0, ∞) | 6 | 2 | 0.333 | 12.3 | 52 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=6) | Non-KO (n=6) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.533 | 0.432 |
| entry_mr_ratio (mean) | 2.831 | 2.852 |
| min_ko_dist_atr (mean) | 1.446 | 1.267 |
| holding_bars (mean) | 12.167 | 9.833 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 3 | 1 | 0.333 | 12.3 | 11 |
| [0.25, 0.50) | 1 | 0 | 0.000 | 20.0 | 132 |
| [0.50, 0.75) | 3 | 2 | 0.667 | 15.3 | -112 |
| [0.75, 1.00) | 4 | 3 | 0.750 | 19.5 | -111 |
| [1.00, ∞) | 1 | 1 | 1.000 | 2.0 | -110 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [2.0, 3.0) | 5 | 2 | 0.400 | 17.2 | 11 |
| [3.0, ∞) | 7 | 5 | 0.714 | 13.9 | -112 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=7) | Non-KO (n=5) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.736 | 0.388 |
| entry_mr_ratio (mean) | 3.840 | 2.746 |
| min_ko_dist_atr (mean) | 1.291 | 1.074 |
| holding_bars (mean) | 16.429 | 13.600 |

## 3. V: ATR-Perzentil-Verteilung (KO vs. Non-KO)

### val

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 3 | 0 | 0.000 | 21.7 | 79 |
| [0.25, 0.50) | 1 | 0 | 0.000 | 30.0 | 219 |
| [0.50, 0.75) | 2 | 0 | 0.000 | 20.5 | -21 |
| [0.75, 1.00) | 1 | 0 | 0.000 | 4.0 | -141 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 2 | 0 | 0.000 | 20.5 | -21 |
| [1.0, 2.0) | 2 | 0 | 0.000 | 23.5 | 177 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 3 | 0 | 0.000 | 17.3 | -13 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=0) | Non-KO (n=7) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.000 | 0.380 |
| entry_mr_ratio (mean) | 0.000 | 2.342 |
| min_ko_dist_atr (mean) | 0.000 | 1.926 |
| holding_bars (mean) | 0.000 | 20.000 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 2 | 1 | 0.500 | 8.0 | -125 |
| [0.50, 0.75) | 4 | 2 | 0.500 | 9.2 | -13 |
| [0.75, 1.00) | 2 | 1 | 0.500 | 8.0 | -128 |
| [1.00, ∞) | 1 | 0 | 0.000 | 17.0 | 66 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 3 | 1 | 0.333 | 7.3 | -8 |
| [1.0, 2.0) | 1 | 0 | 0.000 | 1.0 | -146 |
| [2.0, 3.0) | 2 | 2 | 1.000 | 6.5 | -110 |
| [3.0, ∞) | 3 | 1 | 0.333 | 16.7 | -35 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=4) | Non-KO (n=5) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.700 | 0.674 |
| entry_mr_ratio (mean) | 2.220 | 2.019 |
| min_ko_dist_atr (mean) | 2.034 | 1.630 |
| holding_bars (mean) | 7.250 | 11.400 |

## 4. Regime-Linse & Schwellen-Hypothesen

1. V7A Gate (NVDA/V): gate_max_atr_pct 0.80→0.60; gate_min_ko_atr 1.0→1.5; gate_max_dist_atr 3.0→2.5.
2. V7B BE/Trail (NVDA/V): be_trigger_progress 0.50→0.33; trail_atr 1.0→0.75; be_fee_cover_usd 20→30.
3. V7C Kombination: verschärfte Gate-Schwellen + schnellerer BE/Trail + ticker-spezifischer Regime-Filter.

## 5. Lücken / Hinweise

- v6_mid_base-Run ist in `rl_trader/runs/` nicht vorhanden; Vergleich nutzt Report-Aggregate (A15).
- v7c-Run `v7c_v6mid_1h` hat keinen `eval/`-Ordner; OOT für NVDA/V liegt nicht vor.
- Stichproben klein (NVDA n=24 Trades Val+Test); Aussagen vorsichtig interpretieren.


## 6. Visualisierung

![KO-Verteilung nach ATR-Perzentil](v7_regime_atr_nvda_v.png)

Die Abbildung zeigt die Konzentration von KO-Trades im mittleren/hohen ATR-Perzentil bei NVDA und V (Risiko-Linse).
