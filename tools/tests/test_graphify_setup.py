"""Tests für ``tools/graphify_setup.sh`` und die Setup-Verdrahtung (Aufgabe A44/P1).

Das Skript findet bzw. installiert die Graphify-CLI (best effort) und baut den
projektlokalen Code-Graphen (``graphify-out/graph.json``) — nur wenn er fehlt
oder ``--update``/``--force`` gesetzt ist. Alle Läufe arbeiten auf
``tmp_path``-Projekten mit Fake-CLI: kein Netz, keine echte Installation,
keine echten Graph-Builds (E6).

Im verteilten Zielprojekt liegt diese Datei unter ``<ziel>/tools/tests/``; dort
fehlt ``definitions/setup.sh``, weshalb das Modul sich selbst überspringt.
"""

import os
import subprocess
from pathlib import Path

import pytest

HIER = Path(__file__).resolve()
QUELLE = HIER.parents[1]
DEFINITIONS = QUELLE.parent
SETUP = DEFINITIONS / "setup.sh"
SKRIPT = QUELLE / "graphify_setup.sh"

pytestmark = pytest.mark.skipif(
    not SETUP.is_file(),
    reason="Setup-Skripte nur im Definitions-Repo vorhanden",
)

FAKE_GRAPHIFY = """#!/usr/bin/env bash
printf '%s|%s\\n' "${GRAPHIFY_BACKEND:-}" "$*" >> "__PROTOKOLL__"
case "$1" in
  extract) mkdir -p graphify-out && printf '{"nodes":[]}\\n' > graphify-out/graph.json ;;
  update)  : ;;
  --version) printf 'graphify 9.9.9\\n' ;;
esac
exit 0
"""


def _umgebung(*, path=None, home=None, extra=None, ohne_pytest=False):
    """Prozessumgebung für die Skript-Läufe.

    ``ohne_pytest=True`` entfernt ``PYTEST_CURRENT_TEST`` — nur so baut das
    Skript im Test wirklich (E6); alle übrigen Läufe erben den Marker und
    überspringen Installation/Build (Setup- und Start-Tests bleiben schnell).
    """
    env = {schlüssel: wert for schlüssel, wert in os.environ.items()}
    if ohne_pytest:
        env.pop("PYTEST_CURRENT_TEST", None)
    env.pop("GRAPHIFY_BIN", None)
    env.pop("GRAPHIFY_SKIP", None)
    if path is not None:
        env["PATH"] = str(path)
    if home is not None:
        env["HOME"] = str(home)
    env.update(extra or {})
    return env


def _laeuft(befehl, *, path=None, home=None, extra=None, cwd=None, ohne_pytest=False):
    return subprocess.run(
        befehl,
        cwd=cwd,
        env=_umgebung(
            path=path, home=home, extra=extra, ohne_pytest=ohne_pytest
        ),
        capture_output=True,
        text=True,
        check=False,
    )


def _graphify_setup(projekt, *optionen, path=None, home=None, extra=None):
    return _laeuft(
        ["bash", str(SKRIPT), str(projekt), *optionen],
        path=path,
        home=home,
        extra=extra,
        ohne_pytest=True,
    )


def _fake_graphify(verzeichnis, protokoll):
    """Legt eine Fake-CLI ab, die ihre Aufrufe samt ``GRAPHIFY_BACKEND`` protokolliert."""
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / "graphify"
    pfad.write_text(FAKE_GRAPHIFY.replace("__PROTOKOLL__", str(protokoll)), encoding="utf-8")
    pfad.chmod(0o755)
    return pfad


def _aufrufe(protokoll):
    if not protokoll.exists():
        return []
    return protokoll.read_text(encoding="utf-8").splitlines()


def _projekt(tmp_path):
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    return projekt


def _abschnitt(ausgabe, nummer):
    """Zeilen des Abschnitts ``<nummer>) …`` bis zur nächsten Leerzeile."""
    zeilen = ausgabe.splitlines()
    for i, zeile in enumerate(zeilen):
        if zeile.startswith(f"{nummer})"):
            rest = zeilen[i + 1 :]
            ende = next((n for n, z in enumerate(rest) if not z.strip()), len(rest))
            return "\n".join(rest[:ende])
    return ""


# --- T1: fehlender Graph wird gebaut ---------------------------------------


def test_t1_baut_fehlenden_graphen_code_only(tmp_path):
    projekt = _projekt(tmp_path)
    protokoll = tmp_path / "aufrufe.txt"
    fake = _fake_graphify(tmp_path / "bin", protokoll)

    ergebnis = _graphify_setup(projekt, extra={"GRAPHIFY_BIN": str(fake)})

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == ["none|extract . --code-only"]
    assert (projekt / "graphify-out" / "graph.json").is_file()
    assert "Code-Graph gebaut" in ergebnis.stdout


# --- T2: Idempotenz und --update ------------------------------------------


