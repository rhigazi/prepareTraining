# V9: Gezielte KO-/Gebühren-Begrenzung bei NVDA, GOOG und V (v9_v6mid_1h)

## 1. Ziel & Basis

**Ziel:** Auf Basis von `v6_mid_base` (1Hour, ml4t, 200 $, 10 $/Order) sollte ein isolierter Einstiegs-/Kostenfilter extreme Mean-Reversion-Setups und zu geringe KO-Puffer gezielt blocken sowie Übertrading/Gebühren begrenzen — ohne breites Hebel-Downgrade (V8A-Lehre), ohne BE/Trail in laufende Gewinner (V7C-Lehre) und ohne Gewinner-Upside zu beschneiden. Adressaten waren die wiederholt negativen Ticker NVDA, GOOG und V.

**V9-Mechanik (Preset `v9`, in `env.py` umgesetzt):**
- **MR-Block (setup-level):** Block bei `entry_mr_ratio >= 2.67` (Bezugsgröße `_v9_mr_ratio_ref` gegen den maximalen Cert-Hebel 80x, damit 60x kein Schlupfloch ist). Gute Setups im Band 2.0–2.67 bleiben unangetastet (kein Downgrade, kein V8A-Gate).
- **KO-Puffer-Gate (per Cert):** Block bei `ko_dist_atr < 1.0` ATR (Default 0.0 = aus).
- **Fee-Gate (per Cert):** Block bei `entry_expected_net_usd <= 20 $` (2 × 10 $ Round-Trip auf 200 $; 0.0 = aus).
- **Trade-Cap:** implementiert (`v9_max_trades_per_episode`), im Preset jedoch **aus (`0`)**, weil US-5 kein globales Trade-Limit fordert.
- **Kein Hebel-Gate, kein BE/Trail:** `lev_gate=False`, `be_trail=False`, `risk_cycle=False`; das Preset enthält bewusst keine `gate_*`-, `be_*`- oder `trail_atr`-Keys. Die Exit-Mechanik von `v6_mid_base` (Mid-Target, kein BE/Trail) bleibt erhalten.
- **Prüfreihenfolge:** Cap → MR → KO → Fee, genau ein Blockgrund je Versuch. BC (`bc_action`) respektiert den Filter.
- Kausalität: Filter prüfen nur den Einstiegszeitpunkt (Bars ≤ t); Zähler werden bei `reset()` zurückgesetzt. Bei `v9_filter=False` bleibt das Verhalten bit-identisch zum P0-Golden.

**Run-Parameter:**
- Profil/Timeframe: `ml4t`, `1Hour`; `--env ko`; Position 200 $, Gebühr 10 $/Order, Startkapital 10 000 $, Certs 22x/30x/60x/80x, Größen 100 %/50 %, KO-Buffer 0.005.
- Flags: `--mid-mode v6 --mid-target-exit --mr-only --variant v9` (daraus `v9_filter=True`, `v9_block_mr_ratio=2.67`, `v9_min_ko_atr=1.0`, `v9_min_expected_net_usd=20.0`, `v9_max_trades_per_episode=0`).
- Training: BC-Warmstart 20 000 Samples / 8 Epochen + BC-Anker 0.5; 100 Iterationen, Seed 42, 8 Envs, Rollout 128, Episode 256; `obs_dim=68`, `n_actions=18`; Laufzeit 442.2 s (`training_run.log`, `train_meta.json`).
- Eval: Splits `val` (8 Serien), `test` (8 Serien), `oot` (**AAPL-only**, 1 Serie, gemäß PM-Entscheidung Q2); `rl_agent` als Primärmethode, Vergleichsmethoden `blind`, `high_conf`, `flat` liegen in `eval_metrics.json`.
- Isolation: Run-Ordner `rl_trader/runs/v9_v6mid_1h/` (gitignored, Overwrite-Guard aktiv); bestehende Runs `v2_*` bis `v8c_*` blieben unberührt.

