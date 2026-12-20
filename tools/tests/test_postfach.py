"""Tests für Postfach und Übergabe in ``session.py`` (A48).

Alle Tests arbeiten ausschließlich auf ``tmp_path``-Bundles; ``wissen/sessions/``
des echten Bundles wird nie beschrieben. Zeit, Prozess-Startzeit und Boot-ID
werden injiziert (monkeypatch), damit keine echten Prozesse oder Uhrzeiten
gebraucht werden.
"""

import json
import os
import stat
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402

BUNDLE_UMGEBUNG = "BUNDLE_ROOT"
STARTZEIT = "4242.17"
BOOT = "boot-test"
JETZT = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)

VOLLSTAENDIGE_UEBERGABE = {
    "stand": "Umsetzung fertig, Tests grün.",
    "naechster_schritt": "Review anfordern.",
    "offene_fragen": "Keine.",
    "belege": "pytest: alle Tests grün.",
}


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(wurzel))
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    return wurzel


def _start(tmp_path, session_id):
    return session.main(
        ["start", "--session", session_id, "--verzeichnis", str(tmp_path)]
    )


def _senden(an, von="abc", text="Hallo", betreff=""):
    argumente = ["nachricht", "senden", "--an", an, "--text", text, "--session", von]
    if betreff:
        argumente += ["--betreff", betreff]
    return session.main(argumente)


def _inbox(bundle, session_id):
    return bundle / "sessions" / session_id / "inbox"


def _gelesen(bundle, session_id):
    return bundle / "sessions" / session_id / "gelesen"


def _nachrichtendateien(bundle, session_id):
    return sorted(_inbox(bundle, session_id).glob("*.json"))


def _zeitfolge(monkeypatch, *zeiten):
    rest = list(zeiten)
    monkeypatch.setattr(session, "jetzt", lambda: rest.pop(0))


def _aufgabe(bundle, inhalt="# Ziel\n\nTestziel.\n\n# Ergebnisse\n\n- Alt.\n"):
    verzeichnis = bundle / "aufgaben"
    verzeichnis.mkdir(exist_ok=True)
    pfad = verzeichnis / "a99-test.md"
    pfad.write_text(inhalt, encoding="utf-8")
    return pfad


def _uebergabe(aufgabe, **felder):
    argumente = ["uebergabe", "schreiben", str(aufgabe)]
    optionen = {
        "stand": "--stand",
        "naechster_schritt": "--naechster-schritt",
        "offene_fragen": "--offene-fragen",
        "belege": "--belege",
    }
    for schluessel, option in optionen.items():
        if schluessel in felder:
            argumente += [option, felder[schluessel]]
    return session.main(argumente)


# --- T1: Senden legt genau eine eindeutige JSON-Nachricht an ---------------


