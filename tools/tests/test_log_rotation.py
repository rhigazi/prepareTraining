"""Tests für den Rotationskern (A58 P1–P5): Parser, Zähler, Stichtag, Monate,
Anker, mechanischer Split, Archivierung sowie Vorwarnung/Hartgrenze.

Die Parser-Tests sind reine Textfunktionen; die Schreib-Tests arbeiten
ausschließlich in ``tmp_path``-Fixtures. Die Anker-Fälle spiegeln A38 aus
``definitions/app/static/js/detail.js`` (nur ``[a-z0-9-]``, max. 80 Zeichen,
Fallback ``abschnitt``, Duplikate ``-2``, ``-3`` …). Zählproben vergleichen
Multisets der Abschnittstexte; Fehlerpfade werden über injizierte Writer,
Entferner und gezielte Monkeypatches provoziert.
"""

import os
import stat
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import log_rotation  # noqa: E402


ENTSCHEIDUNGEN = (
    "# Entscheidungslog\n"
    "\n"
    "Format: `## YYYY-MM-DD: Titel` mit Entscheidung und Begründung.\n"
    "\n"
    "## 2026-11-14: Erste Entscheidung\n"
    "- **Entscheidung:** A\n"
    "\n"
    "## 2026-12-13: Zweite Entscheidung\n"
    "- **Entscheidung:** B\n"
)

PROJEKT_LOG = (
    "# Projekt-Log\n"
    "\n"
    "## 2026-11-15\n"
    "- 2026-11-15T10:00:00+00:00 Erster Eintrag\n"
    "\n"
    "## 2026-12-12\n"
    "- 2026-12-12T09:00:00+00:00 Zweiter Eintrag\n"
)


def test_t1_zerlege_entscheidungen_nov_dez():
    kopf, abschnitte = log_rotation.zerlege_log(ENTSCHEIDUNGEN)

    assert kopf == (
        "# Entscheidungslog\n"
        "\n"
        "Format: `## YYYY-MM-DD: Titel` mit Entscheidung und Begründung.\n"
        "\n"
    )
    assert [a["datum"] for a in abschnitte] == ["2026-11-14", "2026-12-13"]
    assert [a["monat"] for a in abschnitte] == ["2026-11", "2026-12"]
    assert abschnitte[0]["text"] == (
        "## 2026-11-14: Erste Entscheidung\n- **Entscheidung:** A\n\n"
    )
    assert abschnitte[1]["text"] == (
        "## 2026-12-13: Zweite Entscheidung\n- **Entscheidung:** B\n"
    )


def test_t2_zerlege_projekt_log_nov_dez():
    kopf, abschnitte = log_rotation.zerlege_log(PROJEKT_LOG)

    assert kopf == "# Projekt-Log\n\n"
    assert [a["datum"] for a in abschnitte] == ["2026-11-15", "2026-12-12"]
    assert [a["monat"] for a in abschnitte] == ["2026-11", "2026-12"]
    assert abschnitte[0]["text"] == (
        "## 2026-11-15\n- 2026-11-15T10:00:00+00:00 Erster Eintrag\n\n"
    )
    assert abschnitte[1]["text"] == (
        "## 2026-12-12\n- 2026-12-12T09:00:00+00:00 Zweiter Eintrag\n"
    )


def test_streutext_gehoert_zum_vorgaenger():
    text = (
        "## 2026-11-14: A\n"
        "Inhalt\n"
        "\n"
        "Streutext ohne Datum\n"
        "\n"
        "## 2026-12-01: B\n"
        "Ende\n"
    )

    kopf, abschnitte = log_rotation.zerlege_log(text)

    assert kopf == ""
    assert abschnitte[0]["text"] == (
        "## 2026-11-14: A\nInhalt\n\nStreutext ohne Datum\n\n"
    )
    assert abschnitte[1]["text"] == "## 2026-12-01: B\nEnde\n"


def test_t4_noop_ohne_datums_h2():
    text = "# Nur Kopf\n\n## Notizen\n- etwas\n### 2026-11-15\n"

    assert log_rotation.zerlege_log(text) == (text, [])
    assert log_rotation.zaehle_eintraege(text) == 0


def test_t4_noop_leere_datei():
    assert log_rotation.zerlege_log("") == ("", [])
    assert log_rotation.zaehle_eintraege("") == 0


def test_crlf_bleibt_byte_identisch():
    text = (
        "# Log\r\n"
        "\r\n"
        "## 2026-11-14: A\r\n"
        "Zeile\r\n"
        "\r\n"
        "## 2026-12-01: B\r\n"
    )

    kopf, abschnitte = log_rotation.zerlege_log(text)

    assert kopf == "# Log\r\n\r\n"
    assert abschnitte[0]["text"] == "## 2026-11-14: A\r\nZeile\r\n\r\n"
    assert abschnitte[1]["text"] == "## 2026-12-01: B\r\n"
    assert kopf + "".join(a["text"] for a in abschnitte) == text


def test_zerlegen_ist_verlustfrei():
    for text in (ENTSCHEIDUNGEN, PROJEKT_LOG, "", "nur text\n"):
        kopf, abschnitte = log_rotation.zerlege_log(text)
        assert kopf + "".join(a["text"] for a in abschnitte) == text


def test_zaehler_nur_datums_h2():
    text = (
        "## 2026-11-14\n"
        "A\n"
        "## Notizen\n"
        "B\n"
        "### 2026-11-15\n"
        "C\n"
        "## 2026-12-01: Titel\n"
        "D\n"
    )

    assert log_rotation.zaehle_eintraege(text) == 2


def test_stichtag_inklusive():
    _, abschnitte = log_rotation.zerlege_log(ENTSCHEIDUNGEN)

    assert [a["datum"] for a in log_rotation.stichtag_filter(abschnitte, "2026-11-30")] == [
        "2026-11-14"
    ]
    assert [
        a["datum"] for a in log_rotation.stichtag_filter(abschnitte, "2026-12-13")
    ] == ["2026-11-14", "2026-12-13"]
    assert log_rotation.stichtag_filter(abschnitte, date(2026, 11, 14)) == [abschnitte[0]]
    assert log_rotation.stichtag_filter(abschnitte, datetime(2026, 11, 13, 23, 59)) == []


def test_gruppiere_nach_monat():
    _, abschnitte = log_rotation.zerlege_log(ENTSCHEIDUNGEN)

    gruppen = log_rotation.gruppiere_nach_monat(abschnitte)

    assert list(gruppen) == ["2026-11", "2026-12"]
    assert gruppen["2026-11"] == [abschnitte[0]]
    assert gruppen["2026-12"] == [abschnitte[1]]


def test_erstelle_anker_umlaute_und_sonderzeichen():
    assert log_rotation.erstelle_anker("Übersicht & Ausblick") == "uebersicht-ausblick"
    assert log_rotation.erstelle_anker("Größe: 100 %") == "groesse-100"
    assert log_rotation.erstelle_anker("Café / naïve") == "cafe-naive"
    assert log_rotation.erstelle_anker("  A58: Log-Archivierung  ") == "a58-log-archivierung"