**Datenquelle & Datenlücke:** Verwendet wurde der reproduzierbare Profil-Datenbestand `ml4t_tol2` (`runs/eval_3ways/_data/ml4t_tol2` laut `env.py`-Profil `ml4t`; Trainingslog: `pools: train=8 series, val=8, test=8, oot=1`). Die früheren Vergleichs-Runs (`v6_*`, `v7*_v6mid_1h`, `v8*_...`) liegen in dieser Umgebung nicht mehr als Run-Ordner vor; ihre Vergleichszahlen stammen aus den bestehenden Reports `v6_mid_1h.md`, `v7_variants_1h.md`, `v8_variants_1h.md`, `v8a_v6mid_1h.md`, `v8_mr_latebe_1h.md`. Die Vergleichbarkeit ist wegen unterschiedlicher Scopes (Test 6 vs. 8 Serien; OOT 3 Ticker vs. AAPL-only) eingeschränkt und in Abschnitt 4 gekennzeichnet.

## 2. Ergebnisse gesamt (rl_agent)

| Metrik | Val (8 Serien) | Test (8 Serien) | OOT (1 Serie, AAPL) |
|---|---:|---:|---:|
| Return | −0.27 % | −1.89 % | +5.97 % |
| MaxDD (Mittel; schlechtester Ticker) | 1.72 % (3.11 %) | 3.32 % (4.95 %) | 4.98 % |
| Trades | 12 | 21 | 11 |
| Win-Rate | 33.3 % (4/12) | 14.3 % (3/21) | 54.5 % (6/11) |
| Ø Hold (Bars) | 20.9 | 14.4 | 16.2 |
| KOs | 5 | 11 | 1 |
| KO-Rate | 41.7 % | 52.4 % | 9.1 % |
| Mid-Exits | 2 (16.7 %) | 3 (14.3 %) | 6 (54.5 %) |
| BE-Stops | 0 | 0 | 0 |
| Fees $ | 190.00 | 310.00 | 210.00 |
| Gross $ | −26.45 | −1200.11 | +806.54 |
| Net $ | −216.45 | −1510.11 | +596.54 |
| Fee/Gross | 7.18 (bei negativem Gross nur formal) | 0.2583 (bei negativem Gross nur formal) | 0.26 |
| Schein-Verteilung | 80x: 12 (22x/30x/60x: 0) | 80x: 21 (22x/30x/60x: 0) | 80x: 11 (22x/30x/60x: 0) |
| Größenverteilung | 50 %: 12 (100 %: 0) | 50 %: 21 (100 %: 0) | 50 %: 11 (100 %: 0) |
| Geschlossen / Offen am Ende | 9 / 3 | 21 / 0 | 11 / 0 |
| Exit-Verteilung | close 2 / knockout 5 / mid_target 2 / eod 3 | close 7 / knockout 11 / mid_target 3 | close 4 / knockout 1 / mid_target 6 |
| Ø Entry-Expected-Net $ | 185.07 | 168.24 | 141.23 |
| Ø Entry-Mid-Ratio | 1.46 | 1.34 | 1.15 |
| Max Entry-Mid-Ratio | 2.33 | 2.57 | 1.83 |

**V9-Zähler (rl_agent, konsistent zu `eval_metrics.json`/`by_timeframe_*`):**

| Split | `v9_attempts` | `v9_entries_allowed` | `v9_blocked_total` | `v9_mr_blocked` | `v9_ko_blocked` | `v9_fee_blocked` | `v9_cap_blocked` | `v9_entries_taken` | Blockanteil |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | 13 | 12 | 1 | 0 | 0 | 1 | 0 | 12 | 7.7 % (1/13) |
| Test | 24 | 21 | 3 | 2 | 0 | 1 | 0 | 21 | 12.5 % (3/24) |
| OOT | 11 | 11 | 0 | 0 | 0 | 0 | 0 | 11 | 0.0 % (0/11) |

