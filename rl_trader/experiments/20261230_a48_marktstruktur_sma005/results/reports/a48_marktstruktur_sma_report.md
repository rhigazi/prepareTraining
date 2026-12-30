# A48 – Marktstruktur (SMA5/SMA10-Segmente) + SMA(38/80): Bericht (Methoden-Korrektur)

- Experiment-ID: `20261230_a48_marktstruktur_sma005` (ersetzt die überholte Mappe `..._sma004`)
- SMAs auf Close: SMA5/SMA10 für Segmente, SMA38/SMA80 für die Richtung.
- Segmente: SMA5>SMA10 → lokales High = höchstes High; SMA5<SMA10 → lokales Low = tiefstes Low; Bestätigung erst am nächsten SMA5/SMA10-Cross (Cross-Bar).
- Seeds (Negativkontrolle): [42, 43, 44]; deterministischer Backtest
- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.
- Kosten: 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel.
- Auswahl auf Validation: `max_hold_bars=None`, `atr_stop_mult=0.0`.
- Dauer: 19.4s

## Urteil

**teilweise/nicht bestätigt: Struktur und SMA sind mehrheitlich konkordant (Struktur als Frühindikator), aber die Kombination trifft Richtungswechsel nicht besser als die Basisrate (Lift < 1) und liefert keinen kausalen Netto-Vorteil über alle Splits.**

- (a) Ist die Kombination als Methode zur Richtungsbestimmung bewährt? teilweise – mehrheitlich konkordant und Struktur führt SMA38/80, aber Relevanzlift der Kombination < 1; als Methode nicht durchgängig bestätigt.
- (b) Lässt sie sich netto gewinnbringend ausnutzen? nein – kein kausaler Netto-Vorteil über Validation, Test und OOT.
- Kausaler Netto-Vorteil / Paket-Export: `False` (Export-Kriterium: netto positiv über alle Splits, besser als Struktur/SMA allein, Buy & Hold und Flat, Negativkontrolle bestanden; bestehende RHCharting-Pakete unverändert, kein neues Paket ohne bestätigten Vorteil).

## Methodenvergleich: Konkordanz & Lead/Lag (kausal)

- Gültige Bars gesamt: 62551, beidseitig gerichtet: 62546
- Übereinstimmung: 44260 (70.76%), Widerspruch: 18286 (29.24%)
- Lead Struktur vor SMA38/80 (up): n=284, Mittel 17.92 Bars (positiv = Struktur früher)
- Lead Struktur vor SMA38/80 (down): n=301, Mittel 17.61 Bars (positiv = Struktur früher)
- Lead SMA38/80 vor Struktur: n=393, Mittel 20.39 Bars

### Konkordanz je Timeframe

| Timeframe | n beidseitig | Übereinstimmung | Widerspruch |
|---|---:|---:|---:|
| 15Min | 21131 | 70.91% | 29.09% |
| 1Hour | 20284 | 70.66% | 29.34% |
| 5Min | 21131 | 70.72% | 29.28% |

## Relevanzstatistik (kausal, H=6)

Trefferquote/Basisrate/Lift/PR-AUC für Richtungswechsel-Signale gegen Wendepunkt-Labels (`swing_high_low`); Ex-post-Struktur (`causal=False`) ist als Lookahead-Obergrenze klar getrennt und nicht handelbar.

| Methode | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| combination | 574 | 30.66% (27.03%–34.55%) | 31.76% | 0.965 | 0.315 |
| sma_cross | 844 | 27.25% (24.36%–30.35%) | 31.78% | 0.858 | 0.315 |
| structure | 1361 | 34.17% (31.69%–36.73%) | 31.76% | 1.076 | 0.315 |
| structure_expost | 1364 | 44.50% (41.88%–47.15%) | 31.34% | 1.420 | 0.317 |

### Relevanz je Timeframe (Kombination)

| Timeframe | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| 15Min | 208 | 29.33% (23.56%–35.84%) | 29.32% | 1.000 | 0.291 |
| 1Hour | 183 | 32.79% (26.40%–39.88%) | 34.77% | 0.943 | 0.344 |
| 5Min | 183 | 30.05% (23.88%–37.05%) | 31.27% | 0.961 | 0.311 |

### Relevanz je Ticker (Kombination)

