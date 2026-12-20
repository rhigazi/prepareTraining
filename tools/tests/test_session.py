"""Tests für das Session-CLI ``session.py`` (A45-P1–P3: Registry, Heartbeat, Ende, Unter-Agenten).

Alle Tests arbeiten ausschließlich auf ``tmp_path``-Bundles; ``wissen/sessions/``
des echten Bundles wird nie beschrieben. Zeit, Prozess-Startzeit und Boot-ID
werden injiziert (monkeypatch), damit keine echten Prozesse oder Uhrzeiten
gebraucht werden.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402

BUNDLE_UMGEBUNG = "BUNDLE_ROOT"
STARTZEIT = "4242.17"
BOOT = "boot-test"


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(wurzel))
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    # Der Halter ist der Testprozess selbst – deterministisch statt echter Ahnenkette.
    monkeypatch.setattr(session, "halter_pid", lambda parent_map=None: os.getpid())
    return wurzel


def _registry(bundle, session_id="abc"):
    return bundle / "sessions" / f"s{session_id}.json"


def _lies(bundle, session_id="abc"):
    return json.loads(_registry(bundle, session_id).read_text(encoding="utf-8"))


def _start(tmp_path, session_id="abc", rolle="PM", name=None):
    befehl = [
        "start",
        "--session",
        session_id,
        "--rolle",
        rolle,
        "--verzeichnis",
        str(tmp_path),
    ]
    if name is not None:
        befehl += ["--name", name]
    return session.main(befehl)


def _heartbeat(session_id="abc"):
    return session.main(["heartbeat", "--session", session_id])


def _ende(session_id="abc"):
    return session.main(["ende", "--session", session_id])


def _logdatei(bundle):
    return bundle / "sessions" / "log.md"


def _logzeilen(bundle):
    pfad = _logdatei(bundle)
    if not pfad.is_file():
        return []
    return pfad.read_text(encoding="utf-8").splitlines()


def _zeitfolge(monkeypatch, *zeiten):
    rest = list(zeiten)
    monkeypatch.setattr(session, "jetzt", lambda: rest.pop(0))


# --- T1/T2: start legt die Registry mit allen Feldern an --------------------


def test_start_legt_registry_an(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK

    pfad = _registry(bundle)
    assert pfad.is_file()
    # Laufzeitdatei ist JSON, keine .md (OKF-Scan bleibt unberührt).
    assert not pfad.name.endswith(".md")

    daten = _lies(bundle)
    assert set(daten) == set(session.REGISTRY_FELDER)
    assert len(daten) == 17
    assert daten["id"] == "abc"
    assert daten["rolle"] == "PM"
    assert daten["name"] == ""
    assert Path(daten["verzeichnis"]) == tmp_path.resolve()
    assert daten["unter_agenten"] == []
    assert daten["sperren"] == []
    assert daten["markiert_loeschen"] is False


def test_start_setzt_prozessidentitaet(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK

    daten = _lies(bundle)
    assert daten["pid"] == os.getpid()
    assert daten["prozess_start"] == STARTZEIT
    assert daten["boot_id"] == BOOT
    assert daten["status"] == "aktiv"
    assert daten["gestartet"] == daten["heartbeat"]


# --- A55: Anzeigename (name) -------------------------------------------------


def test_start_setzt_namen(bundle, tmp_path):
    assert _start(tmp_path, name="A55 – Session-Namen") == session.EXIT_OK
    assert _lies(bundle)["name"] == "A55 – Session-Namen"


def test_start_ohne_name_behaelt_vorhandenen_namen(bundle, tmp_path):
    assert _start(tmp_path, name="Erst") == session.EXIT_OK
    assert _start(tmp_path) == session.EXIT_OK
    assert _lies(bundle)["name"] == "Erst"


def test_start_mit_name_aktualisiert(bundle, tmp_path):
    assert _start(tmp_path, name="Alt") == session.EXIT_OK
    assert _start(tmp_path, name="Neu") == session.EXIT_OK
    assert _lies(bundle)["name"] == "Neu"


def test_name_befehl_aktualisiert(bundle, tmp_path):
    assert _start(tmp_path) == session.EXIT_OK
    assert session.main(["name", "abc", "Master-Worker"]) == session.EXIT_OK
    assert _lies(bundle)["name"] == "Master-Worker"


@pytest.mark.parametrize("leer", ["", "   "])
def test_name_befehl_leerer_name_ist_eingabefehler(bundle, tmp_path, capsys, leer):
    assert _start(tmp_path, name="Bleibt") == session.EXIT_OK
    vorher = _registry(bundle).read_bytes()

    assert session.main(["name", "abc", leer]) == session.EXIT_EINGABE

    assert _registry(bundle).read_bytes() == vorher
    assert "Name" in capsys.readouterr().err


def test_name_befehl_unbekannte_session(bundle, capsys):
    assert session.main(["name", "gibtsnicht", "X"]) == session.EXIT_EINGABE
    assert "nicht registriert" in capsys.readouterr().err
    assert not (bundle / "sessions" / "sgibtsnicht.json").exists()


def test_status_zeigt_name_und_id(bundle, tmp_path, capsys):
    assert _start(tmp_path, name="A55 – Session-Namen") == session.EXIT_OK

    assert session.main(["status"]) == session.EXIT_OK

    ausgabe = capsys.readouterr().out
    assert "A55 – Session-Namen" in ausgabe
    assert "abc" in ausgabe


def test_status_altdaten_ohne_name_zeigt_id(bundle, capsys):
    sessions = bundle / "sessions"
    sessions.mkdir()
    (sessions / "sabc.json").write_text(
        json.dumps({"id": "abc", "rolle": "PM", "status": "aktiv"}), encoding="utf-8"
    )

    assert session.main(["status"]) == session.EXIT_OK

    assert capsys.readouterr().out.startswith("abc: aktiv")


def test_unicode_name_roundtrip(bundle, tmp_path, capsys):
    name = "A55 – Namen äöü"
    assert _start(tmp_path, name=name) == session.EXIT_OK
    assert _lies(bundle)["name"] == name

    assert session.main(["status"]) == session.EXIT_OK

    assert name in capsys.readouterr().out


# --- T3: fehlende Session-ID ------------------------------------------------


def test_fehlende_session_id(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(tmp_path))

    assert session.main(["start"]) == session.EXIT_EINGABE

    assert "Session-ID" in capsys.readouterr().err
    assert not (tmp_path / "sessions").exists()


# --- T4: Atomarität ---------------------------------------------------------


def test_atomaritaet_bei_os_replace_fehler(bundle, tmp_path, monkeypatch, capsys):
    assert _start(tmp_path) == session.EXIT_OK
    pfad = _registry(bundle)
    vorher = pfad.read_bytes()

    def kein_platz(*args, **kwargs):
        raise OSError(28, "Kein Platz auf dem Gerät")

    monkeypatch.setattr(os, "replace", kein_platz)

    assert _start(tmp_path) == session.EXIT_FEHLER

    # Keine halbe Datei, vorherige Registry unverändert, kein Temp-Rest.
    assert pfad.read_bytes() == vorher
    assert not list((bundle / "sessions").glob(".tmp-*"))

    fehler = capsys.readouterr().err
    assert "Fehler" in fehler
    assert "Traceback" not in fehler


# --- T5: idempotenter start -------------------------------------------------


def test_idempotenter_start(bundle, tmp_path, monkeypatch):
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    spaeter = frueh + timedelta(minutes=5)
    zeiten = [frueh, spaeter]
    monkeypatch.setattr(session, "jetzt", lambda: zeiten.pop(0))

    assert _start(tmp_path) == session.EXIT_OK
    erst = _lies(bundle)

    assert _start(tmp_path) == session.EXIT_OK
    zweit = _lies(bundle)

    assert zweit["gestartet"] == erst["gestartet"] == frueh.isoformat()
    assert zweit["heartbeat"] == spaeter.isoformat()
    assert zweit["heartbeat"] > erst["heartbeat"]
    for feld in ("id", "rolle", "verzeichnis", "pid", "prozess_start", "boot_id"):
        assert zweit[feld] == erst[feld]
    assert zweit["sperren"] == erst["sperren"]
    assert zweit["unter_agenten"] == erst["unter_agenten"]
    assert len(list((bundle / "sessions").glob("s*.json"))) == 1


# --- A49-H7: start erbt keine Lösch-Markierung ------------------------------


def test_start_setzt_loesch_markierung_zurueck(bundle, tmp_path):
    """Eine neu gestartete Instanz übernimmt keine Markierung (A49-H7)."""
    assert _start(tmp_path) == session.EXIT_OK
    daten = _lies(bundle)
    daten["markiert_loeschen"] = True
    daten["markiert_loeschen_zeit"] = "2026-12-12T09:00:00+00:00"
    daten["markiert_loeschen_herkunft"] = "mensch"
    _registry(bundle).write_text(json.dumps(daten), encoding="utf-8")

    assert _start(tmp_path) == session.EXIT_OK

    danach = _lies(bundle)
    assert danach["markiert_loeschen"] is False
    assert "markiert_loeschen_zeit" not in danach
    assert "markiert_loeschen_herkunft" not in danach


# --- T6: kaputte Registry ---------------------------------------------------


def test_kaputte_registry_status(bundle, capsys):
    sessions = bundle / "sessions"
    sessions.mkdir()
    pfad = sessions / "sabc.json"
    pfad.write_text("{ kein json", encoding="utf-8")

    assert session.main(["status"]) == session.EXIT_OK

    ausgabe = capsys.readouterr().out
    assert "sabc.json" in ausgabe
    assert "fehlerhaft" in ausgabe
    # Keine Heilung, keine Sperrwirkung.
    assert pfad.read_text(encoding="utf-8") == "{ kein json"
    assert not list(bundle.rglob("*.lock"))


# --- T7: OKF-Scan-Isolation -------------------------------------------------


def _app_verzeichnis():
    for kandidat in Path(__file__).resolve().parents:
        for teil in (kandidat / "app", kandidat / "definitions" / "app"):
            if (teil / "okf_bundle.py").is_file():
                return teil
    raise AssertionError("app/okf_bundle.py nicht gefunden")


def test_scan_isolation(bundle, tmp_path, monkeypatch):
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "log.md").write_text("# Log\n", encoding="utf-8")
    (bundle / "aufgaben").mkdir()
    (bundle / "aufgaben" / "a1.md").write_text("# A1\n", encoding="utf-8")

    sys.path.insert(0, str(_app_verzeichnis()))
    import okf_bundle

    monkeypatch.setattr(okf_bundle, "BUNDLE_ROOT", str(bundle))
    vorher = okf_bundle.scan()

    assert _start(tmp_path) == session.EXIT_OK

    assert okf_bundle.scan() == vorher


# --- T8: gitignore ---------------------------------------------------------


def _gitignore_mit_session_mustern():
    """Projektwurzel, deren ``.gitignore`` die Session-Laufzeitmuster enthält."""
    for kandidat in Path(__file__).resolve().parents:
        gitignore = kandidat / ".gitignore"
        if gitignore.is_file() and "wissen/sessions/*.json" in gitignore.read_text(encoding="utf-8"):
            return kandidat
    return None


def _ignoriert(repo, pfad):
    ergebnis = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "-q", pfad],
        check=False,
        capture_output=True,
        text=True,
    )
    if ergebnis.returncode == 128:
        pytest.skip("kein Git-Repository")
    return ergebnis.returncode == 0


def test_gitignore_ignoriert_laufzeitdateien():
    repo = _gitignore_mit_session_mustern()
    if repo is None:
        # setup.sh verteilt die Session-Muster (noch) nicht in Zielprojekte;
        # geprüft wird die .gitignore des Quell-Repos.
        pytest.skip("Session-Muster nicht in dieser .gitignore")
    assert _ignoriert(repo, "wissen/sessions/sabc.json")
    assert not _ignoriert(repo, "wissen/sessions/log.md")


# --- A45-P2/1: heartbeat ändert nur heartbeat und status --------------------


def test_heartbeat_aendert_nur_heartbeat_und_status(bundle, tmp_path, monkeypatch):
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    spaeter = frueh + timedelta(minutes=5)
    _zeitfolge(monkeypatch, frueh, spaeter)

    assert _start(tmp_path) == session.EXIT_OK

    vorher = _lies(bundle)
    vorher["sperren"] = ["aufgabe:A45"]
    vorher["unter_agenten"] = [{"id": "kind1", "rolle": "coder", "seit": frueh.isoformat()}]
    session.schreibe_registry(vorher)

    assert _heartbeat() == session.EXIT_OK

    nachher = _lies(bundle)
    assert nachher["heartbeat"] == spaeter.isoformat()
    assert nachher["status"] == "aktiv"
    assert nachher["sperren"] == vorher["sperren"]
    assert nachher["unter_agenten"] == vorher["unter_agenten"]
    for feld in session.REGISTRY_FELDER:
        if feld in ("heartbeat", "status"):
            continue
        assert nachher[feld] == vorher[feld]
    assert len(list((bundle / "sessions").glob("s*.json"))) == 1


# --- A45-P2/2: ende setzt beendet und schreibt genau eine Log-Zeile --------


def test_ende_setzt_beendet_und_loggt(bundle, tmp_path, monkeypatch):
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    ende_zeit = frueh + timedelta(minutes=30)
    _zeitfolge(monkeypatch, frueh, ende_zeit)

    assert _start(tmp_path) == session.EXIT_OK
    zeilen_vorher = _logzeilen(bundle)

    assert _ende() == session.EXIT_OK

    assert _lies(bundle)["status"] == "beendet"
    zeilen_nachher = _logzeilen(bundle)
    assert len(zeilen_nachher) == len(zeilen_vorher) + 1
    neu = zeilen_nachher[-1]
    assert ende_zeit.isoformat() in neu
    assert "Ende" in neu
    assert "sabc" in neu


# --- A45-P2/3: Heartbeats werden nicht geloggt -----------------------------


def test_heartbeat_loggt_nicht(bundle, tmp_path, monkeypatch):
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    spaeter = frueh + timedelta(minutes=5)
    _zeitfolge(monkeypatch, frueh, spaeter)

    assert _start(tmp_path) == session.EXIT_OK
    vorher = _logdatei(bundle).read_bytes()

    assert _heartbeat() == session.EXIT_OK

    assert _logdatei(bundle).read_bytes() == vorher


# --- A45-P2/4: Log ist append-only -----------------------------------------


def test_log_append_only(bundle, tmp_path, monkeypatch):
    kopf = "# Session-Log\n\nBestehende Zeile.\n"
    (bundle / "sessions").mkdir()
    _logdatei(bundle).write_text(kopf, encoding="utf-8")

    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    ende_zeit = frueh + timedelta(minutes=30)
    _zeitfolge(monkeypatch, frueh, ende_zeit)

    assert _start(tmp_path) == session.EXIT_OK
    nach_start = _logdatei(bundle).read_bytes()
    assert nach_start.decode("utf-8").startswith(kopf)

    assert _ende() == session.EXIT_OK
    nach_ende = _logdatei(bundle).read_bytes()

    # Bestehender Inhalt bleibt Präfix (nur angehängt, nichts umgeschrieben).
    assert nach_ende.startswith(nach_start)
    assert len(nach_ende) > len(nach_start)
    assert sha256(nach_ende[: len(nach_start)]).hexdigest() == sha256(nach_start).hexdigest()
    assert nach_ende.decode("utf-8").startswith(kopf)


# --- A45-P2/5: ende ist idempotent -----------------------------------------


def test_ende_idempotent(bundle, tmp_path, monkeypatch):
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    ende_zeit = frueh + timedelta(minutes=30)
    _zeitfolge(monkeypatch, frueh, ende_zeit, ende_zeit + timedelta(minutes=1))

    assert _start(tmp_path) == session.EXIT_OK
    assert _ende() == session.EXIT_OK
    zeilen = _logzeilen(bundle)

    assert _ende() == session.EXIT_OK

    assert _lies(bundle)["status"] == "beendet"
    assert _logzeilen(bundle) == zeilen


# --- A45-P1/P2: Review-Nachbesserungen (W1, W2, K1, K2, K3) -----------------


def test_status_ueberlebt_nicht_utf8_datei(bundle, tmp_path, capsys):
    """W1: Eine nicht-UTF-8-Datei kippt nicht die ganze Statusliste."""
    assert _start(tmp_path) == session.EXIT_OK

    kaputt = bundle / "sessions" / "sdef.json"
    kaputt.write_bytes(b"\xff\xfe")

    assert session.main(["status"]) == session.EXIT_OK

    ausgabe = capsys.readouterr().out
    assert "abc:" in ausgabe
    assert "sdef.json: fehlerhaft" in ausgabe
    assert "UTF-8" in ausgabe


def test_bundle_root_findet_projektwurzel_von_unterverzeichnis(tmp_path, monkeypatch):
    """W2: Ohne BUNDLE_ROOT wird aufwärts nach ``wissen/`` gesucht."""
    wurzel = tmp_path / "projekt" / "wissen"
    wurzel.mkdir(parents=True)
    unter = tmp_path / "projekt" / "tools" / "tests"
    unter.mkdir(parents=True)
    monkeypatch.delenv(BUNDLE_UMGEBUNG, raising=False)
    monkeypatch.chdir(unter)

    assert session.bundle_root() == wurzel


def test_bundle_root_ohne_wissen_ist_eingabefehler(tmp_path, monkeypatch, capsys):
    """W2: Findet sich kein ``wissen/``, endet der Befehl mit Exit 2."""
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.delenv(BUNDLE_UMGEBUNG, raising=False)
    monkeypatch.chdir(leer)

    assert session.main(["status"]) == session.EXIT_EINGABE

    assert "wissen" in capsys.readouterr().err
    assert not (leer / "sessions").exists()


def test_status_session_validiert_id(bundle, capsys):
    """K1: ``status --session`` wehrt Pfad-Ausbrüche mit Exit 2 ab."""
    assert session.main(["status", "--session", "../../x"]) == session.EXIT_EINGABE
    assert "unzulässig" in capsys.readouterr().err


def test_start_erzwingt_eigene_id(bundle, tmp_path):
    """K2: Eine fremde ``id`` in der Datei erzeugt keinen zweiten Dateinamen."""
    sessions = bundle / "sessions"
    sessions.mkdir()
    (sessions / "sabc.json").write_text(
        json.dumps({"id": "fremd", "rolle": "coder"}), encoding="utf-8"
    )

    assert _start(tmp_path) == session.EXIT_OK

    assert len(list(sessions.glob("s*.json"))) == 1
    assert _lies(bundle)["id"] == "abc"


def test_idempotenter_start_ergaenzt_fehlende_felder(bundle, tmp_path):
    """K3: Fehlende der zwölf Felder werden aus dem Standard-Eintrag ergänzt."""
    sessions = bundle / "sessions"
    sessions.mkdir()
    bestand = {
        "id": "abc",
        "gestartet": "2026-12-12T10:00:00+00:00",
        "rolle": "tester",
        # Lebendige Identität: ein toter Eintrag würde vorher aufgeräumt (A46-P4).
        "pid": os.getpid(),
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
    }
    (sessions / "sabc.json").write_text(json.dumps(bestand), encoding="utf-8")

    assert _start(tmp_path, rolle="coder") == session.EXIT_OK

    daten = _lies(bundle)
    assert set(daten) == set(session.REGISTRY_FELDER)
    assert daten["gestartet"] == bestand["gestartet"]
    # Bestehende Werte bleiben; --rolle wird bei Wiederholung ignoriert.
    assert daten["rolle"] == "tester"
    assert daten["status"] == "aktiv"


def test_start_erneuert_toten_eigenen_eintrag(bundle, tmp_path):
    """K1: Ein toter eigener Eintrag wird aufgeräumt und frisch registriert.

    Würde ``start`` den vor dem Abgleich gelesenen Eintrag fortschreiben,
    blieben alte ``pid``/``prozess_start``/``boot_id`` stehen und die Session
    gälte weiter als tot (beim nächsten ``claim`` Exit 2).
    """
    sessions = bundle / "sessions"
    sessions.mkdir()
    (sessions / "sabc.json").write_text(
        json.dumps(
            {
                "id": "abc",
                "pid": 9999,
                "prozess_start": "0.0",
                "boot_id": "boot-alt",
                "gestartet": "2026-12-01T10:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )

    assert _start(tmp_path) == session.EXIT_OK

    dateien = list(sessions.glob("s*.json"))
    assert len(dateien) == 1
    daten = json.loads(dateien[0].read_text(encoding="utf-8"))
    assert daten["id"] == "abc"
    assert daten["pid"] == os.getpid()
    assert daten["prozess_start"] == STARTZEIT
    assert daten["boot_id"] == BOOT


# --- A45-P3: unter trägt Unter-Agenten als Kinder der Arbeitssession ein ---


def _unter(eltern, kind, rolle="coder"):
    return session.main(["unter", eltern, "--session", kind, "--rolle", rolle])


def test_unter_traegt_in_eltern_ein(bundle, tmp_path, monkeypatch):
    """unter schreibt in die Eltern-Datei und legt keine Kind-Datei an."""
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    _zeitfolge(monkeypatch, frueh, frueh)
    assert _start(tmp_path) == session.EXIT_OK

    assert _unter("abc", "kind1") == session.EXIT_OK

    daten = _lies(bundle)
    assert daten["unter_agenten"] == [
        {"id": "kind1", "rolle": "coder", "seit": frueh.isoformat()}
    ]
    assert not _registry(bundle, "kind1").exists()
    assert len(list((bundle / "sessions").glob("s*.json"))) == 1


def test_unter_idempotent(bundle, tmp_path, monkeypatch):
    """Ein zweiter Aufruf erzeugt keinen zweiten Eintrag; seit bleibt erhalten."""
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    spaeter = frueh + timedelta(minutes=5)
    _zeitfolge(monkeypatch, frueh, frueh, spaeter)
    assert _start(tmp_path) == session.EXIT_OK

    assert _unter("abc", "kind1") == session.EXIT_OK
    assert _unter("abc", "kind1") == session.EXIT_OK

    eintraege = _lies(bundle)["unter_agenten"]
    assert len(eintraege) == 1
    assert eintraege[0]["seit"] == frueh.isoformat()


def test_unter_ohne_eltern(bundle, capsys):
    """Ohne registrierte Eltern-Session: Exit 2 und keine Datei."""
    assert _unter("fehlt", "kind1") == session.EXIT_EINGABE

    assert "nicht registriert" in capsys.readouterr().err
    assert not (bundle / "sessions").exists()


def test_unter_lehnt_selbst_kind_ab(bundle, tmp_path, capsys):
    """Ein Unter-Agent kann nicht seine eigene Eltern-Session sein."""
    assert _start(tmp_path) == session.EXIT_OK
    vorher = _registry(bundle).read_bytes()

    assert _unter("abc", "abc") == session.EXIT_EINGABE

    assert "eigene Eltern-Session" in capsys.readouterr().err
    assert _registry(bundle).read_bytes() == vorher


def test_unter_loggt_neuen_eintrag(bundle, tmp_path, monkeypatch):
    """Ein neuer Unter-Agent erzeugt genau eine Log-Zeile."""
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    _zeitfolge(monkeypatch, frueh, frueh)
    assert _start(tmp_path) == session.EXIT_OK
    zeilen_vorher = _logzeilen(bundle)

    assert _unter("abc", "kind1") == session.EXIT_OK

    zeilen_nachher = _logzeilen(bundle)
    assert len(zeilen_nachher) == len(zeilen_vorher) + 1
    neu = zeilen_nachher[-1]
    assert "Unter-Agent" in neu
    assert "kind1" in neu
    assert "coder" in neu
    assert "abc" in neu


def test_unter_loggt_idempotent_nicht_erneut(bundle, tmp_path, monkeypatch):
    """Der zweite Aufruf für denselben Unter-Agenten loggt nicht erneut."""
    frueh = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)
    spaeter = frueh + timedelta(minutes=5)
    _zeitfolge(monkeypatch, frueh, frueh, spaeter)
    assert _start(tmp_path) == session.EXIT_OK
    assert _unter("abc", "kind1") == session.EXIT_OK
    nach_erstem = _logdatei(bundle).read_bytes()

    assert _unter("abc", "kind1") == session.EXIT_OK

    assert _logdatei(bundle).read_bytes() == nach_erstem


# --- W-Befund: Halter-PID statt kurzlebiger CLI-PID (A46) -------------------


def test_halter_pid_steigt_ueber_shells_auf():
    """session.py ← bash ← pty ← serve ← init → der erste Nicht-Shell-Ahne (pty)."""
    ich = os.getpid()
    kette = {
        ich: (90, "python3"),
        90: (80, "bash"),
        80: (70, "opencode-pty"),
        70: (1, "serve"),
        1: (0, "init"),
    }

    assert session.halter_pid(kette) == 80


def test_halter_pid_direkter_nicht_shell_ahne():
    """Ist der direkte Ahne keine Shell, ist er selbst der Halter."""
    ich = os.getpid()
    kette = {ich: (90, "python3"), 90: (1, "opencode-pty"), 1: (0, "init")}

    assert session.halter_pid(kette) == 90


def test_halter_pid_kette_endet_vor_nicht_shell():
    """Endet die Kette (nur noch init), gilt der letzte Nicht-init-Ahne."""
    ich = os.getpid()
    kette = {ich: (90, "python3"), 90: (1, "bash"), 1: (0, "init")}

    assert session.halter_pid(kette) == 90


def test_halter_pid_override_gewinnt(monkeypatch):
    """``SESSION_HALTER_PID`` überschreibt die Ahnenkette (Prozess existiert)."""
    monkeypatch.setenv("SESSION_HALTER_PID", "777")

    assert session.halter_pid({777: (1, "opencode-pty")}) == 777


@pytest.mark.parametrize("wert", ["abc", "0", "888"])
def test_halter_pid_ungueltiger_override(monkeypatch, wert):
    """Keine Zahl, keine positive PID oder toter Prozess: klarer Eingabefehler."""
    monkeypatch.setenv("SESSION_HALTER_PID", wert)

    with pytest.raises(session.EingabeFehler):
        session.halter_pid({777: (1, "opencode-pty")})
