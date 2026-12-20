#!/usr/bin/env python3
"""Session-Registry und gemeinsame Helfer für parallele Arbeitssessions.

Jede Arbeitssession (Top-Level-Prozess) hat genau einen Eintrag
``wissen/sessions/s<id>.json``. Unter-Agenten sind Kinder dieses Eintrags und
bekommen keine eigene Datei. Laufzeitdateien sind JSON (kein OKF-Scan); die
Historie steht im getrackten ``wissen/sessions/log.md``.

Das optionale Feld ``name`` ist der Anzeigename einer Session (gesetzt über
``start --name`` oder ``name ID NAME``). ``status`` und die App zeigen ihn vor
der technischen ID; fehlt er (Altdaten), wird nur die ID angezeigt.

Aufruf:
    python3 session.py start [--session ID] [--rolle PM] [--name NAME] [--verzeichnis DIR] [--dry-run]
    python3 session.py heartbeat [--session ID]
    python3 session.py ende [--session ID]
    python3 session.py status [--session ID]
    python3 session.py name ID NAME
    python3 session.py unter ELTERN-ID [--session KIND-ID] [--rolle ROLLE]
    python3 session.py claim AUFGABE [--unter ROLLE] [--erneuern] [--ttl SEKUNDEN]
    python3 session.py release AUFGABE [--ergebnis TEXT]
    python3 session.py datei claim PFAD [--ttl SEKUNDEN]
    python3 session.py datei release PFAD
    python3 session.py datei liste
    python3 session.py nachricht senden --an ID --text TEXT [--betreff TEXT]
    python3 session.py postfach lesen [--session ID]
    python3 session.py postfach quittieren DATEI
    python3 session.py frage melden --aufgabe STAMM [--an MASTER]
    python3 session.py uebergabe schreiben AUFGABE --stand ... --naechster-schritt ...
        --offene-fragen ... --belege ...

Nachrichten liegen als JSON im Postfach des Empfängers
(``wissen/sessions/<id>/inbox/`` bzw. ``gelesen/``) und berühren den OKF-Scan
nicht.

Identität: ``OPENCODE_SESSION_ID`` (Override ``--session``), Rolle ``--rolle``
(Default ``PM``), Arbeitsverzeichnis ``--verzeichnis`` (Default CWD).

Exit-Codes: 0 ok, 2 Eingabe/ID/Zustellbarkeit, 3 Aufgabe belegt,
4 Dateikonflikt, 5 fremde Sperre, 1 unerwarteter Fehler (Meldung auf stderr).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

EXIT_OK = 0
EXIT_FEHLER = 1
EXIT_EINGABE = 2
EXIT_BELEGT = 3
EXIT_KONFLIKT = 4
EXIT_FREMDE_SPERRE = 5
# A54/P4: Die Wache hat Auffälligkeiten gefunden.
EXIT_AUFFAELLIG = 6

# Siebzehn Felder je Registry-Eintrag (Reihenfolge = Dokumentation, JSON sortiert).
# ``name`` ist optional: Altdaten ohne das Feld bleiben gültig (Fallback: id).
# A54/P2: ``aufgabe``, ``taetigkeit``, ``arbeitsstatus`` und ``letzte_antwort``
# sind ebenfalls optional – Altdaten ohne sie bleiben lesbar (Defaults).
REGISTRY_FELDER = (
    "id",
    "rolle",
    "name",
    "verzeichnis",
    "pid",
    "prozess_start",
    "boot_id",
    "gestartet",
    "heartbeat",
    "unter_agenten",
    "sperren",
    "aufgabe",
    "taetigkeit",
    "arbeitsstatus",
    "letzte_antwort",
    "status",
    "markiert_loeschen",
)

STANDARD_ROLLE = "PM"
STANDARD_UNTER_ROLLE = "unter"
STATUS_AKTIV = "aktiv"
STATUS_BEENDET = "beendet"
STATUS_WARTET = "wartet"

# A54/P2: Arbeitsstatus je Session (Anzeige in status/App).
ARBEITSSTATUS_WERTE = ("arbeitet", "wartet", "blockiert", "fertig")
STANDARD_ARBEITSSTATUS = "arbeitet"

SESSIONS_UNTERVERZEICHNIS = "sessions"
SPERREN_UNTERVERZEICHNIS = "sperren"
AUFGABEN_UNTERVERZEICHNIS = "aufgaben"
AUFGABEN_SPERREN_UNTERVERZEICHNIS = ".sperren"
LOG_DATEINAME = "log.md"
REGISTRY_ENDUNG = ".json"
SPERR_ENDUNG = ".lock"

# Acht Felder je Sperrdatei (Reihenfolge = Dokumentation, JSON sortiert).
SPERR_FELDER = (
    "aufgabe",
    "halter",
    "rolle",
    "unter_agenten",
    "seit",
    "erneuert",
    "ttl_sekunden",
    "dateien",
)
STANDARD_TTL_SEKUNDEN = 900
STANDARD_ERGEBNIS = "abgeschlossen"
ABSCHNITT_DATEIEN = "betroffene dateien"

# A51/P1: Datei-Sperren liegen neben den Aufgaben-Sperren, benannt nach dem
# SHA-256 des normalisierten Pfads (Dateinamen sind sonst nicht abbildbar).
DATEI_SPERREN_UNTERVERZEICHNIS = "dateien"
DATEI_SPERR_ENDUNG = ".json"
# Sechs Felder je Datei-Sperre (Reihenfolge = Dokumentation, JSON sortiert).
DATEI_SPERR_FELDER = (
    "pfad",
    "halter",
    "aufgabe",
    "seit",
    "erneuert",
    "ttl_sekunden",
)

# A46-W: Halter der Session ist der langlebige Ahne, nicht das kurzlebige CLI.
HALTER_PID_ENV = "SESSION_HALTER_PID"
SHELL_NAMEN = frozenset(
    {"bash", "sh", "dash", "zsh", "ksh", "mksh", "ash", "fish", "csh", "tcsh"}
)

# Postfach (A48): je Session ``inbox/`` und ``gelesen/``, Archiv beim Aufräumen.
POSTFACH_INBOX = "inbox"
POSTFACH_GELESEN = "gelesen"
POSTFACH_ARCHIV = "archiv"
NACHRICHT_ENDUNG = ".json"
# A54/P1: Protokollfelder zuerst; alte Nachrichten ohne sie bleiben lesbar.
NACHRICHT_FELDER = (
    "id",
    "art",
    "bezug",
    "faellig",
    "prioritaet",
    "von",
    "an",
    "zeit",
    "text",
    "betreff",
)
NACHRICHT_ARTEN = ("auftrag", "statusabfrage", "antwort", "status", "frage")
STANDARD_NACHRICHT_ART = "auftrag"

# Übergabe-Abschnitt in Aufgaben-Dateien (A48).
UEBERGABE_UEBERSCHRIFT = "# Übergabe"
UEBERGABE_FELDER = ("Stand", "Nächster Schritt", "Offene Fragen", "Belege")


class SessionFehler(Exception):
    """Basisfehler des Werkzeugs; die Meldung ist für die CLI-Ausgabe gedacht."""

    exit_code = EXIT_FEHLER


class EingabeFehler(SessionFehler):
    """Fehlende oder unzulässige Eingabe (Session-ID, Eintrag)."""

    exit_code = EXIT_EINGABE


class BelegtFehler(SessionFehler):
    """Aufgabe ist bereits von einer anderen (oder derselben) Session gesperrt."""

    exit_code = EXIT_BELEGT


class KonfliktFehler(SessionFehler):
    """Eine betroffene Datei wird bereits von einer anderen Aufgabe gehalten."""

    exit_code = EXIT_KONFLIKT


class FremdeSperreFehler(SessionFehler):
    """Release durch eine Session, die nicht Halter der Sperre ist."""

    exit_code = EXIT_FREMDE_SPERRE


# --- Gemeinsame Helfer (stabile Schnittstelle für A46–A48) ------------------


def bundle_root() -> Path:
    """OKF-Bundle-Wurzel: ``BUNDLE_ROOT`` oder Aufwärtssuche nach ``wissen/``.

    Ohne ``wissen/`` endet der Aufruf mit ``EingabeFehler`` statt still in ein
    fremdes Verzeichnis zu schreiben.
    """
    wert = os.environ.get("BUNDLE_ROOT")
    if wert:
        return Path(wert)
    hier = Path.cwd()
    for kandidat in (hier, *hier.parents):
        if (kandidat / "wissen").is_dir():
            return kandidat / "wissen"
    raise EingabeFehler("OKF-Bundle nicht gefunden (kein wissen/ im CWD oder darüber).")


def sessions_verzeichnis() -> Path:
    """Verzeichnis der Registry-Dateien (``wissen/sessions``)."""
    return bundle_root() / SESSIONS_UNTERVERZEICHNIS


def sperren_verzeichnis() -> Path:
    """Ablage für Sperrdateien der Sessions (von A47 verfeinert)."""
    return sessions_verzeichnis() / SPERREN_UNTERVERZEICHNIS


def aufgaben_verzeichnis() -> Path:
    """Verzeichnis der Aufgabendateien (``wissen/aufgaben``)."""
    return bundle_root() / AUFGABEN_UNTERVERZEICHNIS


def aufgaben_sperren_verzeichnis() -> Path:
    """Ablage der Aufgaben-Sperren (``wissen/aufgaben/.sperren``, A47)."""
    return aufgaben_verzeichnis() / AUFGABEN_SPERREN_UNTERVERZEICHNIS


def sperr_pfad(aufgabe: str) -> Path:
    """Sperrdatei einer Aufgabe: ``wissen/aufgaben/.sperren/<aufgabe>.lock``."""
    return aufgaben_sperren_verzeichnis() / f"{aufgabe}{SPERR_ENDUNG}"


def datei_sperren_verzeichnis() -> Path:
    """Ablage der Datei-Sperren (``wissen/aufgaben/.sperren/dateien``, A51/P1)."""
    return aufgaben_sperren_verzeichnis() / DATEI_SPERREN_UNTERVERZEICHNIS


def datei_sperr_pfad(datei) -> Path:
    """Sperrdatei einer Datei: ``<sha256 des normalisierten Pfads>.json`` (A51/P1).

    Gesperrt wird der über :func:`_normalisiere_datei` vereinheitlichte Pfad;
    ``./x`` und ``x`` treffen damit dieselbe Sperre.
    """
    schluessel = hashlib.sha256(_normalisiere_datei(datei).encode("utf-8")).hexdigest()
    return datei_sperren_verzeichnis() / f"{schluessel}{DATEI_SPERR_ENDUNG}"


def registry_pfad(session_id: str) -> Path:
    """Registry-Datei einer Session: ``wissen/sessions/s<id>.json``."""
    return sessions_verzeichnis() / f"s{session_id}{REGISTRY_ENDUNG}"


def konfig_pfad() -> Path:
    """Projekt-Konfiguration ``config.json`` neben dem OKF-Bundle (A56)."""
    return bundle_root().parent / "config.json"


def app_url() -> str:
    """Zentrale App-URL aus ``config.json`` (leer, wenn nicht konfiguriert)."""
    try:
        daten = json.loads(konfig_pfad().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    if not isinstance(daten, dict):
        return ""
    wert = daten.get("app_url")
    return wert.strip() if isinstance(wert, str) else ""


def detail_link(relpfad: str) -> str:
    """Detail-Link der App zu einem Bundle-Pfad (A56) oder der Pfad selbst.

    Der Link-Bau lebt in ``tagesstart.detail_link``; der Import erfolgt lazy,
    weil ``tagesstart`` seinerseits ``session`` importiert.
    """
    pfad = str(relpfad).replace(os.sep, "/").lstrip("/")
    url = app_url()
    if not url:
        return pfad
    import tagesstart

    return tagesstart.detail_link(url, pfad)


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


def _dateistempel(zeit: datetime) -> str:
    """Dateisystem-sicherer UTC-Zeitstempel (Mikrosekunden, sortierbar)."""
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return zeit.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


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


def _prozess_info(pid: int) -> tuple[int, str] | None:
    """``(Eltern-PID, Kommandoname)`` aus ``/proc/<pid>/stat``; fehlt → ``None``."""
    try:
        inhalt = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return None
    kopf, _, rest = inhalt.rpartition(")")
    kommando = kopf.split("(", 1)[-1].strip()
    felder = rest.split()
    # Nach dem Kommando beginnt Feld 3 (state); ppid ist Feld 4 → Index 1.
    if not kommando or len(felder) < 2:
        return None
    try:
        return int(felder[1]), kommando
    except ValueError:
        return None


def halter_pid(parent_map: dict[int, tuple[int, str]] | None = None) -> int:
    """PID des langlebigen Halter-Prozesses der Session (A46-W).

    Das CLI (``session.py start``) lebt nur kurz; als Halter gilt deshalb der
    erste Nicht-Shell-Ahne (typisch ``opencode-pty``, pro Session langlebig):
    Die Ahnenkette wird hochgelaufen, solange der direkte Ahne eine Shell ist
    (:data:`SHELL_NAMEN`). Endet die Kette vorher, gilt der letzte
    Nicht-init-Ahne. ``SESSION_HALTER_PID`` (positive PID eines existierenden
    Prozesses) überschreibt. ``parent_map`` (PID → ``(Eltern-PID,
    Kommandoname)``) macht die Funktion ohne echte Prozesse testbar.
    """
    eltern_von = _prozess_info if parent_map is None else parent_map.get

    override = os.environ.get(HALTER_PID_ENV, "").strip()
    if override:
        try:
            pid = int(override)
        except ValueError:
            raise EingabeFehler(f"{HALTER_PID_ENV} ist keine Zahl: {override!r}") from None
        if pid <= 0 or eltern_von(pid) is None:
            raise EingabeFehler(
                f"{HALTER_PID_ENV}={pid} verweist auf keinen laufenden Prozess."
            )
        return pid

    aktuell = os.getpid()
    letzter_nicht_init = aktuell
    besucht = {aktuell}
    while True:
        info = eltern_von(aktuell)
        if info is None:
            return letzter_nicht_init
        eltern, _kommando = info
        if eltern <= 1 or eltern in besucht:
            return letzter_nicht_init
        ahnen_kommando = (eltern_von(eltern) or (eltern, ""))[1]
        if ahnen_kommando not in SHELL_NAMEN:
            return eltern
        letzter_nicht_init = eltern
        besucht.add(eltern)
        aktuell = eltern


def _halter_identitaet() -> dict:
    """``pid``/``prozess_start``/``boot_id`` des Halter-Prozesses für die Registry."""
    pid = halter_pid()
    return {
        "pid": pid,
        "prozess_start": prozess_start(pid),
        "boot_id": boot_id(),
    }


def _lese_registry_datei(pfad: Path) -> tuple[dict | None, str | None]:
    """Tolerant lesen: ``(eintrag, fehler)``; fehlende Datei = ``(None, None)``."""
    try:
        roh = pfad.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, None
    except UnicodeDecodeError:
        return None, "nicht UTF-8"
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


def _schreibe_atomar(ziel: Path, inhalt: str) -> None:
    """Schreibt Text atomar (Temp-Datei + ``os.replace``) — nie halbe Dateien.

    Der Dateimodus eines bestehenden Ziels bleibt erhalten (sonst 0644), weil
    ``mkstemp`` sonst still 0600 setzen würde.
    """
    ziel.parent.mkdir(parents=True, exist_ok=True)
    modus = stat.S_IMODE(ziel.stat().st_mode) if ziel.exists() else 0o644

    fd, temp = tempfile.mkstemp(dir=ziel.parent, prefix=".tmp-", suffix=ziel.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.chmod(temp, modus)
        os.replace(temp, ziel)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def schreibe_registry(eintrag: dict) -> Path:
    """Schreibt einen Registry-Eintrag atomar (Temp-Datei + ``os.replace``)."""
    session_id = str(eintrag.get("id") or "").strip()
    if not session_id:
        raise EingabeFehler("Eintrag ohne id")

    ziel = registry_pfad(session_id)
    inhalt = json.dumps(eintrag, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    _schreibe_atomar(ziel, inhalt)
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


def _pruefe_name(name) -> str:
    """Anzeigename: getrimmt und nie leer (leer ist ein Eingabefehler)."""
    wert = str(name or "").strip()
    if not wert:
        raise EingabeFehler("Name darf nicht leer sein.")
    return wert


# --- Befehle ---------------------------------------------------------------


def _standard_eintrag(
    session_id: str, rolle: str, verzeichnis: str, zeit: datetime
) -> dict:
    """Vollständiger Registry-Eintrag mit allen siebzehn Feldern."""
    return {
        "id": session_id,
        "rolle": rolle,
        "name": "",
        "verzeichnis": normalisiere_pfad(verzeichnis),
        **_halter_identitaet(),
        "gestartet": _zeitstempel(zeit),
        "heartbeat": _zeitstempel(zeit),
        "unter_agenten": [],
        "sperren": [],
        "aufgabe": "",
        "taetigkeit": "",
        "arbeitsstatus": STANDARD_ARBEITSSTATUS,
        "letzte_antwort": "",
        "status": STATUS_AKTIV,
        "markiert_loeschen": False,
    }


def _raeume_vorher_auf(session_id: str, zeit: datetime) -> None:
    """A46-P4/P5: Abgleich vor Registrierung/Claim (gibt Sperren toter Sessions frei).

    Die eigene Session wird dabei nie entfernt (``eigene_id``) – sie lebt per
    Definition, auch wenn der Halter noch nicht in der Registry steht.
    """
    import session_abgleich  # lazy: session_abgleich importiert session

    session_abgleich.aufraeumen(jetzt=zeit, eigene_id=session_id)


def cmd_start(args) -> int:
    """Registriert die Session bzw. frischt sie idempotent auf.

    Bei einer Wiederholung bleiben ``gestartet`` und alle bestehenden Werte
    erhalten; fehlende der zwölf Felder werden aus dem Standard-Eintrag
    ergänzt. ``--rolle`` und ``--verzeichnis`` werden dann absichtlich
    ignoriert, damit ein erneuter ``start`` die laufende Session nicht
    umschreibt. Die ``id`` stammt immer aus der Session-ID, nie aus der Datei.
    Vor der Registrierung läuft der Abgleich (A46-P4); ``--dry-run`` zeigt nur
    den geplanten Eintrag und ändert nichts.
    """
    session_id = _pruefe_session_id(ermittle_session_id(args.session))
    rolle = (args.rolle or STANDARD_ROLLE).strip() or STANDARD_ROLLE
    verzeichnis = args.verzeichnis or os.getcwd()
    zeit = jetzt()

    if not args.dry_run:
        # A46-P4/K1: erst aufräumen, dann lesen – sonst würde ein vom Abgleich
        # entfernter toter Eintrag mit alter pid/startzeit/boot_id fortgeschrieben.
        _raeume_vorher_auf(session_id, zeit)

    bestand = lade_registry(session_id)
    standard = _standard_eintrag(session_id, rolle, verzeichnis, zeit)
    if bestand:
        eintrag = {**standard, **bestand, "id": session_id}
        neu = False
    else:
        eintrag = standard
        neu = True
    # A55: Nur ein ausdrücklich übergebenes --name ändert den Namen; ohne
    # Angabe bleibt ein vorhandener Name erhalten.
    if args.name is not None:
        eintrag["name"] = _pruefe_name(args.name)
    # Idempotent: nur Heartbeat/Status auffrischen, alles andere bleibt.
    eintrag["heartbeat"] = _zeitstempel(zeit)
    eintrag["status"] = STATUS_AKTIV
    # A49-H7: Eine neu gestartete Instanz erbt keine Lösch-Markierung – sonst
    # würde der Abgleich sie ohne die Bestätigung der Projektleitung entfernen.
    eintrag["markiert_loeschen"] = False
    eintrag.pop("markiert_loeschen_zeit", None)
    eintrag.pop("markiert_loeschen_herkunft", None)
    # A46-W: Die Identität ist immer die des Halter-Prozesses – nie die alte
    # (kurzlebige) CLI-PID eines bestehenden Eintrags fortschreiben.
    for feld in ("pid", "prozess_start", "boot_id"):
        eintrag[feld] = standard[feld]

    if args.dry_run:
        print(
            f"Session s{session_id} würde registriert "
            f"({eintrag['rolle']}, {eintrag['status']}) – nichts geändert."
        )
        return EXIT_OK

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


def cmd_name(args) -> int:
    """Setzt den Anzeigenamen einer registrierten Session (A55).

    Leerer Name ist ein Eingabefehler; eine unbekannte Session wird nicht
    angelegt. Geschrieben wird atomar, geloggt nur bei echter Änderung.
    """
    session_id, eintrag = _lade_registrierten_eintrag(args.session_id)
    name = _pruefe_name(args.name)

    if eintrag.get("name") != name:
        eintrag = dict(eintrag)
        eintrag["name"] = name
        schreibe_registry(eintrag)
        log_zeile(f"Name: s{session_id} → {name}")

    print(f"Session s{session_id}: Name {name!r}.")
    return EXIT_OK


def cmd_heartbeat(args) -> int:
    """Frischt ausschließlich ``heartbeat`` und ``status`` auf; kein Log.

    Zusätzlich werden die Leases eigener Aufgaben-Sperren erneuert (A47):
    Der Halter lebt nachweislich, also darf ``erneuert`` mitlaufen.
    """
    session_id, eintrag = _lade_registrierten_eintrag(ermittle_session_id(args.session))
    zeit = jetzt()

    eintrag = dict(eintrag)
    eintrag["heartbeat"] = _zeitstempel(zeit)
    eintrag["status"] = STATUS_AKTIV
    # A46-W: Auch die Heartbeat-Aktualisierung schreibt die Halter-Identität
    # (nie die kurzlebige CLI-PID).
    eintrag.update(_halter_identitaet())
    schreibe_registry(eintrag)
    _erneuere_eigene_sperren(session_id, zeit)

    print(f"Session s{session_id} aktiv (Heartbeat {eintrag['heartbeat']}).")
    return EXIT_OK


def cmd_ende(args) -> int:
    """Setzt ``status: beendet`` und loggt einmalig; zweiter Aufruf ist still.

    A54/P6: Existiert für die Session eine Kanalprüfung-Automation (Marker
    ``automation.json``), wird sie pausiert. Fehler dabei blockieren das Ende
    nicht – sie erscheinen als Hinweis.
    """
    session_id, eintrag = _lade_registrierten_eintrag(ermittle_session_id(args.session))
    zeit = jetzt()

    if eintrag.get("status") != STATUS_BEENDET:
        eintrag = dict(eintrag)
        eintrag["status"] = STATUS_BEENDET
        schreibe_registry(eintrag)
        log_zeile(f"Ende: s{session_id} ({eintrag.get('rolle', '?')})", zeit=zeit)

    import session_master_worker as mw

    if mw.hat_automation(session_id):
        try:
            print(mw.automation_entfernen(session_id))
        except SessionFehler as fehler:
            print(f"Hinweis: Automation nicht pausiert ({fehler}).", file=sys.stderr)

    print(f"Session s{session_id} {eintrag.get('status', STATUS_BEENDET)}.")
    return EXIT_OK


def cmd_unter(args) -> int:
    """Trägt einen Unter-Agenten idempotent in ``unter_agenten`` der Eltern ein.

    Der Unter-Agent bekommt keine eigene Registry-Datei. Existiert seine ``id``
    bereits im Eintrag, bleibt alles unverändert (insbesondere ``seit``); nur
    ein neuer Unter-Agent wird angehängt und geloggt.
    """
    eltern_id, eltern = _lade_registrierten_eintrag(args.eltern)
    kind_id = _pruefe_session_id(ermittle_session_id(args.session))
    if kind_id == eltern_id:
        raise EingabeFehler(
            f"Unter-Agent s{kind_id} kann nicht seine eigene Eltern-Session sein."
        )
    rolle = (args.rolle or STANDARD_UNTER_ROLLE).strip() or STANDARD_UNTER_ROLLE
    zeit = jetzt()

    unter_agenten = eltern.get("unter_agenten")
    if not isinstance(unter_agenten, list):
        unter_agenten = []
    vorhanden = any(
        isinstance(eintrag, dict) and eintrag.get("id") == kind_id
        for eintrag in unter_agenten
    )
    if not vorhanden:
        unter_agenten = [
            *unter_agenten,
            {"id": kind_id, "rolle": rolle, "seit": _zeitstempel(zeit)},
        ]
        eltern = dict(eltern)
        eltern["unter_agenten"] = unter_agenten
        schreibe_registry(eltern)
        log_zeile(f"Unter-Agent: {kind_id} ({rolle}) unter {eltern_id}", zeit=zeit)

    print(f"Unter-Agent s{kind_id} ({rolle}) bei s{eltern_id} eingetragen.")
    return EXIT_OK


def cmd_status(args) -> int:
    verzeichnis = sessions_verzeichnis()
    if args.session:
        session_id = _pruefe_session_id(args.session)
        dateien = [registry_pfad(session_id)]
    elif verzeichnis.is_dir():
        dateien = sorted(verzeichnis.glob(f"*{REGISTRY_ENDUNG}"))
    else:
        dateien = []

    if not dateien:
        print("Keine Sessions registriert.")
        return EXIT_OK

    for pfad in dateien:
        try:
            eintrag, fehler = _lese_registry_datei(pfad)
        except Exception:  # letzte Verteidigung: eine Datei darf die Liste nie kippen
            print(f"{pfad.name}: fehlerhaft (nicht lesbar)")
            continue
        if fehler is not None:
            print(f"{pfad.name}: fehlerhaft ({fehler})")
            continue
        if eintrag is None:
            print(f"{pfad.name}: nicht registriert")
            continue
        session_id = str(eintrag.get("id") or "?")
        name = str(eintrag.get("name") or "").strip()
        # A55: Name zuerst, ID als Zusatz; ohne Namen bleibt die ID allein.
        anzeige = f"{name} ({session_id})" if name else session_id
        zusatz = ""
        aufgabe = str(eintrag.get("aufgabe") or "").strip()
        offene = eintrag.get("offene_fragen")
        if aufgabe and isinstance(offene, int) and offene > 0:
            wort = "offene Frage" if offene == 1 else "offene Fragen"
            zusatz = f" · wartet auf Antwort: {aufgabe} ({offene} {wort})"
        print(
            "{anzeige}: {status} · Rolle {rolle} · Verzeichnis {verzeichnis} · Heartbeat {heartbeat}{zusatz}".format(
                anzeige=anzeige,
                status=eintrag.get("status", "?"),
                rolle=eintrag.get("rolle", "?"),
                verzeichnis=eintrag.get("verzeichnis", "?"),
                heartbeat=eintrag.get("heartbeat", "?"),
                zusatz=zusatz,
            )
        )
        # A54/P2: Arbeitsstand, Subagenten und ungelesene Nachrichten.
        unter_agenten = eintrag.get("unter_agenten")
        anzahl_unter = len(unter_agenten) if isinstance(unter_agenten, list) else 0
        print(
            "  Aufgabe {aufgabe} · Tätigkeit {taetigkeit} · Arbeitsstatus {arbeitsstatus}"
            " · Subagenten {unter} · ungelesene Nachrichten {ungelesen}"
            " · letzte Antwort {antwort}".format(
                aufgabe=aufgabe or "–",
                taetigkeit=str(eintrag.get("taetigkeit") or "").strip() or "–",
                arbeitsstatus=str(
                    eintrag.get("arbeitsstatus") or STANDARD_ARBEITSSTATUS
                ),
                unter=anzahl_unter,
                ungelesen=len(lade_nachrichten(session_id)),
                antwort=str(eintrag.get("letzte_antwort") or "").strip() or "–",
            )
        )
    return EXIT_OK


# --- Aufgaben-Sperren: Claim und Release (A47) ------------------------------


def _pruefe_aufgabe(aufgabe: str) -> str:
    """Aufgaben-Kennung als Dateistamm; wehrt Pfad-Ausbrüche ab."""
    wert = str(aufgabe or "").strip()
    if wert.endswith(".md"):
        wert = wert[:-3]
    if not wert or wert in (".", "..") or any(
        zeichen in wert for zeichen in ("/", "\\", "\x00")
    ):
        raise EingabeFehler(f"Aufgabe ist unzulässig: {aufgabe!r}")
    return wert


def _finde_aufgaben_datei(aufgabe: str) -> Path:
    """Aufgabendatei ``wissen/aufgaben/<aufgabe>.md`` (muss existieren)."""
    pfad = aufgaben_verzeichnis() / f"{aufgabe}.md"
    if not pfad.is_file():
        raise EingabeFehler(f"Aufgabe {aufgabe} nicht gefunden ({pfad}).")
    return pfad


def _dateien_aus_abschnitt(text: str) -> list[str]:
    """Dateien aus dem Abschnitt ``# Betroffene Dateien`` (Backtick-Pfade)."""
    dateien: list[str] = []
    im_abschnitt = False
    for zeile in text.splitlines():
        gestrippt = zeile.strip()
        if gestrippt.startswith("#"):
            titel = gestrippt.lstrip("#").strip().lower()
            im_abschnitt = titel == ABSCHNITT_DATEIEN
            continue
        if not im_abschnitt or not gestrippt:
            continue
        treffer = re.findall(r"`([^`]+)`", zeile)
        if treffer:
            dateien.extend(treffer)
        else:
            eintrag = gestrippt[2:].strip() if gestrippt.startswith("- ") else gestrippt
            dateien.append(eintrag)
    return dateien


