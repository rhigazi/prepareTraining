---
type: Task
title: 'A20: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)
  auf Basis von v6_mid_base (1Hour)'
description: Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate
  V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml…
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten
  und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing
  zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.
owner: ai
freigabe: true
aktuell: ""
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner rl_trader/runs/v7c_, ohne bestehende Runs (v2_ bis v7b_, ko, *_1h_15m) zu überschreiben. Dabei soll insbesondere geklärt werden, wie Gate-Downgrades (z. B. 60x) und BE/Trail-Exits zusammenspielen und weshalb V7C im früheren Stand auf V7A-Niveau lag, während NVDA, GOOG und V im Blick bleiben.

Scope A20 (freigegeben): nahezu identisch zum abgeschlossenen A18. Train-/Eval-Artefakte
existieren bereits unter `rl_trader/runs/v7c_v6mid_1h`. Schwerpunkt ist die Verifikation
(grüne Tests, Artefakt-Prüfung, Report/KB-Konsistenz, Push + Telegram), nicht ein
blinder Re-Run. Bestehender Run wird nicht überschrieben (Overwrite-Guard); bei Bedarf
nur mit `--allow-run-overwrite` (nicht empfohlen).

# Akzeptanzkriterien

- Kombinations- und Integrations-Tests für das Zusammenspiel von Gate (lev_gate=True) und BE/Trail (be_trail=True) sowie Regression und Legacy-Bit-Identität sind grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte sauber in rl_trader/runs/v7c_* und lässt bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V, Diagnose zur Wirkung der Kombination sowie Vergleich gegen v6_mid_base, V7A und V7B sind im Report (rl_trader/reports/v7_variants_1h.md) und in der Wissensdatenbank dokumentiert.
- Push nach GitHub ist erfolgt und Telegram-Meldung via tools/telegram_send.py ist abgesetzt (oder fehlende config.json dokumentiert, falls noch nicht vorhanden).

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung. Bestehende V7-Tests (A15), die
ergänzenden Tests aus A16/A17/A18 sowie die A19-Analyse-Tests sind Abnahmekriterium;
A20 verifiziert die V7C-Kombination auf Basis des vorhandenen Runs
(`rl_trader/runs/v7c_v6mid_1h`) und lässt bestehende Tests unverändert.

