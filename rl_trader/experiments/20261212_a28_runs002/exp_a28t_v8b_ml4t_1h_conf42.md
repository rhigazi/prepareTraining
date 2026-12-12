# Experiment a28t_v8b_ml4t_1h_conf42

- **Phase:** Bestätigung (Top-3 1Hour, 150 Iter.) | **Cfg:** `v8b` | **Profil:** `ml4t` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_ml4t_1h_conf42` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 196.2 s | **Dauer Eval (val):** 13.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 1Hour --run-name a28t_v8b_ml4t_1h_conf42 --iterations 150 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_ml4t_1h_conf42 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 1Hour`; `--seed 42`; `--iterations 150`
- BC-Werte: bc_samples=20000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 20000 Transitions; collecting=20000, BC-Abschluss-Accuracy=0.988

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 2.42 %
- Netto-PnL (Val): 1691.05 $
- MaxDD (Val, Mittel über Serien): 3.86 %
- Win-Rate: 42.59 %
- Trade-Anzahl: 54
- KO-Anzahl / KO-Rate: 20 / 37.04 %
- Gebühren: 880.00 $ (Gross 2571.05 $, Fee/Gross 0.3422726624088983)
- Ø Haltedauer (Bars): 21.166666666666668
- Exit-Gründe: {'knockout': 20, 'close': 13, 'be_stop': 6, 'mid_target': 11, 'eod': 4}
- Serien (Val): 7, profitable Serien: 6
- Schlechteste/beste Serien-Return: -0.92 % / 6.37 %
- Worst MaxDD (Serie): 6.20 %, Median-Return: 2.96 %, Ø Sharpe: 0.4377503992145062
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 54], Größen: [0, 54]
- BE-Arming/-Stops: 14 / 6, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 125 / 81 / 44

## Beobachtung

Policy handelt greedy in Val (54 Trades, Netto-Return 2.42 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 20000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=7.6, rew=-0.0040, ent=0.024 (Sampling-Policy ≠ greedy Eval-Policy).

## Finale Auswertung (nur Gewinner, keine Rückkopplung in die Auswahl)

- Befehl: `python3 rl_trader/eval_rl.py --run-name a28t_v8b_ml4t_1h_conf42 --splits test,oot --out-dir rl_trader/runs/a28t_v8b_ml4t_1h_conf42/eval_final` (Dauer 21.2 s, rc=0)
- TEST (7 Serien): Return -0.59 % | MaxDD 5.99 % | Trades 66 | Win 40.9 % | KOs 28 (42.4 %) | Fees 1040 $ | Gross 629 $ | Net -411 $ | Exits {'knockout': 28, 'close': 13, 'be_stop': 13, 'mid_target': 11, 'eod': 1}
- OOT (2 Serien): Return +20.23 % | MaxDD 7.97 % | Trades 71 | Win 43.7 % | KOs 30 (42.3 %) | Fees 1120 $ | Gross 5167 $ | Net 4047 $ | Exits {'knockout': 30, 'close': 14, 'be_stop': 12, 'mid_target': 15}
- Pro Ticker (OOT): AAPL +16.91 % / Net 1691 $ / 33 Trades / MaxDD 8.71 % / KOs 13; AMZN +23.55 % / Net 2355 $ / 38 Trades / MaxDD 7.23 % / KOs 17
