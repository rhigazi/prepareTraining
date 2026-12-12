# Experiment a28t_base_base_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `baseline` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_base_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 185.8 s | **Dauer Eval (val):** 15.5 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile baseline --timeframes 15Min --run-name a28t_base_base_15m --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_base_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile baseline`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.993

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.10 %
- Netto-PnL (Val): 67.35 $
- MaxDD (Val, Mittel über Serien): 3.64 %
- Win-Rate: 47.83 %
- Trade-Anzahl: 115
- KO-Anzahl / KO-Rate: 4 / 3.48 %
- Gebühren: 2260.00 $ (Gross 2327.35 $, Fee/Gross 0.971061907124829)
- Ø Haltedauer (Bars): 14.339130434782609
- Exit-Gründe: {'mid_target': 28, 'close': 77, 'eod': 6, 'knockout': 4}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -3.12 % / 8.67 %
- Worst MaxDD (Serie): 6.01 %, Median-Return: -1.80 %, Ø Sharpe: -0.21616910015488294
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 115], Größen: [0, 115]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 257 / 188 / 69

## Beobachtung

Policy handelt greedy in Val (115 Trades, Netto-Return 0.10 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=14.0, rew=-0.0261, ent=0.018 (Sampling-Policy ≠ greedy Eval-Policy).

