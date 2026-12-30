# A49 – Marktstruktur als Einstiegsbestätigung im übergeordneten Trend (SMA5/SMA10-Segmente + SMA38/SMA80, Multi-Timeframe)

- Experiment-ID: `20261230_a49_marktstruktur_einstieg006` (isolierte neue Mappe)
- SMAs auf Close: SMA5/SMA10 für Segmente, SMA38/SMA80 für den übergeordneten Trend.
- HTF-Mapping: SMA38/80-Trend auf 1Hour wird nur mit abgeschlossenem 1Hour-Bar (Bar-Start + 1 h <= LTF-Bar-Close) auf 15Min/5Min gemappt; Lücken: letzter abgeschlossener HTF-Bar bleibt bis zum nächsten gültig.
- Einstieg Long: HTF up + LTF `switch_up` aus vorherigem bearish; Short: HTF down + LTF `switch_down` aus vorherigem bullish; kein Einstieg gegen HTF-Trend und keiner aus initialer Struktur ohne Gegenwechsel.
- Seeds (Negativkontrolle): [42, 43, 44]; deterministischer Backtest
- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.
- Kosten: 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel.
- Gewählt auf Validation: `exit_structure_opposite=False`, `exit_htf_change=False`, `max_hold_bars=None`, `atr_stop_mult=2.0`.
- Dauer: 16.4s

## Urteil

**teilweise: die Punkt-Schätzung der Einstiegsbestätigung liegt über der Basisrate (95%-KI schließt die Basisrate ein), aber es gibt keinen kausalen Netto-Vorteil über alle Splits/Baselines.**

- (a) Bestätigt der kausale Multi-Timeframe-Einstiegstest die Hypothese „Strukturwechsel als Einstiegsbestätigung im übergeordneten Trend“? teilweise – Relevanz-Punktwert über Basis (95%-KI schließt die Basisrate ein), aber kein durchgängiger Netto-Vorteil; als handelbare Regel nicht bestätigt.
- (b) Netto nach Kosten über Validation und Test/OOT gegenüber Baselines (insbesondere Buy & Hold)? nein – kein kausaler Netto-Vorteil über Validation, Test und OOT.
- Kausaler Netto-Vorteil / Paket-Export: `False` (Export-Kriterium: netto positiv über Val/Test/OOT, besser als Buy & Hold, Flat, SMA same TF, SMA HTF, Struktur allein und A48-Kombination, Negativkontrolle bestanden; sonst kein neues Paket, v2.0.0 unverändert).

## Relevanzstatistik (kausal, H=6)

Trefferquote/Basisrate/Lift/PR-AUC der Einstiegssignale gegen Wendepunkt-Labels (`swing_high_low`); PR-AUC binärer Score (Ties gruppiert).

| Methode | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| htf_trend_change | 121 | 29.75% (22.33%–38.42%) | 30.33% | 0.981 | 0.287 |
| mtf_confirm | 447 | 34.00% (29.77%–38.52%) | 30.34% | 1.121 | 0.301 |
| same_tf_confirm | 391 | 29.67% (25.36%–34.38%) | 30.31% | 0.979 | 0.301 |
| sma_same_tf_cross | 545 | 24.95% (21.50%–28.75%) | 30.33% | 0.823 | 0.300 |
| structure_switches | 924 | 34.20% (31.21%–37.32%) | 30.31% | 1.128 | 0.301 |

### Relevanz Aufwärts/Abwärts (kausal)

| Methode | n bull | Treffer bull | Basis bull | Lift bull | n bear | Treffer bear | Basis bear | Lift bear |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| htf_trend_change | 65 | 26.15% | 30.19% | 0.866 | 56 | 33.93% | 30.50% | 1.112 |
| mtf_confirm | 207 | 29.47% | 30.19% | 0.976 | 240 | 37.92% | 30.46% | 1.245 |
| same_tf_confirm | 217 | 30.41% | 30.15% | 1.009 | 174 | 28.74% | 30.50% | 0.942 |
| sma_same_tf_cross | 278 | 24.82% | 30.18% | 0.822 | 267 | 25.09% | 30.49% | 0.823 |
| structure_switches | 463 | 31.10% | 30.18% | 1.030 | 461 | 37.31% | 30.44% | 1.226 |

### Relevanz je Timeframe (MTF-Einstiegsbestätigung)

| Timeframe | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 227 | 31.72% (26.01%–38.03%) | 29.32% | 1.082 | 0.291 |
| 5Min | 220 | 36.36% (30.29%–42.90%) | 31.44% | 1.157 | 0.311 |

