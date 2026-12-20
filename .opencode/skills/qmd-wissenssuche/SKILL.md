---
name: QMD-Wissenssuche
description: "Gezielte Suche in der OKF-Wissensdatenbank (wissen/) mit QMD. Vor dem Lesen von Dateien nutzen, wenn nach Aufgaben, Entscheidungen, Features, User Stories, Wellen oder Projektstand gesucht wird — vermeidet das Durchsuchen und Lesen aller Markdown-Dateien."
compatibility: "QMD-CLI (npm install -g @tobilu/qmd, Node >= 22) und der pmTool-Wrapper tools/qmd_wissen.py; ohne QMD Fallback rg."
metadata:
  author: pmTool
  version: "1.0.0"
---

# QMD-Wissenssuche

## Zweck

Die Wissensdatenbank des pmTool liegt als OKF-Bundle unter `wissen/`. Statt bei
jeder spezifischen Frage alle Markdown-Dateien zu durchsuchen oder zu lesen,
suchst du zuerst mit QMD und liest nur die tatsächlichen Treffer. QMD kombiniert
BM25-Volltextsuche, semantische Vektorsuche und LLM-Reranking — lokal und ohne
Cloud.

**Regel:** Erst suchen, dann gezielt lesen. Niemals pauschal `wissen/**` oder
den gesamten Code lesen, wenn eine Suche genügt.

## Wann verwenden

- Frage nach einer Aufgabe, Kennung (`A12`, `A34.001`), einem Status oder
  Akzeptanzkriterium.
- Frage nach einer Entscheidung, Begründung oder einem früheren Stand.
- Frage nach einem Feature, einer User Story, einer Welle oder einem Konzept.
- Suche nach einem Begriff, Dateinamen, Fehlerbild oder einer Textstelle.
- Session-Start: `wissen/index.md` lesen, danach gezielt mit QMD nachfassen —
  nicht das ganze Bundle lesen.

## Voraussetzungen

Der Wrapper `tools/qmd_wissen.py` wird von `setup.sh` installiert. QMD selbst
wird dort ebenfalls eingerichtet (global per npm/bun oder projektlokal unter
`.qmd/`). Manuell:

```bash
bash tools/qmd_setup.sh .          # QMD installieren + Index anlegen
python3 tools/qmd_wissen.py info   # Pfade und Status prüfen
```

Der Index liegt projektlokal unter `.qmd/` und ist gitignored. Die Konfiguration
`.qmd/index.yml` wird generiert; nicht manuell pflegen.

## Arbeitsablauf

1. **Suchen** — exakte Begriffe mit `suche` (BM25), Konzepte mit `frage`
   (hybrid + Reranking).
2. **Treffer prüfen** — Pfade, `#docid`, Score und Snippet ausgeben lassen.
3. **Nur die Treffer lesen** — `hole` für ein Dokument, `mehr` für mehrere.
4. **Antworten** — mit Pfad und Zeilennummer belegen. Keine Behauptungen aus
   Snippets allein, wenn es auf Details ankommt.

```bash
# Exakte Begriffe / Kennungen (schnell, ohne LLM)
python3 tools/qmd_wissen.py suche "A34 Unter-Aufgaben Freigabe" -n 8

# Konzeptionelle Frage (hybrid, mit Reranking)
python3 tools/qmd_wissen.py frage $'intent: Finde die Entscheidung zur Wellen-Freigabe, nicht die Aufgabenliste.\nlex: Welle Freigabe UND-Regel fail-closed\nvec: Wann darf eine Welle die Umsetzung starten und wer darf sie freigeben?\nhyd: Die Projektleitung gibt eine Welle über die App frei; die KI setzt freigabe nie selbst.'

# Treffer lesen — mit Zeilenfenster, nie per sed/head/tail
python3 tools/qmd_wissen.py hole "#abc123:120:40"

# Mehrere Treffer vergleichen
python3 tools/qmd_wissen.py mehr "aufgaben/a3*.md" --format md --zeilen 80

# Status und Diagnose
python3 tools/qmd_wissen.py status
python3 tools/qmd_wissen.py doctor
```

