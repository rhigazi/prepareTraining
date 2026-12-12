# Experiment a28t_v8b_ent003_ml4t_1h_conf7

- **Phase:** Bestätigung (Top-3 1Hour, 150 Iter.) | **Cfg:** `v8b_ent003` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 7 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_ent003_ml4t_1h_conf7` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 202.6 s | **Dauer Eval (val):** 13.2 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ent003_ml4t_1h_conf7 --iterations 150 --seed 7 --variant v8b --ent-coef 0.03
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ent003_ml4t_1h_conf7 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 7`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --ent-coef 0.03`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.21 %
- Netto-PnL (Val): 849.92 $
- MaxDD (Val, Mittel über Serien): 4.32 %
- Win-Rate: 41.51 %
- Trade-Anzahl: 53
- KO-Anzahl / KO-Rate: 19 / 35.85 %
- Gebühren: 870.00 $ (Gross 1719.92 $, Fee/Gross 0.5058385145897776)
- Ø Haltedauer (Bars): 17.9811320754717
- Exit-Gründe: {'knockout': 19, 'close': 14, 'be_stop': 4, 'mid_target': 11, 'eod': 5}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -3.66 % / 7.64 %
- Worst MaxDD (Serie): 7.04 %, Median-Return: 0.20 %, Ø Sharpe: 0.2318658483379612
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 53], Größen: [0, 53]
- BE-Arming/-Stops: 11 / 4, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 75 / 50

## Beobachtung

Policy handelt greedy in Val (53 Trades, Netto-Return 1.21 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=7.2, rew=-0.0087, ent=0.024 (Sampling-Policy ≠ greedy Eval-Policy).

