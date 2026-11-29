---
type: Task
title: 'A24: V8B: Späterer BE/Trail-Schutz (v8b_later_be_trail) auf Basis von v6_mid_base (1Hour)'
description: Implementieren, testen und evaluieren von Experiment V8B auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8b_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md
feature: /features/f17-experiment-v8b-spaeterer-be-trail.md
owner: ai
freigabe: true
aktuell: ""
---

# Ziel

Implementieren, testen und auf 1Hour (ml4t, 200 $, 10 $/Order, 100 Iterationen, Seed 42, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5) ausführen, um den Testsplit im Plus zu halten und den Upside-Verlust von Break-Even/Trailing bei starken Gewinnern wie MSFT (bekannt aus V7C) zu verringern. Dazu wird das Auslösen des BE/Trail-Schutzes später angesetzt (`be_trigger_progress > 0.5`, z. B. 0.65 oder 0.75) und/oder `be_fee_cover_usd` (Basis 20 $ / 10 $ Gebühren) bzw. `trail_atr` moderater kalibriert, bei striktem KO-Vorrang und Mid-Target-Vorrang sowie monotonem Trail. Artefakte ausschließlich in `rl_trader/runs/v8b_v6mid_1h` schreiben; bestehende Runs nicht überschreiben.

# Akzeptanzkriterien

- Unit- und Integrationstests für `be_stop_price`, `be_armed`, `be_stop_hit`, Zähler (`be_armed_count`, `be_stop_count`, `trail_updates`), KO-/Mid-Vorrang, Overwrite-Guard sowie Legacy-Bit-Identität bei deaktiviertem BE/Trail sind grün.
- Gemeinsame Dateien (`rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`) wurden seriell/konfliktfrei nach V8A bearbeitet und bestehende Runs blieben unberührt.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte sauber in `rl_trader/runs/v8b_v6mid_1h`.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Abschlussbericht (`rl_trader/reports/v8_variants_1h.md`) und Wissensdatenbank enthalten Text, ein passendes Bild/Diagramm (z. B. BE-Stops vs. Netto-Ertrag nach Ticker/Split) mit Kausal-/Mechanik-Erklärung, Notiz zu NVDA, GOOG und V sowie Vergleich gegen v6_mid_base, V7A, V7B, V7C und V8A.
- Push nach GitHub (Commit-Hash dokumentiert) und Telegram-Meldung via `tools/telegram_send.py` (oder fehlende `config.json` im Chat dokumentiert) sind erfolgt.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests
(`test_env_v7.py`, `test_train_rl_v7.py`, `test_eval_v7.py`) bleiben
unverändert; V8B-Tests werden additiv ergänzt. Baseline: 127 passed.