Die Test-Blocks verteilen sich auf JNJ (5 Versuche, 3 erlaubt, 2 Blocks: 1 MR + 1 Fee) und MSFT (4 Versuche, 3 erlaubt, 1 MR-Block); NVDA, GOOG und V erhielten **keinen** Block. Der Val-Block traf MSFT (1 Fee-Block). `v9_attempts = v9_entries_allowed + v9_blocked_total` gilt in allen Splits; `closed + open == trade_count` ebenfalls (Val 9+3=12, Test 21+0=21, OOT 11+0=11).

## 3. Ergebnisse je Ticker

### 3.1 Test je Ticker (8 Serien, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine | Größen | Geschl./Offen | V9-Versuche erlaubt/blocked (MR/Fee) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| AMZN | −3.87 % | 3.87 % | 3 | 0.0 % | 3.0 | 1 | 33.3 % | 0 | 0 | 50.00 | −337.46 | −387.46 | 0.15 | 80x:3 | 50 %:3 | 3 / 0 | 3 / 3 / 0 (0/0) |
| DIA | −2.32 % | 2.94 % | 2 | 0.0 % | 56.0 | 1 | 50.0 % | 0 | 0 | 30.00 | −201.88 | −231.88 | 0.15 | 80x:2 | 50 %:2 | 2 / 0 | 2 / 2 / 0 (0/0) |
| GOOG | +3.61 % | 2.02 % | 3 | 66.7 % | 11.0 | 0 | 0.0 % | 2 | 0 | 60.00 | +420.88 | +360.88 | 0.14 | 80x:3 | 50 %:3 | 3 / 0 | 3 / 3 / 0 (0/0) |
| JNJ | −3.60 % | 4.95 % | 3 | 0.0 % | 8.0 | 2 | 66.7 % | 0 | 0 | 40.00 | −319.68 | −359.68 | 0.13 | 80x:3 | 50 %:3 | 3 / 0 | 5 / 3 / 2 (1/1) |
| JPM | −3.30 % | 4.03 % | 3 | 0.0 % | 15.0 | 3 | 100.0 % | 0 | 0 | 30.00 | −300.00 | −330.00 | 0.10 | 80x:3 | 50 %:3 | 3 / 0 | 3 / 3 / 0 (0/0) |
| MSFT | −0.86 % | 3.37 % | 3 | 33.3 % | 10.3 | 1 | 33.3 % | 1 | 0 | 50.00 | −35.92 | −85.92 | 1.39 | 80x:3 | 50 %:3 | 3 / 0 | 4 / 3 / 1 (1/0) |
| NVDA | −1.10 % | 1.67 % | 1 | 0.0 % | 30.0 | 1 | 100.0 % | 0 | 0 | 10.00 | −100.00 | −110.00 | 0.10 | 80x:1 | 50 %:1 | 1 / 0 | 1 / 1 / 0 (0/0) |
| V | −3.66 % | 3.66 % | 3 | 0.0 % | 6.3 | 2 | 66.7 % | 0 | 0 | 40.00 | −326.06 | −366.06 | 0.12 | 80x:3 | 50 %:3 | 3 / 0 | 3 / 3 / 0 (0/0) |

