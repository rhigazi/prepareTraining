---
type: Task
title: "A27: Subagenten auf gpt-6-luna umstellen"
description: Die fünf projektdefinierten OpenCode-Subagenten werden auf `opencode-go/gpt-6-luna` eingestellt.
task_status: in Planung
phase: 2 Planung
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-6-subagenten-modell.md
feature: /features/f20-subagenten-modell.md
owner: ai
aktuell: "planner: schärft TDD-Testfälle und Konfigurationsprüfung"
---

# Ziel

Die projektdefinierten Subagenten `planner`, `coder`, `reviewer`, `tester` und `documenter` explizit auf `opencode-go/gpt-6-luna` einstellen. Das Modell des Hauptagenten bleibt unverändert.

# Akzeptanzkriterien

- In allen fünf Dateien unter `.opencode/agents/` ist das Feld `model` exakt `opencode-go/gpt-6-luna`.
- Das Feld `model` in `opencode.jsonc` bleibt unverändert; der Kommentar zur Modellaufteilung stimmt mit der Konfiguration überein.
- Sonstige Agent-Einstellungen und Berechtigungen bleiben unverändert.
- Die aktualisierte Agent-Konfiguration wird von OpenCode erkannt.

# Testfälle (TDD)

- **A27.T1:** Prüfe die Frontmatter aller fünf Projektagenten; jedes `model` ist exakt `opencode-go/gpt-6-luna`.
- **A27.T2:** Vergleiche `opencode.jsonc` mit dem Ausgangszustand; das Hauptagent-Modell bleibt `opencode-go/muse-ember-1.1-free`.
- **A27.T3:** Prüfe den Diff der fünf Agent-Dateien; abgesehen vom Modellfeld bleiben vorhandene Inhalte und Berechtigungen unverändert.
- **A27.T4:** Lade bzw. validiere die OpenCode-Konfiguration mit den verfügbaren Projektwerkzeugen; alle fünf Agenten werden ohne Konfigurationsfehler erkannt.

# Kontext

Die Agenten sind projektdefiniert in `.opencode/agents/`. Laut OpenCode-Dokumentation verwendet ein Subagent sein konfiguriertes Modell; das Hauptagent-Modell wird separat festgelegt. Die Änderung betrifft daher nur die fünf Projektagenten und nicht eingebaute OpenCode-Subagenten.

# Betroffene Dateien

- `.opencode/agents/planner.md`
- `.opencode/agents/coder.md`
- `.opencode/agents/reviewer.md`
- `.opencode/agents/tester.md`
- `.opencode/agents/documenter.md`
- `opencode.jsonc` (Kommentar zur Modellaufteilung)

# Ergebnisse

Noch keine Einträge.
