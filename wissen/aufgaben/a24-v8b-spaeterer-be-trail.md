---
type: Task
title: 'A24: V8B: Späterer BE/Trail-Schutz (v8b_later_be_trail) auf Basis von v6_mid_base (1Hour)'
description: Implementieren, testen und evaluieren von Experiment V8B auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8b_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md
feature: /features/f17-experiment-v8b-spaeterer-be-trail.md
owner: ai
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [US-3](/projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md)
- Feature: [F17](/features/f17-experiment-v8b-spaeterer-be-trail.md)
- Vorgänger: A13–A23 (A23 = V8A, geplant, Freigabe ausstehend).
- Referenz: V7B-Ergebnisse (Test +0.16 % / +127 $ Net, OOT-AAPL +25.59 % / +2559 $ Net), V7C (MSFT +820 $ Net statt +2141 $ bei V7A durch BE/Trail).

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.