### 3.2 Val je Ticker (8 Serien, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine | Geschl./Offen | V9-Versuche erlaubt/blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| AMZN | +2.00 % | 0.35 % | 1 | 100.0 % | 7.0 | 0 | 0.0 % | 1 | 0 | 20.00 | +219.69 | +199.69 | 0.09 | 80x:1 | 1 / 0 | 1 / 1 / 0 |
| DIA | +0.97 % | 1.30 % | 2 | 50.0 % | 45.0 | 1 | 50.0 % | 1 | 0 | 30.00 | +126.64 | +96.64 | 0.24 | 80x:2 | 2 / 0 | 2 / 2 / 0 |
| GOOG | −0.33 % | 2.48 % | 2 | 50.0 % | 8.0 | 1 | 50.0 % | 0 | 0 | 30.00 | −2.87 | −32.87 | 10.44 | 80x:2 | 1 / 1 | 2 / 2 / 0 |
| JNJ | −2.78 % | 3.11 % | 3 | 0.0 % | 13.0 | 0 | 0.0 % | 0 | 0 | 60.00 | −217.69 | −277.69 | 0.28 | 80x:3 | 2 / 1 | 3 / 3 / 0 |
| JPM | −1.10 % | 2.94 % | 1 | 0.0 % | 40.0 | 1 | 100.0 % | 0 | 0 | 10.00 | −100.00 | −110.00 | 0.10 | 80x:1 | 1 / 0 | 1 / 1 / 0 |
| MSFT | −2.20 % | 2.20 % | 2 | 0.0 % | 3.0 | 2 | 100.0 % | 0 | 0 | 20.00 | −200.00 | −220.00 | 0.10 | 80x:2 | 2 / 0 | 3 / 2 / 1 (Fee) |
| NVDA | 0.00 % | 0.00 % | 0 | 0.0 % | 0.0 | 0 | 0.0 % | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.00 | – | 0 / 0 | 0 / 0 / 0 |
| V | +1.28 % | 1.36 % | 1 | 100.0 % | 53.0 | 0 | 0.0 % | 0 | 0 | 20.00 | +147.79 | +127.79 | 0.14 | 80x:1 | 0 / 1 | 1 / 1 / 0 |

### 3.3 OOT je Ticker (AAPL, 1 Serie, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine | Größen | Geschl./Offen | V9-Versuche erlaubt/blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| AAPL | +5.97 % | 4.98 % | 11 | 54.5 % | 16.2 | 1 | 9.1 % | 6 | 0 | 210.00 | +806.54 | +596.54 | 0.26 | 80x:11 | 50 %:11 | 11 / 0 | 11 / 11 / 0 |

Alle Splits liefen ausschließlich auf `1Hour`; `by_timeframe_*` enthält je Split genau eine Zeile, die Aggregatwerte sind daher zugleich die Timeframe-Werte.

## 4. Vergleich vs. v6_mid_base, V7A, V7B, V7C, V8, V8A, V8B, V8C

Werte aus den jeweiligen Reports/`eval_metrics.json` (V7A/B/C isoliert, V8/8A/8B/8C: Test 8 Serien, OOT AAPL-only; v6_mid_base aus dem A15-Report: Test 6 Serien, OOT AAPL+NVDA+MSFT; V7C aus V8-Report: OOT 3 Ticker). Die unterschiedlichen Scopes sind mitgeführt und begrenzen die Vergleichbarkeit; OOT-Zahlen sind nur bei gleichem Ticker-Scope direkt vergleichbar.

| Variante | Test-Serien | Test Return | Test Net $ | Test KOs | OOT-Ticker | OOT Return | OOT Net $ | OOT MaxDD | OOT KOs |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| v6_mid_base (A15) | 6 | −2.02 % | −1211 | 27 (40.9 %) | AAPL, NVDA, MSFT | +11.93 % | 3579 | 12.18 % | 83 (45.4 %) |
| V7A (Gate) | 8 | −1.10 % | −878 | 23 (32.9 %) | AAPL | +13.90 % | 1390 | 6.49 % | 15 (39.5 %) |
| V7B (BE/Trail) | 8 | +0.16 % | +127 | 22 (30.1 %) | AAPL | +25.59 % | 2559 | 6.41 % | 8 (24.2 %) |
| V7C (Kombi) | 8 | −0.99 % | −596 | 9 (15.8 %) | AAPL, NVDA, MSFT | +6.03 % | 1809 | 8.32 % | 62 (42.2 %) |
| V8 (MR-Gate + late BE) | 8 | −1.85 % | −1483 | 12 (22.6 %) | AAPL | +6.92 % | 692 | 7.46 % | 7 (21.9 %) |
| V8A (V8 + Diagnose) | 8 | −1.97 % | −1577 | 17 (34.0 %) | AAPL | +3.76 % | 376 | 9.63 % | 8 (26.7 %) |
| V8B (late BE, kein Gate) | 8 | −0.29 % | −234 | 25 (31.6 %) | AAPL | +21.04 % | 2104 | 11.53 % | 11 (28.2 %) |
| V8C (Gate + late BE + Diagnose) | 8 | −1.85 % | −1483 | 12 (22.6 %) | AAPL | +6.92 % | 692 | 7.46 % | 7 (21.9 %) |
| **V9 (Einstiegs-/Kostenfilter)** | **8** | **−1.89 %** | **−1510.11** | **11 (52.4 %)** | **AAPL** | **+5.97 %** | **+596.54** | **4.98 %** | **1 (9.1 %)** |

