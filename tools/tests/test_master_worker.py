"""Tests für das Master-Worker-Protokoll in ``session.py`` (A54).

Pakete: P3 Push, P4 Wache, P5 Eskalation, P6 Automationen. Alle Tests laufen
auf ``tmp_path``-Bundles; ``opencode``, Zeit und Prozesse werden gefälscht –
nie wird eine echte Session angestoßen oder unterbrochen.
"""

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402

BUNDLE_UMGEBUNG = "BUNDLE_ROOT"
STARTZEIT = "4242.17"
BOOT = "boot-test"
JETZT = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(wurzel))
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    return wurzel


def _start(tmp_path, session_id):
    return session.main(
        ["start", "--session", session_id, "--verzeichnis", str(tmp_path)]
    )


def _registry(bundle, session_id, **felder):
    """Registry-Eintrag direkt schreiben (Format A45 + optionale Felder)."""
    eintrag = {
        "id": session_id,
        "rolle": "coder",
        "name": "",
        "verzeichnis": "/tmp/test",
        "pid": 4242,
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "gestartet": JETZT.isoformat(),
        "heartbeat": JETZT.isoformat(),
        "unter_agenten": [],
        "sperren": [],
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    eintrag.update(felder)
    verzeichnis = bundle / "sessions"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"s{session_id}.json"
    pfad.write_text(json.dumps(eintrag), encoding="utf-8")
    return pfad


def _nachricht(bundle, an, von="abc", art="auftrag", bezug="", zeit=None, text="Hallo"):
    """Nachricht direkt ins Postfach legen (Format ab A54/P1)."""
    zeit = zeit or JETZT
    inbox = bundle / "sessions" / an / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    name = f"{zeit.strftime('%Y%m%dT%H%M%S%fZ')}-{von}.json"
    daten = {
        "id": name.removesuffix(".json"),
        "art": art,
        "bezug": bezug,
        "faellig": "",
        "prioritaet": "",
        "von": von,
        "an": an,
        "zeit": zeit.isoformat(),
        "text": text,
        "betreff": "",
    }
    (inbox / name).write_text(json.dumps(daten), encoding="utf-8")
    return daten["id"]


def _fake_opencode(tmp_path, monkeypatch, code=0, schlaf=0):
    """Fake-``opencode`` im PATH; schreibt seine Argumente zeilenweise ins Log."""
    bin_verzeichnis = tmp_path / "bin"
    bin_verzeichnis.mkdir(exist_ok=True)
    log = tmp_path / "opencode-aufrufe.log"
    skript = bin_verzeichnis / "opencode"
    skript.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$@\" >> '{log}'\n"
        f"sleep {schlaf}\n"
        f"exit {code}\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_verzeichnis}:{os.environ.get('PATH', '')}")
    return log


def _fake_opencode_antworten(tmp_path, monkeypatch, liste="[]", erstellt="{}"):
    """Fake-``opencode``, der je Operation eine vorbereitete JSON-Antwort liefert."""
    bin_verzeichnis = tmp_path / "bin"
    bin_verzeichnis.mkdir(exist_ok=True)
    log = tmp_path / "opencode-aufrufe.log"
    liste_datei = tmp_path / "liste.json"
    erstellt_datei = tmp_path / "erstellt.json"
    liste_datei.write_text(liste, encoding="utf-8")
    erstellt_datei.write_text(erstellt, encoding="utf-8")
    skript = bin_verzeichnis / "opencode"
    skript.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$@\" >> '{log}'\n"
        'case "$*" in\n'
        f"  *automation.list*) cat '{liste_datei}' ;;\n"
        f"  *automation.create*) cat '{erstellt_datei}' ;;\n"
        "  *) echo '{}' ;;\n"
        "esac\n"
        "exit 0\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_verzeichnis}:{os.environ.get('PATH', '')}")
    return log


def _log(bundle):
    return (bundle / "sessions" / "log.md").read_text(encoding="utf-8")


def _warte_auf(pfad, frist=5.0):
    """Wartet, bis ein Hintergrund-Prozess in die Logdatei geschrieben hat."""
    beginn = time.monotonic()
    while time.monotonic() - beginn < frist:
        if pfad.is_file() and pfad.read_text(encoding="utf-8").strip():
            return pfad.read_text(encoding="utf-8")
        time.sleep(0.05)
    return pfad.read_text(encoding="utf-8") if pfad.is_file() else ""


