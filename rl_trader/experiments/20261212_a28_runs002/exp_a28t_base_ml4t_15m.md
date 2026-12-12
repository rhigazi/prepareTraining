# Experiment a28t_base_ml4t_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 111.1 s | **Dauer Eval (val):** 13.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_base_ml4t_15m --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.21 %
- Netto-PnL (Val): 146.43 $
- MaxDD (Val, Mittel über Serien): 3.74 %
- Win-Rate: 47.92 %
- Trade-Anzahl: 48
- KO-Anzahl / KO-Rate: 11 / 22.92 %
- Gebühren: 850.00 $ (Gross 996.43 $, Fee/Gross 0.8530448285359812)
- Ø Haltedauer (Bars): 32.270833333333336
- Exit-Gründe: {'close': 15, 'mid_target': 17, 'eod': 5, 'knockout': 11}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.69 % / 12.50 %
- Worst MaxDD (Serie): 7.78 %, Median-Return: -0.44 %, Ø Sharpe: -0.17323610551673727
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 48], Größen: [0, 48]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 85 / 30

## Beobachtung

Policy handelt greedy in Val (48 Trades, Netto-Return 0.21 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=4.9, rew=-0.0199, ent=0.015 (Sampling-Policy ≠ greedy Eval-Policy).

