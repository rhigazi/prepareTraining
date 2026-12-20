#!/usr/bin/env python3
"""Tagesplan (A60): Validator und Schrittauswahl für den Master-Tagesplan.

Der Tagesplan steht in ``wissen/sessions/tagesplan.md`` (rolling Datei,
Tagesschnitte ``## YYYY-MM-DD``, neuester oben). Jeder Schritt führt Nummer,
Bezeichnung, Aufgabe, Rolle/Session, Abhängigkeiten, Parallelität, Gate,
Status und Notiz. Das Werkzeug prüft den Plan und liefert den nächsten Schritt:

    python3 tagesplan.py pruefen   [--tag YYYY-MM-DD] [--json] [--bundle PFAD]
    python3 tagesplan.py naechster [--tag YYYY-MM-DD] [--json] [--bundle PFAD]

Exit-Codes beider Unterbefehle: ``0`` keine Fehler (Warnungen erlaubt, auch ein
blockierter nächster Schritt), ``1`` mindestens ein Befund/Plan fehlt/kein
offener Schritt, ``2`` Aufruffehler (unbekannter Unterbefehl, ungültiger oder
fehlender Tag, kein OKF-Bundle).

Textausgabe ``pruefen``: eine Zeile je Fehler (``Schritt <nr|-> <feld>:
<meldung>``), Warnungen mit Präfix ``Warnung:``. Abschlusszeile lautet
``Fehler: <n> Befunde`` bzw. ``OK: <n> Schritte, keine Befunde``; gibt es nur
Warnungen, steht dort ``OK: <n> Schritte, <m> Warnungen`` (Singular/Plural
mitgeführt). ``naechster`` betrachtet nur ``offen`` und ``blockiert``:
``erledigt``, ``läuft`` und ``wartet`` werden übersprungen; der erste
Kandidat wird auch mit offenen Abhängigkeiten ausgegeben (``blockiert_durch``).
Textausgabe ``naechster``: stdout genau ``Nr <n> – <Schritt>`` (bzw.
``kein offener Schritt``), bei Blockern zusätzlich ``blockiert durch: <gründe>``
und alle Befunde auf stderr; ``--json`` schreibt ausschließlich JSON nach
stdout.

Nur Standardbibliothek; ``lies``, ``pruefe`` und ``naechster`` sind für
``tagesstart.py`` (A60-P3) und die App-Übersicht (A60-P5) importierbar.
"""

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

PLAN_PFAD = Path("sessions") / "tagesplan.md"
BUNDLE_MARKER = Path("index.md")
SPALTEN = 9
NUMMERN_MAX = 999
BEFUNDE_MAX = 200
STATUS_WERTE = ("offen", "läuft", "wartet", "erledigt", "blockiert")
KANDIDATEN_STATUS = ("offen", "blockiert")
STATUS_ASCII = {
    "offen": "offen",
    "läuft": "laeuft",
    "wartet": "wartet",
    "erledigt": "erledigt",
    "blockiert": "blockiert",
}
GATE_WERTE = (
    "Aufgabe-Freigabe",
    "Wellen-Freigabe",
    "Zentraler Lauf",
    "Review",
    "Abnahme",
    "Push",
    "—",
)
FREIGABE_GATES = ("Aufgabe-Freigabe", "Wellen-Freigabe")
ROLLEN = ("planner", "coder", "reviewer", "tester", "documenter", "PM")
ROLLEN_KANONISCH = {rolle.lower(): rolle for rolle in ROLLEN}
LEER = frozenset({"", "—", "-"})
TAG_MUSTER = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
ABSCHNITT_MUSTER = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")
LINK_MUSTER = re.compile(r"^\[([^\]]*)\]\(([^)]+)\)$")
KENNUNG_MUSTER = re.compile(r"^a(\d+(?:\.\d{3})?)-")
SESSION_MUSTER = re.compile(r"^ses_[A-Za-z0-9]+$")


class TagesplanFehler(Exception):
    """Aufruf-/Lesefehler des Tagesplans (Meldung ist für die CLI gedacht)."""


# --- Datei lesen -------------------------------------------------------------


class Abschnitt:
    """Ein Tagesschnitt mit den Zeilen seiner ersten Tabelle (Rohzellen)."""

    def __init__(self, tag, zeilen):
        self.tag = tag
        self.zeilen = zeilen


