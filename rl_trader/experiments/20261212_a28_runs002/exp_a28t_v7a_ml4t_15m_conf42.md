# Experiment a28t_v7a_ml4t_15m_conf42

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `v7a` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 150
- **Run-Name:** `a28t_v7a_ml4t_15m_conf42` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 209.8 s | **Dauer Eval (val):** 14.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v7a_ml4t_15m_conf42 --iterations 150 --seed 42 --variant v7a
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v7a_ml4t_15m_conf42 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v7a`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.72 %
- Netto-PnL (Val): -506.61 $
- MaxDD (Val, Mittel über Serien): 3.37 %
- Win-Rate: 48.98 %
- Trade-Anzahl: 49
- KO-Anzahl / KO-Rate: 11 / 22.45 %
- Gebühren: 870.00 $ (Gross 363.39 $, Fee/Gross 2.3940900027338934)
- Ø Haltedauer (Bars): 32.6530612244898
- Exit-Gründe: {'close': 17, 'mid_target': 15, 'eod': 6, 'knockout': 11}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -7.21 % / 8.60 %
- Worst MaxDD (Serie): 7.25 %, Median-Return: -0.71 %, Ø Sharpe: -0.37715242584730285
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 42, 7], Größen: [0, 49]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 42 / 0
- Signale total/used/ignored: 115 / 89 / 26

## Beobachtung

Policy handelt greedy in Val (49 Trades, Netto-Return -0.72 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=3.9, rew=-0.0136, ent=0.013 (Sampling-Policy ≠ greedy Eval-Policy).

