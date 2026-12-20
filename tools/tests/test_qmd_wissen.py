"""Tests für die QMD-Wissenssuche (``tools/qmd_wissen.py``).

Die Tests arbeiten ausschließlich auf ``tmp_path``-Projekten; das echte
``wissen/`` wird nie angefasst. Ein Fake-``qmd`` protokolliert die Aufrufe,
damit die Argumente ohne Netz, Modelle oder echte QMD-Installation geprüft
werden können.
"""

import json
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
import tagesstart  # noqa: E402

ECHTS_QMD = os.environ.get("QMD_BIN", "").strip() or shutil.which("qmd")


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


LOG_DREI_EINTRAEGE = """# Entscheidungslog

## 2026-12-11: Erster Eintrag

- **Entscheidung:** rumpf eins

## 2026-12-12: Zweiter Eintrag

- **Entscheidung:** rumpf zwei

## 2026-12-13: Dritter Eintrag

- **Entscheidung:** rumpf drei
"""


@pytest.fixture()
def qmd_mit_dokumenten(projekt, tmp_path, monkeypatch):
    """Fake-QMD, der ``get`` am Projektdateisystem auflöst (für ``hole --eintrag``)."""
    skript = tmp_path / "qmd_get"
    log = tmp_path / "qmd_get.log"
    skript.write_text(
        "#!/usr/bin/env bash\n"
        'printf \'%s\\n\' "$*" >> "$QMD_LOG"\n'
        '[ "$1" = "get" ] || exit 0\n'
        'datei="$QMD_PROJEKT/$2"\n'
        '[ -f "$datei" ] || { echo "Document not found: $2" >&2; exit 1; }\n'
        'for arg in "$@"; do [ "$arg" = "--full-path" ] && { echo "$2"; exit 0; }; done\n'
        'awk \'{ printf "%d: %s\\n", NR, $0 }\' "$datei"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    monkeypatch.setenv("QMD_BIN", str(skript))
    monkeypatch.setenv("QMD_LOG", str(log))
    monkeypatch.setenv("QMD_PROJEKT", str(projekt))
    return log


def _log_anlegen(projekt: Path, inhalt: str = LOG_DREI_EINTRAEGE) -> str:
    """Schreibt das Fixture-Log und liefert den Dokumentbezug für ``hole``."""
    (projekt / "wissen" / "aufgaben" / "log.md").write_text(inhalt, encoding="utf-8")
    return "wissen/aufgaben/log.md"


@pytest.mark.parametrize("anker", ["2026-12-12-zweiter-eintrag", "#2026-12-12-zweiter-eintrag"])
def test_hole_eintrag_gibt_nur_mittleren_abschnitt_aus(projekt, qmd_mit_dokumenten, capsys, anker):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", anker]) == 0
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out.startswith("## 2026-12-12: Zweiter Eintrag\n")
    assert "rumpf zwei" in ausgabe.out
    assert "Erster Eintrag" not in ausgabe.out
    assert "rumpf eins" not in ausgabe.out
    assert "Dritter Eintrag" not in ausgabe.out
    assert "rumpf drei" not in ausgabe.out


def test_hole_eintrag_unbekannter_anker_meldet_fehler_ohne_volltext(
    projekt, qmd_mit_dokumenten, capsys
):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", "gibt-es-nicht"])
        == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "Anker" in ausgabe.err
    assert "gibt-es-nicht" in ausgabe.err


def test_hole_eintrag_json_enthaelt_nur_abschnitt(projekt, qmd_mit_dokumenten, capsys):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "hole",
                dokument,
                "--eintrag",
                "2026-12-12-zweiter-eintrag",
                "--json",
            ]
        )
        == 0
    )

    daten = json.loads(capsys.readouterr().out)
    assert daten["dokument"] == dokument
    assert daten["eintrag"] == "2026-12-12-zweiter-eintrag"
    assert daten["inhalt"].startswith("## 2026-12-12: Zweiter Eintrag\n")
    assert "rumpf zwei" in daten["inhalt"]
    assert "rumpf eins" not in daten["inhalt"]


