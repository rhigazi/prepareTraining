---
type: Task
title: 'A20: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)
  auf Basis von v6_mid_base (1Hour)'
description: Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate
  V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml…
task_status: geplant
phase: 2 Planung
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten
  und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing
  zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.
owner: ai
freigabe: false
aktuell: "PM: Planung abgeschlossen, Freigabe ausstehend"
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner rl_trader/runs/v7c_, ohne bestehende Runs (v2_ bis v7b_, ko, *_1h_15m) zu überschreiben. Dabei soll insbesondere geklärt werden, wie Gate-Downgrades (z. B. 60x) und BE/Trail-Exits zusammenspielen und weshalb V7C im früheren Stand auf V7A-Niveau lag, während NVDA, GOOG und V im Blick bleiben.

# Akzeptanzkriterien

- Kombinations- und Integrations-Tests für das Zusammenspiel von Gate (lev_gate=True) und BE/Trail (be_trail=True) sowie Regression und Legacy-Bit-Identität sind grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte sauber in rl_trader/runs/v7c_* und lässt bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V, Diagnose zur Wirkung der Kombination sowie Vergleich gegen v6_mid_base, V7A und V7B sind im Report (rl_trader/reports/v7_variants_1h.md) und in der Wissensdatenbank dokumentiert.
- Push nach GitHub ist erfolgt und Telegram-Meldung via tools/telegram_send.py ist abgesetzt (oder fehlende config.json dokumentiert, falls noch nicht vorhanden).

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests (A15), die
ergänzenden Tests aus A16/A17/A18 sowie die A19-Analyse-Tests sind Abnahmekriterium;
A20 verifiziert die V7C-Kombination erneut (verbesserte Schwellen/Regime-Filter aus
A19 als Option) und ergänzt Kombinations-/Integrations-/Schwellen-Tests.

- **Regression (P1):** `cd rl_trader && python -m pytest -q` grün (Baseline 116 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py analyze_regime_atr.py`
  fehlerfrei; P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77,
  Net −3606.23, Fees 3400.0); `lev_gate=False, be_trail=False` bit-identisch;
  bestehende Runs unverändert (Checksummen).
- **Env V7A/V7B (P2):** `rl_trader/tests/test_env_v7.py` T7A.1–T7A.10 und
  T7B.1–T7B.14 grün (unverändert).
- **A16/A17/A18-Ergänzungen (P2):** A16.T1–T3, A17.T1–T4, A18.T1–T8 grün
  (unverändert, keine Regression).
- **Env kombiniert (P2):** `rl_trader/tests/test_env_v7.py` A20.T1–A20.T8 grün:
  - A20.T1 `combined_downgrade_arms_be`: Default-Gate stuft 80x auf 60x herab
    (`lev_gated=True`, `requested_cert_idx=3`, `cert_idx=2`); bei 50 % Mid-Fortschritt
    armiert BE (`be_armed=True`, `be_armed_count=1`); Log-Felder
    `requested_leverage=80.0`, `leverage=60.0`, `lev_gated=True`, `be_armed=True`.
  - A20.T2 `combined_be_stop_uses_effective_leverage`: BE-Stopp entspricht
    `be_stop_price(..., leverage=60.0, ...)`, nicht dem angefragten 80x-Level (und
    unterscheidet sich vom 80x-Only-Stopp).
  - A20.T3 `combined_blocked_entry_no_be`: `gate_fallback_certs=()` blockiert den
    80x-Einstieg (`lev_blocked=1`, keine Position, leeres `trade_log`);
    `be_armed_count=0`, `be_stop_count=0`, `trail_updates=0`.
  - A20.T4 `combined_mid_target_precedence`: Bei Erreichen des Mid-Targets in
    derselben Bar schließt `exit_reason="mid_target"`, `be_armed=False`,
    `be_stop_count=0`; `lev_gated` kann dennoch `True` sein (Gate wirkt beim Einstieg).
  - A20.T5 `combined_ko_precedence`: KO und BE-Stopp in derselben Bar →
    `exit_reason="knockout"`, `be_stop_hit=False`, `be_armed=True`,
    `ko_count=1`, `be_stop_count=0`.
  - A20.T6 `combined_trail_monotonicity`: Nach dem Arming steigt/fällt der Trail
    monoton in Gewinnrichtung, bleibt geklemmt auf den Kurs, `trail_updates>0`;
    beobachtet auf einem herabgestuften (60x) Trade.
  - A20.T7 `combined_reset_clears_all_counters`: `reset()` setzt `lev_gated`,
    `lev_blocked`, `be_armed_count`, `be_stop_count`, `trail_updates` sowie
    `entry_requested_*`/`entry_lev_gated`/`be_active`/`be_stop` auf 0/False zurück.
  - A20.T8 `combined_legacy_bit_identity`: `lev_gate=False, be_trail=False`
    reproduziert P0-Golden (`9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades,
    Net −3606.23); `_resolve_lev_gate` neutral; kein `be_stop`.