- **Regression (P0):** `cd rl_trader && python -m pytest -q` grün (Baseline 116 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py analyze_regime_atr.py`
  fehlerfrei; P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77,
  Net −3606.23, Fees 3400.0); `lev_gate=False, be_trail=False` bit-identisch;
  bestehende Runs unverändert (Checksummen).
- **Env V7A/V7B (P2):** `rl_trader/tests/test_env_v7.py` T7A.1–T7A.10 und
  T7B.1–T7B.14 grün (unverändert).
- **A16/A17/A18-Ergänzungen (P2):** A16.T1–T3, A17.T1–T4, A18.T1–T8 grün
  (unverändert, keine Regression); A18.T9–T12 grün (Wiring/Overwrite-Guard).
- **A19-Analyse (P0):** `rl_trader/tests/test_analyze_regime_atr.py` (15 passed)
  bleibt grün; `analyze_regime_atr.py` wird nur lesend genutzt.
- **A20.T1 (P1) Artefakt-Vollständigkeit Training:** In `rl_trader/runs/v7c_v6mid_1h`
  existieren `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`,
  `training_run.log`; `checkpoint["config"]` und `train_meta["config"]` enthalten
  `variant="v7c"`, `lev_gate=True`, `be_trail=True`, Gate 1.0/0.8/3.0,
  Fallback [60,30], BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR.
- **A20.T2 (P1) Artefakt-Vollständigkeit Eval:** In `rl_trader/runs/v7c_v6mid_1h/eval/`
  existieren `eval_metrics.json`, `eval_report.md`, `by_ticker_{val,test,oot}.csv`,
  `by_timeframe_{val,test,oot}.csv`, `trades_{val,test,oot}_rl_agent.csv`,
  `per_series_{val,test,oot}_rl_agent.csv` (und weitere per_series/trades-Varianten).
- **A20.T3 (P2) Metrik-Konsistenz Report:** Abschnitt 9 des Reports (Val/Test/OOT
  Return, Net, KOs, BE-Stops, Lev-Gated, MaxDD, Win-Rate) stimmt mit
  `eval_metrics.json` und `by_ticker_*.csv` auf ±1e-2 überein.
- **A20.T4 (P2) Run-Overwrite-Guard:** Vorhandenes `checkpoint.pt` in
  `runs/v7c_v6mid_1h` bricht ohne `--allow-run-overwrite` mit `FileExistsError` ab;
  bestehende Runs bleiben unverändert (Checksummen vor/nach).
- **A20.T5 (P2) KB-/Entscheidungslog-Konsistenz:** `wissen/features/f13-rl-v7-varianten.md`
  Stand V7C stimmt mit Report §9 (Net +1809 $, +6.03 %, 62 KOs, 42.2 %, 32 BE-Stops)
  überein; `wissen/entscheidungen/log.md` und `wissen/log.md` sind aktualisiert.
- **A20.T6 (P3) Push & Telegram:** Git-Push nach GitHub erfolgt (Commit-Hash
  dokumentiert); Telegram via `tools/telegram_send.py` abgesetzt oder fehlende
  `config.json` dokumentiert.
- **A20.T7 (P3) Verifikation Wiring unverändert:** T71–T76 und T81–T87 grün;
  kombinierte Zähler (`lev_gated>0` und `be_stop_count>0`) gleichzeitig in Gesamt-
  und je Ticker/Timeframe-Aggregat vorhanden; `beStop`-Spalte bei Treffern.

# Kontext

- User Story: [Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.](Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.)
- Basis: v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`), BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42. V7C = `lev_gate=True` + `be_trail=True` (Variant `v7c`). Bestehender Run `rl_trader/runs/v7c_v6mid_1h` (A18) wird nur verifiziert.
- Diagnoseziel (A18): V7C metrisch auf V7A-Niveau (OOT +7.67 % / 2300 $ / MaxDD 8.56 % / 70 KOs; BE-Stops 43) geprüft; A18 hat diese Zahlen durch den isolierten Lauf ersetzt (OOT +6.03 %, Net +1809 $, MaxDD 8.32 %, 62 KOs, 32 BE-Stops). A20 verifiziert Konsistenz.
- Koordination: keine Prod-Code-Änderungen; `env.py`/`train_rl.py`/`eval_rl.py` read-only; Tests bleiben unverändert.

# Betroffene Dateien

- `rl_trader/tests/test_env_v7.py`, `rl_trader/tests/test_train_rl_v7.py`,
  `rl_trader/tests/test_eval_v7.py`, `rl_trader/tests/test_analyze_regime_atr.py`
  (read-only, bestehende Tests unverändert; Baseline 116 passed)
- `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`,
  `rl_trader/analyze_regime_atr.py` (read-only, keine Änderungen in A20)
- `rl_trader/runs/v7c_v6mid_1h` (read-only Eingabe; Train-/Eval-Artefakte prüfen,
  Overwrite-Guard verifizieren)