class Plan:
    """Gelesene Plandatei: Frontmatter, Tagesschnitte und Bundle-Wurzel."""

    def __init__(
        self,
        wurzel,
        pfad,
        vorhanden,
        frontmatter,
        abschnitte,
        lesefehler=None,
        hinweise=None,
    ):
        self.wurzel = wurzel
        self.pfad = pfad
        self.vorhanden = vorhanden
        self.frontmatter = frontmatter
        self.abschnitte = abschnitte
        self.lesefehler = lesefehler
        self.hinweise = list(hinweise or [])

    @property
    def tage(self):
        """Tagesschnitte in Dateireihenfolge (neuester zuerst)."""
        return [abschnitt.tag for abschnitt in self.abschnitte]

    def abschnitt(self, tag):
        """Tagesschnitt zum Datum oder ``None``."""
        for abschnitt in self.abschnitte:
            if abschnitt.tag == tag:
                return abschnitt
        return None


def _zerlege_frontmatter(text):
    """Trennt OKF-Frontmatter (``---`` … ``---``) vom Rumpf."""
    zeilen = text.splitlines()
    if not zeilen or zeilen[0].strip() != "---":
        return {}, text
    try:
        ende = zeilen.index("---", 1)
    except ValueError:
        return {}, text
    felder = {}
    for zeile in zeilen[1:ende]:
        if ":" not in zeile:
            continue
        schluessel, wert = zeile.split(":", 1)
        felder[schluessel.strip()] = wert.strip().strip('"').strip("'")
    return felder, "\n".join(zeilen[ende + 1 :])


def _zellen(zeile):
    """Zerlegt eine Tabellenzeile in ihre Zellen."""
    text = zeile.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [zelle.strip() for zelle in text.split("|")]


def _datenzeilen(tabelle):
    """Tabellenzeilen ohne Kopf- und Trennzeile."""
    return [_zellen(zeile) for zeile in tabelle[2:]]


def _zerlege_abschnitte(rumpf, hinweise=None):
    """Teilt den Rumpf in Tagesschnitte; je Schnitt zählt nur die erste Tabelle.

    Nicht als ``## YYYY-MM-DD`` erkennbare Überschriften und unmögliche Daten
    werden als Hinweis (Warnung) gemeldet statt still verworfen; ein Abschnitt
    mit unmöglichem Datum wird nicht als Tagesschnitt übernommen.
    """
    abschnitte = []
    if hinweise is None:
        hinweise = []
    tag = None
    tabelle = []
    abgeschlossen = False

    def sichern():
        if tag is not None:
            abschnitte.append(Abschnitt(tag, _datenzeilen(tabelle)))

    for zeile in rumpf.splitlines():
        if zeile.startswith("## "):
            sichern()
            treffer = ABSCHNITT_MUSTER.match(zeile.strip())
            if treffer is None:
                hinweise.append(
                    f"Überschrift '{zeile.strip()}' ist kein Tagesschnitt (## YYYY-MM-DD)"
                )
                tag = None
            elif not _ist_datum(treffer.group(1)):
                hinweise.append(
                    f"Tagesschnitt '{treffer.group(1)}' ist kein gültiges Datum"
                )
                tag = None
            else:
                tag = treffer.group(1)
            tabelle = []
            abgeschlossen = False
            continue
        if tag is None:
            continue
        if zeile.strip().startswith("|"):
            if not abgeschlossen:
                tabelle.append(zeile)
            continue
        if tabelle:
            abgeschlossen = True
    sichern()
    return abschnitte


def _lese_text(pfad, anzeige):
    """Liest eine Wissensdatei UTF-8 (BOM erlaubt); Fehler werden zur Meldung."""
    try:
        return Path(pfad).read_text(encoding="utf-8-sig"), None
    except UnicodeDecodeError:
        return None, f"Datei nicht UTF-8-lesbar: {anzeige}"
    except OSError as fehler:
        return None, f"Datei nicht lesbar: {anzeige} ({fehler.strerror or fehler})"


def lies(wurzel) -> Plan:
    """Liest ``sessions/tagesplan.md`` im Bundle ``wurzel``."""
    basis = Path(wurzel)
    pfad = basis / PLAN_PFAD
    if not pfad.is_file():
        return Plan(basis, None, False, {}, [])
    anzeige = PLAN_PFAD.as_posix()
    text, lesefehler = _lese_text(pfad, anzeige)
    if lesefehler is not None:
        return Plan(basis, pfad, True, {}, [], lesefehler)
    felder, rumpf = _zerlege_frontmatter(text)
    hinweise = []
    abschnitte = _zerlege_abschnitte(rumpf, hinweise)
    return Plan(basis, pfad, True, felder, abschnitte, hinweise=hinweise)


