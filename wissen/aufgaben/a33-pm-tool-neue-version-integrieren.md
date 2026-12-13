---
type: Task
title: 'A33: PM-Tool neue Version integrieren (wissen/ unverändert)'
description: 'Neue Version des PM Tools aus /content/pmTool per definitions/setup.sh --force nach prepareTraining verteilen (ohne --wissen). Die bestehende Wissensdatenbank wissen/ (77 Dateien) bleibt inhaltlich unverändert — dort nur die üblichen Append-Einträge (Aufgabe, Entscheidungslog, Features, Projekt-Log). Projektspezifisches bleibt erhalten: Modellwahl (prepareTraining), Agent experimenter, tools/bootstrap.sh, Trainings-Zeilen in .gitignore, komplette Trainings-Codebasis.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: P0–P5 PASS (Reviewer + Tester grün), Commit/Push P6 — zur Abnahme durch die Projektleitung vorgelegt"
freigabe: true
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

Granularer TDD-Plan: Die Testfälle `T33.xx` sind **vor** jeder Änderung als Erwartung festgelegt (Red in P0 dokumentiert die heute fehlenden Teile), P1/P2 bringen den Stand auf Grün, P4 verifiziert unabhängig. Dieser Plan ändert weder `task_status`/`phase` noch `freigabe` (PM bzw. ausschließlich Projektleitung). Rollenfolge: `coder` (P0–P2) → `reviewer` (P3) → `tester` (P4) → `documenter` (P5) → PM (P6 Commit/Push). Start von P0 nur, wenn der PM die Freigabe `freigabe: true` der Projektleitung bestätigt hat (fail-closed; gilt eine Welle für A33, zusätzlich Wellen-Freigabe prüfen) — kein Subagent setzt `freigabe` selbst.

## P0 — Baseline / Snapshot des Ist-Zustands (coder)

- **Ziel:** Ausgangszustand beweisbar einfrieren, bevor irgendetwas überschrieben wird; Referenz für den späteren `wissen/`-Vergleich und für den Erhalt prepareTraining-eigener Dateien.
- **Schritte:**
  1. `git status --porcelain` im Projektroot notieren. Erwartung: sauber bis auf die Planänderung an dieser A33-Datei (falls der PM sie noch nicht committed hat). Weitere Dirty-Pfade → **Stopp**, Meldung an den PM (kein Setup auf ungeklärtem Stand).
  2. Hash-Snapshot der Wissensdatenbank außerhalb von `wissen/` ziehen:
     `mkdir -p /tmp/opencode && cd /content/prepareTraining && find wissen -type f -print0 | sort -z | xargs -0 sha256sum > /tmp/opencode/a33-wissen-vorher.txt`
     Anschließend Zeilenzahl notieren (Orientierung: 78 Dateien inkl. dieser A33-Datei bei Planerstellung; maßgeblich ist die jetzt erzeugte Liste, `/tmp/opencode/` wird **nicht** committed).
  3. Zusatz-Hashes für Erhalt-/Korrekturdateien nach `/tmp/opencode/a33-erhalt-vorher.txt`: `.opencode/agents/experimenter.md`, `tools/bootstrap.sh`, `.gitignore`, `opencode.jsonc`, `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md`.
  4. Baseline aus der Aufgabe als Referenz übernehmen (Stand 2026-12-13, `tester`, getrennte Läufe): `app/tests` **1611 passed / 79 skipped / 0 failed**, `tools/tests` **137 passed / 13 skipped / 0 failed**. Kein erneuter Baseline-Lauf nötig; nur als Vergleichsmaßstab für P4 festhalten.
  5. Red-Feststellung (erwartete Lücken **vor** dem Setup, Ist kurz protokollieren): `.opencode/skills/duckdb-docs/` und `.opencode/skills/okf-knowledge-base/` fehlen; `app/sessions_api.py`, `app/static/js/sessions.js`, `tools/session_abgleich.py` fehlen; `.sperren`-Block fehlt in `.gitignore`; Modellzeilen stehen noch auf `opencode-go/nemotron-3.5-lightning-free`. Ist ein Punkt entgegen der Erwartung schon vorhanden → nicht löschen, PM informieren.
