# A32 S2 Stake/Hebel — Summary (P4, T15/T16)

- Hash-Gegenprobe vor S2 (nach S1): ok bytegleich. Hash-Gegenprobe nach S2 / vor S3: ok bytegleich (`env.py 09e92f1b…3894b`, `train_rl.py 626f1d7e…2a3a9`, `eval_rl.py e20ec2aa…93b8c7`, `sha256sum` nach letztem S2-Lauf).
- Basis: BC\* je TF (1Hour: 20000 externer A28-Anker; 15Min: 2000 neu). 10 neue Läufe, Eval nur `--splits val`, keine Overrides, kein Test/OOT. Alle gültig (BC-Log Soll=20000 bzw. 2000 je Lauf exakt; Val-Aggregat vorhanden).
- T15-Prüfung (alle 10 Läufe, aus `train_meta.json` + Trainings-/Eval-Log): `n_actions` Paar=10, einzeln (`lev30`)=6, voll=18; Eval-Log `certs=` == Train-`certs=` in allen Läufen; keine Eval-Overrides (Befehle in den exp-Dokus). BC-Log: `BC dataset: <Soll>` und `collecting <Soll>` je Lauf erfüllt.
- Wiederverwendung Basis (Stake 200 / volle Hebelmenge, **nicht** neu gefahren): 15Min = S1-Lauf `a32_s1_bc2k_ml4t_15m_s42` (exakt R0+BC\*, Werte aus dessen `eval_metrics.json`). 1Hour = externer A28-Anker `a28t_v8b_ml4t_1h` (bc20000, Stake 200, volle Menge; Werte nur als Registry-transkribierte Prozentwerte verfügbar, Checkpoint fehlt — s. S1-Summary; kein Ersatzlauf erfunden, da kein vorregistrierter Name für einen Basis-Wiederholungslauf existiert). In den Ranglisten als „Basis (wiederverwendet)" geführt.

## 1Hour (bc=20000)

Stake-Track (volle Hebelmenge 22,30,60,80):

| Rang | Run | Stake | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ | Fee/Gross |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Basis extern (A28-Anker) | 200 | +2.83 % | 53 | 3.86 % | 28.30 % | 2892.55 | 910.00 | 0.3146 |
| 2 | `a32_s2_stake100_ml4t_1h_s42` | 100 | +0.18 % | 43 | 2.17 % | 34.88 % | 838.8 | 710.0 | 0.8464 |
| 3 | `a32_s2_stake50_ml4t_1h_s42` | 50 | −0.39 % | 32 | 1.08 % | 40.62 % | 240.0 | 510.0 | 2.1250 |

Hebel-Track (Stake 200):

| Rang | Run | Hebel | Val % | Trades | MaxDD | KO-Rate |
|---:|---|---|---:|---:|---:|---:|
| 1 | Basis extern (A28-Anker) | 22,30,60,80 | +2.83 % | 53 | 3.86 % | 28.30 % |
| 2 | `a32_s2_lev60-80_ml4t_1h_s42` | 60,80 | +1.80 % | 54 | 4.33 % | 29.63 % |
| 3 | `a32_s2_lev22-30_ml4t_1h_s42` | 22,30 | −0.40 % | 36 | 2.46 % | 11.11 % |
| 4 | `a32_s2_lev30_ml4t_1h_s42` | 30 | −0.59 % | 31 | 2.10 % | 16.13 % |

Keine Tie-Breaks nötig (Werte verschieden; Anker gerundet, Vorsprung gross).

**Stake\* 1Hour = 200, Hebel\* 1Hour = {22,30,60,80} (volle Menge).** S3-Basis 1Hour unverändert: bc=20000, Stake 200, voll, Reward-Defaults R0.

## 15Min (bc=2000)

Stake-Track (volle Hebelmenge):

| Rang | Run | Stake | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ | Fee/Gross |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `a32_s2_stake50_ml4t_15m_s42` | 50 | 0.00 % | 0 **FLAT** | 0.00 % | 0.00 % | 0.0 | 0.0 | n/a |
| 2 | `a32_s2_stake100_ml4t_15m_s42` | 100 | −0.03 % | 4 | 0.22 % | 25.00 % | 50.8 | 70.0 | 1.3779 |
| 3 | Basis `a32_s1_bc2k_ml4t_15m_s42` (wiederverwendet) | 200 | −0.38 % | 10 | 1.23 % | 60.00 % | −122.6 | 140.0 | 1.1370 |

Hebel-Track (Stake 200):

| Rang | Run | Hebel | Val % | Trades | MaxDD | KO-Rate |
|---:|---|---|---:|---:|---:|---:|
| 1 | Basis `a32_s1_bc2k_ml4t_15m_s42` | 22,30,60,80 | −0.38 % | 10 | 1.23 % | 60.00 % |
| 2 | `a32_s2_lev30_ml4t_15m_s42` | 30 | −0.46 % | 13 | 0.90 % | 23.08 % |
| 3 | `a32_s2_lev22-30_ml4t_15m_s42` | 22,30 | −0.48 % | 13 | 1.03 % | 23.08 % |
| 4 | `a32_s2_lev60-80_ml4t_15m_s42` | 60,80 | −0.91 % | 22 | 2.39 % | 45.45 % |

Keine Tie-Breaks nötig (Werte verschieden).

**Hebel\* 15Min = {22,30,60,80} (volle Menge).**
**Stake\* 15Min = 50 nach literal vorregistrierter Metrik** (`a32_s2_stake50_ml4t_15m_s42`, FLAT mit 0.00 %).

**Caveat (zur PM-Entscheidung in P8):** Der Stake-50-Lauf 15Min ist FLAT (0 Trades). Literal nach Metrik schlägt 0.00 % die handelnden Stufen 100 (−0.03 %, 4 Trades) und 200 (−0.38 %). Anders als BC0 in S1 ist Stake50 kein vorregistriert „nur diagnostischer" Kandidat; daher wird er hier literal-metrisch gewählt und prominent als FLAT markiert. Sollte der PM handelnd-only als Auswahlregel intendiert haben, wäre Stake\* 15Min=100 — die S3-Läufe 15Min bauen dann auf anderer Basis auf (Namen bereits vergeben; Entscheidungsstelle hiermit dokumentiert). S3-Basis 15Min wie gewählt: bc=2000, Stake 50, Hebel voll, Reward-Defaults R0.

## Fee/Gross je Stake (T16, aus Val-Aggregat)

Siehe Tabellen oben (Gross/fees/fee-gross je Stake aus `eval_metrics.json`). Auffällig: Fee/Gross steigt bei kleinerem Stake stark (Fixgebühr 10 $/Order), 1Hour Stake50: 2.125, Stake100: 0.846, Stake200 (Anker): 0.315. 15Min: Stake100: 1.378 (Gross nur 50.8 $), Stake200: 1.137 (Gross negativ).

Ungültige/übersprungene Läufe: keine. Keine Kollisionen.
