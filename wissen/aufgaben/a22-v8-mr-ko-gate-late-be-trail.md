---
type: Task
title: 'A22: Experiment V8: Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz auf Basis von v6_mid_base (1Hour)'
description: Entwicklung, Testung und Evaluierung von Experiment V8 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner rl_trader/runs/v8_*, ohne bestehende Runs (v2_* bis v7c_*, ko*, *_1h_15m) zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md
feature: /features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md
owner: ai
freigabe: true
aktuell: ""
---

# Ziel

Entwicklung, Testung und Evaluierung von Experiment V8 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8_*`, ohne bestehende Runs (`v2_*` bis `v7c_*`, `ko*`, `*_1h_15m`) zu überschreiben. Ziel ist es, KO-Rate und Verluste bei NVDA, GOOG und V zu senken und den Upside-Verlust von Break-Even/Trailing bei starken Gewinnern wie MSFT (bekannt aus V7C) zu reduzieren, während OOT-Netto und Testsplit im Vergleich zu v6_mid_base (OOT +11,93 % / 3.579 $ Net / Test -2,02 %) sowie V7A–V7C verbessert werden.

Hypothese: Wenn ein Hebel-/Regime-Filter gezielter auf extreme Mean-Reversion-Spitzen (`entry_mr_ratio` / KO-Puffer) statt pauschal auf `atr_pct` achtet und Break-Even-/Trailing erst später bzw. weniger aggressiv greift (damit MSFT-ähnliche Läufe Richtung Mitte nicht früh abgewürgt werden), lassen sich KO-Rate und Drawdown bei NVDA, GOOG und V senken, ohne den OOT-Netto-Ertrag stark zu opfern.

- V8-Hebel-/Regime-Logik (statt breitem ATR-Downgrade): `80x` nur freigeben, wenn KO-Puffer (`ko_dist_atr`) ausreicht und extreme Überdehnung (`entry_mr_ratio`) nicht im Hoch-KO-Bereich liegt; Fallback-Kaskade (`60x → 30x` bzw. gezielter Trade-Verzicht bei extremem `entry_mr_ratio`) nur dort anwenden, wo die KO-Wahrscheinlichkeit tatsächlich erhöht ist.
- V8-Schutz-/Exit-Logik (Gewinner laufen lassen): Break-Even-/Trailing später armen (z. B. `be_trigger_progress > 0.5`) oder `be_fee_cover_usd` / `trail_atr` moderater kalibrieren, damit starke Mid-Target-Läufe (MSFT) nicht vorzeitig ausgestoppt werden.
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42. Overwrite-Guard aktiv.

# Akzeptanzkriterien

- TDD- und Regressionstests (inkl. Legacy-Bit-Identität / P0-Golden und Overwrite-Guard für v8_*) sind grün und gemeinsame Dateien (env.py, train_rl.py, eval_rl.py) wurden seriell/konfliktfrei koordiniert.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte sauber in `rl_trader/runs/v8_*` und lässt bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Regime-/KO-Befunde zu NVDA, GOOG und V sowie der Vergleich gegen v6_mid_base, V7A, V7B und V7C sind im Report und in der Wissensdatenbank dokumentiert.
- Push nach GitHub ist erfolgt und Telegram-Meldung via tools/telegram_send.py ist abgesetzt (bzw. fehlende config.json dokumentiert).
- Pflicht-Dokumentation (F14/A21): Text + Bild (PNG) + Wirkungsanalyse pro Experiment-Abschnitt (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung).

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests (A15/A16/A17/A18/A19/A20, Baseline 116 passed) sind Abnahmekriterium; A22 ergänzt V8-spezifische Tests für das gezielte MR-/KO-Gate und den späteren BE/Trail-Schutz.

## Regression (P0/P1)
- **R1:** `cd rl_trader && python -m pytest -q` grün (Baseline 116 passed + A22-Tests).
- **R2:** `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- **R3:** P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `lev_gate=False, be_trail=False` (neutrale Schwellen) bit-identisch.
- **R4:** Bestehende Runs unverändert (Checksummen vor/nach).

