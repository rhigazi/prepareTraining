#!/usr/bin/env python3
"""Projektlokale QMD-Wissenssuche für das pmTool.

Das Werkzeug kapselt die QMD-CLI (https://github.com/tobi/qmd) für das
OKF-Bundle ``wissen/``. Es legt eine projektlokale Konfiguration unter
``.qmd/index.yml`` an, hält den Index aktuell und reicht Suchbefehle an QMD
weiter. QMD bleibt optional: Fehlt die CLI, wird die Konfiguration trotzdem
vorbereitet und ein klarer Hinweis ausgegeben.

Vor ``suche``/``frage`` wird ein vorhandener, veralteter Index automatisch
aktualisiert; abschaltbar mit ``--kein-update`` oder ``QMD_AUTO_UPDATE=0``.
Auf CPU-Umgebungen läuft ``frage`` mit ``--no-rerank`` (RRF statt
LLM-Reranking); fehlt das Reranker-Modell im QMD-Cache, ergänzt der Wrapper
das Flag automatisch mit einer Warnung auf stderr.

Aufrufe (Auszug)::

    python3 tools/qmd_wissen.py setup
    python3 tools/qmd_wissen.py suche "Wellen Freigabe" -n 8
    python3 tools/qmd_wissen.py frage $'intent: ...\\nlex: ...\\nvec: ...'
    python3 tools/qmd_wissen.py hole "#abc123:120:40"
    python3 tools/qmd_wissen.py hole "entscheidungen/log.md" --eintrag 2026-12-12-titel
    python3 tools/qmd_wissen.py mehr "aufgaben/a2*.md" --format md
    python3 tools/qmd_wissen.py aktualisieren
    python3 tools/qmd_wissen.py status

``hole --eintrag ANKER`` liest den Abschnitt direkt aus der Datei, wenn der
Dokumentbezug unter dem Projekt liegt (QMD muss dafür nicht installiert sein);
sonst löst ``qmd get --full-path`` den Bezug auf. Die Anker werden – wie in der
Eintragsliste der App (``projekt.js``) – aus den H2-Überschriften vergeben;
H1/H3 können die Nummerierung nur bei gleichem Slug verschieben (A38). Mit
``--json`` gilt das Schema ``{"dokument", "eintrag", "inhalt"}``.

Exit-Codes: 0 bei Erfolg, 1 bei einem QMD-/Projektfehler, 2 wenn QMD nicht
installiert ist. Die Konfiguration ist generiert und gehört nicht ins Repo
(``.qmd/`` steht in ``.gitignore``).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WISSEN_ORDNER = "wissen"
COLLECTION = "wissen"
CONFIG_REL = Path(".qmd") / "index.yml"
INDEX_REL = Path(".qmd") / "index.sqlite"
STAND_REL = Path(".qmd") / ".stand.json"
DEFAULT_EMBED_TIMEOUT = 3600

# Grenzen für `hole --eintrag`: H2-Überschriften außerhalb von Codezäunen.
CODEZAUN = "```"
H2_MUSTER = re.compile(r"^##\s+(?P<titel>.+)$")

# Pfadpräfix im Bundle → Beschreibung für QMD. Der längste passende Präfix
# gewinnt; die Beschreibungen helfen dem Reranker, die richtige Datei zu wählen.
KONTEXTE = {
    "/": (
        "OKF-Wissensdatenbank des pmTool: Einstieg, Features, Log und "
        "Projektstand. Markdown mit YAML-Frontmatter."
    ),
    "/aufgaben": (
        "Aufgaben mit Kennung A<N> bzw. A<xxx>.<uuu>: Ziel, Status, Phase, "
        "Freigabe, Akzeptanzkriterien, Ergebnisprotokoll."
    ),
    "/features": "Feature-Konzepte und Feature-Übersicht des pmTool.",
    "/entscheidungen": (
        "Entscheidungslog: getroffene Entscheidungen mit Begründung und "
        "Auswirkung, neueste zuerst."
    ),
    "/projekt": (
        "Projektwissen: Konzept, technische Spezifikation, User Stories, "
        "Phasenmodell, Planung."
    ),
    "/wellen": "Umsetzungswellen mit Status, Freigabe und zugeordneten Aufgaben.",
}


class QmdError(Exception):
    """Basisfehler; die Meldung ist für die CLI-Ausgabe gedacht."""


class QmdNichtInstalliert(QmdError):
    """Die QMD-CLI wurde nicht gefunden."""


def finde_projekt(start: Path | str | None = None) -> Path:
    """Findet die Projektwurzel über ``wissen/index.md``.

    Ist ``start`` explizit angegeben (``--projekt``), wird ausschließlich
    dieser Pfad samt Elternkette durchsucht; ein fehlendes ``wissen/index.md``
    führt zu einem Fehler (kein Rückfall auf cwd oder Skriptverzeichnis).
    Ohne Startpunkt wird zuerst im aktuellen Verzeichnis und dann neben diesem
    Skript (aufwärts) gesucht. So funktioniert der Aufruf sowohl aus dem
    Projektroot als auch aus ``tools/`` bzw. ``definitions/tools/``.
    """
    if start:
        startpunkt = Path(start).expanduser().resolve()
        if startpunkt.is_file():
            startpunkt = startpunkt.parent
        for kandidat in (startpunkt, *startpunkt.parents):
            if (kandidat / WISSEN_ORDNER / "index.md").is_file():
                return kandidat
        raise QmdError(
            f"Am angegebenen Pfad fehlt {WISSEN_ORDNER}/index.md: {startpunkt} — "
            "bitte eine vorhandene Projektwurzel angeben."
        )

    for startpunkt in (Path.cwd().resolve(), Path(__file__).resolve().parent):
        for kandidat in (startpunkt, *startpunkt.parents):
            if (kandidat / WISSEN_ORDNER / "index.md").is_file():
                return kandidat
    raise QmdError(
        "Projektwurzel mit wissen/index.md nicht gefunden — bitte aus dem "
        "Projektordner starten oder --projekt <pfad> angeben."
    )


def _qmd_kandidaten(projekt: Path) -> list[Path]:
    """Lokale QMD-Installationen, die der Wrapper kennt."""
    return [
        projekt / ".qmd" / "qmd",
        projekt / ".qmd" / "runtime" / "node_modules" / ".bin" / "qmd",
        projekt / "tools" / "qmd-repo" / "node_modules" / ".bin" / "qmd",
        Path.home() / ".bun" / "bin" / "qmd",
    ]


def finde_qmd(projekt: Path) -> str:
    """Liefert den QMD-Pfad oder wirft :class:`QmdNichtInstalliert`."""
    env = os.environ.get("QMD_BIN", "").strip()
    if env:
        kandidat = Path(env).expanduser()
        if kandidat.is_file() and os.access(kandidat, os.X_OK):
            return str(kandidat)
        gefunden = shutil.which(env)
        if gefunden:
            return gefunden
        raise QmdNichtInstalliert(
            f"QMD_BIN zeigt auf kein ausführbares Programm: {env}"
        )

    for kandidat in _qmd_kandidaten(projekt):
        if kandidat.is_file() and os.access(kandidat, os.X_OK):
            return str(kandidat)

    gefunden = shutil.which("qmd")
    if gefunden:
        return gefunden

    raise QmdNichtInstalliert(
        "QMD ist nicht installiert. Einmalig einrichten mit "
        "`bash tools/qmd_setup.sh .` (oder global: "
        "`npm install -g @tobilu/qmd`, Node >= 22). "
        "Fallback ohne QMD: `rg -n \"<begriff>\" wissen/`."
    )


def _md_dateien(projekt: Path) -> list[Path]:
    """Alle Markdown-Dateien unter ``wissen/``."""
    wissen = projekt / WISSEN_ORDNER
    return list(wissen.rglob("*.md")) if wissen.is_dir() else []


def _mtime(datei: Path) -> float:
    """mtime in Sekunden, auf Mikrosekunden normalisiert (stabil vergleichbar)."""
    return round(datei.stat().st_mtime_ns / 1_000_000_000, 6)


def _stand(projekt: Path) -> tuple[int, float]:
    """Anzahl und neueste mtime aller ``wissen/**/*.md``."""
    dateien = _md_dateien(projekt)
    if not dateien:
        return 0, 0.0
    return len(dateien), max(_mtime(datei) for datei in dateien)


def _stand_lesen(projekt: Path) -> tuple[int, float] | None:
    """Zuletzt festgehaltener Stand oder ``None``, wenn er fehlt/unlesbar ist."""
    pfad = projekt / STAND_REL
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        return int(daten["anzahl"]), float(daten["neueste_mtime"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _stand_schreiben(projekt: Path) -> None:
    """Hält den aktuellen Stand von ``wissen/`` in ``.qmd/.stand.json`` fest."""
    anzahl, neueste = _stand(projekt)
    pfad = projekt / STAND_REL
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps({"anzahl": anzahl, "neueste_mtime": neueste}) + "\n",
        encoding="utf-8",
    )


def index_veraltet(projekt: Path) -> bool:
    """True, wenn der Index gegenüber ``wissen/`` veraltet (oder unbekannt) ist."""
    gespeichert = _stand_lesen(projekt)
    return gespeichert is None or gespeichert != _stand(projekt)


def _yaml(text: str) -> str:
    """Gibt einen YAML-tauglichen double-quoted Skalar aus (JSON ist YAML-Teilmenge)."""
    return json.dumps(text, ensure_ascii=False)


def config_text(projekt: Path) -> str:
    """Erzeugt die projektlokale ``.qmd/index.yml`` für das Bundle ``wissen/``."""
    wissen = (projekt / WISSEN_ORDNER).resolve()
    zeilen = [
        "# Projektlokaler QMD-Index für das pmTool.",
        "# Generiert von tools/qmd_wissen.py — nicht committen, nicht manuell pflegen.",
        f"global_context: {_yaml('OKF-Wissensdatenbank des pmTool: Projektstand, Aufgaben, Entscheidungen, Features, Wellen.')}",
        "collections:",
        f"  {COLLECTION}:",
        f"    path: {_yaml(str(wissen))}",
        '    pattern: "**/*.md"',
        "    context:",
    ]
    for praefix, beschreibung in KONTEXTE.items():
        zeilen.append(f"      {_yaml(praefix)}: {_yaml(beschreibung)}")
    return "\n".join(zeilen) + "\n"


def _gitignore_ergaenzen(projekt: Path) -> None:
    """Trägt den generierten QMD-Index in ``.gitignore`` ein (idempotent)."""
    pfad = projekt / ".gitignore"
    inhalt = pfad.read_text(encoding="utf-8") if pfad.is_file() else ""
    vorhandene_zeilen = {zeile.strip() for zeile in inhalt.splitlines()}
    fehlend = [eintrag for eintrag in (".qmd/", "tools/qmd-repo/") if eintrag not in vorhandene_zeilen]
    if not fehlend:
        return
    with pfad.open("a", encoding="utf-8") as datei:
        if inhalt and not inhalt.endswith("\n"):
            datei.write("\n")
        if "# QMD-Index (projektlokal, generiert)" not in vorhandene_zeilen:
            datei.write("\n# QMD-Index (projektlokal, generiert)\n")
        for eintrag in fehlend:
            datei.write(eintrag + "\n")


def schreibe_config(projekt: Path, force: bool = False) -> Path:
    """Schreibt die projektlokale QMD-Konfiguration; vorhandene bleibt ohne ``force``."""
    if not (projekt / WISSEN_ORDNER / "index.md").is_file():
        raise QmdError(
            f"Wissensdatenbank fehlt: {projekt / WISSEN_ORDNER / 'index.md'} "
            "ist nicht vorhanden."
        )
    config = projekt / CONFIG_REL
    if config.is_file() and not force:
        print(f"QMD-Konfiguration vorhanden: {config}")
        _gitignore_ergaenzen(projekt)
        return config

    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(config_text(projekt), encoding="utf-8")
    _gitignore_ergaenzen(projekt)
    print(f"QMD-Konfiguration geschrieben: {config}")
    return config


def _embed_timeout() -> int:
    roh = os.environ.get("QMD_EMBED_TIMEOUT", "").strip()
    if not roh:
        return DEFAULT_EMBED_TIMEOUT
    try:
        wert = int(roh)
    except ValueError:
        return DEFAULT_EMBED_TIMEOUT
    return wert if wert > 0 else DEFAULT_EMBED_TIMEOUT


def _qmd_modell_cache_dir() -> Path:
    """Modell-Cache-Verzeichnis der QMD-CLI (``$XDG_CACHE_HOME/qmd/models``)."""
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    basis = Path(xdg).expanduser() if xdg else Path.home() / ".cache"
    return basis / "qmd" / "models"


def _im_modellcache_vorhanden(teilstring: str) -> bool:
    """Prüft case-insensitive, ob eine Cache-Datei ``teilstring`` im Namen trägt."""
    try:
        cache = _qmd_modell_cache_dir()
        if not cache.is_dir():
            return False
        gesucht = teilstring.lower()
        return any(
            gesucht in pfad.name.lower()
            for pfad in cache.iterdir()
            if pfad.is_file() and pfad.suffix.lower() == ".gguf"
        )
    except (OSError, RuntimeError):
        return False


def _reranker_vorhanden() -> bool:
    """Erkennt, ob das QMD-Reranker-Modell lokal bzw. remote verfügbar ist.

    Wirft nie: Dateisystemfehler gelten als ``False`` (Auto-Fallback greift).
    """
    try:
        modell = os.environ.get("QMD_RERANK_MODEL", "").strip()
        if not modell:
            return _im_modellcache_vorhanden("qwen3-reranker-0.6b-q8_0.gguf")
        if modell.startswith("hf:"):
            basename = modell.rsplit("/", 1)[-1].strip()
            return bool(basename) and _im_modellcache_vorhanden(basename)
        if "://" in modell or modell.startswith("typesafe:"):
            return True
        return Path(modell).expanduser().is_file()
    except (OSError, RuntimeError):
        return False


def _starte(
    projekt: Path,
    argumente: list[str],
    timeout: int | None = None,
    erfassen: bool = False,
) -> subprocess.CompletedProcess:
    """Führt QMD im Projektroot aus; ``erfassen`` sammelt die Ausgabe statt sie durchzureichen."""
    qmd = finde_qmd(projekt)
    befehl = [qmd, *argumente]
    print(f"→ qmd {' '.join(argumente)}", file=sys.stderr, flush=True)
    try:
        return subprocess.run(
            befehl,
            cwd=str(projekt),
            timeout=timeout,
            check=False,
            capture_output=erfassen,
            text=erfassen,
        )
    except FileNotFoundError as fehler:
        raise QmdNichtInstalliert(f"QMD nicht ausführbar: {qmd}") from fehler
    except PermissionError as fehler:
        raise QmdError(f"QMD ist nicht ausführbar: {qmd}") from fehler
    except subprocess.TimeoutExpired as fehler:
        raise QmdError(
            f"QMD-Befehl nach {timeout} Sekunden abgebrochen: {' '.join(argumente)}"
        ) from fehler


def _pruefe(ergebnis: subprocess.CompletedProcess, argumente: list[str]) -> None:
    """Übersetzt einen QMD-Fehlerexit in einen ``QmdError``."""
    if ergebnis.returncode != 0:
        raise QmdError(
            f"QMD-Befehl fehlgeschlagen (Exit {ergebnis.returncode}): "
            f"{' '.join(argumente)}"
        )


def _run(projekt: Path, argumente: list[str], timeout: int | None = None) -> None:
    """Führt QMD im Projektroot aus und reicht die Ausgabe unverändert durch."""
    _pruefe(_starte(projekt, argumente, timeout=timeout), argumente)


def _dokument_pfad(projekt: Path, dokument: str) -> Path:
    """Löst einen Dokumentbezug (Pfad, ``qmd://``-URI, ``#docid``) zur Datei auf."""
    argumente = ["get", dokument, "--full-path"]
    ergebnis = _starte(projekt, argumente, erfassen=True)
    _pruefe(ergebnis, argumente)
    # QMD gibt mit ``--full-path`` den Pfad in der ersten Zeile aus.
    angabe = (ergebnis.stdout or "").splitlines()
    pfad = Path(angabe[0].strip()) if angabe else Path()
    if not pfad.name:
        raise QmdError(f"QMD liefert keinen Dateipfad für {dokument}")
    return pfad if pfad.is_absolute() else projekt / pfad


def _lokale_dokumentdatei(projekt: Path, dokument: str) -> Path | None:
    """Löst ``dokument`` ohne QMD direkt auf einen Pfad unter dem Projekt auf.

    Nur einfache Pfade (relativ zum Projekt oder absolut innerhalb davon) werden
    bedient; ``qmd://``-URIs und ``#docid``-Bezüge liefern ``None`` und bleiben
    Sache der QMD-CLI. Ein Bezug außerhalb des Projekts ist ein Fehler, damit
    ``hole --eintrag`` keine fremden Dateien liest.
    """
    if "://" in dokument or dokument.startswith("#"):
        return None
    kandidat = Path(dokument).expanduser()
    if not kandidat.is_absolute():
        kandidat = projekt / kandidat
    kandidat = kandidat.resolve()
    if not kandidat.is_relative_to(projekt.resolve()):
        raise QmdError(f"Dokument liegt außerhalb des Projekts: {dokument}")
    return kandidat if kandidat.exists() else None


def _ohne_leerzeilen(text: str) -> str:
    """Entfernt Leerzeilen am Ende; der Text endet mit genau einem Zeilenumbruch."""
    zeilen = text.splitlines(keepends=True)
    while zeilen and not zeilen[-1].strip():
        zeilen.pop()
    ergebnis = "".join(zeilen)
    if not ergebnis.endswith("\n"):
        ergebnis += "\n"
    return ergebnis


def _anker_vergabe():
    """Anker-Vergabe für ein Dokument – A38-Spiegel aus ``log_rotation``.

    Der Import bleibt lokal: ``setup``/``update`` laufen schon beim Verteilen der
    Werkzeuge im Ziel und dürfen dort keine ``__pycache__``-Artefakte anlegen.
    """
    import log_rotation

    return log_rotation.erstelle_anker_vergabe()


def _h2_abschnitte(text: str) -> list[tuple[str, str]]:
    """Zerlegt Markdown in H2-Abschnitte samt A38-Anker (Überschrift + Rumpf).

    Ein Abschnitt reicht bis zur nächsten H2 (oder bis zum Dateiende); Zeilen in
    Codezäunen gelten nicht als Überschrift. Die Anker entstehen in
    Dateireihenfolge über alle H2, gleiche Titel werden ``-2``, ``-3`` … (A38).
    """
    zeilen = text.splitlines(keepends=True)
    vergib = _anker_vergabe()
    ueberschriften: list[tuple[str, int]] = []
    im_zaun = False
    for nummer, zeile in enumerate(zeilen):
        geprueft = zeile.strip()
        if geprueft.startswith(CODEZAUN):
            im_zaun = not im_zaun
            continue
        treffer = None if im_zaun else H2_MUSTER.match(geprueft)
        if treffer:
            ueberschriften.append((vergib(treffer.group("titel")), nummer))

    abschnitte = []
    for stelle, (anker, start) in enumerate(ueberschriften):
        ende = (
            ueberschriften[stelle + 1][1]
            if stelle + 1 < len(ueberschriften)
            else len(zeilen)
        )
        abschnitte.append((anker, _ohne_leerzeilen("".join(zeilen[start:ende]))))
    return abschnitte


def _hole_eintrag(projekt: Path, dokument: str, anker: str, als_json: bool) -> int:
    """Gibt ausschließlich den H2-Abschnitt mit dem A38-Anker aus.

    Der Anker wird ohne ``#``-Präfix und ohne Beachtung der Groß-/Kleinschreibung
    verglichen. Die Datei wird direkt gelesen, wenn ``dokument`` unter dem Projekt
    liegt; sonst löst ``qmd get --full-path`` den Bezug auf. Ein unbekannter Anker
    ist ein Fehler (Exit 1) – es gibt bewusst keinen Rückfall auf das ganze
    Dokument.
    """
    gesucht = anker.strip().lstrip("#").lower()
    pfad = _lokale_dokumentdatei(projekt, dokument) or _dokument_pfad(projekt, dokument)
    try:
        with pfad.open(encoding="utf-8", newline="") as datei:
            text = datei.read()
    except UnicodeDecodeError as fehler:
        raise QmdError(f"Dokument ist nicht UTF-8-kodiert: {pfad}") from fehler
    except OSError as fehler:
        raise QmdError(f"Dokument nicht lesbar: {pfad} ({fehler})") from fehler
    abschnitte = dict(_h2_abschnitte(text))
    if gesucht not in abschnitte:
        raise QmdError(
            f"Anker '{gesucht}' nicht gefunden in {dokument} "
            f"({len(abschnitte)} H2-Abschnitte). Anker entstehen aus den "
            "H2-Überschriften (A38); ohne --eintrag liest `hole` das ganze Dokument."
        )

    abschnitt = abschnitte[gesucht]
    if als_json:
        ausgabe = {"dokument": dokument, "eintrag": gesucht, "inhalt": abschnitt}
        print(json.dumps(ausgabe, ensure_ascii=False, indent=2))
        return 0
    sys.stdout.write(abschnitt)
    return 0


def _auto_update(projekt: Path, aktiv: bool) -> None:
    """Frischt einen vorhandenen, veralteten Index vor der Suche best effort auf.

    Abschaltbar mit ``--kein-update`` (``aktiv=False``) oder ``QMD_AUTO_UPDATE=0``.
    Ein Fehler (z. B. QMD nicht installiert) wird nur gewarnt: Er darf die Suche
    weder verhindern noch ihren Exit-Code beeinflussen.
    """
    if not aktiv or os.environ.get("QMD_AUTO_UPDATE", "").strip() == "0":
        return
    # Ohne Index gibt es nichts aufzufrischen; den bauen `setup` bzw. `update`.
    if not (projekt / INDEX_REL).is_file():
        return
    if not index_veraltet(projekt):
        return
    try:
        _run(projekt, ["update"])
    except QmdError as fehler:
        print(
            f"Warnung: Index-Update fehlgeschlagen ({fehler}); "
            "Suche auf dem bestehenden Index.",
            file=sys.stderr,
        )
        return
    _stand_schreiben(projekt)


def _setup(projekt: Path, embed: bool) -> int:
    """Konfiguration anlegen, Index aktualisieren und optional Embeddings erzeugen."""
    schreibe_config(projekt, force=True)
    try:
        finde_qmd(projekt)
    except QmdNichtInstalliert as fehler:
        print(f"Hinweis: {fehler}", file=sys.stderr)
        print(
            "Die Konfiguration ist vorbereitet; Suche und Index laufen, sobald "
            "QMD installiert ist.",
            file=sys.stderr,
        )
        return 0

    _run(projekt, ["update"])
    _stand_schreiben(projekt)
    if embed:
        print(
            "Erzeuge Embeddings (beim ersten Mal werden lokale Modelle "
            "heruntergeladen, ca. 2 GB).",
            flush=True,
        )
        _run(projekt, ["embed"], timeout=_embed_timeout())
    return 0


def _info(projekt: Path) -> int:
    config = projekt / CONFIG_REL
    index = projekt / INDEX_REL
    try:
        qmd = finde_qmd(projekt)
    except QmdNichtInstalliert:
        qmd = "nicht installiert"
    print(f"Projekt:       {projekt}")
    print(f"Wissen:        {(projekt / WISSEN_ORDNER).resolve()}")
    print(f"QMD:           {qmd}")
    print(f"Konfiguration: {config} ({'vorhanden' if config.is_file() else 'fehlt'})")
    print(f"Index:         {index} ({'vorhanden' if index.is_file() else 'fehlt'})")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Gezielte QMD-Suche in der OKF-Wissensdatenbank des pmTool. "
            "Erst suchen, dann nur die Treffer lesen."
        )
    )
    parser.add_argument(
        "--projekt",
        metavar="PFAD",
        default=None,
        help="Projektwurzel (Standard: über wissen/index.md automatisch finden)",
    )
    unter = parser.add_subparsers(dest="befehl", required=True)

    init = unter.add_parser("init", help="projektlokale .qmd/index.yml anlegen")
    init.add_argument("--force", action="store_true", help="vorhandene Konfiguration überschreiben")

    setup = unter.add_parser("setup", help="Konfiguration anlegen, Index aktualisieren, Embeddings erzeugen")
    setup.add_argument("--no-embed", action="store_true", help="keine Embeddings erzeugen (nur FTS-Index)")

    unter.add_parser("update", help="Index aus wissen/ aktualisieren (ohne Embeddings)")
    embed = unter.add_parser("embed", help="Embeddings für die Vektorsuche erzeugen")
    embed.add_argument("--force", action="store_true", help="alle Chunks neu einbetten (-f)")

    suche = unter.add_parser("suche", help="BM25-/Vektor-Suche starten")
    suche.add_argument("frage", metavar="FRAGE", help="Suchbegriffe oder Frage")
    suche.add_argument(
        "--modus",
        choices=("search", "query", "vsearch"),
        default="search",
        help="search = BM25 (Standard), query = hybrid+rerank, vsearch = semantisch",
    )
    _suche_optionen(suche)

    frage = unter.add_parser("frage", help="hybride QMD-Suche mit Reranking (query)")
    frage.add_argument("frage", metavar="FRAGE", help="query-Text, z. B. mit intent:/lex:/vec:")
    _suche_optionen(frage)

    hole = unter.add_parser("hole", help="Dokument per Pfad oder docid lesen")
    hole.add_argument("dokument", metavar="DOKUMENT", help="Pfad, qmd://-URI oder #docid")
    hole.add_argument("--von", type=int, default=None, metavar="ZEILE", help="Startzeile (1-basiert)")
    hole.add_argument("--zeilen", type=int, default=None, metavar="N", help="maximale Zeilenzahl")
    hole.add_argument("--vollpfad", action="store_true", help="Dateisystempfad statt qmd:// ausgeben")
    hole.add_argument(
        "--eintrag",
        default=None,
        metavar="ANKER",
        help=(
            "nur den H2-Abschnitt mit diesem A38-Anker ausgeben (Anker aus den "
            "H2-Überschriften, wie in der Eintragsliste der App)"
        ),
    )
    hole.add_argument("--json", action="store_true", help="JSON-Ausgabe")

    mehr = unter.add_parser("mehr", help="mehrere Dokumente per Glob/Kommataufzählung lesen")
    mehr.add_argument("muster", metavar="MUSTER", help="Glob oder kommagetrennte Pfade/docids")
    mehr.add_argument("--max-bytes", type=int, default=None, metavar="N", help="Dateien über N Bytes überspringen")
    mehr.add_argument("--zeilen", type=int, default=None, metavar="N", help="maximale Zeilenzahl je Datei")
    mehr.add_argument("--format", choices=("md", "json"), default=None, help="Ausgabeformat")
    mehr.add_argument("--json", action="store_true", help="JSON-Ausgabe (Alias zu --format json)")

    unter.add_parser("status", help="Index-Status und Sammlungen anzeigen")
    unter.add_parser("doctor", help="QMD-Installation diagnostizieren")
    unter.add_parser("info", help="Projekt-, Konfigurations- und QMD-Pfade anzeigen")

    aktualisieren = unter.add_parser("aktualisieren", help="Index aktualisieren und Embeddings erneuern")
    aktualisieren.add_argument("--no-embed", action="store_true", help="nur FTS-Index aktualisieren")

    return parser


