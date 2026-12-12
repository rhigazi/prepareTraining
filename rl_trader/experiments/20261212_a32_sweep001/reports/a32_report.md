# A32: BC-Dosierung, Stake/Hebel, Reward - Sweep-Bericht

## 1. Kopf

Status: alle in der Registry gelisteten Laeufe liegen vor.

- bedingt/übersprungen (kein Fehlen, nicht banner-auslösend):
  - a32_s4_win_ml4t_15m_s42 (bedingt/übersprungen (S4-ml4t nur falls neue Kombi))

- Nur historische Simulation, keine Live-Orders.
- Auswahl ausschliesslich ueber Validation; Test/OOT nur final fuer Gewinner.
- Keine Profitabilitätsbehauptung; negative und flache Befunde werden berichtet.

Grafik: `reports/a32_sweep.png` (PNG, 300 DPI, Panels A-G).

## 2. Methode

Referenz R0 je TF (Profil `ml4t`): `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05`.
Auswahlmetrik: `splits.val.aggregate.rl_agent.mean_return` (greedy); Tie-Breaks: niedrigerer `mean_max_drawdown`, niedrigere `ko_rate`, Registry-Reihenfolge. Flat = `trade_count == 0` (Val-Aggregat). Gewinner-Pool (W2): nur Screening S1-S4 mit Seed 42 / 60 Iterationen aus train_meta (Namensstufe und Meta); Smoke und alle _c1_-Laeufe sind ausgeschlossen. Stop-Regeln und 6-h-Grenze: s. Registry.
Rollen getrennt: Screening-Gewinner (S1-S4, Seed 42, 60 Iter.) fuer Stufen/Auswahl (§7, Panel E); Final (Test/OOT, §8/Panel G) ausschliesslich C1-Bestaetigungssieger a32_c1_win_*_s42_i100 (100 Iter., Seed 42).

Hashes aus Registry übernommen (Live-Gegenprobe P8/T23):
- `env.py` SHA-256 (Registry): `09e92f1b14197312f201a27c7d73ff22bb2e0a65121497c8755200212353894b`
- `train_rl.py` SHA-256 (Registry): `626f1d7efc38d804088090fff115184fff345e1f44627ce246291d0aff50a3a9`
- `eval_rl.py` SHA-256 (Registry): `e20ec2aafc56369e60da2895aaf48996345d81841ecdca8d5ef32b6ca57bc2c7`

Dateninventur und vollstaendige Flaglisten je Stufe: s. Registry (`sweep_registry_a32.md`).

## 3. BC-Kurve

| Run | TF | bc_samples | Val-Netto | Trades |
|---|---|---:|---:|---:|
| a32_s1_bc0_ml4t_1h_s42 | 1Hour | 0 | +0.00 % | 0 |
| a32_s1_bc10k_ml4t_1h_s42 | 1Hour | 10000 | +0.70 % | 44 |
| a32_s1_bc2k_ml4t_1h_s42 | 1Hour | 2000 | +0.77 % | 28 |
| a32_s1_bc0_ml4t_15m_s42 | 15Min | 0 | +0.00 % | 0 |
| a32_s1_bc10k_ml4t_15m_s42 | 15Min | 10000 | -0.64 % | 47 |
| a32_s1_bc2k_ml4t_15m_s42 | 15Min | 2000 | -0.38 % | 10 |

Externe A28-Anker (extern, nicht neu gelaufen):

| Run (extern) | TF | bc_samples | Val-Netto | Trades |
|---|---|---:|---:|---:|
| a28t_v8b_bc5k_ml4t_1h | 1Hour (extern) | 5000 | +0.33 % | 40 |
| a28t_v8b_ml4t_1h | 1Hour (extern) | 20000 | +2.83 % | 53 |
| a28t_v8b_bc5k_ml4t_15m | 15Min (extern) | 5000 | -0.72 % | 34 |
| a28t_v8b_ml4t_15m | 15Min (extern) | 20000 | -0.98 % | 50 |

## 4. Stake/Hebel

