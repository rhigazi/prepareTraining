# Experiment a28t_v7b_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v7b` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v7b_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 94.1 s | **Dauer Eval (val):** 12.7 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v7b_ml4t_15m --iterations 60 --seed 42 --variant v7b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7b_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.68 %
- Netto-PnL (Val): -1174.21 $
- MaxDD (Val, Mittel über Serien): 4.00 %
- Win-Rate: 45.10 %
- Trade-Anzahl: 51
- KO-Anzahl / KO-Rate: 12 / 23.53 %
- Gebühren: 900.00 $ (Gross -274.21 $, Fee/Gross 3.282104179441288)
- Ø Haltedauer (Bars): 24.176470588235293
- Exit-Gründe: {'be_stop': 16, 'close': 13, 'eod': 4, 'knockout': 12, 'mid_target': 6}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -8.88 % / 7.18 %
- Worst MaxDD (Serie): 8.97 %, Median-Return: -1.19 %, Ø Sharpe: -0.6174964826373055
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 51], Größen: [0, 51]
- BE-Arming/-Stops: 21 / 16, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 84 / 31

## Beobachtung

Policy handelt greedy in Val (51 Trades, Netto-Return -1.68 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.5, rew=-0.0123, ent=0.016 (Sampling-Policy ≠ greedy Eval-Policy).

