# Aufgaben-Lebenszyklus

Zweck: Der Weg einer Aufgabe von der Wahrnehmung bis zum Abschluss — Kennung und Dateiname, Sofort-Push, Freigabe- und Wellen-Gate (UND-Regel), Entzug, Schreibgrenze der KI und der Arbeitsstatus `aktuell:`.

## Ablauf

1. **Wahrnehmen:** Signal `neu` in der App plus `git status` und `wissen/aufgaben/` (Dateiname ohne `aNN-`/`aNN.NNN`-Präfix, `task_status: offen`, `owner: ai`).
2. **Annehmen:** Kennung `A<N>` vergeben, den Titel sofort auf `A<N>: <Titel>` setzen und die Datei auf `a<N>-<slug>.md` umbenennen. Aufgabe und Index-Eintrag danach sofort committen und pushen (**Sofort-Push**), damit ein Container- oder Sitzungs-Reset nichts verliert.
3. **Build vs. Use (vor der Planung):** Für neue Komponenten/Methoden gibt der Master der Projektleitung einen Rechercheauftrag (Bedarf, Muss-Kriterien, Suchbegriffe); erst nach dokumentierter Entscheidung (`übernehmen` / `teilweise übernehmen` / `ablehnen`) wird geplant. Details in [build-vs-use.md](build-vs-use.md).
4. **Planen:** Der `planner` zerlegt nach TDD; die Aufgabe erhält den Status `geplant`.
5. **Gate prüfen:** Umsetzung erst nach Freigabe (siehe unten).
6. **Umsetzen und einzeln abschließen:** `coder` → `reviewer` → `tester` (fokussierte Tests + direkt betroffene Nachbartests) → `documenter`; kritische Befunde gehen als Rücklauf an den `coder`. Nach grünem Aufgaben-Gate wird committet, gepusht und auf `zur Abnahme` gesetzt; die nächste Aufgabe startet ohne Wartezeit auf einen Gesamtlauf.

## Kennung, Titel, Dateiname

- Hauptaufgabe: `A<N>` im Titel, Datei `a<N>-<slug>.md`.
- Unter-Aufgabe (A34): `A{xxx}.{uuu}` im Titel mit drei Ziffern `001`–`999`, Datei `a{xxx}.{uuu}-<slug>.md`; genau eine Ebene, keine Unter-Unter-Aufgaben.
- Die Unter-Kennung vergibt die App beim Anlegen (kleinste freie Nummer); die KI ändert sie nicht und entfernt ein mitgegebenes Präfix (idempotent, kein Doppelpräfix).

## Freigabe- und Wellen-Gate (UND-Regel)

Freigabe setzt ausschließlich die Projektleitung — über die App (`POST /api/freigabe`; der KI-Weg `POST /api/meta` scheitert mit `403`) oder ausdrücklich im Chat. Im Chat-Fall trägt die Master-Session `freigabe: true` ein und protokolliert die Freigabe.

- Gültig ist nur der exakte Wert `freigabe: true`; fehlt das Feld oder weicht es ab, ist die Aufgabe **nicht freigegeben** (fail-closed).
- Vor der Beauftragung eines `coder` prüft die Master-Session beide Gates: Aufgabe **und** – falls eine zugeordnet ist – Welle. Ohne Wellen-Zuordnung genügt die Aufgaben-Freigabe.
- Die Wellen-Freigabe ist der letzte Auslöser: Sie startet die Umsetzung aller zugeordneten, bereits freigegebenen Aufgaben.
- Ein Entzug bricht keine laufende Umsetzung ab, sperrt aber weitere Beauftragungen; über den Rücklauf entscheidet die Master-Session.
- Unter-Aufgaben haben ihre eigene Freigabe; die Eltern-Freigabe ist keine Sammelfreigabe.
- Beispiele: A28 (Aufgaben-Gate), A29 (Entzug), A34 (Unter-Aufgaben).

## Arbeitsstatus `aktuell:`

Bei jeder Beauftragung und jedem Phasenwechsel sofort `task_status`, `phase` und `aktuell: "<Rolle>: <Text>"` in der Aufgaben-Datei fortschreiben (Beispiel: `coder: Umsetzung Paket 2`); bei Abschluss wird `aktuell` geleert. Gültige Rollen: `planner`, `coder`, `reviewer`, `tester`, `documenter`, `PM` — case-insensitiv, mit den Aliassen planer, review, doku, projektmanager und projektleitung. Die App zeigt den Wert als Arbeitsstatus in Übersicht und Detail.