# --- Schritte auswerten ------------------------------------------------------


class _Schritt:
    """Eine ausgewertete Tabellenzeile samt ihrer Struktur-Befunde."""

    def __init__(self):
        self.nr = None
        self.schritt = ""
        self.aufgabe = None
        self.aufgabe_kennung = None
        self.rolle = None
        self.session = None
        self.fremde_angaben = []
        self.abhaengig_von = []
        self.externe_blocker = []
        self.parallel_mit = []
        self.gate = None
        self.status = None
        self.notiz = None
        self.befunde = []

    def als_json(self):
        rolle = None
        if self.rolle:
            rolle = ROLLEN_KANONISCH.get(self.rolle.lower(), self.rolle.lower())
        return {
            "nr": self.nr,
            "schritt": self.schritt or None,
            "aufgabe": self.aufgabe,
            "aufgabe_kennung": self.aufgabe_kennung,
            "rolle": rolle,
            "session": self.session,
            "abhaengig_von": sorted(set(self.abhaengig_von)),
            "parallel_mit": sorted(set(self.parallel_mit)),
            "gate": self.gate,
            "status": STATUS_ASCII.get(self.status, self.status),
            "notiz": self.notiz,
        }


def _text_oder_none(text):
    return None if text in LEER else text


def _kennung(linktext, ziel):
    """Aufgaben-Kennung aus Linktext (``A58``) oder Dateiname (``a58-…``)."""
    text = linktext.strip().upper()
    if re.fullmatch(r"A\d+(?:\.\d{3})?", text):
        return text
    treffer = KENNUNG_MUSTER.match(Path(ziel).name)
    if treffer:
        return f"A{treffer.group(1)}"
    return text or None


def _nummern(zelle, schritt, feld):
    """Kommagetrennte Schrittnummern; Unlesbares wird zum Befund."""
    for teil in zelle.split(","):
        wert = teil.strip()
        if wert.isdigit() and int(wert) >= 1:
            getattr(schritt, feld).append(int(wert))
        elif wert:
            schritt.befunde.append(
                (feld, f"'{wert}' ist keine Schrittnummer und kein extern:-Blocker")
            )


def _schritt_aus_zeile(zellen):
    """Wertet eine Tabellenzeile aus; Strukturfehler hängen am Schritt."""
    schritt = _Schritt()
    if len(zellen) != SPALTEN:
        schritt.befunde.append(
            ("tabelle", f"Tabellenzeile hat {len(zellen)} statt {SPALTEN} Zellen")
        )
        return schritt
    (
        nr_text,
        schritt.schritt,
        aufgabe_text,
        rollen_text,
        abhaengig_text,
        parallel_text,
        gate_text,
        status_text,
        notiz_text,
    ) = zellen

    if nr_text.isdigit() and int(nr_text) >= 1:
        schritt.nr = int(nr_text)
    else:
        schritt.befunde.append(("nr", f"Nummer '{nr_text}' ist keine ganze Zahl ab 1"))

    if aufgabe_text not in LEER:
        treffer = LINK_MUSTER.match(aufgabe_text)
        if treffer:
            schritt.aufgabe = treffer.group(2).lstrip("/")
            schritt.aufgabe_kennung = _kennung(treffer.group(1), treffer.group(2))
        else:
            schritt.befunde.append(
                ("aufgabe", f"Aufgabe '{aufgabe_text}' ist weder Link noch —")
            )

    if rollen_text not in LEER:
        teile = rollen_text.split()
        schritt.rolle = teile[0]
        for rest in teile[1:]:
            if SESSION_MUSTER.match(rest):
                schritt.session = rest
            else:
                schritt.fremde_angaben.append(rest)

    if abhaengig_text not in LEER:
        if abhaengig_text.startswith("extern:"):
            grund = abhaengig_text[len("extern:") :].strip()
            if grund:
                schritt.externe_blocker = [grund]
            else:
                schritt.befunde.append(
                    ("abhaengig_von", "extern: ohne Begründung")
                )
        else:
            _nummern(abhaengig_text, schritt, "abhaengig_von")

    if parallel_text not in LEER:
        _nummern(parallel_text, schritt, "parallel_mit")

    schritt.gate = gate_text
    schritt.status = status_text
    schritt.notiz = _text_oder_none(notiz_text)
    return schritt


# --- Prüfen ------------------------------------------------------------------


