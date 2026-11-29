---
type: Task
title: 'A25: V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail (v8c_combined_v8) auf Basis von v6_mid_base (1Hour)'
description: Testen und evaluieren von V8C (Kombination aus gezieltem Gate und späterem BE/Trail) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8c_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md
feature: /features/f18-experiment-v8c-kombinierter-lauf.md
owner: ai
freigabe: true
aktuell: ""
---

# Ziel

Testen und evaluieren von V8C (Kombination aus der gezielten Gate-Logik von V8A und dem späteren/moderateren BE-/Trailing-Schutz von V8B) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, 100 Iterationen, Seed 42) im getrennten Run-Ordner `rl_trader/runs/v8c_v6mid_1h`, ohne bestehende Runs (`v2_*` bis `v8b_`, `ko`, `*_1h_15m`) zu überschreiben. Geprüft wird, ob die Kombination MaxDD und KO-Raten (insbesondere bei NVDA, GOOG und V) senkt, ohne OOT-Netto und Gewinner-Trades wie in V7C zu stark auszubremsen. Präzisierung nach dem Lauf: V8C ergänzt gegenüber V8 ausschließlich die nicht blockierende `risk_cycle`-Diagnose; die Handelsmetriken sind konstruktionsbedingt identisch zu V8.

# Akzeptanzkriterien

- Kombinations- und Integrations-Tests für das Zusammenspiel beider Mechanismen, Overwrite-Guard, `py_compile`, P0-Golden sowie die gesamte Testsuite sind grün und bestehende Runs blieben unberührt.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte sauber in `rl_trader/runs/v8c_v6mid_1h`.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Abschlussbericht (`rl_trader/reports/v8_variants_1h.md`) und Wissensdatenbank enthalten Text, ein passendes Vergleichsdiagramm mit Kausal-/Mechanik-Erklärung, Fehler-/Regime-Notiz zu NVDA, GOOG und V sowie den Gesamtvergleich gegen v6_mid_base, V7A, V7B, V7C, V8A und V8B.
- Push nach GitHub (Commit-Hash dokumentiert) und Telegram-Meldung via `tools/telegram_send.py` (oder fehlende `config.json` im Chat dokumentiert) sind erfolgt.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests (A15/A16/A17/A18, Baseline 127 passed) und die V8-Tests aus A22/A23/A24 sind Abnahmekriterium; A25 ergänzt Kombinations- und Integrations-Tests für das Zusammenspiel des gezielten V8A-MR-/KO-Gates (inkl. Risiko-/Zyklus-Diagnose) und des späteren/moderateren V8B-BE-/Trail-Schutzes.

## Regression (P0/P1)
- **R1:** `cd rl_trader && python -m pytest -q` grün (Baseline 127 passed + A23/A24/A25-Tests).
- **R2:** `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- **R3:** P0-Golden unverändert (`EPISODE_SIGNATUR` = `9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `lev_gate=False, be_trail=False` (neutrale Schwellen) bit-identisch.
- **R4:** Bestehende Runs unverändert (Checksummen vor/nach, insb. `v8_mr_latebe_1h`, `v8a_*`, `v8b_*`).
- **R5:** V8A-Tests (A23) und V8B-Tests (A24) grün als Voraussetzung (gezieltes Gate + Risiko-/Zyklus-Diagnose bzw. späteres BE/Trail).

