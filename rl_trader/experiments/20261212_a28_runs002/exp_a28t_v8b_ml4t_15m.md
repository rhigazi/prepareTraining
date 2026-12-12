# Experiment a28t_v8b_ml4t_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 100.0 s | **Dauer Eval (val):** 15.0 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_ml4t_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.98 %
- Netto-PnL (Val): -685.52 $
- MaxDD (Val, Mittel über Serien): 3.74 %
- Win-Rate: 48.00 %
- Trade-Anzahl: 50
- KO-Anzahl / KO-Rate: 12 / 24.00 %
- Gebühren: 880.00 $ (Gross 194.48 $, Fee/Gross 4.5248022673316495)
- Ø Haltedauer (Bars): 28.28
- Exit-Gründe: {'be_stop': 12, 'mid_target': 7, 'eod': 4, 'knockout': 12, 'close': 15}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.69 % / 6.79 %
- Worst MaxDD (Serie): 7.78 %, Median-Return: -0.09 %, Ø Sharpe: -0.3174980181567189
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 50], Größen: [0, 50]
- BE-Arming/-Stops: 19 / 12, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 86 / 29

## Beobachtung

Policy handelt greedy in Val (50 Trades, Netto-Return -0.98 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.5, rew=-0.0134, ent=0.016 (Sampling-Policy ≠ greedy Eval-Policy).

