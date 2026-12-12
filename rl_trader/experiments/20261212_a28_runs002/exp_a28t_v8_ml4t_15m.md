# Experiment a28t_v8_ml4t_15m

- **Phase:** Phase B2 (Parameter-Screening auf Profil ml4t) | **Cfg:** `v8` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8_ml4t_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 97.7 s | **Dauer Eval (val):** 12.3 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8_ml4t_15m --iterations 60 --seed 42 --variant v8
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8_ml4t_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.995

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.08 %
- Netto-PnL (Val): -757.68 $
- MaxDD (Val, Mittel über Serien): 2.65 %
- Win-Rate: 50.00 %
- Trade-Anzahl: 40
- KO-Anzahl / KO-Rate: 7 / 17.50 %
- Gebühren: 730.00 $ (Gross -27.68 $, Fee/Gross 26.368558384347804)
- Ø Haltedauer (Bars): 29.95
- Exit-Gründe: {'be_stop': 9, 'mid_target': 7, 'eod': 4, 'close': 13, 'knockout': 7}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -4.57 % / 4.06 %
- Worst MaxDD (Serie): 4.57 %, Median-Return: -0.97 %, Ø Sharpe: -0.6107026085830781
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 35, 5], Größen: [0, 40]
- BE-Arming/-Stops: 17 / 9, Lev-gated/blocked: 35 / 5
- Signale total/used/ignored: 115 / 79 / 36

## Beobachtung

Policy handelt greedy in Val (40 Trades, Netto-Return -1.08 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=5.1, rew=-0.0186, ent=0.017 (Sampling-Policy ≠ greedy Eval-Policy).

