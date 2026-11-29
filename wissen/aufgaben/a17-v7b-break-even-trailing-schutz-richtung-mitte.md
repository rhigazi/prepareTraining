---
type: Task
title: 'A17: Test V7B: Break-Even- & Trailing-Schutz Richtung Mitte (v7b_mid_breakeven_trail)
  vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7B (Break-Even-/Trailing-Schutz
  Richtung Mitte nach Teilweg inkl. 10 $/20 $ Gebührenabdeckung, monotonem Trail sowie…
task_status: offen
phase: 2 Planung
priority: mittel
assigned_to: coder
user_story: Als Projektleitung möchte ich Test V7B als isolierte Aufgabe vorbereiten
  und auswerten lassen, um Testsplit und OOT-Ertrag durch Break-Even- und Trailing-Schutz
  zu stabilisieren.
owner: ai
freigabe: true
---

# Ziel

Vorbereitung, Testung und Evaluierung von V7B (Break-Even-/Trailing-Schutz Richtung Mitte nach Teilweg inkl. 10 $/20 $ Gebührenabdeckung, monotonem Trail sowie KO- und Mid-Target-Vorrang) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner rl_trader/runs/v7b_*.

# Akzeptanzkriterien

- Unit-/Env-Tests für be_stop_price, be_armed/be_stop_price/be_stop_hit, Zähler (be_armed_count, be_stop_count, trail_updates) sowie KO-/Mid-Vorrang sind grün.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte in rl_trader/runs/v7b_* ohne bestehende Runs zu überschreiben.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Fehler-/Regime-Notiz zu NVDA, GOOG und V sowie Vergleich gegen v6_mid_base sind im Report (rl_trader/reports/v7_variants_1h.md) und in der Wissensdatenbank dokumentiert.
- Push und Telegram-Meldung via tools/telegram_send.py sind nach Abschluss erfolgt.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [Als Projektleitung möchte ich Test V7B als isolierte Aufgabe vorbereiten und auswerten lassen, um Testsplit und OOT-Ertrag durch Break-Even- und Trailing-Schutz zu stabilisieren.](Als Projektleitung möchte ich Test V7B als isolierte Aufgabe vorbereiten und auswerten lassen, um Testsplit und OOT-Ertrag durch Break-Even- und Trailing-Schutz zu stabilisieren.)

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
