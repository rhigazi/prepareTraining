"""Tests für den Tagesstart (A56): Log-Rotation, Session-Bereinigung,
Übersicht, Startprompts, App-URL und Detail-Links.

Alle Tests arbeiten auf ``tmp_path``-Bundles; das echte ``wissen/`` wird nie
beschrieben. Zeit, Probe und Boot-ID werden injiziert.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import log_rotation  # noqa: E402
import session  # noqa: E402
import session_abgleich  # noqa: E402
import tagesstart  # noqa: E402

JETZT = datetime(2026, 12, 13, 6, 0, 0, tzinfo=timezone.utc)
BOOT = "boot-test"
STARTZEIT = "4242.17"
PID = 4242


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    (wurzel / "sessions").mkdir(parents=True)
    (wurzel / "aufgaben").mkdir()
    (wurzel / "wellen").mkdir()
    (wurzel / "log.md").write_text(
        "# Projekt-Log\n\n- 2026-12-13T05:00:00+00:00 Start: Test\n", encoding="utf-8"
    )
    monkeypatch.setenv("BUNDLE_ROOT", str(wurzel))
    monkeypatch.setattr(session, "boot_id", lambda: BOOT)
    monkeypatch.setattr(session, "prozess_start", lambda pid: STARTZEIT)
    monkeypatch.setattr(session, "halter_pid", lambda parent_map=None: os.getpid())
    return wurzel


def _eintrag(bundle, session_id, **aenderungen):
    """Vollständiger Registry-Eintrag im Session-Format."""
    daten = {
        "id": session_id,
        "rolle": "coder",
        "name": f"Session {session_id}",
        "verzeichnis": ".",
        "pid": PID,
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "gestartet": JETZT.isoformat(),
        "heartbeat": JETZT.isoformat(),
        "unter_agenten": [],
        "sperren": [],
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    daten.update(aenderungen)
    session.schreibe_registry(daten)
    return daten


def _probe(lebendige_pids):
    """Injizierte Probe: nur die genannten PIDs existieren (Identität passt)."""

    def probe(pid):
        lebt = pid in lebendige_pids
        return session_abgleich.Probe(
            pid_existiert=lebt,
            prozess_start=STARTZEIT if lebt else "",
            boot_id=BOOT if lebt else "",
        )

    return probe


def _ids(bundle):
    return {eintrag["id"] for eintrag in tagesstart.lade_registry_eintraege(bundle)}


# --- P1/T6: App-URL ----------------------------------------------------------


def test_t6_url_update_erhaelt_andere_schluessel(tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "bot_token": "123456:TEST",
                "chat_id": "42",
                "app_url": "https://alt.example",
                "fremd": {"verschachtelt": True},
            }
        ),
        encoding="utf-8",
    )

    daten = tagesstart.setze_app_url(config, " https://neu.example/ ")

    assert daten["app_url"] == "https://neu.example"
    gespeichert = json.loads(config.read_text(encoding="utf-8"))
    assert gespeichert["bot_token"] == "123456:TEST"
    assert gespeichert["chat_id"] == "42"
    assert gespeichert["fremd"] == {"verschachtelt": True}
    assert gespeichert["app_url"] == "https://neu.example"


def test_t6_url_update_legt_fehlende_datei_an(tmp_path):
    config = tmp_path / "neu" / "config.json"

    tagesstart.setze_app_url(config, "https://app.example")

    assert json.loads(config.read_text(encoding="utf-8")) == {
        "app_url": "https://app.example"
    }


def test_t6_leere_url_wird_abgelehnt(tmp_path):
    with pytest.raises(session.EingabeFehler):
        tagesstart.setze_app_url(tmp_path / "config.json", "   ")


def test_t6_kaputtes_json_wird_abgelehnt(tmp_path):
    config = tmp_path / "config.json"
    config.write_text("{kein json", encoding="utf-8")

    with pytest.raises(session.EingabeFehler):
        tagesstart.setze_app_url(config, "https://app.example")


def test_t6_cli_url_setzt_nur_app_url(tmp_path, capsys):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"bot_token": "1:T", "chat_id": "2"}), encoding="utf-8")

    code = tagesstart.main(["--config", str(config), "--url", "https://x.example/"])

    assert code == 0
    daten = json.loads(config.read_text(encoding="utf-8"))
    assert daten == {"bot_token": "1:T", "chat_id": "2", "app_url": "https://x.example"}
    assert "https://x.example" in capsys.readouterr().out


# --- P1/T7: Detail-Links -----------------------------------------------------


def test_t7_detail_link_mit_pfad_und_unicode():
    assert (
        tagesstart.detail_link("https://app.example/", "aufgaben/a56-tagesstart.md")
        == "https://app.example/#/detail/aufgaben%2Fa56-tagesstart.md"
    )
    assert (
        tagesstart.detail_link("https://app.example", "aufgaben/a b-ü.md")
        == "https://app.example/#/detail/aufgaben%2Fa%20b-%C3%BC.md"
    )


def test_t7_relativer_pfad(bundle):
    absolut = bundle / "aufgaben" / "a56-tagesstart.md"

    assert tagesstart.relativer_pfad(bundle, absolut) == "aufgaben/a56-tagesstart.md"
    assert (
        tagesstart.relativer_pfad(bundle, "aufgaben/a56-tagesstart.md")
        == "aufgaben/a56-tagesstart.md"
    )
    assert tagesstart.relativer_pfad(bundle, "/ganz/fremd.md") == "/ganz/fremd.md"


# --- P2/T1: Log-Rotation -----------------------------------------------------


def test_t1_log_rotation_archiviert_und_leert(bundle):
    log = bundle / "sessions" / "log.md"
    log.write_text("# Session-Log\n\n- alter Eintrag\n", encoding="utf-8")

    archiv = tagesstart.rotiere_log(log, bundle / "sessions" / "logs", JETZT)

    assert archiv == bundle / "sessions" / "logs" / "2026-12-13.md"
    assert log.read_text(encoding="utf-8") == ""
    assert "- alter Eintrag" in archiv.read_text(encoding="utf-8")


def test_t1_zweiter_start_haengt_an(bundle):
    log = bundle / "sessions" / "log.md"
    log.write_text("- erster\n", encoding="utf-8")
    tagesstart.rotiere_log(log, bundle / "sessions" / "logs", JETZT)
    log.write_text("- zweiter\n", encoding="utf-8")

    archiv = tagesstart.rotiere_log(log, bundle / "sessions" / "logs", JETZT)

    inhalt = archiv.read_text(encoding="utf-8")
    assert inhalt.count("- erster") == 1
    assert inhalt.count("- zweiter") == 1


def test_t1_leeres_log_rotiert_nicht(bundle):
    log = bundle / "sessions" / "log.md"
    log.write_text("", encoding="utf-8")

    assert tagesstart.rotiere_log(log, bundle / "sessions" / "logs", JETZT) is None
    assert not (bundle / "sessions" / "logs").exists()


def test_t1_getrennte_log_stroeme(bundle):
    pfad = bundle / "sessions" / "logs" / "2026-12-13-telegram.md"

    tagesstart.log_zeile(pfad, "Nachricht gesendet", JETZT)

    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    assert len(zeilen) == 1
    assert zeilen[0].startswith("- 2026-12-13T06:00:00")
    assert zeilen[0].endswith("Nachricht gesendet")


# --- P3/T2+T3: Session-Bereinigung ------------------------------------------


def test_t2_tote_und_beendete_weg_lebende_markiert(bundle):
    _eintrag(bundle, "tot", pid=1111)
    _eintrag(bundle, "beendet", pid=2222, status="beendet")
    _eintrag(
        bundle,
        "idle",
        pid=3333,
        heartbeat=(JETZT - timedelta(hours=2)).isoformat(),
    )
    _eintrag(bundle, "aktiv", pid=4444, heartbeat=JETZT.isoformat())
    _eintrag(
        bundle,
        "arbeit",
        pid=5555,
        heartbeat=(JETZT - timedelta(hours=2)).isoformat(),
        sperren=["aufgabe:a50-sperr-durchsetzung"],
    )

    ergebnis = tagesstart.bereinige_sessions(
        bundle, jetzt=JETZT, probe=_probe({3333, 4444, 5555})
    )

    assert _ids(bundle) == {"idle", "aktiv", "arbeit"}
    assert ergebnis["entfernt"] == 2
    assert ergebnis["markiert"] == 1
    idle = session.lade_registry("idle")
    assert idle["status"] == session.STATUS_WARTET
    assert idle["wartet_seit"]
    assert session.lade_registry("aktiv")["status"] == "aktiv"
    assert session.lade_registry("arbeit")["status"] == "aktiv"


def test_t2_eigene_session_wird_nie_markiert_oder_entfernt(bundle):
    _eintrag(
        bundle,
        "eigene",
        pid=7777,
        heartbeat=(JETZT - timedelta(hours=5)).isoformat(),
    )

    tagesstart.bereinige_sessions(
        bundle, jetzt=JETZT, probe=_probe(set()), eigene_id="eigene"
    )

    assert _ids(bundle) == {"eigene"}
    assert session.lade_registry("eigene")["status"] == "aktiv"


def test_t3_andere_boot_id_gilt_als_tot(bundle):
    _eintrag(bundle, "alt", pid=6666, boot_id="boot-alt")

    tagesstart.bereinige_sessions(bundle, jetzt=JETZT, probe=_probe({6666}))

    assert "alt" not in _ids(bundle)


# --- P4/T4: Übersicht --------------------------------------------------------


def _aufgabe(bundle, name, titel, **felder):
    zeilen = ["---", "type: Task", f'title: "{titel}"']
    zeilen += [f"{schluessel}: {wert}" for schluessel, wert in felder.items()]
    zeilen += ["---", "", f"# {titel}", ""]
    pfad = bundle / "aufgaben" / name
    pfad.write_text("\n".join(zeilen), encoding="utf-8")
    return pfad


def test_t4_uebersicht_nennt_aktivitaet_arbeit_freigabe_und_postfach(bundle):
    _eintrag(
        bundle,
        "s1",
        name="A50 – Sperr-Durchsetzung",
        sperren=["aufgabe:a50-sperr-durchsetzung"],
    )
    inbox = bundle / "sessions" / "s1" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "nachricht.json").write_text("{}", encoding="utf-8")
    (bundle / "wellen" / "w3.md").write_text(
        "---\ntype: Welle\nfreigabe: true\n---\n", encoding="utf-8"
    )
    _aufgabe(
        bundle,
        "a99-test.md",
        "A99: Testaufgabe",
        task_status="offen",
        welle="wellen/w3.md",
    )

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Letzte Aktivität" in text
    assert "A50 – Sperr-Durchsetzung" in text
    assert "a50-sperr-durchsetzung" in text
    assert "A99" in text
    assert "Freigabe" in text
    assert "s1" in text and "1" in text  # ungelesene Nachricht


def test_t4_uebersicht_ohne_daten(bundle):
    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Letzte Aktivität" in text


# --- P5/T5: Startprompts -----------------------------------------------------


def test_t5_startprompt_enthaelt_pflichten():
    prompt = tagesstart.startprompt(
        "A56 – Tagesstart", "a56-tagesstart", welle="wellen/w3.md"
    )

    assert "A56 – Tagesstart" in prompt
    assert "session.py start" in prompt
    assert "claim a56-tagesstart" in prompt
    assert "freigabe" in prompt.lower()
    assert "wellen/w3.md" in prompt
    assert "postfach lesen" in prompt
    assert "Master" in prompt


def test_t5_master_prompt():
    prompt = tagesstart.startprompt("Master – Session-Koordination")

    assert "Master – Session-Koordination" in prompt
    assert "session.py start" in prompt
    assert "tagesstart.py" in prompt


def test_t5b_startprompt_nennt_suchweg():
    prompts = (
        tagesstart.startprompt(
            "A56 – Tagesstart", "a56-tagesstart", welle="wellen/w3.md"
        ),
        tagesstart.startprompt("Master – Session-Koordination"),
    )

    for prompt in prompts:
        assert "Suchweg" in prompt
        assert "graphify" in prompt
        assert "qmd_wissen.py" in prompt
        assert "rg" in prompt
        assert "Suchweg: …" in prompt


def test_t5_benoetigte_prompts_nur_freigegebene_offene_ohne_sperre(bundle):
    (bundle / "wellen" / "w3.md").write_text(
        "---\ntype: Welle\nfreigabe: true\n---\n", encoding="utf-8"
    )
    _aufgabe(
        bundle,
        "a99-frei.md",
        "A99: Freie Aufgabe",
        task_status="offen",
        freigabe="true",
        welle="wellen/w3.md",
    )
    _aufgabe(
        bundle,
        "a98-gesperrt.md",
        "A98: Gesperrte Aufgabe",
        task_status="offen",
        freigabe="true",
        welle="wellen/w3.md",
    )
    _eintrag(
        bundle,
        "s1",
        sperren=["aufgabe:a98-gesperrt"],
    )
    _aufgabe(
        bundle,
        "a97-fertig.md",
        "A97: Fertige Aufgabe",
        task_status="abgeschlossen",
        freigabe="true",
    )

    prompts = tagesstart.benoetigte_prompts(
        bundle, jetzt=JETZT, probe=_probe({PID})
    )
    namen = [eintrag["name"] for eintrag in prompts]

    assert "Master – Session-Koordination" in namen
    assert any(name.startswith("A99 –") for name in namen)
    assert not any(name.startswith("A98 –") for name in namen)
    assert not any(name.startswith("A97 –") for name in namen)


def test_t5_name_schema():
    assert (
        tagesstart.session_name("A56: Tagesstart, Session-Bereinigung und mehr")
        == "A56 – Tagesstart"
    )
    assert tagesstart.session_name("Ohne Kennung") == "Ohne Kennung"


# --- P6/T7: Wissens-Logs im Tagesstart (A58) --------------------------------

LOG_NOV_DEZ = """# Entscheidungs-Log