def _fehler(nr, feld, meldung):
    return {"nr": nr, "feld": feld, "meldung": meldung}


def _warnung(nr, meldung):
    return {"nr": nr, "meldung": meldung}


def _leerer_bericht():
    return {
        "version": 1,
        "ok": True,
        "datei": None,
        "vorhanden": False,
        "tag": None,
        "stand": None,
        "aktuell": False,
        "anzahl": 0,
        "schritte": [],
        "naechster": None,
        "parallel": [],
        "blockiert": [],
        "fehler": [],
        "warnungen": [],
    }


def _ist_datum(text):
    treffer = TAG_MUSTER.match(str(text or ""))
    if not treffer:
        return False
    try:
        date(int(treffer.group(1)), int(treffer.group(2)), int(treffer.group(3)))
    except ValueError:
        return False
    return True


def _lade_felder(pfad, anzeige=None):
    """Frontmatter einer Wissensdatei samt Lesefehler (Kodierung, OSError)."""
    text, meldung = _lese_text(pfad, anzeige or Path(pfad).as_posix())
    if meldung is not None:
        return {}, meldung
    felder, _ = _zerlege_frontmatter(text)
    return felder, None


def _ist_freigegeben(felder):
    return str(felder.get("freigabe", "")).strip().lower() == "true"


def _wellen_pfad(wurzel, wert):
    """Wellen-Datei zum Frontmatter-Wert (``wellen/w3.md``, ``w3`` oder ``w3.md``)."""
    text = str(wert or "").strip().strip('"').lstrip("/")
    if not text:
        return None
    namen = [text] if text.endswith(".md") else [f"{text}.md", text]
    kandidaten = list(namen)
    if not text.startswith("wellen/"):
        kandidaten += [f"wellen/{name}" for name in namen]
    for kandidat in kandidaten:
        if (wurzel / kandidat).is_file():
            return wurzel / kandidat
    return None


def _begrenze(befunde, bauer):
    """Kappt Befundlisten auf ``BEFUNDE_MAX`` Einträge samt Hinweis."""
    if len(befunde) <= BEFUNDE_MAX:
        return befunde
    rest = len(befunde) - (BEFUNDE_MAX - 1)
    return befunde[: BEFUNDE_MAX - 1] + [bauer(rest)]


def _finde_zyklus(kanten):
    """Erster Zyklus als Pfad ``[1, 2, 1]`` (iterativ, kleinste Nummer zuerst)."""
    zustand = {}
    for start in sorted(kanten):
        if zustand.get(start) is not None:
            continue
        zustand[start] = "offen"
        pfad = [start]
        stapel = [(start, iter(sorted(kanten.get(start, ()))))]
        while stapel:
            knoten, nachfolger = stapel[-1]
            ziel = next(nachfolger, None)
            if ziel is None:
                stapel.pop()
                zustand[knoten] = "fertig"
                pfad.pop()
                continue
            if zustand.get(ziel) == "offen":
                return pfad[pfad.index(ziel) :] + [ziel]
            if zustand.get(ziel) is None:
                zustand[ziel] = "offen"
                pfad.append(ziel)
                stapel.append((ziel, iter(sorted(kanten.get(ziel, ())))))
    return None


def _pruefe_nummern(schritte, fehler):
    nummern = [schritt.nr for schritt in schritte if schritt.nr is not None]
    if len(nummern) > NUMMERN_MAX or any(nr > NUMMERN_MAX for nr in nummern):
        fehler.append(
            _fehler(None, "nr", f"Nummernkreis unplausibel (> {NUMMERN_MAX})")
        )
        return
    gesehen = set()
    for nr in nummern:
        if nr in gesehen:
            fehler.append(_fehler(nr, "nr", f"Nummer {nr} ist doppelt"))
        gesehen.add(nr)
    for nr in range(1, max(nummern, default=0) + 1):
        if nr not in gesehen:
            fehler.append(
                _fehler(nr, "nr", f"Nummer {nr} fehlt (Nummern ab 1 lückenlos)")
            )
    if nummern != sorted(nummern):
        for vorher, jetzt in zip(nummern, nummern[1:]):
            if jetzt < vorher:
                fehler.append(
                    _fehler(
                        jetzt,
                        "nr",
                        f"Nummer {jetzt} steht nach {vorher} (aufsteigend erwartet)",
                    )
                )
                break


