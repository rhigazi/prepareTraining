"""Tests für Datei-Sperren und die Commit-Barriere (A51, T1–T5).

Die Tests arbeiten ausschließlich auf ``tmp_path``-Bundles; Sperrdateien liegen
unter ``wissen/aufgaben/.sperren/dateien/<sha256>.json``. Zeit und
Lebendigkeitsprobe werden injiziert, damit TTL- und Totenfälle deterministisch
sind. Der Hook-Test legt ein eigenes temporäres Git-Repository an.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pruefe_sperren  # noqa: E402
import session  # noqa: E402
import session_abgleich  # noqa: E402

JETZT = datetime(2026, 12, 12, 12, 0, 0, tzinfo=timezone.utc)
TTL = 900
STARTZEIT = "4242.17"
BOOT = "boot-test"
HOOK_QUELLE = Path(__file__).resolve().parents[2] / "git-hooks" / "pre-commit"


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    (wurzel / "aufgaben").mkdir(parents=True)
    monkeypatch.setenv("BUNDLE_ROOT", str(wurzel))
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "halter_pid", lambda parent_map=None: os.getpid())
    return wurzel


def _registriere(bundle, session_id="abc", lebendig=True, sperren=()):
    """Registriert eine Session; ``lebendig=False`` erzwingt eine tote Identität."""
    eintrag = {
        "id": session_id,
        "rolle": "coder",
        "verzeichnis": ".",
        "pid": os.getpid(),
        "prozess_start": STARTZEIT if lebendig else "0.0",
        "boot_id": BOOT if lebendig else "boot-anderer",
        "gestartet": JETZT.isoformat(),
        "heartbeat": JETZT.isoformat(),
        "unter_agenten": [],
        "sperren": list(sperren),
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    session.schreibe_registry(eintrag)
    return eintrag


def _aufgabe(bundle, name, dateien=()):
    """Aufgabendatei mit ``# Betroffene Dateien``."""
    kopf = "---\ntype: Task\ntitle: Testaufgabe\n---\n\n# Ziel\n\nTestaufgabe.\n"
    if dateien:
        kopf += "\n# Betroffene Dateien\n\n"
        kopf += "\n".join(f"`{datei}`" for datei in dateien) + "\n"
    pfad = bundle / "aufgaben" / f"{name}.md"
    pfad.write_text(kopf, encoding="utf-8")
    return pfad


def _claim(name, session_id="abc", *extra):
    return session.main(["claim", name, "--session", session_id, *extra])


def _release(name, session_id="abc"):
    return session.main(["release", name, "--session", session_id])


def _datei_claim(datei, session_id="abc"):
    return session.main(["datei", "claim", datei, "--session", session_id])


def _datei_sperrdatei(datei: str) -> Path:
    return session.datei_sperr_pfad(datei)


def _lies_datei_sperre(datei: str) -> dict:
    return json.loads(_datei_sperrdatei(datei).read_text(encoding="utf-8"))