## Env V8C — Kombination gezieltes Gate (V8A) + späterer BE/Trail (V8B) (P2) (`rl_trader/tests/test_env_v7.py`, additiv)
- **A25.T1 `v8c_downgrade_arms_later_be`:** `gate_max_mr_ratio` unterhalb des tatsächlichen `entry_mr_ratio` (andere Kriterien gelockert) → `_resolve_lev_gate` = `(2, True, False)` (80x → 60x); BE armiert erst bei ≥ 0.65 Fortschritt (`be_armed_count=1`), nicht bei 0.5; Log-Felder `requested_leverage=80.0`, `leverage=60.0`, `lev_gated=True`, `be_armed=True`.
- **A25.T2 `v8c_blocked_entry_no_be`:** `gate_block_mr_ratio` ≤ tatsächlicher `entry_mr_ratio` → `_resolve_lev_gate` = `(3, False, True)`; kein Fallback (auch mit `gate_fallback_certs=(60,30)`); `lev_blocked` steigt; kein Trade, leeres `trade_log`; `be_armed_count=0`, `be_stop_count=0`, `trail_updates=0`; Risiko-/Zyklus-Zähler unverändert.
- **A25.T3 `v8c_later_arming_threshold`:** `be_trigger_progress=0.65`: bei 50 % Fortschritt kein Arming; bei ≥ 65 % Arming (`be_armed_count=1`); `be_fee_cover_usd=15.0` verschiebt das BE-Level messbar gegenüber 20.0 $.
- **A25.T4 `v8c_less_aggressive_trail`:** `trail_atr=1.5` zieht den Stopp weiter/monoton; Stopp bleibt ≤ engeres 1.0-ATR-Level (weiter weg vom Kurs, weniger Treffer).
- **A25.T5 `v8c_be_stop_uses_effective_leverage`:** Der Break-Even-Stopp des herabgestuften Trades entspricht `be_stop_price(..., leverage=60.0, ...)`, nicht dem angefragten 80x-Level.
- **A25.T6 `v8c_mid_target_precedence`:** Bei Erreichen des Mid-Targets in derselben Bar schließt `exit_reason="mid_target"`, `be_armed=False`, `be_stop_count=0`; `lev_gated` kann dennoch `True` sein.
- **A25.T7 `v8c_ko_precedence`:** KO und BE-Stopp in derselben Bar → `exit_reason="knockout"`, `be_stop_hit=False`, `be_armed=True`, `ko_count=1`, `be_stop_count=0`.
- **A25.T8 `v8c_trail_monotonicity`:** Nach dem Arming steigt/fällt der Trail monoton in Gewinnrichtung, bleibt geklemmt auf den Kurs, `trail_updates>0`; beobachtet auf einem herabgestuften (60x) Trade.
- **A25.T9 `v8c_reset_clears_all`:** `reset()` leert `lev_gated`/`lev_blocked`, `be_armed_count`/`be_stop_count`/`trail_updates`, `entry_requested_*`/`entry_lev_gated`/`be_active`/`be_stop` sowie die V8A-Risiko-/Zyklus-Zähler (Verlust-/KO-Serie, Bars seit Equity-Peak/Drawdown) auf 0/False.
- **A25.T10 `v8c_legacy_bit_identity`:** `lev_gate=False, be_trail=False` (neutrale Schwellen) reproduziert P0-Golden (`9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Net −3606.23); `_resolve_lev_gate` neutral; kein `be_stop`.
- **A25.T11 `v8c_risk_cycle_causality`:** Manipulation zukünftiger Bars ändert `_lev_gate_allows`/`_resolve_lev_gate`/`_entry_edge` sowie die Risiko-/Zyklus-Diagnose nicht (kausal).
- **A25.T12 `v8c_risk_cycle_counters`:** V8A-Risiko-/Zyklus-Zähler (laufende Verlust-/KO-Serie, Bars seit Equity-Peak/Drawdown) aktualisieren sich bei Trades/KOs/Drawdowns und sind nach `reset()` 0.

## Train-Wiring (P3) (`rl_trader/tests/test_train_rl_v7.py`, additiv)
- **A25.T13 `v8c_variant_smoke`:** Smoke `--variant v8c` (bzw. äquivalente V8-Flags) schreibt `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`; Config enthält `variant="v8c"` (oder gesetzte Flags), `lev_gate=True`, `be_trail=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5` sowie die V8A-Gate-Schwellen `gate_min_ko_atr=1.0`, `gate_max_atr_pct=0.8`, `gate_max_dist_atr=3.0`.
- **A25.T14 `v8c_cli_flags`:** `--gate-max-mr-ratio`, `--gate-block-mr-ratio`, `--be-trigger-progress`, `--be-fee-cover-usd`, `--trail-atr` werden aufgelöst und in Env-Kwargs übernommen.
- **A25.T15 `v8c_flag_override`:** Explizite Flags gewinnen gegen das Preset (V8C).

## Eval-Wiring (P4) (`rl_trader/tests/test_eval_v7.py`, additiv)
- **A25.T16 `v8c_eval_loads_thresholds`:** Eval übernimmt Gate- und BE-Schwellen aus dem Checkpoint; Log/Report weist V8C-Parameter aus.
- **A25.T17 `v8c_eval_combined_counters`:** In einem kombinierten Lauf sind `lev_gated>0` und `lev_blocked>0` sowie `be_stop_count>0` gleichzeitig in Gesamt- und je Ticker/Timeframe-Aggregat vorhanden.
- **A25.T18 `v8c_eval_risk_cycle`:** Risiko-/Zyklus-Diagnose (V8A) erscheint in Eval-Aggregaten/Report, sofern A23 sie ausweist.
- **A25.T19 `v8c_report_be_stop_column`:** `beStop`-Spalte erscheint bei Treffern.

## Ausführung (P5/P6)
- **A25.T20 `smoke_train_1iter`:** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **A25.T21 `smoke_eval`:** `eval_rl.py` auf synthetischer Serie erzeugt `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`.
- **A25.T22 `full_train_v8c`:** Train-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte unter `rl_trader/runs/v8c_v6mid_1h`; bestehende Runs unangetastet; Overwrite-Guard (`FileExistsError` ohne `--allow-run-overwrite`).
- **A25.T23 `eval_v8c`:** `eval_rl.py --run-name v8c_v6mid_1h --splits val,test,oot` erzeugt vollständige Eval-Artefakte.

## Dokumentation & Abschluss (P7)
- **A25.T24 `report_kb_consistency`:** Report (neuer Abschnitt V8C) und KB stimmen mit `eval_metrics.json`/`by_ticker_*.csv` überein (±1e-2); Vergleich vs. v6_mid_base, V7A, V7B, V7C, V8A, V8B enthalten; Fehler-/Regime-Notiz zu NVDA, GOOG, V.
- **A25.T25 `push_telegram`:** Git-Push nach GitHub erfolgt (Commit-Hash dokumentiert); Telegram via `tools/telegram_send.py` abgesetzt oder fehlende `config.json` dokumentiert.
# Kontext

- User Story: [US-4](/projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md)
- Feature: [F18](/features/f18-experiment-v8c-kombinierter-lauf.md)
- Vorgänger: A13–A24 (A24 = V8B, geplant, Freigabe ausstehend).
- Reihenfolge: V8A → V8B → V8C sequenziell. `rl_trader/env.py` seriell bearbeiten.
- Konkrete Ausführungsregeln: Training `python train_rl.py --env ko --profile ml4t --run-name v8c_v6mid_1h --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 --position-size 200 --trade-fee 10` (ergänzt um V8-Flags). Evaluation: `python eval_rl.py --run-name v8c_v6mid_1h --splits val,test,oot`.
- Pflicht-Inhalt Bericht: Text zur Wirkung, passendes Bild/Chart mit Achsen/Einheiten/Vergleichsbezug, Erklärung zum Bild (Mechanik, keine Scheingenauigkeit).

# Betroffene Dateien

- `rl_trader/env.py` — Kombinationspfad gezieltes Gate (V8A) + späterer BE/Trail (V8B); seriell zu A23/A24; Reset/Trade-Log/Kombinations-Tests; Risiko-/Zyklus-Zähler (V8A) und BE/Trail-Zähler (V8B) gemeinsam pflegen. (seriell, exklusiv)
- `rl_trader/train_rl.py` — V8C-Preset/Flags (Vereinigung von V8A+V8B), CLI-Flags, Auflösung in `resolve_v7_flags`, Wiring `v7_env_kwargs`, Log-Zeile V8C.
- `rl_trader/eval_rl.py` — Laden der V8A-/V8B-Schwellen aus Checkpoint-Config, Env-Kwargs, V8C-Log/Report-Block, kombinierte Zähler in Aggregaten, `beStop`-Spalte bei Treffern, Risiko-/Zyklus-Diagnose (falls A23).
- `rl_trader/tests/test_env_v7.py` — additiv A25.T1–A25.T12 (V8C-Env).
- `rl_trader/tests/test_train_rl_v7.py` — additiv A25.T13–A25.T15 (V8C-Wiring).
- `rl_trader/tests/test_eval_v7.py` — additiv A25.T16–A25.T19 (V8C-Eval).
- `rl_trader/runs/v8c_v6mid_1h` (neu, Train-/Eval-Artefakte; Overwrite-Guard).
- `rl_trader/reports/v8_variants_1h.md` (V8C-Abschnitt; alternativ neuer Report `rl_trader/reports/v8c_v6mid_1h.md`).
- `rl_trader/analyze_regime_atr.py` (read-only, Analyse des V8C-Runs).
- `wissen/features/f18-experiment-v8c-kombinierter-lauf.md` (KB-Stand V8C).
- `wissen/entscheidungen/log.md`, `wissen/log.md`.
- `wissen/aufgaben/a25-v8c-kombinierter-lauf.md`.
- `tools/telegram_send.py` (nur Aufruf).
# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A25 (Experiment V8C). V8C kombiniert die gezielte Gate-Logik von V8A (MR-/KO-Gate auf `entry_mr_ratio`/`ko_dist_atr` statt breitem ATR-Downgrade, plus zustandsbehaftete Risiko-/Zyklus-Diagnose) mit dem späteren/moderateren BE-/Trail-Schutz von V8B (`be_trigger_progress` > 0.5, moderater `be_fee_cover_usd`, moderates `trail_atr`), auf Basis von v6_mid_base. Präzisierung nach dem Lauf: V8C ergänzt gegenüber V8 ausschließlich die nicht blockierende `risk_cycle`-Diagnose; die Handelsmetriken sind konstruktionsbedingt identisch zu V8. Pakete A25.001–A25.010:

- **A25.001 Baseline-Freeze / Regression (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: R1–R5; `pytest rl_trader/tests -q` (127 passed), `py_compile`, P0-Golden, Checksummen, V8A-/V8B-Tests grün.
  - Dateien: Tests only / Doku.
  - AK: Suite grün, Golden-Signatur unverändert, Runs unverändert, Voraussetzungen A23/A24 erfüllt.

- **A25.002 V8C-Env: Kombination gezieltes Gate + späterer BE/Trail (P2)** — `rl_trader/env.py` (exklusiv, seriell nach A23/A24).
  - Testfälle: A25.T1–A25.T10.
  - Inhalt: Verifikation/Integration der bestehenden V8A-/V8B-Mechanismen im kombinierten Pfad: Gate-Downgrade (80→60) + Blockschwelle, späteres Arming (≥ 0.65), moderater Cover (15 $), weiterer Trail (1.5 ATR), effektiver Hebel im BE-Stopp, Mid-/KO-Vorrang, Trail-Monotonie, Reset, Legacy-Bit-Identität.
  - AK: 10 Tests grün; Zähler konsistent; keine Regression der T7A/T7B/T7C- und A22/A23/A24-Tests.

- **A25.003 V8C-Env: Risiko-/Zyklus-Diagnose (P2)** — Tests only (bzw. Env-Erweiterung, falls A23 neue Zähler liefert).
  - Testfälle: A25.T11–A25.T12.
  - Inhalt: Kausalität (keine zukünftigen Bars) und Reset der V8A-Risiko-/Zyklus-Zähler im kombinierten Lauf; Zähler für Verlust-/KO-Serie, Bars seit Equity-Peak/Drawdown.
  - AK: 2 Tests grün; Reset leert alles; keine Obs-Änderung.

- **A25.004 Train-Wiring V8C (P3)** — `rl_trader/train_rl.py`.
  - Testfälle: A25.T13–A25.T15.
  - Inhalt: V8C-Preset (Vereinigung von V8A+V8B) in `VARIANT_PRESETS` (neu `v8c`, falls A23/A24 `v8a`/`v8b` eingeführt haben, sonst Wiederverwendung der V8-Flags); CLI-Flags `--gate-max-mr-ratio`, `--gate-block-mr-ratio`, `--be-trigger-progress`, `--be-fee-cover-usd`, `--trail-atr`; Auflösung in `resolve_v7_flags`; Wiring in `v7_env_kwargs`; Log-Zeile V8C.
  - AK: Smoke `--variant v8c` (bzw. äquivalente Flags) schreibt Artefakte; Checkpoint-/Meta-Config enthält V8C-Flags/Schwellen.

- **A25.005 Eval-Wiring V8C (P4)** — `rl_trader/eval_rl.py`.
  - Testfälle: A25.T16–A25.T19.
  - Inhalt: Laden der V8A-/V8B-Schwellen aus Checkpoint-Config (Defaults 99.0 / 0.5 / 20.0 / 1.0); Env-Kwargs; V8C-Log-/Report-Block; kombinierte Zähler in Aggregaten; Risiko-/Zyklus-Diagnose (falls A23); `beStop`-Spalte bei Treffern.
  - AK: Eval läuft; Report dokumentiert V8C.

- **A25.006 Smoke Training & Eval (P5/P6)** — keine neuen Dateien.
  - Testfälle: A25.T20–A25.T21.
  - AK: 1-Iter-Training + Eval auf synthetischer Serie grün.

- **A25.007 V8C Full Training (P5)** — kritischer Pfad.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v8c_v6mid_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only \\
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \\
      --gate-max-mr-ratio 2.0 --gate-block-mr-ratio 2.67 \\
      --be-trigger-progress 0.65 --be-fee-cover-usd 15 --trail-atr 1.5 \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
    (ergänzt um V8A-Risiko-/Zyklus-Flags, falls A23 sie einführt)
  - Dateien: `rl_trader/runs/v8c_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Overwrite-Guard (A25.T22).

- **A25.008 Evaluierung (P6)**.
  - Befehl: `python eval_rl.py --run-name v8c_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v8c_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe; V8C-Zähler in Aggregaten (A25.T23).

- **A25.009 Regime-/KO-Analyse & Report (P7)**.
  - Testfälle: A25.T24.
  - Inhalt: `analyze_regime_atr.py` auf dem V8C-Run (read-only); neuer Abschnitt in `rl_trader/reports/v8_variants_1h.md` (oder `v8c_v6mid_1h.md`) mit V8C-Metriken, Fehler-/Regime-Notiz NVDA/GOOG/V, Vergleich vs. v6_mid_base, V7A, V7B, V7C, V8A, V8B; KB-Update `wissen/features/f18-...md`; Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.
  - AK: Report/KB konsistent mit `eval_metrics.json` (±1e-2).

- **A25.010 Doku, Push & Telegram (P7)**.
  - Testfälle: A25.T25.
  - Inhalt: `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a25-...md` (Ergebnisse); Git-Push; Telegram via `tools/telegram_send.py` (oder fehlende `config.json` dokumentieren).
  - AK: Push erfolgt; Telegram abgesetzt/dokumentiert.

**Wellen / Reihenfolge:** W1 = A25.001 ∥ A25.002 ∥ A25.003 (Tests seriell, falls gleiche Testdateien). W2 = A25.004 ∥ A25.005. W3 = A25.006. W4 = A25.007. W5 = A25.008. W6 = A25.009. W7 = A25.010.

**Kritischer Pfad:** A25.001 → A25.002 → A25.004 → A25.006 → A25.007 → A25.008 → A25.009 → A25.010.

**Design-Entscheidungen (A25):**
- D1: V8C = V8A (gezieltes Gate + Risiko-/Zyklus-Diagnose) + V8B (späterer/moderaterer BE/Trail) aktiv; keine gegenseitige Abschaltung. Präzisierung nach dem Lauf: Gegenüber V8 ergänzt V8C ausschließlich die nicht blockierende `risk_cycle`-Diagnose; die Handelsmetriken sind konstruktionsbedingt identisch zu V8 (Gate und später BE/Trail waren in V8 bereits vollständig enthalten).
- D2: Schwellen: Gate V8A (`gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`) plus V7-Gate 1.0/0.8/3.0 (Fallback 60→30); BE/Trail V8B (`be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`).
- D3: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`, 1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42).
- D4: Neuer Run-Name `v8c_v6mid_1h` (kein Overwrite bestehender Runs).
- D5: Metriken wie A18/A22 (Gesamt + je Ticker/Timeframe, Gate- und BE-Zähler, Risiko-/Zyklus-Diagnose).
- D6: Kombinations-Tests dürfen bestehende T7A/T7B/T7C- und V8A/V8B-Tests nicht verändern; Env-Änderungen nur seriell zu A23/A24.
- D7: V8C hängt von A23 (V8A) und A24 (V8B) ab; env.py wird seriell bearbeitet; keine parallelen Env-Änderungen.
- D8: Legacy-Bit-Identität bleibt gewahrt (`lev_gate=False, be_trail=False` reproduziert P0-Golden).
- D9: Pflicht-Dokumentation (F14/A21) mit Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

