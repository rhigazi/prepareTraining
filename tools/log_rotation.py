"""Rotationskern für die Wissens-Logs (A58): Parser, Stichtag, Monate, Anker,
Split, Archivierung und Größenwarnung.

Die aktiven Logs ``wissen/log.md`` und ``wissen/entscheidungen/log.md`` werden
an Datums-H2 in Abschnitte zerlegt; alles davor (Titel, Formatkommentar) bleibt
der Kopf. Abschnitte wandern byte-identisch – inklusive Streutext nach einem
Eintrag und CRLF-Zeilenenden. Datums-H2 innerhalb eines Zaun-Blocks (```/~~~)
oder mit kalendarisch ungültigem Datum sind Abschnittstext.

Eintragsdatum ist das Datum der H2, in beiden Formen:

* ``## YYYY-MM-DD`` (Projekt-Log),
* ``## YYYY-MM-DD: Titel`` (Entscheidungslog).

Bausteine:

* P1 – lesender Kern (Parser, Stichtag, Monate, Anker),
* P2 – ``splitte``: mechanischer Split einer Familie über der harten Grenze in
  aktive Teile; kleine Familien bleiben byte-identisch,
* P3 – ``archiviere``: Einträge bis zum Stichtag in Monatsarchive,
* P4 – Atomarität (Temp-Datei + ``os.replace``), Schreibreihenfolge von hinten
  nach vorn, Dedup ohne Verlust textgleicher Einträge, Zählprobe vor dem
  Schreiben, injizierbarer Writer/Entferner,
* P5 – ``kandidat``: Vorwarnung/Hartgrenze je Logdatei.

Das Modul importiert ``tagesstart`` nicht.
"""

import os
import re
import stat
import tempfile
import unicodedata
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ANKER_MAX = 80
ANKER_FALLBACK = "abschnitt"
VORWARNUNG_BYTES = 250 * 1024
HARTE_GRENZE_BYTES = 300 * 1024
# Ein injizierter Writer/Entferner darf auch ``ValueError``/``RuntimeError``
# melden: solche Fehler landen im Report, statt aus der Funktion zu fliegen.
_SCHREIBFEHLER = (OSError, ValueError, RuntimeError)

_DATUMS_H2 = re.compile(r"^## (\d{4}-\d{2}-\d{2})(?::.*)?$")
_ZEILE = re.compile(r"[^\n]*\n|[^\n]+")
_NICHT_ANKER = re.compile(r"[^a-z0-9]+")
_RAND_BINDESTRICHE = re.compile(r"^-+|-+$")
_ENDE_BINDESTRICHE = re.compile(r"-+$")
_KOMBINIERENDE_ZEICHEN = re.compile(r"[\u0300-\u036f]")


def _zeilen(text):
    """Zerlegt nur an ``\\n`` – ``\\r`` und sonstige Zeichen bleiben unangetastet."""
    return _ZEILE.findall(text)


def _datum_der_zeile(zeile):
    """ISO-Datum einer Datums-H2 oder ``None`` (andere ``##`` sind Abschnittstext).

    Nur kalendarisch gültige Daten sind Eintragsgrenzen – ``## 2026-99-99``
    bleibt gewöhnlicher Abschnittstext.
    """
    treffer = _DATUMS_H2.match(zeile.rstrip("\r\n").rstrip())
    if not treffer:
        return None
    try:
        date.fromisoformat(treffer[1])
    except ValueError:
        return None
    return treffer[1]


