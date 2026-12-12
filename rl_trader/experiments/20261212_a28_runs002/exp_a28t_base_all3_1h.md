# Experiment a28t_base_all3_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `all_3` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_all3_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 316.9 s | **Dauer Eval (val):** 34.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile all_3 --timeframes 1Hour --run-name a28t_base_all3_1h --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_all3_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile all_3`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.982

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.12 %
- Netto-PnL (Val): 784.47 $
- MaxDD (Val, Mittel über Serien): 6.39 %
- Win-Rate: 54.89 %
- Trade-Anzahl: 184
- KO-Anzahl / KO-Rate: 42 / 22.83 %
- Gebühren: 3260.00 $ (Gross 4044.47 $, Fee/Gross 0.8060389220023032)
- Ø Haltedauer (Bars): 9.25
- Exit-Gründe: {'close': 101, 'knockout': 42, 'mid_target': 34, 'eod': 7}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -7.21 % / 9.59 %
- Worst MaxDD (Serie): 11.17 %, Median-Return: 0.43 %, Ø Sharpe: 0.17735312937999545
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 184], Größen: [0, 184]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 438 / 343 / 95

## Beobachtung

Policy handelt greedy in Val (184 Trades, Netto-Return 1.12 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=23.0, rew=+0.0081, ent=0.059 (Sampling-Policy ≠ greedy Eval-Policy).

