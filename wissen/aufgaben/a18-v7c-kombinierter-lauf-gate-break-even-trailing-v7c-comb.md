---
type: Task
title: 'A18: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)
  vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate
  V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml…
task_status: abgeschlossen
phase: 7 Abschluss
aktuell: ""
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten
  und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing
  zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.
owner: ai
freigabe: true
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v7c_* inklusive Diagnose, warum V7C aktuell auf V7A-Niveau liegt.

# Akzeptanzkriterien

- Akzeptanzkriterien (eine pro Zeile)
- Kombinations- und Integrations-Tests für das Zusammenspiel von Gate und BE/Trail sowie Regression (P0–P4) sind grün und gemeinsame Dateien (env.py, train_rl.py, eval_rl.py) wurden seriell/konfliktfrei koordiniert.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in rl_trader/runs/v7c_* ohne bestehende Runs zu überschreiben.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V, Diagnose zur Wirkung der Kombination sowie Vergleich gegen V7A, V7B und v6_mid_base sind dokumentiert.
- Push und Telegram-Meldung via tools/telegram_send.py sind nach Abschluss erfolgt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests (A15) und die
ergänzenden Tests aus A16/A17 sind Abnahmekriterium; A18 ergänzt Kombinations- und
Integrations-Tests für das Zusammenspiel von Gate (V7A) und Break-Even/Trail (V7B).

- **Regression (P1):** `cd rl_trader && python -m pytest -q` grün (Baseline 89 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei; P0-Golden unverändert
  (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0);
  `lev_gate=False, be_trail=False` bit-identisch.
- **Env V7A (P2):** `rl_trader/tests/test_env_v7.py` T7A.1–T7A.10 grün.
- **Env V7B (P2):** `rl_trader/tests/test_env_v7.py` T7B.1–T7B.14 grün.
- **Env kombiniert (P2):** `rl_trader/tests/test_env_v7.py` A18.T1–A18.T8 grün:
  - A18.T1 `combined_downgrade_arms_be`: Default-Gate stuft einen 80x-Einstieg auf
    60x herab (`lev_gated=True`, `requested_cert_idx=3`, `cert_idx=2`); bei 50 %
    Mid-Fortschritt armiert BE (`be_armed=True`, `be_armed_count=1`); Log-Felder
    `requested_leverage=80.0`, `leverage=60.0`, `lev_gated=True`, `be_armed=True`.
  - A18.T2 `combined_be_stop_uses_effective_leverage`: Der Break-Even-Stopp des
    herabgestuften Trades entspricht `be_stop_price(..., leverage=60.0, ...)`,
    nicht dem angefragten 80x-Level (und unterscheidet sich vom 80x-Only-Stopp).
  - A18.T3 `combined_blocked_entry_no_be`: `gate_fallback_certs=()` blockiert den
    80x-Einstieg (`lev_blocked=1`, keine Position, leeres `trade_log`);
    `be_armed_count=0`, `be_stop_count=0`, `trail_updates=0`.
  - A18.T4 `combined_mid_target_precedence`: Bei Erreichen des Mid-Targets in
    derselben Bar schließt `exit_reason="mid_target"`, `be_armed=False`,
    `be_stop_count=0`; `lev_gated` kann dennoch `True` sein (Gate wirkt beim Einstieg).
  - A18.T5 `combined_ko_precedence`: KO und BE-Stopp in derselben Bar →
    `exit_reason="knockout"`, `be_stop_hit=False`, `be_armed=True`,
    `ko_count=1`, `be_stop_count=0`.
  - A18.T6 `combined_trail_monotonicity`: Nach dem Arming steigt/fällt der Trail
    monoton in Gewinnrichtung, bleibt geklemmt auf den Kurs, `trail_updates>0`;
    beobachtet auf einem herabgestuften (60x) Trade.
  - A18.T7 `combined_reset_clears_all_counters`: `reset()` setzt `lev_gated`,
    `lev_blocked`, `be_armed_count`, `be_stop_count`, `trail_updates` sowie
    `entry_requested_*`/`entry_lev_gated`/`be_active`/`be_stop` auf 0/False zurück.
  - A18.T8 `combined_legacy_bit_identity`: `lev_gate=False, be_trail=False`
    reproduziert P0-Golden (`9a98563646d172db456409c3d37c7c53b53af2ee`,
    170 Trades, Net −3606.23); `_resolve_lev_gate` neutral; kein `be_stop`.
- **A16/A17-Ergänzungen (P2):** `A16.T1–A16.T3` und `A17.T1–A17.T4` grün.
- **Train-Wiring (P3):** `rl_trader/tests/test_train_rl_v7.py` T71–T76 grün.
  Ergänzend A18.T9: Smoke `--variant v7c` schreibt `checkpoint.pt`, `train_meta.json`,
  `learning_curve.csv/.png`, `training_run.log`; `checkpoint["config"]` und
  `train_meta["config"]` enthalten `variant="v7c"`, `lev_gate=True`, `be_trail=True`,
  `gate_min_ko_atr=1.0`, `gate_max_atr_pct=0.8`, `gate_max_dist_atr=3.0`,
  `gate_fallback_certs=[60,30]`, `be_trigger_progress=0.5`,
  `be_fee_cover_usd=20.0`, `trail_atr=1.0`.
- **Eval-Wiring (P4):** `rl_trader/tests/test_eval_v7.py` T81–T87 grün.
  Ergänzend A18.T10–A18.T11:
  - A18.T10 `combined_eval_flags_and_report`: Eval mit beiden Flags `True` übernimmt
    alle Gate- und BE-Schwellen aus dem Checkpoint; `eval_metrics.json` weist
    `lev_gate=True`, `be_trail=True` und alle V7-Felder aus; `eval_report.md`
    enthält `- V7 gate:`, `- V7 break-even:` und `V7 Gate/BE`.
  - A18.T11 `combined_aggregate_both_counters`: In einem kombinierten Lauf sind
    `lev_gated>0` und `be_stop_count>0` gleichzeitig im Gesamt- und je Ticker/Timeframe-
    Aggregat vorhanden; Raten über alle Trades; `beStop`-Spalte erscheint bei Treffern.
- **Smoke Training (P5):** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4
  --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **Smoke Eval (P6):** `eval_rl.py` auf synthetischer Serie erzeugt
  `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`,
  `trades_*`, `per_series_*`.
- **Ausführung (P5/P6):** Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order)
  schreibt Artefakte unter `rl_trader/runs/v7c_v6mid_1h` und lässt bestehende
  Runs unangetastet (Run-Overwrite-Guard, A18.T12).