def _pruefe_gate(schritt, wurzel, fehler):
    """Fail-closed nur mit Aufgabenbezug: ``läuft`` braucht dann freigegebene Aufgabe
    und freigegebene Welle. Ohne Aufgabenlink ist nur ein Freigabe-Gate prüfbar —
    ein PM-Schritt (Aufgabe ``—``, Gate ``Zentraler Lauf``) ist grün.
    """
    if schritt.status != "läuft":
        return
    if schritt.aufgabe is None:
        if schritt.gate in FREIGABE_GATES:
            fehler.append(
                _fehler(
                    schritt.nr,
                    "gate",
                    f"Gate {schritt.gate} ohne Aufgabe – Freigabe nicht prüfbar",
                )
            )
        return
    ziel = wurzel / schritt.aufgabe
    if not ziel.is_file():
        return
    kennung = schritt.aufgabe_kennung or schritt.aufgabe
    felder, meldung = _lade_felder(ziel, schritt.aufgabe)
    if meldung is not None:
        fehler.append(_fehler(schritt.nr, "aufgabe", meldung))
        return
    if not _ist_freigegeben(felder):
        fehler.append(
            _fehler(
                schritt.nr,
                "gate",
                f"Aufgabe {kennung} ist nicht freigegeben (freigabe: true fehlt)",
            )
        )
    welle = str(felder.get("welle", "")).strip()
    if not welle:
        return
    wellen_datei = _wellen_pfad(wurzel, welle)
    if wellen_datei is None:
        fehler.append(
            _fehler(schritt.nr, "welle", f"Wellen-Datei nicht gefunden: {welle}")
        )
        return
    wellen_felder, wellen_meldung = _lade_felder(
        wellen_datei, wellen_datei.relative_to(wurzel).as_posix()
        if wellen_datei.is_relative_to(wurzel)
        else None
    )
    if wellen_meldung is not None:
        fehler.append(_fehler(schritt.nr, "welle", wellen_meldung))
        return
    if not _ist_freigegeben(wellen_felder):
        fehler.append(
            _fehler(
                schritt.nr,
                "gate",
                f"Welle {welle} ist nicht freigegeben (freigabe: true fehlt)",
            )
        )


def _nach_nummer(schritte):
    """Schritte nach Nummer; bei doppelten Nummern gewinnt das erste Vorkommen."""
    bekannt = {}
    for schritt in schritte:
        if schritt.nr is not None and schritt.nr not in bekannt:
            bekannt[schritt.nr] = schritt
    return bekannt


