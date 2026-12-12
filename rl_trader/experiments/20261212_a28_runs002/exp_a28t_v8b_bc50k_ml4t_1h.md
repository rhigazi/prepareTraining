# Experiment a28t_v8b_bc50k_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_bc50k` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_bc50k_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 113.8 s | **Dauer Eval (val):** 13.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 50000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_bc50k_ml4t_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc50k_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 50000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=50000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 50000 Transitions; collecting=50000, BC-Abschluss-Accuracy=0.994

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.70 %
- Netto-PnL (Val): 1188.42 $
- MaxDD (Val, Mittel über Serien): 4.05 %
- Win-Rate: 38.78 %
- Trade-Anzahl: 49
- KO-Anzahl / KO-Rate: 20 / 40.82 %
- Gebühren: 780.00 $ (Gross 1968.42 $, Fee/Gross 0.3962570013668648)
- Ø Haltedauer (Bars): 22.857142857142858
- Exit-Gründe: {'knockout': 20, 'close': 10, 'mid_target': 10, 'eod': 4, 'be_stop': 5}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -2.97 % / 7.31 %
- Worst MaxDD (Serie): 6.20 %, Median-Return: 1.84 %, Ø Sharpe: 0.3103929413858167
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 49], Größen: [0, 49]
- BE-Arming/-Stops: 13 / 5, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 75 / 50

## Beobachtung

Policy handelt greedy in Val (49 Trades, Netto-Return 1.70 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 50000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.1, rew=-0.0154, ent=0.015 (Sampling-Policy ≠ greedy Eval-Policy).

