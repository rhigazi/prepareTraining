"""Schema-Prüfung für das Entscheidungslog (A58 P10).

Ein Eintrag besteht aus der Überschrift ``## YYYY-MM-DD: <Kernsatz>`` und fünf
Pflichtfeldern: Aufgabe (Link oder exakt ``keine Aufgabe (Projektleitung)``),
Kontext, Entscheidung, Begründung (tolerant auch ``Begruendung``) und
Auswirkung. Die Reihenfolge der Feldzeilen ist frei, ein führendes ``- `` ist
erlaubt.

Revision: Der neue Eintrag trägt genau einen ``Ersetzt:``-Verweis auf den
Vorgänger; der alte Eintrag bleibt als Historie stehen, sein Kerntext bleibt
byte-identisch und er endet mit genau einer Statuszeile ``Ersetzt durch:`` auf
den neuen Eintrag. Beide Verweise sind A38-Links auf die jeweilige Überschrift
(``log_rotation.erstelle_anker``).

Codezäune (```/~~~) sind Doku: Feldzeilen, Überschriften und Statuszeilen darin
zählen nicht – sonst fände ein Beispiel im Zaun ein fehlendes Pflichtfeld.

Das Modul schreibt nichts und prüft nur auf Anforderung (Tests, Review) – der
Tagesstart ruft es nicht auf, damit der Altbestand nicht dauerhaft mahnt.
"""

import re
from datetime import date

from log_rotation import erstelle_anker

AUFGABE_FALLBACK = "keine Aufgabe (Projektleitung)"

_PFLICHTFELDER = (
    ("Aufgabe", ("aufgabe",)),
    ("Kontext", ("kontext",)),
    ("Entscheidung", ("entscheidung",)),
    ("Begründung", ("begründung", "begruendung")),
    ("Auswirkung", ("auswirkung",)),
)

_ZEILE = re.compile(r"[^\n]*\n|[^\n]+")
_UEBERSCHRIFT = re.compile(
    r"^## (?P<datum>\d{4}-\d{2}-\d{2}):\s+(?P<kernsatz>\S.*)$"
)
_UEBERSCHRIFT_BELIEBIG = re.compile(r"^#{1,6}\s")
_ENTSCHEIDUNGS_H2 = re.compile(r"^## \d{4}-\d{2}-\d{2}:")
_FELD = re.compile(r"^\s*(?:[-*]\s+)?\*\*(?P<name>[^*:]+):\*\*\s*(?P<wert>.*)$")
_VERWEIS = re.compile(
    r"^\s*(?:[-*]\s+)?\*\*(?P<name>[^*:]+):\*\*\s*"
    r"\[(?P<text>[^\]]+)\]\(#(?P<anker>[^)]+)\)\s*$"
)
_LINK = re.compile(r"^\[[^\]]+\]\([^)]+\)$")


def _zeilen(text):
    """Zerlegt nur an ``\\n`` – ``\\r`` und sonstige Zeichen bleiben unangetastet."""
    return _ZEILE.findall(text)


def _kopfzeile(abschnitt):
    """Erste nicht-leere Zeile des Eintrags (die Überschrift) oder ``""``."""
    return next((z.strip() for z in _zeilen(abschnitt) if z.strip()), "")


def _zaun_zustand(zeile, offen):
    """Zaun-Zustand nach einer Zeile; die Markerart (```/~~~) wird gemerkt.

    Ein Zaun öffnet mit einer Zeile, die mit ``` oder ~~~ beginnt, und schließt
    nur mit einer Zeile derselben Markerart, die ausschließlich aus Markern
    besteht. Ein Backtick-Zaun öffnet nicht, wenn nach dem Marker-Lauf noch ein
    Backtick folgt (CommonMark: kein Backtick im Info-String) – `` ```code``` ``
    ist Inline-Code.
    """
    gestrippt = zeile.strip()
    if offen is None:
        if gestrippt.startswith("```"):
            return None if "`" in gestrippt.lstrip("`") else "```"
        if gestrippt.startswith("~~~"):
            return "~~~"
        return None
    if gestrippt.startswith(offen) and not gestrippt.strip(offen[0]):
        return None
    return offen


def _aktive_zeilen(text):
    """Zeilen außerhalb von Codezäunen; ``\\r`` und ``\\n`` bleiben unangetastet."""
    zaun = None
    for zeile in _zeilen(text):
        vorher = zaun
        zaun = _zaun_zustand(zeile, zaun)
        if vorher is None and zaun is None:
            yield zeile


