---
type: Task
title: 'A19: Regime- & ATR-Analyse für NVDA und V auf Basis von v7b_v6mid_1h / v6_mid_base (1Hour)'
description: Diagnose der hohen KO-Raten und Nettoverluste bei NVDA (-727 $, KO-Rate
  58,3 % in A17/v7b_v6mid_1h) und V (-494 $, KO-Rate 44,4 %) sowie Einordnung von
  GOOG (-…
task_status: offen
phase: 2 Planung
priority: mittel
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

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [Als Projektleitung möchte ich eine Regime- und ATR-Analyse für NVDA und V erhalten, um die Ursachen der hohen KO-Raten und Verluste zu verstehen und gezielte Risikoregeln vor dem nächsten Variantenlauf festzulegen.](Als Projektleitung möchte ich eine Regime- und ATR-Analyse für NVDA und V erhalten, um die Ursachen der hohen KO-Raten und Verluste zu verstehen und gezielte Risikoregeln vor dem nächsten Variantenlauf festzulegen.)

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
