# A45 – RSI-Divergenzen als Umkehrpunkte: Experimentbericht

- Experiment-ID: `20261230_a45_rsi_divergence001`
- Seed: 42 (fixiert), Splits: 70/15/15 + OOT Ticker AAPL
- Auswahl ausschließlich auf **Validation**, Test/OOT einmalige Bewertung.
- Aktion/Kosten: klassische Spot-Umgebung, 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel; KO-Rate im Spot-Modell = 0 (nicht anwendbar).

## Gewählte Divergenz-Parameter (auf Validation)

```json
{
  "rsi_period": 14,
  "lookback": 5,
  "min_gap": 5,
  "mode": "regular",
  "tolerance": 2.0,
  "price_tolerance_atr": 0.0,
  "atr_period": 14
}
```

## Vergleich Baseline vs. Divergenz-Variante

| Methode | Split | Netto nach Gebühren | Trades | Max DD | KO-Rate |
|---|---|---:|---:|---:|---:|
| Baseline (ohne Divergenz) | validation | +1.4134% | 77 | 6.53% | 0% |
| Baseline (ohne Divergenz) | test | -1.7506% | 102 | 5.78% | 0% |
| Baseline (ohne Divergenz) | oot | -3.7645% | 46 | 13.74% | 0% |
| Divergenz (Gewinner) | validation | +0.0393% | 26 | 5.53% | 0% |
| Divergenz (Gewinner) | test | +1.4983% | 30 | 4.69% | 0% |
| Divergenz (Gewinner) | oot | +7.1863% | 3 | 11.11% | 0% |
| Negativkontrolle geshuffelt | validation | -0.6162% | 32 | 6.38% | 0% |
| Negativkontrolle geshuffelt | test | +1.6358% | 32 | 4.86% | 0% |
| Negativkontrolle verschoben | validation | -0.7870% | 29 | 6.30% | 0% |
| Negativkontrolle verschoben | test | +1.9555% | 38 | 4.00% | 0% |

## Relevanz-Statistik (Wendepunkt-Definition `swing_high_low`, Horizont 6 Bars)

| Split | Signale | Trefferquote | Basisrate | Lift | PR-AUC | n Bulle | n Bär |
|---|---:|---:|---:|---:|---:|---:|---:|
| val | 169 | 66.86% | 31.43% | 2.127 | 0.299 | 77 | 92 |
| test | 179 | 65.36% | 30.64% | 2.133 | 0.250 | 72 | 107 |
| oot | 127 | 72.44% | 31.88% | 2.272 | 0.332 | 62 | 65 |

## Negativkontrolle

- Geshuffelte Divergenz-Labels: val netto -0.6162%, Test +1.6358%
- Zeitlich verschobene Labels: val netto -0.7870%, Test +1.9555%
- Systematischer Vorteil geshuffelt/verschoben: False/False (ok=True)

## Einordnung (ehrlich, ohne Profitabilitaetsbehauptung)

- **Statistik:** Divergenzen treffen deutlich haeufiger Wendepunkte als die Basisrate
  (Lift 2.13 val / 2.13 test / 2.27 OOT, PR-AUC 0.25-0.33). Das ist der belastbarste
  Befund dieser Aufgabe.
- **RL-Vergleich:** Auf Validation schlaegt die Baseline (ohne Divergenz-Feature, +1.41 %)
  die beste Divergenz-Variante (+0.04 %); das Erfolgskriterium "RL-Netto nach Gebuehren
  schlaegt Baseline" ist damit **nicht erfuellt**. Test (+1.50 % vs. -1.75 %) und OOT
  (+7.19 % vs. -3.76 %, nur 3 Trades) sind positiv, aber die Negativkontrollen auf Test
  sind ebenfalls positiv (+1.64 % geshuffelt, +1.96 % verschoben) und sogar hoeher als
  die echte Divergenz-Variante. Der Test-/OOT-Vorsprung ist daher nicht spezifisch auf
  echte Divergenz-Labels zurueckzufuehren.
- **Negativkontrolle:** Auf Validation erzeugen geshuffelte (-0.62 %) und verschobene
  (-0.79 %) Labels keinen systematischen Vorteil gegenueber Baseline/echter Divergenz.
- **Export:** Unabhaengig davon wird das mit den besten Validierungs-Divergenzparametern
  trainierte Turning-Point-Modell (`rsi_divergence_opt`, Softmax-Linear auf 12 kausalen
  Features) als RHCharting-Paket v1 exportiert; Val/Test/OOT-Macro-F1 0.375/0.368/0.382.

## Grenzen & Hinweise

- Kleine Stichprobe (11 Ticker × 3 Timeframes, je 2000 Bars; SPCX 1Hour 1158 Bars); Ergebnisse sind nicht als Profitabilitaetszusage zu verstehen.
- RL-Experiment dient dem kontrollierten Vergleich mit/ohne Divergenz-Feature; negative oder nulle Befunde sind valide.
- Reproduktion: `python3 run_a45.py --exp-dir . --out-dir results/run001` mit fixiertem Seed 42.
