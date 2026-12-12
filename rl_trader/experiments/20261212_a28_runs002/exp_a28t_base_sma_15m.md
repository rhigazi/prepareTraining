# Experiment a28t_base_sma_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `base` | **Profil:** `sma_auto` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_base_sma_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 96.3 s | **Dauer Eval (val):** 12.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile sma_auto --timeframes 15Min --run-name a28t_base_sma_15m --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_base_sma_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile sma_auto`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `(keine)`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.99

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.73 %
- Netto-PnL (Val): -508.12 $
- MaxDD (Val, Mittel über Serien): 2.92 %
- Win-Rate: 36.00 %
- Trade-Anzahl: 25
- KO-Anzahl / KO-Rate: 4 / 16.00 %
- Gebühren: 460.00 $ (Gross -48.12 $, Fee/Gross 9.55964561316389)
- Ø Haltedauer (Bars): 36.92
- Exit-Gründe: {'mid_target': 8, 'knockout': 4, 'close': 9, 'eod': 4}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -6.64 % / 6.05 %
- Worst MaxDD (Serie): 6.95 %, Median-Return: 0.00 %, Ø Sharpe: -0.060546355073259894
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 25], Größen: [0, 25]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 154 / 59 / 95

## Beobachtung

Policy handelt greedy in Val (25 Trades, Netto-Return -0.73 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=4.2, rew=-0.0191, ent=0.017 (Sampling-Policy ≠ greedy Eval-Policy).

