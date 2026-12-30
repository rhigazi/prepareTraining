# A47 – RSI-Divergenzen vor SMA(38/80)-Cross: Backtest der bedingten Relevanz

- Experiment-ID: `20261230_a47_rsi_cross_filter003`
- Seeds (Negativkontrolle): [42, 43, 44] (fixiert); deterministischer Backtest
- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.
- Kosten: 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel.
- Backtest-Regeln: Einstieg am Close der Signalbar (nur wenn flat), Ausstieg bei Gegensignal / Cross gegen Position / Haltedauer 10 Bars / ATR-Stop 2.0xATR (kausal).
- Dauer: 107.9s

## Gewaehlter kausaler Filter (Auswahl nur Validation)

```json
{
  "divergence": {
    "rsi_period": 14,
    "lookback": 100,
    "min_gap": 5,
    "mode": "regular",
    "tolerance": 2.0,
    "price_tolerance_atr": 0.0,
    "atr_period": 14,
    "sma_fast": 38,
    "sma_slow": 80
  },
  "horizon": 30,
  "rule": {
    "max_abs_spread_atr": 2.0,
    "max_bars_since_cross": null,
    "direction_aware": true,
    "horizon": 30
  }
}
```

## Bedingte Relevanzstatistik (gepoolt, alle Serien, Ex-post-Gruppen)

| H | Gruppe | n | Trefferquote | Basisrate | Lift | PR-AUC | n Bulle | n Bär |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 5 | Cross in H | 16 | 56.25% | 31.58% | 1.781 | 0.688 | 10 | 6 |
| 5 | kein Cross in H | 469 | 61.83% | 31.58% | 1.958 | 0.686 | 284 | 185 |
| 5 | alle Divergenzen | 485 | 61.65% | 31.58% | 1.952 | 0.681 | 294 | 191 |
| 5 | Cross in H richtungsgleich | 2 | 100.00% | 31.60% | 3.165 | 1.000 | 1 | 1 |
| 5 | Cross in H golden | 6 | 50.00% | 31.66% | 1.579 | 0.500 | 1 | 5 |
| 5 | Cross in H death | 10 | 60.00% | 31.53% | 1.903 | 0.700 | 9 | 1 |
| 5 | Basisrate (Bars ohne Signal) | 0 | – | bull 31.51% / bear 31.69% | – | 0.000 | 0 | 0 |
| 10 | Cross in H | 22 | 54.55% | 31.58% | 1.727 | 0.670 | 13 | 9 |
| 10 | kein Cross in H | 463 | 61.99% | 31.58% | 1.963 | 0.687 | 281 | 182 |
| 10 | alle Divergenzen | 485 | 61.65% | 31.58% | 1.952 | 0.681 | 294 | 191 |
| 10 | Cross in H richtungsgleich | 2 | 100.00% | 31.60% | 3.165 | 1.000 | 1 | 1 |
| 10 | Cross in H golden | 9 | 44.44% | 31.67% | 1.403 | 0.444 | 1 | 8 |
| 10 | Cross in H death | 13 | 61.54% | 31.52% | 1.952 | 0.750 | 12 | 1 |
| 10 | Basisrate (Bars ohne Signal) | 0 | – | bull 31.51% / bear 31.69% | – | 0.000 | 0 | 0 |
| 20 | Cross in H | 35 | 65.71% | 31.60% | 2.080 | 0.764 | 18 | 17 |
| 20 | kein Cross in H | 450 | 61.33% | 31.58% | 1.942 | 0.679 | 276 | 174 |
| 20 | alle Divergenzen | 485 | 61.65% | 31.58% | 1.952 | 0.681 | 294 | 191 |
| 20 | Cross in H richtungsgleich | 7 | 100.00% | 31.64% | 3.161 | 1.000 | 2 | 5 |
| 20 | Cross in H golden | 14 | 57.14% | 31.66% | 1.805 | 0.571 | 2 | 12 |
| 20 | Cross in H death | 21 | 71.43% | 31.55% | 2.264 | 0.845 | 16 | 5 |
| 20 | Basisrate (Bars ohne Signal) | 0 | – | bull 31.51% / bear 31.69% | – | 0.000 | 0 | 0 |
| 30 | Cross in H | 57 | 75.44% | 31.60% | 2.387 | 0.873 | 29 | 28 |
| 30 | kein Cross in H | 428 | 59.81% | 31.58% | 1.894 | 0.656 | 265 | 163 |
| 30 | alle Divergenzen | 485 | 61.65% | 31.58% | 1.952 | 0.681 | 294 | 191 |
| 30 | Cross in H richtungsgleich | 27 | 96.30% | 31.60% | 3.047 | 0.963 | 13 | 14 |
| 30 | Cross in H golden | 27 | 74.07% | 31.60% | 2.344 | 0.852 | 13 | 14 |
| 30 | Cross in H death | 30 | 76.67% | 31.59% | 2.427 | 0.858 | 16 | 14 |
| 30 | Basisrate (Bars ohne Signal) | 0 | – | bull 31.51% / bear 31.69% | – | 0.000 | 0 | 0 |
| 50 | Cross in H | 164 | 75.61% | 31.58% | 2.394 | 0.803 | 98 | 66 |
| 50 | kein Cross in H | 321 | 54.52% | 31.58% | 1.726 | 0.642 | 196 | 125 |
| 50 | alle Divergenzen | 485 | 61.65% | 31.58% | 1.952 | 0.681 | 294 | 191 |
| 50 | Cross in H richtungsgleich | 133 | 79.70% | 31.58% | 2.524 | 0.815 | 82 | 51 |
| 50 | Cross in H golden | 97 | 73.20% | 31.54% | 2.321 | 0.760 | 82 | 15 |
| 50 | Cross in H death | 67 | 79.10% | 31.65% | 2.500 | 0.842 | 16 | 51 |
| 50 | Basisrate (Bars ohne Signal) | 0 | – | bull 31.51% / bear 31.69% | – | 0.000 | 0 | 0 |

