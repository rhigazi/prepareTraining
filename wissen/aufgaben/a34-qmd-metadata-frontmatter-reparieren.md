---
type: Task
title: 'A34: QMD-Metadata-Frontmatter reparieren (8 Dateien mit ungültigem YAML)'
description: '8 Dateien unter wissen/ haben unquotierte title-/description-Werte mit ": " im Frontmatter; QMD kann ihre Metadaten nicht extrahieren und schließt sie von der gefilterten Suche aus. Nur diese Frontmatter-Zeilen quoten (Single Quotes), Body byte-identisch lassen; danach meldet QMD 0 Metadata-Fehler.'
task_status: offen
phase: 2 Planung
priority: mittel
assigned_to: coder
owner: ai
aktuell: "PM: Aufgabe angelegt und zur Delegation an eine neue Session bereit; Umsetzung erst nach Planung (planner) + Freigabe der Projektleitung (App)"
---

# Ziel

Die 8 Dateien unter `wissen/` mit ungültigem Frontmatter-YAML so reparieren, dass QMD ihre Metadaten wieder extrahieren kann (Status `Metadata: 8 need extraction` → 0). Die Reparatur berührt ausschließlich die betroffenen Frontmatter-Zeilen; der Body jeder Datei bleibt byte-identisch.

# Kontext & Befund (PM, 2026-12-13)

- QMD meldet im Status (`python3 tools/qmd_wissen.py status` bzw. `qmd status` im Projekt): `Metadata: 8 need extraction (run qmd update; excluded from --filter searches)`. In der Index-DB (`.qmd/index.sqlite`, Tabelle `document_metadata`) tragen genau 8 Dokumente einen `extraction_error` der Form `invalid frontmatter YAML: Nested mappings are not allowed in compact mappings …`.
- Ursache: unquotierte YAML-Skalare, die `: ` (Doppelpunkt + Leerzeichen) enthalten. YAML liest den Teil nach dem ersten `: ` als verschachtelte Mapping-Einleitung und bricht ab. Betroffen sind `title:`-Werte in den User Stories und ein `description:`-Wert:

  | Datei | Feld |
  |---|---|
  | `features/f23-ko-dauer-je-hebel.md` | `description:` (Zeile 3) |
  | `projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md` | `title:` (Zeile 2) |
  | `projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md` | `title:` |
  | `projekt/user-stories/us-3-experiment-v8b-spaeterer-be-trail.md` | `title:` |
  | `projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md` | `title:` |
  | `projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md` | `title:` |
  | `projekt/user-stories/us-8-strategie-verhaeltnis-optimierung-reporting.md` | `title:` |
  | `projekt/user-stories/us-10-c1-auswertung-test-oot.md` | `title:` |

- Der Body der Dateien ist von der Suche **nicht** betroffen (BM25/Vektor finden sie — z. B. war `us-10-…` Top-Treffer der `suche "Freigabe-Gate"`-Probe am 2026-12-13); ausgeschlossen sind sie nur von der *gefilterten* (Metadata-)Suche.
- Das Quotieren ist im Bestand bereits Konvention, z. B. `title: 'A33: …'` in dieser Aufgaben-Datei und anderen Aufgaben. Single-Quotes brauchen in YAML nur die Verdopplung eines enthaltenen `'`.

# Akzeptanzkriterien

- **T34.01 (Scope):** `git diff` zeigt ausschließlich Frontmatter-Zeilen in genau den 8 oben gelisteten Dateien — keine Body-Änderung, keine weitere Datei (außer den üblichen Doku-Appends aus dem Workflow und dieser Aufgaben-Datei/Index selbst).
- **T34.02 (YAML):** Das Frontmatter aller Markdown-Dateien unter `wissen/` parst fehlerfrei als YAML (prüfbares Skript, z. B. `yaml.safe_load` über jeden `---`-Block; vorher: genau die 8 Dateien rot).
- **T34.03 (QMD):** Nach `python3 tools/qmd_wissen.py update` meldet `qmd status` **keine** Zeile `Metadata: N need extraction` mehr (bzw. 0); in `.qmd/index.sqlite` hat kein Dokument mehr einen `extraction_error` in `document_metadata`.
- **T34.04 (Probe):** Eine dokumentierte gefilterte Suche (Metadata-Filter, Syntax aus `qmd search --help` übernehmen) liefert mindestens eine der reparierten Dateien (z. B. eine US-Datei über ihr `title:`-Metadatum). Das ausgeführte Kommando steht im Ergebnisbericht.
- **T34.05 (Embeddings):** `qmd status` zeigt danach keine offenen Pending-Vektoren für die 8 Dateien — falls durch die Frontmatter-Änderung neue Chunks entstehen, wurde der Embed-Nachlauf ausgeführt und dokumentiert (kleiner Lauf, nur 8 Dokumente).
- **T34.06 (Regression):** `bash definitions/verify.sh /content/prepareTraining` endet mit Exit 0 (QMD-Abschnitt grün). Keine Suite-Verschlechterung ist zu erwarten (reine Doku-Änderung); Rot im Verify → Rücklauf an den `coder`.

