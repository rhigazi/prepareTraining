# Experiment a28t_v8b_be05_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_be05` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_be05_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 90.7 s | **Dauer Eval (val):** 14.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_be05_ml4t_1h --iterations 60 --seed 42 --variant v8b --be-trigger-progress 0.5
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_be05_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --be-trigger-progress 0.5`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.987

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.13 %
- Netto-PnL (Val): 794.02 $
- MaxDD (Val, Mittel über Serien): 4.24 %
- Win-Rate: 44.19 %
- Trade-Anzahl: 43
- KO-Anzahl / KO-Rate: 15 / 34.88 %
- Gebühren: 710.00 $ (Gross 1504.02 $, Fee/Gross 0.47206859285203906)
- Ø Haltedauer (Bars): 16.906976744186046
- Exit-Gründe: {'knockout': 15, 'be_stop': 10, 'mid_target': 8, 'eod': 3, 'close': 7}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -4.12 % / 8.17 %
- Worst MaxDD (Serie): 8.37 %, Median-Return: -0.19 %, Ø Sharpe: 0.25767967338720116
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 43], Größen: [0, 43]
- BE-Arming/-Stops: 16 / 10, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 58 / 67

## Beobachtung

Policy handelt greedy in Val (43 Trades, Netto-Return 1.13 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.2, rew=-0.0164, ent=0.033 (Sampling-Policy ≠ greedy Eval-Policy).