## 2026-11-30: November-Entscheidung

- **Entscheidung:** alter Stand

## 2026-12-13: Dezember-Entscheidung

- **Entscheidung:** neuer Stand
"""


def _grosses_log(pfad, eintraege=6, fueller=60 * 1024):
    """Wissens-Log mit datierten H2-Abschnitten über die Hartgrenze."""
    bloecke = ["# Wissens-Log", ""]
    for nummer in range(eintraege):
        bloecke += [f"## 2026-12-{13 - nummer:02d}", "", "- " + "x" * fueller, ""]
    Path(pfad).write_text("\n".join(bloecke), encoding="utf-8")


@pytest.fixture
def index_aufrufe(monkeypatch):
    """Zählt Index-Updates, ohne QMD aufzurufen."""
    aufrufe = []

    def zaehle(wurzel):
        aufrufe.append(Path(wurzel))
        return {"ok": True, "grund": ""}

    monkeypatch.setattr(tagesstart, "aktualisiere_index", zaehle)
    return aufrufe


@pytest.fixture
def split_aufrufe(monkeypatch):
    """Zählt Split-Aufrufe und reicht an ``log_rotation.splitte`` weiter."""
    original = log_rotation.splitte
    aufrufe = []

    def zaehle(pfad, **kwargs):
        aufrufe.append(Path(pfad))
        return original(pfad, **kwargs)

    monkeypatch.setattr(log_rotation, "splitte", zaehle)
    return aufrufe


@pytest.fixture
def rotations_aufrufe(monkeypatch):
    """Zählt Aufrufe von ``rotiere_log`` (Session-Log)."""
    original = tagesstart.rotiere_log
    aufrufe = []

    def zaehle(*args, **kwargs):
        aufrufe.append(Path(args[0]))
        return original(*args, **kwargs)

    monkeypatch.setattr(tagesstart, "rotiere_log", zaehle)
    return aufrufe


def test_t7_uebersicht_warnt_vor_vorwarnung_ohne_schreiben(bundle):
    log = bundle / "log.md"
    _grosses_log(log, eintraege=5, fueller=52 * 1024)
    vorher = log.read_bytes()

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Vorwarnung" in text
    assert "log.md" in text
    assert log.read_bytes() == vorher
    assert not (bundle / "log-2.md").exists()


def test_t7_uebersicht_meldet_hartgrenze(bundle):
    _grosses_log(bundle / "log.md")

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Hartgrenze" in text


def test_t7_ohne_flag_kein_archiv_schreiben(bundle, index_aufrufe):
    entscheidungen = bundle / "entscheidungen"
    entscheidungen.mkdir()
    log = entscheidungen / "log.md"
    log.write_text(LOG_NOV_DEZ, encoding="utf-8")
    bericht = {}

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False, bericht=bericht
    )

    assert "Trockenlauf" in text
    assert not (entscheidungen / "archiv").exists()
    assert log.read_text(encoding="utf-8") == LOG_NOV_DEZ
    assert index_aufrufe == []
    assert bericht["fehler"] == 0


def test_t7_rotieren_bis_archiviert_und_berichtet(bundle, tmp_path, index_aufrufe, capsys):
    entscheidungen = bundle / "entscheidungen"
    entscheidungen.mkdir()
    log = entscheidungen / "log.md"
    log.write_text(LOG_NOV_DEZ, encoding="utf-8")

    code = tagesstart.main(
        [
            "--bundle",
            str(bundle),
            "--config",
            str(tmp_path / "config.json"),
            "--keine-rotation",
            "--keine-bereinigung",
            "--rotieren-bis",
            "2026-11-30",
        ]
    )

    assert code == 0
    archiv = entscheidungen / "archiv" / "log-2026-11.md"
    assert archiv.is_file()
    assert "November-Entscheidung" in archiv.read_text(encoding="utf-8")
    aktiv = log.read_text(encoding="utf-8")
    assert "November-Entscheidung" not in aktiv
    assert "Dezember-Entscheidung" in aktiv
    ausgabe = capsys.readouterr().out
    assert "entscheidungen/archiv/log-2026-11.md" in ausgabe
    assert "Bytes" in ausgabe and "Einträge" in ausgabe
    assert len(index_aufrufe) == 1


def test_t7_ungueltiger_stichtag_exit_2_ohne_schreiben(
    bundle, tmp_path, rotations_aufrufe, split_aufrufe
):
    (bundle / "sessions" / "log.md").write_text("- alt\n", encoding="utf-8")

    code = tagesstart.main(
        [
            "--bundle",
            str(bundle),
            "--config",
            str(tmp_path / "config.json"),
            "--rotieren-bis",
            "2026-13-40",
        ]
    )

    assert code == 2
    assert rotations_aufrufe == []
    assert split_aufrufe == []
    assert not (bundle / "sessions" / "logs").exists()


def test_t7_split_laeuft_ohne_flag(bundle, index_aufrufe):
    _grosses_log(bundle / "log.md")
    bericht = {}

    tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False, bericht=bericht
    )

    teile = sorted(bundle.glob("log*.md"))
    assert len(teile) == 2
    assert all(teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES for teil in teile)
    assert len(index_aufrufe) == 1
    assert bericht["fehler"] == 0


def test_t7_fehlerhaftes_schreiben_exitcode_1(
    bundle, tmp_path, monkeypatch, index_aufrufe
):
    def kaputt(pfad, jetzt=None, **kwargs):
        return {
            "datei": str(pfad),
            "basis": str(pfad),
            "teile": [],
            "entfernt": [],
            "eintraege_vorher": 0,
            "eintraege_nachher": 0,
            "zaehlprobe_ok": None,
            "geschrieben": False,
            "fehler": [f"{pfad}: Schreiben fehlgeschlagen (Test)"],
        }

    monkeypatch.setattr(log_rotation, "splitte", kaputt)
    bericht = {}

    tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False, bericht=bericht
    )
    assert bericht["fehler"] >= 1
    assert index_aufrufe == []  # Fehler schreibt nichts → kein Index-Update
    protokoll = bundle / "sessions" / "logs" / "2026-12-13-tagesstart.md"
    assert "Schreiben fehlgeschlagen" in protokoll.read_text(encoding="utf-8")

    code = tagesstart.main(
        [
            "--bundle",
            str(bundle),
            "--config",
            str(tmp_path / "config.json"),
            "--keine-rotation",
            "--keine-bereinigung",
        ]
    )
    assert code == 1


def test_t7b_session_log_genau_einmal_rotiert(bundle, rotations_aufrufe, index_aufrufe):
    log = bundle / "sessions" / "log.md"
    log.write_text("# Session-Log\n\n- alter Eintrag\n", encoding="utf-8")

    tagesstart.fuehre_aus(bundle, jetzt=JETZT, bereinigung=False)

    assert len(rotations_aufrufe) == 1
    archiv = bundle / "sessions" / "logs" / "2026-12-13.md"
    assert "- alter Eintrag" in archiv.read_text(encoding="utf-8")
    assert log.read_text(encoding="utf-8") == tagesstart.SESSION_LOG_KOPF
    assert "alter Eintrag" not in log.read_text(encoding="utf-8")
    assert index_aufrufe == []


def test_t7b_keine_rotation_wirkt_nur_aufs_session_log(
    bundle, rotations_aufrufe, split_aufrufe, index_aufrufe
):
    log = bundle / "sessions" / "log.md"
    log.write_text("# Session-Log\n\n- alt\n", encoding="utf-8")
    _grosses_log(bundle / "log.md")

    tagesstart.fuehre_aus(bundle, jetzt=JETZT, rotation=False, bereinigung=False)

    assert rotations_aufrufe == []
    assert not (bundle / "sessions" / "logs" / "2026-12-13.md").exists()
    assert log.read_text(encoding="utf-8").endswith("- alt\n")
    assert split_aufrufe
    assert (bundle / "log-2.md").is_file()


# --- P8: QMD-Indexpflege (A58) ----------------------------------------------


def test_t8_index_update_nur_nach_schreiben(bundle, index_aufrufe):
    tagesstart.fuehre_aus(bundle, jetzt=JETZT, rotation=False, bereinigung=False)
    assert index_aufrufe == []

    _grosses_log(bundle / "log.md")
    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False
    )

    assert len(index_aufrufe) == 1
    assert "QMD-Index: aktualisiert" in text


def test_t8_hinweis_wenn_index_nicht_aktualisiert(bundle, monkeypatch):
    monkeypatch.setattr(
        tagesstart,
        "aktualisiere_index",
        lambda wurzel: {"ok": False, "grund": "QMD ist nicht installiert"},
    )
    _grosses_log(bundle / "log.md")

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False
    )

    assert "Index nicht aktualisiert – Master muss nachholen" in text


def test_t8_aktualisiere_index_meldet_fehlende_cli(tmp_path, monkeypatch):
    wurzel = tmp_path / "projekt" / "wissen"
    wurzel.mkdir(parents=True)
    (wurzel / "index.md").write_text("# Index\n", encoding="utf-8")
    monkeypatch.setenv("QMD_BIN", str(tmp_path / "fehlt"))

    ergebnis = tagesstart.aktualisiere_index(wurzel)

    assert ergebnis["ok"] is False
    assert ergebnis["grund"]


def test_t8_kein_index_schaltet_update_ab(bundle, index_aufrufe):
    _grosses_log(bundle / "log.md")

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False, index=False
    )

    assert index_aufrufe == []
    assert "QMD-Index: aktualisiert" not in text


# --- Review-Nachbesserung P6/P8 (A58) ---------------------------------------


def test_12a_zweiter_lauf_ohne_update(bundle, index_aufrufe):
    """Befund 1: ein bereits gesplittetes Log löst keinen Index-Update aus."""
    _grosses_log(bundle / "log.md")
    tagesstart.fuehre_aus(bundle, jetzt=JETZT, rotation=False, bereinigung=False)
    assert len(index_aufrufe) == 1

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False
    )

    assert len(index_aufrufe) == 1  # kein Update ohne Schreiben
    assert "QMD-Index: aktualisiert" not in text


def test_split_bericht_unterscheidet_noop(bundle, monkeypatch, index_aufrufe):
    """#5: geplante, aber unveränderte Teile heißen „Split unverändert“."""

    def unveraendert(pfad, jetzt=None, **kwargs):
        return {
            "datei": str(pfad),
            "basis": str(pfad),
            "teile": [{"datei": str(pfad), "teil": 1}, {"datei": str(pfad), "teil": 2}],
            "entfernt": [],
            "eintraege_vorher": 6,
            "eintraege_nachher": 6,
            "zaehlprobe_ok": True,
            "geschrieben": False,
            "fehler": [],
        }

    monkeypatch.setattr(log_rotation, "splitte", unveraendert)

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False
    )

    assert "Split unverändert (2 Teile, 6 Einträge)" in text
    assert "Split in 2 Teile" not in text
    assert index_aufrufe == []


