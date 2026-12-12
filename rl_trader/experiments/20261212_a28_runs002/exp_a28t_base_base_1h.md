# Experiment a28t_base_base_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `baseline` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_base_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 140.1 s | **Dauer Eval (val):** 19.3 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile baseline --timeframes 1Hour --run-name a28t_base_base_1h --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_base_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile baseline`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.989

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.15 %
- Netto-PnL (Val): 802.32 $
- MaxDD (Val, Mittel über Serien): 5.71 %
- Win-Rate: 54.90 %
- Trade-Anzahl: 153
- KO-Anzahl / KO-Rate: 34 / 22.22 %
- Gebühren: 2720.00 $ (Gross 3522.32 $, Fee/Gross 0.7722189317969778)
- Ø Haltedauer (Bars): 10.18954248366013
- Exit-Gründe: {'close': 82, 'knockout': 34, 'mid_target': 30, 'eod': 7}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -6.13 % / 9.32 %
- Worst MaxDD (Serie): 9.48 %, Median-Return: -0.78 %, Ø Sharpe: 0.16172266133884208
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 153], Größen: [0, 153]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 289 / 212 / 77

## Beobachtung

Policy handelt greedy in Val (153 Trades, Netto-Return 1.15 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=22.9, rew=-0.0033, ent=0.033 (Sampling-Policy ≠ greedy Eval-Policy).

