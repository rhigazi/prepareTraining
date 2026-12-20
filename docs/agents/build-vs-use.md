# Build vs. Use — erst prüfen, was es schon gibt

Zweck: Vor jeder neuen Komponente oder Methode prüfen, ob eine geeignete bestehende Lösung existiert. Der Master formuliert den Rechercheauftrag; die Projektleitung sucht; erst nach dokumentierter Entscheidung wird geplant und gebaut. So vermeiden wir unnötiges Nachbauen bekannter Lösungen — ohne blind Abhängigkeiten einzuführen.

## Grundsatz

- **Nicht neu erfinden:** Für neue Bausteine zuerst prüfen, was es an freien/open-source Lösungen, Referenzimplementierungen oder erprobten Mustern gibt.
- **Rollen:** Der Master sagt der Projektleitung, **wonach** sie suchen soll (Bedarf, Muss-Kriterien, Suchbegriffe). Die Projektleitung sucht und meldet Kandidaten. Der Master bewertet und schlägt die Entscheidung vor; die Projektleitung entscheidet bzw. genehmigt.
- **Erst entscheiden, dann bauen:** Planung und Umsetzung starten erst nach der dokumentierten Build-vs.-Use-Entscheidung.
- **Übernehmen, was sinnvoll ist:** Vollständige Bibliothek nutzen, gezielt Teile/Muster übernehmen oder Eigenbau begründen. Kein Framework, das das Kernproblem (z. B. Multi-Leg-Optionen, IV/Greeks) doch nicht löst.
- **Nur freie Quellen/Lizenzen:** Keine bezahlten Dienste/Abos ohne ausdrückliche Freigabe; ToS beachten.
- **Lizenzen ernst nehmen:** Bei GPL/AGPL keine Codeübernahme in unserem Baum ohne ausdrückliche Freigabe; Muster/Ideen/Verhalten dürfen als Referenz dienen.
- **Schlanke Abhängigkeiten:** Keine neue Abhängigkeit ohne Nutzen-, Pflege- und Kompatibilitätsnachweis (Python 3.13, CPU/offline, Zero-Coupling).

## Ablauf

1. **Bedarf & Kriterien (Master):** Baustein/Methode, Zweck, Muss-/Soll-Anforderungen, Ausschlusskriterien benennen.
2. **Rechercheauftrag (Master → Projektleitung):** konkrete Suchbegriffe, Repo-/Doku-Hinweise, Prüfkriterien (siehe Vorlage).
3. **Sichtung (Projektleitung):** passende Kandidaten, Alternativen und ggf. „nichts Brauchbares gefunden“ zurückmelden.
4. **Bewertung (Master):** Eignung/Abdeckung, Lizenz, Wartungsstand/Reife, Python-3.13-/CPU-/Offline-Tauglichkeit, Abhängigkeitslast, Datenkompatibilität, Sicherheit, Integrationsaufwand; ggf. isolierter Trocken-Probe-Lauf.
5. **Entscheidung dokumentieren:** `übernehmen` / `teilweise übernehmen (welche Teile)` / `ablehnen (Eigenbau)` mit Begründung und Risiken in Aufgaben-Datei und/oder `wissen/entscheidungen/log.md`.
6. **Dann erst planen und umsetzen:** TDD-Plan (Red → Green → Refactor); bei Übernahme Integrations-/Lizenznachweis als Test/Audit.

## Wann Pflicht, wann nicht

- **Pflicht:** neue Bausteine/Methoden mit erkennbarem Standardisierungspotenzial, z. B. Backtesting/Simulation, Optionsbewertung/Greeks, Statistik/Bootstrap, Datenloader/Parser, Validierung, Kalender/Zeitzonen, Reporting/Charts, Orchestrierung.
- **Kann entfallen** (kurz in der Aufgabe vermerken): reine Bugfixes, Doku, triviale Änderungen oder wenn die Projektleitung Eigenbau vorab ausdrücklich festlegt.
- **Immer:** Bei Abweichung von der Regel den Grund kurz festhalten.

## Vorlage für den Rechercheauftrag

```markdown
**Baustein:** <kurzer Name>
**Zweck im Projekt:** <1–2 Sätze>
**Muss-Anforderungen:** <z. B. Multi-Leg-Optionen, Point-in-Time, offline/CPU, Python 3.13>
**Soll-Anforderungen:** <z. B. deterministisch, Journal, Tests>
**Suchbegriffe:** `<begriff 1>`, `<begriff 2>`, ...
**Ausschluss:** bezahlte Dienste, Scraping gegen ToS, ungepflegte/kommerzielle Zwänge
**Bewertungskriterien:** Lizenz, Wartung/Reife, Python-3.13-Kompatibilität, Abhängigkeitslast, Abdeckung des Kernproblems, Data-Feed-Kompatibilität, Test-/Audit-Nutzen
**Erwartete Rückmeldung:** Kandidaten mit Repo/Doku + kurze Einschätzung oder „nichts Brauchbares gefunden“
```

## Rote Flaggen

- Framework deckt den Kern nicht ab (z. B. keine Multi-Leg-Optionen/Greeks/Expiry-Logik) und müsste komplett umbaut werden.
- Copyleft-Lizenz (GPL/AGPL) oder unklare Lizenz.
- Alter Release-Stand/kaum Wartung oder Python-3.13-Kompatibilität unbekannt.
- Schwere transitive Abhängigkeiten (z. B. numba/Compile-Ketten) oder Online-/Cloud-Zwang.
- Versteckte Lookahead-/State-Annahmen, die nicht testbar sind.
