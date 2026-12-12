---
type: User Story
title: "US-6: Einheitliches Modell für Projekt-Subagenten"
description: Die fünf projektdefinierten Subagenten verwenden das gewünschte OpenCode-Modell.
story_status: umgesetzt
priority: mittel
---

# Story

Als Projektleitung möchte ich alle projektdefinierten Subagenten auf `opencode-go/gpt-6-luna` einstellen, damit sie konsistent mit diesem Modell arbeiten.

# Akzeptanzkriterien

- `planner`, `coder`, `reviewer`, `tester` und `documenter` sind explizit auf `opencode-go/gpt-6-luna` konfiguriert.
- Das Modell des Hauptagenten bleibt unverändert.
- Die Projektkonfiguration dokumentiert die Modellaufteilung korrekt.

# Technische Hinweise

Die Agent-Modelle stehen in `.opencode/agents/*.md`; die Hauptagent-Konfiguration steht in `opencode.jsonc`.
