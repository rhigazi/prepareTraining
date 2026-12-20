---
type: Task
title: 'A35: QMD-frage ohne Reranking nutzbar machen (--no-rerank im Wrapper, CPU-Umgebung)'
description: 'Der Wrapper tools/qmd_wissen.py reicht kein --no-rerank durch; auf dieser CPU-Umgebung (1 Kern, Reranker-Modell nicht geladen) hängt frage daher im Reranking. --no-rerank-Flag (Durchreichen an qmd query) plus Auto-Fallback mit Warnung ergänzen, in pmTool/definitions als Quelle implementieren, testen und nach prepareTraining verteilen. Kein qmd pull, keine Modell-Downloads.'
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: mittel
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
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
- **Zwei Repos — nur `prepareTraining` wird gepusht:** Die Umsetzung berührt `pmTool` (lokale Quelle) und `prepareTraining` (Verteilung + Aufgabe). Commits je Repo mit expliziter Whitelist. **`pmTool` bleibt rein lokal: kein Push an GitHub `pmTool`.** Ein lokaler `ahead`-Stand in `/content/pmTool` ist kein offener Punkt und kein Fehler. Gepusht wird ausschließlich das GitHub-Repo `prepareTraining`.

# Vorgehen für die neue Session (Rollenfolge)

1. **Annahme (PM der neuen Session):** Session-Start nach AGENTS.md. Kennung A35 ist bereits vergeben — nicht neu vergeben. `task_status`/`phase`/`aktuell` nur PM/`documenter`.
2. **Planung (planner):** TDD-Plan im Stil von A33. Red zuerst: Unit-Tests, die `--no-rerank`-Durchreichung und Fallback-Verhalten erwarten (gegen den Ist-Code rot), plus die dokumentierte Hänge-Probe als manueller Befund (nicht als CI-Test — sie braucht echte qmd-Laufzeit).
3. **Freigabe-Gate:** Diese Datei enthält **kein** `freigabe: true` — gilt als nicht freigegeben (fail-closed). Umsetzung erst nach Freigabe der Projektleitung in der App; kein Subagent setzt `freigabe` selbst.
4. **Coder (pmTool):** Änderung nur in `definitions/tools/qmd_wissen.py` + Tests `definitions/tools/tests/test_qmd_wissen.py`; Doku-Hinweise in den beiden Quell-Doku-Dateien. Vorher qmd-CLI-Syntax für `--no-rerank` je Modus verifizieren (`qmd query --help`, `qmd search --help`, `qmd vsearch --help`).
5. **Reviewer:** Diff-Audit gegen die Whitelist in beiden Repos; kein `qmd pull` ausgeführt, keine Downloads, keine Suite-Fremdänderungen.
6. **Tester:** pmTool-Tests (`test_qmd_wissen.py` + berührte App-Tests) grün; dann Verteilung der geänderten Dateien nach `prepareTraining` (SHA-256-Gleichheit T35.05), dort die Funktionsproben (T35.04) und `verify.sh` (T35.06).
7. **Documenter + PM:** Appends in `prepareTraining/wissen/` (Entscheidung zu `--no-rerank` als CPU-Standard); PM commit-tet und pusht nur `prepareTraining` (Whitelist). `pmTool` bleibt lokal ohne Push; kein offener pmTool-Push im Abschluss melden.

# Abgrenzung

- **A34** (Metadata-Frontmatter) ist eine separate Aufgabe und wird hier nicht mitbearbeitet.
- `qmd pull` / Reranker-Modell installieren: ausdrücklich **außerhalb** dieser Aufgabe (siehe Kontext). Falls die Projektleitung später Pull anordnet, ist das eine eigene Entscheidung/Aufgabe.
- GPU-Beschleunigung, qmd-Konfiguration über Flags hinaus (`--candidate-limit` o. ä.): nicht Teil dieser Aufgabe.

# Ergebnis

## 2026-12-20 — coder (Umsetzung, pmTool-Quelle)

- **Ergebnis:** Flag `--no-rerank` in `definitions/tools/qmd_wissen.py` ergänzt — akzeptiert bei `frage` und `suche --modus query`, Durchreiche nur an `qmd query` (BM25-`suche`/`vsearch` unverändert). Auto-Fallback per Cache-Erkennung: Fehlt das Reranker-Modell im QMD-Cache, wird `--no-rerank` automatisch ergänzt mit stderr-Warnung „Warnung: Reranker-Modell fehlt im QMD-Cache — --no-rerank wird automatisch ergänzt (RRF-Ranking statt LLM-Reranking).“ (bei explizitem Flag keine Warnung; RRF-Ranking). Kein `qmd pull`, keine Modell-Downloads.
- **Tests:** 18 neue Tests → **59 in `test_qmd_wissen` + 16 Struktur = 75 passed**.
- **Doku-Quelle:** Hinweise zu `--no-rerank`/Auto-Fallback in `definitions/AGENTS.md` und `definitions/skills/qmd-wissenssuche/SKILL.md`; Root-Spiegel `AGENTS.md` per D1 mitgeführt.

## 2026-12-20 — reviewer

- **Ergebnis:** Review **FREIGEGEBEN**. Whitelist eingehalten (s. Verteilung unten); kein `qmd pull` ausgeführt, keine Downloads.

## 2026-12-20 — tester (Verteilung & Funktionsproben)

- **Verteilung byte-identisch nach prepareTraining:** SHA-256 `tools/qmd_wissen.py` `400259a8…`, `AGENTS.md` `b7dd4d54…`, `.opencode/skills/qmd-wissenssuche/SKILL.md` `2174aed5…` (Verteilkopien = Quelle).
- **Whitelist (gesamt):** pmTool 5 Dateien (`definitions/tools/qmd_wissen.py`, `definitions/tools/tests/test_qmd_wissen.py`, `definitions/AGENTS.md`, `definitions/skills/qmd-wissenssuche/SKILL.md`, Root-Spiegel `AGENTS.md` per D1); prepareTraining `tools/qmd_wissen.py`, `AGENTS.md`, `.opencode/skills/qmd-wissenssuche/SKILL.md`.
- **Tests/Proben:** Alt-Tests in prepareTraining **41 passed** — das alte Testfile dort bleibt bewusst unverändert (kein Sync der pmTool-Tests nach prepareTraining); **S1** explizit `--no-rerank` Exit 0 in 53 s; **S2** Auto-Fallback Exit 0 in 54 s mit exakter Warnung und `--no-rerank` im qmd-Aufruf; **S3** BM25-`suche` Exit 0 in 2,39 s ohne Warnung; **S4** `verify.sh` Exit 0 (QMD-Abschnitt grün).

