---
type: Task
title: 'A18: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)
  vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7C (Kombination aus Hebel-/Regime-Gate
  V7A und Break-Even-/Trailing-Schutz V7B) auf Basis von v6_mid_base (1Hour, ml…
task_status: offen
phase: 2 Planung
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.](Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.)

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
