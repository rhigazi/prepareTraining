# A46 – SMA-Cross-Abstandsanalyse zu RSI-Divergenzen

- Parameter: `{"rsi_period": 14, "lookback": 100, "min_gap": 5, "mode": "regular", "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14, "sma_fast": 38, "sma_slow": 80}`
- Datenbasis: 33 CSVs (11 Ticker × 5Min/15Min/1Hour), SMA(38/80), Crossovers kausal aus Bars ≤ t.
- Abstand: `lead_before_cross = cross_index - signal_index` (positiv = Divergenz tritt **vor** dem Cross auf; 0 = gleiche Bar).
- `nearest` = Abstand zum nächsten Cross in beide Richtungen; Basisrate = gleiche Verteilung über alle auswertbaren Bars ohne Signalbezug.
- Ex-post-Zuordnung Signal→Cross ist zulässig; die Cross-Reihe selbst ist kausal.

## Gepoolt (alle 33 CSVs)

| Gruppe | n | Lead Median | IQR | P25 | P75 | ±5 Bars | ±10 Bars | ±20 Bars | Basis ±10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Alle | 485 | 62.5 | 60.0 | 43.0 | 103.0 | 7.84% | 11.13% | 20.41% | 26.46% |
| Bullisch | 294 | 63.0 | 54.8 | 45.0 | 99.8 | 7.14% | 9.52% | 17.35% | 26.46% |
| Bärisch | 191 | 61.5 | 65.0 | 42.0 | 107.0 | 8.90% | 13.61% | 25.13% | 26.46% |
| Bullisch (golden) | 294 | 67.0 | 53.8 | 49.0 | 102.8 | 0.68% | 1.36% | 3.74% | 26.46% |
| Bärisch (death) | 191 | 70.0 | 62.2 | 46.0 | 108.2 | 2.09% | 5.24% | 12.04% | 26.46% |

### Lead-Bins (Bars vor dem nächsten Cross), gepoolt

| Gruppe | 0–5 | 6–10 | 11–20 | >20 |
|---|---:|---:|---:|---:|
| Alle | 4.47% (21) | 1.28% (6) | 2.77% (13) | 91.49% (430) |
| Bullisch | 4.42% (13) | 1.02% (3) | 1.70% (5) | 92.86% (273) |
| Bärisch | 4.55% (8) | 1.70% (3) | 4.55% (8) | 89.20% (157) |
| Bullisch (golden) | 0.34% (1) | 0.00% (0) | 0.34% (1) | 99.32% (292) |
| Bärisch (death) | 0.57% (1) | 0.00% (0) | 2.27% (4) | 97.16% (171) |
| Basis (alle Bars) | 8.28% | 6.62% | 12.44% | 72.66% |

## Pro Timeframe (alle Signale, ±Bars und Lead-Median)

| Timeframe | Signale | Lead Median | IQR | ±5 | ±10 | ±20 | Basis ±10 | Ratio ±10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 15Min | 167 | 53.0 | 41.8 | 10.78% | 15.57% | 27.54% | 26.54% | 0.59 |
| 1Hour | 128 | 54.5 | 61.0 | 7.03% | 11.72% | 22.66% | 28.67% | 0.41 |
| 5Min | 190 | 77.5 | 62.2 | 5.79% | 6.84% | 12.63% | 24.25% | 0.28 |

## Pro Ticker (alle Signale)

| Ticker | Signale | Bull | Bär | Lead Median | IQR | ±10 | Basis ±10 | Ratio ±10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 44 | 35 | 9 | 78.0 | 85.8 | 15.91% | 25.70% | 0.62 |
| AMZN | 20 | 3 | 17 | 83.0 | 59.8 | 5.00% | 26.24% | 0.19 |
| DIA | 78 | 58 | 20 | 59.5 | 53.0 | 12.82% | 22.84% | 0.56 |
| GOOG | 41 | 25 | 16 | 47.0 | 47.0 | 7.32% | 27.80% | 0.26 |
| JNJ | 59 | 23 | 36 | 56.5 | 66.8 | 8.47% | 28.84% | 0.29 |
| JPM | 73 | 52 | 21 | 86.0 | 71.0 | 9.59% | 26.17% | 0.37 |
| MSFT | 59 | 43 | 16 | 57.5 | 40.2 | 16.95% | 29.26% | 0.58 |
| NVDA | 22 | 20 | 2 | 46.0 | 32.2 | 13.64% | 27.00% | 0.51 |
| SPCX | 18 | 9 | 9 | 43.5 | 23.2 | 5.56% | 26.13% | 0.21 |
| V | 42 | 13 | 29 | 65.0 | 58.0 | 14.29% | 24.50% | 0.58 |
| WMT | 29 | 13 | 16 | 75.0 | 56.0 | 3.45% | 26.50% | 0.13 |

Vollständige Einzeldatei-Auswertung: `sma_cross_report.json` (`per_file`).