## Offene Abweichung T35.04 (dokumentiert, kein A35-Codefehler)

- A33-Datei nicht unter den Top-Treffern der Funktionsprobe: Der vorbestehende projektlokale Index hat nur 20/87 Dokumente embeddet (67/87 Embeddings fehlen vorbestehend; A33 ohne Vektor). `qmd embed`-Versuche liefen auf 1 CPU in 9 bzw. 25 min in einen Timeout ohne Indexänderung (kein `qmd pull`/Modell-Download); die direkte `qmd query`-Gegenprobe des Testers zeigte identische Top-Treffer → kein A35-Codefehler.
- **Belegt bleibt:** Funktionsprobe Exit 0 + Warnung (S1/S2), BM25 ohne Warnung (S3), `verify.sh` Exit 0 (S4). Cache unverändert (2 Modelle, keine Downloads). Das vollständige Nach-Embedden (67/87) ist ein vorbestehender Indexzustand außerhalb von A35 — bei Bedarf eigene Aufgabe/Folgeaktion durch PM, nicht stillschweigend hier nachholen.

## 2026-12-20 — documenter (P7 OKF-Appends)

- Entscheidungslog: Eintrag „--no-rerank als CPU-Standard für QMD-frage/query“ (Entscheidung + Begründung) oben eingefügt; `features.md`: knapper Punkt zur QMD-Wissenssuche mit A35-Verweis; `wissen/log.md`: Tages-Eintrag 2026-12-20 mit Umsetzung, Tests, SHA-256-Verteilung, Proben S1–S4 und Abweichung T35.04. Nur additive Einträge in diesen vier Dateien; keine fremden Änderungen überschrieben, kein Commit/Push (folgt durch PM).

## 2026-12-20 — PM (Abnahme)

- Abnahme durch die Projektleitung am 2026-12-20 per Chat („ja“); Status auf `abgeschlossen` / Phase 8, `aktuell` geleert; Abnahme in Index, Features und Log nachgetragen. Belege: Commit `c2290ed` (Verteilung, zur Abnahme) und `9079b1a` (Doku-Abschluss).

# TDD-Plan (planner, 2026-12-20)

> Planungsstand nach Ist-Probe am 2026-12-20. Frontmatter/`task_status`/`phase`/`aktuell`
> setzt der PM; dieser Plan ändert daran nichts. Vorgaben: Red → Green → Refactor je Paket,
> keine echten qmd-/LLM-Aufrufe in Unit-Tests, kein `qmd pull`, keine Downloads, kein
> `setup.sh --force`, Verteilung nur per Einzeldatei-Kopie, keine Änderung an A34.

## Befundbasis der Planung (Ist-Probe 2026-12-20)

- **CLI:** `qmd 2.9.0 (aa247d0)` unter `/tools/node/bin/qmd` (kein projektlokales Binary
  unter `.qmd/qmd` oder `tools/qmd-repo/...` vorhanden). `qmd query --help`,
  `qmd search --help`, `qmd vsearch --help` geben in dieser Version dieselbe globale
  Hilfeseite aus; darin steht unter „Search options": `--no-rerank - Skip LLM reranking
  (use RRF scores only, much faster on CPU)`. Zusätzlich per Probe verifiziert:
  `qmd search "Freigabe Gate" --no-rerank -n 2` → Exit 0 (BM25 akzeptiert das Flag).
  Für `vsearch` ist die Akzeptanz aus der Hilfe nicht modusgetrennt beweisbar — der Plan
  reicht das Flag deshalb **nur an `query`** durch (siehe Entwurfsentscheidungen).
- **Ist-Code** (`pmTool/definitions/tools/qmd_wissen.py`, 697 Zeilen, SHA-256
  `9bc09089…` = byte-identisch zur Verteilkopie in `prepareTraining/tools/`):
  `_suche_optionen` (Z. 581) hängt gemeinsame Optionen an `suche` **und** `frage`;
  `_suche_argumente(args, modus)` (Z. 594) baut `[modus, frage, …]`; `_dispatch`
  (Z. 609) ruft für `suche` mit `args.modus` und für `frage` fest mit `"query"` auf.
  `_run`/`_starte` (Z. 279–319) reichen Ausgaben unverändert durch und drucken
  `→ qmd …` nach stderr — daran ändert A35 nichts.
- **Tests:** `definitions/tools/tests/test_qmd_wissen.py` (740 Zeilen) nutzt bereits ein
  Fake-`qmd` (`_fake_qmd`/`qmd_log`-Fixture, protokolliert `"$*"` zeilenweise) plus
  `capsys`/`monkeypatch` — die neuen Tests bauen exakt darauf auf. Baseline-Lauf des
  Planners (2026-12-20): **41 passed** in `test_qmd_wissen.py`.
- **Modell-Cache:** `~/.cache/qmd/models/` enthält nur
  `hf_ggml-org_embeddinggemma-300M-Q8_0.gguf`; das Reranker-Modell fehlt (deckt sich mit
  dem PM-Befund vom 2026-12-13). `qmd doctor` ist hier **kein** brauchbarer
  Erkennungsmechanismus: Planner-Probe mit 30-s-Timeout lief in einen Timeout
  (Modell-/Netzwerk-Probing der CLI) — ein `doctor`-Aufruf vor jeder `frage` würde das
  Hänge-Problem reproduzieren statt es zu lösen.
- **Cache-Konvention von qmd 2.9.0** (in der installierten CLI belegt):
  `MODEL_CACHE_DIR = $XDG_CACHE_HOME/qmd/models` bzw. `~/.cache/qmd/models`;
  `DEFAULT_RERANK_MODEL = hf:ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF/qwen3-reranker-0.6b-q8_0.gguf`;
  geladene Modelle liegen als `hf_*`-Dateien im Muster `hf_<org>_<dateiname>` im Cache
  (Beispiel oben: `embeddinggemma-300M-Q8_0.gguf` → `hf_ggml-org_embeddinggemma-300M-Q8_0.gguf`).
- **Git-Stand:** beide Repos auf `main`, `pmTool` sauber und ohne Ahead-Vermerk;
  `prepareTraining` hat umfangreiche **fremde, uncommittete** Änderungen
  (`a26…`, `a30…`, `a31…`, `a32…`, `index.md`, `entscheidungen/log.md`, `features.md`,
  `features/f23…`, `f24…`, `f25…`, `log.md`, untracked CSV unter
  `rl_trader/experiments/20261213_a30b_ko_timing/…`, untracked `wissen/sessions/`).
  Diese Dateien werden von keinem Paket angefasst; Staging erfolgt nur explizit per Pfad
  (siehe P9), niemals per `git add -A`.

## Entwurfsentscheidungen (vom coder nicht neu zu verhandeln)

1. **Nur `query` bekommt das Flag.** `--no-rerank` wird im Wrapper akzeptiert (gemeinsame
   Option in `_suche_optionen`), aber **ausschließlich** für `frage` und
   `suche --modus query` an `qmd query` durchgereicht. Bei `suche` (BM25) und
   `--modus vsearch` wird es still verworfen (Exit 0, kein Durchreichen) — beide Modi
   reranken ohnehin nicht. Die Hilfe sagt das explizit: „(nur bei frage/query wirksam)".
   Begründung: T35.01 („nur für Modi, die es unterstützen") + CLI-Befund (query belegt,
   vsearch aus der Hilfe nicht trennscharf beweisbar).
2. **Auto-Fallback per Cache-Prüfung, nicht per `doctor`.** Neue Hilfsfunktionen in
   `qmd_wissen.py` (Namen sind Teil der Test-Spezifikation):
   - `_qmd_modell_cache_dir() -> Path`: `$XDG_CACHE_HOME/qmd/models`, sonst
     `~/.cache/qmd/models` (spiegelt die CLI-Konvention).
   - `_reranker_vorhanden() -> bool` — darf nie werfen (OSError → `False`):
     - `QMD_RERANK_MODEL` leer/unset → Cache-Glob auf den Default-Dateinamen
       `qwen3-reranker-0.6b-q8_0.gguf` (Case-insensitive Teilstring im Dateinamen, fängt
       das `hf_<org>_<datei>`-Muster ab) in `_qmd_modell_cache_dir()`.
     - `QMD_RERANK_MODEL=hf:…` → gleiches Glob mit der Basename aus der URI.
     - Lokaler Pfad (kein Schema) → `Path(env).expanduser().is_file()`.
     - Remote-URI (`typesafe:…` oder enthält `://`) → `True` (keine lokale Datei nötig).
     - Cache-Verzeichnis fehlt → `False`.
   Bekannte, akzeptierte Grenze: ein per Trusted-Config (`models.rerank` in der
   `.qmd`-Konfiguration) abweichendes Modell wird nicht erkannt; die Folge ist nur ein
   unnötiger Auto-Fallback (RRF statt Rerank), nie ein Hänger (siehe Risiken R4).