- **A19-Hypothesen-Tests (P2, optional/verbessert):** A20.T9
  `combined_improved_thresholds_gate` (verschärfte Schwellen `gate_max_atr_pct=0.6`,
  `gate_min_ko_atr=1.5`, `gate_max_dist_atr=2.5` reduzieren 80x-Nutzung gegenüber
  Default 1.0/0.8/3.0 auf synthetischer Serie; Zähler konsistent, keine Regression
  der T7A-Tests); A20.T10 `combined_be_faster_trigger` (`be_trigger_progress=0.33`,
  `trail_atr=0.75`, `be_fee_cover_usd=30.0` armiert früher und trailt enger; Zähler
  konsistent); A20.T11 `combined_ticker_regime_filter` (ticker-spezifischer
  Regime-Filter für NVDA/V cappt Hebel auf 60x bei `atr_pct>0.6` bzw. begrenzt
  Short-`dist80` auf 4.0; Env-State/Reset konsistent) — **nur falls PM die
  Regime-Filter-Erweiterung freigibt**, andernfalls als „nicht umgesetzt“
  dokumentieren und Tests skippen (mit Begründung).
- **Train-Wiring (P3):** `rl_trader/tests/test_train_rl_v7.py` T71–T76 grün.
  Ergänzend A20.T12: Smoke `--variant v7c` (Standard-Schwellen) schreibt
  `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`;
  `checkpoint["config"]` und `train_meta["config"]` enthalten `variant="v7c"`,
  `lev_gate=True`, `be_trail=True` sowie die jeweils verwendeten Schwellen.
- **Eval-Wiring (P4):** `rl_trader/tests/test_eval_v7.py` T81–T87 grün.
  Ergänzend A20.T13–A20.T14:
  - A20.T13 `combined_eval_flags_and_report`: Eval mit beiden Flags `True` übernimmt
    alle Gate- und BE-Schwellen aus dem Checkpoint; `eval_metrics.json` weist
    `lev_gate=True`, `be_trail=True` und alle V7-Felder aus; `eval_report.md`
    enthält `- V7 gate:`, `- V7 break-even:` und `V7 Gate/BE`.
  - A20.T14 `combined_aggregate_both_counters`: In einem kombinierten Lauf sind
    `lev_gated>0` und `be_stop_count>0` gleichzeitig im Gesamt- und je
    Ticker/Timeframe-Aggregat vorhanden; Raten über alle Trades; `beStop`-Spalte
    erscheint bei Treffern.
- **Smoke Training (P5):** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4
  --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **Smoke Eval (P6):** `eval_rl.py` auf synthetischer Serie erzeugt
  `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`,
  `trades_*`, `per_series_*`.
- **Ausführung (P5/P6):** Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order)
  schreibt Artefakte unter `rl_trader/runs/v7c_v6mid_1h_v2` und lässt bestehende
  Runs unangetastet (Run-Overwrite-Guard, A20.T15).
- **A20.T15 `combined_run_overwrite_guard`:** Vorhandenes `checkpoint.pt` in
  `runs/v7c_v6mid_1h_v2` bricht ohne `--allow-run-overwrite` mit `FileExistsError`
  ab.
- **A19-Analyse (P0):** `rl_trader/tests/test_analyze_regime_atr.py` (15 passed)
  bleibt grün; `analyze_regime_atr.py` wird nur lesend genutzt (read-only) für die
  NVDA/V/GOOG-Regime-Notiz.
# Kontext

- User Story: [Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.](Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.)

# Betroffene Dateien

- `rl_trader/env.py` (Kombinationspfad Gate+BE/Trail; ggf. verbesserte Schwellen/
  Regime-Filter aus A19 — nur nach PM-Freigabe; seriell zu A16/A17/A18)
- `rl_trader/train_rl.py` (V7C-Preset/Flags, Smoke/Ausführung, Schwellen-Parameter)
- `rl_trader/eval_rl.py` (V7-Metriken, CSV/Report-Erweiterung, kombinierte Auswertung)
- `rl_trader/mid_targets.py` (Basis V6-Mitte, read-only)
- `rl_trader/analyze_regime_atr.py` (read-only Eingabe für NVDA/V/GOOG-Regime-Notiz)
- `rl_trader/tests/test_env_v7.py`, `rl_trader/tests/test_train_rl_v7.py`,
  `rl_trader/tests/test_eval_v7.py`, `rl_trader/tests/test_analyze_regime_atr.py`
  (Regression + A20.T1–A20.T15)
