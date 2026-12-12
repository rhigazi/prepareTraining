# Experiment a28t_v8b_be08_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_be08` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_be08_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 103.2 s | **Dauer Eval (val):** 14.3 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_be08_ml4t_15m --iterations 60 --seed 42 --variant v8b --be-trigger-progress 0.8
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_be08_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --be-trigger-progress 0.8`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.16 %
- Netto-PnL (Val): -808.57 $
- MaxDD (Val, Mittel über Serien): 4.16 %
- Win-Rate: 44.00 %
- Trade-Anzahl: 50
- KO-Anzahl / KO-Rate: 10 / 20.00 %
- Gebühren: 900.00 $ (Gross 91.43 $, Fee/Gross 9.843260400041489)
- Ø Haltedauer (Bars): 29.1
- Exit-Gründe: {'be_stop': 8, 'mid_target': 9, 'close': 18, 'eod': 5, 'knockout': 10}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -9.13 % / 10.22 %
- Worst MaxDD (Serie): 9.22 %, Median-Return: -1.04 %, Ø Sharpe: -0.4866455544549095
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 50], Größen: [0, 50]
- BE-Arming/-Stops: 14 / 8, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 87 / 28

## Beobachtung

Policy handelt greedy in Val (50 Trades, Netto-Return -1.16 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.4, rew=-0.0130, ent=0.015 (Sampling-Policy ≠ greedy Eval-Policy).