def test_hole_eintrag_zaehlt_doppelte_ueberschriften_hoch(projekt, qmd_mit_dokumenten, capsys):
    inhalt = "## Gleich\n\nerster rumpf\n\n## Gleich\n\nzweiter rumpf\n"
    dokument = _log_anlegen(projekt, inhalt)

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", "gleich"]) == 0
    )
    assert "erster rumpf" in capsys.readouterr().out

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", "gleich-2"]) == 0
    )
    ausgabe = capsys.readouterr().out
    assert "zweiter rumpf" in ausgabe
    assert "erster rumpf" not in ausgabe


def test_hole_eintrag_uebersieht_ueberschriften_im_codezaun(projekt, qmd_mit_dokumenten, capsys):
    inhalt = "## Eins\n\n```\n## Kein Abschnitt\n```\n\n## Zwei\n\nrumpf zwei\n"
    dokument = _log_anlegen(projekt, inhalt)

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", "eins"]) == 0
    )

    ausgabe = capsys.readouterr().out
    assert "## Kein Abschnitt" in ausgabe
    assert "rumpf zwei" not in ausgabe


def test_hole_eintrag_erhaelt_crlf(projekt, qmd_mit_dokumenten, capsys):
    """Der Abschnitt kommt byte-nah zurück – CRLF bleibt CRLF (wie beim Split)."""
    inhalt = "## Eins\r\n\r\nrumpf eins\r\n\r\n## Zwei\r\n\r\nrumpf zwei\r\n"
    (projekt / "wissen" / "aufgaben" / "log.md").write_bytes(inhalt.encode("utf-8"))

    assert (
        qmd_wissen.main(
            ["--projekt", str(projekt), "hole", "wissen/aufgaben/log.md", "--eintrag", "eins"]
        )
        == 0
    )

    assert capsys.readouterr().out == "## Eins\r\n\r\nrumpf eins\r\n"


def test_hole_eintrag_lehnt_zeilenfenster_ab(projekt, qmd_mit_dokumenten, capsys):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "hole",
                dokument,
                "--eintrag",
                "2026-12-12-zweiter-eintrag",
                "--von",
                "2",
            ]
        )
        == 1
    )

    assert "nicht kombinierbar" in capsys.readouterr().err


def test_hole_eintrag_lehnt_vollpfad_ab(projekt, qmd_mit_dokumenten, capsys):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "hole",
                dokument,
                "--eintrag",
                "2026-12-12-zweiter-eintrag",
                "--vollpfad",
            ]
        )
        == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "nicht kombinierbar" in ausgabe.err


@pytest.mark.parametrize("anker", ["#2026-12-12-ZWEITER-EINTRAG", "2026-12-12-Zweiter-Eintrag"])
def test_hole_eintrag_ignoriert_raute_und_grossschreibung(projekt, capsys, anker):
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", anker]) == 0
    )

    ausgabe = capsys.readouterr()
    assert "rumpf zwei" in ausgabe.out
    assert "rumpf eins" not in ausgabe.out


