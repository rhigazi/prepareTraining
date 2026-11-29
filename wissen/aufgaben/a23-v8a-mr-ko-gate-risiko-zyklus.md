---
type: Task
title: 'A23: V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose (v8a_mr_ko_gate) auf Basis von v6_mid_base (1Hour)'
description: Implementieren, testen und evaluieren von Experiment V8A auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8a_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: documenter
user_story: /projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md
feature: /features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md
owner: ai
freigabe: true
aktuell: ""
---

# Ziel

Implementieren, testen und auf 1Hour (ml4t, 200 $, 10 $/Order, 100 Iterationen, Seed 42, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5) ausführen, um Knock-outs und Verluste bei NVDA, GOOG und V zu senken, ohne den OOT-Netto-Ertrag von v6_mid_base (+11.93 % / 3579 $ Net / -2.02 % Test) unnötig abzuwürgen. Statt eines breiten ATR-Downgrades wird das Gate auf `entry_mr_ratio` (Schwellenwert aus V7-Befunden u. a. bei >= 2.67 prüfen/kalibrieren) und KO-Puffer (`ko_dist_atr`) ausgerichtet, kombiniert mit zustandsbehafteter Risiko-/Zyklus-Diagnose (laufende Verlust-/KO-Serie, Abstand zum Equity-Peak bzw. Bars seit Drawdown ohne starre Halt-Blockade sowie getrennte Auswertung von KO-, Mid-Exit-, BE-Stop- und offenen/am Ende laufenden Positionen). Artefakte ausschließlich in `rl_trader/runs/v8a_v6mid_1h` schreiben; bestehende Runs (`v2_*` bis `v7c_`, `ko`, `*_1h_15m`) niemals überschreiben.

Referenz (Code): https://github.com/stefan-jansen/machine-learning-for-trading/blob/main/16_strategy_simulation/05_stateful_strategies.ipynb

# Akzeptanzkriterien

- Unit- und Integrationstests in `rl_trader/tests/` (inkl. Kausalität ohne Blick in zukünftige Bars, Zähler-Reset bei `reset()`, Overwrite-Guard mit `FileExistsError` ohne `--allow-run-overwrite` sowie Legacy-Bit-Identität bei deaktivierten Flags bzw. P0-Golden: 170 Trades, Equity 6393.77, Net -3606.23, Fees 3400.0) sind grün und `py_compile` über `env.py`, `train_rl.py` und `eval_rl.py` läuft fehlerfrei.
- Gemeinsame Dateien (`rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`) wurden seriell/konfliktfrei bearbeitet und der Run-Overwrite-Guard verhindert das Überschreiben vorhandener Runs.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte in `rl_trader/runs/v8a_v6mid_1h` (`checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log` sowie `eval/eval_metrics.json`, `eval/eval_report.md`, `by_ticker_*.csv`, `by_timeframe_*.csv`, `trades_*_rl_agent.csv`, `per_series_*.csv`) und lassen bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung sowie getrennte Zählung abgeschlossener vs. am Ende offener Positionen.
- Abschlussbericht (`rl_trader/reports/v8_variants_1h.md`) und Wissensdatenbank (`wissen/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md`, `wissen/entscheidungen/log.md`, `wissen/log.md`) enthalten erklärenden Text, ein passendes Chart/Bild mit Einheiten und Vergleichsbezug, eine Kausal-/Mechanik-Erklärung, die Regime-/Risiko-Notiz zu NVDA, GOOG und V sowie den Vergleich gegen v6_mid_base, V7A, V7B und V7C.
- Änderungen sind nach GitHub gepusht (Commit-Hash dokumentiert) und über `tools/telegram_send.py` gemeldet (falls `config.json` fehlt, im Chat dokumentieren).
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7/V8-Tests (A15–A22, Baseline grün) sind Abnahmekriterium; A23 ergänzt V8A-spezifische Tests für das gezielte MR-/KO-Gate (Wiederverwendung der V8-Logik) und die **zustandsbehaftete Risiko-/Zyklus-Diagnose** (laufende Verlust-/KO-Serie, Abstand zum Equity-Peak/Bars seit Drawdown, getrennte Auswertung geschlossener vs. am Ende offener Positionen).

