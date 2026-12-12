# Experiment exp_a28s_smoke_1h (Smoke-Test)

- **Zweck:** Zeitmessung vor dem ersten Sweep-Lauf (kein Screening-Ergebnis, keine Auswahlgrundlage).
- **Cfg:** `base` | **Profil:** `baseline` | **Zeiteinheit:** `1Hour` | **Seed:** 42 | **Iterationen:** 5
- **Run-Name:** `a28s_smoke_1h` (unter `rl_trader/runs/`)
- **Status:** ok
- **Dauer:** Training (5 Iterationen) 10,8 s laut Trainingslog; Wandzeit gesamt 16 s (inkl. Laden/Speichern); Eval `--splits val` 6,2 s Trainings-/Eval-Log bzw. 14 s Wandzeit.

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --profile baseline --timeframes 1Hour --run-name a28s_smoke_1h --iterations 5 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a28s_smoke_1h --splits val
```

## Val-Metriken (Smoke, nicht für Auswahl verwendet)

- Netto-Return (Val, Mittel): -2,90 %
- Netto-PnL (Val): -2029,43 $
- MaxDD (Val, Mittel): 13,10 %
- Win-Rate: 41,5 %; Trade-Anzahl: 94; KOs: 54 (57,4 %); Gebühren: 1340 $
- Exits: eod 7, knockout 54, mid_target 33

## Beobachtung

Nach 5 Iterationen handelt die noch nicht konvergierte Policy in der greedy Evaluation noch (94 Trades). Hochrechnung: 60 Iterationen ≈ 70–90 s Training — weit unter 15 min/Lauf; daher Screening-Iterationen = **60** für alle Screening-Läufe (kein Wechsel auf 40). Die Smoke-Metriken fließen in **keine** Auswahl ein.
