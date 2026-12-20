#!/usr/bin/env python3
"""Lebendigkeitsprüfung und Aufräumen für Arbeitssessions (A46).

Eine Session ist nur dann lebendig, wenn die injizierte Umgebungsprobe den
gespeicherten PID findet **und** die Startzeit sowie die Boot-ID mit dem
Registry-Eintrag übereinstimmen. So werden PID-Wiederverwendung und
Container-Neustarts erkannt. Der Heartbeat ist ein weiches Signal und
entscheidet nie über Lebendigkeit.

``aufraeumen`` entfernt tote Sessions samt aller Sperren ihres Halters; es
läuft unter einem eigenen ``aufraeumen.lock`` (``O_EXCL`` + Lease), damit nie
zwei Abgleiche gleichzeitig freigeben. Die Funktionen greifen selbst auf keine
Prozesse zu; alles Umgebungsabhängige kommt als ``probe`` und ``jetzt`` herein.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import session

EXIT_OK = 0

REAPER_LOCK_NAME = "aufraeumen.lock"
LEASE_SEKUNDEN = 300
STATUS_VERWAIST = "verwaist"
SPERR_ENDUNG = ".lock"


@dataclass(frozen=True)
class Probe:
    """Ergebnis der Umgebungsabfrage zu einem PID.

    ``prozess_start`` ist die Startzeit aus ``/proc/<pid>/stat`` (Ticks),
    ``boot_id`` die Boot-ID des Containers/Rechners; beide wie in der Registry
    (``session.py``) als Text.
    """

    pid_existiert: bool
    prozess_start: str = ""
    boot_id: str = ""


def _pid(wert) -> int | None:
    """PID als positive Ganzzahl oder ``None`` (fehlend/unbrauchbar)."""
    if isinstance(wert, bool):
        return None
    try:
        pid = int(wert)
    except (TypeError, ValueError):
        return None
    return pid if pid > 0 else None


def _stimmt_ueberein(gespeichert, gemessen) -> bool:
    """Beide Werte vorhanden und gleich (leer = nicht feststellbar = keine Übereinstimmung)."""
    links = str(gespeichert or "").strip()
    rechts = str(gemessen or "").strip()
    return bool(links) and links == rechts


def ist_lebendig(eintrag: dict, probe, jetzt: datetime | None = None) -> bool:
    """Prüft, ob die Session zu ``eintrag`` noch läuft.

    ``probe(pid)`` liefert ein :class:`Probe`-Ergebnis. Lebendig nur bei
    vorhandenem PID **und** übereinstimmender Startzeit **und** Boot-ID; jedes
    einzelne Kriterium kann allein „tot" bedeuten. ``jetzt`` wird für die
    Heartbeat-Altersangabe entgegengenommen und fließt bewusst nicht in die
    Entscheidung ein.
    """
    pid = _pid(eintrag.get("pid"))
    if pid is None:
        return False

    befund = probe(pid)
    if not befund.pid_existiert:
        return False
    if not _stimmt_ueberein(eintrag.get("prozess_start"), befund.prozess_start):
        return False
    return _stimmt_ueberein(eintrag.get("boot_id"), befund.boot_id)


# --- Umgebungsprobe --------------------------------------------------------


def _pid_existiert(pid: int) -> bool:
    """PID vorhanden? ``PermissionError`` zählt als vorhanden (fremder Prozess)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _umgebungsprobe(pid: int) -> Probe:
    """Probe aus der echten Umgebung (in Tests wird stattdessen injiziert)."""
    return Probe(
        pid_existiert=_pid_existiert(pid),
        prozess_start=session.prozess_start(pid),
        boot_id=session.boot_id(),
    )


def umgebungsprobe(pid: int) -> Probe:
    """Öffentliche Umgebungsprobe für aufrufende Werkzeuge (z. B. Tagesstart)."""
    return _umgebungsprobe(pid)


# --- Aufräumen toter Sessions (A46-P2) -------------------------------------


