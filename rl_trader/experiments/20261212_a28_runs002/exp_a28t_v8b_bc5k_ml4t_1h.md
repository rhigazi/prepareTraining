# Experiment a28t_v8b_bc5k_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_bc5k` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_bc5k_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 87.2 s | **Dauer Eval (val):** 14.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_bc5k_ml4t_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc5k_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=5000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 5000 Transitions; collecting=5000, BC-Abschluss-Accuracy=0.962

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.33 %
- Netto-PnL (Val): 229.88 $
- MaxDD (Val, Mittel über Serien): 4.20 %
- Win-Rate: 35.00 %
- Trade-Anzahl: 40
- KO-Anzahl / KO-Rate: 18 / 45.00 %
- Gebühren: 620.00 $ (Gross 849.88 $, Fee/Gross 0.7295144843555599)
- Ø Haltedauer (Bars): 22.175
- Exit-Gründe: {'knockout': 18, 'be_stop': 6, 'close': 7, 'mid_target': 6, 'eod': 3}
- Serien (Val): 7, profitable Serien: 5
- Schlechteste/beste Serien-Return: -5.53 % / 3.67 %
- Worst MaxDD (Serie): 7.08 %, Median-Return: 0.22 %, Ø Sharpe: 0.10638572091592143
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 40], Größen: [0, 40]
- BE-Arming/-Stops: 8 / 6, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 53 / 72

## Beobachtung

Policy handelt greedy in Val (40 Trades, Netto-Return 0.33 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 5000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=6.1, rew=-0.0088, ent=0.062 (Sampling-Policy ≠ greedy Eval-Policy).

