---
type: Task
title: 'A21: Pflicht-Dokumentation Text + Bild & Wirkungsanalyse für alle Experimente'
description: Jedes Experiment im Abschlussbericht (F1–F15, V6/V7) erhält Text + passendes Bild (PNG) mit Wirkungsanalyse (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung), Reproduzierbarkeit und unberührte Runs.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md
feature: /features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md
owner: ai
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
---

# Ziel

Jedes Experiment im Abschlussbericht (inkl. künftiger Läufe und Nachdokumentationen) kombiniert Text und Visualisierung so, dass direkt nachvollziehbar wird, welcher Eingriff/Parameter welche Wirkung auf PnL, Drawdown, KOs/Exits und Splits hatte — und wo die Grenzen der Aussage liegen (kleine Stichproben, Regime-/Pfad-Effekte, fehlende Splits). Bestehende Runs bleiben read-only; Doku/Report/KB aktualisiert; Push erfolgt.

# Akzeptanzkriterien

- Jedes Experiment-Abschnitt im Abschlussbericht enthält genau vier Bausteine: (1) Ausgangslage & Eingriff, (2) Wirkungs-Text, (3) zugehöriges Bild (Chart), (4) Bild-Erklärung.
- Im Wirkungs-Text steht explizit, welche Maßnahme/Schwelle welche Auswirkung (positiv/negativ/neutral) hatte.
- Bei jedem Bild steht eine klare Erklärung, was gezeigt wird und welcher Mechanismus dahintersteckt.
- Jeder Chart zeigt genau eine zentrale Wirkung mit sauberen Achsenbeschriftungen, Einheiten ($, %, Anzahl) und Vergleichsbezug.
- Datum/Run-Bezug, Split-Angabe und generierendes Skript/Artefakt sind beim Bild angegeben; bestehende Runs unberührt.
- PNG via matplotlib in `rl_trader/reports/figures/`.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Feature: [F14](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Scope: alle Experimente (F1–F15, V6/V7 RL-Experimente): Datenpipeline, Modelltraining, Hyperparameter-Suche, Annotation, Produktions-Bundles, Re-Training, RL-Trading-Prototyp, RL-Experimente, V6, V7A/B/C, Regime-ATR.
- Bestehende Reports: rl_trader/reports/v6_mid_1h.md, v6_mid_ko_1h.md, v7_variants_1h.md, v7_regime_atr_nvda_v.md, v2_ml4t_1h_regime_filter.md.
- Chart-Tooling: matplotlib/seaborn (prüfen ob installiert), Skript-Erweiterung von analyze_regime_atr.py oder neues Skript generate_experiment_charts.py.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.