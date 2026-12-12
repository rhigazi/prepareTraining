"""Tests für das Graph-Werkzeug ``tools/graphify_setup.sh``.

Die Tests arbeiten ausschließlich auf ``tmp_path``-Projekten mit einer
Fake-CLI; das echte Projekt (und sein ``graphify-out/``) wird nie angefasst.
Die Fake-CLI protokolliert Argumente und ``GRAPHIFY_BACKEND``, damit Build,
Update, Idempotenz, Installation und Fallback ohne Netz und ohne echte
Graphify-Installation prüfbar sind.
"""

import os
import subprocess
from pathlib import Path

HIER = Path(__file__).resolve()
SKRIPT = HIER.parents[1] / "graphify_setup.sh"


def _umgebung(tmp_path: Path, **extra: str) -> dict[str, str]:
    """Prozessumgebung ohne Test-Marker und mit eigenem HOME/PATH."""
    env = dict(os.environ)
    env.pop("PYTEST_CURRENT_TEST", None)
    env.pop("GRAPHIFY_SKIP", None)
    env.pop("GRAPHIFY_BIN", None)
    env["HOME"] = str(tmp_path / "home")
    env["PATH"] = f"{tmp_path / 'bin'}:/usr/bin:/bin"
    env.update(extra)
    return env


def _fake_cli(
    tmp_path: Path,
    name: str = "graphify",
    exit_code: int = 0,
) -> tuple[Path, Path]:
    """Fake-Graphify, das Aufruf und Backend in eine Logdatei schreibt."""
    verzeichnis = tmp_path / "bin"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    skript = verzeichnis / name
    log = tmp_path / f"{name}.log"
    skript.write_text(
        "#!/usr/bin/env bash\n"
        f'printf \'%s\\n\' "$*" >> "{log}"\n'
        f'printf \'backend=%s\\n\' "${{GRAPHIFY_BACKEND:-}}" >> "{log}"\n'
        f"exit {exit_code}\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    return skript, log


def _laeuft(projekt: Path, *argumente: str, env: dict[str, str]):
    return subprocess.run(
        ["bash", str(SKRIPT), str(projekt), *argumente],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _projekt(tmp_path: Path) -> Path:
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    (projekt / "modul.py").write_text("def hallo():\n    return 1\n", encoding="utf-8")
    return projekt


def test_build_ohne_graphen_nutzt_code_only_und_kein_backend(tmp_path):
    projekt = _projekt(tmp_path)
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli)))

    assert ergebnis.returncode == 0
    inhalt = log.read_text(encoding="utf-8")
    assert "extract . --code-only" in inhalt
    assert "backend=none" in inhalt


def test_vorhandener_graph_wird_nicht_neu_gebaut(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text("{}", encoding="utf-8")
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli)))

    assert ergebnis.returncode == 0
    assert not log.exists()
    assert graph.read_text(encoding="utf-8") == "{}"


def test_update_aktualisiert_vorhandenen_graphen(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text("{}", encoding="utf-8")
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(projekt, "--update", env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli)))

    assert ergebnis.returncode == 0
    assert "update ." in log.read_text(encoding="utf-8")


def test_force_baut_trotz_vorhandenem_graphen(tmp_path):
    projekt = _projekt(tmp_path)
    graph = projekt / "graphify-out" / "graph.json"
    graph.parent.mkdir()
    graph.write_text("{}", encoding="utf-8")
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(projekt, "--force", env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli)))

    assert ergebnis.returncode == 0
    assert "extract . --code-only" in log.read_text(encoding="utf-8")


def test_skip_ueberspringt_installation_und_build(tmp_path):
    projekt = _projekt(tmp_path)
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli), GRAPHIFY_SKIP="1"))

    assert ergebnis.returncode == 0
    assert "übersprungen" in ergebnis.stdout
    assert not log.exists()


def test_pytest_marker_ueberspringt_build(tmp_path):
    projekt = _projekt(tmp_path)
    cli, log = _fake_cli(tmp_path)

    ergebnis = _laeuft(
        projekt,
        env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli), PYTEST_CURRENT_TEST="test_x (call)"),
    )

    assert ergebnis.returncode == 0
    assert not log.exists()


def test_fehlendes_ziel_ist_eingabefehler(tmp_path):
    cli, _ = _fake_cli(tmp_path)

    ergebnis = _laeuft(
        tmp_path / "gibt-es-nicht", env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli))
    )

    assert ergebnis.returncode == 2
    assert "Ziel nicht gefunden" in ergebnis.stderr


def test_installation_ueber_uv_und_nutzung_der_installierten_cli(tmp_path):
    projekt = _projekt(tmp_path)
    cli, cli_log = _fake_cli(tmp_path, name="graphify-fake")
    uv = tmp_path / "bin" / "uv"
    uv_log = tmp_path / "uv.log"
    uv.write_text(
        "#!/usr/bin/env bash\n"
        f'printf \'%s\\n\' "$*" >> "{uv_log}"\n'
        'mkdir -p "$HOME/.local/bin"\n'
        f'cp "{cli}" "$HOME/.local/bin/graphify"\n'
        'chmod +x "$HOME/.local/bin/graphify"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    uv.chmod(0o755)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path))

    assert ergebnis.returncode == 0
    assert "tool install graphifyy" in uv_log.read_text(encoding="utf-8")
    assert "extract . --code-only" in cli_log.read_text(encoding="utf-8")


def test_ohne_cli_nur_hinweis_und_exit_null(tmp_path):
    projekt = _projekt(tmp_path)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path))

    assert ergebnis.returncode == 0
    assert "uv tool install graphifyy" in ergebnis.stderr
    assert not (projekt / "graphify-out" / "graph.json").exists()


def test_fehlgeschlagener_build_bricht_nicht_ab(tmp_path):
    projekt = _projekt(tmp_path)
    cli, _ = _fake_cli(tmp_path, exit_code=1)

    ergebnis = _laeuft(projekt, env=_umgebung(tmp_path, GRAPHIFY_BIN=str(cli)))

    assert ergebnis.returncode == 0
    assert "fehlgeschlagen" in ergebnis.stderr


def test_skript_ist_vorhanden_und_bash_syntax_ok(tmp_path):
    assert SKRIPT.is_file()
    ergebnis = subprocess.run(
        ["bash", "-n", str(SKRIPT)], capture_output=True, text=True, check=False
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