# Betroffene Dateien

- Zu reparieren (nur Frontmatter): die 8 oben gelisteten Dateien unter `wissen/features/` bzw. `wissen/projekt/user-stories/`.
- Workflow erlaubt: diese Aufgaben-Datei + `wissen/aufgaben/index.md` (bereits eingetragen) und die üblichen Appends (`wissen/entscheidungen/log.md`, `wissen/features.md`, `wissen/log.md`) durch PM/`documenter` nach grünem Tester.
- Verboten: Body-Änderungen in den 8 Dateien, `setup.sh --wissen` (würde das Gerüst über die echte Datenbank kopieren), Änderungen an fremden parallelen Dateien (z. B. `wissen/projekt/konzept.md`, `phasen.md`, `technische-spec.md`, falls diese bei Ausführung noch dirty sind).

# Vorgehen für die neue Session (Rollenfolge)

1. **Annahme (PM der neuen Session):** Session-Start nach AGENTS.md (`wissen/index.md` u. a. lesen). Kennung A34 ist bereits vergeben (Titel + Dateiname dieser Datei) — nicht neu vergeben. `task_status`/`phase`/`aktuell` nur PM/`documenter`.
2. **Planung (planner):** Granularer TDD-Plan nach dem Muster von A33 — Red zuerst: YAML-Parse-Skript (T34.02) zeigt die 8 Dateien rot, `qmd status` zeigt `Metadata: 8 need extraction`.
3. **Freigabe-Gate:** Diese Datei enthält **kein** `freigabe: true` — die Aufgabe gilt als nicht freigegeben (fail-closed). Umsetzung erst, wenn die Projektleitung die Freigabe in der App gesetzt hat. Kein Subagent setzt `freigabe` selbst.
4. **Coder:** Pro betroffener Datei nur die `title:`- bzw. `description:`-Zeile in Single Quotes setzen (Wert vollständig quoten; enthaltene `'` verdoppeln). Danach YAML-Parse über alle `wissen/`-Dateien erneut laufen lassen. Falls dabei weitere unquotierte `: `-Werte in anderen Feldern derselben 8 Dateien auffallen, ebenfalls nur diese Zeilen quoten; zwingt ein Befund zu Body-Änderungen oder weiteren Dateien → Stopp, Rückmeldung an den PM.
5. **QMD:** `python3 tools/qmd_wissen.py update`; danach Status prüfen (T34.03/T34.05) und ggf. Embed-Nachlauf (`aktualisieren` nur, wenn nötig — auf CPU langsam; Umfang klein halten und dokumentieren).
6. **Reviewer:** Diff-Audit (nur Frontmatter-Zeilen der 8 Dateien + erlaubte Appends; Body-Diff leer). **Tester:** `verify.sh` (T34.06) + Probe aus T34.04. **Documenter:** übliche Appends mit den echten Ergebnissen. **PM:** Commit + Push (nur Whitelist), dann der Projektleitung zur Abnahme melden.

# Hinweise / Risiken

- Deutsche Texte mit Em-Dash, `&`, `/` etc. sind in Single-Quote-YAML unkritisch; nur `'` muss verdoppelt werden.
- Die Frontmatter-Felder `type`, `tags` (Liste), `task_status` usw. sind nicht betroffen; nur die in der Befund-Tabelle genannten Zeilen quoten.
- QMD-Reranking/`frage` ist auf dieser CPU-Umgebung ein separates Thema (Reranker-Modell fehlt) und **nicht** Teil dieser Aufgabe.