- **A18.T12 `combined_run_overwrite_guard`:** Vorhandenes `checkpoint.pt` in
  `runs/v7c_v6mid_1h` bricht ohne `--allow-run-overwrite` mit `FileExistsError` ab.

# Kontext

- User Story: [Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.](Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.)
- Basis: v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`), BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42. V7C = `lev_gate=True` + `be_trail=True` (Variant `v7c`).
- Implementierung vorhanden in `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`; V7C nutzt dieselben Flags wie V7A+V7B.
- Diagnoseziel: V7C liegt in `rl_trader/reports/v7_variants_1h.md` metrisch auf V7A-Niveau (OOT +7.67 % / 2300 $ / MaxDD 8.56 % / 70 KOs; BE-Stops 43). Zu prüfen sind:
  1. ob die V7A-Referenzläufe tatsächlich `be_trail=False` hatten (Checkpoint-Config),
  2. ob V7C-Training/Eval `be_trail=True` durchgängig laden und anwenden,
  3. ob BE-Arming bei herabgestuften (60x/30x) Trades seltener auslöst (Mid-Fortschritt, `mid_target_active`),
  4. ob Gate-Downgrades die BE-Stopp-Level so verschieben, dass Treffer ausbleiben,
  5. ob der Report aus A15 stale/inkonsistent ist und durch den A18-Lauf ersetzt werden muss.
- Koordination: `env.py` wird seriell bearbeitet (A16/A17 laufen; keine parallelen Env-Änderungen). Tests in `test_env_v7.py` werden additiv ergänzt, bestehende T7A/T7B-Tests bleiben unverändert.
- Daten verfügbar; Tests 89 passed.

# Betroffene Dateien

- `rl_trader/env.py` (Kombinationspfad Gate+BE/Trail; seriell zu A16/A17; evtl. Diagnose-Fixes)
- `rl_trader/train_rl.py` (V7C-Preset/Flags, Smoke/Ausführung)
- `rl_trader/eval_rl.py` (V7-Metriken, CSV/Report-Erweiterung, kombinierte Auswertung)
- `rl_trader/mid_targets.py` (Basis V6-Mitte, read-only)
- `rl_trader/tests/test_env_v7.py`, `rl_trader/tests/test_train_rl_v7.py`,
  `rl_trader/tests/test_eval_v7.py` (Regression + A18.T1–A18.T12)
- `rl_trader/runs/v7c_v6mid_1h` (neu, Train-/Eval-Artefakte)
- `rl_trader/reports/v7_variants_1h.md` (V7C-Abschnitt + Diagnose aktualisieren)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Eintrag V7C isoliert/kombiniert)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a18-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md`
- `tools/telegram_send.py` (Abschluss-Meldung)

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A18 (Kombination V7A+V7B). Code-Basis aus A15 ist
vorhanden; A18 verifiziert das Zusammenspiel, führt isoliert/kombiniert aus und
dokumentiert die Diagnose, warum V7C bisher auf V7A-Niveau liegt. Pakete
A18.001–A18.008:

