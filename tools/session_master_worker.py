"""Master-Worker-Protokoll: Wache, Push, Eskalation und Automationen (A54).

Die Registry-, Postfach- und Sperr-Helfer kommen aus ``session``; dieses Modul
enthält nur die Master-Worker-Logik (P4–P6). Die CLI-Anbindung erfolgt in
``session.py`` – dort werden die Funktionen lazy importiert, damit kein
Import-Zyklus entsteht.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import session

STANDARD_FRIST_SEKUNDEN = 600
STATUS_VERWAIST = "verwaist"

# Automation je Worker: Intervall und Name sind fest, damit die Einrichtung
# idempotent ist (ein zweiter Lauf erkennt die bestehende Automation).
KANALPRUEFUNG_INTERVALL = "10 minutes"
KANALPRUEFUNG_PRAEFIX = "kanalpruefung:"
WACHE_AUTOMATION_NAME = "wache:master"
KANALPRUEFUNG_PROMPT = (
    "Kanalprüfung (A54): Lies dein Postfach "
    "(python3 tools/session.py postfach lesen), beantworte Statusabfragen mit "
    "--art antwort --bezug <ID> und melde deinen Status an die Master-Session "
    "(python3 tools/session.py nachricht senden --an <Master-ID> --art status)."
)
WACHE_PROMPT = (
    "Master-Wache (A54): Führe `python3 tools/session.py wache` aus und "
    "behandle Auffälligkeiten nach Eskalationsstufen."
)


def _befund(session_id: str, grund: str, alter: timedelta, detail: str) -> dict:
    return {
        "session": session_id,
        "grund": grund,
        "alter": alter,
        "detail": detail,
    }


def _ist_beendet(eintrag: dict) -> bool:
    return str(eintrag.get("status") or "") in (session.STATUS_BEENDET, STATUS_VERWAIST)


def _eintraege() -> list[tuple[str, dict]]:
    """Alle lesbaren Registry-Einträge als ``(session_id, eintrag)``."""
    verzeichnis = session.sessions_verzeichnis()
    if not verzeichnis.is_dir():
        return []
    eintraege = []
    for pfad in sorted(verzeichnis.glob(f"s*{session.REGISTRY_ENDUNG}")):
        eintrag, _fehler = session._lese_registry_datei(pfad)
        if eintrag is None:
            continue
        session_id = str(eintrag.get("id") or pfad.stem.removeprefix("s"))
        eintraege.append((session_id, eintrag))
    return eintraege


def _antwort_ids() -> set[str]:
    """IDs aller beantworteten Nachrichten (``art: antwort`` → ``bezug``)."""
    beantwortet: set[str] = set()
    verzeichnis = session.sessions_verzeichnis()
    if not verzeichnis.is_dir():
        return beantwortet
    for session_ordner in sorted(verzeichnis.iterdir()):
        if not session_ordner.is_dir():
            continue
        for verzeichnis_art in (session.POSTFACH_INBOX, session.POSTFACH_GELESEN):
            postfach = session_ordner / verzeichnis_art
            if not postfach.is_dir():
                continue
            for pfad in postfach.glob(f"*{session.NACHRICHT_ENDUNG}"):
                daten = session._lese_nachricht(pfad)
                if not daten or daten.get("art") != "antwort":
                    continue
                bezug = str(daten.get("bezug") or "").strip()
                if bezug:
                    beantwortet.add(bezug)
    return beantwortet


def _frage_meldungen() -> dict[str, set[int]]:
    """Aufgabe → gemeldete Fragennummern aus allen ``art: frage``-Nachrichten."""
    gemeldet: dict[str, set[int]] = {}
    verzeichnis = session.sessions_verzeichnis()
    if not verzeichnis.is_dir():
        return gemeldet
    for session_ordner in sorted(verzeichnis.iterdir()):
        if not session_ordner.is_dir():
            continue
        for verzeichnis_art in (session.POSTFACH_INBOX, session.POSTFACH_GELESEN):
            postfach = session_ordner / verzeichnis_art
            if not postfach.is_dir():
                continue
            for pfad in postfach.glob(f"*{session.NACHRICHT_ENDUNG}"):
                daten = session._lese_nachricht(pfad)
                if not daten or daten.get("art") != "frage":
                    continue
                aufgabe = str(daten.get("aufgabe") or "").strip()
                if not aufgabe:
                    continue
                nummern = gemeldet.setdefault(aufgabe, set())
                for nummer in daten.get("fragen") or []:
                    try:
                        nummern.add(int(nummer))
                    except (TypeError, ValueError):
                        continue
    return gemeldet


def _pruefe_fragen(
    halter: str, aufgabe: str, gemeldet: dict[str, set[int]]
) -> list[dict]:
    """Befunde zum Fragen-Kanal einer geclaimten Aufgabe (A57/P5).

    - ``frage_unmeldet``: offene Frage ohne ``frage``-Meldung an den Master.
    - ``frage_unverarbeitet``: Antwort liegt vor, der Worker hat sie aber noch
      nicht mit ``Verarbeitet`` quittiert.
    """
    import fragen

    pfad = session.aufgaben_verzeichnis() / f"{aufgabe}.md"
    fragen_liste = fragen.lies_fragen(pfad)
    if not fragen_liste:
        return []
    gemeldete = gemeldet.get(aufgabe, set())
    befunde = []
    for frage in fragen_liste:
        if frage["antwort"] is None:
            if frage["nummer"] not in gemeldete:
                befunde.append(
                    _befund(
                        halter,
                        "frage_unmeldet",
                        timedelta(0),
                        f"Offene Frage Q{frage['nummer']} zu {aufgabe} nicht gemeldet",
                    )
                )
        elif not frage["verarbeitet"]:
            befunde.append(
                _befund(
                    halter,
                    "frage_unverarbeitet",
                    timedelta(0),
                    f"Antwort zu Q{frage['nummer']} in {aufgabe} liegt vor, aber nicht verarbeitet",
                )
            )
    return befunde


def pruefe(
    frist_sekunden: int = STANDARD_FRIST_SEKUNDEN,
    ttl_sekunden: int | None = None,
    jetzt: datetime | None = None,
) -> list[dict]:
    """Prüft Registry, Postfächer und Sperren; liefert alle Auffälligkeiten.

    Geprüft wird: Heartbeat älter als ``frist_sekunden``, ungelesene Nachricht
    älter als die Frist, Statusabfrage ohne Antwort älter als die Frist und
    Aufgaben-Sperre über ihrer TTL. Beendete/verwaiste Sessions lösen keine
    Heartbeat- oder Nachrichten-Befunde aus.

    A57/P5: Zu jeder geclaimten Aufgabe kommen Befunde des Fragen-Kanals
    (``frage_unmeldet``, ``frage_unverarbeitet``).
    """
    frist = max(0, int(frist_sekunden))
    jetzt = jetzt or session.jetzt()
    beantwortet = _antwort_ids()
    frage_meldungen = _frage_meldungen()
    beendete = {
        session_id for session_id, eintrag in _eintraege() if _ist_beendet(eintrag)
    }
    befunde: list[dict] = []

    for session_id, eintrag in _eintraege():
        if _ist_beendet(eintrag):
            continue

        heartbeat = session._parse_zeit(eintrag.get("heartbeat"))
        if heartbeat is not None:
            alter = jetzt - heartbeat
            if alter.total_seconds() > frist:
                befunde.append(
                    _befund(
                        session_id,
                        "heartbeat",
                        alter,
                        "Heartbeat älter als die Statusfrist",
                    )
                )

        verzeichnis = session.postfach_verzeichnis(session_id, session.POSTFACH_INBOX)
        if not verzeichnis.is_dir():
            continue
        for pfad in sorted(verzeichnis.glob(f"*{session.NACHRICHT_ENDUNG}")):
            daten = session._lese_nachricht(pfad)
            if daten is None:
                continue
            zeit = session._parse_zeit(daten.get("zeit"))
            if zeit is None:
                continue
            alter = jetzt - zeit
            if alter.total_seconds() <= frist:
                continue
            art = str(daten.get("art") or "auftrag")
            if art == "statusabfrage":
                if str(daten.get("id") or "") in beantwortet:
                    continue  # schon beantwortet – kein Befund mehr
                befunde.append(
                    _befund(
                        session_id,
                        "statusabfrage",
                        alter,
                        f"Statusabfrage ohne Antwort ({pfad.name})",
                    )
                )
            else:
                befunde.append(
                    _befund(
                        session_id,
                        "nachricht",
                        alter,
                        f"ungelesene Nachricht ({art}, {pfad.name})",
                    )
                )

    sperren_verzeichnis = session.aufgaben_sperren_verzeichnis()
    if sperren_verzeichnis.is_dir():
        for pfad in sorted(sperren_verzeichnis.glob(f"*{session.SPERR_ENDUNG}")):
            sperre = session._lese_sperre(pfad)
            if not sperre:
                continue
            halter = str(sperre.get("halter") or "?")
            aufgabe = str(sperre.get("aufgabe") or pfad.stem)
            if halter not in beendete:
                befunde.extend(_pruefe_fragen(halter, aufgabe, frage_meldungen))
            erneuert = session._parse_zeit(sperre.get("erneuert") or sperre.get("seit"))
            if erneuert is None:
                continue
            ttl = ttl_sekunden
            if ttl is None:
                try:
                    ttl = int(sperre.get("ttl_sekunden") or session.STANDARD_TTL_SEKUNDEN)
                except (TypeError, ValueError):
                    ttl = session.STANDARD_TTL_SEKUNDEN
            alter = jetzt - erneuert
            if alter.total_seconds() > max(0, int(ttl)):
                befunde.append(
                    _befund(
                        halter,
                        "sperre",
                        alter,
                        f"Aufgaben-Sperre {aufgabe} über TTL",
                    )
                )

    befunde.sort(key=lambda befund: (befund["session"], befund["grund"]))
    return befunde


def formatiere(befunde: list[dict]) -> list[str]:
    """Menschliche Ausgabe je Befund: Session, Grund, Alter."""
    return [
        "s{session}: {grund} – {detail} (Alter {alter})".format(
            session=befund["session"],
            grund=befund["grund"],
            detail=befund["detail"],
            alter=session._formatiere_dauer(befund["alter"]),
        )
        for befund in befunde
    ]


# --- Push (P3) ------------------------------------------------------------


def opencode_pfad() -> str:
    """Pfad zum ``opencode``-CLI oder :class:`session.EingabeFehler`."""
    pfad = shutil.which("opencode")
    if not pfad:
        raise session.EingabeFehler(
            "opencode ist nicht im PATH – Push/Automation nicht möglich."
        )
    return pfad


def push_anstossen(
    session_id: str, text: str, warten: bool = False
) -> int:
    """Stößt eine Worker-Session an: ``opencode run --session <ID> "<Text>"``.

    Ohne ``warten`` läuft der Push im Hintergrund (eigene Prozessgruppe) und
    wird nur als „gestartet“ protokolliert; mit ``warten`` wird der Exit-Code
    abgewartet und Erfolg/Fehler geloggt.
    """
    session._pruefe_session_id(session_id)
    if not str(text or "").strip():
        raise session.EingabeFehler("Push-Text fehlt.")
    argv = [opencode_pfad(), "run", "--session", session_id, text]

    if warten:
        ergebnis = subprocess.run(argv, capture_output=True, text=True)
        status = "ok" if ergebnis.returncode == 0 else "fehlgeschlagen"
        session.log_zeile(
            f"Push an s{session_id}: {status} (Exit {ergebnis.returncode})"
        )
        return ergebnis.returncode

    prozess = subprocess.Popen(
        argv,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    session.log_zeile(f"Push an s{session_id}: gestartet (PID {prozess.pid})")
    return session.EXIT_OK


# --- Eskalation (P5) ------------------------------------------------------


def unterbreche_session(session_id: str) -> int:
    """Unterbricht eine laufende Session über ``session.interrupt``."""
    session._pruefe_session_id(session_id)
    argv = [
        opencode_pfad(),
        "api",
        "session.interrupt",
        "--param",
        f"sessionID={session_id}",
    ]
    ergebnis = subprocess.run(argv, capture_output=True, text=True)
    status = "ok" if ergebnis.returncode == 0 else "fehlgeschlagen"
    session.log_zeile(
        f"Unterbrechung s{session_id}: {status} (Exit {ergebnis.returncode})"
    )
    return ergebnis.returncode


def telegram_konfig_pfad() -> Path:
    """``config.json`` im Projektroot (Elternordner des OKF-Bundles)."""
    return session.bundle_root().parent / "config.json"


def sende_telegram(text: str) -> str:
    """Stufe 3: Telegram-Nachricht oder Hinweis, wenn nicht konfiguriert."""
    konfig = telegram_konfig_pfad()
    if not konfig.is_file():
        return "Telegram nicht konfiguriert (config.json fehlt) – Hinweis nur in der Ausgabe."
    werkzeug = Path(__file__).with_name("telegram_send.py")
    ergebnis = subprocess.run(
        [sys.executable, str(werkzeug), "--config", str(konfig), text],
        capture_output=True,
        text=True,
    )
    if ergebnis.returncode != 0:
        return f"Telegram-Versand fehlgeschlagen (Exit {ergebnis.returncode})."
    return "Telegram-Nachricht gesendet."


ESKALATION_DATEI = "eskalation.json"


def _eskalation_marker(session_id: str) -> Path:
    return session.sessions_verzeichnis() / session_id / ESKALATION_DATEI


def erreichte_stufe(session_id: str) -> int:
    """Höchste bereits ausgeführte Eskalationsstufe (0 = noch keine)."""
    marker = _eskalation_marker(session_id)
    if not marker.is_file():
        return 0
    try:
        daten = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    stufe = daten.get("stufe") if isinstance(daten, dict) else None
    if isinstance(stufe, bool) or not isinstance(stufe, int):
        return 0
    return stufe if stufe in (1, 2, 3) else 0


def _merke_eskalation(session_id: str, stufe: int) -> None:
    marker = _eskalation_marker(session_id)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"stufe": stufe}), encoding="utf-8")


def eskaliere(
    session_id: str,
    stufe: int,
    text: str = "",
) -> int:
    """Führt eine Eskalationsstufe aus und protokolliert sie im Session-Log.

    Bereits erreichte Stufen werden übersprungen: eine angeforderte Stufe
    kleiner oder gleich der höchsten erreichten Stufe löst keine Aktion und
    keinen weiteren Log-Eintrag aus.
    """
    session._pruefe_session_id(session_id)
    if stufe not in (1, 2, 3):
        raise session.EingabeFehler(f"Eskalationsstufe ist unzulässig: {stufe!r}.")
    erreicht = erreichte_stufe(session_id)
    if stufe <= erreicht:
        print(
            f"Eskalation Stufe {stufe} für s{session_id} bereits erreicht "
            f"(Stufe {erreicht}) – übersprungen."
        )
        return session.EXIT_OK
    if stufe == 1:
        code = push_anstossen(
            session_id, text or "Bitte Status melden (Eskalation Stufe 1)."
        )
        session.log_zeile(f"Eskalation Stufe 1 (Push) an s{session_id}: Exit {code}")
        _merke_eskalation(session_id, stufe)
        return code
    if stufe == 2:
        code = unterbreche_session(session_id)
        session.log_zeile(
            f"Eskalation Stufe 2 (Unterbrechung) an s{session_id}: Exit {code}"
        )
        _merke_eskalation(session_id, stufe)
        return code
    ergebnis = sende_telegram(
        text or f"Eskalation Stufe 3: Session s{session_id} reagiert nicht."
    )
    session.log_zeile(f"Eskalation Stufe 3 (Telegram) für s{session_id}: {ergebnis}")
    _merke_eskalation(session_id, stufe)
    print(ergebnis)
    return session.EXIT_OK


# --- Automationen (P6) ----------------------------------------------------


AUTOMATION_DATEI = "automation.json"


def _automation_marker(session_id: str) -> Path:
    return session.sessions_verzeichnis() / session_id / AUTOMATION_DATEI


def hat_automation(session_id: str) -> bool:
    """True, wenn für die Session eine Kanalprüfung-Automation angelegt wurde."""
    return _automation_marker(session_id).is_file()


def _merke_automation(session_id: str, name: str) -> None:
    marker = _automation_marker(session_id)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"name": name}), encoding="utf-8")


def _vergesse_automation(session_id: str) -> None:
    _automation_marker(session_id).unlink(missing_ok=True)


def _opencode_api(argumente: list[str]) -> str:
    """Ruft ``opencode api`` auf und liefert stdout (Fehler → SessionFehler)."""
    argv = [opencode_pfad(), "api", *argumente]
    ergebnis = subprocess.run(argv, capture_output=True, text=True)
    if ergebnis.returncode != 0:
        raise session.SessionFehler(
            f"opencode api {argumente[0]} fehlgeschlagen (Exit {ergebnis.returncode})."
        )
    return ergebnis.stdout


def automationen() -> list[dict]:
    """Alle Automationen des laufenden OpenCode-Servers."""
    roh = _opencode_api(["experimental.automation.list"])
    try:
        daten = json.loads(roh or "[]")
    except json.JSONDecodeError:
        raise session.SessionFehler("Automation-Liste ist kein gültiges JSON.")
    if isinstance(daten, dict):
        daten = daten.get("items") or daten.get("automations") or []
    return [eintrag for eintrag in daten if isinstance(eintrag, dict)]


def _finde_automation(name: str) -> dict | None:
    for automation in automationen():
        if str(automation.get("name") or "") == name:
            return automation
    return None


def automation_einrichten(
    session_id: str,
    name: str | None = None,
    prompt: str | None = None,
    intervall: str = KANALPRUEFUNG_INTERVALL,
) -> str:
    """Legt die Kanalprüfung idempotent an (kein Duplikat bei Wiederholung)."""
    session._pruefe_session_id(session_id)
    name = name or f"{KANALPRUEFUNG_PRAEFIX}{session_id}"
    vorhanden = _finde_automation(name)
    if vorhanden is not None:
        return f"Automation {name} existiert bereits ({vorhanden.get('id')})."

    nutzlast = {
        "sessionID": session_id,
        "name": name,
        "trigger": {"type": "every", "every": intervall},
        "action": {"type": "prompt", "prompt": prompt or KANALPRUEFUNG_PROMPT},
    }
    _opencode_api(
        [
            "experimental.automation.create",
            "-d",
            json.dumps(nutzlast, ensure_ascii=False),
        ]
    )
    _merke_automation(session_id, name)
    session.log_zeile(f"Automation angelegt: {name} für s{session_id}")
    return f"Automation {name} für s{session_id} angelegt."


def automation_wache(session_id: str) -> str:
    """Legt die Wache-Automation der Master-Session idempotent an (AK-4)."""
    return automation_einrichten(
        session_id,
        name=WACHE_AUTOMATION_NAME,
        prompt=WACHE_PROMPT,
    )


def automation_entfernen(session_id: str, name: str | None = None) -> str:
    """Pausiert die Automation einer Session (idempotent)."""
    session._pruefe_session_id(session_id)
    name = name or f"{KANALPRUEFUNG_PRAEFIX}{session_id}"
    vorhanden = _finde_automation(name)
    if vorhanden is None:
        return f"Automation {name} existiert nicht."
    automation_id = vorhanden.get("id")
    _opencode_api(
        [
            "experimental.automation.pause",
            "--param",
            f"automationID={automation_id}",
        ]
    )
    _vergesse_automation(session_id)
    session.log_zeile(f"Automation pausiert: {name} ({automation_id})")
    return f"Automation {name} pausiert ({automation_id})."