def _dateien_aus_frontmatter(text: str) -> list[str]:
    """Fallback: ``dateien:`` im YAML-Frontmatter (inline oder Blockliste)."""
    zeilen = text.splitlines()
    if not zeilen or zeilen[0].strip() != "---":
        return []
    dateien: list[str] = []
    sammle = False
    for zeile in zeilen[1:]:
        if zeile.strip() == "---":
            break
        if sammle:
            gestrippt = zeile.strip()
            if gestrippt.startswith("- "):
                dateien.append(gestrippt[2:].strip().strip("\"'"))
                continue
            sammle = False
        if zeile.startswith("dateien:"):
            wert = zeile.split(":", 1)[1].strip()
            if wert.startswith("["):
                wert = wert.strip("[]")
            if wert:
                dateien.extend(
                    teil.strip().strip("\"'") for teil in wert.split(",") if teil.strip()
                )
            else:
                sammle = True
    return dateien


def _normalisiere_datei(pfad) -> str:
    """Vereinheitlicht relative und absolute Pfade auf Projekt-Root-Sicht.

    Relative Pfade gelten als projekt-relativ (wie in Aufgabendateien
    notiert); absolute Pfade unterhalb des Projekt-Roots (Elternverzeichnis
    von ``wissen/``) bzw. des Bundles werden entsprechend gekürzt, alles
    andere bleibt absolut. ``./`` und ``..`` werden lexikalisch aufgelöst.
    """
    text = str(pfad or "").strip().strip("\"'")
    if not text:
        return ""
    if Path(text).is_absolute():
        echt = Path(os.path.realpath(text))
        projekt = Path(os.path.realpath(bundle_root().parent))
        bundle = Path(os.path.realpath(bundle_root()))
        for wurzel, praefix in ((projekt, ""), (bundle, "wissen/")):
            try:
                return praefix + echt.relative_to(wurzel).as_posix()
            except ValueError:
                continue
        return echt.as_posix()
    return os.path.normpath(text).replace(os.sep, "/")


