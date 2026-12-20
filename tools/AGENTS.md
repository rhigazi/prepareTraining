# Werkzeug-Regeln (Scope: tools/)

Single Source of Truth ist im Dev-Repo `definitions/tools/AGENTS.md`; `tools/AGENTS.md` ist dort der byte-identische Spiegel, den `setup.sh` ins Zielprojekt legt. Jede Abweichung meldet der Drift-Test `definitions/tools/tests/test_verteilung.py::test_t7`. Diese Datei ist reine Werkzeug-Referenz: Rollen, Freigabe-Gate und Projekt-Workflow stehen in der Root-`AGENTS.md`, Abläufe in `docs/agents/`.

## Testbefehl

| Umgebung | Testbefehl |
|---|---|
| Dev-Repo | `python3 -m pytest definitions/tools/tests/ -q` |
| Zielprojekt | `python3 -m pytest tools/tests/ -q` |

Fokussiert mit `-k "<muster>"`.

- (Dev-Repo) Getestet wird die Quelle `definitions/tools/tests/`; die Root-`conftest.py` blendet den Spiegel `tools/tests/` per `collect_ignore` aus, sonst kollektiert pytest dieselben Module zweimal.
- Testdatei-Basisnamen bleiben repo-weit eindeutig: pytest importiert Testmodule über den Basisnamen, ein zweites `test_session.py` in einem anderen Baum bricht die Collection mit `import file mismatch` ab. Neue Werkzeug-Tests entstehen deshalb nur in der Quelle.

## Werkzeuge

| Modul | Zweck |
|---|---|
| `session.py` | Session-Registry, Sperren, Postfach, Unter-Agenten, Übergabe, Arbeitsstatus — CLI für alle Session-Befehle |
| `session_abgleich.py` | Lebendigkeit (PID + Prozess-Startzeit + Boot-ID) und Aufräumen toter Sessions samt ihrer Sperren unter `aufraeumen.lock` |
| `session_master_worker.py` | Master-Worker-Protokoll: Wache, Push, Eskalation, Automationen |
| `pruefe_sperren.py` | Commit-Barriere: blockt Commits mit fremd gesperrten Dateien (Exit `4`), Notfall nur `--force --vermerk` |
| `tagesstart.py` | Startprozedur: Logs auswerten, Session-Log rotieren, Registry bereinigen, Startprompts, `app_url` setzen |
| `fragen.py` | Fragen-Kanal: Fragen, Antworten und Nachträge in Aufgaben-Dateien erkennen (reine Textfunktionen) |
| `telegram_send.py` | Klartext-Meldung über die Telegram Bot API, optional mit `--session`, `--problem`, `--stand`, `--aktion`, `--datei` |
| `qmd_wissen.py` | QMD-Suche im OKF-Bundle: `suche`, `frage`, `hole`, `mehr`, `update`, `aktualisieren`, `info` |
| `qmd_setup.sh` | QMD installieren und den projektlokalen Index einrichten (optional, `QMD_SKIP_INSTALL`/`QMD_SKIP_EMBED`) |
| `graphify_setup.sh` | Code-Graph bauen bzw. mit `--update` inkrementell auffrischen; best effort, `rg` bleibt Fallback |
| `log_rotation.py` | Rotationskern der Wissens-Logs: Parser, Stichtag, Monate, Split, Archivierung, Größenwarnung |
| `log_schema.py` | Schema-Prüfung des Entscheidungslogs: Pflichtfelder und `Ersetzt`-Verweise |
| `neues_projekt.py` | Neues leeres Projekt: `wissen/` auf die OKF-Vorlage zurücksetzen, mit `--ja` nach Backup |

## CLI-Kurzreferenz

Exit-Codes von `session.py`: `0` ok, `1` unerwarteter Fehler, `2` Eingabe/ID/Zustellbarkeit, `3` Aufgabe belegt, `4` Dateikonflikt, `5` fremde Sperre.

| Aufruf | Zweck |
|---|---|
| `python3 tools/session.py claim AUFGABE [--unter ROLLE] [--erneuern] [--ttl SEK]` | Aufgabe sperren; Exit `3` = belegt, `5` = fremde Sperre |
| `python3 tools/session.py release AUFGABE [--ergebnis TEXT]` | Sperre freigeben; Exit `0`, fremde Sperre `5` |
| `python3 tools/session.py datei claim PFAD` / `datei release PFAD` / `datei liste` | Datei-Sperre (A51) für gemeinsam genutzte heiße Dateien; Exit `4` = fremde Sperre |
| `python3 tools/pruefe_sperren.py [--force --vermerk TEXT]` | Commit-Barriere (pre-commit): Exit `4` = fremde Datei-Sperre |
| `python3 tools/session.py postfach lesen` / `postfach quittieren DATEI` | Postfach lesen bzw. Nachricht quittieren |
| `python3 tools/session.py unter ELTERN-ID [--session KIND-ID] [--rolle ROLLE]` | Unter-Agent im Eltern-Eintrag eintragen |
| `python3 tools/session.py frage melden --aufgabe STAMM [--an MASTER]` | offene Fragen dem Master melden |
| `python3 tools/tagesstart.py [--url BASIS] [--uebersicht] [--prompts] [--rotieren-bis TAG]` | Startprozedur; Exit `0` ok, `1` Befund im Bericht, `2` Aufruffehler |
| `python3 tools/telegram_send.py "TEXT" [--session … --problem … --stand … --aktion … --datei …]` | Meldung senden; Exit `0` Erfolg, `1` jeder Fehler |
| `python3 tools/qmd_wissen.py {suche\|frage\|hole\|mehr\|update\|aktualisieren\|info}` | Wissenssuche; Exit `0` ok, `1` QMD-/Projektfehler, `2` nicht installiert |
| `bash tools/graphify_setup.sh [PROJEKT] [--update] [--force]` | Code-Graph; Exit `0` auch ohne CLI, `1` unbekannte Option, `2` Ziel fehlt |

Aufgeräumt wird innerhalb von `session.py`: `start` und `claim` stoßen vorher `session_abgleich.aufraeumen()` an (eigener `aufraeumen.lock`, immer Exit `0`, beim zweiten Lauf „läuft bereits“); einen eigenen Unterbefehl `aufraeumen` gibt es derzeit nicht.

Startprozedur, Registry, Boot-ID und Berichtskette: [docs/agents/tagesstart-sessions.md](../docs/agents/tagesstart-sessions.md).
