"""TDD-Tests für die Sperr-Durchsetzung der API (A50-F1/F2).

``sessions_api.sperre_fuer_pfad`` liest die A47-Sperrdatei tolerant,
``sessions_api.pruefe_schreibsperre`` wirft :class:`sessions_api.SperreFehler`
nur bei fremdem Halter. Der Server übersetzt das in HTTP 409 und nimmt den
Kopf ``X-Session-Id`` (leer = Mensch). Alle Läufe arbeiten gegen das
``bundle``-Fixture unter ``tmp_path`` – nie gegen ``wissen/``.
"""

import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import neu_welle
import okf_bundle
import server
import sessions_api

JETZT = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)

AUFGABE = "aufgaben/a1.md"
WELLE = "wellen/w1.md"
HALTER = "s1"
FREMD = "s2"
GEPFLEGT = "definitions/app/server.py"
KOPF = "X-Session-Id"


@pytest.fixture()
def client(bundle):
    return server.create_app(bundle).test_client()


@pytest.fixture()
def jetzt(monkeypatch):
    """Feste Uhr für die Lease-Prüfung (nur lesend in ``sessions_api``)."""
    monkeypatch.setattr(sessions_api, "_jetzt", lambda: JETZT)


def _zeit(sekunden_zurueck: int = 0) -> str:
    return (JETZT - timedelta(seconds=sekunden_zurueck)).isoformat()


def _schreibe_sperre(bundle, stamm: str, halter: str = HALTER, **felder) -> Path:
    """A47-Sperrdatei ``aufgaben/.sperren/<stamm>.lock`` im Test-Bundle."""
    verzeichnis = bundle / "aufgaben" / ".sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"{stamm}.lock"
    inhalt = {"aufgabe": stamm, "halter": halter, "dateien": [GEPFLEGT]}
    inhalt.update(felder)
    pfad.write_text(json.dumps(inhalt) + "\n", encoding="utf-8")
    return pfad