## Aufgaben-Gate und Gesamtlauf
Jede Aufgabe wird für sich geprüft und abgeschlossen; ein vollständiger Gesamtlauf ist kein Pflicht-Gate und blockiert keine anderen Aufgaben.

- **Aufgaben-Gate:** fokussierte TDD-Tests der Aufgabe, direkt betroffene Nachbartests — besonders bei geteilten Werkzeugen und Fixtures wie `verify.sh`, `setup.sh`, `session.py` und `tagesstart.py` —, Review ohne kritische Befunde, Doku in Aufgabe und OKF, Commit und Push je Aufgabe. Danach `task_status: zur Abnahme` und Claim freigeben.
- **Gesamtlauf:** Root-Suite und `bash definitions/verify.sh .` laufen nur auf ausdrücklichen Auftrag bzw. bei Bedarf (z. B. vor einer Abgabe oder am Meilenstein), im Hintergrund oder parallel zu anderer Arbeit. Im Alltag genügt der passende Testring der Aufgabe.
- **Rote Befunde:** Ein roter Gesamtlauf wird als eigene Nacharbeit geführt und behoben; bereits einzeln abgeschlossene Aufgaben bleiben gemerkt und werden nicht zurückgesetzt, solange der Befund sie nicht betrifft.

## Tagesplan (Master)

Der Tagesplan ist das operative Steuerinstrument des Masters: eine Quelle für Reihenfolge, Abhängigkeiten, Parallelität und Gates des Tages. Die Aufgaben-Datei bleibt die fachliche Quelle (Pakete, Testfälle, Akzeptanzkriterien); der Plan nennt Schritt und Verweis, nie deren Inhalt.

- **Datei:** `wissen/sessions/tagesplan.md` mit OKF-Frontmatter (`type: Tagesplan`, `stand`) und Tagesschnitten `## YYYY-MM-DD`, neuester oben; die Datei ist rolling, die Historie liegt im Git.
- **Tagesschnitt:** eine Tabelle mit neun Spalten `#` · `Schritt` · `Aufgabe` · `Rolle/Session` · `Abhängig von` · `Parallel mit` · `Gate` · `Status` · `Notiz`; `Status` ist genau einer aus `offen`, `läuft`, `wartet`, `erledigt`, `blockiert`.
- **Abhängigkeiten:** nur auf frühere Nummern desselben Tagesschnitts; was außerhalb des Tages liegt, steht als `extern: <Grund>` (z. B. `extern: A50-Merge in main`) und zählt als offen. `Parallel mit` benennt den Partner ausdrücklich, auch innerhalb einer Aufgabe.
- **Pflegepflicht:** Der Master aktualisiert den Plan im selben Zug wie Annahme, Beauftragung, Phasenwechsel, Abschluss, Blockade und Tagesstart. Nur der Master schreibt den Tagesplan; Worker führen weiterhin nur `aktuell` in ihrer Aufgabe und ändern den Plan nie.
- **Belege und Gates:** `erledigt` nur mit Beleg (Commit oder Befund) in der Notiz; ein Gate-Konflikt — ein `läuft`-Schritt ohne `freigabe: true` in Aufgabe oder Welle — ist ein Fehler, keine Warnung.
- **Darstellung in der App:** Tagesplan-Block und SVG-Abhängigkeitsdiagramm werden automatisch aus der Tabelle erzeugt (Knoten = Schritte, Pfeile = `Abhängig von`, gestrichelte Linien = `Parallel mit`); es gibt keine separate Diagrammpflege. Änderungen an Schritten, Abhängigkeiten oder Status erfolgen ausschließlich im Tagesplan, das Diagramm folgt beim nächsten Laden.
- **Prüfen und steuern:** `python3 tools/tagesplan.py pruefen` validiert Datei, Nummernkreis, Aufgaben-Verweise, Abhängigkeiten und Gates (Exit `0`/`1`); `python3 tools/tagesplan.py naechster` liefert den ersten startbaren Schritt und bei Blockade den Grund. Beide nehmen `--tag YYYY-MM-DD` und `--json` für App und Werkzeuge.

Kurzregeln stehen in der Root-`AGENTS.md`; die Dokumentationspflichten in [okf-pflege.md](okf-pflege.md).
