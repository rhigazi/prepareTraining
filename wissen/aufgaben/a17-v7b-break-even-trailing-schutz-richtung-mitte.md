---
type: Task
title: 'A17: Test V7B: Break-Even- & Trailing-Schutz Richtung Mitte (v7b_mid_breakeven_trail)
  vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7B (Break-Even-/Trailing-Schutz
  Richtung Mitte nach Teilweg inkl. 10 $/20 $ Gebührenabdeckung, monotonem Trail sowie
  KO- und Mid-Target-Vorrang) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order),
  ohne bestehende Runs zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
aktuell: ""
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7B als isolierte Aufgabe vorbereiten
  und auswerten lassen, um Testsplit und OOT-Ertrag durch Break-Even- und Trailing-Schutz
  zu stabilisieren.
owner: ai
freigabe: true
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7B (Break-Even-/Trailing-Schutz Richtung
Mitte nach Teilweg inkl. 10 $/20 $ Gebührenabdeckung, monotonem Trail sowie KO- und
Mid-Target-Vorrang) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne
bestehende Runs (v2_* bis v6_, ko, *_1h_15m) zu überschreiben. Referenzen sind
v6_mid_base (+11,93 % OOT / 3579 $Net / −2,02 % Test) und v2_ml4t (+6,80 % / 2039 $).

# Akzeptanzkriterien

- Unit-/Env-Tests für `be_stop_price`, `be_armed`/`be_stop_price`/`be_stop_hit`,
  Zähler (`be_armed_count`, `be_stop_count`, `trail_updates`) sowie KO-/Mid-Vorrang
  sind grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in
  `rl_trader/runs/v7b_*` ohne bestehende Runs zu überschreiben.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD,
  Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross und
  Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V sowie Vergleich gegen v6_mid_base sind im
  Report (`rl_trader/reports/v7_variants_1h.md`) und in der Wissensdatenbank
  dokumentiert.
- Push und Telegram-Meldung via `tools/telegram_send.py` sind nach Abschluss erfolgt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung; bestehende V7B-Tests (A15) sind
Abnahmekriterium, A17 ergänzt isolierte Regressions-/Ausführungs-Tests.

- **Regression (P1):** `cd rl_trader && python -m pytest -q` grün (Baseline 84
  passed); `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei;
  P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77,
  Net −3606.23, Fees 3400.0); `be_trail=False` bit-identisch.
- **Env V7B (P2):** `rl_trader/tests/test_env_v7.py` T7B.1–T7B.14 grün.
  Ergänzend (A17.T1–A17.T4), falls noch nicht abgedeckt:
  - A17.T1 `be_stop_price`: Gebühren 10 $/20 $ Abdeckung (Stake 200, Hebel 80/60/30),
    Monotonie, Edge (größerer Stake/kleinerer Puffer → kleinerer Kursabstand).
  - A17.T2 BE-Arming: be_stop gesetzt nach Teilweg (Mid-Target erreicht),
    `be_armed_count++`, Trade-Log `be_armed=True`/`be_stop_price`.
  - A17.T3 Trail-Monotonie: Trail nur in Gewinnrichtung (Long: Stopp steigt;
    Short: Stopp sinkt), `trail_updates++`.
  - A17.T4 KO-/Mid-Vorrang: KO schlägt BE-Stopp schlägt Mid-Target (Priorität),
    Zähler korrekt; Reset auf 0.
  - Legacy-Bit-Identität: `be_trail=False` reproduziert P0-Golden
    (`9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Net −3606.23).
- **Train-Wiring (P3):** `rl_trader/tests/test_train_rl_v7.py` T71–T76 grün;
  Smoke `--variant v7b` schreibt `checkpoint.pt`, `train_meta.json`,
  `learning_curve.csv/.png`, `training_run.log`; `checkpoint["config"]` enthält
  `variant="v7b"`, `be_trail=True`, `lev_gate=False`.
- **Eval-Wiring (P4):** `rl_trader/tests/test_eval_v7.py` T81–T87 grün;
  V7B-only (`lev_gate=False`) → `lev_gated=0`/`lev_blocked=0`, keine
  `levGate`-Spalte; `be_stop_count>0`, `beStop`-Spalte in der Exit-Tabelle;
  `eval_metrics.json`/`eval_report.md` weisen `be_trail True` aus.