**Risiken:** Schwellen zu streng → Ertrag bricht ein (wie V7A: OOT +7.67 % vs. +11.93 %); BE später → möglicherweise mehr KOs; Intrabar-Ambiguität (KO vor BE-Stopp); gemeinsame Datei `env.py` → seriell; Runs überschreiben → Guard; A23/A24 noch nicht implementiert → Abhängigkeit; Daten-Root fehlt in dieser Umgebung → Training/Eval nur dort verfügbar; Telegram-config kann fehlen (dann Chat-Meldung).

# Ergebnisse

## 2026-11-29 — A25 abgeschlossen

**A25.001 Baseline-Freeze / Regression (coder):** Ausgangsbasis 127 passed; `py_compile` (`env.py`, `train_rl.py`, `eval_rl.py`) fehlerfrei, P0-Golden unverändert (`EPISODE_SIGNATUR` `9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0), bestehende Runs per Checksumme unberührt. Nach A23-Nachtests und A25-Integration Endstand **192 passed, 0 failed**. Beleg: Testlauf/`pytest -q`, `py_compile`.

**A25.002 V8C-Env: Kombination Gate + später BE/Trail (coder, Tests only):** Additive Kombinations-Tests A25.T1–A25.T10 in `rl_trader/tests/test_env_v7.py` (Downgrade 80→60, Blockschwelle, Arming ab 0.65, Cover 15 $, Trail 1.5 ATR, effektiver Hebel im BE-Stopp, Mid-/KO-Vorrang, Trail-Monotonie, Reset, Legacy-Bit-Identität); `env.py` blieb unverändert, weil V8 die Mechanismen bereits enthielt. Befund: **V8C ist handelsmetrisch identisch zu V8**. Beleg: Commit `f460719` (T1–T12, 184 passed).

**A25.003 V8C-Env: Risiko-/Zyklus-Diagnose (coder, Tests only):** A25.T11–A25.T12 (Kausalität ohne zukünftige Bars; Reset der Verlust-/KO-Serien und Bars seit Equity-Peak/Drawdown) grün; die `risk_cycle`-Zähler sind rein diagnostisch und ändern die Obs nicht. Beleg: Commit `f460719`.

**A25.004 Train-Wiring V8C (coder):** Preset `v8c` (Gate V8A + später BE/Trail V8B) und CLI-Overrides in `train_rl.py`, Smoke schreibt Checkpoint/Meta/Lernkurve/Log mit `variant="v8c"` und den erwarteten Schwellen (`gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`). Beleg: Commit `03dad9a` (T13–T15, 172 passed im damaligen Lauf).

**A25.005 Eval-Wiring V8C (coder):** Laden der Gate-/BE-Schwellen aus dem Checkpoint, kombinierte Zähler in Gesamt- und Ticker-/Timeframe-Aggregaten, `risk_cycle`-Block und `beStop`-Spalte bei Treffern. Beleg: Commit `531f025` (T16–T19, 188 passed).

**Review A25.002–A25.005 (reviewer):** **FREIGEGEBEN**. Zwei Doku-Präzisierungen (V8C≡V8 ehrlich benennen; AK-T4-Wortlaut) und drei optionale Testschärfungen (T17, T19 sowie T2-Klammer) wurden als Qualitätsmaßnahme notiert; die Testschärfungen laufen separat und sind nicht Voraussetzung für den Abschluss.

**A25.006 Smoke Training & Eval (runner):** 1-Iter-Training (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) und Eval auf synthetischer Serie erzeugen alle Artefakte fehlerfrei (A25.T20/T21).

**A25.007 V8C Full Training (runner):** Run `rl_trader/runs/v8c_v6mid_1h`: 100 Iterationen, Seed 42, CPU, 1Hour/ml4t, 200 $, 10 $/Order, `--variant v8c`; bestehende Runs (`v8_mr_latebe_1h`, `v8a_*`, `v8b_*`) unangetastet, Overwrite-Guard aktiv. Befund: `by_ticker_*` ist **byte-gleich zu V8** — V8C ergänzt nur die nicht blockierende `risk_cycle`-Diagnose. Beleg: `rl_trader/runs/v8c_v6mid_1h/` (lokal, per `.gitignore` nicht versioniert).

**A25.008 Evaluierung (runner):** Eval val/test/oot erzeugt (`eval/eval_metrics.json`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`, `eval_report.md`).