- **A18.001 Baseline-Freeze / Regression (P1)** — keine Prod-Code-Änderung.
  - Testfälle: `pytest rl_trader/tests -q` (89 passed), `py_compile`, P0-Golden.
  - Dateien: Tests only.
  - AK: Suite grün, Golden-Signatur unverändert; beide Flags aus reproduzieren P0.
- **A18.002 V7C Env-Kombination (P2)** — Verifikation der bestehenden Implementierung
  und Kombinations-Tests.
  - Testfälle: A18.T1–A18.T8 (s. Testfälle); Gate-Downgrade → BE-Arming,
    effektiver Hebel im BE-Stopp, Blockade verhindert BE, Mid-/KO-Vorrang, Trail,
    Reset, Legacy-Bit-Identität.
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`.
  - AK: 8+ kombinierte Tests grün; Zähler konsistent; keine Regression der T7A/T7B-Tests.
- **A18.003 Train-Wiring V7C (P3)** — Verifikation der Preset-/Flag-Auflösung.
  - Testfälle: T71–T76; A18.T9; Smoke `--variant v7c`.
  - Dateien: `rl_trader/train_rl.py`, `rl_trader/tests/test_train_rl_v7.py`.
  - AK: Smoke-Artefakte vorhanden; Checkpoint/Meta enthält beide Flag-Sets und Schwellen.
- **A18.004 Eval-Wiring V7C (P4)** — Verifikation der Metriken/Reports.
  - Testfälle: T81–T87; A18.T10–A18.T11.
  - Dateien: `rl_trader/eval_rl.py`, `rl_trader/tests/test_eval_v7.py`.
  - AK: `lev_gate`/`be_trail` True in Metriken/CSV/Report; kombinierte Zähler
    (Gate + BE) in Aggregaten; `beStop`-Spalte bei Treffern.
- **A18.005 Diagnose-Integration (P4/P5)** — gezielte Szenarien und Gegenüberstellung.
  - Testfälle: A18.T1–A18.T8 auf herabgestuften Trades; Vergleich V7C vs. V7A
    (BE-Stops, Trail-Updates, `mid_target_active`-Rate, Hebelverteilung).
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`,
    `rl_trader/reports/v7_variants_1h.md`.
  - AK: Diagnosebefunde dokumentiert; entweder nachgewiesen, dass BE in V7C wirkt,
    oder konkreter Code-/Config-Fehler identifiziert und behoben.
- **A18.006 Isoliertes Training (P5)** — V7C auf Basis von v6_mid_base.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v7c_v6mid_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only --variant v7c \\
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \\
      --be-fee-cover-usd 20 --trail-atr 1.0 \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v7c_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Run-Overwrite-Guard
    verhindert Überschreiben (A18.T12).
