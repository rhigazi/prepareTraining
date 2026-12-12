#!/usr/bin/env python3
"""Session-Registry und gemeinsame Helfer für parallele Arbeitssessions.

Jede Arbeitssession (Top-Level-Prozess) hat genau einen Eintrag
``wissen/sessions/s<id>.json``. Unter-Agenten sind Kinder dieses Eintrags und
bekommen keine eigene Datei. Laufzeitdateien sind JSON (kein OKF-Scan); die
Historie steht im getrackten ``wissen/sessions/log.md``.

Aufruf:
    python3 session.py start [--session ID] [--rolle PM] [--verzeichnis DIR]
    python3 session.py heartbeat [--session ID]
    python3 session.py ende [--session ID]
    python3 session.py status [--session ID]

Identität: ``OPENCODE_SESSION_ID`` (Override ``--session``), Rolle ``--rolle``
(Default ``PM``), Arbeitsverzeichnis ``--verzeichnis`` (Default CWD).

Exit-Codes: 0 ok, 2 Eingabe/ID/Zustellbarkeit, 3 Aufgabe belegt,
4 Dateikonflikt, 5 fremde Sperre, 1 unerwarteter Fehler (Meldung auf stderr).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

EXIT_OK = 0
EXIT_FEHLER = 1
EXIT_EINGABE = 2
EXIT_BELEGT = 3
EXIT_KONFLIKT = 4
EXIT_FREMDE_SPERRE = 5

# Zwölf Felder je Registry-Eintrag (Reihenfolge = Dokumentation, JSON sortiert).
REGISTRY_FELDER = (
    "id",
    "rolle",
    "verzeichnis",
    "pid",
    "prozess_start",
    "boot_id",
    "gestartet",
    "heartbeat",
    "unter_agenten",
    "sperren",
    "status",
    "markiert_loeschen",
)

STANDARD_ROLLE = "PM"
STATUS_AKTIV = "aktiv"
STATUS_BEENDET = "beendet"

SESSIONS_UNTERVERZEICHNIS = "sessions"
SPERREN_UNTERVERZEICHNIS = "sperren"
LOG_DATEINAME = "log.md"
REGISTRY_ENDUNG = ".json"


class SessionFehler(Exception):
    """Basisfehler des Werkzeugs; die Meldung ist für die CLI-Ausgabe gedacht."""

    exit_code = EXIT_FEHLER


class EingabeFehler(SessionFehler):
    """Fehlende oder unzulässige Eingabe (Session-ID, Eintrag)."""

    exit_code = EXIT_EINGABE


# --- Gemeinsame Helfer (stabile Schnittstelle für A46–A48) ------------------


def bundle_root() -> Path:
    """OKF-Bundle-Wurzel: ``BUNDLE_ROOT`` oder Erkennung ab dem CWD."""
    wert = os.environ.get("BUNDLE_ROOT")
    if wert:
        return Path(wert)
    hier = Path.cwd()
    if (hier / "wissen").is_dir():
        return hier / "wissen"
    return hier


def sessions_verzeichnis() -> Path:
    """Verzeichnis der Registry-Dateien (``wissen/sessions``)."""
    return bundle_root() / SESSIONS_UNTERVERZEICHNIS


def sperren_verzeichnis() -> Path:
    """Ablage für Sperrdateien der Sessions (von A47 verfeinert)."""
    return sessions_verzeichnis() / SPERREN_UNTERVERZEICHNIS


def registry_pfad(session_id: str) -> Path:
    """Registry-Datei einer Session: ``wissen/sessions/s<id>.json``."""
    return sessions_verzeichnis() / f"s{session_id}{REGISTRY_ENDUNG}"


def normalisiere_pfad(pfad) -> str:
    """Vereinheitlicht ``./``-relative und absolute Pfade als Bundle-relative.

    Pfade unterhalb der Bundle-Wurzel werden relativ (POSIX) zurückgegeben,
    alles andere bleibt als realer absoluter Pfad erhalten.
    """
    if pfad is None:
        return ""
    wurzel = Path(os.path.realpath(bundle_root()))
    kandidat = Path(str(pfad))
    if not kandidat.is_absolute():
        kandidat = wurzel / kandidat
    echt = Path(os.path.realpath(kandidat))
    try:
        return echt.relative_to(wurzel).as_posix()
    except ValueError:
        return echt.as_posix()


def jetzt() -> datetime:
    """Aktuelle UTC-Zeit; in Tests injizierbar."""
    return datetime.now(timezone.utc)


def _zeitstempel(zeit: datetime) -> str:
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return zeit.astimezone(timezone.utc).isoformat()


def prozess_start(pid: int) -> str:
    """Startzeit des Prozesses aus ``/proc/<pid>/stat`` (Feld 22, Ticks)."""
    try:
        inhalt = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return ""
    felder = inhalt.rsplit(")", 1)[-1].split()
    # Nach dem Kommando beginnt Feld 3 (state); starttime ist Feld 22 → Index 19.
    return felder[19] if len(felder) > 19 else ""


def boot_id() -> str:
    """Boot-ID des Containers/Rechners (erkennt Neustarts)."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _lese_registry_datei(pfad: Path) -> tuple[dict | None, str | None]:
    """Tolerant lesen: ``(eintrag, fehler)``; fehlende Datei = ``(None, None)``."""
    try:
        roh = pfad.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, None
    except OSError:
        return None, "Datei nicht lesbar"
    try:
        daten = json.loads(roh)
    except json.JSONDecodeError:
        return None, "ungültiges JSON"
    if not isinstance(daten, dict):
        return None, "kein JSON-Objekt"
    return daten, None