def test_erstelle_anker_kuerzung_80_ohne_haengenden_bindestrich():
    assert log_rotation.erstelle_anker("a" * 100) == "a" * 80
    assert log_rotation.erstelle_anker("a" * 79 + " b") == "a" * 79
    assert len(log_rotation.erstelle_anker("x" * 200)) == 80


def test_erstelle_anker_fallback():
    assert log_rotation.erstelle_anker("") == "abschnitt"
    assert log_rotation.erstelle_anker("!!! ???") == "abschnitt"
    assert log_rotation.erstelle_anker(None) == "abschnitt"


def test_erstelle_anker_vergabe_duplikate():
    vergabe = log_rotation.erstelle_anker_vergabe()

    assert vergabe("Titel") == "titel"
    assert vergabe("Titel") == "titel-2"
    assert vergabe("Titel") == "titel-3"
    assert vergabe("Anderer Titel") == "anderer-titel"
    assert vergabe("Titel") == "titel-4"


# --- P2: mechanischer Split -------------------------------------------------


def _log_mit_eintraegen(anzahl, groesse=8000, start=date(2026, 1, 1)):
    """Log-Text mit ``anzahl`` datierten Einträgen à ca. ``groesse`` Bytes."""
    kopf = "# Projekt-Log\n\n"
    eintraege = []
    for nummer in range(anzahl):
        datum = (start + timedelta(days=nummer)).isoformat()
        eintraege.append(f"## {datum}\n- Eintrag {nummer}\n" + "x" * groesse + "\n\n")
    return kopf + "".join(eintraege)


def _aktive_teile(verzeichnis):
    """Teile der Familie ``log`` in Reihenfolge (``log.md``, ``log-2.md`` …)."""

    def nummer(pfad):
        return int(pfad.stem.split("-")[1]) if "-" in pfad.stem else 1

    return sorted(verzeichnis.glob("log*.md"), key=nummer)


def test_splitte_grosse_datei_in_aktive_teile(tmp_path):
    pfad = tmp_path / "log.md"
    text = _log_mit_eintraegen(40)
    pfad.write_text(text, encoding="utf-8")
    assert len(text.encode("utf-8")) > log_rotation.HARTE_GRENZE_BYTES

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is True
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    # Alle Teile aktiv, keiner unter archiv/, jeder ≤ harte Grenze.
    assert all(teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES for teil in teile)
    assert not (tmp_path / "archiv").exists()
    # Verlustfrei: Bytes gesamt und Eintragszahl (Zählprobe aktiv vorher = nachher).
    assert sum(teil.stat().st_size for teil in teile) == len(text.encode("utf-8"))
    assert log_rotation.zaehle_eintraege(text) == 40
    assert sum(
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in teile
    ) == 40
    assert bericht["eintraege_vorher"] == bericht["eintraege_nachher"] == 40
    # Kopf nur in Teil 1, Fortsetzungen beginnen an Eintragsgrenzen.
    assert teile[0].read_text(encoding="utf-8").startswith("# Projekt-Log\n")
    for teil in teile[1:]:
        inhalt = teil.read_text(encoding="utf-8")
        assert "# Projekt-Log" not in inhalt
        assert inhalt.startswith("## ")
    # Teil 1 = neuester Inhalt, über alle Teile absteigend sortiert.
    daten = []
    for teil in teile:
        _, abschnitte = log_rotation.zerlege_log(teil.read_text(encoding="utf-8"))
        daten.extend(abschnitt["datum"] for abschnitt in abschnitte)
    assert daten == sorted(daten, reverse=True)
    assert daten[0] == (date(2026, 1, 1) + timedelta(days=39)).isoformat()

    # Zweiter Lauf ist ein No-op: kein Schreiben, mtime bleibt.
    stand = {teil: (teil.read_bytes(), teil.stat().st_mtime_ns) for teil in teile}
    zweiter = log_rotation.splitte(pfad)
    assert zweiter["geschrieben"] is False
    assert zweiter["fehler"] == []
    assert {
        teil: (teil.read_bytes(), teil.stat().st_mtime_ns)
        for teil in _aktive_teile(tmp_path)
    } == stand


def test_splitte_kleine_datei_ist_noop(tmp_path):
    pfad = tmp_path / "log.md"
    pfad.write_text("# Projekt-Log\n\n## 2026-12-13\n- klein\n", encoding="utf-8")
    vorher = pfad.stat().st_mtime_ns

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False
    assert bericht["zaehlprobe_ok"] is True
    assert pfad.stat().st_mtime_ns == vorher
    assert bericht["teile"] == []


def test_splitte_einzeleintrag_ueber_grenze_ohne_schreiben(tmp_path):
    pfad = tmp_path / "log.md"
    text = (
        "# Projekt-Log\n\n## 2026-12-13\n"
        + "x" * (log_rotation.HARTE_GRENZE_BYTES + 1)
        + "\n"
    )
    pfad.write_text(text, encoding="utf-8")
    vorher = pfad.read_bytes()

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"]
    assert bericht["geschrieben"] is False
    assert pfad.read_bytes() == vorher
    assert _aktive_teile(tmp_path) == [pfad]


def test_splitte_von_fortsetzung_aus_und_entfernt_verwaiste(tmp_path):
    # Teil 1 liegt über der harten Grenze; Teil 2 wiederholt einen Eintrag
    # (Kreuz-Dedup), Teil 3 rutscht beim Neupacken in Teil 2 und wird überzählig.
    gross = "x" * 200000
    (tmp_path / "log.md").write_text(
        "# Projekt-Log\n\n"
        "## 2026-12-13\n- A\n" + gross + "\n\n"
        "## 2026-12-12\n- B\n" + gross + "\n\n",
        encoding="utf-8",
    )
    (tmp_path / "log-2.md").write_text(
        "## 2026-12-12\n- B\n" + gross + "\n\n", encoding="utf-8"
    )
    (tmp_path / "log-3.md").write_text("## 2026-11-01\n- C\n", encoding="utf-8")
    fremd = tmp_path / "notizen.md"
    fremd.write_text("bleibt\n", encoding="utf-8")

    bericht = log_rotation.splitte(tmp_path / "log-2.md")

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is True
    assert bericht["verworfen"] == 1
    assert bericht["zaehlprobe_ok"] is True
    # Nach dem Neupacken passen die Einträge in zwei Teile → Teil 3 entfällt.
    assert [teil.name for teil in _aktive_teile(tmp_path)] == ["log.md", "log-2.md"]
    assert {eintrag["datei"] for eintrag in bericht["entfernt"]} == {
        str(tmp_path / "log-3.md")
    }
    inhalt = "".join(teil.read_text(encoding="utf-8") for teil in _aktive_teile(tmp_path))
    assert inhalt.count("## 2026-12-12") == 1  # Kreuz-Dedup, nicht doppelt
    assert [zeile for zeile in inhalt.splitlines() if zeile.startswith("## ")] == [
        "## 2026-12-13",
        "## 2026-12-12",
        "## 2026-11-01",
    ]
    assert fremd.read_text(encoding="utf-8") == "bleibt\n"  # Fremddatei bleibt