- `rl_trader/runs/v7c_v6mid_1h_v2` (neu, Train-/Eval-Artefakte; bestehende
  `v7c_v6mid_1h` bleibt unangetastet)
- `rl_trader/reports/v7_variants_1h.md` (V7C-Abschnitt + Diagnose + Vergleich
  aktualisieren)
- `rl_trader/reports/v7_regime_atr_nvda_v.md` (read-only Referenz; ggf. A20-Notiz)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Eintrag V7C verbessert/kombiniert)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a20-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md`
- `tools/telegram_send.py` (Abschluss-Meldung)
# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A20 (V7C-Kombination, verbesserte Iteration auf Basis
von A18/A19). Code-Basis aus A15/A18 ist vorhanden; A20 verifiziert das
Zusammenspiel erneut, prüft die A19-Schwellen-/Regime-Hypothesen und führt
isoliert/kombiniert aus. Pakete A20.001–A20.009:

- **A20.001 Baseline-Freeze / Regression (P1)** — keine Prod-Code-Änderung.
  - Testfälle: `pytest rl_trader/tests -q` (116 passed), `py_compile`, P0-Golden,
    A19-Tests (15 passed); Checksummen der genutzten Run-Verzeichnisse.
  - Dateien: Tests only / Doku.
  - AK: Suite grün, Golden-Signatur unverändert; beide Flags aus reproduzieren P0;
    Runs unverändert.

- **A20.002 V7C Env-Kombination (P2)** — Verifikation der bestehenden Implementierung
  und Kombinations-Tests.
  - Testfälle: A20.T1–A20.T8 (s. Testfälle); Gate-Downgrade → BE-Arming,
    effektiver Hebel im BE-Stopp, Blockade verhindert BE, Mid-/KO-Vorrang, Trail,
    Reset, Legacy-Bit-Identität.
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`.
  - AK: 8+ kombinierte Tests grün; Zähler konsistent; keine Regression der
    T7A/T7B/A18-Tests.

- **A20.003 Train-Wiring V7C (P3)** — Verifikation der Preset-/Flag-Auflösung.
  - Testfälle: T71–T76; A20.T12; Smoke `--variant v7c`.
  - Dateien: `rl_trader/train_rl.py`, `rl_trader/tests/test_train_rl_v7.py`.
  - AK: Smoke-Artefakte vorhanden; Checkpoint/Meta enthält beide Flag-Sets und
    Schwellen.

- **A20.004 Eval-Wiring V7C (P4)** — Verifikation der Metriken/Reports.
  - Testfälle: T81–T87; A20.T13–A20.T14.
  - Dateien: `rl_trader/eval_rl.py`, `rl_trader/tests/test_eval_v7.py`.
  - AK: `lev_gate`/`be_trail` True in Metriken/CSV/Report; kombinierte Zähler
    (Gate + BE) in Aggregaten; `beStop`-Spalte bei Treffern.

- **A20.005 Diagnose-Integration & A19-Hypothesen (P4/P5)** — gezielte Szenarien,
  Gegenüberstellung und optionale Schwellen-/Regime-Filter-Tests.
  - Testfälle: A20.T1–A20.T8 auf herabgestuften Trades; A20.T9–A20.T11 (nur nach
    PM-Freigabe der verbesserten Schwellen/Regime-Filter); Vergleich V7C vs. V7A
    (BE-Stops, Trail-Updates, `mid_target_active`-Rate, Hebelverteilung).
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`,
    `rl_trader/analyze_regime_atr.py` (read-only), `rl_trader/reports/v7_variants_1h.md`.
  - AK: Diagnosebefunde dokumentiert; entweder nachgewiesen, dass BE in V7C wirkt,
    oder konkreter Code-/Config-Fehler identifiziert und behoben; A19-Hypothesen
    (Gate 0.6/1.5/2.5, BE Trigger 0.33/Trail 0.75/Cover 30 $, ticker-spezifischer
    Regime-Filter) als Option dokumentiert.

- **A20.006 Isoliertes Training (P5)** — V7C auf Basis von v6_mid_base.
  - Befehl (Standard-Schwellen, wie A18):
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \
      --run-name v7c_v6mid_1h_v2 --timeframes 1Hour \
      --mid-mode v6 --mid-target-exit --mr-only --variant v7c \
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \
      --be-fee-cover-usd 20 --trail-atr 1.0 \
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \
      --position-size 200 --trade-fee 10
    ```
    Option (verbesserte Schwellen, nach PM-Freigabe):
    `--gate-min-ko-atr 1.5 --gate-max-atr-pct 0.6 --gate-max-dist-atr 2.5
    --be-fee-cover-usd 30 --trail-atr 0.75` (plus `--be-trigger-progress 0.33`,
    falls CLI unterstützt).
  - Dateien: `rl_trader/runs/v7c_v6mid_1h_v2` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Run-Overwrite-Guard
    verhindert Überschreiben (A20.T15).

