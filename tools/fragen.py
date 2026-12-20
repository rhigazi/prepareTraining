"""Fragen-Kanal: Fragen und Antworten in Aufgaben-Dateien erkennen (A57).

Konvention (verbindlich, siehe ``AGENTS.md``):

- Fragen stehen im Abschnitt ``# Fragen an die Projektleitung`` als ``Q1``,
  ``Q2``, … – je Frage Kontext, offene Entscheidung, was bis zur Antwort
  weitergeht und eine dokumentierte Default-Annahme.
- Die Projektleitung antwortet direkt unter der Frage
  (``> **Antwort (Mensch, YYYY-MM-DD):** …``) oder über den Mensch-Nachtrag
  der App (``> **Nachtrag (Mensch, YYYY-MM-DD):** …``) mit ``Q<N>``-Bezug.
- Der Worker quittiert die Verarbeitung mit
  ``> **Verarbeitet (Worker, YYYY-MM-DD):** …``.

Reine Textfunktionen – kein Modellaufruf, keine Netzwerkzugriffe.
"""

from __future__ import annotations

import re
from pathlib import Path

FRAGEN_TITEL = "Fragen an die Projektleitung"
NACHTRAEGE_TITEL = "Nachträge"

_UEBERSCHRIFT = re.compile(r"^\s*(?P<raute>#+)\s+(?P<titel>.*?)\s*$")
_FRAGE = re.compile(r"^\s*(?:[-*]+\s*)?Q(?P<nummer>\d+)\b(?P<rest>.*)$", re.IGNORECASE)
# Autor-Teil bewusst tolerant: Datum (ISO oder nicht) und Doppelpunkt dürfen
# innerhalb oder außerhalb der Fettschrift stehen.
_MARKER = re.compile(
    r"^\s*>\s*\*\*(?P<art>Antwort|Verarbeitet|Nachtrag)\s*"
    r"\((?P<autor>[^)]*)\)\s*:?\s*\*\*\s*:?\s*"
    r"(?P<text>.*)$",
    re.IGNORECASE,
)
_BLOCKQUOTE = re.compile(r"^\s*>\s?(?P<text>.*)$")
_Q_BEZUG = re.compile(r"\bQ(?P<nummer>\d+)\b", re.IGNORECASE)


def _abschnitt(zeilen: list[str], titel: str) -> list[str]:
    """Zeilen des Abschnitts ``# <titel>`` bis zur nächsten Überschrift."""
    gesucht = titel.strip().lower()
    start = None
    for index, zeile in enumerate(zeilen):
        treffer = _UEBERSCHRIFT.match(zeile)
        if treffer is None:
            continue
        if start is None:
            if treffer.group("titel").strip().lower() == gesucht:
                start = index + 1
            continue
        return zeilen[start:index]
    return zeilen[start:] if start is not None else []


def _titel_text(rest: str) -> str:
    """Fragetext ohne führende Markdown-Zeichen (``**Q1:** …`` → ``…``)."""
    return rest.strip().lstrip("*:.)–-").strip().strip("*").strip()


def _marker_bloecke(zeilen: list[str]) -> list[tuple[str, str]]:
    """Alle Marker-Blöcke als ``(art, text)``.

    Folgezeilen eines Blockquotes (``> …``) gehören zum Marker, bis ein neuer
    Marker, ein Nicht-Zitat oder das Abschnittsende kommt.
    """
    bloecke = []
    index = 0
    while index < len(zeilen):
        treffer = _MARKER.match(zeilen[index])
        if treffer is None:
            index += 1
            continue
        inhalt = [treffer.group("text")]
        index += 1
        while index < len(zeilen):
            if _MARKER.match(zeilen[index]):
                break
            zitat = _BLOCKQUOTE.match(zeilen[index])
            if zitat is None:
                break
            inhalt.append(zitat.group("text"))
            index += 1
        text = "\n".join(teil.strip() for teil in inhalt).strip()
        bloecke.append((treffer.group("art").lower(), text))
    return bloecke


def _merke_antwort(frage: dict, inhalt: str, quelle: str) -> None:
    """Übernimmt die Antwort und öffnet die Verarbeitung wieder."""
    frage["antwort"] = inhalt
    frage["quelle"] = quelle
    frage["verarbeitet"] = False


def _wende_nachtrag_an(fragen: list[dict], inhalt: str) -> None:
    """Ordnet einen Nachtrag über seinen ``Q<N>``-Bezug den Fragen zu."""
    for treffer in _Q_BEZUG.finditer(inhalt):
        nummer = int(treffer.group("nummer"))
        for frage in fragen:
            if frage["nummer"] == nummer:
                _merke_antwort(frage, inhalt, "nachtrag")


def parse_fragen(text: str) -> list[dict]:
    """Alle Fragen des Fragen-Abschnitts mit Antwort- und Verarbeitungsstatus.

    Jede Frage ist ein dict mit ``nummer``, ``titel``, ``antwort``, ``quelle``
    (``"antwort"``, ``"nachtrag"`` oder ``None``) und ``verarbeitet``.
    """
    if not isinstance(text, str):
        return []
    zeilen = text.splitlines()
    fragen: list[dict] = []
    aktuell = None
    for zeile in _abschnitt(zeilen, FRAGEN_TITEL):
        if _UEBERSCHRIFT.match(zeile):
            aktuell = None
            continue
        treffer = _FRAGE.match(zeile)
        if treffer is not None:
            aktuell = {
                "nummer": int(treffer.group("nummer")),
                "titel": _titel_text(treffer.group("rest")),
                "zeilen": [],
                "antwort": None,
                "quelle": None,
                "verarbeitet": False,
            }
            fragen.append(aktuell)
            continue
        if aktuell is not None:
            aktuell["zeilen"].append(zeile)

    # Marker in Dateireihenfolge: die letzte Antwort gewinnt, ``Verarbeitet``
    # zählt nur, wenn bereits eine Antwort vorliegt.
    for frage in fragen:
        for art, inhalt in _marker_bloecke(frage["zeilen"]):
            if art == "antwort":
                _merke_antwort(frage, inhalt, "antwort")
            elif art == "nachtrag":
                _wende_nachtrag_an(fragen, inhalt)
            elif art == "verarbeitet" and frage["antwort"] is not None:
                frage["verarbeitet"] = True

    for art, inhalt in _marker_bloecke(_abschnitt(zeilen, NACHTRAEGE_TITEL)):
        if art == "nachtrag":
            _wende_nachtrag_an(fragen, inhalt)
    return fragen


def offene_fragen(fragen: list[dict]) -> list[dict]:
    """Fragen ohne Antwort (direkt oder per Nachtrag)."""
    return [frage for frage in fragen if frage["antwort"] is None]


def beantwortete_unverarbeitete(fragen: list[dict]) -> list[dict]:
    """Fragen mit Antwort, deren Verarbeitung noch nicht quittiert wurde."""
    return [
        frage
        for frage in fragen
        if frage["antwort"] is not None and not frage["verarbeitet"]
    ]


def lies_fragen(pfad: str | Path) -> list[dict]:
    """Fragen einer Aufgaben-Datei (fehlt die Datei → leere Liste)."""
    try:
        text = Path(pfad).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        # Wache-Schutz: fehlende oder nicht UTF-8 lesbare Dateien dürfen die
        # Statuskontrolle nicht abbrechen.
        return []
    return parse_fragen(text)