def test_splitte_crlf_bleibt_byte_identisch(tmp_path):
    pfad = tmp_path / "log.md"
    eintraege = []
    for nummer in range(40):
        datum = (date(2026, 1, 1) + timedelta(days=nummer)).isoformat()
        eintraege.append(
            f"## {datum}\r\n- Eintrag {nummer}\r\n" + "x" * 8000 + "\r\n"
        )
    text = "# Projekt-Log\r\n\r\n" + "".join(eintraege)
    pfad.write_bytes(text.encode("utf-8"))

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    assert all(teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES for teil in teile)
    # Je Eintragsgrenze kommt ein CRLF-Blocktrenner hinzu (M3); die
    # Abschnittstexte selbst bleiben byte-identisch.
    assert sum(teil.stat().st_size for teil in teile) >= len(text.encode("utf-8"))
    assert _multiset(
        abschnitt
        for teil in teile
        for abschnitt in _abschnittstexte(teil.read_text(encoding="utf-8"))
    ) == _multiset(eintrag.replace("\r\n", "\n") for eintrag in eintraege)
    for teil in teile:
        roh = teil.read_bytes()
        assert b"\r\n" in roh
        assert b"\n" not in roh.replace(b"\r\n", b"")  # kein nacktes LF


def test_splitte_ohne_finalen_zeilenumbruch_bleibt_idempotent(tmp_path):
    pfad = tmp_path / "log.md"
    # Letzter Eintrag (jüngstes Datum) ohne finalen Umbruch – nach der Sortierung
    # steht er vorn und braucht einen Trenner vor dem nächsten Eintrag.
    pfad.write_text(_log_mit_eintraegen(40).rstrip("\n"), encoding="utf-8")

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    assert sum(
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in teile
    ) == 40
    assert log_rotation.splitte(pfad)["geschrieben"] is False


def test_splitte_nutzt_injizierten_schreiber(tmp_path):
    pfad = tmp_path / "log.md"
    pfad.write_text(_log_mit_eintraegen(40), encoding="utf-8")
    aufrufe = []

    def schreibe(ziel, inhalt):
        aufrufe.append((ziel, inhalt))

    bericht = log_rotation.splitte(pfad, schreibe=schreibe)

    assert bericht["geschrieben"] is True
    # Teile von hinten nach vorn schreiben, die aktive Datei zuletzt (P4).
    assert [ziel for ziel, _ in aufrufe] == [
        teil["datei"] for teil in reversed(bericht["teile"])
    ]
    assert aufrufe[-1][0] == str(pfad)
    assert len(aufrufe) > 1
    assert all(
        len(inhalt.encode("utf-8")) <= log_rotation.HARTE_GRENZE_BYTES
        for _, inhalt in aufrufe
    )
    # Der injizierte Schreiber ersetzt das Schreiben: die echte Datei bleibt groß.
    assert pfad.stat().st_size > log_rotation.HARTE_GRENZE_BYTES


# --- P1-Härtungen aus dem Review --------------------------------------------


@pytest.mark.parametrize("zaun", ["```", "~~~"])
def test_zaun_block_ist_keine_eintragsgrenze(zaun):
    text = (
        "## 2026-12-01: A\n"
        "Beispiel:\n"
        f"{zaun}markdown\n"
        "## 2026-01-01\n"
        f"{zaun}\n"
        "## 2026-12-02: B\n"
    )

    _, abschnitte = log_rotation.zerlege_log(text)

    assert [a["datum"] for a in abschnitte] == ["2026-12-01", "2026-12-02"]
    assert "## 2026-01-01" in abschnitte[0]["text"]


def test_ungueltiges_iso_datum_ist_abschnittstext():
    text = (
        "## 2026-12-01: A\n"
        "Text\n"
        "## 2026-99-99\n"
        "Beispiel\n"
        "## 2026-02-30\n"
        "## 2026-12-02: B\n"
    )

    _, abschnitte = log_rotation.zerlege_log(text)

    assert [a["datum"] for a in abschnitte] == ["2026-12-01", "2026-12-02"]
    assert "## 2026-99-99" in abschnitte[0]["text"]
    assert "## 2026-02-30" in abschnitte[0]["text"]
    assert log_rotation.zaehle_eintraege(text) == 2


def test_notizen_h2_bleibt_im_vorgaengerabschnitt():
    text = "## 2026-12-01: A\nInhalt\n## Notizen\n- bleibt\n## 2026-12-02: B\n"

    _, abschnitte = log_rotation.zerlege_log(text)

    assert abschnitte[0]["text"] == "## 2026-12-01: A\nInhalt\n## Notizen\n- bleibt\n"


def test_stichtag_filter_ungueltig_wirft_valueerror():
    _, abschnitte = log_rotation.zerlege_log(ENTSCHEIDUNGEN)

    with pytest.raises(ValueError):
        log_rotation.stichtag_filter(abschnitte, "2026-13-01")


def test_stichtag_filter_erhaelt_gemischte_dateireihenfolge():
    abschnitte = [
        {"monat": "2026-12", "datum": "2026-12-13", "text": "## 2026-12-13\n"},
        {"monat": "2026-11", "datum": "2026-11-14", "text": "## 2026-11-14\n"},
        {"monat": "2026-12", "datum": "2026-12-01", "text": "## 2026-12-01\n"},
    ]

    gefiltert = log_rotation.stichtag_filter(abschnitte, "2026-12-01")

    assert [a["datum"] for a in gefiltert] == ["2026-11-14", "2026-12-01"]


# --- Rücklauf Review P2: Fehlerpfade, CRLF-Trenner, Inline-Code, Kollision ---


def test_abweichender_kopf_in_fortsetzung_ohne_schreiben(tmp_path):
    teil1 = tmp_path / "log.md"
    teil2 = tmp_path / "log-2.md"
    teil1.write_text(
        "# Projekt-Log\n\n## 2026-12-12\n- A\n", encoding="utf-8"
    )
    teil2.write_text(
        "# ANDERER Kopf\n\n## 2026-12-13\n- B\n", encoding="utf-8"
    )
    vorher = {teil1: teil1.read_bytes(), teil2: teil2.read_bytes()}

    bericht = log_rotation.splitte(teil1)

    assert bericht["fehler"]
    assert bericht["geschrieben"] is False
    assert teil2.exists()
    assert {teil1: teil1.read_bytes(), teil2: teil2.read_bytes()} == vorher


def test_splitte_crlf_trenner_bei_fehlendem_umbruch(tmp_path):
    pfad = tmp_path / "log.md"
    eintraege = []
    for nummer in range(40):
        datum = (date(2026, 1, 1) + timedelta(days=nummer)).isoformat()
        eintraege.append(
            f"## {datum}\r\n- Eintrag {nummer}\r\n" + "x" * 8000 + "\r\n"
        )
    # Letzter (jüngster) Eintrag ohne finalen Umbruch: nach der Sortierung steht
    # er vorn und braucht einen Trenner – der muss CRLF sein.
    text = ("# Projekt-Log\r\n\r\n" + "".join(eintraege))[:-2]
    pfad.write_bytes(text.encode("utf-8"))

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    assert all(teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES for teil in teile)
    for teil in teile:
        roh = teil.read_bytes()
        assert b"\r\n" in roh
        assert b"\n" not in roh.replace(b"\r\n", b"")  # kein nacktes LF
    assert log_rotation.splitte(pfad)["geschrieben"] is False


