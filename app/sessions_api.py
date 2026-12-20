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

Seit A50 liest dieses Modul zusätzlich die Aufgaben-Sperren (A47) ausschließlich
lesend: :func:`sperre_fuer_pfad` liefert die aktive Sperre einer Datei für die
UI, :func:`pruefe_schreibsperre` weist fremde Sessions ab. Belegt, erneuert und
abgeräumt wird weiterhin nur über ``tools/session.py``; hier entsteht keine
zweite Sperrlogik und keine Sperrdatei.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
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

# A54/P8: gleiche Statusfrist wie die Wache (10 Minuten).
STATUS_FRIST_SEKUNDEN = 600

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
    auffaellig, auffaellig_grund = _auffaelligkeit(eintrag, session_id, jetzt)
    return {
        "id": session_id,
        "rolle": str(eintrag.get("rolle") or ""),
        # A55: Anzeigename ist optional – Altdaten fallen auf die ID zurück.
        "name": str(eintrag.get("name") or ""),
        "verzeichnis": str(eintrag.get("verzeichnis") or ""),
        "heartbeat": str(eintrag.get("heartbeat") or ""),
        "heartbeat_alter": _heartbeat_alter(eintrag, jetzt),
        "status": _status(eintrag, lebendig),
        "unter_agenten": _unter_agenten(eintrag),
        "gehaltene_sperren": _gehaltene_sperren(session_id, eintrag),
        "markiert_loeschen": _markiert(eintrag),
        # A54/P2/P8: Arbeitsstand; Auffälligkeit setzt die Liste (Wache).
        "aufgabe": str(eintrag.get("aufgabe") or ""),
        "taetigkeit": str(eintrag.get("taetigkeit") or ""),
        "arbeitsstatus": str(
            eintrag.get("arbeitsstatus") or session.STANDARD_ARBEITSSTATUS
        ),
        "letzte_antwort": str(eintrag.get("letzte_antwort") or ""),
        "unter_agenten_anzahl": len(_unter_agenten(eintrag)),
        "ungelesene_nachrichten": _ungelesene_nachrichten(session_id),
        "auffaellig": auffaellig,
        "auffaellig_grund": auffaellig_grund,
    }


def _kaputter_eintrag(pfad: Path, fehler: str) -> dict:
    """Ersatz-Eintrag für eine unlesbare Registry-Datei (kein 500er)."""
    return {
        "id": pfad.stem.removeprefix("s"),
        "rolle": "",
        "name": "",
        "verzeichnis": "",
        "heartbeat": "",
        "heartbeat_alter": KEINE_ANGABE,
        "status": STATUS_UNBEKANNT,
        "unter_agenten": [],
        "gehaltene_sperren": [],
        "markiert_loeschen": False,
        "aufgabe": "",
        "taetigkeit": "",
        "arbeitsstatus": "",
        "letzte_antwort": "",
        "unter_agenten_anzahl": 0,
        "ungelesene_nachrichten": 0,
        "auffaellig": False,
        "auffaellig_grund": "",
        "hinweis": f"Registry-Datei ist fehlerhaft ({fehler}).",
    }


def _ungelesene_nachrichten(session_id: str) -> int:
    """Anzahl ungelesener Nachrichten im Postfach der Session (App-Bundle)."""
    inbox = _sessions_verzeichnis() / session_id / session.POSTFACH_INBOX
    if not inbox.is_dir():
        return 0
    return sum(
        1
        for pfad in inbox.glob(f"*{session.NACHRICHT_ENDUNG}")
        if pfad.is_file()
    )


def _auffaelligkeit(
    eintrag: dict, session_id: str, jetzt: datetime
) -> tuple[bool, str]:
    """Auffällig, wenn Heartbeat oder ungelesene Nachricht älter als die Frist ist.

    Bewusst lokal (Registry + Postfach dieser Session), damit die App keine
    globale Wache braucht und Tests isoliert bleiben (A54/P8).
    """
    heartbeat = session._parse_zeit(eintrag.get("heartbeat"))
    if heartbeat is not None:
        alter = jetzt - heartbeat
        if alter.total_seconds() > STATUS_FRIST_SEKUNDEN:
            return True, f"Heartbeat älter als {session._formatiere_dauer(alter)}"

    inbox = _sessions_verzeichnis() / session_id / session.POSTFACH_INBOX
    if inbox.is_dir():
        for pfad in sorted(inbox.glob(f"*{session.NACHRICHT_ENDUNG}")):
            daten = session._lese_nachricht(pfad)
            zeit = session._parse_zeit((daten or {}).get("zeit"))
            if zeit is None:
                continue
            alter = jetzt - zeit
            if alter.total_seconds() > STATUS_FRIST_SEKUNDEN:
                return (
                    True,
                    f"ungelesene Nachricht älter als {session._formatiere_dauer(alter)}",
                )
    return False, ""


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
        "name": str(eintrag.get("name") or ""),
        "lebt": lebendig,
        "status": _status(eintrag, lebendig),
        "markiert_loeschen": _markiert(eintrag),
    }


# --- Sperren (A50) ---------------------------------------------------------


class SperreFehler(Exception):
    """Eine fremde Session hält die Schreibsperre auf dem Ziel (HTTP 409)."""


