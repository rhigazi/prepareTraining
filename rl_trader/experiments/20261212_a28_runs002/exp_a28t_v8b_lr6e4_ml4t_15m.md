# Experiment a28t_v8b_lr6e4_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_lr6e4` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_lr6e4_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 98.5 s | **Dauer Eval (val):** 13.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_lr6e4_ml4t_15m --iterations 60 --seed 42 --variant v8b --lr 0.0006
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_lr6e4_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --lr 0.0006`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.38 %
- Netto-PnL (Val): -966.90 $
- MaxDD (Val, Mittel über Serien): 3.96 %
- Win-Rate: 44.44 %
- Trade-Anzahl: 54
- KO-Anzahl / KO-Rate: 13 / 24.07 %
- Gebühren: 950.00 $ (Gross -16.90 $, Fee/Gross 56.225334735733796)
- Ø Haltedauer (Bars): 26.796296296296298
- Exit-Gründe: {'be_stop': 12, 'mid_target': 7, 'eod': 6, 'knockout': 13, 'close': 16}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -9.13 % / 6.73 %
- Worst MaxDD (Serie): 9.22 %, Median-Return: -0.09 %, Ø Sharpe: -0.4609011123032847
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 54], Größen: [0, 54]
- BE-Arming/-Stops: 19 / 12, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 91 / 24

## Beobachtung

Policy handelt greedy in Val (54 Trades, Netto-Return -1.38 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.8, rew=-0.0119, ent=0.014 (Sampling-Policy ≠ greedy Eval-Policy).