def _ueberschrift(abschnitt):
    """Treffer der Form ``## YYYY-MM-DD: <Kernsatz>`` oder ``None``."""
    return _UEBERSCHRIFT.match(_kopfzeile(abschnitt))


def _felder(abschnitt):
    """Feldzeilen als ``(normalisierter Name, Inhalt)`` in Dateireihenfolge.

    Ein leerer Wert nach dem Feldnamen gilt als Inhalt, wenn die Folgezeile
    weder Feldzeile noch leer ist (umgebrochener Fließtext). Zeilen in
    Codezäunen sind Doku und zählen nicht.
    """
    ergebnis = []
    zeilen = list(_aktive_zeilen(abschnitt))
    for nummer, zeile in enumerate(zeilen):
        treffer = _FELD.match(zeile.rstrip("\r\n"))
        if treffer is None:
            continue
        wert = treffer["wert"].strip()
        if not wert and nummer + 1 < len(zeilen):
            folge = zeilen[nummer + 1].rstrip("\r\n")
            if folge.strip() and _FELD.match(folge) is None:
                wert = folge.strip()
        ergebnis.append((treffer["name"].strip().lower(), wert))
    return ergebnis


def _verweise(abschnitt, feldname):
    """Alle Verweiszeilen des Felds ``feldname`` als Treffer-Objekte."""
    ergebnis = []
    for zeile in _aktive_zeilen(abschnitt):
        treffer = _VERWEIS.match(zeile.rstrip("\r\n"))
        if treffer is not None and treffer["name"].strip().lower() == feldname:
            ergebnis.append(treffer)
    return ergebnis


def _titel(ueberschrift):
    """Überschriftentext ohne ``## `` – die Beschriftung eines A38-Links."""
    return f"{ueberschrift['datum']}: {ueberschrift['kernsatz']}"


def _eintragsgrenze(abschnitt):
    """Zeilennummer der ersten weiteren Überschrift nach der Kopfzeile.

    ``None`` heißt: genau ein Eintrag. Überschriften in Codezäunen sind Doku.
    """
    zaun = None
    kopf_gesehen = False
    for nummer, zeile in enumerate(_zeilen(abschnitt)):
        vorher = zaun
        zaun = _zaun_zustand(zeile, zaun)
        if vorher is not None or zaun is not None:
            continue
        gestrippt = zeile.strip()
        if not gestrippt:
            continue
        if not kopf_gesehen:
            kopf_gesehen = True
            continue
        if _UEBERSCHRIFT_BELIEBIG.match(gestrippt):
            return nummer
    return None


def pruefe_eintrag(abschnitt):
    """Prüft Überschrift und Pflichtfelder eines Eintrags; leer = gültig.

    Der Abschnitt darf nur einen Eintrag enthalten. Steht danach eine weitere
    Überschrift, wird das gemeldet und nur der erste Eintrag geprüft – so
    maskiert ein zweiter Eintrag kein fehlendes Feld des ersten.
    """
    if not isinstance(abschnitt, str) or not abschnitt.strip():
        return ["Eintrag ist leer"]

    meldungen = []
    zeilen = _zeilen(abschnitt)
    grenze = _eintragsgrenze(abschnitt)
    if grenze is not None:
        meldungen.append(
            "Abschnitt enthält mehr als einen Eintrag "
            f"(weitere Überschrift: `{zeilen[grenze].strip()}`)"
        )
        abschnitt = "".join(zeilen[:grenze])

    ueberschrift = _ueberschrift(abschnitt)
    if ueberschrift is None:
        meldungen.append("Überschrift fehlt oder ist nicht `## YYYY-MM-DD: <Kernsatz>`")
    else:
        try:
            date.fromisoformat(ueberschrift["datum"])
        except ValueError:
            meldungen.append(
                f"Überschrift: `{ueberschrift['datum']}` ist kein gültiges Datum"
            )

    felder = _felder(abschnitt)
    for name, aliase in _PFLICHTFELDER:
        if not any(feld in aliase and wert for feld, wert in felder):
            meldungen.append(f"Pflichtfeld fehlt: **{name}:**")

    aufgaben = [wert for feld, wert in felder if feld == "aufgabe" and wert]
    if aufgaben and aufgaben[0] != AUFGABE_FALLBACK and _LINK.match(aufgaben[0]) is None:
        meldungen.append(
            "**Aufgabe:** erwartet einen Link oder exakt "
            f"`{AUFGABE_FALLBACK}`"
        )
    return meldungen


