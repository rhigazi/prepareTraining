# Experiment a28t_base_ml4t_15m_conf7

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `base` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 7 | **Iterationen:** 150
- **Run-Name:** `a28t_base_ml4t_15m_conf7` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 211.7 s | **Dauer Eval (val):** 14.4 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_base_ml4t_15m_conf7 --iterations 150 --seed 7
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_ml4t_15m_conf7 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 7`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.992

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.66 %
- Netto-PnL (Val): -464.19 $
- MaxDD (Val, Mittel über Serien): 3.93 %
- Win-Rate: 42.31 %
- Trade-Anzahl: 52
- KO-Anzahl / KO-Rate: 13 / 25.00 %
- Gebühren: 910.00 $ (Gross 445.81 $, Fee/Gross 2.0412287796284025)
- Ø Haltedauer (Bars): 30.096153846153847
- Exit-Gründe: {'close': 17, 'mid_target': 15, 'eod': 7, 'knockout': 13}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -8.98 % / 9.99 %
- Worst MaxDD (Serie): 9.07 %, Median-Return: -0.53 %, Ø Sharpe: -0.3403815051248987
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 52], Größen: [0, 52]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 90 / 25

## Beobachtung

Policy handelt greedy in Val (52 Trades, Netto-Return -0.66 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=4.2, rew=-0.0117, ent=0.015 (Sampling-Policy ≠ greedy Eval-Policy).