- **Betroffene Dateien:** nur lesend im Repo; schreibend ausschließlich `/tmp/opencode/a33-wissen-vorher.txt` und `/tmp/opencode/a33-erhalt-vorher.txt`.
- **Testfälle:**
  - **T33.01** Snapshot existiert, ist nicht leer, jede Zeile beginnt mit einem 64-stelligen SHA-256-Hash; Zeilenzahl = Anzahl der Dateien unter `wissen/`.
  - **T33.02** Baseline-Zahlen (1611/79/0 bzw. 137/13/0) sind als Referenz in der Rückmeldung an den PM dokumentiert.
  - **T33.03** Red-Lücken aus Schritt 5 sind festgestellt (oder Abweichungen dem PM gemeldet).
  - **T33.04** Erhalt-Hashes für `experimenter.md` und `tools/bootstrap.sh` liegen in `a33-erhalt-vorher.txt`.
- **Akzeptanz/Exit:** Snapshot-Dateien vorhanden, Git-Ausgangslage dokumentiert, im Repo wurde nichts verändert. Abweichung bei T33.03 → PM entscheidet vor P1.
- **Abhängigkeiten:** Freigabe-Gate (s. o.) + PM-Beauftragung des `coder`. Vor P1.

## P1 — Setup-Lauf (coder)

- **Ziel:** Neue pmTool-Version vollständig verteilen — ausschließlich über `setup.sh --force`, **ohne** das Wissensgerüst anzutasten.
- **Schritte:**
  1. Genau diesen Befehl ausführen (Wortlaut im Laufprotokoll festhalten):
     `bash /content/pmTool/definitions/setup.sh /content/prepareTraining --force`
     Ausdrücklich **ohne** `--wissen`, **ohne** `--no-qmd`, **ohne** `--no-graphify`, **ohne** `--global`. Begründung: `--wissen` würde `definitions/wissen-vorlage/` über `wissen/` kopieren (Setup-Abschnitt 5) — verboten; `--no-qmd`/`--no-graphify` würden die (best-effort) Einrichtung überspringen, die die Projektleitung ausdrücklich versucht haben will. Dev-Repo-Dateien der pmTool-Wurzel (`start.sh`, `conftest.py`, `PMTool.ipynb`, `README.md`, `docs/`) werden vom Setup nicht mitkopiert und dürfen im Ziel nicht neu entstehen.
  2. **Dauer-/Fehler-Hinweise (best-effort):** Ein fester Wert ist aus dem Skript nicht ableitbar. Die Kopierabschnitte 1–4c/9/10 laufen erfahrungsgemäß in Sekunden bis wenigen Minuten; die QMD-/Graphify-Versuche (Abschnitte 11/12) sind im Skript als best-effort abgesichert (`... || echo "Warnung: ..."`) und können — falls Installer/Network zusammenspielen — deutlich länger dauern, sollten hier aber scheitern: `qmd`/`graphify`/`node`/`npm` fehlen in diesem Container im PATH (Aufgabe). Entsprechend sind `Warnung: QMD-Einrichtung unvollständig` / `Warnung: Code-Graph unvollständig` erwartbar und **kein Abbruchgrund**; der Lauf muss trotzdem mit `✓ Fertig.` und Exit 0 enden. Lauf mit großzügigem Timeout und Zeitstempeln (Start/Ende) fahren, Ausgabe vollständig sichern. Hängt der Lauf auffällig lange oder bricht er mit echtem Fehler ab (z. B. Kopierfehler, Exit ≠ 0) → **nicht** blind mit anderen Flags wiederholen, sondern Stand + Ausgabe an den PM melden.
  3. Nach dem Lauf: Exit-Code und Warnungen protokollieren; Stichprobe, ob die Zielpfade (Betroffene Dateien) existieren; `git status -- wissen/` prüfen — muss leer sein (bis auf die bekannte A33-Planänderung). Jede weitere `wissen/`-Änderung → Stopp, PM (kein automatisches Zurücksetzen ohne PM-Anweisung).
