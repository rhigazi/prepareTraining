"""Tests für die verbindliche Session- und Master-Worker-Koordinations-Regel (A50-F4, A54/P7).

``definitions/AGENTS.md`` ist die Single Source; ``AGENTS.md`` im Projektwurzel-
verzeichnis ist byte-identisch. Der Abschnitt „Session- & Master-Worker-
Koordination" ist der letzte Abschnitt: Er vereint Master-Rolle, Worker-Pflichten,
das Postfach, Claim/Release, das Halter-Modell, den Abgleich und den Umgang mit
fremden Sperren; getrennte Abschnitte „Session-Koordination" und
„Master-Worker-Koordination" gibt es nicht mehr.

Im verteilten Zielprojekt fehlt ``definitions/AGENTS.md``; dort überspringt
sich dieses Modul selbst.
"""

from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
QUELLE = DEFINITIONS / "AGENTS.md"
SPIEGEL = DEFINITIONS.parent / "AGENTS.md"
TITEL = "Session- & Master-Worker-Koordination"
ALT_TITEL = ("Session-Koordination", "Master-Worker-Koordination")

pytestmark = pytest.mark.skipif(
    not (QUELLE.is_file() and SPIEGEL.is_file()),
    reason="AGENTS.md-Paar (definitions/ + Projektwurzel) nur im Definitions-Repo prüfbar",
)

DATEIEN = pytest.mark.parametrize(
    "datei", [QUELLE, SPIEGEL], ids=["definitions", "projekt"]
)


def _abschnitt(text: str, titel: str) -> str:
    """Text eines Markdown-Abschnitts ab ``## <titel>`` bis zum nächsten ``## ``."""
    zeilen = text.splitlines()
    start = next(
        (i for i, zeile in enumerate(zeilen) if zeile.strip() == f"## {titel}"), None
    )
    assert start is not None, f"Abschnitt „{titel}“ fehlt"
    rest = zeilen[start + 1 :]
    ende = next((n for n, zeile in enumerate(rest) if zeile.startswith("## ")), len(rest))
    return "\n".join(rest[:ende])


@DATEIEN
def test_t5_abschnitt_vorhanden(datei):
    text = datei.read_text(encoding="utf-8")

    assert f"## {TITEL}" in text.splitlines()


def test_t5b_beide_regel_dateien_sind_identisch():
    assert SPIEGEL.read_bytes() == QUELLE.read_bytes(), (
        "AGENTS.md und definitions/AGENTS.md müssen byte-identisch sein — "
        "Änderungen in definitions/AGENTS.md vornehmen und spiegeln"
    )


@DATEIEN
def test_t5c_abschnitt_ist_vollstaendig(datei):
    regel = _abschnitt(datei.read_text(encoding="utf-8"), TITEL)

    for stelle in (
        "Start-Abgleich",
        "Claim",
        "Postfach",
        "Release",
        "nie brechen",
        "Sessions",
    ):
        assert stelle in regel, f"{stelle} fehlt im Abschnitt „{TITEL}“ von {datei}"


@DATEIEN
def test_t5d_bestand_erhalten_und_abschnitt_zuletzt(datei):
    text = datei.read_text(encoding="utf-8")
    zeilen = text.splitlines()

    assert "## Code-Stil & Technik" in zeilen
    ueberschriften = [zeile for zeile in zeilen if zeile.startswith("## ")]
    assert ueberschriften[-1] == f"## {TITEL}"


@DATEIEN
def test_t5e_kein_doppelter_abschnitt(datei):
    zeilen = datei.read_text(encoding="utf-8").splitlines()

    assert zeilen.count(f"## {TITEL}") == 1


@DATEIEN
def test_t9a_pflichtpunkte_beider_alt_abschnitte(datei):
    """T9a: Der vereinte Abschnitt enthält alle Pflichtpunkte beider Alt-Abschnitte."""
    regel = _abschnitt(datei.read_text(encoding="utf-8"), TITEL)

    for stelle in (
        # aus „Master-Worker-Koordination"
        "Rolle des Masters",
        "Session-Registry",
        "Keine eigene Umsetzung",
        "Startprompt",
        "Worker melden an den Master",
        "art: status|frage",
        "Postfach bei Rundenstart und -ende",
        "nach jedem Subagenten",
        "vor `claim`/`release`",
        "Statusabfragen",
        "session.py unter",
        "Blockaden",
        "Anstoßen und Unterbrechen",
        "opencode run --session",
        "10 Minuten",
        "Subagenten",
        "Abschluss",
        # aus „Session-Koordination"
        "Start-Abgleich",
        "aufraeumen",
        "Claim vor der Arbeit",
        "tools/session.py claim",
        "Halter ist die Arbeitssession",
        "verliehen",
        "nie als Halter",
        "tools/session.py postfach",
        "quittier",
        "Release nach Abschluss",
        "tools/session.py release",
        "Fremde Sperren nie brechen",
        "Menschen-Kanal",
        'Reiter „Sessions"',
    ):
        assert stelle in regel, f"{stelle} fehlt im Abschnitt „{TITEL}“ von {datei}"


@DATEIEN
def test_t9c_genau_ein_zusammengefuehrter_abschnitt(datei):
    """T9c: keine getrennten Alt-Abschnitte und keine doppelten Regelblöcke."""
    text = datei.read_text(encoding="utf-8")
    ueberschriften = [zeile for zeile in text.splitlines() if zeile.startswith("## ")]

    for alt in ALT_TITEL:
        assert f"## {alt}" not in ueberschriften, (
            f"Abschnitt „{alt}“ existiert noch getrennt"
        )
    assert ueberschriften.count(f"## {TITEL}") == 1

    regel = _abschnitt(text, TITEL)
    bloecke = [
        zeile.split("**")[1]
        for zeile in regel.splitlines()
        if zeile.startswith("- **")
    ]
    assert len(bloecke) == len(set(bloecke)), f"Doppelte Regelblöcke: {bloecke}"
