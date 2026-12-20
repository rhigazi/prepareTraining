#!/usr/bin/env python3
"""Tagesstart (A56): Logs auswerten, Sessions bereinigen, Startprompts, App-URL.

Der Tagesstart läuft zuerst in der Master-Session und sammelt ohne Modellaufruf
alles, was für den Tag gebraucht wird:

* Session-Log nach ``wissen/sessions/logs/<datum>.md`` rotieren,
* Wissens-Logs mechanisch splitten, mit ``--rotieren-bis`` archivieren (A58),
* tote/beendete Sessions entfernen, lebende untätige als ``wartet`` markieren,
* Übersicht über letzte Aktivität, laufende Arbeiten, Aufgaben und Freigaben,
* Startprompt je benötigter Session,
* App-URL zentral setzen und Detail-Links der App bauen.

Aufruf::

    python3 tagesstart.py                       # Startprozedur
    python3 tagesstart.py --url https://…        # nur App-URL setzen
    python3 tagesstart.py --uebersicht           # nur Übersicht
    python3 tagesstart.py --prompts              # nur Startprompts
    python3 tagesstart.py --rotieren-bis 2026-11-30  # Wissens-Logs archivieren
    python3 tagesstart.py --kein-index           # ohne QMD-Index-Update

Die Quelle der Wahrheit ist ``definitions/tools/``; die Konfiguration mit
``bot_token``/``chat_id``/``app_url`` liegt gitignored außerhalb des Repos
(produktiv ``/content/config.json``).
"""

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import log_rotation
import session
import tagesplan

STANDARD_CONFIG = "config.json"
ZENTRALE_CONFIG = Path("/content/config.json")
SESSION_LOG = "log.md"
LOGS_UNTERVERZEICHNIS = "logs"
WISSENS_LOGS = (Path("log.md"), Path("entscheidungen/log.md"))
UEBERSICHT_LOGS = (*WISSENS_LOGS, Path("sessions") / SESSION_LOG)
ARCHIV_UNTERVERZEICHNIS = "archiv"
INDEX_TIMEOUT = 60
SESSION_EINTRAG_MUSTER = re.compile(r"^-\s+\d{4}-\d{2}-\d{2}T")
SESSION_LOG_KOPF = (
    "# Session-Log\n"
    "\n"
    "Append-only-Historie der Arbeitssessions: Start, Ende, Unter-Agenten, "
    "Lösch-Markierungen und Sperren-Freigaben. Heartbeats werden nicht geloggt.\n"
    "\n"
    "Format: `- <ISO-Zeitstempel> <Ereignis>`\n"
)
UNTATIG_NACH = timedelta(minutes=30)
FERTIG_STATUS = frozenset({"abgeschlossen", "erledigt", "fertig"})
MASTER_NAME = "Master – Session-Koordination"


class TagesstartFehler(session.SessionFehler):
    """Fehler der Startprozedur (Meldung ist für die CLI gedacht)."""


# --- App-URL und Links -------------------------------------------------------


def standard_config_pfad() -> Path:
    """Produktiv liegt die Konfiguration zentral unter ``/content/config.json``."""
    return ZENTRALE_CONFIG if ZENTRALE_CONFIG.is_file() else Path(STANDARD_CONFIG)


