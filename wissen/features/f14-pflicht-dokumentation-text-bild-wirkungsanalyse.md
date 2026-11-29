---
type: Feature
title: Pflicht-Dokumentation mit Text + Bild & Wirkungsanalyse für Experimente
description: Jedes Experiment im Abschlussbericht enthält Text und ein passendes Diagramm mit Wirkungsanalyse (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung).
status: umgesetzt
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

Umgesetzt (A21, Stand 2026-11-29). Generator `rl_trader/generate_experiment_charts.py` (21 Chart-Specs, matplotlib `Agg`, deterministische PNGs), Abschlussbericht `rl_trader/reports/abschlussbericht.md` mit je Experiment vier Bausteinen (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung), Index und Caption-Metadaten (`Run:`/`Split:`/`Skript:`), Parser `parse_experiment_sections` und Validator `validate_report` (0 Fehler). 21 Figuren in `rl_trader/reports/figures/`. Tests: `test_generate_experiment_charts.py` 11 passed; Gesamtsuite rl_trader 127 passed. T21.9 (Run-Checksummen) als Eigenschaft des read-only Generators, manuell verifiziert. Datenlücken für frühe Experimente (F2/F6) als Lücke ausgewiesen (keine erfundenen Zahlen). A21.008 (Doku/KB/Push/Telegram) abgeschlossen; Telegram-Konfiguration (`config.json`) nicht vorhanden → Meldung im Chat dokumentiert. User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md).