def _suche_optionen(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-n", "--limit", type=int, default=None, metavar="N", help="maximale Trefferzahl")
    parser.add_argument("-c", "--collection", action="append", default=[], metavar="NAME", help="Sammlung filtern (mehrfach möglich)")
    parser.add_argument("--json", action="store_true", help="JSON-Ausgabe")
    parser.add_argument("--all", action="store_true", help="alle Treffer ausgeben")
    parser.add_argument("--min-score", type=float, default=None, metavar="WERT", help="Mindestscore 0–1")
    parser.add_argument(
        "--kein-update",
        action="store_true",
        help="kein automatisches Index-Update vor der Suche (auch QMD_AUTO_UPDATE=0)",
    )
    parser.add_argument(
        "--no-rerank",
        action="store_true",
        help="LLM-Reranking auslassen (RRF statt Reranking; nur bei frage/query wirksam)",
    )


def _suche_argumente(
    args: argparse.Namespace, modus: str, no_rerank: bool = False
) -> list[str]:
    argumente = [modus, args.frage]
    if args.limit is not None:
        argumente += ["-n", str(args.limit)]
    for collection in args.collection:
        argumente += ["-c", collection]
    if args.json:
        argumente.append("--json")
    if args.all:
        argumente.append("--all")
    if args.min_score is not None:
        argumente += ["--min-score", str(args.min_score)]
    if no_rerank and modus == "query":
        argumente.append("--no-rerank")
    return argumente


def _dispatch(args: argparse.Namespace) -> int:
    projekt = finde_projekt(args.projekt)

    if args.befehl == "init":
        schreibe_config(projekt, force=args.force)
        return 0
    if args.befehl == "setup":
        return _setup(projekt, embed=not args.no_embed)
    if args.befehl == "update":
        _run(projekt, ["update"])
        _stand_schreiben(projekt)
        return 0
    if args.befehl == "embed":
        argumente = ["embed"] + (["-f"] if args.force else [])
        _run(projekt, argumente, timeout=_embed_timeout())
        return 0
    if args.befehl == "suche":
        _auto_update(projekt, aktiv=not args.kein_update)
        modus = args.modus
        explizit = getattr(args, "no_rerank", False)
        auto = modus == "query" and not explizit and not _reranker_vorhanden()
        effektiv = explizit or auto
        if auto:
            print(
                "Warnung: Reranker-Modell fehlt im QMD-Cache — --no-rerank wird "
                "automatisch ergänzt (RRF-Ranking statt LLM-Reranking).",
                file=sys.stderr,
                flush=True,
            )
        _run(projekt, _suche_argumente(args, modus, no_rerank=effektiv))
        return 0
    if args.befehl == "frage":
        _auto_update(projekt, aktiv=not args.kein_update)
        modus = "query"
        explizit = getattr(args, "no_rerank", False)
        auto = not explizit and not _reranker_vorhanden()
        effektiv = explizit or auto
        if auto:
            print(
                "Warnung: Reranker-Modell fehlt im QMD-Cache — --no-rerank wird "
                "automatisch ergänzt (RRF-Ranking statt LLM-Reranking).",
                file=sys.stderr,
                flush=True,
            )
        _run(projekt, _suche_argumente(args, modus, no_rerank=effektiv))
        return 0
    if args.befehl == "hole":
        if args.eintrag is not None:
            if args.von is not None or args.zeilen is not None:
                raise QmdError("--von/--zeilen sind mit --eintrag nicht kombinierbar")
            if args.vollpfad:
                raise QmdError("--vollpfad ist mit --eintrag nicht kombinierbar")
            return _hole_eintrag(projekt, args.dokument, args.eintrag, als_json=args.json)
        argumente = ["get", args.dokument]
        if args.von is not None:
            argumente += ["--from", str(args.von)]
        if args.zeilen is not None:
            argumente += ["-l", str(args.zeilen)]
        if args.vollpfad:
            argumente.append("--full-path")
        if args.json:
            argumente.append("--json")
        _run(projekt, argumente)
        return 0
    if args.befehl == "mehr":
        argumente = ["multi-get", args.muster]
        if args.max_bytes is not None:
            argumente += ["--max-bytes", str(args.max_bytes)]
        if args.zeilen is not None:
            argumente += ["-l", str(args.zeilen)]
        if args.format is not None:
            argumente += ["--format", args.format]
        if args.json:
            argumente.append("--json")
        _run(projekt, argumente)
        return 0
    if args.befehl == "status":
        _run(projekt, ["status"])
        return 0
    if args.befehl == "doctor":
        _run(projekt, ["doctor"])
        return 0
    if args.befehl == "info":
        return _info(projekt)
    if args.befehl == "aktualisieren":
        _run(projekt, ["update"])
        _stand_schreiben(projekt)
        if not args.no_embed:
            _run(projekt, ["embed"], timeout=_embed_timeout())
        return 0
    raise QmdError(f"Unbekannter Befehl: {args.befehl}")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except QmdNichtInstalliert as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 2
    except QmdError as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
