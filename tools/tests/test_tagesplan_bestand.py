"""Bestandstest für den echten Tagesplan (A60/P1).

Prüft die produktive Datei ``wissen/sessions/tagesplan.md`` gegen das
spezifizierte Format: Frontmatter, Tagesschnitt, neun Spalten, grüne Prüfung
und die Abbildung der echten Blocker und Parallelitäten.
"""

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tagesplan  # noqa: E402

ROLLEN = {"planner", "coder", "reviewer", "tester", "documenter", "pm"}


def _bundle():
    """Nächstes ``wissen/`` mit Tagesplan; im Dev-Repo muss die Datei stehen."""
    for kandidat in Path(__file__).resolve().parents:
        wissen = kandidat / "wissen"
        if (wissen / "sessions" / "tagesplan.md").is_file():
            return wissen
        if (wissen / "aufgaben" / "a60-tagesplan-master.md").is_file():
            return wissen  # Dev-Repo: fehlende Plandatei ist ein Befund
    pytest.skip("kein Tagesplan im Bundle (verteiltes Projekt)")


def _schritt(bericht, kennung, paket=None):
    """Schritt zum Aufgabenkürzel (optional mit Paket im Bezeichner)."""
    for schritt in bericht["schritte"]:
        if schritt["aufgabe_kennung"] != kennung:
            continue
        if paket is not None and paket not in (schritt["schritt"] or ""):
            continue
        return schritt
    raise AssertionError(f"Schritt {kennung} {paket or ''} fehlt im Tagesplan")


# --- T1: Format --------------------------------------------------------------


def test_t1_frontmatter_und_tagesschnitt():
    plan = tagesplan.lies(_bundle())

    assert plan.vorhanden, "wissen/sessions/tagesplan.md fehlt"
    assert plan.frontmatter.get("type") == "Tagesplan"
    assert plan.frontmatter.get("title")
    date.fromisoformat(plan.frontmatter["stand"])
    assert plan.tage, "kein Tagesschnitt ## YYYY-MM-DD"
    assert plan.tage == sorted(plan.tage, reverse=True), "neuester Schnitt zuerst"


def test_t1_tabelle_hat_neun_spalten():
    plan = tagesplan.lies(_bundle())
    neuester = plan.abschnitte[0]

    assert neuester.zeilen, "neuester Tagesschnitt hat keine Tabellenzeilen"
    for zellen in neuester.zeilen:
        assert len(zellen) == 9, f"Zeile mit {len(zellen)} statt 9 Zellen: {zellen}"
    status = {zellen[7] for zellen in neuester.zeilen}
    gates = {zellen[6] for zellen in neuester.zeilen}
    rollen = {
        zellen[3].split()[0].lower()
        for zellen in neuester.zeilen
        if zellen[3] not in ("", "—")
    }
    assert status <= set(tagesplan.STATUS_WERTE)
    assert gates <= set(tagesplan.GATE_WERTE)
    assert rollen <= ROLLEN


def test_t1_bestandsplan_pruefung_gruen(capsys):
    code = tagesplan.main(["pruefen", "--bundle", str(_bundle())])

    assert code == 0
    assert "OK:" in capsys.readouterr().out


def test_t1_blocker_und_parallelitaet_abgebildet(capsys):
    bundle = _bundle()
    bericht = tagesplan.pruefe(bundle, tag="2026-12-14")

    a53 = _schritt(bericht, "A53", "P3")
    blockiert = {eintrag["nr"]: eintrag for eintrag in bericht["blockiert"]}
    # A50 ist abgenommen: A53-P3 ist entsperrt (Umsetzung fertig, Review offen).
    assert a53["status"] in ("wartet", "offen", "laeuft", "erledigt")
    assert a53["nr"] not in blockiert

    a58 = _schritt(bericht, "A58")
    a60p4 = _schritt(bericht, "A60", "P4")
    assert a60p4["nr"] in a58["parallel_mit"]
    assert a58["nr"] in a60p4["parallel_mit"]

    naechster = bericht["naechster"]
    if naechster is None:
        assert all(
            schritt["status"] not in ("offen", "blockiert")
            for schritt in bericht["schritte"]
        ), "ohne naechsten muss es keine offenen/blockierten Schritte geben"
        assert tagesplan.main(
            ["naechster", "--bundle", str(bundle), "--tag", "2026-12-14"]
        ) == 1
        assert capsys.readouterr().out.strip() == "kein offener Schritt"
        return
    kandidat = next(
        schritt for schritt in bericht["schritte"] if schritt["nr"] == naechster["nr"]
    )
    assert kandidat["status"] in ("offen", "blockiert"), (
        "naechster muss ein Kandidat (offen/blockiert) sein, keine laufende Arbeit"
    )
    if kandidat["status"] == "blockiert":
        assert naechster["blockiert_durch"], "blockierter Kandidat braucht den Grund"
    assert tagesplan.main(
        ["naechster", "--bundle", str(bundle), "--tag", "2026-12-14"]
    ) == 0
    assert capsys.readouterr().out.startswith("Nr ")