def lade_json(pfad) -> dict:
    """Liest ein JSON-Objekt; fehlt die Datei, ist das Ergebnis leer."""
    ziel = Path(pfad)
    if not ziel.is_file():
        return {}
    try:
        daten = json.loads(ziel.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as fehler:
        raise session.EingabeFehler(f"Konfiguration nicht lesbar: {pfad}") from fehler
    if not isinstance(daten, dict):
        raise session.EingabeFehler(f"Konfiguration muss ein JSON-Objekt sein: {pfad}")
    return daten


def _normalisiere_url(url) -> str:
    text = str(url or "").strip().rstrip("/")
    if not text:
        raise session.EingabeFehler("App-URL darf nicht leer sein.")
    return text


def _schreibe_json_atomar(ziel: Path, daten: dict) -> None:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    zwischen = ziel.with_name(f".{ziel.name}.{os.getpid()}.tmp")
    zwischen.write_text(
        json.dumps(daten, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(zwischen, ziel)


def setze_app_url(pfad, url) -> dict:
    """Setzt ``app_url`` und erhält alle anderen Konfigurationswerte."""
    basis = _normalisiere_url(url)
    daten = lade_json(pfad)
    daten["app_url"] = basis
    _schreibe_json_atomar(Path(pfad), daten)
    return daten


def relativer_pfad(wurzel, pfad) -> str:
    """Bundle-relativer POSIX-Pfad; Fremdpfade bleiben absolut erhalten."""
    basis = Path(wurzel).resolve()
    kandidat = Path(str(pfad))
    if not kandidat.is_absolute():
        return kandidat.as_posix()
    echt = kandidat.resolve()
    try:
        return echt.relative_to(basis).as_posix()
    except ValueError:
        return echt.as_posix()


def detail_link(app_url, relpfad) -> str:
    """Detail-Link der App: ``<app_url>/#/detail/<urlencodierter Pfad>``."""
    basis = _normalisiere_url(app_url)
    pfad = str(relpfad).replace(os.sep, "/").lstrip("/")
    return f"{basis}/#/detail/{quote(pfad, safe='')}"


# --- Logs -------------------------------------------------------------------


def _datum_text(jetzt: datetime | None = None) -> str:
    return (jetzt or session.jetzt()).date().isoformat()


def log_zeile(pfad, text, jetzt=None) -> Path:
    """Hängt eine Zeile an einen eigenen Log-Strom an (getrennt vom Session-Log)."""
    zeit = jetzt or session.jetzt()
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with ziel.open("a", encoding="utf-8") as datei:
        datei.write(f"- {zeit.isoformat()} {text}\n")
    return ziel


def rotiere_log(pfad, archiv_verzeichnis, jetzt=None) -> Path | None:
    """Archiviert das Session-Log nach ``logs/<datum>.md`` und leert es danach.

    Eine bestehende Archivdatei desselben Tages wird fortgeschrieben. Leere
    oder fehlende Logs werden nicht rotiert.
    """
    quelle = Path(pfad)
    if not quelle.is_file():
        return None
    inhalt = quelle.read_text(encoding="utf-8")
    if not inhalt.strip():
        return None
    ziel = Path(archiv_verzeichnis) / f"{_datum_text(jetzt)}.md"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with ziel.open("a", encoding="utf-8") as datei:
        if ziel.stat().st_size > 0:
            datei.write("\n")
        datei.write(inhalt if inhalt.endswith("\n") else inhalt + "\n")
    quelle.write_text("", encoding="utf-8")
    return ziel


# --- Wissens-Logs: Split, Archivierung, Index (A58) --------------------------


def _aktive_log_teile(pfad) -> list[Path]:
    """Aktive Teile einer Wissens-Log-Familie (``log.md``, ``log-2.md`` …).

    Fortsetzungen werden aufsteigend geliefert, die Basisdatei zuerst. Die
    Funktion liest nur Verzeichnisnamen; Inhalte bleiben unangetastet.
    """
    basis = Path(pfad)
    stamm = basis.name[: -len(".md")] if basis.name.endswith(".md") else basis.name
    muster = re.compile(r"^" + re.escape(stamm) + r"(?:-(?P<nummer>\d+))?\.md$")
    if not basis.parent.is_dir():
        return []
    teile = {}
    for kind in basis.parent.iterdir():
        treffer = muster.match(kind.name) if kind.is_file() else None
        if not treffer:
            continue
        nummer = int(treffer["nummer"]) if treffer["nummer"] else 1
        teile[nummer] = kind
    return [teile[nummer] for nummer in sorted(teile)]


def _kib(bytes_anzahl) -> str:
    """Bytes als lesbare KiB-Angabe."""
    return f"{bytes_anzahl / 1024:.1f} KiB"


def aktualisiere_index(wurzel) -> dict:
    """Aktualisiert den QMD-Index über den Nachbarn ``qmd_wissen.py`` (A58/P8).

    Der Aufruf ist best effort: eine fehlende CLI oder ein Fehler wird
    gemeldet, bricht den Tagesstart aber nicht ab. Liefert ``{"ok", "grund"}``;
    ``grund`` trägt bei Misserfolg die letzte Meldung der CLI.
    """
    skript = Path(__file__).resolve().with_name("qmd_wissen.py")
    if not skript.is_file():
        return {"ok": False, "grund": f"{skript.name} fehlt"}
    try:
        lauf = subprocess.run(
            [sys.executable, str(skript), "--projekt", str(wurzel), "update"],
            capture_output=True,
            text=True,
            timeout=INDEX_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError) as fehler:
        return {"ok": False, "grund": str(fehler)}
    if lauf.returncode != 0:
        meldungen = (lauf.stderr or lauf.stdout or "").strip().splitlines()
        grund = meldungen[-1] if meldungen else f"Exit {lauf.returncode}"
        return {"ok": False, "grund": grund}
    return {"ok": True, "grund": ""}


def _split_zeilen(wurzel, name, bericht) -> list[str]:
    """Berichtszeilen eines Split-Laufs (je Zieldatei Bytes und Einträge)."""
    if bericht["fehler"]:
        return [
            f"- {name}: Split nicht ausgeführt: {fehler}"
            for fehler in bericht["fehler"]
        ]
    if not bericht["teile"]:
        return [f"- {name}: Split nicht nötig ({bericht['eintraege_vorher']} Einträge)"]
    if not bericht["geschrieben"]:
        return [
            f"- {name}: Split unverändert ({len(bericht['teile'])} Teile, "
            f"{bericht['eintraege_nachher']} Einträge)"
        ]
    zeilen = [
        f"- {name}: Split in {len(bericht['teile'])} Teile, "
        f"{bericht['eintraege_nachher']} Einträge"
    ]
    for teil in bericht["teile"]:
        zeilen.append(
            f"  - {relativer_pfad(wurzel, teil['datei'])}: "
            f"{teil['bytes_nachher']} Bytes, {teil['eintraege']} Einträge"
        )
    return zeilen


def _archiv_zeilen(wurzel, name, bericht, archiviert: bool) -> list[str]:
    """Berichtszeilen eines Archivlaufs (Modus, je Zieldatei Bytes und Einträge).

    Der Trockenlauf bleibt im Konjunktiv und markiert seine Zieldateien als
    „geplant“; geschrieben wird in diesem Modus nichts.
    """
    modus = "Archiviert" if archiviert else "Trockenlauf"
    if bericht["fehler"]:
        return [
            f"- {name}: {modus} bis {bericht['stichtag']} abgebrochen: {fehler}"
            for fehler in bericht["fehler"]
        ]
    if not bericht["migriert"]:
        return [
            f"- {name}: {modus} bis {bericht['stichtag']}: nichts zu archivieren"
        ]
    if archiviert:
        zeilen = [
            f"- {name}: {modus} bis {bericht['stichtag']}: "
            f"{bericht['migriert']} Einträge migriert, "
            f"{bericht['duplikate']} bereits im Archiv"
        ]
    else:
        zeilen = [
            f"- {name}: {modus} bis {bericht['stichtag']}: "
            f"{bericht['migriert']} Einträge würden migriert, "
            f"{bericht['duplikate']} sind bereits im Archiv"
        ]
    for monat in bericht["archive"]:
        for teil in monat["teile"]:
            zusatz = "" if archiviert else " (geplant)"
            zeilen.append(
                f"  - {relativer_pfad(wurzel, teil['datei'])}: "
                f"{teil['bytes_nachher']} Bytes, {teil['eintraege']} Einträge{zusatz}"
            )
    return zeilen


def _vormonatsletzter(zeit: datetime) -> str:
    """Vorschau-Stichtag des Trockenlaufs: letzter Tag des Vormonats.

    So zeigt der Trockenlauf nur abgeschlossene Monate als archivierbar und
    suggeriert nicht, der laufende Monat sei bereits dran.
    """
    monatserster = zeit.date().replace(day=1)
    return (monatserster - timedelta(days=1)).isoformat()


def _stichtag_iso(stichtag) -> str:
    """Normalisiert einen Stichtag (``date``/``datetime``/ISO-Text) auf ISO."""
    if isinstance(stichtag, datetime):
        return stichtag.date().isoformat()
    if isinstance(stichtag, date):
        return stichtag.isoformat()
    try:
        return date.fromisoformat(str(stichtag).strip()).isoformat()
    except ValueError as fehler:
        raise TagesstartFehler(
            f"ungültiger Stichtag (YYYY-MM-DD erwartet): {stichtag}"
        ) from fehler


def _rotiere_wissens_logs(wurzel, zeit, stichtag, tageslog, status) -> list[str]:
    """Splittet alle Wissens-Logs und archiviert bei gesetztem Stichtag.

    Der mechanische Split läuft immer (keine inhaltliche Auswahl); archiviert
    wird nur mit Stichtag, sonst bleibt es beim Trockenlauf-Bericht mit dem
    Vormonatsletzten als Vorschau-Stichtag. Fehler zählen in
    ``status["fehler"]`` (Exitcode 1) und landen zusätzlich im Tagesstart-Log.
    Berichtszeilen werden zurückgegeben.
    """
    zeilen = ["# Log-Rotation"]
    vorschau = stichtag is None
    ziel_stichtag = stichtag or _vormonatsletzter(zeit)
    for relativ in WISSENS_LOGS:
        name = Path(relativ).as_posix()
        pfad = wurzel / relativ
        if not pfad.is_file():
            zeilen.append(f"- {name}: fehlt (übersprungen)")
            continue
        split = log_rotation.splitte(pfad, jetzt=zeit)
        zeilen += _split_zeilen(wurzel, name, split)
        archiv = log_rotation.archiviere(
            pfad,
            pfad.parent / ARCHIV_UNTERVERZEICHNIS,
            ziel_stichtag,
            jetzt=zeit,
            trockenlauf=vorschau,
        )
        zeilen += _archiv_zeilen(wurzel, name, archiv, not vorschau)
        for teilbericht in (split, archiv):
            for fehler in teilbericht["fehler"]:
                log_zeile(tageslog, f"Log-Rotation {name}: {fehler}", zeit)
            status["fehler"] += len(teilbericht["fehler"])
            status["geschrieben"] = status["geschrieben"] or bool(
                teilbericht["geschrieben"]
            )
    return zeilen


def _index_zeilen(wurzel, zeit, tageslog) -> list[str]:
    """Aktualisiert den QMD-Index nach Log-Schreibvorgängen (best effort)."""
    ergebnis = aktualisiere_index(wurzel)
    if ergebnis["ok"]:
        log_zeile(tageslog, "QMD-Index aktualisiert", zeit)
        return ["- QMD-Index: aktualisiert"]
    hinweis = "Index nicht aktualisiert – Master muss nachholen"
    if ergebnis["grund"]:
        hinweis += f" ({ergebnis['grund']})"
    log_zeile(tageslog, f"Hinweis: {hinweis}", zeit)
    return [f"- {hinweis}"]


# --- Registry und Bereinigung ----------------------------------------------


def lade_registry_eintraege(wurzel) -> list[dict]:
    """Alle lesbaren Registry-Einträge eines Bundles."""
    verzeichnis = Path(wurzel) / "sessions"
    eintraege = []
    if not verzeichnis.is_dir():
        return eintraege
    for pfad in sorted(verzeichnis.glob("s*.json")):
        try:
            daten = json.loads(pfad.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(daten, dict):
            eintraege.append(daten)
    return eintraege


def _heartbeat_zeit(eintrag: dict) -> datetime | None:
    try:
        zeit = datetime.fromisoformat(str(eintrag.get("heartbeat") or ""))
    except ValueError:
        return None
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return zeit


def _entferne_beendete(wurzel, eigene_id: str | None = None) -> int:
    """Entfernt Registry-Einträge, die sich selbst als beendet gemeldet haben."""
    anzahl = 0
    for eintrag in lade_registry_eintraege(wurzel):
        session_id = eintrag.get("id")
        if not session_id or session_id == eigene_id:
            continue
        if eintrag.get("status") != session.STATUS_BEENDET:
            continue
        (Path(wurzel) / "sessions" / f"s{session_id}.json").unlink(missing_ok=True)
        anzahl += 1
    return anzahl


def _markiere_untatig(
    wurzel,
    jetzt: datetime,
    probe,
    eigene_id: str | None = None,
    schwelle: timedelta = UNTATIG_NACH,
) -> int:
    """Markiert lebende, aber untätige Sessions als ``wartet`` – ohne sie zu killen."""
    import session_abgleich

    markiert = 0
    for eintrag in lade_registry_eintraege(wurzel):
        session_id = eintrag.get("id")
        if not session_id or session_id == eigene_id:
            continue
        if eintrag.get("status") != session.STATUS_AKTIV:
            continue
        if eintrag.get("sperren"):
            continue
        if not session_abgleich.ist_lebendig(eintrag, probe, jetzt):
            continue
        letzter = _heartbeat_zeit(eintrag)
        if letzter is None or (jetzt - letzter) < schwelle:
            continue
        eintrag["status"] = session.STATUS_WARTET
        eintrag["wartet_seit"] = jetzt.isoformat()
        session.schreibe_registry(eintrag)
        markiert += 1
    return markiert


def bereinige_sessions(
    wurzel, jetzt=None, probe=None, eigene_id: str | None = None
) -> dict:
    """Räumt tote/beendete Sessions weg und markiert lebende untätige.

    Die Lebendigkeitsprüfung (PID + Startzeit + Boot-ID) kommt aus dem
    Session-Abgleich; aktive Arbeit mit Sperren wird nie unterbrochen.
    """
    import session_abgleich

    zeit = jetzt or session.jetzt()
    pruefe = probe or session_abgleich.umgebungsprobe
    vorher = {eintrag.get("id") for eintrag in lade_registry_eintraege(wurzel)}
    puffer = io.StringIO()
    with contextlib.redirect_stdout(puffer):
        session_abgleich.aufraeumen(probe=pruefe, jetzt=zeit, eigene_id=eigene_id)
    entfernt = len(
        vorher - {eintrag.get("id") for eintrag in lade_registry_eintraege(wurzel)}
    )
    entfernt += _entferne_beendete(wurzel, eigene_id)
    markiert = _markiere_untatig(wurzel, zeit, pruefe, eigene_id)
    return {
        "entfernt": entfernt,
        "markiert": markiert,
        "meldung": puffer.getvalue().strip(),
    }


# --- Übersicht --------------------------------------------------------------


def _frontmatter(text: str) -> dict:
    """Liest einfache ``schlüssel: wert``-Felder aus dem OKF-Frontmatter."""
    zeilen = text.splitlines()
    if not zeilen or zeilen[0].strip() != "---":
        return {}
    daten = {}
    for zeile in zeilen[1:]:
        if zeile.strip() == "---":
            break
        if ":" in zeile:
            schluessel, _, wert = zeile.partition(":")
            daten[schluessel.strip()] = wert.strip().strip('"')
    return daten


def _letzte_zeile(pfad, nur_eintraege: bool = False) -> str:
    """Letzte nicht-leere Zeile einer Logdatei.

    Mit ``nur_eintraege`` zählen ausschließlich echte Einträge ``- <ISO>…`` –
    der Standardkopf eines frisch geleerten Session-Logs (``# Session-Log``,
    Beschreibung, ``Format: …``) gilt dann nicht als Aktivität.
    """
    try:
        zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for zeile in reversed(zeilen):
        if not zeile.strip():
            continue
        if nur_eintraege and not SESSION_EINTRAG_MUSTER.match(zeile.strip()):
            continue
        return zeile.strip()
    return ""


def _wellen_freigabe(wurzel, welle: str, cache: dict | None = None) -> bool:
    if cache is not None and welle in cache:
        return cache[welle]
    try:
        meta = _frontmatter((Path(wurzel) / welle).read_text(encoding="utf-8"))
    except OSError:
        meta = {}
    frei = meta.get("freigabe", "") == "true"
    if cache is not None:
        cache[welle] = frei
    return frei


def _lade_aufgaben(wurzel) -> list[dict]:
    ergebnis = []
    verzeichnis = Path(wurzel) / "aufgaben"
    if not verzeichnis.is_dir():
        return ergebnis
    wellen_cache: dict = {}
    for pfad in sorted(verzeichnis.glob("*.md")):
        if pfad.name == "index.md":
            continue
        meta = _frontmatter(pfad.read_text(encoding="utf-8"))
        titel = meta.get("title") or pfad.stem
        welle = meta.get("welle", "")
        ergebnis.append(
            {
                "datei": pfad.stem,
                "titel": titel,
                "kennung": titel.split(":", 1)[0].strip() if ":" in titel else "",
                "status": meta.get("task_status", "offen"),
                "aufgabe_frei": meta.get("freigabe", "") == "true",
                "welle": welle,
                "welle_frei": _wellen_freigabe(wurzel, welle, wellen_cache)
                if welle
                else True,
            }
        )
    return ergebnis


def _ungelesene_postfaecher(wurzel) -> dict:
    ergebnis = {}
    verzeichnis = Path(wurzel) / "sessions"
    if not verzeichnis.is_dir():
        return ergebnis
    for inbox in sorted(verzeichnis.glob("*/inbox")):
        if not inbox.is_dir():
            continue
        anzahl = len(list(inbox.glob("*.json")))
        if anzahl:
            ergebnis[inbox.parent.name] = anzahl
    return ergebnis


def _git_log(wurzel, anzahl: int = 5) -> list:
    repo = Path(wurzel).parent
    try:
        lauf = subprocess.run(
            ["git", "-C", str(repo), "log", f"-{anzahl}", "--oneline"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return ["(git nicht verfügbar)"]
    if lauf.returncode != 0:
        return ["(kein Git-Repository)"]
    zeilen = [zeile for zeile in lauf.stdout.splitlines() if zeile.strip()]
    return zeilen or ["(keine Commits)"]


def _tagesplan_bericht(wurzel):
    """Tagesplan-Bericht des Nachbarwerkzeugs; nie eine Exception nach oben."""
    try:
        return tagesplan.pruefe(wurzel)
    except Exception:
        return None


def _tagesplan_zeilen(wurzel, zeit) -> list[str]:
    """Kompakter Tagesplan-Kopf für die Übersicht (fehlend/veraltet/fehlerhaft)."""
    bericht = _tagesplan_bericht(wurzel)
    if bericht is None:
        return ["Tagesplan: 1 Befund – tagesplan.py pruefen"]
    if not bericht["vorhanden"]:
        return [
            "Tagesplan: fehlt (wissen/sessions/tagesplan.md)",
            "Warnung: Tagesplan fehlt (wissen/sessions/tagesplan.md)",
        ]
    if bericht["fehler"]:
        anzahl = len(bericht["fehler"])
        wort = "Befund" if anzahl == 1 else "Befunde"
        return [f"Tagesplan: {anzahl} {wort} – tagesplan.py pruefen"]

    stand = bericht.get("stand")
    anzahl = bericht.get("anzahl", 0)
    wort = "Schritt" if anzahl == 1 else "Schritte"
    pfad = bericht.get("datei") or tagesplan.PLAN_PFAD.as_posix()
    zeilen = [f"Tagesplan: {pfad} · Stand {stand or '—'} · {anzahl} {wort}"]

    naechster = bericht.get("naechster")
    if naechster:
        schritt = naechster.get("schritt") or "—"
        zeilen.append(f"  Nächster: Nr {naechster['nr']} – {schritt}")
    else:
        zeilen.append("  Nächster: kein offener Schritt")

    parallel = bericht.get("parallel") or []
    if parallel:
        zeilen.append("  Parallel: " + ", ".join(f"Nr {nr}" for nr in parallel))
    else:
        zeilen.append("  Parallel: —")

    blockiert = bericht.get("blockiert") or []
    if blockiert:
        teile = [
            f"Nr {eintrag['nr']} ({eintrag.get('grund') or '—'})"
            for eintrag in blockiert
        ]
        zeilen.append("  Blockiert: " + ", ".join(teile))
    else:
        zeilen.append("  Blockiert: —")

    heute = zeit.date().isoformat() if isinstance(zeit, datetime) else str(zeit)
    if stand and stand != heute:
        zeilen.append(f"Warnung: Stand {stand} ist älter als heute")
    return zeilen


def erzeuge_uebersicht(wurzel, jetzt=None, probe=None) -> str:
    """Kompakte Übersicht: Aktivität, Sessions, Aufgaben, Freigaben, Postfach, Git.

    Die Log-Größen zeigen die aktiven Teile von Projekt-, Entscheidungs- und
    Session-Log (``kandidat``, rein lesend). Archivteile werden bewusst nicht
    aufgeführt: Sie stehen in ihren Monatsordnern und wachsen nur beim
    Archivieren, nicht im Tagesbetrieb.
    """
    wurzel = Path(wurzel)
    jetzt = jetzt or session.jetzt()
    zeilen = ["# Tagesstart-Übersicht", ""]

    zeilen.append(f"Letzte Aktivität: {_letzte_zeile(wurzel / 'log.md') or '–'}")
    zeilen.append(
        f"Letzte Session-Aktivität: "
        f"{_letzte_zeile(wurzel / 'sessions' / SESSION_LOG, nur_eintraege=True) or '–'}"
    )
    zeilen += _tagesplan_zeilen(wurzel, jetzt)
    zeilen.append("")
    zeilen.append(
        "Log-Größen "
        f"(Vorwarnung ab {log_rotation.VORWARNUNG_BYTES // 1024} KiB, "
        f"Hartgrenze ab {log_rotation.HARTE_GRENZE_BYTES // 1024} KiB):"
    )
    for relativ in UEBERSICHT_LOGS:
        name = Path(relativ).as_posix()
        teile = _aktive_log_teile(wurzel / relativ)
        if not teile:
            zeilen.append(f"- {name}: fehlt")
            continue
        for teil in teile:
            try:
                groesse = _kib(teil.stat().st_size)
            except OSError:
                zeilen.append(f"- {relativer_pfad(wurzel, teil)}: fehlt")
                continue
            warnung = log_rotation.kandidat(teil)
            if warnung is None:
                zeilen.append(f"- {relativer_pfad(wurzel, teil)}: {groesse} – ok")
                continue
            stufe = "Hartgrenze" if warnung["stufe"] == "hartgrenze" else "Vorwarnung"
            zeilen.append(
                f"- {relativer_pfad(wurzel, teil)}: {groesse}, "
                f"{warnung['eintraege']} Einträge – {stufe}"
            )
    zeilen.append("")

    laufend = []
    wartend = []
    for eintrag in lade_registry_eintraege(wurzel):
        name = eintrag.get("name") or f"s{eintrag.get('id')}"
        for sperre in eintrag.get("sperren") or []:
            aufgabe = str(sperre).removeprefix("aufgabe:")
            laufend.append(f"{name} ({eintrag.get('id')}) – Aufgabe {aufgabe}")
        if eintrag.get("status") == session.STATUS_WARTET:
            wartend.append(
                f"{name} ({eintrag.get('id')}), seit {eintrag.get('wartet_seit', '?')}"
            )
    zeilen.append(f"Laufende Arbeiten: {len(laufend)}")
    zeilen += [f"- {eintrag}" for eintrag in laufend]
    zeilen.append(f"Untätig markiert: {len(wartend)}")
    zeilen += [f"- {eintrag}" for eintrag in wartend]
    zeilen.append("")

    aufgaben = _lade_aufgaben(wurzel)
    offen = [a for a in aufgaben if a["status"] not in FERTIG_STATUS]
    fertig = [a for a in aufgaben if a["status"] in FERTIG_STATUS]
    zeilen.append(f"Aufgaben: {len(offen)} offen, {len(fertig)} fertig")
    for aufgabe in offen:
        zeilen.append(
            f"- {aufgabe['kennung'] or aufgabe['datei']}: {aufgabe['status']}"
        )
    wartet_freigabe = [
        a
        for a in offen
        if not a["aufgabe_frei"] or (a["welle"] and not a["welle_frei"])
    ]
    zeilen.append(f"Wartet auf Freigabe: {len(wartet_freigabe)}")
    for aufgabe in wartet_freigabe:
        gruende = []
        if not aufgabe["aufgabe_frei"]:
            gruende.append("Aufgabe")
        if aufgabe["welle"] and not aufgabe["welle_frei"]:
            gruende.append(f"Welle {aufgabe['welle']}")
        zeilen.append(
            f"- {aufgabe['kennung'] or aufgabe['datei']} ({', '.join(gruende)})"
        )
    zeilen.append("")

    ungelesen = _ungelesene_postfaecher(wurzel)
    zeilen.append(f"Ungelesene Nachrichten: {sum(ungelesen.values())}")
    zeilen += [f"- {session_id}: {anzahl}" for session_id, anzahl in ungelesen.items()]
    zeilen.append("")
    zeilen.append("Git:")
    zeilen += [f"- {zeile}" for zeile in _git_log(wurzel)]
    return "\n".join(zeilen) + "\n"


# --- Startprompts -----------------------------------------------------------


def session_name(titel) -> str:
    """Anzeigename nach Schema ``<A-NN> – <Kurztitel>``."""
    text = str(titel or "").strip()
    if ":" not in text:
        return text
    kennung, rest = text.split(":", 1)
    kurz = rest.strip()
    for trenner in (",", "(", " – ", " - ", " und "):
        kurz = kurz.split(trenner, 1)[0]
    kurz = kurz.strip()
    if len(kurz) > 40:
        kurz = kurz[:39].rstrip() + "…"
    return f"{kennung.strip()} – {kurz}" if kurz else kennung.strip()


def startprompt(name, aufgabe=None, welle=None, verzeichnis=None) -> str:
    """Kopierbarer Startprompt für Master- oder Worker-Sessions."""
    ort = verzeichnis or "."
    zeilen = [
        f"Startprompt „{name}“",
        "",
        f"Du bist die Session „{name}“. Arbeitsverzeichnis: {ort}.",
        "",
        "Suchweg (verbindlich): Codefragen über den Code-Graphen"
        " (graphify query|def|outline, nach Änderungen graphify update .),"
        " Wissensfragen über QMD (python3 tools/qmd_wissen.py suche|frage),"
        " rg nur als Fallback. Im Abschlussbericht eine Zeile „Suchweg: …“ nennen.",
        "",
    ]
    if aufgabe is None:
        zeilen += [
            f'1. Registriere dich: python3 tools/session.py start --rolle PM --name "{name}"',
            "2. Tagesstart ausführen: python3 tools/tagesstart.py",
            "3. App-URL setzen: python3 tools/tagesstart.py --url <Basis-URL>",
            "4. Verteile Aufgaben nur nach Freigabe (Aufgabe UND Welle) und pflege task_status/phase/aktuell.",
            "5. Postfach nach jedem Rundenwechsel: python3 tools/session.py postfach lesen",
            "6. Berichtskette: alle Sessions → Master → Projektleitung; Telegram nur bei Handlungsbedarf, einzeln mit Datei-Link.",
        ]
    else:
        gate = "Freigabe-Gate: Aufgabe freigabe: true"
        if welle:
            gate += f" UND Welle {welle} freigegeben"
        gate += (
            ". Fehlt eine Freigabe: per Postfach an den Master melden"
            " und nichts umsetzen."
        )
        zeilen += [
            f'1. Registriere dich: python3 tools/session.py start --rolle coder --name "{name}"',
            f"2. Claime die Aufgabe: python3 tools/session.py claim {aufgabe}",
            f"3. Lies wissen/aufgaben/{aufgabe}.md vollständig (Ziel, Entscheidungen, AKs, Testfälle).",
            f"4. {gate}",
            "5. Postfach nach jedem Rundenwechsel: python3 tools/session.py postfach lesen",
            "6. Berichte an den Master: erledigt | blockiert | Rückfrage – kurz mit Belegen (Dateien, Tests).",
            f'7. Vor Abschluss: fokussierte Tests grün, Doku aktualisiert, lokal committed; Gesamtlauf und Push macht der Master; dann python3 tools/session.py release {aufgabe} --ergebnis "..."',
        ]
    return "\n".join(zeilen) + "\n"


def _tagesplan_prompt(wurzel) -> str:
    """Tagesplan-Abschnitt für den Master-Prompt; leer ohne gültigen Plan."""
    bericht = _tagesplan_bericht(wurzel)
    if bericht is None or not bericht.get("vorhanden") or bericht.get("fehler"):
        return ""
    pfad = bericht.get("datei") or tagesplan.PLAN_PFAD.as_posix()
    stand = bericht.get("stand") or "—"
    naechster = bericht.get("naechster")
    if naechster:
        schritt = f"Nr {naechster['nr']} – {naechster.get('schritt') or '—'}"
    else:
        schritt = "kein offener Schritt"
    return "\n".join(
        [
            "Tagesplan:",
            f"- Pfad: {pfad}",
            f"- Stand: {stand}",
            f"- Nächster Schritt: {schritt}",
        ]
    )


def benoetigte_prompts(wurzel, jetzt=None, probe=None) -> list:
    """Startprompts für den Master und freigegebene, ungesperrte offene Aufgaben."""
    import session_abgleich

    wurzel = Path(wurzel)
    zeit = jetzt or session.jetzt()
    pruefe = probe or session_abgleich.umgebungsprobe
    gesperrt = set()
    for eintrag in lade_registry_eintraege(wurzel):
        if not session_abgleich.ist_lebendig(eintrag, pruefe, zeit):
            continue
        for sperre in eintrag.get("sperren") or []:
            gesperrt.add(str(sperre).removeprefix("aufgabe:"))

    master_prompt = startprompt(MASTER_NAME)
    tagesplan_abschnitt = _tagesplan_prompt(wurzel)
    if tagesplan_abschnitt:
        master_prompt = master_prompt.rstrip() + "\n\n" + tagesplan_abschnitt + "\n"
    ergebnis = [
        {
            "name": MASTER_NAME,
            "aufgabe": None,
            "prompt": master_prompt,
        }
    ]
    for aufgabe in _lade_aufgaben(wurzel):
        if aufgabe["status"] in FERTIG_STATUS:
            continue
        if not aufgabe["aufgabe_frei"]:
            continue
        if aufgabe["welle"] and not aufgabe["welle_frei"]:
            continue
        if aufgabe["datei"] in gesperrt:
            continue
        name = session_name(aufgabe["titel"])
        ergebnis.append(
            {
                "name": name,
                "aufgabe": aufgabe["datei"],
                "prompt": startprompt(
                    name, aufgabe["datei"], aufgabe["welle"] or None
                ),
            }
        )
    return ergebnis


# --- Startprozedur und CLI --------------------------------------------------


def fuehre_aus(
    wurzel,
    jetzt=None,
    probe=None,
    eigene_id=None,
    rotation: bool = True,
    bereinigung: bool = True,
    stichtag=None,
    bericht=None,
    index: bool = True,
) -> str:
    """Führt die Startprozedur aus und liefert die Ausgabe (Übersicht + Prompts).

    ``stichtag`` (``--rotieren-bis``) schaltet das Archivieren der Wissens-Logs
    scharf; ohne Stichtag bleibt es beim Trockenlauf mit dem Vormonatsletzten
    als Vorschau-Stichtag. Der mechanische Split der Wissens-Logs läuft immer.
    ``rotation`` betrifft nur das Session-Log. Wurde mindestens eine Logdatei
    geschrieben, wird der QMD-Index einmal je Lauf über den Nachbarn
    ``qmd_wissen.py`` aufgefrischt (best effort, abschaltbar mit ``index=False``
    bzw. ``--kein-index``). ``bericht`` wird mit ``fehler`` (Anzahl
    fehlgeschlagener Schreib- und Entfernversuche) und ``geschrieben``
    (mindestens eine Logdatei geschrieben) gefüllt; der Exitcode folgt daraus.
    Ein ungültiger Stichtag wird vor jedem Schreiben als
    :class:`TagesstartFehler` gemeldet (CLI: Exit 2).
    """
    if stichtag is not None:
        stichtag = _stichtag_iso(stichtag)
    wurzel = Path(wurzel)
    zeit = jetzt or session.jetzt()
    logs = wurzel / "sessions" / LOGS_UNTERVERZEICHNIS
    tageslog = logs / f"{_datum_text(zeit)}-tagesstart.md"
    status = bericht if bericht is not None else {}
    status.setdefault("fehler", 0)
    status.setdefault("geschrieben", False)

    if rotation:
        session_log = wurzel / "sessions" / SESSION_LOG
        archiv = rotiere_log(session_log, logs, zeit)
        if archiv:
            session_log.write_text(SESSION_LOG_KOPF, encoding="utf-8")
            log_zeile(tageslog, f"Session-Log rotiert nach {archiv.name}", zeit)
    if bereinigung:
        ergebnis = bereinige_sessions(wurzel, zeit, probe, eigene_id)
        log_zeile(
            tageslog,
            f"Bereinigung: {ergebnis['entfernt']} entfernt, "
            f"{ergebnis['markiert']} markiert",
            zeit,
        )

    zeilen = _rotiere_wissens_logs(wurzel, zeit, stichtag, tageslog, status)
    if index and status["geschrieben"]:
        zeilen += _index_zeilen(wurzel, zeit, tageslog)

    teile = [erzeuge_uebersicht(wurzel, zeit, probe), ""]
    teile += zeilen
    teile += ["", "# Startprompts"]
    for eintrag in benoetigte_prompts(wurzel, zeit, probe):
        teile += ["", eintrag["prompt"].rstrip()]
    return "\n".join(teile) + "\n"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tagesstart: Logs auswerten, Sessions bereinigen, Prompts, App-URL.",
    )
    parser.add_argument(
        "--bundle",
        metavar="PFAD",
        help="OKF-Bundle (Default: wissen/ im CWD oder darüber)",
    )
    parser.add_argument(
        "--config",
        metavar="PFAD",
        help="config.json (Default: /content/config.json, sonst ./config.json)",
    )
    parser.add_argument(
        "--url",
        metavar="URL",
        help="App-URL setzen (nur app_url ändern, sonst nichts tun)",
    )
    parser.add_argument(
        "--uebersicht", action="store_true", help="nur die Übersicht ausgeben"
    )
    parser.add_argument(
        "--prompts", action="store_true", help="nur die Startprompts ausgeben"
    )
    parser.add_argument(
        "--keine-rotation", action="store_true", help="Session-Log nicht rotieren"
    )
    parser.add_argument(
        "--keine-bereinigung", action="store_true", help="Sessions nicht bereinigen"
    )
    parser.add_argument(
        "--rotieren-bis",
        metavar="YYYY-MM-DD",
        help="Wissens-Logs bis zu diesem Stichtag archivieren "
        "(Default: Trockenlauf-Bericht, nichts wird geschrieben)",
    )
    parser.add_argument(
        "--kein-index",
        action="store_true",
        help="QMD-Index nach Log-Schreibvorgängen nicht aktualisieren",
    )
    return parser


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    stichtag = None
    if args.rotieren_bis is not None:
        try:
            stichtag = _stichtag_iso(args.rotieren_bis)
        except TagesstartFehler as fehler:
            print(f"Fehler: {fehler}", file=sys.stderr)
            return 2
    config_pfad = Path(args.config) if args.config else standard_config_pfad()

    if args.url:
        daten = setze_app_url(config_pfad, args.url)
        print(f"App-URL gesetzt: {daten['app_url']} ({config_pfad})")
        return 0

    try:
        wurzel = Path(args.bundle) if args.bundle else session.bundle_root()
    except session.SessionFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 2
    if args.bundle:
        os.environ["BUNDLE_ROOT"] = str(wurzel.resolve())

    try:
        eigene_id = session.ermittle_session_id(None)
    except session.SessionFehler:
        eigene_id = None

    if args.uebersicht:
        print(erzeuge_uebersicht(wurzel), end="")
        return 0
    if args.prompts:
        for eintrag in benoetigte_prompts(wurzel):
            print(eintrag["prompt"])
        return 0

    bericht = {}
    try:
        text = fuehre_aus(
            wurzel,
            eigene_id=eigene_id,
            rotation=not args.keine_rotation,
            bereinigung=not args.keine_bereinigung,
            stichtag=stichtag,
            bericht=bericht,
            index=not args.kein_index,
        )
    except session.SessionFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 2
    print(text, end="")
    daten = lade_json(config_pfad)
    if daten.get("app_url"):
        print(f"App-URL: {daten['app_url']}")
    return 1 if bericht.get("fehler") else 0


if __name__ == "__main__":
    sys.exit(main())