## Bedingte Relevanz je H (Hypothese der Projektleitung)

| H | Cross-in-H n | Cross Trefferquote | Cross Lift | Alle Lift | Lift-Verhältnis |
|---:|---:|---:|---:|---:|---:|
| 5 | 16 | 56.25% | 1.781 | 1.952 | 0.913 |
| 10 | 22 | 54.55% | 1.727 | 1.952 | 0.885 |
| 20 | 35 | 65.71% | 2.080 | 1.952 | 1.065 |
| 30 | 57 | 75.44% | 2.387 | 1.952 | 1.223 |
| 50 | 164 | 75.61% | 2.394 | 1.952 | 1.226 |

## Bedingte Relevanz je Timeframe (H=30, ausgewaehltes Setup)

| Timeframe | Cross n | Cross Lift | Alle n | Alle Lift |
|---|---:|---:|---:|---:|
| 15Min | 28 | 2.581 | 167 | 2.099 |
| 1Hour | 17 | 2.205 | 128 | 2.005 |
| 5Min | 12 | 2.407 | 190 | 1.840 |

## Bedingte Relevanz je Ticker (H=30, ausgewaehltes Setup)

| Ticker | Cross n | Cross Lift | Alle n | Alle Lift |
|---|---:|---:|---:|---:|
| AAPL | 4 | 1.530 | 44 | 1.937 |
| AMZN | 1 | 3.193 | 20 | 2.235 |
| DIA | 7 | 2.248 | 78 | 1.798 |
| GOOG | 8 | 2.795 | 41 | 2.269 |
| JNJ | 8 | 3.342 | 59 | 2.243 |
| JPM | 4 | 1.541 | 73 | 1.600 |
| MSFT | 5 | 2.031 | 59 | 2.000 |
| NVDA | 6 | 3.370 | 22 | 1.985 |
| SPCX | 4 | 2.368 | 18 | 2.783 |
| V | 7 | 1.363 | 42 | 1.638 |
| WMT | 3 | 3.161 | 29 | 2.062 |

## Backtests (netto nach Gebuehren, identischer Rahmen)

