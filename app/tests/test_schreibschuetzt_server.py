"""A36: ``schreibgeschuetzt``-Signal der Lese-API (Schreib-UI-Grenze).

Die API markiert reservierte KI-Dateien (``index.md``, ``log.md``,
``features.md``) als ``schreibgeschuetzt: true``. Die UI blendet darauf ihre
Schreibaktionen aus; der Server-403 bleibt als zweite Barriere unverändert.
Die reservierte Namensliste lebt ausschließlich in :mod:`okf_bundle`.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import okf_bundle
import server

RESERVIERTE = ("index.md", "log.md", "features.md", "aufgaben/index.md")
NORMALE = ("aufgaben/a1.md", "wellen/w1.md")


@pytest.fixture()
def client(bundle):
    return server.create_app(bundle).test_client()


def _schreibe(bundle, pfad: str, text: str) -> Path:
    ziel = bundle / pfad
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8")
    return ziel


def _detail(client, pfad: str) -> dict:
    antwort = client.get("/api/file", query_string={"path": pfad})
    assert antwort.status_code == 200, antwort.get_data(as_text=True)
    return antwort.get_json()


# --- T1/T2: Details markieren reservierte Dateien -------------------------


@pytest.mark.parametrize("pfad", RESERVIERTE)
def test_t1_reservierte_details_sind_schreibgeschuetzt(client, pfad):
    daten = _detail(client, pfad)

    assert daten["schreibgeschuetzt"] is True
    # Das Signal ergänzt die bestehende Antwort, es ersetzt nichts.
    assert set(daten) >= {"frontmatter", "markdown", "nachtraege", "ui_status", "hinweis", "owner_default"}


@pytest.mark.parametrize("pfad", NORMALE)
def test_t2_normale_details_sind_nicht_schreibgeschuetzt(client, pfad):
    daten = _detail(client, pfad)

    # Immer vorhanden (fail-loud für die UI), aber ausdrücklich ``False``.
    assert daten["schreibgeschuetzt"] is False


def test_t3_signal_bleibt_bei_reservierter_datei_lesbar(client):
    daten = _detail(client, "log.md")

    assert daten["frontmatter"]["type"] == "Log"
    assert daten["markdown"].lstrip().startswith("# Projekt-Log")


# --- T4: Auch ein Symlink auf eine reservierte Datei ist geschützt --------


def test_t4_symlink_auf_reservierte_datei_ist_schreibgeschuetzt(client, bundle):
    os.symlink(bundle / "log.md", bundle / "aufgaben/getarnt.md")

    daten = _detail(client, "aufgaben/getarnt.md")

    assert daten["schreibgeschuetzt"] is True


# --- T5: Listen führen keine reservierten Dateien -------------------------

# Begründung: ``okf_bundle.scan`` filtert reservierte Dateien namensbasiert aus;
# reservierte Namen fehlen deshalb in allen Listen. Seit A62 P1 tragen Listen
# das ``schreibgeschuetzt``-Feld nach derselben Regel wie ``details``; normale
# Einträge sind ausdrücklich ``False`` (fail-loud für die UI).
@pytest.mark.parametrize("endpunkt", ["/api/overview", "/api/aufgaben", "/api/wellen"])
def test_t5_listen_ohne_reservierte_und_mit_schreibschutzfeld(client, endpunkt):
    daten = client.get(endpunkt).get_json()

    pfade = {eintrag["path"] for eintrag in daten}
    assert pfade.isdisjoint(RESERVIERTE)
    for eintrag in daten:
        assert "schreibgeschuetzt" in eintrag
        assert eintrag["schreibgeschuetzt"] is False


# --- T6: Server-403 bleibt die zweite Barriere ----------------------------


@pytest.mark.parametrize("pfad", RESERVIERTE)
def test_t6_schreibzugriffe_bleiben_403(client, pfad):
    nachtrag = client.post("/api/nachtrag", json={"path": pfad, "text": "Test."})
    meta = client.post("/api/meta", json={"path": pfad, "owner": "mensch"})
    freigabe = client.post("/api/freigabe", json={"path": pfad, "wert": True})

    assert nachtrag.status_code == 403
    assert meta.status_code == 403
    assert freigabe.status_code == 403


def test_t7_signal_kommt_aus_okf_bundle_nicht_aus_overview(client, monkeypatch):
    # Keine zweite Namensliste: das Signal folgt der zentralen Prüffunktion.
    aufrufe = []
    echt = okf_bundle.ist_reserviert

    def zaehlend(pfad):
        aufrufe.append(str(pfad))
        return echt(pfad)

    monkeypatch.setattr(okf_bundle, "ist_reserviert", zaehlend)

    assert _detail(client, "log.md")["schreibgeschuetzt"] is True
    assert aufrufe, "overview.details fragt okf_bundle.ist_reserviert nicht"


# --- A58-Nachlauf: Archivdateien sind sichtbar, aber schreibgeschützt -----

ARCHIV_DATEIEN = ("archiv/log-2026-11.md", "entscheidungen/archiv/log-2026-11.md")
ARCHIV_TEXT = "---\ntype: Log\ntitle: Archiv\n---\n\n# Archiv\n\n## 2026-11-02: Eintrag\n"


@pytest.mark.parametrize("pfad", ARCHIV_DATEIEN)
def test_t8_archivdetails_sind_schreibgeschuetzt(client, bundle, pfad):
    _schreibe(bundle, pfad, ARCHIV_TEXT)

    daten = _detail(client, pfad)

    assert daten["schreibgeschuetzt"] is True
    # Sichtbar heißt lesbar: Inhalt und Einträge kommen unverändert an.
    assert daten["markdown"].lstrip().startswith("# Archiv")


@pytest.mark.parametrize("pfad", ARCHIV_DATEIEN)
def test_t8_archiv_schreibzugriffe_bleiben_403(client, bundle, pfad):
    _schreibe(bundle, pfad, ARCHIV_TEXT)
    vorher = (bundle / pfad).read_bytes()

    nachtrag = client.post("/api/nachtrag", json={"path": pfad, "text": "Test."})
    meta = client.post("/api/meta", json={"path": pfad, "owner": "mensch"})
    freigabe = client.post("/api/freigabe", json={"path": pfad, "wert": True})

    assert nachtrag.status_code == 403
    assert meta.status_code == 403
    assert freigabe.status_code == 403
    assert (bundle / pfad).read_bytes() == vorher


# --- A62 P1: Listen tragen das Schreibschutz-Signal ------------------------

ARCHIV_AUFGABE = "aufgaben/archiv/a1.md"
ARCHIV_AUFGABE_TEXT = (
    '---\ntype: Task\ntitle: "A1: Archiv"\ntask_status: offen\n---\n\n# Ziel\n'
)
PFLICHTFELDER_LISTE = {"path", "typ", "titel", "status", "owner", "zuletzt_geaendert"}


def _liste(client, endpunkt: str) -> dict[str, dict]:
    antwort = client.get(endpunkt)
    assert antwort.status_code == 200, antwort.get_data(as_text=True)
    return {eintrag["path"]: eintrag for eintrag in antwort.get_json()}


def test_p1_t1_archivaufgabe_ist_in_der_liste_schreibgeschuetzt(client, bundle):
    _schreibe(bundle, ARCHIV_AUFGABE, ARCHIV_AUFGABE_TEXT)

    overview = _liste(client, "/api/overview")
    assert overview[ARCHIV_AUFGABE]["schreibgeschuetzt"] is True
    assert overview["aufgaben/a1.md"]["schreibgeschuetzt"] is False
    assert overview["wellen/w1.md"]["schreibgeschuetzt"] is False

    aufgaben = _liste(client, "/api/aufgaben")
    assert aufgaben[ARCHIV_AUFGABE]["schreibgeschuetzt"] is True
    assert aufgaben["aufgaben/a1.md"]["schreibgeschuetzt"] is False


def test_p1_t2_symlink_auf_reserviertes_ziel_ist_in_der_liste_schreibgeschuetzt(
    client, bundle
):
    os.symlink(bundle / "log.md", bundle / "aufgaben/getarnt.md")

    overview = _liste(client, "/api/overview")
    assert overview["aufgaben/getarnt.md"]["schreibgeschuetzt"] is True

    aufgaben = _liste(client, "/api/aufgaben")
    assert aufgaben["aufgaben/getarnt.md"]["schreibgeschuetzt"] is True


def test_p1_t3_unlesbare_eintraege_tragen_schreibschutz_signal(client, bundle):
    kaputt = "aufgaben/kaputt.md"
    archiv_kaputt = "aufgaben/archiv/kaputt.md"
    (bundle / kaputt).write_bytes(b"\xff\xfe\x00kaputt")
    (bundle / archiv_kaputt).parent.mkdir(parents=True, exist_ok=True)
    (bundle / archiv_kaputt).write_bytes(b"\xff\xfe\x00kaputt")

    aufgaben = _liste(client, "/api/aufgaben")

    assert aufgaben[kaputt]["hinweis"] == "nicht lesbar"
    assert aufgaben[kaputt]["schreibgeschuetzt"] is False
    assert aufgaben[archiv_kaputt]["hinweis"] == "nicht lesbar"
    assert aufgaben[archiv_kaputt]["schreibgeschuetzt"] is True


@pytest.mark.parametrize("endpunkt", ["/api/overview", "/api/aufgaben", "/api/wellen"])
def test_p1_t4_listenvertrag_bleibt_erhalten(client, endpunkt):
    daten = _liste(client, endpunkt)

    assert daten
    assert set(daten).isdisjoint(RESERVIERTE)
    for eintrag in daten.values():
        assert PFLICHTFELDER_LISTE <= set(eintrag)
        assert isinstance(eintrag["schreibgeschuetzt"], bool)


def test_p1_t4_pfadfehler_gilt_fail_closed(monkeypatch):
    import overview

    def fehler(pfad):
        raise okf_bundle.BundlePfadFehler("Pfadfehler")

    monkeypatch.setattr(okf_bundle, "resolve_path", fehler)

    assert overview._ist_schreibgeschuetzt("aufgaben/a1.md") is True
