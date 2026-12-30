# A45 – Relevanz von RSI-Divergenzen an Umkehrpunkten

Wendepunkt-Definition: `swing_high_low` (window_left/right=6, min_move_atr=1.5, atr_period=14, Horizont=6 Bars).
Alle 33 CSVs (11 Ticker × 5Min/15Min/1Hour), keine Rohdatenänderung.

## cand0_14_5_regular

Parameter: `{"rsi_period": 14, "lookback": 5, "min_gap": 5, "mode": "regular", "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14}`

- Gepoolt: n_signals=1366 (bull 715, bear 651), Trefferquote=66.76%, Basisrate=31.48%, Lift=2.121, PR-AUC=0.324, n_bars=64498

| Timeframe | Signale | Trefferquote | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 465 | 64.52% | 28.98% | 2.226 | 0.300 |
| 1Hour | 428 | 72.90% | 34.46% | 2.115 | 0.353 |
| 5Min | 473 | 63.42% | 31.02% | 2.044 | 0.319 |

## cand1_14_3_regular

Parameter: `{"rsi_period": 14, "lookback": 3, "min_gap": 10, "mode": "regular", "tolerance": 4.0, "price_tolerance_atr": 0.0, "atr_period": 14}`

- Gepoolt: n_signals=1061 (bull 537, bear 524), Trefferquote=55.33%, Basisrate=31.62%, Lift=1.750, PR-AUC=0.319, n_bars=64498

| Timeframe | Signale | Trefferquote | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 359 | 54.32% | 29.12% | 1.865 | 0.296 |
| 1Hour | 340 | 59.12% | 34.60% | 1.708 | 0.348 |
| 5Min | 362 | 52.76% | 31.22% | 1.690 | 0.315 |

## cand2_21_5_regular

Parameter: `{"rsi_period": 21, "lookback": 5, "min_gap": 8, "mode": "regular", "tolerance": 1.0, "price_tolerance_atr": 0.1, "atr_period": 14}`

- Gepoolt: n_signals=1101 (bull 551, bear 550), Trefferquote=64.03%, Basisrate=31.58%, Lift=2.028, PR-AUC=0.321, n_bars=64498

| Timeframe | Signale | Trefferquote | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 372 | 62.63% | 29.07% | 2.155 | 0.298 |
| 1Hour | 326 | 68.10% | 34.57% | 1.970 | 0.350 |
| 5Min | 403 | 62.03% | 31.15% | 1.992 | 0.317 |

## cand3_14_3_both

Parameter: `{"rsi_period": 14, "lookback": 3, "min_gap": 5, "mode": "both", "tolerance": 3.0, "price_tolerance_atr": 0.0, "atr_period": 14}`

- Gepoolt: n_signals=3221 (bull 1625, bear 1596), Trefferquote=54.77%, Basisrate=31.47%, Lift=1.740, PR-AUC=0.327, n_bars=64498

| Timeframe | Signale | Trefferquote | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 1075 | 50.23% | 29.00% | 1.732 | 0.302 |
| 1Hour | 1095 | 58.63% | 34.46% | 1.701 | 0.357 |
| 5Min | 1051 | 55.38% | 31.04% | 1.784 | 0.323 |