- **Betroffene Dateien:** `AGENTS.md`, `opencode.jsonc`, `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md`, `.opencode/skills/{graphify,qmd-wissenssuche,duckdb-docs,okf-knowledge-base}/`, `tools/*` (inkl. neu `tools/session_abgleich.py` und `tools/tests/`), `app/*` (inkl. neu `app/sessions_api.py`, `app/static/js/sessions.js`, `app/tests/`), `definitions/verify.sh`, `definitions/wissen-vorlage/` (nur Vorlage — **nicht** nach `wissen/` kopieren), `.gitignore` (setup-seitig nur Anhänge: `config.json`-Zeile falls fehlend + Session-Ignore-Block; Trainings-Zeilen bleiben).
- **Testfälle:**
  - **T33.05** Ausgeführter Befehl entspricht exakt dem Befehl aus Schritt 1 (kein `--wissen`, kein `--no-qmd`/`--no-graphify`, kein `--global`) — Nachweis aus dem Laufprotokoll.
  - **T33.06** Setup endet mit Exit 0; allenfalls best-effort-Warnungen zu QMD/Graphify (und ggf. pytest-Installation, Abschnitt 9).
  - **T33.07** Alle oben gelisteten Zielpfade existieren im Projekt (inkl. neuer Dateien `session_abgleich.py`, `sessions_api.py`, `static/js/sessions.js`, Skills `duckdb-docs`/`okf-knowledge-base`).
  - **T33.08** `git status -- wissen/` zeigt keine Änderung außer der A33-Planfassung; kein `wissen/`-Inhalt wurde durch den Lauf verändert/gelöscht.
  - **T33.09** Keine pmTool-Dev-Repo-Datei (`start.sh`, `conftest.py`, `PMTool.ipynb`, `README.md`, `docs/`) wurde durch diesen Lauf im Ziel neu erzeugt (Abgleich gegen `git status` von vor dem Lauf).
- **Akzeptanz/Exit:** Exit 0, T33.05–T33.09 erfüllt, `wissen/` unberührt. Sonst Rückmeldung an den PM vor P2 (ein Setup-Wiederlauf ist kopiertechnisch idempotent, überschreibt aber die P2-Modellkorrekturen wieder — dann P2 danach wiederholen).
- **Abhängigkeiten:** P0 abgeschlossen. Vor P2.

## P2 — Manuelle Korrekturen (coder)

- **Ziel:** prepareTraining-Eigenes nach dem `--force`-Lauf gezielt wiederherstellen — nur die festgelegten Zeilen, sonst bleibt der pmTool-Stand unverändert.
- **Schritte:**
  1. **Modelle zurücksetzen:** In `opencode.jsonc` nur die Zeile `"model": "opencode-go/nemotron-3.5-lightning-free"` herstellen (pmTool setzt `opencode/subq-savant-1.4-free`). Analog in den Frontmatters von `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md` nur die Zeile `model: opencode-go/nemotron-3.5-lightning-free` setzen. Keine weiteren Zeilen dieser Dateien ändern (Kommentarzeilen in `opencode.jsonc` bleiben pmTool-Text; Abweichung ggf. als Hinweis an den Reviewer melden, s. Risiken).
  2. **`.gitignore` ergänzen:** Am Dateiende genau einmal anhängen:
     `# Aufgaben-Sperren (A47)` gefolgt von `wissen/aufgaben/.sperren/`
     Vorher prüfen, dass der Block nicht schon existiert. Alle bisherigen Zeilen (Trainings-Zeilen, `config.json`, Session-Muster, QMD/Graphify) bleiben erhalten; kommt vom Setup ein zusätzlicher Session-Block dazu, ist das ein Review-Befund (hier nicht erwartet, da die drei Musterzeilen schon vorhanden sind) — nicht eigenmächtig umbauen, sondern melden.
  3. **Erhalt verifizieren:** SHA-256 von `.opencode/agents/experimenter.md` und `tools/bootstrap.sh` gegen `a33-erhalt-vorher.txt` (P0) vergleichen — muss identisch sein (das Setup löscht keine Dateien, es kopiert nur; trotzdem beweisen statt annehmen). `experimenter.md` trägt weiterhin sein eigenes Frontmatter inkl. `opencode-go/nemotron-3.5-lightning-free`.
  4. Keine weiteren manuellen Edits an verteilten Dateien.
- **Betroffene Dateien:** `opencode.jsonc`, `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md`, `.gitignore`; nur lesend: `.opencode/agents/experimenter.md`, `tools/bootstrap.sh`.
- **Testfälle:**
  - **T33.10** Alle sechs Modellstellen (1× `opencode.jsonc`, 5× Agenten-Frontmatter) stehen auf `opencode-go/nemotron-3.5-lightning-free`; in keiner dieser sechs **Modellzeilen** steht mehr `subq-savant` (Prüfung zeilenbezogen, nicht dateiweit — ein Kommentar kann den alten Namen noch nennen).
  - **T33.11** `git diff -- .gitignore` zeigt ausschließlich Ergänzungen (`.sperren`-Block, ggf. setup-seitige Anhänge) und keine gelöschte/geänderte Bestandszeile.
  - **T33.12** Hash von `.opencode/agents/experimenter.md` ist unverändert gegenüber P0.
  - **T33.13** Hash von `tools/bootstrap.sh` ist unverändert gegenüber P0.
  - **T33.14** `git diff` an den sechs Modelldateien zeigt außer der Modellzeile keine coder-seitige Zusatzänderung.