**Einordnung:**
- **Test:** V9 liegt mit −1.89 % / −1510.11 $ nahe an V8/V8C (−1.85 % / −1483 $) und V8A (−1.97 %), aber weit hinter V8B (−0.29 % / −234 $) und V7B (+0.16 % / +127 $). Der mittlere Test-MaxDD ist mit 3.32 % (schlechtester Ticker JNJ 4.95 %) niedriger als bei V8B (5.35 %) und V8C (4.10 %), aber die KO-Rate ist mit 52.4 % die höchste der V8/V9-Reihe (V8C 22.6 %, V8B 31.6 %). Nur 21 Trades (8 Serien) — die Stichprobe ist kleiner als bei allen V8-Varianten (V8B 79) und V6 (66).
- **OOT (AAPL):** +5.97 % / +596.54 $ bei 11 Trades und nur 1 KO (9.1 %); MaxDD 4.98 %. Positiv, aber deutlich unter V8B (+21.04 % / +2104 $), V7B (+25.59 % / +2559 $), V7A (+13.90 % / +1390 $) und auch unter dem v6_mid_base-AAPL-Anteil (+1726 $ bei 3-Ticker-OOT). Der niedrige OOT-Ertrag entsteht bei sehr wenigen Trades (11 statt 32/39/33 in V8C/V8B/V7B).
- **Risiko vs. Ertrag:** V9 bremst weder Hebel noch BE/Trail (alle Trades 80x/50 %); die niedrige KO-Zahl im OOT ist daher kein Beleg für die Filterwirkung, sondern Folge der geringen Trade-Zahl des Agenten. Im Test bleibt die KO-Rate hoch (11/21 = 52.4 %), getrieben von JPM 3/3, V 2/3, JNJ 2/3 und NVDA 1/1.
- **Vergleichbarkeit:** v6_mid_base (Test 6 Serien) und V7C (OOT 3 Ticker) sind nicht 1:1 vergleichbar; V7A/B isoliert (A16/A17) haben 8 Test-Serien/AAPL-OOT. Die älteren A15-Aggregate (6 Serien / 3 OOT-Ticker) stehen in `reports/v7_variants_1h.md`.

## 5. Kausal-/Mechanik-Erklärung & Abgrenzung zu Scheingenauigkeit

**Mechanik:** V9 verändert ausschließlich die Einstiegsseite; Exits (Mid-Target, KO, EOD, Close) bleiben wie in `v6_mid_base`. Die Prüfungen sind kausal: der Setup-Ratio `_v9_mr_ratio_ref` wird aus der beim Einstieg bekannten Geometrie gegen den maximalen Cert-Hebel berechnet; KO-Puffer und Expected-Net werden per Cert aus dem Einstiegszustand geprüft (Test V9.T11: Mutation zukünftiger Bars ändert Entscheidung/Zähler nicht). Der MR-Block greift ausschließlich über `>= 2.67`; das Band 2.0–2.67 bleibt unangetastet (V9.T3), ein 60x-Cert umgeht den Block nicht (V9.T2-60x). Bei `v9_filter=False` bleibt das Verhalten bit-identisch zum P0-Golden (V9.T10).