def ist_revision(abschnitt):
    """Wahr, wenn der Eintrag einen ``Ersetzt:``-Verweis trägt (der Nachfolger).

    Der Vorgänger trägt stattdessen die Statuszeile ``Ersetzt durch:``.
    """
    return any(feld == "ersetzt" and wert for feld, wert in _felder(abschnitt))


ist_ersatz = ist_revision


def kerntext(abschnitt):
    """Alter Eintrag ohne die angehängte ``Ersetzt durch:``-Statuszeile.

    Entfernt genau die Statuszeile und die Trennzeile davor; der restliche Text
    bleibt ansonsten unverändert (inklusive ``\\r``-Zeilenenden). Die
    Byte-Gleichheit mit der Vor-Revision-Fassung ist damit nur gegenüber einer
    Kopie vor der Revision belegt, nicht durch diese Funktion selbst.
    """
    zeilen = _zeilen(abschnitt)
    for nummer in range(len(zeilen) - 1, -1, -1):
        if not zeilen[nummer].strip():
            continue
        treffer = _VERWEIS.match(zeilen[nummer].rstrip("\r\n"))
        if treffer is None or treffer["name"].strip().lower() != "ersetzt durch":
            return abschnitt
        del zeilen[nummer]
        if nummer and not zeilen[nummer - 1].strip():
            del zeilen[nummer - 1]
        return "".join(zeilen)
    return abschnitt


def _zeigt_auf(verweis, ueberschrift):
    """Wahr, wenn der Verweis Beschriftung und A38-Anker der Überschrift trifft.

    Der App-Anker darf einen ``-N``-Zusatz für doppelte Titel tragen.
    """
    titel = _titel(ueberschrift)
    if verweis["text"].strip() != titel:
        return False
    anker = verweis["anker"]
    basis = erstelle_anker(titel)
    return anker == basis or re.match(rf"^{re.escape(basis)}-\d+$", anker) is not None


def _endet_mit_statuszeile(abschnitt):
    zeichen = [z for z in _aktive_zeilen(abschnitt) if z.strip()]
    if not zeichen:
        return False
    treffer = _VERWEIS.match(zeichen[-1].rstrip("\r\n"))
    return treffer is not None and treffer["name"].strip().lower() == "ersetzt durch"


def pruefe_revision(alter_eintrag, neuer_eintrag):
    """Prüft ein Revisionspaar (alter, neuer Eintrag); leer = gültig.

    Die Überschriften selbst prüft ``pruefe_eintrag``; hier zählen die Verweise
    und die genau eine Statuszeile am Ende des alten Eintrags.
    """
    meldungen = []
    alt_ueberschrift = _ueberschrift(alter_eintrag)
    neu_ueberschrift = _ueberschrift(neuer_eintrag)
    if alt_ueberschrift is None or neu_ueberschrift is None:
        return ["Revision: Verweisprüfung braucht bei beiden Einträgen die Überschrift"]

    alt_verweise = _verweise(alter_eintrag, "ersetzt durch")
    neu_verweise = _verweise(neuer_eintrag, "ersetzt")
    if len(neu_verweise) != 1:
        meldungen.append(
            "Revision: neuer Eintrag braucht genau einen `Ersetzt:`-Verweis "
            f"(gefunden: {len(neu_verweise)})"
        )
    if len(alt_verweise) != 1:
        meldungen.append(
            "Revision: alter Eintrag braucht genau eine Statuszeile "
            f"`Ersetzt durch:` (gefunden: {len(alt_verweise)})"
        )
    elif not _endet_mit_statuszeile(alter_eintrag):
        meldungen.append("Revision: `Ersetzt durch:` steht nicht am Ende des alten Eintrags")

    if len(neu_verweise) == 1 and not _zeigt_auf(neu_verweise[0], alt_ueberschrift):
        meldungen.append("Revision: `Ersetzt:` zeigt nicht auf den alten Eintrag")
    if len(alt_verweise) == 1 and not _zeigt_auf(alt_verweise[0], neu_ueberschrift):
        meldungen.append("Revision: `Ersetzt durch:` zeigt nicht auf den neuen Eintrag")
    return meldungen


def zaehle_eintraege(text):
    """Zählt Entscheidungs-Einträge: ``## YYYY-MM-DD:``-Überschriften.

    Ein Eintrag mit vielen Feldern zählt einmal; ``## YYYY-MM-DD`` ohne
    Kernsatz (Projekt-Log-Form) zählt nicht, ebenso wenig ein Beispiel in einem
    Codezaun.
    """
    return sum(
        1
        for zeile in _aktive_zeilen(text)
        if _ENTSCHEIDUNGS_H2.match(zeile.rstrip("\r\n"))
    )
