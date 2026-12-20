"""Tests für Aufgaben-Claim und Release der Sessions (A47, T1–T11).

Alle Tests arbeiten ausschließlich auf ``tmp_path``-Bundles; die Sperrdateien
liegen unter ``wissen/aufgaben/.sperren/`` als JSON (kein OKF-Scan). Die
Lebendigkeit des Halters wird über die echte Umgebungsprobe des Testprozesses
bzw. bewusst tote Identitäten gesteuert; die Zeit wird injiziert
(monkeypatch), damit TTL-Fälle deterministisch sind.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402
import session_abgleich  # noqa: E402

JETZT = datetime(2026, 12, 12, 12, 0, 0, tzinfo=timezone.utc)
TTL = 900
STARTZEIT = "4242.17"
BOOT = "boot-test"


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    (wurzel / "aufgaben").mkdir(parents=True)
    monkeypatch.setenv("BUNDLE_ROOT", str(wurzel))
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    # Der Halter ist der Testprozess selbst – deterministisch statt echter Ahnenkette.
    monkeypatch.setattr(session, "halter_pid", lambda parent_map=None: os.getpid())
    return wurzel


def _registriere(bundle, session_id="abc", lebendig=True, heartbeat=JETZT, sperren=()):
    """Registriert eine Session; ``lebendig=False`` erzwingt eine tote Identität."""
    eintrag = {
        "id": session_id,
        "rolle": "PM",
        "verzeichnis": ".",
        "pid": os.getpid(),
        "prozess_start": STARTZEIT if lebendig else "0.0",
        "boot_id": BOOT if lebendig else "boot-anderer",
        "gestartet": JETZT.isoformat(),
        "heartbeat": heartbeat.isoformat(),
        "unter_agenten": [],
        "sperren": list(sperren),
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    session.schreibe_registry(eintrag)
    return eintrag


def _aufgabe(bundle, name, dateien=(), frontmatter_dateien=None):
    """Aufgabendatei mit ``# Betroffene Dateien`` bzw. Frontmatter-``dateien``."""
    kopf = "---\ntype: Task\ntitle: Testaufgabe\n"
    if frontmatter_dateien is not None:
        kopf += f"dateien: [{', '.join(frontmatter_dateien)}]\n"
    kopf += "---\n\n# Ziel\n\nTestaufgabe.\n"
    if dateien:
        kopf += "\n# Betroffene Dateien\n\n"
        kopf += "\n".join(f"`{datei}`" for datei in dateien) + "\n"
    pfad = bundle / "aufgaben" / f"{name}.md"
    pfad.write_text(kopf, encoding="utf-8")
    return pfad


def _sperrpfad(bundle, name):
    return bundle / "aufgaben" / ".sperren" / f"{name}.lock"


def _lies_sperre(bundle, name):
    return json.loads(_sperrpfad(bundle, name).read_text(encoding="utf-8"))