## Suchmodi richtig wählen

| Modus | Befehl | Wann |
|---|---|---|
| Lexikalisch (BM25) | `suche "..."` | exakte Titel, Kennungen, Namen, seltene Begriffe, Code-Symbole |
| Hybrid (RRF + Rerank) | `frage $'intent: ...\nlex: ...\nvec: ...'` | Idee anders formuliert, konzeptionelle Fragen, deutsche Umschreibungen |
| Semantisch | `suche "..." --modus vsearch` | nur Bedeutung, wenn exakte Begriffe nicht helfen |

**CPU-Umgebung:** Auf CPU-Umgebungen `frage` mit `--no-rerank` nutzen (RRF statt
LLM-Reranking, deutlich schneller), z. B.
`python3 tools/qmd_wissen.py frage $'intent: ...\nlex: ...' --no-rerank`.
Fehlt das Reranker-Modell im QMD-Cache, ergänzt der Wrapper `--no-rerank`
automatisch und warnt auf stderr. `suche` (BM25) bleibt unverändert schnell;
ein `qmd pull` ist nicht nötig.

**Query-Handwerk:** Schreibe `intent:`, `lex:`, `vec:` und bei Bedarf `hyde:`
selbst. `intent:` sagt, was gesucht wird **und was vermieden werden soll**;
`lex:` enthält exakte Anker; `vec:` paraphrasiert in Quellsprache; `hyde:`
beschreibt das Dokument, das die Frage beantworten würde. Ein nacktes
`frage "irgendwas"` verschenkt Kontext.

## Index pflegen

Vor `suche`/`frage` prüft der Wrapper, ob sich `wissen/` seit dem letzten Update
geändert hat (Vergleich Dateizahl + neueste mtime über `.qmd/.stand.json`) und
frischt den Index dann automatisch auf, sofern er existiert. Abschaltbar mit
`--kein-update` bzw. `QMD_AUTO_UPDATE=0`. Ein fehlgeschlagenes Update blockiert
die Suche nicht: Es gibt nur eine Warnung, gesucht wird auf dem alten Index.

Nach Änderungen an `wissen/` (neue Aufgabe, Entscheidung, Feature, Welle):

```bash
python3 tools/qmd_wissen.py update          # nur FTS, schnell
python3 tools/qmd_wissen.py aktualisieren    # update + Embeddings (empfohlen nach größeren Änderungen)
```

`aktualisieren` bzw. `embed` lädt beim ersten Mal lokale Modelle (ca. 2 GB) und
kann dauern. Manuell bleibt `update`/`aktualisieren` möglich, z. B. direkt nach
dem Anlegen vieler Dateien oder für Embeddings. Das ist kein Grund, die Suche zu
überspringen: `suche` funktioniert
auch ohne Embeddings; `frage` wird erst mit Embeddings wirklich semantisch.

## Fallback ohne QMD

Ist QMD nicht installiert (Exit 2) oder schlägt ein Modellbefehl fehl:

```bash
rg -n "suchbegriff" wissen/
```

Lies dann nur die Trefferdateien und die relevanten Zeilenfenster. Melde der
Projektleitung, dass QMD fehlt, und verweise auf `bash tools/qmd_setup.sh .`.
Erfinde keine Treffer und behaupte nicht, die Suche sei vollständig, wenn nur
`rg` lief.

## Grenzen

- Nur `wissen/` ist indexiert; Code und `docs/` werden nicht durchsucht.
- `qmd get`/`multi-get` sind zeilennummeriert; nutze `:von:anzahl` oder
  `--von`/`--zeilen` statt `sed`, `head` oder `tail`.
- Der Index ist eine Ableitung, keine Datenquelle. Maßgeblich bleiben die
  Markdown-Dateien in `wissen/`.
- Index-Mutationen (`update`, `embed`) sind Wartung, keine Suche; nicht bei
  jeder Frage neu indizieren.