- **Akzeptanz/Exit:** T33.10–T33.14 erfüllt. Bei Hash-Abweichung (T33.12/T33.13) → Stopp, PM; kein eigenmächtiges Wiederherstellen aus dem pmTool-Bestand (dort existieren diese Dateien nicht).
- **Abhängigkeiten:** P1 abgeschlossen. Vor P3.

## P3 — Review / Diff-Audit (reviewer)

- **Ziel:** Unabhängige Prüfung, dass der Diff exakt dem erlaubten Umfang entspricht — vor den teuren Testläufen.
- **Schritte:**
  1. `git status --porcelain`, `git diff --stat`, `git diff --name-status` sowie untracked Dateien erfassen (neue verteilte Dateien sind untracked und gehören zum erwarteten Bild).
  2. **Erlaubte Pfade (Whitelist):** `AGENTS.md`, `opencode.jsonc`, `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md`, `.opencode/skills/**`, `tools/**`, `app/**`, `definitions/verify.sh`, `definitions/wissen-vorlage/**`, `.gitignore`; dazu vor P5 nur diese A33-Datei selbst. **Verboten/auffällig:** jede sonstige Änderung unter `wissen/`, Trainings-Code (`rl_trader/`, `production_models/`, Trainingsskripte und CSVs im Root), `.opencode/agents/experimenter.md`, `tools/bootstrap.sh`, neu erzeugte pmTool-Dev-Dateien (`start.sh` u. a.), Session-Laufzeitdateien oder `config.json` im Diff.
  3. **Snapshot-Vergleich:** Nachher-Hashliste ziehen (`find wissen … > /tmp/opencode/a33-wissen-nachher.txt`, gleiches Format wie P0) und gegen `a33-wissen-vorher.txt` diffen. Abweichungen sind nur in den erlaubten `wissen/`-Dateien zulässig (diese Aufgabe + Index, Entscheidungslog, `features.md`, `log.md` — letztere drei erst ab P5) und dort nur append/ergänzend.
  4. Stichproben: `opencode.jsonc` und die 5 Agenten-Frontmatters gegen `/content/pmTool/definitions/…` diffen — erwartete Differenz ist nur die Modellzeile; `.gitignore`-Diff nur Ergänzungen; eine verteilte Datei stichprobenartig gegen die pmTool-Quelle prüfen (z. B. `app/sessions_api.py`, `tools/session_abgleich.py`).
- **Betroffene Dateien:** lesend das gesamte Repo (Diff/Status); schreibend nur `/tmp/opencode/a33-wissen-nachher.txt`.
- **Testfälle:**
  - **T33.15** `git status`/Diff enthält nur Whitelist-Pfade (P3-Liste); keine verbotene Pfadgruppe.
  - **T33.16** Hash-Vergleich `wissen/`: keine Änderung außerhalb der erlaubten Dateien; in erlaubten Dateien nur Append/Ergänzung.
  - **T33.17** Kein Trainings-Code, kein `experimenter.md`, kein `tools/bootstrap.sh` im Diff.
  - **T33.18** Stichproben gegen die pmTool-Quelle sind gleich — Ausnahme nur die sechs Modellzeilen (und der `.sperren`-Anhang in `.gitignore`).
  - **T33.19** Keine Geheimnisse/Laufzeitdateien (`config.json`, `wissen/sessions/*.json` u. ä.) im Diff.
- **Akzeptanz/Exit:** Keine kritischen Befunde → Freigabe an den Tester. Kritischer Befund → Rücklauf an den `coder` (i. d. R. P2, bei Verteilungsfehlern P1-Wiederholung mit anschließendem P2); PM entscheidet über Nachbesserung. Nach Nachbesserung kurzer Delta-Review durch den `reviewer`, bevor P4 (erneut) startet.
- **Abhängigkeiten:** P2 abgeschlossen. Vor P4.

