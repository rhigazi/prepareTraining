# Experiment a28t_base_all3_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `all_3` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_all3_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 101.4 s | **Dauer Eval (val):** 13.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile all_3 --timeframes 15Min --run-name a28t_base_all3_15m --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_all3_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile all_3`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.99

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.47 %
- Netto-PnL (Val): -328.03 $
- MaxDD (Val, Mittel über Serien): 3.96 %
- Win-Rate: 52.25 %
- Trade-Anzahl: 111
- KO-Anzahl / KO-Rate: 9 / 8.11 %
- Gebühren: 2130.00 $ (Gross 1801.97 $, Fee/Gross 1.182042755386559)
- Ø Haltedauer (Bars): 16.52252252252252
- Exit-Gründe: {'mid_target': 25, 'close': 70, 'knockout': 9, 'eod': 7}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -4.61 % / 7.84 %
- Worst MaxDD (Serie): 6.65 %, Median-Return: -2.40 %, Ø Sharpe: -0.33819994409625564
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 111], Größen: [0, 111]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 399 / 308 / 91

## Beobachtung

Policy handelt greedy in Val (111 Trades, Netto-Return -0.47 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=14.9, rew=-0.0189, ent=0.032 (Sampling-Policy ≠ greedy Eval-Policy).

