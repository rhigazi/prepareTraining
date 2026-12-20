#!/usr/bin/env python3
"""Sendet eine Klartextnachricht über die Telegram Bot API.

Konfiguration: config.json im aktuellen Verzeichnis (oder per ``--config``
angegebener Pfad) mit den Schlüsseln ``bot_token`` und ``chat_id``.

Aufruf:
    python3 telegram_send.py "NACHRICHT"
    python3 telegram_send.py --config pfad/zur/config.json "NACHRICHT"

Exit-Codes: 0 bei Erfolg, 1 bei jedem Fehler (Meldung auf stderr).
"""

import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CONFIG_FILE = "config.json"
API_URL_TEMPLATE = "https://api.telegram.org/bot{token}/sendMessage"
TIMEOUT_SECONDS = 10
SUCCESS_MESSAGE = "Nachricht gesendet."
UNEXPECTED_ERROR_MESSAGE = "Unerwarteter Fehler beim Senden der Nachricht."
REQUIRED_KEYS = ("bot_token", "chat_id")
BOT_TOKEN_PATTERN = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")
# A57/P4: Zustand der Fragen-Meldungen (Wiederholungsschutz), neben der Config.
MELDUNGS_ZUSTAND = ".fragen_meldungen.json"


class TelegramError(Exception):
    """Basisfehler des Werkzeugs; die Meldung ist für die CLI-Ausgabe gedacht."""


class ConfigError(TelegramError):
    """Die Konfiguration fehlt oder ist ungültig."""


class SendError(TelegramError):
    """Das Senden ist fehlgeschlagen (API- oder Netzwerkfehler)."""


def load_config(path=CONFIG_FILE):
    """Liest und validiert die Konfiguration aus ``path``."""
    config_path = Path(path)
    try:
        raw_config = config_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ConfigError(
            f"Konfigurationsdatei '{path}' nicht gefunden. "
            "Bitte mit den Schlüsseln 'bot_token' und 'chat_id' anlegen."
        ) from error
    except OSError as error:
        raise ConfigError(f"Konfigurationsdatei '{path}' ist nicht lesbar.") from error

    try:
        config = json.loads(raw_config)
    except json.JSONDecodeError as error:
        raise ConfigError(f"Konfigurationsdatei '{path}' enthält kein gültiges JSON.") from error

    if not isinstance(config, dict):
        raise ConfigError(f"Konfigurationsdatei '{path}' muss ein JSON-Objekt enthalten.")

    values = {}
    for key in REQUIRED_KEYS:
        value = config.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            value = str(value)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"Schlüssel '{key}' fehlt oder ist leer in '{path}'.")
        values[key] = value.strip()

    if not BOT_TOKEN_PATTERN.fullmatch(values["bot_token"]):
        raise ConfigError(
            f"Schlüssel 'bot_token' hat in '{path}' kein gültiges Format "
            "(erwartet: Ziffern, Doppelpunkt, Token ohne Sonderzeichen)."
        )
    return values


