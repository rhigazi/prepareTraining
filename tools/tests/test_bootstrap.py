"""Tests für das Umgebungs-Bootstrap ``tools/bootstrap.sh``.

Die Tests prüfen Syntax, Hilfe und den Dry-Run — echte Installationen werden
nie ausgelöst. Der Dry-Run muss alle Schritte ankündigen und darf keine Dateien
anlegen oder verändern.
"""

import subprocess
from pathlib import Path

HIER = Path(__file__).resolve()
SKRIPT = HIER.parents[1] / "bootstrap.sh"


def _laeuft(*argumente: str):
    return subprocess.run(
        ["bash", str(SKRIPT), *argumente],
        capture_output=True,
        text=True,
        check=False,
    )


def test_bash_syntax_ok():
    assert SKRIPT.is_file()
    ergebnis = subprocess.run(
        ["bash", "-n", str(SKRIPT)], capture_output=True, text=True, check=False
    )
    assert ergebnis.returncode == 0, ergebnis.stderr


def test_hilfe_zeigt_optionen():
    ergebnis = _laeuft("--help")

    assert ergebnis.returncode == 0
    assert "--full" in ergebnis.stdout
    assert "--dry-run" in ergebnis.stdout


def test_unbekannte_option_ist_eingabefehler():
    ergebnis = _laeuft("--gibt-es-nicht")

    assert ergebnis.returncode == 2
    assert "Unbekannte Option" in ergebnis.stderr


def test_dry_run_meldet_schritte_und_exit_null():
    ergebnis = _laeuft("--dry-run", "--no-verify")

    assert ergebnis.returncode == 0
    assert "Dry-Run" in ergebnis.stdout
    for schritt in ("1) Python-Pakete", "2) moli", "3) QMD", "4) Graphify", "5) Globale Skills"):
        assert schritt in ergebnis.stdout
