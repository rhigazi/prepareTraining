# Experiment a28t_v8b_be08_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_be08` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_be08_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 92.1 s | **Dauer Eval (val):** 14.2 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_be08_ml4t_1h --iterations 60 --seed 42 --variant v8b --be-trigger-progress 0.8
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_be08_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --be-trigger-progress 0.8`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.987

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.38 %
- Netto-PnL (Val): 964.07 $
- MaxDD (Val, Mittel über Serien): 4.22 %
- Win-Rate: 40.82 %
- Trade-Anzahl: 49
- KO-Anzahl / KO-Rate: 19 / 38.78 %
- Gebühren: 790.00 $ (Gross 1754.07 $, Fee/Gross 0.45038080113246814)
- Ø Haltedauer (Bars): 19.877551020408163
- Exit-Gründe: {'knockout': 19, 'close': 12, 'be_stop': 4, 'mid_target': 10, 'eod': 4}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -2.83 % / 10.20 %
- Worst MaxDD (Serie): 6.54 %, Median-Return: 0.20 %, Ø Sharpe: 0.25268443933658097
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 49], Größen: [0, 49]
- BE-Arming/-Stops: 8 / 4, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 72 / 53

## Beobachtung

Policy handelt greedy in Val (49 Trades, Netto-Return 1.38 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=7.2, rew=-0.0194, ent=0.030 (Sampling-Policy ≠ greedy Eval-Policy).