## Regression (P0/P1)
- **R1:** `cd rl_trader && python -m pytest -q` grün (Baseline + A23-Tests).
- **R2:** `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- **R3:** P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `lev_gate=False, be_trail=False, risk_cycle=False` (neutrale Schwellen) bit-identisch.
- **R4:** Bestehende Runs unverändert (Checksummen vor/nach).

## Env V8A — gezieltes MR-/KO-Gate (P2) (`rl_trader/tests/test_env_v7.py`, additiv, Wiederverwendung V8)
- **A23.T1 `v8a_gate_defaults_neutral`:** `gate_max_mr_ratio=99.0`, `gate_block_mr_ratio=99.0`; `_resolve_lev_gate` wie V8; `obs_dim=60`; Zähler 0.
- **A23.T2 `v8a_mr_downgrade`:** `gate_max_mr_ratio` unterhalb des tatsächlichen `entry_mr_ratio` → `_lev_gate_allows` False, `_resolve_lev_gate` = `(2, True, False)` (80x → 60x).
- **A23.T3 `v8a_mr_block_extreme`:** `gate_block_mr_ratio` ≤ tatsächlicher `entry_mr_ratio` → `_resolve_lev_gate` = `(3, False, True)`; kein Fallback; `lev_blocked` steigt; kein Trade, leeres `trade_log`.
- **A23.T4 `v8a_mr_gate_kausal`:** Manipulation zukünftiger Bars ändert `_lev_gate_allows`/`_resolve_lev_gate`/`_entry_edge` nicht.

## Env V8A — Risiko-/Zyklus-Diagnose (P2) (`rl_trader/tests/test_env_v7.py` oder `test_risk_cycle.py`, additiv)
- **A23.T5 `risk_cycle_defaults_neutral`:** `risk_cycle=False` (Default); `consec_loss_streak=0`, `consec_ko_streak=0`, `bars_since_peak=0`, `max_loss_streak=0`, `max_ko_streak=0`; `obs_dim=60` unverändert; kein Einfluss auf Reward/Action.
- **A23.T6 `risk_cycle_tracks_loss_streak`:** Bei `risk_cycle=True`: nach einem Trade mit `net_pnl_usd <= 0` steigt `consec_loss_streak` um 1; nach einem Gewinner-Trade (`net_pnl_usd > 0`) fällt er auf 0; `max_loss_streak` = Maximum.
- **A23.T7 `risk_cycle_tracks_ko_streak`:** Bei `risk_cycle=True`: ein Knock-out erhöht `consec_ko_streak`; ein Nicht-KO-Abschluss setzt ihn auf 0; `max_ko_streak` = Maximum.
- **A23.T8 `risk_cycle_bars_since_peak`:** Bei `risk_cycle=True`: `bars_since_peak` steigt in jedem Bar, in dem das Equity unter dem laufenden Peak bleibt, und fällt auf 0 bei neuem Equity-Peak; `max_bars_since_peak` = Maximum.
- **A23.T9 `risk_cycle_drawdown_state`:** Bei `risk_cycle=True`: `current_drawdown` = `1 - equity/peak` (≥ 0), kausal aus `equity_curve`/`peak` bis zum aktuellen Bar; Manipulation zukünftiger Bars ändert den Wert am aktuellen Index nicht.
- **A23.T10 `risk_cycle_entry_snapshot`:** Bei `risk_cycle=True`: Eintrag im `trade_log` trägt `loss_streak_before`, `ko_streak_before`, `bars_since_peak_at_entry`, `drawdown_at_entry` (Typen: int/int/int/float) mit den Werten vor dem Einstieg; bei `risk_cycle=False` fehlen die Felder bzw. sind 0.
- **A23.T11 `risk_cycle_reset_clears`:** `reset()` leert alle Risiko-Zähler (`consec_loss_streak`, `consec_ko_streak`, `bars_since_peak`, `max_loss_streak`, `max_ko_streak`, `max_bars_since_peak`, `current_drawdown`) und die Entry-Snapshot-Felder; Zähler aus V7/V8 bleiben ebenfalls 0.
- **A23.T12 `risk_cycle_causal`:** Manipulation zukünftiger Bars ändert `consec_loss_streak`/`consec_ko_streak`/`bars_since_peak`/`current_drawdown` am aktuellen Index nicht.
- **A23.T13 `risk_cycle_trade_log_types`:** Bei aktivem `risk_cycle` sind die neuen Trade-Log-Felder typisiert (`bool`/`int`/`float` wie oben).
- **A23.T14 `risk_cycle_legacy_bit_identity`:** `risk_cycle=False` (Default) mit neutralen Schwellen reproduziert P0-Golden (170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `risk_cycle=True` ändert keine Trades (nur Diagnose, kein Reward-/Aktions-Eingriff).

## Env V8A — geschlossene vs. am Ende offene Positionen (P2)
- **A23.T15 `closed_vs_open_at_end_counts`:** `closed_trade_count` = Trades mit `exit_reason != "eod"`; `open_at_end_count` = Trades mit `exit_reason == "eod"`; Summe = `trade_count`; Reset setzt beide auf 0; Zähler in `info`-Dict.

## Train-Wiring (P3) (`rl_trader/tests/test_train_rl_v7.py`, additiv)
- **A23.T16 `v8a_variant_smoke`:** `--variant v8a` schreibt `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`; Config enthält `variant="v8a"`, `lev_gate=True`, `risk_cycle=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trail=False`.
- **A23.T17 `v8a_cli_flags`:** `--risk-cycle` wird aufgelöst und in Env-Kwargs übernommen; `--gate-max-mr-ratio`/`--gate-block-mr-ratio` wie V8.
- **A23.T18 `v8a_flag_override`:** Explizite Flags gewinnen gegen das Preset.

## Eval-Wiring (P4) (`rl_trader/tests/test_eval_v7.py`, additiv)
- **A23.T19 `v8a_eval_loads_risk_cycle`:** Eval übernimmt `risk_cycle` aus Checkpoint-Config (Default False); Log/Report weist V8A-/Risiko-Parameter aus.
- **A23.T20 `v8a_eval_risk_counters`:** In einem kombinierten Lauf sind `consec_loss_streak`/`max_loss_streak`/`max_ko_streak`/`max_bars_since_peak` sowie `closed_trade_count`/`open_at_end_count` in Gesamt- und je Ticker/Timeframe-Aggregat vorhanden (0 erlaubt).
- **A23.T21 `v8a_eval_open_closed_column`:** `openAtEnd`-Spalte erscheint in Exit-Diagnose bei Treffern.
- **A23.T22 `v8a_report_risk_block`:** Report enthält V8A-Risiko-/Zyklus-Block (Zähler + geschlossen/offen) bei `risk_cycle=True`.

## Ausführung (P5/P6)
- **A23.T23 `smoke_train_1iter`:** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **A23.T24 `smoke_eval`:** `eval_rl.py` auf synthetischer Serie erzeugt `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`.
- **A23.T25 `full_train_v8a`:** Train-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte unter `rl_trader/runs/v8a_v6mid_1h`; bestehende Runs unangetastet; Overwrite-Guard (`FileExistsError` ohne `--allow-run-overwrite`).
- **A23.T26 `eval_v8a`:** `eval_rl.py --run-name v8a_v6mid_1h --splits val,test,oot` erzeugt vollständige Eval-Artefakte.

## Dokumentation & Abschluss (P7)
- **A23.T27 `report_kb_consistency`:** Report (neuer Abschnitt V8A) und KB stimmen mit `eval_metrics.json`/`by_ticker_*.csv` überein (±1e-2); Vergleich vs. v6_mid_base, V7A, V7B, V7C und V8 enthalten; Fehler-/Regime-Notiz zu NVDA, GOOG, V; geschlossene vs. offene Positionen ausgewiesen.
- **A23.T28 `push_telegram`:** Git-Push nach GitHub erfolgt (Commit-Hash dokumentiert); Telegram via `tools/telegram_send.py` abgesetzt oder fehlende `config.json` dokumentiert.
# Kontext

- User Story: [US-2](/projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md)
- Feature: [F16](/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md)
- Vorgänger: A13–A22 (A22 = V8, geplant, Freigabe ausstehend).
- Referenz-Code: https://github.com/stefan-jansen/machine-learning-for-trading/blob/main/16_strategy_simulation/05_stateful_strategies.ipynb
- Kalibrierungs-/Regime-Hinweis: Hohe `entry_mr_ratio`-Werte (ab `≥ 2,67` rund `67,6 %` KOs auf OOT) als starker KO-Treiber; `entry_atr_pct` allein kein klarer Zusammenhang; Regime-Linse für NVDA, GOOG und V als Risiko-Filter.

# Betroffene Dateien

- `rl_trader/env.py` — V8A-Erweiterung: Wiederverwendung des V8-MR-/KO-Gates (`gate_max_mr_ratio`, `gate_block_mr_ratio`) plus neue Risiko-/Zyklus-Diagnose: Parameter `risk_cycle` (Default False), stateful Zähler `consec_loss_streak`, `consec_ko_streak`, `bars_since_peak`, `max_loss_streak`, `max_ko_streak`, `max_bars_since_peak`, `current_drawdown`, `closed_trade_count`, `open_at_end_count`; Entry-Snapshot-Felder im Trade-Log (`loss_streak_before`, `ko_streak_before`, `bars_since_peak_at_entry`, `drawdown_at_entry`); Reset/Causal/Info-Dict; Docstring. (seriell, exklusiv; nach V8A vor V8B/V8C)
- `rl_trader/train_rl.py` — Preset `v8a` (`lev_gate=True`, `risk_cycle=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trail=False`); CLI-Flag `--risk-cycle`; Auflösung in `resolve_v7_flags` (bzw. V8A-Resolver); Wiring in `v7_env_kwargs`/`v8a_env_kwargs`; Log-Zeile; Checkpoint/Meta.
- `rl_trader/eval_rl.py` — Laden von `risk_cycle` aus Checkpoint-Config (Default False); Env-Kwargs; Risiko-/Zyklus-Zähler in `ko_env_result` und `ko_aggregate` (Gesamt/je Ticker/Timeframe); geschlossene vs. offene Positionen (`closed_trade_count`/`open_at_end_count`); V8A-Log-/Report-Block; CSV-Spalten.
- `rl_trader/tests/test_env_v7.py` — additiv A23.T1–A23.T15 (Gate-Wiederverwendung + Risiko-/Zyklus + geschlossen/offen).
- `rl_trader/tests/test_train_rl_v7.py` — additiv A23.T16–A23.T18 (V8A-Wiring).
- `rl_trader/tests/test_eval_v7.py` — additiv A23.T19–A23.T22 (V8A-Eval).
- `rl_trader/runs/v8a_v6mid_1h` (neu, Train-/Eval-Artefakte; Overwrite-Guard).
- `rl_trader/reports/v8_variants_1h.md` (Abschnitt V8A) bzw. `rl_trader/reports/v8a_v6mid_1h.md` (neu).
- `wissen/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md` (KB-Stand V8A).
- `wissen/entscheidungen/log.md`, `wissen/log.md`.
- `wissen/aufgaben/a23-v8a-mr-ko-gate-risiko-zyklus.md`.
- `tools/telegram_send.py` (nur Aufruf).
# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A23 (Experiment V8A). V8A baut auf der V8-Codebasis (MR-/KO-Gate auf `entry_mr_ratio`/`ko_dist_atr`) auf und ergänzt eine **zustandsbehaftete Risiko-/Zyklus-Diagnose** (laufende Verlust-/KO-Serie, Abstand zum Equity-Peak/Bars seit Drawdown, getrennte Auswertung geschlossener vs. am Ende offener Positionen) ohne starre Halt-Blockade. Pakete A23.001–A23.011:

- **A23.001 Baseline-Freeze / Regression (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: R1–R4; `pytest rl_trader/tests -q`, `py_compile`, P0-Golden, Checksummen.
  - AK: Suite grün, Golden-Signatur unverändert, Runs unverändert.

- **A23.002 V8A-Env: gezieltes MR-/KO-Gate (P2)** — `rl_trader/env.py` (exklusiv, seriell; Wiederverwendung V8).
  - Testfälle: A23.T1–A23.T4.
  - Inhalt: Sicherstellen, dass V8-Gate-Parameter/-Logik (`gate_max_mr_ratio`, `gate_block_mr_ratio`) in V8A unverändert greifen; keine Obs-Änderung.
  - AK: 4 Tests grün; Legacy-Bit-Identität.

- **A23.003 V8A-Env: Risiko-/Zyklus-Diagnose (P2)** — `rl_trader/env.py` (exklusiv, seriell).
  - Testfälle: A23.T5–A23.T14.
  - Inhalt: neuer Parameter `risk_cycle` (Default False); stateful Zähler `consec_loss_streak`, `consec_ko_streak`, `bars_since_peak`, `max_loss_streak`, `max_ko_streak`, `max_bars_since_peak`, `current_drawdown`; Entry-Snapshot im Trade-Log (`loss_streak_before`, `ko_streak_before`, `bars_since_peak_at_entry`, `drawdown_at_entry`); Update kausal bei jedem abgeschlossenen Trade bzw. Bar; Reset leert alles; Info-Dict; Docstring. Kein Reward-/Aktions-Eingriff (nur Diagnose).
  - AK: 10 Tests grün; Kausalität; Reset; Legacy-Bit-Identität mit `risk_cycle=False`.

- **A23.004 V8A-Env: geschlossene vs. am Ende offene Positionen (P2)** — `rl_trader/env.py`.
  - Testfälle: A23.T15.
  - Inhalt: Zähler `closed_trade_count` (exit_reason != "eod") und `open_at_end_count` (exit_reason == "eod"); Summe = trade_count; Reset; Info-Dict.
  - AK: 1 Test grün.

- **A23.005 Train-Wiring V8A (P3)** — `rl_trader/train_rl.py`.
  - Testfälle: A23.T16–A23.T18.
  - Inhalt: Preset `v8a` in `VARIANT_PRESETS` (`lev_gate=True`, `risk_cycle=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trail=False`); CLI-Flag `--risk-cycle`; Auflösung (Preset/Default/Override); Wiring in Env-Kwargs; Log-Zeile; Checkpoint/Meta enthält `risk_cycle`.
  - AK: Smoke `--variant v8a` schreibt Artefakte; Config enthält V8A-Flags/Schwellen.

- **A23.006 Eval-Wiring V8A (P4)** — `rl_trader/eval_rl.py`.
  - Testfälle: A23.T19–A23.T22.
  - Inhalt: Laden von `risk_cycle` aus Checkpoint-Config (Default False); Env-Kwargs; Risiko-/Zyklus-Zähler in `ko_env_result` und `ko_aggregate` (Gesamt/je Ticker/Timeframe); geschlossene/offene Positionen (`closed_trade_count`/`open_at_end_count`); V8A-Log-/Report-Block; CSV-Spalten (`open_at_end_count` u. a.); `openAtEnd`-Spalte bei Treffern.
  - AK: Eval läuft; Report dokumentiert V8A.

- **A23.007 Smoke Training & Eval (P5/P6)** — keine neuen Dateien.
  - Testfälle: A23.T23–A23.T24.
  - AK: 1-Iter-Training + Eval auf synthetischer Serie grün.

- **A23.008 V8A Full Training (P5)** — kritischer Pfad.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v8a_v6mid_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only --variant v8a \\
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \\
      --gate-max-mr-ratio 2.0 --gate-block-mr-ratio 2.67 \\
      --risk-cycle \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v8a_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Overwrite-Guard (A23.T25).

- **A23.009 Evaluierung (P6)**.
  - Befehl: `python eval_rl.py --run-name v8a_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v8a_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe; Risiko-/Zyklus-Zähler und geschlossen/offen in Aggregaten (A23.T26).