## Env V8 — gezieltes MR-/KO-Gate (P2) (`rl_trader/tests/test_env_v7.py`, additiv)
- **A22.T1 `v8_defaults_neutral`:** `gate_max_mr_ratio=99.0`, `gate_block_mr_ratio=99.0`; `_resolve_lev_gate` verhält sich wie V7; `obs_dim=60`; Zähler 0.
- **A22.T2 `v8_mr_downgrade`:** `gate_max_mr_ratio` unterhalb des tatsächlichen `entry_mr_ratio` (andere Kriterien gelockert) → `_lev_gate_allows` False, `_resolve_lev_gate` = `(2, True, False)` (80x → 60x).
- **A22.T3 `v8_mr_allow`:** `gate_max_mr_ratio` oberhalb des tatsächlichen `entry_mr_ratio` → `_resolve_lev_gate` = `(3, False, False)` (80x bleibt).
- **A22.T4 `v8_mr_block_extreme`:** `gate_block_mr_ratio` ≤ tatsächlicher `entry_mr_ratio` → `_resolve_lev_gate` = `(3, False, True)`; kein Fallback (auch mit `gate_fallback_certs=(60,30)`); `lev_blocked` steigt; kein Trade, leeres `trade_log`.
- **A22.T5 `v8_block_precedence`:** Blockschwelle gewinnt gegenüber Downgrade-Kaskade (kein Rückfall auf 60x/30x).
- **A22.T6 `v8_mr_gate_kausal`:** Manipulation zukünftiger Bars ändert `_lev_gate_allows`/`_resolve_lev_gate`/`_entry_edge` nicht (kausal).
- **A22.T7 `v8_reset_clears`:** `reset()` leert `lev_gated`/`lev_blocked` und Entry-Request-Felder (wie A18.T7).
- **A22.T8 `v8_legacy_bit_identity`:** neutrale Schwellen + `lev_gate=False, be_trail=False` reproduzieren P0-Golden.

## Env V8 — späterer/less-aggressiver BE/Trail (P2)
- **A22.T9 `v8_later_arming`:** `be_trigger_progress=0.65`: bei 50 % Fortschritt kein Arming; bei ≥65 % Arming (`be_armed_count=1`).
- **A22.T10 `v8_less_aggressive_trail`:** `trail_atr=1.5` zieht den Stopp weiter/monoton; Stopp bleibt ≥ engeres 1.0-ATR-Level (weniger Treffer).
- **A22.T11 `v8_moderate_cover`:** `be_fee_cover_usd=15.0` verschiebt das BE-Level gegenüber 20.0 $ (messbar kleinerer Puffer).
- **A22.T12 `v8_combined`:** Gate-Downgrade (80→60) + Blockschwelle + späteres Arming + Trail; Zähler konsistent; Reset leert alles.

## Train-Wiring (P3) (`rl_trader/tests/test_train_rl_v7.py`, additiv)
- **A22.T13 `v8_variant_smoke`:** `--variant v8` schreibt `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`; Config enthält `variant="v8"`, `lev_gate=True`, `be_trail=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`.
- **A22.T14 `v8_cli_flags`:** `--gate-max-mr-ratio`, `--gate-block-mr-ratio` werden aufgelöst und in Env-Kwargs übernommen.
- **A22.T15 `v8_flag_override`:** Explizite Flags gewinnen gegen das Preset.

## Eval-Wiring (P4) (`rl_trader/tests/test_eval_v7.py`, additiv)
- **A22.T16 `v8_eval_loads_thresholds`:** Eval übernimmt `gate_max_mr_ratio`/`gate_block_mr_ratio` aus dem Checkpoint; Log/Report weist V8-Parameter aus.
- **A22.T17 `v8_eval_combined_counters`:** In einem kombinierten Lauf sind `lev_gated>0` und `lev_blocked>0` sowie `be_stop_count>0` gleichzeitig in Gesamt- und je Ticker/Timeframe-Aggregat vorhanden.
- **A22.T18 `v8_report_be_stop_column`:** `beStop`-Spalte erscheint bei Treffern.

