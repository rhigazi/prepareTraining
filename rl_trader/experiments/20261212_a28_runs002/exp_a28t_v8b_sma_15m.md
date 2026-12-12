# Experiment a28t_v8b_sma_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `sma_auto` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_sma_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 100.2 s | **Dauer Eval (val):** 14.4 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile sma_auto --timeframes 15Min --run-name a28t_v8b_sma_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_sma_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile sma_auto`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.989

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.12 %
- Netto-PnL (Val): -783.43 $
- MaxDD (Val, Mittel über Serien): 2.59 %
- Win-Rate: 40.74 %
- Trade-Anzahl: 27
- KO-Anzahl / KO-Rate: 4 / 14.81 %
- Gebühren: 500.00 $ (Gross -283.43 $, Fee/Gross 1.7640874500932107)
- Ø Haltedauer (Bars): 29.037037037037038
- Exit-Gründe: {'be_stop': 8, 'mid_target': 3, 'knockout': 4, 'close': 8, 'eod': 4}
- Serien (Val): 7, profitable Serien: 3
- Schlechteste/beste Serien-Return: -6.64 % / 2.92 %
- Worst MaxDD (Serie): 6.95 %, Median-Return: 0.00 %, Ø Sharpe: -0.04640957363860597
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 27], Größen: [0, 27]
- BE-Arming/-Stops: 11 / 8, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 154 / 52 / 102

## Beobachtung

Policy handelt greedy in Val (27 Trades, Netto-Return -1.12 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=4.2, rew=-0.0205, ent=0.020 (Sampling-Policy ≠ greedy Eval-Policy).

