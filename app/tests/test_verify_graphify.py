"""Tests für ``verify.sh`` Abschnitt „9) Code-Graph (Graphify, optional)" (A44/P4).

Graphify ist eine Beschleunigung, keine Pflicht: Fehlende Teile (CLI, Graph,
Skill) werden nur als Hinweis (``!``) gemeldet und machen das Setup **nie** rot
(kein ``✗``, Exit-Code unverändert). Die Tests bauen minimale Ziele unter
``/tmp/opencode/`` und rufen ``verify.sh`` dagegen aus — nie gegen das echte
Projekt.

Im verteilten Ziel liegt diese Datei unter ``<ziel>/app/tests/``; dort fehlen
``setup.sh``/``verify.sh`` im Projektwurzelverzeichnis, weshalb das Modul sich
selbst überspringt.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
SETUP = DEFINITIONS / "setup.sh"
VERIFY = DEFINITIONS / "verify.sh"

pytestmark = pytest.mark.skipif(
    not (SETUP.is_file() and VERIFY.is_file()),
    reason="Verify-Skript nur im Definitions-Repo vorhanden",
)

TMP_BASE = Path("/tmp/opencode")

TRIVIAL_SUITE = "def test_trivial():\n    assert True\n"
CLI_STUB = '"""CLI-Stub: --help → Exit 0, ohne Argument → Exit 1."""\nimport sys\n\nsys.exit(0 if len(sys.argv) > 1 else 1)\n'
FAKE_GRAPHIFY = '#!/usr/bin/env bash\nprintf "graphify 9.9.9\\n"\nexit 0\n'


def _laeuft(befehl: list[str], *, umgebung: dict[str, str] | None = None):
    """Führt einen Befehl mit Prozessumgebung aus und fängt die Ausgabe ab."""
    env = dict(os.environ)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env.update(umgebung or {})
    return subprocess.run(befehl, env=env, capture_output=True, text=True, check=False)


def _verify(ziel: Path, *, umgebung: dict[str, str] | None = None):
    return _laeuft(["bash", str(VERIFY), str(ziel)], umgebung=umgebung)


def _schreibe(pfad: Path, inhalt: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(inhalt, encoding="utf-8")


def _projekt(ziel: Path, *, mit_app: bool = True) -> Path:
    """Stubs für die Pflicht-Abschnitte 1–7 (grün), damit Abschnitt 9 zählt."""
    for datei in (
        "AGENTS.md",
        "opencode.jsonc",
        "wissen/index.md",
        "wissen/features.md",
        "wissen/log.md",
        "wissen/entscheidungen/log.md",
        "wissen/aufgaben/index.md",
        "wissen/projekt/phasen.md",
        "wissen/projekt/konzept.md",
        "wissen/projekt/technische-spec.md",
    ):
        _schreibe(ziel / datei, "# Stub\n")
    for agent in ("planner", "coder", "reviewer", "tester", "documenter"):
        _schreibe(ziel / ".opencode" / "agents" / f"{agent}.md", "# Stub\n")
    _schreibe(ziel / "tools" / "telegram_send.py", CLI_STUB)
    _schreibe(ziel / "tools" / "tests" / "test_telegram_send.py", TRIVIAL_SUITE)
    if mit_app:
        _schreibe(ziel / "app" / "server.py", "# Stub\n")
        _schreibe(ziel / "app" / "static" / "index.html", "<!doctype html>\n")
        _schreibe(ziel / "app" / "tests" / "test_trivial.py", TRIVIAL_SUITE)
    return ziel


def _graph_anlegen(ziel: Path) -> None:
    _schreibe(ziel / "graphify-out" / "graph.json", '{"nodes":[]}\n')
    _schreibe(ziel / ".opencode" / "skills" / "graphify" / "SKILL.md", "# Stub\n")


def _fake_cli(verzeichnis: Path) -> Path:
    cli = verzeichnis / "graphify"
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_text(FAKE_GRAPHIFY, encoding="utf-8")
    cli.chmod(0o755)
    return cli


def _abschnitt9(ausgabe: str) -> str:
    zeilen = ausgabe.splitlines()
    for i, zeile in enumerate(zeilen):
        if zeile.startswith("9)"):
            rest = zeilen[i + 1 :]
            ende = next((n for n, z in enumerate(rest) if not z.strip()), len(rest))
            return "\n".join(rest[:ende])
    return ""


@pytest.fixture()
def projekt():
    """Temporäres Ziel-Projekt unter ``/tmp/opencode`` (wird danach entfernt)."""
    TMP_BASE.mkdir(parents=True, exist_ok=True)
    wurzel = Path(tempfile.mkdtemp(prefix="a44-verify-graphify-", dir=TMP_BASE))
    yield wurzel / "projekt"
    shutil.rmtree(wurzel, ignore_errors=True)


# --- T11: CLI, Graph und Skill vorhanden ----------------------------------


def test_t11_vorhandener_graph_wird_gruen_gemeldet(projekt):
    ziel = _projekt(projekt)
    _graph_anlegen(ziel)
    fake_bin = projekt / "bin"
    _fake_cli(fake_bin)

    ergebnis = _verify(
        ziel,
        umgebung={"PATH": f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}"},
    )

    block = _abschnitt9(ergebnis.stdout)
    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "✓ graphify" in block
    assert "✓ graphify-out/graph.json" in block
    assert "✓ Skill graphify" in block
    assert "✗" not in block


# --- T12: Alles optional --------------------------------------------------


def test_t12_ohne_graphify_nur_hinweise(projekt):
    ziel = _projekt(projekt)
    leer = projekt / "leer"
    leer.mkdir()
    home = projekt / "home"
    home.mkdir()

    ergebnis = _verify(
        ziel,
        umgebung={
            "HOME": str(home),
            "PATH": f"{leer}{os.pathsep}/usr/bin{os.pathsep}/bin",
        },
    )

    block = _abschnitt9(ergebnis.stdout)
    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "✗" not in block
    assert "! " in block
    assert block.count("! ") == 3, block
    assert "graphify_setup.sh" in block


def test_t12b_fehlende_app_bleibt_ein_befund(projekt):
    ziel = _projekt(projekt, mit_app=False)
    leer = projekt / "leer"
    leer.mkdir()
    home = projekt / "home"
    home.mkdir()

    ergebnis = _verify(
        ziel,
        umgebung={
            "HOME": str(home),
            "PATH": f"{leer}{os.pathsep}/usr/bin{os.pathsep}/bin",
        },
    )

    block = _abschnitt9(ergebnis.stdout)
    assert ergebnis.returncode == 1
    assert "✗" not in block
