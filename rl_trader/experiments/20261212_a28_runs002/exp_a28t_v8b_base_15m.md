# Experiment a28t_v8b_base_15m

- **Phase:** Phase A2 (Profil-Screening) | **Cfg:** `v8b` | **Profil:** `baseline` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28t_v8b_base_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 186.7 s | **Dauer Eval (val):** 15.3 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile baseline --timeframes 15Min --run-name a28t_v8b_base_15m --iterations 60 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_base_15m --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile baseline`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.992

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -0.84 %
- Netto-PnL (Val): -584.53 $
- MaxDD (Val, Mittel über Serien): 3.95 %
- Win-Rate: 47.01 %
- Trade-Anzahl: 117
- KO-Anzahl / KO-Rate: 3 / 2.56 %
- Gebühren: 2310.00 $ (Gross 1725.47 $, Fee/Gross 1.3387666752542549)
- Ø Haltedauer (Bars): 13.512820512820513
- Exit-Gründe: {'mid_target': 22, 'close': 74, 'be_stop': 14, 'eod': 4, 'knockout': 3}
- Serien (Val): 7, profitable Serien: 2
- Schlechteste/beste Serien-Return: -3.47 % / 7.36 %
- Worst MaxDD (Serie): 5.82 %, Median-Return: -2.71 %, Ø Sharpe: -0.4819672734196825
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 117], Größen: [0, 117]
- BE-Arming/-Stops: 23 / 14, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 257 / 188 / 69

## Beobachtung

Policy handelt greedy in Val (117 Trades, Netto-Return -0.84 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 060, trades=14.4, rew=-0.0240, ent=0.016 (Sampling-Policy ≠ greedy Eval-Policy).