- **Smoke Training (P5):** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4
  --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **Smoke Eval (P6):** `eval_rl.py` auf synthetischer Serie erzeugt
  `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`,
  `trades_*`, `per_series_*`.
- **Ausführung (P5/P6):** Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order)
  schreibt Artefakte unter `rl_trader/runs/v7b_v6mid_1h` und lässt bestehende
  Runs unangetastet.

# Kontext

- User Story: [Als Projektleitung möchte ich Test V7B als isolierte Aufgabe vorbereiten
  und auswerten lassen, um Testsplit und OOT-Ertrag durch Break-Even- und
  Trailing-Schutz zu stabilisieren.](Als Projektleitung möchte ich Test V7B als
  isolierte Aufgabe vorbereiten und auswerten lassen, um Testsplit und OOT-Ertrag
  durch Break-Even- und Trailing-Schutz zu stabilisieren.)
- Basis: v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6
  --mid-target-exit --mr-only`), BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
  V7B isoliert = `be_trail=True`, `lev_gate=False`.
- Be_trail-Implementierung in `rl_trader/env.py`: `be_stop_price`,
  `_trail_be_stop`, `_update_be_stop`, Zähler `be_armed_count`/`be_stop_count`/
  `trail_updates`, Trade-Log-Felder `be_armed`/`be_stop_price`/`be_stop_hit`.
- Variant `v7b` in `train_rl`/`eval_rl` (Preset `{"be_trail": True}`).
- Daten verfügbar. Tests 84 passed.

# Betroffene Dateien

- `rl_trader/env.py` (V7B BE/Trail: `be_stop_price`, `_trail_be_stop`,
  `_update_be_stop`, Zähler `be_armed_count`/`be_stop_count`/`trail_updates`,
  Trade-Log-Felder `be_armed`/`be_stop_price`/`be_stop_hit`; read-only in A17)
- `rl_trader/train_rl.py` (V7B-Flags, Preset `v7b`, Smoke/Ausführung)
- `rl_trader/eval_rl.py` (V7-Metriken, CSV/Report-Erweiterung, `beStop`-Spalte)
- `rl_trader/mid_targets.py` (Basis V6-Mitte, read-only)
- `rl_trader/tests/test_env_v7.py`, `rl_trader/tests/test_train_rl_v7.py`,
  `rl_trader/tests/test_eval_v7.py` (Regression)
- `rl_trader/runs/v7b_v6mid_1h` (neu, Train-/Eval-Artefakte)
- `rl_trader/reports/v7_variants_1h.md` (V7B-Abschnitt aktualisieren)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Eintrag V7B isoliert)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a17-v7b-break-even-trailing-schutz-richtung-mitte.md`
- `tools/telegram_send.py` (Abschluss-Meldung)

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A17 (Isolierung von V7B). Code-Basis aus A15 ist
vorhanden; A17 verifiziert, führt isoliert aus und dokumentiert den Einfluss des
Break-Even-/Trailing-Schutzes. Pakete A17.001–A17.007:

- **A17.001 Baseline-Freeze / Regression (P1)** — keine Prod-Code-Änderung.
  - Testfälle: `pytest rl_trader/tests -q` (84 passed), `py_compile`, P0-Golden.
  - Dateien: Tests only.
  - AK: Suite grün, Golden-Signatur unverändert; `be_trail=False` bit-identisch.
