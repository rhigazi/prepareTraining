---
type: Feature
title: Experiment V9 — Gezielte KO-/Gebühren-Begrenzung bei NVDA, GOOG und V
description: V9 als isolierter Lauf auf Basis von v6_mid_base, der extreme Mean-Reversion-Setups und zu geringe KO-Puffer gezielt blockt sowie Übertrading/Gebühren begrenzt, ohne gute Setups breit herunterzustufen und ohne Gewinner-Upside durch frühen BE/Trail zu verlieren.
status: umgesetzt
priority: hoch
---

# Ziel

Entwicklung, Testung und Evaluierung von V9 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), um die wiederholt negativen Ergebnisse, hohen KO-Raten und Fee/Gross-Verhältnisse bei NVDA, GOOG und V zu senken und den Upside-Verlust von Gewinnern zu vermeiden, ohne den OOT-Netto-Ertrag unnötig abzuwürgen.

# Umfang

- Gezieltes Blocken extremer `entry_mr_ratio`-Setups (insb. `>= 2,67`) und zu geringer KO-Puffer (`ko_dist_atr`).
- Kein breites Herunterstufen guter 2,0–2,67-Setups und kein früher BE/Trail (Lehren aus V8A/V7C).
- Kostenbewusster Einstiegsfilter gegen Übertrading/Fee-Frass (10 $/Order, 20 $ Round-Trip auf 200 $).
- Getrennte Zählung geschlossener vs. am Ende offener Positionen.
- Pflicht-Auswertung gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) über val/test/oot.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.
- Isolation: Run `rl_trader/runs/v9_v6mid_1h`, bestehende Runs `v2_*` bis `v8c_*` unberührt.

# Abgrenzung

- V9 ist **kein** weiterer Gate-/BE-Trail-Aufguss von V8: Der Hebel wird nicht breit gedrosselt, und es gibt keinen Break-Even-/Trailing-Eingriff in laufende Gewinner.
- Der Eingriff liegt auf der Einstiegsseite (Setup-Auswahl + Kosten-/Edge-Schwelle); die Exit-Mechanik von v6_mid_base bleibt erhalten.

# Verweise

- Aufgabe: [/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md](/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md)
- User Story: [/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md](/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md)
- Vorgänger: [V8A](/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md), [V8B](/features/f17-experiment-v8b-spaeterer-be-trail.md), [V8C](/features/f18-experiment-v8c-kombinierter-lauf.md)
- Befundlage: `rl_trader/reports/v8_variants_1h.md`, `rl_trader/reports/v7_variants_1h.md`, `rl_trader/reports/v6_mid_1h.md`

# Stand & Ergebnisse (2026-12-20, A26)

**Status:** umgesetzt/evaluiert, am 2026-12-21 durch die Projektleitung abgenommen („Abgenommen“); **negatives Kalibrierergebnis** (keine Nachoptimierung, keine Threshold-Änderung, keine neuen Läufe; V9b nur vorab registrierter Fallback, nicht gestartet).

**Mechanik (Preset `v9`, `rl_trader/env.py`):** Setup-level MR-Block `entry_mr_ratio >= 2.67` gegen den maximalen Cert-Hebel (80x, kein 60x-Schlupfloch); KO-Puffer-Gate `< 1.0` ATR per Cert; Fee-Gate `entry_expected_net_usd <= 20 $` per Cert (0 = aus); Trade-Cap implementiert, im Preset aus (`0`); kein Hebel-Gate, kein BE/Trail, kein `risk_cycle`; BC respektiert den Filter; Prüfreihenfolge Cap → MR → KO → Fee. Bei `v9_filter=False` bit-identisch zum P0-Golden.

