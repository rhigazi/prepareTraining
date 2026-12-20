"""Tests für das Statusmodell der Sessions (A54/P2, T3).

Registry-Felder ``aufgabe``, ``taetigkeit``, ``letzte_antwort`` und
``arbeitsstatus`` sowie ihre Anzeige in ``session.py status``. Alle Tests
arbeiten auf ``tmp_path``-Bundles mit injizierter Zeit.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402

JETZT = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)
STARTZEIT = "4242.17"
BOOT = "boot-test"


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    wurzel = tmp_path / "wissen"
    (wurzel / "aufgaben").mkdir(parents=True)
    monkeypatch.setenv("BUNDLE_ROOT", str(wurzel))
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "halter_pid", lambda parent_map=None: os.getpid())
    return wurzel


def _start(tmp_path, session_id="abc"):
    return session.main(
        ["start", "--session", session_id, "--verzeichnis", str(tmp_path)]
    )


def _eintrag(bundle, session_id="abc"):
    return json.loads(
        (bundle / "sessions" / f"s{session_id}.json").read_text(encoding="utf-8")
    )


def _aufgabe(bundle, name="a99-test"):
    pfad = bundle / "aufgaben" / f"{name}.md"
    pfad.write_text("# Ziel\n\nTestaufgabe.\n", encoding="utf-8")
    return pfad


# --- T3: Statusmodell -----------------------------------------------------


def test_a54_p2_start_legt_statusfelder_an(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK

    eintrag = _eintrag(bundle)
    assert eintrag["aufgabe"] == ""
    assert eintrag["taetigkeit"] == ""
    assert eintrag["letzte_antwort"] == ""
    assert eintrag["arbeitsstatus"] == session.STANDARD_ARBEITSSTATUS


def test_a54_p2_claim_setzt_aufgabe_und_arbeitet(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK
    _aufgabe(bundle)

    assert session.main(["claim", "a99-test", "--session", "abc"]) == session.EXIT_OK

    eintrag = _eintrag(bundle)
    assert eintrag["aufgabe"] == "a99-test"
    assert eintrag["arbeitsstatus"] == "arbeitet"


def test_a54_p2_release_setzt_fertig_und_leert_aufgabe(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK
    _aufgabe(bundle)
    assert session.main(["claim", "a99-test", "--session", "abc"]) == session.EXIT_OK

    assert session.main(["release", "a99-test", "--session", "abc"]) == session.EXIT_OK

    eintrag = _eintrag(bundle)
    assert eintrag["aufgabe"] == ""
    assert eintrag["arbeitsstatus"] == "fertig"


def test_a54_p2_arbeitsstatus_befehl(bundle, tmp_path, capsys):
    assert _start(tmp_path) == session.EXIT_OK

    assert (
        session.main(
            [
                "arbeitsstatus",
                "--status",
                "blockiert",
                "--taetigkeit",
                "Warte auf Review",
                "--session",
                "abc",
            ]
        )
        == session.EXIT_OK
    )
    eintrag = _eintrag(bundle)
    assert eintrag["arbeitsstatus"] == "blockiert"
    assert eintrag["taetigkeit"] == "Warte auf Review"

    assert (
        session.main(["arbeitsstatus", "--status", "quatsch", "--session", "abc"])
        == session.EXIT_EINGABE
    )


def test_a54_p2_antwort_setzt_letzte_antwort(bundle, tmp_path):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK

    assert (
        session.main(
            ["nachricht", "senden", "--an", "def", "--text", "Frage", "--session", "abc"]
        )
        == session.EXIT_OK
    )
    assert _eintrag(bundle)["letzte_antwort"] == ""

    assert (
        session.main(
            [
                "nachricht",
                "senden",
                "--an",
                "abc",
                "--text",
                "Antwort",
                "--art",
                "antwort",
                "--session",
                "def",
            ]
        )
        == session.EXIT_OK
    )
    assert _eintrag(bundle, "def")["letzte_antwort"] == JETZT.isoformat()


def test_a54_p2_status_zeigt_alle_felder(bundle, tmp_path, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert (
        session.main(
            ["nachricht", "senden", "--an", "abc", "--text", "Auftrag", "--session", "def"]
        )
        == session.EXIT_OK
    )
    session.main(
        ["arbeitsstatus", "--status", "wartet", "--taetigkeit", "Kaffee", "--session", "abc"]
    )

    assert session.main(["status"]) == session.EXIT_OK

    ausgabe = capsys.readouterr().out
    for stelle in (
        "Aufgabe",
        "Tätigkeit",
        "Arbeitsstatus",
        "Subagenten",
        "ungelesene Nachrichten",
        "letzte Antwort",
    ):
        assert stelle in ausgabe


def test_a54_p2_alte_registry_ohne_felder_bleibt_lesbar(bundle, capsys):
    alt = {
        "id": "abc",
        "rolle": "PM",
        "verzeichnis": ".",
        "pid": os.getpid(),
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "gestartet": JETZT.isoformat(),
        "heartbeat": JETZT.isoformat(),
        "unter_agenten": [],
        "sperren": [],
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    verzeichnis = bundle / "sessions"
    verzeichnis.mkdir(parents=True)
    (verzeichnis / "sabc.json").write_text(json.dumps(alt), encoding="utf-8")

    assert session.main(["status"]) == session.EXIT_OK
    ausgabe = capsys.readouterr().out
    assert "abc" in ausgabe
    assert "Arbeitsstatus" in ausgabe
