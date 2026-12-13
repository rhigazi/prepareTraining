#!/usr/bin/env python3
"""Session-Registry und gemeinsame Helfer für parallele Arbeitssessions.

Jede Arbeitssession (Top-Level-Prozess) hat genau einen Eintrag
``wissen/sessions/s<id>.json``. Unter-Agenten sind Kinder dieses Eintrags und
bekommen keine eigene Datei. Laufzeitdateien sind JSON (kein OKF-Scan); die
Historie steht im getrackten ``wissen/sessions/log.md``.

Aufruf:
    python3 session.py start [--session ID] [--rolle PM] [--verzeichnis DIR] [--dry-run]
    python3 session.py heartbeat [--session ID]
    python3 session.py ende [--session ID]
    python3 session.py status [--session ID]
    python3 session.py unter ELTERN-ID [--session KIND-ID] [--rolle ROLLE]
    python3 session.py claim AUFGABE [--unter ROLLE] [--erneuern] [--ttl SEKUNDEN]
    python3 session.py release AUFGABE [--ergebnis TEXT]

Identität: ``OPENCODE_SESSION_ID`` (Override ``--session``), Rolle ``--rolle``
(Default ``PM``), Arbeitsverzeichnis ``--verzeichnis`` (Default CWD).

Exit-Codes: 0 ok, 2 Eingabe/ID/Zustellbarkeit, 3 Aufgabe belegt,
4 Dateikonflikt, 5 fremde Sperre, 1 unerwarteter Fehler (Meldung auf stderr).
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
STANDARD_UNTER_ROLLE = "unter"
STATUS_AKTIV = "aktiv"
STATUS_BEENDET = "beendet"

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

# A46-W: Halter der Session ist der langlebige Ahne, nicht das kurzlebige CLI.
HALTER_PID_ENV = "SESSION_HALTER_PID"
SHELL_NAMEN = frozenset(
    {"bash", "sh", "dash", "zsh", "ksh", "mksh", "ash", "fish", "csh", "tcsh"}
)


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


def _standard_eintrag(
    session_id: str, rolle: str, verzeichnis: str, zeit: datetime
) -> dict:
    """Vollständiger Registry-Eintrag mit allen zwölf Feldern."""
    return {
        "id": session_id,
        "rolle": rolle,
        "verzeichnis": normalisiere_pfad(verzeichnis),
        **_halter_identitaet(),
        "gestartet": _zeitstempel(zeit),
        "heartbeat": _zeitstempel(zeit),
        "unter_agenten": [],
        "sperren": [],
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
    """Frischt ``erneuert`` aller Sperren der Session auf (Heartbeat, A47)."""
    verzeichnis = aufgaben_sperren_verzeichnis()
    if not verzeichnis.is_dir():
        return 0
    erneuert = 0
    for pfad in sorted(verzeichnis.glob(f"*{SPERR_ENDUNG}")):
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
        log_zeile(
            f"Sperre freigegeben: {aufgabe} (Halter s{session_id}, "
            "unlesbare Sperrdatei)",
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

    lock.unlink(missing_ok=True)
    _entferne_sperre(session_id, aufgabe)
    log_zeile(
        f"Sperre freigegeben: {aufgabe} (Halter s{session_id}, Dauer {dauer}, "
        f"Ergebnis {ergebnis}, Unter-Agenten: {unter})",
        zeit=zeit,
    )
    print(f"Sperre {aufgabe} freigegeben (Dauer {dauer}, Ergebnis {ergebnis}).")
    return sperre


def cmd_claim(args) -> int:
    belege_aufgabe(
        args.aufgabe,
        ermittle_session_id(args.session),
        unter=args.unter or (),
        erneuern=args.erneuern,
        ttl=args.ttl,
    )
    return EXIT_OK


def cmd_release(args) -> int:
    gib_aufgabe_frei(
        args.aufgabe,
        ermittle_session_id(args.session),
        ergebnis=args.ergebnis,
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