## P4 — Tests & Smoke (tester)

- **Ziel:** Beide Suites getrennt gegen die P0-Baseline, `verify.sh` und die App inkl. Sessions-Endpunkt prüfen. Keine Änderungen am Code durch den Tester — Befunde gehen an PM/`coder`.
- **Schritte:**
  1. Getrennt laufen lassen (Arbeitsverzeichnis `/content/prepareTraining`, **niemals** gemeinsam/Wurzel-Collection wegen der bekannten A29-Conftest-Kollision):
     `python3 -m pytest app/tests -q` und danach `python3 -m pytest tools/tests -q`.
  2. Ergebnisse gegen Baseline halten: `app/tests` **1611/79/0**, `tools/tests` **137/13/0** (passed/skipped/failed). Erwartung nach der Integration: **0 failed** in beiden Suites, passed **nicht unter** Baseline (neue pmTool-Tests, z. B. Sessions, erhöhen die Zahl), Skip-Abweichungen nur als erklärbare Selbst-Skips (`test_start_skript` ohne `start.sh`, `test_verteilung` ohne `definitions/setup.sh` im Zielprojekt). Jede Abweichung im Rückmeldebericht ausweisen.
  3. `bash definitions/verify.sh /content/prepareTraining` — erwarteter Exit 0, keine `bad`-Befunde (`✗`); QMD-/Graphify-Hinweise (`!`) sind zulässig. Hinweis zur Dauer: `verify.sh` fährt intern beide Suites noch einmal — die Gesamtdauer von Schritt 1+3 entsprechend einplanen.
  4. **App-Smoke:** Server kurz starten (freier Port, z. B. `5055` falls frei): `BUNDLE_ROOT=/content/prepareTraining/wissen PORT=5055 python3 app/server.py`, auf die Startmeldung warten. Dann nur lesend prüfen: UI-Auslieferung `GET http://127.0.0.1:5055/` → HTTP 200; Sessions-Endpunkt `GET http://127.0.0.1:5055/api/sessions` → HTTP 200 mit JSON-Liste. **Kein** `POST /api/session/loeschen-markieren` im Smoke (würde Registry/Log schreiben). Server danach sauber beenden (SIGTERM/Ctrl-C), Port wieder frei prüfen.
  5. Nach dem Smoke `git status --porcelain` prüfen: keine Session-Laufzeitdateien im (nicht-ignorierten) Diff; falls der Smoke eine getrackte `wissen/`-Datei verändert hat → als Befund an den PM, nicht stillschweigend mitcommitten.
- **Betroffene Dateien:** keine Schreibzugriffe im Repo (Tester meldet nur); Laufzeitreste bleiben gitignored.
- **Testfälle:**
  - **T33.20** `app/tests`: 0 failed, passed ≥ 1611.
  - **T33.21** `tools/tests`: 0 failed, passed ≥ 137.
  - **T33.22** Baseline-Vergleich dokumentiert (passed/skipped/failed beider Suites, Delta begründet — neue pmTool-Tests, Selbst-Skips).
  - **T33.23** `verify.sh` Exit 0, kein `bad`-Befund; Warnungen nur QMD/Graphify betreffend.
  - **T33.24** App-Smoke UI: `GET /` → 200.
  - **T33.25** App-Smoke Sessions: `GET /api/sessions` → 200, JSON-Liste (leer oder mit Einträgen).
  - **T33.26** Server sauber beendet; `git status` nach dem Smoke ohne neue nicht-ignorierte Laufzeitdateien.
- **Akzeptanz/Exit:** T33.20–T33.26 erfüllt = „grüner Tester". Bei Rot: Rücklauf PM → `coder` (korrigiert in P1/P2), `reviewer` prüft das Delta (P3), `tester` wiederholt mindestens die betroffene Suite (bei `verify.sh`/Smoke-Befund diese Schritte ebenfalls). Kein Commit vor grünem Tester (s. P6).
- **Abhängigkeiten:** P3 ohne kritische Befunde. Vor P5.

## P5 — Dokumentation (documenter)

