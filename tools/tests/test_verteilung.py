"""Tests für die Verteilung der Werkzeuge über ``setup.sh`` (Aufgabe A26).

Quelle ist ``definitions/tools/`` (Single Source of Truth); ``<projekt>/tools/``
ist die von ``setup.sh`` installierte Kopie. Die Tests führen die Skripte aus
``definitions/`` gegen ``tmp_path``-Projekte aus und prüfen Verteilung,
Aufruffähigkeit, Idempotenz, Cache-Freiheit, die ``verify.sh``-Kompatibilität
sowie die Drift-Freiheit von Quelle und Spiegel im Entwicklungs-Repo.

Im verteilten Zielprojekt liegt diese Datei unter ``<ziel>/tools/tests/``; dort
fehlt ``definitions/setup.sh``, weshalb das Modul sich selbst überspringt. So
ruft kein verteilter Testlauf die Skripte erneut auf.

Das echte ``wissen/`` des Repositories wird nie angefasst: alle Läufe arbeiten
auf ``tmp_path``-Kopien.
"""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HIER = Path(__file__).resolve()
QUELLE = HIER.parents[1]  # definitions/tools bzw. <ziel>/tools
DEFINITIONS = QUELLE.parent
SETUP = DEFINITIONS / "setup.sh"
VERIFY = DEFINITIONS / "verify.sh"
VORLAGE = DEFINITIONS / "wissen-vorlage"
SPIEGEL = DEFINITIONS.parent / "tools"

CACHE_TEILE = frozenset({"__pycache__", ".pytest_cache"})

pytestmark = pytest.mark.skipif(
    not (SETUP.is_file() and VERIFY.is_file()),
    reason="Setup-Skripte nur im Definitions-Repo vorhanden",
)


