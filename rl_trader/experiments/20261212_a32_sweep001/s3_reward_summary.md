# A32 S3 Reward-OFAT — Summary (P5, T17/T18)

- Hash-Gegenprobe vor S3 (nach S2): ok bytegleich. Hash-Gegenprobe nach S3 / vor S4: ok bytegleich (`env.py 09e92f1b…3894b`, `train_rl.py 626f1d7e…2a3a9`, `eval_rl.py e20ec2aa…93b8c7`).
- Basis je TF: BC\*/Stake\*/Hebel\* (1Hour: bc20000/Stake200/voll; 15Min: bc2000/Stake50/voll). 16 neue Läufe, Eval nur `--splits val`, keine Overrides.
- T17 OFAT-Reinheit: aus `train_meta.json` belegt — jeder S3-Lauf unterscheidet sich von seiner TF-Basis in **genau einem** Reward-Flag (dd/ko/koev/hlk je {0, 2×Ref}); übrige Basis-Config identisch. `--trade-penalty` nicht gefahren (stiller No-Op im KO-Pfad, dokumentierte Lücke).
- T18: `hlk`-Läufe nur, weil Hebel\* in beiden TF = volle Menge {22,30,60,80} (enthält ≥60) → keine Skips nötig; alle 16 Läufe gefahren, alle gültig (BC-Log exakt, Val-Aggregat vorhanden).

## 1Hour (Basiswert = externer Anker +2.83 %, Registry-transkribiert)

| Rang | Run | Geändertes Flag | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Basis (R0-Rewards, extern wiederverwendet) | — | +2.83 % | 53 | 3.86 % | 28.30 % | 2892.55 | 910 |
| 2 | `a32_s3_koevx2_ml4t_1h_s42` | ko_event=1.0 | +2.66 % | 48 | 3.90 % | 29.17 % | 2684.5 | 820 |
| 3 | `a32_s3_kox2_ml4t_1h_s42` | ko=0.10 | +2.29 % | 51 | 3.82 % | 29.41 % | 2473.3 | 870 |
| 4 | `a32_s3_hlkx2_ml4t_1h_s42` | hlk=0.10 | +2.12 % | 52 | 4.19 % | 28.85 % | 2371.0 | 890 |
| 5 | `a32_s3_ko0_ml4t_1h_s42` | ko=0 | +1.94 % | 54 | 3.98 % | 29.63 % | 2280.1 | 920 |
| 6 | `a32_s3_ddx2_ml4t_1h_s42` | dd=0.20 | +1.81 % | 47 | 4.15 % | 27.66 % | 2076.2 | 810 |
| 7 | `a32_s3_koev0_ml4t_1h_s42` | koev=0 | +1.67 % | 56 | 4.07 % | 32.14 % | 2109.4 | 940 |
| 8 | `a32_s3_hlk0_ml4t_1h_s42` | hlk=0 | +1.62 % | 56 | 4.13 % | 28.57 % | 2097.3 | 960 |
| 9 | `a32_s3_dd0_ml4t_1h_s42` | dd=0 | +1.24 % | 58 | 4.31 % | 31.03 % | 1845.3 | 980 |

Keine Tie-Breaks nötig. **Reward\* 1Hour = Basis/Refe­renz (dd 0.10, ko 0.05, koev 0.5, hlk 0.05)** — kein OFAT-Wert schlägt den Basiswert (Anker, gerundet +2.83 %; Vorsprung auf koevx2 +0.17 Prozentpunkte, rundungsrobust). Bester neuer OFAT-Wert: koevx2 (+2.66 %).

## 15Min (Basiswert = `a32_s2_stake50_ml4t_15m_s42`, FLAT 0.00 %)

| Rang | Run | Geändertes Flag | Val % | Trades | MaxDD | KO-Rate | Gross $ | Fees $ |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `a32_s3_hlkx2_ml4t_15m_s42` | hlk=0.10 | +0.03 % | 1 | 0.03 % | 0.00 % | 42.8 | 20 |
| 2 | Basis `a32_s2_stake50_ml4t_15m_s42` | — | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0.0 | 0 |
| 2 | `a32_s3_ddx2_ml4t_15m_s42` | dd=0.20 | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0.0 | 0 |
| 2 | `a32_s3_ko0_ml4t_15m_s42` | ko=0 | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0.0 | 0 |
| 2 | `a32_s3_koev0_ml4t_15m_s42` | koev=0 | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0.0 | 0 |
| 2 | `a32_s3_koevx2_ml4t_15m_s42` | koev=1.0 | 0.00 % | 0 FLAT | 0.00 % | 0.00 % | 0.0 | 0 |
| 7 | `a32_s3_dd0_ml4t_15m_s42` | dd=0 | −0.02 % | 2 | 0.09 % | 50.00 % | 17.8 | 30 |
| 7 | `a32_s3_kox2_ml4t_15m_s42` | ko=0.10 | −0.02 % | 2 | 0.09 % | 50.00 % | 17.8 | 30 |
| 9 | `a32_s3_hlk0_ml4t_15m_s42` | hlk=0 | −0.05 % | 1 | 0.06 % | 100.00 % | −25.0 | 10 |

Tie-Breaks: Für Rang 1 nicht nötig (hlkx2 einziger positiver Wert). Rang-2-Gleichstand (alle 0.0/0.0/0.0 FLAT) per Tie-Break-Kette bis Registry-Reihenfolge aufgelöst (Basis aus S2 zuerst), ohne Einfluss auf Reward\*.

**Reward\* 15Min = hlkx2 (`high_lev_ko_penalty=0.10`, übrige Rewards = R0-Referenz).**

**Caveat:** Reward\* 15Min beruht auf genau **1 Trade** (+0.0326 %) bei Stake-50-Basis (alle % -Werte dieser TF in S3 winzig/flat). Fragiler Befund; im Bestätigungs-Lauf (P7, 100 Iter., 2 Seeds) ist Seed-Robustheit gesondert auszuweisen, Flat wird nicht geglättet.

## Gewinner-Konfiguration W je TF (Übergang S4)

- **W 1Hour:** Profil `ml4t`, bc=20000, Stake 200, Hebel {22,30,60,80}, Rewards dd0.10/ko0.05/koev0.5/hlk0.05.
- **W 15Min:** Profil `ml4t`, bc=2000, Stake 50, Hebel {22,30,60,80}, Rewards dd0.10/ko0.05/koev0.5/hlk0.10.

Ungültige/übersprungene Läufe: keine (hlk-Skip entfällt, s. T18).
