# Experiment a28t_v8b_gamma95_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_gamma95` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_gamma95_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 96.9 s | **Dauer Eval (val):** 14.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_gamma95_ml4t_15m --iterations 60 --seed 42 --variant v8b --gamma 0.95
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_gamma95_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --gamma 0.95`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.14 %
- Netto-PnL (Val): -794.61 $
- MaxDD (Val, Mittel über Serien): 3.75 %
- Win-Rate: 46.94 %
- Trade-Anzahl: 49
- KO-Anzahl / KO-Rate: 12 / 24.49 %
- Gebühren: 860.00 $ (Gross 65.39 $, Fee/Gross 13.152496042321097)
- Ø Haltedauer (Bars): 28.510204081632654
- Exit-Gründe: {'be_stop': 12, 'mid_target': 7, 'eod': 4, 'knockout': 12, 'close': 14}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.69 % / 6.73 %
- Worst MaxDD (Serie): 7.78 %, Median-Return: -0.09 %, Ø Sharpe: -0.353903923812136
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 49], Größen: [0, 49]
- BE-Arming/-Stops: 19 / 12, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 86 / 29

## Beobachtung

Policy handelt greedy in Val (49 Trades, Netto-Return -1.14 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.9, rew=-0.0166, ent=0.014 (Sampling-Policy ≠ greedy Eval-Policy).

