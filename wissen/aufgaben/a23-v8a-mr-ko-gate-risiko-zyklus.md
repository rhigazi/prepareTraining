---
type: Task
title: 'A23: V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose (v8a_mr_ko_gate) auf Basis von v6_mid_base (1Hour)'
description: Implementieren, testen und evaluieren von Experiment V8A auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8a_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md
feature: /features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md
owner: ai
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [US-2](/projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md)
- Feature: [F16](/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md)
- Vorgänger: A13–A22 (A22 = V8, geplant, Freigabe ausstehend).
- Referenz-Code: https://github.com/stefan-jansen/machine-learning-for-trading/blob/main/16_strategy_simulation/05_stateful_strategies.ipynb
- Kalibrierungs-/Regime-Hinweis: Hohe `entry_mr_ratio`-Werte (ab `≥ 2,67` rund `67,6 %` KOs auf OOT) als starker KO-Treiber; `entry_atr_pct` allein kein klarer Zusammenhang; Regime-Linse für NVDA, GOOG und V als Risiko-Filter.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.