3. **Warntext (exakt, stderr, nur bei Auto-Fallback):**
   `Warnung: Reranker-Modell fehlt im QMD-Cache — --no-rerank wird automatisch ergänzt (RRF-Ranking statt LLM-Reranking).`
   Bei explizitem `--no-rerank` keine Warnung (kein Doppel-Hinweis; die bestehende
   `→ qmd query … --no-rerank`-Fortschrittszeile aus `_starte` bleibt unverändert).
4. **Verdrahtung in `_dispatch`:** `effektiv = explizit or auto`, wobei
   `auto = (modus == "query") and not explizit and not _reranker_vorhanden()`.
   `_suche_argumente(args, modus, no_rerank=False)` hängt `--no-rerank` nur an, wenn
   `no_rerank` gesetzt **und** `modus == "query"` ist (reine Funktion, verdreifacht die
   Modus-Logik nicht im Parser). `_auto_update` läuft weiterhin zuerst (unverändert),
   die Erkennung ist ein lokaler Glob ohne Subprozess. In `_dispatch` wird
   `getattr(args, "no_rerank", False)` gelesen, damit von Hand gebaute Namespaces
   älterer Aufrufer nicht brechen.
5. **Kein `doctor`-Aufruf, keine neuen Abhängigkeiten** (nur bereits importierte
   `os`/`pathlib`), keine Signaturänderung an `_run`/`_starte`.

## Testarchitektur (Mocking — verbindlich für alle neuen Unit-Tests)

- **Dispatch-Tests** nutzen ausschließlich die bestehenden Fixtures `projekt` + `qmd_log`
  (Fake-`qmd` über `QMD_BIN`, Log mit den `"$*"`-Argumenten). **Jeder** neue Dispatch-Test
  patcht zusätzlich `qmd_wissen._reranker_vorhanden` per `monkeypatch` auf `True`/`False`
  — kein Test darf vom echten `~/.cache` des Ausführenden abhängen (Hermetizität).
- **Helper-Tests** zu `_reranker_vorhanden`/`_qmd_modell_cache_dir` setzen
  `monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))`, löschen `QMD_RERANK_MODEL`
  (`delenv(..., raising=False)`) als Baseline und legen Fake-Cache-Dateien unter
  `tmp_path/qmd/models/` an. Kein echter Home-Zugriff, kein Subprozess.
- **Warnungs-Assertions** laufen über `capsys`: „Warnung" und „Reranker-Modell fehlt"
  nur in `err`, **nie** in `out` (JSON-Purity, vgl. Bestandstest
  `test_suche_json_haelt_stdout_frei_von_fortschritt`).
- Flag-Assertions sind reihenfolgetolerant: `startswith("query …")` +
  `protokoll.count("--no-rerank") == 1`; exakte Gleichheit nur für die
  „unverändert"-Fälle (search/vsearch/Modell vorhanden) im Stil der Bestandstests.
- Keine neuen Tests rufen echtes `qmd` auf (die Probe in P6 ist ein manueller
  Tester-Schritt, kein CI-Test — sie braucht echte Embedding-Laufzeit auf 1 Kern).

## Testinventar (18 neue Unit-Tests in `definitions/tools/tests/test_qmd_wissen.py`)

