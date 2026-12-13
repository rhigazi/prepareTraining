---
type: Task
title: 'A19: Regime- & ATR-Analyse für NVDA und V auf Basis von v7b_v6mid_1h / v6_mid_base (1Hour)'
description: Diagnose der hohen KO-Raten und Nettoverluste bei NVDA (-727 $, KO-Rate
  58,3 % in A17/v7b_v6mid_1h) und V (-494 $, KO-Rate 44,4 %) sowie Einordnung von
  GOOG (-…
task_status: abgeschlossen
phase: 8 Abgeschlossen
aktuell: ""
priority: hoch
assigned_to: coder
user_story: Als Projektleitung möchte ich eine Regime- und ATR-Analyse für NVDA und
  V erhalten, um die Ursachen der hohen KO-Raten und Verluste zu verstehen und gezielte
  Risikoregeln vor dem nächsten Variantenlauf festzulegen.
owner: ai
freigabe: true
---

# Ziel

Diagnose der hohen KO-Raten und Nettoverluste bei NVDA (-727 $, KO-Rate 58,3 % in A17/v7b_v6mid_1h) und V (-494 $, KO-Rate 44,4 %) sowie Einordnung von GOOG (-272 $) anhand von ATR-Perzentilen, Entry-/KO-Metriken und Markt-/Volatilitätsregimen als Risiko-Linse (1Hour, ml4t, 200 $, 10 $/Order), ohne bestehende Runs zu überschreiben.

# Akzeptanzkriterien

- Trade-Logs und Kennzahlen für NVDA und V (sowie Vergleich zu GOOG und positiven Tickern wie MSFT/AMZN/AAPL) sind auf Val/Test/OOT ausgewertet inkl. Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, BE-Stops, Fees, Gross, Net und Fee/Gross.
- Verteilung von ATR-Perzentilen und Entry-Distanzen/MR-Ratios bei KO-Trades vs. Non-KO-Trades von NVDA und V ist tabellarisch und textlich aufbereitet.
- Regime-Befunde sind klar als Risiko-Linse (statt reinem Timing-Signal) eingeordnet und mit konkreten Schwellen-/Parameter-Hypothesen für V7A/V7B/V7C verknüpft.
- Ergebnisse sind in rl_trader/reports/v7_variants_1h.md und der Wissensdatenbank dokumentiert, bestehende Runs blieben unberührt und Änderungen sind nach GitHub gepusht.
- link zur Besrechung:
- https://gemini.google.com/app/f0fa5949b37b0742

# Testfälle (TDD)

Red-Green-Refactor: A19 ist eine Analyse-/Diagnose-Aufgabe ohne Prod-Code-Änderung.
Tests sichern das Analyse-Skript, die Aggregationen und die Reproduzierbarkeit der
Befunde. Bestehende Suites (Baseline 89 passed) bleiben unverändert; A19 ergänzt
ein eigenes Testmodul.

- **Regression (P0):** `cd rl_trader && python -m pytest -q` grün (Baseline 89 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei; P0-Golden unverändert
  (`EPISODE_SIGNATUR`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0).
  Bestehende Runs werden nicht verändert (Checksummen vor/nach Lauf).

- **T19.1 (P1) Dateninventur / Run-Artefakte:** Für jeden genutzten Run (v7b_v6mid_1h
  primär; v7a_v6mid_1h, v7c_v6mid_1h falls eval vorhanden; v6_mid_base falls
  vorhanden) existieren `eval/eval_metrics.json`, `by_ticker_{val,test,oot}.csv`,
  `trades_{val,test,oot}_rl_agent.csv` mit den erwarteten Spalten; fehlende Artefakte
  werden explizit als Lücke gelistet (kein stiller Fallback). Assert: Dateiliste und
  Pflichtspalten (`entry_atr_pct`, `entry_mr_ratio`, `min_ko_dist_atr`, `knockout`,
  `exit_reason`, `be_stop_hit`, `holding_bars`, `net_pnl_usd`).

- **T19.2 (P1) Ticker-Kennzahlen-Aggregation:** `aggregate_ticker_metrics(run, split, ticker)`
  liefert genau die AK-Metriken (Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs,
  KO-Rate, BE-Stops, Fees, Gross, Net, Fee/Gross) und stimmt mit `by_ticker_*.csv`
  auf ±1e-6 überein (BE-Stops aus Trade-Log/`by_ticker`). Edge: Ticker ohne Trades →
  alle Zähler 0, Raten 0.0 (kein ZeroDivision).

- **T19.3 (P2) ATR-Perzentil-Verteilung:** `atr_pct_bins(trades)` gruppiert
  `entry_atr_pct` in feste Bins (z. B. [0,0.25), [0.25,0.5), [0.5,0.75), [0.75,1.0),
  [1.0,∞)) und zählt Trades/KOs/KO-Rate je Bin; Summe der Bin-Zähler = Anzahl Trades;
  keine NaN; KO-Rate je Bin ∈ [0,1]. Deterministisch bei gleicher Eingabe.

- **T19.4 (P2) Entry-Distanz / MR-Ratio:** `mr_ratio_bins(trades)` gruppiert
  `entry_mr_ratio` (z. B. <1, [1,2), [2,3), ≥3) und meldet Trades, KOs, KO-Rate,
  Ø Hold, Ø Net; Summe = Trades. `ko_vs_nonko_summary(trades)` liefert Mittelwert/
  Median von `entry_atr_pct`, `entry_mr_ratio`, `min_ko_dist_atr`, `holding_bars`,
  `entry_mid_target` getrennt nach KO/Non-KO (inkl. n).

- **T19.5 (P2) Regime-Klassifikation (Risiko-Linse):** `classify_regime(atr_pct, dist80)`
  mappt auf Labels {low_vol, normal, high_vol, erratic} mit dokumentierten Schwellen
  (z. B. atr_pct ≤0.25 low_vol, >0.8 high_vol; |dist80|>3 erratic) und ist rein
  beschreibend (kein Timing-Signal). Grenzen inkl./exkl. in Test festgelegt; deterministisch.

- **T19.6 (P2) KO- vs Non-KO-Statistik pro Ticker:** `ko_nonko_by_ticker(trades, tickers)`
  aggregiert T19.4 getrennt für NVDA, V, GOOG, MSFT, AMZN, AAPL (und Gesamt) und
  liefert stabile Spaltenreihenfolge; leere Gruppen werden mit n=0 ausgegeben.

- **T19.7 (P3) Report-/Tabellen-Writer:** `write_analysis_outputs(...)` erzeugt
  Markdown-Tabellen (Ticker-Kennzahlen, ATR-Bins, MR-Bins, KO-vs-Non-KO) und schreibt
  sie in eine definierte Ausgabedatei (z. B. `rl_trader/reports/v7_regime_atr_nvda_v.md`
  oder Abschnitt in `v7_variants_1h.md`) ohne bestehende Runs zu berühren; idempotent
  (zweiter Lauf überschreibt nur die Ausgabedatei, Run-Verzeichnisse unverändert).

- **T19.8 (P3) CLI-Smoke:** `python rl_trader/analyze_regime_atr.py --run-name v7b_v6mid_1h
  --splits val,test --tickers NVDA,V,GOOG,MSFT,AMZN,AAPL` läuft fehlerfrei, erzeugt
  die Ausgabedatei(n) und verändert keine Datei unter `rl_trader/runs/` (Checksummen).

- **T19.9 (P4) Hypothesen-/Schwellen-Dokumentation:** Die generierte Ausgabe enthält
  einen Abschnitt „Regime-Linse & Schwellen-Hypothesen“ mit mindestens 3 konkreten,
  numerischen Hypothesen für V7A (Gate), V7B (BE/Trail) und V7C (Kombination)
  (z. B. gate_max_atr_pct, gate_min_ko_atr, gate_max_dist_atr, be_trigger_progress,
  trail_atr, be_fee_cover_usd, ticker-spezifische Regime-Filter) inkl. erwarteter
  Wirkung und Risiko.

# Kontext

- User Story: [Als Projektleitung möchte ich eine Regime- und ATR-Analyse für NVDA und V erhalten, um die Ursachen der hohen KO-Raten und Verluste zu verstehen und gezielte Risikoregeln vor dem nächsten Variantenlauf festzulegen.](Als Projektleitung möchte ich eine Regime- und ATR-Analyse für NVDA und V erhalten, um die Ursachen der hohen KO-Raten und Verluste zu verstehen und gezielte Risikoregeln vor dem nächsten Variantenlauf festzulegen.)

# Betroffene Dateien

- `rl_trader/analyze_regime_atr.py` (neu, lesendes Analyse-Skript für ATR-/Regime-/KO-Metriken)
- `rl_trader/tests/test_analyze_regime_atr.py` (neu, T19.1–T19.9)
- `rl_trader/reports/v7_variants_1h.md` (A19-Abschnitt: Kennzahlen, Befunde, Hypothesen)
- `rl_trader/reports/v7_regime_atr_nvda_v.md` (neu, Detailtabellen ATR-Bins/MR-Bins/KO-vs-Non-KO)
- `rl_trader/runs/v7b_v6mid_1h/eval/*` (read-only Eingabe: by_ticker_*, trades_*_rl_agent.csv, eval_metrics.json)
- `rl_trader/runs/v7a_v6mid_1h/eval/*`, `rl_trader/runs/v7c_v6mid_1h` (read-only, falls eval vorhanden)
- `prepared_data/*_1Hour_tool_prepared.csv` (read-only, ATR-Universum/Regime-Kontext)
- `wissen/features/f13-rl-v7-varianten.md` (KB-Eintrag A19)
- `wissen/entscheidungen/log.md`, `wissen/log.md`
- `wissen/aufgaben/a19-regime-atr-analyse-nvda-v.md`
- `tools/telegram_send.py` (Abschluss-Meldung)

# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A19 (Regime- & ATR-Analyse NVDA/V). A19 ist eine
Analyse-/Diagnose-Aufgabe: keine Prod-Code-Änderung, keine Trainingsläufe,
keine Runs überschreiben. Pakete A19.001–A19.007:

- **A19.001 Dateninventur & Baseline-Freeze (P0/P1)** — keine Prod-Code-Änderung.
  - Testfälle: T19.1; Regression P0; Checksummen der genutzten Run-Verzeichnisse.
  - Dateien: Tests only / Doku.
  - AK: Run-/Artefakt-Inventur dokumentiert (inkl. Lücken: v6_mid_base run fehlt,
    v7c ohne eval); Baseline grün; Runs unverändert.

- **A19.002 Analyse-Skript-Skelett & Tests (P1/P2)** — TDD.
  - Testfälle: T19.1–T19.6.
  - Dateien: `rl_trader/analyze_regime_atr.py`, `rl_trader/tests/test_analyze_regime_atr.py`.
  - AK: Loader, Aggregation, Bins, Regime-Klassifikation implementiert; Tests grün;
    keine Run-Änderungen.

- **A19.003 Kennzahlen-Aggregation NVDA/V (P2/P3)** — Gesamt + je Ticker.
  - Testfälle: T19.2, T19.6.
  - Dateien: `rl_trader/analyze_regime_atr.py`, Report-Ausgaben.
  - AK: Tabelle mit Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, BE-Stops,
    Fees, Gross, Net, Fee/Gross für NVDA, V, GOOG, MSFT, AMZN, AAPL auf Val/Test
    (OOT: NVDA/V nur falls Trade-Logs vorhanden, sonst als Lücke ausgewiesen);
    Stimmt mit `by_ticker_*.csv` überein.

- **A19.004 ATR-Perzentil- & Entry-Distanz/MR-Ratio-Analyse (P2)**.
  - Testfälle: T19.3, T19.4.
  - Dateien: `rl_trader/analyze_regime_atr.py`, Report-Ausgaben.
  - AK: ATR-Bins und MR-Ratio-Bins mit Trades/KOs/KO-Rate/Ø Hold/Ø Net sowie
    KO-vs-Non-KO-Statistik tabellarisch + textlich für NVDA/V (und Vergleichsticker)
    auf Val/Test.

- **A19.005 Regime-Linse & Schwellen-/Parameter-Hypothesen (P3/P4)**.
  - Testfälle: T19.5, T19.9.
  - Dateien: `rl_trader/analyze_regime_atr.py`, `rl_trader/reports/v7_variants_1h.md`,
    `rl_trader/reports/v7_regime_atr_nvda_v.md`.
  - AK: Regime-Befunde als Risiko-Linse (nicht Timing-Signal) mit ≥3 numerischen
    Hypothesen für V7A/V7B/V7C (Gate/BE/Trail-Schwellen, ticker-spezifische Filter)
    inkl. erwarteter Wirkung und Risiko.

- **A19.006 Output-Writer & CLI-Smoke (P3)**.
  - Testfälle: T19.7, T19.8.
  - Dateien: `rl_trader/analyze_regime_atr.py`, Reports.
  - AK: Ausgabedatei(en) erzeugt; Run-Verzeichnisse unverändert (Checksummen);
    idempotent.

- **A19.007 Dokumentation, KB, Push & Telegram (P4)**.
  - Dateien: `rl_trader/reports/v7_variants_1h.md`, `rl_trader/reports/v7_regime_atr_nvda_v.md`,
    `wissen/features/f13-rl-v7-varianten.md`, `wissen/entscheidungen/log.md`,
    `wissen/log.md`, `wissen/aufgaben/a19-regime-atr-analyse-nvda-v.md`.
  - AK: Ergebnisse dokumentiert; Push nach GitHub; Telegram-Meldung via
    `tools/telegram_send.py` (falls config vorhanden, sonst Chat-Meldung).

**Wellen / Reihenfolge:** W1 = A19.001 ∥ A19.002 (reine Verifikation/Skelett; Tests
seriell, falls gleiche Testdateien). W2 = A19.003 ∥ A19.004 (Aggregation/Bins). W3 =
A19.005 ∥ A19.006 (Regime/Hypothesen + Writer/CLI). W4 = A19.007 (Doku/Push/Telegram).

**Kritischer Pfad:** A19.001 → A19.002 → A19.003/A19.004 → A19.005/A19.006 →
A19.007.

**Design-Entscheidungen (A19):**
- D1: Primärquelle ist `v7b_v6mid_1h` (eval vorhanden); v7a/v7c/v6 werden als
  Vergleich genutzt, sofern Artefakte vorhanden; fehlende Artefakte werden explizit als
  Lücke ausgewiesen (kein stiller Fallback).
- D2: Im v7b-Run ist OOT nur AAPL; OOT-Kennzahlen für NVDA/V werden aus bestehenden
  Report-/v6-Quellen bzw. als „nicht verfügbar“ ausgewiesen; ATR-Analyse für OOT nur
  für verfügbare Ticker.
- D3: Analyse-Skript ist rein lesend; schreibt nur Report-/Output-Dateien, keine Runs.
- D4: Regime-Labels sind eine beschreibende Risiko-Linse, keine Trading-Signale.
- D5: Ausgabe idempotent; Run-Verzeichnisse bleiben read-only (Checksummen).
- D6: Schwellen-Hypothesen sind numerisch und an V7-Flags gekoppelt
  (gate_max_atr_pct, gate_min_ko_atr, gate_max_dist_atr, be_trigger_progress,
  trail_atr, be_fee_cover_usd, ticker-spezifische Regime-Filter).

**Risiken:** Datenlücken (v6_mid_base run fehlt, v7c ohne eval) begrenzen den Vergleich;
OOT NVDA/V nicht in v7b vorhanden; kleine Stichproben (NVDA 12 Trades in Test)
erfordern vorsichtige statistische Aussagen; `entry_atr_pct`/`entry_mr_ratio` müssen
mit Env-Implementierung abgeglichen werden; Telegram-config kann fehlen (dann
Chat-Meldung).

# Ergebnisse

- 2026-11-29, coder: A19 abgeschlossen. Lesendes Analyse-Skript `rl_trader/analyze_regime_atr.py` (CLI: `--run-name`, `--runs-root`, `--splits`, `--tickers`, `--output`) plus Tests `tests/test_analyze_regime_atr.py` (15 passed; Gesamtsuite 116 passed). Detailausgabe `rl_trader/reports/v7_regime_atr_nvda_v.md`; Abschnitt 10 in `rl_trader/reports/v7_variants_1h.md`. Befunde: NVDA Test Net -727 $, KO 7/12 (58,3 %); V Test Net -494 $, KO 4/9 (44,4 %). KO-Trades konzentrieren sich im mittleren/hohen ATR-Perzentil (NVDA Ø 0,64 vs. Non-KO 0,41; V 0,70 vs. 0,50). Regime-Linse mit 4 Schwellen-Hypothesen für V7A/V7B/V7C dokumentiert. Bestehende Runs unverändert (Checksummen geprüft); Push/Telegram folgen.
- 2026-11-29, reviewer: A19 freigegeben. Skript/tests konsistent mit T19.1–T19.9; Regime-Befunde als Risiko-Linse dokumentiert; keine Produktivcode-/Run-Änderungen. Checksummen v7b_v6mid_1h = add4fcdb711a724088d8b53cdf676026, v7a_v6mid_1h = b2e0f83d27d7b217a91ba75f0d6d0312 (vor/nach Lauf unverändert). Offene Punkte: OOT NVDA/V nicht verfügbar; v6_mid_base- und v7c-eval-Lücken dokumentiert.
- 2026-11-29, tester: 15/15 A19-Tests grün, Gesamtsuite 116 passed, py_compile fehlerfrei.
- 2026-12-13, coder (A19.A, isolierte RL-Neuaufsetzung): Neues Experiment
  `rl_trader/experiments/20261213_a19a_rl_v7_a30b/` mit Run `a19a_v7b_1h`
  (v7b-Basis + A30b: `max_hold_bars=20`, BE 0,33/Trail 0,75/Cover 30 $, Gate
  0,60/1,5/2,5). Analyse-Skript additiv um `hold_vs_a30b_context` +
  `--include-a30b-context` erweitert (Tests T19.A1–T19.A3), Core-Dateien und
  Legacy-Reports per SHA-256 unverändert. Ergebnis Test: NVDA Net -60 $
  (Legacy -727 $), KO 1/12 = 8,3 % (58,3 %), ØHold 10,8, MaxDD 3,49 %;
  V Net -429 $ (-494 $), KO 2/7 = 28,6 % (44,4 %) — weiterhin Gross negativ;
  GOOG verschlechtert (-813 $). Kleine n, kombinierter Lauf (keine
  Attribution). Bericht: `experiments/20261213_a19a_rl_v7_a30b/reports/a19a_comparison_report.md`.
  Tests: `cd rl_trader && python -m pytest -q` = 197 passed, Experiment-Tests 6 passed.