| Run | TF | position_size | cert_leverages | Val-Netto | Trades |
|---|---|---:|---|---:|---:|
| a32_s2_lev22-30_ml4t_1h_s42 | 1Hour | 200.0 | 22,30 | -0.40 % | 36 |
| a32_s2_lev30_ml4t_1h_s42 | 1Hour | 200.0 | 30 | -0.59 % | 31 |
| a32_s2_lev60-80_ml4t_1h_s42 | 1Hour | 200.0 | 60,80 | +1.80 % | 54 |
| a32_s2_stake100_ml4t_1h_s42 | 1Hour | 100.0 | 22,30,60,80 | +0.18 % | 43 |
| a32_s2_stake50_ml4t_1h_s42 | 1Hour | 50.0 | 22,30,60,80 | -0.39 % | 32 |
| a32_s2_lev22-30_ml4t_15m_s42 | 15Min | 200.0 | 22,30 | -0.48 % | 13 |
| a32_s2_lev30_ml4t_15m_s42 | 15Min | 200.0 | 30 | -0.46 % | 13 |
| a32_s2_lev60-80_ml4t_15m_s42 | 15Min | 200.0 | 60,80 | -0.91 % | 22 |
| a32_s2_stake100_ml4t_15m_s42 | 15Min | 100.0 | 22,30,60,80 | -0.03 % | 4 |
| a32_s2_stake50_ml4t_15m_s42 | 15Min | 50.0 | 22,30,60,80 | +0.00 % | 0 |

## 5. Reward

`trade_penalty`-Luecke: `--trade-penalty` ist im KO-Pfad ein stiller No-Op (nur classic-Zweig uebergibt ihn; `KOTradingEnv` ohne `trade_penalty`) - daher kein `trade_penalty`-OFAT unter `--env ko`.

hlk-Basis je TF (aus geladenen S3-Basis-Laeufen, Fallback S2; voll {22,30,60,80} -> hlk unbedingt, Teilmenge -> bedingt, unbestimmbar -> unresolved): 1Hour=22,30,60,80; 15Min=22,30,60,80.

| Run | TF | dd_penalty | ko_penalty | ko_event_penalty | high_lev_ko_penalty | Val-Netto |
|---|---|---|---|---|---|---:|
| a32_s3_dd0_ml4t_1h_s42 | 1Hour | 0.0 | 0.05 | 0.5 | 0.05 | +1.24 % |
| a32_s3_ddx2_ml4t_1h_s42 | 1Hour | 0.2 | 0.05 | 0.5 | 0.05 | +1.81 % |
| a32_s3_hlk0_ml4t_1h_s42 | 1Hour | 0.1 | 0.05 | 0.5 | 0.0 | +1.62 % |
| a32_s3_hlkx2_ml4t_1h_s42 | 1Hour | 0.1 | 0.05 | 0.5 | 0.1 | +2.12 % |
| a32_s3_ko0_ml4t_1h_s42 | 1Hour | 0.1 | 0.0 | 0.5 | 0.05 | +1.94 % |
| a32_s3_koev0_ml4t_1h_s42 | 1Hour | 0.1 | 0.05 | 0.0 | 0.05 | +1.67 % |
| a32_s3_koevx2_ml4t_1h_s42 | 1Hour | 0.1 | 0.05 | 1.0 | 0.05 | +2.66 % |
| a32_s3_kox2_ml4t_1h_s42 | 1Hour | 0.1 | 0.1 | 0.5 | 0.05 | +2.29 % |
| a32_s3_dd0_ml4t_15m_s42 | 15Min | 0.0 | 0.05 | 0.5 | 0.05 | -0.02 % |
| a32_s3_ddx2_ml4t_15m_s42 | 15Min | 0.2 | 0.05 | 0.5 | 0.05 | +0.00 % |
| a32_s3_hlk0_ml4t_15m_s42 | 15Min | 0.1 | 0.05 | 0.5 | 0.0 | -0.05 % |
| a32_s3_hlkx2_ml4t_15m_s42 | 15Min | 0.1 | 0.05 | 0.5 | 0.1 | +0.03 % |
| a32_s3_ko0_ml4t_15m_s42 | 15Min | 0.1 | 0.0 | 0.5 | 0.05 | +0.00 % |
| a32_s3_koev0_ml4t_15m_s42 | 15Min | 0.1 | 0.05 | 0.0 | 0.05 | +0.00 % |
| a32_s3_koevx2_ml4t_15m_s42 | 15Min | 0.1 | 0.05 | 1.0 | 0.05 | +0.00 % |
| a32_s3_kox2_ml4t_15m_s42 | 15Min | 0.1 | 0.1 | 0.5 | 0.05 | -0.02 % |

