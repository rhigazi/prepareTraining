# Wissen & Code-Navigation

Zweck: Zwei getrennte Suchwege — QMD für `wissen/`, Graphify für den Programmiercode; ohne Index gilt `rg` als Fallback.

## Wissen: QMD

- Einstieg über den Skill `qmd-wissenssuche` oder den Wrapper `python3 tools/qmd_wissen.py`.
- `suche "..."` findet exakte Begriffe; `frage $'intent: ...\nlex: ...\nvec: ...'` beantwortet Konzeptfragen.
- Nur die Treffer mit `hole` öffnen (`mehr` liefert den Rest eines Treffers) — nicht ganze Bäume unter `wissen/` lesen.
- Index pflegen: `update` genügt für Textänderungen, `aktualisieren` ergänzt die Embeddings. Vor `suche`/`frage` geschieht das automatisch, sobald sich `wissen/` geändert hat; `--kein-update` bzw. `QMD_AUTO_UPDATE=0` schaltet es ab.
- Fehlt QMD, `rg` als Fallback nutzen (`rg -n "<begriff>" wissen/`) und die Installation mit `bash tools/qmd_setup.sh .` nachholen.

## Code: Graphify

Voraussetzung ist ein vorhandener Graph `graphify-out/graph.json`. Einstieg ist `graphify query "<frage>"` für Architektur- und „wo passiert X?“-Fragen; danach gezielt weiter:

| Befehl | Zweck |
|---|---|
| `graphify def <symbol>` | Definition mit `file:line` |
| `graphify callers` / `graphify importers` | Aufrufer bzw. Importeure |
| `graphify outline <datei>` | Symbole einer Datei statt Volltext |
| `graphify path "A" "B"` / `graphify explain "X"` | Verbindungen bzw. Erklärung eines Knotens |

- Mehrdeutige Symbole mit `FILE:NAME` eingrenzen; in `definitions/` und im Spiegel heißen Symbole gleich — maßgeblich ist der Pfad unter `definitions/`.
- Nach Code-Änderungen `graphify update .` (inkrementell, AST-only) bzw. `bash tools/graphify_setup.sh . --update`.
- Fehlt der Graph, baut ihn `bash tools/graphify_setup.sh .`; `setup.sh` und `start.sh` erledigen das beim Setup und Start automatisch.

## Abgrenzung

Graphify beantwortet Fragen zum Programmiercode, QMD die zum Projektwissen; fehlen Graph oder CLI, greift `rg -n "<begriff>"` als Fallback. Details im Skill `.opencode/skills/graphify/` und in `README.md`.