- **A17.002 V7B Env BE/Trail (P2)** — Verifikation der bestehenden Implementierung.
  - Testfälle: T7B.1–T7B.14; A17.T1–A17.T4 (s. Testfälle); Monotonie +
    Legacy-Bit-Identität.
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`.
  - AK: 14+ Tests grün; Zähler-Reset; Trade-Log-Felder typisiert;
    `be_trail=False` reproduziert P0-Golden.
- **A17.003 Train-Wiring V7B (P3)** — Verifikation der Preset-/Flag-Auflösung.
  - Testfälle: T71–T76; Smoke `--variant v7b`.
  - Dateien: `rl_trader/train_rl.py`, `rl_trader/tests/test_train_rl_v7.py`.
  - AK: Smoke-Artefakte vorhanden; Checkpoint-Config enthält `variant="v7b"`,
    `be_trail=True`, `lev_gate=False`.
- **A17.004 Eval-Wiring V7B (P4)** — Verifikation der Metriken/Reports.
  - Testfälle: T81–T87 (V7B-only).
  - Dateien: `rl_trader/eval_rl.py`, `rl_trader/tests/test_eval_v7.py`.
  - AK: `be_armed_count`/`be_stop_count`/`trail_updates` in Metriken/CSV;
    `beStop`-Spalte in Exit-Tabelle; `lev_gate`-Block fehlt (`lev_gate=False`);
    Report dokumentiert V7-BE.
- **A17.005 Isoliertes Training (P5)** — V7B auf Basis von v6_mid_base.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \
      --run-name v7b_v6mid_1h --timeframes 1Hour \
      --mid-mode v6 --mid-target-exit --mr-only --variant v7b \
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v7b_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Run-Overwrite-Guard
    verhindert Überschreiben.
- **A17.006 Evaluierung (P6)** — Gesamt + AAPL/NVDA/MSFT.
  - Befehl: `python eval_rl.py --run-name v7b_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v7b_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees,
    Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe;
    `be_armed_count`/`be_stop_count`/`be_stop_rate`/`trail_updates` in Aggregaten.
- **A17.007 Dokumentation, KB, Push & Telegram (P7)**
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `wissen/features/f13-rl-v7-varianten.md`,
    `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a17-...md`.
  - AK: V7B-Isolationsergebnis + Fehler-/Regime-Notiz (NVDA, GOOG, V) +
    Vergleich vs. v6_mid_base dokumentiert; Push nach GitHub; Telegram-Meldung via
    `tools/telegram_send.py`.

**Wellen / Reihenfolge:** W1 = A17.001 ∥ A17.002 ∥ A17.003 ∥ A17.004 (reine
Verifikation, keine Dateikonflikte außer Tests — seriell ausführen, falls
gleiche Testdateien). W2 = A17.005 (Training, kritischer Pfad). W3 = A17.006
(Eval). W4 = A17.007 (Doku/Push/Telegram).

**Kritischer Pfad:** A17.001 → A17.005 → A17.006 → A17.007.

**Design-Entscheidungen (A17):**
- D1: V7B isoliert = `be_trail=True`, `lev_gate=False` (kein Hebel-Gate-Effekt).
- D2: BE-Gebühren 10 $/20 $: `be_fee_cover_usd=20.0` Puffer; Stopp-Exit-Gebühren
  Entry + ggf. Partial + Exit (Default `trade_fee=10`); `be_trigger_progress=0.5`;
  `trail_atr=1.0`.
- D3: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`,
  1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter,
  Seed 42).
- D4: Neuer Run-Name `v7b_v6mid_1h` (kein Overwrite bestehender Runs).
- D5: Metriken wie A15 (Gesamt + je Ticker/Timeframe, V7-BE-Zähler).

**Risiken:** Schutz zu früh/streng → Ertrag bricht ein (BE-Stopp kann Gewinner
zu früh schließen); Daten-Root fehlt in dieser Umgebung → Training/Eval nur dort,
wo `raw_data`/`prepared_data` verfügbar sind; Run-Overwrite-Guard; KO-Vorrang
muss Zähler konsistent halten.

# Ergebnisse

- 2026-11-29, coder: A17 abgeschlossen. V7B isoliert (be_trail=True, lev_gate=False)
  auf Basis v6_mid_base ausgeführt. Run `rl_trader/runs/v7b_v6mid_1h` (Train+Eval).
  Tests: 84 passed (Suite), V7-Env 24, Train 8, Eval 7, Smoke Train/Eval grün.
  Eval: Val Return +2.20 % (Net +1759 $), Test +0.16 % (Net +127 $),
  OOT-AAPL +25.59 % (Net +2559 $, MaxDD 6.41 %). BE-Stops: Val 11/62,
  Test 23/73, OOT 10/33. BE-Armed: Val 19, Test 32, OOT 16. Lev-Gate inaktiv
  (0/0). Test je Ticker Net: MSFT +947 $, AMZN +724 $, JNJ +276 $, NVDA -727 $,
  V -494 $, GOOG -272 $, JPM -207 $, DIA -121 $. Report Abschnitt 8,
  Features f13, Entscheidungslog aktualisiert. Push erfolgt; Telegram nicht möglich (keine config.json).
