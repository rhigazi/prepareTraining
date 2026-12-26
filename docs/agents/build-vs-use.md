# Build vs. Use — erst prüfen, was es schon gibt

Zweck: Vor größerem Eigenbau oder einer neuen externen Abhängigkeit prüfen, ob eine geeignete bestehende Lösung existiert. So vermeiden wir unnötiges Nachbauen bekannter Lösungen — ohne den Arbeitsfluss für jede kleine Änderung anzuhalten.

## Grundsatz

- **Nicht neu erfinden:** Für neue Bausteine zuerst prüfen, was es an freien/open-source Lösungen, Referenzimplementierungen oder erprobten Mustern gibt.
- **Verhältnismäßig:** Die Prüfung gilt für neue externe Abhängigkeiten und größere Eigenentwicklungen; kleine Helfer, Bugfixes, Doku und Änderungen im vorhandenen Stack brauchen keine eigene Recherche.
- **Zeitbox:** Der Master darf eine kurze Recherche (ca. 10 Minuten) selbst durchführen und das Ergebnis knapp in der Aufgaben-Datei oder im Entscheidungslog festhalten.
- **Entscheidung bei der Projektleitung:** Soll eine neue externe Abhängigkeit eingeführt oder eine größere Komponente eigenentwickelt werden, entscheidet die Projektleitung nach Vorlage der Bewertung.
- **Übernehmen, was sinnvoll ist:** Vollständige Bibliothek nutzen, gezielt Teile/Muster übernehmen oder Eigenbau begründen. Kein Framework, das das Kernproblem nicht löst.
- **Nur freie Quellen/Lizenzen:** Keine bezahlten Dienste/Abos ohne ausdrückliche Freigabe; ToS beachten. Bei GPL/AGPL keine Codeübernahme in unseren Baum ohne ausdrückliche Freigabe.
- **Schlanke Abhängigkeiten:** Keine neue Abhängigkeit ohne Nutzen-, Pflege- und Kompatibilitätsnachweis (Python 3.13, CPU/offline, Zero-Coupling).

## Ablauf

1. **Bedarf & Kriterien (Master):** Baustein/Methode, Zweck, Muss-/Soll-Anforderungen und Ausschlusskriterien benennen.
2. **Kurze Recherche (Master, zeitboxed):** Suchbegriffe, vorhandene Bibliotheken/Referenzen prüfen und Kandidaten sammeln. Bei Bedarf gibt der Master der Projektleitung einen Rechercheauftrag mit konkreten Suchbegriffen.
3. **Bewertung (Master):** Eignung/Abdeckung, Lizenz, Wartungsstand, Python-3.13-/CPU-/Offline-Tauglichkeit, Abhängigkeitslast, Datenkompatibilität, Sicherheit, Integrationsaufwand; ggf. isolierter Trocken-Probe-Lauf.
4. **Entscheidung dokumentieren:** `übernehmen` / `teilweise übernehmen (welche Teile)` / `ablehnen (Eigenbau)` mit Begründung und Risiken in Aufgaben-Datei und/oder `wissen/entscheidungen/log.md`.
5. **Dann erst planen und umsetzen:** TDD-Plan (Red → Green → Refactor); bei Übernahme Integrations-/Lizenznachweis als Test/Audit.

## Wann Pflicht, wann nicht

- **Pflicht:** neue externe Abhängigkeit oder größerer Eigenbau (z. B. Bibliothek/Engine/Framework, neuer Datenloader, Backtest-/Options-/Statistik-Baustein mit erkennbarem Standardisierungspotenzial).
- **Kann entfallen** (kurz in der Aufgabe vermerken): reine Bugfixes, Doku, triviale Änderungen, Experimente mit vorhandenem Stack oder wenn die Projektleitung Eigenbau vorab festlegt.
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
