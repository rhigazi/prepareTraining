---
type: Task
title: "A27: Subagenten auf gpt-6-luna umstellen"
description: Die fünf projektdefinierten OpenCode-Subagenten werden auf `opencode-go/gpt-6-luna` eingestellt.
task_status: in Umsetzung
phase: 3 Umsetzung
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-6-subagenten-modell.md
feature: /features/f20-subagenten-modell.md
owner: ai
aktuell: "coder: setzt A27-U1 atomar über fünf Agenten und opencode.jsonc um"
freigabe: true
---

# Ziel

Die projektdefinierten Subagenten `planner`, `coder`, `reviewer`, `tester` und `documenter` explizit auf `opencode-go/gpt-6-luna` einstellen. Das Modell des Hauptagenten bleibt unverändert.

# Akzeptanzkriterien

- Im Scope sind ausschließlich die fünf projektdefinierten Agenten `planner`, `coder`, `reviewer`, `tester` und `documenter` unter `.opencode/agents/`. Globale Agenten und eingebaute OpenCode-Subagenten sind nicht im Scope und bleiben unverändert.
- In allen fünf Dateien unter `.opencode/agents/` ist das Feld `model` exakt `opencode-go/gpt-6-luna`.
- Das Feld `model` in `opencode.jsonc` bleibt unverändert auf `opencode-go/muse-ember-1.1-free` (Hauptagent-Modell bleibt `muse-ember` unverändert); nur der Kommentar in `opencode.jsonc` wird angepasst und beschreibt die Modellaufteilung zutreffend: Hauptagent `muse-ember`, die fünf projektdefinierten Subagenten `gpt-6-luna`.
- Sonstige Agent-Einstellungen und Berechtigungen bleiben unverändert; die Änderung umfasst genau sechs Konfigurationsdateien (fünf Agent-Dateien plus `opencode.jsonc` nur am Kommentar).
- Die aktualisierte Agent-Konfiguration wird von OpenCode erkannt; Nachweis ist der Integrationstest A27.T4 mit `opencode debug agents`.
- Die Umsetzung erfolgt in einem einzigen atomaren Schritt A27-U1 über genau diese sechs Konfigurationsdateien. Es gibt keine parallele Aufgabe mit Dateikonflikt; ein nur teilweise umgestellter Stand gilt nicht als abgeschlossen.
- T8 (Live-Smoke mit einem echten Subagentenlauf) ist optional und wird nicht zur Akzeptanzhürde erhoben.

# Testfälle (TDD)

- **A27.T1:** Prüfe die Frontmatter aller fünf Projektagenten (`planner`, `coder`, `reviewer`, `tester`, `documenter`); jedes `model` ist exakt `opencode-go/gpt-6-luna` — kein `muse-ember` und kein anderer Modellwert mehr in den fünf Dateien.
- **A27.T2:** Vergleiche `opencode.jsonc` mit dem Ausgangszustand; das Hauptagent-Modell bleibt unverändert `opencode-go/muse-ember-1.1-free`.
- **A27.T3:** Prüfe den Kommentar in `opencode.jsonc`; er stimmt mit der Konfiguration überein (Hauptagent auf `muse-ember`, fünf projektdefinierte Subagenten auf `gpt-6-luna`) und enthält keine veraltete Aussage, dass alle Agenten auf `muse-ember` laufen. Abgesehen vom Kommentar bleibt `opencode.jsonc` unverändert.
- **A27.T4 (Integrationstest):** Führe `opencode debug agents` aus; der Befehl läuft ohne Konfigurationsfehler durch und listet alle fünf Projektagenten mit dem Modell `opencode-go/gpt-6-luna`. Ersetzt einen Live-Smoke als Nachweis der OpenCode-Erkennung.
- **A27.T5:** Prüfe den Diff der fünf Agent-Dateien; je Datei ist nur das Feld `model` geändert. Sonstige Inhalte, Beschreibungen und Berechtigungen bleiben unverändert.
- **A27.T6 (Scope-Abgrenzung):** Prüfe den Gesamt-Diff; geändert werden genau die sechs Konfigurationsdateien aus A27-U1. Globale Agenten und eingebaute OpenCode-Subagenten werden nicht geändert und sind nicht im Scope.
- **A27.T7 (Atomarität/Vollständigkeit):** Prüfe, dass A27-U1 alle sechs Dateien in einem Schritt umfasst und kein Zwischenstand mit nur teilweise auf `gpt-6-luna` umgestellten Agenten als abgeschlossen gilt; es darf keine parallele Aufgabe mit Dateikonflikt auf denselben Dateien geben.

