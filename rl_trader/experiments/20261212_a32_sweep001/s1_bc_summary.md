# A32 S1 BC-Dosierung — Summary (P3, T13/T14)

- Hash-Gegenprobe vor Serienstart (T2): ok bytegleich (`env.py 09e92f1b…3894b`, `train_rl.py 626f1d7e…2a3a9`, `eval_rl.py e20ec2aa…93b8c7`). Hash-Gegenprobe nach S1 / vor S2: erneut ok bytegleich (identische drei Hashes, `sha256sum` nach letztem S1-Lauf).
- 6 neue Läufe (ml4t, sonst R0, 60 Iter., Seed 42), danach Eval ausschliesslich `--splits val`, keine Overrides. Keine Test/OOT-Sichtung.
- BC-Log-Prüfung (T13): alle Läufe mit Soll>0 zeigen `BC dataset: <Soll>` und `collecting <Soll>` exakt (2000 bzw. 10000, je TF) → alle 6 Läufe gültig. BC0-Läufe ohne BC-Log-Zeilen (Soll=0) → gültig, FLAT.
- 6-h-Projektion nach erstem S1-Lauf (`a32_s1_bc0_ml4t_1h_s42`): Train 195 s + Eval 32 s = 227 s (Wall-Clock, Shell). Hochrechnung: 227 s × 48 Läufe = 10 896 s ≈ 3,03 h < 6 h → Serie fortgesetzt (kein Stopp).

## Ranglisten je TF

Metrik: `splits.val.aggregate.rl_agent.mean_return` (greedy); Tie-Breaks: niedrigerer `mean_max_drawdown`, niedrigere `ko_rate`, Registry-Reihenfolge. FLAT = `trade_count == 0`. Externe A28-Anker mit den in der Registry (§6) transkribierten Werten (gerundete Prozentwerte dort; nur diese verwendet) als extern markiert.

### 1Hour

| Rang | Run | Quelle | bc_samples | Val mean_return | Val % | Trades | MaxDD | KO-Rate | Fee/Gross |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `a28t_v8b_ml4t_1h` | extern (A28-Anker) | 20000 | 0.0283 (Registry: +2.83 %) | +2.83 % | 53 | 3.86 % | 28.30 % | 0.3146 |
| 2 | `a32_s1_bc2k_ml4t_1h_s42` | neu | 2000 | 0.007731 | +0.77 % | 28 | 3.80 % | 50.00 % | 0.4370 |
| 3 | `a32_s1_bc10k_ml4t_1h_s42` | neu | 10000 | 0.007034 | +0.70 % | 44 | 4.17 % | 50.00 % | 0.5728 |
| 4 | `a28t_v8b_bc5k_ml4t_1h` | extern (A28-Anker) | 5000 | 0.0033 (Registry: +0.33 %) | +0.33 % | 40 | 4.20 % | 45.00 % | 0.7295 |
| 5 | `a32_s1_bc0_ml4t_1h_s42` | neu, diagnostisch | 0 | 0.0 | 0.00 % | 0 **FLAT** | 0.00 % | 0.00 % | n/a (gross=0) |

Keine Tie-Break-Anwendung nötig (alle mean_return-Werte verschieden).

**BC\* 1Hour = 20000 (externer A28-Anker `a28t_v8b_ml4t_1h`).** Höchste mean_return (+2.83 %). Basis für S2 ist daher `bc_samples=20000`; Quelle „extern" hiermit vermerkt. Hinweis zur Wiederverwendung (S2, Stake 200 / volle Hebelmenge): Der S1-Basislauf mit bc=20000 ist in A32 **nicht** neu gelaufen (externer Anker ohne Checkpoint im Container, Registry §6). Für die S2-Rangliste wird der Anker-Wert als Basiswert geführt (s. S2-Summary, dort dokumentiert), die neuen S2-Läufe selbst fahren mit `--bc-samples 20000`.

### 15Min

| Rang | Run | Quelle | bc_samples | Val mean_return | Val % | Trades | MaxDD | KO-Rate | Fee/Gross |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| — | `a32_s1_bc0_ml4t_15m_s42` | neu, diagnostisch | 0 | 0.0 | 0.00 % | 0 **FLAT** | 0.00 % | 0.00 % | n/a (gross=0) |
| 1 | `a32_s1_bc2k_ml4t_15m_s42` | neu | 2000 | −0.003752 | −0.38 % | 10 | 1.23 % | 60.00 % | 1.1370 |
| 2 | `a32_s1_bc10k_ml4t_15m_s42` | neu | 10000 | −0.006377 | −0.64 % | 47 | 3.54 % | 27.66 % | 2.2270 |
| 3 | `a28t_v8b_bc5k_ml4t_15m` | extern (A28-Anker) | 5000 | −0.0072 (Registry: −0.72 %) | −0.72 % | 34 | 2.71 % | 17.65 % | 5.4027 |
| 4 | `a28t_v8b_ml4t_15m` | extern (A28-Anker) | 20000 | −0.0098 (Registry: −0.98 %) | −0.98 % | 50 | 3.74 % | 24.00 % | 4.5248 |

Keine Tie-Break-Anwendung nötig (alle mean_return-Werte verschieden).

**BC\* 15Min = 2000 (`a32_s1_bc2k_ml4t_15m_s42`, neu).** Höchste mean_return unter den BC-Stufen bc>0.

**Wichtiger Methodenhinweis (BC0 / Flat):** Literal nach Metrik allein läge BC0 (`0.0`, FLAT) in 15Min vor allen handelnden Stufen, da alle bc>0-Werte negativ sind. BC0 ist jedoch vorregistriert „nur diagnostisch" (Registry Stop-Regel 1 / Aufgabe §2: erneutes Flat löst keine Zusatzläufe aus) und wird daher **nicht** als BC\*-Basis gewählt; er bleibt als FLAT sichtbar in der Rangliste. Dies wird dem PM im Abschlussbericht als dokumentierte Entscheidungsstelle ausgewiesen. In 1Hour ist BC0 ohnehin nicht Sieger (Anker 20k positiv).

## Stop-Regel-Prüfung

- 1Hour: handelnde Stufen vorhanden (bc2k, bc10k, Anker 5k/20k) → TF läuft in S2 weiter.
- 15Min: handelnde Stufen vorhanden (bc2k, bc10k, Anker 5k/20k; alle negativ) → TF läuft in S2 weiter. Kein TF-Stopp vor S2.
- BC0-FLAT in beiden TF nur diagnostisch; keine Zusatz-Seeds/-Läufe ausgelöst.
- Ungültige/übersprungene Läufe: keine. Keine Run-Namen kollidiert.

## Laufzeiten S1 (Wall-Clock Shell, Train/Eval)

| Run | Train s | Eval s |
|---|---:|---:|
| a32_s1_bc0_ml4t_1h_s42 | 195 | 32 |
| a32_s1_bc2k_ml4t_1h_s42 | 298 | 43 |
| a32_s1_bc10k_ml4t_1h_s42 | 345 | 26 |
| a32_s1_bc0_ml4t_15m_s42 | 233 | 25 |
| a32_s1_bc2k_ml4t_15m_s42 | 100 | 13 |
| a32_s1_bc10k_ml4t_15m_s42 | 169 | 20 |