**Warum die Filter kaum griffen:** Der trainierte Agent handelt im Voll-Lauf sehr wenig: 12 Trades in Val, 21 in Test, 11 in OOT (gegenüber 50–79 Test-Trades in V8/V8A/V8B/V8C) und ausschließlich mit 80x-Certs und 50-%-Größe. Die maximalen `entry_mr_ratio`-Werte blieben mit 2.33 (Val), 2.57 (Test) und 1.83 (OOT) unter der MR-Schwelle 2.67; es gab folglich keinen MR-Block in Val/OOT und nur 2 MR-Blocks im Test. Das KO-Puffer-Gate (< 1.0 ATR) löste nirgends aus (0 Blocks in allen Splits), das Fee-Gate (`<= 20 $`) nur 1× je in Val (MSFT) und Test (JNJ). Der Cap war mit 0 deaktiviert. Die beobachtete Wirkung ist daher überwiegend **Agenten-Handelsverhalten** (wenige Trades), nicht die V9-Filtermechanik: **kein Erfolgsnachweis für die Hypothese**, aber auch **kein sauberer Test der Filterwirkung im Voll-Lauf**, da die Filter zu selten ausgelöst wurden. Der Voll-Lauf verletzt den harten Stopp „`v9_block_*` komplett 0" nicht (Test 3 Blocks, Val 1 Block), bei OOT allein wäre er mit 0 Blocks auffällig.

**Abgrenzung Scheingenauigkeit / kleine Stichproben:**
- Sehr kleine Fallzahlen: Val 12, Test 21, OOT 11 Trades bei 8/8/1 Serien; je Test-Ticker nur 1–3 Trades (AMZN 3, DIA 2, GOOG 3, JNJ 3, JPM 3, MSFT 3, NVDA 1, V 3). Punktwerte ohne Konfidenzintervalle; einzelne Trades verschieben Return und KO-Rate stark (z. B. NVDA 1/1 KO = 100 %, JPM 3/3 = 100 %).
- Der Test ist 8 Serien, OOT nur 1 Ticker (AAPL); keine Signifikanz- oder Generalisierungsbehauptung, keine Kausalattribution der Filterwirkung. Der Vergleich zu V6/V7C ist wegen Scope-Unterschieden (6 Serien/3 Ticker) eingeschränkt.
- Fee/Gross ist bei negativem Gross nur formal interpretierbar (Test: 310 $ Fees / |−1200.11 $| Gross = 0.2583; die Gebührenlast ist real, nicht durch einen positiven Gross gedeckt).

## 6. Regime-/Risiko-Notiz (NVDA, GOOG, V; Test)

- **NVDA:** 1 Trade, 1 KO (100 %), Net **−110.00 $** (Return −1.10 %, Ø Hold 30.0, Fees 10 $, Gross −100 $), 1 Versuch/1 erlaubt/0 Blocks. Gegenüber V8B (−11.85 % / −1185.44 $, 15 Trades, 6 KOs) ist der Verlust betragsmäßig viel kleiner, aber das liegt an der drastisch geringeren Trade-Zahl (1 statt 15), nicht an einem V9-Block (der Filter hat NVDA nicht blockiert). NVDA bleibt ein Verlust- und KO-Ticker; mit n=1 ist die KO-Quote 100 % statistisch nicht belastbar.
- **GOOG:** 3 Trades, 0 KOs, Net **+360.88 $** (Return +3.61 %, Win 66.7 %, 2 Mid-Exits, Ø Hold 11.0, Fees 60 $, Gross +420.88 $), 3 Versuche/3 erlaubt/0 Blocks. Gegenüber V8B (−5.36 % / −535.87 $, 6 KOs) deutlich verbessert; da kein V9-Block vorlag, ist dies eine Folge des anderen Handelsverhaltens/der anderen Trades, kein Filterbeleg.
- **V:** 3 Trades, 2 KOs (66.7 %), Net **−366.06 $** (Return −3.66 %, Win 0 %, Ø Hold 6.3, Fees 40 $, Gross −326.06 $), 3 Versuche/3 erlaubt/0 Blocks. Gegenüber V8B (−4.64 % / −464.34 $, 4 KOs) etwas weniger Verlust, aber weiter klar negativ; V bleibt ein Verlusttreiber mit hoher KO-Quote.
- **Gesamtbild Test:** Der Testsplit wird von den Verlustträgern AMZN (−387.46 $), V (−366.06 $), JNJ (−359.68 $), JPM (−330.00 $), DIA (−231.88 $), NVDA (−110.00 $) und MSFT (−85.92 $) dominiert; einziger positiver Ticker ist GOOG (+360.88 $). **Ticker-Ziel (2 von 3: NVDA/GOOG/V)** ist damit verfehlt: nur GOOG ist positiv und ohne KO; NVDA und V bleiben negativ mit KOs. Auch die Test-KO-Rate (52.4 %) liegt über dem V8B-Ziel (< 31.6 %) und der Basis (40.9 % in A15).