## Backtest netto nach Kosten (5+1 bps pro Positionswechsel)

| Methode | Split | Ø Rendite | Median | Ø Trades | Max DD | Trefferquote | Profit-Faktor |
|---|---|---:|---:|---:|---:|---:|---:|
| a48_combination | val | +2.657% | +1.658% | 5.0 | 3.91% | 50.50% | 1.96 |
| a48_combination | test | +0.196% | +0.334% | 5.3 | 3.95% | 36.45% | 1.09 |
| a48_combination | oot | -2.025% | -2.025% | 35.5 | 9.16% | 35.21% | 0.89 |
| buy_hold | val | +1.479% | +1.950% | 1.0 | 5.45% | 65.00% | 1.74 |
| buy_hold | test | +3.176% | +2.062% | 1.0 | 3.61% | 85.00% | 29.28 |
| buy_hold | oot | -1.003% | -1.003% | 1.0 | 10.02% | 50.00% | 0.24 |
| flat | val | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | test | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | oot | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% | – |
| mtf_confirm | val | +0.913% | -0.680% | 1.9 | 1.90% | 25.64% | 1.89 |
| mtf_confirm | test | -0.412% | -0.407% | 2.2 | 2.18% | 17.78% | 0.59 |
| mtf_confirm | oot | -5.275% | -5.275% | 11.5 | 7.88% | 4.35% | 0.19 |
| same_tf_confirm | val | +0.114% | -0.202% | 1.6 | 1.73% | 27.27% | 1.12 |
| same_tf_confirm | test | +0.332% | -0.119% | 1.6 | 1.80% | 29.03% | 1.46 |
| same_tf_confirm | oot | -5.514% | -5.514% | 15.0 | 7.96% | 6.67% | 0.36 |
| sma_htf | val | -4.202% | -3.415% | 1.9 | 8.28% | 29.73% | 0.30 |
| sma_htf | test | -1.264% | -0.612% | 1.9 | 5.51% | 54.05% | 0.55 |
| sma_htf | oot | -7.424% | -7.424% | 6.5 | 13.44% | 38.46% | 0.25 |
| sma_same_tf | val | +2.636% | +2.509% | 4.4 | 4.18% | 48.86% | 1.96 |
| sma_same_tf | test | -0.261% | -0.004% | 4.3 | 4.74% | 34.88% | 0.92 |
| sma_same_tf | oot | +1.415% | +1.415% | 28.0 | 10.37% | 41.07% | 1.12 |
| structure_ltf | val | +2.596% | +1.664% | 6.2 | 4.93% | 45.53% | 1.66 |
| structure_ltf | test | +0.636% | +0.478% | 6.9 | 4.69% | 39.13% | 1.21 |
| structure_ltf | oot | -5.587% | -5.587% | 43.5 | 11.09% | 29.89% | 0.76 |

### Backtest je Timeframe (Val/Test/OOT)

