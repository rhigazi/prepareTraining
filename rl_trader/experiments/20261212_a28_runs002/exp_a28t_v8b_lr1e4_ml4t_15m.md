# Experiment a28t_v8b_lr1e4_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_lr1e4` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_lr1e4_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 100.0 s | **Dauer Eval (val):** 14.0 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_lr1e4_ml4t_15m --iterations 60 --seed 42 --variant v8b --lr 0.0001
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_lr1e4_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --lr 0.0001`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.36 %
- Netto-PnL (Val): -950.43 $
- MaxDD (Val, Mittel über Serien): 3.88 %
- Win-Rate: 42.55 %
- Trade-Anzahl: 47
- KO-Anzahl / KO-Rate: 12 / 25.53 %
- Gebühren: 820.00 $ (Gross -130.43 $, Fee/Gross 6.286706656160915)
- Ø Haltedauer (Bars): 30.148936170212767
- Exit-Gründe: {'be_stop': 9, 'mid_target': 7, 'eod': 5, 'knockout': 12, 'close': 14}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -7.69 % / 6.31 %
- Worst MaxDD (Serie): 7.78 %, Median-Return: 0.58 %, Ø Sharpe: -0.39690743075474805
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 47], Größen: [0, 47]
- BE-Arming/-Stops: 16 / 9, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 84 / 31

## Beobachtung

Policy handelt greedy in Val (47 Trades, Netto-Return -1.36 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=6.2, rew=-0.0116, ent=0.017 (Sampling-Policy ≠ greedy Eval-Policy).

