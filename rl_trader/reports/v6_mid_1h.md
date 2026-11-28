# V6: Einstieg→Gegenextrem-Mitte (1Hour, ml4t)

## 1. Definition (kausal, keine Lookahead)

Bei Einstiegssignal wird rückwärts in das Fenster der **letzten zwei SMA-Schnittpunkte** (`cross[-2]` .. `cross[-1]`) gegangen:

- **Hoch-/oberes Extremum** beim Einstieg → rückwärts das **Tief (Low)** im Fenster suchen.
- **Tief-/unteres Extremum** beim Einstieg → rückwärts das **Hoch (High)** im Fenster suchen.
- **Ziel-Mitte** = halber Abstand zwischen Einstieg und Gegenextrem.

Fensterlänge gedeckelt auf 500 Bars; bei < 2 Crosses kein Ziel (Mid-Exit inaktiv). Die Mitte ist beim Einstieg **fixiert** (wandert nicht mit dem Preis). State enthält: Abstand/Restweg zur Mitte, KO-Abstand, erwarteter Netto-PnL nach 10 $/20 $ Gebühren bei 200 $ Einsatz.

## 2. Varianten

| Variante | Flags | Wirkung |
|---|---|---|
| v6_mid_base | `--mid-mode v6 --mid-target-exit --mr-only` | Ausstieg an fixierter Mitte, kein Ratio-Zwang |
| v6_mid_ratio | + `--mid-ratio-bonus 0.25 --mid-ratio-ref 1.0 --mid-ratio-no-block` | gestaffelter Bonus statt harter 0-Trade-Blockade |
| v6_mid_sizing | + `--size-fractions 1.0,0.5,0.25 --partial-target --partial-atr …` | Hebel/Größe/Exit-Timing frei (22x/30x/60x/80x) |

Gemeinsam: 1Hour, ml4t-Signale, BC-Warmstart (20k Samples, 8 Epochen) + BC-Anker 0.5, 100 Iterationen, 8 Envs, Rollout 128, Episode 256, Seed 42. Bestehende Runs (`v2_*`, `v3_*`, `v4_*`, `v5_*`, `ko*`, `*_1h_15m`) unverändert.

## 3. Ergebnisse (Test, 6 Serien)

| Metrik | v6_mid_base | v6_mid_ratio | v6_mid_sizing |
|---|---:|---:|---:|
| Return | -2.02 % | -2.02 % | -1.28 % |
| MaxDD | 5.95 % | 5.95 % | 5.12 % |
| Trades | 66 | 66 | 66 |
| Win-Rate | 34.8 % | 34.8 % | 43.9 % |
| Ø Hold | 15.2 | 15.2 | 16.8 |
| KOs | 27 (40.9 %) | 27 (40.9 %) | 25 (37.9 %) |
| Fees $ | 1050 | 1050 | 1350 |
| Gross $ | -161 | -161 | 582 |
| Net $ | -1211 | -1211 | -768 |
| Fee/Gross | 6.51 | 6.51 | 2.32 |
| Mid-Exits | 13 (19.7 %) | 13 (19.7 %) | 15 (22.7 %) |
| Scheine | 80x:66 | 80x:66 | 80x:66 |
| Größen | 50 %:66 | 50 %:66 | 50 %:66 (25 %:0) |

## 4. Ergebnisse (OOT, 3 Serien: AAPL, NVDA, MSFT)

| Metrik | v6_mid_base | v6_mid_ratio | v6_mid_sizing |
|---|---:|---:|---:|
| Return | **+11.93 %** | **+11.93 %** | -1.07 % |
| MaxDD | 12.18 % | 12.18 % | 12.65 % |
| Trades | 183 | 183 | 195 |
| Win-Rate | 32.2 % | 32.2 % | 36.9 % |
| Ø Hold | 18.2 | 18.2 | 17.9 |
| KOs | 83 (45.4 %) | 83 (45.4 %) | 85 (43.6 %) |
| Fees $ | 2830 | 2830 | 3950 |
| Gross $ | 6409 | 6409 | 3630 |
| Net $ | **3579** | **3579** | -320 |
| Fee/Gross | 0.44 | 0.44 | 1.09 |
| Mid-Exits | 47 (25.7 %) | 47 (25.7 %) | 50 (25.6 %) |

**OOT je Ticker (Net $):**

| Ticker | v6_mid_base | v6_mid_ratio | v6_mid_sizing |
|---|---:|---:|---:|
| AAPL | +1726 | +1726 | +262 |
| NVDA | +52 | +52 | -1179 |
| MSFT | +1801 | +1801 | +596 |

## 5. Vergleich mit Vorgängern (OOT)

| Variante | Return | Net $ | MaxDD | KOs |
|---|---:|---:|---:|---:|
| v2_ml4t (Legacy, 1h) | +6.80 % | 2039 | 6.02 % | 9 |
| v5 (Regime-Filter, 1h) | +8.70 % | 2609 | 4.68 % | 7 |
| **v6_mid_base/ratio (neue Mitte)** | **+11.93 %** | **3579** | 12.18 % | 83 |

Die neue Mitte (Einstieg→Gegenextrem) hebt OOT-Return und Netto deutlich, aber bei höherem MaxDD und deutlich mehr KOs (80x-Hebel). Testsplit bleibt negativ (-2.02 %).

## 6. Fazit

- **Beste Variante:** `v6_mid_base` und `v6_mid_ratio` sind identisch (Ratio-Bonus ändert das Verhalten nicht messbar). OOT +11.93 %, Net 3579 $, aber MaxDD 12.18 % und 45.4 % KOs (80x).
- `v6_mid_sizing` schneidet schlechter ab (OOT -1.07 %, Net -320 $) — die dritte Größenstufe (25 %) wurde nicht genutzt.
- **Testsplit** bleibt negativ bei allen Varianten (-2.02 % / -1.28 %) — keine Generalisierung auf Test.
- **Empfehlung:** Die neue Mitte verbessert OOT-Rendite, aber die hohe KO-Rate (80x) und der negative Testsplit sprechen gegen einen direkten Einsatz. Nächste Schritte: KO-Management (niedrigerer Hebel oder engerer KO-Buffer), separate Regime-Analyse für den Testsplit, ggf. Multi-Timeframe (15m) zur Bestätigung.

Quelle: `rl_trader/runs/v6_mid_*/eval/eval_metrics.json`, `eval_report.md`, `eval_summary.txt`.