- `rl_trader/reports/v7_variants_1h.md` (Abschnitt 9 Konsistenzprüfung)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Stand V7C)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a20-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md`,
  `wissen/aufgaben/index.md`
- `tools/telegram_send.py`, Git (Push finalisieren)

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A20 (V7C-Verifikation auf Basis des vorhandenen Runs
`v7c_v6mid_1h`). Keine Prod-Code-Änderung, kein Re-Run, keine neuen Runs. A20
verifiziert Tests/Artefakte, prüft Report/KB-Konsistenz und finalisiert Push +
Telegram. Pakete A20.001–A20.007:

- **A20.001 Baseline-Freeze / Regression (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: `pytest rl_trader/tests -q` (116 passed), `py_compile env.py/train_rl.py/
    eval_rl.py/analyze_regime_atr.py`, P0-Golden, A19-Tests (15 passed); Checksummen
    der genutzten Run-Verzeichnisse.
  - Dateien: Tests only / Doku.
  - AK: Suite grün, Golden-Signatur unverändert; beide Flags aus reproduzieren P0;
    bestehende Runs unverändert.

- **A20.002 Artefakt-Verifikation Training (P1/P2)** — read-only.
  - Testfälle: A20.T1.
  - Dateien: `rl_trader/runs/v7c_v6mid_1h` (read-only).
  - AK: `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`,
    `training_run.log` vorhanden; Config-Flags korrekt (variant v7c, lev_gate/be_trail
    True, Gate 1.0/0.8/3.0, Fallback [60,30], BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR).

- **A20.003 Artefakt-Verifikation Eval + Metrik-Konsistenz (P2/P3)**.
  - Testfälle: A20.T2, A20.T3.
  - Dateien: `rl_trader/runs/v7c_v6mid_1h/eval/*`, `rl_trader/reports/v7_variants_1h.md`.
  - AK: Eval-Artefakte vollständig (eval_metrics.json, eval_report.md, by_ticker_*,
    by_timeframe_*, trades_*_rl_agent.csv, per_series_*); Report §9 stimmt mit
    eval_metrics.json/by_ticker_*.csv überein (±1e-2).

- **A20.004 Run-Overwrite-Guard-Verifikation (P2)** — keine Überschreibung.
  - Testfälle: A20.T4.
  - Dateien: `rl_trader/runs/v7c_v6mid_1h` (read-only).
  - AK: `FileExistsError` ohne `--allow-run-overwrite`; bestehende Runs unverändert
    (Checksummen vor/nach).

- **A20.005 Report/KB Konsistenz (P3)**.
  - Testfälle: A20.T5, A20.T7.
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `wissen/features/f13-rl-v7-varianten.md`,
    `wissen/entscheidungen/log.md`, `wissen/log.md`.
  - AK: Zahlen/Text konsistent (NVDA/GOOG/V-Notiz, Diagnose, Vergleich vs.
    V7A/V7B/v6_mid_base); kombinierte Zähler in Aggregaten; `beStop`-Spalte bei
    Treffern.

- **A20.006 Push & Telegram finalisieren (P4)**.
  - Testfälle: A20.T6.
  - Dateien: `tools/telegram_send.py`, Git.
  - AK: Push nach GitHub (Commit-Hash dokumentiert); Telegram gesendet oder fehlende
    `config.json` dokumentiert.

- **A20.007 Abschluss / Dokumentation (P4)**.
  - Dateien: `wissen/aufgaben/a20-...md`, `wissen/aufgaben/index.md`.
  - AK: Ergebnisse-Eintrag (documenter); `aktuell` geleert; `task_status` abgeschlossen
    (durch documenter/PM); phase Abschluss.

**Wellen / Reihenfolge:** W1 = A20.001 ∥ A20.002 ∥ A20.004 (reine Verifikation,
read-only). W2 = A20.003 ∥ A20.005 (Konsistenz). W3 = A20.006 (Push/Telegram).
W4 = A20.007 (Abschluss).

**Kritischer Pfad:** A20.001 → A20.003 → A20.005 → A20.006 → A20.007.

**Design-Entscheidungen (A20):**
- D1: Kein Re-Run; bestehender Run `v7c_v6mid_1h` wird nur verifiziert
  (Overwrite-Guard respektieren; kein `--allow-run-overwrite`).
- D2: Bestehende Tests (116 passed) bleiben unverändert; keine Prod-Code-Änderungen.
- D3: Baseline 116 passed (A18 101 + A19 15).
- D4: Verifikation statt blindem Re-Run; Artefakte/R (Runs) read-only.
- D5: Push + Telegram am Ende (oder fehlende config dokumentieren).
- D6: Konsistenzprüfung Report/KB gegen `eval_metrics.json`.
- D7: Kombinations-Tests dürfen bestehende T7A/T7B/A18-Tests nicht verändern.

**Risiken:** stale Report-Zahlen aus A15 (in A18 ersetzt — in A20 nur Abgleich);
Telegram-config kann fehlen (dann Chat-Meldung); bestehende Runs dürfen nicht
verändert werden; Daten-Root nicht relevant (kein Training); A19-Hypothesen noch
nicht empirisch validiert — in A20 keine neuen Schwellen, nur Verifikation.

# Ergebnisse

## 2026-11-29: A20 Verifikation (coder)

**Ergebnis:** Verifikation abgeschlossen; Übergabe an reviewer/tester. Keine Prod-Code-Änderungen; Run `rl_trader/runs/v7c_v6mid_1h` read-only (Checksummen vor/nach identisch).

**Befunde:**
- A20.001 Baseline/Regression: `pytest -q` = 116 passed; `py_compile env.py train_rl.py eval_rl.py analyze_regime_atr.py` fehlerfrei; P0-Golden (EPISODE_SIGNATUR, 170 Trades, Equity 6393.77, Fees 3400.0) unverändert (Tests grün). Checksummen des Runs vor/nach identisch.
- A20.002 Train-Artefakte: `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log` vorhanden. Checkpoint-/Meta-Config bestätigt `variant="v7c"`, `lev_gate=True`, `be_trail=True`, Gate 1.0/0.8/3.0, Fallback [60,30], BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR.
- A20.003 Eval-Artefakte + Konsistenz: `eval/` vollständig (`eval_metrics.json`, `eval_report.md`, by_ticker/by_timeframe/trades/per_series *_val/test/oot). Report §9 stimmt mit `eval_metrics.json` überein (±1e-2): Val +0.86 %/514 $/7 KOs/13 BE-Stops/32 Lev-Gated/MaxDD 3.05 %/Win 53.3 %; Test -0.99 %/-596 $/9 KOs/20 BE-Stops/48 Lev-Gated/MaxDD 4.91 %/Win 50.9 %; OOT +6.03 %/+1809 $/62 KOs/32 BE-Stops/114 Lev-Gated/MaxDD 8.32 %/Win 42.2 %.
- A20.004 Overwrite-Guard: `python train_rl.py --run-name v7c_v6mid_1h --iterations 1` bricht mit `FileExistsError` (checkpoint.pt vorhanden) vor Training; Run unverändert.
- A20.005 Report/KB: `wissen/features/f13-rl-v7-varianten.md` V7C-Stand (Net +1809 $, +6.03 %, 62 KOs, 42.2 %, 32 BE-Stops) stimmt mit Report §9 überein; Logs (entscheidungen/log.md, log.md) A18/A19-Einträge vorhanden.
- A20.007 Wiring: kombinierte Zähler `lev_gated>0` und `be_stop_count>0` gleichzeitig in Gesamt- und je Ticker/Timeframe-Aggregat; `be_stop_hit`-Spalte in Trades-CSV bei Treffern (32 in OOT rl_agent).
- A20.T6 Push/Telegram: siehe Commit/Push unten.

**Offene Punkte:** Status-/Abschluss (task_status, phase) sowie evtl. Telegram durch documenter/PM; keine Prod-Code-Änderung.

## 2026-11-29 coder/reviewer/tester — A20 abgeschlossen

- **Tests:** 116 passed. `py_compile env.py train_rl.py eval_rl.py analyze_regime_atr.py` fehlerfrei. P0-Golden unverändert (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0). Legacy bit-identisch (`lev_gate=False, be_trail=False`).
- **Artefakte:** Train-/Eval-Artefakte ok (`checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`; `eval/` mit `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*_rl_agent.csv`, `per_series_*`). Checkpoint-/Meta-Config bestätigt `variant="v7c"`, `lev_gate=True`, `be_trail=True`, Gate 1.0/0.8/3.0, Fallback [60,30], BE Cover 20 $, Trigger 0.5, Trail 1.0 ATR.
- **Guard:** Run-Overwrite-Guard ok (`FileExistsError` ohne `--allow-run-overwrite`; Run `rl_trader/runs/v7c_v6mid_1h` unverändert, Checksummen vor/nach identisch).
- **Report/KB:** konsistent mit Report §9 (Val +0.86 %/514 $/7 KOs/13 BE-Stops/32 Lev-Gated/MaxDD 3.05 %/Win 53.3 %; Test -0.99 %/-596 $/9 KOs/20 BE-Stops/48 Lev-Gated/MaxDD 4.91 %/Win 50.9 %; OOT +6.03 %/+1809 $/62 KOs/32 BE-Stops/114 Lev-Gated/MaxDD 8.32 %/Win 42.2 %). `wissen/features/f13-rl-v7-varianten.md` V7C-Stand (Net +1809 $, +6.03 %, 62 KOs, 42.2 %, 32 BE-Stops) stimmt überein; Logs aktualisiert.
- **Push:** a259785 (GitHub).
- **Telegram:** Abschlussmeldung gesendet via `tools/telegram_send.py --config /content/config.json`.

# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** Link 
> https://gemini.google.com/app/bdeca3faab8e5162
>
> baut auf A16 (Test V7A – Hebel- & Regime-Gate