def _zeit_text(zeit: datetime) -> str:
    """UTC-Zeitstempel im Registry-Format (``session.py``)."""
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return zeit.astimezone(timezone.utc).isoformat()


def _lese_json(pfad: Path) -> dict | None:
    """Tolerant ein JSON-Objekt lesen; fehlt/kaputt → ``None``."""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return daten if isinstance(daten, dict) else None


def _sperrdateien_der_session(eintrag: dict) -> list[Path]:
    """Sperrdateien, deren Halter ``eintrag`` ist (A47/A51-Format plus Legacy).

    Primär die A47-Ablage ``wissen/aufgaben/.sperren/*.lock``: Treffer über das
    Feld ``halter`` (Session-ID) oder über den Registry-Namen ``aufgabe:<stamm>``.
    A51/P3 ergänzt die Datei-Sperren unter ``…/.sperren/dateien/*.json``, die
    ausschließlich über den Halter zugeordnet werden. Das Legacy-Verzeichnis
    ``wissen/sessions/sperren/`` bleibt zweite Quelle für Alt-Sperren.
    Dedupe nach aufgelöstem Pfad, damit dieselbe Datei nie doppelt gelöscht
    oder geloggt wird.
    """
    session_id = str(eintrag.get("id") or "")
    namen = {str(name) for name in eintrag.get("sperren") or []}
    stamm_namen = {name.split(":", 1)[1] for name in namen if name.startswith("aufgabe:")}
    treffer: list[Path] = []
    gesehen: set[Path] = set()

    def sammle(pfad: Path) -> None:
        schluessel = pfad.resolve()
        if schluessel in gesehen:
            return
        gesehen.add(schluessel)
        treffer.append(pfad)

    for verzeichnis, passende_namen in (
        (session.aufgaben_sperren_verzeichnis(), stamm_namen),
        (session.sperren_verzeichnis(), namen),
    ):
        if not verzeichnis.is_dir():
            continue
        for pfad in sorted(verzeichnis.glob(f"*{SPERR_ENDUNG}")):
            daten = _lese_json(pfad)
            halter = str((daten or {}).get("halter") or "")
            if halter == session_id or pfad.stem in passende_namen:
                sammle(pfad)
    datei_verzeichnis = session.datei_sperren_verzeichnis()
    if datei_verzeichnis.is_dir():
        for pfad in sorted(datei_verzeichnis.glob(f"*{session.DATEI_SPERR_ENDUNG}")):
            daten = _lese_json(pfad)
            if str((daten or {}).get("halter") or "") == session_id:
                sammle(pfad)
    return treffer


def _sperr_bezeichnung(pfad: Path) -> str:
    """Anzeigename einer Sperrdatei: gesperrter Pfad, sonst der Dateistamm."""
    daten = _lese_json(pfad)
    pfad_text = str((daten or {}).get("pfad") or "").strip()
    return pfad_text or pfad.stem


def _gib_sperre_frei(pfad: Path, session_id: str, zeit: datetime) -> bool:
    """Entfernt eine Sperrdatei und loggt nur, wenn sie wirklich existierte.

    Erst löschen, dann loggen: Ein Abbruch dazwischen verliert höchstens eine
    Log-Zeile, erzeugt aber nie eine doppelte. Datei-Sperren (A51) werden mit
    ihrem gesperrten Pfad statt mit dem Hash-Dateinamen geloggt.
    """
    bezeichnung = _sperr_bezeichnung(pfad)
    try:
        pfad.unlink()
    except FileNotFoundError:
        return False
    session.log_zeile(
        f"Sperre freigegeben: {bezeichnung} (Halter s{session_id})", zeit=zeit
    )
    return True


def _ist_markiert(eintrag: dict) -> bool:
    """Menschen-Markierung aus A49: echtes ``true`` (oder ``{wert: true}``)."""
    wert = eintrag.get("markiert_loeschen")
    if isinstance(wert, dict):
        wert = wert.get("wert")
    return wert is True