- **A20.007 Evaluierung (P6)** — Gesamt + AAPL/NVDA/MSFT.
  - Befehl: `python eval_rl.py --run-name v7c_v6mid_1h_v2 --splits val,test,oot`
  - Dateien: `rl_trader/runs/v7c_v6mid_1h_v2/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees,
    Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe;
    `lev_gated`/`lev_blocked`/`lev_gated_rate` und
    `be_armed_count`/`be_stop_count`/`be_stop_rate`/`trail_updates` in Aggregaten;
    Vergleich gegen V7A, V7B und v6_mid_base.

- **A20.008 Dokumentation, KB, Push & Telegram (P7)**
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `wissen/features/f13-rl-v7-varianten.md`,
    `wissen/entscheidungen/log.md`, `wissen/log.md`,
    `wissen/aufgaben/a20-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md`.
  - AK: V7C-Kombinationsergebnis + Fehler-/Regime-Notiz (NVDA, GOOG, V) +
    Diagnose (warum bisher auf V7A-Niveau) + Vergleich vs. V7A/V7B/v6_mid_base
    dokumentiert; Push nach GitHub; Telegram-Meldung via `tools/telegram_send.py`.

- **A20.009 (optional, nach PM-Freigabe) Regime-Filter-Erweiterung (P5/P6)** —
  ticker-spezifischer Regime-Filter (NVDA Hebelcap 60x bei atr_pct>0.6; V
  Short-dist80-Limit 4.0; max_atr_pct 0.60, min_mr_room_atr 2.0). Tests A20.T11.
  Falls nicht freigegeben: als „nicht umgesetzt“ dokumentieren.

**Wellen / Reihenfolge:** W1 = A20.001 ∥ A20.002 ∥ A20.003 ∥ A20.004 (reine
Verifikation, keine Dateikonflikte außer Tests — seriell ausführen, falls
gleiche Testdateien). W2 = A20.005 (Diagnose-Integration, kritischer Pfad für
die Erklärung des V7A-Niveaus + optionale Schwellen). W3 = A20.006 (Training,
kritischer Pfad). W4 = A20.007 (Eval). W5 = A20.008 (Doku/Push/Telegram).
A20.009 (Regime-Filter) nur nach PM-Freigabe, parallel zu W2/W3.

**Kritischer Pfad:** A20.001 → A20.005 → A20.006 → A20.007 → A20.008.

**Design-Entscheidungen (A20):**
- D1: V7C = `lev_gate=True` + `be_trail=True` (beide Mechanismen aktiv, keine
  gegenseitige Abschaltung).
- D2: Standard-Schwellen aus A15-Kalibrierung für beide Teile: Gate 1.0/0.8/3.0
  (Fallback 60→30), BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR — als Baseline/
  Referenz für den Vergleich.
- D3: Verbesserte Schwellen aus A19 als Option: Gate 1.5/0.6/2.5, BE Cover 30 $,
  Trigger 0.33, Trail 0.75 ATR — nur nach PM-Freigabe (A20.005/A20.006).
- D4: Ticker-spezifischer Regime-Filter (NVDA/V) aus A19-H3 als Option
  (A20.009) — nur nach PM-Freigabe.
- D5: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`,
  1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter,
  Seed 42).
- D6: Neuer Run-Name `v7c_v6mid_1h_v2` (kein Overwrite bestehender Runs,
  insbesondere `v7c_v6mid_1h` aus A18).
- D7: Metriken wie A18 (Gesamt + je Ticker/Timeframe, V7-Gate- und V7-BE-Zähler).
- D8: Kombinations-Tests dürfen bestehende T7A/T7B/A18-Tests nicht verändern;
  Env-Änderungen nur seriell zu A16/A17/A18.
- D9: Diagnose zuerst auf Code-/Config-Ebene (Checkpoint-Flags, Env-Zähler), erst
  dann Training neu starten.

**Risiken:** Schwellen zu streng → Ertrag bricht ein (bereits in A15 beobachtet:
OOT +7.67 % vs. +11.93 %); BE zu früh → Fee-Frass; Intrabar-Ambiguität (KO vor
BE-Stopp); obs_dim-Bruch bei Regime-Filter-Erweiterung; gemeinsame Datei env.py →
seriell; Runs überschreiben → Guard; stale Report-Zahlen aus A15/A18; Daten-Root
fehlt in dieser Umgebung → Training/Eval nur dort, wo `raw_data`/`prepared_data`
verfügbar sind; A19-Hypothesen noch nicht empirisch validiert → Überanpassungs-
risiko (Val/Test).

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** Link 
> https://gemini.google.com/app/bdeca3faab8e5162
>
> baut auf A16 (Test V7A – Hebel- & Regime-Gate
