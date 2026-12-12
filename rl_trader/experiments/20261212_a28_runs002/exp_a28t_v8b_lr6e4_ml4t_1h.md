# Experiment a28t_v8b_lr6e4_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_lr6e4` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_lr6e4_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 97.3 s | **Dauer Eval (val):** 12.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_lr6e4_ml4t_1h --iterations 60 --seed 42 --variant v8b --lr 0.0006
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_lr6e4_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --lr 0.0006`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.12 %
- Netto-PnL (Val): 786.29 $
- MaxDD (Val, Mittel über Serien): 4.42 %
- Win-Rate: 41.07 %
- Trade-Anzahl: 56
- KO-Anzahl / KO-Rate: 20 / 35.71 %
- Gebühren: 920.00 $ (Gross 1706.29 $, Fee/Gross 0.5391821376419714)
- Ø Haltedauer (Bars): 18.910714285714285
- Exit-Gründe: {'knockout': 20, 'close': 16, 'mid_target': 13, 'eod': 4, 'be_stop': 3}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -2.84 % / 6.83 %
- Worst MaxDD (Serie): 7.82 %, Median-Return: 0.20 %, Ø Sharpe: 0.2003985721132195
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 56], Größen: [0, 56]
- BE-Arming/-Stops: 11 / 3, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 84 / 41

## Beobachtung

Policy handelt greedy in Val (56 Trades, Netto-Return 1.12 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.8, rew=-0.0240, ent=0.028 (Sampling-Policy ≠ greedy Eval-Policy).