def test_t2_vorhandener_graph_wird_nicht_neu_gebaut(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text('{"nodes":[1]}\n', encoding="utf-8")
    protokoll = tmp_path / "aufrufe.txt"
    fake = _fake_graphify(tmp_path / "bin", protokoll)

    ergebnis = _graphify_setup(projekt, extra={"GRAPHIFY_BIN": str(fake)})

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == []
    assert "vorhanden" in ergebnis.stdout
    assert graph.read_text(encoding="utf-8") == '{"nodes":[1]}\n'


def test_t2b_update_aktualisiert_inkrementell(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text('{"nodes":[1]}\n', encoding="utf-8")
    protokoll = tmp_path / "aufrufe.txt"
    fake = _fake_graphify(tmp_path / "bin", protokoll)

    ergebnis = _graphify_setup(projekt, "--update", extra={"GRAPHIFY_BIN": str(fake)})

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == ["none|update ."]


def test_t2c_force_baut_trotz_vorhandenem_graphen(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text('{"nodes":[1]}\n', encoding="utf-8")
    protokoll = tmp_path / "aufrufe.txt"
    fake = _fake_graphify(tmp_path / "bin", protokoll)

    ergebnis = _graphify_setup(projekt, "--force", extra={"GRAPHIFY_BIN": str(fake)})

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == ["none|extract . --code-only"]


# --- T3: Skip (Test-Isolation) --------------------------------------------


@pytest.mark.parametrize(
    "extra",
    [{"GRAPHIFY_SKIP": "1"}, {"PYTEST_CURRENT_TEST": "test_graphify_setup.py::dummy"}],
)
def test_t3_skip_ruft_nichts_auf(tmp_path, extra):
    projekt = _projekt(tmp_path)
    protokoll = tmp_path / "aufrufe.txt"
    fake = _fake_graphify(tmp_path / "bin", protokoll)
    extra = {**extra, "GRAPHIFY_BIN": str(fake)}

    ergebnis = _graphify_setup(projekt, extra=extra)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == []
    assert not (projekt / "graphify-out").exists()
    assert "übersprungen" in ergebnis.stdout


# --- T4: keine CLI, kein Installationsweg ---------------------------------


def test_t4_ohne_cli_nur_hinweis(tmp_path):
    projekt = _projekt(tmp_path)
    leer = tmp_path / "leer"
    leer.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    ergebnis = _graphify_setup(
        projekt, path=f"{leer}{os.pathsep}/usr/bin{os.pathsep}/bin", home=home
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "uv tool install graphifyy" in ergebnis.stdout + ergebnis.stderr
    assert not (projekt / "graphify-out").exists()


# --- T5: Installation über uv bzw. pipx -----------------------------------


def test_t5_uv_installiert_und_cli_wird_gefunden(tmp_path):
    projekt = _projekt(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    protokoll = tmp_path / "uv.txt"
    uv = bin_dir / "uv"
    uv.write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> "{protokoll}"\n'
        'mkdir -p "$HOME/.local/bin"\n'
        f'cp "{tmp_path}/graphify-vorlage" "$HOME/.local/bin/graphify"\n'
        'chmod +x "$HOME/.local/bin/graphify"\n',
        encoding="utf-8",
    )
    uv.chmod(0o755)
    graphify_protokoll = tmp_path / "aufrufe.txt"
    vorlage = _fake_graphify(tmp_path / "vorlage", graphify_protokoll)
    (tmp_path / "graphify-vorlage").write_bytes(vorlage.read_bytes())
    (tmp_path / "graphify-vorlage").chmod(0o755)

    ergebnis = _graphify_setup(
        projekt, path=f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin", home=home
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == ["tool install graphifyy"]
    assert _aufrufe(graphify_protokoll) == ["none|extract . --code-only"]
    assert (projekt / "graphify-out" / "graph.json").is_file()


def test_t5b_ohne_uv_aber_mit_pipx(tmp_path):
    projekt = _projekt(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    protokoll = tmp_path / "pipx.txt"
    pipx = bin_dir / "pipx"
    pipx.write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> "{protokoll}"\n'
        'mkdir -p "$HOME/.local/bin"\n'
        f'cp "{tmp_path}/graphify-vorlage" "$HOME/.local/bin/graphify"\n'
        'chmod +x "$HOME/.local/bin/graphify"\n',
        encoding="utf-8",
    )
    pipx.chmod(0o755)
    graphify_protokoll = tmp_path / "aufrufe.txt"
    vorlage = _fake_graphify(tmp_path / "vorlage", graphify_protokoll)
    (tmp_path / "graphify-vorlage").write_bytes(vorlage.read_bytes())
    (tmp_path / "graphify-vorlage").chmod(0o755)

    ergebnis = _graphify_setup(
        projekt, path=f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin", home=home
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _aufrufe(protokoll) == ["install graphifyy"]


# --- T6: Ziel fehlt -------------------------------------------------------


def test_t6_fehlendes_ziel_bricht_ab(tmp_path):
    fehlt = tmp_path / "gibt-es-nicht"

    ergebnis = _graphify_setup(fehlt)

    assert ergebnis.returncode == 2
    assert "Ziel nicht gefunden" in ergebnis.stderr
    assert not fehlt.exists()


# --- T7: Setup-Verdrahtung ------------------------------------------------


def _setup(ziel, *optionen, extra=None):
    return _laeuft(["bash", str(SETUP), str(ziel), *optionen], extra=extra)


def test_t7_setup_ruft_abschnitt_12_und_verteilt_das_werkzeug(tmp_path):
    ziel = tmp_path / "projekt"

    ergebnis = _setup(ziel, extra={"GRAPHIFY_SKIP": "1"})

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "12) Code-Graph (Graphify)" in ergebnis.stdout
    assert (ziel / "tools" / "graphify_setup.sh").is_file()
    assert (ziel / "tools" / "tests" / "test_graphify_setup.py").is_file()
    assert not (ziel / "graphify-out").exists()
    assert not (ziel / "tools" / "graphify-out").exists()


def test_t7b_no_graphify_ueberspringt_den_build(tmp_path):
    ziel = tmp_path / "projekt"
    ziel.mkdir()

    ergebnis = _setup(ziel, "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "übersprungen" in _abschnitt(ergebnis.stdout, "12")
    assert not (ziel / "graphify-out").exists()
