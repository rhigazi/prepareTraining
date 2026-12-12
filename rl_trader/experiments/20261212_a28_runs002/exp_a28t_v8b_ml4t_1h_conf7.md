# Experiment a28t_v8b_ml4t_1h_conf7

- **Phase:** Bestätigung (Top-3 1Hour, 150 Iter.) | **Cfg:** `v8b` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 7 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_ml4t_1h_conf7` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 194.8 s | **Dauer Eval (val):** 12.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ml4t_1h_conf7 --iterations 150 --seed 7 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ml4t_1h_conf7 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 7`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 1.03 %
- Netto-PnL (Val): 722.23 $
- MaxDD (Val, Mittel über Serien): 4.33 %
- Win-Rate: 40.74 %
- Trade-Anzahl: 54
- KO-Anzahl / KO-Rate: 19 / 35.19 %
- Gebühren: 890.00 $ (Gross 1612.23 $, Fee/Gross 0.5520319693830463)
- Ø Haltedauer (Bars): 18.01851851851852
- Exit-Gründe: {'knockout': 19, 'close': 15, 'be_stop': 4, 'mid_target': 11, 'eod': 5}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -3.66 % / 7.64 %
- Worst MaxDD (Serie): 7.04 %, Median-Return: 0.20 %, Ø Sharpe: 0.17946857298930283
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 54], Größen: [0, 54]
- BE-Arming/-Stops: 11 / 4, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 77 / 48

## Beobachtung

Policy handelt greedy in Val (54 Trades, Netto-Return 1.03 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=7.4, rew=-0.0042, ent=0.023 (Sampling-Policy ≠ greedy Eval-Policy).

