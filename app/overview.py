"""Lese-API-Logik: Übersichtsliste, Dateidetail und Nachträge (framework-frei).

Basis sind :mod:`okf_bundle` (Pfadschutz, Frontmatter-I/O, Scan) und
:mod:`status` (UI-Status, owner-Default). Die Übersicht listet alle
namensbasiert nicht-reservierten ``.md``-Dateien, absteigend nach
``zuletzt_geaendert`` (Datei-Mtime, ISO 8601) und bei Gleichstand aufsteigend
nach ``path``; Archivdateien sind sichtbar und tragen in der Liste dasselbe
``schreibgeschuetzt``-Signal wie :func:`details`.

Eine einzelne unlesbare Datei darf die Übersicht nicht scheitern lassen;
Fehlermeldungen nennen nie Dateipfade oder OS-Details.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import arbeitsstand
import freigabe
import kennung
import okf_bundle
import status

# A60 P5: Parser/Validator des Tagesplans liegen unter ``tools/`` (wie bei
# ``sessions_api``) — im Dev-Repo definitions/tools, verteilt tools/.
_WERKZEUGE = Path(__file__).resolve().parents[1] / "tools"
if str(_WERKZEUGE) not in sys.path:
    sys.path.insert(0, str(_WERKZEUGE))

import tagesplan  # noqa: E402

UNBEKANNTER_TYP = "unbekannt"
TYP_AUFGABE = "Task"
TYP_WELLE = "Welle"
AUFGABEN_ORDNER = "aufgaben/"
TAGESPLAN_PFAD = "sessions/tagesplan.md"

# A58: Eine Log-Familie besteht aus `log.md` (Teil 1), den aktiven
# Fortsetzungsdateien `log-2.md`, `log-3.md` … und den Archivteilen
# `archiv/log-<YYYY-MM>.md` samt Fortsetzungen `archiv/log-<YYYY-MM>-2.md` …
LOG_TEIL = re.compile(r"^log(?:-(?P<teil>\d+))?\.md$")
# Teile ohne führende Null, damit `log-2026-11-01.md` nicht als Teil 1 zählt.
ARCHIV_TEIL = re.compile(r"^log-(?P<monat>\d{4}-\d{2})(?:-(?P<teil>[1-9]\d*))?\.md$")
# Einzige Quelle für den Ordnernamen ist der Schreibschutz in okf_bundle (A58).
ARCHIV_ORDNER = okf_bundle.ARCHIV_ORDNER
HINWEIS_NICHT_LESBAR = "nicht lesbar"
# Einzige Quelle der neutralen Meldungen ist okf_bundle (keine Pfade/OS-Details).
MELDUNG_NICHT_GEFUNDEN = okf_bundle.MELDUNG_NICHT_GEFUNDEN
MELDUNG_NICHT_LESBAR = okf_bundle.MELDUNG_NICHT_LESBAR

# Markerzeile laut Technischer Spec; Folgezeilen eines Nachtrags beginnen mit ``> ``.
_MARKER = re.compile(
    r"^>\s*\*\*Nachtrag\s*\((?P<autor>[^,)]+),\s*(?P<datum>\d{4}-\d{2}-\d{2})\):\*\*\s*"
    r"(?P<text>.*)$"
)
_FOLGEZEILE = re.compile(r"^>\s?(?P<text>.*)$")


def liste(praefix: str | None = None) -> list[dict]:
    """Übersichtseinträge aller Punkte; ``praefix`` grenzt auf einen Ordner ein.

    ``praefix="aufgaben"`` liefert nur ``aufgaben/*``, ``praefix="wellen"`` nur
    ``wellen/*``. Ohne Präfix erscheinen alle ``.md``-Dateien außer den
    namensbasiert reservierten; Archivdateien bleiben sichtbar. Jeder Eintrag
    trägt ``schreibgeschuetzt`` nach derselben Regel wie :func:`details`
    (reservierter Pfad oder Symlink auf ein reserviertes Ziel, fail-closed).
    """
    pfade = okf_bundle.scan()
    praefix = praefix.strip("/") if praefix else None
    if praefix:
        pfade = [pfad for pfad in pfade if pfad.startswith(f"{praefix}/")]

    eintraege = []
    for pfad in pfade:
        eintrag = _eintrag(pfad)
        if eintrag is not None:
            eintraege.append(eintrag)
    eintraege.sort(key=lambda eintrag: eintrag["path"])
    eintraege.sort(key=lambda eintrag: eintrag["zuletzt_geaendert"], reverse=True)
    return eintraege


def details(pfad: str) -> dict:
    """Dateiinhalt als ``{frontmatter, markdown, nachtraege}``.

    ``ui_status``, ``hinweis`` und ``owner_default`` werden für jede Datei
    top-level aus :mod:`status` abgeleitet (A35) — die einzige Mapping-Quelle;
    die Detailansicht spiegelt die Tabelle nicht mehr. ``owner_default`` ist die
    wirksame Anzeige-Zuständigkeit (explizites ``owner`` vor Status-Default).
    ``schreibgeschuetzt`` (A36) markiert reservierte KI-Dateien und — seit dem
    A58-Nachlauf — jede Datei unterhalb eines ``archiv``-Ordners; die Regel lebt
    ausschließlich in :mod:`okf_bundle`. Seit A62 P1 tragen auch Listeneinträge
    dieses Signal, damit die UI schreibgeschützte Einträge vor der Auswahl
    ausblendet. Aufgaben
    (``type: Task``) erhalten zusätzlich die abgeleiteten Arbeitsstatus-Felder;
    ``frontmatter`` bleibt roh.

    ``fortsetzung`` und ``archiv`` (A58) listen die übrigen aktiven Teile und
    die Archivteile derselben Log-Familie; beide Pfade sind über
    :func:`okf_bundle.resolve_path` geprüft. Für andere Dateien sind beide
    Listen leer.

    Wirft :class:`okf_bundle.BundlePfadFehler` bei Pfadausbruch oder nicht
    zulässiger Endung, :class:`FileNotFoundError`, wenn die Datei fehlt, und
    :class:`PermissionError`, wenn sie nicht lesbar ist. Die Meldungen sind
    neutral und nennen keinen Dateipfad.
    """
    ziel = okf_bundle.resolve_path(pfad)
    if ziel.suffix.lower() != ".md":
        raise okf_bundle.BundlePfadFehler("Nur .md-Dateien sind lesbar")
    if not ziel.is_file():
        raise FileNotFoundError(MELDUNG_NICHT_GEFUNDEN)

    frontmatter, markdown = _lesen(pfad)
    ui_status_wert, hinweis = status.ui_status(frontmatter)
    daten = {
        "frontmatter": frontmatter,
        "markdown": markdown,
        "nachtraege": nachtraege(markdown),
        "ui_status": ui_status_wert,
        "hinweis": hinweis,
        "owner_default": status.owner_default(frontmatter),
        # A36: Schreib-UI-Grenze; auch ein Symlink auf eine reservierte Datei.
        "schreibgeschuetzt": _ist_schreibgeschuetzt(pfad, ziel),
        # A58: aktive Fortsetzungsteile und Archivteile derselben Log-Familie.
        "fortsetzung": fortsetzung(pfad),
        "archiv": archivteile(pfad),
    }
    if _text(frontmatter.get("type")) == TYP_AUFGABE:
        titel = _text(frontmatter.get("title"))
        daten.update(arbeitsstand.ermittle(frontmatter))
        daten["neu"] = not kennung.ist_zugewiesen(titel, Path(pfad).name)
        kennungswert = kennung.kennung_aus_titel(titel)
        if kennungswert:
            daten["kennung"] = kennungswert
        daten["naechste_kennung"] = kennung.naechste_kennung()
        _ergaenze_gate(daten, frontmatter)
    _ergaenze_freigabe(daten, frontmatter)
    if Path(pfad).as_posix() == TAGESPLAN_PFAD:
        daten["tagesplan"] = tagesplan_block()
    return daten


# --- Tagesplan-Block (A60 P5) ----------------------------------------------


def tagesplan_block() -> dict:
    """Lesende Zusammenfassung des Tagesplans für die Übersicht.

    Liefert die Felder ``vorhanden``, ``stand``, ``anzahl``, ``naechster``,
    ``parallel``, ``blockiert`` und ``fehler`` aus dem Bericht des Werkzeugs
    :mod:`tagesplan` (Schema Version 1, verkürzt). Fehlt der Plan oder ist er
    unlesbar, bleibt die Übersicht intakt — es wird nie eine Exception geworfen.
    """
    try:
        bericht = tagesplan.pruefe(okf_bundle.BUNDLE_ROOT)
    except Exception:
        vorhanden = (Path(okf_bundle.BUNDLE_ROOT) / TAGESPLAN_PFAD).is_file()
        return {
            "vorhanden": vorhanden,
            "stand": None,
            "anzahl": 0,
            "naechster": None,
            "parallel": [],
            "blockiert": [],
            "schritte": [],
            "fehler": [
                {
                    "nr": None,
                    "feld": "tagesplan",
                    "meldung": "Tagesplan nicht lesbar.",
                }
            ],
        }
    schritte = []
    for schritt in bericht.get("schritte", []):
        if not isinstance(schritt, dict):
            continue
        schritte.append(
            {
                "nr": schritt.get("nr"),
                "schritt": schritt.get("schritt"),
                "aufgabe": schritt.get("aufgabe"),
                "aufgabe_kennung": schritt.get("aufgabe_kennung"),
                "rolle": schritt.get("rolle"),
                "status": schritt.get("status"),
                "abhaengig_von": list(schritt.get("abhaengig_von") or []),
                "parallel_mit": list(schritt.get("parallel_mit") or []),
                "gate": schritt.get("gate"),
            }
        )
    return {
        "vorhanden": bericht["vorhanden"],
        "stand": bericht["stand"],
        "anzahl": bericht["anzahl"],
        "naechster": bericht["naechster"],
        "parallel": bericht["parallel"],
        "blockiert": bericht["blockiert"],
        "schritte": schritte,
        "fehler": bericht["fehler"],
    }


# --- Log-Familie (A58) -----------------------------------------------------


def fortsetzung(pfad: str) -> list[str]:
    """Aktive Teile derselben Log-Familie ohne ``pfad``, aufsteigend.

    Die Familie umfasst ``log.md`` (Teil 1) und ``log-2.md``, ``log-3.md`` … im
    selben Ordner; sortiert wird nach Teilnummer. Führende Nullen zählen nicht
    als eigener Teil — je Nummer bleibt eine Datei (die kanonische Form gewinnt).
    Jeder Kandidat passiert :func:`okf_bundle.resolve_path`, Dateien außerhalb
    des Bundles fallen weg. Andere Dateinamen haben keine Familie und liefern
    eine leere Liste.
    """
    name = Path(pfad).name
    if not LOG_TEIL.match(name):
        return []

    ordner = Path(pfad).parent
    teile: dict[int, str] = {}
    for datei in _md_dateien(okf_bundle.resolve_path(pfad).parent):
        treffer = LOG_TEIL.match(datei.name)
        if not treffer or datei.name == name:
            continue
        nummer = int(treffer.group("teil") or 1)
        kanonisch = _teil_name(nummer)
        if nummer not in teile or datei.name == kanonisch:
            teile[nummer] = datei.name
    return _gepruefte_pfade(ordner, [teile[nummer] for nummer in sorted(teile)])


def archivteile(pfad: str) -> list[dict]:
    """Archivteile der Log-Familie, Schlüssel Monat und Teilnummer aufsteigend.

    Gelesen werden ``archiv/log-<YYYY-MM>.md`` und die Fortsetzungen
    ``archiv/log-<YYYY-MM>-2.md`` … neben dem aktiven Log. Jeder Eintrag ist
    ``{"monat", "teil", "pfad"}``; der Archivordner selbst und jeder Pfad
    passieren :func:`okf_bundle.resolve_path` und fallen sonst weg.

    Der Ordner wird schreibweisenunabhängig gefunden — genau wie der
    Schreibschutz in :func:`okf_bundle.ist_archiv`. Sonst wäre ein real
    vorhandenes ``Archiv/`` gesperrt, aber über die Ansicht unsichtbar.
    """
    if not LOG_TEIL.match(Path(pfad).name):
        return []

    ordner = _archiv_ordner(Path(pfad))
    if ordner is None:
        return []
    try:
        archiv_ordner = okf_bundle.resolve_path(ordner)
    except okf_bundle.BundlePfadFehler:
        return []

    teile = []
    for datei in _md_dateien(archiv_ordner):
        treffer = ARCHIV_TEIL.match(datei.name)
        if not treffer:
            continue
        rel = f"{ordner}/{datei.name}"
        if not _gepruefter_pfad(rel):
            continue
        teile.append(
            {
                "monat": treffer.group("monat"),
                "teil": int(treffer.group("teil") or 1),
                "pfad": rel,
            }
        )
    teile.sort(key=lambda teil: (teil["monat"], teil["teil"]))
    return teile


def _archiv_ordner(pfad: Path) -> str | None:
    """Bundle-relativer Archivordner neben dem Log; ``None``, wenn keiner existiert."""
    eltern = pfad.parent
    try:
        verzeichnis = okf_bundle.resolve_path(eltern.as_posix() or ".")
    except okf_bundle.BundlePfadFehler:
        return None
    if not verzeichnis.is_dir():
        return None
    for eintrag in sorted(verzeichnis.iterdir()):
        if eintrag.is_dir() and eintrag.name.casefold() == ARCHIV_ORDNER.casefold():
            return (eltern / eintrag.name).as_posix()
    return None


def _teil_name(nummer: int) -> str:
    """Kanonischer Dateiname eines aktiven Logteils (``log.md``, ``log-2.md`` …)."""
    return "log.md" if nummer == 1 else f"log-{nummer}.md"


def _md_dateien(ordner: Path) -> list[Path]:
    """``.md``-Dateien eines absoluten Ordners; fehlender Ordner ist leer."""
    try:
        return sorted(
            (
                datei
                for datei in ordner.iterdir()
                if datei.suffix.lower() == ".md" and datei.is_file()
            ),
            key=lambda datei: datei.name,
        )
    except OSError:
        return []


def _gepruefte_pfade(ordner: Path, namen: list[str]) -> list[str]:
    """Bundle-relative Pfade der Namen; nicht schutzkonforme fallen weg."""
    pfade = []
    for name in namen:
        rel = (ordner / name).as_posix()
        if _gepruefter_pfad(rel):
            pfade.append(rel)
    return pfade


def _gepruefter_pfad(rel: str) -> bool:
    """Liegt ``rel`` geschützt im Bundle und ist eine lesbare ``.md``-Datei?"""
    try:
        ziel = okf_bundle.resolve_path(rel)
    except okf_bundle.BundlePfadFehler:
        return False
    return ziel.suffix.lower() == ".md" and ziel.is_file()


def nachtraege(markdown: str) -> list[dict]:
    """Parst die Markerzeilen ``> **Nachtrag (Autor, YYYY-MM-DD):** Text``.

    Folgezeilen mit ``> `` werden übernommen; eine leere ``>``-Zeile steht für
    einen Absatzumbruch und bleibt als Leerzeile im Text erhalten.
    """
    roh: list[dict] = []
    aktuell: dict | None = None

    for zeile in markdown.splitlines():
        marker = _MARKER.match(zeile)
        if marker:
            aktuell = {
                "autor": marker.group("autor").strip(),
                "datum": marker.group("datum"),
                "zeilen": [marker.group("text")],
            }
            roh.append(aktuell)
            continue

        folge = _FOLGEZEILE.match(zeile)
        if aktuell is not None and folge:
            aktuell["zeilen"].append(folge.group("text"))
            continue

        aktuell = None

    return [
        {
            "autor": eintrag["autor"],
            "datum": eintrag["datum"],
            "text": _nachtrag_text(eintrag["zeilen"]),
        }
        for eintrag in roh
    ]


def _nachtrag_text(zeilen: list[str]) -> str:
    """Zeilen eines Nachtrags als Text mit Leerzeilen als Absatzumbruch."""
    return "\n".join(zeile.strip() for zeile in zeilen).strip()


def _lesen(pfad: str) -> tuple[dict, str]:
    """Liest tolerant; OS- und Encoding-Fehler werden neutral übersetzt."""
    try:
        return okf_bundle.lesen_tolerant(pfad)
    except FileNotFoundError:
        raise FileNotFoundError(MELDUNG_NICHT_GEFUNDEN) from None
    except (OSError, UnicodeDecodeError):
        raise PermissionError(MELDUNG_NICHT_LESBAR) from None


def _ist_schreibgeschuetzt(pfad: str, ziel: Path | None = None) -> bool:
    """Schreibschutz-Regel wie in :func:`details`; fail-closed bei Pfadfehler."""
    if okf_bundle.ist_reserviert(pfad):
        return True
    if ziel is None:
        try:
            ziel = okf_bundle.resolve_path(pfad)
        except okf_bundle.BundlePfadFehler:
            return True
    return okf_bundle.ist_reserviert(ziel)


def _eintrag(pfad: str) -> dict | None:
    """Übersichtseintrag einer Datei; ``None``, wenn sie inzwischen gelöscht ist."""
    try:
        frontmatter, _ = okf_bundle.lesen_tolerant(pfad)
        zeitstempel = _zeitstempel(pfad)
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        return _nicht_lesbarer_eintrag(pfad)

    if not frontmatter and _hat_defektes_frontmatter(pfad):
        return _nicht_lesbarer_eintrag(pfad)

    ui_status, hinweis = status.ui_status(frontmatter)

    eintrag = {
        "path": pfad,
        "typ": _text(frontmatter.get("type")) or UNBEKANNTER_TYP,
        "titel": _text(frontmatter.get("title")) or "",
        "status": ui_status,
        "owner": status.owner_default(frontmatter),
        "zuletzt_geaendert": zeitstempel,
        "schreibgeschuetzt": _ist_schreibgeschuetzt(pfad),
    }
    if hinweis:
        eintrag["hinweis"] = hinweis
    welle = _text(frontmatter.get("welle"))
    if welle:
        eintrag["welle"] = welle
    if eintrag["typ"] == TYP_AUFGABE:
        eintrag.update(arbeitsstand.ermittle(frontmatter))
        eintrag["neu"] = not kennung.ist_zugewiesen(
            eintrag["titel"], Path(pfad).name
        )
        kennungswert = kennung.kennung_aus_titel(eintrag["titel"])
        if kennungswert:
            eintrag["kennung"] = kennungswert
        parent = frontmatter.get("parent")
        if isinstance(parent, str) and parent.strip():
            eintrag["parent"] = parent.strip()
    _ergaenze_freigabe(eintrag, frontmatter)
    return eintrag


def _hat_defektes_frontmatter(pfad: str) -> bool:
    """Defektes YAML (Block vorhanden, nicht lesbar) statt Altbestand ohne Block."""
    try:
        okf_bundle.lesen(pfad)
    except okf_bundle.FrontmatterFehler:
        return _hat_frontmatter_block(pfad)
    except (OSError, UnicodeDecodeError):
        return False
    return False


def _hat_frontmatter_block(pfad: str) -> bool:
    """Beginnt die Datei mit ``---``?"""
    try:
        with open(okf_bundle.resolve_path(pfad), encoding="utf-8", newline="") as datei:
            return datei.readline().strip() == "---"
    except (OSError, UnicodeDecodeError):
        return False


def _ergaenze_gate(daten: dict, frontmatter: dict) -> None:
    """Wirksame Freigabe (A29): Aufgabe **und** – falls zugeordnet – ihre Welle.

    ``welle_freigabe`` ist ``None``, wenn keine Welle zugeordnet ist oder die
    Wellen-Datei fehlt/unbekannt/keine Welle ist (dann ist der Gate gesperrt).
    """
    wellen_freigabe, gate_offen = _wellen_gate(_text(frontmatter.get("welle")))
    daten["welle_freigabe"] = wellen_freigabe
    daten["wirksam_freigegeben"] = freigabe.ist_freigegeben(frontmatter) and gate_offen


def _wellen_gate(pfad: str | None) -> tuple[bool | None, bool]:
    """Liefert ``(welle_freigabe, gate_offen)``; ohne Welle ist der Gate offen."""
    if not pfad:
        return None, True

    wellen_freigabe = _wellen_freigabe(pfad)
    return wellen_freigabe, wellen_freigabe is True


def _wellen_freigabe(pfad: str) -> bool | None:
    """Freigabe der zugeordneten Welle; ``None`` bei fehlender/fremder Datei."""
    try:
        frontmatter, _ = okf_bundle.lesen_tolerant(pfad)
    except (OSError, UnicodeDecodeError, FileNotFoundError, okf_bundle.BundlePfadFehler):
        return None
    if _text(frontmatter.get("type")) != TYP_WELLE:
        return None
    return freigabe.ist_freigegeben(frontmatter)


def _ergaenze_freigabe(ziel: dict, frontmatter: dict) -> None:
    """``freigabe`` (fail-closed) für Aufgaben und Wellen, plus Hinweis bei ungültigem Wert.

    ``details`` führt keinen ``typ`` im Antwortobjekt — dort zählt der Frontmatter-Typ.
    """
    typ = ziel.get("typ") or _text(frontmatter.get("type"))
    if typ not in (TYP_AUFGABE, TYP_WELLE):
        return
    ziel["freigabe"] = freigabe.ist_freigegeben(frontmatter)
    meldung = freigabe.hinweis(frontmatter)
    if meldung:
        ziel["freigabe_hinweis"] = meldung


def _nicht_lesbarer_eintrag(pfad: str) -> dict | None:
    """Ersatzzeile für eine unlesbare Datei; ``None``, wenn auch ``stat`` scheitert."""
    try:
        zeitstempel = _zeitstempel(pfad)
    except OSError:
        return None

    eintrag = {
        "path": pfad,
        "typ": UNBEKANNTER_TYP,
        "titel": "",
        "status": status.OFFEN,
        "owner": None,
        "zuletzt_geaendert": zeitstempel,
        "hinweis": HINWEIS_NICHT_LESBAR,
        "schreibgeschuetzt": _ist_schreibgeschuetzt(pfad),
    }
    if pfad.startswith(AUFGABEN_ORDNER):
        # Fail-loud: eine unlesbare Aufgabe ist immer „neu" (Kennung unprüfbar).
        eintrag["neu"] = True
    return eintrag



def _zeitstempel(pfad: str) -> str:
    """Mtime der Datei als ISO-8601-Zeitstempel in UTC."""
    mtime = okf_bundle.resolve_path(pfad).stat().st_mtime
    return datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()


def _text(wert: object) -> str | None:
    if wert is None:
        return None
    text = str(wert).strip()
    return text or None
