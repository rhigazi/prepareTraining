---
type: Task
title: 'A35: QMD-frage ohne Reranking nutzbar machen (--no-rerank im Wrapper, CPU-Umgebung)'
description: 'Der Wrapper tools/qmd_wissen.py reicht kein --no-rerank durch; auf dieser CPU-Umgebung (1 Kern, Reranker-Modell nicht geladen) hängt frage daher im Reranking. --no-rerank-Flag (Durchreichen an qmd query) plus Auto-Fallback mit Warnung ergänzen, in pmTool/definitions als Quelle implementieren, testen und nach prepareTraining verteilen. Kein qmd pull, keine Modell-Downloads.'
task_status: offen
phase: 2 Planung
priority: mittel
assigned_to: coder
owner: ai
aktuell: "PM: Aufgabe angelegt und zur Delegation an eine neue Session bereit; Umsetzung erst nach Planung (planner) + Freigabe der Projektleitung (App)"
---

# Ziel

`python3 tools/qmd_wissen.py frage "<query>"` soll auf dieser CPU-Umgebung (1 Kern, QMD-Reranker-Modell nicht im Cache) **nicht mehr hängen**, sondern brauchbare Treffer liefern:

1. explizit per neuem Flag `--no-rerank`, und
2. automatisch als Fallback mit Warnung, wenn das Reranker-Modell fehlt (ohne Download, ohne LLM).

Die Hybrid-Suche (BM25 + Vektor, RRF-Ranking) bleibt erhalten; es wird nur das LLM-Reranking übersprungen. `suche` (BM25, Standard) ist unverändert und bleibt der schnelle Primärweg.

# Kontext & Befund (PM, 2026-12-13)

- Gemessener Ist-Zustand in `prepareTraining`: `suche` antwortet sofort und korrekt. `frage` (Wrapper → `qmd query`, Hybrid mit Reranking) embedet die Query in ~28–39 s (CPU) und hängt danach im Schritt `Reranking 20 chunks…` — nach 180 s ohne Ergebnis abgebrochen.
- `qmd doctor` sagt warum: `model cache: missing 1/3: reranking: hf:ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF/… Next: run qmd pull`. Das Reranker-Modell wurde nie geladen.
- Direktaufruf mit Fallback funktioniert bereits und wurde verifiziert: `qmd query "<intent/lex/vec-Query>" --no-rerank` liefert den korrekten Top-Treffer (A33-Datei, Score 100 %) in ~39 s — die Dauer ist allein das Query-Embedding auf 1 CPU-Kern.
- Der Wrapper kennt das Flag nicht: `frage … --no-rerank` endet mit `error: unrecognized arguments: --no-rerank`. Einstiegspunkte in der Quelle `pmTool/definitions/tools/qmd_wissen.py`: `_suche_optionen(parser)` (gemeinsame Optionen für `suche`/`frage`, ca. Z. 424 ff.), `_suche_argumente(args, modus)` (ca. Z. 437 ff., baut die Argumentliste für `search`/`query`/`vsearch`), `_dispatch` für `frage`/`suche` (ca. Z. 468 ff.). `suche --modus query` hat dasselbe Rerank-Verhalten und muss mit abgedeckt werden, soweit die qmd-CLI das Flag im jeweiligen Modus akzeptiert (vor Umsetzung per `qmd query --help`/`qmd search --help` prüfen, nicht raten).
- **Bewusste Nicht-Lösung:** `qmd pull` (Modelle laden) ist **nicht** Teil dieser Aufgabe. Auf 1 CPU-Kern bliebe Reranking selbst mit geladenem Modell minutenlang; der Download (Größenordnung 0,6B-Modell plus ggf. weitere Modelle) ist hier kein Nutzen. Pull bleibt eine optionale Entscheidung der Projektleitung für künftige stärkere Hardware.

# Akzeptanzkriterien

- **T35.01 (Flag):** `frage` und `suche --modus query` akzeptieren `--no-rerank`; das Flag wird an den `qmd query`-Aufruf durchgereicht (nur wenn gesetzt, nur für Modi, die es unterstützen). Nachweis per Unit-Test (gemockter `_run`/Argumenterfassung im Stil von `definitions/tools/tests/test_qmd_wissen.py`) — die Tests dürfen weder echte LLMs noch Downloadslösungen brauchen.
- **T35.02 (Auto-Fallback):** Fehlt das Reranker-Modell im QMD-Cache, ergänzt der Wrapper bei `frage`/`suche --modus query` automatisch `--no-rerank` und gibt eine kurze Warnung (stderr) aus, statt zu hängen. Nachweis per Unit-Test mit gemockter Erkennung (Mechanismus — z. B. Cache-Dateiexistenz oder `qmd doctor`-Auswertung — plant der `planner`; er muss ohne echte `doctor`-/LLM-Aufrufe testbar sein). Ist das Modell vorhanden, bleibt das Kommando unverändert.
- **T35.03 (Regression):** Die bestehenden Tests (`definitions/tools/tests/test_qmd_wissen.py` und die davon berührten App-Tests in pmTool) bleiben grün; `suche` (BM25), `update`, `embed`, `status`, `hole`, `mehr` verhalten sich unverändert.
- **T35.04 (Funktionsprobe):** Nach der Verteilung läuft in `prepareTraining`: `python3 tools/qmd_wissen.py frage "<intent/lex/vec-Probe zum Freigabe-Gate>" --no-rerank` mit Exit 0 und Treffern (A33-Datei unter den Top-Treffern). Zusätzlich die Probe **ohne** Flag (Auto-Fallback, Modell fehlt in diesem Container): Abschluss mit Exit 0 + Warnung, jeweils mit Timeout-Guard dokumentiert (Richtwert < 180 s; die ~40 s entfallen auf das Query-Embedding).
- **T35.05 (Verteilungsgleichheit):** `prepareTraining/tools/qmd_wissen.py` ist nach der Verteilung byte-identisch (SHA-256) zu `pmTool/definitions/tools/qmd_wissen.py`. Ebenso die mitverteilten Doku-Dateien (s. u.).
- **T35.06 (Verify):** `bash definitions/verify.sh /content/prepareTraining` endet mit Exit 0 (QMD-Abschnitt grün).
- **T35.07 (Doku):** Die Wissenssuche-Hinweise in Quelle und Verteilkopie nennen `--no-rerank`/Auto-Fallback für CPU-Umgebungen: `definitions/AGENTS.md` (Abschnitt Wissenssuche/QMD) → `prepareTraining/AGENTS.md` und `definitions/skills/qmd-wissenssuche/SKILL.md` → `prepareTraining/.opencode/skills/qmd-wissenssuche/SKILL.md`.
- **T35.08 (Scope):** Diff ausschließlich in der Whitelist (s. u.). Kein `qmd pull`, keine Modell-Downloads, keine Änderungen an der upstream-qmd-Installation, keine Änderung an A34.

