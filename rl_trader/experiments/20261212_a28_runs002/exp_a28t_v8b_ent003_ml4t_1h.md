# Experiment a28t_v8b_ent003_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_ent003` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_ent003_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 91.7 s | **Dauer Eval (val):** 14.4 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ent003_ml4t_1h --iterations 60 --seed 42 --variant v8b --ent-coef 0.03
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ent003_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --ent-coef 0.03`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 2.11 %
- Netto-PnL (Val): 1477.11 $
- MaxDD (Val, Mittel über Serien): 3.82 %
- Win-Rate: 46.15 %
- Trade-Anzahl: 52
- KO-Anzahl / KO-Rate: 15 / 28.85 %
- Gebühren: 890.00 $ (Gross 2367.11 $, Fee/Gross 0.37598588972708596)
- Ø Haltedauer (Bars): 16.942307692307693
- Exit-Gründe: {'knockout': 15, 'be_stop': 7, 'mid_target': 12, 'eod': 6, 'close': 12}
- Serien (Val): 7, profitable Serien: 5
- Schlechteste/beste Serien-Return: -2.93 % / 7.47 %
- Worst MaxDD (Serie): 6.54 %, Median-Return: 1.21 %, Ø Sharpe: 0.5251933999384162
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 52], Größen: [0, 52]
- BE-Arming/-Stops: 13 / 7, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 67 / 58

## Beobachtung

Policy handelt greedy in Val (52 Trades, Netto-Return 2.11 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.4, rew=-0.0210, ent=0.033 (Sampling-Policy ≠ greedy Eval-Policy).

