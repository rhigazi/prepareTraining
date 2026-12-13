---
type: Task
title: 'A33: PM-Tool neue Version integrieren (wissen/ unverändert)'
description: 'Neue Version des PM Tools aus /content/pmTool per definitions/setup.sh --force nach prepareTraining verteilen (ohne --wissen). Die bestehende Wissensdatenbank wissen/ (77 Dateien) bleibt inhaltlich unverändert — dort nur die üblichen Append-Einträge (Aufgabe, Entscheidungslog, Features, Projekt-Log). Projektspezifisches bleibt erhalten: Modellwahl (prepareTraining), Agent experimenter, tools/bootstrap.sh, Trainings-Zeilen in .gitignore, komplette Trainings-Codebasis.'
task_status: offen
phase: 0 Annahme
priority: hoch
assigned_to: planner
owner: ai
aktuell: "PM: Aufgabe angelegt, planner beauftragt"
---

# Ziel

Die neue Version des PM Tools (`/content/pmTool`, Entwicklungsrepo; Auslieferung über `definitions/setup.sh`) in dieses Projekt integrieren, **ohne die vorhandene Wissensdatenbank `wissen/` zu verändern**. Danach läuft die App/PM-Umgebung auf dem neuen Stand (u. a. Session-Laufzeit mit Claim/Abgleich, Sessions-API, neue Tests, Skills `duckdb-docs` + `okf-knowledge-base`).

# Kontext & Entscheidungen der Projektleitung (2026-12-13)

- **Modellwahl:** prepareTraining-Modelle bleiben — `opencode-go/nemotron-3.5-lightning-free` in `opencode.jsonc` (Hauptagent) und in den Agenten-Frontmatters. Nach `setup.sh --force` stellt der `coder` diese Zeilen gezielt wieder her (pmTool würde `opencode/subq-savant-1.4-free` setzen). Kein Test hängt am Modell (pmTool `test_agents_regel.py` geprüft: keine Modell-Assertions).
- **Umfang:** Volle Verteilung per `setup.sh --force` **ohne `--wissen`** — `AGENTS.md`, `.opencode/agents/`, `.opencode/skills/`, `opencode.jsonc`, `tools/`, `app/`, `definitions/verify.sh` + `definitions/wissen-vorlage/`. Dev-Repo-Dateien der pmTool-Wurzel (`start.sh`, `conftest.py`, `PMTool.ipynb`, `README.md`, `docs/`) werden NICHT mitkopiert (vom Setup so vorgesehen; `test_start_skript.py` überspringt sich ohne `start.sh` selbst).
- **QMD/Graphify:** Setup darf die Einrichtung versuchen (kein `--no-qmd`/`--no-graphify`). CLIs fehlen in diesem Container aktuell (qmd/graphify/node/npm nicht im PATH) — best-effort, ein Fehlschlag darf den Lauf nicht abbrechen; `verify.sh` meldet fehlende Teile nur als Hinweis.
- **`.gitignore`:** NIEMALS per pmTool-Datei überschreiben (Trainings-Zeilen). Nur ergänzen: Session-Muster (schon vorhanden, Musterabgleich durch setup.sh) + neuer Block „Aufgaben-Sperren (A47)" mit `wissen/aufgaben/.sperren/` (fehlt aktuell).

# Akzeptanzkriterien

- **Wissensschutz (hartes Kriterium):** Vor dem Setup-Lauf Hash-Snapshot aller Dateien unter `wissen/` ziehen (SHA-256-Liste, Ablage außerhalb von `wissen/`, z. B. `/tmp/opencode/a33-wissen-vorher.txt`). Nachher-Vergleich: **kein** bestehender Inhalt geändert/gelöscht. Erlaubte `wissen/`-Änderungen ausschließlich: diese Aufgaben-Datei + Index-Eintrag, Entscheidungslog-Eintrag, `features.md`-Eintrag, `log.md`-Eintrag (alle nur append/ergänzend). `git status -- wissen/` muss genau diese Dateien zeigen. **Verboten:** `setup.sh --wissen` (mit oder ohne `--force`) auf dieses Projekt — würde das Gerüst über die echte Datenbank kopieren.
- **Verteilung vollständig:** Nach dem Lauf entsprechen die verteilten Pfade (`AGENTS.md`, `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md`, `.opencode/skills/{graphify,qmd-wissenssuche,duckdb-docs,okf-knowledge-base}`, `opencode.jsonc`, `tools/*` inkl. neu `session_abgleich.py` + Tests, `app/*` inkl. neu `sessions_api.py`, `static/js/sessions.js` + neue Tests, `definitions/verify.sh`, `definitions/wissen-vorlage/`) der pmTool-Definition — **außer** den Modell-Zeilen (s. Entscheidung oben).
- **Erhalt prepareTraining-Eigenes:** `.opencode/agents/experimenter.md` unverändert; `tools/bootstrap.sh` unverändert (setup löscht nie — Vorher/Nachher prüfen); Trainings-Code (`rl_trader/`, `production_models/`, Trainingsskripte im Root, CSVs) nicht im Diff; `.gitignore`: alle bisherigen Zeilen erhalten, nur Ergänzungen (s. o.).
- **Tests:** Baseline vor der Integration (2026-12-13, `tester`, getrennte Läufe wegen bekannter A29-Conftest-Kollision bei Wurzel-Collection): `app/tests` **1611 passed / 79 skipped / 0 failed**, `tools/tests` **137 passed / 13 skipped / 0 failed**, Git danach sauber. Nach der Integration: beide Suites erneut getrennt laufen — **keine neuen Fehler** gegenüber Baseline (neue pmTool-Tests, z. B. Sessions, müssen grün laufen; die Selbst-Skips `test_start_skript` ohne `start.sh` und `test_verteilung` ohne `definitions/setup.sh` im Zielprojekt bleiben Skips).
- **Verify:** `bash definitions/verify.sh /content/prepareTraining` Exit 0 (QMD-/Graphify-Hinweise als Warnungen zulässig, keine `bad`-Befunde).
- **Smoke:** App-Server kurz mit `BUNDLE_ROOT=/content/prepareTraining/wissen` starten, Start+UI-Auslieferung und Sessions-Endpunkt prüfen, danach sauber beenden. Keine Session-Laufzeitdateien committen (gitignored).
- **Workflow:** Umsetzung nur über Subagenten (`planner` → Freigabe-Gate → `coder` → `reviewer` → `tester` → `documenter`); PM committet + pusht nach grünem Tester. Entscheidungslog, `features.md`, `log.md` werden eingetragen.

# Betroffene Dateien (Auswahl)

- Verteilung (per `bash /content/pmTool/definitions/setup.sh /content/prepareTraining --force`): `AGENTS.md`, `opencode.jsonc`, `.opencode/agents/*.md`, `.opencode/skills/`, `tools/` (inkl. `tools/tests/`), `app/` (inkl. `app/tests/`, `app/static/`), `definitions/verify.sh`, `definitions/wissen-vorlage/`, `.gitignore` (nur Anhänge).
- Manuelle Korrekturen (`coder`): Modell-Zeilen in `opencode.jsonc` + `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md` zurück auf prepareTraining-Werte; `.sperren`-Block in `.gitignore`.
- `wissen/` nur append: `aufgaben/a33-*.md` (diese Datei), `aufgaben/index.md`, `entscheidungen/log.md`, `features.md`, `log.md`.

# Plan (planner)

Wird vom `planner`-Subagenten als granulare TDD-Pakete ergänzt (Reihenfolge Snapshot → Setup → Korrekturen → Review → Tests → Doku), bevor die Freigabe der Projektleitung abgewartet wird.
