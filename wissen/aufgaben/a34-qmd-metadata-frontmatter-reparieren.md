---
type: Task
title: 'A34: QMD-Metadata-Frontmatter reparieren (8 Dateien mit ungültigem YAML)'
description: '8 Dateien unter wissen/ haben unquotierte title-/description-Werte mit ": " im Frontmatter; QMD kann ihre Metadaten nicht extrahieren und schließt sie von der gefilterten Suche aus. Nur diese Frontmatter-Zeilen quoten (Single Quotes), Body byte-identisch lassen; danach meldet QMD 0 Metadata-Fehler.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: mittel
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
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

# Plan (planner, 2026-12-13 — nur Vorbereitung, keine Umsetzung)

Gate beim Planen geprüft: `freigabe` fehlt in dieser Datei (fail-closed, nicht freigegeben), für A34 gilt keine Welle. Umsetzung erst nach exakt `freigabe: true` durch die Projektleitung in der App; kein Subagent setzt `freigabe`.

Sichtbefund (lesend): f23 betrifft `description:` (Z. 4, `title:` Z. 3 sauber), die 7 US-Dateien jeweils `title:` (Z. 3). Maßgeblich ist Feld + Wert, nicht die Zeilennummer der Befund-Tabelle. In allen 8 Zielwerten gesichtet kein `'`; der coder zählt vor jedem Edit nach und verdoppelt `'` zu `''`. Übrige Frontmatter-Felder der 8 sichtig sauber; ein zweiter Fehler dahinter ist erst nach dem ersten Fix im Green-Parse sichtbar (dann nur diese Zeile derselben Datei quoten + PM-Meldung; Body/weitere Datei → Stopp).

Red (P1, vor Änderung, kein neues Dauer-Skriptfile): `python3`-Heredoc mit `yaml.safe_load` über jeden `---`-Block aller `wissen/**/*.md`, Ausgabe `ERR <pfad>: <msg>` je Fehler + `SUMMARY total=… ok=… no_frontmatter=… errors=…`, Exit 1 bei Fehlern. Soll vorher: Exit 1, `errors=8`, exakt die 8 Befund-Dateien; Soll nachher: Exit 0, `errors=0`. Abweichung (≠8 Dateien, fehlendes `yaml`-Modul, eine Zieldatei bereits dirty) → Stopp an den PM vor jedem Edit. Coder dokumentiert Kommando, Exit-Code und Ausgabe wörtlich im Rückbericht.

Pakete (sequenziell, alle berühren dieselben Dateien → nicht parallel):

- **P1 Gate + Red-Baseline (coder, lesend):** Freigabe/Welle prüfen, `git status --porcelain`-Baseline festhalten, Red-Skript (Soll: 8 rot) + `qmd status`/SQLite-Zählung als Vorher-Wert. Testfälle T34.02/T34.03 vorher.
- **P2 Reparatur (coder):** Pro Datei genau eine Zeile single-quoten (`title: '<Wert>'` bzw. f23 `description:`), Wert bytegenau, kein `setup.sh --wissen`, keine neue Datei/Abhängigkeit, Body byte-identisch. Danach Red-Skript erneut (Soll: Exit 0, `errors=0`) und `git diff --numstat` je Datei `1 1`. T34.01/T34.02 nachher.
- **P3 QMD (coder):** `python3 tools/qmd_wissen.py update` (kein Pull/Download), danach `qmd status` ohne `Metadata: N need extraction` und SQLite-Zählung `document_metadata` mit `extraction_error` = 0 (read-only). Bleibt ein Fehler → Stopp an PM. T34.03.
- **P4 Embed nur falls nötig (coder, konditional):** Pending aus `qmd status` berichten; falls >0, erst PM-Meldung, dann kleiner Nachlauf über `tools/qmd_wissen.py aktualisieren`, erneut Status. Fordert der Lauf Download/Pull oder Umfang ≫8 Dokumente → Stopp an PM. T34.05.
- **P5 Review (reviewer):** `git diff -U0 -- <8 Dateien>` gegen P1-Baseline: nur Zielzeilen, je 1+/1−, Body-Diff leer, kein Skriptfile im Status. T34.01.
- **P6 Test (tester):** `bash definitions/verify.sh /content/prepareTraining` Exit 0 (T34.06). Probe T34.04 (Syntax lesend aus `qmd search --help`: `--filter <json>`): `qmd search "Auswertung C1" --filter '{"field":"title","operator":"eq","value":"US-10: Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/"}' -n 5 --format files` — Soll-Treffer `us-10-c1-auswertung-test-oot.md`. Bei 0 Treffern erst Discovery (`qmd collection list` / `qmd collection metadata <name>`), exakten gespeicherten `title`-Wert verwenden, beide Kommandos dokumentieren; Ersatz statt `title:` nur mit PM-Freigabe.
- **P7 Doku + Commit (documenter/PM):** Nur Appends in `entscheidungen/log.md`, `features.md`, `log.md` (echte Zahlen aus P1–P6) + Status-Sync dieser Datei/Index. Commit-Whitelist (13 Pfade): 8 reparierte Dateien + diese Aufgaben-Datei + `aufgaben/index.md` + `entscheidungen/log.md` + `features.md` + `log.md`; explizites `git add -- <13>`, `git diff --cached --stat` gegenprüfen, erst nach grünem Tester committen/pushen. Ausgeschlossen: `projekt/konzept.md`, `projekt/phasen.md`, `projekt/technische-spec.md`, untracked `rl_trader/experiments/…`, `.qmd/index.sqlite`.

