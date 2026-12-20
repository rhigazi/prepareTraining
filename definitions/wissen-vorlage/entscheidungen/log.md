# Entscheidungslog

Alle Projektentscheidungen, neueste zuerst. `tools/log_schema.py` prüft dieses Schema maschinell (`pruefe_eintrag`, `pruefe_revision`); der Tagesstart ruft die Prüfung nicht auf.

**Überschrift:** exakt `## YYYY-MM-DD: <Kernsatz>` — ISO-Datum und ein nicht leerer Kernsatz, der die Entscheidung in einer Zeile benennt.

**Pflichtfelder** (in beliebiger Reihenfolge, je Zeile mit `- **Feld:** Wert`):

- **Aufgabe:** Link auf die Aufgabe, z. B. `[A58: Log-Archivierung](/aufgaben/a58-log-archivierung.md)` — oder exakt `keine Aufgabe (Projektleitung)`, wenn die Entscheidung keine Aufgabe betrifft.
- **Kontext:** Ausgangslage und Anlass der Entscheidung.
- **Entscheidung:** Was gilt.
- **Begründung:** Warum es so entschieden wurde (`Begruendung` wird ebenfalls akzeptiert).
- **Auswirkung:** Was sich ändert, welche Dateien und Aufgaben betroffen sind.

**Revision:** Ein Eintrag wird nicht umgeschrieben, sondern ersetzt. Der neue Eintrag trägt den Rückverweis `- **Ersetzt:** [YYYY-MM-DD: <Kernsatz>](#<anker>)` auf den Vorgänger. Der alte Eintrag bleibt als Historie stehen: Sein Kerntext bleibt byte-identisch und er endet mit genau einer Statuszeile `- **Ersetzt durch:** [YYYY-MM-DD: <Kernsatz>](#<anker>)` auf den neuen Eintrag. `<anker>` ist der A38-Anker der jeweiligen Überschrift (`erstelle_anker` in `tools/log_rotation.py`).

**Regeln:** Genau ein Eintrag je Entscheidung (kein Sammelabschnitt; Codezäune zählen nicht mit). Der Bestand wird nicht nachträglich umgeschrieben — Korrekturen laufen über eine Revision. Werte dürfen umbrochen werden (Fortsetzungszeilen ohne Feldnamen). Fragment-Links können nach Split/Archiv ins Leere zeigen; stabil bleiben Datum und Kernsatz (QMD).
