# Experiment a28t_v8b_all3_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `all_3` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_all3_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 279.9 s | **Dauer Eval (val):** 25.8 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile all_3 --timeframes 1Hour --run-name a28t_v8b_all3_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_all3_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile all_3`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.983

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.59 %
- Netto-PnL (Val): 1113.90 $
- MaxDD (Val, Mittel über Serien): 6.08 %
- Win-Rate: 56.15 %
- Trade-Anzahl: 187
- KO-Anzahl / KO-Rate: 42 / 22.46 %
- Gebühren: 3320.00 $ (Gross 4433.90 $, Fee/Gross 0.748776298295753)
- Ø Haltedauer (Bars): 8.598930481283423
- Exit-Gründe: {'be_stop': 14, 'knockout': 42, 'close': 94, 'mid_target': 30, 'eod': 7}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -5.95 % / 10.76 %
- Worst MaxDD (Serie): 9.91 %, Median-Return: 0.31 %, Ø Sharpe: 0.20195703320247244
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 187], Größen: [0, 187]
- BE-Arming/-Stops: 32 / 14, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 438 / 330 / 108

## Beobachtung

Policy handelt greedy in Val (187 Trades, Netto-Return 1.59 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=24.4, rew=-0.0010, ent=0.066 (Sampling-Policy ≠ greedy Eval-Policy).