def _pruefe_schritte(schritte, wurzel):
    fehler = []
    warnungen = []
    bekannt = _nach_nummer(schritte)

    _pruefe_nummern(schritte, fehler)

    for schritt in schritte:
        for feld, meldung in schritt.befunde:
            fehler.append(_fehler(schritt.nr, feld, meldung))
        if schritt.nr is None:
            continue

        if schritt.status not in STATUS_WERTE:
            fehler.append(
                _fehler(
                    schritt.nr,
                    "status",
                    f"unbekannter Status '{schritt.status}' "
                    f"(erlaubt: {', '.join(STATUS_WERTE)})",
                )
            )
        if schritt.gate not in GATE_WERTE:
            fehler.append(
                _fehler(
                    schritt.nr,
                    "gate",
                    f"unbekanntes Gate '{schritt.gate}' "
                    f"(erlaubt: {', '.join(GATE_WERTE)})",
                )
            )
        if schritt.rolle is not None and schritt.rolle.lower() not in ROLLEN_KANONISCH:
            fehler.append(
                _fehler(
                    schritt.nr,
                    "rolle",
                    f"unbekannte Rolle '{schritt.rolle}' (erlaubt: {', '.join(ROLLEN)})",
                )
            )
        if schritt.fremde_angaben:
            warnungen.append(
                _warnung(
                    schritt.nr,
                    "unbekannte Angabe in Rolle/Session: "
                    + ", ".join(schritt.fremde_angaben),
                )
            )
        if schritt.status == "läuft" and schritt.rolle is None:
            fehler.append(_fehler(schritt.nr, "rolle", "Status läuft ohne Rolle/Session"))

        if schritt.aufgabe is not None:
            if not schritt.aufgabe.startswith("aufgaben/"):
                fehler.append(
                    _fehler(
                        schritt.nr,
                        "aufgabe",
                        f"Aufgabe liegt nicht unter aufgaben/: {schritt.aufgabe}",
                    )
                )
            elif not (wurzel / schritt.aufgabe).is_file():
                fehler.append(
                    _fehler(
                        schritt.nr,
                        "aufgabe",
                        f"Aufgabe nicht gefunden: {schritt.aufgabe}",
                    )
                )

        for nr in schritt.abhaengig_von:
            if nr == schritt.nr:
                fehler.append(
                    _fehler(schritt.nr, "abhaengig_von", f"Selbstbezug: Schritt {nr}")
                )
            elif nr not in bekannt:
                fehler.append(
                    _fehler(schritt.nr, "abhaengig_von", f"Schritt {nr} existiert nicht")
                )
            elif nr > schritt.nr:
                fehler.append(
                    _fehler(
                        schritt.nr,
                        "abhaengig_von",
                        f"Schritt {nr} ist nicht kleiner als {schritt.nr} "
                        "(nur frühere Schritte erlaubt)",
                    )
                )

        for nr in schritt.parallel_mit:
            if nr == schritt.nr:
                fehler.append(
                    _fehler(schritt.nr, "parallel_mit", f"Selbstbezug: Schritt {nr}")
                )
            elif nr not in bekannt:
                fehler.append(
                    _fehler(schritt.nr, "parallel_mit", f"Schritt {nr} existiert nicht")
                )
            elif schritt.nr not in bekannt[nr].parallel_mit:
                warnungen.append(
                    _warnung(
                        schritt.nr,
                        f"Parallel mit ist nicht beidseitig: Schritt {nr} "
                        f"nennt {schritt.nr} nicht",
                    )
                )

        if schritt.status == "erledigt":
            for nr in schritt.abhaengig_von:
                vorgaenger = bekannt.get(nr)
                if vorgaenger is not None and vorgaenger.status != "erledigt":
                    fehler.append(
                        _fehler(
                            schritt.nr,
                            "status",
                            f"erledigt, aber Schritt {nr} ist {vorgaenger.status}",
                        )
                    )
            if not schritt.notiz:
                warnungen.append(
                    _warnung(schritt.nr, "erledigt ohne Beleg in der Notiz")
                )

        _pruefe_gate(schritt, wurzel, fehler)

    laufend = {}
    for schritt in schritte:
        if schritt.status != "läuft" or schritt.aufgabe_kennung is None:
            continue
        for anderer in laufend.setdefault(schritt.aufgabe_kennung, []):
            if (
                schritt.nr not in anderer.parallel_mit
                or anderer.nr not in schritt.parallel_mit
            ):
                warnungen.append(
                    _warnung(
                        schritt.nr,
                        f"gleiche Aufgabe {schritt.aufgabe_kennung} läuft ohne "
                        f"Parallel mit (Schritt {anderer.nr})",
                    )
                )
        laufend[schritt.aufgabe_kennung].append(schritt)

    kanten = {
        schritt.nr: list(schritt.abhaengig_von)
        for schritt in schritte
        if schritt.nr is not None
    }
    zyklus = _finde_zyklus(kanten)
    if zyklus:
        fehler.append(
            _fehler(
                zyklus[0],
                "abhaengig_von",
                "Zyklus: " + " → ".join(str(nr) for nr in zyklus),
            )
        )
    return fehler, warnungen


def _blocker(schritt, bekannt):
    """Offene Abhängigkeiten als Klartext (``Schritt 1 (läuft)``, ``extern: …``)."""
    texte = []
    for nr in schritt.abhaengig_von:
        vorgaenger = bekannt.get(nr)
        if vorgaenger is None:
            texte.append(f"Schritt {nr} (fehlt)")
        elif vorgaenger.status != "erledigt":
            texte.append(f"Schritt {nr} ({vorgaenger.status})")
    texte += [f"extern: {grund}" for grund in schritt.externe_blocker]
    return texte


def _naechster_schritt(schritte):
    """Erster Kandidat (``offen``/``blockiert``) samt seinen Blockern."""
    bekannt = _nach_nummer(schritte)
    for schritt in sorted(bekannt.values(), key=lambda s: s.nr):
        if schritt.status not in KANDIDATEN_STATUS:
            continue
        return {
            "nr": schritt.nr,
            "schritt": schritt.schritt or None,
            "blockiert_durch": _blocker(schritt, bekannt),
        }
    return None


