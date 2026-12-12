# Experiment a28t_v8b_be05_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_be05` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_be05_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 95.7 s | **Dauer Eval (val):** 14.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_be05_ml4t_15m --iterations 60 --seed 42 --variant v8b --be-trigger-progress 0.5
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_be05_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --be-trigger-progress 0.5`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.94 %
- Netto-PnL (Val): -657.57 $
- MaxDD (Val, Mittel über Serien): 3.42 %
- Win-Rate: 52.08 %
- Trade-Anzahl: 48
- KO-Anzahl / KO-Rate: 11 / 22.92 %
- Gebühren: 850.00 $ (Gross 192.43 $, Fee/Gross 4.4172863484790765)
- Ø Haltedauer (Bars): 24.583333333333332
- Exit-Gründe: {'be_stop': 16, 'eod': 3, 'knockout': 11, 'close': 11, 'mid_target': 7}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -7.69 % / 6.32 %
- Worst MaxDD (Serie): 7.78 %, Median-Return: 0.28 %, Ø Sharpe: -0.2691923288551887
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 48], Größen: [0, 48]
- BE-Arming/-Stops: 21 / 16, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 75 / 40

## Beobachtung

Policy handelt greedy in Val (48 Trades, Netto-Return -0.94 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.4, rew=-0.0130, ent=0.017 (Sampling-Policy ≠ greedy Eval-Policy).

