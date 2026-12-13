"""Sessions-Reiter (A49): Lese-API und Menschen-Kanal für die Lösch-Markierung.

Die Registry gehört A45, die Lebendigkeitsprüfung A46 und die Sperren A47; die
App liest sie nur und schreibt ausschließlich ``markiert_loeschen`` mit
Herkunft ``mensch``. Der KI-Weg existiert bewusst nicht: :func:`markiere`
verweigert jede andere Herkunft mit :class:`meta.RechteFehler` (HTTP 403).

Registry-Format, tolerantes Lesen und Zeitformatierung kommen aus den
Werkzeugen unter ``tools/`` (A45/A46) statt aus Kopien. Geschrieben wird nur
``markiert_loeschen`` – atomar und gegen die von der App gesetzte
Bundle-Wurzel (``okf_bundle.BUNDLE_ROOT``), nicht gegen den CWD der CLI; darum
liegt das Schreiben samt Log-Zeile in diesem Modul.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

import meta
import okf_bundle

# Die Werkzeuge liegen im ausgelieferten Projekt neben ``app/``, im Dev-Repo
# neben ``definitions/app/``. Beide Fälle deckt der Elternordner ab.
_WERKZEUGE = Path(__file__).resolve().parents[1] / "tools"
if str(_WERKZEUGE) not in sys.path:
    sys.path.insert(0, str(_WERKZEUGE))

import session  # noqa: E402
import session_abgleich  # noqa: E402

SESSIONS_UNTERVERZEICHNIS = "sessions"
AUFGABEN_UNTERVERZEICHNIS = "aufgaben"
SPERREN_UNTERVERZEICHNIS = ".sperren"
REGISTRY_ENDUNG = ".json"
SPERR_ENDUNG = ".lock"
LOG_DATEINAME = "log.md"

MENSCH = "MENSCH"
KI = "KI"

MARK_FELD = "markiert_loeschen"
MARK_ZEIT_FELD = "markiert_loeschen_zeit"
MARK_HERKUNFT_FELD = "markiert_loeschen_herkunft"
MARK_HERKUNFT = "mensch"

STATUS_AKTIV = "aktiv"
STATUS_VERWAIST = "verwaist"
STATUS_BEENDET = "beendet"
STATUS_UNBEKANNT = "unbekannt"

KEINE_ANGABE = "unbekannt"
MELDUNG_NUR_MENSCH = "Lösch-Markierung ist ein Menschen-Recht."
MELDUNG_REGISTRY = "Session-Registry ist nur über den Menschen-Kanal änderbar."
MELDUNG_ID = "Feld id ist unzulässig."
MELDUNG_FLAG = "Feld {feld} muss true oder false sein."
MELDUNG_KAPUTT = "Registry-Eintrag ist fehlerhaft ({fehler})."


# --- Pfade -----------------------------------------------------------------


def _wurzel() -> Path:
    """OKF-Bundle-Wurzel (von ``server.create_app`` gesetzt)."""
    return Path(okf_bundle.BUNDLE_ROOT)


def _sessions_verzeichnis() -> Path:
    return _wurzel() / SESSIONS_UNTERVERZEICHNIS


def registry_pfad(session_id: str) -> Path:
    """Registry-Datei einer Session: ``sessions/s<id>.json`` (Format aus A45)."""
    return _sessions_verzeichnis() / f"s{session_id}{REGISTRY_ENDUNG}"


def _dekodiere_vollstaendig(pfad: str) -> str:
    """Prozent-Kodierung bis zur Stabilität auflösen (Defense in Depth, W1).

    ``okf_bundle.resolve_path`` dekodiert einmal; eine mehrfach kodierte
    Angabe darf die Sessions-Schranke trotzdem nicht umgehen.
    """
    wert = pfad
    while True:
        dekodiert = unquote(wert)
        if dekodiert == wert:
            return wert
        wert = dekodiert


def ist_registry_pfad(pfad) -> bool:
    """Zeigt ``pfad`` (auch mehrfach kodiert) in den Session-Laufzeitbereich?

    Geprüft wird sowohl die vollständig dekodierte Schreibweise als auch der
    aufgelöste Pfad – so werden auch Symlink-Aliase außerhalb von
    ``sessions/`` erkannt, die erst beim Schreiben dorthin zeigen.
    """
    text = _dekodiere_vollstaendig(str(pfad or "").strip())
    teile = Path(text).parts
    if teile and teile[0] == SESSIONS_UNTERVERZEICHNIS:
        return True

    try:
        ziel = okf_bundle.resolve_path(pfad)
    except (okf_bundle.BundlePfadFehler, TypeError):
        return False
    wurzel = Path(os.path.realpath(okf_bundle.BUNDLE_ROOT)) / SESSIONS_UNTERVERZEICHNIS
    return ziel.is_relative_to(wurzel)


# --- Lesen -----------------------------------------------------------------


def _lese_registry(pfad: Path) -> tuple[dict | None, str | None]:
    """Tolerant lesen wie A45: ``(eintrag, fehler)``; fehlende Datei = ``(None, None)``."""
    return session._lese_registry_datei(pfad)


def _jetzt() -> datetime:
    """Aktuelle UTC-Zeit; in Tests injizierbar."""
    return session.jetzt()


def _umgebungsprobe(pid: int):
    """Lebendigkeitsprobe aus A46; in Tests injizierbar."""
    return session_abgleich._umgebungsprobe(pid)


def _lebendig(eintrag: dict, probe, jetzt: datetime) -> bool:
    return session_abgleich.ist_lebendig(eintrag, probe or _umgebungsprobe, jetzt)


def _status(eintrag: dict, lebendig: bool) -> str:
    """Anzeige-Status: explizit beendet/verwaist vor der abgeleiteten Lebendigkeit."""
    roh = str(eintrag.get("status") or "").strip()
    if roh == STATUS_BEENDET:
        return STATUS_BEENDET
    if roh == STATUS_VERWAIST:
        return STATUS_VERWAIST
    return STATUS_AKTIV if lebendig else STATUS_VERWAIST


def _markiert(eintrag: dict) -> bool:
    """Markierung tolerant lesen: echtes ``true`` (oder ``{wert: true}``)."""
    wert = eintrag.get(MARK_FELD)
    if isinstance(wert, dict):
        wert = wert.get("wert")
    return wert is True


def _heartbeat_alter(eintrag: dict, jetzt: datetime) -> str:
    heartbeat = session._parse_zeit(eintrag.get("heartbeat"))
    if heartbeat is None:
        return KEINE_ANGABE
    return session._formatiere_dauer(jetzt - heartbeat)


def _unter_agenten(eintrag: dict) -> list:
    wert = eintrag.get("unter_agenten")
    return wert if isinstance(wert, list) else []


def _gehaltene_sperren(session_id: str, eintrag: dict) -> list[str]:
    """Aufgaben, deren Sperrdatei (A47) oder Registry-Liste diese Session hält."""
    namen = set()
    for wert in eintrag.get("sperren") or []:
        text = str(wert)
        if text.startswith("aufgabe:"):
            namen.add(text.removeprefix("aufgabe:"))

    verzeichnis = _wurzel() / AUFGABEN_UNTERVERZEICHNIS / SPERREN_UNTERVERZEICHNIS
    if verzeichnis.is_dir():
        for pfad in sorted(verzeichnis.glob(f"*{SPERR_ENDUNG}")):
            sperre, _fehler = _lese_registry(pfad)
            if sperre and str(sperre.get("halter") or "") == session_id:
                namen.add(str(sperre.get("aufgabe") or pfad.stem))
    return sorted(namen)


def _eintrag(pfad: Path, probe, jetzt: datetime) -> dict:
    """API-Eintrag einer Registry-Datei; kaputte Dateien werden zum Hinweis-Eintrag."""
    eintrag, fehler = _lese_registry(pfad)
    if fehler is not None or eintrag is None:
        return _kaputter_eintrag(pfad, fehler or "nicht lesbar")

    # Der Dateistamm ist die Identität (A45: ``s<id>.json``); ein abweichendes
    # Feld im Eintrag macht die Session weder anders ansprechbar noch unsichtbar.
    session_id = pfad.stem.removeprefix("s")
    lebendig = _lebendig(eintrag, probe, jetzt)
    return {
        "id": session_id,
        "rolle": str(eintrag.get("rolle") or ""),
        "verzeichnis": str(eintrag.get("verzeichnis") or ""),
        "heartbeat": str(eintrag.get("heartbeat") or ""),
        "heartbeat_alter": _heartbeat_alter(eintrag, jetzt),
        "status": _status(eintrag, lebendig),
        "unter_agenten": _unter_agenten(eintrag),
        "gehaltene_sperren": _gehaltene_sperren(session_id, eintrag),
        "markiert_loeschen": _markiert(eintrag),
    }


def _kaputter_eintrag(pfad: Path, fehler: str) -> dict:
    """Ersatz-Eintrag für eine unlesbare Registry-Datei (kein 500er)."""
    return {
        "id": pfad.stem.removeprefix("s"),
        "rolle": "",
        "verzeichnis": "",
        "heartbeat": "",
        "heartbeat_alter": KEINE_ANGABE,
        "status": STATUS_UNBEKANNT,
        "unter_agenten": [],
        "gehaltene_sperren": [],
        "markiert_loeschen": False,
        "hinweis": f"Registry-Datei ist fehlerhaft ({fehler}).",
    }


def liste(probe=None, jetzt: datetime | None = None) -> list[dict]:
    """Alle Arbeitssessions als sortierte Liste; kaputte Dateien als Hinweis-Eintrag."""
    zeit = jetzt or _jetzt()
    verzeichnis = _sessions_verzeichnis()
    if not verzeichnis.is_dir():
        return []

    eintraege = [
        _eintrag(pfad, probe, zeit)
        for pfad in verzeichnis.glob(f"s*{REGISTRY_ENDUNG}")
        if pfad.is_file()
    ]
    eintraege.sort(key=lambda eintrag: eintrag["id"])
    return eintraege


# --- Schreiben (nur Menschen-Kanal) ----------------------------------------


def _pruefe_id(session_id) -> str:
    """Session-ID als Dateistamm; wehrt Pfadausbrüche ab (wie A45)."""
    if not isinstance(session_id, str):
        raise okf_bundle.EingabeFehler(MELDUNG_ID)
    wert = session_id.strip()
    if not wert or wert in (".", "..") or any(
        zeichen in wert for zeichen in ("/", "\\", "\x00")
    ):
        raise okf_bundle.EingabeFehler(MELDUNG_ID)
    return wert


def _pruefe_flag(name: str, wert) -> bool:
    """Nur echte Bools; Strings wie ``"true"`` sind ein Eingabefehler."""
    if not isinstance(wert, bool):
        raise okf_bundle.EingabeFehler(MELDUNG_FLAG.format(feld=name))
    return wert


def _zeitstempel(zeit: datetime) -> str:
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return zeit.astimezone(timezone.utc).isoformat()


def _schreibe_registry(pfad: Path, eintrag: dict) -> None:
    """Schreibt den Eintrag atomar (Temp-Datei + ``os.replace``, wie A45)."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(eintrag, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    fd, temp = tempfile.mkstemp(dir=pfad.parent, prefix=".tmp-", suffix=REGISTRY_ENDUNG)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(temp, pfad)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def _log_zeile(text: str, zeit: datetime) -> None:
    """Append-only ins Session-Log (Format aus A45)."""
    pfad = _sessions_verzeichnis() / LOG_DATEINAME
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("a", encoding="utf-8") as datei:
        datei.write(f"- {_zeitstempel(zeit)} {text}\n")