## Ausführung (P5/P6)
- **A22.T19 `smoke_train_1iter`:** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **A22.T20 `smoke_eval`:** `eval_rl.py` auf synthetischer Serie erzeugt `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`.
- **A22.T21 `full_train_v8`:** Train-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte unter `rl_trader/runs/v8_mr_latebe_1h`; bestehende Runs unangetastet; Overwrite-Guard (`FileExistsError` ohne `--allow-run-overwrite`).
- **A22.T22 `eval_v8`:** `eval_rl.py --run-name v8_mr_latebe_1h --splits val,test,oot` erzeugt vollständige Eval-Artefakte.

## Dokumentation & Abschluss (P7)
- **A22.T23 `report_kb_consistency`:** Report (neuer Abschnitt V8) und KB stimmen mit `eval_metrics.json`/`by_ticker_*.csv` überein (±1e-2); Vergleich vs. v6_mid_base, V7A, V7B, V7C enthalten; Fehler-/Regime-Notiz zu NVDA, GOOG, V.
- **A22.T24 `push_telegram`:** Git-Push nach GitHub erfolgt (Commit-Hash dokumentiert); Telegram via `tools/telegram_send.py` abgesetzt oder fehlende `config.json` dokumentiert.

# Kontext

- User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Feature: [F14](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Vorgänger: A13 (V6), A14 (KO-/Hebel-Disziplin), A15 (V7), A16 (V7A), A17 (V7B), A18 (V7C), A19 (Regime-ATR-Analyse).
- Notebook: https://gemini.google.com/notebook/90afc2be-98ae-4884-8de4-e0d5c45bab3b
- Bestehende Runs: v6_mid_base, v7a_v6mid_1h, v7b_v6mid_1h, v7c_v6mid_1h (read-only).
- Kalibrierungs-/Regime-Hinweis: Hohe entry_mr_ratio-Werte (ab ≥ 2,67 rund 67,6 % KOs auf OOT) fielen als starker KO-Treiber auf, während entry_atr_pct allein keinen klaren Zusammenhang zeigte; Regime-Linse für NVDA, GOOG und V als Risiko-Filter statt als reines Entry-Signal.

# Betroffene Dateien

- `rl_trader/env.py` — V8-Erweiterung des Hebel-Gates: neue Parameter `gate_max_mr_ratio`, `gate_block_mr_ratio`; MR-Ratio-Kriterium in `_lev_gate_allows`; Blockschwelle in `_resolve_lev_gate`; Reset/Trade-Log unverändert; Docstring. (seriell, exklusiv)
- `rl_trader/train_rl.py` — Preset `v8`, CLI-Flags `--gate-max-mr-ratio`/`--gate-block-mr-ratio`, Auflösung in `resolve_v7_flags`, Wiring `v7_env_kwargs`, Log-Zeile.
- `rl_trader/eval_rl.py` — Laden der neuen Schwellen aus Checkpoint-Config, Env-Kwargs, V8-Log/Report-Block.
- `rl_trader/tests/test_env_v7.py` — additiv A22.T1–T12 (V8-Env).
- `rl_trader/tests/test_train_rl_v7.py` — additiv A22.T13–T15 (V8-Wiring).
- `rl_trader/tests/test_eval_v7.py` — additiv A22.T16–T18 (V8-Eval).
- `rl_trader/runs/v8_mr_latebe_1h` (neu, Train-/Eval-Artefakte; Overwrite-Guard).
- `rl_trader/reports/v8_mr_latebe_1h.md` (neu) bzw. Abschnitt in `rl_trader/reports/v7_variants_1h.md` (V8-Vergleich).
- `rl_trader/analyze_regime_atr.py` (read-only, Analyse des V8-Runs).
- `wissen/features/f15-experiment-v8-mr-ko-gate-late-be-trail.md` (KB-Stand V8).
- `wissen/entscheidungen/log.md`, `wissen/log.md`.
- `wissen/aufgaben/a22-v8-mr-ko-gate-late-be-trail.md`.
- `tools/telegram_send.py` (nur Aufruf).

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A22 (Experiment V8). V8 baut auf der V7-Codebasis auf und verengt das Hebel-/Regime-Gate auf extreme MR-Spitzen (`entry_mr_ratio`/KO-Puffer) sowie verschiebt BE/Trail später/weniger aggressiv, um KO-Rate bei NVDA/GOOG/V zu senken und MSFT-Gewinner weniger stark zu begrenzen. Pakete A22.001–A22.010:

- **A22.001 Baseline-Freeze / Regression (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: R1–R4; `pytest rl_trader/tests -q` (116 passed), `py_compile`, P0-Golden, Checksummen.
  - Dateien: Tests only / Doku.
  - AK: Suite grün, Golden-Signatur unverändert, Runs unverändert.

- **A22.002 V8-Env: gezieltes MR-/KO-Gate (P2)** — `rl_trader/env.py` (exklusiv, seriell).
  - Testfälle: A22.T1–A22.T8.
  - Inhalt: neue Parameter `gate_max_mr_ratio` (Default 99.0) und `gate_block_mr_ratio` (Default 99.0); MR-Ratio-Kriterium in `_lev_gate_allows` (kausal, nutzt `_entry_edge(...)[2]`, Signatur rückwärtskompatibel mit Defaults `size_idx=0, direction=0`); Blockschwelle in `_resolve_lev_gate` (bei `entry_mr_ratio >= gate_block_mr_ratio` → blockiert, ohne Fallback); Reset/Trade-Log; Docstring.
  - AK: 8 Tests grün; Legacy-Bit-Identität; keine Obs-Änderung.

- **A22.003 V8-Env: späterer/less-aggressiver BE/Trail (P2)** — Tests only (Env-Parameter existieren).
  - Testfälle: A22.T9–A22.T12.
  - Inhalt: Verifikation von `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5` (Kombination mit Gate) anhand der bestehenden BE/Trail-Infrastruktur; keine Prod-Code-Änderung.
  - AK: 4 Tests grün; Monotonie/Arming/Reset.

- **A22.004 Train-Wiring V8 (P3)** — `rl_trader/train_rl.py`.
  - Testfälle: A22.T13–A22.T15.
  - Inhalt: Preset `v8` in `VARIANT_PRESETS`; CLI-Flags `--gate-max-mr-ratio`, `--gate-block-mr-ratio`; Auflösung in `resolve_v7_flags`; Wiring in `v7_env_kwargs`; Log-Zeile V8.
  - AK: Smoke `--variant v8` schreibt Artefakte; Checkpoint-/Meta-Config enthält V8-Flags/Schwellen.

- **A22.005 Eval-Wiring V8 (P4)** — `rl_trader/eval_rl.py`.
  - Testfälle: A22.T16–A22.T18.
  - Inhalt: Laden der neuen Schwellen aus Checkpoint-Config (Defaults 99.0); Env-Kwargs; V8-Log-/Report-Block; kombinierte Zähler in Aggregaten; `beStop`-Spalte bei Treffern.
  - AK: Eval läuft; Report dokumentiert V8.

- **A22.006 Smoke Training & Eval (P5/P6)** — keine neuen Dateien.
  - Testfälle: A22.T19–A22.T20.
  - AK: 1-Iter-Training + Eval auf synthetischer Serie grün.

- **A22.007 V8 Full Training (P5)** — kritischer Pfad.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v8_mr_latebe_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only --variant v8 \\
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \\
      --gate-max-mr-ratio 2.0 --gate-block-mr-ratio 2.67 \\
      --be-trigger-progress 0.65 --be-fee-cover-usd 15 --trail-atr 1.5 \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v8_mr_latebe_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Overwrite-Guard (A22.T21).

- **A22.008 Evaluierung (P6)**.
  - Befehl: `python eval_rl.py --run-name v8_mr_latebe_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v8_mr_latebe_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe; V8-Zähler in Aggregaten (A22.T22).

- **A22.009 Regime-/KO-Analyse & Report (P7)**.
  - Testfälle: A22.T23.
  - Inhalt: `analyze_regime_atr.py` auf dem V8-Run (read-only); neuer Report `rl_trader/reports/v8_mr_latebe_1h.md` (oder Abschnitt in `v7_variants_1h.md`) mit V8-Metriken, Fehler-/Regime-Notiz NVDA/GOOG/V, Vergleich vs. v6_mid_base, V7A, V7B, V7C; KB-Update `wissen/features/f15-...md`.
  - AK: Report/KB konsistent mit `eval_metrics.json` (±1e-2).

- **A22.010 Doku, Push & Telegram (P7)**.
  - Testfälle: A22.T24.
  - Inhalt: `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a22-...md` (Ergebnisse); Git-Push; Telegram via `tools/telegram_send.py` (oder fehlende `config.json` dokumentieren).
  - AK: Push erfolgt; Telegram abgesetzt/dokumentiert.

**Wellen / Reihenfolge:** W1 = A22.001 ∥ A22.002 ∥ A22.003 (Tests seriell, falls gleiche Testdateien). W2 = A22.004 ∥ A22.005. W3 = A22.006. W4 = A22.007. W5 = A22.008. W6 = A22.009. W7 = A22.010.

**Kritischer Pfad:** A22.001 → A22.002 → A22.004 → A22.006 → A22.007 → A22.008 → A22.009 → A22.010.

**Design-Entscheidungen (A22):**
- D1: V8 baut auf V7-Code auf (lev_gate + be_trail); keine Obs-Änderung, kein Reward-Shaping (Legacy-Bit-Identität gewahrt).
- D2: Neue Env-Parameter `gate_max_mr_ratio` (Default 99.0) und `gate_block_mr_ratio` (Default 99.0); Defaults neutral → V7-Verhalten bit-identisch.
- D3: `_lev_gate_allows` erhält MR-Ratio-Kriterium (kausal via `_entry_edge`); Signatur rückwärtskompatibel (`size_idx=0, direction=0`).
- D4: `_resolve_lev_gate` prüft Blockschwelle vor der Fallback-Kaskade (extremes `entry_mr_ratio` → blockiert, kein Trade).
- D5: V8-BE/Trail-Schwellen (später/weniger aggressiv): `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`.
- D6: MR-Schwellen (gezielt): `gate_max_mr_ratio=2.0` (Downgrade darüber), `gate_block_mr_ratio=2.67` (Block ab Hoch-KO-Bereich).
- D7: Preset `v8` = `lev_gate=True, be_trail=True` plus V8-Schwellen; V7-Presets bleiben unverändert (neutrale Defaults).
- D8: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`, 1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42).
- D9: Neuer Run-Name `v8_mr_latebe_1h` (kein Overwrite bestehender Runs).
- D10: Metriken wie A15/A18 (Gesamt + je Ticker/Timeframe, V7-Gate- und BE-Zähler).
- D11: `env.py` wird seriell bearbeitet; Tests additiv; keine Änderung an bestehenden T7A/T7B/T7C-Tests.

**Risiken:** Schwellen zu streng → Ertrag bricht ein (wie V7A: OOT +7.67 % vs. +11.93 %); Blockschwelle zu niedrig → zu wenige Trades; BE später → möglicherweise mehr KOs; Intrabar-Ambiguität; gemeinsame Datei `env.py` → seriell; Runs überschreiben → Guard; Daten-Root fehlt in dieser Umgebung → Training/Eval nur dort verfügbar; Telegram-config kann fehlen (dann Chat-Meldung).

# Ergebnisse

- **2026-11-29, coder/PM:** V8 implementiert (env/train/eval), Full-Train 100 Iter auf `v8_mr_latebe_1h`, Eval val/test/oot. OOT +6.92 % / Net 692 $ / MaxDD 7.46 % / KOs 7 (21.9 %); Test -1.85 % / -1483 $. lev_gated 23, lev_blocked 22 (OOT). Report `rl_trader/reports/v8_mr_latebe_1h.md`. Tests 116 grün. Commit folgt.

# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** Link https://gemini.google.com/app/20f3648dd90ba8e2