| Split (Serien) | Return | Net $ | MaxDD | Trades | KOs (Rate) | BE-Stops | lev_gated | lev_blocked |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Val (8) | +0.85 % | +682.81 | 2.57 % | 38 | 11 (28.9 %) | 6 | 28 | 27 |
| Test (8) | **−1.85 %** | **−1483.45** | **4.10 %** (worst 5.65 %) | 53 | 12 (22.6 %) | 10 | 38 | 29 |
| OOT (1, AAPL) | **+6.92 %** | **+691.52** | 7.46 % | 32 | 7 (21.9 %) | 5 | 23 | 22 |

Test-Details: Gross −543.45 $, Fees 940 $, Fee/Gross **1.73**; Test je Ticker MSFT −2.47 % (1 KO, 3 BE-Stops), NVDA −1.53 % (**3/4 KOs = 75.0 %**), GOOG −3.47 % (2 KOs), V −4.20 % (1 KO). Das Risikoziel (MaxDD/KO) ist erreicht, der Ertrag nicht. Beleg: `eval/eval_metrics.json`, `by_ticker_{val,test,oot}.csv`, `eval_summary.txt`.

**A25.009 Regime-/KO-Analyse & Report (coder/documenter):** `analyze_regime_atr.py` (read-only) auf dem V8C-Run; V8C-Abschnitt in `rl_trader/reports/v8_variants_1h.md` (§6 V8C, §7 Vergleich, §8 Regime-Notiz NVDA/GOOG/V, §9 Befund), F18-Sektion im `abschlussbericht.md` (23 Figuren, 0 Issues) mit Figur `figures/f18_v8c_net_by_ticker.png`; KB `wissen/features/f18-experiment-v8c-kombinierter-lauf.md`. Befund dort ehrlich dokumentiert: V8C ist numerisch identisch zu V8, weil V8 Gate und späten BE/Trail bereits vollständig enthielt; V8C ergänzt nur die diagnostischen `risk_cycle`-Zähler. Beleg: Commit `5afb032`.