def lade_registry(session_id: str) -> dict:
    """Registry einer Session tolerant lesen; fehlt/kaputt → ``{}``."""
    eintrag, _fehler = _lese_registry_datei(registry_pfad(session_id))
    return eintrag or {}


def schreibe_registry(eintrag: dict) -> Path:
    """Schreibt einen Registry-Eintrag atomar (Temp-Datei + ``os.replace``)."""
    session_id = str(eintrag.get("id") or "").strip()
    if not session_id:
        raise EingabeFehler("Eintrag ohne id")

    ziel = registry_pfad(session_id)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(eintrag, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    fd, temp = tempfile.mkstemp(dir=ziel.parent, prefix=".tmp-", suffix=REGISTRY_ENDUNG)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(temp, ziel)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return ziel


def log_zeile(text: str, zeit: datetime | None = None) -> Path:
    """Hängt eine Zeile append-only an ``wissen/sessions/log.md`` an."""
    pfad = sessions_verzeichnis() / LOG_DATEINAME
    pfad.parent.mkdir(parents=True, exist_ok=True)
    zeile = f"- {_zeitstempel(zeit or jetzt())} {text}\n"
    with pfad.open("a", encoding="utf-8") as datei:
        datei.write(zeile)
    return pfad


# --- Identität -------------------------------------------------------------


def ermittle_session_id(cli_wert: str | None) -> str | None:
    """Session-ID aus ``--session`` (Vorrang) oder ``OPENCODE_SESSION_ID``."""
    kandidat = cli_wert if cli_wert is not None else os.environ.get("OPENCODE_SESSION_ID")
    if kandidat is None:
        return None
    kandidat = kandidat.strip()
    return kandidat or None


def _pruefe_session_id(session_id: str | None) -> str:
    if not session_id:
        raise EingabeFehler("Session-ID fehlt (OPENCODE_SESSION_ID oder --session).")
    if session_id in (".", "..") or any(zeichen in session_id for zeichen in ("/", "\\", "\x00")):
        raise EingabeFehler(f"Session-ID ist unzulässig: {session_id!r}")
    return session_id


# --- Befehle ---------------------------------------------------------------


def cmd_start(args) -> int:
    session_id = _pruefe_session_id(ermittle_session_id(args.session))
    rolle = (args.rolle or STANDARD_ROLLE).strip() or STANDARD_ROLLE
    verzeichnis = args.verzeichnis or os.getcwd()
    zeit = jetzt()

    bestand = lade_registry(session_id)
    if bestand:
        # Idempotent: gestartet und bestehende Felder bleiben, nur Heartbeat/Status.
        eintrag = dict(bestand)
        eintrag["heartbeat"] = _zeitstempel(zeit)
        eintrag["status"] = STATUS_AKTIV
        neu = False
    else:
        eintrag = {
            "id": session_id,
            "rolle": rolle,
            "verzeichnis": normalisiere_pfad(verzeichnis),
            "pid": os.getpid(),
            "prozess_start": prozess_start(os.getpid()),
            "boot_id": boot_id(),
            "gestartet": _zeitstempel(zeit),
            "heartbeat": _zeitstempel(zeit),
            "unter_agenten": [],
            "sperren": [],
            "status": STATUS_AKTIV,
            "markiert_loeschen": False,
        }
        neu = True

    schreibe_registry(eintrag)
    if neu:
        log_zeile(f"Start: s{session_id} ({eintrag['rolle']})", zeit=zeit)
    print(f"Session s{session_id} bereit ({eintrag['rolle']}, {eintrag['status']}).")
    return EXIT_OK


def _lade_registrierten_eintrag(session_id: str | None) -> tuple[str, dict]:
    """Prüft die Session-ID und liefert ``(id, eintrag)`` eines Eintrags.

    Fehlt die Session oder ist sie nicht registriert, endet der Befehl mit
    Exit 2; es wird keine Datei angelegt.
    """
    geprueft = _pruefe_session_id(session_id)
    eintrag = lade_registry(geprueft)
    if not eintrag or eintrag.get("id") != geprueft:
        raise EingabeFehler(f"Session s{geprueft} ist nicht registriert.")
    return geprueft, eintrag


def cmd_heartbeat(args) -> int:
    """Frischt ausschließlich ``heartbeat`` und ``status`` auf; kein Log."""
    session_id, eintrag = _lade_registrierten_eintrag(ermittle_session_id(args.session))
    zeit = jetzt()

    eintrag = dict(eintrag)
    eintrag["heartbeat"] = _zeitstempel(zeit)
    eintrag["status"] = STATUS_AKTIV
    schreibe_registry(eintrag)

    print(f"Session s{session_id} aktiv (Heartbeat {eintrag['heartbeat']}).")
    return EXIT_OK


def cmd_ende(args) -> int:
    """Setzt ``status: beendet`` und loggt einmalig; zweiter Aufruf ist still."""
    session_id, eintrag = _lade_registrierten_eintrag(ermittle_session_id(args.session))
    zeit = jetzt()

    if eintrag.get("status") != STATUS_BEENDET:
        eintrag = dict(eintrag)
        eintrag["status"] = STATUS_BEENDET
        schreibe_registry(eintrag)
        log_zeile(f"Ende: s{session_id} ({eintrag.get('rolle', '?')})", zeit=zeit)

    print(f"Session s{session_id} {eintrag.get('status', STATUS_BEENDET)}.")
    return EXIT_OK


def cmd_status(args) -> int:
    verzeichnis = sessions_verzeichnis()
    if args.session:
        dateien = [registry_pfad(args.session)]
    elif verzeichnis.is_dir():
        dateien = sorted(verzeichnis.glob(f"*{REGISTRY_ENDUNG}"))
    else:
        dateien = []

    if not dateien:
        print("Keine Sessions registriert.")
        return EXIT_OK

    for pfad in dateien:
        eintrag, fehler = _lese_registry_datei(pfad)
        if fehler is not None:
            print(f"{pfad.name}: fehlerhaft ({fehler})")
            continue
        if eintrag is None:
            print(f"{pfad.name}: nicht registriert")
            continue
        print(
            "s{id}: {status} · Rolle {rolle} · Verzeichnis {verzeichnis} · Heartbeat {heartbeat}".format(
                id=eintrag.get("id", "?"),
                status=eintrag.get("status", "?"),
                rolle=eintrag.get("rolle", "?"),
                verzeichnis=eintrag.get("verzeichnis", "?"),
                heartbeat=eintrag.get("heartbeat", "?"),
            )
        )
    return EXIT_OK


# --- CLI -------------------------------------------------------------------


def erstelle_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="session.py",
        description="Session-Registry parallel laufender Arbeitssessions.",
    )
    befehle = parser.add_subparsers(dest="befehl", required=True)

    p_start = befehle.add_parser("start", help="Session registrieren bzw. auffrischen")
    p_start.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_start.add_argument("--rolle", default=STANDARD_ROLLE, help="Rolle (Default: PM)")
    p_start.add_argument("--verzeichnis", help="Arbeitsverzeichnis (Default: CWD)")
    p_start.set_defaults(func=cmd_start)

    p_heartbeat = befehle.add_parser("heartbeat", help="Heartbeat und Status auffrischen")
    p_heartbeat.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_heartbeat.set_defaults(func=cmd_heartbeat)

    p_ende = befehle.add_parser("ende", help="Session beenden und loggen")
    p_ende.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_ende.set_defaults(func=cmd_ende)

    p_status = befehle.add_parser("status", help="Registry-Status anzeigen")
    p_status.add_argument("--session", help="Nur diese Session anzeigen")
    p_status.set_defaults(func=cmd_status)

    return parser


def main(argv=None) -> int:
    args = erstelle_parser().parse_args(argv)
    try:
        return args.func(args)
    except SessionFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return fehler.exit_code
    except OSError as fehler:
        meldung = fehler.strerror or "unbekannter Fehler"
        print(f"Fehler: Dateizugriff fehlgeschlagen ({meldung}).", file=sys.stderr)
        return EXIT_FEHLER
    except Exception:
        print("Fehler: unerwarteter Fehler.", file=sys.stderr)
        return EXIT_FEHLER


if __name__ == "__main__":
    sys.exit(main())