| Methode | Split | Netto (Mittel) | Median | Trades ges. | Max DD | Trefferquote |
|---|---|---:|---:|---:|---:|---:|
| Baseline (RSI 30/70, ohne Divergenz) | val | -0.3498% | -1.1310% | 337 | 4.39% | 38.87% |
| Baseline (RSI 30/70, ohne Divergenz) | test | -0.3398% | -1.3407% | 352 | 4.66% | 34.38% |
| Baseline (RSI 30/70, ohne Divergenz) | oot | +1.2315% | +3.3384% | 169 | 7.50% | 44.97% |
| alle Divergenzen (ungefiltert) | val | -0.4580% | +0.0000% | 53 | 0.94% | 24.53% |
| alle Divergenzen (ungefiltert) | test | +0.0726% | -0.1389% | 63 | 1.41% | 33.33% |
| alle Divergenzen (ungefiltert) | oot | +1.3575% | -2.5402% | 32 | 3.24% | 31.25% |
| kausaler Filter (Gewinner, handelbar) | val | +0.1292% | +0.0000% | 6 | 0.09% | 83.33% |
| kausaler Filter (Gewinner, handelbar) | test | -0.2005% | +0.0000% | 7 | 0.36% | 14.29% |
| kausaler Filter (Gewinner, handelbar) | oot | -0.5720% | -0.1338% | 8 | 1.45% | 25.00% |
| Ex-post Cross in H (LOOKAHEAD, Theorietest) | val | -0.0928% | +0.0000% | 7 | 0.19% | 28.57% |
| Ex-post Cross in H (LOOKAHEAD, Theorietest) | test | +0.4930% | +0.0000% | 7 | 0.19% | 85.71% |
| Ex-post Cross in H (LOOKAHEAD, Theorietest) | oot | +1.9587% | +0.0000% | 3 | 0.77% | 66.67% |
| Ex-post Cross in H richtungsgleich (LOOKAHEAD) | val | +0.0395% | +0.0000% | 1 | 0.01% | 100.00% |
| Ex-post Cross in H richtungsgleich (LOOKAHEAD) | test | +0.4982% | +0.0000% | 6 | 0.19% | 100.00% |
| Ex-post Cross in H richtungsgleich (LOOKAHEAD) | oot | +1.8052% | +0.0000% | 1 | 0.23% | 100.00% |
| Ex-post kein Cross in H (LOOKAHEAD) | val | -0.3261% | +0.0000% | 47 | 0.77% | 25.53% |
| Ex-post kein Cross in H (LOOKAHEAD) | test | -0.2175% | -0.3458% | 57 | 1.34% | 28.07% |
| Ex-post kein Cross in H (LOOKAHEAD) | oot | -0.8882% | -2.5402% | 30 | 3.28% | 26.67% |

## Negativkontrolle

- Kausaler Filter, geshuffelte Divergenz-Labels: val -0.0444% / Test -0.0005%
- Kausaler Filter, verschobene Divergenz-Labels: val -0.0961% / Test -0.0859%
- Ex-post, geshuffelte Cross-Reihe: val -0.1931% / Test +0.4411%
- Ex-post, verschobene Cross-Reihe: val -0.0873% / Test -0.2850%
- Systematischer Vorteil (ok=True): Signale val/test True/True, Cross val/test True/True

## Ehrliches Urteil

- **beschreibend teilweise: Cross-in-H-Bedingung erhoeht den Lift, aber kein kausaler Netto-Vorteil über alle Splits – Hypothese als handelbare Regel nicht bestätigt.**
- Beschreibende Cross-Bedingung (Lift-Gewinn gegenueber allen Divergenzen): True
- Ex-post obere Grenze schlaegt alle Divergenzen in allen Splits: True
- Kausal netto positiv in allen Splits: False; schlaegt Baseline in allen Splits: False; schlaegt alle Divergenzen in allen Splits: False
- Negativkontrolle ok: True
- RHCharting-Paket v3.0.0 exportieren: False (sonst bleibt v2.0.0 unveraendert)

## Grenzen & Hinweise

- Die Ex-post-Gruppen (Cross in H) nutzen die Zukunft und sind kein handelbares Ergebnis, sondern Theorietest/obere Grenze.
- Der kausale Filter nutzt nur Bars <= t (SMA-Spread/ATR, Bars seit Cross, letzte Cross-Richtung, RSI, Momentum, H als Bars-seit-Cross-Grenze); er kennt das zukuenftige H-Ereignis nicht.
- Kleine Stichprobe (11 Ticker x 3 Timeframes, OOT nur AAPL); ausgewaehlter kausaler Filter handelt nur 6/7/8 Trades ueber Val/Test/OOT -> statistisch sehr schwach belastbar. Keine Profitabilitaetsbehauptung; negative Befunde sind valide Ergebnisse.
- Einordnung: Die Ex-post-Gruppe mit Cross in H zeigt bei H=20/30/50 hoehere Trefferquoten/Lifts als alle Divergenzen, bei H=5/10 nicht; das stuetzt die Intuition beschreibend nur teilweise. Ex-post ist die obere Grenze (Lookahead), der kausale Filter erreicht diesen Vorteil nicht ueber alle Splits -> kein RHCharting-Paket v3.0.0.
- Datenbasis: 33 CSVs, kombinierter SHA-256 `3884649ce99df621...`.
- Reproduktion: `cd rl_trader/experiments/20261230_a47_rsi_cross_filter003 && python3 run_a47.py --exp-dir . --out-dir results/run002`