def _normalisiere_dateiliste(dateien) -> list[str]:
    ergebnis: list[str] = []
    for datei in dateien:
        normalisiert = _normalisiere_datei(datei)
        if normalisiert and normalisiert not in ergebnis:
            ergebnis.append(normalisiert)
    return ergebnis


def _lies_betroffene_dateien(pfad: Path) -> list[str]:
    """Betroffene Dateien einer Aufgabe: Abschnitt, sonst Frontmatter."""
    try:
        text = pfad.read_text(encoding="utf-8")
    except OSError:
        raise EingabeFehler(f"Aufgabendatei nicht lesbar: {pfad}")
    dateien = _dateien_aus_abschnitt(text)
    if not dateien:
        dateien = _dateien_aus_frontmatter(text)
    return _normalisiere_dateiliste(dateien)


def _lese_sperre(pfad: Path) -> dict | None:
    """Sperrdatei tolerant lesen; fehlt/kaputt → ``None``."""
    daten, _fehler = _lese_registry_datei(pfad)
    return daten


def _exklusiv_anlegen(pfad: Path, inhalt: dict) -> bool:
    """Veröffentlicht die Sperrdatei atomar; ``False``, wenn sie schon belegt ist.

    Der vollständige Inhalt wird zuerst in eine Temp-Datei geschrieben und dann
    per ``os.link`` veröffentlicht (``O_EXCL``-Semantik wie in A46): Ein zweiter
    Claimer kann die Sperre nie leer oder halb geschrieben lesen, und ein
    Absturz vor der Veröffentlichung hinterlässt keine Sperrdatei.
    """
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(inhalt, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    temp = pfad.with_name(f".{pfad.name}.{os.getpid()}.tmp")
    try:
        temp.write_text(text, encoding="utf-8")
        os.link(temp, pfad)
    except FileExistsError:
        return False
    finally:
        temp.unlink(missing_ok=True)
    return True


def _schreibe_sperre(pfad: Path, inhalt: dict) -> None:
    """Überschreibt eine Sperrdatei atomar (Temp-Datei + ``os.replace``)."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(inhalt, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fd, temp = tempfile.mkstemp(dir=pfad.parent, prefix=".tmp-", suffix=SPERR_ENDUNG)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as datei:
            datei.write(text)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(temp, pfad)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def _parse_zeit(wert) -> datetime | None:
    """ISO-Zeitstempel lesen; fehlt/unbrauchbar → ``None`` (UTC angenommen)."""
    text = str(wert or "").strip()
    if not text:
        return None
    try:
        zeit = datetime.fromisoformat(text)
    except ValueError:
        return None
    return zeit if zeit.tzinfo else zeit.replace(tzinfo=timezone.utc)


def _ttl_abgelaufen(sperre: dict, zeit: datetime) -> bool:
    """Lease abgelaufen? Ohne gültigen Zeitstempel/TTL gilt sie als abgelaufen."""
    erneuert = _parse_zeit(sperre.get("erneuert"))
    try:
        ttl = int(sperre.get("ttl_sekunden"))
    except (TypeError, ValueError):
        return True
    if erneuert is None or ttl <= 0:
        return True
    return zeit >= erneuert + timedelta(seconds=ttl)


def _halter_lebendig(halter: str, probe=None) -> bool:
    """Lebendigkeitsprüfung aus A46 für die Halter-Session (Registry-Eintrag)."""
    eintrag = lade_registry(halter)
    if not eintrag or eintrag.get("id") != halter:
        return False
    import session_abgleich  # lazy: session_abgleich importiert session

    pruefe = probe or session_abgleich._umgebungsprobe
    return session_abgleich.ist_lebendig(eintrag, pruefe)


def _uebernehme_tote_sperre(pfad: Path, probe=None) -> str | None:
    """Übernimmt eine abgelaufene Sperre atomar per Umbenennen (W1).

    Wie ``_reaper_lock_erwerben`` in A46: Die alte Sperrdatei wird auf einen
    eindeutigen Namen umbenannt und ihr Inhalt danach erneut geprüft. Hat
    zwischenzeitlich eine lebende Session die Sperre ersetzt, wird sie
    zurückgelegt und nichts übernommen. Rückgabe: Halter der übernommenen
    Sperre oder ``None`` (nichts übernommen).
    """
    beiseite = pfad.with_name(f".{pfad.name}.{os.getpid()}.uebernahme")
    try:
        os.rename(pfad, beiseite)
    except FileNotFoundError:
        return None
    try:
        erneut = _lese_sperre(beiseite)
        halter = str((erneut or {}).get("halter") or "")
        if erneut is not None and _halter_lebendig(halter, probe):
            # Zwischen Prüfung und Umbenennen erneuert: zurücklegen, nicht übernehmen.
            if not pfad.exists():
                os.rename(beiseite, pfad)
            return None
        return halter or "?"
    finally:
        beiseite.unlink(missing_ok=True)


def _formatiere_dauer(dauer: timedelta) -> str:
    sekunden = max(0, int(dauer.total_seconds()))
    stunden, rest = divmod(sekunden, 3600)
    minuten, sekunden = divmod(rest, 60)
    if stunden:
        return f"{stunden} h {minuten} min"
    if minuten:
        return f"{minuten} min {sekunden} s"
    return f"{sekunden} s"


def _heartbeat_alter(halter: str, zeit: datetime) -> str:
    heartbeat = _parse_zeit(lade_registry(halter).get("heartbeat"))
    if heartbeat is None:
        return "unbekannt"
    return _formatiere_dauer(zeit - heartbeat)


def _belegt_meldung(sperre: dict, zeit: datetime) -> str:
    halter = str(sperre.get("halter") or "?")
    dateien = ", ".join(str(datei) for datei in sperre.get("dateien") or []) or "keine"
    return (
        f"Aufgabe {sperre.get('aufgabe', '?')} ist belegt von s{halter} "
        f"(Heartbeat vor {_heartbeat_alter(halter, zeit)}; Dateien: {dateien})."
    )


def _datei_konflikte(
    dateien: list[str], eigene_aufgabe: str
) -> dict[str, tuple[str, str]]:
    """Überschneidungen mit anderen Sperren: Datei → (Aufgabe, Halter)."""
    konflikte: dict[str, tuple[str, str]] = {}
    verzeichnis = aufgaben_sperren_verzeichnis()
    if not verzeichnis.is_dir():
        return konflikte
    eigene = set(dateien)
    for pfad in sorted(verzeichnis.glob(f"*{SPERR_ENDUNG}")):
        if pfad.stem == eigene_aufgabe:
            continue
        sperre = _lese_sperre(pfad)
        if not sperre:
            continue
        fremde = {_normalisiere_datei(datei) for datei in sperre.get("dateien") or []}
        for gemeinsam in sorted(eigene & fremde):
            konflikte[gemeinsam] = (
                str(sperre.get("aufgabe") or pfad.stem),
                str(sperre.get("halter") or "?"),
            )
    return konflikte


def _konflikt_meldung(konflikte: dict[str, tuple[str, str]]) -> str:
    teile = [
        f"{datei} (Aufgabe {aufgabe}, Halter s{halter})"
        for datei, (aufgabe, halter) in sorted(konflikte.items())
    ]
    return "Dateikonflikt: " + "; ".join(teile)


# --- Datei-Sperren (A51/P1, P2) --------------------------------------------


def _datei_konflikt_meldung(datei: str, sperre: dict) -> str:
    halter = str(sperre.get("halter") or "?")
    aufgabe = str(sperre.get("aufgabe") or "").strip() or "ohne Aufgabe"
    return f"Dateikonflikt: {datei} ist gesperrt von s{halter} (Aufgabe {aufgabe})."


def _belege_datei(
    datei: str,
    session_id: str,
    aufgabe: str,
    ttl: int,
    probe,
    zeit: datetime,
) -> tuple[dict, bool]:
    """Sperrt eine Datei; Rückgabe ``(Sperre, neu_angelegt)``.

    Eigene Sperren werden idempotent erneuert (kein Konflikt). Eine fremde
    Sperre blockt, solange sie nicht abgelaufen ist oder ihr Halter lebt; eine
    abgelaufene Sperre eines toten Halters wird atomar übernommen (wie bei
    Aufgaben-Sperren in A47).
    """
    pfad_text = _normalisiere_datei(datei)
    if not pfad_text:
        raise EingabeFehler("Dateipfad darf nicht leer sein.")
    ziel = datei_sperr_pfad(pfad_text)
    aufgabe = str(aufgabe or "")

    for _versuch in range(3):
        bestand = _lese_sperre(ziel)
        if bestand is not None:
            halter = str(bestand.get("halter") or "")
            if halter == session_id:
                bestand["erneuert"] = _zeitstempel(zeit)
                bestand["ttl_sekunden"] = ttl
                if aufgabe:
                    bestand["aufgabe"] = aufgabe
                _schreibe_sperre(ziel, bestand)
                return bestand, False
            if not _ttl_abgelaufen(bestand, zeit) or _halter_lebendig(halter, probe):
                raise KonfliktFehler(_datei_konflikt_meldung(pfad_text, bestand))
            alter_halter = _uebernehme_tote_sperre(ziel, probe)
            if alter_halter is None:
                continue
            log_zeile(
                f"Datei-Sperre übernommen: {pfad_text} (toter Halter s{alter_halter})",
                zeit=zeit,
            )

        inhalt = {
            "pfad": pfad_text,
            "halter": session_id,
            "aufgabe": aufgabe,
            "seit": _zeitstempel(zeit),
            "erneuert": _zeitstempel(zeit),
            "ttl_sekunden": ttl,
        }
        if _exklusiv_anlegen(ziel, inhalt):
            return inhalt, True

    bestand = _lese_sperre(ziel) or {"pfad": pfad_text}
    raise KonfliktFehler(_datei_konflikt_meldung(pfad_text, bestand))


def _belege_datei_sperren(
    dateien: list[str],
    session_id: str,
    aufgabe: str,
    ttl: int,
    probe,
    zeit: datetime,
) -> list[str]:
    """Sperrt alle Dateien einer Aufgabe – alles oder nichts (A51/P2).

    Rückgabe sind die in diesem Aufruf **neu** erworbenen Pfade. Scheitert eine
    Datei, werden genau diese wieder freigegeben, bevor der Fehler weitergeht;
    bereits vorher gehaltene Sperren bleiben unberührt.
    """
    neu: list[str] = []
    try:
        for datei in dateien:
            _inhalt, angelegt = _belege_datei(datei, session_id, aufgabe, ttl, probe, zeit)
            if angelegt:
                neu.append(_normalisiere_datei(datei))
    except BaseException:
        _gib_datei_sperren_frei(neu, session_id, zeit, grund="zurückgenommen")
        raise
    return neu


def _gib_datei_sperren_frei(
    dateien: list[str],
    session_id: str,
    zeit: datetime,
    grund: str = "freigegeben",
    loggen: bool = True,
) -> list[str]:
    """Gibt Datei-Sperren des Halters frei und liefert die freigegebenen Pfade.

    Fremde Sperren und bereits entfernte Dateien bleiben unberührt. Geloggt
    wird eine Sammelzeile nur, wenn wirklich etwas freigegeben wurde und
    ``loggen`` gesetzt ist (das Aufgaben-Release merged sie in seine Zeile).
    """
    freigegeben: list[str] = []
    for datei in dateien:
        ziel = datei_sperr_pfad(datei)
        sperre = _lese_sperre(ziel)
        if not sperre or str(sperre.get("halter") or "") != session_id:
            continue
        ziel.unlink(missing_ok=True)
        freigegeben.append(str(sperre.get("pfad") or _normalisiere_datei(datei)))
    if freigegeben and loggen:
        log_zeile(
            f"Datei-Sperren {grund}: {', '.join(sorted(freigegeben))} "
            f"(Halter s{session_id})",
            zeit=zeit,
        )
    return freigegeben


def _datei_sperren_der_aufgabe(aufgabe: str, halter: str) -> list[str]:
    """Pfade der Datei-Sperren, die ``halter`` für ``aufgabe`` hält (A51/P2)."""
    verzeichnis = datei_sperren_verzeichnis()
    if not verzeichnis.is_dir():
        return []
    pfade: list[str] = []
    for pfad in sorted(verzeichnis.glob(f"*{DATEI_SPERR_ENDUNG}")):
        sperre = _lese_sperre(pfad)
        if not sperre:
            continue
        if str(sperre.get("halter") or "") != halter:
            continue
        if str(sperre.get("aufgabe") or "") != aufgabe:
            continue
        pfad_text = str(sperre.get("pfad") or "").strip()
        if pfad_text:
            pfade.append(pfad_text)
    return pfade


def _erneuere_datei_sperren(
    aufgabe: str, halter: str, ttl: int, zeit: datetime
) -> int:
    """Frischt ``erneuert`` (und die Lease) der Datei-Sperren einer Aufgabe auf."""
    erneuert = 0
    for datei in _datei_sperren_der_aufgabe(aufgabe, halter):
        ziel = datei_sperr_pfad(datei)
        sperre = _lese_sperre(ziel)
        if not sperre:
            continue
        sperre["erneuert"] = _zeitstempel(zeit)
        sperre["ttl_sekunden"] = ttl
        _schreibe_sperre(ziel, sperre)
        erneuert += 1
    return erneuert


def belege_datei(
    datei,
    session_id: str | None,
    ttl: int = STANDARD_TTL_SEKUNDEN,
    probe=None,
    zeit: datetime | None = None,
) -> dict:
    """Sperrt eine einzelne Datei für die Arbeitssession (A51/P1).

    Konflikt mit einem lebenden fremden Halter endet mit ``KonfliktFehler``
    (Exit 4) samt Pfad, Halter und Aufgabe; eigene Sperren werden erneuert.
    """
    session_id, _eintrag = _lade_registrierten_eintrag(session_id)
    if ttl <= 0:
        raise EingabeFehler("TTL muss positiv sein.")
    zeit = zeit or jetzt()
    inhalt, angelegt = _belege_datei(datei, session_id, "", ttl, probe, zeit)
    if angelegt:
        log_zeile(
            f"Datei-Sperre erworben: {inhalt['pfad']} (Halter s{session_id})", zeit=zeit
        )
        print(f"Datei {inhalt['pfad']} belegt von s{session_id} (TTL {ttl} s).")
    else:
        print(f"Datei {inhalt['pfad']} erneuert (Halter s{session_id}, TTL {ttl} s).")
    return inhalt


def gib_datei_frei(
    datei, session_id: str | None, zeit: datetime | None = None
) -> dict | None:
    """Gibt eine Datei-Sperre frei; nur der Halter darf das (sonst Exit 5).

    Ohne Sperre ist der Aufruf idempotent erfolgreich.
    """
    session_id, _eintrag = _lade_registrierten_eintrag(session_id)
    zeit = zeit or jetzt()
    pfad_text = _normalisiere_datei(datei)
    if not pfad_text:
        raise EingabeFehler("Dateipfad darf nicht leer sein.")
    ziel = datei_sperr_pfad(pfad_text)
    sperre = _lese_sperre(ziel)
    if sperre is None:
        if not ziel.exists():
            print(f"Keine Datei-Sperre für {pfad_text}.")
            return None
        raise EingabeFehler(
            f"Datei-Sperre {pfad_text} ist unlesbar (der Abgleich räumt sie auf)."
        )
    halter = str(sperre.get("halter") or "")
    if halter != session_id:
        raise FremdeSperreFehler(
            f"Datei-Sperre {pfad_text} gehört s{halter}, nicht s{session_id}."
        )
    ziel.unlink(missing_ok=True)
    log_zeile(f"Datei-Sperre freigegeben: {pfad_text} (Halter s{session_id})", zeit=zeit)
    print(f"Datei-Sperre {pfad_text} freigegeben.")
    return sperre


def liste_datei_sperren() -> list[dict]:
    """Alle vorhandenen Datei-Sperren, nach Pfad sortiert (A51/P1)."""
    verzeichnis = datei_sperren_verzeichnis()
    if not verzeichnis.is_dir():
        return []
    sperren: list[dict] = []
    for pfad in sorted(verzeichnis.glob(f"*{DATEI_SPERR_ENDUNG}")):
        sperre = _lese_sperre(pfad)
        if sperre:
            sperren.append(sperre)
    return sorted(sperren, key=lambda sperre: str(sperre.get("pfad") or ""))


def _registriere_sperre(session_id: str, aufgabe: str) -> None:
    """Trägt ``aufgabe:<name>`` idempotent in die Registry-Sperrliste ein."""
    eintrag = lade_registry(session_id)
    name = f"aufgabe:{aufgabe}"
    sperren = [sperre for sperre in eintrag.get("sperren") or [] if sperre != name]
    eintrag["sperren"] = [*sperren, name]
    schreibe_registry(eintrag)


def _entferne_sperre(session_id: str, aufgabe: str) -> None:
    """Entfernt ``aufgabe:<name>`` aus der Registry-Sperrliste, falls vorhanden."""
    eintrag = lade_registry(session_id)
    if not eintrag or eintrag.get("id") != session_id:
        return
    name = f"aufgabe:{aufgabe}"
    eintrag["sperren"] = [
        sperre for sperre in eintrag.get("sperren") or [] if sperre != name
    ]
    schreibe_registry(eintrag)


def _frische_heartbeat(session_id: str, zeit: datetime) -> None:
    """Aktualisiert den eigenen Heartbeat (A46-W: Claim/Release halten ihn frisch)."""
    eintrag = lade_registry(session_id)
    if not eintrag or eintrag.get("id") != session_id:
        return
    stempel = _zeitstempel(zeit)
    if eintrag.get("heartbeat") == stempel:
        return
    eintrag["heartbeat"] = stempel
    schreibe_registry(eintrag)


def _erneuere_eigene_sperren(session_id: str, zeit: datetime) -> int:
    """Frischt ``erneuert`` aller Sperren der Session auf (Heartbeat, A47).

    A51/P2: Datei-Sperren der Session werden mitgeführt, damit eine lebende
    Session ihre Leases auch ohne eigenen Claim frisch hält.
    """
    verzeichnis = aufgaben_sperren_verzeichnis()
    erneuert = 0
    for pfad in sorted(verzeichnis.glob(f"*{SPERR_ENDUNG}")):
        sperre = _lese_sperre(pfad)
        if not sperre or str(sperre.get("halter") or "") != session_id:
            continue
        sperre["erneuert"] = _zeitstempel(zeit)
        _schreibe_sperre(pfad, sperre)
        erneuert += 1
    datei_verzeichnis = datei_sperren_verzeichnis()
    if datei_verzeichnis.is_dir():
        for pfad in sorted(datei_verzeichnis.glob(f"*{DATEI_SPERR_ENDUNG}")):
            sperre = _lese_sperre(pfad)
            if not sperre or str(sperre.get("halter") or "") != session_id:
                continue
            sperre["erneuert"] = _zeitstempel(zeit)
            _schreibe_sperre(pfad, sperre)
            erneuert += 1
    return erneuert


def belege_aufgabe(
    aufgabe: str,
    session_id: str | None,
    unter=(),
    erneuern: bool = False,
    ttl: int = STANDARD_TTL_SEKUNDEN,
    probe=None,
    zeit: datetime | None = None,
) -> dict:
    """Sperrt eine Aufgabe für die Arbeitssession (Halter) bzw. erneuert sie.

    Unter-Agenten werden nur in ``unter_agenten`` eingetragen, nie Halter.
    Eine abgelaufene TTL gibt die Sperre nicht automatisch frei: erst die
    Lebendigkeitsprüfung des Halters (A46) entscheidet; ein toter Halter wird
    mit Log übernommen, ein lebender verweigert.
    """
    session_id, eintrag = _lade_registrierten_eintrag(session_id)
    if ttl <= 0:
        raise EingabeFehler("TTL muss positiv sein.")
    zeit = zeit or jetzt()
    aufgabe = _pruefe_aufgabe(aufgabe)
    # A46-P5: Erst die Session-ID (oben), dann der Abgleich, erst danach die
    # Sperrprüfung – so wird nie eine Sperre geprüft, die gleich freigegeben wird.
    _raeume_vorher_auf(session_id, zeit)
    # A46-W: Der Claim belegt, dass die Session lebt – Heartbeat mitziehen.
    _frische_heartbeat(session_id, zeit)
    dateien = _lies_betroffene_dateien(_finde_aufgaben_datei(aufgabe))
    lock = sperr_pfad(aufgabe)
    rolle = str(eintrag.get("rolle") or STANDARD_ROLLE)
    unter_rollen = [str(name) for name in unter if str(name).strip()]
    uebernommen: str | None = None

    for _versuch in range(3):
        bestand = _lese_sperre(lock)
        if bestand is not None:
            halter = str(bestand.get("halter") or "")
            if halter == session_id:
                geaendert = False
                if erneuern:
                    bestand["erneuert"] = _zeitstempel(zeit)
                    # A51/P2: Die Lease der Aufgabe erneuert auch ihre Datei-Sperren.
                    _erneuere_datei_sperren(aufgabe, session_id, ttl, zeit)
                    geaendert = True
                vorhandene = [str(e) for e in bestand.get("unter_agenten") or []]
                neue = [e for e in unter_rollen if e not in vorhandene]
                if neue:
                    bestand["unter_agenten"] = [*vorhandene, *neue]
                    geaendert = True
                if geaendert:
                    _schreibe_sperre(lock, bestand)
                    print(f"Sperre {aufgabe} erneuert (Halter s{session_id}).")
                    return bestand
                raise BelegtFehler(_belegt_meldung(bestand, zeit))
            if not _ttl_abgelaufen(bestand, zeit) or _halter_lebendig(halter, probe):
                raise BelegtFehler(_belegt_meldung(bestand, zeit))
            # Abgelaufen und Halter tot: Übernahme ist atomar (Umbenennen),
            # nie stilles Brechen einer womöglich frisch erneuerten Sperre.
            alter_halter = _uebernehme_tote_sperre(lock, probe)
            if alter_halter is None:
                continue
            _entferne_sperre(alter_halter, aufgabe)
            uebernommen = alter_halter

        konflikte = _datei_konflikte(dateien, aufgabe)
        if konflikte:
            raise KonfliktFehler(_konflikt_meldung(konflikte))

        inhalt = {
            "aufgabe": aufgabe,
            "halter": session_id,
            "rolle": rolle,
            "unter_agenten": unter_rollen,
            "seit": _zeitstempel(zeit),
            "erneuert": _zeitstempel(zeit),
            "ttl_sekunden": ttl,
            "dateien": dateien,
        }
        if _exklusiv_anlegen(lock, inhalt):
            _registriere_sperre(session_id, aufgabe)
            # A51/P2: Erst die Aufgaben-Sperre (sie trägt die Dateiliste und
            # blockt Parallel-Claims über ``_datei_konflikte``), dann die
            # Datei-Sperren – alles oder nichts. Ein Dateikonflikt nimmt die
            # eben erworbene Aufgaben-Sperre wieder zurück, damit keine halbe
            # Kopplung und keine verwaiste Aufgaben-Sperre zurückbleibt.
            try:
                _belege_datei_sperren(dateien, session_id, aufgabe, ttl, probe, zeit)
            except BaseException:
                lock.unlink(missing_ok=True)
                _entferne_sperre(session_id, aufgabe)
                raise
            if uebernommen is not None:
                log_zeile(
                    f"Sperre übernommen: {aufgabe} (toter Halter s{uebernommen})",
                    zeit=zeit,
                )
            log_zeile(f"Sperre erworben: {aufgabe} (Halter s{session_id})", zeit=zeit)
            print(
                f"Sperre {aufgabe} belegt von s{session_id} "
                f"(TTL {ttl} s, {len(dateien)} Datei(en))."
            )
            return inhalt

    bestand = _lese_sperre(lock) or {"aufgabe": aufgabe}
    raise BelegtFehler(_belegt_meldung(bestand, zeit))


def gib_aufgabe_frei(
    aufgabe: str,
    session_id: str | None,
    ergebnis: str | None = None,
    zeit: datetime | None = None,
) -> dict | None:
    """Gibt eine Sperre frei; nur die Halter-Session darf das (sonst Exit 5)."""
    session_id, _eintrag = _lade_registrierten_eintrag(session_id)
    zeit = zeit or jetzt()
    aufgabe = _pruefe_aufgabe(aufgabe)
    # A46-W: Auch das Release belegt eine lebende Session – Heartbeat mitziehen.
    _frische_heartbeat(session_id, zeit)
    lock = sperr_pfad(aufgabe)
    sperre = _lese_sperre(lock)
    if sperre is None:
        if not lock.exists():
            print(f"Keine Sperre für Aufgabe {aufgabe}.")
            return None
        # Unlesbare Sperrdatei: nur entfernen, wenn die eigene Registry sie führt.
        if f"aufgabe:{aufgabe}" not in (lade_registry(session_id).get("sperren") or []):
            raise EingabeFehler(
                f"Sperrdatei {aufgabe} ist unlesbar und nicht s{session_id} zugeordnet."
            )
        lock.unlink(missing_ok=True)
        _entferne_sperre(session_id, aufgabe)
        # A51/P2: Datei-Sperren der Aufgabe gehen mit frei (eine Log-Zeile).
        dateien = _datei_sperren_der_aufgabe(aufgabe, session_id)
        freigegeben = _gib_datei_sperren_frei(dateien, session_id, zeit, loggen=False)
        vermerk = (
            f", Datei-Sperren: {', '.join(sorted(freigegeben))}" if freigegeben else ""
        )
        log_zeile(
            f"Sperre freigegeben: {aufgabe} (Halter s{session_id}, "
            f"unlesbare Sperrdatei{vermerk})",
            zeit=zeit,
        )
        print(f"Sperre {aufgabe} freigegeben (unlesbare Sperrdatei).")
        return None
    halter = str(sperre.get("halter") or "")
    if halter != session_id:
        raise FremdeSperreFehler(
            f"Sperre {aufgabe} gehört s{halter}, nicht s{session_id}."
        )

    seit = _parse_zeit(sperre.get("seit"))
    dauer = _formatiere_dauer(zeit - seit) if seit else "unbekannt"
    unter = ", ".join(str(e) for e in sperre.get("unter_agenten") or []) or "keine"
    ergebnis = (ergebnis or STANDARD_ERGEBNIS).strip() or STANDARD_ERGEBNIS

    # A51/P2: Datei-Sperren der Aufgabe gehen mit frei; der Vermerk steht in
    # derselben Log-Zeile wie die Aufgaben-Freigabe (eine Zeile je Release).
    dateien = _datei_sperren_der_aufgabe(aufgabe, session_id)
    freigegeben = _gib_datei_sperren_frei(dateien, session_id, zeit, loggen=False)
    vermerk = f", Datei-Sperren: {', '.join(sorted(freigegeben))}" if freigegeben else ""
    lock.unlink(missing_ok=True)
    _entferne_sperre(session_id, aufgabe)
    log_zeile(
        f"Sperre freigegeben: {aufgabe} (Halter s{session_id}, Dauer {dauer}, "
        f"Ergebnis {ergebnis}, Unter-Agenten: {unter}{vermerk})",
        zeit=zeit,
    )
    print(f"Sperre {aufgabe} freigegeben (Dauer {dauer}, Ergebnis {ergebnis}).")
    return sperre


def _aktualisiere_arbeitsstand(session_id: str, **felder) -> None:
    """Setzt Arbeitsstand-Felder (A54/P2) im Registry-Eintrag der Session.

    Tolerant: Eine nicht registrierte Session wird nicht angelegt – der
    Aufrufer hat sie zuvor über die Sperr-Logik geprüft.
    """
    eintrag = lade_registry(session_id)
    if not eintrag or eintrag.get("id") != session_id:
        return
    eintrag = dict(eintrag)
    eintrag.update(felder)
    schreibe_registry(eintrag)


def cmd_claim(args) -> int:
    session_id = ermittle_session_id(args.session)
    belege_aufgabe(
        args.aufgabe,
        session_id,
        unter=args.unter or (),
        erneuern=args.erneuern,
        ttl=args.ttl,
    )
    # A54/P2: Aufgabe und Arbeitsstatus sichtbar machen (Master/App).
    _aktualisiere_arbeitsstand(
        session_id,
        aufgabe=_pruefe_aufgabe(args.aufgabe),
        arbeitsstatus="arbeitet",
    )
    return EXIT_OK


def cmd_release(args) -> int:
    session_id = ermittle_session_id(args.session)
    gib_aufgabe_frei(
        args.aufgabe,
        session_id,
        ergebnis=args.ergebnis,
    )
    # A54/P2: Nach getaner Arbeit ist die Session „fertig“ ohne Aufgabe.
    _aktualisiere_arbeitsstand(
        session_id, aufgabe="", taetigkeit="", arbeitsstatus="fertig"
    )
    return EXIT_OK


def cmd_datei(args) -> int:
    """Datei-Sperren (A51/P1): ``claim``, ``release`` und ``liste``."""
    if args.datei_befehl == "liste":
        for sperre in liste_datei_sperren():
            aufgabe = str(sperre.get("aufgabe") or "").strip() or "—"
            print(
                f"{sperre.get('pfad', '?')} — s{sperre.get('halter', '?')} "
                f"(Aufgabe {aufgabe}, TTL {sperre.get('ttl_sekunden', '?')} s)"
            )
        return EXIT_OK
    session_id = ermittle_session_id(args.session)
    if args.datei_befehl == "claim":
        belege_datei(args.pfad, session_id, ttl=args.ttl)
    else:
        gib_datei_frei(args.pfad, session_id)
    return EXIT_OK


def cmd_arbeitsstatus(args) -> int:
    """Setzt Arbeitsstatus und Tätigkeit einer registrierten Session (A54/P2)."""
    session_id, _eintrag = _lade_registrierten_eintrag(ermittle_session_id(args.session))
    status = str(args.status or "").strip()
    if status not in ARBEITSSTATUS_WERTE:
        raise EingabeFehler(
            f"Arbeitsstatus ist unzulässig: {status!r} "
            f"(erlaubt: {', '.join(ARBEITSSTATUS_WERTE)})."
        )
    felder = {"arbeitsstatus": status}
    if args.taetigkeit is not None:
        felder["taetigkeit"] = args.taetigkeit
    _aktualisiere_arbeitsstand(session_id, **felder)
    print(f"Session s{session_id}: Arbeitsstatus {status}.")
    return EXIT_OK


# --- Master-Worker-Protokoll (A54) -----------------------------------------


def cmd_push(args) -> int:
    """Stößt eine Worker-Session an (P3)."""
    import session_master_worker as mw

    return mw.push_anstossen(args.session_id, args.text, warten=args.warten)


def cmd_wache(args) -> int:
    """Meldet Auffälligkeiten aller Sessions (P4); Exit 6 bei Befunden."""
    import session_master_worker as mw

    befunde = mw.pruefe(frist_sekunden=args.frist, ttl_sekunden=args.ttl)
    if not befunde:
        print("Keine Auffälligkeiten.")
        return EXIT_OK
    for zeile in mw.formatiere(befunde):
        print(zeile)
    return EXIT_AUFFAELLIG


def cmd_eskaliere(args) -> int:
    """Führt eine Eskalationsstufe aus (P5)."""
    import session_master_worker as mw

    return mw.eskaliere(args.session_id, args.stufe, args.text)


def cmd_automation(args) -> int:
    """Richtet die Kanalprüfung ein, pausiert sie oder legt die Master-Wache an (P6)."""
    import session_master_worker as mw

    if args.automation_befehl == "wache":
        print(mw.automation_wache(_master_session()))
        return EXIT_OK
    session_id, _eintrag = _lade_registrierten_eintrag(
        ermittle_session_id(args.session)
    )
    if args.automation_befehl == "einrichten":
        print(mw.automation_einrichten(session_id, name=args.name))
    else:
        print(mw.automation_entfernen(session_id, name=args.name))
    return EXIT_OK


# --- Postfach und Übergabe (A48) -------------------------------------------


def postfach_verzeichnis(session_id: str, art: str = POSTFACH_INBOX) -> Path:
    """Ablage einer Session: ``wissen/sessions/<id>/<art>`` (inbox/gelesen)."""
    return sessions_verzeichnis() / session_id / art


def _pruefe_nachricht_datei(name: str) -> str:
    """Nur ein reiner JSON-Dateiname ist zulässig (kein Pfadausbruch)."""
    text = str(name or "")
    if (
        not text
        or text in (".", "..")
        or any(zeichen in text for zeichen in ("/", "\\", "\x00"))
        or not text.endswith(NACHRICHT_ENDUNG)
    ):
        raise EingabeFehler(f"Nachrichtendatei ist unzulässig: {name!r}")
    return text


def sende_nachricht(
    an: str,
    von: str,
    text: str,
    betreff: str = "",
    zeit: datetime | None = None,
    art: str = STANDARD_NACHRICHT_ART,
    bezug: str = "",
    faellig: str = "",
    prioritaet: str = "",
    zusatz: dict | None = None,
) -> Path:
    """Legt eine Nachricht atomar und eindeutig im Postfach von ``an`` ab.

    Der Empfänger muss registriert sein (:class:`EingabeFehler` sonst). Die
    Datei entsteht per ``O_EXCL``; existiert der Name schon (gleiche
    Mikrosekunde, gleicher Absender), wird ein Zähler angehängt. Eine
    bestehende Nachricht wird nie überschrieben.

    A54/P1: Jede neue Nachricht trägt ``id`` (Dateistamm), ``art``, ``bezug``,
    ``faellig`` und ``prioritaet``. Alte Nachrichten ohne diese Felder bleiben
    unverändert lesbar; eine Migration gibt es nicht.

    A57/P2: ``zusatz`` ergänzt strukturierte Felder (z. B. ``aufgabe``,
    ``fragen``, ``offen``, ``link`` bei ``art: frage``); die Protokollfelder
    selbst werden nie überschrieben.
    """
    _pruefe_session_id(an)
    _pruefe_session_id(von)
    _lade_registrierten_eintrag(an)
    if not str(text or "").strip():
        raise EingabeFehler("Nachrichtentext fehlt.")

    art = str(art or STANDARD_NACHRICHT_ART).strip() or STANDARD_NACHRICHT_ART
    if art not in NACHRICHT_ARTEN:
        raise EingabeFehler(
            f"Nachrichtenart ist unzulässig: {art!r} "
            f"(erlaubt: {', '.join(NACHRICHT_ARTEN)})."
        )
    faellig_text = str(faellig or "").strip()
    if faellig_text:
        zeitpunkt = _parse_zeit(faellig_text)
        if zeitpunkt is None:
            raise EingabeFehler(f"Fälligkeit ist kein gültiger Zeitstempel: {faellig!r}")
        faellig_text = _zeitstempel(zeitpunkt)

    zeit = zeit or jetzt()
    ziel = postfach_verzeichnis(an, POSTFACH_INBOX)
    ziel.mkdir(parents=True, exist_ok=True)
    basis = f"{_dateistempel(zeit)}-{von}"

    nummer = 0
    while True:
        if nummer == 0:
            name = f"{basis}{NACHRICHT_ENDUNG}"
        else:
            name = f"{basis}-{nummer}{NACHRICHT_ENDUNG}"
        pfad = ziel / name
        try:
            fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            nummer += 1
            continue
        nachricht = {
            "id": pfad.stem,
            "art": art,
            "bezug": str(bezug or "").strip(),
            "faellig": faellig_text,
            "prioritaet": str(prioritaet or "").strip(),
            "von": von,
            "an": an,
            "zeit": _zeitstempel(zeit),
            "text": text,
            "betreff": betreff or "",
        }
        for schluessel, wert in (zusatz or {}).items():
            if schluessel not in nachricht:
                nachricht[schluessel] = wert
        inhalt = json.dumps(nachricht, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as datei:
                datei.write(inhalt)
                datei.flush()
                os.fsync(datei.fileno())
        except BaseException:
            pfad.unlink(missing_ok=True)
            raise
        return pfad


def _lese_nachricht(pfad: Path) -> dict | None:
    """Tolerant eine Nachricht lesen; fehlt/kaputt → ``None``."""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return daten if isinstance(daten, dict) else None


def lade_nachrichten(session_id: str) -> list[tuple[Path, dict | None]]:
    """Ungelesene Nachrichten chronologisch; unlesbare Dateien mit ``None``.

    Sortiert nach dem Feld ``zeit`` (Fallback Dateiname), damit die Reihenfolge
    nicht von der Verzeichnis-Reihenfolge abhängt.
    """
    _pruefe_session_id(session_id)
    verzeichnis = postfach_verzeichnis(session_id, POSTFACH_INBOX)
    if not verzeichnis.is_dir():
        return []

    nachrichten = [
        (pfad, _lese_nachricht(pfad))
        for pfad in verzeichnis.glob(f"*{NACHRICHT_ENDUNG}")
        if pfad.is_file()
    ]
    nachrichten.sort(
        key=lambda eintrag: (
            1 if eintrag[1] is None else 0,
            str((eintrag[1] or {}).get("zeit") or ""),
            eintrag[0].name,
        )
    )
    return nachrichten


def _freier_dateiname(verzeichnis: Path, name: str) -> Path:
    """Erster freier Name; bei Kollision Zähler vor der Endung (nie überschreiben)."""
    basis = name[: -len(NACHRICHT_ENDUNG)]
    ziel = verzeichnis / name
    nummer = 1
    while ziel.exists():
        ziel = verzeichnis / f"{basis}-{nummer}{NACHRICHT_ENDUNG}"
        nummer += 1
    return ziel


def quittiere_nachricht(session_id: str, dateiname: str) -> Path | None:
    """Verschiebt eine Nachricht nach ``gelesen/``; idempotent.

    Existiert in ``gelesen/`` schon eine Datei gleichen Namens, wird ein
    eindeutiger Zählername vergeben – keine Nachricht wird überschrieben oder
    gelöscht. Liefert das Ziel oder ``None``, wenn die Nachricht bereits
    quittiert war (auch bei parallelen Aufrufen). Ein unbekannter Dateiname ist
    ein Eingabefehler (Exit 2).
    """
    _pruefe_session_id(session_id)
    name = _pruefe_nachricht_datei(dateiname)
    gelesen = postfach_verzeichnis(session_id, POSTFACH_GELESEN)
    quelle = postfach_verzeichnis(session_id, POSTFACH_INBOX) / name

    if not quelle.is_file():
        if (gelesen / name).is_file():
            return None
        raise EingabeFehler(f"Nachricht nicht gefunden: {name}")

    gelesen.mkdir(parents=True, exist_ok=True)
    ziel = _freier_dateiname(gelesen, name)
    try:
        os.replace(quelle, ziel)
    except FileNotFoundError:
        # Parallel quittiert: die Quelle ist inzwischen weg → harmlos.
        return None
    return ziel


def finde_aufgabe(aufgabe: str) -> Path:
    """Aufgaben-Datei zu Pfad oder Kennung (``A48``/``a48``/``a34.001``).

    Ein Pfad ist nur zulässig, wenn er eine ``.md``-Datei unter
    ``wissen/aufgaben/`` ist; alles andere endet mit Exit 2.
    """
    text = str(aufgabe or "").strip()
    if not text:
        raise EingabeFehler("Aufgabe fehlt.")

    pfad = Path(text)
    if pfad.is_file():
        echt = Path(os.path.realpath(pfad))
        if echt.suffix.lower() != ".md":
            raise EingabeFehler(f"Aufgabe muss eine .md-Datei sein: {text}")
        wurzel = Path(os.path.realpath(aufgaben_verzeichnis()))
        if not echt.is_relative_to(wurzel):
            raise EingabeFehler(f"Aufgabe liegt außerhalb von wissen/aufgaben/: {text}")
        return pfad

    kennung = text.lower()
    if kennung.startswith("a"):
        kennung = kennung[1:]
    if not re.fullmatch(r"[0-9]+(\.[0-9]{3})?", kennung):
        raise EingabeFehler(f"Aufgabe nicht gefunden: {text}")

    wurzel = aufgaben_verzeichnis()
    treffer = sorted(wurzel.glob(f"a{kennung}-*.md")) or sorted(wurzel.glob(f"a{kennung}.md"))
    if not treffer:
        raise EingabeFehler(f"Aufgabe nicht gefunden: {text}")
    if len(treffer) > 1:
        raise EingabeFehler(f"Aufgabe ist mehrdeutig: {text}")
    return treffer[0]


def _uebergabe_felder(stand, naechster_schritt, offene_fragen, belege) -> dict:
    """Pflichtfelder prüfen; fehlt eines, bleibt die Datei unverändert (Exit 2)."""
    felder = {
        "Stand": str(stand or "").strip(),
        "Nächster Schritt": str(naechster_schritt or "").strip(),
        "Offene Fragen": str(offene_fragen or "").strip(),
        "Belege": str(belege or "").strip(),
    }
    fehlend = [name for name, wert in felder.items() if not wert]
    if fehlend:
        raise EingabeFehler(
            "Übergabe unvollständig; Pflichtfelder fehlen: " + ", ".join(fehlend)
        )
    return felder


def _uebergabe_abschnitt(felder: dict) -> str:
    """Markdown-Abschnitt ``# Übergabe`` mit den vier Pflichtfeldern."""
    teile = [UEBERGABE_UEBERSCHRIFT, ""]
    for name in UEBERGABE_FELDER:
        teile.extend([f"## {name}", felder[name], ""])
    return "\n".join(teile).rstrip("\n") + "\n"


_UEBERGABE_KOPF = re.compile(r"^# Übergabe\s*$", re.MULTILINE)
_TOP_UEBERSCHRIFT = re.compile(r"^# ", re.MULTILINE)


def aktualisiere_uebergabe(text: str, abschnitt: str) -> str:
    """Ersetzt den ``# Übergabe``-Abschnitt oder hängt ihn an (nie doppelt)."""
    treffer = _UEBERGABE_KOPF.search(text)
    if treffer is None:
        basis = text if not text or text.endswith("\n") else text + "\n"
        return basis + ("\n" if basis else "") + abschnitt

    naechste = _TOP_UEBERSCHRIFT.search(text, treffer.end())
    ende = naechste.start() if naechste else len(text)
    rueckstand = text[ende:]
    return text[: treffer.start()] + abschnitt + ("\n" if rueckstand else "") + rueckstand


def schreibe_uebergabe(pfad: Path, felder: dict) -> Path:
    """Aktualisiert den Übergabe-Abschnitt einer Aufgaben-Datei atomar."""
    text = pfad.read_text(encoding="utf-8")
    _schreibe_atomar(pfad, aktualisiere_uebergabe(text, _uebergabe_abschnitt(felder)))
    return pfad


def raeume_postfach_auf(session_id: str, zeit: datetime | None = None) -> Path | None:
    """Archiviert das Postfach einer entfernten Session (keine Waisen).

    Vorbereiteter Hook für das Aufräumen: A46/A50 hängen ihn ein, wenn eine
    Session entfernt wird (nach dem Löschen der Registry-Datei).
    ``wissen/sessions/<id>/`` wandert dann nach
    ``wissen/sessions/archiv/<id>-<zeitstempel>/``. Fehlt das Postfach, ist der
    Aufruf ein No-op (idempotent).
    """
    _pruefe_session_id(session_id)
    postfach = sessions_verzeichnis() / session_id
    if not postfach.is_dir():
        return None

    zeit = zeit or jetzt()
    archiv = sessions_verzeichnis() / POSTFACH_ARCHIV
    archiv.mkdir(parents=True, exist_ok=True)
    stempel = _dateistempel(zeit)
    ziel = archiv / f"{session_id}-{stempel}"
    nummer = 1
    while ziel.exists():
        ziel = archiv / f"{session_id}-{stempel}-{nummer}"
        nummer += 1

    os.replace(postfach, ziel)
    log_zeile(f"Postfach archiviert: {session_id} -> {ziel.name}", zeit=zeit)
    return ziel


def cmd_nachricht_senden(args) -> int:
    von = _pruefe_session_id(ermittle_session_id(args.session))
    an = _pruefe_session_id(args.an)
    pfad = sende_nachricht(
        an=an,
        von=von,
        text=args.text,
        betreff=args.betreff or "",
        art=getattr(args, "art", STANDARD_NACHRICHT_ART),
        bezug=getattr(args, "bezug", ""),
        faellig=getattr(args, "faellig", ""),
        prioritaet=getattr(args, "prioritaet", ""),
    )
    # A54/P2: Eine Antwort aktualisiert ``letzte_antwort`` der Absender-Session.
    if getattr(args, "art", STANDARD_NACHRICHT_ART) == "antwort":
        _aktualisiere_arbeitsstand(von, letzte_antwort=_zeitstempel(jetzt()))
    print(f"Nachricht an s{an} zugestellt: {pfad.name}")
    return EXIT_OK


def _master_session() -> str:
    """ID der Master-Session (Rolle PM, Name „Master“, nicht beendet)."""
    verzeichnis = sessions_verzeichnis()
    dateien = sorted(verzeichnis.glob(f"s*{REGISTRY_ENDUNG}")) if verzeichnis.is_dir() else []
    for pfad in dateien:
        eintrag, _fehler = _lese_registry_datei(pfad)
        if not eintrag or str(eintrag.get("status") or "") == STATUS_BEENDET:
            continue
        if str(eintrag.get("rolle") or "") != "PM":
            continue
        if str(eintrag.get("name") or "").strip().lower() != "master":
            continue
        return str(eintrag.get("id") or pfad.stem.removeprefix("s"))
    raise EingabeFehler(
        "Master-Session (PM, Name „Master“) nicht gefunden – bitte --an angeben."
    )


def _kurzfassung(offen: list[dict]) -> str:
    """Kurzfassung der offenen Fragen: Anzahl und Fragennummern."""
    anzahl = len(offen)
    wort = "offene Frage" if anzahl == 1 else "offene Fragen"
    nummern = ", ".join(f"Q{frage['nummer']}" for frage in offen)
    return f"{anzahl} {wort} ({nummern})"


def _merke_fragen_stand(session_id: str, aufgabe: str, anzahl: int) -> None:
    """Schreibt Aufgabe und Anzahl offener Fragen in die Registry."""
    _, eintrag = _lade_registrierten_eintrag(session_id)
    eintrag = dict(eintrag)
    eintrag["aufgabe"] = aufgabe
    eintrag["offene_fragen"] = anzahl
    schreibe_registry(eintrag)


def cmd_frage_melden(args) -> int:
    """Meldet offene Fragen einer Aufgabe an den Master und pflegt den Status.

    A57/P2: liest den Fragen-Abschnitt der Aufgabe, aktualisiert in der
    Registry ``aufgabe`` und ``offene_fragen`` und sendet bei offenen Fragen
    eine Nachricht ``art: frage`` mit Aufgabe, Nummern, Anzahl und Detail-Link.
    Die Registry wird erst nach erfolgreichem Versand fortgeschrieben.
    """
    import fragen as fragen_modul

    session_id = _pruefe_session_id(ermittle_session_id(args.session))
    aufgabe = _pruefe_aufgabe(args.aufgabe)
    pfad = _finde_aufgaben_datei(aufgabe)
    try:
        inhalt = pfad.read_text(encoding="utf-8")
    except UnicodeDecodeError as fehler:
        raise EingabeFehler(
            f"Aufgaben-Datei {aufgabe} ist nicht als UTF-8 lesbar ({pfad})."
        ) from fehler
    fragen_liste = fragen_modul.parse_fragen(inhalt)
    offen = fragen_modul.offene_fragen(fragen_liste)

    if not offen:
        _merke_fragen_stand(session_id, aufgabe, 0)
        print(f"Keine offenen Fragen in {aufgabe} – nichts gemeldet.")
        return EXIT_OK

    an = _pruefe_session_id(args.an or _master_session())
    link = detail_link(f"aufgaben/{aufgabe}.md")
    kurz = args.text or _kurzfassung(offen)
    nummern = [frage["nummer"] for frage in offen]
    nachricht = (
        f"{aufgabe}: {kurz} | Datei: {link}\n"
        "Bitte in der Aufgabe unter „Fragen an die Projektleitung“ antworten."
    )
    sende_nachricht(
        an=an,
        von=session_id,
        text=nachricht,
        betreff=f"Fragen offen: {aufgabe}",
        art="frage",
        zusatz={
            "aufgabe": aufgabe,
            "fragen": nummern,
            "offen": len(offen),
            "link": link,
        },
    )
    _merke_fragen_stand(session_id, aufgabe, len(offen))
    print(f"Fragen gemeldet an s{an}: {aufgabe} ({kurz}) | Datei: {link}")
    return EXIT_OK


def cmd_postfach_lesen(args) -> int:
    session_id = _pruefe_session_id(ermittle_session_id(args.session))
    nachrichten = lade_nachrichten(session_id)
    if not nachrichten:
        print("Keine ungelesenen Nachrichten.")
        return EXIT_OK

    for pfad, daten in nachrichten:
        if daten is None:
            print(f"Warnung: {pfad.name} ist unlesbar.")
            continue
        betreff = daten.get("betreff") or "(ohne Betreff)"
        print(
            f"{pfad.name} · {daten.get('zeit', '?')} · von {daten.get('von', '?')} · {betreff}"
        )
        protokoll = []
        for feld, label in (
            ("art", "art"),
            ("bezug", "bezug"),
            ("faellig", "fällig"),
            ("prioritaet", "Priorität"),
        ):
            wert = str(daten.get(feld) or "").strip()
            if wert:
                protokoll.append(f"{label} {wert}")
        if protokoll:
            print("  " + " · ".join(protokoll))
        for zeile in str(daten.get("text") or "").splitlines():
            print(f"  {zeile}")
    return EXIT_OK


def cmd_postfach_quittieren(args) -> int:
    session_id = _pruefe_session_id(ermittle_session_id(args.session))
    ziel = quittiere_nachricht(session_id, args.datei)
    if ziel is None:
        print(f"Nachricht {args.datei} ist bereits quittiert.")
    else:
        print(f"Nachricht {args.datei} quittiert.")
    return EXIT_OK


def cmd_uebergabe_schreiben(args) -> int:
    felder = _uebergabe_felder(
        args.stand, args.naechster_schritt, args.offene_fragen, args.belege
    )
    pfad = finde_aufgabe(args.aufgabe)
    schreibe_uebergabe(pfad, felder)
    print(f"Übergabe in {normalisiere_pfad(pfad)} aktualisiert.")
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
    p_start.add_argument("--name", help="Anzeigename (optional; leerer Name ist unzulässig)")
    p_start.add_argument("--verzeichnis", help="Arbeitsverzeichnis (Default: CWD)")
    p_start.add_argument(
        "--dry-run",
        action="store_true",
        help="Nur zeigen, was passieren würde (kein Abgleich, keine Registrierung)",
    )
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

    p_name = befehle.add_parser("name", help="Anzeigenamen einer Session setzen")
    p_name.add_argument("session_id", help="Session-ID")
    p_name.add_argument("name", help="Neuer Anzeigename (nicht leer)")
    p_name.set_defaults(func=cmd_name)

    p_unter = befehle.add_parser(
        "unter", help="Unter-Agenten in die Eltern-Registry eintragen"
    )
    p_unter.add_argument("eltern", help="Session-ID der Eltern-Session")
    p_unter.add_argument(
        "--session", help="Session-ID des Unter-Agenten (Default: OPENCODE_SESSION_ID)"
    )
    p_unter.add_argument(
        "--rolle", default=STANDARD_UNTER_ROLLE, help="Rolle (Default: unter)"
    )
    p_unter.set_defaults(func=cmd_unter)

    p_claim = befehle.add_parser("claim", help="Aufgabe für diese Session sperren")
    p_claim.add_argument(
        "aufgabe", help="Aufgaben-Kennung (Dateiname ohne .md unter wissen/aufgaben/)"
    )
    p_claim.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_claim.add_argument(
        "--unter",
        action="append",
        default=[],
        metavar="ROLLE",
        help="Unter-Agent-Rolle eintragen (mehrfach möglich)",
    )
    p_claim.add_argument(
        "--erneuern", action="store_true", help="Lease erneuern (nur erneuert)"
    )
    p_claim.add_argument(
        "--ttl",
        type=int,
        default=STANDARD_TTL_SEKUNDEN,
        help=f"Lease in Sekunden (Default: {STANDARD_TTL_SEKUNDEN})",
    )
    p_claim.set_defaults(func=cmd_claim)

    p_release = befehle.add_parser("release", help="Aufgaben-Sperre freigeben")
    p_release.add_argument("aufgabe", help="Aufgaben-Kennung wie bei claim")
    p_release.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_release.add_argument(
        "--ergebnis",
        default=STANDARD_ERGEBNIS,
        help=f"Ergebnis für das Session-Log (Default: {STANDARD_ERGEBNIS})",
    )
    p_release.set_defaults(func=cmd_release)

    p_datei = befehle.add_parser("datei", help="Datei-Sperren (A51)")
    datei_befehle = p_datei.add_subparsers(dest="datei_befehl", required=True)
    p_datei_claim = datei_befehle.add_parser("claim", help="Datei für diese Session sperren")
    p_datei_claim.add_argument(
        "pfad", help="Dateipfad relativ zum Projekt-Root (wird normalisiert)"
    )
    p_datei_claim.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_datei_claim.add_argument(
        "--ttl",
        type=int,
        default=STANDARD_TTL_SEKUNDEN,
        help=f"Lease in Sekunden (Default: {STANDARD_TTL_SEKUNDEN})",
    )
    p_datei_claim.set_defaults(func=cmd_datei)
    p_datei_release = datei_befehle.add_parser("release", help="Datei-Sperre freigeben")
    p_datei_release.add_argument("pfad", help="Dateipfad wie bei claim")
    p_datei_release.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_datei_release.set_defaults(func=cmd_datei)
    p_datei_liste = datei_befehle.add_parser("liste", help="Datei-Sperren anzeigen")
    p_datei_liste.set_defaults(func=cmd_datei)

    p_nachricht = befehle.add_parser("nachricht", help="Nachrichten zwischen Sessions")
    nachricht_befehle = p_nachricht.add_subparsers(dest="nachricht_befehl", required=True)
    p_senden = nachricht_befehle.add_parser("senden", help="Nachricht an eine Session senden")
    p_senden.add_argument("--an", required=True, help="Empfänger-Session-ID")
    p_senden.add_argument("--text", required=True, help="Nachrichtentext")
    p_senden.add_argument("--betreff", default="", help="Betreff (optional)")
    p_senden.add_argument(
        "--art",
        default=STANDARD_NACHRICHT_ART,
        help=f"Nachrichtenart {NACHRICHT_ARTEN} (Default: {STANDARD_NACHRICHT_ART})",
    )
    p_senden.add_argument("--bezug", default="", help="ID der zugehörigen Anfrage")
    p_senden.add_argument("--faellig", default="", help="Fälligkeit (ISO-Zeitstempel)")
    p_senden.add_argument("--prioritaet", default="", help="Priorität (optional)")
    p_senden.add_argument(
        "--session", help="Absender-Session-ID (Default: OPENCODE_SESSION_ID)"
    )
    p_senden.set_defaults(func=cmd_nachricht_senden)

    p_postfach = befehle.add_parser("postfach", help="Postfach lesen und quittieren")
    postfach_befehle = p_postfach.add_subparsers(dest="postfach_befehl", required=True)
    p_lesen = postfach_befehle.add_parser("lesen", help="Ungelesene Nachrichten anzeigen")
    p_lesen.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_lesen.set_defaults(func=cmd_postfach_lesen)
    p_quittieren = postfach_befehle.add_parser(
        "quittieren", help="Nachricht nach gelesen/ verschieben"
    )
    p_quittieren.add_argument("datei", help="Dateiname der Nachricht")
    p_quittieren.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_quittieren.set_defaults(func=cmd_postfach_quittieren)

    p_frage = befehle.add_parser("frage", help="Fragen an die Projektleitung melden")
    frage_befehle = p_frage.add_subparsers(dest="frage_befehl", required=True)
    p_melden = frage_befehle.add_parser("melden", help="Offene Fragen dem Master melden")
    p_melden.add_argument(
        "--aufgabe", required=True, help="Aufgaben-Kennung (z. B. a57-fragen-kanal)"
    )
    p_melden.add_argument(
        "--an", help="Master-Session-ID (Default: PM-Session „Master“)"
    )
    p_melden.add_argument("--text", default="", help="Kurzfassung für die Meldung")
    p_melden.add_argument("--session", help="Session-ID (Default: OPENCODE_SESSION_ID)")
    p_melden.set_defaults(func=cmd_frage_melden)

    p_uebergabe = befehle.add_parser("uebergabe", help="Übergabe an die nächste Session")
    uebergabe_befehle = p_uebergabe.add_subparsers(dest="uebergabe_befehl", required=True)
    p_schreiben = uebergabe_befehle.add_parser(
        "schreiben", help="Übergabe-Abschnitt in der Aufgabe aktualisieren"
    )
    p_schreiben.add_argument("aufgabe", help="Aufgaben-Datei oder Kennung (z. B. A48)")
    p_schreiben.add_argument("--stand", help="Pflichtfeld: Stand")
    p_schreiben.add_argument("--naechster-schritt", help="Pflichtfeld: Nächster Schritt")
    p_schreiben.add_argument("--offene-fragen", help="Pflichtfeld: Offene Fragen")
    p_schreiben.add_argument("--belege", help="Pflichtfeld: Belege")
    p_schreiben.set_defaults(func=cmd_uebergabe_schreiben)

    # --- A54: Master-Worker-Protokoll ---
    p_arbeitsstatus = befehle.add_parser(
        "arbeitsstatus", help="Arbeitsstatus und Tätigkeit einer Session setzen"
    )
    p_arbeitsstatus.add_argument(
        "--status", required=True, help=f"Arbeitsstatus {ARBEITSSTATUS_WERTE}"
    )
    p_arbeitsstatus.add_argument("--taetigkeit", help="Kurzbeschreibung der Tätigkeit")
    p_arbeitsstatus.add_argument(
        "--session", help="Session-ID (Default: OPENCODE_SESSION_ID)"
    )
    p_arbeitsstatus.set_defaults(func=cmd_arbeitsstatus)

    p_push = befehle.add_parser("push", help="Worker-Session nativ anstoßen (A54)")
    p_push.add_argument("session_id", help="Session-ID des Workers")
    p_push.add_argument("--text", required=True, help="Nachricht an den Worker")
    p_push.add_argument(
        "--warten", action="store_true", help="Auf das Ende warten (Exit-Code übernehmen)"
    )
    p_push.set_defaults(func=cmd_push)

    p_wache = befehle.add_parser(
        "wache", help="Auffälligkeiten der Sessions melden (A54)"
    )
    p_wache.add_argument(
        "--frist",
        type=int,
        default=600,
        help="Statusfrist in Sekunden (Default: 600)",
    )
    p_wache.add_argument(
        "--ttl", type=int, default=None, help="TTL für Sperren (Default: Sperr-TTL)"
    )
    p_wache.set_defaults(func=cmd_wache)

    p_eskaliere = befehle.add_parser(
        "eskaliere", help="Eskalationsstufe für eine Session ausführen (A54)"
    )
    p_eskaliere.add_argument("session_id", help="Session-ID des Workers")
    p_eskaliere.add_argument(
        "--stufe",
        type=int,
        required=True,
        help="1 = Push, 2 = Unterbrechung, 3 = Telegram",
    )
    p_eskaliere.add_argument("--text", default="", help="Text für Push/Telegram")
    p_eskaliere.set_defaults(func=cmd_eskaliere)

    p_automation = befehle.add_parser(
        "automation", help="Kanalprüfung-Automation verwalten (A54)"
    )
    automation_befehle = p_automation.add_subparsers(
        dest="automation_befehl", required=True
    )
    p_auto_ein = automation_befehle.add_parser(
        "einrichten", help="Kanalprüfung idempotent anlegen"
    )
    p_auto_ein.add_argument(
        "--session", help="Session-ID (Default: OPENCODE_SESSION_ID)"
    )
    p_auto_ein.add_argument(
        "--name", default=None, help="Automation-Name (Default: kanalpruefung:<ID>)"
    )
    p_auto_ein.set_defaults(func=cmd_automation)
    p_auto_aus = automation_befehle.add_parser(
        "entfernen", help="Kanalprüfung pausieren"
    )
    p_auto_aus.add_argument(
        "--session", help="Session-ID (Default: OPENCODE_SESSION_ID)"
    )
    p_auto_aus.add_argument(
        "--name", default=None, help="Automation-Name (Default: kanalpruefung:<ID>)"
    )
    p_auto_aus.set_defaults(func=cmd_automation)
    p_auto_wache = automation_befehle.add_parser(
        "wache", help="Wache-Automation der Master-Session idempotent anlegen"
    )
    p_auto_wache.set_defaults(func=cmd_automation)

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
