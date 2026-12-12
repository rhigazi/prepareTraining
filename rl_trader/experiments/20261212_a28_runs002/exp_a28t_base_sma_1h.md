# Experiment a28t_base_sma_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `sma_auto` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_sma_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 268.1 s | **Dauer Eval (val):** 45.4 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile sma_auto --timeframes 1Hour --run-name a28t_base_sma_1h --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_sma_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile sma_auto`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.989

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.30 %
- Netto-PnL (Val): 209.87 $
- MaxDD (Val, Mittel über Serien): 4.50 %
- Win-Rate: 33.33 %
- Trade-Anzahl: 42
- KO-Anzahl / KO-Rate: 19 / 45.24 %
- Gebühren: 650.00 $ (Gross 859.87 $, Fee/Gross 0.7559314119493732)
- Ø Haltedauer (Bars): 18.30952380952381
- Exit-Gründe: {'mid_target': 14, 'knockout': 19, 'eod': 4, 'close': 5}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -0.68 % / 2.05 %
- Worst MaxDD (Serie): 6.98 %, Median-Return: -0.36 %, Ø Sharpe: 0.09413269326383662
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 42], Größen: [0, 42]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 153 / 61 / 92

## Beobachtung

Policy handelt greedy in Val (42 Trades, Netto-Return 0.30 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=7.2, rew=-0.0145, ent=0.028 (Sampling-Policy ≠ greedy Eval-Policy).

