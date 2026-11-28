---
type: Task
title: "A15: RL V7 — Drei Varianten definieren & durchtesten"
description: V7A (ATR-Regime-Gate), V7B (Break-Even/Trail), V7C (Kombination) auf Basis von v6_mid_base.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
freigabe: true
feature: /features/f13-rl-v7-varianten.md
---

# Ziel

Drei Varianten (V7A, V7B, V7C) auf Basis von v6_mid_base definieren, trainieren und gegeneinander vergleichen, um KO-Rate/MaxDD zu senken und den Testsplit zu entlasten, während OOT-Rendite hoch bleibt.

# Akzeptanzkriterien

- Schritt 0: Ticket in Wissensdatenbank angelegt (dieses Ticket) mit Varianten, Metriken, Referenz (v6_mid_base +11.93 % OOT / 3579 $ Net / -2.02 % Test; v2_ml4t +6.80 % / 2039 $), Telegram.
- Schritt 1: Varianten implementiert (Env/Train-Flags):
  - V7A (v7a_atr_regime_gate): 80x nur bei ausreichendem KO-Puffer (KO-Distanz/ATR) und keinem erratischen/überhitzten Regime; sonst 60x/30x oder kein Trade.
  - V7B (v7b_mid_breakeven_trail): Break-Even-/Trailing-Schutz Richtung Mitte (nach Teilweg, inkl. 10 $/20 $ Gebühren).
  - V7C (v7c_combined_gate_be): Kombination aus V7A + V7B.
- Schritt 2: Training + Eval auf 1Hour (ml4t, 200 $, 10 $/Order) für alle drei Varianten; Auswertung Gesamt + je Ticker (AAPL, NVDA, MSFT): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross, Schein-Verteilung. Fehler-/Regime-Notiz zu NVDA, GOOG, V.
- Schritt 3: Vergleichsreport, Push, Telegram. Bestehende Runs nicht überschreiben (neue Runs v7a_*, v7b_*, v7c_*).

# Testfälle (TDD)

- Smoke: Training einer Variante läuft durch und schreibt Artefakte.
- Regression: P0-P4-Suite (45 Tests) grün.
- Diagnose: Trade-Log-Analyse der v6_mid_base (bereits in A14).

# Kontext

Wieder aufgenommene Anweisung der Projektleitung (A15). Basis: v6_mid_base. Bestehende Runs (v2_* bis v6_*, ko*, *_1h_15m) nicht überschreiben. Telegram via `tools/telegram_send.py`. Basis-Code: `rl_trader/env.py`, `train_rl.py`, `eval_rl.py`, `mid_targets.py`.

# Betroffene Dateien

- `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`
- `rl_trader/runs/v7a_atr_regime_gate`, `v7b_mid_breakeven_trail`, `v7c_combined_gate_be` (neu)
- `rl_trader/reports/v7_variants_1h.md` (neu)
- `wissen/features/f13-rl-v7-varianten.md`, `wissen/aufgaben/a15-rl-v7-varianten.md`

# Plan (planner, 2026-11-28)

Granulare TDD-Planung (siehe Subagent-Ergebnis). Pakete A15.001–A15.009:

- **A15.001** V7A: Hebel-/Regime-Gate im Env (TDD) — `lev_gate`, `gate_min_ko_atr`, `gate_max_atr_pct`, `gate_max_dist_atr`, Fallback-Kaskade 60x→30x→kein Trade; 10 Tests T7A.1–T7A.10. Exklusiv `env.py`.
- **A15.002** V7B: Break-Even/Trailing im Env (TDD) — `be_trail`, `be_trigger_progress`, `be_fee_cover_usd`, `trail_atr`; reine Funktion `be_stop_price`; 14 Tests T7B.1–T7B.14. Exklusiv `env.py` (seriell zu .001).
- **A15.003** Schwellen-Kalibrierung aus v6_mid_base-Trade-Logs (read-only) — datengetriebene Schwellen für Gate.
- **A15.004** Train-Flags + Varianten-Presets (`--variant v7a/v7b/v7c`) — `train_rl.py`, 6 Tests T71–T76.
- **A15.005** Eval: Flags, Metriken, CSV/Report-Erweiterung — `eval_rl.py`, 7 Tests T81–T87.
- **A15.006** Training der drei Varianten (Runs v7a_*, v7b_*, v7c_*) — 100 Iter je, sequenziell.
- **A15.007** Evaluierung + Vergleichsreport `rl_trader/reports/v7_variants_1h.md`.
- **A15.008** Doku (README, Feature, Aufgabe, Entscheidungslog).
- **A15.009** Push + Telegram.

Wellen: W1 = A15.001→A15.002 ∥ A15.003; W2 = A15.004 ∥ A15.005; W3 = A15.006; W4 = A15.007 ∥ A15.008; W5 = A15.009.

Design-Entscheidungen D1–D11 (Defaults im Plan): Gate wirkt im Env (D1), nur für ≥80x (D2), Kriterien ko_dist_atr/atr_percentile/|dist80| (D3), Fallback-Kaskade 60→30→kein Trade (D4), BE-Stop = fees+cover (20$/10$) (D5), Arming ab mid_progress≥0.5, monotoner Trail (D6), KO-Vorrang (D7), keine Obs-Änderung (D8), kein Reward-Shaping (D9), neue Metriken (D10), BE-Spalte nur wenn be_stop_count>0 (D11).

