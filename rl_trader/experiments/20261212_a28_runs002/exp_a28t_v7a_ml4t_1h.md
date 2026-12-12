# Experiment a28t_v7a_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v7a` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v7a_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 94.2 s | **Dauer Eval (val):** 13.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v7a_ml4t_1h --iterations 60 --seed 42 --variant v7a
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7a_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7a`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.989

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.98 %
- Netto-PnL (Val): 685.57 $
- MaxDD (Val, Mittel über Serien): 4.08 %
- Win-Rate: 40.91 %
- Trade-Anzahl: 44
- KO-Anzahl / KO-Rate: 14 / 31.82 %
- Gebühren: 740.00 $ (Gross 1425.57 $, Fee/Gross 0.5190902697136934)
- Ø Haltedauer (Bars): 27.25
- Exit-Gründe: {'close': 14, 'mid_target': 12, 'knockout': 14, 'eod': 4}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -4.64 % / 12.20 %
- Worst MaxDD (Serie): 8.20 %, Median-Return: -0.70 %, Ø Sharpe: 0.10491495263697588
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 37, 7], Größen: [0, 44]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 37 / 0
- Signale total/used/ignored: 125 / 72 / 53

## Beobachtung

Policy handelt greedy in Val (44 Trades, Netto-Return 0.98 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=6.4, rew=-0.0114, ent=0.031 (Sampling-Policy ≠ greedy Eval-Policy).