# Betroffene Dateien

- **Quelle (pmTool, Single Source of Truth):**
  - `definitions/tools/qmd_wissen.py` — Änderung (Flag + Fallback + ggf. Hilfsfunktion zur Modell-Erkennung)
  - `definitions/tools/tests/test_qmd_wissen.py` — neue/geänderte Tests
  - `definitions/AGENTS.md`, `definitions/skills/qmd-wissenssuche/SKILL.md` — je ein kurzer Hinweis
- **Verteilung (prepareTraining, Kopien der Quelle):** `tools/qmd_wissen.py`, `AGENTS.md`, `.opencode/skills/qmd-wissenssuche/SKILL.md` — per Einzeldatei-Kopie aus der Quelle (kein volles `setup.sh --force` für diese Aufgabe; das würde die Modell-Zeilen und Verteilungen aus A33 erneut überschreiben).
- **Workflow:** diese Aufgaben-Datei + `wissen/aufgaben/index.md` (bereits eingetragen) und die üblichen Doku-Appends in `prepareTraining/wissen/` (Entscheidungslog: Entscheidung „CPU-Standard `--no-rerank`“; Features/Log) nach grünem Tester.
- **Zwei Repos:** Die Umsetzung berührt `pmTool` (Quelle) und `prepareTraining` (Verteilung + Aufgabe). Commits je Repo mit expliziter Whitelist; **Hinweis:** Der Push für `pmTool` scheiterte am 2026-12-13 in der Shell an der GitHub-Auth (Commit `7847b27` lag lokal `ahead 1`) — die ausführende Session prüft den Push-Stand beider Repos und meldet einen ausstehenden pmTool-Push an die Projektleitung, statt zu forcen.

# Vorgehen für die neue Session (Rollenfolge)

1. **Annahme (PM der neuen Session):** Session-Start nach AGENTS.md. Kennung A35 ist bereits vergeben — nicht neu vergeben. `task_status`/`phase`/`aktuell` nur PM/`documenter`.
2. **Planung (planner):** TDD-Plan im Stil von A33. Red zuerst: Unit-Tests, die `--no-rerank`-Durchreichung und Fallback-Verhalten erwarten (gegen den Ist-Code rot), plus die dokumentierte Hänge-Probe als manueller Befund (nicht als CI-Test — sie braucht echte qmd-Laufzeit).
3. **Freigabe-Gate:** Diese Datei enthält **kein** `freigabe: true` — gilt als nicht freigegeben (fail-closed). Umsetzung erst nach Freigabe der Projektleitung in der App; kein Subagent setzt `freigabe` selbst.
4. **Coder (pmTool):** Änderung nur in `definitions/tools/qmd_wissen.py` + Tests `definitions/tools/tests/test_qmd_wissen.py`; Doku-Hinweise in den beiden Quell-Doku-Dateien. Vorher qmd-CLI-Syntax für `--no-rerank` je Modus verifizieren (`qmd query --help`, `qmd search --help`, `qmd vsearch --help`).
5. **Reviewer:** Diff-Audit gegen die Whitelist in beiden Repos; kein `qmd pull` ausgeführt, keine Downloads, keine Suite-Fremdänderungen.
6. **Tester:** pmTool-Tests (`test_qmd_wissen.py` + berührte App-Tests) grün; dann Verteilung der geänderten Dateien nach `prepareTraining` (SHA-256-Gleichheit T35.05), dort die Funktionsproben (T35.04) und `verify.sh` (T35.06).
7. **Documenter + PM:** Appends in `prepareTraining/wissen/` (Entscheidung zu `--no-rerank` als CPU-Standard); PM commit-tet und pusht je Repo nur die Whitelist und meldet der Projektleitung den Abschluss (inkl. etwaigem ausstehendem pmTool-Push).

# Abgrenzung

- **A34** (Metadata-Frontmatter) ist eine separate Aufgabe und wird hier nicht mitbearbeitet.
- `qmd pull` / Reranker-Modell installieren: ausdrücklich **außerhalb** dieser Aufgabe (siehe Kontext). Falls die Projektleitung später Pull anordnet, ist das eine eigene Entscheidung/Aufgabe.
- GPU-Beschleunigung, qmd-Konfiguration über Flags hinaus (`--candidate-limit` o. ä.): nicht Teil dieser Aufgabe.