def _bericht(plan, tag):
    bericht = _leerer_bericht()
    bericht["vorhanden"] = plan.vorhanden
    if not plan.vorhanden:
        bericht["fehler"].append(
            _fehler(None, "datei", f"Datei fehlt: {PLAN_PFAD.as_posix()}")
        )
        bericht["ok"] = False
        return bericht

    bericht["datei"] = PLAN_PFAD.as_posix()
    if plan.lesefehler is not None:
        bericht["fehler"].append(_fehler(None, "datei", plan.lesefehler))
        bericht["ok"] = False
        return bericht

    for hinweis in plan.hinweise:
        bericht["warnungen"].append(_warnung(None, hinweis))

    stand = plan.frontmatter.get("stand") or None
    bericht["stand"] = stand
    if plan.frontmatter.get("type") != "Tagesplan":
        bericht["fehler"].append(
            _fehler(None, "frontmatter", "Frontmatter ohne type: Tagesplan")
        )
    if not plan.frontmatter.get("title"):
        bericht["fehler"].append(
            _fehler(None, "frontmatter", "Frontmatter ohne title")
        )
    if stand is not None and not _ist_datum(stand):
        bericht["fehler"].append(
            _fehler(None, "frontmatter", f"stand '{stand}' ist kein Datum YYYY-MM-DD")
        )
    if not plan.abschnitte:
        bericht["fehler"].append(
            _fehler(None, "tag", "kein Tagesschnitt ## YYYY-MM-DD gefunden")
        )
        bericht["ok"] = False
        return bericht

    tage = plan.tage
    if tage != sorted(tage, reverse=True):
        bericht["warnungen"].append(
            _warnung(None, "Tagesschnitte nicht absteigend (neuester zuerst erwartet)")
        )
    gewaehlt = max(tage) if tag is None else tag
    if gewaehlt not in tage:
        raise TagesplanFehler(f"Tag nicht vorhanden: {gewaehlt}")
    bericht["tag"] = gewaehlt
    bericht["aktuell"] = stand is not None and stand == gewaehlt

    zeilen = plan.abschnitt(gewaehlt).zeilen
    if not zeilen:
        bericht["fehler"].append(
            _fehler(None, "tabelle", f"Tagesschnitt ohne Schritte: {gewaehlt}")
        )
    schritte = [_schritt_aus_zeile(zellen) for zellen in zeilen]
    bericht["schritte"] = sorted(
        (schritt.als_json() for schritt in schritte if schritt.nr is not None),
        key=lambda eintrag: eintrag["nr"],
    )
    bericht["anzahl"] = len(bericht["schritte"])

    fehler, warnungen = _pruefe_schritte(schritte, plan.wurzel)
    fehler = _begrenze(
        sorted(
            bericht["fehler"] + fehler,
            key=lambda befund: (befund["nr"] is not None, befund["nr"] or 0),
        ),
        lambda rest: _fehler(None, "liste", f"weitere Befunde unterdrückt: {rest}"),
    )
    warnungen = _begrenze(
        sorted(
            bericht["warnungen"] + warnungen,
            key=lambda befund: (befund["nr"] is not None, befund["nr"] or 0),
        ),
        lambda rest: _warnung(None, f"weitere Warnungen unterdrückt: {rest}"),
    )
    bericht["fehler"] = fehler
    bericht["warnungen"] = warnungen
    bericht["ok"] = not fehler

    bericht["naechster"] = _naechster_schritt(schritte)
    bericht["parallel"] = sorted(
        schritt.nr
        for schritt in schritte
        if schritt.nr is not None and schritt.status == "läuft" and schritt.parallel_mit
    )
    bekannt = _nach_nummer(schritte)
    bericht["blockiert"] = [
        {
            "nr": schritt.nr,
            "schritt": schritt.schritt or None,
            "grund": ", ".join(_blocker(schritt, bekannt)) or "—",
        }
        for schritt in sorted(bekannt.values(), key=lambda s: s.nr)
        if schritt.status == "blockiert"
    ]
    return bericht


def pruefe(wurzel, tag=None) -> dict:
    """Prüft den Plan und liefert den Bericht nach JSON-Schema Version 1."""
    return _bericht(lies(wurzel), tag)


def naechster(wurzel, tag=None):
    """Nächster Schritt (``dict``) oder ``None``, wenn kein Kandidat offen ist."""
    return pruefe(wurzel, tag)["naechster"]


# --- CLI ---------------------------------------------------------------------


def _ist_bundle(pfad):
    return Path(pfad).is_dir() and (Path(pfad) / BUNDLE_MARKER).is_file()