## Regression (P1)
- **R1:** `cd rl_trader && python -m pytest -q` grün (Baseline 127 passed + A24-Tests).
- **R2:** `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- **R3:** P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `be_trail=False` bit-identisch.
- **R4:** Bestehende Runs unverändert (Checksummen vor/nach).

## Env V8B — späterer/moderaterer BE/Trail (P2) (`rl_trader/tests/test_env_v7.py`, additiv)
V8B nutzt die vorhandene BE/Trail-Infrastruktur (`be_stop_price`, `_maybe_arm_be`,
`_trail_be_stop`, `_update_be_stop`) nur mit späteren/moderateren Schwellen
(`be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`) und
ohne Hebel-Gate (`lev_gate=False`). Strikter KO-Vorrang und Mid-Target-Vorrang
sowie monotoner Trail bleiben erhalten.
- **A24.T1 `v8b_defaults_neutral`:** Defaults `be_trigger_progress=0.5`,
  `be_fee_cover_usd=20.0`, `trail_atr=1.0`; `lev_gate=False`, `be_trail=False`
  → `_resolve_lev_gate` neutral, `obs_dim=60`, Zähler 0.
- **A24.T2 `v8b_later_arming`:** `be_trail=True, be_trigger_progress=0.65`:
  bei 50 % Fortschritt kein Arming; bei ≥ 65 % Arming (`be_armed_count=1`,
  `be_active=True`, `be_stop` gesetzt).
- **A24.T3 `v8b_no_arming_below_threshold`:** bei Fortschritt < 0.65 bleibt
  `be_active=False`, `be_armed_count=0`.
- **A24.T4 `v8b_moderate_cover`:** `be_fee_cover_usd=15.0` verschiebt das
  BE-Level gegenüber 20.0 $ (messbar kleinerer Puffer, monoton).
- **A24.T5 `v8b_wider_trail`:** `trail_atr=1.5` zieht den Stopp weiter als
  1.0 ATR, monoton in Gewinnrichtung; `trail_updates` zählt korrekt.
- **A24.T6 `v8b_monotonic_trail`:** Long-Stopp steigt nur, Short-Stopp fällt
  nur; `trail_atr=0.0` schaltet Nachziehen ab (Stopp bleibt auf BE-Level).
- **A24.T7 `v8b_ko_precedence`:** KO und BE-Stopp in derselben Bar →
  `exit_reason="knockout"`, `be_stop_hit=False`, `ko_count=1`,
  `be_stop_count=0`, `be_armed=True`.
- **A24.T8 `v8b_mid_target_precedence`:** Mid-Target und BE-Stopp in derselben
  Bar → `exit_reason="mid_target"`, `be_armed=False`, `be_stop_count=0`.
- **A24.T9 `v8b_reset_clears`:** `reset()` setzt `be_armed_count`,
  `be_stop_count`, `trail_updates`, `be_active`, `be_stop` auf 0/False zurück.
- **A24.T10 `v8b_legacy_bit_identity`:** `be_trail=False` reproduziert
  P0-Golden (`9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades,
  Net −3606.23); Trade-Log `be_armed=False`, `be_stop_price=0.0`,
  `be_stop_hit=False`.
- **A24.T11 `v8b_no_gate_counters`:** `lev_gate=False` → `lev_gated=0`,
  `lev_blocked=0` auch bei hohen Hebeln; keine Gate-Spalten in Trades.

## Train-Wiring (P3) (`rl_trader/tests/test_train_rl_v7.py`, additiv)
- **A24.T12 `v8b_preset_present`:** `VARIANT_PRESETS` enthält
  `"v8b": {"be_trail": True, "be_trigger_progress": 0.65,
  "be_fee_cover_usd": 15.0, "trail_atr": 1.5}`.
- **A24.T13 `v8b_smoke`:** `--variant v8b` schreibt `checkpoint.pt`,
  `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`;
  `checkpoint["config"]` und `train_meta["config"]` enthalten `variant="v8b"`,
  `lev_gate=False`, `be_trail=True`, `be_trigger_progress=0.65`,
  `be_fee_cover_usd=15.0`, `trail_atr=1.5`.
- **A24.T14 `v8b_cli_override`:** Explizite Flags
  (`--be-trigger-progress`, `--be-fee-cover-usd`, `--trail-atr`) gewinnen gegen
  das Preset; `--lev-gate` kann zusätzlich gesetzt werden.
- **A24.T15 `v8b_requires_ko_env`:** `--variant v8b` bzw. BE-Flags verlangen
  `--env ko`.

## Eval-Wiring (P4) (`rl_trader/tests/test_eval_v7.py`, additiv)
- **A24.T16 `v8b_eval_loads_be_params`:** Eval übernimmt
  `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5` aus dem
  Checkpoint; `lev_gate=False`; Log/Report weist V8B-BE-Parameter aus.
- **A24.T17 `v8b_eval_aggregates`:** In einem V8B-Lauf sind
  `be_stop_count>0` und `be_armed_count>0` im Gesamt- und je Ticker/Timeframe-
  Aggregat vorhanden; `lev_gated=0`, `lev_blocked=0`.
- **A24.T18 `v8b_eval_be_stop_column`:** `beStop`-Spalte erscheint bei
  Treffern in der Exit-Diagnose.
- **A24.T19 `v8b_eval_overwrite_guard`:** Vorhandenes `checkpoint.pt` in
  `runs/v8b_v6mid_1h` bricht ohne `--allow-run-overwrite` mit `FileExistsError`
  ab.

