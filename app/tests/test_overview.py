"""Prüfungen der Detailfelder ``fortsetzung`` und ``archiv`` (A58).

Die App listet aktive Logteile und Archivmonate über ``GET /api/file``; hier
wird die Server-Seite geprüft (Sortierung, Pfadschutz, leere Listen). Die
Darstellung selbst deckt ``test_projekt.py`` ab. Gearbeitet wird ausschließlich
auf der ``bundle``-Kopie unter ``tmp_path``.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import overview
import server

ENTSCHEIDUNGEN_PFAD = "entscheidungen/log.md"
AUFGABE = "aufgaben/a1.md"
ARCHIV = "archiv"
LOG_TEXT = "# Entscheidungslog\n\n## 2026-11-14: Eintrag\n"


@pytest.fixture()
def client(bundle):
    return server.create_app(bundle).test_client()


def _schreibe(bundle, pfad: str, text: str = LOG_TEXT) -> Path:
    ziel = bundle / pfad
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8")
    return ziel


def _fortsetzung(pfad: str = ENTSCHEIDUNGEN_PFAD) -> list[str]:
    return overview.details(pfad)["fortsetzung"]


def _archiv(pfad: str = ENTSCHEIDUNGEN_PFAD) -> list[dict]:
    return overview.details(pfad)["archiv"]


# --- Leere Familien --------------------------------------------------------


def test_details_liefert_beide_felder(bundle, client):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)

    daten = client.get(f"/api/file?path={ENTSCHEIDUNGEN_PFAD}").get_json()

    assert daten["fortsetzung"] == []
    assert daten["archiv"] == []


def test_datei_ohne_log_namen_hat_keine_familie(bundle):
    _schreibe(bundle, "entscheidungen/log-2.md")
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11.md")

    daten = overview.details(AUFGABE)

    assert daten["fortsetzung"] == []
    assert daten["archiv"] == []


def test_familie_bleibt_im_eigenen_ordner(bundle):
    # Der Projekt-Log daneben ist keine Fortsetzung des Entscheidungslogs.
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "log-2.md")

    assert _fortsetzung() == []
    assert overview.details("log.md")["fortsetzung"] == ["log-2.md"]


# --- Aktive Teile ----------------------------------------------------------


def test_fortsetzung_aufsteigend_ohne_angefragte_datei(bundle):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/log-10.md")
    _schreibe(bundle, "entscheidungen/log-2.md")
    _schreibe(bundle, "entscheidungen/log-3.md")
    _schreibe(bundle, "entscheidungen/notizen.md")

    assert _fortsetzung() == [
        "entscheidungen/log-2.md",
        "entscheidungen/log-3.md",
        "entscheidungen/log-10.md",
    ]


def test_fortsetzung_von_fortsetzung_enthaelt_teil_eins(bundle):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/log-2.md")
    _schreibe(bundle, "entscheidungen/log-3.md")

    assert _fortsetzung("entscheidungen/log-2.md") == [
        "entscheidungen/log.md",
        "entscheidungen/log-3.md",
    ]


def test_fortsetzung_dedupliziert_fuehrende_nullen(bundle):
    # `log-02.md` und `log-2.md` sind derselbe Teil; die kanonische Form gewinnt.
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/log-02.md")
    _schreibe(bundle, "entscheidungen/log-2.md")

    assert _fortsetzung() == ["entscheidungen/log-2.md"]


# --- Archivteile -----------------------------------------------------------


def test_archiv_monat_und_teil_aufsteigend(bundle):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/archiv/log-2026-12.md")
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11-2.md")
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11.md")

    assert _archiv() == [
        {
            "monat": "2026-11",
            "teil": 1,
            "pfad": "entscheidungen/archiv/log-2026-11.md",
        },
        {
            "monat": "2026-11",
            "teil": 2,
            "pfad": "entscheidungen/archiv/log-2026-11-2.md",
        },
        {
            "monat": "2026-12",
            "teil": 1,
            "pfad": "entscheidungen/archiv/log-2026-12.md",
        },
    ]


def test_archiv_ignoriert_fremde_namen(bundle):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11-notizen.md")
    _schreibe(bundle, "entscheidungen/archiv/notizen.md")

    assert _archiv() == []


def test_archiv_ignoriert_datumssuffix_als_teil(bundle):
    # `log-2026-11-01.md` ist kein Teil 1 von 2026-11 (Teilmuster ohne `01`).
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11-01.md")

    assert _archiv() == []


def test_archivordner_wird_schreibweisenunabhaengig_gefunden(bundle):
    # Der Schreibschutz (okf_bundle.ist_archiv) vergleicht `casefold`; die
    # Leseseite muss mitziehen, sonst wäre `Archiv/` gesperrt, aber unsichtbar.
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/Archiv/log-2026-11.md")

    assert _archiv() == [
        {
            "monat": "2026-11",
            "teil": 1,
            "pfad": "entscheidungen/Archiv/log-2026-11.md",
        }
    ]
    assert overview.details(ENTSCHEIDUNGEN_PFAD)["archiv"][0]["pfad"] == (
        "entscheidungen/Archiv/log-2026-11.md"
    )


# --- Pfadschutz ------------------------------------------------------------


def test_fortsetzung_ueberspringt_pfadausbruch(bundle, tmp_path):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    aussen = tmp_path / "aussen.md"
    aussen.write_text(LOG_TEXT, encoding="utf-8")
    os.symlink(aussen, bundle / "entscheidungen" / "log-2.md")

    assert _fortsetzung() == []


def test_archiv_ueberspringt_pfadausbruch(bundle, tmp_path):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    aussen = tmp_path / "aussen.md"
    aussen.write_text(LOG_TEXT, encoding="utf-8")
    archiv = bundle / "entscheidungen" / "archiv"
    archiv.mkdir(parents=True)
    os.symlink(aussen, archiv / "log-2026-11.md")

    assert _archiv() == []


def test_archiv_symlink_nach_aussen_wird_nicht_gelesen(bundle, tmp_path, monkeypatch):
    # Der Archivordner selbst zeigt nach außen: Er darf gar nicht erst gelistet
    # werden (kein Zugriff auf das externe Verzeichnis).
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    aussen = tmp_path / "aussen"
    aussen.mkdir()
    (aussen / "log-2026-11.md").write_text(LOG_TEXT, encoding="utf-8")
    (aussen / "marker").write_text("extern", encoding="utf-8")
    os.symlink(aussen, bundle / "entscheidungen" / "archiv")

    gelesen = []
    echt = overview._md_dateien

    def spion(ordner):
        gelesen.append(ordner)
        return echt(ordner)

    monkeypatch.setattr(overview, "_md_dateien", spion)

    assert _archiv() == []
    # Gelistet wird nur der Elternordner (aktive Teile), nie der Archivordner.
    assert [ordner for ordner in gelesen if ordner.name == ARCHIV] == []


# --- A58-Nachlauf: Archiv sichtbar, aber schreibgeschützt ------------------


def test_archivdatei_erscheint_in_der_liste(bundle, client):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11.md")

    pfade = [eintrag["path"] for eintrag in client.get("/api/overview").get_json()]

    # Die Pfadregel sperrt Schreibwege, nicht die Übersicht (kein stilles Verstecken).
    assert "entscheidungen/archiv/log-2026-11.md" in pfade
    # Die namensbasierte Filterung bleibt unverändert (``log.md`` fehlt weiterhin).
    assert ENTSCHEIDUNGEN_PFAD not in pfade


def test_archivdatei_details_sind_schreibgeschuetzt(bundle):
    _schreibe(bundle, ENTSCHEIDUNGEN_PFAD)
    _schreibe(bundle, "entscheidungen/archiv/log-2026-11.md")

    assert overview.details("entscheidungen/archiv/log-2026-11.md")["schreibgeschuetzt"] is True
    assert overview.details(ENTSCHEIDUNGEN_PFAD)["schreibgeschuetzt"] is True


def test_normale_datei_bleibt_in_der_liste_schreibbar(bundle):
    # Kontrollprobe: Die Pfadregel darf normale Dateien nicht mitnehmen.
    _schreibe(bundle, AUFGABE, "---\ntype: Task\ntitle: \"A1: Test\"\n---\n\n# Ziel\n")

    pfade = [eintrag["path"] for eintrag in overview.liste()]

    assert AUFGABE in pfade
    assert overview.details(AUFGABE)["schreibgeschuetzt"] is False


# --- A60 P5: Tagesplan-Block in der Übersicht ------------------------------

TAGESPLAN_PFAD = "sessions/tagesplan.md"
TAGESPLAN_TITEL = "Testplan"
TAGESPLAN_GUELTIG = """---
type: Tagesplan
title: "Testplan"
stand: 2026-12-14
---
# Tagesplan

