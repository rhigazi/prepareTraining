# Verteilung & Spiegel

Zweck: Eine Quelle pro Regeldatei, verteilt über `setup.sh` und geprüft über `bash definitions/verify.sh` sowie die Verteilungs-Tests.

## Quelle und Spiegel

Single Source of Truth ist im Dev-Repo `definitions/` (im verteilten Projekt sind die installierten Dateien selbst die Quelle): `definitions/AGENTS.md` für die Root, `definitions/app/AGENTS.md` bzw. `definitions/tools/AGENTS.md` für die Scopes und `definitions/docs/agents/*.md` für die Detail-Dokumente. Im Repo liegen byte-identische Spiegel (`AGENTS.md`, `tools/AGENTS.md`, `docs/agents/*.md`); bearbeitet wird ausschließlich die Quelle, gespiegelt per `cp`, verteilt per `setup.sh`.

## setup.sh

`bash definitions/setup.sh <ziel>` installiert Regeln, Subagenten, Werkzeuge und die App in ein Projekt; Abschnitt `1b` verteilt `docs/agents/`.

- Ohne `--force` gilt Bestandsschutz (Löschschutz): vorhandene Dateien bleiben unangetastet, nur Fehlendes wird angelegt — es wird nie etwas gelöscht.
- Mit `--force` werden die verteilten Dateien überschrieben; der markierte `.gitignore`-Block (Session-Laufzeitdateien, erkennbar an seinen Markern) ist der einzige Bereich, der dabei neu geschrieben wird — alles außerhalb bleibt byte-identisch.
- `bash definitions/verify.sh <ziel>` prüft Vollständigkeit und Funktion des Ziels (Dateien, Subagenten, CLI-Smoke, App-Suite), aber keinen Byte-Drift; fehlende `docs/agents/*.md` meldet es als Warnung und der Exit bleibt 0. Drift zeigen `cmp` bzw. die Drift-Tests.

## Prüfungen

- `bash definitions/verify.sh .` prüft das Definitions-Repo selbst; der Exit-Code ist das Ergebnis.
- Die Drift-Tests laufen mit `python3 -m pytest definitions/app/tests/ -q`, u. a. auf Byte-Gleichheit von Spiegel und Detail-Dokumenten.
- Neue Regeldateien immer an drei Stellen: Quelle unter `definitions/`, Spiegel im Repo, Verteilung in `setup.sh` samt Eintrag in `verify.sh`.