def _schreibe_sperre(bundle, name, **felder):
    """Sperrdatei direkt anlegen (für TTL-/Halter-Szenarien ohne Claim)."""
    inhalt = {
        "aufgabe": name,
        "halter": "xyz",
        "rolle": "coder",
        "unter_agenten": [],
        "seit": JETZT.isoformat(),
        "erneuert": JETZT.isoformat(),
        "ttl_sekunden": TTL,
        "dateien": [],
    }
    inhalt.update(felder)
    for feld, wert in inhalt.items():
        if isinstance(wert, datetime):
            inhalt[feld] = wert.isoformat()
    pfad = _sperrpfad(bundle, name)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(inhalt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return pfad


def _claim(name, *extra, session_id="abc"):
    return session.main(["claim", name, "--session", session_id, *extra])


def _release(name, *extra, session_id="abc"):
    return session.main(["release", name, "--session", session_id, *extra])


def _logzeilen(bundle):
    pfad = bundle / "sessions" / "log.md"
    if not pfad.is_file():
        return []
    return pfad.read_text(encoding="utf-8").splitlines()


# --- T1: freier Claim ------------------------------------------------------


def test_t1_freier_claim(bundle, monkeypatch):
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/app/static/js/liste.js"])

    verknuepft = []
    echt_link = os.link

    def beobachtet(quelle, ziel, *args, **kwargs):
        verknuepft.append(Path(ziel))
        return echt_link(quelle, ziel, *args, **kwargs)

    monkeypatch.setattr(os, "link", beobachtet)

    assert _claim("a") == session.EXIT_OK

    daten = _lies_sperre(bundle, "a")
    assert set(daten) == set(session.SPERR_FELDER)
    assert daten["aufgabe"] == "a"
    assert daten["halter"] == "abc"
    assert daten["rolle"] == "PM"
    assert daten["unter_agenten"] == []
    assert daten["dateien"] == ["definitions/app/static/js/liste.js"]
    assert daten["seit"] == daten["erneuert"] == JETZT.isoformat()
    assert daten["ttl_sekunden"] == TTL
    assert "aufgabe:a" in session.lade_registry("abc")["sperren"]
    # Kein Prüf-/Anlege-Fenster und nie eine halbe Datei: vollständiger Inhalt
    # wird in einer Temp-Datei geschrieben und atomar per link veröffentlicht.
    assert _sperrpfad(bundle, "a") in verknuepft
    assert not list(_sperrpfad(bundle, "a").parent.glob(".*.tmp"))


# --- T2: belegter Claim ----------------------------------------------------


def test_t2_zweiter_claim_belegt(bundle, capsys):
    _registriere(bundle, "abc", heartbeat=JETZT - timedelta(minutes=5))
    _registriere(bundle, "xyz")
    _aufgabe(bundle, "a", ["definitions/x.py"])
    assert _claim("a") == session.EXIT_OK
    vorher = _sperrpfad(bundle, "a").read_bytes()
    log_vorher = _logzeilen(bundle)
    # Der Claim frischt den Heartbeat des Halters auf (A46-W); für die
    # Belegt-Meldung wird er hier künstlich gealtert.
    eintrag = session.lade_registry("abc")
    eintrag["heartbeat"] = (JETZT - timedelta(minutes=5)).isoformat()
    session.schreibe_registry(eintrag)

    assert _claim("a", session_id="xyz") == session.EXIT_BELEGT

    fehler = capsys.readouterr().err
    assert "sabc" in fehler
    assert "5 min" in fehler
    assert "definitions/x.py" in fehler
    # Nichts geschrieben: Sperre byte-identisch, kein Log, keine Registry-Sperre.
    assert _sperrpfad(bundle, "a").read_bytes() == vorher
    assert _logzeilen(bundle) == log_vorher
    assert session.lade_registry("xyz")["sperren"] == []


# --- T3: Lease erneuern ----------------------------------------------------


def test_t3_erneuern_aendert_nur_erneuert(bundle, monkeypatch):
    zeiten = [JETZT, JETZT + timedelta(minutes=10)]
    monkeypatch.setattr(session, "jetzt", lambda: zeiten.pop(0))
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    assert _claim("a") == session.EXIT_OK
    vorher = _lies_sperre(bundle, "a")

    assert _claim("a", "--erneuern") == session.EXIT_OK

    nachher = _lies_sperre(bundle, "a")
    assert nachher["erneuert"] == (JETZT + timedelta(minutes=10)).isoformat()
    for feld in ("aufgabe", "halter", "rolle", "unter_agenten", "seit", "ttl_sekunden", "dateien"):
        assert nachher[feld] == vorher[feld]


def test_heartbeat_erneuert_eigene_sperre(bundle, monkeypatch):
    """A45-Heartbeat der Halter-Session frischt ``erneuert`` der eigenen Sperre auf."""
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    assert _claim("a") == session.EXIT_OK
    spaeter = JETZT + timedelta(minutes=5)
    monkeypatch.setattr(session, "jetzt", lambda: spaeter)

    assert session.main(["heartbeat", "--session", "abc"]) == session.EXIT_OK

    assert _lies_sperre(bundle, "a")["erneuert"] == spaeter.isoformat()
    assert _lies_sperre(bundle, "a")["seit"] == JETZT.isoformat()


# --- T4: abgelaufene TTL, lebender Halter ----------------------------------


def test_t4_abgelaufene_ttl_lebender_halter_bleibt_belegt(bundle, capsys):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz", lebendig=True)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    _schreibe_sperre(
        bundle,
        "a",
        halter="xyz",
        erneuert=JETZT - timedelta(hours=1),
        ttl_sekunden=60,
        dateien=["definitions/x.py"],
    )

    assert _claim("a") == session.EXIT_BELEGT

    assert "sxyz" in capsys.readouterr().err
    assert _lies_sperre(bundle, "a")["halter"] == "xyz"