| ID | Testfall | Gepatcht | Erwartung (beobachtbar) | AK |
|---|---|---|---|---|
| T35-01a | `test_frage_no_rerank_wird_an_query_durchgereicht` | vorhanden=True | `frage … --no-rerank` → Exit 0, Log beginnt `query …`, `--no-rerank` genau 1× | T35.01 |
| T35-01b | `test_suche_query_no_rerank_wird_durchgereicht` | vorhanden=True | `suche --modus query … --no-rerank` → wie 01a | T35.01 |
| T35-01c | `test_suche_search_no_rerank_wird_nicht_durchgereicht` | vorhanden=True | `suche … --no-rerank` → Exit 0, Log exakt `search <frage>` (kein Flag) | T35.01, T35.03 |
| T35-01d | `test_suche_vsearch_no_rerank_wird_nicht_durchgereicht` | vorhanden=False | `suche --modus vsearch … --no-rerank` → Exit 0, Log ohne `--no-rerank` | T35.01 |
| T35-01e | `test_parser_kennt_no_rerank_fuer_frage_und_suche` | — (kein Dispatch) | `_build_parser()`: Parse von `frage x --no-rerank` und `suche x --no-rerank` setzt `no_rerank=True`; `format_help()` beider Subparser enthält `--no-rerank` | T35.01 |
| T35-02a | `test_reranker_fehlend_bei_leerem_cache` | XDG=tmp, kein `models/` | `_reranker_vorhanden() is False` | T35.02 |
| T35-02b | `test_reranker_vorhanden_bei_gecachtem_dateinamen` | XDG=tmp mit `hf_ggml-org_qwen3-reranker-0.6b-q8_0.gguf` | `True` | T35.02 |
| T35-02c | `test_reranker_fehlend_wenn_nur_embedding_im_cache` | XDG=tmp nur mit `hf_ggml-org_embeddinggemma-300M-Q8_0.gguf` | `False` | T35.02 |
| T35-02d | `test_reranker_env_lokaler_pfad` | `QMD_RERANK_MODEL=<tmp-datei>` / `<fehlt>` | vorhandene Datei → `True`; fehlender Pfad → `False` (2 Assertions in 1 Test) | T35.02 |
| T35-02e | `test_reranker_env_hf_uri_findet_cache_datei` | `QMD_RERANK_MODEL=hf:ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF/qwen3-reranker-0.6b-q8_0.gguf` + Cache-Datei aus 02b | `True` | T35.02 |
| T35-02f | `test_reranker_env_remote_gilt_als_vorhanden` | `QMD_RERANK_MODEL=typesafe:…`, leerer Cache | `True` | T35.02 |
| T35-02g | `test_frage_auto_fallback_ohne_flag` | vorhanden=False | `frage …` (ohne Flag) → Exit 0, `--no-rerank` 1× im query-Log, stderr enthält `Warnung` + `Reranker-Modell fehlt` + `--no-rerank`, stdout ohne `Warnung` | T35.02 |
| T35-02h | `test_suche_query_auto_fallback_ohne_flag` | vorhanden=False | `suche --modus query …` → wie 02g | T35.02 |
| T35-02i | `test_frage_ohne_flag_mit_modell_unveraendert` | vorhanden=True | `frage … -n 3` → Log ohne `--no-rerank`, kein `Warnung` in stderr (Bestandstest `test_frage_nutzt_query_modus` bleibt zusätzlich grün) | T35.02, T35.03 |
| T35-02j | `test_explizites_flag_und_fehlendes_modell_warnt_nicht_doppelt` | vorhanden=False | `frage … --no-rerank` → Flag genau 1×, `automatisch` nicht in stderr, kein `Warnung:`-Präfix | T35.01, T35.02 |
| T35-03a | `test_suche_search_kein_auto_fallback` | vorhanden=False | `suche <begriff>` → Log exakt wie Bestand (`search <frage>`), keine Warnung | T35.03 |
| T35-03b | `test_suche_vsearch_kein_auto_fallback` | vorhanden=False | `suche --modus vsearch …` → Log ohne `--no-rerank`, keine Warnung | T35.03 |
| T35-03c | `test_frage_auto_fallback_haelt_json_stdout_sauber` | vorhanden=False | `frage … --json` → `Warnung` nur in stderr, `out` ohne `Warnung`/`→` | T35.02, T35.03 |

Dazu: **41 Bestandstests** in derselben Datei als Regressionsring (T35.03) und die
manuellen Tester-Proben S1–S3 + Verify in P6 (4 Checks, **keine** pytest-Fälle).
UI-/Moli-Szenarien: **keine** — reine CLI-Aufgabe, der `tester` spielt die Shell-Proben
aus P6 durch.

## Pakete

### P0 — Baseline & CLI-Verifikation (coder, Priorität **hoch**, kein Code)

- **Ziel:** Reproduzierbarer Ist-Stand in beiden Repos, bevor ein Test geschrieben wird.
- **Abhängigkeit/Konflikt:** keine. Betroffene Dateien: keine (nur lesend/ausführend).
- **Schritte:**
  1. `sha256sum` der drei Quell-/Verteilpaare (`qmd_wissen.py`, `AGENTS.md`, `SKILL.md`)
     — Ist: alle drei Paare byte-identisch (Planner-Probe 2026-12-20).
  2. `qmd --version` + `qmd query --help | grep -n -- --no-rerank` (Timeout-Guard 20 s);
     optionaler Schnell-Check `timeout 25 qmd search "Freigabe Gate" --no-rerank -n 1`.
     **Abbruchregel:** fehlt `--no-rerank` in der Query-Hilfe dieser CLI-Version → Stopp,
     Befund an den PM zurückmelden, **nicht** raten und nichts implementieren.
  3. `ls ~/.cache/qmd/models/` + `git -C <repo> status -sb` in beiden Repos dokumentieren
     (Cache-Stand ist P6-Vorbedingung; Fremdänderungen in `prepareTraining` auflisten).
  4. Baseline: `python3 -m pytest definitions/tools/tests/test_qmd_wissen.py -q`
     (pmTool) — Erwartung: **41 passed** wie in der Planner-Probe.
- **Akzeptanz:** Befundnotiz im Ergebnis (Version, Hilfe-Treffer, Cache-Inhalt,
  Baseline-Zahl). Kein `qmd pull`/`doctor`-Dauertest in diesem Schritt.

### P1 — Red: Tests für `--no-rerank` & Erkennung (coder, **hoch**)

- **Ziel:** Alle 18 neuen Tests schreiben und **gegen den Ist-Code rot** laufen lassen.
- **Abhängigkeit:** P0. **Konflikt:** teilt sich beide Dateien mit P2 → strikt sequenziell,
  gleicher `coder`, keine Parallelvergabe.
- **Betroffene Dateien:** `definitions/tools/tests/test_qmd_wissen.py` (nur Tests,
  ans Ende der Datei bzw. thematisch nach den Auto-Update-Tests ab Z. 545 einordnen).
