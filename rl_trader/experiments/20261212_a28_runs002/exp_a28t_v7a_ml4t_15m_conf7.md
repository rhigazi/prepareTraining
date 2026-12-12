# Experiment a28t_v7a_ml4t_15m_conf7

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `v7a` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 7 | **Iterationen:** 150
- **Run-Name:** `a28t_v7a_ml4t_15m_conf7` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 207.5 s | **Dauer Eval (val):** 13.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v7a_ml4t_15m_conf7 --iterations 150 --seed 7 --variant v7a
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7a_ml4t_15m_conf7 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 7`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7a`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.992

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.30 %
- Netto-PnL (Val): -910.64 $
- MaxDD (Val, Mittel über Serien): 3.67 %
- Win-Rate: 47.06 %
- Trade-Anzahl: 51
- KO-Anzahl / KO-Rate: 6 / 11.76 %
- Gebühren: 960.00 $ (Gross 49.36 $, Fee/Gross 19.44714206716982)
- Ø Haltedauer (Bars): 31.352941176470587
- Exit-Gründe: {'close': 24, 'mid_target': 15, 'knockout': 6, 'eod': 6}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -9.04 % / 8.78 %
- Worst MaxDD (Serie): 9.08 %, Median-Return: -1.48 %, Ø Sharpe: -0.7329873723823255
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 43, 8], Größen: [0, 51]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 43 / 0
- Signale total/used/ignored: 115 / 91 / 24

## Beobachtung

Policy handelt greedy in Val (51 Trades, Netto-Return -1.30 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=4.1, rew=-0.0146, ent=0.018 (Sampling-Policy ≠ greedy Eval-Policy).

