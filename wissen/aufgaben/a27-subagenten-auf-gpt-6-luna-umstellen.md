---
type: Task
title: "A27: Subagenten auf gpt-6-luna umstellen"
description: Die fünf projektdefinierten OpenCode-Subagenten werden auf `opencode-go/gpt-6-luna` eingestellt.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-6-subagenten-modell.md
feature: /features/f20-subagenten-modell.md
owner: ai
aktuell: ""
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
- **A27.T6 (Scope-Abgrenzung):** Prüfe den Konfigurations-Diff (`git diff --name-only -- .opencode/agents opencode.jsonc`): Er enthält exakt die sechs Dateien aus A27-U1. Erwartete A27-Aufgabendokumentation in `wissen/aufgaben/` ist Prozessnachweis und zählt nicht zum Konfigurations-Diff. Globale Agenten und eingebaute OpenCode-Subagenten werden nicht geändert und sind nicht im Scope.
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

## 2026-12-12 — coder: Umsetzung A27-U1

- **Ergebnis:** A27-U1 änderte ausschließlich die fünf `model`-Zeilen auf `opencode-go/gpt-6-luna` sowie den Kommentar zur Modellaufteilung in `opencode.jsonc`. Das Hauptagentmodell blieb unverändert.
- **Betroffene Dateien:** `.opencode/agents/planner.md`, `.opencode/agents/coder.md`, `.opencode/agents/reviewer.md`, `.opencode/agents/tester.md`, `.opencode/agents/documenter.md` und `opencode.jsonc` (nur Kommentar).
- **TDD-Nachweise:** A27.T1–T7 bestanden: T1 Modellwerte aller fünf Agenten; T2 Hauptagentmodell unverändert; T3 Kommentar passend und sonst `opencode.jsonc` unverändert; T4 `opencode debug agents` erkannte alle fünf Agenten; T5 nur die fünf `model`-Zeilen geändert; T6 genau sechs Dateien im Scope; T7 atomare, vollständige Umsetzung.
- **Offene Punkte:** Der optionale Live-Smoke A27.T8 wurde nicht ausgeführt.

## 2026-12-12 — reviewer: finales Review

- **Ergebnis:** Review-Freigabe erteilt; es gibt keine behobenenpflichtigen Befunde.
- **Befunde:** A27.T4–T7 wurden durch PM-Nachweise bestätigt. Die Abgrenzung von T6 — Aufgabendokumentation in `wissen/aufgaben/` gegenüber dem Konfigurations-Diff — wird akzeptiert.
- **Hinweis:** Nach Abschluss des Reviews soll die `aktuell`-Zeile angepasst werden; das erledigt der PM.

## 2026-12-12 — tester: Verifikation A27

- **Ergebnis:** A27.T1–T4 bestanden (PASS): alle fünf Agenten verwenden exakt `opencode-go/gpt-6-luna`, das Hauptagentmodell blieb unverändert, der Kommentar beschreibt die Modellaufteilung korrekt und `opencode debug agents` erkennt alle fünf Projektagenten. A27.T6 (Scope-Abgrenzung) bestanden (PASS).
- **Verifikation:** `bash definitions/verify.sh .` erfolgreich; Abschnitt 2 bestätigt, dass alle fünf Agentdateien vorhanden sind.
- **T7 (Atomarität/Vollständigkeit):** Der Endzustand ist vollständig; es gibt keine weitere offene Aufgabe mit Dateikonflikt. Die historische Einzelschritt-Atomarität ist durch den einzelnen A27-U1-Coder-Auftrag und den vollständigen finalen Diff belegt, aber unabhängig nur eingeschränkt rekonstruierbar.
- **Hinweis:** `duckdb-docs` ist global nicht installiert; das ist nicht blockernd.

## 2026-12-12 — PM: A27 abgeschlossen

- **Abnahme:** A27.T1–T7 akzeptiert. T7 stützt sich auf den einzelnen A27-U1-Coder-Auftrag, den vollständigen Diff der sechs Konfigurationsdateien und den fehlenden Dateikonflikt; es gab keinen partiellen Zwischencommit.
- **Stand:** F20 und US-6 umgesetzt; Konfigurationsänderung in Commit `f65d9c3` gepusht. Der optionale Live-Smoke T8 wurde nicht ausgeführt.