def _raeume_tote_sessions_auf(
    probe, jetzt: datetime, eigene_id: str | None = None
) -> tuple[int, int]:
    """Räumt alle toten Sessions auf und liefert ``(Sessions, Sperren)``.

    Reihenfolge je Session: als ``verwaist`` markieren → alle Sperren des
    Halters freigeben → Registry-Datei entfernen. Bricht ein Lauf mittendrin
    ab, findet der nächste Lauf den Rest vor und loggt nichts doppelt.
    Eine von der Projektleitung bestätigte Lösch-Markierung (A49) überstimmt
    die Lebendigkeitsprüfung; die Entfernung wird eigens geloggt.
    Die eigene Session (``eigene_id``) wird nie entfernt – die aufrufende
    Session lebt per Definition, auch wenn die Probe sie nicht findet.
    """
    verzeichnis = session.sessions_verzeichnis()
    if not verzeichnis.is_dir():
        return 0, 0

    tote = 0
    freigegeben = 0
    for pfad in sorted(verzeichnis.glob(f"s*{session.REGISTRY_ENDUNG}")):
        session_id = pfad.stem.removeprefix("s")
        if eigene_id is not None and session_id == eigene_id:
            continue
        eintrag = session.lade_registry(session_id)
        if not eintrag:
            continue
        markiert = _ist_markiert(eintrag)
        if ist_lebendig(eintrag, probe, jetzt) and not markiert:
            continue

        eintrag = dict(eintrag)
        # Der Dateistamm ist die Identität (wie in A45/A49): Ein abweichendes
        # ``id``-Feld darf beim Markieren keine zweite Registry-Datei anlegen.
        eintrag["id"] = session_id
        eintrag["status"] = STATUS_VERWAIST
        session.schreibe_registry(eintrag)
        for sperre in _sperrdateien_der_session(eintrag):
            if _gib_sperre_frei(sperre, session_id, jetzt):
                freigegeben += 1
        pfad.unlink(missing_ok=True)
        if markiert:
            session.log_zeile(
                f"Aufräumen: markierte Session s{session_id} entfernt (Herkunft mensch)",
                zeit=jetzt,
            )
        tote += 1
    return tote, freigegeben


# --- Reaper-Lock (A46-P3) --------------------------------------------------


def _reaper_lock_pfad() -> Path:
    """Pfad des Abgleich-Locks (neben den Registry-Dateien)."""
    return session.sessions_verzeichnis() / REAPER_LOCK_NAME


def _eigene_identitaet() -> dict:
    """PID, Startzeit und Boot-ID des laufenden Prozesses (wie in der Registry)."""
    pid = os.getpid()
    return {
        "pid": pid,
        "prozess_start": session.prozess_start(pid),
        "boot_id": session.boot_id(),
    }


def _lock_inhalt(jetzt: datetime) -> dict:
    """Inhalt des Reaper-Locks: Halter-Identität plus Lease-Zeitraum."""
    return {
        **_eigene_identitaet(),
        "erworben": _zeit_text(jetzt),
        "lease_bis": _zeit_text(jetzt + timedelta(seconds=LEASE_SEKUNDEN)),
    }