**A25.010 Doku & Abschluss (documenter):** Aufgaben-Status/Ergebnisse, Index, `features.md`, Projekt- und Entscheidungslog aktualisiert. Tests final **192 passed, 0 failed**; `py_compile` OK. Git-Commit/Push obliegt dem PM. Telegram: `config.json` fehlt im Projektroot → Meldung im Chat dokumentiert (analog A21/A24). Offene Testschärfungen: T17/T19 und T2-Klammer (optional, laufen separat).

# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** Hier ist der **Gesamtvergleich der bisherigen V7/V8-Ergebnisse** (inklusive `v6_mid_base`, `V7A`, `V7B`, `V7C` und den Erkenntnissen zu `V8` / `V8A` / `V8B` / `V8C`) auf Basis der vorliegenden Quellen:
>
> ### 1. Gesamtübersicht im Vergleich zu `v6_mid_base`
>
> | Variante / Basis | Fokus | Testsplit | OOT-Rendite / Netto | MaxDD | KO-Rate / Besonderheit |
> | --- | --- | --- | --- | --- | --- |
> | **`v6_mid_base`** *(Ref.)* | Basis (`mid_targets`, `1Hour`, `ml4t`, `200 $`, `10 $/Order`) | `-2,02 %` | `+11,93 %` (`3.579 $`) | `12,18 %` *(OOT)* | `45,4 %` KO-Rate auf OOT; starker OOT-Nettoertrag, aber hoher Drawdown/KO-Anteil
>
>  |
> | **`v7a_v6mid_1h`** *(A16)* | Hebel-/Regime-Gate (`lev_gate=True`, `be_trail=False`) | `-1,10 %` (`-878 $` Net) | OOT-AAPL `+13,90 %` (`1.390 $` Net) *(bzw. `+7,67 %` / `2.300 $` in früherer V7A-Übersicht)* | `8,56 %` *(bzw. Val `3,86 %`, Test `5,10 %`, OOT-AAPL `6,49 %`)* | Senkt MaxDD und KO-Rate; stützt `MSFT` im Test (`+1.490 $`, `0` KOs), stuft aber viele Trades auf `60x` herab
>
>  |
> | **`v7b_mid_breakeven_trail`** *(A17)* | Break-Even / Trailing Richtung Mitte (`be_trail=True`, `lev_gate=False`) | `+0,49 %` *(bzw. `+0,16 %` / `+127 $` in A17)* | `+10,44 %` (`3.131 $`) *(bzw. OOT-AAPL `+25,59 %` / `+2.559 $`)* | `10,58 %` *(bzw. OOT-AAPL `6,41 %`)* | Dreht Testsplit ins Plus und hält rund `87,5 %` der OOT-Nettorendite von `v6_mid_base`, bleibt aber anfällig für KOs (`43,4 %` bzw. bei `NVDA`/`V`)
>
>  |
> | **`v7c_v6mid_1h`** *(A18)* | Kombination Gate + BE/Trail (`lev_gate=True`, `be_trail=True`) | `-0,99 %` (`-596 $` Net) | OOT `+6,03 %` (`1.809 $` Net) *(bzw. `+7,67 %` / `2.300 $` in älterer Übersicht)* | OOT `8,32 %` *(Val `3,05 %`, Test `4,91 %`; bzw. `8,56 %`)* | Beide Mechanismen greifen (`lev_gated=114`, `be_armed=53`, `be_stop_count=32` auf OOT), aber BE/Trail kappt `MSFT` (`+820 $` vs. `+2.141 $` bei V7A), während OOT-KOs (`42,2 %`) nicht unter V7A (`36,5 %`) fallen
>
>  |
>
> ### 2. Zentrale Muster & Engpässe aus den bisherigen Läufen
>
> * **Kein kostenloses Upgrade gegen `v6_mid_base` auf OOT-Netto:** Keine V7-Variante übertrifft `v6_mid_base` (`3.579 $` / `+11,93 %`) auf dem OOT-Nettoertrag – Schutzmechanismen reduzieren zwar Drawdowns und einzelne KO-Raten, beschneiden aber zugleich die größten Gewinnerläufe.
>
>
> * **Konflikt zwischen Schutz und Upside (`MSFT` vs. BE/Trail & Gate):** In `V7C` schneidet Break-Even/Trailing starke Gewinner wie `MSFT` (`+820 $` Net statt `+2.141 $` bei `V7A`) vorzeitig ab, während `V7A` durch breite `60x`-Herabstufungen Hebelpotenzial drosselt.
>
>
> * **Hartnäckige Problem-Ticker (`NVDA`, `GOOG`, `V`):** In `V7A` und `V7B` bleiben `NVDA` (z. B. `70,0 %` KO-Rate und `-675 $` Net in `V7A` bzw. `-727 $` / `58,3 %` KOs in `V7B`), `GOOG` (`-798 $` in `V7A`) und `V` (`-546 $` in `V7A` bzw. `-494 $` / `44,4 %` KOs in `V7B`) die Hauptverlusttreiber.
>
>
> * **Kalibrierungshinweis (`entry_mr_ratio` vs. `atr_pct`):** Hohe `entry_mr_ratio`-Werte (ab `≥ 2,67` rund `67,6 %` KOs auf OOT) erwiesen sich als starker KO-Treiber, während `entry_atr_pct` allein keinen klaren Zusammenhang zeigte.
>
>
>
> ---
>
> ### 3. Nächste Aufgabe nach V8 (`V9`-Entwurf)
>
> Wenn du direkt eine **neue Aufgabe nach der V8-Reihe** definieren möchtest, bietet sich ein gezielter **Ticker-/Regime- & Gebühren-Fokus auf `NVDA`, `GOOG` und `V**` an (mit strikter Trennung von Diagnose, Gate und Exit-Schutz, ohne `v2_*` bis `v8c_*` zu überschreiben).