## 2026-12-14
| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | Laufender Schritt | — | coder | — | 2 | — | läuft | ok |
| 2 | Nächster Schritt | — | PM | — | 1 | — | offen | — |
| 3 | Blockierter Schritt | — | PM | extern: Test | — | — | blockiert | — |
"""
TAGESPLAN_ZYKLUS = """---
type: Tagesplan
title: "Kaputter Plan"
stand: 2026-12-14
---
# Tagesplan

## 2026-12-14
| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | A | — | PM | 2 | — | — | offen | — |
| 2 | B | — | PM | 1 | — | — | offen | — |
"""
ERWARTETE_ROUTEN = {
    "/",
    "/static/<path:filename>",
    "/api/overview",
    "/api/file",
    "/api/aufgaben",
    "/api/wellen",
    "/api/nachtrag",
    "/api/task",
    "/api/welle",
    "/api/sessions",
    "/api/session/loeschen-markieren",
    "/api/freigabe",
    "/api/meta",
}


def test_t11_details_liefert_tagesplan_block(bundle):
    _schreibe(bundle, TAGESPLAN_PFAD, TAGESPLAN_GUELTIG)

    daten = overview.details(TAGESPLAN_PFAD)

    block = daten["tagesplan"]
    assert block["vorhanden"] is True
    assert block["stand"] == "2026-12-14"
    assert block["anzahl"] == 3
    assert block["naechster"]["nr"] == 2
    assert block["parallel"] == [1]
    assert block["blockiert"][0]["nr"] == 3
    assert block["schritte"][0]["nr"] == 1
    assert block["schritte"][0]["parallel_mit"] == [2]
    assert block["schritte"][0]["abhaengig_von"] == []
    assert block["schritte"][2]["status"] == "blockiert"
    assert block["fehler"] == []


def test_t11_block_ohne_plan(bundle):
    block = overview.tagesplan_block()

    assert block["vorhanden"] is False
    assert block["stand"] is None
    assert block["anzahl"] == 0
    assert block["naechster"] is None
    assert block["parallel"] == []
    assert block["blockiert"] == []
    assert block["schritte"] == []


def test_t11_block_bei_kaputtem_plan(bundle):
    _schreibe(bundle, TAGESPLAN_PFAD, TAGESPLAN_ZYKLUS)

    daten = overview.details(TAGESPLAN_PFAD)

    assert daten["tagesplan"]["vorhanden"] is True
    assert daten["tagesplan"]["fehler"]
    assert daten["frontmatter"]["title"] == "Kaputter Plan"
    assert "# Tagesplan" in daten["markdown"]
    assert daten["fortsetzung"] == []
    assert daten["archiv"] == []


def test_t11_kein_neuer_endpunkt(bundle, client):
    regeln = {regel.rule for regel in client.application.url_map.iter_rules()}

    assert regeln == ERWARTETE_ROUTEN


# --- A64 P1: A63-Rücknahme — kein ``lesbar``-Signal in den Listen-APIs -----


def _gemischte_listen_probe(bundle):
    _schreibe(
        bundle,
        "projekt/feature.md",
        "---\ntype: Feature\ntitle: Feature X\nstatus: Offen\n---\n\n# Feature\n",
    )
    kaputt = bundle / "aufgaben/kaputt.md"
    kaputt.write_bytes(b"\xff\xfe\x00kaputt")


def test_a64_p1_t1_listen_ohne_lesbar_feld(bundle, client):
    _gemischte_listen_probe(bundle)

    uebersicht = client.get("/api/overview").get_json()
    aufgaben = client.get("/api/aufgaben").get_json()
    wellen = client.get("/api/wellen").get_json()

    eintraege = {eintrag["path"]: eintrag for eintrag in uebersicht}
    assert "aufgaben/a1.md" in eintraege
    assert "aufgaben/kaputt.md" in eintraege
    assert "projekt/feature.md" in eintraege
    assert "wellen/w1.md" in eintraege
    for liste in (uebersicht, aufgaben, wellen):
        for eintrag in liste:
            assert "lesbar" not in eintrag, eintrag["path"]
            assert "schreibgeschuetzt" in eintrag, eintrag["path"]

    kaputt = eintraege["aufgaben/kaputt.md"]
    assert kaputt["hinweis"] == "nicht lesbar"
    assert kaputt["schreibgeschuetzt"] is False
    assert eintraege["aufgaben/a1.md"]["schreibgeschuetzt"] is False


def test_a64_p1_t4_keine_lesbar_reste_in_code():
    app = Path(__file__).resolve().parents[1]
    overview_quelle = (app / "overview.py").read_text(encoding="utf-8")
    liste_quelle = (app / "static/js/liste.js").read_text(encoding="utf-8")

    assert '"lesbar"' not in overview_quelle
    assert "``lesbar``" not in overview_quelle
    assert ".lesbar" not in liste_quelle
    assert "A63" not in liste_quelle