- **Schritte (Red):**
  1. Tests T35-01a bis T35-03c exakt nach Testarchitektur oben anlegen (Fixtures
     `projekt`/`qmd_log`, `monkeypatch`-Helper, `capsys`).
  2. `python3 -m pytest definitions/tools/tests/test_qmd_wissen.py -q` ausführen.
- **Erwartetes Rot (explizit):** 01a–01d/02g–02j/03a–03c scheitern an argparse
  (`unrecognized arguments: --no-rerank`, SystemExit 2) bzw. fehlendem Durchreichen;
  01e scheitert am Parse; 02a–02f an `AttributeError: _reranker_vorhanden`. Die
  unverändert-Fälle (01c/01d/02i/03a/03b) dürfen erst nach Einführung des Flags grün
  werden — vorher ist auch ihr Rot der Parser-Fehler (kein falsch-grünes Ergebnis).
  Rot-Ausgabe (gekürzt) ins Ergebnis übernehmen.
- **Akzeptanz:** Datei kompiliert syntaktisch (`pytest --collect-only` fehlerfrei),
  exakt die 18 neuen Tests rot, alle 41 Bestandstests weiter grün (kein Kollateralschaden
  durch die Test-Ergänzung selbst).

### P2 — Green: Flag + Auto-Fallback implementieren (coder, **hoch**)

- **Ziel:** Minimaler Code, der P1 grün macht (T35.01, T35.02).
- **Abhängigkeit:** P1 (Red liegt vor). **Konflikt:** gleiche Dateien wie P1 → sequenziell.
- **Betroffene Dateien:** `definitions/tools/qmd_wissen.py` (einzige Produktionsdatei).
- **Umsetzungsschritte:**
  1. `_suche_optionen`: `--no-rerank` (`store_true`, Hilfe nennt „nur bei frage/query
     wirksam; RRF statt LLM-Reranking, schneller auf CPU").
  2. `_qmd_modell_cache_dir()` + `_reranker_vorhanden()` nach Entwurf oben (nahe
     `_embed_timeout`, Z. ~268); Docstrings auf Deutsch im Stil der Datei.
  3. `_suche_argumente(args, modus, no_rerank=False)`: `--no-rerank` nur bei
     `no_rerank and modus == "query"` ans Ende der Argumentliste.
  4. `_dispatch`: für `suche`/`frage` `explizit`/`auto`/`effektiv` wie in Entscheidung 4
     berechnen; Warnsatz (Entscheidung 3) **vor** `_run` nach stderr; `_auto_update`
     bleibt vorher unverändert. Modul-Docstring um 1–2 Zeilen zum CPU-Verhalten ergänzen.
  5. **Refactor (nur bei Grün):** falls die `suche`/`frage`-Zweige duplizieren, die
     Berechnung in eine kleine Hilfsfunktion ziehen; keine Verhaltensänderung, danach
     erneut fokussiert laufen lassen. Keine Umbenennung der in den Tests gepinnten
     Funktionen `_reranker_vorhanden`/`_qmd_modell_cache_dir`.
- **Lauf/Abnahme:** `python3 -m pytest definitions/tools/tests/test_qmd_wissen.py -q`
  → alle Tests grün (41 Bestand + 18 neu = **59**). Nachweis im Ergebnis: kein Test
  berührt echtes `qmd` (Fake-`QMD_BIN`) oder den echten Cache (Patching in jedem Test).

### P3 — Regression & Code-Review (coder + reviewer, **hoch**)

- **Ziel:** T35.03 (Code-Teil) — Bestandsschutz und Diff-Audit, bevor verteilt wird.
- **Abhängigkeit:** P2. **Konflikt:** `reviewer` lesend auf denselben Dateien → erst nach
  P2-Grün. Betroffene Dateien (nur lesend): `definitions/tools/qmd_wissen.py`,
  `definitions/tools/tests/test_qmd_wissen.py`.
- **Schritte:**
  1. `python3 -m pytest definitions/tools/tests/test_qmd_wissen.py definitions/tools/tests/test_tagesstart.py -q`
     (Nachbar mit `qmd_wissen.py`-Token), danach
     `python3 -m pytest definitions/tools/tests -q` (gesamter Tools-Ring).
  2. `reviewer`: `git -C /content/pmTool diff --stat` + Volldiff — Whitelist-Check
     (nur die zwei Dateien), keine neuen Imports über den Bestand hinaus, keine
     Signaturänderung an `_run`/`_starte`, kein Download-/`pull`-Pfad, Warntext exakt
     wie spezifiziert, `update`/`embed`/`status`/`hole`/`mehr` unverändert im Diff.
- **Akzeptanz:** beide Läufe Exit 0; Review ohne kritische Befunde. Kritische Befunde →
  Rücklauf an P2 (Tests zuerst anpassen, dann Fix), kein Weiterverteilen.

### P4 — Doku-Quelle ergänzen (documenter, **mittel**) — mit PM-Gate D1

- **Ziel:** T35.07 in der Quelle (`pmTool/definitions`), kompakt und spiegelfähig.
- **Abhängigkeit:** PM-Entscheidung **D1** (siehe Risiken); inhaltlich parallel zu
  P1–P3 möglich (disjunkte Dateien, **kein Konflikt**), Verteilung erst in P5.
- **Betroffene Dateien:** `definitions/AGENTS.md`,
  `definitions/skills/qmd-wissenssuche/SKILL.md`.
- **Schritte:**
  1. `definitions/AGENTS.md`: den bestehenden QMD-Bullet unter „Arbeitsweise & Grenzen"
     (Z. 90) um die CPU-Klausel erweitern (keine neue Sektion, keine neuen Trigger-Zeilen):
     „`frage` auf CPU-Umgebungen mit `--no-rerank` nutzen (RRF statt LLM-Reranking);
     fehlt das Reranker-Modell, ergänzt der Wrapper es automatisch mit Warnung — kein
     `qmd pull` nötig." **Zeilendeckel:** Datei hat 118 Zeilen (Ziel ≤120, hart 150 lt.
     `test_agents_struktur` T1) — Klausel in ≤2 Zeilen fassen bzw. im selben Bullet
     verdichten; harte Grenze 150 darf nicht gerissen werden.
  2. `SKILL.md`: im Abschnitt „Suchmodi richtig wählen" (nach der Modus-Tabelle) einen
     kurzen CPU-Absatz: `frage … --no-rerank`-Beispiel, Auto-Fallback mit stderr-Warnung
     bei fehlendem Reranker-Modell, `suche` (BM25) unverändert schnell, kein `qmd pull`.
  3. **Nur bei D1 = „Spiegel mitführen" (Empfehlung):** zusätzlich
     `/content/pmTool/AGENTS.md` byte-identisch zur geänderten `definitions/AGENTS.md`
     kopieren — sonst wird `test_agents_struktur` T2 (Byte-Gleichheit Root/Spiegel) rot
     und T35.03 verletzt. Ohne D1-Freigabe **nicht** an `definitions/AGENTS.md` arbeiten,
     sondern Punkt stoppen und dem PM melden.
