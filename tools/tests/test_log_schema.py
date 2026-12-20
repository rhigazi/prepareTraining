"""Tests für die Entscheidungslog-Schema-Prüfung (A58 P10).

Reine Textfunktionen auf Fixture-Strings: Überschrift, Pflichtfelder, Fallback,
Revision und Zählprobe. Es werden weder Dateien geschrieben noch Netze benutzt.
Die Verweis-Anker kommen aus ``log_rotation.erstelle_anker`` (A38-Spiegel),
damit Revisionstests genau die Links prüfen, die die App auflösen kann.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import log_rotation  # noqa: E402
import log_schema  # noqa: E402

AUFGABE = "[A58: Log-Archivierung](/aufgaben/a58-log-archivierung.md)"

FELDER = {
    "Aufgabe": AUFGABE,
    "Kontext": "Die Feinplanung P1–P13 lag vor.",
    "Entscheidung": "A58 wird in kleinen Paketen umgesetzt.",
    "Begründung": "Kleine Pakete bleiben einzeln prüfbar.",
    "Auswirkung": "Je Paket ein Toolsatz mit Test.",
}

ALT_DATUM = "2026-12-01"
ALT_TITEL = "Erste Fassung der Entscheidung"
NEU_DATUM = "2026-12-05"
NEU_TITEL = "Zweite Fassung der Entscheidung"


def _eintrag(datum, kernsatz, felder=None):
    """Baut einen Eintrag; ``None`` als Feldwert lässt das Feld weg."""
    auswahl = dict(FELDER)
    auswahl.update(felder or {})
    zeilen = [f"## {datum}: {kernsatz}", ""]
    zeilen += [f"- **{name}:** {wert}" for name, wert in auswahl.items() if wert is not None]
    return "\n".join(zeilen) + "\n"


def _verweis(text):
    """A38-Verweis auf eine Überschrift: ``[Datum: Kernsatz](#anker)``."""
    return f"[{text}](#{log_rotation.erstelle_anker(text)})"


ALT = _eintrag(ALT_DATUM, ALT_TITEL)
NEU = _eintrag(NEU_DATUM, NEU_TITEL, {"Ersetzt": _verweis(f"{ALT_DATUM}: {ALT_TITEL}")})
ALT_ERSETZT = ALT + f"\n- **Ersetzt durch:** {_verweis(f'{NEU_DATUM}: {NEU_TITEL}')}\n"


def test_gueltiger_eintrag():
    assert log_schema.pruefe_eintrag(_eintrag("2026-12-13", "A58 Gate B – Freigabe erteilt")) == []


@pytest.mark.parametrize("feld", list(FELDER))
def test_fehlendes_pflichtfeld_je_feld(feld):
    meldungen = log_schema.pruefe_eintrag(_eintrag("2026-12-13", "Titel", {feld: None}))
    assert len(meldungen) == 1
    assert feld in meldungen[0]


def test_begruendung_ohne_umlaut_gueltig():
    eintrag = (
        "## 2026-12-13: Titel\n"
        "\n"
        f"- **Aufgabe:** {AUFGABE}\n"
        "- **Kontext:** Kontext\n"
        "- **Entscheidung:** Entscheidung\n"
        "- **Begruendung:** Begruendung\n"
        "- **Auswirkung:** Auswirkung\n"
    )
    assert log_schema.pruefe_eintrag(eintrag) == []


def test_fallback_aufgabe_gueltig():
    eintrag = _eintrag("2026-12-13", "Titel", {"Aufgabe": "keine Aufgabe (Projektleitung)"})
    assert log_schema.pruefe_eintrag(eintrag) == []


def test_aufgabe_ohne_link_gemeldet():
    meldungen = log_schema.pruefe_eintrag(_eintrag("2026-12-13", "Titel", {"Aufgabe": "A58"}))
    assert len(meldungen) == 1
    assert "Aufgabe" in meldungen[0]


def test_ueberschrift_fehlt():
    eintrag = _eintrag("2026-12-13", "Titel").split("\n", 1)[1]
    meldungen = log_schema.pruefe_eintrag(eintrag)
    assert len(meldungen) == 1
    assert "Überschrift" in meldungen[0]


@pytest.mark.parametrize("kopf", ["## 2026-12-13:", "## 13.12.2026: Titel", "## 2026-99-99: Titel"])
def test_ueberschrift_falsch_geformt(kopf):
    eintrag = "\n".join([kopf, ""] + [f"- **{name}:** {wert}" for name, wert in FELDER.items()]) + "\n"
    meldungen = log_schema.pruefe_eintrag(eintrag)
    assert len(meldungen) == 1
    assert "Überschrift" in meldungen[0]


def test_revision_gueltig():
    assert log_schema.pruefe_eintrag(ALT_ERSETZT) == []
    assert log_schema.pruefe_eintrag(NEU) == []
    assert log_schema.pruefe_revision(ALT_ERSETZT, NEU) == []
    assert log_schema.ist_revision(NEU) is True
    assert log_schema.ist_revision(ALT) is False


def test_revision_kerntext_byte_identisch():
    assert log_schema.kerntext(ALT_ERSETZT) == ALT


def test_revision_alter_eintrag_ohne_statuszeile():
    meldungen = log_schema.pruefe_revision(ALT, NEU)
    assert len(meldungen) == 1
    assert "Ersetzt durch" in meldungen[0]


def test_revision_alter_eintrag_mit_zwei_statuszeilen():
    doppelt = ALT_ERSETZT + f"\n- **Ersetzt durch:** {_verweis(f'{NEU_DATUM}: {NEU_TITEL}')}\n"
    meldungen = log_schema.pruefe_revision(doppelt, NEU)
    assert len(meldungen) == 1
    assert "genau eine" in meldungen[0]


def test_revision_statuszeile_nicht_am_ende():
    verschoben = ALT_ERSETZT + "\nNachtrag nach der Statuszeile.\n"
    meldungen = log_schema.pruefe_revision(verschoben, NEU)
    assert len(meldungen) == 1
    assert "Ende" in meldungen[0]


def test_revision_neuer_eintrag_ohne_verweis():
    neu_ohne = _eintrag(NEU_DATUM, NEU_TITEL)
    meldungen = log_schema.pruefe_revision(ALT_ERSETZT, neu_ohne)
    assert len(meldungen) == 1
    assert "Ersetzt" in meldungen[0]


def test_revision_verweis_zeigt_auf_falschen_eintrag():
    neu_falsch = _eintrag(
        NEU_DATUM,
        NEU_TITEL,
        {"Ersetzt": _verweis("2026-11-30: Anderer Eintrag")},
    )
    meldungen = log_schema.pruefe_revision(ALT_ERSETZT, neu_falsch)
    assert len(meldungen) == 1
    assert "zeigt nicht auf den alten Eintrag" in meldungen[0]


def test_zaehlprobe():
    log = (
        "# Entscheidungslog\n"
        "\n"
        "Format: `## YYYY-MM-DD: Kernsatz`.\n"
        "\n"
        f"{ALT}\n"
        f"{_eintrag('2026-12-13', 'Zweiter Eintrag mit vielen Feldern')}\n"
        "## 2026-12-12\n"
        "- Eintrag im Projekt-Log, keine Entscheidung\n"
    )
    assert log_schema.zaehle_eintraege(log) == 2


# --- Härtungen aus dem P10-Review (M1, M2, N8, N9) --------------------------


@pytest.mark.parametrize("zaun", ["```", "~~~"])
def test_feld_nur_im_zaun_zaehlt_nicht(zaun):
    eintrag = _eintrag("2026-12-13", "Titel", {"Auswirkung": None})
    eintrag += f"\nBeispiel:\n\n{zaun}markdown\n- **Auswirkung:** nur ein Doku-Beispiel\n{zaun}\n"

    meldungen = log_schema.pruefe_eintrag(eintrag)

    assert len(meldungen) == 1
    assert "Auswirkung" in meldungen[0]


def test_ueberschrift_im_zaun_zaehlt_nicht():
    log = (
        f"{ALT}\n"
        "```markdown\n"
        "## 2026-12-05: Beispiel im Codezaun\n"
        "```\n"
        f"{_eintrag('2026-12-13', 'Echter Eintrag')}\n"
    )
    assert log_schema.zaehle_eintraege(log) == 2


def test_statuszeile_nur_im_zaun_zaehlt_nicht():
    alt = ALT + "\n```markdown\n- **Ersetzt durch:** [2026-12-05: X](#x)\n```\n"

    meldungen = log_schema.pruefe_revision(alt, NEU)

    assert len(meldungen) == 1
    assert "Ersetzt durch" in meldungen[0]


def test_zweiter_eintrag_im_abschnitt_gemeldet():
    text = _eintrag("2026-12-13", "Erster Eintrag") + "\n" + _eintrag(
        "2026-12-12", "Zweiter Eintrag"
    )

    meldungen = log_schema.pruefe_eintrag(text)

    assert len(meldungen) == 1
    assert "mehr als einen Eintrag" in meldungen[0]


def test_zweiter_eintrag_maskiert_fehlendes_feld_nicht():
    erster = _eintrag("2026-12-13", "Erster Eintrag", {"Auswirkung": None})
    text = erster + "\n" + _eintrag("2026-12-12", "Zweiter Eintrag")

    meldungen = log_schema.pruefe_eintrag(text)

    assert any("mehr als einen Eintrag" in m for m in meldungen)
    assert any("Pflichtfeld fehlt: **Auswirkung:**" in m for m in meldungen)


@pytest.mark.parametrize("ueberschrift", ["# Unterabschnitt", "### Unterpunkt", "## 2026-12-12"])
def test_weitere_ueberschrift_verschiedener_ebenen_gemeldet(ueberschrift):
    text = _eintrag("2026-12-13", "Erster Eintrag") + "\n" + f"{ueberschrift}\n"

    meldungen = log_schema.pruefe_eintrag(text)

    assert len(meldungen) == 1
    assert "mehr als einen Eintrag" in meldungen[0]


def test_ueberschrift_im_zaun_gilt_nicht_als_zweiter_eintrag():
    eintrag = _eintrag("2026-12-13", "Erster Eintrag")
    eintrag += "\n```markdown\n# Beispielüberschrift\n## 2026-12-12: Beispiel\n```\n"

    assert log_schema.pruefe_eintrag(eintrag) == []


def test_verweis_akzeptiert_anker_mit_nummer_suffix():
    alt_anker = log_rotation.erstelle_anker(f"{ALT_DATUM}: {ALT_TITEL}")
    neu_anker = log_rotation.erstelle_anker(f"{NEU_DATUM}: {NEU_TITEL}")
    neu = _eintrag(
        NEU_DATUM,
        NEU_TITEL,
        {"Ersetzt": f"[{ALT_DATUM}: {ALT_TITEL}](#{alt_anker}-2)"},
    )
    alt = ALT + f"\n- **Ersetzt durch:** [{NEU_DATUM}: {NEU_TITEL}](#{neu_anker}-3)\n"

    assert log_schema.pruefe_revision(alt, neu) == []


def test_verweis_mit_fremdem_suffix_bleibt_fehler():
    alt_anker = log_rotation.erstelle_anker(f"{ALT_DATUM}: {ALT_TITEL}")
    neu = _eintrag(
        NEU_DATUM,
        NEU_TITEL,
        {"Ersetzt": f"[{ALT_DATUM}: {ALT_TITEL}](#{alt_anker}-zwei)"},
    )

    meldungen = log_schema.pruefe_revision(ALT_ERSETZT, neu)

    assert len(meldungen) == 1
    assert "zeigt nicht auf den alten Eintrag" in meldungen[0]


def test_ueberschrift_mit_leerraum_nach_doppelpunkt_gueltig():
    eintrag = _eintrag("2026-12-13", "Titel")
    eintrag = eintrag.replace("## 2026-12-13: ", "## 2026-12-13:   ")

    assert log_schema.pruefe_eintrag(eintrag) == []


@pytest.mark.parametrize("kopf", ["## 2026-12-13:", "## 2026-12-13:   "])
def test_ueberschrift_ohne_kernsatz_bleibt_ungueltig(kopf):
    felder = [f"- **{name}:** {wert}" for name, wert in FELDER.items()]
    eintrag = "\n".join([kopf, ""] + felder) + "\n"

    meldungen = log_schema.pruefe_eintrag(eintrag)

    assert len(meldungen) == 1
    assert "Überschrift" in meldungen[0]


def test_ist_ersatz_ist_alias_von_ist_revision():
    assert log_schema.ist_ersatz(NEU) is True
    assert log_schema.ist_ersatz(ALT) is False
