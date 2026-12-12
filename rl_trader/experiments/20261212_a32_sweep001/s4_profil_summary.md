# A32 S4 Profil-Transfer — Summary (P6, T19)

- Hash-Gegenprobe vor S4 (nach S3): ok bytegleich. Hash-Gegenprobe nach S4 / vor P7: ok bytegleich (`env.py 09e92f1b…3894b`, `train_rl.py 626f1d7e…2a3a9`, `eval_rl.py e20ec2aa…93b8c7`).
- W je TF aus S3-Summary; 7 neue Läufe gefahren (1Hour 4 inkl. ml4t, 15Min 3 ohne ml4t — s. u.), Eval nur `--splits val`, keine Overrides. Alle gültig.
- T19: `profiles`-Liste in `train_meta.json` je Profil korrekt (`baseline`→[baseline], `sma_auto`→[sma_auto], `all_3`→[ml4t, baseline, sma_auto] in dieser Reihenfolge, `ml4t`→[ml4t]); Serienzahlen (Val) = 7 > 0 in allen Läufen → kein Profil-Stopp.
- ml4t-Behandlung: 1Hour-W/ml4t lag in A32 nur als externer Anker vor → als neuer A32-Lauf `a32_s4_win_ml4t_1h_s42` gefahren (vorregistrierter Name). Er reproduziert den Anker praktisch exakt (+2.8322 %, 53 Trades — exakt die Registry-transkribierten Werte +2.83 %/53; Determinismus-Beleg). 15Min-W/ml4t = exakt der S3-Lauf `a32_s3_hlkx2_ml4t_15m_s42` (keine neue Kombination) → **kein** S4-ml4t-Lauf 15Min (dokumentierter Skip gemäss „falls neue Kombination"); der Run-Name `a32_s4_win_ml4t_15m_s42` bleibt dadurch unbesetzt (Generator weist ihn als `missing` aus — ehrliches Banner, s. Abschlussbericht).

## 1Hour (W: bc20000, Stake 200, voll, R0-Rewards)

| Rang | Profil | Run | Val % | Trades | MaxDD | KO-Rate |
|---:|---|---|---:|---:|---:|---:|
| 1 | ml4t | `a32_s4_win_ml4t_1h_s42` | +2.83 % | 53 | 3.86 % | 28.30 % |
| 2 | baseline | `a32_s4_win_baseline_1h_s42` | +2.40 % | 156 | 5.44 % | 20.51 % |
| 3 | all_3 | `a32_s4_win_all_3_1h_s42` | +1.59 % | 187 | 6.08 % | 22.46 % |
| 4 | sma_auto | `a32_s4_win_sma_auto_1h_s42` | +0.93 % | 35 | 3.12 % | 28.57 % |

Keine Tie-Breaks nötig. **Profil\* 1Hour = ml4t.** Gewinner-Konfiguration W1 = ml4t/bc20000/Stake200/voll/d0.10,k0.05,koev0.5,hlk0.05 (identisch R0-Konfiguration, aber als gestuftes OFAT-Gewinnerprofil).

## 15Min (W: bc2000, Stake 50, voll, hlk0.10, übrige R0)

| Rang | Profil | Run | Val % | Trades | MaxDD | KO-Rate |
|---:|---|---|---:|---:|---:|---:|
| 1 | ml4t | `a32_s3_hlkx2_ml4t_15m_s42` (aus S3 mitgeführt) | +0.03 % | 1 | 0.03 % | 0.00 % |
| 2 | sma_auto | `a32_s4_win_sma_auto_15m_s42` | −0.05 % | 1 | 0.05 % | 100.00 % |
| 3 | baseline | `a32_s4_win_baseline_15m_s42` | −0.50 % | 17 | 0.51 % | 0.00 % |
| 4 | all_3 | `a32_s4_win_all_3_15m_s42` | −0.65 % | 20 | 0.67 % | 5.00 % |

Keine Tie-Breaks nötig. **Profil\* 15Min = ml4t.** Gewinner-Konfiguration W15 = ml4t/bc2000/Stake50/voll/d0.10,k0.05,koev0.5,hlk0.10.

Ungültige Läufe: keine. Übersprungen: `a32_s4_win_ml4t_15m_s42` (keine neue Kombination, s. o.).