def _ziel(pfad) -> Path:
    """Ziel als absoluter Pfad; absolute Angaben unter der Wurzel sind erlaubt.

    Alles andere läuft über :func:`okf_bundle.resolve_path`, damit Pfad-Ausbrüche
    :class:`okf_bundle.BundlePfadFehler` auslösen und nie eine falsche Sperre lesen.
    """
    text = str(pfad or "").strip()
    if not text or "\x00" in text:
        raise okf_bundle.BundlePfadFehler("Pfad ist leer oder unzulässig")

    kandidat = Path(text)
    if not kandidat.is_absolute():
        return okf_bundle.resolve_path(text)

    try:
        wurzel = Path(os.path.realpath(_wurzel()))
        ziel = Path(os.path.realpath(kandidat))
    except (OSError, ValueError):
        # Unbrauchbare Zeichen (z. B. NUL) sind ein Eingabefehler, kein 500er.
        raise okf_bundle.BundlePfadFehler("Pfad ist unzulässig") from None
    if not ziel.is_relative_to(wurzel):
        raise okf_bundle.BundlePfadFehler(f"Pfad verlässt das Bundle: {text}")
    return ziel


def _sperrdatei(ziel: Path) -> Path:
    """Sperrdatei zum Dateistamm (A47): ``a1.md`` → ``aufgaben/.sperren/a1.lock``."""
    return (
        _wurzel()
        / AUFGABEN_UNTERVERZEICHNIS
        / SPERREN_UNTERVERZEICHNIS
        / f"{ziel.stem}{SPERR_ENDUNG}"
    )


def _lease_abgelaufen(sperre: dict, zeit: datetime) -> bool:
    """Lease abgelaufen? Nur bei lesbaren Angaben, sonst fail-closed ``False``.

    Ein Ablauf wird nur angenommen, wenn ``erneuert`` ein Zeitstempel ist und
    ``ttl_sekunden`` eine positive Zahl. Unbrauchbare Angaben sperren weiter;
    abgeräumt wird über den Abgleich, nicht in dieser Nur-Lese-Prüfung.
    """
    erneuert = session._parse_zeit(sperre.get("erneuert"))
    try:
        ttl = int(sperre.get("ttl_sekunden"))
    except (TypeError, ValueError):
        return False
    if erneuert is None or ttl <= 0:
        return False
    return zeit >= erneuert + timedelta(seconds=ttl)


def _lese_sperre(ziel: Path) -> dict | None:
    """Rohe Sperrdatei eines aufgelösten Ziels; fehlt/kaputt → ``None``."""
    sperre, _fehler = _lese_registry(_sperrdatei(ziel))
    return sperre


def _aktive_sperre(ziel: Path) -> dict | None:
    """Rohe Sperre, solange ihre Lease läuft; abgelaufen zählt als „keine Sperre“."""
    sperre = _lese_sperre(ziel)
    if sperre is None or _lease_abgelaufen(sperre, _jetzt()):
        return None
    return sperre


def _liste(sperre: dict, feld: str) -> list[str]:
    """Feld als Textliste; unbrauchbare Angaben ergeben ``[]``."""
    wert = sperre.get(feld)
    if not isinstance(wert, list):
        return []
    return [str(eintrag) for eintrag in wert]


def _sperr_felder(sperre: dict, ziel: Path) -> dict:
    """Sperrdatei auf die Anzeigefelder reduzieren (nur vorhandene Felder)."""
    ergebnis: dict = {"aufgabe": str(sperre.get("aufgabe") or ziel.stem)}
    for feld in ("halter", "rolle", "seit", "erneuert"):
        if feld in sperre:
            ergebnis[feld] = str(sperre.get(feld) or "")
    for feld in ("unter_agenten", "dateien"):
        if feld in sperre:
            ergebnis[feld] = _liste(sperre, feld)
    return ergebnis


def sperre_fuer_pfad(pfad) -> dict | None:
    """Aktive A47-Sperre zum Ziel (Aufgaben- wie Wellen-Dateien) oder ``None``.

    Tolerant wie das Lesen der Registry: fehlende oder kaputte Sperrdateien und
    abgelaufene Leases bedeuten „keine Sperre“ statt eines Fehlers. Die Existenz
    des Ziels wird hier nicht vorausgesetzt; nur der Schreib-Guard prüft sie.
    Zurück kommen nur die Felder, die die Sperrdatei tatsächlich enthält.
    """
    ziel = _ziel(pfad)
    sperre = _aktive_sperre(ziel)
    return None if sperre is None else _sperr_felder(sperre, ziel)


def pruefe_schreibsperre(pfad, session_id) -> None:
    """Wirft :class:`SperreFehler`, wenn eine fremde Session das Ziel hält.

    ``session_id`` leer oder ``None`` bedeutet Mensch und wird nie geprüft; der
    Halter selbst darf schreiben. Geprüft werden nur vorhandene ``.md``-Ziele:
    Alles andere meldet die Fachvalidierung (400/404) statt eines 409.
    """
    kennung = str(session_id or "").strip()
    if not kennung:
        return

    ziel = _ziel(pfad)
    if ziel.suffix.lower() != ".md" or not ziel.is_file():
        return

    sperre = _aktive_sperre(ziel)
    if sperre is None:
        return

    halter = sperre.get("halter")
    halter = halter.strip() if isinstance(halter, str) else ""
    if halter == kennung:
        return

    dateien = ", ".join(_liste(sperre, "dateien")) or "keine"
    if halter:
        meldung = (
            f"{ziel.name} ist von Session {halter} gesperrt "
            f"(gehaltene Dateien: {dateien})."
        )
    else:
        meldung = (
            f"Sperrdatei ohne Halter blockiert {ziel.name} "
            f"(gehaltene Dateien: {dateien})."
        )
    raise SperreFehler(meldung)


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