Hinweis: **A27.T8 (Live-Smoke)** — ein echter Lauf eines Subagenten auf `gpt-6-luna` — ist optional und keine Akzeptanzhürde. Akzeptanznachweis ist T4 (`opencode debug agents`).

# Kontext

Die Agenten sind projektdefiniert in `.opencode/agents/`. Laut OpenCode-Dokumentation verwendet ein Subagent sein konfiguriertes Modell; das Hauptagent-Modell wird separat in `opencode.jsonc` festgelegt. Die Änderung betrifft daher nur die fünf Projektagenten und nicht globale Agenten oder eingebaute OpenCode-Subagenten. Das Hauptagent-Modell bleibt `muse-ember` unverändert; in `opencode.jsonc` wird nur der Kommentar zur Modellaufteilung angepasst.

# Betroffene Dateien

- `.opencode/agents/planner.md`
- `.opencode/agents/coder.md`
- `.opencode/agents/reviewer.md`
- `.opencode/agents/tester.md`
- `.opencode/agents/documenter.md`
- `opencode.jsonc` (nur Kommentar zur Modellaufteilung; `model` unverändert)

# Umsetzungsschritte

- **A27-U1 (einziger, atomarer Schritt):** In allen fünf Agent-Dateien das Feld `model` auf `opencode-go/gpt-6-luna` setzen und in `opencode.jsonc` nur den Kommentar zur Modellaufteilung anpassen — zusammen über genau die sechs oben genannten Konfigurationsdateien. Keine parallele Aufgabe mit Dateikonflikt auf diesen Dateien.

# Ergebnisse

## 2026-12-12 — planner: Planung (Plan für A27)

- **Ergebnis:** Geschärften Plan für A27 festgelegt; die bisherigen Testfälle A27.T1–T4 wurden durch die geschärften Testfälle A27.T1–T7 ersetzt.
- **Scope-Entscheidung:** Nur die fünf projektdefinierten Agenten `planner`/`coder`/`reviewer`/`tester`/`documenter` werden umgestellt. Globale Agenten und eingebaute OpenCode-Subagenten sind nicht im Scope und bleiben unverändert.
- **Modell-Entscheidung:** Die fünf Subagenten erhalten exakt `opencode-go/gpt-6-luna`. Das Hauptagent-Modell bleibt `opencode-go/muse-ember-1.1-free` (`muse-ember`) unverändert; in `opencode.jsonc` wird nur der Kommentar zur Modellaufteilung dokumentiert/angepasst.
- **Nachweis-Entscheidung:** A27.T4 (`opencode debug agents`) ist der Integrationstest für die OpenCode-Erkennung. T8 Live-Smoke bleibt optional und wird nicht zur Akzeptanzhürde.
- **Umsetzungsschnitt:** Ein einziger atomarer Schritt A27-U1 über genau sechs Konfigurationsdateien (fünf Agent-Dateien plus `opencode.jsonc`-Kommentar); keine parallele Aufgabe mit Dateikonflikt.
- **Offene Punkte:** Umsetzung durch `coder`, danach Review und Test (T1–T7) ausstehend. Keine Umsetzung in diesem Planungsschritt durchgeführt.