def _kaputtes_archiv(pfad, archiv_verzeichnis, stichtag, jetzt=None, **kwargs):
    """Archivbericht mit Schreibfehler – es wird nichts geschrieben."""
    return {
        "datei": str(pfad),
        "basis": str(pfad),
        "archiv": str(archiv_verzeichnis),
        "stichtag": stichtag,
        "trockenlauf": False,
        "aktiv": [],
        "archive": [],
        "entfernt": [],
        "migriert": 0,
        "duplikate": 0,
        "eintraege_vorher": {"aktiv": 0, "archiv": 0, "gesamt": 0},
        "eintraege_nachher": {"aktiv": 0, "archiv": 0, "gesamt": 0},
        "zaehlprobe_ok": None,
        "geschrieben": False,
        "fehler": [f"{archiv_verzeichnis}/log-2026-11.md: Schreiben fehlgeschlagen"],
    }


def test_12b_split_schreibt_archiv_scheitert(bundle, monkeypatch, index_aufrufe):
    _grosses_log(bundle / "log.md")
    tagesstart.fuehre_aus(bundle, jetzt=JETZT, rotation=False, bereinigung=False)
    vorher = {teil.name: teil.read_bytes() for teil in sorted(bundle.glob("log*.md"))}
    assert "log-2.md" in vorher  # Split hat geschrieben

    monkeypatch.setattr(log_rotation, "archiviere", _kaputtes_archiv)
    bericht = {}
    text = tagesstart.fuehre_aus(
        bundle,
        jetzt=JETZT,
        rotation=False,
        bereinigung=False,
        stichtag="2026-12-31",
        bericht=bericht,
    )

    assert bericht["fehler"] >= 1
    assert "abgebrochen" in text
    assert {teil.name: teil.read_bytes() for teil in sorted(bundle.glob("log*.md"))} == vorher
    assert not (bundle / "archiv").exists()