def _zaun_zustand(zeile, offen):
    """Fence-Zustand nach einer Zeile; die Markerart (```/~~~) wird gemerkt.

    Ein Zaun öffnet mit einer Zeile, die mit ``` oder ~~~ beginnt, und schließt
    nur mit einer Zeile derselben Markerart, die ausschließlich aus Markern
    besteht. Ein Backtick-Zaun öffnet nicht, wenn nach dem Marker-Lauf noch ein
    Backtick folgt (CommonMark: kein Backtick im Info-String) – `` ```code``` ``
    ist Inline-Code. Alles zwischen Zaun-Zeilen ist Code – auch ``## Datum``.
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


def zerlege_log(text):
    """Zerlegt einen Log-Text an Datums-H2 in ``(kopf, abschnitte)``.

    ``abschnitte`` ist eine Liste von ``{"monat", "datum", "text"}`` in
    Dateireihenfolge. ``text`` enthält die Überschrift und alles bis zur
    nächsten Datums-H2 byte-identisch; ohne Datums-H2 ist alles Kopf und die
    Abschnittsliste leer (No-op-Voraussetzung für die Rotation).
    """
    kopf_zeilen = []
    abschnitte = []
    aktuell = None
    zaun = None
    for zeile in _zeilen(text):
        vorheriger_zaun = zaun
        zaun = _zaun_zustand(zeile, zaun)
        datum = (
            None
            if vorheriger_zaun is not None or zaun is not None
            else _datum_der_zeile(zeile)
        )
        if datum is None:
            if aktuell is None:
                kopf_zeilen.append(zeile)
            else:
                aktuell["text"] += zeile
            continue
        aktuell = {"monat": datum[:7], "datum": datum, "text": zeile}
        abschnitte.append(aktuell)
    return "".join(kopf_zeilen), abschnitte


def zaehle_eintraege(text):
    """Zählt die Einträge eines Log-Texts (nur Datums-H2, beide Formen)."""
    return len(zerlege_log(text)[1])


def _stichtag_iso(stichtag):
    if isinstance(stichtag, datetime):
        return stichtag.date().isoformat()
    if isinstance(stichtag, date):
        return stichtag.isoformat()
    return date.fromisoformat(str(stichtag).strip()).isoformat()


def stichtag_filter(abschnitte, stichtag):
    """Abschnitte mit Eintragsdatum ≤ Stichtag (inklusive Grenze), Reihenfolge bleibt.

    ``stichtag`` ist ISO-Text, ``date`` oder ``datetime``; ein ungültiger
    Stichtag löst ``ValueError`` aus.
    """
    grenze = _stichtag_iso(stichtag)
    return [abschnitt for abschnitt in abschnitte if abschnitt["datum"] <= grenze]


def gruppiere_nach_monat(abschnitte):
    """Gruppiert Abschnitte nach Eintragsmonat: Monate aufsteigend, Einträge in Dateireihenfolge."""
    gruppen = {}
    for abschnitt in abschnitte:
        gruppen.setdefault(abschnitt["monat"], []).append(abschnitt)
    return {monat: gruppen[monat] for monat in sorted(gruppen)}


def erstelle_anker(text):
    """Stabiler Anker aus einem Überschriftentext – Python-Spiegel von A38 (detail.js)."""
    roh = text if isinstance(text, str) else ""
    ersetzt = (
        roh.lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )
    ersetzt = unicodedata.normalize("NFD", ersetzt)
    ersetzt = _KOMBINIERENDE_ZEICHEN.sub("", ersetzt)
    ersetzt = _NICHT_ANKER.sub("-", ersetzt)
    ersetzt = _RAND_BINDESTRICHE.sub("", ersetzt)
    # Kürzen ohne hängenden Bindestrich; leerer Text bleibt verlinkbar.
    gekuerzt = _ENDE_BINDESTRICHE.sub("", ersetzt[:ANKER_MAX])
    return gekuerzt or ANKER_FALLBACK


def erstelle_anker_vergabe():
    """Anker-Vergabe für ein Dokument: gleiche Titel werden ``-2``, ``-3`` … (A38)."""
    zaehler = {}

    def vergib(text):
        basis = erstelle_anker(text)
        nummer = zaehler.get(basis, 0) + 1
        zaehler[basis] = nummer
        return basis if nummer == 1 else f"{basis}-{nummer}"

    return vergib


_FORTSETZUNG = re.compile(r"^(?P<stamm>.+)-(?P<nummer>\d+)\.md$")
# Archivnamen ``log-<YYYY-MM>.md`` und ``log-<YYYY-MM>-2.md`` sehen wie eine
# Fortsetzung aus (``log-2026`` + Teil 11); das Monatsschema hat Vorrang.
_ARCHIV_FAMILIE = re.compile(r"^(?P<stamm>.+-\d{4}-\d{2})(?:-(?P<nummer>\d+))?\.md$")


def _bytes(text):
    return len(text.encode("utf-8"))


def _verbinde(links, rechts):
    """Hängt Textstücke mit Leerzeilen-Blocktrenner aneinander.

    Endet ``links`` nicht auf eine Leerzeile, wird eine ergänzt, damit eine
    folgende ``## ``-Überschrift nicht am Vorgängerabschnitt klebt. Der
    Abschnittstext selbst bleibt unverändert; der Trenner übernimmt die
    Zeilenenden des linken Textes (CRLF bleibt CRLF).
    """
    if not links or not rechts:
        return links + rechts
    trenner = "\r\n" if "\r\n" in links else "\n"
    if links.endswith(trenner * 2):
        return links + rechts
    if links.endswith(trenner):
        return links + trenner + rechts
    return links + trenner + trenner + rechts


def _familie(pfad):
    """Basisdatei, vorhandene Teile (Teil 1 zuerst) und Familienfehler.

    Eine Fortsetzung ``log-2.md`` gehört zur Familie ``log.md``; Lücken in der
    Nummerierung werden übersprungen, aber nie eine Fremddatei aufgenommen.
    Ein Monatsarchiv ``log-<YYYY-MM>.md`` (mit ``-2`` …) bildet seine eigene
    Familie und wird nicht als Fortsetzung von ``log-YYYY.md`` gelesen.
    Kollidieren zwei Namen auf derselben Teilnummer (``log-2.md`` und
    ``log-02.md``), gewinnt deterministisch der lexikografisch erste Name und
    die Kollision wird als Fehler gemeldet – statt sie still zu überschreiben.
    """
    pfad = Path(pfad)
    archiv_treffer = _ARCHIV_FAMILIE.match(pfad.name)
    treffer = _FORTSETZUNG.match(pfad.name)
    if archiv_treffer:
        stamm = archiv_treffer["stamm"]
    elif treffer and int(treffer["nummer"]) >= 2:
        stamm = treffer["stamm"]
    elif pfad.name.endswith(".md"):
        stamm = pfad.name[:-3]
    else:
        return pfad, ([pfad] if pfad.is_file() else []), []
    basis = pfad.with_name(f"{stamm}.md")
    muster = re.compile(r"^" + re.escape(stamm) + r"(?:-(?P<nummer>\d+))?\.md$")
    gefunden = {}
    fehler = []
    if pfad.parent.is_dir():
        for kind in sorted(pfad.parent.iterdir()):
            if not kind.is_file():
                continue
            passt = muster.match(kind.name)
            if not passt:
                continue
            nummer = int(passt["nummer"]) if passt["nummer"] else 1
            if nummer in gefunden:
                fehler.append(
                    f"Teil {nummer} doppelt vergeben: "
                    f"{gefunden[nummer].name} und {kind.name}"
                )
                continue
            gefunden[nummer] = kind
    return basis, [gefunden[nummer] for nummer in sorted(gefunden)], fehler


def _lese(pfad):
    with open(pfad, "r", encoding="utf-8", newline="") as datei:
        return datei.read()


def _temp_weg(pfad):
    """Entfernt eine Temp-Datei, ohne den ursprünglichen Fehler zu verdecken."""
    try:
        os.remove(pfad)
    except OSError:
        pass


def _schreibe(pfad, inhalt):
    """Default-Writer: schreibt atomar über eine Temp-Datei im Zielverzeichnis.

    Bytes exakt (kein Zeilenenden-Umbau). Erst wenn der Text vollständig
    geschrieben ist, ersetzt ``os.replace`` die Zieldatei. Bei jeder Ausnahme
    wird die Temp-Datei entfernt und der Deskriptor geschlossen – es bleibt
    weder eine halbe Datei noch ein ``.tmp``-Rest oder ein offener fd zurück.
    Fehlende Zielverzeichnisse werden angelegt (ein injizierter Writer regelt
    das selbst). Die Dateirechte bleiben erhalten; neue Dateien bekommen die
    üblichen Rechte laut umask (eine Temp-Datei bringt sonst 0600 mit).
    """
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    rechte = stat.S_IMODE(ziel.stat().st_mode) if ziel.exists() else None
    griff, temp = tempfile.mkstemp(
        dir=ziel.parent, prefix=f".{ziel.name}.", suffix=".tmp"
    )
    try:
        datei = os.fdopen(griff, "wb")
    except BaseException:
        os.close(griff)
        _temp_weg(temp)
        raise
    try:
        with datei:
            datei.write(inhalt.encode("utf-8"))
        if rechte is None:
            umask = os.umask(0)
            os.umask(umask)
            rechte = 0o666 & ~umask
        os.chmod(temp, rechte)
        os.replace(temp, ziel)
    except BaseException:
        _temp_weg(temp)
        raise


def _entferne(pfad):
    """Default-Entferner für überzählige Teile einer Familie."""
    os.remove(pfad)


def _entferne_nichts(pfad):
    """Platzhalter beim injizierten Writer: echte Dateien bleiben stehen."""


def _waehle_entferner(schreibe, entferne):
    """Entfern-Funktion des Laufs und ob sie echte Dateien löscht.

    Inijiziert hat Vorrang; ohne ``entferne``, aber mit injiziertem Writer,
    läuft ein No-op, damit ein Test keine echten Dateien verliert. Der Report
    unterscheidet danach geplante (``entfernen``) und tatsächlich erfolgte
    Entfernungen (``entfernt``).
    """
    if entferne is not None:
        return entferne, True
    if schreibe is not None:
        return _entferne_nichts, False
    return _entferne, True


def _verteile(kopf, abschnitte, grenze):
    """Packt Abschnitte in Teile ≤ ``grenze``; liefert ``(Teile, Fehler)``.

    Teil 1 beginnt mit dem Kopf, die übrigen Teile enthalten nur Abschnitte.
    Jeder Teil erhält mindestens einen Eintrag (außer einem reinen Kopf-Teil).
    """
    if _bytes(kopf) > grenze:
        return None, f"Kopf überschreitet die harte Grenze ({_bytes(kopf)} B)"
    verteilung = []
    text = kopf
    eintraege = []
    for abschnitt in abschnitte:
        groesse = _bytes(abschnitt["text"])
        if groesse > grenze:
            return None, (
                f"Eintrag {abschnitt['datum']} überschreitet die harte Grenze"
                f" ({groesse} B) – nicht zerlegbar"
            )
        kandidat = _verbinde(text, abschnitt["text"])
        if _bytes(kandidat) > grenze:
            if not eintraege:
                return None, (
                    "Kopf und erster Eintrag überschreiten gemeinsam die harte Grenze"
                )
            verteilung.append({"text": text, "eintraege": eintraege})
            text = ""
            eintraege = []
            kandidat = abschnitt["text"]
        text = kandidat
        eintraege.append(abschnitt)
    verteilung.append({"text": text, "eintraege": eintraege})
    return verteilung, None


def _lese_familie(teil_dateien):
    """Liest alle Teile einer Familie; liefert ``(Texte, Fehler)``."""
    texte = {}
    fehler = []
    for teil in teil_dateien:
        try:
            texte[teil] = _lese(teil)
        except (OSError, UnicodeDecodeError) as lesefehler:
            fehler.append(f"{teil}: nicht lesbar ({lesefehler})")
    return texte, fehler


def _familienabschnitte(texte, verworfen=None):
    """Abschnitte mehrerer Teile in Familienreihenfolge, dateiübergreifend dedupliziert.

    Textgleiche Einträge **innerhalb** einer Datei bleiben erhalten – es sind
    eigenständige Einträge, auch in einer Fortsetzung. Erst ab dem zweiten Teil
    wird gegen die Abschnitte der *vorherigen* Teile dedupliziert (eine
    Fortsetzung kann denselben Eintrag erneut tragen); dafür wird je Teil ein
    Schnappschuss des Vorherbestands gebildet, damit sich der laufende Teil
    nicht selbst wegdedupliziert. Abschließende Umbrüche zählen beim Vergleich
    nicht mit (der Split ergänzt Leerzeilen-Blocktrenner, ohne den Abschnitt zu
    ändern). ``verworfen`` ist ein optionaler ``Counter``, der genau diese
    zulässigen Dedup-Treffer zählt.
    """
    abschnitte = []
    gesehen = set()
    for nummer, text in enumerate(texte):
        vorherige = set(gesehen)
        for abschnitt in zerlege_log(text)[1]:
            schluessel = abschnitt["text"].rstrip("\r\n")
            if nummer and schluessel in vorherige:
                if verworfen is not None:
                    verworfen[schluessel] += 1
                continue
            gesehen.add(schluessel)
            abschnitte.append(abschnitt)
    return abschnitte


def _multiset_der_abschnitte(abschnitte):
    """Multiset der Abschnittstexte (ohne abschließende Umbrüche)."""
    return Counter(abschnitt["text"].rstrip("\r\n") for abschnitt in abschnitte)


def _roh_multiset(texte):
    """Multiset aller Abschnitte je Datei – ohne jede Dedup, Duplikate zählen mit."""
    zaehler = Counter()
    for text in texte:
        zaehler.update(_multiset_der_abschnitte(zerlege_log(text)[1]))
    return zaehler


def _fuehre_zusammen(teil_dateien, texte):
    """Führt die Teile einer Familie zusammen.

    Liefert ``(kopf, abschnitte, eintraege_vorher, verworfen, fehler)``: Der
    erste vorhandene Kopf gilt; ein abweichender Kopf in einer Fortsetzung ist
    ein Fehler (ein identischer wird still dedupliziert). Abschnitte stehen in
    Familienreihenfolge und sind nur dateiübergreifend dedupliziert (siehe
    ``_familienabschnitte``); ``verworfen`` zählt diese Dedup-Treffer, damit die
    Zählprobe Rohbestand minus bewusste Dedup prüfen kann.
    """
    kopf = ""
    fehler = []
    vorher = 0
    for teil in teil_dateien:
        teil_kopf, teil_abschnitte = zerlege_log(texte[teil])
        if teil_kopf:
            if not kopf:
                kopf = teil_kopf
            elif teil_kopf != kopf:
                fehler.append(f"{teil}: Fortsetzung enthält einen eigenen Kopf")
        vorher += len(teil_abschnitte)
    verworfen = Counter()
    abschnitte = _familienabschnitte(
        (texte[teil] for teil in teil_dateien), verworfen
    )
    return kopf, abschnitte, vorher, verworfen, fehler


def _plane_familie(basis, kopf, abschnitte, alt_texte):
    """Verteilt Abschnitte auf die Teile der Familie.

    Liefert ``(ziele, teile, fehler)``: ``ziele`` ist ``{Pfad: Inhalt}``, ``teile``
    die Report-Liste je Zieldatei (mit Bytes vorher/nachher und Eintragszahl).
    """
    verteilung, fehler = _verteile(kopf, abschnitte, HARTE_GRENZE_BYTES)
    if fehler:
        return None, [], fehler
    ziele = {}
    teile = []
    for nummer, teil in enumerate(verteilung, start=1):
        ziel = basis if nummer == 1 else basis.with_name(f"{basis.stem}-{nummer}.md")
        ziele[ziel] = teil["text"]
        teile.append(
            {
                "datei": str(ziel),
                "teil": nummer,
                "bytes_vorher": _bytes(alt_texte.get(ziel, "")),
                "bytes_nachher": _bytes(teil["text"]),
                "eintraege": len(teil["eintraege"]),
            }
        )
    return ziele, teile, None


def _archiv_familie(verzeichnis, monat):
    """Basisdatei, vorhandene Teile und Fehler einer Monatsarchiv-Familie.

    Schema: ``log-<YYYY-MM>.md``, Fortsetzungen ``log-<YYYY-MM>-2.md`` … –
    Monat plus Teilnummer, damit die App sie später auflisten kann.
    """
    stamm = f"log-{monat}"
    basis = Path(verzeichnis) / f"{stamm}.md"
    muster = re.compile(r"^" + re.escape(stamm) + r"(?:-(?P<nummer>\d+))?\.md$")
    gefunden = {}
    fehler = []
    if Path(verzeichnis).is_dir():
        for kind in sorted(Path(verzeichnis).iterdir()):
            if not kind.is_file():
                continue
            passt = muster.match(kind.name)
            if not passt:
                continue
            nummer = int(passt["nummer"]) if passt["nummer"] else 1
            if nummer in gefunden:
                fehler.append(
                    f"Teil {nummer} doppelt vergeben: "
                    f"{gefunden[nummer].name} und {kind.name}"
                )
                continue
            gefunden[nummer] = kind
    return basis, [gefunden[nummer] for nummer in sorted(gefunden)], fehler


def splitte(pfad, jetzt=None, schreibe=None, entferne=None):
    """Verteilt eine aktive Wissens-Log-Familie mechanisch in Teile ≤ 300 KiB.

    Eingang ist Teil 1 (``log.md``) oder eine Fortsetzung (``log-2.md`` …): alle
    vorhandenen Teile der Familie werden gelesen, ihre Einträge dateiübergreifend
    dedupliziert, nach Eintragsdatum absteigend sortiert und an Eintragsgrenzen
    in Teile ≤ ``HARTE_GRENZE_BYTES`` gepackt. Teil 1 trägt den Kopf und den
    neuesten Inhalt, Fortsetzungen heißen ``log-2.md``, ``log-3.md`` … und
    enthalten nur Abschnitte verbatim. Es wird nichts archiviert und nichts
    inhaltlich ausgewählt. Überzählige Fortsetzungen der Familie werden nach
    erfolgreichem Schreiben entfernt; Fremddateien nie.

    Auslöser ist allein die harte Grenze **je Datei**: überschreitet keine Datei
    der Familie ``HARTE_GRENZE_BYTES``, ist der Lauf ein No-op und lässt jede
    Datei byte-identisch – auch wenn die Summe darüber liegt oder die Einträge
    nicht absteigend sortiert sind.

    ``jetzt`` wird für die einheitliche Signatur mit dem Archivieren akzeptiert
    (der Split braucht keinen Zeitbezug). ``schreibe`` ist ein injizierbarer
    Writer ``(pfad, inhalt)``, ``entferne`` ein injizierbarer Entferner
    ``(pfad)`` (P4); bei injiziertem Writer wird ohne ``entferne`` nichts
    gelöscht. Beide dürfen ``OSError``, ``ValueError`` oder ``RuntimeError``
    melden – der Fehler landet im Report, statt aus der Funktion zu fliegen.
    Der Default-Writer schreibt atomar und erhält Zeichen wie Zeilenenden (CRLF)
    byte-identisch. Geschrieben wird von hinten nach vorn, die aktive Datei
    zuletzt; jede Datei ist alles-oder-nichts.

    Liefert den Bericht: ``datei``, ``basis``, ``teile`` (je Teil ``datei``,
    ``teil``, ``bytes_vorher``, ``bytes_nachher``, ``eintraege``), ``verworfen``
    (Anzahl der dateiübergreifend deduplizierten Abschnitte), ``entfernen``
    (geplante Entfernungen, je Datei ``datei``/``bytes``), ``entfernt``
    (tatsächlich entfernte Dateien), ``eintraege_vorher``, ``eintraege_nachher``,
    ``zaehlprobe_ok`` (Rohbestand minus ``verworfen`` == geplanter Bestand,
    ``None`` bei Fehlern), ``geschrieben`` und ``fehler``. Ist die Teilung
    kanonisch und nichts zu entfernen, ist der Lauf ein No-op und schreibt
    nichts. ``eintraege_vorher`` zählt die vorhandenen Einträge (mit Duplikaten),
    ``eintraege_nachher`` den zusammengeführten Bestand. Bei jedem Fehler wird
    nicht geschrieben und nicht gelöscht.
    """
    pfad = Path(pfad)
    basis, teil_dateien, familienfehler = _familie(pfad)
    bericht = {
        "datei": str(pfad),
        "basis": str(basis),
        "teile": [],
        "verworfen": 0,
        "entfernen": [],
        "entfernt": [],
        "eintraege_vorher": 0,
        "eintraege_nachher": 0,
        "zaehlprobe_ok": None,
        "geschrieben": False,
        "fehler": list(familienfehler),
    }
    if not pfad.is_file():
        bericht["fehler"].append(f"{pfad}: Datei fehlt")
    if bericht["fehler"]:
        return bericht

    alt_texte, lesefehler = _lese_familie(teil_dateien)
    bericht["fehler"].extend(lesefehler)
    if lesefehler:
        return bericht

    kopf, abschnitte, bericht["eintraege_vorher"], verworfen, kopf_fehler = (
        _fuehre_zusammen(teil_dateien, alt_texte)
    )
    bericht["fehler"].extend(kopf_fehler)
    bericht["eintraege_nachher"] = len(abschnitte)
    bericht["verworfen"] = sum(verworfen.values())
    # Jeder Fehler bis hier (lesen, Kopfkonflikt) bricht ab, bevor geschrieben
    # oder gelöscht wird.
    if bericht["fehler"]:
        return bericht

    # P2-Auslöser: nur eine Datei über der harten Grenze wird umverteilt.
    groesster_teil = max((_bytes(inhalt) for inhalt in alt_texte.values()), default=0)
    if groesster_teil <= HARTE_GRENZE_BYTES:
        # Nichts geschrieben: der Bestand bleibt, wie er ist.
        bericht["zaehlprobe_ok"] = True
        return bericht

    abschnitte.sort(key=lambda abschnitt: abschnitt["datum"], reverse=True)

    ziele, bericht["teile"], verteilfehler = _plane_familie(
        basis, kopf, abschnitte, alt_texte
    )
    if verteilfehler:
        bericht["fehler"].append(verteilfehler)
        return bericht

    erwartet = _roh_multiset(alt_texte[teil] for teil in teil_dateien)
    geplant = _multiset_der_abschnitte(
        abschnitt
        for inhalt in ziele.values()
        for abschnitt in zerlege_log(inhalt)[1]
    )
    bericht["zaehlprobe_ok"] = (erwartet - verworfen) == geplant
    if not bericht["zaehlprobe_ok"]:
        bericht["fehler"].append(
            "Zählprobe fehlgeschlagen: Bestand der Teile weicht vom Ausgangsbestand ab"
        )
        return bericht

    # Von hinten nach vorn schreiben, die aktive Datei zuletzt (P4).
    zu_schreiben = [
        (ziel, text)
        for ziel, text in reversed(list(ziele.items()))
        if alt_texte.get(ziel) != text
    ]
    zu_entfernen = [teil for teil in teil_dateien if teil not in ziele]
    bericht["entfernen"] = [
        {"datei": str(alt), "bytes": _bytes(alt_texte[alt])} for alt in zu_entfernen
    ]
    if not zu_schreiben and not zu_entfernen:
        return bericht

    schreiber = schreibe or _schreibe
    entfern, entfernt_echt = _waehle_entferner(schreibe, entferne)
    for ziel, inhalt in zu_schreiben:
        try:
            schreiber(str(ziel), inhalt)
        except _SCHREIBFEHLER as schreibfehler:
            bericht["fehler"].append(
                f"{ziel}: Schreiben fehlgeschlagen ({schreibfehler})"
            )
            return bericht
        bericht["geschrieben"] = True
    for eintrag in bericht["entfernen"]:
        try:
            entfern(eintrag["datei"])
        except _SCHREIBFEHLER as entfernenfehler:
            bericht["fehler"].append(
                f"{eintrag['datei']}: Entfernen fehlgeschlagen ({entfernenfehler})"
            )
            continue
        bericht["geschrieben"] = True
        if entfernt_echt:
            bericht["entfernt"].append(eintrag)
    return bericht


def archiviere(
    pfad,
    archiv_verzeichnis,
    stichtag,
    jetzt=None,
    trockenlauf=True,
    schreibe=None,
    entferne=None,
):
    """Archiviert Einträge einer aktiven Wissens-Log-Familie bis zum Stichtag.

    Eingang ist Teil 1 (``log.md``) oder eine Fortsetzung; alle aktiven Teile
    werden zusammengeführt und dateiübergreifend dedupliziert – textgleiche
    Einträge innerhalb einer Datei bleiben erhalten. Einträge mit Datum ≤
    ``stichtag`` (inklusive) wandern nach Eintragsmonat in Monatsarchive unter
    ``archiv_verzeichnis``: ``log-<YYYY-MM>.md`` mit Fortsetzungen
    ``log-<YYYY-MM>-2.md`` … (Monat plus Teilnummer). Ein vorhandenes Monatsarchiv
    wird fortgeschrieben, nicht überschrieben: vorhandene Einträge + neue
    migrieren, gegen den vorhandenen Archivbestand deduplizieren, nach Datum
    absteigend sortieren und in Teile ≤ ``HARTE_GRENZE_BYTES`` packen. Die
    aktiven Teile werden nur dann neu verteilt, wenn tatsächlich Einträge
    migriert wurden; sonst bleibt die aktive Datei byte-identisch (T4). Leer
    gewordene überzählige aktive Fortsetzungen werden erst nach erfolgreichem
    Schreiben entfernt (nur Familienmitglieder).

    Neue Archivteile erhalten keinen Kopf; ein vorhandener Archivkopf bleibt
    byte-identisch erhalten (ein abweichender Kopf zwischen Archivteilen ist ein
    Fehler). ``trockenlauf=True`` (Default) schreibt und löscht nichts, der
    Bericht zeigt nur die geplanten Zieldateien mit Einträgen und Bytes.

    ``stichtag`` ist ISO-Text, ``date`` oder ``datetime``; ein ungültiger
    Stichtag löst ``ValueError`` aus (P6: Exit 2). ``schreibe`` ist ein
    injizierbarer Writer ``(pfad, inhalt)``, ``entferne`` ein injizierbarer
    Entferner ``(pfad)`` (P4); bei injiziertem Writer wird ohne ``entferne``
    nichts gelöscht. Beide dürfen ``OSError``, ``ValueError`` oder
    ``RuntimeError`` melden – der Fehler landet im Report, statt aus der
    Funktion zu fliegen. Der Default-Writer schreibt atomar (Temp-Datei +
    ``os.replace``) und erhält Zeichen und Zeilenenden (CRLF) byte-identisch.
    Eine fehlende Eingabedatei ist kein Fehler (nichts zu archivieren, wie T4).

    Geschrieben wird von hinten nach vorn: Archivteile (höchste Teilnummer
    zuerst), dann die aktiven Teile, die aktive Datei zuletzt; jede Datei ist
    alles-oder-nichts. Vor jedem Schreiben läuft eine Zählprobe: Rohbestand
    (Multiset je Datei, Duplikate eingerechnet) minus der gezählten zulässigen
    Dedup muss dem geplanten Bestand entsprechen; bei Abweichung wird laut
    gemeldet und nicht geschrieben bzw. gelöscht. Bei jedem Fehler unterbleibt
    das Schreiben bzw. Löschen; ``geschrieben`` ist nur dann ``True``, wenn
    tatsächlich eine Datei geschrieben oder entfernt wurde.

    Bericht: ``datei``, ``basis``, ``archiv``, ``stichtag``, ``trockenlauf``,
    ``aktiv`` und ``archive`` (je Zieldatei ``datei``/``teil``/``bytes_vorher``/
    ``bytes_nachher``/``eintraege``; je Monat zusätzlich ``monat``, ``migriert``
    (aus dem aktiven Bestand entnommen), ``duplikate`` (davon im Archiv schon
    vorhanden) und ``entfernen``), ``verworfen`` (Summe der Familien-Dedup),
    ``duplikate``, ``entfallen`` (``verworfen`` + ``duplikate``), ``entfernen``
    (geplante Entfernungen der aktiven Teile), ``entfernt`` (tatsächlich
    entfernte Dateien), ``migriert``, ``eintraege_vorher``/``eintraege_nachher``
    (je ``aktiv``, ``archiv`` der berührten Monatsarchive und ``gesamt``),
    ``zaehlprobe_ok`` (``None`` bei Fehlern), ``geschrieben`` und ``fehler``.
    """
    grenze = _stichtag_iso(stichtag)
    pfad = Path(pfad)
    archiv_verzeichnis = Path(archiv_verzeichnis)
    basis, teil_dateien, familienfehler = _familie(pfad)
    bericht = {
        "datei": str(pfad),
        "basis": str(basis),
        "archiv": str(archiv_verzeichnis),
        "stichtag": grenze,
        "trockenlauf": trockenlauf,
        "aktiv": [],
        "archive": [],
        "verworfen": 0,
        "duplikate": 0,
        "entfallen": 0,
        "entfernen": [],
        "entfernt": [],
        "migriert": 0,
        "eintraege_vorher": {"aktiv": 0, "archiv": 0, "gesamt": 0},
        "eintraege_nachher": {"aktiv": 0, "archiv": 0, "gesamt": 0},
        "zaehlprobe_ok": None,
        "geschrieben": False,
        "fehler": list(familienfehler),
    }
    # T4: eine fehlende Datei ist kein Fehler – es gibt nichts zu archivieren.
    if not pfad.is_file() or bericht["fehler"]:
        return bericht

    alt_aktiv, lesefehler = _lese_familie(teil_dateien)
    if lesefehler:
        bericht["fehler"].extend(lesefehler)
        return bericht
    (
        kopf_aktiv,
        abschnitte_aktiv,
        vorher_aktiv,
        aktiv_verworfen,
        kopf_fehler,
    ) = _fuehre_zusammen(teil_dateien, alt_aktiv)
    bericht["fehler"].extend(kopf_fehler)

    zu_archivieren = stichtag_filter(abschnitte_aktiv, grenze)
    bleibt = [
        abschnitt for abschnitt in abschnitte_aktiv if abschnitt["datum"] > grenze
    ]
    bleibt.sort(key=lambda abschnitt: abschnitt["datum"], reverse=True)
    monate = gruppiere_nach_monat(zu_archivieren)

    # Zählprobe-Bestand: Roh-Multiset je Datei (Duplikate eingerechnet) direkt
    # aus den Dateitexten; zulässige Dedup wird explizit gezählt und abgezogen.
    erwartet = _roh_multiset(alt_aktiv[teil] for teil in teil_dateien)
    verworfen = Counter(aktiv_verworfen)
    entfallen = Counter(aktiv_verworfen)
    alt_bestaende = dict(alt_aktiv)
    archiv_vorher = 0
    archiv_nachher = 0
    zu_schreiben = {}

    for monat, neue in monate.items():
        archiv_basis, archiv_teile, archiv_fehler = _archiv_familie(
            archiv_verzeichnis, monat
        )
        bericht["fehler"].extend(archiv_fehler)
        alt_archiv, archiv_lesefehler = _lese_familie(archiv_teile)
        if archiv_lesefehler:
            bericht["fehler"].extend(archiv_lesefehler)
            continue
        alt_bestaende.update(alt_archiv)
        erwartet.update(_roh_multiset(alt_archiv[teil] for teil in archiv_teile))
        (
            kopf_archiv,
            abschnitte_archiv,
            vorher_archiv,
            archiv_verworfen,
            archiv_kopf_fehler,
        ) = _fuehre_zusammen(archiv_teile, alt_archiv)
        bericht["fehler"].extend(archiv_kopf_fehler)
        verworfen.update(archiv_verworfen)
        entfallen.update(archiv_verworfen)
        archiv_vorher += vorher_archiv
        # Dedup gegen den vorhandenen Archivbestand – mehrfach vorhandene
        # Einträge migrieren entsprechend ihrer Anzahl.
        bekannt = _multiset_der_abschnitte(abschnitte_archiv)
        neu = []
        for abschnitt in neue:
            schluessel = abschnitt["text"].rstrip("\r\n")
            if bekannt[schluessel] > 0:
                bekannt[schluessel] -= 1
                entfallen[schluessel] += 1
                continue
            neu.append(abschnitt)
        abschnitte_archiv.extend(neu)
        abschnitte_archiv.sort(key=lambda abschnitt: abschnitt["datum"], reverse=True)
        ziele, teile, verteilfehler = _plane_familie(
            archiv_basis, kopf_archiv, abschnitte_archiv, alt_archiv
        )
        if verteilfehler:
            bericht["fehler"].append(f"{archiv_basis}: {verteilfehler}")
            continue
        # Archivteile von hinten nach vorn, dann die aktiven Teile (P4).
        zu_schreiben.update(reversed(list(ziele.items())))
        archiv_nachher += len(abschnitte_archiv)
        bericht["migriert"] += len(neue)
        bericht["duplikate"] += len(neue) - len(neu)
        bericht["archive"].append(
            {
                "monat": monat,
                "migriert": len(neue),
                "duplikate": len(neue) - len(neu),
                "teile": teile,
                "entfernen": [
                    {"datei": str(alt), "bytes": _bytes(alt_archiv[alt])}
                    for alt in archiv_teile
                    if alt not in ziele
                ],
            }
        )

    # Ohne Migration bleibt die aktive Familie unangetastet (T4): kein
    # Umschreiben nur wegen der Sortierung.
    if bericht["migriert"] > 0:
        aktive_ziele, bericht["aktiv"], aktiver_verteilfehler = _plane_familie(
            basis, kopf_aktiv, bleibt, alt_aktiv
        )
        if aktiver_verteilfehler:
            bericht["fehler"].append(f"{basis}: {aktiver_verteilfehler}")
        else:
            zu_schreiben.update(reversed(list(aktive_ziele.items())))
            bericht["entfernen"] = [
                {"datei": str(alt), "bytes": _bytes(alt_aktiv[alt])}
                for alt in teil_dateien
                if alt not in aktive_ziele
            ]

    bericht["verworfen"] = sum(verworfen.values())
    bericht["entfallen"] = sum(entfallen.values())
    bericht["eintraege_vorher"] = {
        "aktiv": vorher_aktiv,
        "archiv": archiv_vorher,
        "gesamt": vorher_aktiv + archiv_vorher,
    }
    bericht["eintraege_nachher"] = {
        "aktiv": len(bleibt),
        "archiv": archiv_nachher,
        "gesamt": len(bleibt) + archiv_nachher,
    }
    if bericht["fehler"]:
        return bericht

    geplant = _multiset_der_abschnitte(
        abschnitt
        for inhalt in zu_schreiben.values()
        for abschnitt in zerlege_log(inhalt)[1]
    )
    if not zu_archivieren:
        # Nichts zu migrieren: die aktive Familie bleibt unverändert stehen.
        geplant.update(_multiset_der_abschnitte(abschnitte_aktiv))
    bericht["zaehlprobe_ok"] = (erwartet - entfallen) == geplant
    if not bericht["zaehlprobe_ok"]:
        bericht["fehler"].append(
            "Zählprobe fehlgeschlagen: Bestand weicht vor dem Schreiben ab"
        )
        return bericht

    if trockenlauf:
        return bericht

    schreiber = schreibe or _schreibe
    entfern, entfernt_echt = _waehle_entferner(schreibe, entferne)
    for ziel, inhalt in zu_schreiben.items():
        if alt_bestaende.get(ziel) == inhalt:
            continue
        try:
            schreiber(str(ziel), inhalt)
        except _SCHREIBFEHLER as schreibfehler:
            bericht["fehler"].append(
                f"{ziel}: Schreiben fehlgeschlagen ({schreibfehler})"
            )
            return bericht
        bericht["geschrieben"] = True
    geplante_entfernungen = list(bericht["entfernen"])
    for archiv_eintrag in bericht["archive"]:
        geplante_entfernungen.extend(archiv_eintrag["entfernen"])
    for eintrag in geplante_entfernungen:
        try:
            entfern(eintrag["datei"])
        except _SCHREIBFEHLER as entfernenfehler:
            bericht["fehler"].append(
                f"{eintrag['datei']}: Entfernen fehlgeschlagen ({entfernenfehler})"
            )
            continue
        bericht["geschrieben"] = True
        if entfernt_echt:
            bericht["entfernt"].append(eintrag)
    return bericht


def kandidat(pfad):
    """Größenwarnung für eine Logdatei – aktiver Teil oder Archivteil (AK-4).

    Liefert ``None``, wenn die Datei fehlt oder unter ``VORWARNUNG_BYTES``
    bleibt, sonst ``{"datei", "bytes", "eintraege", "stufe"}`` mit ``stufe``
    „vorwarnung“ (über der Vorwarnung) oder „hartgrenze“ (über
    ``HARTE_GRENZE_BYTES``; die Grenze selbst zählt noch nicht). Die Datei wird
    nur gelesen, nie geschrieben.
    """
    ziel = Path(pfad)
    if not ziel.is_file():
        return None
    groesse = ziel.stat().st_size
    if groesse > HARTE_GRENZE_BYTES:
        stufe = "hartgrenze"
    elif groesse > VORWARNUNG_BYTES:
        stufe = "vorwarnung"
    else:
        return None
    try:
        eintraege = zaehle_eintraege(_lese(ziel))
    except (OSError, UnicodeDecodeError):
        # Größenwarnung bleibt gültig; die Eintragszahl ist nur informativ.
        eintraege = 0
    return {
        "datei": str(ziel),
        "bytes": groesse,
        "eintraege": eintraege,
        "stufe": stufe,
    }