# --- T5: abgelaufene TTL, toter Halter -------------------------------------


def test_t5_abgelaufene_ttl_toter_halter_wird_uebernommen(bundle):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz", lebendig=False, sperren=["aufgabe:a"])
    _aufgabe(bundle, "a", ["definitions/x.py"])
    _schreibe_sperre(
        bundle,
        "a",
        halter="xyz",
        erneuert=JETZT - timedelta(hours=1),
        ttl_sekunden=60,
        dateien=["definitions/x.py"],
    )

    assert _claim("a") == session.EXIT_OK

    assert _lies_sperre(bundle, "a")["halter"] == "abc"
    # Seit A50-F7 sammelt der vorgeschaltete Abgleich die Sperre der toten
    # Session ein (Log „Sperre freigegeben“); der Claim legt sie danach frisch an.
    assert any("Sperre freigegeben: a" in zeile for zeile in _logzeilen(bundle))
    assert "aufgabe:a" in session.lade_registry("abc")["sperren"]
    # H3: keine Geister-Sperre beim toten alten Halter (Registry ist aufgeräumt).
    assert session.lade_registry("xyz") == {}


def test_t5b_verwaiste_sperre_ohne_registry_wird_uebernommen(bundle):
    """Ohne Registry-Eintrag findet der Abgleich nichts; der Claim übernimmt mit Log."""
    _registriere(bundle, "abc")
    _aufgabe(bundle, "a", ["definitions/x.py"])
    _schreibe_sperre(
        bundle,
        "a",
        halter="xyz",
        erneuert=JETZT - timedelta(hours=1),
        ttl_sekunden=60,
        dateien=["definitions/x.py"],
    )

    assert _claim("a") == session.EXIT_OK

    assert _lies_sperre(bundle, "a")["halter"] == "abc"
    assert any("übernommen" in zeile for zeile in _logzeilen(bundle))


# --- T6: Datei-Überschneidung ----------------------------------------------


def test_t6_dateikonflikt_normalisiert(bundle, tmp_path, capsys):
    _registriere(bundle, "abc")
    _aufgabe(bundle, "a", ["definitions/app/static/js/liste.js"])
    _aufgabe(bundle, "b", ["./definitions/app/static/js/liste.js"])
    assert _claim("a") == session.EXIT_OK

    assert _claim("b") == session.EXIT_KONFLIKT

    fehler = capsys.readouterr().err
    assert "definitions/app/static/js/liste.js" in fehler
    assert not _sperrpfad(bundle, "b").exists()

    # Absoluter Pfad unter dem Projekt-Root ergibt denselben normalisierten Konflikt.
    absolut = tmp_path / "definitions" / "app" / "static" / "js" / "liste.js"
    _aufgabe(bundle, "b", [str(absolut)])
    assert _claim("b") == session.EXIT_KONFLIKT
    assert "definitions/app/static/js/liste.js" in capsys.readouterr().err

    # Frontmatter-Fallback: dateien: im Kopf zählt genauso.
    _aufgabe(bundle, "c", frontmatter_dateien=["definitions/app/static/js/liste.js"])
    assert _claim("c") == session.EXIT_KONFLIKT
    assert "definitions/app/static/js/liste.js" in capsys.readouterr().err