def _bundle_wurzel(wert):
    """Bundle: ``--bundle``, ``BUNDLE_ROOT`` oder ``wissen/`` im CWD bzw. darüber."""
    if wert:
        if not _ist_bundle(wert):
            raise TagesplanFehler(f"kein OKF-Bundle (ohne index.md): {wert}")
        return Path(wert)
    umgebung = os.environ.get("BUNDLE_ROOT")
    if umgebung:
        if not _ist_bundle(umgebung):
            raise TagesplanFehler(f"kein OKF-Bundle (ohne index.md): {umgebung}")
        return Path(umgebung)
    hier = Path.cwd()
    for kandidat in (hier, *hier.parents):
        if _ist_bundle(kandidat / "wissen"):
            return kandidat / "wissen"
    raise TagesplanFehler("kein OKF-Bundle gefunden (kein wissen/ mit index.md)")


def _json_text(daten):
    return json.dumps(daten, indent=2, ensure_ascii=False) + "\n"


def _befund_zeilen(bericht, mit_warnungen=True):
    """Befundzeilen im Textformat ``Schritt <nr|-> <feld>: <meldung>``."""
    zeilen = []
    for befund in bericht["fehler"]:
        nr = befund["nr"] if befund["nr"] is not None else "-"
        zeilen.append(f"Schritt {nr} {befund['feld']}: {befund['meldung']}")
    if mit_warnungen:
        for befund in bericht["warnungen"]:
            nr = befund["nr"] if befund["nr"] is not None else "-"
            zeilen.append(f"Warnung: Schritt {nr}: {befund['meldung']}")
    return zeilen


def _anzahl(zahl, einzahl, mehrzahl):
    return f"{zahl} {einzahl if zahl == 1 else mehrzahl}"


def _abschluss_zeile(bericht):
    if bericht["fehler"]:
        return f"Fehler: {_anzahl(len(bericht['fehler']), 'Befund', 'Befunde')}"
    schritte = _anzahl(bericht["anzahl"], "Schritt", "Schritte")
    if bericht["warnungen"]:
        warnungen = _anzahl(len(bericht["warnungen"]), "Warnung", "Warnungen")
        return f"OK: {schritte}, {warnungen}"
    return f"OK: {schritte}, keine Befunde"


def _build_parser():
    parser = argparse.ArgumentParser(
        description="Tagesplan prüfen und nächsten Schritt liefern.",
    )
    unterbefehle = parser.add_subparsers(
        dest="befehl", required=True, metavar="{pruefen,naechster}"
    )
    for name, hilfe in (
        ("pruefen", "Plan prüfen (Befunde, Gate-Konsistenz, Topologie)"),
        ("naechster", "nächsten Schritt ausgeben"),
    ):
        teil = unterbefehle.add_parser(name, help=hilfe)
        teil.add_argument(
            "--tag", metavar="YYYY-MM-DD", help="Tagesschnitt (Default: neuester)"
        )
        teil.add_argument(
            "--json", action="store_true", help="JSON nach Schema Version 1"
        )
        teil.add_argument(
            "--bundle",
            metavar="PFAD",
            help="OKF-Bundle (Default: BUNDLE_ROOT oder wissen/ im CWD bzw. darüber)",
        )
    return parser


def main(argv=None) -> int:
    try:
        args = _build_parser().parse_args(argv)
    except SystemExit as ausnahme:
        if ausnahme.code is None:
            return 0
        return ausnahme.code if isinstance(ausnahme.code, int) else 2

    if args.tag is not None and not _ist_datum(args.tag):
        print(
            f"Fehler: Ungültiger Tag: {args.tag} (erwartet YYYY-MM-DD)",
            file=sys.stderr,
        )
        return 2
    try:
        wurzel = _bundle_wurzel(args.bundle)
        bericht = pruefe(wurzel, args.tag)
    except TagesplanFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 2

    if args.json:
        print(_json_text(bericht), end="")
    elif args.befehl == "naechster":
        naechster = bericht["naechster"]
        if naechster is None:
            print("kein offener Schritt")
        else:
            print(f"Nr {naechster['nr']} – {naechster['schritt']}")
            if naechster["blockiert_durch"]:
                print(
                    "blockiert durch: " + ", ".join(naechster["blockiert_durch"]),
                    file=sys.stderr,
                )
        for zeile in _befund_zeilen(bericht):
            print(zeile, file=sys.stderr)
    else:
        for zeile in _befund_zeilen(bericht):
            print(zeile)
        print(_abschluss_zeile(bericht))

    if bericht["fehler"] or not bericht["vorhanden"]:
        return 1
    if args.befehl == "naechster" and bericht["naechster"] is None:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