Risiken: Schwellen zu streng → Ertrag bricht ein; BE zu früh → Fee-Frass; Intrabar-Ambiguität; obs_dim-Bruch; gemeinsame Datei env.py → seriell; Runs überschreiben → Guard.

# Ergebnisse

**Gesamtergebnis (A15 abgeschlossen):** P0-P4: 84 Tests grün. P5: drei Varianten trainiert+evaluiert. V7b (BE/Trail) beste V7-Variante: Test **+0.49 %** / OOT **+10.44 %** / Net **3131 $** / MaxDD 10.58 % / KOs 43.4 %. V7a/V7c: OOT +7.67 % / 2300 $ / MaxDD 8.56 %. Keine Variante übertrifft v6_mid_base auf OOT-Netto (+11.93 % / 3579 $). Report `rl_trader/reports/v7_variants_1h.md`.

## A15.005 — Eval-Flags (abgeschlossen)
- `rl_trader/eval_rl.py`: V7-Flags aus Checkpoint-Config in Env-Kwargs; `ko_env_result`/`ko_aggregate` um `be_armed_count`, `be_stop_count`, `be_stop_rate`, `lev_gated`, `lev_blocked`, `lev_gated_rate`; CSV-Spalten (`trades_*`, `by_ticker_*`, `by_timeframe_*`); `beStop`-Spalte nur wenn `be_stop_count>0`; V7-Reportblock; `eval_metrics.json`/`eval_report.md` dokumentieren V7-Flags.
- Neue Tests `rl_trader/tests/test_eval_v7.py`: T81–T87 (7 Tests) grün.
- Gesamtsuite: **84 passed**. Legacy-Eval byte-identisch (0 geänderte Werte, 312 additive Keys).

## A15.004 — Train-Flags (abgeschlossen)
- `rl_trader/train_rl.py`: 10 neue CLI-Flags (`--variant`, `--lev-gate`, `--be-trail`, `--gate-*`, `--be-*`, `--trail-atr`), `VARIANT_PRESETS` (v7a/v7b/v7c), Sentinel-Auflösung, Env-Wiring, Log-Zeile.
- Neue Tests `rl_trader/tests/test_train_rl_v7.py`: T71–T76 (6 Tests) grün.
- Gesamtsuite: **84 passed**. Smoke-Läufe je Variante OK (Artefakte geschrieben).

## A15.002 — V7B Break-Even/Trail (abgeschlossen)
- `rl_trader/env.py`: reine Funktion `be_stop_price`, Konstruktorparameter `be_trail`, `be_trigger_progress`, `be_fee_cover_usd`, `trail_atr`; Zustände `be_active`/`be_stop`, Zähler `be_armed_count`/`be_stop_count`/`trail_updates`; Trade-Log-Felder `be_armed`/`be_stop_price`/`be_stop_hit`; Arming nach Mid-Target-Exit-Block, Stopp nach KO-Check, KO-Vorrang, Mid-Target-Vorrang.
- Neue Tests `rl_trader/tests/test_env_v7.py`: T7B.1–T7B.14 (14 Tests) grün.
- Gesamtsuite: **69 passed** (55 Alt+A15.001 + 14 neu). Legacy bit-identisch (P0-Golden). End-to-End-Smoke: `be_stop`-Exit erscheint.
- Gebührenbasis: entry_fee + partial_fees + trade_fee (Exit) + be_fee_cover_usd; Stake = remaining_stake. Trail monoton, geklemmt auf Kurs.

## A15.001 — V7A Gate (abgeschlossen)
- `rl_trader/env.py`: `lev_gate`, `gate_high_lev`, `gate_min_ko_atr`, `gate_max_atr_pct`, `gate_max_dist_atr`, `gate_fallback_certs`; Methoden `_cert_idx_for_leverage`, `_lev_gate_allows`, `_resolve_lev_gate`; Zähler `lev_gated`/`lev_blocked`; Trade-Log-Felder `requested_cert_idx`/`requested_leverage`/`lev_gated`.
- Neue Tests `rl_trader/tests/test_env_v7.py`: T7A.1–T7A.10 (10 Tests) grün.
- Gesamtsuite: **55 passed** (45 Alt + 10 neu). Legacy bit-identisch (P0-Golden `9a9856…`, 170 Trades, Equity/Net/Fees). Kausalität verifiziert.

## A15.003 — Schwellen-Kalibrierung (abgeschlossen, read-only)
- Empfohlene Defaults: `gate_min_ko_atr=1.0`, `gate_max_atr_pct=0.8`, `gate_max_dist_atr=3.0`.
- Befund: KO-Rate steigt mit `entry_mr_ratio` (≥2.67 → 67.6 % KOs auf OOT); `entry_atr_pct` kein klarer Zusammenhang.
- Schwellen als CLI-Defaults gesetzt; Downgrade-Quote moderat (30–50 %).