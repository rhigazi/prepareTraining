# Experiment a28t_v8b_cap60_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_cap60` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_cap60_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 91.2 s | **Dauer Eval (val):** 14.2 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_cap60_ml4t_15m --iterations 60 --seed 42 --variant v8b --cert-leverages 22,30,60
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_cap60_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --cert-leverages 22,30,60`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.22 %
- Netto-PnL (Val): -856.75 $
- MaxDD (Val, Mittel über Serien): 2.96 %
- Win-Rate: 47.73 %
- Trade-Anzahl: 44
- KO-Anzahl / KO-Rate: 7 / 15.91 %
- Gebühren: 810.00 $ (Gross -46.75 $, Fee/Gross 17.325978324929)
- Ø Haltedauer (Bars): 32.18181818181818
- Exit-Gründe: {'be_stop': 10, 'mid_target': 7, 'eod': 5, 'close': 15, 'knockout': 7}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.37 % / 4.76 %
- Worst MaxDD (Serie): 7.41 %, Median-Return: -0.16 %, Ø Sharpe: -0.5153718860045869
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 44], Größen: [0, 44]
- BE-Arming/-Stops: 17 / 10, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 83 / 32

## Beobachtung

Policy handelt greedy in Val (44 Trades, Netto-Return -1.22 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=3.9, rew=-0.0132, ent=0.015 (Sampling-Policy ≠ greedy Eval-Policy).

