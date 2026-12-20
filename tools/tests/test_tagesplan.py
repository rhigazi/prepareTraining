"""Tests für das Tagesplan-Werkzeug (A60/P2): Parser, Validator, ``naechster``
und CLI.

Alle Tests arbeiten auf ``tmp_path``-Bundles mit je einer Mini-Plandatei,
-passenden Aufgaben und -Wellen; das echte ``wissen/`` wird nie beschrieben.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tagesplan  # noqa: E402

KOPF = (
    "| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit "
    "| Gate | Status | Notiz |\n|---|---|---|---|---|---|---|---|---|"
)
SCHEMA_SCHLUESSEL = {
    "version",
    "ok",
    "datei",
    "vorhanden",
    "tag",
    "stand",
    "aktuell",
    "anzahl",
    "schritte",
    "naechster",
    "parallel",
    "blockiert",
    "fehler",
    "warnungen",
}
SCHRITT_SCHLUESSEL = {
    "nr",
    "schritt",
    "aufgabe",
    "aufgabe_kennung",
    "rolle",
    "session",
    "abhaengig_von",
    "parallel_mit",
    "gate",
    "status",
    "notiz",
}


@pytest.fixture
def bundle(tmp_path):
    """Leeres Mini-Bundle unter ``tmp_path/wissen``."""
    wurzel = tmp_path / "wissen"
    for name in ("sessions", "aufgaben", "wellen"):
        (wurzel / name).mkdir(parents=True)
    (wurzel / "index.md").write_text("# Index\n", encoding="utf-8")
    return wurzel


def _zeile(
    nr,
    schritt="Schritt",
    aufgabe="—",
    rolle="—",
    abhaengig="—",
    parallel="—",
    gate="—",
    status="offen",
    notiz="—",
):
    """Eine Tabellenzeile in der Spaltenreihenfolge des Plans."""
    return (
        f"| {nr} | {schritt} | {aufgabe} | {rolle} | {abhaengig} | {parallel} "
        f"| {gate} | {status} | {notiz} |"
    )


def _abschnitt(tag, *zeilen):
    return [f"## {tag}", "", KOPF, *zeilen, ""]


def _plan(*zeilen, stand="2026-12-14", tag="2026-12-14", typ="Tagesplan"):
    """Vollständige Plandatei mit einem Tagesschnitt."""
    kopf = ["---"]
    if typ is not None:
        kopf.append(f"type: {typ}")
    kopf += ['title: "Tagesplan"', f"stand: {stand}", "---", ""]
    return "\n".join(kopf + _abschnitt(tag, *zeilen)) + "\n"


def _plane(bundle, text):
    (bundle / "sessions" / "tagesplan.md").write_text(text, encoding="utf-8")


def _aufgabe(bundle, nummer=60, freigabe=True, welle=None):
    """Legt ``aufgaben/a<nummer>-test.md`` an und liefert den Markdown-Link."""
    felder = ["---", "type: Task", f'title: "A{nummer}: Test"']
    if welle:
        felder.append(f"welle: {welle}")
    if freigabe is not None:
        felder.append(f"freigabe: {'true' if freigabe else 'false'}")
    felder += ["---", "# Ziel", ""]
    (bundle / "aufgaben" / f"a{nummer}-test.md").write_text(
        "\n".join(felder), encoding="utf-8"
    )
    return f"[A{nummer}](/aufgaben/a{nummer}-test.md)"


def _welle(bundle, name="w3", freigabe=None):
    felder = ["---", "type: Welle", f"title: {name.upper()}"]
    if freigabe is not None:
        felder.append(f"freigabe: {'true' if freigabe else 'false'}")
    felder += ["---", "# Ziel", ""]
    (bundle / "wellen" / f"{name}.md").write_text("\n".join(felder), encoding="utf-8")


def _felder(bericht):
    """Fehlende Felder aller Fehler (Feldnamen, ohne Filter)."""
    return [befund["feld"] for befund in bericht["fehler"]]


# --- T1: gültiger Plan, nächster Schritt -------------------------------------


def test_t1_gueltiger_plan_ohne_befund(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A60 P1", link),
            _zeile(2, "A60 P2", link),
            _zeile(3, "A60 P3", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["fehler"] == []
    assert bericht["ok"] is True
    assert bericht["anzahl"] == 3
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 0
    assert "OK:" in capsys.readouterr().out


def test_t1_naechster_erster_offener_schritt(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link, status="erledigt", notiz="Commit abc1234"),
            _zeile(2, "B", link, status="erledigt", notiz="Commit def5678"),
            _zeile(3, "C", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["naechster"]["nr"] == 3
    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 0
    assert capsys.readouterr().out.strip() == "Nr 3 – C"


def test_t1_naechster_ohne_offenen_schritt(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link, status="erledigt", notiz="Commit abc1234"),
            _zeile(2, "B", link, status="erledigt", notiz="Commit def5678"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["naechster"] is None
    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 1
    assert "kein offener Schritt" in capsys.readouterr().out


# --- T2: Nummernkreis, Status, Spalten ---------------------------------------


def test_t2_doppelte_nummer(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link),
            _zeile(1, "B", link),
            _zeile(2, "C", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is False
    assert any(
        befund["nr"] == 1 and befund["feld"] == "nr" for befund in bericht["fehler"]
    )


def test_t2_springende_nummer(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link), _zeile(3, "C", link)))

    bericht = tagesplan.pruefe(bundle)

    nummernfehler = [
        befund for befund in bericht["fehler"] if befund["feld"] == "nr"
    ]
    assert nummernfehler
    assert any("2" in befund["meldung"] for befund in nummernfehler)


def test_t2_unbekannter_status(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link, status="fertig")))

    bericht = tagesplan.pruefe(bundle)

    assert "status" in _felder(bericht)
    assert bericht["ok"] is False


def test_t2_falsche_spaltenzahl(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan("| 1 | A | — | — | — | — | — | offen |", _zeile(2, "B", link)),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "tabelle" in _felder(bericht)
    assert bericht["ok"] is False


# --- T3: Aufgaben-Link, fehlende Datei, Frontmatter -------------------------


def test_t3_unbekannte_aufgabe(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link), _zeile(2, "B", "[A99](/aufgaben/gibtsnicht.md)")),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "aufgabe" in _felder(bericht)
    assert bericht["ok"] is False


def test_t3_fehlende_plan_datei(bundle, capsys):
    bericht = tagesplan.pruefe(bundle)

    assert bericht["vorhanden"] is False
    assert bericht["datei"] is None
    assert bericht["fehler"]
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 1
    assert "Datei fehlt" in capsys.readouterr().out


def test_t3_kaputtes_frontmatter(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link), typ=None))

    bericht = tagesplan.pruefe(bundle)

    assert "frontmatter" in _felder(bericht)
    assert bericht["ok"] is False


# --- T4/T5: Zyklus und Selbstbezug ------------------------------------------


def test_t4_zyklus_mit_pfadangabe(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link, abhaengig="2"), _zeile(2, "B", link, abhaengig="1")),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is False
    assert any("1 → 2 → 1" in befund["meldung"] for befund in bericht["fehler"])


def test_t5_selbstbezug(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link), _zeile(2, "B", link, abhaengig="2")),
    )

    bericht = tagesplan.pruefe(bundle)

    assert any("Selbstbezug" in befund["meldung"] for befund in bericht["fehler"])


# --- T6/T7: Status gegen Abhängigkeit und Rolle -----------------------------


def test_t6_erledigt_bei_offener_abhaengigkeit(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link),
            _zeile(2, "B", link, abhaengig="1", status="erledigt", notiz="Commit x"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert any(
        befund["nr"] == 2 and befund["feld"] == "status"
        for befund in bericht["fehler"]
    )


def test_t7_laeuft_ohne_rolle_und_session(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link, gate="Aufgabe-Freigabe", status="läuft")),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "rolle" in _felder(bericht)
    assert bericht["ok"] is False


# --- T8: Gate fail-closed ----------------------------------------------------


def test_t8_laeuft_ohne_aufgaben_freigabe(bundle):
    link = _aufgabe(bundle, freigabe=False)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder",
                gate="Aufgabe-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "gate" in _felder(bericht)
    assert bericht["warnungen"] == []


def test_t8b_laeuft_ohne_wellen_freigabe(bundle):
    link = _aufgabe(bundle, welle="wellen/w3.md")
    _welle(bundle, "w3", freigabe=False)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder",
                gate="Wellen-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "gate" in _felder(bericht)
    assert any("Welle" in befund["meldung"] for befund in bericht["fehler"])


# --- T9: externer Blocker ----------------------------------------------------


def test_t9_extern_blocker_zaehlt_als_offen(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A53-P3",
                link,
                rolle="coder",
                abhaengig="extern: A50-Merge in main",
                gate="Aufgabe-Freigabe",
                status="blockiert",
            ),
            _zeile(2, "B", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["blockiert"][0]["grund"] == "extern: A50-Merge in main"
    assert bericht["naechster"]["nr"] == 1
    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 0
    assert capsys.readouterr().out.strip() == "Nr 1 – A53-P3"


# --- T10: Parallelität -------------------------------------------------------


def test_t10_parallel_wird_ausgewiesen(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link, rolle="coder", parallel="2", status="läuft"),
            _zeile(2, "B", link, rolle="coder", parallel="1", status="läuft"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["parallel"] == [1, 2]
    assert bericht["warnungen"] == []
    assert bericht["ok"] is True


def test_t10b_gleiche_aufgabe_ohne_parallel_mit(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link, rolle="coder", status="läuft"),
            _zeile(2, "B", link, rolle="coder", status="läuft"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["warnungen"]
    assert bericht["ok"] is True


# --- T11: JSON-Schema --------------------------------------------------------


def _json_ausgabe(capsys, argv):
    code = tagesplan.main(argv)
    return code, capsys.readouterr().out


def test_t11_json_schema_stabil(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A60 P1", link), _zeile(2, "A60 P2", link)))

    code, ausgabe = _json_ausgabe(capsys, ["pruefen", "--json", "--bundle", str(bundle)])
    daten = json.loads(ausgabe)

    assert code == 0
    assert daten["version"] == 1
    assert set(daten) == SCHEMA_SCHLUESSEL
    assert set(daten["schritte"][0]) == SCHRITT_SCHLUESSEL
    assert daten["datei"] == "sessions/tagesplan.md"
    assert daten["aktuell"] is True


def test_t11b_json_bei_fehler(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link, abhaengig="2"), _zeile(2, "B", link, abhaengig="1")),
    )

    code, ausgabe = _json_ausgabe(capsys, ["pruefen", "--json", "--bundle", str(bundle)])
    daten = json.loads(ausgabe)

    assert code == 1
    assert daten["ok"] is False
    assert daten["fehler"][0]["nr"] is not None


def test_t11c_json_ist_deterministisch(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A60 P1", link), _zeile(2, "A60 P2", link)))

    _, erster = _json_ausgabe(capsys, ["pruefen", "--json", "--bundle", str(bundle)])
    _, zweiter = _json_ausgabe(capsys, ["pruefen", "--json", "--bundle", str(bundle)])

    assert erster == zweiter


# --- T12: Tag-Auswahl --------------------------------------------------------


def test_t12_tag_auswahl(bundle, capsys):
    link = _aufgabe(bundle)
    text = (
        "\n".join(
            ["---", "type: Tagesplan", 'title: "Tagesplan"', "stand: 2026-12-14", "---", ""]
        )
        + "\n"
        + "\n".join(
            _abschnitt("2026-12-14", _zeile(1, "Neu A", link), _zeile(2, "Neu B", link))
        )
        + "\n"
        + "\n".join(_abschnitt("2026-12-13", _zeile(1, "Alt A", link)))
        + "\n"
    )
    _plane(bundle, text)
    # Der Default wählt den neuesten Tagesschnitt (max), nicht die erste Zeile.
    default = tagesplan.pruefe(bundle)
    assert default["tag"] == "2026-12-14"

    code, ausgabe = _json_ausgabe(
        capsys, ["pruefen", "--json", "--tag", "2026-12-13", "--bundle", str(bundle)]
    )
    daten = json.loads(ausgabe)

    assert code == 0
    assert daten["tag"] == "2026-12-13"
    assert daten["anzahl"] == 1
    assert daten["aktuell"] is False
    assert daten["schritte"][0]["schritt"] == "Alt A"


def test_t12b_ungueltiger_tag_ist_aufruffehler(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link)))

    code = tagesplan.main(
        ["pruefen", "--tag", "2026-13-01", "--bundle", str(bundle)]
    )
    ausgabe = capsys.readouterr()

    assert code == 2
    assert "Ungültiger Tag" in ausgabe.err
    assert ausgabe.out == ""

    code = tagesplan.main(
        ["pruefen", "--tag", "2026-12-01", "--bundle", str(bundle)]
    )
    ausgabe = capsys.readouterr()

    assert code == 2
    assert "Tag nicht vorhanden" in ausgabe.err
    assert ausgabe.out == ""


# --- T13: Spiegel ------------------------------------------------------------


def _projektwurzel():
    """Dev-Repo-Wurzel: nur dort liegt die SOT ``definitions/tools/tagesplan.py``."""
    for kandidat in Path(__file__).resolve().parents:
        if (kandidat / "definitions" / "tools" / "tagesplan.py").is_file():
            return kandidat
    return None


def test_t13_spiegel_ist_identisch():
    wurzel = _projektwurzel()
    if wurzel is None:
        pytest.skip("SOT definitions/tools/tagesplan.py nur im Dev-Repo vorhanden")
    quelle = wurzel / "definitions" / "tools" / "tagesplan.py"
    spiegel = wurzel / "tools" / "tagesplan.py"
    if not spiegel.is_file():
        pytest.skip("Spiegel tools/tagesplan.py fehlt")

    assert spiegel.read_bytes() == quelle.read_bytes(), (
        "tools/tagesplan.py und definitions/tools/tagesplan.py laufen auseinander "
        "— Änderungen in definitions/tools/ vornehmen und spiegeln"
    )


# --- M1: Kandidaten für ``naechster`` ---------------------------------------


def test_m1_wartet_und_laeuft_werden_uebersprungen(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1, "A", link, rolle="coder", gate="Aufgabe-Freigabe", status="läuft"
            ),
            _zeile(2, "B", link, rolle="coder", status="wartet"),
            _zeile(3, "C", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["naechster"]["nr"] == 3
    assert bericht["naechster"]["blockiert_durch"] == []


def test_m1_offener_schritt_mit_offener_abhaengigkeit(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1, "A", link, rolle="coder", gate="Aufgabe-Freigabe", status="läuft"
            ),
            _zeile(2, "B", link, abhaengig="1"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["naechster"]["nr"] == 2
    assert bericht["naechster"]["blockiert_durch"] == ["Schritt 1 (läuft)"]
    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 0


def test_m1_blockiert_mit_grund_und_exit_null(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1, "A", link, rolle="coder", gate="Aufgabe-Freigabe", status="wartet"
            ),
            _zeile(2, "B", link, abhaengig="extern: A50-Merge in main", status="blockiert"),
            _zeile(3, "C", link),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["naechster"]["nr"] == 2
    assert bericht["naechster"]["blockiert_durch"] == ["extern: A50-Merge in main"]
    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 0
    assert capsys.readouterr().out.strip() == "Nr 2 – B"


# --- M2: Kodierung und unlesbare Dateien ------------------------------------


def test_m2_kaputte_kodierung_ist_befund(bundle, capsys):
    (bundle / "sessions" / "tagesplan.md").write_bytes(
        b"---\ntype: Tagesplan\nstand: 2026-12-14\n---\n\xff\xfe\n"
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["vorhanden"] is True
    assert "datei" in _felder(bericht)
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 1
    ausgabe = capsys.readouterr()
    assert "nicht UTF-8-lesbar" in ausgabe.out
    assert "Traceback" not in ausgabe.err


def test_m2_bom_wird_gelesen(bundle):
    link = _aufgabe(bundle)
    (bundle / "sessions" / "tagesplan.md").write_text(
        _plan(_zeile(1, "A", link)), encoding="utf-8-sig"
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["fehler"] == []
    assert bericht["anzahl"] == 1


def test_m2_kaputte_aufgaben_datei_ist_befund(bundle):
    (bundle / "aufgaben" / "a60-test.md").write_bytes(
        b"---\nfreigabe: true\n\xff\xfe\n---\n"
    )
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                "[A60](/aufgaben/a60-test.md)",
                rolle="coder",
                gate="Aufgabe-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "aufgabe" in _felder(bericht)
    assert any("UTF-8" in befund["meldung"] for befund in bericht["fehler"])


# --- M3: Nummern-Obergrenze und Kappung -------------------------------------


def test_m3_nummer_ueber_999(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(10**9, "A", link)))

    bericht = tagesplan.pruefe(bundle)

    nummernfehler = [befund for befund in bericht["fehler"] if befund["feld"] == "nr"]
    assert len(nummernfehler) == 1
    assert "> 999" in nummernfehler[0]["meldung"]


def test_m3_mehr_als_999_schritte_und_kappung(bundle):
    zeilen = [_zeile(nr, f"S{nr}", status="fertig") for nr in range(1, 1002)]
    _plane(bundle, _plan(*zeilen))

    bericht = tagesplan.pruefe(bundle)

    assert any("> 999" in befund["meldung"] for befund in bericht["fehler"])
    assert len(bericht["fehler"]) == 200
    assert "unterdrückt" in bericht["fehler"][-1]["meldung"]


# --- M4: leerer Tagesschnitt -------------------------------------------------


def test_m4_leerer_tagesschnitt(bundle, capsys):
    _plane(bundle, _plan())

    bericht = tagesplan.pruefe(bundle)

    assert "tabelle" in _felder(bericht)
    assert any("ohne Schritte" in befund["meldung"] for befund in bericht["fehler"])
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 1
    assert "Fehler: 1 Befund" in capsys.readouterr().out


# --- Soll 1: Frontmatter-Pflichtfelder ---------------------------------------


def test_soll1_fehlender_title(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link)).replace('title: "Tagesplan"\n', ""))

    bericht = tagesplan.pruefe(bundle)

    assert "frontmatter" in _felder(bericht)


# --- Soll 2: Schritte im JSON sortiert ---------------------------------------


def test_soll2_schritte_nach_nr_sortiert(bundle):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(2, "B", link), _zeile(1, "A", link)))

    bericht = tagesplan.pruefe(bundle)

    assert [schritt["nr"] for schritt in bericht["schritte"]] == [1, 2]


# --- Soll 3: Reihenfolge der Tagesschnitte ----------------------------------


def test_soll3_tagesschnitte_nicht_absteigend_warnen(bundle):
    link = _aufgabe(bundle)
    text = (
        '---\ntype: Tagesplan\ntitle: "Tagesplan"\nstand: 2026-12-14\n---\n\n'
        + "\n".join(_abschnitt("2026-12-13", _zeile(1, "Alt", link)))
        + "\n\n"
        + "\n".join(_abschnitt("2026-12-14", _zeile(1, "Neu", link)))
        + "\n"
    )
    _plane(bundle, text)

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is True
    assert any("absteigend" in befund["meldung"] for befund in bericht["warnungen"])
    assert bericht["tag"] == "2026-12-14"


# --- P6-Politur: Überschriften, ungültige Daten, doppelte Nummern -----------


def test_p6_unbekannte_ueberschrift_wird_geworfen(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(_zeile(1, "A", link)) + "\n## Notizen\n\nFreitext\n",
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is True
    assert any(
        "Überschrift" in befund["meldung"] and "Notizen" in befund["meldung"]
        for befund in bericht["warnungen"]
    )


def test_p6_unmoegliches_datum_wird_geworfen(bundle):
    link = _aufgabe(bundle)
    text = (
        '---\ntype: Tagesplan\ntitle: "Tagesplan"\nstand: 2026-12-14\n---\n\n'
        + "\n".join(_abschnitt("2026-12-14", _zeile(1, "A", link)))
        + "\n\n"
        + "\n".join(_abschnitt("2026-02-30", _zeile(1, "B", link)))
        + "\n"
    )
    _plane(bundle, text)

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is True
    assert any(
        "2026-02-30" in befund["meldung"] for befund in bericht["warnungen"]
    )
    assert bericht["tag"] == "2026-12-14"


def test_p6_doppelte_nummer_bekannt_erstes_vorkommen(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(1, "Erster", link, rolle="coder", status="läuft"),
            _zeile(
                1,
                "Zweiter",
                link,
                abhaengig="extern: X",
                status="blockiert",
            ),
            _zeile(2, "Folgt", link, abhaengig="1"),
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is False
    assert bericht["blockiert"] == []
    assert bericht["naechster"]["blockiert_durch"] == ["Schritt 1 (läuft)"]


# --- Soll 4: Wellen-Datei ----------------------------------------------------


def test_soll4_fehlende_wellen_datei(bundle):
    link = _aufgabe(bundle, welle="wellen/w9.md")
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder",
                gate="Wellen-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "welle" in _felder(bericht)
    assert any(
        "Wellen-Datei nicht gefunden" in befund["meldung"]
        for befund in bericht["fehler"]
    )


def test_soll4_welle_ohne_praefix_wird_aufgeloest(bundle):
    link = _aufgabe(bundle, welle="w3")
    _welle(bundle, "w3", freigabe=True)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder",
                gate="Wellen-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["fehler"] == []


# --- Soll 5: Rolle/Session-Zusätze ------------------------------------------


def test_soll5_unbekannte_angabe_in_rolle_ist_warnung(bundle):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder ses_bad! xyz",
                gate="Aufgabe-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["ok"] is True
    assert any("Rolle/Session" in befund["meldung"] for befund in bericht["warnungen"])


# --- Soll 6: lange Ketten ohne Rekursion ------------------------------------


def test_soll6_lange_abhaengigkeitskette_ohne_rekursion(bundle):
    zeilen = [_zeile(1, "S1")]
    zeilen += [_zeile(nr, f"S{nr}", abhaengig=str(nr - 1)) for nr in range(2, 1501)]
    _plane(bundle, _plan(*zeilen))

    bericht = tagesplan.pruefe(bundle)

    assert any("> 999" in befund["meldung"] for befund in bericht["fehler"])


# --- Soll 7: nur die erste Tabelle je Tagesschnitt -------------------------


def test_soll7_nur_erste_tabelle_zaehlt(bundle):
    link = _aufgabe(bundle)
    text = (
        _plan(_zeile(1, "A", link))
        + "\n"
        + KOPF
        + "\n| 1 | B | — | — | — | — | — | offen |\n"
    )
    _plane(bundle, text)

    bericht = tagesplan.pruefe(bundle)

    assert "tabelle" not in _felder(bericht)
    assert bericht["anzahl"] == 1


# --- Soll 8: Bundle-Auflösung -----------------------------------------------


def test_soll8_verzeichnis_ohne_bundle_marker_ist_aufruffehler(tmp_path, capsys):
    leer = tmp_path / "kein-bundle"
    leer.mkdir()

    assert tagesplan.main(["pruefen", "--bundle", str(leer)]) == 2
    ausgabe = capsys.readouterr()
    assert "kein OKF-Bundle" in ausgabe.err
    assert ausgabe.out == ""


def test_soll8_bundle_root_wird_beachtet(bundle, monkeypatch):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link)))
    monkeypatch.setenv("BUNDLE_ROOT", str(bundle))

    assert tagesplan.main(["pruefen"]) == 0


# --- Soll 9: Abschlusszeile --------------------------------------------------


def test_soll9_abschlusszeile_singular_und_plural(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(bundle, _plan(_zeile(1, "A", link, rolle="coder xyz")))

    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 0
    assert "OK: 1 Schritt, 1 Warnung" in capsys.readouterr().out

    _plane(
        bundle,
        _plan(
            _zeile(1, "A", link, status="fertig"),
            _zeile(2, "B", link, status="fertig"),
        ),
    )
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 1
    assert "Fehler: 2 Befunde" in capsys.readouterr().out


# --- N2: Gate-Prüfung nur mit Aufgabenbezug --------------------------------


def test_n2_pm_schritt_laeuft_mit_gate_zentraler_lauf(bundle, capsys):
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "Zentraler Lauf + Push",
                rolle="PM",
                gate="Zentraler Lauf",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert bericht["fehler"] == []
    assert tagesplan.main(["pruefen", "--bundle", str(bundle)]) == 0
    assert "OK: 1 Schritt" in capsys.readouterr().out


def test_n2_laeuft_mit_aufgaben_freigabe_ohne_freigabe_bleibt_fehler(bundle):
    link = _aufgabe(bundle, freigabe=False)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A",
                link,
                rolle="coder",
                gate="Aufgabe-Freigabe",
                status="läuft",
            )
        ),
    )

    bericht = tagesplan.pruefe(bundle)

    assert "gate" in _felder(bericht)
    assert bericht["ok"] is False


# --- N1: Blockerzeile auf stderr -------------------------------------------


def test_n1_blockiert_durch_zeile_auf_stderr(bundle, capsys):
    link = _aufgabe(bundle)
    _plane(
        bundle,
        _plan(
            _zeile(
                1,
                "A53-P3",
                link,
                rolle="coder",
                abhaengig="extern: A50-Merge in main",
                gate="Aufgabe-Freigabe",
                status="blockiert",
            )
        ),
    )

    assert tagesplan.main(["naechster", "--bundle", str(bundle)]) == 0
    ausgabe = capsys.readouterr()

    assert ausgabe.out == "Nr 1 – A53-P3\n"
    assert ausgabe.err == "blockiert durch: extern: A50-Merge in main\n"
