# Experiment a28t_v7a_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v7a` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v7a_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 97.9 s | **Dauer Eval (val):** 13.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v7a_ml4t_15m --iterations 60 --seed 42 --variant v7a
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7a_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7a`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.36 %
- Netto-PnL (Val): -250.26 $
- MaxDD (Val, Mittel über Serien): 2.85 %
- Win-Rate: 52.17 %
- Trade-Anzahl: 46
- KO-Anzahl / KO-Rate: 9 / 19.57 %
- Gebühren: 830.00 $ (Gross 579.74 $, Fee/Gross 1.4316805154978864)
- Ø Haltedauer (Bars): 33.95652173913044
- Exit-Gründe: {'close': 17, 'mid_target': 16, 'knockout': 9, 'eod': 4}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.43 % / 6.92 %
- Worst MaxDD (Serie): 7.47 %, Median-Return: -0.34 %, Ø Sharpe: -0.29744568527813164
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 38, 8], Größen: [0, 46]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 38 / 0
- Signale total/used/ignored: 115 / 84 / 31

## Beobachtung

Policy handelt greedy in Val (46 Trades, Netto-Return -0.36 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.0, rew=-0.0172, ent=0.014 (Sampling-Policy ≠ greedy Eval-Policy).

