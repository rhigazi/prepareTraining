# Regime- & ATR-Analyse — Run `a19a_v7b_1h`

## 1. Dateninventur

- val: present=True, missing=[]
- test: present=True, missing=[]
- oot: present=True, missing=[]

## 2. Kennzahlen je Ticker (rl_agent)

### val

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NVDA | -2.81 | 7.00 | 14 | 42.9 | 9.3 | 5 | 35.7 | 4 | 230 | -51 | -281 | 4.49 |
| V | -0.07 | 2.35 | 5 | 80.0 | 10.0 | 0 | 0.0 | 2 | 100 | 93 | -7 | 1.08 |
| GOOG | 1.90 | 1.74 | 9 | 77.8 | 9.0 | 1 | 11.1 | 4 | 170 | 360 | 190 | 0.47 |
| MSFT | -6.00 | 7.14 | 9 | 22.2 | 9.4 | 4 | 44.4 | 2 | 140 | -460 | -600 | 0.30 |
| AMZN | 8.97 | 1.97 | 8 | 75.0 | 13.4 | 1 | 12.5 | 2 | 150 | 1047 | 897 | 0.14 |
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |

### test

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NVDA | -0.60 | 3.49 | 12 | 58.3 | 10.8 | 1 | 8.3 | 5 | 230 | 170 | -60 | 1.35 |
| V | -4.29 | 4.98 | 7 | 42.9 | 8.7 | 2 | 28.6 | 2 | 120 | -309 | -429 | 0.39 |
| GOOG | -8.13 | 8.54 | 13 | 30.8 | 10.4 | 4 | 30.8 | 3 | 220 | -593 | -813 | 0.37 |
| MSFT | 6.63 | 1.99 | 10 | 90.0 | 7.3 | 0 | 0.0 | 7 | 200 | 863 | 663 | 0.23 |
| AMZN | 4.82 | 3.28 | 11 | 63.6 | 9.2 | 2 | 18.2 | 2 | 200 | 682 | 482 | 0.29 |
| AAPL | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |

### oot

| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NVDA | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| V | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| GOOG | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| MSFT | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| AMZN | 0.00 | 0.00 | 0 | 0.0 | 0.0 | 0 | 0.0 | 0 | 0 | 0 | 0 | 0.00 |
| AAPL | 1.24 | 11.80 | 38 | 50.0 | 11.8 | 9 | 23.7 | 12 | 670 | 794 | 124 | 0.84 |

## 3. NVDA: ATR-Perzentil-Verteilung (KO vs. Non-KO)

### val

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 3 | 1 | 0.333 | 9.7 | 20 |
| [0.25, 0.50) | 3 | 0 | 0.000 | 10.0 | 63 |
| [0.50, 0.75) | 6 | 4 | 0.667 | 10.2 | -71 |
| [0.75, 1.00) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.00, ∞) | 2 | 0 | 0.000 | 5.0 | -54 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 1 | 0 | 0.000 | 2.0 | 16 |
| [1.0, 2.0) | 7 | 4 | 0.571 | 9.1 | -46 |
| [2.0, 3.0) | 2 | 0 | 0.000 | 12.0 | 63 |
| [3.0, ∞) | 4 | 1 | 0.250 | 10.0 | -26 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=5) | Non-KO (n=9) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.530 | 0.508 |
| entry_mr_ratio (mean) | 1.776 | 2.281 |
| min_ko_dist_atr (mean) | 1.182 | 1.873 |
| holding_bars (mean) | 10.800 | 8.444 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 4 | 0 | 0.000 | 5.5 | -30 |
| [0.25, 0.50) | 1 | 0 | 0.000 | 20.0 | 104 |
| [0.50, 0.75) | 4 | 1 | 0.250 | 8.2 | -5 |
| [0.75, 1.00) | 3 | 0 | 0.000 | 18.3 | -8 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [1.0, 2.0) | 5 | 0 | 0.000 | 11.0 | 18 |
| [2.0, 3.0) | 5 | 1 | 0.200 | 7.0 | -46 |
| [3.0, ∞) | 2 | 0 | 0.000 | 20.0 | 39 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=1) | Non-KO (n=11) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.700 | 0.457 |
| entry_mr_ratio (mean) | 2.661 | 2.411 |
| min_ko_dist_atr (mean) | 0.746 | 1.675 |
| holding_bars (mean) | 9.000 | 11.000 |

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
| [0.25, 0.50) | 1 | 0 | 0.000 | 20.0 | 68 |
| [0.50, 0.75) | 2 | 0 | 0.000 | 2.5 | 18 |
| [0.75, 1.00) | 2 | 0 | 0.000 | 12.5 | -55 |
| [1.00, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 2 | 0 | 0.000 | 2.5 | 18 |
| [1.0, 2.0) | 1 | 0 | 0.000 | 20.0 | 10 |
| [2.0, 3.0) | 0 | 0 | 0.000 | 0.0 | 0 |
| [3.0, ∞) | 2 | 0 | 0.000 | 12.5 | -26 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=0) | Non-KO (n=5) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.000 | 0.676 |
| entry_mr_ratio (mean) | 0.000 | 1.863 |
| min_ko_dist_atr (mean) | 0.000 | 2.696 |
| holding_bars (mean) | 0.000 | 10.000 |