## 6. Profilvergleich

| Run | TF | Profil | Val-Netto | Trades |
|---|---|---|---:|---:|
| a32_s4_win_all_3_1h_s42 | 1Hour | all_3 | +1.59 % | 187 |
| a32_s4_win_baseline_1h_s42 | 1Hour | baseline | +2.40 % | 156 |
| a32_s4_win_ml4t_1h_s42 | 1Hour | ml4t | +2.83 % | 53 |
| a32_s4_win_sma_auto_1h_s42 | 1Hour | sma_auto | +0.93 % | 35 |
| a32_s4_win_all_3_15m_s42 | 15Min | all_3 | -0.65 % | 20 |
| a32_s4_win_baseline_15m_s42 | 15Min | baseline | -0.50 % | 17 |
| a32_s4_win_sma_auto_15m_s42 | 15Min | sma_auto | -0.05 % | 1 |

## 7. Bestätigung

| Run | TF | Seed | Val-Netto | Trades |
|---|---|---:|---:|---:|
| a32_c1_ref_ml4t_1h_s42_i100 | 1Hour | 42 | +2.89 % | 59 |
| a32_c1_ref_ml4t_1h_s7_i100 | 1Hour | 7 | +1.14 % | 53 |
| a32_c1_win_ml4t_1h_s42_i100 | 1Hour | 42 | +2.89 % | 59 |
| a32_c1_win_ml4t_1h_s7_i100 | 1Hour | 7 | +1.14 % | 53 |
| a32_c1_ref_ml4t_15m_s42_i100 | 15Min | 42 | -1.93 % | 50 |
| a32_c1_ref_ml4t_15m_s7_i100 | 15Min | 7 | -1.32 % | 54 |
| a32_c1_win_ml4t_15m_s42_i100 | 15Min | 42 | +0.00 % | 0 |
| a32_c1_win_ml4t_15m_s7_i100 | 15Min | 7 | -0.25 % | 11 |

## 8. Finale Test/OOT

Final ausschliesslich auf dem C1-Bestaetigungssieger je TF (a32_c1_win_*_s42_i100, 100 Iterationen, Seed 42); der Screening-Sieger zaehlt nicht als Final. test = Aggregat der Pool-Ticker, oot = Aggregat sowie Ticker AAPL und AMZN getrennt aus `by_ticker`.


| TF | Split | Ticker | Netto-Return | Trades |
|---|---|---|---:|---:|
| 1Hour | test | Aggregat (Pool-Ticker) | -0.72 % | 70 |
| 1Hour | oot | Aggregat | +22.04 % | 84 |
| 1Hour | oot | AAPL | +20.27 % | 38 |
| 1Hour | oot | AMZN | +23.81 % | 46 |
| 15Min | test | Aggregat (Pool-Ticker) | +0.00 % | 0 |
| 15Min | oot | Aggregat | +0.00 % | 0 |
| 15Min | oot | AAPL | +0.00 % | 0 |
| 15Min | oot | AMZN | +0.00 % | 0 |

Gewinner je TF (Validation, Pool S1-S4 Seed 42/60): 1Hour: a32_s4_win_ml4t_1h_s42; 15Min: a32_s3_hlkx2_ml4t_15m_s42

Final (C1-Bestaetigungssieger, 100 Iter. Seed 42): 1Hour: a32_c1_win_ml4t_1h_s42_i100; 15Min: a32_c1_win_ml4t_15m_s42_i100 [**Flat**, trade_count=0]

## 9. Fee/Gross + Exit