- **Lauf/Abnahme:** `python3 -m pytest definitions/app/tests/test_agents_struktur.py -q`
  (pmTool) Exit 0 (T1 Zeilendeckel + T2 Spiegel). Doku-Wortlaut in beiden Dateien per
  `grep -n "no-rerank"` nachweisbar (je ≥1 Treffer außerhalb reiner Codebeispiele ist
  nicht nötig — Erwähnung in Fließtext/Hilfe genügt).

### P5 — Verteilung nach prepareTraining (tester, **hoch**)

- **Ziel:** T35.05 — Einzeldatei-Kopien, keine Testdatei, kein Voll-Setup.
- **Abhängigkeit:** P2 + P3 grün und P4 abgeschlossen (Doku wird in einem Zug mitverteilt).
  **Konflikt:** berührt `prepareTraining/AGENTS.md` (Spiegel) — keine Parallelarbeit an
  dieser Datei durch Dritte in diesem Zeitraum.
- **Schritte (exakte Befehle, cwd egal):**
  ```bash
  cp /content/pmTool/definitions/tools/qmd_wissen.py        /content/prepareTraining/tools/qmd_wissen.py
  cp /content/pmTool/definitions/AGENTS.md                  /content/prepareTraining/AGENTS.md
  cp /content/pmTool/definitions/skills/qmd-wissenssuche/SKILL.md /content/prepareTraining/.opencode/skills/qmd-wissenssuche/SKILL.md
  sha256sum /content/pmTool/definitions/tools/qmd_wissen.py /content/prepareTraining/tools/qmd_wissen.py
  sha256sum /content/pmTool/definitions/AGENTS.md           /content/prepareTraining/AGENTS.md
  sha256sum /content/pmTool/definitions/skills/qmd-wissenssuche/SKILL.md /content/prepareTraining/.opencode/skills/qmd-wissenssuche/SKILL.md
  ```
  Ausdrücklich **nicht**: `setup.sh --force`, `qmd pull`, Kopie von
  `test_qmd_wissen.py` (nicht in der Whitelist — Alt-Teststand bleibt in
  `prepareTraining/tools/tests/`, siehe R2).
- **Lauf/Abnahme:** alle drei SHA-256-Paare identisch (T35.05); danach in
  `prepareTraining`: `python3 -m pytest tools/tests/test_qmd_wissen.py -q` Exit 0
  (Alt-Tests gegen neuen Code — Rückwärtskompatibilität ist Teil von T35.03/T35.06).
  Bei Rot: **Stopp**, Befund an den PM — nicht eigenmächtig die Testdatei kopieren.

### P6 — Funktionsproben & Verify (tester, **hoch**, keine UI-/Moli-Szenarien)

- **Ziel:** T35.04 + T35.06 mit echter CLI (manuell, Timeout-geschützt, protokolliert).
- **Abhängigkeit:** P5. **Konflikt:** keine (lesend + Index-Reads; `frage`/`suche`
  schreiben keine Repo-Dateien außer ggf. `.qmd`-Indexstands durch Auto-Update —
  generiert/gitignored, unkritisch).
- **Vorbedingung prüfen:** `ls ~/.cache/qmd/models/` zeigt weiterhin **kein**
  Reranker-Modell (Stand 2026-12-20). Wäre eines vorhanden, kehrt sich die
  S2-Erwartung um (kein Auto-Warntext) — dann S2 als „Modell vorhanden"-Probe umdeuten
  und im Ergebnis vermerken statt als Fehlschlag zu werten.
- **Szenarien** (cwd `/content/prepareTraining`, je mit `timeout 180` bzw. 30 s):
  - **S1 explizit:** `timeout 180 python3 tools/qmd_wissen.py frage $'intent: Finde die Aufgabe zum Freigabe-Gate, nicht die bloße Fortschrittsliste.\nlex: Freigabe Gate UND-Regel fail-closed\nvec: Wer darf eine Welle freigeben und wie wird die Freigabe erteilt?' --no-rerank`
    → Exit 0, Dauer < 180 s (Richtwert ~40 s Embedding), A33-Datei
    (`a33-pm-tool-neue-version-integrieren`) unter den Top-Treffern.
  - **S2 Auto-Fallback:** identischer Aufruf **ohne** `--no-rerank`
    → Exit 0, stderr enthält `Warnung: Reranker-Modell fehlt … --no-rerank wird
    automatisch ergänzt`, gleicher Top-Treffer, < 180 s.
  - **S3 Regression:** `timeout 30 python3 tools/qmd_wissen.py suche "A35" -n 3`
    → Exit 0, sofort (BM25), keine `Warnung` in stderr.
  - **S4 Verify:** `bash /content/pmTool/definitions/verify.sh /content/prepareTraining`
    → Exit 0, insbesondere Abschnitt 8 „Wissenssuche (QMD)" grün (T35.06). Der Lauf
    enthält `tools/tests/` der Zielkopie — dessen Ergebnis (Alt-Teststand, siehe P5) ausweisen.
- **Annahme/Stoppregel:** dauert S1/S2 > 180 s oder erscheint Download-/`pull`-Verhalten
  in der Ausgabe → Ergebnis **rot** an den PM, kein Retry mit `qmd pull`, keine
  Modellinstallation. Exit-Codes und gemessene Dauern je Probe ins Ergebnis schreiben.

### P7 — OKF-Appends nach grünem Tester (documenter, **mittel**)

- **Ziel:** Workflow-Doku in `prepareTraining/wissen/` (T35.08-konform, nur Appends).
- **Abhängigkeit:** P6 grün. **Konflikt:** `wissen/entscheidungen/log.md`,
  `wissen/features.md`, `wissen/log.md` sind in `prepareTraining` **bereits
  fremd-modifiziert** (siehe Risiken R3) — nur anhängen, nie überschreiben; die
  finale Hunk-Trennung erfolgt erst in P9 durch den PM.