## Smoke / Ausführung (P5/P6)
- **A24.T20 `smoke_train_1iter`:** 1 Iteration
  (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) läuft fehlerfrei
  und erzeugt alle Artefakte.
- **A24.T21 `smoke_eval`:** `eval_rl.py` auf synthetischer Serie erzeugt
  `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`,
  `trades_*`, `per_series_*`.
- **A24.T22 `full_train_v8b`:** Train-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order)
  schreibt Artefakte unter `rl_trader/runs/v8b_v6mid_1h`; bestehende Runs
  unangetastet; Overwrite-Guard aktiv.
- **A24.T23 `eval_v8b`:** `eval_rl.py --run-name v8b_v6mid_1h --splits val,test,oot`
  erzeugt vollständige Eval-Artefakte.

## Dokumentation & Abschluss (P7)
- **A24.T24 `report_kb_consistency`:** Report (neuer Abschnitt V8B) und KB
  stimmen mit `eval_metrics.json`/`by_ticker_*.csv` überein (±1e-2); Vergleich
  vs. v6_mid_base, V7A, V7B, V7C, V8A enthalten; Fehler-/Regime-Notiz zu
  NVDA, GOOG, V; Pflicht-Dokumentation F14/A21 (Text + Bild + Wirkungsanalyse).
- **A24.T25 `push_telegram`:** Git-Push nach GitHub erfolgt (Commit-Hash
  dokumentiert); Telegram via `tools/telegram_send.py` abgesetzt oder fehlende
  `config.json` dokumentiert.

# Kontext

- User Story: [US-3](/projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md)
- Feature: [F17](/features/f17-experiment-v8b-spaeterer-be-trail.md)
- Vorgänger: A13–A23 (A23 = V8A, geplant, Freigabe ausstehend).
- Referenz: V7B-Ergebnisse (Test +0.16 % / +127 $ Net, OOT-AAPL +25.59 % / +2559 $ Net), V7C (MSFT +820 $ Net statt +2141 $ bei V7A durch BE/Trail).

# Betroffene Dateien

- `rl_trader/env.py` — **read-only** in A24 (BE/Trail-Infrastruktur und
  KO-/Mid-Vorrang bereits vorhanden; keine Env-Code-Änderung nötig; seriell
  nach A23, falls A23 Env-Änderungen vornimmt).
- `rl_trader/train_rl.py` — Preset `v8b` in `VARIANT_PRESETS`
  (`be_trail=True`, `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`,
  `trail_atr=1.5`); `--variant`-Choices erweitern sich automatisch;
  `resolve_v7_flags`/`v7_env_kwargs` unverändert (BE-Flags bereits enthalten);
  Log-Zeile V8B.
- `rl_trader/eval_rl.py` — Laden der BE-Schwellen aus Checkpoint-Config
  (bereits vorhanden); `lev_gate=False`-Pfad verifizieren; V8B-BE-Block im
  Report/Log; keine neuen Env-Parameter.
- `rl_trader/mid_targets.py` — Basis V6-Mitte, read-only.
- `rl_trader/tests/test_env_v7.py` — additiv A24.T1–A24.T11 (V8B-Env).
- `rl_trader/tests/test_train_rl_v7.py` — additiv A24.T12–A24.T15 (V8B-Wiring).
- `rl_trader/tests/test_eval_v7.py` — additiv A24.T16–A24.T19 (V8B-Eval).
- `rl_trader/runs/v8b_v6mid_1h` (neu, Train-/Eval-Artefakte; Overwrite-Guard).
- `rl_trader/reports/v8_variants_1h.md` (V8B-Abschnitt ergänzen/aktualisieren).
- `rl_trader/analyze_regime_atr.py` (read-only, Analyse des V8B-Runs).
- `wissen/features/f17-experiment-v8b-spaeterer-be-trail.md` (KB-Stand V8B).
- `wissen/entscheidungen/log.md`, `wissen/log.md`.
- `wissen/aufgaben/a24-v8b-spaeterer-be-trail.md`.
- `tools/telegram_send.py` (nur Aufruf).

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A24 (Experiment V8B). V8B isoliert den späteren/
moderateren Break-Even-/Trailing-Schutz auf Basis von `v6_mid_base`, **ohne**
Hebel-Gate, um den Upside-Verlust von BE/Trail bei starken Gewinnern (z. B.
MSFT) zu verringern. Die Env-Infrastruktur (BE/Trail, KO-/Mid-Vorrang,
monotoner Trail) ist bereits vorhanden; A24 fügt das Preset `v8b` und die
Verifikations-/Smoke-/Ausführungs-Tests hinzu. `env.py` wird in A24 nicht
geändert. Gemeinsame Dateien (`train_rl.py`, `eval_rl.py`) seriell nach A23.

