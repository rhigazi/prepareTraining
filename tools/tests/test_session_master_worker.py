"""Tests für ``session_master_worker`` (A54/P4–P6).

Wache, Push, Eskalation und Automationen werden hier auf Modulebene geprüft;
die CLI-Akzeptanztests liegen in ``test_master_worker.py`` (nach dem Verdrahten).
Alle Bundles/Fakes arbeiten auf ``tmp_path`` – nie wird eine echte Session
angestoßen oder unterbrochen.
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402
import session_master_worker as mw  # noqa: E402

BUNDLE_UMGEBUNG = "BUNDLE_ROOT"
STARTZEIT = "4242.17"
BOOT = "boot-test"
JETZT = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(wurzel))
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    return wurzel


def _registry(bundle, session_id, **felder):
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
    (verzeichnis / f"s{session_id}.json").write_text(
        json.dumps(eintrag), encoding="utf-8"
    )


def _nachricht(bundle, an, von="abc", art="auftrag", bezug="", zeit=None):
    zeit = zeit or JETZT
    inbox = bundle / "sessions" / an / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    nummer = len(list(inbox.glob("*.json")))
    name = f"{zeit.strftime('%Y%m%dT%H%M%S%fZ')}-{von}-{nummer}.json"
    daten = {
        "id": name.removesuffix(".json"),
        "art": art,
        "bezug": bezug,
        "faellig": "",
        "prioritaet": "",
        "von": von,
        "an": an,
        "zeit": zeit.isoformat(),
        "text": "Hallo",
        "betreff": "",
    }
    (inbox / name).write_text(json.dumps(daten), encoding="utf-8")
    return daten["id"]


def _fake_opencode(tmp_path, monkeypatch, code=0, schlaf=0, liste="[]", erstellt="{}"):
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
        f"sleep {schlaf}\n"
        'case "$*" in\n'
        f"  *automation.list*) cat '{liste_datei}' ;;\n"
        f"  *automation.create*) cat '{erstellt_datei}' ;;\n"
        "  *) echo '{}' ;;\n"
        "esac\n"
        f"exit {code}\n",
        encoding="utf-8",
    )
    skript.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_verzeichnis}:{os.environ.get('PATH', '')}")
    return log


# --- P4: Wache ------------------------------------------------------------


def test_a54_p4_pruefe_meldet_alten_heartbeat(bundle):
    _registry(bundle, "abc", heartbeat=(JETZT - timedelta(minutes=20)).isoformat())

    befunde = mw.pruefe(jetzt=JETZT)

    assert [b["grund"] for b in befunde] == ["heartbeat"]
    assert befunde[0]["session"] == "abc"
    assert befunde[0]["alter"] == timedelta(minutes=20)


def test_a54_p4_pruefe_ignoriert_junge_heartbeats_und_beendete(bundle):
    _registry(bundle, "jung", heartbeat=(JETZT - timedelta(minutes=1)).isoformat())
    _registry(
        bundle,
        "alt",
        status="beendet",
        heartbeat=(JETZT - timedelta(hours=2)).isoformat(),
    )

    assert mw.pruefe(jetzt=JETZT) == []


def test_a54_p4_pruefe_unterscheidet_statusabfrage_und_nachricht(bundle):
    _registry(bundle, "abc")
    _nachricht(
        bundle, "abc", art="statusabfrage", zeit=JETZT - timedelta(minutes=20)
    )
    _nachricht(bundle, "abc", art="auftrag", zeit=JETZT - timedelta(minutes=20))

    gruende = {b["grund"] for b in mw.pruefe(jetzt=JETZT)}

    assert gruende == {"statusabfrage", "nachricht"}


def test_a54_p4_pruefe_antwort_erledigt_statusabfrage(bundle):
    _registry(bundle, "abc")
    abfrage = _nachricht(
        bundle, "abc", von="master", art="statusabfrage", zeit=JETZT - timedelta(minutes=20)
    )
    _nachricht(
        bundle,
        "master",
        von="abc",
        art="antwort",
        bezug=abfrage,
        zeit=JETZT - timedelta(minutes=19),
    )
    # Die Antwort wurde gelesen – sie liegt in gelesen/, nicht mehr in inbox/.
    antwort = next((bundle / "sessions" / "master" / "inbox").glob("*.json"))
    ziel = antwort.parent.parent / "gelesen"
    ziel.mkdir(parents=True)
    antwort.rename(ziel / antwort.name)

    assert [b["grund"] for b in mw.pruefe(jetzt=JETZT)] == []


def test_a54_p4_pruefe_meldet_sperre_ueber_ttl(bundle):
    _registry(bundle, "abc")
    sperren = bundle / "aufgaben" / ".sperren"
    sperren.mkdir(parents=True)
    (sperren / "a99.lock").write_text(
        json.dumps(
            {
                "aufgabe": "a99",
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

    befunde = mw.pruefe(jetzt=JETZT)

    assert [b["grund"] for b in befunde] == ["sperre"]
    assert "a99" in befunde[0]["detail"]


def test_a54_p4_formatiere_enthaelt_session_grund_alter(bundle):
    _registry(bundle, "abc", heartbeat=(JETZT - timedelta(minutes=20)).isoformat())

    zeilen = mw.formatiere(mw.pruefe(jetzt=JETZT))

    assert len(zeilen) == 1
    assert "sabc" in zeilen[0]
    assert "heartbeat" in zeilen[0]
    assert "20 min" in zeilen[0]


# --- P3: Push -------------------------------------------------------------


def test_a54_p3_push_befehl_und_log(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(tmp_path, monkeypatch)

    code = mw.push_anstossen("abc", "Bitte Status", warten=True)

    assert code == 0
    assert log.read_text(encoding="utf-8").splitlines() == [
        "run",
        "--session",
        "abc",
        "Bitte Status",
    ]
    assert "Push an sabc: ok" in (bundle / "sessions" / "log.md").read_text()


def test_a54_p3_push_fehler_exitcode_und_log(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    _fake_opencode(tmp_path, monkeypatch, code=3)

    assert mw.push_anstossen("abc", "x", warten=True) == 3
    assert "fehlgeschlagen" in (bundle / "sessions" / "log.md").read_text()


def test_a54_p3_push_hintergrund_kehrt_sofort_zurueck(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    _fake_opencode(tmp_path, monkeypatch, schlaf=3)

    beginn = time.monotonic()
    assert mw.push_anstossen("abc", "x") == 0
    assert time.monotonic() - beginn < 2.0
    assert "gestartet" in (bundle / "sessions" / "log.md").read_text()


def test_a54_p3_ohne_opencode_ist_eingabefehler(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.setenv("PATH", str(leer))

    with pytest.raises(session.EingabeFehler):
        mw.push_anstossen("abc", "x")


# --- P5: Eskalation -------------------------------------------------------


def test_a54_p5_stufe1_push_und_log(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(tmp_path, monkeypatch)

    assert mw.eskaliere("abc", 1, "Bitte melden") == 0
    beginn = time.monotonic()
    while time.monotonic() - beginn < 5 and not (
        log.is_file() and log.read_text(encoding="utf-8").strip()
    ):
        time.sleep(0.05)
    assert "run" in log.read_text(encoding="utf-8")
    assert "Eskalation Stufe 1" in (bundle / "sessions" / "log.md").read_text()


def test_a54_p5_stufe2_unterbricht(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(tmp_path, monkeypatch)

    assert mw.eskaliere("abc", 2) == 0
    assert log.read_text(encoding="utf-8").splitlines() == [
        "api",
        "session.interrupt",
        "--param",
        "sessionID=abc",
    ]
    assert "Eskalation Stufe 2" in (bundle / "sessions" / "log.md").read_text()


def test_a54_p5_stufe3_ohne_telegram_ist_hinweis(bundle, capsys):
    _registry(bundle, "abc")

    assert mw.eskaliere("abc", 3) == 0
    ausgabe = capsys.readouterr().out
    assert "Telegram" in ausgabe
    assert "nicht konfiguriert" in ausgabe


def test_a54_p5_ungueltige_stufe(bundle):
    _registry(bundle, "abc")

    with pytest.raises(session.EingabeFehler):
        mw.eskaliere("abc", 4)


# --- P6: Automationen -----------------------------------------------------


def test_a54_p6_einrichten_idempotent(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(tmp_path, monkeypatch, liste="[]", erstellt='{"id": "auto_1"}')

    assert "angelegt" in mw.automation_einrichten("abc")
    # Der Server kennt die Automation danach – Liste nachziehen.
    (tmp_path / "liste.json").write_text(
        json.dumps([{"id": "auto_1", "name": "kanalpruefung:abc"}]), encoding="utf-8"
    )
    assert "existiert bereits" in mw.automation_einrichten("abc")

    assert log.read_text(encoding="utf-8").count("experimental.automation.create") == 1


def test_a54_p6_einrichten_payload(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(tmp_path, monkeypatch)

    mw.automation_einrichten("abc")

    aufrufe = log.read_text(encoding="utf-8").splitlines()
    nutzlast = json.loads(aufrufe[aufrufe.index("-d") + 1])
    assert nutzlast["sessionID"] == "abc"
    assert nutzlast["name"] == "kanalpruefung:abc"
    assert nutzlast["trigger"] == {"type": "every", "every": "10 minutes"}
    assert nutzlast["action"]["type"] == "prompt"
    assert nutzlast["action"]["prompt"]


def test_a54_p6_bestehende_automation_wird_erkannt(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(
        tmp_path,
        monkeypatch,
        liste=json.dumps([{"id": "auto_1", "name": "kanalpruefung:abc"}]),
    )

    assert "existiert bereits (auto_1)" in mw.automation_einrichten("abc")
    assert "experimental.automation.create" not in log.read_text(encoding="utf-8")


def test_a54_p6_entfernen_pausiert(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    log = _fake_opencode(
        tmp_path,
        monkeypatch,
        liste=json.dumps([{"id": "auto_1", "name": "kanalpruefung:abc"}]),
    )

    assert "pausiert" in mw.automation_entfernen("abc")
    aufrufe = log.read_text(encoding="utf-8")
    assert "experimental.automation.pause" in aufrufe
    assert "automationID=auto_1" in aufrufe


def test_a54_p6_entfernen_ohne_automation_ist_harmlos(bundle, tmp_path, monkeypatch):
    _registry(bundle, "abc")
    _fake_opencode(tmp_path, monkeypatch, liste="[]")

    assert "existiert nicht" in mw.automation_entfernen("abc")


def test_a54_p6_wache_payload(bundle, tmp_path, monkeypatch):
    _registry(bundle, "master1", rolle="PM", name="Master")
    log = _fake_opencode(tmp_path, monkeypatch)

    assert "angelegt" in mw.automation_wache("master1")

    aufrufe = log.read_text(encoding="utf-8").splitlines()
    nutzlast = json.loads(aufrufe[aufrufe.index("-d") + 1])
    assert nutzlast["sessionID"] == "master1"
    assert nutzlast["name"] == mw.WACHE_AUTOMATION_NAME == "wache:master"
    assert nutzlast["trigger"] == {"type": "every", "every": "10 minutes"}
    assert nutzlast["action"] == {"type": "prompt", "prompt": mw.WACHE_PROMPT}


def test_a54_p6_wache_erkennt_bestehende(bundle, tmp_path, monkeypatch):
    _registry(bundle, "master1", rolle="PM", name="Master")
    log = _fake_opencode(
        tmp_path,
        monkeypatch,
        liste=json.dumps([{"id": "auto_w", "name": "wache:master"}]),
    )

    assert "existiert bereits (auto_w)" in mw.automation_wache("master1")
    assert "experimental.automation.create" not in log.read_text(encoding="utf-8")