### test

**ATR-Perzentil-Bins (entry_atr_pct):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| [0.00, 0.25) | 0 | 0 | 0.000 | 0.0 | 0 |
| [0.25, 0.50) | 1 | 1 | 1.000 | 1.0 | -110 |
| [0.50, 0.75) | 3 | 0 | 0.000 | 10.3 | -27 |
| [0.75, 1.00) | 2 | 1 | 0.500 | 8.5 | -120 |
| [1.00, ∞) | 1 | 0 | 0.000 | 12.0 | 2 |

**MR-Ratio-Bins (entry_mr_ratio):**

| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |
|---|---:|---:|---:|---:|---:|
| (-∞, 1.0) | 3 | 1 | 0.333 | 5.3 | -26 |
| [1.0, 2.0) | 2 | 0 | 0.000 | 11.0 | -55 |
| [2.0, 3.0) | 2 | 1 | 0.500 | 11.5 | -120 |
| [3.0, ∞) | 0 | 0 | 0.000 | 0.0 | 0 |

**KO vs. Non-KO:**

| Kennzahl | KO (n=2) | Non-KO (n=5) |
|---|---:|---:|
| entry_atr_pct (mean) | 0.700 | 0.766 |
| entry_mr_ratio (mean) | 1.675 | 1.081 |
| min_ko_dist_atr (mean) | 2.386 | 1.918 |
| holding_bars (mean) | 8.000 | 9.000 |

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

## A19.A: Haltedauer & A30/A30b-Kontext

Handelsstunden statt Kalenderzeit (A30b): auf 1Hour ist 1 Bar = 1 aktive Handelsstunde; Nacht-/Wochenendluecken zaehlen nicht. A30b-Horizonte stammen aus hypothetischen Einstiege (Hebel 20-50, ohne Kosten); 80x ist dort nicht gemessen.

