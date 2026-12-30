# A48 – Marktstruktur (HH/HL/LH/LL) + SMA(38/80): Bericht

- Experiment-ID: `20261230_a48_marktstruktur_sma004`
- Seeds (Negativkontrolle): [42, 43, 44]; deterministischer Backtest
- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.
- Kosten: 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel.
- Auswahl auf Validation: `swing_k=2`, `mode=pattern`, `max_hold_bars=None`, `atr_stop_mult=0.0`.
- Dauer: 42.4s

## Urteil

**widerlegt/nicht bestätigt: weder durchgängig positive Konkordanz/Relevanz noch kausaler Netto-Vorteil über alle Splits.**

- (a) Ist die Kombination als Methode zur Richtungsbestimmung bewährt? nein – Konkordanz/Relevanz der Kombination nicht belastbar bestätigt.
- (b) Lässt sie sich netto gewinnbringend ausnutzen? nein – kein kausaler Netto-Vorteil über Validation, Test und OOT.
- Kausaler Netto-Vorteil / Paket-Export: `False` (bestehende RHCharting-Pakete unverändert; kein neues Paket ohne bestätigten Vorteil).

## Methodenvergleich: Konkordanz & Lead/Lag (kausal)

- Gültige Bars gesamt: 62551, beidseitig gerichtet: 62551
- Übereinstimmung: 36313 (58.05%), Widerspruch: 26238 (41.95%)
- Lead Struktur vor SMA (up): n=584, Mittel 24.606164383561644 Bars (positiv = Struktur früher)
- Lead Struktur vor SMA (down): n=569, Mittel 24.757469244288224 Bars (positiv = Struktur früher)
- Lead SMA vor Struktur: n=658, Mittel 21.95288753799392 Bars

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
| combination | 1243 | 27.03% (24.64%–29.57%) | 31.83% | 0.849 | 0.314 |
| combination_break | 1285 | 14.94% (13.10%–17.00%) | 31.68% | 0.472 | 0.309 |
| combination_pattern | 1243 | 27.03% (24.64%–29.57%) | 31.83% | 0.849 | 0.314 |
| sma_cross | 845 | 27.22% (24.33%–30.32%) | 31.78% | 0.857 | 0.314 |
| structure_break | 3126 | 14.36% (13.18%–15.64%) | 31.56% | 0.455 | 0.303 |
| structure_expost_break | 2328 | 11.86% (10.60%–13.23%) | 31.69% | 0.374 | 0.304 |
| structure_expost_pattern | 2928 | 26.67% (25.10%–28.31%) | 31.48% | 0.847 | 0.313 |
| structure_pattern | 2928 | 26.30% (24.73%–27.92%) | 31.96% | 0.823 | 0.312 |

### Relevanz je Timeframe (Kombination)

| Timeframe | n Signale | Trefferquote | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 394 | 26.40% | 29.36% | 0.899 | 0.295 |
| 1Hour | 424 | 30.66% | 34.80% | 0.881 | 0.341 |
| 5Min | 425 | 24.00% | 31.42% | 0.764 | 0.306 |

## Backtest netto nach Kosten (5+1 bps pro Positionswechsel)

| Methode | Split | Ø Rendite | Median | Ø Trades | Max DD | Trefferquote |
|---|---|---:|---:|---:|---:|---:|
| buy_hold | val | +0.097% | +1.169% | 1.0 | 7.88% | 56.67% |
| buy_hold | test | +1.905% | +1.973% | 1.0 | 7.70% | 73.33% |
| buy_hold | oot | +11.969% | +0.629% | 1.0 | 10.93% | 66.67% |
| combination_break | val | +0.606% | +1.017% | 9.0 | 4.61% | 39.11% |
| combination_break | test | +0.304% | -0.346% | 8.8 | 5.46% | 40.68% |
| combination_break | oot | -12.721% | -13.183% | 59.7 | 19.05% | 15.08% |
| combination_pattern | val | +1.571% | +0.972% | 8.5 | 5.04% | 42.19% |
| combination_pattern | test | -2.148% | -1.076% | 8.7 | 6.70% | 37.16% |
| combination_pattern | oot | -7.764% | -4.011% | 53.0 | 15.61% | 10.69% |
| flat | val | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | test | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | oot | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| sma | val | +1.869% | +2.612% | 4.6 | 6.39% | 42.45% |
| sma | test | -1.251% | -0.015% | 4.8 | 7.84% | 36.36% |
| sma | oot | -9.856% | +1.048% | 26.7 | 19.99% | 15.00% |
| structure_break | val | -0.807% | -0.478% | 14.7 | 7.29% | 39.23% |
| structure_break | test | +1.604% | -0.731% | 13.9 | 7.24% | 40.43% |
| structure_break | oot | -15.169% | -14.557% | 95.3 | 25.62% | 33.22% |
| structure_pattern | val | +1.085% | +0.608% | 13.6 | 7.37% | 37.25% |
| structure_pattern | test | -3.096% | -2.161% | 13.6 | 8.96% | 26.78% |
| structure_pattern | oot | -6.172% | -9.948% | 81.0 | 15.52% | 25.10% |

## Negativkontrolle

| Kontrolle | Split | Ø Rendite | Ø Trades |
|---|---|---:|---:|
| combination_shifted | val | -1.905% | 8.8 |
| combination_shifted | test | +2.068% | 8.7 |
| combination_shuffled | val | -13.061% | 117.0 |
| combination_shuffled | test | -13.261% | 118.5 |
| sma_shifted | val | -1.890% | 4.8 |
| sma_shifted | test | +0.878% | 4.6 |
| sma_shuffled | val | -15.724% | 147.6 |
| sma_shuffled | test | -16.322% | 146.4 |
| structure_shifted | val | -2.071% | 13.6 |
| structure_shifted | test | +4.274% | 13.8 |
| structure_shuffled | val | -16.317% | 146.1 |
| structure_shuffled | test | -16.316% | 148.3 |

- Negativkontrolle ok (kein systematischer Vorteil): `True`

## Grenzen & Einordnung

- Struktur ist bestätigungsbasiert und damit verzögert; die Ex-post-Variante zeigt die obere Grenze ohne Bestätigungsverzögerung, ist aber nicht handelbar.
- 33 CSVs (11 Ticker × 5Min/15Min/1Hour); die Tests sind keine Anlageberatung, und ein positives Einzelergebnis wäre kein Profitabilitätsversprechen.
- Keine Optimierung auf Test/OOT; Parameterwahl ausschließlich auf Validation.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a48_marktstruktur_sma004/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/run001
```

- Datenmanifest combined_sha256: `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`
- Dateien im Datenmanifest: 33
