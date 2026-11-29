---
type: Task
title: 'A20: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)
  auf Basis von v6_mid_base (1Hour)'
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
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.](Als Projektleitung möchte ich Test V7C als isolierte Aufgabe vorbereiten und auswerten lassen, um das Zusammenspiel von Regime-Gate und Break-Even/Trailing zu prüfen und gegen V7A, V7B und v6_mid_base zu vergleichen.)

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