| Methode | Timeframe | Split | Ø Rendite | Ø Trades | Max DD | Trefferquote | Profit-Faktor |
|---|---|---|---:|---:|---:|---:|---:|
| a48_combination | 15Min | val | +2.162% | 5.2 | 5.38% | 55.77% | 1.58 |
| a48_combination | 15Min | test | +0.028% | 5.2 | 6.01% | 44.23% | 1.03 |
| a48_combination | 15Min | oot | -2.437% | 37.0 | 13.04% | 40.54% | 0.91 |
| a48_combination | 5Min | val | +3.152% | 4.9 | 2.43% | 44.90% | 2.88 |
| a48_combination | 5Min | test | +0.363% | 5.5 | 1.88% | 29.09% | 1.29 |
| a48_combination | 5Min | oot | -1.614% | 34.0 | 5.28% | 29.41% | 0.83 |
| buy_hold | 15Min | val | -2.020% | 1.0 | 8.31% | 40.00% | 0.48 |
| buy_hold | 15Min | test | +4.201% | 1.0 | 5.58% | 70.00% | 19.70 |
| buy_hold | 15Min | oot | +0.629% | 1.0 | 10.03% | 100.00% | – |
| buy_hold | 5Min | val | +4.978% | 1.0 | 2.58% | 90.00% | 39.34 |
| buy_hold | 5Min | test | +2.151% | 1.0 | 1.64% | 100.00% | – |
| buy_hold | 5Min | oot | -2.635% | 1.0 | 10.02% | 0.00% | 0.00 |
| flat | 15Min | val | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | 15Min | test | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | 15Min | oot | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | 5Min | val | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | 5Min | test | +0.000% | 0.0 | 0.00% | 0.00% | – |
| flat | 5Min | oot | +0.000% | 0.0 | 0.00% | 0.00% | – |
| mtf_confirm | 15Min | val | +2.638% | 1.9 | 2.54% | 36.84% | 3.21 |
| mtf_confirm | 15Min | test | -0.941% | 2.2 | 3.04% | 13.64% | 0.38 |
| mtf_confirm | 15Min | oot | -9.778% | 13.0 | 9.87% | 0.00% | 0.00 |
| mtf_confirm | 5Min | val | -0.812% | 2.0 | 1.27% | 15.00% | 0.06 |
| mtf_confirm | 5Min | test | +0.117% | 2.3 | 1.31% | 21.74% | 1.24 |
| mtf_confirm | 5Min | oot | -0.772% | 10.0 | 5.89% | 10.00% | 0.78 |
| same_tf_confirm | 15Min | val | +0.274% | 1.5 | 2.05% | 33.33% | 1.22 |
| same_tf_confirm | 15Min | test | +0.729% | 1.9 | 3.14% | 36.84% | 1.65 |
| same_tf_confirm | 15Min | oot | -11.522% | 17.0 | 12.34% | 5.88% | 0.05 |
| same_tf_confirm | 5Min | val | -0.046% | 1.8 | 1.40% | 22.22% | 0.92 |
| same_tf_confirm | 5Min | test | -0.065% | 1.2 | 0.45% | 16.67% | 0.79 |
| same_tf_confirm | 5Min | oot | +0.494% | 13.0 | 3.59% | 7.69% | 1.13 |
| sma_htf | 15Min | val | -2.658% | 2.4 | 8.38% | 33.33% | 0.54 |
| sma_htf | 15Min | test | -3.205% | 2.1 | 8.77% | 47.62% | 0.31 |
| sma_htf | 15Min | oot | -14.122% | 9.0 | 20.36% | 33.33% | 0.16 |
| sma_htf | 5Min | val | -5.746% | 1.3 | 8.17% | 23.08% | 0.08 |
| sma_htf | 5Min | test | +0.676% | 1.6 | 2.25% | 62.50% | 1.73 |
| sma_htf | 5Min | oot | -0.727% | 4.0 | 6.52% | 50.00% | 0.77 |
| sma_same_tf | 15Min | val | +1.863% | 4.4 | 5.69% | 52.27% | 1.56 |
| sma_same_tf | 15Min | test | -0.586% | 3.8 | 7.15% | 42.11% | 0.88 |
| sma_same_tf | 15Min | oot | +1.048% | 29.0 | 12.46% | 48.28% | 1.09 |
| sma_same_tf | 5Min | val | +3.409% | 4.4 | 2.68% | 45.45% | 2.61 |
| sma_same_tf | 5Min | test | +0.064% | 4.8 | 2.33% | 29.17% | 1.04 |
| sma_same_tf | 5Min | oot | +1.782% | 27.0 | 8.27% | 33.33% | 1.18 |
| structure_ltf | 15Min | val | +2.384% | 6.4 | 6.74% | 45.31% | 1.47 |
| structure_ltf | 15Min | test | +0.675% | 6.9 | 6.99% | 42.03% | 1.16 |
| structure_ltf | 15Min | oot | -6.001% | 46.0 | 14.81% | 34.78% | 0.81 |
| structure_ltf | 5Min | val | +2.808% | 5.9 | 3.12% | 45.76% | 2.01 |
| structure_ltf | 5Min | test | +0.597% | 6.9 | 2.39% | 36.23% | 1.36 |
| structure_ltf | 5Min | oot | -5.173% | 41.0 | 7.36% | 24.39% | 0.66 |

### Backtest je Ticker (MTF-Einstiegsbestätigung, Val/Test/OOT)

