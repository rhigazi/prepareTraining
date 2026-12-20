"""Doku-Prüfungen für den Tagesplan (A60/P6).

Prüft README, Feature-Datei, Verify-Liste und Projekt-Log/Index nur lesend.
Im verteilten Zielprojekt fehlen ``definitions/setup.sh`` und die Quelle der
Entwicklungs-Doku; dort überspringt sich dieses Modul.
"""

from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
ROOT = DEFINITIONS.parent
SETUP = DEFINITIONS / "setup.sh"
README = ROOT / "README.md"
README_DEFINITIONS = DEFINITIONS / "README.md"
VERIFY = DEFINITIONS / "verify.sh"
FEATURE = ROOT / "wissen" / "features" / "session-kommunikation.md"

pytestmark = pytest.mark.skipif(
    not SETUP.is_file(),
    reason="Doku-Prüfungen nur im Definitions-Repo vorhanden",
)


def _abschnitt(text: str, titel: str) -> str:
    """Text des Markdown-Abschnitts ``## <titel>`` bis zur nächsten H2."""
    zeilen = text.splitlines()
    start = next(
        (
            index
            for index, zeile in enumerate(zeilen)
            if zeile.startswith(f"## {titel}")
        ),
        None,
    )
    assert start is not None, f"Abschnitt „{titel}“ fehlt"
    rest = zeilen[start + 1 :]
    ende = next(
        (index for index, zeile in enumerate(rest) if zeile.startswith("## ")),
        len(rest),
    )
    return "\n".join(rest[:ende])


def test_readme_nennt_werkzeug():
    abschnitt = _abschnitt(README.read_text(encoding="utf-8"), "Tagesplan")

    assert "tools/tagesplan.py" in abschnitt
    assert "pruefen" in abschnitt
    assert "naechster" in abschnitt


def test_definitions_readme_nennt_werkzeug():
    text = README_DEFINITIONS.read_text(encoding="utf-8")
    abschnitt = _abschnitt(text, "Tagesplan")

    assert "tools/tagesplan.py" in text
    assert "tools/tagesplan.py" in abschnitt
    assert "pruefen" in abschnitt
    assert "naechster" in abschnitt


def test_feature_verlinkt_aufgabe():
    text = FEATURE.read_text(encoding="utf-8")

    assert "/aufgaben/a60-tagesplan-master.md" in text
    assert "wissen/sessions/tagesplan.md" in text


def test_verify_liste_laesst_tagesplan_optional():
    """P6: Der verify.sh-Eintrag ist optional (Fixture-Projekte ohne Tagesplan)."""
    kopf = VERIFY.read_text(encoding="utf-8").split("# Regel-Details", 1)[0]

    assert "tools/tagesplan.py" not in kopf