- **Schritte:**
  1. `wissen/entscheidungen/log.md`: Eintrag `## 2026-12-20: --no-rerank als CPU-Standard`
     mit Pflichtfeldern **Entscheidung** und **Begründung** (Format lt. `okf-pflege.md`):
     Entscheidung = `frage`/`query` ohne Rerank (explizit + Auto-Fallback), kein
     `qmd pull` auf CPU-Umgebungen; Begründung = Reranker-Modell fehlt, CPU-Hänger,
     RRF-Qualität ausreichend, BM25-`suche` bleibt Primärweg.
  2. `wissen/features.md`: Eintrag zur QMD-Wissenssuche mit Verweis auf A35 (bestehenden
     QMD-Punkt ergänzen statt Duplikat anlegen, falls vorhanden).
  3. `wissen/log.md`: Append-Eintrag unter dem Tagesdatum 2026-12-20 (Umsetzung A35,
     Tester-Proben S1–S4 mit Exit/Dauer).
  4. Diese Aufgaben-Datei: Ergebnis-/Abnahmevermerk ans Ende (oberhalb dieses Plans
     bzw. als neuer Abschnitt „Ergebnis" **vor** `# TDD-Plan` einfügen — der Plan bleibt
     als Planungsartefakt stehen). QMD-Index danach auffrischen:
     `python3 tools/qmd_wissen.py update` (nur FTS, kein Embed/Pull der Modelle).
- **Akzeptanz:** drei Appends per `git diff` als reine Zugaben erkennbar; kein
  Frontmatter-/Status-Eingriff durch diesen Plan (Status setzt PM/`documenter` lt. Regel).

### P8 — Finaler Diff-Audit (reviewer, **hoch**)

- **Ziel:** T35.08-Nachweis in **beiden** Repos vor jedem Commit.
- **Abhängigkeit:** P3 (Code-Audit) + P7 (Doku). **Konflikt:** lesend, keine.
- **Schritte:**
  1. `git -C /content/pmTool status --short` + `git -C /content/pmTool diff --name-only`
     → ausschließlich: `definitions/tools/qmd_wissen.py`,
     `definitions/tools/tests/test_qmd_wissen.py`, `definitions/AGENTS.md`,
     `definitions/skills/qmd-wissenssuche/SKILL.md` (+ `AGENTS.md` nur bei D1).
  2. `git -C /content/prepareTraining status --short` → Whitelist-Diff:
     `tools/qmd_wissen.py`, `AGENTS.md`, `.opencode/skills/qmd-wissenssuche/SKILL.md`,
     `wissen/aufgaben/a35-qmd-frage-no-rerank-cpu.md`, `wissen/entscheidungen/log.md`,
     `wissen/features.md`, `wissen/log.md`. **Alles andere** (a26/a30/a31/a32, `index.md`,
     `features/f23–f25`, untracked CSV/`wissen/sessions/`) muss als unverändert/fremd
     ausgewiesen sein und bleibt unberührt.
  3. SHA-256-Paare aus P5 erneut prüfen; `ls ~/.cache/qmd/models/` unverändert gegen
     P0-Stand (kein neues Modell = kein Download, kein `pull`).
  4. `grep -rn "version" …` nicht nötig — stattdessen: `git diff` enthält nirgends
     `qmd pull`, keine Modellpfade, keine A34-Dateien.
- **Akzeptanz:** Audit ohne kritische Befunde; Abweichung → Rücklauf an das jeweilige
  Paket (P2/P4/P5/P7), kein Commit auf Verdacht.

### P9 — Commit & Push je Repo (PM, **hoch**)

- **Ziel:** Gesicherter Stand je Repo mit expliziter Whitelist (kein `git add -A`).
- **Abhängigkeit:** P8 ohne Befund. PM setzt vorher/final `task_status`/`phase`/`aktuell`.
- **Schritte:**
  1. **pmTool** (cwd `/content/pmTool`):
     `git add -- definitions/tools/qmd_wissen.py definitions/tools/tests/test_qmd_wissen.py definitions/AGENTS.md definitions/skills/qmd-wissenssuche/SKILL.md`
     (+ `AGENTS.md` nur bei D1), `git diff --cached --stat` gegen Whitelist prüfen,
     Commit z. B. `A35: --no-rerank + Auto-Fallback im QMD-Wrapper (CPU-Umgebung)`,
     `git push origin main` (beide Repos stehen auf `main`; kein Branchwechsel ohne
     PM-Entscheidung). Danach `git status -sb`: kein `ahead` offen.
  2. **prepareTraining** (cwd `/content/prepareTraining`):
     `git add -- tools/qmd_wissen.py AGENTS.md .opencode/skills/qmd-wissenssuche/SKILL.md wissen/aufgaben/a35-qmd-frage-no-rerank-cpu.md`
     plus die drei OKF-Dateien aus P7 **nur nach Hunk-Prüfung** (`git diff -- wissen/log.md`
     etc.: eigene A35-Appends von Fremdänderungen trennen; im Zweifel zuerst den
     Fremdstand durch den PM separat sichern/committen lassen, statt ihn mitzustagen).
     Commit z. B. `A35: QMD-Wrapper (--no-rerank) aus pmTool verteilen, Doku`,
     `git push origin main`.
  3. **Push-Regel:** Gepusht wird ausschließlich `prepareTraining`. Schlägt der
     `prepareTraining`-Push fehl, bleibt der Commit lokal stehen, **kein Force**;
     offener Push wird der Projektleitung gemeldet (Session + Commit-Hash).
     `pmTool` wird **nie** nach GitHub gepusht (lokale Quelle; `ahead` ist normal).
- **Akzeptanz:** in `prepareTraining` genau ein A35-Commit mit Whitelist-Diff,
  `git status -sb` ohne `ahead`, Push-Quittung im Ergebnis. Für `pmTool` genügt der
  lokale Commit (kein Push-Nachweis).

## AK-Abdeckung

| AK | Pakete | Nachweis |
|---|---|---|
| T35.01 Flag | P1, P2 | Tests 01a–01e, 02j |
| T35.02 Auto-Fallback | P1, P2 | Tests 02a–02h, 02j, 03c |
| T35.03 Regression | P2, P3, P4, P5 | 41 Bestandstests, Tools-Ring, `test_agents_struktur`, Alt-Tests in prepareTraining (P5) |
| T35.04 Funktionsprobe | P6 | S1/S2 mit Exit 0, < 180 s, A33-Top-Treffer |
| T35.05 Verteilungsgleichheit | P5, P8 | SHA-256-Paare (3 Dateien, + pmTool-Spiegel bei D1) |
| T35.06 Verify | P6 | S4 Exit 0, QMD-Abschnitt grün |
| T35.07 Doku | P4, P7 | AGENTS-Bullet + SKILL-Absatz, OKF-Appends |
| T35.08 Scope | P0–P9, insb. P8 | Whitelist-Audit beide Repos, kein Pull/Download, A34 unberührt |