| Ticker | Split | Ø Rendite | Ø Trades | Max DD | Trefferquote | Profit-Faktor |
|---|---|---:|---:|---:|---:|---:|
| AAPL | oot | -5.275% | 11.5 | 7.88% | 4.35% | 0.19 |
| AMZN | val | -1.670% | 2.5 | 2.35% | 20.00% | 0.01 |
| AMZN | test | -0.710% | 2.5 | 2.17% | 40.00% | 0.33 |
| DIA | val | +0.000% | 0.0 | 0.00% | 0.00% | – |
| DIA | test | -0.384% | 1.5 | 0.58% | 0.00% | 0.00 |
| GOOG | val | -0.820% | 2.0 | 1.04% | 25.00% | 0.19 |
| GOOG | test | -1.217% | 2.5 | 2.60% | 0.00% | 0.00 |
| JNJ | val | +0.479% | 2.5 | 1.93% | 20.00% | 1.59 |
| JNJ | test | -1.465% | 2.5 | 1.67% | 0.00% | 0.00 |
| JPM | val | -0.617% | 2.0 | 0.88% | 25.00% | 0.09 |
| JPM | test | -0.183% | 1.0 | 0.23% | 0.00% | 0.00 |
| MSFT | val | +4.479% | 1.5 | 3.10% | 66.67% | 23.15 |
| MSFT | test | +0.703% | 2.0 | 1.03% | 50.00% | 2.10 |
| NVDA | val | +8.878% | 1.0 | 2.64% | 50.00% | 16.25 |
| NVDA | test | +0.927% | 2.5 | 4.66% | 40.00% | 1.67 |
| SPCX | val | -0.270% | 3.0 | 3.93% | 16.67% | 0.94 |
| SPCX | test | +0.141% | 1.5 | 5.19% | 33.33% | 1.08 |
| V | val | -0.580% | 2.0 | 1.22% | 25.00% | 0.32 |
| V | test | -1.100% | 4.5 | 1.32% | 11.11% | 0.06 |
| WMT | val | -0.746% | 3.0 | 1.94% | 16.67% | 0.50 |
| WMT | test | -0.833% | 2.0 | 2.31% | 0.00% | 0.00 |

- Profit-Faktor = Summe der Trade-Gewinne / Summe der Trade-Verluste (gepoolt je Split/Methode; `profit_factor` in `comparison.csv`); `mean_profit_factor` (Mittel über definierte Serien-PFs) steht zusätzlich in `comparison.csv`.
- Baselines (Buy & Hold, Flat, SMA same TF/HTF, Struktur, A48-Kombination) sind reine Signalregeln ohne zusätzliche ATR-/Zeit-Stops (Buy & Hold hält bis Split-Ende); die MTF-Regel nutzt das auf Validation gewählte Exit-Gitter.
- Die A48-Kombinations-Baseline wird hier auf den 22 LTF-Serien (15Min+5Min, ohne 1Hour) neu berechnet; deshalb weichen ihre Zahlen von A48 ab (Val +2,657 %/Test +0,196 %/OOT −2,025 % vs. A48 +1,871 %/−1,006 %/−5,267 %).

## Negativkontrolle

| Kontrolle | Split | Ø Rendite | Δ vs. Clean | Ø Trades |
|---|---|---:|---:|---:|
| htf_shifted | train | -2.711% | -2.190% | 10.3 |
| htf_shifted | val | +0.117% | -0.797% | 2.2 |
| htf_shifted | test | -0.263% | +0.149% | 2.4 |
| htf_shifted | oot | -5.754% | -0.479% | 16.0 |
| htf_shuffled | train | +1.175% | +1.697% | 12.5 |
| htf_shuffled | val | +1.760% | +0.847% | 2.3 |
| htf_shuffled | test | +0.114% | +0.526% | 2.8 |
| htf_shuffled | oot | -2.090% | +3.185% | 19.3 |
| structure_shifted | train | +0.218% | +0.739% | 5.4 |
| structure_shifted | val | -0.298% | -1.212% | 1.4 |
| structure_shifted | test | +0.022% | +0.434% | 1.0 |
| structure_shifted | oot | -3.231% | +2.044% | 9.0 |
| structure_shuffled | train | +0.490% | +1.012% | 4.7 |
| structure_shuffled | val | -0.356% | -1.270% | 1.5 |
| structure_shuffled | test | -0.484% | -0.072% | 1.2 |
| structure_shuffled | oot | -2.693% | +2.581% | 8.5 |

### Per-Seed geshuffelte Kontrollen

