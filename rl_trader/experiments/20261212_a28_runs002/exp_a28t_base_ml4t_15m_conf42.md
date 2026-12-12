# Experiment a28t_base_ml4t_15m_conf42

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `base` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 150
- **Run-Name:** `a28t_base_ml4t_15m_conf42` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 221.8 s | **Dauer Eval (val):** 14.2 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_base_ml4t_15m_conf42 --iterations 150 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_ml4t_15m_conf42 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.13 %
- Netto-PnL (Val): -793.26 $
- MaxDD (Val, Mittel über Serien): 4.50 %
- Win-Rate: 39.62 %
- Trade-Anzahl: 53
- KO-Anzahl / KO-Rate: 12 / 22.64 %
- Gebühren: 940.00 $ (Gross 146.74 $, Fee/Gross 6.405714690208123)
- Ø Haltedauer (Bars): 30.30188679245283
- Exit-Gründe: {'close': 19, 'mid_target': 15, 'eod': 7, 'knockout': 12}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -9.28 % / 12.50 %
- Worst MaxDD (Serie): 9.37 %, Median-Return: -1.05 %, Ø Sharpe: -0.5389921948297449
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 53], Größen: [0, 53]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 93 / 22

## Beobachtung

Policy handelt greedy in Val (53 Trades, Netto-Return -1.13 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=4.5, rew=-0.0164, ent=0.016 (Sampling-Policy ≠ greedy Eval-Policy).