def test_inline_code_oeffnet_keinen_zaun():
    text = (
        "## 2026-12-01: A\n"
        "```code```\n"
        "## 2026-12-02: B\n"
    )

    _, abschnitte = log_rotation.zerlege_log(text)

    assert [a["datum"] for a in abschnitte] == ["2026-12-01", "2026-12-02"]


def test_familie_kollision_ist_fehler(tmp_path):
    (tmp_path / "log.md").write_text(
        "# Log\n\n## 2026-12-01\n- A\n", encoding="utf-8"
    )
    (tmp_path / "log-2.md").write_text("## 2026-12-02\n- B\n", encoding="utf-8")
    (tmp_path / "log-02.md").write_text("## 2026-12-03\n- C\n", encoding="utf-8")

    bericht = log_rotation.splitte(tmp_path / "log.md")

    assert any("doppelt" in fehler for fehler in bericht["fehler"])
    assert bericht["geschrieben"] is False
    assert (tmp_path / "log-2.md").exists()
    assert (tmp_path / "log-02.md").exists()


# --- P3: Archivieren nach Stichtag -----------------------------------------


def _eintrag(datum, groesse=8000):
    return f"## {datum}\n- Eintrag\n" + "x" * groesse + "\n\n"


def _stand(verzeichnis):
    return {
        pfad: (pfad.read_bytes(), pfad.stat().st_mtime_ns)
        for pfad in verzeichnis.rglob("*")
        if pfad.is_file()
    }


def test_t1_archiviere_entscheidungen_november(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is True
    assert bericht["trockenlauf"] is False
    assert bericht["stichtag"] == "2026-11-30"
    assert bericht["migriert"] == 1
    assert bericht["zaehlprobe_ok"] is True
    assert bericht["eintraege_vorher"]["gesamt"] == 2
    assert bericht["eintraege_nachher"]["gesamt"] == 2
    archiv_datei = archiv / "log-2026-11.md"
    assert archiv_datei.exists()
    assert [
        a["datum"]
        for a in log_rotation.zerlege_log(
            archiv_datei.read_text(encoding="utf-8")
        )[1]
    ] == ["2026-11-14"]
    aktiv = log.read_text(encoding="utf-8")
    assert aktiv.startswith("# Entscheidungslog")
    assert [a["datum"] for a in log_rotation.zerlege_log(aktiv)[1]] == ["2026-12-13"]
    # Zweiter Lauf mit gleichem Stichtag: No-op, Gesamtbestand konstant.
    stand = _stand(tmp_path)
    zweiter = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)
    assert zweiter["geschrieben"] is False
    assert zweiter["fehler"] == []
    assert _stand(tmp_path) == stand


def test_t1b_archiviere_stichtag_im_laufenden_monat(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(
        "# Entscheidungslog\n\n"
        "## 2026-11-14: Nov\n- A\n\n"
        "## 2026-12-13: Dez frueh\n- B\n\n"
        "## 2026-12-14: Dez spaet\n- C\n",
        encoding="utf-8",
    )
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-12-13", trockenlauf=False)

    assert bericht["fehler"] == []
    assert bericht["zaehlprobe_ok"] is True
    assert bericht["eintraege_vorher"]["gesamt"] == 3
    assert bericht["eintraege_nachher"]["gesamt"] == 3
    assert [
        a["datum"]
        for a in log_rotation.zerlege_log(
            (archiv / "log-2026-11.md").read_text(encoding="utf-8")
        )[1]
    ] == ["2026-11-14"]
    assert [
        a["datum"]
        for a in log_rotation.zerlege_log(
            (archiv / "log-2026-12.md").read_text(encoding="utf-8")
        )[1]
    ] == ["2026-12-13"]
    assert [
        a["datum"]
        for a in log_rotation.zerlege_log(log.read_text(encoding="utf-8"))[1]
    ] == ["2026-12-14"]


def test_t2_archiviere_projekt_log(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(PROJEKT_LOG, encoding="utf-8")

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-11-30", trockenlauf=False
    )

    assert bericht["fehler"] == []
    archiv_datei = tmp_path / "archiv" / "log-2026-11.md"
    assert archiv_datei.read_text(encoding="utf-8") == (
        "## 2026-11-15\n- 2026-11-15T10:00:00+00:00 Erster Eintrag\n\n"
    )
    assert log.read_text(encoding="utf-8") == (
        "# Projekt-Log\n\n"
        "## 2026-12-12\n- 2026-12-12T09:00:00+00:00 Zweiter Eintrag\n"
    )


def test_t4_archiviere_ohne_treffer_leer_und_fehlend(tmp_path):
    log = tmp_path / "log.md"
    archiv = tmp_path / "archiv"

    # Kein Treffer ≤ Stichtag.
    log.write_text("# Log\n\n## 2026-12-13\n- spaet\n", encoding="utf-8")
    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)
    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False
    assert bericht["migriert"] == 0
    assert not archiv.exists()

    # Leere Datei.
    log.write_text("", encoding="utf-8")
    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)
    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False

    # Fehlende Datei: nichts zu tun, kein Fehler.
    bericht = log_rotation.archiviere(
        tmp_path / "fehlt.md", archiv, "2026-11-30", trockenlauf=False
    )
    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False