def _laeuft(befehl, cwd=None):
    """Führt einen Befehl mit Prozessumgebung aus und fängt die Ausgabe ab."""
    env = dict(os.environ)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return subprocess.run(
        befehl, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def _setup(ziel, *optionen):
    return _laeuft(["bash", str(SETUP), str(ziel), *optionen])


def _verify(ziel):
    return _laeuft(["bash", str(VERIFY), str(ziel)])


def _pytest(tests, cwd=None):
    return _laeuft(
        [sys.executable, "-m", "pytest", str(tests), "-q", "-p", "no:cacheprovider"],
        cwd=cwd,
    )


def baum(wurzel):
    """Inhalt eines Baums als ``{relativer Pfad: Inhalt-Hash}`` ohne Cache-Artefakte."""
    ergebnis = {}
    for pfad in sorted(wurzel.rglob("*")):
        rel = pfad.relative_to(wurzel)
        if CACHE_TEILE.intersection(rel.parts) or rel.suffix == ".pyc":
            continue
        if pfad.is_dir():
            ergebnis[rel.as_posix()] = "<verzeichnis>"
        else:
            ergebnis[rel.as_posix()] = hashlib.sha256(pfad.read_bytes()).hexdigest()
    return ergebnis


@pytest.fixture(scope="module")
def installation(tmp_path_factory):
    """Vollständige Installation (``--wissen``) als Vorlage für alle Tests."""
    ziel = tmp_path_factory.mktemp("verteilung") / "projekt"
    ergebnis = _setup(ziel, "--wissen")
    assert ergebnis.returncode == 0, ergebnis.stderr
    return ziel


@pytest.fixture()
def ziel(tmp_path, installation):
    """Arbeitskopie der Installation unter ``tmp_path`` (Tests bleiben isoliert).

    Die Kopie ist wie ein echtes Zielprojekt ein Git-Repository: die verteilten
    Session-Tests prüfen ``git check-ignore`` gegen die Ziel-``.gitignore`` (A52).
    """
    kopie = tmp_path / "projekt"
    shutil.copytree(installation, kopie)
    if shutil.which("git"):
        _laeuft(["git", "init", "-q"], cwd=kopie)
    return kopie


# --- T1: Verteilung -------------------------------------------------------


def test_t1_werkzeug_und_test_verteilt(installation):
    assert (installation / "tools" / "neues_projekt.py").is_file()
    assert (installation / "tools" / "tests" / "test_neues_projekt.py").is_file()


def test_t1b_vorlage_und_verify_verteilt(installation):
    # Das Werkzeug liest definitions/wissen-vorlage/ und verweist auf verify.sh.
    assert (installation / "definitions" / "wissen-vorlage" / "index.md").is_file()
    assert (installation / "definitions" / "verify.sh").is_file()


# --- T2: Werkzeug läuft im Zielprojekt ------------------------------------


def test_t2_plan_lauf_im_zielprojekt_aendert_nichts(ziel):
    vorher = baum(ziel)

    ergebnis = _laeuft(
        [sys.executable, "tools/neues_projekt.py"],
        cwd=ziel,
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "Plan" in ergebnis.stdout
    assert baum(ziel) == vorher
    assert not list(ziel.glob("wissen-backup-*.tar.gz"))


# --- T3: verteilte Werkzeug-Tests laufen ----------------------------------


def test_t3_verteilte_tools_tests_laufen(ziel):
    ergebnis = _pytest(ziel / "tools" / "tests")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "passed" in ergebnis.stdout
    assert "failed" not in ergebnis.stdout


# --- T4/T5: Verify und Idempotenz -----------------------------------------


def test_t4_verify_vollinstallation_gruen(ziel):
    ergebnis = _verify(ziel)

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "Setup vollständig" in ergebnis.stdout


def test_t5_zweiter_lauf_ueberschreibt_nicht(ziel):
    dateien = (
        ziel / "tools" / "neues_projekt.py",
        ziel / "tools" / "tests" / "test_neues_projekt.py",
        ziel / "definitions" / "verify.sh",
        ziel / "definitions" / "wissen-vorlage" / "index.md",
    )
    vorher = {pfad: pfad.read_bytes() for pfad in dateien}

    ergebnis = _setup(ziel)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "übersprungen (vorhanden):" in ergebnis.stdout
    assert str(ziel / "tools" / "neues_projekt.py") in ergebnis.stdout
    # Auch die zusätzlich verteilten Ziele (A26-Nachbesserung K3b).
    assert str(ziel / "definitions" / "verify.sh") in ergebnis.stdout
    assert "übersprungen (vorhanden): definitions/wissen-vorlage" in ergebnis.stdout
    assert {pfad: pfad.read_bytes() for pfad in dateien} == vorher


def test_t5b_force_ersetzt_die_kopie(ziel):
    dateien = (
        ziel / "tools" / "neues_projekt.py",
        ziel / "definitions" / "verify.sh",
        ziel / "definitions" / "wissen-vorlage" / "index.md",
    )
    original = {pfad: pfad.read_bytes() for pfad in dateien}
    for pfad in dateien:
        pfad.write_text("# lokal verändert\n", encoding="utf-8")

    ergebnis = _setup(ziel, "--force")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert {pfad: pfad.read_bytes() for pfad in dateien} == original


# --- T6: keine Cache-Artefakte -------------------------------------------


def test_t6_keine_cache_artefakte_in_tools(installation):
    tools = installation / "tools"

    assert not list(tools.rglob("__pycache__"))
    assert not list(tools.rglob("*.pyc"))
    assert not list(tools.rglob(".pytest_cache"))


# --- T7: Single Source / Drift -------------------------------------------


@pytest.mark.skipif(not SPIEGEL.is_dir(), reason="Spiegel tools/ nur im Dev-Repo")
def test_t7_quelle_und_spiegel_sind_inhaltsgleich():
    """Quelle ist ``definitions/tools/``; ``tools/`` ist nur die installierte Kopie."""
    assert baum(QUELLE) == baum(SPIEGEL), (
        "definitions/tools/ und tools/ laufen auseinander — Änderungen nur in "
        "definitions/tools/ vornehmen und den Spiegel per setup.sh --force erneuern"
    )


# --- T14: tools/AGENTS.md im Spiegel (A59) -------------------------------


@pytest.mark.skipif(not SPIEGEL.is_dir(), reason="Spiegel tools/ nur im Dev-Repo")
def test_t14_agents_md_im_spiegel():
    """A59/T14: ``definitions/tools/AGENTS.md`` ist die SOT, ``tools/AGENTS.md`` die Kopie."""
    quelle = QUELLE / "AGENTS.md"
    spiegel = SPIEGEL / "AGENTS.md"

    assert quelle.is_file(), f"{quelle} fehlt (SOT der Werkzeug-Regeln)"
    assert spiegel.is_file(), f"{spiegel} fehlt (Spiegel der SOT)"
    assert spiegel.read_bytes() == quelle.read_bytes(), (
        "tools/AGENTS.md und definitions/tools/AGENTS.md laufen auseinander — "
        "Änderungen in definitions/tools/AGENTS.md vornehmen und spiegeln"
    )


# --- T8: Root-Suite ohne doppelte Basisnamen -----------------------------


@pytest.mark.skipif(not SPIEGEL.is_dir(), reason="Dev-Repo-Wurzel nicht vorhanden")
def test_t8_root_suite_kollektiert_ohne_konflikt():
    ergebnis = _laeuft(
        [sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "no:cacheprovider"],
        cwd=DEFINITIONS.parent,
    )

    ausgabe = ergebnis.stdout + ergebnis.stderr
    assert ergebnis.returncode == 0, ausgabe
    assert "import file mismatch" not in ausgabe
    assert "ERROR collecting" not in ausgabe
    # Der Spiegel wird nicht zusätzlich kollektiert (jede Testdatei genau einmal).
    gesammelt = ergebnis.stdout.splitlines()
    assert not [zeile for zeile in gesammelt if zeile.startswith("tools/")]
    assert any(zeile.startswith("definitions/tools/tests/") for zeile in gesammelt)


# --- T9/T10: Dev-Repo-Selbstlauf und verify.sh im Dev-Layout (W1/W2/K3a) --


def dev_layout_bauen(root):
    """Baut ein Dev-Repo-Layout (``<root>/definitions/`` + Root-``conftest.py``)."""
    shutil.copytree(DEFINITIONS, root / "definitions")
    shutil.copy2(DEFINITIONS.parent / "conftest.py", root / "conftest.py")
    return root


@pytest.mark.skipif(not SPIEGEL.is_dir(), reason="Dev-Repo-Wurzel nicht vorhanden")
def test_t9_dev_selbstlauf_ist_gruen(tmp_path):
    """Dokumentierte Auffrischung: ``setup.sh <dev-repo> --force --wissen`` (W1/W2).

    Der Lauf darf nichts auf sich selbst kopieren (kein zweites ``app/``, kein
    verschachteltes ``definitions/``) und ``wissen/`` nicht überschreiben. Danach
    muss die Root-Suite weiterhin ohne ``import file mismatch`` kollektieren.
    """
    root = dev_layout_bauen(tmp_path / "devrepo")
    (root / "wissen").mkdir()
    (root / "wissen" / "index.md").write_text("MARKER-BESTAND\n", encoding="utf-8")
    vorher = baum(root / "definitions")

    ergebnis = _laeuft(
        ["bash", str(root / "definitions" / "setup.sh"), str(root), "--force", "--wissen"]
    )

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    # 4b/5/10 werden im Dev-Layout übersprungen (Quelle ist bereits da).
    assert ergebnis.stdout.count("übersprungen (Quelle = Ziel)") == 3
    assert baum(root / "definitions") == vorher
    assert not (root / "app").exists()
    assert (root / "wissen" / "index.md").read_text(encoding="utf-8") == "MARKER-BESTAND\n"
    # Der Spiegel wird weiterhin aufgefrischt, aber ohne Cache-Artefakte.
    assert (root / "tools" / "neues_projekt.py").is_file()
    assert (root / "tools" / "tests" / "test_verteilung.py").is_file()
    assert not list((root / "tools").rglob("__pycache__"))

    sammlung = _laeuft(
        [sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "no:cacheprovider"],
        cwd=root,
    )
    assert sammlung.returncode == 0, sammlung.stdout + sammlung.stderr
    assert "import file mismatch" not in sammlung.stdout + sammlung.stderr


@pytest.mark.skipif(not SPIEGEL.is_dir(), reason="Dev-Repo-Wurzel nicht vorhanden")
def test_t10_dev_repo_verify_gruen():
    """``verify.sh .`` im Dev-Repo: ``collect_ignore`` + expliziter ``tools/tests/``-Pfad (K3a)."""
    ergebnis = _verify(DEFINITIONS.parent)

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "Setup vollständig" in ergebnis.stdout


def test_t11_ziel_gleich_quelle_wird_uebersprungen(tmp_path):
    """``setup.sh <definitions>`` kopiert nichts auf sich selbst (W1, auch ``copy_tree``)."""
    root = dev_layout_bauen(tmp_path / "repo")
    werkzeuge_vorher = baum(root / "definitions" / "tools")

    ergebnis = _laeuft(
        ["bash", str(root / "definitions" / "setup.sh"), str(root / "definitions"), "--force"]
    )

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "übersprungen (Quelle = Ziel):" in ergebnis.stdout
    # Werkzeuge (Dateien via install_file, tests/ via copy_tree) bleiben unangetastet
    # und werden nicht in sich selbst gespiegelt.
    assert baum(root / "definitions" / "tools") == werkzeuge_vorher
    assert not (root / "definitions" / "tools" / "tools").exists()
    assert not (root / "definitions" / "tools" / "tests" / "tests").exists()
    assert not (root / "definitions" / "app" / "app").exists()


# --- T12/T13: Graphify-Skill-Snapshot (A44) -------------------------------

SKILL_GRAPHIFY = DEFINITIONS / "skills" / "graphify"
SPIEGEL_SKILL = DEFINITIONS.parent / ".opencode" / "skills" / "graphify"


def test_t12_graphify_skill_wird_verteilt(installation):
    """Der Skill-Snapshot liegt projektlokal unter ``.opencode/skills/graphify/``."""
    skill = installation / ".opencode" / "skills" / "graphify"

    assert (skill / "SKILL.md").is_file()
    assert (skill / "references" / "query.md").is_file()
    assert (skill / ".graphify_version").is_file()


def test_t12b_zweiter_lauf_ueberschreibt_den_skill_nicht(ziel):
    skill = ziel / ".opencode" / "skills" / "graphify" / "SKILL.md"
    skill.write_text("# lokal verändert\n", encoding="utf-8")

    ergebnis = _setup(ziel)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "übersprungen (vorhanden): .opencode/skills/graphify" in ergebnis.stdout
    assert skill.read_text(encoding="utf-8") == "# lokal verändert\n"


@pytest.mark.skipif(not SPIEGEL_SKILL.is_dir(), reason="Skill-Spiegel nur im Dev-Repo")
def test_t13_skill_quelle_und_spiegel_sind_inhaltsgleich():
    assert baum(SKILL_GRAPHIFY) == baum(SPIEGEL_SKILL), (
        "definitions/skills/graphify/ und .opencode/skills/graphify/ laufen "
        "auseinander — Snapshot in definitions/ pflegen, Spiegel per setup.sh erneuern"
    )
    # Keine Cache- oder Ignore-Artefakte im Snapshot.
    assert not list(SKILL_GRAPHIFY.rglob("__pycache__"))
    assert not list(SKILL_GRAPHIFY.rglob(".pytest_cache"))
    assert not list(SKILL_GRAPHIFY.rglob(".gitignore"))


def test_t13b_skill_frontmatter_ist_gueltig():
    text = (SKILL_GRAPHIFY / "SKILL.md").read_text(encoding="utf-8")

    assert text.startswith("---\n")
    kopf = text.split("---", 2)[1]
    felder = {
        zeile.split(":", 1)[0].strip(): zeile.split(":", 1)[1].strip()
        for zeile in kopf.splitlines()
        if ":" in zeile
    }
    assert felder.get("name") == "graphify"
    assert felder.get("description", "").strip('"').strip(), "description ist leer"


# --- A52: Session-Ignore-Muster in der Ziel-.gitignore --------------------

SESSION_MUSTER = (
    "wissen/sessions/*.json",
    "wissen/sessions/**/*.lock",
    "wissen/sessions/postfach/",
    "wissen/aufgaben/.sperren/",
)
GITIGNORE_SESSION_BEGIN = "# Session-Laufzeitdateien (verwaltet von setup.sh)"
GITIGNORE_SESSION_END = "# Ende Session-Laufzeitdateien"


def _gitignore(ziel):
    return (ziel / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_a52_t1_session_muster_bei_erstinstallation(tmp_path):
    """T1: ``setup.sh`` in ein leeres Ziel → alle drei Muster in ``.gitignore``."""
    ziel = tmp_path / "ziel"

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    zeilen = _gitignore(ziel)
    for muster in SESSION_MUSTER:
        assert muster in zeilen
    assert GITIGNORE_SESSION_BEGIN in zeilen
    assert GITIGNORE_SESSION_END in zeilen


def test_a52_t2_zweiter_lauf_aendert_gitignore_nicht(ziel):
    """T2: Idempotenz → zweiter Lauf lässt die Datei byte-identisch."""
    gitignore = ziel / ".gitignore"
    vorher = gitignore.read_bytes()

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert gitignore.read_bytes() == vorher
    zeilen = _gitignore(ziel)
    for muster in SESSION_MUSTER:
        assert zeilen.count(muster) == 1


def test_a52_t3_fremdinhalt_bleibt_erhalten(tmp_path):
    """T3: Fremdinhalt unverändert, Muster werden ergänzt."""
    ziel = tmp_path / "ziel"
    ziel.mkdir()
    fremd = "# eigener Abschnitt\nnode_modules/\ndist/\n"
    (ziel / ".gitignore").write_text(fremd, encoding="utf-8")

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    text = (ziel / ".gitignore").read_text(encoding="utf-8")
    assert text.startswith(fremd)
    zeilen = text.splitlines()
    for muster in SESSION_MUSTER:
        assert muster in zeilen


@pytest.mark.skipif(shutil.which("git") is None, reason="git nicht verfügbar")
def test_a52_t4_log_md_wird_nicht_ignoriert(ziel):
    """T4: ``s<id>.json`` ignoriert (Exit 0), ``log.md`` nicht (Exit 1)."""
    ignoriert = _laeuft(["git", "check-ignore", "wissen/sessions/sabc.json"], cwd=ziel)
    assert ignoriert.returncode == 0, ignoriert.stdout + ignoriert.stderr

    getrackt = _laeuft(["git", "check-ignore", "wissen/sessions/log.md"], cwd=ziel)
    assert getrackt.returncode == 1, getrackt.stdout + getrackt.stderr


@pytest.mark.skipif(shutil.which("git") is None, reason="git nicht verfügbar")
def test_a50_f8_t3_aufgaben_sperren_ignoriert_aufgaben_md_nicht(ziel):
    """T3: ``.sperren/`` ignoriert Sperrdateien, Aufgaben-``.md`` bleiben sichtbar."""
    ignoriert = _laeuft(
        ["git", "check-ignore", "wissen/aufgaben/.sperren/a50.lock"], cwd=ziel
    )
    assert ignoriert.returncode == 0, ignoriert.stdout + ignoriert.stderr

    getrackt = _laeuft(["git", "check-ignore", "wissen/aufgaben/a50.md"], cwd=ziel)
    assert getrackt.returncode == 1, getrackt.stdout + getrackt.stderr


def test_a52_t5_bestandsschutz_und_force(ziel):
    """T5: verwalteter Block nur mit ``--force`` angepasst."""
    gitignore = ziel / ".gitignore"
    original = gitignore.read_text(encoding="utf-8")
    veraltet = original.replace(
        "wissen/sessions/**/*.lock", "wissen/sessions/**/*.lock-veraltet"
    )
    assert veraltet != original
    gitignore.write_text(veraltet, encoding="utf-8")

    ohne_force = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ohne_force.returncode == 0, ohne_force.stdout + ohne_force.stderr
    assert gitignore.read_text(encoding="utf-8") == veraltet

    mit_force = _setup(ziel, "--force", "--no-qmd", "--no-graphify")

    assert mit_force.returncode == 0, mit_force.stdout + mit_force.stderr
    zeilen = _gitignore(ziel)
    for muster in SESSION_MUSTER:
        assert muster in zeilen
    assert "wissen/sessions/**/*.lock-veraltet" not in zeilen


def test_a52_t6_config_json_weiterhin_ignoriert(installation):
    """T6: Regression → die bestehende ``config.json``-Zeile bleibt erhalten."""
    assert "config.json" in _gitignore(installation)


def test_a52_h1_ohne_finalen_newline_kein_ankleben(tmp_path):
    """H1: Ohne finalen Newline wird nichts an die letzte Fremdzeile geklebt."""
    ziel = tmp_path / "ziel"
    ziel.mkdir()
    (ziel / ".gitignore").write_text("dist/", encoding="utf-8")  # kein Zeilenumbruch

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    text = (ziel / ".gitignore").read_text(encoding="utf-8")
    zeilen = text.splitlines()
    assert "dist/" in zeilen
    assert not any(zeile.startswith("dist/#") for zeile in zeilen)
    for muster in SESSION_MUSTER:
        assert muster in zeilen
    # Der zweite Lauf findet den Block und ändert nichts mehr (Idempotenz).
    vorher = (ziel / ".gitignore").read_bytes()
    zweiter = _setup(ziel, "--no-qmd", "--no-graphify")
    assert zweiter.returncode == 0, zweiter.stdout + zweiter.stderr
    assert (ziel / ".gitignore").read_bytes() == vorher


def test_a52_h6_force_laesst_fremdinhalt_unberuehrt(ziel):
    """H6: ``--force`` schreibt nur den Block neu, alles außerhalb bleibt gleich."""
    gitignore = ziel / ".gitignore"
    aussen = "# KOPF\nnode_modules/\nconfig.json\n\n\n# FUSS\ncoverage/\n\n"
    gitignore.write_text(
        "# KOPF\nnode_modules/\nconfig.json\n\n"
        f"{GITIGNORE_SESSION_BEGIN}\n"
        "wissen/sessions/*.json\n"
        "wissen/sessions/**/*.lock-alt\n"
        "wissen/sessions/postfach/\n"
        f"{GITIGNORE_SESSION_END}\n"
        "\n# FUSS\ncoverage/\n\n",
        encoding="utf-8",
    )

    ergebnis = _setup(ziel, "--force", "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    text = gitignore.read_text(encoding="utf-8")
    assert text.split(GITIGNORE_SESSION_BEGIN, 1)[0] == aussen
    zeilen = text.splitlines()
    for muster in SESSION_MUSTER:
        assert zeilen.count(muster) == 1
    assert "wissen/sessions/**/*.lock-alt" not in zeilen


def test_a52_h6_zwei_force_laeufe_sind_stabil(ziel):
    """H6: Zwei ``--force``-Läufe hintereinander erzeugen kein Duplikat."""
    gitignore = ziel / ".gitignore"

    erster = _setup(ziel, "--force", "--no-qmd", "--no-graphify")
    assert erster.returncode == 0, erster.stdout + erster.stderr
    einmal = gitignore.read_bytes()

    zweiter = _setup(ziel, "--force", "--no-qmd", "--no-graphify")
    assert zweiter.returncode == 0, zweiter.stdout + zweiter.stderr

    assert gitignore.read_bytes() == einmal
    zeilen = einmal.decode("utf-8").splitlines()
    assert zeilen.count(GITIGNORE_SESSION_BEGIN) == 1
    assert zeilen.count(GITIGNORE_SESSION_END) == 1
    for muster in SESSION_MUSTER:
        assert zeilen.count(muster) == 1


# --- A51: pre-commit-Hook der Commit-Barriere (P4) --------------------------


def test_a51_t1_pre_commit_hook_installiert(tmp_path):
    """T1: ``setup.sh`` in ein Git-Repository installiert den ausführbaren Hook."""
    ziel = tmp_path / "projekt"
    ziel.mkdir()
    _laeuft(["git", "init", "-q"], cwd=ziel)

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    hook = ziel / ".git" / "hooks" / "pre-commit"
    assert hook.is_file()
    assert os.access(hook, os.X_OK)
    assert "A51/P4" in hook.read_text(encoding="utf-8")


def test_a51_t2_fremder_hook_bleibt_unangetastet(tmp_path):
    """T2: Ein vorhandener fremder Hook ohne Kennung wird nicht überschrieben."""
    ziel = tmp_path / "projekt"
    ziel.mkdir()
    _laeuft(["git", "init", "-q"], cwd=ziel)
    hook = ziel / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\necho fremd\n", encoding="utf-8")

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\necho fremd\n"
    assert "übersprungen (fremder Hook)" in ergebnis.stdout


def test_a51_t3_ohne_git_kein_hook_und_kein_fehler(tmp_path):
    """T3: Ohne Git-Repository bleibt das Setup erfolgreich, nur ohne Hook."""
    ziel = tmp_path / "projekt"

    ergebnis = _setup(ziel, "--no-qmd", "--no-graphify")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert not (ziel / ".git" / "hooks" / "pre-commit").exists()
    assert "kein Git-Repository" in ergebnis.stdout
