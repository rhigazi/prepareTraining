"""Tests für ``.gitignore`` und Dokumentation des Code-Graphen (Aufgabe A44/P6).

Der Graph ist generiert und projektlokal (``graphify-out/``, E2) — er wird nicht
versioniert. ``README.md`` und ``definitions/README.md`` beschreiben Installation,
Build, Update, ``rg``-Fallback und die Abgrenzung zu QMD.

Im verteilten Zielprojekt fehlt ``definitions/setup.sh``; dort überspringt sich
dieses Modul selbst.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
ROOT = DEFINITIONS.parent
SETUP = DEFINITIONS / "setup.sh"
README = ROOT / "README.md"
README_DEFINITIONS = DEFINITIONS / "README.md"

pytestmark = pytest.mark.skipif(
    not SETUP.is_file(),
    reason="Doku-Prüfungen nur im Definitions-Repo vorhanden",
)


def _abschnitt(text: str, titel: str) -> str:
    """Text des Abschnitts; die Überschrift darf den Titel ergänzen („…, optional“)."""
    zeilen = text.splitlines()
    kern = titel.split(" (")[0]
    start = next(
        (i for i, zeile in enumerate(zeilen) if zeile.startswith(f"## {kern}")), None
    )
    assert start is not None, f"Abschnitt „{titel}“ fehlt"
    rest = zeilen[start + 1 :]
    ende = next((n for n, zeile in enumerate(rest) if zeile.startswith("## ")), len(rest))
    return "\n".join(rest[:ende])


# --- T14: Der Graph ist gitignored ----------------------------------------


def test_t14_gitignore_enthaelt_graphify_out():
    assert "graphify-out/" in (ROOT / ".gitignore").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("git"), reason="git nicht verfügbar")
def test_t14b_git_check_ignore_bestaetigt_den_graphen():
    if not (ROOT / ".git").exists():
        pytest.skip("kein Git-Repository")
    graph = ROOT / "graphify-out" / "graph.json"

    ergebnis = subprocess.run(
        ["git", "check-ignore", "-q", str(graph)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert ergebnis.returncode == 0, "graphify-out/graph.json ist nicht ignoriert"


# --- T15: Dokumentation ---------------------------------------------------


def test_t15_readme_abschnitt_code_navigation():
    abschnitt = _abschnitt(README.read_text(encoding="utf-8"), "Code-Navigation (Graphify)")

    for stelle in (
        "uv tool install graphifyy",
        "graphify extract . --code-only",
        "graphify update .",
        "`rg`",
        "gitignored",
        "QMD",
    ):
        assert stelle in abschnitt, f"{stelle} fehlt im README-Abschnitt"


def test_t15b_definitions_readme_nennt_skill_und_skript():
    text = README_DEFINITIONS.read_text(encoding="utf-8")

    assert "graphify" in text
    assert "graphify_setup.sh" in text