def test_t1_senden_legt_genau_eine_nachricht_an(bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK

    assert _senden("def", betreff="Status") == session.EXIT_OK

    dateien = _nachrichtendateien(bundle, "def")
    assert len(dateien) == 1
    # Laufzeitdatei ist JSON, keine .md (OKF-Scan bleibt unberührt).
    assert dateien[0].suffix == ".json"

    daten = json.loads(dateien[0].read_text(encoding="utf-8"))
    assert set(daten) == set(session.NACHRICHT_FELDER)
    assert daten == {
        "id": dateien[0].stem,
        "art": "auftrag",
        "bezug": "",
        "faellig": "",
        "prioritaet": "",
        "von": "abc",
        "an": "def",
        "zeit": JETZT.isoformat(),
        "text": "Hallo",
        "betreff": "Status",
    }


def test_t1_gleiche_sekunde_kollidiert_nicht(bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK

    assert _senden("def", text="erste") == session.EXIT_OK
    assert _senden("def", text="zweite") == session.EXIT_OK

    dateien = _nachrichtendateien(bundle, "def")
    assert len(dateien) == 2
    assert len({pfad.name for pfad in dateien}) == 2
    texte = sorted(json.loads(pfad.read_text(encoding="utf-8"))["text"] for pfad in dateien)
    assert texte == ["erste", "zweite"]


# --- T2: Lesen chronologisch, Quittieren idempotent ------------------------


def test_t2_lesen_chronologisch_und_quittieren_idempotent(
    bundle, tmp_path, monkeypatch, capsys
):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    _zeitfolge(
        monkeypatch,
        JETZT,
        JETZT + timedelta(minutes=1),
        JETZT + timedelta(minutes=2),
    )
    for text in ("erste", "zweite", "dritte"):
        assert _senden("def", text=text) == session.EXIT_OK

    dateien = [pfad.name for pfad in _nachrichtendateien(bundle, "def")]
    assert session.main(["postfach", "lesen", "--session", "def"]) == session.EXIT_OK
    ausgabe = capsys.readouterr().out
    assert "Keine ungelesenen" not in ausgabe
    positionen = [ausgabe.index(name) for name in dateien]
    assert positionen == sorted(positionen)
    assert ausgabe.index("erste") < ausgabe.index("zweite") < ausgabe.index("dritte")

    # Ohne Quittung bleibt die Nachricht ungelesen.
    assert len(_nachrichtendateien(bundle, "def")) == 3

    quittiert = dateien[1]
    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")
    assert session.main(["postfach", "quittieren", quittiert]) == session.EXIT_OK
    assert (_gelesen(bundle, "def") / quittiert).is_file()
    assert not (_inbox(bundle, "def") / quittiert).exists()

    # Zweites Quittieren ist harmlos (Exit 0, keine Änderung).
    capsys.readouterr()
    assert session.main(["postfach", "quittieren", quittiert]) == session.EXIT_OK
    assert "bereits quittiert" in capsys.readouterr().out

    # Quittierte Nachricht erscheint nicht mehr beim Lesen.
    assert session.main(["postfach", "lesen", "--session", "def"]) == session.EXIT_OK
    ausgabe = capsys.readouterr().out
    assert quittiert not in ausgabe
    assert "erste" in ausgabe
    assert "dritte" in ausgabe


def test_t2_quittieren_zielkollision_erhaelt_beide_nachrichten(
    bundle, tmp_path, monkeypatch
):
    """W1: gleicher Dateiname in ``gelesen/`` → Zählername, nichts wird gelöscht."""
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert _senden("def", text="neu") == session.EXIT_OK
    name = _nachrichtendateien(bundle, "def")[0].name

    alt = _gelesen(bundle, "def") / name
    alt.parent.mkdir(parents=True)
    alt.write_text(json.dumps({"text": "alt"}), encoding="utf-8")

    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")
    assert session.main(["postfach", "quittieren", name]) == session.EXIT_OK

    assert json.loads(alt.read_text(encoding="utf-8"))["text"] == "alt"
    inhalte = sorted(
        json.loads(pfad.read_text(encoding="utf-8"))["text"]
        for pfad in _gelesen(bundle, "def").glob("*.json")
    )
    assert inhalte == ["alt", "neu"]
    assert not _nachrichtendateien(bundle, "def")


def test_t2_quittieren_paralleler_aufruf_ist_harmlos(
    bundle, tmp_path, monkeypatch, capsys
):
    """W1: verschwindet die Quelle zwischen Prüfung und Verschieben → Exit 0."""
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert _senden("def") == session.EXIT_OK
    name = _nachrichtendateien(bundle, "def")[0].name
    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")

    def inzwischen_weg(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(os, "replace", inzwischen_weg)

    assert session.main(["postfach", "quittieren", name]) == session.EXIT_OK
    assert "bereits quittiert" in capsys.readouterr().out


def test_s1_quittieren_mit_session_option(bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert _senden("def") == session.EXIT_OK
    name = _nachrichtendateien(bundle, "def")[0].name
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)

    assert (
        session.main(["postfach", "quittieren", name, "--session", "def"])
        == session.EXIT_OK
    )

    assert (_gelesen(bundle, "def") / name).is_file()


def test_t2_lesen_ohne_nachrichten(bundle, capsys):
    assert session.main(["postfach", "lesen", "--session", "def"]) == session.EXIT_OK

    assert "Keine ungelesenen Nachrichten." in capsys.readouterr().out


def test_t2_quittieren_wehrt_pfadausbruch_ab(bundle, monkeypatch, capsys):
    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")

    assert session.main(["postfach", "quittieren", "../sabc.json"]) == session.EXIT_EINGABE

    assert "unzulässig" in capsys.readouterr().err
    assert not (bundle / "sessions" / "def").exists()


def test_t2_quittieren_unbekannte_nachricht(bundle, monkeypatch, capsys):
    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")

    assert session.main(["postfach", "quittieren", "gibtsnicht.json"]) == session.EXIT_EINGABE

    assert "nicht gefunden" in capsys.readouterr().err


# --- T3: Unbekannter Empfänger wird abgelehnt ------------------------------


def test_t3_unbekannter_empfaenger_wird_abgelehnt(bundle, tmp_path, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK

    assert _senden("fehlt") == session.EXIT_EINGABE

    assert "nicht registriert" in capsys.readouterr().err
    assert not (bundle / "sessions" / "fehlt").exists()


def test_t3_senden_ohne_absender_id(bundle, tmp_path, monkeypatch, capsys):
    assert _start(tmp_path, "def") == session.EXIT_OK
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)

    assert (
        session.main(["nachricht", "senden", "--an", "def", "--text", "x"])
        == session.EXIT_EINGABE
    )

    assert "Session-ID" in capsys.readouterr().err
    assert not _inbox(bundle, "def").exists()


# --- T4: Übergabe vollständig bzw. unvollständig ---------------------------


def test_t4_uebergabe_vollstaendig_wird_angehaengt(bundle):
    pfad = _aufgabe(bundle)
    vorher = pfad.read_text(encoding="utf-8")

    assert _uebergabe("A99", **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_OK

    text = pfad.read_text(encoding="utf-8")
    # Übrige Abschnitte bleiben byte-identisch (nur angehängt).
    assert text.startswith(vorher)
    assert text.count("# Übergabe") == 1
    erwartet = {
        "Stand": VOLLSTAENDIGE_UEBERGABE["stand"],
        "Nächster Schritt": VOLLSTAENDIGE_UEBERGABE["naechster_schritt"],
        "Offene Fragen": VOLLSTAENDIGE_UEBERGABE["offene_fragen"],
        "Belege": VOLLSTAENDIGE_UEBERGABE["belege"],
    }
    for name, wert in erwartet.items():
        assert f"## {name}" in text
        assert wert in text


def test_t4_fehlendes_pflichtfeld_aendert_nichts(bundle, capsys):
    pfad = _aufgabe(bundle)
    vorher = pfad.read_bytes()
    unvollstaendig = dict(VOLLSTAENDIGE_UEBERGABE)
    del unvollstaendig["belege"]

    assert _uebergabe("A99", **unvollstaendig) == session.EXIT_EINGABE

    assert pfad.read_bytes() == vorher
    assert "Belege" in capsys.readouterr().err


def test_t4_unbekannte_aufgabe(bundle, capsys):
    assert _uebergabe("A77", **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_EINGABE

    assert "nicht gefunden" in capsys.readouterr().err


def test_t4_aufgabe_ausserhalb_des_bundles_wird_abgelehnt(bundle, tmp_path, capsys):
    """W4: nur ``.md``-Dateien unter ``wissen/aufgaben/`` sind zulässig."""
    fremd = tmp_path / "fremd.md"
    fremd.write_text("# Fremd\n", encoding="utf-8")
    vorher = fremd.read_bytes()

    assert _uebergabe(str(fremd), **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_EINGABE
    assert fremd.read_bytes() == vorher
    assert "außerhalb" in capsys.readouterr().err

    assert _uebergabe("/etc/hosts", **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_EINGABE
    assert ".md" in capsys.readouterr().err


# --- T5: Bestehender Abschnitt wird aktualisiert, nicht gedoppelt ----------


def test_t5_bestehender_abschnitt_wird_ersetzt(bundle):
    pfad = _aufgabe(
        bundle,
        inhalt=(
            "# Ziel\n\nZiel.\n\n"
            "# Übergabe\n\n## Stand\nAlt.\n\n"
            "# Ergebnisse\n\n- Eintrag.\n"
        ),
    )

    assert _uebergabe(str(pfad), **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_OK
    geaendert = dict(VOLLSTAENDIGE_UEBERGABE, stand="Neu.")
    assert _uebergabe(str(pfad), **geaendert) == session.EXIT_OK

    text = pfad.read_text(encoding="utf-8")
    assert text.count("# Übergabe") == 1
    assert "Neu." in text
    assert "Alt." not in text
    # Reihenfolge der Abschnitte bleibt erhalten.
    assert text.index("# Ziel") < text.index("# Übergabe") < text.index("# Ergebnisse")
    assert "- Eintrag." in text


def test_t5_uebergabe_erhaelt_dateimodus(bundle):
    """W2: atomares Schreiben darf den Dateimodus nicht auf 0600 setzen."""
    pfad = _aufgabe(bundle)
    os.chmod(pfad, 0o644)

    assert _uebergabe("A99", **VOLLSTAENDIGE_UEBERGABE) == session.EXIT_OK

    assert stat.S_IMODE(pfad.stat().st_mode) == 0o644


# --- T6: OKF-Scan unverändert, Postfach gitignored -------------------------


def _app_verzeichnis():
    for kandidat in Path(__file__).resolve().parents:
        for teil in (kandidat / "app", kandidat / "definitions" / "app"):
            if (teil / "okf_bundle.py").is_file():
                return teil
    raise AssertionError("app/okf_bundle.py nicht gefunden")


def test_t6_scan_bleibt_unveraendert(bundle, tmp_path, monkeypatch):
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "log.md").write_text("# Log\n", encoding="utf-8")
    (bundle / "aufgaben").mkdir()
    (bundle / "aufgaben" / "a1.md").write_text("# A1\n", encoding="utf-8")

    sys.path.insert(0, str(_app_verzeichnis()))
    import okf_bundle

    monkeypatch.setattr(okf_bundle, "BUNDLE_ROOT", str(bundle))
    vorher = okf_bundle.scan()

    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert _senden("def") == session.EXIT_OK
    monkeypatch.setenv("OPENCODE_SESSION_ID", "def")
    datei = _nachrichtendateien(bundle, "def")[0].name
    assert session.main(["postfach", "quittieren", datei]) == session.EXIT_OK

    assert okf_bundle.scan() == vorher


def _gitignore_mit_postfach_mustern():
    """Projektwurzel, deren ``.gitignore`` die Postfach-Muster enthält."""
    for kandidat in Path(__file__).resolve().parents:
        gitignore = kandidat / ".gitignore"
        if gitignore.is_file() and "wissen/sessions/*/inbox/" in gitignore.read_text(
            encoding="utf-8"
        ):
            return kandidat
    return None


def _ignoriert(repo, pfad):
    ergebnis = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "-q", pfad],
        check=False,
        capture_output=True,
        text=True,
    )
    return ergebnis.returncode == 0


def test_t6_postfach_dateien_sind_gitignored():
    repo = _gitignore_mit_postfach_mustern()
    if repo is None:
        pytest.skip("Postfach-Muster nicht in dieser .gitignore")
    assert _ignoriert(repo, "wissen/sessions/def/inbox/20261212T100000000000Z-abc.json")
    assert _ignoriert(repo, "wissen/sessions/def/gelesen/20261212T100000000000Z-abc.json")
    assert _ignoriert(repo, "wissen/sessions/archiv/def-20261212T100000000000Z/inbox/a.json")
    assert not _ignoriert(repo, "wissen/sessions/log.md")


# --- T7: Entfernte Session lässt kein verwaistes Postfach zurück ----------


def test_t7_postfach_entfernter_session_wird_archiviert(bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert _senden("def") == session.EXIT_OK

    postfach = bundle / "sessions" / "def"
    dateien = [pfad.name for pfad in _nachrichtendateien(bundle, "def")]
    assert dateien

    ziel = session.raeume_postfach_auf("def")

    assert ziel is not None and ziel.is_dir()
    assert ziel.parent == bundle / "sessions" / "archiv"
    assert not postfach.exists()
    assert (ziel / "inbox" / dateien[0]).is_file()
    # Zweiter Aufruf ist harmlos (idempotent).
    assert session.raeume_postfach_auf("def") is None
    log = (bundle / "sessions" / "log.md").read_text(encoding="utf-8")
    assert "Postfach archiviert: def" in log


# --- A54/P1: Nachrichtenprotokoll (id, art, bezug, faellig, prioritaet) ----


def _protokoll_nachricht(an, von="abc", **felder):
    argumente = ["nachricht", "senden", "--an", an, "--text", felder.pop("text", "Hallo")]
    argumente += ["--session", von]
    for name, wert in felder.items():
        argumente += [f"--{name}", wert]
    return session.main(argumente)


def test_a54_p1_alte_nachricht_ohne_protokollfelder_bleibt_lesbar(
    bundle, tmp_path, capsys
):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    inbox = _inbox(bundle, "def")
    inbox.mkdir(parents=True)
    alt = {
        "von": "abc",
        "an": "def",
        "zeit": JETZT.isoformat(),
        "text": "Altbestand",
        "betreff": "Alt",
    }
    datei = inbox / "20260101T000000000000Z-abc.json"
    datei.write_text(json.dumps(alt), encoding="utf-8")

    assert session.main(["postfach", "lesen", "--session", "def"]) == session.EXIT_OK
    assert "Altbestand" in capsys.readouterr().out

    assert (
        session.main(["postfach", "quittieren", datei.name, "--session", "def"])
        == session.EXIT_OK
    )
    assert not datei.exists()
    assert (bundle / "sessions" / "def" / "gelesen" / datei.name).is_file()


def test_a54_p1_neue_nachricht_traegt_protokollfelder(bundle, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK

    assert (
        _protokoll_nachricht(
            "def",
            art="statusabfrage",
            faellig="2026-12-12T12:00:00+00:00",
            prioritaet="hoch",
            text="Bitte Status",
        )
        == session.EXIT_OK
    )

    dateien = _nachrichtendateien(bundle, "def")
    assert len(dateien) == 1
    daten = json.loads(dateien[0].read_text(encoding="utf-8"))
    assert set(daten) == set(session.NACHRICHT_FELDER)
    assert daten["id"] == dateien[0].stem
    assert daten["art"] == "statusabfrage"
    assert daten["bezug"] == ""
    assert daten["faellig"] == "2026-12-12T12:00:00+00:00"
    assert daten["prioritaet"] == "hoch"


def test_a54_p1_antwort_verweist_auf_abfrage(bundle, tmp_path, capsys):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK
    assert (
        _protokoll_nachricht("def", art="statusabfrage", text="Status?")
        == session.EXIT_OK
    )
    abfrage = _nachrichtendateien(bundle, "def")[0].stem

    assert (
        _protokoll_nachricht(
            "abc", von="def", art="antwort", bezug=abfrage, text="Alles gut"
        )
        == session.EXIT_OK
    )

    antwort = _nachrichtendateien(bundle, "abc")[0]
    daten = json.loads(antwort.read_text(encoding="utf-8"))
    assert daten["art"] == "antwort"
    assert daten["bezug"] == abfrage

    assert session.main(["postfach", "lesen", "--session", "abc"]) == session.EXIT_OK
    ausgabe = capsys.readouterr().out
    assert "antwort" in ausgabe
    assert abfrage in ausgabe


def test_a54_p1_ungueltige_art_und_faellig_werden_abgelehnt(
    bundle, tmp_path, capsys
):
    assert _start(tmp_path, "abc") == session.EXIT_OK
    assert _start(tmp_path, "def") == session.EXIT_OK

    assert _protokoll_nachricht("def", art="quatsch") == session.EXIT_EINGABE
    assert _protokoll_nachricht("def", faellig="morgen") == session.EXIT_EINGABE
    assert _nachrichtendateien(bundle, "def") == []