| Run | TF | Trades | Gross ($) | Gebuehren ($) | Fee/Gross | Exit-Summe/Trades | KO-Rate |
|---|---:|---:|---:|---:|---|---:|---:|
| a32_c1_ref_ml4t_1h_s42_i100 | 1Hour | 59 | 3015.83 | 990.00 | 0.3283 | 59/59 | 32.20 % |
| a32_c1_ref_ml4t_1h_s7_i100 | 1Hour | 53 | 1710.52 | 910.00 | 0.5320 | 53/53 | 28.30 % |
| a32_c1_win_ml4t_1h_s42_i100 | 1Hour | 59 | 3015.83 | 990.00 | 0.3283 | 59/59 | 32.20 % |
| a32_c1_win_ml4t_1h_s7_i100 | 1Hour | 53 | 1710.52 | 910.00 | 0.5320 | 53/53 | 28.30 % |
| a32_s1_bc0_ml4t_1h_s42 | 1Hour | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s1_bc10k_ml4t_1h_s42 | 1Hour | 44 | 1152.38 | 660.00 | 0.5727 | 44/44 | 50.00 % |
| a32_s1_bc2k_ml4t_1h_s42 | 1Hour | 28 | 961.14 | 420.00 | 0.4370 | 28/28 | 50.00 % |
| a32_s2_lev22-30_ml4t_1h_s42 | 1Hour | 36 | 397.28 | 680.00 | 1.7116 | 36/36 | 11.11 % |
| a32_s2_lev30_ml4t_1h_s42 | 1Hour | 31 | 155.76 | 570.00 | 3.6595 | 31/31 | 16.13 % |
| a32_s2_lev60-80_ml4t_1h_s42 | 1Hour | 54 | 2179.44 | 920.00 | 0.4221 | 54/54 | 29.63 % |
| a32_s2_stake100_ml4t_1h_s42 | 1Hour | 43 | 838.84 | 710.00 | 0.8464 | 43/43 | 34.88 % |
| a32_s2_stake50_ml4t_1h_s42 | 1Hour | 32 | 240.00 | 510.00 | 2.1250 | 32/32 | 40.62 % |
| a32_s3_dd0_ml4t_1h_s42 | 1Hour | 58 | 1845.27 | 980.00 | 0.5311 | 58/58 | 31.03 % |
| a32_s3_ddx2_ml4t_1h_s42 | 1Hour | 47 | 2076.24 | 810.00 | 0.3901 | 47/47 | 27.66 % |
| a32_s3_hlk0_ml4t_1h_s42 | 1Hour | 56 | 2097.29 | 960.00 | 0.4577 | 56/56 | 28.57 % |
| a32_s3_hlkx2_ml4t_1h_s42 | 1Hour | 52 | 2370.99 | 890.00 | 0.3754 | 52/52 | 28.85 % |
| a32_s3_ko0_ml4t_1h_s42 | 1Hour | 54 | 2280.07 | 920.00 | 0.4035 | 54/54 | 29.63 % |
| a32_s3_koev0_ml4t_1h_s42 | 1Hour | 56 | 2109.37 | 940.00 | 0.4456 | 56/56 | 32.14 % |
| a32_s3_koevx2_ml4t_1h_s42 | 1Hour | 48 | 2684.52 | 820.00 | 0.3055 | 48/48 | 29.17 % |
| a32_s3_kox2_ml4t_1h_s42 | 1Hour | 51 | 2473.34 | 870.00 | 0.3518 | 51/51 | 29.41 % |
| a32_s4_win_all_3_1h_s42 | 1Hour | 187 | 4433.90 | 3320.00 | 0.7488 | 187/187 | 22.46 % |
| a32_s4_win_baseline_1h_s42 | 1Hour | 156 | 4477.23 | 2800.00 | 0.6254 | 156/156 | 20.51 % |
| a32_s4_win_ml4t_1h_s42 | 1Hour | 53 | 2892.55 | 910.00 | 0.3146 | 53/53 | 28.30 % |
| a32_s4_win_sma_auto_1h_s42 | 1Hour | 35 | 1252.47 | 600.00 | 0.4791 | 35/35 | 28.57 % |
| a32_smokeP2_ml4t_1h | 1Hour | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_c1_ref_ml4t_15m_s42_i100 | 15Min | 50 | -481.82 | 870.00 | 1.8056 | 50/50 | 26.00 % |
| a32_c1_ref_ml4t_15m_s7_i100 | 15Min | 54 | 43.15 | 970.00 | 22.4810 | 54/54 | 20.37 % |
| a32_c1_win_ml4t_15m_s42_i100 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_c1_win_ml4t_15m_s7_i100 | 15Min | 11 | 14.46 | 190.00 | 13.1423 | 11/11 | 27.27 % |
| a32_s1_bc0_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s1_bc10k_ml4t_15m_s42 | 15Min | 47 | 363.62 | 810.00 | 2.2276 | 47/47 | 27.66 % |
| a32_s1_bc2k_ml4t_15m_s42 | 15Min | 10 | -122.61 | 140.00 | 1.1418 | 10/10 | 60.00 % |
| a32_s2_lev22-30_ml4t_15m_s42 | 15Min | 13 | -103.17 | 230.00 | 2.2293 | 13/13 | 23.08 % |
| a32_s2_lev30_ml4t_15m_s42 | 15Min | 13 | -91.60 | 230.00 | 2.5109 | 13/13 | 23.08 % |
| a32_s2_lev60-80_ml4t_15m_s42 | 15Min | 22 | -297.83 | 340.00 | 1.1416 | 22/22 | 45.45 % |
| a32_s2_stake100_ml4t_15m_s42 | 15Min | 4 | 50.79 | 70.00 | 1.3781 | 4/4 | 25.00 % |
| a32_s2_stake50_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s3_dd0_ml4t_15m_s42 | 15Min | 2 | 17.85 | 30.00 | 1.6807 | 2/2 | 50.00 % |
| a32_s3_ddx2_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s3_hlk0_ml4t_15m_s42 | 15Min | 1 | -25.00 | 10.00 | 0.4000 | 1/1 | 100.00 % |
| a32_s3_hlkx2_ml4t_15m_s42 | 15Min | 1 | 42.85 | 20.00 | 0.4667 | 1/1 | 0.00 % |
| a32_s3_ko0_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s3_koev0_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s3_koevx2_ml4t_15m_s42 | 15Min | 0 | 0.00 | 0.00 | n/a | 0/0 | 0.00 % |
| a32_s3_kox2_ml4t_15m_s42 | 15Min | 2 | 17.85 | 30.00 | 1.6807 | 2/2 | 50.00 % |
| a32_s4_win_all_3_15m_s42 | 15Min | 20 | -63.42 | 390.00 | 6.1491 | 20/20 | 5.00 % |
| a32_s4_win_baseline_15m_s42 | 15Min | 17 | -7.39 | 340.00 | 46.0352 | 17/17 | 0.00 % |
| a32_s4_win_sma_auto_15m_s42 | 15Min | 1 | -25.00 | 10.00 | 0.4000 | 1/1 | 100.00 % |

