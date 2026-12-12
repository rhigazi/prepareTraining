# Experiment a28t_v8b_base_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `baseline` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_base_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 229.5 s | **Dauer Eval (val):** 31.4 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile baseline --timeframes 1Hour --run-name a28t_v8b_base_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_base_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile baseline`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.989

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 2.40 %
- Netto-PnL (Val): 1677.23 $
- MaxDD (Val, Mittel über Serien): 5.44 %
- Win-Rate: 60.26 %
- Trade-Anzahl: 156
- KO-Anzahl / KO-Rate: 32 / 20.51 %
- Gebühren: 2800.00 $ (Gross 4477.23 $, Fee/Gross 0.6253870571434009)
- Ø Haltedauer (Bars): 9.352564102564102
- Exit-Gründe: {'be_stop': 14, 'knockout': 32, 'close': 76, 'mid_target': 27, 'eod': 7}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -2.16 % / 9.09 %
- Worst MaxDD (Serie): 9.24 %, Median-Return: 3.20 %, Ø Sharpe: 0.3931330151428156
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 156], Größen: [0, 156]
- BE-Arming/-Stops: 30 / 14, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 289 / 203 / 86

## Beobachtung

Policy handelt greedy in Val (156 Trades, Netto-Return 2.40 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=22.9, rew=-0.0082, ent=0.034 (Sampling-Policy ≠ greedy Eval-Policy).