## Reihenfolge, Abhängigkeiten & Konflikte

`P0 → P1 → P2 → P3 → P5 → P6 → P7 → P8 → P9`; `P4` parallel zu `P1–P3` möglich,
sobald **D1** entschieden ist (vor P5 abgeschlossen). Konfliktpaare (nicht parallel
vergeben): **P1/P2/P3** (dieselben zwei Code-/Testdateien, sequenziell durch
`coder`/`reviewer`), **P5** gegen jede andere Arbeit an den drei Zieldateien in
`prepareTraining`, **P7/P9** an denselben OKF-Dateien (PM-Hunk-Prüfung in P9).

## Offene Entscheidungen & Risiken

- **D1 — ENTSCHIEDEN (PM, 2026-12-20): Spiegel mitführen.** Der pmTool-Root-Spiegel `/content/pmTool/AGENTS.md` wird als byte-identische 1:1-Kopie von `definitions/AGENTS.md` in die Whitelist aufgenommen (T35.03/`test_agents_struktur` T2); keine inhaltliche Ausweitung. Die prepareTraining-Kopie `AGENTS.md` ist ohnehin in der Whitelist. — Ursprünglicher Text: Die Whitelist nennt
  nur `definitions/AGENTS.md` (pmTool). `test_agents_struktur` T2 verlangt aber
  Byte-Gleichheit mit dem Repo-Root-Spiegel `/content/pmTool/AGENTS.md` — ohne dessen
  Mitänderung wird T35.03 verletzt, sobald P4 `definitions/AGENTS.md` editiert.
  Empfehlung: Root-Spiegel als notwendige Spiegeld Datei in die Whitelist aufnehmen
  (1:1-Kopie, keine inhaltliche Ausweitung). Alternativ mit PM-Entscheid: P4 ohne
  AGENTS-Edit nur über `SKILL.md` abdecken und T35.07-Abweichung protokollieren.
- **R1 — Testdatei wird nicht verteilt:** `prepareTraining/tools/tests/test_qmd_wissen.py`
  bleibt auf dem Stand von 41 Tests, während die Quelle 59 hat (Whitelist enthält die
  Testdatei nicht). `verify.sh` (Abschnitt 4) läuft in P6 mit dem **alten** Teststand
  gegen den neuen Code — das ist als Kompatibilitätsnachweis eingeplant (P5), ersetzt
  aber keinen Sync. Folgezuständigkeit: PM entscheidet, ob der Test-Sync als
  Folgeaufgabe/Setup-Lauf nachgezogen wird; der `coder` kopiert die Datei in A35 nicht.
- **R2 — Fremdänderungen in prepareTraining:** Zum Planungsstand sind u. a.
  `wissen/log.md`, `wissen/features.md`, `wissen/entscheidungen/log.md` und
  `wissen/aufgaben/index.md` bereits fremd geändert. P7 hängt dort nur an; P9 muss
  Hunk-genau stagen oder den Fremdstand vorher vom PM separat sichern lassen. Niemals
  `git add -A`/`git add .` verwenden; ein versehentliches Mitstagen wäre ein
  T35.08-Verstoß und ist im P8-Audit zu fangen.
- **R3 — Cache-Erkennung ist eine Heuristik:** Datei mit passendem Namen vorhanden =
  „vorhanden", auch wenn die GGUF-Datei leer/korrupt wäre (echte Validierung macht nur
  `doctor`, bewusst nicht im Pfad). Falsch-negative (unbekannter Modellpfad per
  Trusted-Config) führen nur zu unnötigem `--no-rerank` (Qualitätsverlust, kein
  Hänger) — die Fehlerrichtung ist sicher. Umbenennung des Cache-Musters durch ein
  künftiges qmd-Update würde es dauerhaft auf Fallback stellen; Gegenprobe ist der
  Helper-Test 02b gegen die dann aktuelle CLI.
- **R4 — CLI-Hilfe ist modusunscharf:** qmd 2.9.0 druckt für alle Such-Modi dieselbe
  Hilfeseite; die `vsearch`-Akzeptanz ist daraus nicht beweisbar. Der Plan umgeht das
  durch die Query-Beschränkung (Entscheidung 1). Ändert sich die CLI-Version zwischen
  Planung und Umsetzung, ist P0 Schritt 2 zu wiederholen (Abbruchregel dort).
- **R5 — `doctor` bewusst ausgespart:** Die Planner-Probe lief mit 30-s-Timeout in
  einen Abbruch (CLI-Probing). Wer in P0/P3 `doctor` zur Gegenprobe nutzt, nur mit
  `timeout 30` und ohne Erwartung an den Wrapper-Pfad — Fallback bleibt der Cache-Glob.
- **R6 — CPU-Laufzeit der Proben:** S1/S2 dauern je ~40 s (Query-Embedding, 1 Kern).
  Sie sind sequenziell zu fahren, nicht parallel (wettlaufende Embeddings verfälschen
  die <180-s-Messung). Transiente Last im Container kann die Dauer strecken — bei
  Überschreitung Ergebnis rot melden statt still zu wiederholen.
- **R7 — Push-Auth (geklärt, Projektleitung 2026-12-20):** `pmTool` wird nicht
  nach GitHub gepusht. Der lokale Stand (`8cd3217` `ahead 1`) ist beabsichtigt und
  kein offener Punkt; ein GitHub-Auth-Fehler für `pmTool` ist kein Defekt. Nur
  `prepareTraining` wird gepusht; dort gilt bei Fehlschlag: kein Force, Push melden.

# Nachtrag (Projektleitung, 2026-12-20): Push-Ziel

- Gepusht wird ausschließlich das GitHub-Repo **`prepareTraining`** (Arbeitsverzeichnis `/content/prepareTraining`).
- **`/content/pmTool` wird nicht nach GitHub gepusht** — es ist lokale Quelle; ein lokaler `ahead`-Stand (`8cd3217`) ist kein offener Punkt und kein Fehler.
- Der frühere Hinweis „pmTool-Push fehlt / GitHub-Auth / Commit lokal ahead 1" in R7 und in Abschnitt „Zwei Repos" ist damit **aufgehoben**.