def send_message(bot_token, chat_id, text, timeout=TIMEOUT_SECONDS):
    """Sendet ``text`` als Klartextnachricht an den Chat ``chat_id``."""
    request = urllib.request.Request(
        API_URL_TEMPLATE.format(token=bot_token),
        data=json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_response = response.read()
    except urllib.error.HTTPError as error:
        raise SendError(_describe_http_error(error)) from error
    except urllib.error.URLError as error:
        raise SendError(_describe_network_error(error.reason, timeout)) from error
    except TimeoutError as error:
        raise SendError(f"Zeitüberschreitung nach {timeout} Sekunden.") from error
    except OSError as error:
        raise SendError(f"Netzwerkfehler: {error}") from error
    except http.client.HTTPException as error:
        raise SendError(
            "Ungültige Anfrage an die Telegram-API. Bitte das Tokenformat prüfen."
        ) from error

    payload = _parse_response(raw_response)
    if payload.get("ok") is not True:
        description = payload.get("description")
        if isinstance(description, str) and description:
            raise SendError(f"Telegram-API-Fehler: {description}")
        raise SendError("Telegram-API-Fehler: Die Nachricht wurde nicht angenommen.")


def _parse_response(raw_response):
    try:
        payload = json.loads(raw_response.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise SendError("Ungültige Antwort der Telegram-API erhalten.") from error
    if not isinstance(payload, dict):
        raise SendError("Ungültige Antwort der Telegram-API erhalten.")
    return payload


def _describe_http_error(error):
    """Baut eine Meldung ohne URL, damit der Token nicht in Ausgaben landet."""
    try:
        raw_body = error.read() if getattr(error, "fp", None) is not None else b""
        payload = json.loads(raw_body.decode("utf-8"))
    except (AttributeError, ValueError, OSError, UnicodeDecodeError):
        payload = {}

    description = payload.get("description") if isinstance(payload, dict) else None
    if isinstance(description, str) and description:
        return f"Telegram-API-Fehler: {description}"
    return f"Telegram-API-Fehler: HTTP {error.code}"


def _describe_network_error(reason, timeout=TIMEOUT_SECONDS):
    if isinstance(reason, TimeoutError):
        return f"Zeitüberschreitung nach {timeout} Sekunden."
    return f"Netzwerkfehler: {reason}"


def _lade_app_url(pfad):
    """Liest ``app_url`` aus der Konfiguration (leer, wenn nicht vorhanden)."""
    try:
        daten = json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    if not isinstance(daten, dict):
        return ""
    wert = daten.get("app_url")
    return wert.strip() if isinstance(wert, str) else ""


def _datei_link(datei, config_pfad):
    """Detail-Link der App, wenn eine App-URL konfiguriert ist – sonst der Pfad."""
    app_url = _lade_app_url(config_pfad)
    if not app_url:
        return datei
    import tagesstart

    return tagesstart.detail_link(app_url, datei)


def baue_meldung(projekt, session_name, problem, stand, aktion, datei_link):
    """Baut das knappe Meldeformat ``[Projekt][Session] Problem | Stand | …``."""
    kopf = f"[{projekt or 'pmTool'}]"
    if session_name:
        kopf += f"[{session_name}]"
    teile = []
    if problem:
        teile.append(f"Problem: {problem}")
    if stand:
        teile.append(f"Stand: {stand}")
    if aktion:
        teile.append(f"Was du tun sollst: {aktion}")
    if datei_link:
        teile.append(f"Datei: {datei_link}")
    return f"{kopf} " + " | ".join(teile)


def baue_fertig_meldung(projekt, session_name, ergebnis, datei_link):
    """Abschluss-Meldung: ``[Projekt][Session] Fertig: … | Fenster schliessen | Datei``."""
    kopf = f"[{projekt or 'pmTool'}]"
    if session_name:
        kopf += f"[{session_name}]"
    teile = [f"Fertig: {ergebnis or 'Aufgabe abgeschlossen'}", "Fenster schliessen"]
    if datei_link:
        teile.append(f"Datei: {datei_link}")
    return f"{kopf} " + " | ".join(teile)


def baue_fragen_meldung(projekt, session_name, kurz, datei_link):
    """Baut die Fragen-Meldung ``[Projekt][Session] Fragen offen: … | Datei: …``.

    A57/P4: fester Wortlaut laut AK-5, damit die Projektleitung Fragen und
    Aufgabe in einer Zeile erkennt.
    """
    kopf = f"[{projekt or 'pmTool'}]"
    if session_name:
        kopf += f"[{session_name}]"
    teile = [f"Fragen offen: {kurz}"]
    if datei_link:
        teile.append(f"Datei: {datei_link}")
    return f"{kopf} " + " | ".join(teile)


def _meldungs_schluessel(datei, session_name) -> str:
    """Schlüssel des Wiederholungsschutzes: Datei, sonst Session, sonst global."""
    pfad = str(datei or "").replace(os.sep, "/").strip()
    if pfad:
        return pfad
    if session_name:
        return f"session:{session_name}"
    return "global"


def _text_hash(text) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def _zeitstempel() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lade_meldungs_zustand(config_pfad=CONFIG_FILE) -> dict:
    """Letzte Fragen-Meldungen je Schlüssel; fehlend oder kaputt → leer.

    Der Schutz blockiert nie: eine unlesbare Zustandsdatei wird wie „noch
    nichts gemeldet“ behandelt.
    """
    pfad = Path(config_pfad).parent / MELDUNGS_ZUSTAND
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"meldungen": {}}
    if not isinstance(daten, dict) or not isinstance(daten.get("meldungen"), dict):
        return {"meldungen": {}}
    return daten


def speichere_meldungs_zustand(zustand, config_pfad=CONFIG_FILE) -> bool:
    """Schreibt den Zustand atomar (Temp + ``os.replace``); ``False`` bei Fehler."""
    pfad = Path(config_pfad).parent / MELDUNGS_ZUSTAND
    temp = pfad.with_name(f"{pfad.name}.{os.getpid()}.tmp")
    try:
        temp.write_text(
            json.dumps(zustand, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temp, pfad)
    except OSError:
        try:
            temp.unlink()
        except OSError:
            pass
        return False
    return True


def ist_wiederholung(zustand, schluessel, text) -> bool:
    """True, wenn ``text`` der zuletzt gemerkten Meldung des Schlüssels gleicht."""
    meldungen = zustand.get("meldungen") if isinstance(zustand, dict) else None
    letzte = meldungen.get(schluessel) if isinstance(meldungen, dict) else None
    return isinstance(letzte, dict) and letzte.get("hash") == _text_hash(text)


def merke_meldung(zustand, schluessel, text, zeit=None) -> dict:
    """Ergänzt die letzte Meldung (Hash, Text, Zeit) je Schlüssel."""
    meldungen = dict(zustand.get("meldungen") or {})
    meldungen[schluessel] = {
        "hash": _text_hash(text),
        "text": text,
        "zeit": zeit or _zeitstempel(),
    }
    return {**zustand, "meldungen": meldungen}


def _build_parser():
    parser = argparse.ArgumentParser(
        description="Sendet eine Klartextnachricht über die Telegram Bot API.",
    )
    parser.add_argument(
        "message",
        metavar="NACHRICHT",
        nargs="?",
        default="",
        help="zu sendender Nachrichtentext",
    )
    parser.add_argument(
        "--config",
        metavar="PFAD",
        default=CONFIG_FILE,
        help=f"Pfad zur Konfigurationsdatei (Standard: {CONFIG_FILE})",
    )
    parser.add_argument(
        "--projekt",
        default="pmTool",
        help="Projektname für die Meldung (Standard: pmTool)",
    )
    parser.add_argument("--session", help="Session-Kennung (z. B. A54)")
    parser.add_argument("--problem", help="Was ist das Problem?")
    parser.add_argument("--stand", help="Aktueller Stand")
    parser.add_argument("--aktion", help="Was die Empfängerin tun soll")
    parser.add_argument(
        "--fertig",
        action="store_true",
        help="Abschluss melden: Fertig: … | Fenster schliessen",
    )
    parser.add_argument("--ergebnis", help="Ergebnis der abgeschlossenen Arbeit")
    parser.add_argument(
        "--fragen",
        metavar="KURZ",
        help="Offene Fragen melden: Fragen offen: KURZ | Datei: …",
    )
    parser.add_argument(
        "--wiederholen",
        action="store_true",
        help="Fragen-Meldung auch bei unverändertem Text erneut senden",
    )
    parser.add_argument(
        "--datei",
        help="Dateipfad relativ zum Bundle; wird als Detail-Link angehängt",
    )
    return parser


def main(argv=None):
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_signal:
        # argparse beendet sich bei Argumentfehlern mit 2 und bei --help mit 0.
        return 0 if exit_signal.code == 0 else 1

    if not args.message.strip() and not any(
        (
            args.problem,
            args.stand,
            args.aktion,
            args.datei,
            args.session,
            args.fertig,
            args.fragen,
        )
    ):
        print("Fehler: Die Nachricht darf nicht leer sein.", file=sys.stderr)
        return 1

    strukturiert = any(
        (
            args.problem,
            args.stand,
            args.aktion,
            args.datei,
            args.session,
            args.fertig,
            args.fragen,
        )
    )
    if strukturiert:
        datei_link = _datei_link(args.datei, args.config) if args.datei else ""
        if args.fragen:
            text = baue_fragen_meldung(
                args.projekt, args.session, args.fragen, datei_link
            )
        elif args.fertig:
            text = baue_fertig_meldung(
                args.projekt, args.session, args.ergebnis, datei_link
            )
        else:
            problem = args.problem or args.message.strip()
            if not problem and not args.aktion:
                print("Kein Handlungsbedarf – nichts gesendet.")
                return 0
            text = baue_meldung(
                args.projekt,
                args.session,
                problem,
                args.stand,
                args.aktion,
                datei_link,
            )
    else:
        text = args.message

    zustand = None
    schluessel = ""
    if args.fragen:
        zustand = lade_meldungs_zustand(args.config)
        schluessel = _meldungs_schluessel(args.datei, args.session)
        if not args.wiederholen and ist_wiederholung(zustand, schluessel, text):
            print("Keine Änderung – nichts gesendet.")
            return 0

    try:
        config = load_config(args.config)
        send_message(config["bot_token"], config["chat_id"], text)
    except TelegramError as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    except Exception:
        # Kein Traceback nach außen, damit weder Token noch URL sichtbar werden.
        print(f"Fehler: {UNEXPECTED_ERROR_MESSAGE}", file=sys.stderr)
        return 1

    if zustand is not None:
        zustand = merke_meldung(zustand, schluessel, text)
        if not speichere_meldungs_zustand(zustand, args.config):
            print(
                "Warnung: Melde-Zustand konnte nicht gespeichert werden.",
                file=sys.stderr,
            )

    print(SUCCESS_MESSAGE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
