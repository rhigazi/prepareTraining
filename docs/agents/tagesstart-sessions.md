# Tagesstart & Sessions

Zweck: Startprozedur, Session-Registry und Berichtskette — `tools/tagesstart.py`, zentrale `app_url`, Detail-Links, Boot-ID nach einem Container-Neustart, Sperren und Postfach.

## Startprozedur

Zuerst startet die Master-Session: `python3 tools/tagesstart.py` liest die Logs aus (letzte Aktivität, laufende und abgebrochene Sessions, offene Aufgaben, Freigaben, Postfach), rotiert das Session-Log nach `wissen/sessions/logs/<datum>.md`, bereinigt die Session-Liste und gibt für jede benötigte Session einen kopierbaren Startprompt aus. Erst danach starten die Worker ihre Sessions.

## App-URL und Links

`python3 tools/tagesstart.py --url <Basis>` schreibt `app_url` zentral in `config.json` (produktiv `/content/config.json`), ohne andere Werte zu verlieren. Datei-Verweise in Meldungen sind Detail-Links der App: `<app_url>/#/detail/<urlencodierter Pfad>`.

## Registry, Sperren, Postfach

- Sperren: `tools/session.py claim <aufgabe>` vor der Arbeit, `release` danach; Unter-Agenten arbeiten unter der Sperre ihrer Arbeitssession und stehen nur in `unter_agenten`.
- Postfach: bei Rundenstart und -ende sowie vor `claim`/`release` prüfen (`tools/session.py postfach`); bei paralleler Arbeit zusätzlich nach jedem Subagenten. Bei Einzel-Session ohne Nachrichten genügen Start und Ende.
- Statusprüfung: Der Master prüft Status, Sperren und Postfach ereignisbasiert nach Abschlussmeldungen oder bei laufenden Sessions spätestens alle 10–15 Minuten statt im 2-Minuten-Takt.
- Bereinigung: tote Einträge und ihre Sperren fallen weg, sobald `start` oder `claim` das eingebettete `session_abgleich.aufraeumen()` ausführen (eigener `aufraeumen.lock`, immer Exit `0`); einen eigenen Unterbefehl `session.py aufraeumen` gibt es derzeit nicht — `start.sh` ruft ihn auf, der Aufruf bleibt Best effort mit Warnung. Untätige lebende Sessions werden als `wartet` markiert und nie beendet. Nach einem Container-Neustart (neue Boot-ID) gelten alte Einträge als tot; laufende Arbeit wird nicht unterbrochen.

## Meldungen

- Telegram nur bei Handlungsbedarf, als einzelne fokussierte Nachricht statt Sammel-Digest: `python3 tools/telegram_send.py --session A54 --problem … --stand … --aktion … --datei aufgaben/….md`.
- Anlässe für eine Meldung: Phasenwechsel, Abschlüsse und Probleme sowie Entscheidungen, die später revidierbar sind. Ohne Handlungsbedarf wird nichts gesendet.
- Berichtskette: Worker melden an die Master-Session; die Master-Session filtert und gibt nur Handlungsbedarf an die Projektleitung weiter. Statusabfragen des Masters bleiben nie unbeantwortet.
