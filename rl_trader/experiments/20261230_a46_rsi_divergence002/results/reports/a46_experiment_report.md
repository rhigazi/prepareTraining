# A46 – RSI-Divergenzen groesser trainieren: Experimentbericht

- Experiment-ID: `20261230_a46_rsi_divergence002`
- Seeds: [42, 43, 44] (fixiert), Splits: 70/15/15 + OOT Ticker AAPL
- Budget: 50 Iterationen je Lauf, 2 Envs, Rollout 32, Episode 64, 12 Kandidaten, 3 Seeds
- Auswahl ausschließlich auf **Validation**, Test/OOT einmalige Bewertung.
- Aktion/Kosten: klassische Spot-Umgebung, 5.0 bps Kommission + 1.0 bps Slippage pro Positionswechsel; KO-Rate im Spot-Modell = 0.

## Gewählte Parameter (auf Validation)

```json
{
  "rsi_period": 14,
  "lookback": 100,
  "min_gap": 5,
  "mode": "regular",
  "tolerance": 2.0,
  "price_tolerance_atr": 0.0,
  "atr_period": 14,
  "sma_fast": 38,
  "sma_slow": 80
}
```

## Vergleich Baseline vs. Divergenz-Variante (Seed-Mittel)

| Methode | Split | Netto nach Gebühren | Trades | Max DD | KO-Rate |
|---|---|---:|---:|---:|---:|
| Baseline (ohne Divergenz) | validation | +0.1065% | 13.0 | 1.50% | 0% |
| Baseline (ohne Divergenz) | test | +0.3401% | 18.3 | 1.40% | 0% |
| Baseline (ohne Divergenz) | oot | -0.6032% | 1.7 | 5.52% | 0% |
| Divergenz (Gewinner) | validation | +0.0466% | 12.3 | 0.24% | 0% |
| Divergenz (Gewinner) | test | -0.1713% | 16.7 | 0.64% | 0% |
| Divergenz (Gewinner) | oot | -0.8615% | 4.0 | 2.11% | 0% |
| Negativkontrolle geshuffelt | validation | +0.0108% | 6.3 | 0.18% | 0% |
| Negativkontrolle geshuffelt | test | +0.0602% | 9.7 | 0.38% | 0% |
| Negativkontrolle verschoben | validation | +0.0108% | 5.3 | 0.15% | 0% |
| Negativkontrolle verschoben | test | -0.0088% | 5.3 | 0.26% | 0% |

## Relevanz-Statistik (Wendepunkt-Definition `swing_high_low`, Horizont 6 Bars)

| Split | Signale | Trefferquote | Basisrate | Lift | PR-AUC | n Bulle | n Bär |
|---|---:|---:|---:|---:|---:|---:|---:|
| val | 3 | 0.00% | 30.99% | 0.000 | 0.003 | 3 | 0 |
| test | 1 | 100.00% | 31.52% | 3.172 | 0.005 | 1 | 0 |
| oot | 43 | 60.47% | 31.65% | 1.911 | 0.269 | 35 | 8 |

## Negativkontrolle

- Geshuffelte Divergenz-Labels: val netto +0.0108%, Test +0.0602%
- Zeitlich verschobene Labels: val netto +0.0108%, Test -0.0088%
- Systematischer Vorteil geshuffelt/verschoben: False/False (ok=True)

## Einordnung (ehrlich, ohne Profitabilitaetsbehauptung)

- Baseline (ohne Divergenz) Validation netto +0.1065% vs. Gewinner +0.0466% -> **RL-Erfolgskriterium auf Validation nicht erfuellt** (Baseline staerker).
- Test: Baseline +0.3401% vs. Gewinner -0.1713%; OOT: Baseline -0.6032% vs. Gewinner -0.8615%.
- Laeufe des Gewinners: 3 Seeds; Relevanz val n=3 (Lift 0.0), test n=1 (Lift 3.1721625766871164), oot n=43 (Lift 1.910539859258481).
- Negativkontrolle ok=True: geshuffelt/verschoben zeigen keinen systematischen Vorteil auf Validation.

## Grenzen & Hinweise

- Kleine Stichprobe (11 Ticker × 3 Timeframes); keine Profitabilitätszusage.
- Divergenz-Parameter werden nur auf `val` gewählt; Test/OOT einmalig bewertet.
- Gitter- und SMA-Cross-Statistik: siehe `results/grid/` und `results/reports/a46_grid_report.md` bzw. `a46_sma_cross_report.md`.