def test_t5b_archiv_wird_fortgeschrieben_und_dedupliziert(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"
    archiv.mkdir()
    _, abschnitte = log_rotation.zerlege_log(ENTSCHEIDUNGEN)
    alt = (
        "# Archiv Entscheidungen\n\n"
        "## 2026-11-01: Alt\n- **Entscheidung:** X\n\n"
        + abschnitte[0]["text"]  # 11-14 liegt schon im Archiv
    )
    (archiv / "log-2026-11.md").write_text(alt, encoding="utf-8")

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    assert bericht["migriert"] == 1
    assert bericht["duplikate"] == 1
    assert bericht["zaehlprobe_ok"] is True
    inhalt = (archiv / "log-2026-11.md").read_text(encoding="utf-8")
    assert inhalt.startswith("# Archiv Entscheidungen")  # Kopf fortgeschrieben
    assert [
        a["datum"] for a in log_rotation.zerlege_log(inhalt)[1]
    ] == ["2026-11-14", "2026-11-01"]
    assert inhalt.count("## 2026-11-14") == 1


def test_archiviere_trockenlauf_schreibt_nichts(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"
    stand = _stand(tmp_path)

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30")

    assert bericht["trockenlauf"] is True
    assert bericht["geschrieben"] is False
    assert bericht["fehler"] == []
    assert bericht["migriert"] == 1
    assert not archiv.exists()
    assert _stand(tmp_path) == stand
    assert [eintrag["monat"] for eintrag in bericht["archive"]] == ["2026-11"]
    geplant = bericht["archive"][0]["teile"][0]
    assert geplant["datei"] == str(archiv / "log-2026-11.md")
    assert geplant["bytes_vorher"] == 0
    assert geplant["bytes_nachher"] > 0
    assert geplant["eintraege"] == 1


def test_archiv_fortsetzung_und_aktive_neuverteilung(tmp_path):
    log = tmp_path / "log.md"
    nov = "".join(_eintrag(f"2026-11-{tag:02d}", groesse=40000) for tag in range(1, 11))
    dez = "".join(_eintrag(f"2026-12-{tag:02d}", groesse=40000) for tag in range(1, 11))
    log.write_text("# Projekt-Log\n\n" + nov + dez, encoding="utf-8")
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    aktiv_teile = _aktive_teile(tmp_path)
    assert [teil.name for teil in aktiv_teile] == ["log.md", "log-2.md"]
    archiv_teile = [
        archiv / "log-2026-11.md",
        archiv / "log-2026-11-2.md",
    ]
    assert all(teil.exists() for teil in archiv_teile)
    assert all(
        teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES
        for teil in aktiv_teile + archiv_teile
    )
    assert sum(
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in aktiv_teile + archiv_teile
    ) == 20
    assert log_rotation.archiviere(
        log, archiv, "2026-11-30", trockenlauf=False
    )["geschrieben"] is False


def test_archiviere_kopfkonflikt_schreibt_nichts(tmp_path):
    (tmp_path / "log.md").write_text(
        "# Projekt-Log\n\n## 2026-12-12\n- A\n", encoding="utf-8"
    )
    (tmp_path / "log-2.md").write_text(
        "# ANDERER Kopf\n\n## 2026-11-12\n- B\n", encoding="utf-8"
    )
    stand = _stand(tmp_path)

    bericht = log_rotation.archiviere(
        tmp_path / "log.md", tmp_path / "archiv", "2026-11-30", trockenlauf=False
    )

    assert bericht["fehler"]
    assert bericht["geschrieben"] is False
    assert not (tmp_path / "archiv").exists()
    assert _stand(tmp_path) == stand


def test_archiviere_archiv_kopfkonflikt_schreibt_nichts(tmp_path):
    (tmp_path / "log.md").write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"
    archiv.mkdir()
    (archiv / "log-2026-11.md").write_text(
        "# Kopf A\n\n## 2026-11-01: Alt\n", encoding="utf-8"
    )
    (archiv / "log-2026-11-2.md").write_text(
        "# Kopf B\n\n## 2026-11-02: Alt2\n", encoding="utf-8"
    )
    stand = _stand(tmp_path)

    bericht = log_rotation.archiviere(
        tmp_path / "log.md", archiv, "2026-11-30", trockenlauf=False
    )

    assert bericht["fehler"]
    assert bericht["geschrieben"] is False
    assert _stand(tmp_path) == stand


def test_archiviere_ungueltiger_stichtag_wirft_valueerror(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")

    with pytest.raises(ValueError):
        log_rotation.archiviere(log, tmp_path / "archiv", "2026-13-01", trockenlauf=False)


def test_archiviere_nutzt_injizierten_schreiber(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    aufrufe = []

    def schreibe(ziel, inhalt):
        aufrufe.append((ziel, inhalt))

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-11-30", trockenlauf=False, schreibe=schreibe
    )

    assert bericht["geschrieben"] is True
    assert {ziel for ziel, _ in aufrufe} == {
        str(log),
        str(tmp_path / "archiv" / "log-2026-11.md"),
    }
    assert all(
        len(inhalt.encode("utf-8")) <= log_rotation.HARTE_GRENZE_BYTES
        for _, inhalt in aufrufe
    )
    # Der injizierte Schreiber ersetzt das Schreiben: echte Dateien unverändert.
    assert log.read_text(encoding="utf-8") == ENTSCHEIDUNGEN
    assert not (tmp_path / "archiv").exists()


# --- Rücklauf Tester/Reviewer: Schreibgates, Datenverlust, Blocktrenner ------


def _multiset(texte):
    """Vergleichsform für Abschnittstexte: Multiset ohne abschließende Umbrüche."""
    return Counter(text.rstrip("\r\n") for text in texte)


def _abschnittstexte(text):
    return [abschnitt["text"] for abschnitt in log_rotation.zerlege_log(text)[1]]


def _familie_ueber_grenze(verzeichnis, anzahl=3, groesse=110000):
    """Aufsteigend sortierte Familie knapp über der harten Grenze schreiben."""
    text = _log_mit_eintraegen(anzahl, groesse=groesse)
    (verzeichnis / "log.md").write_text(text, encoding="utf-8")
    assert len(text.encode("utf-8")) > log_rotation.HARTE_GRENZE_BYTES
    return text


def test_schreiben_erhaelt_dateirechte(tmp_path):
    pfad = tmp_path / "log.md"
    pfad.write_text(_log_mit_eintraegen(40), encoding="utf-8")
    os.chmod(pfad, 0o644)

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    assert stat.S_IMODE(pfad.stat().st_mode) == 0o644


def test_splitte_kleine_aufsteigende_datei_bleibt_byte_identisch(tmp_path):
    pfad = tmp_path / "log.md"
    text = (
        "# Projekt-Log\n\n"
        "## 2026-11-15\n- Erster Eintrag\n\n"
        "## 2026-12-12\n- Zweiter Eintrag\n"
    )
    pfad.write_bytes(text.encode("utf-8"))
    stand = _stand(tmp_path)

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False
    assert bericht["zaehlprobe_ok"] is True
    assert _stand(tmp_path) == stand
    assert pfad.read_bytes() == text.encode("utf-8")


def test_archiviere_ohne_treffer_aktive_datei_byte_identisch(tmp_path):
    log = tmp_path / "log.md"
    text = (
        "# Projekt-Log\n\n"
        "## 2026-11-15\n- Erster Eintrag\n\n"
        "## 2026-12-12\n- Zweiter Eintrag\n"
    )
    log.write_bytes(text.encode("utf-8"))
    stand = _stand(tmp_path)

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-10-31", trockenlauf=False
    )

    assert bericht["fehler"] == []
    assert bericht["migriert"] == 0
    assert bericht["geschrieben"] is False
    assert _stand(tmp_path) == stand
    assert log.read_bytes() == text.encode("utf-8")
    assert not (tmp_path / "archiv").exists()


def test_splitte_erhaelt_textgleiche_eintraege(tmp_path):
    pfad = tmp_path / "log.md"
    doppelt = "## 2026-11-05\n- Gleicher Eintrag\n" + "x" * 160000 + "\n\n"
    pfad.write_text("# Projekt-Log\n\n" + doppelt + doppelt, encoding="utf-8")

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    assert bericht["zaehlprobe_ok"] is True
    assert bericht["eintraege_vorher"] == bericht["eintraege_nachher"] == 2
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    assert [
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in teile
    ] == [1, 1]


def test_archiviere_erhaelt_textgleiche_eintraege(tmp_path):
    log = tmp_path / "log.md"
    doppelt = "## 2026-11-05: Gleiche Entscheidung\n- **Entscheidung:** X\n\n"
    log.write_text(
        "# Entscheidungslog\n\n" + doppelt + doppelt + "## 2026-12-01: Neu\n- Y\n",
        encoding="utf-8",
    )
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    assert bericht["migriert"] == 2
    assert bericht["duplikate"] == 0
    assert bericht["zaehlprobe_ok"] is True
    inhalt = (archiv / "log-2026-11.md").read_text(encoding="utf-8")
    assert inhalt.count("## 2026-11-05") == 2


def test_familie_liest_archivnamen_nicht_als_fortsetzung(tmp_path):
    (tmp_path / "log.md").write_text(
        "# Projekt-Log\n\n## 2026-12-12\n- A\n", encoding="utf-8"
    )
    (tmp_path / "log-2026-11.md").write_text("## 2026-11-01\n- B\n", encoding="utf-8")

    basis, teile, fehler = log_rotation._familie(tmp_path / "log-2026-11.md")

    assert fehler == []
    assert basis == tmp_path / "log-2026-11.md"
    assert teile == [tmp_path / "log-2026-11.md"]


def test_splitte_zaehlprobe_meldet_verlust_laut(tmp_path, monkeypatch):
    pfad = tmp_path / "log.md"
    pfad.write_text(_log_mit_eintraegen(40), encoding="utf-8")
    vorher = pfad.read_bytes()
    echt = log_rotation._fuehre_zusammen

    def ohne_letzten(teil_dateien, texte):
        kopf, abschnitte, anzahl, verworfen, fehler = echt(teil_dateien, texte)
        return kopf, abschnitte[:-1], anzahl, verworfen, fehler

    monkeypatch.setattr(log_rotation, "_fuehre_zusammen", ohne_letzten)

    bericht = log_rotation.splitte(pfad)

    assert bericht["zaehlprobe_ok"] is False
    assert any("Zählprobe" in fehler for fehler in bericht["fehler"])
    assert bericht["geschrieben"] is False
    assert pfad.read_bytes() == vorher


def test_archiviere_zaehlprobe_meldet_verlust_laut(tmp_path, monkeypatch):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    vorher = log.read_bytes()
    # Fehlerinjektion: der zu archivierende Eintrag geht auf dem Weg verloren.
    monkeypatch.setattr(log_rotation, "gruppiere_nach_monat", lambda abschnitte: {})

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-11-30", trockenlauf=False
    )

    assert bericht["zaehlprobe_ok"] is False
    assert any("Zählprobe" in fehler for fehler in bericht["fehler"])
    assert bericht["geschrieben"] is False
    assert log.read_bytes() == vorher
    assert not (tmp_path / "archiv").exists()


def test_leerzeile_vor_jeder_h2_nach_split(tmp_path):
    pfad = tmp_path / "log.md"
    # Einträge enden ohne Leerzeile: nach der Sortierung muss zwischen ihnen ein
    # Leerzeilen-Blocktrenner stehen, sonst klebt die H2 am Vorgänger.
    eins = "## 2026-11-01\n- Eintrag A\n" + "x" * 110000 + "\n"
    zwei = "## 2026-12-01\n- Eintrag B\n" + "y" * 110000 + "\n"
    drei = "## 2026-12-15\n- Eintrag C\n" + "z" * 110000 + "\n"
    pfad.write_text("# Projekt-Log\n\n" + eins + zwei + drei, encoding="utf-8")

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"] == []
    teile = _aktive_teile(tmp_path)
    assert len(teile) > 1
    for teil in teile:
        zeilen = teil.read_text(encoding="utf-8").splitlines()
        for nummer, zeile in enumerate(zeilen):
            if zeile.startswith("## ") and nummer:
                assert zeilen[nummer - 1] == ""
    assert _multiset(
        abschnitt
        for teil in teile
        for abschnitt in _abschnittstexte(teil.read_text(encoding="utf-8"))
    ) == _multiset([eins, zwei, drei])


def test_leerzeile_vor_jeder_h2_im_archiv(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(
        "# Projekt-Log\n\n"
        "## 2026-11-05\n- A\n"
        "## 2026-11-06\n- B\n"
        "## 2026-12-05\n- C\n",
        encoding="utf-8",
    )
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    assert (archiv / "log-2026-11.md").read_text(encoding="utf-8") == (
        "## 2026-11-06\n- B\n\n## 2026-11-05\n- A\n"
    )
    assert log.read_text(encoding="utf-8") == (
        "# Projekt-Log\n\n## 2026-12-05\n- C\n"
    )


def test_t8_schreibfehler_aktive_datei_byte_identisch(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"
    aufrufe = []

    def schreibe(ziel, inhalt):
        aufrufe.append(Path(ziel))
        if Path(ziel) == log:
            raise OSError("Platte voll")
        Path(ziel).parent.mkdir(parents=True, exist_ok=True)
        Path(ziel).write_text(inhalt, encoding="utf-8", newline="")

    bericht = log_rotation.archiviere(
        log, archiv, "2026-11-30", trockenlauf=False, schreibe=schreibe
    )

    assert bericht["fehler"]
    assert any("Schreiben fehlgeschlagen" in fehler for fehler in bericht["fehler"])
    assert log.read_text(encoding="utf-8") == ENTSCHEIDUNGEN
    # Die aktive Datei wird zuletzt geschrieben: der Fehler trifft sie als letzte.
    assert aufrufe[-1] == log

    # Wiederholung nach dem Teilfehler: kein Duplikat, kein Verlust.
    zweiter = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)
    assert zweiter["fehler"] == []
    assert zweiter["zaehlprobe_ok"] is True
    assert zweiter["duplikate"] == 1
    inhalt_archiv = (archiv / "log-2026-11.md").read_text(encoding="utf-8")
    assert inhalt_archiv.count("## 2026-11-14") == 1
    assert sum(
        log_rotation.zaehle_eintraege(inhalt)
        for inhalt in (
            inhalt_archiv,
            log.read_text(encoding="utf-8"),
        )
    ) == 2


def test_t5c_archiv_schreibfehler_aktiv_unveraendert_und_wiederholbar(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")
    archiv = tmp_path / "archiv"
    vorher = log.read_bytes()

    def schreibe(ziel, inhalt):
        raise OSError("Archiv gesperrt")

    bericht = log_rotation.archiviere(
        log, archiv, "2026-11-30", trockenlauf=False, schreibe=schreibe
    )

    assert bericht["fehler"]
    assert log.read_bytes() == vorher
    assert not archiv.exists()

    # Wiederholung mit dem Default-Writer: kein Duplikat, kein Verlust.
    zweiter = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)
    assert zweiter["fehler"] == []
    assert zweiter["zaehlprobe_ok"] is True
    inhalt_archiv = (archiv / "log-2026-11.md").read_text(encoding="utf-8")
    assert inhalt_archiv.count("## 2026-11-14") == 1
    assert [
        a["datum"] for a in log_rotation.zerlege_log(inhalt_archiv)[1]
    ] == ["2026-11-14"]
    assert [
        a["datum"]
        for a in log_rotation.zerlege_log(log.read_text(encoding="utf-8"))[1]
    ] == ["2026-12-13"]


def _familie_mit_verwaistem_teil(verzeichnis):
    """Drei Teile, von denen beim Neupacken nur zwei übrig bleiben.

    ``log.md`` liegt mit zwei großen Einträgen über der harten Grenze (Split-
    Auslöser); ``log-2.md`` wiederholt einen Eintrag (Kreuz-Dedup) und
    ``log-3.md`` rutscht in Teil 2 – wird damit überzählig.
    """
    gross = "x" * 200000
    (verzeichnis / "log.md").write_text(
        "# Projekt-Log\n\n"
        "## 2026-12-13\n- A\n" + gross + "\n\n"
        "## 2026-12-12\n- B\n" + gross + "\n\n",
        encoding="utf-8",
    )
    (verzeichnis / "log-2.md").write_text(
        "## 2026-12-12\n- B\n" + gross + "\n\n", encoding="utf-8"
    )
    (verzeichnis / "log-3.md").write_text("## 2026-11-01\n- C\n", encoding="utf-8")


def test_injizierter_schreiber_loescht_keine_dateien(tmp_path):
    _familie_mit_verwaistem_teil(tmp_path)
    stand = _stand(tmp_path)

    bericht = log_rotation.splitte(
        tmp_path / "log.md", schreibe=lambda ziel, inhalt: None
    )

    assert bericht["fehler"] == []
    assert [eintrag["datei"] for eintrag in bericht["entfernen"]] == [
        str(tmp_path / "log-3.md")
    ]
    # Ohne injizierten Entferner wird keine echte Datei gelöscht.
    assert bericht["entfernt"] == []
    assert _stand(tmp_path) == stand


def test_injizierter_entferner_wird_genutzt(tmp_path):
    _familie_mit_verwaistem_teil(tmp_path)
    entfernt = []

    bericht = log_rotation.splitte(
        tmp_path / "log.md",
        schreibe=lambda ziel, inhalt: None,
        entferne=lambda pfad: entfernt.append(pfad),
    )

    assert entfernt == [eintrag["datei"] for eintrag in bericht["entfernen"]]
    assert entfernt == [str(tmp_path / "log-3.md")]
    assert bericht["entfernt"] == bericht["entfernen"]
    assert (tmp_path / "log-3.md").exists()


# --- P5: Vorwarnung und Hartgrenze (AK-4) -----------------------------------


def _datei_mit_groesse(pfad, groesse):
    """Logdatei mit genau ``groesse`` Bytes (ein datierter Eintrag plus Füllung)."""
    kopf = "# Projekt-Log\n\n## 2026-12-13\n- Eintrag\n"
    fuellung = groesse - len(kopf.encode("utf-8"))
    assert fuellung >= 0
    pfad.write_bytes(kopf.encode("utf-8") + b"x" * fuellung)
    return pfad


def test_kandidat_grenze_vorwarnung(tmp_path):
    exakt = _datei_mit_groesse(tmp_path / "log.md", log_rotation.VORWARNUNG_BYTES)
    assert log_rotation.kandidat(exakt) is None

    drueber = _datei_mit_groesse(
        tmp_path / "log-2.md", log_rotation.VORWARNUNG_BYTES + 1
    )
    assert log_rotation.kandidat(drueber) == {
        "datei": str(drueber),
        "bytes": log_rotation.VORWARNUNG_BYTES + 1,
        "eintraege": 1,
        "stufe": "vorwarnung",
    }


def test_kandidat_grenze_hartgrenze(tmp_path):
    exakt = _datei_mit_groesse(tmp_path / "log.md", log_rotation.HARTE_GRENZE_BYTES)
    assert log_rotation.kandidat(exakt)["stufe"] == "vorwarnung"

    drueber = _datei_mit_groesse(
        tmp_path / "log-2.md", log_rotation.HARTE_GRENZE_BYTES + 1
    )
    assert log_rotation.kandidat(drueber)["stufe"] == "hartgrenze"


def test_kandidat_meldet_archivteil(tmp_path):
    archiv = tmp_path / "archiv"
    archiv.mkdir()
    datei = _datei_mit_groesse(
        archiv / "log-2026-11.md", log_rotation.HARTE_GRENZE_BYTES + 1
    )

    bericht = log_rotation.kandidat(datei)

    assert bericht["stufe"] == "hartgrenze"
    assert bericht["datei"] == str(datei)
    assert bericht["bytes"] == log_rotation.HARTE_GRENZE_BYTES + 1


def test_kandidat_fehlende_datei_ist_none(tmp_path):
    assert log_rotation.kandidat(tmp_path / "fehlt.md") is None


# --- Rücklauf Review 2: Dedup je Teil, Roh-Zählprobe, Seams, Trigger --------


def test_splitte_erhaelt_textgleiche_eintraege_in_fortsetzung(tmp_path):
    gross = "x" * 200000
    (tmp_path / "log.md").write_text(
        "# Projekt-Log\n\n"
        "## 2026-12-13\n- A\n" + gross + "\n\n"
        "## 2026-12-12\n- B\n" + gross + "\n\n",
        encoding="utf-8",
    )
    doppelt = "## 2026-11-05\n- Gleicher Eintrag\n"
    (tmp_path / "log-2.md").write_text(doppelt + doppelt, encoding="utf-8")

    bericht = log_rotation.splitte(tmp_path / "log.md")

    assert bericht["fehler"] == []
    assert bericht["verworfen"] == 0
    assert bericht["zaehlprobe_ok"] is True
    teile = _aktive_teile(tmp_path)
    assert sum(
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in teile
    ) == 4
    inhalt = "".join(teil.read_text(encoding="utf-8") for teil in teile)
    assert inhalt.count("## 2026-11-05") == 2

    # Zweiter Lauf: No-op, beide Kopien bleiben erhalten.
    zweiter = log_rotation.splitte(tmp_path / "log.md")
    assert zweiter["geschrieben"] is False
    assert zweiter["zaehlprobe_ok"] is True
    inhalt = "".join(
        teil.read_text(encoding="utf-8") for teil in _aktive_teile(tmp_path)
    )
    assert inhalt.count("## 2026-11-05") == 2


def test_archiviere_erhaelt_textgleiche_eintraege_in_fortsetzung(tmp_path):
    (tmp_path / "log.md").write_text(
        "# Entscheidungslog\n\n## 2026-12-13: Dez\n- X\n", encoding="utf-8"
    )
    doppelt = "## 2026-11-05: Gleich\n- **Entscheidung:** Y\n\n"
    (tmp_path / "log-2.md").write_text(doppelt + doppelt, encoding="utf-8")
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(
        tmp_path / "log.md", archiv, "2026-11-30", trockenlauf=False
    )

    assert bericht["fehler"] == []
    assert bericht["verworfen"] == 0
    assert bericht["migriert"] == 2
    assert bericht["zaehlprobe_ok"] is True
    inhalt = (archiv / "log-2026-11.md").read_text(encoding="utf-8")
    assert inhalt.count("## 2026-11-05") == 2


def test_archiviere_zaehlt_kreuz_dedup_als_verworfen(tmp_path):
    (tmp_path / "log.md").write_text(
        "# Entscheidungslog\n\n## 2026-12-13: Dez\n- X\n", encoding="utf-8"
    )
    (tmp_path / "log-2.md").write_text(
        "## 2026-12-13: Dez\n- X\n\n## 2026-11-05: Nov\n- Y\n", encoding="utf-8"
    )
    log = tmp_path / "log.md"

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-11-30", trockenlauf=False
    )

    assert bericht["fehler"] == []
    assert bericht["verworfen"] == 1
    assert bericht["duplikate"] == 0
    assert bericht["entfallen"] == 1
    assert bericht["zaehlprobe_ok"] is True
    assert bericht["migriert"] == 1
    assert log.read_text(encoding="utf-8").count("## 2026-12-13") == 1


def test_splitte_zaehlprobe_fehler_verhindert_loeschen(tmp_path, monkeypatch):
    _familie_mit_verwaistem_teil(tmp_path)
    echt = log_rotation._fuehre_zusammen

    def ohne_letzten(teil_dateien, texte):
        kopf, abschnitte, anzahl, verworfen, fehler = echt(teil_dateien, texte)
        return kopf, abschnitte[:-1], anzahl, verworfen, fehler

    monkeypatch.setattr(log_rotation, "_fuehre_zusammen", ohne_letzten)

    bericht = log_rotation.splitte(tmp_path / "log.md")

    assert bericht["zaehlprobe_ok"] is False
    assert any("Zählprobe" in fehler for fehler in bericht["fehler"])
    assert bericht["geschrieben"] is False
    assert bericht["entfernt"] == []
    assert (tmp_path / "log-3.md").exists()


def test_splitte_teilfehler_und_wiederholung(tmp_path):
    pfad = tmp_path / "log.md"
    text = _log_mit_eintraegen(40)
    pfad.write_text(text, encoding="utf-8")

    def schreibe(ziel, inhalt):
        if Path(ziel) == pfad:
            raise OSError("aktive Datei gesperrt")
        Path(ziel).parent.mkdir(parents=True, exist_ok=True)
        Path(ziel).write_text(inhalt, encoding="utf-8", newline="")

    bericht = log_rotation.splitte(pfad, schreibe=schreibe)

    assert bericht["fehler"]
    assert pfad.read_text(encoding="utf-8") == text  # aktive Datei unverändert

    # Wiederholung mit dem Default-Writer: kanonisch, ohne Duplikat/Verlust.
    zweiter = log_rotation.splitte(pfad)
    assert zweiter["fehler"] == []
    assert zweiter["zaehlprobe_ok"] is True
    teile = _aktive_teile(tmp_path)
    assert sum(
        log_rotation.zaehle_eintraege(teil.read_text(encoding="utf-8"))
        for teil in teile
    ) == 40
    assert all(teil.stat().st_size <= log_rotation.HARTE_GRENZE_BYTES for teil in teile)


def test_splitte_kopf_ueber_grenze_ohne_schreiben(tmp_path):
    pfad = tmp_path / "log.md"
    text = (
        "# Projekt-Log\n"
        + "x" * (log_rotation.HARTE_GRENZE_BYTES + 1)
        + "\n\n## 2026-12-13\n- A\n"
    )
    pfad.write_text(text, encoding="utf-8")
    vorher = pfad.read_bytes()

    bericht = log_rotation.splitte(pfad)

    assert any("Kopf" in fehler for fehler in bericht["fehler"])
    assert bericht["geschrieben"] is False
    assert pfad.read_bytes() == vorher
    assert _aktive_teile(tmp_path) == [pfad]


def test_splitte_familie_unter_grenze_je_teil_bleibt_noop(tmp_path):
    # Drei Teile à < 300 KiB: die Summe liegt darüber, der Auslöser ist aber
    # die einzelne Datei – also kein Umschreiben.
    gross = "x" * 100000
    (tmp_path / "log.md").write_text(
        "# Projekt-Log\n\n## 2026-12-13\n- A\n" + gross + "\n\n"
        "## 2026-12-12\n- B\n" + gross + "\n\n",
        encoding="utf-8",
    )
    (tmp_path / "log-2.md").write_text(
        "## 2026-11-05\n- C\n" + "y" * 150000 + "\n\n", encoding="utf-8"
    )
    stand = _stand(tmp_path)

    bericht = log_rotation.splitte(tmp_path / "log.md")

    assert bericht["fehler"] == []
    assert bericht["geschrieben"] is False
    assert bericht["zaehlprobe_ok"] is True
    assert _stand(tmp_path) == stand


def test_archiviere_crlf_bleibt_byte_identisch(tmp_path):
    log = tmp_path / "log.md"
    log.write_bytes(
        (
            "# Projekt-Log\r\n\r\n"
            "## 2026-11-05\r\n- A\r\n\r\n"
            "## 2026-12-05\r\n- B\r\n"
        ).encode("utf-8")
    )
    archiv = tmp_path / "archiv"

    bericht = log_rotation.archiviere(log, archiv, "2026-11-30", trockenlauf=False)

    assert bericht["fehler"] == []
    assert (archiv / "log-2026-11.md").read_bytes() == (
        b"## 2026-11-05\r\n- A\r\n\r\n"
    )
    assert log.read_bytes() == b"# Projekt-Log\r\n\r\n## 2026-12-05\r\n- B\r\n"


def test_injizierter_schreiber_valueerror_wird_gemeldet(tmp_path):
    log = tmp_path / "log.md"
    log.write_text(ENTSCHEIDUNGEN, encoding="utf-8")

    def schreibe(ziel, inhalt):
        raise ValueError("kaputte Injektion")

    bericht = log_rotation.archiviere(
        log, tmp_path / "archiv", "2026-11-30", trockenlauf=False, schreibe=schreibe
    )

    assert bericht["fehler"]
    assert "Schreiben fehlgeschlagen" in bericht["fehler"][0]
    assert bericht["geschrieben"] is False
    assert log.read_text(encoding="utf-8") == ENTSCHEIDUNGEN


def test_schreibfehler_laesst_keine_temp_datei_zurueck(tmp_path, monkeypatch):
    pfad = tmp_path / "log.md"
    pfad.write_text(_log_mit_eintraegen(40), encoding="utf-8")
    stand = _stand(tmp_path)

    def kein_replace(quelle, ziel):
        raise OSError("replace gesperrt")

    monkeypatch.setattr(os, "replace", kein_replace)

    bericht = log_rotation.splitte(pfad)

    assert bericht["fehler"]
    assert list(tmp_path.rglob("*.tmp")) == []
    assert _stand(tmp_path) == stand