- **A18.007 Evaluierung (P6)** — Gesamt + AAPL/NVDA/MSFT.
  - Befehl: `python eval_rl.py --run-name v7c_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v7c_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees,
    Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe;
    `lev_gated`/`lev_blocked`/`lev_gated_rate` und
    `be_armed_count`/`be_stop_count`/`be_stop_rate`/`trail_updates` in Aggregaten;
    Vergleich gegen V7A, V7B und v6_mid_base.
- **A18.008 Dokumentation, KB, Push & Telegram (P7)**
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `wissen/features/f13-rl-v7-varianten.md`,
    `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a18-...md`.
  - AK: V7C-Kombinationsergebnis + Fehler-/Regime-Notiz (NVDA, GOOG, V) +
    Diagnose (warum bisher auf V7A-Niveau) + Vergleich vs. V7A/V7B/v6_mid_base
    dokumentiert; Push nach GitHub; Telegram-Meldung via `tools/telegram_send.py`.

**Wellen / Reihenfolge:** W1 = A18.001 ∥ A18.002 ∥ A18.003 ∥ A18.004 (reine
Verifikation, keine Dateikonflikte außer Tests — seriell ausführen, falls
gleiche Testdateien). W2 = A18.005 (Diagnose-Integration, kritischer Pfad für die
Erklärung des V7A-Niveaus). W3 = A18.006 (Training, kritischer Pfad). W4 = A18.007
(Eval). W5 = A18.008 (Doku/Push/Telegram).

**Kritischer Pfad:** A18.001 → A18.005 → A18.006 → A18.007 → A18.008.

**Design-Entscheidungen (A18):**
- D1: V7C = `lev_gate=True` + `be_trail=True` (beide Mechanismen aktiv, keine
  gegenseitige Abschaltung).
- D2: Schwellen aus A15-Kalibrierung für beide Teile: Gate 1.0/0.8/3.0
  (Fallback 60→30), BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR.
- D3: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`,
  1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42).
- D4: Neuer Run-Name `v7c_v6mid_1h` (kein Overwrite bestehender Runs).
- D5: Metriken wie A15 (Gesamt + je Ticker/Timeframe, V7-Gate- und V7-BE-Zähler).
- D6: Kombinations-Tests dürfen bestehende T7A/T7B-Tests nicht verändern; Env-Änderungen
  nur seriell zu A16/A17.
- D7: Diagnose zuerst auf Code-/Config-Ebene (Checkpoint-Flags, Env-Zähler), erst dann
  Training neu starten.

**Risiken:** Schwellen zu streng → Ertrag bricht ein (bereits in A15 beobachtet:
OOT +7.67 % vs. +11.93 %); BE zu früh → Fee-Frass; Intrabar-Ambiguität (KO vor
BE-Stopp); obs_dim-Bruch; gemeinsame Datei env.py → seriell; Runs überschreiben →
Guard; stale Report-Zahlen aus A15; Daten-Root fehlt in dieser Umgebung → Training/Eval
nur dort, wo `raw_data`/`prepared_data` verfügbar sind.

# Ergebnisse

## 2026-11-29 coder — A18 abgeschlossen

- **Tests:** 101 passed (Baseline 89 + A18.T1–T12). py_compile env.py/train_rl.py/eval_rl.py fehlerfrei. P0-Golden unverändert.
- **Run:** `rl_trader/runs/v7c_v6mid_1h` (Train 100 Iter, Seed 42; Eval val/test/oot). Artefakte vollständig; Overwrite-Guard verifiziert (A18.T12).
- **Checkpoint-Config:** `variant="v7c"`, `lev_gate=True`, `be_trail=True`, Gate 1.0/0.8/3.0, Fallback [60,30], BE Trigger 0.5, Cover 20 $, Trail 1.0 ATR.
- **Eval-Metriken (rl_agent):**
  - Val: Return +0.86 %, MaxDD 3.05 %, Trades 45, Win 53.3 %, KOs 7 (15.6 %), Net +514 $, BE-Stops 13, Lev-Gated 32.
  - Test: Return -0.99 %, MaxDD 4.91 %, Trades 57, Win 50.9 %, KOs 9 (15.8 %), Net -596 $, BE-Stops 20, Lev-Gated 48.
  - OOT (AAPL,NVDA,MSFT): Return +6.03 %, MaxDD 8.32 %, Trades 147, Win 42.2 %, KOs 62 (42.2 %), Net +1809 $, BE-Stops 32, Lev-Gated 114, BE-Arming 53.
- **Diagnose:** Beide Mechanismen wirken (lev_gated 114, be_stop_count 32 gleichzeitig in Aggregaten), aber BE/Trail trunciert MSFT-Gewinner (Net +820 $ vs. V7A +2141 $); KOs sinken nicht (42.2 % vs. V7A 36.5 %). A15-Report-Zahlen (V7C = V7A) waren stale/inkonsistent und durch A18 ersetzt.
- **Doku:** `rl_trader/reports/v7_variants_1h.md` Abschnitt 9; `wissen/features/f13-rl-v7-varianten.md`, `wissen/entscheidungen/log.md`, `wissen/log.md` aktualisiert.
- **Push/Telegram:** Git-Push erfolgt (Commit 64cecb1); Telegram nicht gesendet (keine config.json).
