"""Tests für den Fragen-Kanal (A57).

P1 Fragen/Antworten im Markdown, P2 Nachrichtentyp ``frage`` und Status,
P3 Detail-Link (A56), P4 Telegram-Format, P5 Wache-Befunde.
Alle Tests arbeiten rein textuell bzw. auf ``tmp_path``-Bundles – kein
Modellaufruf, kein Netzwerk.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fragen  # noqa: E402
import session  # noqa: E402
import session_master_worker as mw  # noqa: E402
import telegram_send  # noqa: E402

BUNDLE_UMGEBUNG = "BUNDLE_ROOT"
STARTZEIT = "4242.17"
BOOT = "boot-test"
JETZT = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)

FRAGEN_TEXT = """# Fragen an die Projektleitung

Q1: Erste Frage?
Kontext: etwas.
Default: weiter ohne Antwort.

Q2: Zweite Frage?
Default: nein.
"""


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv(BUNDLE_UMGEBUNG, str(wurzel))
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "jetzt", lambda: JETZT)
    return wurzel


def _registry(bundle, session_id, rolle="coder", name="", **felder):
    eintrag = {
        "id": session_id,
        "rolle": rolle,
        "name": name,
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


def _eintrag(bundle, session_id):
    return json.loads(
        (bundle / "sessions" / f"s{session_id}.json").read_text(encoding="utf-8")
    )


def _aufgabe(bundle, aufgabe, text):
    verzeichnis = bundle / "aufgaben"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"{aufgabe}.md"
    pfad.write_text(text, encoding="utf-8")
    return pfad


def _sperre(bundle, aufgabe, halter, ttl=900):
    verzeichnis = bundle / "aufgaben" / ".sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    (verzeichnis / f"{aufgabe}.lock").write_text(
        json.dumps(
            {
                "aufgabe": aufgabe,
                "dateien": [],
                "erneuert": JETZT.isoformat(),
                "halter": halter,
                "rolle": "coder",
                "seit": JETZT.isoformat(),
                "ttl_sekunden": ttl,
                "unter_agenten": [],
            }
        ),
        encoding="utf-8",
    )


def _nachricht(bundle, an, von="abc", art="auftrag", **felder):
    inbox = bundle / "sessions" / an / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    nummer = len(list(inbox.glob("*.json")))
    name = f"{JETZT.strftime('%Y%m%dT%H%M%S%fZ')}-{von}-{nummer}.json"
    daten = {
        "id": name.removesuffix(".json"),
        "art": art,
        "bezug": "",
        "faellig": "",
        "prioritaet": "",
        "von": von,
        "an": an,
        "zeit": JETZT.isoformat(),
        "text": "Hallo",
        "betreff": "",
    }
    daten.update(felder)
    (inbox / name).write_text(json.dumps(daten), encoding="utf-8")
    return daten["id"]


def _inbox(bundle, session_id):
    verzeichnis = bundle / "sessions" / session_id / "inbox"
    if not verzeichnis.is_dir():
        return []
    return [
        json.loads(pfad.read_text(encoding="utf-8"))
        for pfad in sorted(verzeichnis.glob("*.json"))
    ]


# --- P1: Fragen/Antworten im Markdown --------------------------------------


def test_p1_erkennt_fragen():
    ergebnis = fragen.parse_fragen(FRAGEN_TEXT)

    assert [f["nummer"] for f in ergebnis] == [1, 2]
    assert ergebnis[0]["titel"] == "Erste Frage?"
    assert ergebnis[1]["titel"] == "Zweite Frage?"
    assert [f["nummer"] for f in fragen.offene_fragen(ergebnis)] == [1, 2]


def test_p1_ohne_abschnitt():
    assert fragen.parse_fragen("# Ziel\n\nNur Text.\n") == []


def test_p1_antwort_marker():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n"
        "> Zweite Zeile der Antwort.\n\n"
        "Q2: Zweite?\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Ja.\nZweite Zeile der Antwort."
    assert ergebnis[0]["quelle"] == "antwort"
    assert ergebnis[1]["antwort"] is None
    assert ergebnis[1]["quelle"] is None


def test_p1_antwort_per_nachtrag():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n\n"
        "Q2: Zweite?\n\n"
        "# Nachträge\n\n"
        "> **Nachtrag (Mensch, 2026-12-13):** zu Q2: Ja, mach weiter.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] is None
    assert ergebnis[1]["antwort"] == "zu Q2: Ja, mach weiter."
    assert ergebnis[1]["quelle"] == "nachtrag"


def test_p1_nachtrag_ohne_bezug_beantwortet_nichts():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n\n"
        "# Nachträge\n\n"
        "> **Nachtrag (Mensch, 2026-12-13):** Allgemein: danke.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] is None


def test_p1_verarbeitet_marker():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n"
        "> **Verarbeitet (Worker, 2026-12-13):** umgesetzt.\n\n"
        "Q2: Zweite?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["verarbeitet"] is True
    assert ergebnis[1]["verarbeitet"] is False
    assert [f["nummer"] for f in fragen.beantwortete_unverarbeitete(ergebnis)] == [2]


def test_p1_robustheit_crlf_kleinschreibung_und_fett():
    text = (
        "## Fragen an die Projektleitung\r\n\r\n"
        "**q1:** Groß?\r\n"
        "> **antwort (Mensch):** Ja.\r\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert [f["nummer"] for f in ergebnis] == [1]
    assert ergebnis[0]["antwort"] == "Ja."
    assert ergebnis[0]["quelle"] == "antwort"


def test_p1_robustheit_eingerueckte_marker():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "  > **Antwort (Mensch, 2026-12-13):** Ja.\n"
        "    > Fortsetzung eingerückt.\n"
        "   > **Verarbeitet (Worker, 2026-12-13):** erledigt.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Ja.\nFortsetzung eingerückt."
    assert ergebnis[0]["verarbeitet"] is True


def test_p1_robustheit_doppelte_marker():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Erste Antwort.\n"
        "> **Antwort (Mensch, 2026-12-14):** Zweite Antwort.\n"
        "> **Verarbeitet (Worker, 2026-12-13):** erledigt.\n"
        "> **Verarbeitet (Worker, 2026-12-14):** nochmals erledigt.\n\n"
        "Q2: Zweite?\n"
        "> **Verarbeitet (Worker, 2026-12-13):** ohne Antwort.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    # Die letzte Antwort gewinnt; ``Verarbeitet`` zählt nur mit Antwort davor.
    assert ergebnis[0]["antwort"] == "Zweite Antwort."
    assert ergebnis[0]["verarbeitet"] is True
    assert ergebnis[1]["antwort"] is None
    assert ergebnis[1]["verarbeitet"] is False
    assert [f["nummer"] for f in fragen.offene_fragen(ergebnis)] == [2]
    assert fragen.beantwortete_unverarbeitete(ergebnis) == []


def test_p1_neue_antwort_oeffnet_verarbeitung_wieder():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Erste Antwort.\n"
        "> **Verarbeitet (Worker, 2026-12-13):** erledigt.\n"
        "> **Antwort (Mensch, 2026-12-14):** Zweite Antwort.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Zweite Antwort."
    assert ergebnis[0]["quelle"] == "antwort"
    assert ergebnis[0]["verarbeitet"] is False
    assert [f["nummer"] for f in fragen.beantwortete_unverarbeitete(ergebnis)] == [1]


def test_p1_robustheit_crlf_mehrzeilig():
    text = (
        "# Fragen an die Projektleitung\r\n\r\n"
        "Q1: Erste?\r\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\r\n"
        "> Zweite Zeile.\r\n"
        "\r\n"
        "Q2: Zweite?\r\n"
        "\r\n"
        "# Nachträge\r\n\r\n"
        "> **Nachtrag (Mensch, 2026-12-13):** zu Q2: erledigt.\r\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Ja.\nZweite Zeile."
    assert "\r" not in ergebnis[0]["antwort"]
    assert ergebnis[1]["antwort"] == "zu Q2: erledigt."
    assert ergebnis[1]["quelle"] == "nachtrag"


def test_p1_robustheit_marker_gross_kleinschreibung():
    text = (
        "# FRAGEN AN DIE PROJEKTLEITUNG\n\n"
        "Q1: Erste?\n"
        "> **ANTWORT (Mensch):** Ja.\n"
        "> **vERARBEITET (Worker):** erledigt.\n\n"
        "Q2: Zweite?\n\n"
        "# nachträge\n\n"
        "> **nachtrag (Mensch):** zu Q2: ok.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Ja."
    assert ergebnis[0]["verarbeitet"] is True
    assert ergebnis[1]["antwort"] == "zu Q2: ok."
    assert ergebnis[1]["quelle"] == "nachtrag"


def test_p1_frage_ohne_antwort_blockiert_nicht():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Ohne Antwort?\n"
        "Kontext: nichts.\n\n"
        "Q2: Verarbeitet, aber ohne Antwort?\n"
        "> **Verarbeitet (Worker, 2026-12-13):** quittiert.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert [f["nummer"] for f in ergebnis] == [1, 2]
    assert all(f["antwort"] is None for f in ergebnis)
    assert [f["nummer"] for f in fragen.offene_fragen(ergebnis)] == [1, 2]
    assert fragen.beantwortete_unverarbeitete(ergebnis) == []


def test_p1_leerer_fragen_abschnitt():
    text = "# Fragen an die Projektleitung\n\n# Ziel\n\nNur Text.\n"

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis == []
    assert fragen.offene_fragen(ergebnis) == []


def test_p1_frage_als_listeneintrag():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "- Q1: Erste?\n"
        "* Q2): Zweite?\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert [f["nummer"] for f in ergebnis] == [1, 2]
    assert ergebnis[0]["titel"] == "Erste?"
    assert ergebnis[1]["titel"] == "Zweite?"


def test_p1_marker_tolerant_autor_und_doppelpunkt():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 13.12.2026):** Ja.\n\n"
        "Q2: Zweite?\n"
        "> **Antwort (Mensch)**: Nein.\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "Ja."
    assert ergebnis[1]["antwort"] == "Nein."


def test_p1_nachtrag_im_fragen_abschnitt():
    text = (
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Nachtrag (Mensch, 2026-12-13):** zu Q1: Ja.\n\n"
        "Q2: Zweite?\n"
    )

    ergebnis = fragen.parse_fragen(text)

    assert ergebnis[0]["antwort"] == "zu Q1: Ja."
    assert ergebnis[0]["quelle"] == "nachtrag"
    assert ergebnis[1]["antwort"] is None


def test_p1_abschnitt_mit_fuehrenden_leerzeichen():
    text = "  # Fragen an die Projektleitung\n\nQ1: Erste?\n"

    ergebnis = fragen.parse_fragen(text)

    assert [f["nummer"] for f in ergebnis] == [1]


def test_p1_lies_fragen_nicht_utf8(tmp_path):
    pfad = tmp_path / "aufgabe.md"
    pfad.write_bytes(b"# Fragen an die Projektleitung\n\nQ1: Kaputt?\n> \xff\xfe\n")

    assert fragen.lies_fragen(pfad) == []


# --- P2: Nachrichtentyp ``frage`` und Status -------------------------------


def test_p2_nachrichtenart_frage(bundle):
    _registry(bundle, "abc")
    _registry(bundle, "master1", rolle="PM", name="Master")

    pfad = session.sende_nachricht(
        an="master1",
        von="abc",
        text="Frage",
        art="frage",
        zusatz={
            "aufgabe": "a57-fragen-kanal",
            "fragen": [1, 2],
            "offen": 2,
            "link": "https://app.example/#/detail/x",
        },
    )
    daten = json.loads(pfad.read_text(encoding="utf-8"))

    assert "frage" in session.NACHRICHT_ARTEN
    assert daten["art"] == "frage"
    assert daten["aufgabe"] == "a57-fragen-kanal"
    assert daten["fragen"] == [1, 2]
    assert daten["offen"] == 2
    assert daten["link"] == "https://app.example/#/detail/x"
    # Kernfelder bleiben unangetastet.
    assert daten["von"] == "abc"
    assert daten["an"] == "master1"


def test_p2_frage_melden_cli(bundle, tmp_path, capsys):
    _registry(bundle, "abc", name="A57 – Fragen-Kanal")
    _registry(bundle, "master1", rolle="PM", name="Master")
    (tmp_path / "config.json").write_text(
        json.dumps({"app_url": "https://app.example"}), encoding="utf-8"
    )
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)

    code = session.main(
        ["frage", "melden", "--aufgabe", "a57-fragen-kanal", "--session", "abc"]
    )

    assert code == session.EXIT_OK
    eintrag = _eintrag(bundle, "abc")
    assert eintrag["aufgabe"] == "a57-fragen-kanal"
    assert eintrag["offene_fragen"] == 2
    meldungen = _inbox(bundle, "master1")
    assert len(meldungen) == 1
    meldung = meldungen[0]
    assert meldung["art"] == "frage"
    assert meldung["aufgabe"] == "a57-fragen-kanal"
    assert meldung["fragen"] == [1, 2]
    assert meldung["offen"] == 2
    assert (
        meldung["link"]
        == "https://app.example/#/detail/aufgaben%2Fa57-fragen-kanal.md"
    )
    assert "a57-fragen-kanal" in capsys.readouterr().out


def test_p2_status_anzeige(bundle, capsys):
    _registry(bundle, "abc", aufgabe="a57-fragen-kanal", offene_fragen=2)

    assert session.main(["status", "--session", "abc"]) == session.EXIT_OK

    ausgabe = capsys.readouterr().out
    assert "wartet auf Antwort" in ausgabe
    assert "a57-fragen-kanal" in ausgabe
    assert "2 offene Fragen" in ausgabe


def test_p2_keine_meldung_ohne_offene_fragen(bundle, capsys):
    _registry(bundle, "abc")
    _registry(bundle, "master1", rolle="PM", name="Master")
    _aufgabe(
        bundle,
        "a57-fragen-kanal",
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n",
    )

    code = session.main(
        ["frage", "melden", "--aufgabe", "a57-fragen-kanal", "--session", "abc"]
    )

    assert code == session.EXIT_OK
    assert _inbox(bundle, "master1") == []
    assert _eintrag(bundle, "abc")["offene_fragen"] == 0
    assert "Keine offenen Fragen" in capsys.readouterr().out


def test_p2_master_empfaenger(bundle, capsys):
    _registry(bundle, "abc")
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)

    code = session.main(
        ["frage", "melden", "--aufgabe", "a57-fragen-kanal", "--session", "abc"]
    )

    assert code == session.EXIT_EINGABE
    assert "Master" in capsys.readouterr().err


def test_p2_master_empfaenger_ueberspringt_beendete(bundle):
    _registry(bundle, "abc")
    _registry(bundle, "master1", rolle="PM", name="Master", status="beendet")
    _registry(bundle, "master2", rolle="PM", name="Master")
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)

    code = session.main(
        ["frage", "melden", "--aufgabe", "a57-fragen-kanal", "--session", "abc"]
    )

    assert code == session.EXIT_OK
    assert _inbox(bundle, "master1") == []
    assert len(_inbox(bundle, "master2")) == 1


def test_p2_frage_melden_nicht_utf8(bundle, capsys):
    _registry(bundle, "abc")
    verzeichnis = bundle / "aufgaben"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    (verzeichnis / "a57-fragen-kanal.md").write_bytes(
        b"# Fragen an die Projektleitung\n\nQ1: \xff\n"
    )

    code = session.main(
        ["frage", "melden", "--aufgabe", "a57-fragen-kanal", "--session", "abc"]
    )

    assert code == session.EXIT_EINGABE
    ausgabe = capsys.readouterr()
    assert "UTF-8" in ausgabe.err
    assert "Traceback" not in ausgabe.err


def test_p2_frage_melden_sendefehler_laesst_registry_unveraendert(bundle):
    _registry(bundle, "abc", aufgabe="alt", offene_fragen=1)
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)

    code = session.main(
        [
            "frage",
            "melden",
            "--aufgabe",
            "a57-fragen-kanal",
            "--session",
            "abc",
            "--an",
            "toter",
        ]
    )

    assert code == session.EXIT_EINGABE
    eintrag = _eintrag(bundle, "abc")
    assert eintrag["aufgabe"] == "alt"
    assert eintrag["offene_fragen"] == 1


# --- P3: Detail-Link (A56) -------------------------------------------------


def test_p3_link_urlencodiert(bundle, tmp_path):
    (tmp_path / "config.json").write_text(
        json.dumps({"app_url": "https://app.example/"}), encoding="utf-8"
    )

    assert (
        session.detail_link("aufgaben/a57-fragen-kanal.md")
        == "https://app.example/#/detail/aufgaben%2Fa57-fragen-kanal.md"
    )


def test_p3_link_sonderzeichen(bundle, tmp_path):
    (tmp_path / "config.json").write_text(
        json.dumps({"app_url": "https://app.example"}), encoding="utf-8"
    )

    assert (
        session.detail_link("aufgaben/a b-ü.md")
        == "https://app.example/#/detail/aufgaben%2Fa%20b-%C3%BC.md"
    )


def test_p3_ohne_app_url(bundle):
    assert (
        session.detail_link("aufgaben/a57-fragen-kanal.md")
        == "aufgaben/a57-fragen-kanal.md"
    )


# --- P4: Telegram-Format --------------------------------------------------


def test_p4_fragen_meldung_format():
    link = "https://app.example/#/detail/aufgaben%2Fa57-fragen-kanal.md"

    meldung = telegram_send.baue_fragen_meldung(
        "pmTool", "A57", "2 offene Fragen (Q1, Q2)", link
    )

    assert meldung == (
        f"[pmTool][A57] Fragen offen: 2 offene Fragen (Q1, Q2) | Datei: {link}"
    )


def test_p4_fragen_meldung_ohne_projekt_und_link():
    assert (
        telegram_send.baue_fragen_meldung("", "", "1 offene Frage", "")
        == "[pmTool] Fragen offen: 1 offene Frage"
    )


# --- P5: Wache-Befunde ----------------------------------------------------


def _frage_befunde(bundle):
    return [
        befund
        for befund in mw.pruefe(jetzt=JETZT)
        if befund["grund"].startswith("frage")
    ]


def test_p5_unmeldete_frage(bundle):
    _sperre(bundle, "a57-fragen-kanal", "abc")
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)

    befunde = _frage_befunde(bundle)

    assert [b["grund"] for b in befunde] == ["frage_unmeldet", "frage_unmeldet"]
    assert "Q1" in befunde[0]["detail"]
    assert "a57-fragen-kanal" in befunde[0]["detail"]


def test_p5_gemeldete_frage_kein_befund(bundle):
    _sperre(bundle, "a57-fragen-kanal", "abc")
    _aufgabe(bundle, "a57-fragen-kanal", FRAGEN_TEXT)
    _nachricht(
        bundle,
        "master1",
        von="abc",
        art="frage",
        aufgabe="a57-fragen-kanal",
        fragen=[1, 2],
        offen=2,
    )

    assert _frage_befunde(bundle) == []


def test_p5_unverarbeitete_antwort(bundle):
    _sperre(bundle, "a57-fragen-kanal", "abc")
    _aufgabe(
        bundle,
        "a57-fragen-kanal",
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n",
    )

    befunde = _frage_befunde(bundle)

    assert [b["grund"] for b in befunde] == ["frage_unverarbeitet"]
    assert "Q1" in befunde[0]["detail"]


def test_p5_verarbeitete_antwort_kein_befund(bundle):
    _sperre(bundle, "a57-fragen-kanal", "abc")
    _aufgabe(
        bundle,
        "a57-fragen-kanal",
        "# Fragen an die Projektleitung\n\n"
        "Q1: Erste?\n"
        "> **Antwort (Mensch, 2026-12-13):** Ja.\n"
        "> **Verarbeitet (Worker, 2026-12-13):** umgesetzt.\n",
    )

    assert _frage_befunde(bundle) == []


def test_p5_kein_frage_abschnitt_kein_befund(bundle):
    _sperre(bundle, "a57-fragen-kanal", "abc")
    _aufgabe(bundle, "a57-fragen-kanal", "# Ziel\n\nNur Text.\n")

    assert _frage_befunde(bundle) == []
