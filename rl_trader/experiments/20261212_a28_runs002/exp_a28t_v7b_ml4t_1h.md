# Experiment a28t_v7b_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v7b` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v7b_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 92.6 s | **Dauer Eval (val):** 13.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v7b_ml4t_1h --iterations 60 --seed 42 --variant v7b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7b_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.987

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.05 %
- Netto-PnL (Val): 734.73 $
- MaxDD (Val, Mittel über Serien): 4.29 %
- Win-Rate: 44.19 %
- Trade-Anzahl: 43
- KO-Anzahl / KO-Rate: 14 / 32.56 %
- Gebühren: 720.00 $ (Gross 1454.73 $, Fee/Gross 0.49493618039593706)
- Ø Haltedauer (Bars): 16.046511627906977
- Exit-Gründe: {'knockout': 14, 'be_stop': 11, 'close': 8, 'mid_target': 7, 'eod': 3}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -4.03 % / 6.76 %
- Worst MaxDD (Serie): 8.32 %, Median-Return: -0.26 %, Ø Sharpe: 0.24801213802898828
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 43], Größen: [0, 43]
- BE-Arming/-Stops: 16 / 11, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 57 / 68

## Beobachtung

Policy handelt greedy in Val (43 Trades, Netto-Return 1.05 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=7.1, rew=-0.0173, ent=0.036 (Sampling-Policy ≠ greedy Eval-Policy).

