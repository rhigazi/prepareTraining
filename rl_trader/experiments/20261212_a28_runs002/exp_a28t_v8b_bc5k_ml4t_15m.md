# Experiment a28t_v8b_bc5k_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_bc5k` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_bc5k_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 92.8 s | **Dauer Eval (val):** 14.0 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_bc5k_ml4t_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc5k_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=5000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 5000 Transitions; collecting=5000, BC-Abschluss-Accuracy=0.974

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.72 %
- Netto-PnL (Val): -505.24 $
- MaxDD (Val, Mittel über Serien): 2.71 %
- Win-Rate: 38.24 %
- Trade-Anzahl: 34
- KO-Anzahl / KO-Rate: 6 / 17.65 %
- Gebühren: 620.00 $ (Gross 114.76 $, Fee/Gross 5.402679385330897)
- Ø Haltedauer (Bars): 24.852941176470587
- Exit-Gründe: {'knockout': 6, 'close': 12, 'eod': 6, 'be_stop': 6, 'mid_target': 4}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -6.70 % / 5.00 %
- Worst MaxDD (Serie): 6.70 %, Median-Return: 0.00 %, Ø Sharpe: -0.06905817815426975
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 34], Größen: [0, 34]
- BE-Arming/-Stops: 10 / 6, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 54 / 61

## Beobachtung

Policy handelt greedy in Val (34 Trades, Netto-Return -0.72 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 5000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=4.9, rew=-0.0078, ent=0.043 (Sampling-Policy ≠ greedy Eval-Policy).