- **Ziel:** Die Integration ausschließlich als Append-Einträge in den erlaubten `wissen/`-Dateien festhalten — erst nach grünem Tester, mit den echten P4-Zahlen.
- **Schritte:**
  1. `wissen/entscheidungen/log.md`: Eintrag `## YYYY-MM-DD: PM-Tool neue Version integriert (A33)` mit Entscheidung (Verteilung per `setup.sh --force` **ohne** `--wissen`; Modelle bleiben prepareTraining; `.sperren`-Block ergänzt) und Begründung (neuer pmTool-Stand inkl. Sessions-API/-Abgleich, Skills `duckdb-docs`/`okf-knowledge-base`; `wissen/`-Bestand unverändert).
  2. `wissen/features.md`: Eintrag zur ausgelieferten PM-Tool-Version (u. a. Session-Laufzeit mit Claim/Abgleich, Sessions-API, neue Tests/Skills) mit Verweis auf A33.
  3. `wissen/log.md`: Projekteintrag mit Ablauf und den tatsächlichen Ergebnissen aus P4 (beide Suites, `verify.sh`, Smoke) sowie den QMD-/Graphify-Hinweisen (best-effort, CLIs fehlen aktuell).
  4. `wissen/aufgaben/index.md`: A33-Indexeintrag prüfen; fehlt er, ergänzend einfügen (keine Umstrukturierung des Index). Statusfortschreibung in dieser A33-Datei nur durch PM/`documenter` nach PM-Weisung (Rollenregel) — nicht durch `coder`/`tester`. Falls der QMD-Index verfügbar ist, nach den `wissen/`-Änderungen aktualisieren (`python3 tools/qmd_wissen.py aktualisieren`); ohne QMD-CLI ist das kein Blocker (rg-Fallback, Hinweis im log-Eintrag genügt).
  5. Abschlussprüfung: Nachher-Hashliste erneut ziehen und gegen P0/P3 diffen; `git diff -- wissen/` muss genau die erlaubten Dateien und dort nur Anhänge zeigen.
- **Betroffene Dateien:** `wissen/entscheidungen/log.md`, `wissen/features.md`, `wissen/log.md`, `wissen/aufgaben/index.md` (nur falls Eintrag fehlt), ggf. diese A33-Datei (nur PM/`documenter`, Status/Phase nach PM-Weisung). Sonst keine `wissen/`-Datei.
- **Testfälle:**
  - **T33.27** Entscheidungslog-Eintrag vorhanden, Format `## YYYY-MM-DD: Titel` mit Entscheidung + Begründung.
  - **T33.28** `features.md`- und `log.md`-Einträge vorhanden und nennen die echten P4-Ergebnisse (keine Prognosewerte).
  - **T33.29** `git diff -- wissen/` und Hash-Vergleich: Änderungen nur in den erlaubten Dateien, nur append/ergänzend, übrige `wissen/`-Dateien hash-identisch zu P0.
- **Akzeptanz/Exit:** T33.27–T33.29 erfüllt; keine weitere `wissen/`-Änderung. (Die Doku-Append-Einträge sind Textänderungen nach grünem Tester; ob der PM zusätzlich einen kurzen Re-Smoke wünscht, entscheidet er — s. Risiken.)
- **Abhängigkeiten:** P4 grün. Vor P6.

## P6 — PM-Commit / Push (PM)

- **Ziel:** Den getesteten Stand sofort sichern (Regel: Sicherungs-Push nach grünen Tests), damit kein Container-/Sitzungs-Reset einen funktionierenden Stand kostet.
- **Schritte:**
  1. PM prüft final `git status`/`git diff --stat` und stellt explizit zusammen, was in den Commit kommt: verteilte Pfade aus P1 (inkl. untracked Neudateien wie `app/sessions_api.py`, `tools/session_abgleich.py`), die Korrekturen aus P2 und die Doku-Appends aus P5. **Nicht** committen: `/tmp/opencode/a33-*.txt`, Session-Laufzeitdateien, `config.json`, `__pycache__`/Caches. Gestagtes Diff vor dem Commit auf die Whitelist aus P3 prüfen.
  2. Committen (Vorschlag: `A33: PM-Tool neue Version integrieren (wissen/ unverändert)`) und nach GitHub pushen.
  3. Nach dem Push `git status` auf sauber prüfen (ignorierte Laufzeitdateien ausgenommen) und der Projektleitung den Abschluss zur Abnahme melden.
