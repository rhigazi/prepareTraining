# Regime- & ATR-Analyse — Run `v8a_v6mid_1h`

## 1. Dateninventur

- val: present=True, missing=[]
- test: present=True, missing=[]
- oot: present=True, missing=[]

## 2. Kennzahlen je Ticker (rl_agent)

### val

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| NVDA | -6.78 | 7.12 | 6 | 0.0 | 10.3 | 5 | 83.3 | 0 | 70 | -608 | -678 | 0.12 |
| MSFT | 1.81 | 2.00 | 4 | 50.0 | 20.5 | 2 | 50.0 | 0 | 60 | 241 | 181 | 0.25 |
| GOOG | 2.11 | 3.30 | 5 | 60.0 | 11.8 | 2 | 40.0 | 0 | 80 | 291 | 211 | 0.27 |
| V | 1.50 | 1.78 | 3 | 66.7 | 35.0 | 0 | 0.0 | 0 | 60 | 210 | 150 | 0.29 |

### test

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| NVDA | -0.65 | 4.55 | 4 | 25.0 | 25.8 | 3 | 75.0 | 0 | 50 | -15 | -65 | 3.30 |
| MSFT | 5.88 | 1.77 | 7 | 71.4 | 16.6 | 0 | 0.0 | 0 | 140 | 728 | 588 | 0.19 |
| GOOG | -3.61 | 5.28 | 7 | 28.6 | 14.9 | 2 | 28.6 | 0 | 120 | -241 | -361 | 0.50 |
| V | -5.45 | 5.96 | 6 | 16.7 | 7.7 | 2 | 33.3 | 0 | 100 | -445 | -545 | 0.22 |

### oot

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 3.76 | 9.63 | 30 | 40.0 | 26.0 | 8 | 26.7 | 0 | 520 | 896 | 376 | 0.58 |
| NVDA | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| MSFT | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| GOOG | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| V | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |

## 3. NVDA: ATR-Perzentil-Verteilung (KO vs. Non-KO)

### val

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 2 | 2 | 1.000 | 15.0 | -110 |
| [0.25, 0.50) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.50, 0.75) | 3 | 2 | 0.667 | 7.7 | -116 |
| [0.75, 1.00) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.00, ∞) | 1 | 1 | 1.000 | 9.0 | -110 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 6 | 5 | 0.833 | 10.3 | -113 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=5) | Non-KO (n=1) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.492 | 0.650 |
| entry_mr_ratio (mean) | 1.648 | 1.325 |
| min_ko_dist_atr (mean) | 1.535 | 0.502 |
| holding_bars (mean) | 11.200 | 6.000 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 2 | 1 | 0.500 | 19.0 | 77 |
| [0.25, 0.50) | 1 | 1 | 1.000 | 35.0 | -110 |
| [0.50, 0.75) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.75, 1.00) | 1 | 1 | 1.000 | 30.0 | -110 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 3 | 3 | 1.000 | 25.7 | -110 |
| [2.0, 3.0) | 1 | 0 | 0.000 | 26.0 | 265 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=3) | Non-KO (n=1) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.427 | 0.030 |
| entry_mr_ratio (mean) | 1.874 | 2.149 |
| min_ko_dist_atr (mean) | 1.328 | 2.866 |
| holding_bars (mean) | 25.667 | 26.000 |

### oot

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.50, 0.75) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.75, 1.00) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=0) | Non-KO (n=0) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.000 | 0.000 |
| entry_mr_ratio (mean) | 0.000 | 0.000 |
| min_ko_dist_atr (mean) | 0.000 | 0.000 |
| holding_bars (mean) | 0.000 | 0.000 |

## 3. V: ATR-Perzentil-Verteilung (KO vs. Non-KO)

### val

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.50, 0.75) | 2 | 0 | 0.000 | 31.0 | 49 |
| [0.75, 1.00) | 1 | 0 | 0.000 | 43.0 | 52 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 2 | 0 | 0.000 | 31.0 | 49 |
| [1.0, 2.0) | 1 | 0 | 0.000 | 43.0 | 52 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=0) | Non-KO (n=3) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.000 | 0.720 |
| entry_mr_ratio (mean) | 0.000 | 1.010 |
| min_ko_dist_atr (mean) | 0.000 | 2.250 |
| holding_bars (mean) | 0.000 | 35.000 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 1 | 1 | 1.000 | 1.0 | -110 |
| [0.50, 0.75) | 3 | 1 | 0.333 | 9.0 | -122 |
| [0.75, 1.00) | 1 | 0 | 0.000 | 1.0 | -115 |
| [1.00, ∞) | 1 | 0 | 0.000 | 17.0 | 45 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 3 | 2 | 0.667 | 10.0 | -58 |
| [1.0, 2.0) | 2 | 0 | 0.000 | 4.0 | -120 |
| [2.0, 3.0) | 1 | 0 | 0.000 | 8.0 | -130 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=2) | Non-KO (n=4) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.535 | 0.812 |
| entry_mr_ratio (mean) | 0.790 | 1.397 |
| min_ko_dist_atr (mean) | 2.163 | 1.001 |
| holding_bars (mean) | 6.500 | 8.250 |

### oot

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.50, 0.75) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.75, 1.00) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=0) | Non-KO (n=0) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.000 | 0.000 |
| entry_mr_ratio (mean) | 0.000 | 0.000 |
| min_ko_dist_atr (mean) | 0.000 | 0.000 |
| holding_bars (mean) | 0.000 | 0.000 |

## 4. Regime-Linse & Schwellen-Hypothesen

1. V7A Gate (NVDA/V): gate_max_atr_pct 0.80→0.60; gate_min_ko_atr 1.0→1.5; gate_max_dist_atr 3.0→2.5.
2. V7B BE/Trail (NVDA/V): be_trigger_progress 0.50→0.33; trail_atr 1.0→0.75; be_fee_cover_usd 20→30.
3. V7C Kombination: verschärfte Gate-Schwellen + schnellerer BE/Trail + ticker-spezifischer Regime-Filter.

## 5. Lücken / Hinweise

- v6_mid_base-Run ist in `rl_trader/runs/` nicht vorhanden; Vergleich nutzt Report-Aggregate (A15).
- v7c-Run `v7c_v6mid_1h` hat keinen `eval/`-Ordner; OOT für NVDA/V liegt nicht vor.
- Stichproben klein (NVDA n=24 Trades Val+Test); Aussagen vorsichtig interpretieren.