def _schreibe_datei_sperre(bundle, datei, halter="xyz", aufgabe="", erneuert=None):
    """Datei-Sperre direkt anlegen (für Alters-/Totenfälle ohne Claim)."""
    zeit = erneuert or JETZT
    inhalt = {
        "pfad": session._normalisiere_datei(datei),
        "halter": halter,
        "aufgabe": aufgabe,
        "seit": zeit.isoformat(),
        "erneuert": zeit.isoformat(),
        "ttl_sekunden": TTL,
    }
    ziel = _datei_sperrdatei(datei)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(
        json.dumps(inhalt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return ziel


def _probe_mit(lebendige_pids):
    """Injizierte Probe: nur die genannten PIDs existieren."""

    def probe(pid):
        lebt = pid in lebendige_pids
        return session_abgleich.Probe(
            pid_existiert=lebt,
            prozess_start=STARTZEIT if lebt else "",
            boot_id=BOOT if lebt else "",
        )

    return probe


def _logzeilen(bundle):
    pfad = bundle / "sessions" / "log.md"
    if not pfad.is_file():
        return []
    return pfad.read_text(encoding="utf-8").splitlines()


# --- T1: Datei-Claim, Konflikt und Normalisierung ---------------------------


def test_t1_datei_claim_legt_sperre_und_blockt_fremde(bundle, capsys):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz")
    datei = "definitions/app/static/js/liste.js"

    assert _datei_claim(datei, "abc") == session.EXIT_OK

    erwartet = hashlib.sha256(datei.encode("utf-8")).hexdigest() + ".json"
    assert _datei_sperrdatei(datei).name == erwartet
    assert _datei_sperrdatei(datei).parent.name == "dateien"
    sperre = _lies_datei_sperre(datei)
    assert set(sperre) == set(session.DATEI_SPERR_FELDER)
    assert sperre["pfad"] == datei
    assert sperre["halter"] == "abc"
    assert sperre["aufgabe"] == ""
    assert sperre["erneuert"] == JETZT.isoformat()

    assert _datei_claim(datei, "xyz") == session.EXIT_KONFLIKT
    fehler = capsys.readouterr().err
    assert "sabc" in fehler
    assert datei in fehler

    # Normalisierung: ``./x`` trifft dieselbe Sperre und erneuert sie nur.
    assert _datei_claim(f"./{datei}", "abc") == session.EXIT_OK
    assert len(list(_datei_sperrdatei(datei).parent.glob("*.json"))) == 1


# --- T2: Kopplung Aufgabe → Dateien (atomar) --------------------------------


def test_t2_aufgaben_claim_sperrt_alle_dateien(bundle):
    _registriere(bundle, "abc")
    dateien = ["definitions/a.py", "definitions/b.py", "definitions/c.py"]
    _aufgabe(bundle, "a", dateien)

    assert _claim("a") == session.EXIT_OK

    for datei in dateien:
        sperre = _lies_datei_sperre(datei)
        assert sperre["halter"] == "abc"
        assert sperre["aufgabe"] == "a"


def test_t2b_teilkonflikt_rollt_alle_neuen_sperren_zurueck(bundle):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz")
    dateien = ["definitions/a.py", "definitions/b.py", "definitions/c.py"]
    _aufgabe(bundle, "a", dateien)
    # b gehört bereits einer anderen Session (Einzel-Datei-Claim, ohne Aufgabe).
    assert _datei_claim("definitions/b.py", "xyz") == session.EXIT_OK

    assert _claim("a") == session.EXIT_KONFLIKT

    assert not (bundle / "aufgaben" / ".sperren" / "a.lock").exists()
    assert not _datei_sperrdatei("definitions/a.py").exists()
    assert not _datei_sperrdatei("definitions/c.py").exists()
    assert session.lade_registry("abc")["sperren"] == []
    # Die fremde Sperre bleibt unberührt.
    assert _lies_datei_sperre("definitions/b.py")["halter"] == "xyz"


# --- T3: Release gibt Datei-Sperren mit frei --------------------------------


def test_t3_release_gibt_datei_sperren_frei(bundle):
    _registriere(bundle, "abc")
    dateien = ["definitions/a.py", "definitions/b.py", "definitions/c.py"]
    _aufgabe(bundle, "a", dateien)
    assert _claim("a") == session.EXIT_OK

    assert _release("a") == session.EXIT_OK

    verzeichnis = bundle / "aufgaben" / ".sperren" / "dateien"
    assert not list(verzeichnis.glob("*.json"))
    release_zeilen = [z for z in _logzeilen(bundle) if "Sperre freigegeben: a" in z]
    assert len(release_zeilen) == 1
    assert "Datei-Sperren:" in release_zeilen[0]


# --- T4: Aufräumen toter Datei-Sperren --------------------------------------


def test_t4_abgleich_gibt_datei_sperren_toter_halter_frei(bundle):
    _registriere(bundle, "xyz", lebendig=False)
    _schreibe_datei_sperre(bundle, "definitions/x.py", halter="xyz")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not _datei_sperrdatei("definitions/x.py").exists()
    assert any("definitions/x.py" in z for z in _logzeilen(bundle))
    assert not (bundle / "sessions" / "sxyz.json").exists()


def test_t4b_lebender_halter_behaelt_datei_sperre(bundle):
    _registriere(bundle, "abc")
    _schreibe_datei_sperre(bundle, "definitions/x.py", halter="abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit({os.getpid()}), jetzt=JETZT) == 0

    assert _datei_sperrdatei("definitions/x.py").exists()
    assert not any("definitions/x.py" in z for z in _logzeilen(bundle))


# --- T5: Commit-Barriere (Prüfer-Logik) ------------------------------------


def test_t5_pruefer_blockt_fremd_erlaubt_eigen_und_frei(bundle, monkeypatch, capsys):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz")
    assert _datei_claim("definitions/x.py", "abc") == session.EXIT_OK
    assert _datei_claim("definitions/y.py", "xyz") == session.EXIT_OK
    monkeypatch.setenv("OPENCODE_SESSION_ID", "abc")

    # Eigene Sperre und freie Datei passieren.
    monkeypatch.setattr(
        pruefe_sperren,
        "gestagte_dateien",
        lambda wurzel=None: ["definitions/x.py", "definitions/frei.py"],
    )
    assert pruefe_sperren.main([]) == session.EXIT_OK

    # Fremde Sperre blockt mit klarer Meldung.
    monkeypatch.setattr(
        pruefe_sperren, "gestagte_dateien", lambda wurzel=None: ["definitions/y.py"]
    )
    assert pruefe_sperren.main([]) == session.EXIT_KONFLIKT
    fehler = capsys.readouterr().err
    assert "sxyz" in fehler
    assert "definitions/y.py" in fehler

    # --force ohne Vermerk ist ein Eingabefehler.
    assert pruefe_sperren.main(["--force"]) == session.EXIT_EINGABE

    # --force mit Vermerk lässt durch und protokolliert.
    assert (
        pruefe_sperren.main(["--force", "--vermerk", "Projektleitung: Notfall"])
        == session.EXIT_OK
    )
    assert any(
        "Vermerk: Projektleitung: Notfall" in zeile for zeile in _logzeilen(bundle)
    )


def test_t5b_abgelaufene_sperre_toter_halter_blockt_nicht(bundle, monkeypatch):
    _registriere(bundle, "xyz", lebendig=False)
    _schreibe_datei_sperre(
        bundle, "definitions/y.py", halter="xyz", erneuert=JETZT - timedelta(hours=2)
    )
    monkeypatch.setattr(
        pruefe_sperren, "gestagte_dateien", lambda wurzel=None: ["definitions/y.py"]
    )

    assert (
        pruefe_sperren.main([], probe=_probe_mit(set()), zeit=JETZT) == session.EXIT_OK
    )


@pytest.mark.skipif(not HOOK_QUELLE.is_file(), reason="Hook-Quelle nur im Definitions-Repo")
def test_t5c_pre_commit_hook_script(tmp_path, monkeypatch):
    """Der echte Hook blockt fremd gesperrte Dateien und erlaubt --force mit Vermerk."""
    bundle = tmp_path / "wissen"
    (bundle / "aufgaben").mkdir(parents=True)
    monkeypatch.setenv("BUNDLE_ROOT", str(bundle))

    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / "heiss.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "heiss.py"], cwd=repo, check=True)
    # Der Hook sucht tools/pruefe_sperren.py in der Projektwurzel.
    (repo / "tools").symlink_to(
        Path(pruefe_sperren.__file__).resolve().parent, target_is_directory=True
    )
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(HOOK_QUELLE, hook)
    hook.chmod(0o755)

    umgebung = dict(
        os.environ, BUNDLE_ROOT=str(bundle), OPENCODE_SESSION_ID="abc"
    )

    # Lebendiger fremder Halter (der Testprozess selbst) mit frischer Lease.
    probe = session_abgleich.umgebungsprobe(os.getpid())
    session.schreibe_registry(
        {
            "id": "xyz",
            "rolle": "coder",
            "pid": os.getpid(),
            "prozess_start": probe.prozess_start,
            "boot_id": probe.boot_id,
            "heartbeat": session.jetzt().isoformat(),
        }
    )
    _schreibe_datei_sperre(bundle, "heiss.py", halter="xyz")

    blockiert = subprocess.run(
        [str(hook)], cwd=repo, env=umgebung, capture_output=True, text=True, check=False
    )
    assert blockiert.returncode == session.EXIT_KONFLIKT
    assert "sxyz" in blockiert.stderr

    erlaubt = subprocess.run(
        [str(hook)],
        cwd=repo,
        env=dict(umgebung, PMTOOL_SPERREN_FORCE="Projektleitung: Notfall"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert erlaubt.returncode == session.EXIT_OK
    assert "Vermerk: Projektleitung: Notfall" in (
        bundle / "sessions" / "log.md"
    ).read_text(encoding="utf-8")