**Lauf & Daten:** `rl_trader/runs/v9_v6mid_1h/` (1Hour, ml4t/`ml4t_tol2`, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only --variant v9`, BC 20k/8 Epochen + Anchor 0.5, 100 Iterationen, Seed 42, 8 Envs, Rollout 128, Episode 256; 442.2 s); Eval `rl_trader/runs/v9_v6mid_1h/eval/` (val/test je 8 Serien, OOT AAPL-only).

**Ergebnisse (rl_agent):**
| Split (Serien) | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine/Größen | Geschl./Offen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Val (8) | −0.27 % | 1.72 % | 12 | 33.3 % | 20.9 | 5 | 41.7 % | 2 | 0 | 190.00 | −26.45 | −216.45 | 7.18 | 80x:12 / 50 %:12 | 9 / 3 |
| Test (8) | −1.89 % | 3.32 % | 21 | 14.3 % | 14.4 | 11 | 52.4 % | 3 | 0 | 310.00 | −1200.11 | −1510.11 | 0.2583 | 80x:21 / 50 %:21 | 21 / 0 |
| OOT (1, AAPL) | +5.97 % | 4.98 % | 11 | 54.5 % | 16.2 | 1 | 9.1 % | 6 | 0 | 210.00 | +806.54 | +596.54 | 0.26 | 80x:11 / 50 %:11 | 11 / 0 |

**V9-Zähler:** Val `attempts` 13 / `allowed` 12 / `blocked_total` 1 (Fee 1; 7.7 %); Test 24 / 21 / 3 (MR 2, Fee 1; **12.5 %**; Blocks bei JNJ und MSFT, NVDA/GOOG/V kein Block); OOT 11 / 11 / 0 (0 %); `ko_blocked` 0 und `cap_blocked` 0 in allen Splits.

**Ticker (Test):** GOOG +360.88 $ (3 Trades, 0 KO) positiv; AMZN −387.46 $, DIA −231.88 $, JNJ −359.68 $, JPM −330.00 $, MSFT −85.92 $, NVDA −110.00 $ (1 Trade, 1 KO), V −366.06 $ (3 Trades, 2 KOs). Ticker-Ziel (2 von 3 NVDA/GOOG/V) verfehlt — nur GOOG positiv/ohne KO; NVDA und V bleiben negativ mit KOs.

**Vergleich (Test/OOT-AAPL):** V9 Test −1.89 % / −1510.11 $ liegt nahe V8/V8C (−1.85 % / −1483 $) und V8A (−1.97 %), aber deutlich hinter V8B (−0.29 % / −234.14 $) und V7B (+0.16 % / +127 $); Test-KO-Rate 52.4 % ist die höchste der V8/V9-Reihe (V8C 22.6 %, V8B 31.6 %). OOT +5.97 % / +596.54 $ / MaxDD 4.98 % / 1 KO (9.1 %) bei 11 Trades, klar unter V8B (+21.04 % / +2104 $), V7B (+25.59 % / +2559 $) und v6_mid_base (A15 +11.93 % / 3579 $ bei 3 Tickern; AAPL-Anteil +1726 $). v6_mid_base (Test 6 Serien) und V7C (OOT 3 Ticker) sind wegen Scope-Unterschieden nur eingeschränkt vergleichbar.

**Kalibrier-/Erfolgskriterien:** ✓ `v9_attempts > 0` (24), ✓ Blockanteil Test 12.5 % in 5–35 %; ✗ Test-Trades 21 < 50, ✗ OOT-Trades 11 < 25, ✗ Test-Net −1510.11 $ vs. > −234.14 $ (und > 0), ✗ Test-KO-Rate 52.4 % vs. < 31.6 %, ✗ OOT-Net 596.54 $ < 1500 $ (OOT-KO-Rate 9.1 % ≤ 28.2 % allein reicht nicht), ✓ Test-Fee/Gross 0.2583 < 1.21 nur formal (Gross −1200.11 $ negativ), ✗ Ticker-Ziel 1/3 statt 2/3. → **negatives Ergebnis**, dokumentiert ohne Nachoptimierung; V9b (`ratio >= 2.67` UND `entry_ko_atr < 1.75`) bleibt registrierter Fallback ohne Start.

**Mechanik/Abgrenzung:** Der Agent handelt im Voll-Lauf sehr wenig (Val 12/Test 21/OOT 11 Trades) und ausschließlich 80x/50 %; max. `entry_mr_ratio` 2.33/2.57/1.83 blieb unter 2.67, KO-Puffer-Gate löste nie aus. Die Filterwirkung ist damit im Voll-Lauf kaum getestet — kein Erfolgsnachweis der Hypothese, aber auch kein sauberer Filtertest; kleine Stichproben, keine Signifikanzbehauptung, OOT nur AAPL.

**Belege/Pfade:** Report `rl_trader/reports/v9_v6mid_1h.md`; Chart `rl_trader/reports/figures/f19_v9_net_by_ticker.png`; Abschlussbericht `rl_trader/reports/abschlussbericht.md` (F19); Run `rl_trader/runs/v9_v6mid_1h/`; Eval `rl_trader/runs/v9_v6mid_1h/eval/` (`eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`); Tests `rl_trader/tests/test_env_v9.py`, `test_train_rl_v7.py`, `test_eval_v7.py`, `test_generate_experiment_charts.py`. Siehe auch Aufgabe [A26](/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md).
