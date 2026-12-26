# Aufgaben-Lebenszyklus

Zweck: Der Weg einer Aufgabe von der Wahrnehmung bis zum Abschluss — Kennung und Dateiname, Sofort-Push, ein Freigabe-Gate (Welle optional), risikobasierte Umsetzung, gebündelte Status- und OKF-Pflege.

## Risikostufen und Rollen

| Stufe | Merkmale | Ablauf |
|---|---|---|
| Klein | Doku-/Regelkorrektur oder triviale Änderung, meist eine Datei | Eine Session erledigt alles; der Master darf direkt umsetzen; kein separater Plan, kein Reviewer/Tester |
| Mittel | abgegrenzte Änderung mit fokussierten Tests | Eine Arbeitssession erledigt Umsetzung, Tests und knappe Doku end-to-end; Reviewer nur auf Bedarf |
| Groß/riskant | geteilte Werkzeuge, Geld-/Risikologik, öffentliche API, Schema- oder Sicherheitsänderungen | Granularer TDD-Plan, Umsetzung, unabhängiger Reviewer, Tester; Doku gebündelt am Ende |

Subagenten sind kein Pflicht-Relais: Der `coder` arbeitet standardmäßig end-to-end; `planner`, `reviewer`, `tester` und `documenter` werden nur nach Risikostufe oder für echte Parallelität eingesetzt.

## Ablauf

1. **Wahrnehmen:** Signal `neu` in der App plus `git status` und `wissen/aufgaben/` (Dateiname ohne `aNN-`/`aNN.NNN`-Präfix, `task_status: offen`, `owner: ai`).
2. **Annehmen:** Kennung `A<N>` vergeben, den Titel sofort auf `A<N>: <Titel>` setzen und die Datei auf `a<N>-<slug>.md` umbenennen. Aufgabe und Index-Eintrag danach sofort committen und pushen (**Sofort-Push**), damit ein Container- oder Sitzungs-Reset nichts verliert.
3. **Build vs. Use (nur bei Bedarf):** Pflicht bei neuer externer Abhängigkeit oder größerem Eigenbau; der Master darf eine kurze zeitboxed Recherche selbst machen (siehe [build-vs-use.md](build-vs-use.md)). Bei kleinen/mittleren Aufgaben mit vorhandenem Stack entfällt der Schritt.
4. **Planen:** Klein ohne separaten Plan; mittel mit knapper Test-/Akzeptanzliste direkt in der Aufgaben-Datei (durch die Arbeitssession, kein eigener `planner`-Lauf); groß/riskant mit granularer TDD-Planung durch `planner`.
5. **Gate prüfen:** Umsetzung erst nach Freigabe (siehe unten).
6. **Umsetzen und abschließen:** Eine Arbeitssession führt Umsetzung, fokussierte Tests und Ergebnis-/OKF-Doku durch. Bei groß/riskanten Aufgaben kommen Reviewer und Tester vor Abschluss dazu; kritische Befunde gehen als Rücklauf an die Umsetzung. Nach grünem Aufgaben-Gate wird committet, gepusht und auf `zur Abnahme` gesetzt; die nächste Aufgabe startet ohne Wartezeit auf einen Gesamtlauf.

## Kennung, Titel, Dateiname

- Hauptaufgabe: `A<N>` im Titel, Datei `a<N>-<slug>.md`.
- Unter-Aufgabe (A34): `A{xxx}.{uuu}` im Titel mit drei Ziffern `001`–`999`, Datei `a{xxx}.{uuu}-<slug>.md`; genau eine Ebene, keine Unter-Unter-Aufgaben.
- Die Unter-Kennung vergibt die App beim Anlegen (kleinste freie Nummer); die KI ändert sie nicht und entfernt ein mitgegebenes Präfix (idempotent, kein Doppelpräfix).

## Freigabe (ein Gate, Welle optional)

Freigabe setzt ausschließlich die Projektleitung — über die App (`POST /api/freigabe`; der KI-Weg `POST /api/meta` scheitert mit `403`) oder ausdrücklich im Chat. Im Chat-Fall trägt die Master-Session `freigabe: true` ein und protokolliert die Freigabe.

- Gültig ist nur der exakte Wert `freigabe: true`; fehlt das Feld oder weicht es ab, ist die Aufgabe **nicht freigegeben** (fail-closed).
- Die Aufgaben-Freigabe ist das einzige Pflicht-Gate. Vor der Beauftragung prüft die Master-Session `freigabe: true` in der Aufgaben-Datei.
- Wellen sind optional: Eine Wellen-Freigabe kann alle zugeordneten Aufgaben auf einmal freigeben, ist aber kein zweites Pflichtgate; ein Entzug sperrt nur weitere Beauftragungen.
- Unter-Aufgaben haben ihre eigene Freigabe; die Eltern-Freigabe ist keine Sammelfreigabe.
- Beispiele: A28 (Aufgaben-Gate), A34 (Unter-Aufgaben).

## Arbeitsstatus `aktuell:`

