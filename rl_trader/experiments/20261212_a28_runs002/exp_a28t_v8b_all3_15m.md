# Experiment a28t_v8b_all3_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `all_3` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_all3_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 104.1 s | **Dauer Eval (val):** 14.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile all_3 --timeframes 15Min --run-name a28t_v8b_all3_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_all3_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile all_3`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.99

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.91 %
- Netto-PnL (Val): -1336.56 $
- MaxDD (Val, Mittel über Serien): 4.70 %
- Win-Rate: 48.00 %
- Trade-Anzahl: 125
- KO-Anzahl / KO-Rate: 9 / 7.20 %
- Gebühren: 2410.00 $ (Gross 1073.44 $, Fee/Gross 2.2451172365422947)
- Ø Haltedauer (Bars): 14.872
- Exit-Gründe: {'close': 77, 'mid_target': 17, 'be_stop': 16, 'knockout': 9, 'eod': 6}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -8.64 % / 8.17 %
- Worst MaxDD (Serie): 8.73 %, Median-Return: -2.95 %, Ø Sharpe: -0.7589114313800245
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 125], Größen: [0, 125]
- BE-Arming/-Stops: 26 / 16, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 399 / 326 / 73

## Beobachtung

Policy handelt greedy in Val (125 Trades, Netto-Return -1.91 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=15.0, rew=-0.0220, ent=0.034 (Sampling-Policy ≠ greedy Eval-Policy).