# --- T7: disjunkte Dateien -------------------------------------------------


def test_t7_disjunkte_dateien_beide_erlaubt(bundle):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz")
    _aufgabe(bundle, "a", ["definitions/a.py"])
    _aufgabe(bundle, "b", ["definitions/b.py"])
    _aufgabe(bundle, "c")

    assert _claim("a", session_id="abc") == session.EXIT_OK
    assert _claim("b", session_id="xyz") == session.EXIT_OK
    # Aufgabe ohne Dateien kollidiert mit nichts.
    assert _claim("c", session_id="xyz") == session.EXIT_OK

    assert _lies_sperre(bundle, "c")["dateien"] == []


# --- T8: Verleih an Unter-Agenten und fremdes Release ----------------------


def test_t8_verleih_und_fremdes_release(bundle, capsys):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz")
    _aufgabe(bundle, "a", ["definitions/a.py"])

    assert _claim("a", "--unter", "coder") == session.EXIT_OK
    assert _claim("a", "--unter", "tester") == session.EXIT_OK

    daten = _lies_sperre(bundle, "a")
    assert daten["halter"] == "abc"
    assert daten["unter_agenten"] == ["coder", "tester"]

    assert _release("a", session_id="xyz") == session.EXIT_FREMDE_SPERRE

    assert "sabc" in capsys.readouterr().err
    assert _sperrpfad(bundle, "a").is_file()


# --- T9: Release durch den Halter ------------------------------------------


def test_t9_release(bundle, monkeypatch):
    _registriere(bundle, "abc")
    _aufgabe(bundle, "a", ["definitions/a.py"])
    assert _claim("a", "--unter", "coder") == session.EXIT_OK
    log_vorher = _logzeilen(bundle)

    spaeter = JETZT + timedelta(minutes=5)
    monkeypatch.setattr(session, "jetzt", lambda: spaeter)
    assert _release("a", "--ergebnis", "abgeschlossen") == session.EXIT_OK

    assert not _sperrpfad(bundle, "a").exists()
    assert session.lade_registry("abc")["sperren"] == []
    neue = _logzeilen(bundle)[len(log_vorher):]
    assert len(neue) == 1
    assert "Dauer" in neue[0]
    assert "Ergebnis" in neue[0]
    assert "abgeschlossen" in neue[0]
    assert "Unter-Agenten" in neue[0]
    assert "coder" in neue[0]


# --- T10: OKF-Scan und gitignore -------------------------------------------


def _app_verzeichnis():
    for kandidat in Path(__file__).resolve().parents:
        for teil in (kandidat / "app", kandidat / "definitions" / "app"):
            if (teil / "okf_bundle.py").is_file():
                return teil
    raise AssertionError("app/okf_bundle.py nicht gefunden")


def test_t10_scan_und_gitignore(bundle, monkeypatch):
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "log.md").write_text("# Log\n", encoding="utf-8")
    _aufgabe(bundle, "a", ["definitions/a.py"])
    _registriere(bundle)

    sys.path.insert(0, str(_app_verzeichnis()))
    import okf_bundle

    monkeypatch.setattr(okf_bundle, "BUNDLE_ROOT", str(bundle))
    vorher = okf_bundle.scan()

    assert _claim("a") == session.EXIT_OK

    assert okf_bundle.scan() == vorher
    assert not _sperrpfad(bundle, "a").name.endswith(".md")

    repo = next(
        (
            kandidat
            for kandidat in Path(__file__).resolve().parents
            if (kandidat / ".gitignore").is_file()
            and "wissen/aufgaben/.sperren" in (kandidat / ".gitignore").read_text(encoding="utf-8")
        ),
        None,
    )
    if repo is None or subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-dir"],
        check=False,
        capture_output=True,
        text=True,
    ).returncode != 0:
        # setup.sh verteilt die Sperr-Muster (noch) nicht in Zielprojekte;
        # geprüft wird die .gitignore des Quell-Repos (wie bei A45). Ohne
        # Git-Metadaten (z. B. frisch installiertes tmp-Ziel) ist check-ignore
        # nicht aussagekräftig.
        pytest.skip("kein Git-Repository mit Sperr-Muster")

    def ignoriert(pfad):
        ergebnis = subprocess.run(
            ["git", "-C", str(repo), "check-ignore", "-q", pfad],
            check=False,
            capture_output=True,
            text=True,
        )
        return ergebnis.returncode == 0

    assert ignoriert("wissen/aufgaben/.sperren/a.lock")
    assert not ignoriert("wissen/aufgaben/a.md")