# --- P3: Push -------------------------------------------------------------


def test_a54_p3_push_baut_befehl_und_loggt_erfolg(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode(tmp_path, monkeypatch)

    code = session.main(
        ["push", "abc", "--text", "Bitte Status", "--warten"]
    )

    assert code == session.EXIT_OK
    assert log.read_text(encoding="utf-8").splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte Status",
    ]
    assert "Push an sabc: ok" in _log(bundle)


def test_a54_p3_push_fehler_wird_geloggt(bundle, tmp_path, monkeypatch, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    _fake_opencode(tmp_path, monkeypatch, code=3)

    code = session.main(
        ["push", "abc", "--text", "x", "--warten"]
    )

    assert code != session.EXIT_OK
    assert "Push an sabc: fehlgeschlagen" in _log(bundle)


def test_a54_p3_push_ohne_opencode(bundle, tmp_path, monkeypatch, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.setenv("PATH", str(leer))

    code = session.main(["push", "abc", "--text", "x"])

    assert code == session.EXIT_EINGABE
    assert "opencode" in capsys.readouterr().err.lower()


def test_a54_p3_push_hintergrund_kehrt_sofort_zurueck(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    _fake_opencode(tmp_path, monkeypatch, schlaf=3)

    beginn = time.monotonic()
    code = session.main(["push", "abc", "--text", "x"])
    dauer = time.monotonic() - beginn

    assert code == session.EXIT_OK
    assert dauer < 2.0
    assert "Push an sabc: gestartet" in _log(bundle)


# --- P4: Wache ------------------------------------------------------------


def test_a54_p4_wache_meldet_alten_heartbeat(bundle, capsys):
    _registry(bundle, "abc", heartbeat=(JETZT - timedelta(minutes=20)).isoformat())

    code = session.main(["wache"])

    assert code == session.EXIT_AUFFAELLIG
    ausgabe = capsys.readouterr().out
    assert "sabc" in ausgabe
    assert "Heartbeat" in ausgabe


def test_a54_p4_wache_frist_ueberschreibt_und_junge_heartbeats_sind_ok(
    bundle, capsys
):
    _registry(bundle, "abc", heartbeat=(JETZT - timedelta(minutes=20)).isoformat())

    assert session.main(["wache", "--frist", "3600"]) == session.EXIT_OK
    assert "Keine Auffälligkeiten" in capsys.readouterr().out


def test_a54_p4_wache_meldet_alte_ungelesene_nachricht(bundle, capsys):
    _registry(bundle, "abc")
    _nachricht(bundle, "abc", art="auftrag", zeit=JETZT - timedelta(minutes=20))

    code = session.main(["wache"])

    assert code == session.EXIT_AUFFAELLIG
    assert "Nachricht" in capsys.readouterr().out


def test_a54_p4_wache_meldet_junge_nachricht_nicht(bundle, capsys):
    _registry(bundle, "abc")
    _nachricht(bundle, "abc", art="auftrag", zeit=JETZT - timedelta(minutes=1))

    assert session.main(["wache"]) == session.EXIT_OK


def test_a54_p4_wache_meldet_sperre_ueber_ttl(bundle, capsys):
    _registry(bundle, "abc")
    sperren = bundle / "aufgaben" / ".sperren"
    sperren.mkdir(parents=True)
    (sperren / "a99-test.lock").write_text(
        json.dumps(
            {
                "aufgabe": "a99-test",
                "halter": "abc",
                "rolle": "coder",
                "unter_agenten": [],
                "seit": (JETZT - timedelta(minutes=30)).isoformat(),
                "erneuert": (JETZT - timedelta(minutes=30)).isoformat(),
                "ttl_sekunden": 900,
                "dateien": [],
            }
        ),
        encoding="utf-8",
    )

    code = session.main(["wache"])

    assert code == session.EXIT_AUFFAELLIG
    assert "Sperre" in capsys.readouterr().out


def test_a54_p4_wache_meldet_statusabfrage_ohne_antwort(bundle, capsys):
    _registry(bundle, "abc")
    abfrage = _nachricht(
        bundle,
        "abc",
        von="master",
        art="statusabfrage",
        zeit=JETZT - timedelta(minutes=20),
    )

    assert session.main(["wache"]) == session.EXIT_AUFFAELLIG
    assert "Statusabfrage ohne Antwort" in capsys.readouterr().out

    _nachricht(
        bundle,
        "master",
        von="abc",
        art="antwort",
        bezug=abfrage,
        zeit=JETZT - timedelta(minutes=19),
    )
    assert session.main(["wache"]) == session.EXIT_OK


def test_a54_p4_wache_ignoriert_beendete_sessions(bundle, capsys):
    _registry(
        bundle,
        "abc",
        status="beendet",
        heartbeat=(JETZT - timedelta(hours=2)).isoformat(),
    )

    assert session.main(["wache"]) == session.EXIT_OK


# --- P5: Eskalation -------------------------------------------------------


def test_a54_p5_stufe1_stoesst_erneut_an(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode(tmp_path, monkeypatch)

    code = session.main(
        ["eskaliere", "abc", "--stufe", "1", "--text", "Bitte melden"]
    )

    assert code == session.EXIT_OK
    assert _warte_auf(log).splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte melden",
    ]
    assert "Eskalation Stufe 1" in _log(bundle)


def test_a54_p5_stufe2_unterbricht_session(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode(tmp_path, monkeypatch)

    code = session.main(["eskaliere", "abc", "--stufe", "2"])

    assert code == session.EXIT_OK
    assert log.read_text(encoding="utf-8").splitlines() == [
        "api",
        "session.interrupt",
        "--param",
        "sessionID=abc",
    ]
    assert "Eskalation Stufe 2" in _log(bundle)


def test_a54_p5_stufe3_ohne_telegram_nur_hinweis(bundle, capsys):
    assert _start(Path(bundle.parent), "abc") == session.EXIT_OK

    code = session.main(["eskaliere", "abc", "--stufe", "3"])

    assert code == session.EXIT_OK
    ausgabe = capsys.readouterr().out
    assert "Telegram" in ausgabe
    assert "nicht konfiguriert" in ausgabe


def test_a54_p5_ungueltige_stufe(bundle, tmp_path):
    assert _start(tmp_path, "abc") == session.EXIT_OK

    assert (
        session.main(["eskaliere", "abc", "--stufe", "4"])
        == session.EXIT_EINGABE
    )


def test_a54_p5_t7d_doppelte_stufe1_ohne_zweiten_push(
    bundle, tmp_path, monkeypatch, capsys
):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode(tmp_path, monkeypatch)
    befehl = ["eskaliere", "abc", "--stufe", "1", "--text", "Bitte melden"]

    assert session.main(befehl) == session.EXIT_OK
    assert _warte_auf(log).splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte melden",
    ]

    assert session.main(befehl) == session.EXIT_OK

    assert log.read_text(encoding="utf-8").splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte melden",
    ]
    assert _log(bundle).count("Eskalation Stufe 1") == 1
    assert "übersprungen" in capsys.readouterr().out


def test_a54_p5_t7d_stufe2_nach_stufe1_ohne_erneuten_push(
    bundle, tmp_path, monkeypatch
):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode(tmp_path, monkeypatch)

    assert (
        session.main(
            ["eskaliere", "abc", "--stufe", "1", "--text", "Bitte melden"]
        )
        == session.EXIT_OK
    )
    assert _warte_auf(log).splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte melden",
    ]

    assert session.main(["eskaliere", "abc", "--stufe", "2"]) == session.EXIT_OK
    # Stufe 1 ist erreichbar gewesen: ein erneuter Stufe-1-Lauf pusht nicht.
    assert session.main(["eskaliere", "abc", "--stufe", "1"]) == session.EXIT_OK

    zeilen = log.read_text(encoding="utf-8").splitlines()
    assert zeilen.count("run") == 1
    assert zeilen[-4:] == ["api", "session.interrupt", "--param", "sessionID=abc"]
    assert _log(bundle).count("Eskalation Stufe 1") == 1
    assert _log(bundle).count("Eskalation Stufe 2") == 1


# --- P6: Automationen -----------------------------------------------------


def test_a54_p6_automation_idempotent(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode_antworten(tmp_path, monkeypatch, liste="[]", erstellt='{"id": "auto_1"}')

    assert session.main(["automation", "einrichten", "--session", "abc"]) == session.EXIT_OK
    # Der Server kennt die Automation danach – Liste nachziehen.
    (tmp_path / "liste.json").write_text(
        json.dumps([{"id": "auto_1", "name": "kanalpruefung:abc"}]), encoding="utf-8"
    )
    assert session.main(["automation", "einrichten", "--session", "abc"]) == session.EXIT_OK

    aufrufe = log.read_text(encoding="utf-8")
    assert aufrufe.count("experimental.automation.create") == 1

    # Dritter Lauf: bestehende Automation wird erkannt, nichts Neues angelegt.
    log.unlink()
    assert session.main(["automation", "einrichten", "--session", "abc"]) == session.EXIT_OK
    assert "experimental.automation.create" not in log.read_text(encoding="utf-8")


def test_a54_p6_automation_payload(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode_antworten(tmp_path, monkeypatch)

    assert session.main(["automation", "einrichten", "--session", "abc"]) == session.EXIT_OK

    aufrufe = log.read_text(encoding="utf-8").splitlines()
    assert "experimental.automation.create" in aufrufe
    nutzlast = json.loads(aufrufe[aufrufe.index("-d") + 1])
    assert nutzlast["sessionID"] == "abc"
    assert nutzlast["name"] == "kanalpruefung:abc"
    assert nutzlast["trigger"] == {"type": "every", "every": "10 minutes"}
    assert nutzlast["action"]["type"] == "prompt"


def test_a54_p6_ende_entfernt_eigene_automation(bundle, tmp_path, monkeypatch):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    log = _fake_opencode_antworten(
        tmp_path, monkeypatch, liste="[]", erstellt='{"id": "auto_1"}'
    )
    assert (
        session.main(["automation", "einrichten", "--session", "abc"])
        == session.EXIT_OK
    )
    # Der Server kennt die Automation jetzt – Liste nachziehen.
    (tmp_path / "liste.json").write_text(
        json.dumps([{"id": "auto_1", "name": "kanalpruefung:abc"}]),
        encoding="utf-8",
    )

    assert session.main(["ende", "--session", "abc"]) == session.EXIT_OK

    aufrufe = log.read_text(encoding="utf-8")
    assert "experimental.automation.pause" in aufrufe
    assert "automationID=auto_1" in aufrufe


def test_a54_p6_automation_ohne_opencode(bundle, tmp_path, monkeypatch, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.setenv("PATH", str(leer))

    code = session.main(["automation", "einrichten", "--session", "abc"])

    assert code == session.EXIT_EINGABE
    assert "opencode" in capsys.readouterr().err.lower()


def test_a54_p6_wache_legt_master_automation_an(bundle, tmp_path, monkeypatch):
    _registry(bundle, "master1", rolle="PM", name="Master")
    log = _fake_opencode_antworten(
        tmp_path, monkeypatch, liste="[]", erstellt='{"id": "auto_w"}'
    )

    assert session.main(["automation", "wache"]) == session.EXIT_OK

    aufrufe = log.read_text(encoding="utf-8").splitlines()
    assert aufrufe.count("experimental.automation.create") == 1
    nutzlast = json.loads(aufrufe[aufrufe.index("-d") + 1])
    assert nutzlast["sessionID"] == "master1"
    assert nutzlast["name"] == "wache:master"
    assert nutzlast["trigger"] == {"type": "every", "every": "10 minutes"}
    assert nutzlast["action"]["type"] == "prompt"
    assert "tools/session.py wache" in nutzlast["action"]["prompt"]


def test_a54_p6_wache_idempotent(bundle, tmp_path, monkeypatch):
    _registry(bundle, "master1", rolle="PM", name="Master")
    log = _fake_opencode_antworten(
        tmp_path,
        monkeypatch,
        liste=json.dumps([{"id": "auto_w", "name": "wache:master"}]),
    )

    assert session.main(["automation", "wache"]) == session.EXIT_OK

    assert "experimental.automation.create" not in log.read_text(encoding="utf-8")


def test_a54_p6_wache_ohne_opencode(bundle, tmp_path, monkeypatch, capsys):
    _registry(bundle, "master1", rolle="PM", name="Master")
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.setenv("PATH", str(leer))

    code = session.main(["automation", "wache"])

    assert code == session.EXIT_EINGABE
    assert "opencode" in capsys.readouterr().err.lower()
    assert not (bundle / "sessions" / "master1" / "automation.json").exists()
