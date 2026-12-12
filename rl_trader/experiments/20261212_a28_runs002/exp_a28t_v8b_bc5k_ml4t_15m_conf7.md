# Experiment a28t_v8b_bc5k_ml4t_15m_conf7

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `v8b_bc5k` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 7 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_bc5k_ml4t_15m_conf7` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 192.5 s | **Dauer Eval (val):** 14.1 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_bc5k_ml4t_15m_conf7 --iterations 150 --seed 7 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc5k_ml4t_15m_conf7 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 7`; `--iterations 150`
- BC-Werte: bc_samples=5000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 5000 Transitions; collecting=5000, BC-Abschluss-Accuracy=0.975

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.74 %
- Netto-PnL (Val): -519.06 $
- MaxDD (Val, Mittel über Serien): 3.73 %
- Win-Rate: 42.55 %
- Trade-Anzahl: 47
- KO-Anzahl / KO-Rate: 17 / 36.17 %
- Gebühren: 770.00 $ (Gross 250.94 $, Fee/Gross 3.068457364006173)
- Ø Haltedauer (Bars): 29.425531914893618
- Exit-Gründe: {'mid_target': 7, 'be_stop': 12, 'eod': 5, 'knockout': 17, 'close': 6}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -8.09 % / 9.13 %
- Worst MaxDD (Serie): 8.18 %, Median-Return: 0.13 %, Ø Sharpe: -0.21891234174929997
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 47], Größen: [0, 47]
- BE-Arming/-Stops: 17 / 12, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 83 / 32

## Beobachtung

Policy handelt greedy in Val (47 Trades, Netto-Return -0.74 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 5000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=4.5, rew=+0.0002, ent=0.033 (Sampling-Policy ≠ greedy Eval-Policy).