## 7. Kalibrier-/Erfolgskriterien-Check (vorab definiert, Abschnitt 8 der Aufgabe)

| Kriterium | Soll | Ist V9 | Bewertung |
|---|---|---:|---|
| `v9_attempts > 0` | > 0 | 24 (Test), 13 (Val), 11 (OOT) | ✓ |
| Blockanteil Test | 5–35 % | 12.5 % (3/24) | ✓ |
| Test-Trades | ≥ 50 | 21 | ✗ |
| OOT-Trades | ≥ 25 | 11 | ✗ |
| Test-Net (Erfolgsteil A) | > −234.14 $ (und Test-KO-Rate < 31.6 %) **oder** Test-Net > 0 | −1510.11 $ | ✗ |
| Test-KO-Rate | < 31.6 % | 52.4 % (11/21) | ✗ |
| OOT-Net (Erfolgsteil B) | ≥ 1500 $ (und OOT-KO-Rate ≤ 28.2 %) | 596.54 $ (KO-Rate 9.1 % ✓, Konjunktion verfehlt) | ✗ |
| Test-Fee/Gross | < 1.21 | 0.2583 | ✓ (nur formal; Gross −1200.11 $ negativ) |
| Ticker-Ziel | 2 von 3 (NVDA/GOOG/V) | 1 von 3 (nur GOOG positiv/0 KO) | ✗ |

**Befund:** Die Kalibrier-/Erfolgskriterien wurden **überwiegend verfehlt** → **negatives Ergebnis** gemäß Aufgabe. Keine Nachoptimierung, keine Threshold-Änderung, keine neuen Läufe. **V9b** (Konjunktion `entry_mr_ratio >= 2.67` **und** `entry_ko_atr < 1.75`) bleibt ausschließlich die vorab registrierte Fallback-Variante (PM-Entscheidung Q1) und wurde **nicht gestartet**; ein Start bedarf einer ausdrücklichen Freigabe der Projektleitung als eigene Aufgabe. Auch die Fee-Variante 100 $ (Q3) wurde nicht gefahren.

## 8. Bild & Bild-Erklärung (F14/A21)

![F19 V9 – Netto je Ticker (Test)](figures/f19_v9_net_by_ticker.png)

*Abbildung: Netto-PnL je Ticker im Testsplit (rl_agent, 8 Serien, 21 Trades, Summe −1510.11 $). x-Achse: Ticker (kategorial); y-Achse: Netto-PnL in US-Dollar nach 10 $/Order Gebühren; Balkenwerte aus `runs/v9_v6mid_1h/eval/by_ticker_test.csv`/`eval_metrics.json`. Vergleichsbezug: Test-Netto V9 −1510.11 $ vs. V8B −234.14 $ / V8C −1483.45 $ (gleiche 8 Test-Serien). Run: v9_v6mid_1h; Split: Test; Skript: generate_experiment_charts.py; Datum: 2026-12-20.*

