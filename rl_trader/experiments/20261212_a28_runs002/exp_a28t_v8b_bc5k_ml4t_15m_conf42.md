# Experiment a28t_v8b_bc5k_ml4t_15m_conf42

- **Phase:** Bestätigung (Top-3 15Min, 150 Iter.) | **Cfg:** `v8b_bc5k` | **Profil:** `ml4t` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 150
- **Run-Name:** `a28t_v8b_bc5k_ml4t_15m_conf42` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 192.8 s | **Dauer Eval (val):** 13.8 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5 --profile ml4t --timeframes 15Min --run-name a28t_v8b_bc5k_ml4t_15m_conf42 --iterations 150 --seed 42 --variant v8b
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc5k_ml4t_15m_conf42 --splits val
```

## Parameter (Basis inkl. BC + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 5000 --bc-epochs 8 --bc-anchor 0.5`
- Profil: `--profile ml4t`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 150`
- BC-Werte: bc_samples=5000, bc_epochs=8, bc_anchor=0.5 (übrige BC-Defaults des Codes unverändert)
- Cfg-Extra: `--variant v8b`
- **BC-Datensatzgröße (aus Trainings-Log):** 5000 Transitions; collecting=5000, BC-Abschluss-Accuracy=0.974

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): -1.02 %
- Netto-PnL (Val): -717.21 $
- MaxDD (Val, Mittel über Serien): 3.61 %
- Win-Rate: 46.51 %
- Trade-Anzahl: 43
- KO-Anzahl / KO-Rate: 6 / 13.95 %
- Gebühren: 800.00 $ (Gross 82.79 $, Fee/Gross 9.663130236949875)
- Ø Haltedauer (Bars): 25.0
- Exit-Gründe: {'mid_target': 5, 'be_stop': 12, 'close': 16, 'knockout': 6, 'eod': 4}
- Serien (Val): 7, profitable Serien: 4
- Schlechteste/beste Serien-Return: -7.13 % / 6.67 %
- Worst MaxDD (Serie): 7.13 %, Median-Return: 0.95 %, Ø Sharpe: -0.024829323906031004
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0, 43], Größen: [0, 43]
- BE-Arming/-Stops: 17 / 12, Lev-gated/blocked: 0 / 0
- Signale total/used/ignored: 115 / 69 / 46

## Beobachtung

Policy handelt greedy in Val (43 Trades, Netto-Return -1.02 %). Auswahl ausschließlich über Val-Netto-Return (s. Registry Stufe 2). BC-Datensatzgröße: 5000.
- Stochastisches Training, letzte Iteration laut Log: iter 150, trades=3.9, rew=-0.0153, ent=0.030 (Sampling-Policy ≠ greedy Eval-Policy).

## Finale Auswertung (nur Gewinner, keine Rückkopplung in die Auswahl)

- Befehl: `python3 rl_trader/eval_rl.py --run-name a28t_v8b_bc5k_ml4t_15m_conf42 --splits test,oot --out-dir rl_trader/runs/a28t_v8b_bc5k_ml4t_15m_conf42/eval_final` (Dauer 24.9 s, rc=0)
- TEST (7 Serien): Return -0.99 % | MaxDD 3.24 % | Trades 35 | Win 37.1 % | KOs 7 (20.0 %) | Fees 630 $ | Gross -65 $ | Net -695 $ | Exits {'be_stop': 8, 'mid_target': 4, 'eod': 3, 'close': 13, 'knockout': 7}
- OOT (2 Serien): Return -3.18 % | MaxDD 8.48 % | Trades 60 | Win 48.3 % | KOs 7 (11.7 %) | Fees 1130 $ | Gross 494 $ | Net -636 $ | Exits {'be_stop': 15, 'close': 25, 'mid_target': 12, 'knockout': 7, 'eod': 1}
- Pro Ticker (OOT): AAPL +1.59 % / Net 159 $ / 24 Trades / MaxDD 7.31 % / KOs 2; AMZN -7.95 % / Net -795 $ / 36 Trades / MaxDD 9.65 % / KOs 5