| Gruppe | Haltedauer (Bars = aktive Handelsstunden) |
|---|---|
| Gesamt | n=182 | mean 10.5 | median 9.0 | min 1.0 | max 20.0 |
| KO | n=33 | mean 8.8 | median 8.0 | min 1.0 | max 18.0 |
| Non-KO | n=149 | mean 10.9 | median 10.0 | min 1.0 | max 20.0 |
| AAPL gesamt | n=38 | mean 11.8 | median 12.0 | min 1.0 | max 20.0 |
| AAPL KO | n=9 | mean 9.7 | median 9.0 | min 2.0 | max 18.0 |
| AAPL Non-KO | n=29 | mean 12.4 | median 13.0 | min 1.0 | max 20.0 |
| AMZN gesamt | n=19 | mean 10.9 | median 7.0 | min 2.0 | max 20.0 |
| AMZN KO | n=3 | mean 7.3 | median 6.0 | min 4.0 | max 12.0 |
| AMZN Non-KO | n=16 | mean 11.6 | median 8.0 | min 2.0 | max 20.0 |
| DIA gesamt | n=10 | mean 12.0 | median 11.0 | min 2.0 | max 20.0 |
| DIA KO | n=0 | mean - | median - | min - | max - |
| DIA Non-KO | n=10 | mean 12.0 | median 11.0 | min 2.0 | max 20.0 |
| GOOG gesamt | n=22 | mean 9.8 | median 9.0 | min 2.0 | max 20.0 |
| GOOG KO | n=5 | mean 11.0 | median 14.0 | min 6.0 | max 15.0 |
| GOOG Non-KO | n=17 | mean 9.5 | median 7.0 | min 2.0 | max 20.0 |
| JNJ gesamt | n=23 | mean 9.8 | median 10.0 | min 1.0 | max 20.0 |
| JNJ KO | n=3 | mean 8.7 | median 7.0 | min 5.0 | max 14.0 |
| JNJ Non-KO | n=20 | mean 9.9 | median 10.5 | min 1.0 | max 20.0 |
| JPM gesamt | n=13 | mean 12.7 | median 14.0 | min 1.0 | max 20.0 |
| JPM KO | n=1 | mean 2.0 | median 2.0 | min 2.0 | max 2.0 |
| JPM Non-KO | n=12 | mean 13.6 | median 15.0 | min 1.0 | max 20.0 |
| MSFT gesamt | n=19 | mean 8.3 | median 8.0 | min 1.0 | max 20.0 |
| MSFT KO | n=4 | mean 5.2 | median 6.0 | min 1.0 | max 8.0 |
| MSFT Non-KO | n=15 | mean 9.1 | median 9.0 | min 1.0 | max 20.0 |
| NVDA gesamt | n=26 | mean 10.0 | median 8.0 | min 1.0 | max 20.0 |
| NVDA KO | n=6 | mean 10.5 | median 11.0 | min 1.0 | max 16.0 |
| NVDA Non-KO | n=20 | mean 9.8 | median 8.0 | min 1.0 | max 20.0 |
| V gesamt | n=12 | mean 9.2 | median 6.5 | min 1.0 | max 20.0 |
| V KO | n=2 | mean 8.0 | median 8.0 | min 1.0 | max 15.0 |
| V Non-KO | n=10 | mean 9.5 | median 6.5 | min 2.0 | max 20.0 |

| Horizont (h) | A30b-Anker | n ueber Horizont | Anteil ueber | KO-Anteil ueber |
|---:|---|---:|---:|---:|
| 5 | E7-Grid-Cap Lev40/50 1Hour | 132 | 0.725 | 0.727 |
| 8 | MFE->KO p25 Lev40 1Hour (Peak-Fenster) | 99 | 0.544 | 0.455 |
| 14 | KO p25 Lev40 long 1Hour | 57 | 0.313 | 0.182 |
| 15 | KO p25 Lev40 short 1Hour | 51 | 0.280 | 0.091 |
| 20 | E7-1-Cap Lev20/30 1Hour (A19.A max_hold-Kandidat) | 0 | 0.000 | 0.000 |
| 24 | KO p25 Lev30 short 1Hour | 0 | 0.000 | 0.000 |

- **max_hold-Kandidat (A19.A):** 20 aktive Handelsstunden (E7-1-Cap Lev20/30 1Hour; KO-p25 Lev30 = 23/24h). Der E7-Grid-Cap 5h fuer Lev40/50 wird nicht blind uebernommen (hypothetische Einstiege ohne Gebuehren/Edge).
- **Peak-/Giveback-Fenster:** MFE->KO p25 (Lev40 1Hour) = 8h; wer den Peak verpasst, knockt bei einem Viertel der KO-Faelle schon innerhalb dieses Fensters. Weder blind aussitzen noch uebereng exiten: E7-Giveback-Regel ist brutto ohne Kosten gerechnet und braucht die Fee-Pruefung im RL-Lauf.
- **Asymmetrisches KO-Risiko:** 1Hour/Short und hohe Hebel bleiben auch mit Giveback-Regel die KO-gefaehrdetsten Gruppen (A30b E7-2); Regime-Labels sind Risiko-Linse, kein Timing-Signal.
- **Stichproben-Vorsicht:** Kleine n (z. B. NVDA/V Test in v7b) nicht als gesichertes Timing lesen; n je Gruppe steht oben.

## 5. Lücken / Hinweise

- v6_mid_base-Run ist in `rl_trader/runs/` nicht vorhanden; Vergleich nutzt Report-Aggregate (A15).
- v7c-Run `v7c_v6mid_1h` hat keinen `eval/`-Ordner; OOT für NVDA/V liegt nicht vor.
- Stichproben klein (NVDA n=24 Trades Val+Test); Aussagen vorsichtig interpretieren.
