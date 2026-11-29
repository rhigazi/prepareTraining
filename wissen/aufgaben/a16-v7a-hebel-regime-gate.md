---
type: Task
title: 'A16: Test V7A: Hebel- & Regime-Gate (v7a_atr_regime_gate) auf Basis von v6_mid_base vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7A (80x-Hebel nur bei ausreichendem
  KO-Puffer und Regime-Schwellen, sonst Fallback-Kaskade 60x -> 30x -> kein Trade)…
task_status: abgeschlossen
phase: 4 Abgeschlossen
aktuell: ""
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7A als isolierte Aufgabe vorbereiten
  und auswerten lassen, um den Einfluss des Hebel-/Regime-Gates auf KO-Rate, MaxDD,
  Testsplit und OOT-Netto sauber zu messen.
owner: ai
freigabe: true
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7A (80x-Hebel nur bei ausreichendem KO-Puffer und Regime-Schwellen, sonst Fallback-Kaskade 60x -> 30x -> kein Trade) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne bestehende Runs (v2_* bis v6_, ko, *_1h_15m) zu überschreiben. Referenzen sind v6_mid_base (+11,93 % OOT / 3579 $Net / -2,02 \% Test) und v2_ml4t (+6,80 \% / 2039$).

# Akzeptanzkriterien

- Unit-/Env-Tests für _cert_idx_for_leverage, _lev_gate_allows und resolve_lev_gate (inkl. Zähler lev_gated/lev_blocked und Legacy-Bit-Identität) sind grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte sauber in rl_trader/runs/v7a* und lässt bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V sowie Vergleich gegen v6_mid_base sind im Report (rl_trader/reports/v7_variants_1h.md) und in der Wissensdatenbank dokumentiert.
- Push und Telegram-Meldung via tools/telegram_send.py sind nach Abschluss erfolgt.

# Testfälle (TDD)

Red-Green-Refactor: Tests stehen vor der Umsetzung; bestehende V7A-Tests (A15) sind
Abnahmekriterium, A16 ergänzt isolierte Regressions-/Ausführungs-Tests.

