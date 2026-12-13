---
type: User Story
title: 'US-1: Pflicht-Dokumentation mit Text + Bild & Wirkungsanalyse für Experimente'
description: Jedes Experiment im Abschlussbericht muss Text und Visualisierung kombinieren, um die Wirkung von Eingriffen/Parametern auf PnL, Drawdown, KOs/Exits und Splits nachvollziehbar zu machen (inkl. Grenzen der Aussage).
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich, dass jedes Experiment im Abschlussbericht Text und ein passendes Diagramm mit Wirkungsanalyse enthält, damit die Wirkung von Eingriffen/Parametern auf PnL, Drawdown, KOs/Exits und Splits direkt nachvollziehbar ist — und wo die Grenzen der Aussage liegen (kleine Stichproben, Regime-/Pfad-Effekte, fehlende Splits).

# Akzeptanzkriterien

- Jeder Experiment-Abschnitt im Abschlussbericht enthält genau vier Bausteine: (1) Ausgangslage & Eingriff, (2) Wirkungs-Text, (3) zugehöriges Bild (Chart), (4) Bild-Erklärung.
- Im Wirkungs-Text steht explizit, welche Maßnahme/Schwelle welche Auswirkung (positiv/negativ/neutral) hatte (z. B. Testsplit, MaxDD, KO-Rate, gezielte Ticker/Splits).
- Bei jedem Bild steht eine klare Erklärung, was gezeigt wird und welcher Mechanismus dahintersteckt (und warum ein Chart kein eigenständiges Handelssignal ersetzt).
- Jeder Chart zeigt genau eine zentrale Wirkung mit sauberen Achsenbeschriftungen, Einheiten ($, %, Anzahl) und Vergleichsbezug.
- Datum/Run-Bezug, Split-Angabe und generierendes Skript/Artefakt sind beim Bild angegeben (Reproduzierbarkeit); bestehende Runs bleiben read-only.
- Bestehende Runs unberührt; Doku/Report/KB aktualisiert; Push erfolgt.

# Technische Hinweise

- Bild-Format: PNG via matplotlib, gespeichert in `rl_trader/reports/figures/<experiment>_<chart>.png`.
- Reproduzierbar per Skript (Erweiterung von `analyze_regime_atr.py` oder neues Skript `generate_experiment_charts.py`).
- Scope: alle Experimente (F1–F15, V6/V7 RL-Experimente).
- Abschlussbericht: pro Experiment-Report (v6_mid_1h.md, v6_mid_ko_1h.md, v7_variants_1h.md, v7_regime_atr_nvda_v.md) ergänzen.