- **A23.010 Regime-/KO-Analyse & Report (P7)**.
  - Testfälle: A23.T27.
  - Inhalt: `analyze_regime_atr.py` auf dem V8A-Run (read-only); neuer Report-Abschnitt V8A in `rl_trader/reports/v8_variants_1h.md` (oder `v8a_v6mid_1h.md`) mit V8A-Metriken, Risiko-/Zyklus-Notiz (Verlust-/KO-Serien, Bars seit Peak, Drawdown), geschlossene vs. offene Positionen, Fehler-/Regime-Notiz NVDA/GOOG/V, Vergleich vs. v6_mid_base, V7A, V7B, V7C und V8; KB-Update `wissen/features/f16-...md`.
  - AK: Report/KB konsistent mit `eval_metrics.json` (±1e-2).

- **A23.011 Doku, Push & Telegram (P7)**.
  - Testfälle: A23.T28.
  - Inhalt: `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a23-...md` (Ergebnisse); Git-Push; Telegram via `tools/telegram_send.py` (oder fehlende `config.json` dokumentieren).
  - AK: Push erfolgt; Telegram abgesetzt/dokumentiert.

**Wellen / Reihenfolge:** W1 = A23.001 ∥ A23.002 ∥ A23.003 ∥ A23.004 (Tests seriell, falls gleiche Testdateien). W2 = A23.005 ∥ A23.006. W3 = A23.007. W4 = A23.008. W5 = A23.009. W6 = A23.010. W7 = A23.011.