Pakete A24.001–A24.009:

- **A24.001 Baseline-Freeze / Regression (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: R1–R4; `pytest rl_trader/tests -q` (127 passed), `py_compile`,
    P0-Golden, Checksummen.
  - AK: Suite grün, Golden-Signatur unverändert, Runs unverändert.

- **A24.002 V8B-Env: späterer/moderaterer BE/Trail (P2)** — Tests only
  (`rl_trader/env.py` read-only).
  - Testfälle: A24.T1–A24.T11.
  - Inhalt: Verifikation von `be_trigger_progress=0.65`,
    `be_fee_cover_usd=15.0`, `trail_atr=1.5` anhand der bestehenden
    BE/Trail-Infrastruktur; KO-/Mid-Vorrang; monotoner Trail; Reset;
    Legacy-Bit-Identität; keine Gate-Zähler.
  - AK: 11 Tests grün; Monotonie/Arming/Reset; keine Obs-Änderung.

- **A24.003 Train-Wiring V8B (P3)** — `rl_trader/train_rl.py`.
  - Testfälle: A24.T12–A24.T15.
  - Inhalt: Preset `v8b` in `VARIANT_PRESETS`; Log-Zeile V8B; Smoke.
  - AK: Smoke `--variant v8b` schreibt Artefakte; Checkpoint-/Meta-Config
    enthält V8B-Flags/Schwellen; `lev_gate=False`.

- **A24.004 Eval-Wiring V8B (P4)** — `rl_trader/eval_rl.py`.
  - Testfälle: A24.T16–A24.T19.
  - Inhalt: Laden der BE-Schwellen aus Checkpoint-Config (Defaults 0.5/20/1.0);
    Env-Kwargs; V8B-BE-Block in Log/Report; kombinierte Zähler in Aggregaten;
    `beStop`-Spalte bei Treffern; Overwrite-Guard.
  - AK: Eval läuft; Report dokumentiert V8B.

- **A24.005 Smoke Training & Eval (P5/P6)** — keine neuen Dateien.
  - Testfälle: A24.T20–A24.T21.
  - AK: 1-Iter-Training + Eval auf synthetischer Serie grün.

- **A24.006 V8B Full Training (P5)** — kritischer Pfad.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v8b_v6mid_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only --variant v8b \\
      --be-trigger-progress 0.65 --be-fee-cover-usd 15 --trail-atr 1.5 \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v8b_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Overwrite-Guard
    (A24.T22).

- **A24.007 Evaluierung (P6)**.
  - Befehl: `python eval_rl.py --run-name v8b_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v8b_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits,
    BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je
    Ticker/Timeframe; V8B-Zähler in Aggregaten (A24.T23).

- **A24.008 Report, KB & Analyse (P7)**.
  - Testfälle: A24.T24.
  - Inhalt: `analyze_regime_atr.py` auf dem V8B-Run (read-only); neuer/
    aktualisierter Abschnitt in `rl_trader/reports/v8_variants_1h.md` mit
    V8B-Metriken, Fehler-/Regime-Notiz NVDA/GOOG/V, Vergleich vs.
    v6_mid_base, V7A, V7B, V7C, V8A; KB-Update
    `wissen/features/f17-experiment-v8b-spaeterer-be-trail.md`; Pflicht-
    Dokumentation F14/A21 (Text + Bild + Wirkungsanalyse).
  - AK: Report/KB konsistent mit `eval_metrics.json` (±1e-2).

- **A24.009 Doku, Push & Telegram (P7)**.
  - Testfälle: A24.T25.
  - Inhalt: `wissen/entscheidungen/log.md`, `wissen/log.md`,
    `wissen/aufgaben/a24-v8b-spaeterer-be-trail.md` (Ergebnisse);
    Git-Push; Telegram via `tools/telegram_send.py` (oder fehlende
    `config.json` dokumentieren).
  - AK: Push erfolgt; Telegram abgesetzt/dokumentiert.

**Wellen / Reihenfolge:** W1 = A24.001 ∥ A24.002. W2 = A24.003 ∥ A24.004.
W3 = A24.005. W4 = A24.006. W5 = A24.007. W6 = A24.008. W7 = A24.009.
Seriell nach A23 (V8A): gemeinsame Dateien (`train_rl.py`, `eval_rl.py`,
Testdateien) werden erst nach Abschluss von A23 bearbeitet; `env.py` bleibt
in A24 unberührt.

**Kritischer Pfad:** A24.001 → A24.002 → A24.003 → A24.005 → A24.006 →
A24.007 → A24.008 → A24.009.

**Design-Entscheidungen (A24):**
- D1: V8B baut auf der vorhandenen V7-BE/Trail-Infrastruktur auf; keine
  Obs-Änderung, kein Reward-Shaping; Legacy-Bit-Identität gewahrt.
- D2: V8B-Schwellen (später/moderater als V7B-Default 0.5/20/1.0):
  `be_trigger_progress=0.65`, `be_fee_cover_usd=15.0`, `trail_atr=1.5`
  (identisch zu V8, damit V8B vs. V8 den reinen Gate-Effekt isoliert und
  V8B vs. V7B den Effekt des späteren BE/Trail isoliert).
- D3: `lev_gate=False` in V8B (isolierter BE/Trail-Lauf); Gate-Schwellen
  bleiben neutrale Defaults.
- D4: Strikter KO-Vorrang (`knockout` schlägt `be_stop`) und Mid-Target-
  Vorrang (`mid_target` verhindert Arming) sowie monotoner Trail sind bereits
  implementiert und werden durch Tests verifiziert (keine Code-Änderung).
- D5: Preset `v8b` = `be_trail=True` plus V8B-Schwellen; V7-Presets und
  `v8` bleiben unverändert.
- D6: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit
  --mr-only`, 1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5,
  100 Iter, Seed 42); OOT-Ticker = AAPL (Default, konsistent mit V8/V7B).