def _exklusiv_anlegen(pfad: Path, inhalt: dict) -> bool:
    """Legt ``pfad`` exklusiv an; ``False``, wenn er schon existiert.

    Erst den vollständigen Inhalt in eine Temp-Datei schreiben, dann per
    ``os.link`` veröffentlichen: Das verhält sich wie ``O_EXCL`` (der zweite
    Aufruf scheitert), aber ein zweiter Abgleich kann das Lock nie leer lesen
    und deshalb nie versehentlich übernehmen.
    """
    text = json.dumps(inhalt, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    temp = pfad.with_name(f".{pfad.name}.{os.getpid()}.tmp")
    temp.write_text(text, encoding="utf-8")
    try:
        os.link(temp, pfad)
    except FileExistsError:
        return False
    finally:
        temp.unlink(missing_ok=True)
    return True


def _lease_abgelaufen(eintrag: dict, jetzt: datetime) -> bool:
    """Lease vorbei? Ohne gültigen Zeitstempel gilt sie als abgelaufen."""
    wert = str(eintrag.get("lease_bis") or "").strip()
    if not wert:
        return True
    try:
        bis = datetime.fromisoformat(wert)
    except ValueError:
        return True
    if bis.tzinfo is None:
        bis = bis.replace(tzinfo=timezone.utc)
    return jetzt >= bis


def _uebernahme_grund(alt: dict | None, jetzt: datetime) -> str:
    """Begründung für die Log-Zeile einer Lock-Übernahme."""
    if alt is None:
        return "Lock unlesbar"
    gruende = ["Halter nicht mehr lebendig"]
    if _lease_abgelaufen(alt, jetzt):
        gruende.append("Lease abgelaufen")
    return ", ".join(gruende)


def _reaper_lock_erwerben(probe, jetzt: datetime) -> Path | None:
    """Erwirbt ``aufraeumen.lock`` oder liefert ``None`` (ein Abgleich läuft).

    Erwerb per exklusivem Anlegen (``O_EXCL``-Semantik) plus Lease. Ein vorhandenes Lock wird nur übernommen,
    wenn sein Halter nachweislich nicht mehr lebendig ist (PID + Startzeit +
    Boot-ID, siehe :func:`ist_lebendig`); ein lebendes Lock wird nie
    übernommen, auch nicht bei abgelaufener Lease. Die Übernahme ist atomar
    (Umbenennen), damit bei zwei gleichzeitigen Abgleichen höchstens einer
    gewinnt, und wird mit Begründung geloggt.
    """
    pfad = _reaper_lock_pfad()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if _exklusiv_anlegen(pfad, _lock_inhalt(jetzt)):
        return pfad

    alt = _lese_json(pfad)
    if alt is not None and ist_lebendig(alt, probe, jetzt):
        return None

    grund = _uebernahme_grund(alt, jetzt)
    beiseite = pfad.with_name(f".{pfad.name}.{os.getpid()}.alt")
    try:
        os.rename(pfad, beiseite)
    except FileNotFoundError:
        pass
    else:
        try:
            erneut = _lese_json(beiseite)
            if erneut is not None and ist_lebendig(erneut, probe, jetzt):
                # Zwischen Prüfung und Umbenennen erneuert: zurücklegen, nicht übernehmen.
                if not pfad.exists():
                    os.rename(beiseite, pfad)
                return None
        finally:
            beiseite.unlink(missing_ok=True)

    if not _exklusiv_anlegen(pfad, _lock_inhalt(jetzt)):
        return None
    session.log_zeile(
        f"Aufräumen: verwaiste {REAPER_LOCK_NAME} übernommen ({grund})", zeit=jetzt
    )
    return pfad


# --- Öffentlicher Einstieg --------------------------------------------------


def aufraeumen(
    probe=None, jetzt: datetime | None = None, eigene_id: str | None = None
) -> int:
    """Räumt tote Sessions auf; immer Exit 0, auch bei „läuft bereits“.

    Läuft unter ``aufraeumen.lock``: Ist schon ein lebender Abgleich aktiv,
    endet der Aufruf sauber ohne Freigaben, damit nichts doppelt geloggt wird.
    ``eigene_id`` schützt die aufrufende Session davor, sich selbst zu
    entfernen; ``probe`` und ``jetzt`` sind in Tests injizierbar.
    """
    zeit = jetzt or session.jetzt()
    pruefe = probe or _umgebungsprobe
    lock = _reaper_lock_erwerben(pruefe, zeit)
    if lock is None:
        print("Aufräumen läuft bereits.")
        return EXIT_OK
    try:
        tote, freigegeben = _raeume_tote_sessions_auf(pruefe, zeit, eigene_id)
    finally:
        lock.unlink(missing_ok=True)
    print(f"Aufräumen: {tote} verwaiste Session(s), {freigegeben} Sperre(n) freigegeben.")
    return EXIT_OK