def _hash(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def _aufgaben_dateien(bundle) -> list[str]:
    return sorted(pfad.name for pfad in (bundle / "aufgaben").glob("*.md"))


def _welle_daten(titel: str = "Welle 7: Gesperrt") -> dict:
    return {"titel": titel, "ziel": "Ziel der Welle.", "status": "Offen", "owner": "ai"}


def _aufgabe_daten(**abweichungen) -> dict:
    daten = {
        "titel": "A1.001: Unter-Aufgabe",
        "ziel": "Ziel der Unter-Aufgabe.",
        "akzeptanz": ["Erstes Kriterium."],
        "prioritaet": "hoch",
    }
    daten.update(abweichungen)
    return daten


# --- F1: Lese-/Prüf-Helfer -------------------------------------------------


def test_f1_1_sperre_vorhanden(bundle):
    """Testfall 1: Lock gefunden, Felder kommen unverändert an."""
    _schreibe_sperre(bundle, "a1")

    sperre = sessions_api.sperre_fuer_pfad(AUFGABE)

    assert sperre is not None
    assert sperre["aufgabe"] == "a1"
    assert sperre["halter"] == HALTER
    assert GEPFLEGT in sperre["dateien"]


def test_f1_2_keine_sperre(bundle):
    """Testfall 2: Ohne Lock-Datei gibt es ``None``."""
    assert sessions_api.sperre_fuer_pfad(AUFGABE) is None


def test_f1_3_kaputte_sperrdatei(bundle):
    """Testfall 3: Ungültiges JSON ist kein Fehler, sondern ``None``."""
    verzeichnis = bundle / "aufgaben" / ".sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    (verzeichnis / "a1.lock").write_text("{kaputt", encoding="utf-8")

    assert sessions_api.sperre_fuer_pfad(AUFGABE) is None


def test_f1_4_pfad_varianten_ergeben_dieselbe_sperre(bundle):
    """Testfall 4: Relativ, ``./``-relativ und absolut liefern dasselbe."""
    _schreibe_sperre(bundle, "a1")

    varianten = (
        AUFGABE,
        f"./{AUFGABE}",
        str(bundle / AUFGABE),
    )
    ergebnisse = [sessions_api.sperre_fuer_pfad(pfad) for pfad in varianten]

    assert all(ergebnis == ergebnisse[0] for ergebnis in ergebnisse)
    assert ergebnisse[0]["halter"] == HALTER


def test_f1_5_fremder_halter_wirft_sperre_fehler(bundle):
    """Testfall 5: Fremde Session wird mit Halter und Datei abgewiesen."""
    _schreibe_sperre(bundle, "a1")

    with pytest.raises(sessions_api.SperreFehler) as fehler:
        sessions_api.pruefe_schreibsperre(AUFGABE, FREMD)

    meldung = str(fehler.value)
    assert HALTER in meldung
    assert GEPFLEGT in meldung


def test_f1_6_eigener_halter_darf_schreiben(bundle):
    """Testfall 6: Der Halter selbst wird nicht blockiert."""
    _schreibe_sperre(bundle, "a1")

    sessions_api.pruefe_schreibsperre(AUFGABE, HALTER)


@pytest.mark.parametrize("session_id", [None, "", "   "])
def test_f1_7_ohne_session_id_ist_mensch(bundle, session_id):
    """Testfall 7: Ohne Session-ID (Mensch) wird nie geprüft."""
    _schreibe_sperre(bundle, "a1")

    sessions_api.pruefe_schreibsperre(AUFGABE, session_id)


def test_f1_8_pfad_ausbruch_wirft_bundle_pfad_fehler(bundle):
    """Testfall 8: Pfad-Ausbruch wird nicht als Sperre gelesen."""
    _schreibe_sperre(bundle, "fremd")

    with pytest.raises(okf_bundle.BundlePfadFehler):
        sessions_api.sperre_fuer_pfad("../fremd.md")

    with pytest.raises(okf_bundle.BundlePfadFehler):
        sessions_api.pruefe_schreibsperre("../fremd.md", FREMD)


def test_f1_9_wellen_pfad_nutzt_dateistamm(bundle):
    """Testfall 9: Wellen-Dateien nutzen dieselbe Funktion (Stamm ``w3``)."""
    _schreibe_sperre(bundle, "w3")

    sperre = sessions_api.sperre_fuer_pfad("wellen/w3.md")

    assert sperre is not None
    assert sperre["halter"] == HALTER


def test_f1_10_abgelaufene_lease_blockiert_nicht(bundle, jetzt):
    """Lease abgelaufen: der Guard blockiert nicht (er prüft keine Lebendigkeit)."""
    _schreibe_sperre(
        bundle, "a1", erneuert=_zeit(3600), ttl_sekunden=900
    )

    sessions_api.pruefe_schreibsperre(AUFGABE, FREMD)


def test_f1_11_gueltige_lease_blockiert(bundle, jetzt):
    """Frische Lease blockiert auch dann, wenn nur noch Minuten übrig sind."""
    _schreibe_sperre(bundle, "a1", erneuert=_zeit(60), ttl_sekunden=900)

    with pytest.raises(sessions_api.SperreFehler):
        sessions_api.pruefe_schreibsperre(AUFGABE, FREMD)


def test_f1_12_sperre_ohne_lease_angaben_gilt(bundle, jetzt):
    """Ohne ``erneuert``/``ttl_sekunden`` gilt die Sperre (fail-closed)."""
    _schreibe_sperre(bundle, "a1")

    with pytest.raises(sessions_api.SperreFehler):
        sessions_api.pruefe_schreibsperre(AUFGABE, FREMD)


# --- F2: Durchsetzung in den Endpunkten ------------------------------------


def test_f2_1_fremder_halter_409_und_datei_unveraendert(client, bundle, jetzt):
    """T1: ``/api/meta`` mit fremdem Kopf antwortet 409, JSON, Datei bleibt."""
    _schreibe_sperre(bundle, "a1")
    vorher = _hash(bundle / AUFGABE)

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    meldung = antwort.get_json()["error"]
    assert HALTER in meldung
    assert GEPFLEGT in meldung
    assert _hash(bundle / AUFGABE) == vorher


def test_f2_2_halterin_selbst_200(client, bundle, jetzt):
    """T2: Der Halter schreibt normal."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: HALTER}
    )

    assert antwort.status_code == 200
    assert antwort.get_json()["frontmatter"]["owner"] == "mensch"


def test_f2_3_ohne_kopf_200(client, bundle, jetzt):
    """T3: Ohne Kopf (Mensch) wird nie blockiert."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post("/api/meta", json={"path": AUFGABE, "owner": "mensch"})

    assert antwort.status_code == 200


@pytest.mark.parametrize("kopf", ["", "   "])
def test_f2_4_leerer_kopf_ist_mensch(client, bundle, jetzt, kopf):
    """Leerer/weißer Kopf zählt als Mensch."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: kopf}
    )

    assert antwort.status_code == 200


def test_f2_5_aufgabe_ohne_sperre_200(client, bundle, jetzt):
    """T4: Ohne Lock-Datei schreibt auch eine fremde Session."""
    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 200


def test_f2_6_nachtrag_fremd_409(client, bundle, jetzt):
    """``/api/nachtrag``: fremder Halter, Body bleibt Byte-gleich."""
    _schreibe_sperre(bundle, "a1")
    vorher = _hash(bundle / AUFGABE)

    antwort = client.post(
        "/api/nachtrag", json={"path": AUFGABE, "text": "Hallo."}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    assert HALTER in antwort.get_json()["error"]
    assert _hash(bundle / AUFGABE) == vorher


def test_f2_7_task_mit_gesperrtem_parent_409(client, bundle, jetzt):
    """``/api/task``: gesperrter ``parent`` verhindert die Unter-Aufgabe."""
    _schreibe_sperre(bundle, "a1")
    vorher = _aufgaben_dateien(bundle)

    antwort = client.post(
        "/api/task", json=_aufgabe_daten(parent=AUFGABE), headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    assert _aufgaben_dateien(bundle) == vorher


def test_f2_8_task_ohne_parent_200(client, bundle, jetzt):
    """``/api/task`` ohne ``parent`` legt die Datei auch fremd an."""
    _schreibe_sperre(bundle, "a1")
    vorher = _aufgaben_dateien(bundle)

    antwort = client.post("/api/task", json=_aufgabe_daten(), headers={KOPF: FREMD})

    assert antwort.status_code == 200
    assert len(_aufgaben_dateien(bundle)) == len(vorher) + 1


def test_f2_9_welle_belegter_name_mit_lock_legt_zweite_welle_an(client, bundle, jetzt):
    """N1: Geprüft wird der tatsächliche Kandidat, nicht der belegte Name."""
    daten = _welle_daten()
    stamm = neu_welle.kuerzel(daten["titel"])
    (bundle / "wellen" / f"{stamm}.md").write_text("---\ntype: Welle\n---\n", encoding="utf-8")
    _schreibe_sperre(bundle, stamm)

    antwort = client.post("/api/welle", json=daten, headers={KOPF: FREMD})

    assert antwort.status_code == 200
    assert (bundle / "wellen" / f"{stamm}-2.md").is_file()


def test_f2_10_welle_frei_200(client, bundle, jetzt):
    """``/api/welle``: ohne Sperre entsteht die neue Welle."""
    daten = _welle_daten()
    stamm = neu_welle.kuerzel(daten["titel"])

    antwort = client.post("/api/welle", json=daten, headers={KOPF: FREMD})

    assert antwort.status_code == 200
    assert (bundle / "wellen" / f"{stamm}.md").is_file()


def test_f2_11_api_file_gesperrt_liefert_sperre(client, bundle):
    """``/api/file``: top-level ``sperre`` mit Halter und Dateien."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.get("/api/file", query_string={"path": AUFGABE})

    assert antwort.status_code == 200
    sperre = antwort.get_json()["sperre"]
    assert sperre["halter"] == HALTER
    assert GEPFLEGT in sperre["dateien"]


def test_f2_12_api_file_ungesperrt_liefert_null(client, bundle):
    """``/api/file``: ohne Sperre ist das Feld ``null``."""
    antwort = client.get("/api/file", query_string={"path": AUFGABE})

    assert antwort.status_code == 200
    assert antwort.get_json()["sperre"] is None


def test_f2_13_freigabe_403_vor_409(client, bundle, jetzt):
    """T13: ``freigabe`` bleibt Menschen-Recht (403) vor dem Sperr-Guard."""
    _schreibe_sperre(bundle, "a1")
    vorher = _hash(bundle / AUFGABE)

    antwort = client.post(
        "/api/meta",
        json={"path": AUFGABE, "freigabe": True},
        headers={KOPF: FREMD},
    )

    assert antwort.status_code == 403
    assert _hash(bundle / AUFGABE) == vorher


def test_f2_14_fehlerformat_json_und_deutsch(client, bundle, jetzt):
    """409-Antwort ist JSON mit deutschem ``error``, kein Traceback."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    assert antwort.is_json
    meldung = antwort.get_json()["error"]
    assert "gesperrt" in meldung
    assert "Traceback" not in meldung


@pytest.mark.parametrize(
    "endpunkt",
    ["/api/meta", "/api/nachtrag", "/api/task"],
)
def test_f2_15_alle_schreib_endpunkte_blocken_fremd(client, bundle, jetzt, endpunkt):
    """T5: Die blockierbaren Schreib-Endpunkte antworten fremd mit 409.

    ``/api/welle`` fehlt bewusst: dort wird nur ein *bestehender* Kandidat
    geprüft (M4), und der freie Kandidat existiert per Definition noch nicht.
    Eine neue Welle wird deshalb nie blockiert; dieses 200-Verhalten prüft
    ``test_f2_9`` separat (Lock auf dem belegten Namen, neue ``-2``-Welle).
    """
    _schreibe_sperre(bundle, "a1")

    if endpunkt == "/api/meta":
        nutzlast = {"path": AUFGABE, "owner": "mensch"}
    elif endpunkt == "/api/nachtrag":
        nutzlast = {"path": AUFGABE, "text": "Hallo."}
    else:
        nutzlast = _aufgabe_daten(parent=AUFGABE)

    antwort = client.post(endpunkt, json=nutzlast, headers={KOPF: FREMD})

    assert antwort.status_code == 409
    assert antwort.is_json
    assert HALTER in antwort.get_json()["error"]


def test_f2_16_api_file_liest_sperre_nur(client, bundle):
    """Lesen verändert die Sperrdatei nicht (kein mtime, kein Inhalt)."""
    lock = _schreibe_sperre(bundle, "a1")
    vorher = (_hash(lock), lock.stat().st_mtime_ns)

    client.get("/api/file", query_string={"path": AUFGABE})
    client.get("/api/file", query_string={"path": AUFGABE})

    assert (_hash(lock), lock.stat().st_mtime_ns) == vorher


# --- Nachbesserung: Randfälle und Maskierung -------------------------------


def test_n1_absoluter_pfad_mit_nul_ist_400(client, bundle, jetzt):
    """H1: NUL im absoluten Pfad ist ein Eingabefehler (400), kein 500er."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post(
        "/api/meta",
        json={"path": f"{bundle / AUFGABE}\x00", "owner": "mensch"},
        headers={KOPF: FREMD},
    )

    assert antwort.status_code == 400
    assert antwort.is_json


def test_n2_absoluter_pfad_ausserhalb_ist_400(client, bundle, jetzt):
    """H1: Absoluter Pfad außerhalb der Wurzel wird als Ausbruch abgewiesen."""
    _schreibe_sperre(bundle, "a1")

    antwort = client.post(
        "/api/meta",
        json={"path": "/etc/passwd.md", "owner": "mensch"},
        headers={KOPF: FREMD},
    )

    assert antwort.status_code == 400
    assert antwort.is_json


def test_n3_unbrauchbare_dateiliste_bleibt_409(client, bundle, jetzt):
    """M1: ``dateien: [1, 2]`` erzeugt keine 500er, sondern 409 mit Text."""
    _schreibe_sperre(bundle, "a1", dateien=[1, 2])

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    assert "1, 2" in antwort.get_json()["error"]


def test_n4_dateiliste_als_text_wird_nicht_zerlegt(client, bundle, jetzt):
    """M1: Ein String in ``dateien`` wird nicht zeichenweise aufgelistet."""
    _schreibe_sperre(bundle, "a1", dateien="a.md")

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    meldung = antwort.get_json()["error"]
    assert "gehaltene Dateien: keine" in meldung


@pytest.mark.parametrize(
    "kaputt",
    [{"erneuert": "keine Zeit"}, {"ttl_sekunden": "abc"}, {"ttl_sekunden": 0}],
)
def test_n5_unbrauchbare_lease_blockiert_fail_closed(client, bundle, jetzt, kaputt):
    """M2: Unlesbare Lease-Angaben gelten als Sperre, nicht als Ablauf."""
    felder = {"erneuert": _zeit(3600)} | kaputt
    _schreibe_sperre(bundle, "a1", **felder)

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409


def test_n6_abgelaufene_lease_ist_keine_sperre(client, bundle, jetzt):
    """M3: Abgelaufene Lease: ``/api/file`` zeigt ``null``, Schreiben geht."""
    _schreibe_sperre(bundle, "a1", erneuert=_zeit(3600), ttl_sekunden=900)

    lesen = client.get("/api/file", query_string={"path": AUFGABE})
    schreiben = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert lesen.get_json()["sperre"] is None
    assert schreiben.status_code == 200


def test_n7_gueltige_lease_ist_sperre(client, bundle, jetzt):
    """M3: Gültige Lease: ``/api/file`` zeigt sie und Schreiben wird blockiert."""
    _schreibe_sperre(bundle, "a1", erneuert=_zeit(60), ttl_sekunden=900)

    lesen = client.get("/api/file", query_string={"path": AUFGABE})
    schreiben = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert lesen.get_json()["sperre"]["halter"] == HALTER
    assert schreiben.status_code == 409


def test_n8_fehlende_datei_bleibt_404(client, bundle, jetzt):
    """M4: Ein Lock auf einer fehlenden Datei maskiert kein 404."""
    _schreibe_sperre(bundle, "fehlt")

    antwort = client.post(
        "/api/meta",
        json={"path": "aufgaben/fehlt.md", "owner": "mensch"},
        headers={KOPF: FREMD},
    )

    assert antwort.status_code == 404


def test_n9_nicht_md_bleibt_400(client, bundle, jetzt):
    """M4: Ein Lock auf einer Nicht-``.md``-Datei maskiert kein 400."""
    _schreibe_sperre(bundle, "w1")

    antwort = client.post(
        "/api/meta",
        json={"path": "wellen/w1.txt", "owner": "mensch"},
        headers={KOPF: FREMD},
    )

    assert antwort.status_code == 400


def test_n10_task_parent_ausserhalb_aufgaben_bleibt_400(client, bundle, jetzt):
    """M4: ``parent`` unter ``wellen/`` wird fachlich (400) statt als Sperre behandelt."""
    _schreibe_sperre(bundle, "w1")

    antwort = client.post(
        "/api/task", json=_aufgabe_daten(parent="wellen/w1.md"), headers={KOPF: FREMD}
    )

    assert antwort.status_code == 400


def test_n11_sperrdatei_ohne_halter_meldet_klar(client, bundle, jetzt):
    """N6: Ohne ``halter`` nennt die Meldung die Sperrdatei ohne Halter."""
    _schreibe_sperre(bundle, "a1", halter="")

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    meldung = antwort.get_json()["error"]
    assert "ohne Halter" in meldung
    assert GEPFLEGT in meldung


def test_n11b_nicht_textueller_halter_gilt_als_leer(client, bundle, jetzt):
    """Ein Halter, der kein Text ist, zählt als „ohne Halter“ (kein 500er)."""
    _schreibe_sperre(bundle, "a1", halter=5)

    antwort = client.post(
        "/api/meta", json={"path": AUFGABE, "owner": "mensch"}, headers={KOPF: FREMD}
    )

    assert antwort.status_code == 409
    meldung = antwort.get_json()["error"]
    assert "ohne Halter" in meldung
    assert "Session 5" not in meldung


def test_n12_api_file_welle_mit_lock(client, bundle):
    """N8: ``/api/file`` zeigt die Sperre auch für Wellen-Dateien."""
    _schreibe_sperre(bundle, "w1")

    antwort = client.get("/api/file", query_string={"path": WELLE})

    assert antwort.status_code == 200
    assert antwort.get_json()["sperre"]["halter"] == HALTER


def test_n13_sperre_felder_trennen_listen(bundle):
    """``unter_agenten`` und ``dateien`` bleiben getrennte Listen."""
    _schreibe_sperre(bundle, "a1", unter_agenten=["ses_u"], dateien=["a.md", "b.md"])

    sperre = sessions_api.sperre_fuer_pfad(AUFGABE)

    assert sperre["unter_agenten"] == ["ses_u"]
    assert sperre["dateien"] == ["a.md", "b.md"]
