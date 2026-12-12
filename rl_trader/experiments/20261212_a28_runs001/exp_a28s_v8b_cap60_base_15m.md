# Experiment exp_a28s_v8b_cap60_base_15m

- **Phase:** Phase B (Parameter-Screening), 15Min, Profil baseline (Tie-Fallback Registry-Reihenfolge)
- **Cfg:** `v8b_cap60` | **Profil:** `baseline` | **Zeiteinheit:** `15Min` | **Seed:** 42 | **Iterationen:** 60
- **Run-Name:** `a28s_v8b_cap60_base_15m` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer Training:** 69.3 s | **Dauer Eval (val):** 12.9 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --profile baseline --timeframes 15Min --run-name a28s_v8b_cap60_base_15m --iterations 60 --seed 42 --variant v8b --cert-leverages 22,30,60
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28s_v8b_cap60_base_15m --splits val
```

## Parameter (Basis + cfg-spezifisch)

- Basis: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15`
- Profil: `--profile baseline`; Zeiteinheit: `--timeframes 15Min`; `--seed 42`; `--iterations 60`
- Cfg-Extra: `--variant v8b --cert-leverages 22,30,60`

## Val-Metriken (nur Validation gesichtet)

- Netto-Return (Val, Mittel): 0.00 %
- Netto-PnL (Val): 0.00 $
- MaxDD (Val, Mittel über Serien): 0.00 %
- Win-Rate: 0.00 %
- Trade-Anzahl: 0
- KO-Anzahl / KO-Rate: 0 / 0.00 %
- Gebühren: 0.00 $ (Gross 0.00 $, Fee/Gross 0.0)
- Ø Haltedauer (Bars): 0.0
- Exit-Gründe: {}
- Serien (Val): 7, profitable Serien: 0
- Schlechteste/beste Serien-Return: 0.00 % / 0.00 %
- Worst MaxDD (Serie): 0.00 %, Median-Return: 0.00 %, Ø Sharpe: 0.0
- Zertifikat-Verteilung (22/30/60/80x): [0, 0, 0], Größen: [0, 0]
- BE-Arming/-Stops: 0 / 0, Lev-gated/blocked: 0 / 0

## Beobachtung

Val-Ergebnis wie oben; Auswahl ausschließlich über Val-Netto-Return.

## Nachbeobachtung (Flat-Kollaps)

- Deterministische Val-Evaluation: **0 Trades** (Return 0,00 %, MaxDD 0,00 %, 0 KOs, 0 $ Gebühren) — die greedy Policy wählt durchgehend die Flat-Aktion.
- Stochastisches Training in der letzten Iteration laut Log: trades=0.0, rew=+0.0000, ent=0.234 (Probeaktionen handeln noch; die Sampling-Policy ist nicht identisch zur greedy Eval-Policy).
- Shortlist-/Phasen-Konsequenz: s. `summary_results.md` (vollständiger Tie; deterministischer Fallback Registry-Reihenfolge).
