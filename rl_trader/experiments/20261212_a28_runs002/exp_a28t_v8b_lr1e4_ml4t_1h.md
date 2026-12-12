# Experiment a28t_v8b_lr1e4_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_lr1e4` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_lr1e4_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 90.2 s | **Dauer Eval (val):** 14.0 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_lr1e4_ml4t_1h --iterations 60 --seed 42 --variant v8b --lr 0.0001
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_lr1e4_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --lr 0.0001`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 2.85 %
- Netto-PnL (Val): 1994.61 $
- MaxDD (Val, Mittel über Serien): 3.48 %
- Win-Rate: 47.73 %
- Trade-Anzahl: 44
- KO-Anzahl / KO-Rate: 15 / 34.09 %
- Gebühren: 730.00 $ (Gross 2724.61 $, Fee/Gross 0.26792806630443117)
- Ø Haltedauer (Bars): 18.84090909090909
- Exit-Gründe: {'knockout': 15, 'be_stop': 7, 'mid_target': 10, 'close': 8, 'eod': 4}
- Serien (Val): 7, profitable Serien: 6
- Schlechteste/beste Serien-Return: -3.60 % / 9.09 %
- Worst MaxDD (Serie): 6.20 %, Median-Return: 3.09 %, Ø Sharpe: 0.682379674540246
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 44], Größen: [0, 44]
- BE-Arming/-Stops: 13 / 7, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 57 / 68

## Beobachtung

Policy handelt greedy in Val (44 Trades, Netto-Return 2.85 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.1, rew=-0.0199, ent=0.035 (Sampling-Policy ≠ greedy Eval-Policy).

