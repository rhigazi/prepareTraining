# A32 Registry v2 — Konkretisierung Bestätigung C1 (P7), vor Ausführung abgelegt

Datum: 2026-12-12, vor dem ersten C1-Lauf. Ergänzt `sweep_registry_a32.md` (v1, P0), ändert sie nicht rückwirkend.

## Ausgangslage nach S1–S4 (Screening, 60 Iter., Seed 42)

- Gestuftes OFAT-Gewinnerprofil je TF (S4-Summary): **1Hour = ml4t** (W1: bc20000, Stake 200, Hebel {22,30,60,80}, Rewards dd0.10/ko0.05/koev0.5/hlk0.05); **15Min = ml4t** (W15: bc2000, Stake 50, Hebel {22,30,60,80}, Rewards dd0.10/ko0.05/koev0.5/hlk0.10).
- Damit ist `<winprof>` in den v1-Bestätigungsnamen für **beide TF = `ml4t`**.
- Hinweis: W1 ist konfigurativ identisch mit der Referenz R0 (s. u.) — `win`- und `ref`-Läufe 1Hour unterscheiden sich nur im Namen (gleiche Flags inkl. Seed/Iterationen je Seed-Paar); allfällige Ergebnisgleichheit ist determinismusbedingt und wird in der Bestätigungs-Summary vermerkt, nicht geglättet.

## Referenz-Konfiguration (ref)

`ref` = R0 auf Profil `ml4t` = A28-Stufe-2-Gewinner-Konfiguration vollständig ausgeschrieben: `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b`, je 100 Iterationen, Seeds 42 und 7. (bc=20000 gehört zur A28-Gewinnerkonfiguration `v8b_ml4t`; ohne bc-Angabe wäre R0 unvollständig.)

## Konkretisierte Run-Namen (8) und vollständige Befehle

Train-Muster je Lauf (nur die in der Zeile genannten Werte variieren):

```
python3 rl_trader/train_rl.py --profile ml4t --run-name <NAME> --timeframes <1Hour|15Min> --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size <200|50> --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples <20000|2000> --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty <0.05|0.10> --variant v8b --iterations 100 --seed <42|7>
python3 rl_trader/eval_rl.py --run-name <NAME> --splits val
```

| # | Run-Name | TF | Konfig | bc | Stake | hlk | Iter. | Seed |
|---:|---|---|---|---:|---:|---:|---:|---:|
| 1 | `a32_c1_win_ml4t_1h_s42_i100` | 1Hour | win (W1) | 20000 | 200 | 0.05 | 100 | 42 |
| 2 | `a32_c1_ref_ml4t_1h_s42_i100` | 1Hour | ref (R0) | 20000 | 200 | 0.05 | 100 | 42 |
| 3 | `a32_c1_win_ml4t_1h_s7_i100` | 1Hour | win (W1) | 20000 | 200 | 0.05 | 100 | 7 |
| 4 | `a32_c1_ref_ml4t_1h_s7_i100` | 1Hour | ref (R0) | 20000 | 200 | 0.05 | 100 | 7 |
| 5 | `a32_c1_win_ml4t_15m_s42_i100` | 15Min | win (W15) | 2000 | 50 | 0.10 | 100 | 42 |
| 6 | `a32_c1_ref_ml4t_15m_s42_i100` | 15Min | ref (R0) | 20000 | 200 | 0.05 | 100 | 42 |
| 7 | `a32_c1_win_ml4t_15m_s7_i100` | 15Min | win (W15) | 2000 | 50 | 0.10 | 100 | 7 |
| 8 | `a32_c1_ref_ml4t_15m_s7_i100` | 15Min | ref (R0) | 20000 | 200 | 0.05 | 100 | 7 |

Ausgeschriebene Befehle (Beispiel je Konfiguration; alle übrigen Zeilen folgen dem Muster oben mit ihren Tabellenwerten — die exakten Befehle stehen zusätzlich in den jeweiligen `exp_<runname>.md`):

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_win_ml4t_1h_s42_i100 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 42
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_win_ml4t_15m_s42_i100 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 50 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 2000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.10 --variant v8b --iterations 100 --seed 42
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_ref_ml4t_15m_s42_i100 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 42
```

(Analog mit `--seed 7` und den Namen der Zeilen 3, 4, 7, 8.)

Kein Befehl enthält ein Overwrite-Flag; existiert ein Name bereits, wird nicht überschrieben (Blockade an PM). Eval ausschliesslich `--splits val`, keine Overrides.

## eval_final-Entscheidungsregel (exakt, vorregistriert hiermit)

1. Je TF und Konfiguration (win/ref) werden die beiden Seed-Werte (42, 7) von `splits.val.aggregate.rl_agent.mean_return` einzeln ausgewiesen; FLAT-Seedwerte werden nicht geglättet/verworfen.
2. Konfigurationswert = arithmetisches Mittel der 2 Seed-mean_returns. Tie-Breaks bei Gleichstand des Mittels: niedrigeres Mittel der `mean_max_drawdown`, niedrigere Mittel-`ko_rate`, dann `win` vor `ref`.
3. Bestätigungssieger je TF = Konfiguration mit höherem 2-Seed-Mittel (nach Tie-Breaks). Falls dieser vom Screening-Gewinnerprofil (win) abweicht, gilt der Bestätigungssieger.
4. Genau **ein** `eval_final` je TF, auf dem **Seed-42-Lauf des Bestätigungssiegers**: `python3 rl_trader/eval_rl.py --run-name <WINNER_s42> --splits test,oot --out-dir rl_trader/runs/<WINNER_s42>/eval_final`, keine Overrides. Geprüft wird `by_ticker` mit AAPL und AMZN je Split `test`/`oot`.
5. Kein weiterer Test/OOT-Zugriff in der gesamten Serie (T21).