def test_12c_index_timeout_erzeugt_hinweis(bundle, monkeypatch):
    _grosses_log(bundle / "log.md")
    echt = subprocess.run

    def timeout(befehl, **kwargs):
        if befehl[:1] == ["git"]:
            return echt(befehl, **kwargs)
        raise subprocess.TimeoutExpired(befehl[0], tagesstart.INDEX_TIMEOUT)

    monkeypatch.setattr(tagesstart.subprocess, "run", timeout)

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False
    )

    assert "Index nicht aktualisiert – Master muss nachholen" in text
    assert "timed out" in text


def test_12d_cli_qmd_fehler_exit_0_mit_hinweis(
    bundle, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(
        tagesstart,
        "aktualisiere_index",
        lambda wurzel: {"ok": False, "grund": "Testfehler"},
    )
    _grosses_log(bundle / "log.md")

    code = tagesstart.main(
        [
            "--bundle",
            str(bundle),
            "--config",
            str(tmp_path / "config.json"),
            "--keine-rotation",
            "--keine-bereinigung",
        ]
    )

    assert code == 0
    ausgabe = capsys.readouterr().out
    assert "Index nicht aktualisiert – Master muss nachholen" in ausgabe


def test_12e_trockenlauf_zeigt_geplante_zieldateien(bundle, index_aufrufe):
    entscheidungen = bundle / "entscheidungen"
    entscheidungen.mkdir()
    (entscheidungen / "log.md").write_text(LOG_NOV_DEZ, encoding="utf-8")
    bericht = {}

    text = tagesstart.fuehre_aus(
        bundle, jetzt=JETZT, rotation=False, bereinigung=False, bericht=bericht
    )

    assert "Trockenlauf bis 2026-11-30" in text
    assert "würden migriert" in text
    assert "entscheidungen/archiv/log-2026-11.md" in text
    assert "(geplant)" in text
    assert not (entscheidungen / "archiv").exists()
    assert index_aufrufe == []


def test_12g_keine_rotation_ueber_cli(bundle, tmp_path):
    log = bundle / "sessions" / "log.md"
    alt = "# Session-Log\n\n- 2026-12-13T05:00:00+00:00 Start: alt\n"
    log.write_text(alt, encoding="utf-8")

    code = tagesstart.main(
        [
            "--bundle",
            str(bundle),
            "--config",
            str(tmp_path / "config.json"),
            "--keine-rotation",
            "--keine-bereinigung",
        ]
    )

    assert code == 0
    assert log.read_text(encoding="utf-8") == alt
    assert not (bundle / "sessions" / "logs").exists()


def test_stichtag_fehler_vor_jedem_schreiben(bundle, rotations_aufrufe, split_aufrufe):
    (bundle / "sessions" / "log.md").write_text("- alt\n", encoding="utf-8")

    with pytest.raises(tagesstart.TagesstartFehler):
        tagesstart.fuehre_aus(bundle, jetzt=JETZT, stichtag="31.11.2026")

    assert rotations_aufrufe == []
    assert split_aufrufe == []
    assert not (bundle / "sessions" / "logs").exists()


def test_letzte_session_aktivitaet_ignoriert_kopf(bundle, index_aufrufe):
    log = bundle / "sessions" / "log.md"
    log.write_text(
        "# Session-Log\n\n- 2026-12-13T05:00:00+00:00 Start: alt\n", encoding="utf-8"
    )

    tagesstart.fuehre_aus(bundle, jetzt=JETZT, bereinigung=False)
    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)
    assert "Letzte Session-Aktivität: –" in text

    tagesstart.log_zeile(log, "Ende: neuer Eintrag", JETZT)
    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)
    assert "Ende: neuer Eintrag" in text


