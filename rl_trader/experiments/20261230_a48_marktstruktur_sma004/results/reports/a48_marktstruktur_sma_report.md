# A48 – Marktstruktur (HH/HL/LH/LL) + SMA(38/80): Bericht

- Experiment-ID: `20261230_a48_marktstruktur_sma004`
- Seeds (Negativkontrolle): [42, 43, 44]; deterministischer Backtest
- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.
- Kosten: 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel.
- Auswahl auf Validation: `swing_k=2`, `mode=pattern`, `max_hold_bars=None`, `atr_stop_mult=0.0`.
- Dauer: 44.3s

## Urteil

**widerlegt/nicht bestätigt: weder durchgängig positive Konkordanz/Relevanz noch kausaler Netto-Vorteil über alle Splits.**

- (a) Ist die Kombination als Methode zur Richtungsbestimmung bewährt? nein – Konkordanz/Relevanz der Kombination nicht belastbar bestätigt.
- (b) Lässt sie sich netto gewinnbringend ausnutzen? nein – kein kausaler Netto-Vorteil über Validation, Test und OOT.
- Kausaler Netto-Vorteil / Paket-Export: `False` (Export-Kriterium: netto positiv über alle Splits, besser als Struktur/SMA allein, Buy & Hold und Flat, Negativkontrolle bestanden; bestehende RHCharting-Pakete unverändert, kein neues Paket ohne bestätigten Vorteil).

## Methodenvergleich: Konkordanz & Lead/Lag (kausal)

- Gültige Bars gesamt: 62551, beidseitig gerichtet: 62551
- Übereinstimmung: 36313 (58.05%), Widerspruch: 26238 (41.95%)
- Lead Struktur vor SMA (up): n=584, Mittel 24.61 Bars (positiv = Struktur früher)
- Lead Struktur vor SMA (down): n=569, Mittel 24.76 Bars (positiv = Struktur früher)
- Lead SMA vor Struktur: n=658, Mittel 21.95 Bars

### Konkordanz je Timeframe

| Timeframe | n beidseitig | Übereinstimmung | Widerspruch |
|---|---:|---:|---:|
| 15Min | 21131 | 59.13% | 40.87% |
| 1Hour | 20289 | 57.20% | 42.80% |
| 5Min | 21131 | 57.80% | 42.20% |

## Relevanzstatistik (kausal, H=6)

Trefferquote/Basisrate/Lift/PR-AUC für Richtungswechsel-Signale gegen Wendepunkt-Labels (`swing_high_low`); Ex-post-Struktur (`causal=False`) ist als Lookahead-Obergrenze klar getrennt und nicht handelbar.

| Methode | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| combination_break | 1283 | 14.96% (13.12%–17.02%) | 31.68% | 0.472 | 0.314 |
| combination_pattern | 1241 | 27.07% (24.68%–29.62%) | 31.83% | 0.851 | 0.315 |
| sma_cross | 844 | 27.25% (24.36%–30.35%) | 31.78% | 0.858 | 0.315 |
| structure_break | 3115 | 14.41% (13.22%–15.69%) | 31.56% | 0.457 | 0.313 |
| structure_expost_break | 2318 | 11.91% (10.65%–13.29%) | 31.69% | 0.376 | 0.314 |
| structure_expost_pattern | 2923 | 26.72% (25.15%–28.35%) | 31.48% | 0.849 | 0.314 |
| structure_pattern | 2919 | 26.38% (24.81%–28.01%) | 31.96% | 0.825 | 0.314 |

### Relevanz je Timeframe (Kombination)

| Timeframe | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 394 | 26.40% (22.29%–30.96%) | 29.36% | 0.899 | 0.290 |
| 1Hour | 422 | 30.81% (26.59%–35.37%) | 34.80% | 0.885 | 0.344 |
| 5Min | 425 | 24.00% (20.18%–28.28%) | 31.42% | 0.764 | 0.310 |

### Relevanz je Ticker (Kombination)

| Ticker | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| AAPL | 106 | 26.42% (18.95%–35.53%) | 32.23% | 0.819 | 0.320 |
| AMZN | 113 | 27.43% (20.05%–36.30%) | 31.55% | 0.870 | 0.312 |
| DIA | 114 | 29.82% (22.20%–38.77%) | 31.91% | 0.935 | 0.315 |
| GOOG | 115 | 27.83% (20.45%–36.63%) | 31.79% | 0.875 | 0.314 |
| JNJ | 108 | 23.15% (16.20%–31.94%) | 30.85% | 0.750 | 0.303 |
| JPM | 124 | 33.87% (26.14%–42.57%) | 33.18% | 1.021 | 0.329 |
| MSFT | 117 | 26.50% (19.34%–35.15%) | 31.47% | 0.842 | 0.310 |
| NVDA | 115 | 25.22% (18.17%–33.87%) | 30.32% | 0.832 | 0.298 |
| SPCX | 107 | 22.43% (15.56%–31.21%) | 32.73% | 0.685 | 0.321 |
| V | 109 | 27.52% (20.01%–36.56%) | 33.37% | 0.825 | 0.326 |
| WMT | 113 | 26.55% (19.28%–35.36%) | 31.65% | 0.839 | 0.314 |