def test_hole_eintrag_liest_datei_ohne_qmd(projekt, monkeypatch, capsys):
    """Liegt das Dokument unter dem Projekt, braucht ``--eintrag`` keine QMD-CLI."""
    monkeypatch.delenv("QMD_BIN", raising=False)
    monkeypatch.setattr(qmd_wissen, "_qmd_kandidaten", lambda _projekt: [])
    monkeypatch.setattr(qmd_wissen.shutil, "which", lambda _name: None)
    dokument = _log_anlegen(projekt)

    assert (
        qmd_wissen.main(
            [
                "--projekt",
                str(projekt),
                "hole",
                dokument,
                "--eintrag",
                "2026-12-12-zweiter-eintrag",
            ]
        )
        == 0
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out.startswith("## 2026-12-12: Zweiter Eintrag\n")
    assert "rumpf zwei" in ausgabe.out
    assert "rumpf eins" not in ausgabe.out


def test_hole_eintrag_lehnt_pfad_ausserhalb_des_projekts_ab(projekt, capsys):
    fremd = projekt.parent / "fremd.md"
    fremd.write_text("## Eins\n\nrumpf eins\n", encoding="utf-8")

    assert (
        qmd_wissen.main(
            ["--projekt", str(projekt), "hole", "../fremd.md", "--eintrag", "eins"]
        )
        == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "außerhalb des Projekts" in ausgabe.err


def test_hole_eintrag_meldet_verzeichnis_als_fehler(projekt, capsys):
    (projekt / "wissen" / "ordner").mkdir()

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", "wissen/ordner", "--eintrag", "eins"])
        == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "nicht lesbar" in ausgabe.err
    assert "Traceback" not in ausgabe.err


def test_hole_eintrag_meldet_nicht_utf8_als_fehler(projekt, capsys):
    (projekt / "wissen" / "aufgaben" / "log.md").write_bytes(b"## Eins\n\nrumpf \xff\xfe\n")

    assert (
        qmd_wissen.main(
            ["--projekt", str(projekt), "hole", "wissen/aufgaben/log.md", "--eintrag", "eins"]
        )
        == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "UTF-8" in ausgabe.err
    assert "Traceback" not in ausgabe.err


def test_hole_eintrag_ohne_h2_meldet_null_abschnitte(projekt, capsys):
    dokument = _log_anlegen(projekt, "# Nur Titel\n\ntext ohne H2\n")

    assert (
        qmd_wissen.main(["--projekt", str(projekt), "hole", dokument, "--eintrag", "eins"]) == 1
    )

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert "0 H2-Abschnitte" in ausgabe.err


def test_hole_ohne_eintrag_gibt_dokument_unveraendert_aus(projekt, qmd_mit_dokumenten, capfd):
    dokument = _log_anlegen(projekt)

    assert qmd_wissen.main(["--projekt", str(projekt), "hole", dokument]) == 0

    # QMD ist ein Subprozess: seine Ausgabe erreicht nur ``capfd``.
    ausgabe = capfd.readouterr()
    assert "rumpf eins" in ausgabe.out
    assert "rumpf drei" in ausgabe.out
    assert qmd_mit_dokumenten.read_text(encoding="utf-8").strip() == f"get {dokument}"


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
    # ``qmd_wissen.py`` nutzt das Nachbarmodul ``log_rotation.py`` (A38-Anker).
    for werkzeug in ("qmd_wissen.py", "log_rotation.py"):
        shutil.copy2(TOOLS / werkzeug, projekt / "tools" / werkzeug)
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


LOG_MIT_ARCHIV_EINTRAG = """# Projekt-Log

## 2026-11-14: Zebrawolf-Archivtest

- Einzigartiger Quallenkaktus aus dem November.

## 2026-12-13: Dezember-Eintrag

- Dezember bleibt aktiv.
"""


@pytest.mark.skipif(not ECHTS_QMD, reason="QMD-Installation fehlt (Integrationstest)")
def test_archiv_eintrag_nach_archivierung_gefunden_und_geholt(projekt, capfd):
    """AK-8: Archivierung + Index-Update → ``suche`` findet, ``hole`` liefert.

    Nach dem Archivieren über den Tagesstart (mit echtem QMD-Update) muss der
    archivierte Eintrag per ``suche`` auffindbar sein und sich per
    ``hole --eintrag`` aus dem Archivabschnitt holen lassen.
    """
    log = projekt / "wissen" / "log.md"
    log.write_text(LOG_MIT_ARCHIV_EINTRAG, encoding="utf-8")
    assert qmd_wissen.main(["--projekt", str(projekt), "init"]) == 0

    tagesstart.fuehre_aus(
        projekt / "wissen",
        stichtag="2026-11-30",
        rotation=False,
        bereinigung=False,
    )
    capfd.readouterr()

    archiv = projekt / "wissen" / "archiv" / "log-2026-11.md"
    assert archiv.is_file()
    assert "Quallenkaktus" not in log.read_text(encoding="utf-8")

    assert qmd_wissen.main(["--projekt", str(projekt), "suche", "Quallenkaktus"]) == 0
    treffer = capfd.readouterr().out
    assert "archiv/log-2026-11.md" in treffer

    code = qmd_wissen.main(
        [
            "--projekt",
            str(projekt),
            "hole",
            "wissen/archiv/log-2026-11.md",
            "--eintrag",
            "2026-11-14-zebrawolf-archivtest",
        ]
    )
    assert code == 0
    inhalt = capfd.readouterr().out
    assert "Quallenkaktus" in inhalt
    assert "Dezember bleibt aktiv" not in inhalt
