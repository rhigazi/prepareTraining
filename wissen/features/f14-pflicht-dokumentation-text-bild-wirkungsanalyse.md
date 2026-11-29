---
type: Feature
title: Pflicht-Dokumentation mit Text + Bild & Wirkungsanalyse für Experimente
description: Jedes Experiment im Abschlussbericht enthält Text und ein passendes Diagramm mit Wirkungsanalyse (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung).
status: offen
priority: hoch
---

# Ziel

Jedes Experiment im Abschlussbericht (inkl. künftiger Läufe und Nachdokumentationen) kombiniert Text und Visualisierung so, dass direkt nachvollziehbar wird, welcher Eingriff/Parameter welche Wirkung auf PnL, Drawdown, KOs/Exits und Splits hatte — und wo die Grenzen der Aussage liegen.

# Umfang

- Nachdokumentation aller Experimente (F1–F15, V6/V7 RL-Experimente) mit den vier Bausteinen: Ausgangslage & Eingriff, Wirkungs-Text, Bild (Chart), Bild-Erklärung.
- Wirkungs-Text: wo hat der Eingriff geholfen (Testsplit, MaxDD, KO-Rate, gezielte Ticker/Splits), wo geschadet/kaum gewirkt (geringere OOT-Nettorendite, früh abgeschnittene Gewinner, Fee-Frass, Überlagerung), welche Datenlücken/Stichprobengrenzen.
- Bild: klares, auf die Kernwirkung zugeschnittenes Chart (PnL-/Drawdown-/KO-Vergleich je Variante oder Ticker-Breakdown), mit Achsenbeschriftungen, Einheiten ($, %, Anzahl) und Vergleichsbezug.
- Bild-Erklärung: was das Bild zeigt und welcher Mechanismus dahintersteckt.
- Reproduzierbarkeit: Datum/Run-Bezug, Split-Angabe, generierendes Skript/Artefakt; bestehende Runs read-only.
- PNG via matplotlib in `rl_trader/reports/figures/`.

# Aufgaben

- [A21: Pflicht-Dokumentation Text + Bild & Wirkungsanalyse für alle Experimente](/aufgaben/a21-pflicht-dokumentation-text-bild-wirkungsanalyse.md)

# Stand

Noch nicht gestartet. User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md).