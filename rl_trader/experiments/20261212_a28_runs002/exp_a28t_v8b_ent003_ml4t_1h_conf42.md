# Experiment a28t_v8b_ent003_ml4t_1h_conf42

- **Phase:** Bestätigung (Top-3 1Hour, 150 Iter.) | **Cfg:** `v8b_ent003` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_ent003_ml4t_1h_conf42` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 205.5 s | **Dauer Eval (val):** 14.2 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ent003_ml4t_1h_conf42 --iterations 150 --seed 42 --variant v8b --ent-coef 0.03
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ent003_ml4t_1h_conf42 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --ent-coef 0.03`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.15 %
- Netto-PnL (Val): 802.48 $
- MaxDD (Val, Mittel über Serien): 4.31 %
- Win-Rate: 41.82 %
- Trade-Anzahl: 55
- KO-Anzahl / KO-Rate: 20 / 36.36 %
- Gebühren: 900.00 $ (Gross 1702.48 $, Fee/Gross 0.5286414125377815)
- Ø Haltedauer (Bars): 17.963636363636365
- Exit-Gründe: {'knockout': 20, 'be_stop': 7, 'close': 13, 'mid_target': 11, 'eod': 4}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -1.71 % / 7.31 %
- Worst MaxDD (Serie): 6.54 %, Median-Return: 0.14 %, Ø Sharpe: 0.24864546492834336
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 55], Größen: [0, 55]
- BE-Arming/-Stops: 13 / 7, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 78 / 47

## Beobachtung

Policy handelt greedy in Val (55 Trades, Netto-Return 1.15 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=7.5, rew=-0.0027, ent=0.025 (Sampling-Policy ≠ greedy Eval-Policy).