Cert-Aggregation nach Hebelwert (Val, ueber alle geladenen Laeufe):

| Hebel | Trades | Wins | KOs | Gebuehren ($) |
|---:|---:|---:|---:|---:|
| 22 | 0 | 0 | 0 | 0.00 |
| 30 | 93 | 45 | 15 | 1710.00 |
| 60 | 0 | 0 | 0 | 0.00 |
| 80 | 1520 | 689 | 434 | 26060.00 |

## 10. Grenzen

- Keine Profitabilitätsbehauptung: Negative und flache (Flat-)Befunde bleiben sichtbar und werden nicht geglaettet.
- `trade_penalty`-Luecke: kein OFAT unter `--env ko` (s. Abschnitt 5).
- `high_lev_ko_penalty` wirkt nur ab Hebel >= 60; Stake-OFAT buendelt Oekonomie und Reward-Skala (`--reward-scale-usd`).
- Fehlende Artefakte sind als `missing: <run>` ausgewiesen; es werden keine Werte erfunden.
- Nur Validation wurde fuer die Auswahl im Screening verwendet; Test/OOT nur final fuer Gewinner (Abschnitt 8).
- Gewinner nur aus Screening-Pool S1-S4 (Seed 42, 60 Iterationen); Smoke und Bestaetigungsläufe sind ausgeschlossen; Flat-Gewinner werden explizit als Flat markiert.

## Anhang: Lauf-Registry

