# Experiment a28t_v8b_sma_1h

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `sma_auto` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_sma_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 302.6 s | **Dauer Eval (val):** 22.8 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile sma_auto --timeframes 1Hour --run-name a28t_v8b_sma_1h --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_sma_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile sma_auto`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.93 %
- Netto-PnL (Val): 652.47 $
- MaxDD (Val, Mittel über Serien): 3.12 %
- Win-Rate: 48.57 %
- Trade-Anzahl: 35
- KO-Anzahl / KO-Rate: 10 / 28.57 %
- Gebühren: 600.00 $ (Gross 1252.47 $, Fee/Gross 0.4790516078506582)
- Ø Haltedauer (Bars): 13.685714285714285
- Exit-Gründe: {'be_stop': 6, 'mid_target': 11, 'eod': 4, 'knockout': 10, 'close': 4}
- Serien (Val): 7, profitable Serien: 5
- Schlechteste/beste Serien-Return: -0.17 % / 2.48 %
- Worst MaxDD (Serie): 5.95 %, Median-Return: 0.75 %, Ø Sharpe: 0.34837266582871285
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 35], Größen: [0, 35]
- BE-Arming/-Stops: 12 / 6, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 153 / 45 / 108

## Beobachtung

Policy handelt greedy in Val (35 Trades, Netto-Return 0.93 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=4.9, rew=-0.0030, ent=0.024 (Sampling-Policy ≠ greedy Eval-Policy).

