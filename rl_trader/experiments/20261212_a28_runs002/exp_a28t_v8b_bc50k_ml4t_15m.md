# Experiment a28t_v8b_bc50k_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_bc50k` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_bc50k_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 117.7 s | **Dauer Eval (val):** 12.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 50000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_bc50k_ml4t_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc50k_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 50000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=50000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 50000 Transitions; collecting=50000, BC-Abschluss-Accuracy=0.996

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.96 %
- Netto-PnL (Val): -674.36 $
- MaxDD (Val, Mittel über Serien): 3.93 %
- Win-Rate: 48.15 %
- Trade-Anzahl: 54
- KO-Anzahl / KO-Rate: 10 / 18.52 %
- Gebühren: 980.00 $ (Gross 305.64 $, Fee/Gross 3.206355614804157)
- Ø Haltedauer (Bars): 25.27777777777778
- Exit-Gründe: {'be_stop': 14, 'mid_target': 8, 'eod': 6, 'knockout': 10, 'close': 16}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -8.99 % / 7.12 %
- Worst MaxDD (Serie): 9.08 %, Median-Return: 0.58 %, Ø Sharpe: -0.28186323553895054
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 54], Größen: [0, 54]
- BE-Arming/-Stops: 21 / 14, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 85 / 30

## Beobachtung

Policy handelt greedy in Val (54 Trades, Netto-Return -0.96 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 50000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.0, rew=-0.0208, ent=0.012 (Sampling-Policy ≠ greedy Eval-Policy).