**Bild-Erklärung:** Das Diagramm zeigt die Streuung des Netto-Ergebnisses über die acht Test-Ticker. Der Testsummensaldo von **−1510.11 $** entsteht aus sieben negativen Tickern — AMZN **−387.46 $**, V **−366.06 $**, JNJ **−359.68 $**, JPM **−330.00 $**, DIA **−231.88 $**, NVDA **−110.00 $**, MSFT **−85.92 $** — und nur einem positiven Ticker GOOG **+360.88 $**. **Mechanismus:** V9 blockt nur am Einstieg (MR-Ratio, KO-Puffer, Expected-Net); der Agent handelt im Test aber nur 21 Trades, ausschließlich 80x/50 %, sodass nur 3 Blocks ausgelöst werden (2 MR, 1 Fee) und NVDA/GOOG/V gar nicht blockiert werden; die Streuung spiegelt daher überwiegend die wenigen Einzeltrades und die hohe KO-Quote von 11/21 (52.4 %). **Grenze:** Sehr kleine Stichprobe (Test 21 Trades/8 Serien, Val 12, OOT 11/1 Ticker AAPL), Balken sind Punktwerte ohne Konfidenzintervall; keine Signifikanz- oder Kausalitätsaussage, kein Handelssignal. Die Filterwirkung ist im Voll-Lauf kaum getestet.

## 9. Ehrlicher Befund & Fazit

- **V9 – Test:** **−1.89 % / −1510.11 $** bei 21 Trades, Win-Rate 14.3 %, 11 KOs (52.4 %), 3 Mid-Exits, 0 BE-Stops, MaxDD 3.32 % (schlechtester Ticker JNJ 4.95 %), Fees 310 $, Gross −1200.11 $. Nur 3 Blocks (12.5 %: 2 MR, 1 Fee) bei 24 Versuchen; die Filter greifen kaum.
- **V9 – Val:** **−0.27 % / −216.45 $** bei 12 Trades, 5 KOs (41.7 %), 2 Mid-Exits, MaxDD 1.72 %; 1 Fee-Block bei 13 Versuchen (7.7 %); 3 offene Positionen am Ende.
- **V9 – OOT (AAPL):** **+5.97 % / +596.54 $** / MaxDD 4.98 % bei 11 Trades und 1 KO (9.1 %), 6 Mid-Exits, 0 Blocks. Positiv, aber nur ein Ticker und klar unter V8B (+2104 $), V7B (+2559 $) und dem v6_mid_base-AAPL-Anteil (+1726 $).
- **Kriterien:** `v9_attempts > 0` und Blockanteil 12.5 % erfüllt; Test-/OOT-Trades, Test-Net, Test-KO-Rate, OOT-Net und Ticker-Ziel (1/3) verfehlt; Fee/Gross 0.2583 nur formal unter 1.21 (negatives Gross). → **negatives Ergebnis**; keine Nachoptimierung, kein Threshold-Sweep, keine neuen Läufe; V9b bleibt registrierter Fallback ohne Start.
- **Mechanik/Lehre:** V9 ist ohne Hebel-Gate und ohne BE/Trail gebaut und respektiert die V8A/V7C-Lehren; im Voll-Lauf handelt der Agent jedoch zu wenig und ausschließlich 80x/50 %, sodass die Filter kaum getestet wurden. NVDA/GOOG/V bleiben gemischt (GOOG +360.88 $/0 KO, NVDA −110 $/1 KO, V −366.06 $/2 KOs); der Testsplit bleibt klar negativ. Für einen belastbaren Filtertest wäre ein Lauf mit mehr Einstiegsversuchen und/oder die vorab registrierte V9b-Konjunktion nötig — beides nicht Teil dieses Laufs.

Quellen: `rl_trader/runs/v9_v6mid_1h/` (`training_run.log`, `train_meta.json`, `checkpoint.pt`, `learning_curve.csv/.png`), `rl_trader/runs/v9_v6mid_1h/eval/` (`eval_metrics.json`, `eval_report.md`, `by_ticker_{val,test,oot}.csv`, `by_timeframe_{val,test,oot}.csv`, `trades_*`, `per_series_*`), `rl_trader/reports/figures/f19_v9_net_by_ticker.png`, `rl_trader/reports/abschlussbericht.md`, `rl_trader/generate_experiment_charts.py`. Vergleichsberichte: `rl_trader/reports/v6_mid_1h.md`, `v7_variants_1h.md`, `v8_variants_1h.md`, `v8a_v6mid_1h.md`, `v8_mr_latebe_1h.md`.
