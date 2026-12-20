#!/usr/bin/env python3
"""Commit-Barriere gegen fremde Datei-Sperren (A51/P4).

Der ``pre-commit``-Hook (``definitions/git-hooks/pre-commit``) ruft dieses
Werkzeug auf. Geprüft werden alle im Index geänderten Dateien gegen die
Datei-Sperren unter ``wissen/aufgaben/.sperren/dateien/``:

- freie Dateien und eigene Sperren passieren (Exit 0),
- eine fremde Sperre einer lebenden Session blockt mit Exit 4 und klarer
  Meldung samt Halter und Aufgabe,
- eine abgelaufene Sperre einer toten Session blockt nicht (der Abgleich
  räumt sie auf),
- ``--force --vermerk TEXT`` überfährt die Barriere im Notfall über den
  Menschen-Kanal und protokolliert den Vermerk im Session-Log.

Aufruf:
    python3 tools/pruefe_sperren.py
    python3 tools/pruefe_sperren.py --force --vermerk "Projektleitung: Notfall"

Der Hook reicht ``PMTOOL_SPERREN_FORCE`` als Vermerk an ``--force`` weiter:
    PMTOOL_SPERREN_FORCE="Projektleitung: Notfall" git commit -m "..."

Exit: 0 frei, 2 Eingabefehler, 4 fremde Sperre, 1 unerwarteter Fehler.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import session  # noqa: E402

EXIT_UNERWARTET = 1


class PruefFehler(RuntimeError):
    """``git`` fehlt oder liefert keine verwertbare Antwort."""


def gestagte_dateien(wurzel: Path | None = None) -> list[str]:
    """Pfade aller im Index geänderten Dateien (projekt-relativ, ohne Rename-Faltung).

    ``--no-renames`` macht Umbenennungen zu Löschen + Hinzufügen, damit beide
    betroffenen Pfade gegen die Sperren geprüft werden. Löschungen zählen mit:
    auch das Entfernen einer fremd gesperrten Datei ist eine Änderung.
    """
    try:
        ergebnis = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--no-renames", "-z"],
            cwd=str(wurzel) if wurzel else None,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as fehler:  # git nicht installiert
        raise PruefFehler(f"git ist nicht aufrufbar: {fehler}") from fehler
    if ergebnis.returncode != 0:
        raise PruefFehler(
            "git diff --cached fehlgeschlagen: "
            + (ergebnis.stderr.strip() or f"Exit {ergebnis.returncode}")
        )
    return [pfad for pfad in ergebnis.stdout.split("\0") if pfad]


def fremde_sperren(
    dateien: list[str],
    session_id: str | None,
    probe=None,
    zeit=None,
) -> list[tuple[str, dict]]:
    """Fremde, wirksame Datei-Sperren zu ``dateien`` als ``(pfad, sperre)``.

    Eigene Sperren (``halter == session_id``) und Sperren ohne wirksame Lease
    (abgelaufen **und** Halter tot) zählen nicht. Die Reihenfolge ist stabil
    (Dateiliste, dann Pfad), damit Meldungen deterministisch sind.
    """
    zeit = zeit or session.jetzt()
    treffer: list[tuple[str, dict]] = []
    gesehen: set[str] = set()
    for datei in dateien:
        pfad_text = session._normalisiere_datei(datei)
        if not pfad_text or pfad_text in gesehen:
            continue
        gesehen.add(pfad_text)
        ziel = session.datei_sperr_pfad(pfad_text)
        if not ziel.exists():
            continue
        sperre = session._lese_sperre(ziel)
        if not sperre:
            continue
        halter = str(sperre.get("halter") or "")
        if halter == session_id:
            continue
        if session._ttl_abgelaufen(sperre, zeit) and not session._halter_lebendig(
            halter, probe
        ):
            continue
        treffer.append((str(sperre.get("pfad") or pfad_text), sperre))
    return treffer


def _meldung(konflikte: list[tuple[str, dict]]) -> str:
    zeilen = ["Commit blockiert — fremde Datei-Sperre(n):"]
    for pfad, sperre in konflikte:
        aufgabe = str(sperre.get("aufgabe") or "").strip() or "ohne Aufgabe"
        zeilen.append(
            f"  - {pfad} ist gesperrt von s{sperre.get('halter', '?')} "
            f"(Aufgabe {aufgabe})."
        )
    zeilen.append(
        "Warte, bis die andere Session freigibt, oder nutze den Menschen-Kanal: "
        'PMTOOL_SPERREN_FORCE="<Vermerk>" git commit ... '
        '(alternativ: python3 tools/pruefe_sperren.py --force --vermerk "<Vermerk>").'
    )
    return "\n".join(zeilen)


def main(argv=None, probe=None, zeit=None) -> int:
    """Prüft den Index; Rückgabe ist der Exit-Code für den Hook."""
    parser = argparse.ArgumentParser(
        description="Commit-Barriere gegen fremde Datei-Sperren (A51/P4)."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Barriere im Notfall überfahren (nur Menschen-Kanal, braucht --vermerk)",
    )
    parser.add_argument(
        "--vermerk",
        default="",
        help="Begründung für --force; landet im Session-Log",
    )
    args = parser.parse_args(argv)
    vermerk = args.vermerk.strip()
    if args.force and not vermerk:
        print(
            "Fehler: --force braucht einen Vermerk "
            '(--vermerk "…", z. B. "Projektleitung: Notfall").',
            file=sys.stderr,
        )
        return session.EXIT_EINGABE

    try:
        session.bundle_root()
    except session.EingabeFehler:
        print(
            "Hinweis: kein wissen/-Bundle gefunden — keine Datei-Sperren zu prüfen.",
            file=sys.stderr,
        )
        return session.EXIT_OK

    try:
        dateien = gestagte_dateien()
    except PruefFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return EXIT_UNERWARTET
    if not dateien:
        return session.EXIT_OK

    session_id = session.ermittle_session_id(None)
    konflikte = fremde_sperren(dateien, session_id, probe=probe, zeit=zeit)
    if not konflikte:
        return session.EXIT_OK

    if args.force:
        pfade = ", ".join(pfad for pfad, _sperre in konflikte)
        session.log_zeile(
            f"Commit-Barriere überfahren (--force): {pfade}; "
            f"Vermerk: {vermerk}; Session s{session_id or '—'}",
            zeit=zeit,
        )
        print(
            f"Warnung: Datei-Sperre(n) überfahren und im Session-Log vermerkt: {pfade}",
            file=sys.stderr,
        )
        return session.EXIT_OK

    print(_meldung(konflikte), file=sys.stderr)
    return session.EXIT_KONFLIKT


if __name__ == "__main__":
    try:
        sys.exit(main())
    except session.SessionFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        sys.exit(fehler.exit_code)
    except Exception as fehler:  # letzte Verteidigung: nie still durchlassen
        print(f"Fehler: unerwarteter Prüffehler: {fehler}", file=sys.stderr)
        sys.exit(EXIT_UNERWARTET)
