# Experiment a28t_v8b_ml4t_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 305.4 s | **Dauer Eval (val):** 31.6 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ml4t_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 2.83 %
- Netto-PnL (Val): 1982.55 $
- MaxDD (Val, Mittel über Serien): 3.86 %
- Win-Rate: 47.17 %
- Trade-Anzahl: 53
- KO-Anzahl / KO-Rate: 15 / 28.30 %
- Gebühren: 910.00 $ (Gross 2892.55 $, Fee/Gross 0.3146016443353452)
- Ø Haltedauer (Bars): 18.358490566037737
- Exit-Gründe: {'knockout': 15, 'be_stop': 7, 'mid_target': 13, 'eod': 6, 'close': 12}
- Serien (Val): 7, profitable Serien: 6
- Schlechteste/beste Serien-Return: -2.93 % / 7.47 %
- Worst MaxDD (Serie): 6.15 %, Median-Return: 3.13 %, Ø Sharpe: 0.6327846067908119
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 53], Größen: [0, 53]
- BE-Arming/-Stops: 15 / 7, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 73 / 52

## Beobachtung

Policy handelt greedy in Val (53 Trades, Netto-Return 2.83 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=8.9, rew=-0.0209, ent=0.030 (Sampling-Policy ≠ greedy Eval-Policy).