## Backtest netto nach Kosten (5+1 bps pro Positionswechsel)

| Methode | Split | Ø Rendite | Median | Ø Trades | Max DD | Trefferquote |
|---|---|---:|---:|---:|---:|---:|
| buy_hold | val | +0.097% | +1.169% | 1.0 | 7.88% | 56.67% |
| buy_hold | test | +1.905% | +1.973% | 1.0 | 7.70% | 73.33% |
| buy_hold | oot | +11.969% | +0.629% | 1.0 | 10.93% | 66.67% |
| combination_break | val | +0.606% | +1.017% | 9.0 | 4.61% | 38.38% |
| combination_break | test | +0.304% | -0.346% | 8.8 | 5.46% | 37.64% |
| combination_break | oot | -12.721% | -13.183% | 59.7 | 19.05% | 36.31% |
| combination_pattern | val | +1.571% | +0.972% | 8.5 | 5.04% | 41.41% |
| combination_pattern | test | -2.148% | -1.076% | 8.7 | 6.70% | 40.23% |
| combination_pattern | oot | -7.764% | -4.011% | 53.0 | 15.61% | 35.85% |
| flat | val | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | test | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | oot | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| sma | val | +1.869% | +2.612% | 4.6 | 6.39% | 46.04% |
| sma | test | -1.251% | -0.015% | 4.8 | 7.84% | 38.46% |
| sma | oot | -9.856% | +1.048% | 26.7 | 19.99% | 40.00% |
| structure_break | val | -0.807% | -0.478% | 14.7 | 7.29% | 36.96% |
| structure_break | test | +1.604% | -0.731% | 13.9 | 7.24% | 35.17% |
| structure_break | oot | -15.169% | -14.557% | 95.3 | 25.62% | 31.82% |
| structure_pattern | val | +1.085% | +0.608% | 13.6 | 7.37% | 35.78% |
| structure_pattern | test | -3.096% | -2.161% | 13.6 | 8.96% | 34.40% |
| structure_pattern | oot | -6.172% | -9.948% | 81.0 | 15.52% | 34.98% |

## Negativkontrolle

| Kontrolle | Split | Ø Rendite | Ø Trades |
|---|---|---:|---:|
| combination_shifted | val | -1.905% | 8.8 |
| combination_shifted | test | +2.068% | 8.7 |
| combination_shifted | oot | -8.281% | 52.3 |
| combination_shuffled | val | -13.061% | 117.0 |
| combination_shuffled | test | -13.261% | 118.5 |
| combination_shuffled | oot | -59.991% | 746.9 |
| sma_shifted | val | -1.890% | 4.8 |
| sma_shifted | test | +0.878% | 4.6 |
| sma_shifted | oot | -0.021% | 26.0 |
| sma_shuffled | val | -15.724% | 147.6 |
| sma_shuffled | test | -16.322% | 146.4 |
| sma_shuffled | oot | -67.914% | 924.2 |
| structure_shifted | val | -2.071% | 13.6 |
| structure_shifted | test | +4.274% | 13.8 |
| structure_shifted | oot | -15.932% | 80.3 |
| structure_shuffled | val | -16.317% | 146.1 |
| structure_shuffled | test | -16.316% | 148.3 |
| structure_shuffled | oot | -67.370% | 942.4 |

- Negativkontrolle ok (kein systematischer Vorteil): `True`

## Grenzen & Einordnung

- Struktur ist bestätigungsbasiert und damit verzögert; die Ex-post-Variante zeigt die obere Grenze ohne Bestätigungsverzögerung (Ex-post-Lift `pattern` 0.849 vs. kausal 0.825 – leicht höher, aber ebenfalls unter der Basisrate), ist aber nicht handelbar.
- Lead/Lag paart jedes Ereignis mit dem nächsten gleichgerichteten Gegenereignis innerhalb von max. 50 Bars; nicht paarige Ereignisse gehen nicht ein (Limitation der Metrik).
- ATR-Stop wird exakt zum Stop-Preis gefüllt (keine Gaps/Slippage darüber hinaus; die 5+1 bps pro Positionswechsel werden zusätzlich berechnet).
- 33 CSVs (11 Ticker × 5Min/15Min/1Hour); die Tests sind keine Anlageberatung, und ein positives Einzelergebnis wäre kein Profitabilitätsversprechen.
- Keine Optimierung auf Test/OOT; Parameterwahl ausschließlich auf Validation.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a48_marktstruktur_sma004/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/run001
```

- Datenmanifest combined_sha256: `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`
- Dateien im Datenmanifest: 33