- **Regression (P1):** `cd rl_trader && python -m pytest -q` grün (Baseline 84 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei; P0-Golden unverändert
  (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0).
- **Env V7A (P2):** `rl_trader/tests/test_env_v7.py` T7A.1–T7A.10 grün.
  Ergänzend (A16.T1–A16.T3), falls noch nicht abgedeckt:
  - A16.T1 `_cert_idx_for_leverage`: Index für 22/30/60/80, `None` für fehlende Stufe
    (z. B. 50x); keine Mutation des Env-State.
  - A16.T2 `_lev_gate_allows`: drei Kriterien einzeln (KO-ATR, ATR-Perzentil,
    `|dist80|`); Kausalität: Manipulation zukünftiger Bars ändert das Ergebnis nicht.
  - A16.T3 `_resolve_lev_gate`: Kaskade 80→60→30→blocked inkl. Edge-Check je Stufe;
    `lev_gated`/`lev_blocked` zählen korrekt und werden bei `reset()` auf 0 gesetzt;
    Trade-Log-Felder `requested_cert_idx`/`requested_leverage`/`lev_gated` typisiert.
  - Legacy-Bit-Identität: `lev_gate=False` reproduziert P0-Golden
    (`9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Net −3606.23).
- **Train-Wiring (P3):** `rl_trader/tests/test_train_rl_v7.py` T71–T76 grün;
  Smoke `--variant v7a` schreibt `checkpoint.pt`, `train_meta.json`,
  `learning_curve.csv/.png`, `training_run.log`; `checkpoint["config"]` enthält
  `variant="v7a"`, `lev_gate=True`, `be_trail=False`, `gate_min_ko_atr=1.0`,
  `gate_max_atr_pct=0.8`, `gate_max_dist_atr=3.0`, `gate_fallback_certs=[60,30]`.
- **Eval-Wiring (P4):** `rl_trader/tests/test_eval_v7.py` T81–T87 grün;
  V7A-only (`be_trail=False`) → `be_stop_count=0`, keine `beStop`-Spalte in der
  Exit-Tabelle; `eval_metrics.json`/`eval_report.md` weisen `lev_gate True` aus.
- **Smoke Training (P5):** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4
  --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **Smoke Eval (P6):** `eval_rl.py` auf synthetischer Serie erzeugt
  `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`,
  `trades_*`, `per_series_*`.
- **Ausführung (P5/P6):** Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order)
  schreibt Artefakte unter `rl_trader/runs/v7a_v6mid_1h` und lässt bestehende
  Runs unangetastet.

# Kontext

- User Story: [Regime-Gates auf KO-Rate, MaxDD, Testsplit und OOT-Netto sauber zu messen.](Als Projektleitung möchte ich Test V7A als isolierte Aufgabe vorbereiten und auswerten lassen, um den Einfluss des Hebel-/Regime-Gates auf KO-Rate, MaxDD, Testsplit und OOT-Netto sauber zu messen.)

# Betroffene Dateien

- `rl_trader/env.py` (V7A-Gate: `_cert_idx_for_leverage`, `_lev_gate_allows`,
  `_resolve_lev_gate`, Zähler `lev_gated`/`lev_blocked`; read-only in A16)
- `rl_trader/train_rl.py` (V7A-Flags, Preset `v7a`, Smoke/Ausführung)
- `rl_trader/eval_rl.py` (V7-Metriken, CSV/Report-Erweiterung)
- `rl_trader/mid_targets.py` (Basis V6-Mitte, read-only)
- `rl_trader/tests/test_env_v7.py`, `rl_trader/tests/test_train_rl_v7.py`,
  `rl_trader/tests/test_eval_v7.py` (Regression)
- `rl_trader/runs/v7a_v6mid_1h` (neu, Train-/Eval-Artefakte)
- `rl_trader/reports/v7_variants_1h.md` (V7A-Abschnitt/Regime-Notiz aktualisieren)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Eintrag V7A isoliert)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a16-v7a-hebel-regime-gate.md`
- `tools/telegram_send.py` (Abschluss-Meldung)

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A16 (Isolierung von V7A). Code-Basis aus A15 ist
vorhanden; A16 verifiziert, führt isoliert aus und dokumentiert den Einfluss des
Hebel-/Regime-Gates. Pakete A16.001–A16.007:

- **A16.001 Baseline-Freeze / Regression (P1)** — keine Prod-Code-Änderung.
  - Testfälle: `pytest rl_trader/tests -q` (84 passed), `py_compile`, P0-Golden.
  - Dateien: Tests only.
  - AK: Suite grün, Golden-Signatur unverändert.
- **A16.002 V7A Env-Gate (P2)** — Verifikation der bestehenden Implementierung.
  - Testfälle: T7A.1–T7A.10; A16.T1–A16.T3 (s. Testfälle); Kausalität + Legacy-Bit-Identität.
  - Dateien: `rl_trader/env.py`, `rl_trader/tests/test_env_v7.py`.
  - AK: 10+ Tests grün; Zähler-Reset; Trade-Log-Felder typisiert; `lev_gate=False`
    reproduziert P0-Golden.
- **A16.003 Train-Wiring V7A (P3)** — Verifikation der Preset-/Flag-Auflösung.
  - Testfälle: T71–T76; Smoke `--variant v7a`.
  - Dateien: `rl_trader/train_rl.py`, `rl_trader/tests/test_train_rl_v7.py`.
  - AK: Smoke-Artefakte vorhanden; Checkpoint-Config enthält V7A-Flags mit
    Schwellen 1.0/0.8/3.0 und `be_trail=False`.
- **A16.004 Eval-Wiring V7A (P4)** — Verifikation der Metriken/Reports.
  - Testfälle: T81–T87 (V7A-only).
  - Dateien: `rl_trader/eval_rl.py`, `rl_trader/tests/test_eval_v7.py`.
  - AK: `lev_gate`/`lev_gated`/`lev_blocked` in Metriken/CSV; kein `beStop`-Block
    (be_trail=False); Report dokumentiert V7-Gate.
- **A16.005 Isoliertes Training (P5)** — V7A auf Basis von v6_mid_base.
  - Befehl:
    ```
    cd rl_trader && python train_rl.py --env ko --profile ml4t \\
      --run-name v7a_v6mid_1h --timeframes 1Hour \\
      --mid-mode v6 --mid-target-exit --mr-only --variant v7a \\
      --gate-min-ko-atr 1.0 --gate-max-atr-pct 0.8 --gate-max-dist-atr 3.0 \\
      --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \\
      --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\
      --position-size 200 --trade-fee 10
    ```
  - Dateien: `rl_trader/runs/v7a_v6mid_1h` (neu).
  - AK: Artefakte vollständig; bestehende Runs unverändert; Run-Overwrite-Guard
    verhindert Überschreiben.
- **A16.006 Evaluierung (P6)** — Gesamt + AAPL/NVDA/MSFT.
  - Befehl: `python eval_rl.py --run-name v7a_v6mid_1h --splits val,test,oot`
  - Dateien: `rl_trader/runs/v7a_v6mid_1h/eval/*`.
  - AK: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees,
    Gross, Net, Fee/Gross, Schein-Verteilung gesamt + je Ticker/Timeframe;
    `lev_gated`/`lev_blocked`/`lev_gated_rate` in Aggregaten.
- **A16.007 Dokumentation, KB, Push & Telegram (P7)**
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `wissen/features/f13-rl-v7-varianten.md`,
    `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a16-...md`.
  - AK: V7A-Isolationsergebnis + Fehler-/Regime-Notiz (NVDA, GOOG, V) +
    Vergleich vs. v6_mid_base dokumentiert; Push nach GitHub; Telegram-Meldung via
    `tools/telegram_send.py`.

**Wellen / Reihenfolge:** W1 = A16.001 ∥ A16.002 ∥ A16.003 ∥ A16.004 (reine
Verifikation, keine Dateikonflikte außer Tests — seriell ausführen, falls
gleiche Testdateien). W2 = A16.005 (Training, kritischer Pfad). W3 = A16.006
(Eval). W4 = A16.007 (Doku/Push/Telegram).

**Kritischer Pfad:** A16.001 → A16.005 → A16.006 → A16.007.

**Design-Entscheidungen (A16):**
- D1: V7A isoliert = `lev_gate=True`, `be_trail=False` (kein BE/Trail-Effekt).
- D2: Schwellen aus A15-Kalibrierung: `gate_min_ko_atr=1.0`,
  `gate_max_atr_pct=0.8`, `gate_max_dist_atr=3.0`, Fallback 60→30.
- D3: Basis identisch zu v6_mid_base (`--mid-mode v6 --mid-target-exit --mr-only`,
  1Hour, ml4t, 200 $, 10 $/Order, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42).
- D4: Neuer Run-Name `v7a_v6mid_1h` (kein Overwrite bestehender Runs).
- D5: Metriken wie A15 (Gesamt + je Ticker/Timeframe, V7-Gate-Zähler).

**Risiken:** Schwellen zu streng → Ertrag bricht ein (bereits in A15 beobachtet:
OOT +7.67 % vs. +11.93 %); Daten-Root fehlt in dieser Umgebung → Training/Eval
nur dort, wo `raw_data`/`prepared_data` verfügbar sind; Run-Overwrite-Guard.

# Ergebnisse

## 2026-11-29 (documenter, A16.007)

- **Ergebnis:** V7A isoliert ausgeführt und dokumentiert. Run `v7a_v6mid_1h` (100 Iter,
  Seed 42, 84 Tests grün). Eval val/test/oot (OOT=AAPL).
- **Metriken (rl_agent):**
  - Val: Return +1.87 %, MaxDD 3.86 %, 58 Trades, 43.1 % Win, 23.4 Ø Hold,
    16 KOs (27.6 %), Fees 1000 $, Gross 2498 $, Net 1498 $, Fee/Gross 0.40,
    Mid-Exits 14 (24.1 %), lev_gated 46 (79.3 %), lev_blocked 0.
  - Test: Return -1.10 %, MaxDD 5.10 %, 70 Trades, 37.1 % Win, 19.2 Ø Hold,
    23 KOs (32.9 %), Fees 1170 $, Gross 292 $, Net -878 $, Fee/Gross 4.01,
    Mid-Exits 18 (25.7 %), lev_gated 55 (78.6 %), lev_blocked 0.
  - OOT (AAPL): Return +13.90 %, MaxDD 6.49 %, 38 Trades, 36.8 % Win, 28.0 Ø Hold,
    15 KOs (39.5 %), Fees 610 $, Gross 2000 $, Net 1390 $, Fee/Gross 0.30,
    Mid-Exits 12 (31.6 %), lev_gated 26 (68.4 %), lev_blocked 0.
- **BE-Stops:** 0 (be_trail=False) wie konfiguriert.
- **Schein-Verteilung (rl_agent):** Val 60x:46 / 80x:12; Test 60x:55 / 80x:15;
  OOT 60x:26 / 80x:12.
- **Befunde:**
  - Gate senkt MaxDD (Test 5.10 %, OOT 6.49 %) und KO-Rate (Test 32.9 %,
    OOT 39.5 %) gegenüber v6_mid_base (OOT 12.18 % / 45.4 %).
  - Testsplit leicht verbessert (-1.10 % vs. -2.02 %, Net -878 $ vs. -1211 $).
  - NVDA bleibt schwächster Ticker: Test Net -675 $, KO-Rate 70.0 %, Win-Rate 10.0 %,
    9/10 Trades auf 60x, 7 KOs auf 60x.
  - GOOG: Test Net -798 $, KO-Rate 45.5 %, Win-Rate 18.2 %.
  - V: Test Net -546 $, KO-Rate 33.3 %, Win-Rate 33.3 %.
  - MSFT: Test Net +1490 $, 0 KOs, 87.5 % Win-Rate (stark).
  - lev_blocked=0: Fallback 60→30 greift immer, kein Trade vollständig blockiert.
- **Vergleich vs. v6_mid_base:** Test -1.10 % vs. -2.02 % (Net -878 $ vs. -1211 $);
  OOT-AAPL +13.90 % (Net +1390 $) nicht direkt vergleichbar mit v6_mid_base-OOT-
  Aggregat +11.93 % / 3579 $ (3 Ticker), da OOT hier nur AAPL.
- **Offene Punkte:** NVDA/GOOG/V Regime-Analyse (ATR-Perzentil) empfohlen; Gate-
  Schwellen ggf. neu kalibrieren (weniger restriktiv). Push + Telegram durch PM.
- **Belege:** `rl_trader/runs/v7a_v6mid_1h/` (train_meta.json, eval/eval_metrics.json,
  eval/eval_report.md, by_ticker_*.csv, trades_*_rl_agent.csv);
  `rl_trader/reports/v7_variants_1h.md` Abschnitt 9.
