# Experiment a28t_v8_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 89.8 s | **Dauer Eval (val):** 13.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8_ml4t_1h --iterations 60 --seed 42 --variant v8
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.43 %
- Netto-PnL (Val): 304.12 $
- MaxDD (Val, Mittel über Serien): 2.44 %
- Win-Rate: 51.52 %
- Trade-Anzahl: 33
- KO-Anzahl / KO-Rate: 9 / 27.27 %
- Gebühren: 570.00 $ (Gross 874.12 $, Fee/Gross 0.652084686779803)
- Ø Haltedauer (Bars): 19.848484848484848
- Exit-Gründe: {'close': 7, 'be_stop': 6, 'knockout': 9, 'mid_target': 8, 'eod': 3}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -4.75 % / 6.03 %
- Worst MaxDD (Serie): 5.10 %, Median-Return: 0.22 %, Ø Sharpe: 0.034516083177690046
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 26, 7], Größen: [0, 33]
- BE-Arming/-Stops: 11 / 6, Lev-gated/blocked: 26 / 17
- Signale total/used/ignored: 125 / 66 / 59

## Beobachtung

Policy handelt greedy in Val (33 Trades, Netto-Return 0.43 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.4, rew=-0.0102, ent=0.031 (Sampling-Policy ≠ greedy Eval-Policy).