Status nur bei Annahme, Start, Blockade und Abschluss fortschreiben — kein Mikro-Update bei jedem Phasenwechsel. Dann `task_status`, `phase` und `aktuell: "<Rolle>: <Text>"` (Beispiel: `coder: Umsetzung Paket 2`) setzen; bei Abschluss wird `aktuell` geleert. Gültige Rollen: `planner`, `coder`, `reviewer`, `tester`, `documenter`, `PM` — case-insensitiv, mit den Aliassen planer, review, doku, projektmanager und projektleitung. Die App zeigt den Wert als Arbeitsstatus in Übersicht und Detail.

## Aufgaben-Gate und Gesamtlauf

Jede Aufgabe wird für sich geprüft und abgeschlossen; ein vollständiger Gesamtlauf ist kein Pflicht-Gate und blockiert keine anderen Aufgaben.

- **Aufgaben-Gate:** fokussierte TDD-Tests der Aufgabe und direkt betroffene Nachbartests — besonders bei geteilten Werkzeugen und Fixtures wie `verify.sh`, `setup.sh`, `session.py` und `tagesstart.py`. Bei großen/riskanten Aufgaben zusätzlich Review ohne kritische Befunde; OKF-Doku gebündelt am Aufgabenende. Danach Commit und Push (ein Abschluss-Commit je Aufgabe, ein Abnahme-Commit; Zwischenstände nur zur Sicherung), `task_status: zur Abnahme` und Claim freigeben.
- **Gesamtlauf:** Root-Suite und `bash definitions/verify.sh .` laufen nur auf ausdrücklichen Auftrag bzw. bei Bedarf (z. B. vor einer Abgabe oder am Meilenstein), im Hintergrund oder parallel zu anderer Arbeit. Im Alltag genügt der passende Testring der Aufgabe.
- **Rote Befunde:** Ein roter Gesamtlauf wird als eigene Nacharbeit geführt und behoben; bereits einzeln abgeschlossene Aufgaben bleiben gemerkt und werden nicht zurückgesetzt, solange der Befund sie nicht betrifft.

## Tagesplan (Master)

Der Tagesplan ist das operative Steuerinstrument des Masters, wenn mehrere Sessions oder Aufgaben parallel laufen: eine Quelle für Reihenfolge, Abhängigkeiten, Parallelität und Gates des Tages. Bei Einzelstrang ohne Parallelität genügt die Aufgabenliste; der Tagesplan kann dann entfallen. Die Aufgaben-Datei bleibt die fachliche Quelle (Pakete, Testfälle, Akzeptanzkriterien); der Plan nennt Schritt und Verweis, nie deren Inhalt.

- **Datei:** `wissen/sessions/tagesplan.md` mit OKF-Frontmatter (`type: Tagesplan`, `stand`) und Tagesschnitten `## YYYY-MM-DD`, neuester oben; die Datei ist rolling, die Historie liegt im Git.
- **Tagesschnitt:** eine Tabelle mit neun Spalten `#` · `Schritt` · `Aufgabe` · `Rolle/Session` · `Abhängig von` · `Parallel mit` · `Gate` · `Status` · `Notiz`; `Status` ist genau einer aus `offen`, `läuft`, `wartet`, `erledigt`, `blockiert`.
- **Abhängigkeiten:** nur auf frühere Nummern desselben Tagesschnitts; was außerhalb des Tages liegt, steht als `extern: <Grund>` (z. B. `extern: A50-Merge in main`) und zählt als offen. `Parallel mit` benennt den Partner ausdrücklich, auch innerhalb einer Aufgabe.
- **Pflegepflicht:** Der Master aktualisiert den Plan im selben Zug wie Annahme, Beauftragung, Phasenwechsel, Abschluss, Blockade und Tagesstart. Nur der Master schreibt den Tagesplan; Worker führen weiterhin nur `aktuell` in ihrer Aufgabe und ändern den Plan nie.
- **Belege und Gates:** `erledigt` nur mit Beleg (Commit oder Befund) in der Notiz; ein Gate-Konflikt — ein `läuft`-Schritt ohne `freigabe: true` in der Aufgabe — ist ein Fehler, keine Warnung.
- **Darstellung in der App:** Tagesplan-Block und SVG-Abhängigkeitsdiagramm werden automatisch aus der Tabelle erzeugt (Knoten = Schritte, Pfeile = `Abhängig von`, gestrichelte Linien = `Parallel mit`); es gibt keine separate Diagrammpflege. Änderungen an Schritten, Abhängigkeiten oder Status erfolgen ausschließlich im Tagesplan, das Diagramm folgt beim nächsten Laden.
- **Prüfen und steuern:** `python3 tools/tagesplan.py pruefen` validiert Datei, Nummernkreis, Aufgaben-Verweise, Abhängigkeiten und Gates (Exit `0`/`1`); `python3 tools/tagesplan.py naechster` liefert den ersten startbaren Schritt und bei Blockade den Grund. Beide nehmen `--tag YYYY-MM-DD` und `--json` für App und Werkzeuge.

Kurzregeln stehen in der Root-`AGENTS.md`; die Dokumentationspflichten in [okf-pflege.md](okf-pflege.md).
