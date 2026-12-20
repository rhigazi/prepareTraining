"""Tests für die verbindliche Code-Navigations-Regel (Aufgabe A44/P3).

``definitions/AGENTS.md`` ist die Single Source; ``AGENTS.md`` im Projektwurzel-
verzeichnis ist byte-identisch. Die Regel trennt die Zuständigkeiten:
Graphify = Programmiercode, QMD = ``wissen/``, ``rg`` = Fallback ohne Graph/CLI.

Im verteilten Zielprojekt fehlt ``definitions/setup.sh``; dort überspringt sich
dieses Modul selbst.
"""

from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
SETUP = DEFINITIONS / "setup.sh"
QUELLE = DEFINITIONS / "AGENTS.md"
SPIEGEL = DEFINITIONS.parent / "AGENTS.md"

pytestmark = pytest.mark.skipif(
    not SETUP.is_file(),
    reason="Regel-Dateien werden nur im Definitions-Repo geprüft",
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


@pytest.mark.parametrize("datei", [QUELLE, SPIEGEL], ids=["definitions", "projekt"])
def test_t10_regel_abschnitt_ist_vollstaendig(datei):
    text = datei.read_text(encoding="utf-8")

    regel = _abschnitt(text, "Code-Navigation (Graphify)")

    for stelle in (
        "graphify query",
        "graphify def",
        "graphify callers",
        "graphify importers",
        "graphify outline",
        "graphify path",
        "graphify explain",
        "graphify update .",
        "graphify-out/graph.json",
        "FILE:NAME",
        "QMD",
        "wissen/",
        "`rg`",
    ):
        assert stelle in regel, f"{stelle} fehlt im Regel-Abschnitt von {datei}"


def test_t10b_beide_regel_dateien_sind_identisch():
    assert SPIEGEL.read_bytes() == QUELLE.read_bytes(), (
        "AGENTS.md und definitions/AGENTS.md müssen byte-identisch sein — "
        "Änderungen in definitions/AGENTS.md vornehmen und spiegeln"
    )


def test_p6_fragen_kanal_regel_ist_vollstaendig():
    """A57/AK-7: Fragen-Kanal-Regel in beiden Dateien, byte-identisch."""
    abschnitte = {}
    for datei in (QUELLE, SPIEGEL):
        text = datei.read_text(encoding="utf-8")
        abschnitte[datei] = _abschnitt(text, "Fragen-Kanal (Fragen an die Projektleitung)")

    assert abschnitte[QUELLE] == abschnitte[SPIEGEL]
    for stelle in (
        "# Fragen an die Projektleitung",
        "Q1",
        "Q2",
        "Default-Annahme",
        "Antwort (Mensch",
        "Nachtrag (Mensch",
        "Q<N>",
        "Verarbeitet (Worker",
        "Nicht warten",
        "frage melden",
        "art: frage",
        "Fragen offen:",
        "#/detail/",
    ):
        assert stelle in abschnitte[QUELLE], f"{stelle} fehlt in der Fragen-Kanal-Regel"


def test_t10c_kein_plugin_und_kein_zweiter_regelblock():
    """E1: kein OpenCode-Plugin, kein englischer ``## graphify``-Block."""
    for datei in (QUELLE, SPIEGEL):
        text = datei.read_text(encoding="utf-8")
        assert "plugins/graphify.js" not in text
        assert "\n## graphify" not in text
