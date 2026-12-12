# Experiment a28t_v8b_cap60_ml4t_1h

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8b_cap60` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_cap60_ml4t_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 88.9 s | **Dauer Eval (val):** 13.0 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_cap60_ml4t_1h --iterations 60 --seed 42 --variant v8b --cert-leverages 22,30,60
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_cap60_ml4t_1h --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b --cert-leverages 22,30,60`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.20 %
- Netto-PnL (Val): -842.04 $
- MaxDD (Val, Mittel über Serien): 4.31 %
- Win-Rate: 36.96 %
- Trade-Anzahl: 46
- KO-Anzahl / KO-Rate: 15 / 32.61 %
- Gebühren: 770.00 $ (Gross -72.04 $, Fee/Gross 10.688822158609241)
- Ø Haltedauer (Bars): 24.652173913043477
- Exit-Gründe: {'close': 13, 'be_stop': 6, 'knockout': 15, 'mid_target': 7, 'eod': 5}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -5.85 % / 5.42 %
- Worst MaxDD (Serie): 8.56 %, Median-Return: -1.55 %, Ø Sharpe: -0.31724905744490506
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 46], Größen: [0, 46]
- BE-Arming/-Stops: 10 / 6, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 69 / 56

## Beobachtung

Policy handelt greedy in Val (46 Trades, Netto-Return -1.20 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=7.6, rew=-0.0230, ent=0.028 (Sampling-Policy ≠ greedy Eval-Policy).