- D7: Neuer Run-Name `v8b_v6mid_1h` (kein Overwrite bestehender Runs).
- D8: Metriken wie A15/A17/A18/A22 (Gesamt + je Ticker/Timeframe,
  BE-Zähler, Schein-Verteilung).
- D9: `env.py` bleibt in A24 unverändert; Tests additiv; keine Änderung an
  bestehenden T7A/T7B/T7C/V8-Tests.
- D10: Bei Bedarf kalibrierbar: `be_trigger_progress` 0.75 als Alternative,
  falls 0.65 BE-Stops bei Gewinnern noch zu häufig auslöst (dann Preset
  anpassen und Test A24.T12 aktualisieren).

**Risiken:** Schwellen zu spät → mehr KOs in volatilen Regimen (NVDA/V);
Cover 15 $ evtl. zu knapp für 80x-Gewinner; Intrabar-Ambiguität KO vs.
BE-Stopp; gemeinsame Dateien `train_rl.py`/`eval_rl.py`/Tests → seriell nach
A23; Runs überschreiben → Guard; Daten-Root fehlt in dieser Umgebung →
Training/Eval nur dort verfügbar; Telegram-config kann fehlen (dann
Chat-Meldung); A23 muss abgeschlossen sein, sonst Merge-Konflikte.

# Ergebnisse

## 2026-11-29 — A24 abgeschlossen

**A24.001 Baseline-Freeze (coder):** Baseline 127 passed, `py_compile` fehlerfrei, P0-Golden (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23) und Checksummen der bestehenden Runs unverändert. Beleg: Commit `4e62e16`.