def test_uebersicht_nimmt_session_log_auf(bundle):
    log = bundle / "sessions" / "log.md"
    log.write_text(
        "# Session-Log\n\n- 2026-12-13T05:00:00+00:00 Start: " + "x" * 260000 + "\n",
        encoding="utf-8",
    )

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    zeile = next(z for z in text.splitlines() if "sessions/log.md" in z)
    assert "Vorwarnung" in zeile


def test_einstieg_help_ohne_nameerror():
    """Regression: der Einstieg ``sys.exit(main())`` braucht ``import sys``.

    Ein reiner Import-Test deckt das nicht ab, weil der Fehler erst unter
    ``__main__`` auftritt; deshalb wird das Skript als Subprocess gestartet.
    """
    skript = Path(__file__).resolve().parents[1] / "tagesstart.py"
    lauf = subprocess.run(
        [sys.executable, str(skript), "--help"],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert lauf.returncode == 0, lauf.stderr
    assert "usage:" in lauf.stdout


# --- A60/P3: Tagesplan im Tagesstart ---------------------------------------

_PLAN_KOPF = (
    "| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit "
    "| Gate | Status | Notiz |\n|---|---|---|---|---|---|---|---|---|"
)


def _tagesplan(bundle, *zeilen, stand="2026-12-13", tag="2026-12-13", typ="Tagesplan"):
    text = "\n".join(
        [
            "---",
            f"type: {typ}",
            'title: "Tagesplan"',
            f"stand: {stand}",
            "---",
            "",
            f"## {tag}",
            "",
            _PLAN_KOPF,
            *zeilen,
            "",
        ]
    )
    (bundle / "sessions" / "tagesplan.md").write_text(text, encoding="utf-8")
    return bundle / "sessions" / "tagesplan.md"


def _planzeile(nr, schritt, rolle="PM", abhaengig="—", parallel="—", status="offen"):
    return (
        f"| {nr} | {schritt} | — | {rolle} | {abhaengig} | {parallel} "
        f"| — | {status} | — |"
    )


def _gueltiger_plan(bundle):
    return _tagesplan(
        bundle,
        _planzeile(1, "Laufender Schritt", rolle="coder", parallel="2", status="läuft"),
        _planzeile(2, "Nächster Schritt", parallel="1", status="offen"),
        _planzeile(3, "Blockierter Schritt", abhaengig="extern: Lauf ausstehend", status="blockiert"),
    )


def test_t12_uebersicht_zeigt_tagesplan_kopf(bundle):
    _gueltiger_plan(bundle)

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Tagesplan: sessions/tagesplan.md" in text
    assert "Stand 2026-12-13" in text
    assert "3 Schritte" in text
    assert "Nächster: Nr 2" in text
    assert "Parallel: Nr 1" in text
    # Block steht nach der letzten Session-Aktivität und vor den Sessions.
    assert text.index("Letzte Session-Aktivität") < text.index("Tagesplan:")
    assert text.index("Tagesplan:") < text.index("Laufende Arbeiten")


def test_t12_uebersicht_meldet_blockierte_schritte(bundle):
    _tagesplan(
        bundle,
        _planzeile(1, "Nächster Schritt", status="offen"),
        _planzeile(2, "Blockiert", abhaengig="extern: A50-Merge in main", status="blockiert"),
    )

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Blockiert:" in text
    assert "Nr 2" in text
    assert "extern: A50-Merge in main" in text


def test_t12_uebersicht_warnt_bei_fehlendem_plan(bundle):
    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Tagesplan: fehlt (wissen/sessions/tagesplan.md)" in text
    assert "Warnung" in text
    assert "Letzte Session-Aktivität" in text
    assert "Laufende Arbeiten" in text


def test_t12_uebersicht_warnt_bei_veraltetem_stand(bundle):
    _tagesplan(
        bundle,
        _planzeile(1, "Offener Schritt", status="offen"),
        stand="2026-12-12",
    )

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Warnung: Stand 2026-12-12 ist älter als heute" in text


def test_t12_uebersicht_bei_kaputtem_plan_crasht_nicht(bundle):
    _tagesplan(
        bundle,
        _planzeile(1, "A", abhaengig="2"),
        _planzeile(2, "B", abhaengig="1"),
    )

    text = tagesstart.erzeuge_uebersicht(bundle, jetzt=JETZT)

    assert "Tagesplan:" in text
    assert "Befund" in text
    assert "tagesplan.py pruefen" in text


def test_t12_master_prompt_enthaelt_tagesplan(bundle):
    _gueltiger_plan(bundle)

    prompts = tagesstart.benoetigte_prompts(bundle, jetzt=JETZT, probe=_probe(set()))
    master = next(eintrag for eintrag in prompts if eintrag["aufgabe"] is None)

    assert "Tagesplan" in master["prompt"]
    assert "sessions/tagesplan.md" in master["prompt"]
    assert "Stand: 2026-12-13" in master["prompt"]
    assert "Nächster Schritt: Nr 2" in master["prompt"]


def test_t12_prompt_ohne_plan_bleibt_lauffaehig(bundle):
    prompts = tagesstart.benoetigte_prompts(bundle, jetzt=JETZT, probe=_probe(set()))
    master = next(eintrag for eintrag in prompts if eintrag["aufgabe"] is None)

    assert "Tagesplan" not in master["prompt"]
    assert "session.py start" in master["prompt"]


def test_t13_tagesstart_spiegel_identisch():
    repo = Path(__file__).resolve().parents[3]
    quelle = repo / "definitions" / "tools" / "tagesstart.py"
    spiegel = repo / "tools" / "tagesstart.py"
    if not quelle.is_file() or not spiegel.is_file():
        pytest.skip("Spiegel-Paar nur im Definitions-Repo vorhanden")

    assert quelle.read_bytes() == spiegel.read_bytes()