# --- T11: zwei parallele Claims --------------------------------------------

CLAIM_SKRIPT = """
import sys
sys.path.insert(0, sys.argv[1])
import session
# Dieselbe injizierte Identität wie im Testprozess: Die Registry-Einträge
# gehören dem Testprozess und müssen für den Abgleich lebendig wirken.
session.prozess_start = lambda pid: sys.argv[2]
session.boot_id = lambda: sys.argv[3]
raise SystemExit(session.main(["claim", "a"]))
"""


def test_t11_parallele_claims(bundle):
    _registriere(bundle, "s1")
    _registriere(bundle, "s2")
    _aufgabe(bundle, "a", ["definitions/a.py"])

    werkzeuge = Path(__file__).resolve().parents[1]
    umgebung = {**os.environ, "BUNDLE_ROOT": str(bundle)}
    prozesse = [
        subprocess.Popen(
            [sys.executable, "-c", CLAIM_SKRIPT, str(werkzeuge), STARTZEIT, BOOT],
            env={**umgebung, "OPENCODE_SESSION_ID": session_id},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for session_id in ("s1", "s2")
    ]
    codes = sorted(prozess.wait() for prozess in prozesse)

    assert codes == [session.EXIT_OK, session.EXIT_BELEGT]
    daten = _lies_sperre(bundle, "a")
    assert set(daten) == set(session.SPERR_FELDER)
    assert daten["halter"] in ("s1", "s2")
    # Kein halber Zustand: genau eine Registry-Sperrliste enthält die Aufgabe.
    assert sum(
        "aufgabe:a" in session.lade_registry(session_id)["sperren"] for session_id in ("s1", "s2")
    ) == 1
    assert not list((bundle / "aufgaben" / ".sperren").glob(".tmp-*"))


# --- Nachbesserung W1: Übernahme abgelaufener Sperren ist atomar -----------


UEBERNAHME_SKRIPT = """
import sys, time
sys.path.insert(0, sys.argv[1])
import session

session.main(["start", "--session", sys.argv[2]])
_echt = session._halter_lebendig
_aufrufe = []

def langsam(halter, probe=None):
    # Nach dem Lesen der alten Sperre warten: beide Claimer halten sie
    # gleichzeitig für tot, bevor einer sie übernimmt.
    if not _aufrufe:
        _aufrufe.append(halter)
        time.sleep(1.0)
    return _echt(halter, probe)

session._halter_lebendig = langsam
code = session.main(["claim", "a"])
# Sperre bis nach dem Erwachen des anderen Prozesses halten.
time.sleep(2.0)
raise SystemExit(code)
"""


def test_w1_parallele_uebernahme_abgelaufener_sperre(bundle):
    _aufgabe(bundle, "a", ["definitions/a.py"])
    # Echte Uhrzeit: die Subprozesse laufen ohne die injizierte Testzeit.
    abgelaufen = datetime.now(timezone.utc) - timedelta(hours=1)
    _schreibe_sperre(
        bundle,
        "a",
        halter="tot",
        erneuert=abgelaufen,
        ttl_sekunden=60,
        dateien=["definitions/a.py"],
    )
    werkzeuge = Path(__file__).resolve().parents[1]
    umgebung = {**os.environ, "BUNDLE_ROOT": str(bundle)}
    prozesse = [
        subprocess.Popen(
            [sys.executable, "-c", UEBERNAHME_SKRIPT, str(werkzeuge), session_id],
            env={**umgebung, "OPENCODE_SESSION_ID": session_id},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for session_id in ("s1", "s2")
    ]
    codes = [prozess.wait() for prozess in prozesse]

    assert codes.count(session.EXIT_OK) == 1, codes
    assert _lies_sperre(bundle, "a")["halter"] in ("s1", "s2")


# --- Nachbesserung H1: nie eine halbe Sperrdatei ---------------------------


def test_h1_absturz_beim_anlegen_hinterlaesst_keine_sperre(bundle, monkeypatch):
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/x.py"])

    echt_link = os.link

    def kein_platz(quelle, ziel, *args, **kwargs):
        # Nur die Aufgaben-Sperre scheitert: der Abgleich-Lock (A46) davor ist ein
        # anderer Pfad und darf normal entstehen und wieder verschwinden.
        if Path(ziel).name == "a.lock":
            raise OSError(28, "Kein Platz auf dem Gerät")
        return echt_link(quelle, ziel, *args, **kwargs)

    monkeypatch.setattr(os, "link", kein_platz)

    assert _claim("a") == session.EXIT_FEHLER

    verzeichnis = bundle / "aufgaben" / ".sperren"
    assert not _sperrpfad(bundle, "a").exists()
    assert not list(verzeichnis.iterdir())


def test_h1_release_entfernt_unlesbare_eigene_sperre(bundle):
    eintrag = _registriere(bundle)
    eintrag["sperren"] = ["aufgabe:a"]
    session.schreibe_registry(eintrag)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    pfad = _sperrpfad(bundle, "a")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("{ kaputt", encoding="utf-8")

    assert _release("a") == session.EXIT_OK

    assert not pfad.exists()
    assert session.lade_registry("abc")["sperren"] == []


def test_h1_release_meldet_unlesbare_fremde_sperre(bundle, capsys):
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    pfad = _sperrpfad(bundle, "a")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("{ kaputt", encoding="utf-8")

    assert _release("a") == session.EXIT_EINGABE

    assert "unlesbar" in capsys.readouterr().err
    assert pfad.exists()


# --- Nachbesserung H4: „übernommen" erst nach erfolgreicher Anlage --------


def test_h4_uebernahme_loggt_erst_nach_erfolgreicher_anlage(bundle, monkeypatch):
    _registriere(bundle, "abc")
    _registriere(bundle, "xyz", lebendig=False)
    _registriere(bundle, "zzz", lebendig=True)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    _schreibe_sperre(
        bundle,
        "a",
        halter="xyz",
        erneuert=JETZT - timedelta(hours=1),
        ttl_sekunden=60,
        dateien=["definitions/x.py"],
    )

    def konkurrent(pfad, inhalt):
        # Zwischen Übernahme und Anlage gewinnt eine andere lebende Session.
        _schreibe_sperre(bundle, "a", halter="zzz", erneuert=JETZT, ttl_sekunden=TTL)
        return False

    monkeypatch.setattr(session, "_exklusiv_anlegen", konkurrent)

    assert _claim("a") == session.EXIT_BELEGT

    assert not any("übernommen" in zeile for zeile in _logzeilen(bundle))
    assert _lies_sperre(bundle, "a")["halter"] == "zzz"


# --- A46-P5: Abgleich vor jedem Claim ---------------------------------------


def test_claim_raeumt_vor_der_sperrpruefung_auf(bundle, monkeypatch):
    """Reihenfolge: Session-ID → Abgleich → Sperrprüfung/``O_EXCL``."""
    _registriere(bundle)
    _aufgabe(bundle, "a", ["definitions/x.py"])
    aufrufe = []
    monkeypatch.setattr(
        session_abgleich,
        "aufraeumen",
        lambda *args, **kwargs: aufrufe.append("aufraeumen"),
    )
    echt_lese = session._lese_sperre
    monkeypatch.setattr(
        session,
        "_lese_sperre",
        lambda pfad: aufrufe.append("sperrpruefung") or echt_lese(pfad),
    )
    echt_anlegen = session._exklusiv_anlegen
    monkeypatch.setattr(
        session,
        "_exklusiv_anlegen",
        lambda pfad, inhalt: aufrufe.append("sperre") or echt_anlegen(pfad, inhalt),
    )

    assert _claim("a") == session.EXIT_OK

    # A51/P2: Nach der Aufgaben-Sperre folgen die Datei-Sperren der Aufgabe.
    # Die Reihenfolge „Abgleich → Sperrprüfung → Anlage“ gilt für die
    # Aufgaben-Sperre und bleibt der Anfang der Aufrufliste.
    assert aufrufe[:3] == ["aufraeumen", "sperrpruefung", "sperre"]


def test_claim_ohne_session_id_raeumt_nicht_auf(bundle, monkeypatch, capsys):
    """Ohne Session-ID (kein ``--session``, kein Env): Exit 2, kein Abgleich, keine Sperre."""
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    _aufgabe(bundle, "a", [])
    aufrufe = []
    monkeypatch.setattr(
        session_abgleich,
        "aufraeumen",
        lambda *args, **kwargs: aufrufe.append("aufraeumen"),
    )

    assert session.main(["claim", "a"]) == session.EXIT_EINGABE

    assert aufrufe == []
    assert "Session-ID" in capsys.readouterr().err
    assert not _sperrpfad(bundle, "a").exists()


# --- W-Befund S9: start im Subprozess, claim im nächsten -------------------


def test_s9_claim_nach_start_im_naechsten_prozess(bundle):
    """S9: Der Registry-Eintrag überlebt den kurzlebigen ``start``-Prozess.

    ``start`` speichert die Halter-PID (langlebiger Ahne) statt der PID des
    CLI-Prozesses; der Abgleich vor ``claim`` hält die Session deshalb für
    lebendig, entfernt den Eintrag nicht und lässt den Claim zu.
    """
    _aufgabe(bundle, "a", [])
    werkzeuge = Path(__file__).resolve().parents[1]
    umgebung = {**os.environ, "BUNDLE_ROOT": str(bundle), "OPENCODE_SESSION_ID": "s9"}
    befehl = [sys.executable, str(werkzeuge / "session.py")]

    start = subprocess.run(
        [*befehl, "start"], env=umgebung, capture_output=True, text=True, check=False
    )
    assert start.returncode == session.EXIT_OK, start.stderr

    claim = subprocess.run(
        [*befehl, "claim", "a"], env=umgebung, capture_output=True, text=True, check=False
    )

    assert claim.returncode == session.EXIT_OK, claim.stderr
    assert _sperrpfad(bundle, "a").is_file()
    assert (bundle / "sessions" / "ss9.json").is_file()


def test_claim_und_release_frischen_den_heartbeat(bundle, monkeypatch):
    """Claim und Release aktualisieren den eigenen Heartbeat der Session."""
    _registriere(bundle, heartbeat=JETZT - timedelta(hours=2))
    _aufgabe(bundle, "a", [])
    claim_zeit = JETZT + timedelta(minutes=1)
    release_zeit = JETZT + timedelta(minutes=2)
    zeiten = [claim_zeit, release_zeit]
    monkeypatch.setattr(session, "jetzt", lambda: zeiten.pop(0))

    assert _claim("a") == session.EXIT_OK
    assert session.lade_registry("abc")["heartbeat"] == claim_zeit.isoformat()

    assert _release("a") == session.EXIT_OK
    assert session.lade_registry("abc")["heartbeat"] == release_zeit.isoformat()