Risiken: `'`-Verdopplung (kein Backslash), versteckter zweiter `: `-Fehler hinter dem ersten (Parser bricht ab), PyYAML-Grün ≠ QMD-Grün (T34.03 entscheidet), Embed-Pending/CPU (klein halten, kein Reranker/`frage` — das ist A35).

# Ergebnisse

- 2026-12-13 (coder, P1 Red-Baseline): `SUMMARY total=80 ok=68 no_frontmatter=4 errors=8`, Exit 1, `ERR` exakt die 8 Befund-Dateien. QMD vorher „Metadata: 8 need extraction“, SQLite-Zählung `extraction_error=8`. Vor jedem Edit nachgezählt: keine `'` in den 8 Zielwerten (`apos_in_value=0`), daher keine Verdopplung nötig.
- 2026-12-13 (coder, P2 Reparatur): Je Datei genau 1 Zeile single-quotiert (f23 `description:`, 7 US-Dateien `title:`). Green: `SUMMARY total=80 ok=76 no_frontmatter=4 errors=0`, Exit 0; `git diff --numstat` je Datei `1/1`. T34.01/T34.02 erfüllt.
- 2026-12-13 (coder, P3/P4 QMD + Embed): `tools/qmd_wissen.py update` → „Indexed: 2 new, 9 updated, 69 unchanged, 0 removed“, 11 unique hashes need vectors; Status danach ohne Metadata-Zeile, SQLite `extraction_error=0`. Embed-Nachlauf `aktualisieren`: „Embedded 28 chunks from 11 documents in 2m 58s“ (178 s, Exit 0). Transparenz: 11 statt 8 Dokumente, weil das Update zwangsläufig auch dirty/neue Bestandsdateien (fremde `projekt/*.md`, A34 selbst) mitindexierte; berührt wurde nur die reine `.qmd/index.sqlite` (gitignored), keine Datei-Edits. Finalstatus: Total 80, Vectors 514, keine Metadata-/Pending-Zeile, SQLite=0. T34.03/T34.05 erfüllt.
- 2026-12-13 (reviewer, P5): **PASS** — nur die Zielzeilen geändert (`git diff -U0`), Wert bis auf die äußeren Quotes bytegenau, Body-Diff leer, keine neue Datei; A34-Diff nur PM/Plan/Freigabe. T34.01 bestätigt.
- 2026-12-13 (tester, P6): `bash definitions/verify.sh /content/prepareTraining` EXIT=0, QMD-Abschnitt alle ✓ (T34.06). Primärprobe T34.04 (`title`-eq auf us-10): EXIT=0 mit 0 Treffern — der verwendete Wert wurde gegen die Datei geprüft, kein Tippfehler. Discovery `qmd collection metadata wissen` → „No metadata found. Add qmd.metadata frontmatter and run 'qmd update'“. PM ergänzte lesend: sammlungsweit 0 nicht-leere `metadata_json`, `document_metadata_values=0`, `documents.title` von us-10 = „Story“ — QMD filtert nur `qmd.metadata`-Keys, Top-Level-`title:` ist kein Filterkey.
- 2026-12-13 (tester, Nachtrag zu P6): `exists:false`-Probe und or-Probe (`title`-eq ODER `exists:false`) je EXIT=0; `us-10-c1-auswertung-test-oot.md` dabei als 2. von 5 Treffern (#1a7415, 0.78) — die reparierte Datei ist also nicht mehr von `--filter`-Suchen ausgeschlossen. Revidiertes Verdikt (ehrlich): **PASS im Kernzweck** (`extraction_error=0`, Datei zugelassen) **mit Einschränkung** — das positive `title`-eq-Beispiel aus T34.04 ist nicht erfüllt und ohne `qmd.metadata`-Scope nicht erfüllbar; die Auslegung wurde von der Projektleitung bestätigt (s. [Entscheidungslog](../entscheidungen/log.md), Eintrag 2026-12-13 zu A34). Kein `qmd.metadata`-Block angelegt, keine Scope-Erweiterung.
- 2026-12-13 (documenter, P7): Doku-Appends in `wissen/entscheidungen/log.md`, `wissen/features.md` und `wissen/log.md` mit obigen echten Zahlen; diese Datei auf `task_status: zur Abnahme` / `phase: 7 Abschluss` gesetzt (übrige Frontmatter-Felder, inkl. `aktuell`, unverändert — setzt der PM danach selbst), Index-Zeile auf **zur Abnahme**. Offen: Commit/Push durch PM (kein Hash erfunden) + Abnahme durch die Projektleitung.
- 2026-12-13 (PM, P7 Commit + Abnahme): Commit `2fd385b` (13 Whitelist-Dateien) gepusht, danach `qmd status` final 0 Metadata-Fehler / 0 Pending (Vectors 521, SQLite `extraction_error=0`). Abnahme durch die Projektleitung am 2026-12-13; PM stellt diese Datei auf `abgeschlossen` / Phase 8, `aktuell` geleert.
