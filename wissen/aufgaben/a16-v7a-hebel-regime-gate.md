---
type: Task
title: 'A16: Test V7A: Hebel- & Regime-Gate (v7a_atr_regime_gate) auf Basis von v6_mid_base vorbereiten und ausführen'
description: Vorbereitung, Testung und Evaluierung von V7A (80x-Hebel nur bei ausreichendem
  KO-Puffer und Regime-Schwellen, sonst Fallback-Kaskade 60x -> 30x -> kein Trade)…
task_status: offen
phase: 2 Planung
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [Regime-Gates auf KO-Rate, MaxDD, Testsplit und OOT-Netto sauber zu messen.](Als Projektleitung möchte ich Test V7A als isolierte Aufgabe vorbereiten und auswerten lassen, um den Einfluss des Hebel-/Regime-Gates auf KO-Rate, MaxDD, Testsplit und OOT-Netto sauber zu messen.)

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
