"""TDD-Tests für den Sessions-Reiter (A49, Paket 1+2): API und Menschen-Kanal.

``GET /api/sessions`` liest die Registry aus A45 und leitet den Status über die
Lebendigkeitsprüfung aus A46 ab. ``POST /api/session/loeschen-markieren`` ist der
Menschen-Kanal für ``markiert_loeschen``; der KI-Weg bleibt 403. Alle Läufe
arbeiten gegen das ``bundle``-Fixture (``tmp_path``) mit injizierter Probe und
injizierter Zeit – nie gegen ``wissen/``.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import meta
import server
import sessions_api

JETZT = datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone.utc)

FELDER = {
    "id",
    "rolle",
    "name",
    "verzeichnis",
    "heartbeat",
    "heartbeat_alter",
    "status",
    "unter_agenten",
    "gehaltene_sperren",
    "markiert_loeschen",
    # A54/P2/P8
    "aufgabe",
    "taetigkeit",
    "arbeitsstatus",
    "letzte_antwort",
    "unter_agenten_anzahl",
    "ungelesene_nachrichten",
    "auffaellig",
    "auffaellig_grund",
}


@pytest.fixture()
def client(bundle):
    return server.create_app(bundle).test_client()


def _zeit(sekunden_zurueck: int = 0) -> str:
    return (JETZT - timedelta(seconds=sekunden_zurueck)).isoformat()


def _probe(lebendig: bool):
    """Umgebungsprobe wie A46: lebendig nur mit PID, Startzeit und Boot-ID."""
    return lambda pid: SimpleNamespace(
        pid_existiert=lebendig,
        prozess_start="123" if lebendig else "",
        boot_id="boot" if lebendig else "",
    )


def _setze_umgebung(monkeypatch, lebendig: bool) -> None:
    monkeypatch.setattr(sessions_api, "_jetzt", lambda: JETZT)
    monkeypatch.setattr(sessions_api, "_umgebungsprobe", _probe(lebendig))


def _session_eintrag(session_id: str = "ses_a", **felder) -> dict:
    eintrag = {
        "id": session_id,
        "rolle": "coder",
        "verzeichnis": "/content/pmTool",
        "pid": 4242,
        "prozess_start": "123",
        "boot_id": "boot",
        "gestartet": _zeit(600),
        "heartbeat": _zeit(120),
        "unter_agenten": [],
        "sperren": [],
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    eintrag.update(felder)
    return eintrag


def _schreibe_session(bundle, eintrag: dict) -> Path:
    verzeichnis = bundle / "sessions"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"s{eintrag['id']}.json"
    pfad.write_text(
        json.dumps(eintrag, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return pfad


def _schreibe_sperre(bundle, aufgabe: str, halter: str) -> Path:
    verzeichnis = bundle / "aufgaben" / ".sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"{aufgabe}.lock"
    pfad.write_text(
        json.dumps({"aufgabe": aufgabe, "halter": halter}) + "\n", encoding="utf-8"
    )
    return pfad


# --- T1: Lese-API ---------------------------------------------------------


def test_t1_liste_zwei_eintraege_sortiert_und_mit_feldern(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    unter = [{"id": "ses_u", "rolle": "coder", "seit": _zeit(30)}]
    _schreibe_session(
        bundle,
        _session_eintrag(
            "ses_b",
            rolle="tester",
            heartbeat=_zeit(60),
            unter_agenten=unter,
            name="B – Tester",
        ),
    )
    _schreibe_session(bundle, _session_eintrag("ses_a", heartbeat=_zeit(120)))
    _schreibe_sperre(bundle, "a49", "ses_a")

    antwort = client.get("/api/sessions")

    assert antwort.status_code == 200
    assert antwort.mimetype == "application/json"
    daten = antwort.get_json()
    assert [eintrag["id"] for eintrag in daten] == ["ses_a", "ses_b"]
    a, b = daten
    assert FELDER <= set(a)
    assert a["rolle"] == "coder"
    assert a["name"] == ""
    assert a["verzeichnis"] == "/content/pmTool"
    assert a["heartbeat"] == _zeit(120)
    assert a["heartbeat_alter"] == "2 min 0 s"
    assert a["status"] == "aktiv"
    assert a["gehaltene_sperren"] == ["a49"]
    assert a["markiert_loeschen"] is False
    assert b["heartbeat_alter"] == "1 min 0 s"
    assert b["name"] == "B – Tester"
    assert b["unter_agenten"] == unter
    assert b["gehaltene_sperren"] == []


def test_t1_leere_registry_ist_leere_liste(client, bundle):
    antwort = client.get("/api/sessions")

    assert antwort.status_code == 200
    assert antwort.get_json() == []

    (bundle / "sessions").mkdir()
    assert client.get("/api/sessions").get_json() == []


def test_t1_tote_session_ist_verwaist_beendete_bleibt_beendet(
    client, bundle, monkeypatch
):
    _setze_umgebung(monkeypatch, lebendig=False)
    _schreibe_session(bundle, _session_eintrag("ses_tot"))
    _schreibe_session(bundle, _session_eintrag("ses_ende", status="beendet"))

    daten = {eintrag["id"]: eintrag for eintrag in client.get("/api/sessions").get_json()}

    assert daten["ses_tot"]["status"] == "verwaist"
    assert daten["ses_ende"]["status"] == "beendet"


def test_t5_name_mit_fallback_auf_leeren_string(client, bundle, monkeypatch):
    """A55: benannte Einträge liefern den Namen, Altdaten ohne Feld ``""``."""
    _setze_umgebung(monkeypatch, lebendig=False)
    _schreibe_session(bundle, _session_eintrag("ses_nam", name="A55 – Session-Namen"))
    _schreibe_session(bundle, _session_eintrag("ses_alt"))

    daten = {eintrag["id"]: eintrag for eintrag in client.get("/api/sessions").get_json()}

    assert daten["ses_nam"]["name"] == "A55 – Session-Namen"
    assert daten["ses_alt"]["name"] == ""
    # id bleibt unverändert enthalten.
    assert set(daten) == {"ses_nam", "ses_alt"}


def test_h2_id_stammt_aus_dem_dateinamen(client, bundle, monkeypatch):
    """H2: Der Dateistamm ist die Identität – nicht das Feld im Eintrag."""
    _setze_umgebung(monkeypatch, lebendig=False)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_b"))
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["id"] = "ses_fremd"
    pfad.write_text(json.dumps(daten), encoding="utf-8")

    liste = client.get("/api/sessions").get_json()
    assert [eintrag["id"] for eintrag in liste] == ["ses_b"]

    fremd = client.post("/api/session/loeschen-markieren", json={"id": "ses_fremd"})
    assert fremd.status_code == 404

    eigen = client.post("/api/session/loeschen-markieren", json={"id": "ses_b"})
    assert eigen.status_code == 200
    assert eigen.get_json()["id"] == "ses_b"
    assert json.loads(pfad.read_text(encoding="utf-8"))["id"] == "ses_b"


# --- T2: Kaputte Registry-Datei ------------------------------------------


@pytest.mark.parametrize("inhalt", ["{kaputt", '["keine", "session"]', ""])
def test_t2_kaputte_datei_ist_eintrag_mit_hinweis(client, bundle, monkeypatch, inhalt):
    _setze_umgebung(monkeypatch, lebendig=True)
    _schreibe_session(bundle, _session_eintrag("ses_a"))
    verzeichnis = bundle / "sessions"
    (verzeichnis / "skaputt.json").write_text(inhalt, encoding="utf-8")

    antwort = client.get("/api/sessions")

    assert antwort.status_code == 200
    daten = antwort.get_json()
    assert [eintrag["id"] for eintrag in daten] == ["kaputt", "ses_a"]
    kaputt = daten[0]
    assert kaputt["hinweis"]
    assert kaputt["name"] == ""
    assert kaputt["markiert_loeschen"] is False
    assert kaputt["status"] == "unbekannt"
    assert kaputt["gehaltene_sperren"] == []


def test_t2_nicht_utf8_datei_ist_eintrag_mit_hinweis(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    (bundle / "sessions").mkdir()
    (bundle / "sessions" / "sbin.json").write_bytes(b"\xff\xfe\x00")

    antwort = client.get("/api/sessions")

    assert antwort.status_code == 200
    daten = antwort.get_json()
    assert len(daten) == 1
    assert daten[0]["hinweis"]


# --- T3: Tote Session markieren ------------------------------------------


def test_t3_tote_session_markieren_schreibt_datei_und_log(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=False)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_a", name="A – Test"))

    antwort = client.post("/api/session/loeschen-markieren", json={"id": "ses_a"})

    assert antwort.status_code == 200
    daten = antwort.get_json()
    assert daten["id"] == "ses_a"
    assert daten["name"] == "A – Test"
    assert daten["lebt"] is False
    assert daten["markiert_loeschen"] is True

    gespeichert = json.loads(pfad.read_text(encoding="utf-8"))
    assert gespeichert["markiert_loeschen"] is True
    assert gespeichert["markiert_loeschen_zeit"]
    assert gespeichert["markiert_loeschen_herkunft"] == "mensch"
    # Nur die Markierung kommt hinzu; der Rest bleibt unverändert.
    assert gespeichert["rolle"] == "coder"
    assert gespeichert["name"] == "A – Test"
    assert gespeichert["sperren"] == []

    log = (bundle / "sessions" / "log.md").read_text(encoding="utf-8")
    assert "Lösch-Markierung" in log
    assert "ses_a" in log


def test_t3_markieren_ist_idempotent_ohne_doppelte_logzeile(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=False)
    _schreibe_session(bundle, _session_eintrag("ses_a"))

    erst = client.post("/api/session/loeschen-markieren", json={"id": "ses_a"})
    zweit = client.post("/api/session/loeschen-markieren", json={"id": "ses_a"})

    assert erst.status_code == 200
    assert zweit.status_code == 200
    log = (bundle / "sessions" / "log.md").read_text(encoding="utf-8")
    assert log.count("Lösch-Markierung:") == 1


def test_t3_unbekannte_session_ist_404(client, bundle):
    antwort = client.post("/api/session/loeschen-markieren", json={"id": "ses_fehlt"})

    assert antwort.status_code == 404
    assert antwort.get_json()["error"]
    assert not (bundle / "sessions" / "sses_fehlt.json").exists()


@pytest.mark.parametrize("session_id", ["", "   ", "../fremd", "a/b", "..", 42, None])
def test_t3_ungueltige_id_ist_400(client, bundle, session_id):
    antwort = client.post("/api/session/loeschen-markieren", json={"id": session_id})

    assert antwort.status_code == 400
    assert antwort.get_json()["error"]


@pytest.mark.parametrize("feld", ["entfernen", "bestaetigen"])
@pytest.mark.parametrize("wert", ["true", 1, None, []])
def test_t3_flags_nur_echte_bools(client, bundle, monkeypatch, feld, wert):
    _setze_umgebung(monkeypatch, lebendig=False)
    _schreibe_session(bundle, _session_eintrag("ses_a"))

    antwort = client.post(
        "/api/session/loeschen-markieren", json={"id": "ses_a", feld: wert}
    )

    assert antwort.status_code == 400
    assert antwort.get_json()["error"]


def test_t3_kaputte_registry_datei_ist_400(client, bundle):
    (bundle / "sessions").mkdir()
    (bundle / "sessions" / "skaputt.json").write_text("{kaputt", encoding="utf-8")

    antwort = client.post("/api/session/loeschen-markieren", json={"id": "kaputt"})

    assert antwort.status_code == 400
    assert antwort.get_json()["error"]


# --- T4/T5: Lebende Session mit Bestätigung ------------------------------


def test_t4_lebende_session_ohne_bestaetigung_bleibt_unveraendert(
    client, bundle, monkeypatch
):
    _setze_umgebung(monkeypatch, lebendig=True)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_a"))
    vorher = pfad.read_bytes()

    antwort = client.post("/api/session/loeschen-markieren", json={"id": "ses_a"})

    assert antwort.status_code == 200
    daten = antwort.get_json()
    assert daten["lebt"] is True
    assert daten["markiert_loeschen"] is False
    assert pfad.read_bytes() == vorher
    assert not (bundle / "sessions" / "log.md").exists()


def test_t5_lebende_session_mit_bestaetigung_wird_markiert(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_a"))

    antwort = client.post(
        "/api/session/loeschen-markieren", json={"id": "ses_a", "bestaetigen": True}
    )

    assert antwort.status_code == 200
    daten = antwort.get_json()
    assert daten["lebt"] is True
    assert daten["markiert_loeschen"] is True
    assert json.loads(pfad.read_text(encoding="utf-8"))["markiert_loeschen"] is True


# --- T6: Markierung entfernen -------------------------------------------


def test_t6_entfernen_loescht_markierung_und_metadaten(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=False)
    pfad = _schreibe_session(
        bundle,
        _session_eintrag(
            "ses_a",
            markiert_loeschen=True,
            markiert_loeschen_zeit=_zeit(60),
            markiert_loeschen_herkunft="mensch",
        ),
    )

    antwort = client.post(
        "/api/session/loeschen-markieren", json={"id": "ses_a", "entfernen": True}
    )

    assert antwort.status_code == 200
    assert antwort.get_json()["markiert_loeschen"] is False
    gespeichert = json.loads(pfad.read_text(encoding="utf-8"))
    assert gespeichert["markiert_loeschen"] is False
    assert "markiert_loeschen_zeit" not in gespeichert
    assert "markiert_loeschen_herkunft" not in gespeichert
    log = (bundle / "sessions" / "log.md").read_text(encoding="utf-8")
    assert "Markierung entfernt" in log


def test_t6_entfernen_bei_lebender_session_braucht_keine_bestaetigung(
    client, bundle, monkeypatch
):
    _setze_umgebung(monkeypatch, lebendig=True)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_a", markiert_loeschen=True))

    antwort = client.post(
        "/api/session/loeschen-markieren", json={"id": "ses_a", "entfernen": True}
    )

    assert antwort.status_code == 200
    assert json.loads(pfad.read_text(encoding="utf-8"))["markiert_loeschen"] is False


def test_ak3_abgleich_entfernt_markierte_lebende_session(bundle, monkeypatch):
    """Eine bestätigte Markierung überstimmt die Lebendigkeitsprüfung (A46/A49)."""
    import session_abgleich

    monkeypatch.setenv("BUNDLE_ROOT", str(bundle))
    _schreibe_session(bundle, _session_eintrag("ses_a", markiert_loeschen=True))
    sperrverzeichnis = bundle / "sessions" / "sperren"
    sperrverzeichnis.mkdir(parents=True, exist_ok=True)
    sperre = sperrverzeichnis / "aufgabe:A49.lock"
    sperre.write_text(
        json.dumps({"halter": "ses_a", "art": "aufgabe:A49"}), encoding="utf-8"
    )
    monkeypatch.setattr(session_abgleich, "_umgebungsprobe", _probe(True))

    assert session_abgleich.aufraeumen(jetzt=JETZT) == 0

    assert not (bundle / "sessions" / "sses_a.json").exists()
    assert not sperre.exists()
    log = (bundle / "sessions" / "log.md").read_text(encoding="utf-8")
    assert "markierte Session" in log


# --- T7: KI-Weg ist 403 --------------------------------------------------


@pytest.mark.parametrize(
    "pfad",
    [
        "sessions/sses_a.json",
        "sessions%2Fsses_a.json",
        # W1: mehrfach kodiert – die Schranke muss vollständig dekodieren.
        "sessions%252Fsses_a.json",
        "sessions%25252Fsses_a.json",
    ],
)
def test_t7_meta_endpunkt_kann_registry_nicht_aendern(
    client, bundle, monkeypatch, pfad
):
    _setze_umgebung(monkeypatch, lebendig=False)
    registry = _schreibe_session(bundle, _session_eintrag("ses_a"))
    vorher = registry.read_bytes()

    antwort = client.post(
        "/api/meta",
        json={"path": pfad, "owner": "ai"},
    )

    assert antwort.status_code == 403
    assert antwort.get_json()["error"]
    assert registry.read_bytes() == vorher

    mit_feld = client.post(
        "/api/meta",
        json={"path": pfad, "markiert_loeschen": True},
    )
    assert mit_feld.status_code == 403
    assert registry.read_bytes() == vorher


def test_t7_symlink_in_die_registry_ist_403(client, bundle):
    """Auch ein Alias außerhalb von ``sessions/`` wird am aufgelösten Pfad erkannt."""
    ziel = _schreibe_session(bundle, _session_eintrag("ses_a"))
    alias = bundle / "aufgaben" / "alias.md"
    alias.symlink_to(ziel)
    vorher = ziel.read_bytes()

    antwort = client.post("/api/meta", json={"path": "aufgaben/alias.md", "owner": "ai"})

    assert antwort.status_code == 403
    assert ziel.read_bytes() == vorher


def test_t7_ki_herkunft_wird_verweigert(bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=False)
    pfad = _schreibe_session(bundle, _session_eintrag("ses_a"))
    vorher = pfad.read_bytes()

    with pytest.raises(meta.RechteFehler):
        sessions_api.markiere("ses_a", herkunft=sessions_api.KI)

    assert pfad.read_bytes() == vorher


def test_t7_kein_zweiter_ki_endpunkt(client):
    regeln = {
        regel.rule
        for regel in client.application.url_map.iter_rules()
        if "session" in regel.rule
    }

    assert regeln == {"/api/sessions", "/api/session/loeschen-markieren"}


# --- A54/P8: Arbeitsstand und Auffälligkeit -------------------------------


def _nachricht(bundle, session_id, zeit, text="Hallo"):
    inbox = bundle / "sessions" / session_id / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    name = f"{zeit.strftime('%Y%m%dT%H%M%S%fZ')}-master.json"
    daten = {
        "id": name.removesuffix(".json"),
        "art": "auftrag",
        "bezug": "",
        "faellig": "",
        "prioritaet": "",
        "von": "master",
        "an": session_id,
        "zeit": zeit.isoformat(),
        "text": text,
        "betreff": "",
    }
    (inbox / name).write_text(json.dumps(daten), encoding="utf-8")


def test_a54_p8_arbeitsstand_felder(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    _schreibe_session(
        bundle,
        _session_eintrag(
            arbeitsstatus="blockiert",
            aufgabe="a54-master-worker-protokoll",
            taetigkeit="Warte auf Merge",
            letzte_antwort=_zeit(60),
            unter_agenten=[{"id": "ses_u1"}, {"id": "ses_u2"}],
        ),
    )
    _nachricht(bundle, "ses_a", JETZT - timedelta(minutes=1))

    antwort = client.get("/api/sessions").get_json()

    eintrag = antwort[0]
    assert eintrag["arbeitsstatus"] == "blockiert"
    assert eintrag["aufgabe"] == "a54-master-worker-protokoll"
    assert eintrag["taetigkeit"] == "Warte auf Merge"
    assert eintrag["letzte_antwort"] == _zeit(60)
    assert eintrag["unter_agenten_anzahl"] == 2
    assert eintrag["ungelesene_nachrichten"] == 1
    assert eintrag["auffaellig"] is False


def test_a54_p8_auffaellig_bei_altem_heartbeat(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    _schreibe_session(bundle, _session_eintrag(heartbeat=_zeit(1200)))

    eintrag = client.get("/api/sessions").get_json()[0]

    assert eintrag["auffaellig"] is True
    assert "Heartbeat" in eintrag["auffaellig_grund"]


def test_a54_p8_auffaellig_bei_alter_nachricht(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    _schreibe_session(bundle, _session_eintrag())
    _nachricht(bundle, "ses_a", JETZT - timedelta(minutes=20))

    eintrag = client.get("/api/sessions").get_json()[0]

    assert eintrag["auffaellig"] is True
    assert "Nachricht" in eintrag["auffaellig_grund"]


def test_a54_p8_altdaten_ohne_felder_haben_defaults(client, bundle, monkeypatch):
    _setze_umgebung(monkeypatch, lebendig=True)
    _schreibe_session(bundle, _session_eintrag())

    eintrag = client.get("/api/sessions").get_json()[0]

    assert eintrag["arbeitsstatus"] == "arbeitet"
    assert eintrag["aufgabe"] == ""
    assert eintrag["taetigkeit"] == ""
    assert eintrag["letzte_antwort"] == ""
    assert eintrag["unter_agenten_anzahl"] == 0
    assert eintrag["ungelesene_nachrichten"] == 0
    assert eintrag["auffaellig"] is False