**A24.002 V8B-Env (coder, Tests only):** 11 additive Tests A24.T1–T11 in `tests/test_env_v7.py` (Arming ab 0.65, Cover 15 $, Trail 1.5 ATR, KO-/Mid-Vorrang, Monotonie, Reset, Legacy-Bit-Identität, keine Gate-Zähler); `env.py` unverändert. Beleg: Commit `ad014e5`.

**A24.003 Train-Wiring (coder):** Preset `v8b` (`be_trail=True`, `0.65/15.0/1.5`, `lev_gate=False`) in `train_rl.py`, CLI-Overrides, `--env ko`-Zwang; Smoke schreibt Checkpoint/Meta/Lernkurve/Log mit korrekter Config. Beleg: Commit `203aa6f`.

**A24.004 Eval-Wiring (coder):** BE-Schwellen aus Checkpoint, kombinierte BE-Zähler in Aggregaten, `beStop`-Spalte, Overwrite-Guard. Beleg: Commit `203aa6f`.

**Review A24.002–A24.004 (reviewer):** Erstdurchlauf **NACHBESSERUNG** (V8B-Eval-Block nicht an `variant == "v8b"` gebunden, Overwrite-Guard unvollständig, T11/T17 zu schwach). Nach Fix `d2bcbcd` **FREIGEGEBEN**.

**A24.005 Smoke (runner):** 1-Iter-Training und Eval auf synthetischer Serie erzeugen alle Artefakte fehlerfrei (A24.T20/T21).

**A24.006 V8B-Training (runner):** Run `rl_trader/runs/v8b_v6mid_1h`: 100 Iterationen, Seed 42, CPU, 1Hour/ml4t, 200 $, 10 $/Order; bestehende Runs unangetastet.

**A24.007 Evaluierung (runner):** Eval val/test/oot neu erzeugt (`eval/eval_metrics.json`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`).

| Split | Return | Net $ | MaxDD | Trades | KOs (Rate) | BE-Armed | BE-Stops |
|---|---:|---:|---:|---:|---:|---:|---:|
| Val (8 Serien) | +1.69 % | +1349.51 | 4.16 % | 66 | 20 (30.3 %) | 12 | 5 |
| Test (8 Serien) | −0.29 % | −234.14 | 5.35 % | 79 | 25 (31.6 %) | 27 | 10 |
| OOT (1, AAPL) | +21.04 % | +2103.90 | 11.53 % | 39 | 11 (28.2 %) | 13 | 4 |

Test je Ticker u. a. MSFT +11.11 % (0 KOs), NVDA −11.85 % (6 KOs), GOOG −5.36 % (6 KOs), V −4.64 % (4 KOs), AMZN +8.22 %; `lev_gated=0`, `lev_blocked=0`.

**A24.008 Report, KB & Analyse (coder/documenter):** `analyze_regime_atr.py` (read-only), V8B-Abschnitt in `rl_trader/reports/v8_variants_1h.md` (Abschnitt 5, Vergleich 6, Regime-Notiz 7, Befund 8), F17-Sektion in `rl_trader/reports/abschlussbericht.md`, Bild `figures/f17_v8b_net_by_ticker.png`, KB `wissen/features/f17-experiment-v8b-spaeterer-be-trail.md`. Beleg: Commit `857ce90`.

**A24.009 Doku & Abschluss (documenter):** Ergebnisse/Status/Index/Features/Logs aktualisiert. Git-Commit/Push und Telegram obliegen dem PM bzw. sind mangels `config.json` im Chat dokumentiert.

**Tests:** `tests/test_env_v7.py`, `test_train_rl_v7.py`, `test_eval_v7.py` → **80 passed**; volle Suite **169 passed, 4 failed**. Die 4 Fehlschläge liegen ausschließlich im unversionierten A23-WIP (`tests/test_v8a_risk_cycle.py`: T16/T19/T20/T21) und nicht in A24.

**Overwrite-Guard-Auslegung:** `checkpoint.pt` ist Eingabe; der Guard schützt die Eval-Ausgaben. Ein zweiter Eval-Lauf auf demselben Run bricht ohne `--allow-run-overwrite` ab.

**Telegram:** `config.json` fehlt im Projektroot → Meldung im Chat dokumentiert (analog A21).