def _ergebnis(session_id: str, eintrag: dict, lebendig: bool) -> dict:
    return {
        "id": session_id,
        "lebt": lebendig,
        "status": _status(eintrag, lebendig),
        "markiert_loeschen": _markiert(eintrag),
    }


def markiere(
    session_id,
    entfernen: bool = False,
    bestaetigen: bool = False,
    probe=None,
    jetzt: datetime | None = None,
    herkunft: str = MENSCH,
) -> dict:
    """Setzt/entfernt ``markiert_loeschen`` (Herkunft ``mensch``).

    Eine lebende Session wird nur mit ``bestaetigen=True`` markiert; ohne
    Bestätigung antwortet die Funktion mit ``lebt: true`` und ändert nichts.
    ``entfernen=True`` nimmt die Markierung samt Zeit/Herkunft zurück und
    braucht keine Bestätigung. Jede andere Herkunft als ``MENSCH`` ist ein
    :class:`meta.RechteFehler` (403) ohne Schreibvorgang.
    """
    if herkunft != MENSCH:
        raise meta.RechteFehler(MELDUNG_NUR_MENSCH)
    session_id = _pruefe_id(session_id)
    entfernen = _pruefe_flag("entfernen", entfernen)
    bestaetigen = _pruefe_flag("bestaetigen", bestaetigen)
    zeit = jetzt or _jetzt()

    pfad = registry_pfad(session_id)
    eintrag, fehler = _lese_registry(pfad)
    if fehler is not None:
        raise okf_bundle.EingabeFehler(MELDUNG_KAPUTT.format(fehler=fehler))
    if eintrag is None:
        raise FileNotFoundError(okf_bundle.MELDUNG_NICHT_GEFUNDEN)

    lebendig = _lebendig(eintrag, probe, zeit)
    if not entfernen and lebendig and not bestaetigen:
        return _ergebnis(session_id, eintrag, lebendig)
    if _markiert(eintrag) == (not entfernen):
        return _ergebnis(session_id, eintrag, lebendig)

    eintrag = dict(eintrag)
    eintrag["id"] = session_id
    if entfernen:
        eintrag[MARK_FELD] = False
        eintrag.pop(MARK_ZEIT_FELD, None)
        eintrag.pop(MARK_HERKUNFT_FELD, None)
        _schreibe_registry(pfad, eintrag)
        _log_zeile(f"Lösch-Markierung entfernt: s{session_id}", zeit)
    else:
        eintrag[MARK_FELD] = True
        eintrag[MARK_ZEIT_FELD] = _zeitstempel(zeit)
        eintrag[MARK_HERKUNFT_FELD] = MARK_HERKUNFT
        _schreibe_registry(pfad, eintrag)
        _log_zeile(f"Lösch-Markierung: s{session_id} (Herkunft {MARK_HERKUNFT})", zeit)
    return _ergebnis(session_id, eintrag, lebendig)