| Ticker | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |
|---|---:|---:|---:|---:|---:|
| AAPL | 51 | 27.45% (17.11%–40.95%) | 32.07% | 0.856 | 0.320 |
| AMZN | 56 | 30.36% (19.90%–43.34%) | 31.56% | 0.962 | 0.312 |
| DIA | 46 | 32.61% (20.87%–47.03%) | 31.96% | 1.020 | 0.315 |
| GOOG | 48 | 31.25% (19.95%–45.33%) | 31.62% | 0.988 | 0.314 |
| JNJ | 51 | 25.49% (15.55%–38.87%) | 30.53% | 0.835 | 0.303 |
| JPM | 50 | 36.00% (24.14%–49.86%) | 33.09% | 1.088 | 0.328 |
| MSFT | 44 | 29.55% (18.16%–44.22%) | 31.28% | 0.945 | 0.310 |
| NVDA | 57 | 31.58% (21.00%–44.48%) | 30.23% | 1.044 | 0.299 |
| SPCX | 48 | 35.42% (23.43%–49.56%) | 32.58% | 1.087 | 0.322 |
| V | 66 | 27.27% (18.00%–39.04%) | 33.24% | 0.821 | 0.326 |
| WMT | 57 | 31.58% (21.00%–44.48%) | 31.60% | 0.999 | 0.314 |

## Backtest netto nach Kosten (5+1 bps pro Positionswechsel)

| Methode | Split | Ø Rendite | Median | Ø Trades | Max DD | Trefferquote |
|---|---|---:|---:|---:|---:|---:|
| buy_hold | val | +0.097% | +1.169% | 1.0 | 7.88% | 56.67% |
| buy_hold | test | +1.905% | +1.973% | 1.0 | 7.70% | 73.33% |
| buy_hold | oot | +11.969% | +0.629% | 1.0 | 10.93% | 66.67% |
| combination | val | +1.871% | +1.658% | 5.3 | 5.43% | 47.80% |
| combination | test | -1.006% | +0.165% | 5.5 | 7.27% | 35.54% |
| combination | oot | -5.267% | -2.437% | 34.3 | 12.30% | 36.89% |
| flat | val | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | test | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| flat | oot | +0.000% | +0.000% | 0.0 | 0.00% | 0.00% |
| sma | val | +1.869% | +2.612% | 4.6 | 6.39% | 46.04% |
| sma | test | -1.251% | -0.015% | 4.8 | 7.84% | 38.46% |
| sma | oot | -9.856% | +1.048% | 26.7 | 19.99% | 40.00% |
| structure | val | +1.742% | +1.492% | 6.4 | 6.90% | 42.41% |
| structure | test | -0.704% | +0.008% | 6.8 | 8.67% | 38.05% |
| structure | oot | +0.248% | -5.173% | 42.3 | 13.26% | 33.86% |

## Negativkontrolle

| Kontrolle | Split | Ø Rendite | Ø Trades |
|---|---|---:|---:|
| combination_shifted | val | -1.146% | 5.4 |
| combination_shifted | test | -1.146% | 5.3 |
| combination_shifted | oot | +3.972% | 33.3 |
| combination_shuffled | val | -14.846% | 131.8 |
| combination_shuffled | test | -14.032% | 131.3 |
| combination_shuffled | oot | -63.544% | 802.0 |
| sma_shifted | val | -1.890% | 4.8 |
| sma_shifted | test | +0.878% | 4.6 |
| sma_shifted | oot | -0.021% | 26.0 |
| sma_shuffled | val | -15.724% | 147.6 |
| sma_shuffled | test | -16.322% | 146.4 |
| sma_shuffled | oot | -67.914% | 924.2 |
| structure_shifted | val | -0.570% | 6.6 |
| structure_shifted | test | -3.184% | 6.6 |
| structure_shifted | oot | +9.685% | 41.7 |
| structure_shuffled | val | -17.065% | 146.9 |
| structure_shuffled | test | -14.907% | 145.7 |
| structure_shuffled | oot | -69.003% | 919.0 |

- Negativkontrolle ok (kein systematischer Vorteil): `True`

## Grenzen & Einordnung

- Segment-Extrema sind erst am nächsten SMA5/SMA10-Cross bestätigt und daher verzögert; die Ex-post-Variante (Extrem am tatsächlichen Extrempunkt) ist Lookahead-Obergrenze (Lift 1.420 vs. kausal 1.076) und nicht handelbar.
- EQ-Vergleich benachbarter Highs/Lows nutzt relative Toleranz 1e-12; bei EQ/Mischung bleibt die vorherige Strukturrichtung erhalten (Hysterese).
- Lead/Lag paart jedes Ereignis mit dem nächsten gleichgerichteten Gegenereignis innerhalb von max. 50 Bars; nicht paarige Ereignisse gehen nicht ein (Limitation der Metrik).
- ATR-Stop wird exakt zum Stop-Preis gefüllt (keine Gaps/Slippage darüber hinaus; die 5+1 bps pro Positionswechsel werden zusätzlich berechnet).
- 33 CSVs (11 Ticker × 5Min/15Min/1Hour); die Tests sind keine Anlageberatung, und ein positives Einzelergebnis wäre kein Profitabilitätsversprechen.
- Keine Optimierung auf Test/OOT; Parameterwahl ausschließlich auf Validation.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a48_marktstruktur_sma005/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma005/results/run001
```

- Datenmanifest combined_sha256: `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`
- Dateien im Datenmanifest: 33