**Kritischer Pfad:** A23.001 → A23.002/A23.003/A23.004 → A23.005 → A23.007 → A23.008 → A23.009 → A23.010 → A23.011.

**Design-Entscheidungen (A23):**
- D1: V8A baut auf V8-Code auf (lev_gate MR/KO); zusätzlich Risiko-/Zyklus-Diagnose. Keine Obs-Änderung, kein Reward-Shaping (Legacy-Bit-Identität gewahrt).
- D2: Neuer Env-Parameter `risk_cycle` (Default False) steuert nur die Diagnose-Zähler; Defaults neutral → V8-/V7-/P0-Verhalten bit-identisch.
- D3: Risiko-Zähler sind stateful und kausal (nur vergangene Bars/Trades); Manipulation zukünftiger Bars ändert sie nicht.
- D4: Diagnose ist nicht-blockierend (keine starre Halt-Blockade); `risk_cycle=True` ändert keine Trades, nur Zähler/Trade-Log-Felder.
- D5: V8A-Preset = `lev_gate=True, risk_cycle=True, be_trail=False` plus V8-Gate-Schwellen (`gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`). BE/Trail bleibt deaktiviert (Isolation; V8B/V8C decken BE/Trail ab).
- D6: Geschlossene vs. am Ende offene Positionen werden über `closed_trade_count`/`open_at_end_count` (exit_reason "eod") getrennt ausgewiesen.
- D7: `env.py` wird seriell bearbeitet; Tests additiv; keine Änderung an bestehenden T7A/T7B/T7C/T8-Tests.
- D8: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`, 1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42).
- D9: Neuer Run-Name `v8a_v6mid_1h` (kein Overwrite bestehender Runs).
- D10: Metriken wie A15/A18/A22 plus Risiko-/Zyklus-Zähler und geschlossen/offen.

**Risiken:** Schwellen zu streng → Ertrag bricht ein; Risiko-Zähler ohne Blockade wirken nicht auf Policy (nur Diagnose) → Nutzen hängt von Auswertung ab; Intrabar-Ambiguität; gemeinsame Datei `env.py` → seriell; Runs überschreiben → Guard; Daten-Root fehlt in dieser Umgebung → Training/Eval nur dort verfügbar; Telegram-config kann fehlen (dann Chat-Meldung).

# Ergebnisse

## 2026-11-29 — Abschluss Nachtests (documenter)

**Rolle:** documenter (Abschlussdokumentation, kein Code/Test/Run).

**Testbeleg:**
- A23.T1–A23.T22 in `rl_trader/tests/test_v8a_risk_cycle.py`: **22 passed**.
- Gesamtsuite `rl_trader/tests`: **192 passed, 0 failed**.

**Commit:** `149916e` — „A23-Nachtests: V8A-Log/Eval-Kennungen, openAtEnd-Spalte, Streak-Aggregate (192 passed, 0 failed)" (bereits gepusht).

**Behobene Befunde (4 zuvor rote Tests, durch Produktänderungen geschlossen):**
- **T16** — `train_rl.py`: V8A-Log-Zeile weist `risk_cycle`, `gate_max_mr_ratio` und `gate_block_mr_ratio` aus.
- **T19** — Eval: `eval_metrics.json`, `eval_run.log` und `eval_report.md` führen die V8A-Felder mit.
- **T20** — Aggregation der Streak-Maxima: `max_loss_streak`, `max_ko_streak` und `max_bars_since_peak` werden **je Serie maximiert statt summiert**.
- **T21** — `format_ko_exit_table`: `openAtEnd`-Spalte erscheint in der Exit-Diagnose **nur bei Treffern**.

**Befund Obs-Layout:** Der V8A-Run nutzt wegen `mid_mode=v6` **68** Observations, das Neutral-/Legacy-Layout **60**. Beide Layouts sind in den Nachtests getrennt geprüft; die Abweichung ist erwartet und kein Fehler.

**OOT-Netto-Rundung:** exakt **375.6863246157904 USD** (375,69 $). Report `rl_trader/reports/v8a_v6mid_1h.md` und `eval/eval_summary.txt` nennen einheitlich **376 $**; der Report weist die exakten OOT-Werte zusätzlich aus (Gross 895.6863 $ / Net 375.6863 $).

**Eval-Artefakte:** Der gespeicherte Run `rl_trader/runs/v8a_v6mid_1h` wurde **nicht überschrieben** (Eval-Stand weiterhin ohne die neuen V8A-Felder); eine Re-Eval-Probe nach `/tmp/opencode/v8a_verify` bestätigt die Felder korrekt. Alle bestehenden Läufe bleiben unverändert.

**Telegram:** Nicht gesendet, weil `config.json` im Projektroot fehlt; der Abschluss ist stattdessen im Chat dokumentiert (A23.T28).

**Offene Punkte:** keine.