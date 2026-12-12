# A32 Bestätigung + Final — Summary (P7, T20/T21)

- Hash-Gegenprobe vor P7 (nach S4): ok bytegleich. End-Hash-Gegenprobe nach allen Läufen: ok bytegleich (`env.py 09e92f1b14197312f201a27c7d73ff22bb2e0a65121497c8755200212353894b`, `train_rl.py 626f1d7efc38d804088090fff115184fff345e1f44627ce246291d0aff50a3a9`, `eval_rl.py e20ec2aafc56369e60da2895aaf48996345d81841ecdca8d5ef32b6ca57bc2c7`).
- Registry-v2 (`sweep_registry_a32_v2.md`) mit konkretisierten Namen/Befehlen und eval_final-Entscheidungsregel **vor** dem ersten C1-Lauf abgelegt. 8 Bestätigungsläufe (100 Iter.), Eval je Lauf nur `--splits val`. Alle gültig (BC-Log exakt: win15m Soll2000, übrige Soll20000; Val-Aggregate vorhanden).
- T20 Seed-Robustheit: beide Seed-Werte je Konfiguration einzeln ausgewiesen; FLAT-Werte nicht geglättet.

## Bestätigungsergebnisse (Val, greedy)

### 1Hour — win (W1) und ref (R0) konfigurativ identisch

| Konfig | Seed | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ |
|---|---:|---:|---:|---:|---:|---:|---:|
| win `a32_c1_win_ml4t_1h_s42_i100` | 42 | +2.8940 % | 59 | 3.6257 % | 32.20 % | 3015.8 | 990 |
| win `a32_c1_win_ml4t_1h_s7_i100` | 7 | +1.1436 % | 53 | 3.9323 % | 28.30 % | 1710.5 | 910 |
| **win Mittel (2 Seeds)** | | **+2.0188 %** | | 3.7790 % | 30.25 % | | |
| ref `a32_c1_ref_ml4t_1h_s42_i100` | 42 | +2.8940 % | 59 | 3.6257 % | 32.20 % | 3015.8 | 990 |
| ref `a32_c1_ref_ml4t_1h_s7_i100` | 7 | +1.1436 % | 53 | 3.9323 % | 28.30 % | 1710.5 | 910 |
| **ref Mittel (2 Seeds)** | | **+2.0188 %** | | 3.7790 % | 30.25 % | | |

win und ref sind in 1Hour konfigurativ identisch (W1 = R0) und deterministisch in beiden Seeds ergebnisidentisch. Mittel und Tie-Break-Mittel gleich → nach Registry-v2-Regel Schritt 2 („dann win vor ref") ist **Bestätigungssieger 1Hour = win**. eval_final auf `a32_c1_win_ml4t_1h_s42_i100`.

### 15Min

| Konfig | Seed | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ |
|---|---:|---:|---:|---:|---:|---:|---:|
| win `a32_c1_win_ml4t_15m_s42_i100` | 42 | 0.00 % | 0 **FLAT** | 0.00 % | 0.00 % | 0.0 | 0 |
| win `a32_c1_win_ml4t_15m_s7_i100` | 7 | −0.2508 % | 11 | 0.4194 % | 27.27 % | 14.5 | 190 |
| **win Mittel (2 Seeds)** | | **−0.1254 %** | | 0.2097 % | 13.64 % | | |
| ref `a32_c1_ref_ml4t_15m_s42_i100` | 42 | −1.9312 % | 50 | 4.2813 % | 26.00 % | −481.8 | 870 |
| ref `a32_c1_ref_ml4t_15m_s7_i100` | 7 | −1.3241 % | 54 | 3.9916 % | 20.37 % | 43.1 | 970 |
| **ref Mittel (2 Seeds)** | | **−1.6276 %** | | 4.1365 % | 23.19 % | | |

**Bestätigungssieger 15Min = win** (−0.1254 % > −1.6276 % im 2-Seed-Mittel; kein Tie-Break nötig). Der Screening-Vorteil der win-Konfiguration (1 Trade bei 60 Iter.) ist bei 100 Iterationen nicht robust: Seed 42 FLAT, Seed 7 negativ. Beide Werte stehen oben ungemittelt nebeneinander (T20).

## eval_final (T21) — je TF genau ein Lauf, nur Bestätigungssieger Seed 42

Befehle (keine Overrides, separates `--out-dir .../eval_final`):

```
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_1h_s42_i100 --splits test,oot --out-dir rl_trader/runs/a32_c1_win_ml4t_1h_s42_i100/eval_final
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_15m_s42_i100 --splits test,oot --out-dir rl_trader/runs/a32_c1_win_ml4t_15m_s42_i100/eval_final
```

### 1Hour (`a32_c1_win_ml4t_1h_s42_i100/eval_final`)

| Split | Aggregat Val→Final mean_return | Trades | MaxDD | KO-Rate | Gross $ | Fees $ | Netto $ |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | −0.7239 % | 70 | 6.1987 % | 34.29 % | 653.24 | 1160 | −506.76 |
| oot | +22.0413 % | 84 | 9.9676 % | 40.48 % | 5748.26 | 1340 | +4408.26 |

`by_ticker` (rl_agent): **oot** AAPL +20.273 % (38 Trades), AMZN +23.8096 % (46 Trades) — beide vorhanden. **test**: AAPL/AMZN sind im Test-Split nicht enthalten (Test-Ticker sind DIA, GOOG, JNJ, JPM, MSFT, NVDA, V; AAPL/AMZN sind die OOT-Ticker) — `by_ticker.test` enthält daher keine AAPL/AMZN-Einträge (kein fehlendes Artefakt, sondern Split-Definition). Keine Profitabilitätsbehauptung: Test negativ, OOT stark positiv bei 40 % KO-Rate.

### 15Min (`a32_c1_win_ml4t_15m_s42_i100/eval_final`)

| Split | mean_return | Trades | MaxDD | KO-Rate | Gross $ | Fees $ |
|---|---:|---:|---:|---:|---:|---:|
| test | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0 | 0 |
| oot | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0 | 0 |

`by_ticker`: oot AAPL 0.00 %/0 Trades, AMZN 0.00 %/0 Trades (vorhanden, FLAT); test wie 1Hour ohne AAPL/AMZN (Split-Definition). Der 15Min-Bestätigungssieger handelt im Final-Eval in keinem Split (FLAT durchgängig) — negativer/flacher Befund, berichtet.

T21-Prüfung: `eval_final` enthält genau die Splits `test` und `oot`; in allen Screening-/Bestätigungs-Evals ausschliesslich `--splits val` (s. exp-Dokus); kein Test/OOT ausserhalb der beiden `eval_final`-Läufe.

Ungültige/übersprungene Läufe: keine (ausser dem dokumentierten S4-ml4t-15Min-Skip in S4).