- **Betroffene Dateien:** das gesamte erlaubte Diff aus P1+P2+P5 (keine neuen Änderungen in diesem Schritt).
- **Testfälle:**
  - **T33.30** Gestagtes Diff enthält nur erlaubte Pfade (Whitelist P3 + erlaubte `wissen/`-Appends aus P5).
  - **T33.31** Push erfolgreich; `git status` danach sauber (bis auf Ignoriertes).
  - **T33.32** Keine Snapshot-/Laufzeitdateien (`/tmp/opencode/a33-*.txt`, `wissen/sessions/*.json` u. ä.) im Commit enthalten.
- **Akzeptanz/Exit:** Commit gepusht, Arbeitsbaum sauber, Aufgabe für die Abnahme durch die Projektleitung bereit. Vorher kein Commit durch Subagenten (`coder`/`tester`/`documenter` committen nicht).
- **Abhängigkeiten:** P5 abgeschlossen **und** P4 grün (Tester). Letzte Stufe.

## Globale Rücklauf- und Abbruchregeln (alle Pakete)

- Zeigt sich eine `wissen/`-Änderung außerhalb der erlaubten Dateien → sofort stoppen, Befund an den PM; **kein** automatisches `git checkout`/Reset und kein Aufräumen ohne PM-Anweisung (nichts löschen/überschreiben ohne Bestätigung).
- Jeder Setup-Wiederlauf (P1) setzt die Modellkorrekturen (P2) zurück — Reihenfolge P1 → P2 ist nach jedem Wiederlauf zu wiederholen.
- Kein Commit vor grünem Tester (P4); kritische Review-Befunde (P3) werden vor P4 an den `coder` zurückgegeben, Testfehler (P4) ebenso — PM entscheidet über Nachbesserung, Neuplanung oder Verwerfen.
- `freigabe` setzt ausschließlich die Projektleitung; fehlt sie oder ist sie nicht exakt `true`, wird kein Paket beauftragt (fail-closed).

## Offene Risiken / Entscheidungen für den PM