| Run | Status |
|---|---|
| a32_smokeP2_ml4t_1h | vorhanden |
| a32_s1_bc0_ml4t_1h_s42 | vorhanden |
| a32_s1_bc2k_ml4t_1h_s42 | vorhanden |
| a32_s1_bc10k_ml4t_1h_s42 | vorhanden |
| a32_s1_bc0_ml4t_15m_s42 | vorhanden |
| a32_s1_bc2k_ml4t_15m_s42 | vorhanden |
| a32_s1_bc10k_ml4t_15m_s42 | vorhanden |
| a32_s2_stake50_ml4t_1h_s42 | vorhanden |
| a32_s2_stake100_ml4t_1h_s42 | vorhanden |
| a32_s2_lev22-30_ml4t_1h_s42 | vorhanden |
| a32_s2_lev60-80_ml4t_1h_s42 | vorhanden |
| a32_s2_lev30_ml4t_1h_s42 | vorhanden |
| a32_s2_stake50_ml4t_15m_s42 | vorhanden |
| a32_s2_stake100_ml4t_15m_s42 | vorhanden |
| a32_s2_lev22-30_ml4t_15m_s42 | vorhanden |
| a32_s2_lev60-80_ml4t_15m_s42 | vorhanden |
| a32_s2_lev30_ml4t_15m_s42 | vorhanden |
| a32_s3_dd0_ml4t_1h_s42 | vorhanden |
| a32_s3_ddx2_ml4t_1h_s42 | vorhanden |
| a32_s3_ko0_ml4t_1h_s42 | vorhanden |
| a32_s3_kox2_ml4t_1h_s42 | vorhanden |
| a32_s3_koev0_ml4t_1h_s42 | vorhanden |
| a32_s3_koevx2_ml4t_1h_s42 | vorhanden |
| a32_s3_hlk0_ml4t_1h_s42 | vorhanden |
| a32_s3_hlkx2_ml4t_1h_s42 | vorhanden |
| a32_s3_dd0_ml4t_15m_s42 | vorhanden |
| a32_s3_ddx2_ml4t_15m_s42 | vorhanden |
| a32_s3_ko0_ml4t_15m_s42 | vorhanden |
| a32_s3_kox2_ml4t_15m_s42 | vorhanden |
| a32_s3_koev0_ml4t_15m_s42 | vorhanden |
| a32_s3_koevx2_ml4t_15m_s42 | vorhanden |
| a32_s3_hlk0_ml4t_15m_s42 | vorhanden |
| a32_s3_hlkx2_ml4t_15m_s42 | vorhanden |
| a32_s4_win_baseline_1h_s42 | vorhanden |
| a32_s4_win_sma_auto_1h_s42 | vorhanden |
| a32_s4_win_all_3_1h_s42 | vorhanden |
| a32_s4_win_ml4t_1h_s42 | vorhanden |
| a32_s4_win_baseline_15m_s42 | vorhanden |
| a32_s4_win_sma_auto_15m_s42 | vorhanden |
| a32_s4_win_all_3_15m_s42 | vorhanden |
| a32_s4_win_ml4t_15m_s42 | bedingt/übersprungen (bedingt/übersprungen (S4-ml4t nur falls neue Kombi)) |
| a32_c1_win_ml4t_1h_s42_i100 | vorhanden |
| a32_c1_ref_ml4t_1h_s42_i100 | vorhanden |
| a32_c1_win_ml4t_1h_s7_i100 | vorhanden |
| a32_c1_ref_ml4t_1h_s7_i100 | vorhanden |
| a32_c1_win_ml4t_15m_s42_i100 | vorhanden |
| a32_c1_ref_ml4t_15m_s42_i100 | vorhanden |
| a32_c1_win_ml4t_15m_s7_i100 | vorhanden |
| a32_c1_ref_ml4t_15m_s7_i100 | vorhanden |

Panels der Grafik (feste Reihenfolge): A BC-Stufen Val-Netto je TF (extern = A28-Anker); B Stake/Hebel Val-Netto; C Reward Val-Netto; D Fee vs. Gross (fee/gross n/a bei Gross 0); E Exit-Gruende Gewinner je TF (100 % gestapelt); F Cert-Verteilung nach Hebelwert + KO-Rate; G Final Test vs. OOT AAPL/AMZN nur Gewinner.