| Kontrolle | Split | Seed | Ø Rendite | Ø Trades |
|---|---|---:|---:|---:|
| htf_shuffled | train | 42 | +3.129% | 12.1 |
| htf_shuffled | train | 43 | +0.098% | 12.7 |
| htf_shuffled | train | 44 | +0.300% | 12.8 |
| htf_shuffled | val | 42 | +2.562% | 2.4 |
| htf_shuffled | val | 43 | +1.704% | 2.5 |
| htf_shuffled | val | 44 | +1.015% | 1.9 |
| htf_shuffled | test | 42 | -0.188% | 2.8 |
| htf_shuffled | test | 43 | +1.044% | 2.8 |
| htf_shuffled | test | 44 | -0.515% | 2.8 |
| htf_shuffled | oot | 42 | -1.875% | 16.5 |
| htf_shuffled | oot | 43 | -1.288% | 21.5 |
| htf_shuffled | oot | 44 | -3.106% | 20.0 |
| structure_shuffled | train | 42 | +0.138% | 5.1 |
| structure_shuffled | train | 43 | -0.410% | 4.8 |
| structure_shuffled | train | 44 | +1.742% | 4.3 |
| structure_shuffled | val | 42 | -0.697% | 1.2 |
| structure_shuffled | val | 43 | +0.465% | 1.7 |
| structure_shuffled | val | 44 | -0.837% | 1.6 |
| structure_shuffled | test | 42 | -0.577% | 1.4 |
| structure_shuffled | test | 43 | -0.293% | 1.1 |
| structure_shuffled | test | 44 | -0.584% | 1.1 |
| structure_shuffled | oot | 42 | -2.344% | 9.0 |
| structure_shuffled | oot | 43 | -0.768% | 6.5 |
| structure_shuffled | oot | 44 | -4.968% | 10.0 |

- **Kriterium (explizit):** Systematischer Vorteil je Familie (HTF/Struktur) nur, wenn geshuffelt **und** verschoben die Buy-&-Hold-Baseline um die Toleranz (0,5 %) schlagen **und** `max(shuffled, shifted) >= clean`; `ok` je Split = kein Flag. Δ control−clean = Kontroll-Rendite minus Clean-Rendite im selben Split (negative Werte = Kontrolle schlechter als die saubere MTF-Regel).
- Negativkontrolle gesamt: `ok=False` (alle vier Splits inkl. `train`), Bewertungssplits `val/test/oot`: `ok_evaluation_splits=True`; auffällig/flag in train (htf/structure). `train` ist nur Diagnose; `val`/`test`/`oot` sind für das Urteil maßgeblich.
- Einordnung `train` (Diagnose, nicht Bewertung): Buy & Hold ist dort stark negativ (−5,83 %), sodass geshuffelte HTF-/Struktur-Labels die Baseline schlagen (Buy & Hold um die Toleranz); `val`/`test`/`oot` sind ok. Das negative Urteil bleibt, weil kein kausaler Netto-Vorteil in Validation/Test/OOT besteht.

## Grenzen & Einordnung

- HTF-Mapping nutzt Bar-Startzeiten: ein 1Hour-Bar ist erst nach seinem Close (Start + 1 h) abgeschlossen und wird auf den Close der LTF-Bar gemappt; Änderungen späterer HTF-Bars ändern frühere LTF-Signale nicht (Leak-Test). Lücken: letzter abgeschlossener HTF-Zustand bleibt gültig.
- LTF-Segmente sind erst am nächsten SMA5/SMA10-Cross bestätigt (verzögert); ein Einstieg aus initialer Struktur (0 -> +1/-1) ist ausgeschlossen.
- MTF-Signalrelevanz-Lift (H=6): 1.121; 95%-KI schließt die Basisrate ein (siehe Tabelle), der Relevanzvorteil ist damit statistisch nicht abgesichert. Binäre PR-AUC (0/1, Ties gruppiert) ist nur begrenzt aussagekräftig und nach `n_bars_evaluated` gewichtet.
- ATR wird einmal je Gesamtserie berechnet und je Split geslict durchgereicht; ATR-Stop wird exakt zum Stop-Preis gefüllt (keine Gaps/Slippage darüber hinaus).
- 33 CSVs (11 Ticker × 5Min/15Min/1Hour), 22 LTF-Serien für die MTF-Paarung (1Hour dient als HTF); die Tests sind keine Anlageberatung und ein positives Einzelergebnis wäre kein Profitabilitätsversprechen.
- Keine Optimierung auf Test/OOT; Parameter-/Exitwahl ausschließlich auf Validation.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/run_a49.py --out-dir rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/results/run001
```

- Datenmanifest combined_sha256: `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`
- Dateien im Datenmanifest: 33
- Mapping: {'series': 22, 'detailed': {'AAPL_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'AAPL_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'AMZN_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'AMZN_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'DIA_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'DIA_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'GOOG_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'GOOG_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'JNJ_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'JNJ_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'JPM_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'JPM_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'MSFT_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'MSFT_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'NVDA_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'NVDA_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'SPCX_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'SPCX_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'V_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'V_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'WMT_15Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}, 'WMT_5Min': {'n_ltf': 2000, 'n_mapped': 2000, 'n_without_completed_htf': 0}}, 'gap_policy': 'letzter abgeschlossener HTF-Bar bleibt bis zum naechsten gueltig'}
