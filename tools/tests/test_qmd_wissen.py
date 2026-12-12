"""Tests für die QMD-Wissenssuche (``tools/qmd_wissen.py``).

Die Tests arbeiten ausschließlich auf ``tmp_path``-Projekten; das echte
``wissen/`` wird nie angefasst. Ein Fake-``qmd`` protokolliert die Aufrufe,
damit die Argumente ohne Netz, Modelle oder echte QMD-Installation geprüft
werden können.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HIER = Path(__file__).resolve()
TOOLS = HIER.parents[1]  # definitions/tools bzw. <ziel>/tools
sys.path.insert(0, str(TOOLS))

import qmd_wissen  # noqa: E402


def _projekt(tmp_path: Path) -> Path:
    projekt = tmp_path / "projekt"
    (projekt / "wissen" / "aufgaben").mkdir(parents=True)
    (projekt / "wissen" / "index.md").write_text("# Index\n", encoding="utf-8")
    (projekt / "wissen" / "aufgaben" / "a1.md").write_text("# A1\n", encoding="utf-8")
    return projekt


def _fake_qmd(tmp_path: Path) -> tuple[Path, Path]:
    skript = tmp_path / "qmd"
    log = tmp_path / "qmd.log"
    skript.write_text(
        "#!/usr/bin/env bash\n"
        'printf \'%s\\n\' "$*" >> "$QMD_LOG"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    return skript, log


@pytest.fixture()
def projekt(tmp_path: Path) -> Path:
    return _projekt(tmp_path)


@pytest.fixture()
def qmd_log(projekt: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    skript, log = _fake_qmd(tmp_path)
    monkeypatch.setenv("QMD_BIN", str(skript))
    monkeypatch.setenv("QMD_LOG", str(log))
    return log


def test_projektwurzel_wird_ueber_wissen_gefunden(projekt):
    assert qmd_wissen.finde_projekt(projekt / "wissen") == projekt.resolve()


def test_init_schreibt_projektlokale_konfiguration(projekt):
    assert qmd_wissen.main(["--projekt", str(projekt), "init"]) == 0

    config = (projekt / ".qmd" / "index.yml").read_text(encoding="utf-8")
    assert "collections:" in config
    assert "  wissen:" in config
    assert str((projekt / "wissen").resolve()) in config
    assert '"/aufgaben"' in config
    assert '"**/*.md"' in config

    gitignore = (projekt / ".gitignore").read_text(encoding="utf-8")
    assert ".qmd/" in gitignore
    assert "tools/qmd-repo/" in gitignore


def test_init_ohne_force_laesst_konfiguration_unangetastet(projekt):
    assert qmd_wissen.main(["--projekt", str(projekt), "init"]) == 0
    config = projekt / ".qmd" / "index.yml"
    config.write_text("# eigener Inhalt\n", encoding="utf-8")

    assert qmd_wissen.main(["--projekt", str(projekt), "init"]) == 0
    assert config.read_text(encoding="utf-8") == "# eigener Inhalt\n"

    assert qmd_wissen.main(["--projekt", str(projekt), "init", "--force"]) == 0
    assert "collections:" in config.read_text(encoding="utf-8")


def test_suche_reicht_optionen_an_qmd_weiter(projekt, qmd_log):
    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "suche",
                "A34 Freigabe",
                "-n",
                "5",
                "-c",
                "wissen",
                "--json",
                "--all",
                "--min-score",
                "0.3",
            ]
        )
        == 0
    )

    assert qmd_log.read_text(encoding="utf-8").strip() == (
        "search A34 Freigabe -n 5 -c wissen --json --all --min-score 0.3"
    )


def test_suche_json_haelt_stdout_frei_von_fortschritt(projekt, qmd_log, capsys):
    """Mit ``--json`` bleibt stdout reines JSON; die Fortschrittszeile geht nach stderr."""
    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Freigabe", "--json"]) == 0

    ausgabe = capsys.readouterr()
    assert not ausgabe.out.startswith("→")
    assert "→" not in ausgabe.out
    assert "→ qmd search Freigabe --json" in ausgabe.err


def test_frage_nutzt_query_modus(projekt, qmd_log):
    query = "intent: Wellen-Freigabe finden\nlex: Welle Freigabe\nvec: Wer darf eine Welle freigeben?"

    assert qmd_wissen.main(["--projekt", str(projekt), "frage", query, "-n", "3"]) == 0

    protokoll = qmd_log.read_text(encoding="utf-8")
    assert protokoll.startswith("query intent: Wellen-Freigabe finden")
    assert "-n 3" in protokoll


def test_hole_liest_zeilenfenster(projekt, qmd_log):
    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "hole",
                "#abc123",
                "--von",
                "10",
                "--zeilen",
                "5",
                "--vollpfad",
            ]
        )
        == 0
    )

    assert qmd_log.read_text(encoding="utf-8").strip() == (
        "get #abc123 --from 10 -l 5 --full-path"
    )


def test_mehr_liest_glob(projekt, qmd_log):
    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "mehr",
                "aufgaben/a2*.md",
                "--max-bytes",
                "4096",
                "--zeilen",
                "20",
                "--format",
                "md",
            ]
        )
        == 0
    )

    assert qmd_log.read_text(encoding="utf-8").strip() == (
        "multi-get aufgaben/a2*.md --max-bytes 4096 -l 20 --format md"
    )


def test_aktualisieren_macht_update_und_embed(projekt, qmd_log):
    assert qmd_wissen.main(["--projekt", str(projekt), "aktualisieren"]) == 0

    zeilen = qmd_log.read_text(encoding="utf-8").splitlines()
    assert zeilen == ["update", "embed"]


def test_aktualisieren_ohne_embed(projekt, qmd_log):
    assert qmd_wissen.main(["--projekt", str(projekt), "aktualisieren", "--no-embed"]) == 0

    zeilen = qmd_log.read_text(encoding="utf-8").splitlines()
    assert zeilen == ["update"]


def test_setup_ohne_qmd_schreibt_trotzdem_konfiguration(projekt, monkeypatch, capsys):
    monkeypatch.delenv("QMD_BIN", raising=False)
    monkeypatch.setattr(qmd_wissen, "_qmd_kandidaten", lambda _projekt: [])
    monkeypatch.setattr(qmd_wissen.shutil, "which", lambda _name: None)

    assert qmd_wissen.main(["--projekt", str(projekt), "setup", "--no-embed"]) == 0
    assert (projekt / ".qmd" / "index.yml").is_file()
    assert "QMD ist nicht installiert" in capsys.readouterr().err


def test_suche_ohne_qmd_liefert_exit_2_und_fallback_hinweis(projekt, monkeypatch, capsys):
    monkeypatch.delenv("QMD_BIN", raising=False)
    monkeypatch.setattr(qmd_wissen, "_qmd_kandidaten", lambda _projekt: [])
    monkeypatch.setattr(qmd_wissen.shutil, "which", lambda _name: None)

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Wellen"]) == 2
    fehler = capsys.readouterr().err
    assert "QMD ist nicht installiert" in fehler
    assert "rg" in fehler


def test_info_zeigt_pfade(projekt, qmd_log):
    assert qmd_wissen.main(["--projekt", str(projekt), "info"]) == 0


def test_explizites_projekt_ohne_wissen_faellt_nicht_auf_cwd_zurueck(
    projekt, tmp_path, monkeypatch, capsys
):
    """Ein expliziter ``--projekt``-Pfad ohne ``wissen/`` bricht ab (kein cwd-Fallback)."""
    ohne_wissen = tmp_path / "ohne-wissen"
    ohne_wissen.mkdir()
    monkeypatch.chdir(projekt)

    assert qmd_wissen.main(["--projekt", str(ohne_wissen), "setup", "--no-embed"]) == 1

    fehler = capsys.readouterr().err
    assert str(ohne_wissen) in fehler
    assert not (projekt / ".qmd" / "index.yml").exists()
    assert not (ohne_wissen / ".qmd" / "index.yml").exists()


def _index_anlegen(projekt: Path) -> None:
    """Legt einen vorhandenen (leeren) Index an, damit die Auto-Update-Prüfung greift."""
    (projekt / ".qmd").mkdir(exist_ok=True)
    (projekt / ".qmd" / "index.sqlite").write_text("", encoding="utf-8")


def _log_zeilen(log: Path) -> list[str]:
    return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []


def test_suche_aktualisiert_veralteten_index(projekt, qmd_log):
    """T1: Nach einer neuen Datei in ``wissen/`` läuft vor der Suche ein Update."""
    _index_anlegen(projekt)
    assert qmd_wissen.main(["--projekt", str(projekt), "update"]) == 0
    qmd_log.write_text("", encoding="utf-8")

    (projekt / "wissen" / "aufgaben" / "a2.md").write_text("# A2\n", encoding="utf-8")

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Wellen"]) == 0
    assert _log_zeilen(qmd_log) == ["update", "search Wellen"]


def test_suche_ohne_aenderung_aktualisiert_nicht_erneut(projekt, qmd_log):
    """T2: Ist der Stand unverändert, läuft kein weiteres Update."""
    _index_anlegen(projekt)
    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "eins"]) == 0
    qmd_log.write_text("", encoding="utf-8")

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "zwei"]) == 0
    assert _log_zeilen(qmd_log) == ["search zwei"]


def test_geloeschte_datei_loest_update_aus(projekt, qmd_log):
    """T3: Eine gelöschte Datei ändert die Anzahl und erzwingt ein Update."""
    _index_anlegen(projekt)
    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "eins"]) == 0
    qmd_log.write_text("", encoding="utf-8")

    (projekt / "wissen" / "aufgaben" / "a1.md").unlink()

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "zwei"]) == 0
    assert _log_zeilen(qmd_log) == ["update", "search zwei"]


def test_kein_update_option_verhindert_update(projekt, qmd_log):
    """T4a: ``--kein-update`` schaltet das automatische Update ab."""
    _index_anlegen(projekt)

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Wellen", "--kein-update"]) == 0
    assert _log_zeilen(qmd_log) == ["search Wellen"]


def test_qmd_auto_update_env_verhindert_update(projekt, qmd_log, monkeypatch):
    """T4b: ``QMD_AUTO_UPDATE=0`` schaltet das automatische Update ab."""
    _index_anlegen(projekt)
    monkeypatch.setenv("QMD_AUTO_UPDATE", "0")

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Wellen"]) == 0
    assert _log_zeilen(qmd_log) == ["search Wellen"]


def test_update_fehler_verhindert_suche_nicht(projekt, tmp_path, monkeypatch, capsys):
    """T5: Scheitert das Update, läuft die Suche trotzdem (Exit 0) mit Warnung."""
    _index_anlegen(projekt)
    skript = tmp_path / "qmd_update_fehler"
    log = tmp_path / "qmd_update_fehler.log"
    skript.write_text(
        "#!/usr/bin/env bash\n"
        'printf \'%s\\n\' "$*" >> "$QMD_LOG"\n'
        'if [ "$1" = "update" ]; then exit 1; fi\n'
        "exit 0\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    monkeypatch.setenv("QMD_BIN", str(skript))
    monkeypatch.setenv("QMD_LOG", str(log))

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Wellen"]) == 0
    assert _log_zeilen(log) == ["update", "search Wellen"]
    assert "Warnung" in capsys.readouterr().err
    assert not (projekt / ".qmd" / ".stand.json").exists()


def test_update_schreibt_stand(projekt, qmd_log):
    """Nach einem erfolgreichen ``update`` ist der Stand festgehalten."""
    assert qmd_wissen.main(["--projekt", str(projekt), "update"]) == 0
    assert qmd_wissen._stand_lesen(projekt) == qmd_wissen._stand(projekt)
    assert not qmd_wissen.index_veraltet(projekt)


def test_qmd_setup_legt_konfiguration_an(projekt):
    """``qmd_setup.sh`` bleibt ohne QMD/Netz erfolgreich und legt die Config an."""
    (projekt / "tools").mkdir()
    shutil.copy2(TOOLS / "qmd_wissen.py", projekt / "tools" / "qmd_wissen.py")
    env = {
        **os.environ,
        "QMD_SKIP_INSTALL": "1",
        "QMD_SKIP_EMBED": "1",
        "QMD_BIN": "/nicht/vorhanden",
    }

    ergebnis = subprocess.run(
        ["bash", str(TOOLS / "qmd_setup.sh"), str(projekt)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert (projekt / ".qmd" / "index.yml").is_file()


def test_qmd_setup_ohne_wissen_warnt_und_legt_nichts_an(projekt, tmp_path):
    """``qmd_setup.sh`` bricht auf einem Ziel ohne ``wissen/`` mit Warnung und Exit 0 ab."""
    ziel = tmp_path / "ohne-wissen"
    (ziel / "tools").mkdir(parents=True)
    shutil.copy2(TOOLS / "qmd_wissen.py", ziel / "tools" / "qmd_wissen.py")
    env = {
        **os.environ,
        "QMD_SKIP_INSTALL": "1",
        "QMD_SKIP_EMBED": "1",
        "QMD_BIN": "/nicht/vorhanden",
    }

    ergebnis = subprocess.run(
        ["bash", str(TOOLS / "qmd_setup.sh"), str(ziel)],
        cwd=str(projekt),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "keine wissensdatenbank" in (ergebnis.stdout + ergebnis.stderr).lower()
    assert not (ziel / ".qmd" / "index.yml").exists()
    assert not (projekt / ".qmd").exists()