1. **QMD/Graphify best-effort:** Die CLIs fehlen aktuell (kein `qmd`/`graphify`/`node`/`npm` im PATH). Der Setup-Lauf darf sie versuchen (kein `--no-*`); Ausfälle sind Warnungen und dürfen weder Lauf noch `verify.sh` rot machen. PM-Entscheidung vorab: Warnungen als akzeptiert festhalten — oder soll A33 zusätzlich die CLI-Installation nachholen (wäre Scope-Zuwachs)?
2. **Kommentar in `opencode.jsonc`:** Nach P2 nennt der pmTool-Kommentar weiterhin `subq-savant` (und behauptet „DeepSeek V4.1 Flash Free"), während die Modellzeile korrekt auf `nemotron-3.5-lightning-free` steht; auch der alte prepareTraining-Kommentar war inkonsistent zu seiner Modellzeile. Plan sieht nur die Modellzeile als Korrektur vor — PM entscheidet, ob der Kommentar kosmetisch mitkorrigiert wird oder der pmTool-Text bleibt.
3. **`.gitignore`-Session-Block:** Die drei Session-Muster stehen bereits im Ziel (unter A45-Kommentar); das Setup ergänzt nur fehlende Muster zeilenweise. Erwartet wird daher **kein** neuer Session-Block und kein Trainings-Zeilenverlust — der Reviewer (P3/T33.11, T33.18) muss einen etwaigen Duplikat-Block als Befund melden; die Behebung entscheidet der PM.
4. **Snapshot-Zeitpunkt:** Die Hash-Basis ist der Stand beim Coder-Start in P0. Ob der PM die Planfassung vorher committed/gepusht hat, sollte er festlegen und im P0-Protokoll als Ausgangslage benennen (unerklärte Dirty-Pfade = Stopp).
5. **App-Smoke kann Laufzeitdateien schreiben:** Der Server startet einen periodischen Session-Abgleich (Daemon-Thread, best-effort) und die Sessions-API ist lesend; ein kurzer GET-Smoke sollte nichts schreiben, aber P4 prüft `git status` danach explizit. Verändert der Smoke eine getrackte `wissen/`-Datei, entscheidet der PM, ob das als Laufzeit akzeptiert oder als Befund behandelt wird — niemals stillschweigend mitcommitten.
6. **Laufzeit der Tests:** P4 fährt beide Suites zweimal (getrennt + indirekt über `verify.sh`) — großzügig timen. Sinkende Skip-Zahlen sind nicht per se Fehler (neue Tests), steigende nur mit Begründung (Selbst-Skips `test_start_skript`/`test_verteilung`) akzeptieren.
7. **Doku nach Tests:** P5 ändert nur Text in `wissen/` nach grünem Tester. Ob der PM danach einen kurzen App-Re-Smoke verlangt, ist seine Entscheidung (Voreinstellung des Plans: nicht nötig, da keine Codeänderung; Hash-/Diff-Prüfung in T33.29 genügt).

## PM-Entscheidungen zu den offenen Risiken (2026-12-13)

1. **QMD/Graphify:** Warnungen akzeptieren. Kein Scope-Zuwachs (keine Node/npm-/uv-Nachinstallation); Nachrüstung nur auf Anweisung der Projektleitung.
2. **`opencode.jsonc`-Kommentar:** In P2 mitkorrigieren — der Kommentar benennt das tatsächliche Modell (`opencode-go/nemotron-3.5-lightning-free`), damit er nicht falsch bleibt.
3. **`.gitignore`-Duplikat:** Meldet der Reviewer einen doppelten Session-Block, darf der `coder` das Duplikat entfernen (Muster bleiben erhalten); Trainings-Zeilen bleiben in jedem Fall.
4. **Snapshot-Zeitpunkt:** Diese Planfassung wird vom PM vor Coder-Start committet/gepusht. Der P0-Snapshot vergleicht gegen genau diesen Stand; unerklärte Dirty-Pfade = Stopp.
5. **Session-Laufzeit nach Smoke:** Laufzeitdateien bleiben uncommitted. Taucht eine getrackte Änderung (z. B. `wissen/sessions/log.md`) auf, wird sie NICHT mitcommittet — PM entscheidet im Review (P3).
6. **Kein Re-Smoke nach Doku:** Nach P5 genügt die Diff-/Hash-Prüfung (T33.29); keine Codeänderung, daher kein erneuter App-Smoke.

### Nachtrag 2026-12-13: Freigabe + Modellstand der App

- Die Projektleitung hat A33 in der App freigegeben (`freigabe: true` in dieser Datei, von der App gesetzt) und gleichzeitig per App die Modellaufteilung geändert. Dieser App-Stand ist ab jetzt das **Erhalt-Ziel** für P2 (ersetzt die ältere „nemotron überall“-Annahme oben):
  - `opencode.jsonc` (Hauptagent/PM): `opencode-go/muse-ember-1.1-free`
  - `planner`, `documenter`: `opencode-go/muse-ember-1.1-free`
  - `coder`: `opencode/nemotron-3.5-lightning-free`
  - `reviewer`, `tester`, `experimenter`: `opencode/deepseek-v4.1-flash-free`
- Der PM committet diesen App-Stand vor Coder-Start als Basis (Commit-Refs im Ergebnis). P2 stellt die Modellzeilen (+ `opencode.jsonc`-Kommentar) exakt aus diesem committed Stand wieder her (`git show HEAD:<datei>` als Quelle der Zeilen), nicht aus pmTool.

### Nachtrag 2026-12-13: Reviewer-Befund (Fremdschreiber) + PM-Entscheid

- `reviewer` P3: **T33.15 FAIL (eng)** — einzige Nicht-Whitelist-Position ist die ungetrackte `opencode.jsonc.bak` (03:13:22, Inhalt = `HEAD`); zudem hat ein unbekannter Schreiber (laufender App-Server PID 11896 bzw. Parallel-Session; kein Schreibpfad im Repo-Code) 03:13:25 den `opencode.jsonc`-Kommentar umformuliert („Modellzuordnung … wurde in P2 wiederhergestellt“, EOF-Newline entfernt). T33.16–T33.19 **PASS** (Vollvergleich bytegleich zur pmTool-Quelle bis auf die 6 Modellzeilen; `wissen/` nur PM-Statusfelder abweichend).
- **PM-Entscheid:** Nach grünem Tester (P4) kleiner `coder`-Cleanup: `opencode.jsonc.bak` löschen, `opencode.jsonc` wortgenau auf HEAD `df4441e` zurückführen; danach kurzer Delta-`reviewer`-Check (T33.15 + Modellzeilen + `git status -uall`). P6-Commit nur mit expliziten Pfaden (nie `git add -A`) und unmittelbarer Vorher-Prüfung (Whitelist, `wissen/`-Hashvergleich, Erhalt-Hashes, Modellzeilen). Die Projektleitung wird gebeten, bis zum Commit keine Modell-/Status-Speicherungen in der App bzw. Parallel-Session vorzunehmen.
