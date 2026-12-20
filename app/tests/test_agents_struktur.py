"""Tests für die dreischichtige Regelstruktur (Aufgabe A59/P1).

Schicht 1 — Root-``AGENTS.md``: schlank (Ziel ≤120 Zeilen, harte Grenze 150),
SOT in ``definitions/AGENTS.md``, ``AGENTS.md`` ist der byte-identische Spiegel.
Schicht 2 — Scope-Dateien: ``definitions/app/AGENTS.md`` und
``definitions/tools/AGENTS.md`` (SOT); ``tools/AGENTS.md`` ist der Spiegel.
Schicht 3 — Detail-Dokumente: ``definitions/docs/agents/*.md`` mit Spiegel
``docs/agents/*.md``; die Root verweist pro Dokument über einen einzeiligen
Trigger ``docs/agents/<datei>.md``.

Geprüft werden T1 (Zeilenlimit), T2 (Byte-Gleichheit Root/Spiegel), T3 (Trigger
zeigen auf vorhandene Dateien und stehen als einzeilige `- Bei …`-Trigger),
T4 (keine Waisen in ``docs/agents``), T5
(Dokument-Spiegel byte-gleich), T6a/T6b (Pflicht-Überschriften und -Token der
Scope-Dateien), T7 (``tools/AGENTS.md`` = Spiegel), T8 (keine wortgleichen
Doppelregeln), T9 (Token-Erhalt der kritischen Regeln), T12 (Verteilung von
``tools/AGENTS.md`` ins Zielprojekt) sowie T15/T16 (Tagesplan-Regel in Root und
Detail-Dokument, A60/P4).

Die Tests sind test-first geschrieben (P1) und bewusst rot, solange Scope-Dateien
und ``docs/agents/`` noch fehlen — sie scheitern dann an fehlenden Dateien bzw.
Abschnitten, nicht an Syntax-, Import- oder Fixture-Fehlern.

Im verteilten Zielprojekt fehlt ``definitions/setup.sh``; dort überspringt sich
dieses Modul selbst (wie ``test_agents_regel.py``).
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

DEFINITIONS = Path(__file__).resolve().parents[2]
SETUP = DEFINITIONS / "setup.sh"
QUELLE = DEFINITIONS / "AGENTS.md"
SPIEGEL = DEFINITIONS.parent / "AGENTS.md"
APP_SOT = DEFINITIONS / "app" / "AGENTS.md"
TOOLS_SOT = DEFINITIONS / "tools" / "AGENTS.md"
TOOLS_SPIEGEL = DEFINITIONS.parent / "tools" / "AGENTS.md"
DOCS = DEFINITIONS / "docs" / "agents"
DOCS_SPIEGEL = DEFINITIONS.parent / "docs" / "agents"

pytestmark = pytest.mark.skipif(
    not SETUP.is_file(),
    reason="Regel-Struktur wird nur im Definitions-Repo geprüft",
)

# Zielstruktur (A59-Planung): fünf Detail-Dokumente, je per Trigger in der Root.
ERWARTETE_DOKUMENTE = (
    "aufgaben-lebenszyklus.md",
    "tagesstart-sessions.md",
    "wissen-und-code-navigation.md",
    "okf-pflege.md",
    "verteilung-und-spiegel.md",
)

ZEILEN_HART = 150
# Zielmarke der A59-Planung: nur Hinweis in T1, keine Assertion.
ZEILEN_ZIEL = 120
BULLET_MINDESTLAENGE = 60

# T6a: Pflicht-Überschriften und -Token der Werkzeug-Scope-Datei (P3).
TOOLS_UEBERSCHRIFTEN = ("## Testbefehl", "## Werkzeuge", "## CLI-Kurzreferenz")
TOOLS_TOKEN = (
    "Single Source",
    "python3 -m pytest",
    "session.py claim",
    "tagesstart.py",
    "telegram_send.py",
    "qmd_wissen.py",
    "graphify_setup.sh",
    "docs/agents/tagesstart-sessions.md",
    "Exit",
)

# T6b: Pflicht-Überschriften und -Token der App-Scope-Datei (P4).
APP_UEBERSCHRIFTEN = (
    "## Aufbau",
    "## Start & Test",
    "## UI-Tests",
    "## Schreibschutz",
    "## Konventionen",
)
APP_TOKEN = (
    "server.py",
    "okf_bundle.py",
    "meta.py",
    "freigabe.py",
    "status.py",
    "kennung.py",
    "slug.py",
    "overview.py",
    "sessions_api.py",
    "python3 -m pytest",
    "moli",
    "403",
    "Klarung",
    "Geschlossen",
    "wissen/",
    "Frontmatter",
)

# T9: kritische Regeln, die in der Zielstruktur nirgends verloren gehen dürfen.
TOKEN_ERHALT = (
    "freigabe: true",
    "fail-closed",
    "403",
    "Wellen",
    "Sofort-Push",
    "definitions/",
    "setup.sh",
    "bash definitions/verify.sh",
    "python3 -m pytest",
    "graphify query",
    "qmd_wissen.py",
    "`rg`",
    "telegram_send.py",
    "Löschschutz",
    "API-Keys",
    "aktuell:",
    "Push oder Merge nach `main`",
    "Postfach",
    "claim",
    "release",
    "Boot-ID",
    "config.json",
)

# T15/T16: Tagesplan-Regel (A60/P4) — Root kurz, Detail ausführlich.
LEBENSZYKLUS = DOCS / "aufgaben-lebenszyklus.md"
TAGESPLAN_TOKEN = (
    "wissen/sessions/tagesplan.md",
    "tools/tagesplan.py",
    "tagesplan.py naechster",
    "tagesplan.py pruefen",
    "Nur der Master schreibt den Tagesplan",
)
TAGESPLAN_DETAIL_TOKEN = (
    "wissen/sessions/tagesplan.md",
    "python3 tools/tagesplan.py naechster",
    "python3 tools/tagesplan.py pruefen",
    "--json",
    "extern:",
    "Nur der Master",
)


def _ueberschriften(text: str) -> list[str]:
    """Alle ``## ``-Überschriften einer Markdown-Datei (getrimmt)."""
    return [zeile.strip() for zeile in text.splitlines() if zeile.startswith("## ")]


def _trigger_pfade(text: str) -> list[str]:
    """Dateinamen aus ``docs/agents/<datei>.md``-Verweisen, eindeutig sortiert."""
    return sorted(set(re.findall(r"docs/agents/([\w.\-]+\.md)", text)))


def _trigger_zeilen(text: str) -> dict[str, str]:
    """Einzeilige Trigger ``- Bei …: … docs/agents/<datei>.md`` → Dateiname/Zeile."""
    ergebnis: dict[str, str] = {}
    for zeile in text.splitlines():
        if not zeile.strip().startswith("- Bei "):
            continue
        for name in re.findall(r"docs/agents/([\w.\-]+\.md)", zeile):
            ergebnis.setdefault(name, zeile.strip())
    return ergebnis


def _markdown_dateien(wurzel: Path) -> list[str]:
    """Sortierte ``*.md``-Dateinamen eines Verzeichnisses."""
    return sorted(pfad.name for pfad in wurzel.glob("*.md"))


def _bullets(text: str) -> list[str]:
    """Regel-Bullets ab 60 Zeichen, whitespace-normalisiert (ohne ``- ``)."""
    ergebnis = []
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile.startswith("- "):
            continue
        inhalt = re.sub(r"\s+", " ", zeile[2:]).strip()
        if len(inhalt) >= BULLET_MINDESTLAENGE:
            ergebnis.append(inhalt)
    return ergebnis


def _abschnitt(text: str, titel: str) -> str:
    """Text eines Markdown-Abschnitts ab ``## <titel>`` bis zum nächsten ``## ``."""
    zeilen = text.splitlines()
    start = next(
        (i for i, zeile in enumerate(zeilen) if zeile.strip() == f"## {titel}"), None
    )
    assert start is not None, f"Abschnitt „{titel}“ fehlt"
    rest = zeilen[start + 1 :]
    ende = next((n for n, zeile in enumerate(rest) if zeile.startswith("## ")), len(rest))
    return "\n".join(rest[:ende])


def _zeilen_mit(text: str, marke: str) -> list[str]:
    """Getrimmte Zeilen, die ``marke`` enthalten."""
    return [zeile.strip() for zeile in text.splitlines() if marke in zeile]


def _regeldateien() -> dict[str, Path]:
    """Alle Dateien der Regelstruktur mit Repo-relativer Bezeichnung."""
    dateien = {
        "AGENTS.md": QUELLE,
        "definitions/app/AGENTS.md": APP_SOT,
        "definitions/tools/AGENTS.md": TOOLS_SOT,
    }
    dateien.update({f"docs/agents/{name}": DOCS / name for name in ERWARTETE_DOKUMENTE})
    return dateien


def _pruefe_scope(
    datei: Path, ueberschriften: tuple[str, ...], token: tuple[str, ...]
) -> None:
    assert datei.is_file(), f"{datei} fehlt (Scope-Datei der Zielstruktur)"
    text = datei.read_text(encoding="utf-8")

    titel = _ueberschriften(text)
    fehlende_titel = [
        titel_wort for titel_wort in ueberschriften if titel_wort not in titel
    ]
    assert not fehlende_titel, (
        f"{datei.name} ohne Pflicht-Überschrift(en): {fehlende_titel}"
    )

    fehlende_token = [wort for wort in token if wort not in text]
    assert not fehlende_token, f"{datei.name} ohne Pflicht-Token: {fehlende_token}"


# --- T1/T2: Zeilenlimit und Byte-Gleichheit der Root ----------------------


@pytest.mark.parametrize("datei", [QUELLE, SPIEGEL], ids=["definitions", "projekt"])
def test_t1_root_zeilenlimit(datei):
    assert datei.is_file(), f"{datei} fehlt"
    zeilen = len(datei.read_text(encoding="utf-8").splitlines())

    assert zeilen <= ZEILEN_HART, (
        f"{datei} hat {zeilen} Zeilen — harte Grenze sind {ZEILEN_HART}; "
        "Details gehören nach docs/agents/ oder in die Scope-Dateien"
    )
    print(f"{datei.name}: {zeilen} Zeilen (Zielmarke {ZEILEN_ZIEL}, hart {ZEILEN_HART})")


def test_t2_root_und_spiegel_byte_gleich():
    """Wie ``test_agents_regel.py::test_t10b`` — hier für die Struktur-Prüfung."""
    assert SPIEGEL.read_bytes() == QUELLE.read_bytes(), (
        "AGENTS.md und definitions/AGENTS.md müssen byte-identisch sein — "
        "Änderungen in definitions/AGENTS.md vornehmen und spiegeln"
    )


# --- T3/T4: Trigger der Root und Waisen in docs/agents --------------------


def test_t3_trigger_pfade_existieren():
    assert QUELLE.is_file(), f"{QUELLE} fehlt"
    text = QUELLE.read_text(encoding="utf-8")

    pfade = _trigger_pfade(text)
    assert pfade, "Die Root nennt keinen einzigen docs/agents-Trigger"

    fehlende_dateien = [name for name in pfade if not (DOCS / name).is_file()]
    assert not fehlende_dateien, (
        f"Trigger ohne Datei unter docs/agents/: {fehlende_dateien}"
    )

    ohne_trigger = [name for name in ERWARTETE_DOKUMENTE if name not in pfade]
    assert not ohne_trigger, (
        f"Detail-Dokumente ohne Trigger in der Root: {ohne_trigger}"
    )

    einzeilig = _trigger_zeilen(text)
    nicht_einzeilig = [name for name in ERWARTETE_DOKUMENTE if name not in einzeilig]
    assert not nicht_einzeilig, (
        "Detail-Dokumente ohne einzeiligen Trigger `- Bei …: lies zuerst "
        f"`docs/agents/<datei>.md`: {nicht_einzeilig}"
    )


def test_t4_keine_waisen_in_docs_agents():
    assert DOCS.is_dir(), f"{DOCS} fehlt (Detail-Dokumente der Zielstruktur)"

    vorhanden = set(_markdown_dateien(DOCS))
    verlinkt = set(_trigger_pfade(QUELLE.read_text(encoding="utf-8")))

    assert sorted(vorhanden - verlinkt) == [], (
        "Dateien in docs/agents/ ohne Trigger in der Root (Waisen): "
        f"{sorted(vorhanden - verlinkt)}"
    )


# --- T5: docs/agents-Spiegel ----------------------------------------------


def test_t5_docs_spiegel_byte_gleich():
    assert DOCS.is_dir(), f"{DOCS} fehlt"
    assert DOCS_SPIEGEL.is_dir(), f"{DOCS_SPIEGEL} fehlt (Spiegel von docs/agents/)"

    quelle = _markdown_dateien(DOCS)
    assert quelle == _markdown_dateien(DOCS_SPIEGEL), (
        "docs/agents/ und definitions/docs/agents/ enthalten verschiedene Dateien — "
        "Änderungen in definitions/docs/agents/ vornehmen und spiegeln"
    )

    for name in quelle:
        assert (DOCS_SPIEGEL / name).read_bytes() == (DOCS / name).read_bytes(), (
            f"docs/agents/{name} und definitions/docs/agents/{name} laufen "
            "auseinander — Änderungen nur in definitions/docs/agents/ vornehmen"
        )


# --- T6: Pflicht-Überschriften und -Token der Scope-Dateien ---------------


def test_t6a_tools_scope_pflichtinhalte():
    _pruefe_scope(TOOLS_SOT, TOOLS_UEBERSCHRIFTEN, TOOLS_TOKEN)


def test_t6b_app_scope_pflichtinhalte():
    _pruefe_scope(APP_SOT, APP_UEBERSCHRIFTEN, APP_TOKEN)


# --- T7: tools/AGENTS.md ist der Spiegel der SOT --------------------------


def test_t7_tools_agents_ist_spiegel():
    assert TOOLS_SOT.is_file(), f"{TOOLS_SOT} fehlt (SOT der Werkzeug-Regeln)"
    assert TOOLS_SPIEGEL.is_file(), f"{TOOLS_SPIEGEL} fehlt (Spiegel der SOT)"

    assert TOOLS_SPIEGEL.read_bytes() == TOOLS_SOT.read_bytes(), (
        "tools/AGENTS.md und definitions/tools/AGENTS.md laufen auseinander — "
        "Änderungen in definitions/tools/AGENTS.md vornehmen und spiegeln"
    )


def test_t12_tools_agents_im_ziel(tmp_path):
    """A59/T12: ``setup.sh`` legt ``tools/AGENTS.md`` byte-gleich im Zielprojekt an."""
    ziel = tmp_path / "projekt"
    ergebnis = subprocess.run(
        ["bash", str(SETUP), str(ziel), "--no-qmd", "--no-graphify"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    kopie = ziel / "tools" / "AGENTS.md"
    assert kopie.is_file(), "tools/AGENTS.md fehlt nach der Installation"
    assert kopie.read_bytes() == TOOLS_SOT.read_bytes(), (
        "verteiltes tools/AGENTS.md weicht von definitions/tools/AGENTS.md ab"
    )


# --- T8: keine wortgleichen Doppelregeln ---------------------------------


def test_t8_keine_wortgleichen_doppelregeln():
    dateien = _regeldateien()
    fehlend = [
        bezeichnung for bezeichnung, pfad in dateien.items() if not pfad.is_file()
    ]
    assert not fehlend, f"Regeldateien fehlen (Struktur unvollständig): {fehlend}"

    gesehen: dict[str, str] = {}
    befunde = []
    for bezeichnung, pfad in dateien.items():
        for bullet in _bullets(pfad.read_text(encoding="utf-8")):
            if bullet in gesehen and gesehen[bullet] != bezeichnung:
                befunde.append(f"{bullet[:70]}… ({gesehen[bullet]} ↔ {bezeichnung})")
            gesehen.setdefault(bullet, bezeichnung)

    assert not befunde, (
        "Wortgleiche Doppelregeln (Policy gehört genau einmal):\n" + "\n".join(befunde)
    )


# --- T9: Token-Erhalt ----------------------------------------------------


def test_t9_kritische_token_bleiben_erhalten():
    vorhanden = "\n".join(
        pfad.read_text(encoding="utf-8")
        for pfad in _regeldateien().values()
        if pfad.is_file()
    )

    fehlend = [token for token in TOKEN_ERHALT if token not in vorhanden]
    assert not fehlend, (
        "Kritische Regeln fehlen im Gesamtwerk (Root + Scope + docs/agents): "
        f"{fehlend}"
    )


# --- T15: Tagesplan-Regel in der Root (A60/P4) ---------------------------


def test_t15a_root_nennt_datei_werkzeug_und_single_writer():
    """Die Root hält die Tagesplan-Regel im Abschnitt „Tagesstart & Sessions"."""
    text = QUELLE.read_text(encoding="utf-8")
    tagesstart = _abschnitt(text, "Tagesstart & Sessions")

    fehlende_token = [token for token in TAGESPLAN_TOKEN if token not in tagesstart]
    assert not fehlende_token, (
        "„Tagesstart & Sessions“ ohne Pflicht-Token: " f"{fehlende_token}"
    )

    assert "Worker" in tagesstart and "`aktuell`" in tagesstart, (
        "Die Root nennt die Worker-Aufgabe (`aktuell` in der Aufgabe) nicht"
    )


def test_t15b_root_genau_ein_trigger_auf_lebenszyklus():
    """Genau ein Trigger auf das Lebenszyklus-Dokument, mit Tagesplan-Bezug."""
    text = QUELLE.read_text(encoding="utf-8")
    zeilen = _zeilen_mit(text, "docs/agents/aufgaben-lebenszyklus.md")

    assert len(zeilen) == 1, (
        "Genau ein Trigger auf docs/agents/aufgaben-lebenszyklus.md erwartet, "
        f"gefunden: {zeilen}"
    )
    assert zeilen[0].startswith("- Bei "), (
        f"Trigger ist keine einzeilige `- Bei …`-Zeile: {zeilen[0]}"
    )
    assert "Tagesplan" in zeilen[0], (
        f"Trigger auf aufgaben-lebenszyklus.md nennt den Tagesplan nicht: {zeilen[0]}"
    )


# --- T16: Tagesplan-Abschnitt im Detail-Dokument (A60/P4) ----------------


def test_t16a_detail_abschnitt_tagesplan():
    """Das Detail-Dokument beschreibt Pflege, Format und Prüfung des Tagesplans."""
    assert LEBENSZYKLUS.is_file(), f"{LEBENSZYKLUS} fehlt"
    text = LEBENSZYKLUS.read_text(encoding="utf-8")

    detail = _abschnitt(text, "Tagesplan (Master)")
    fehlende_token = [
        token for token in TAGESPLAN_DETAIL_TOKEN if token not in detail
    ]
    assert not fehlende_token, f"Tagesplan-Abschnitt ohne Pflicht-Token: {fehlende_token}"


def test_t16b_detail_nennt_pflegeanlaesse_und_belege():
    """Pflege im selben Zug wie die Aufgabenpflege, Belegpflicht, Gate-Fehler."""
    text = LEBENSZYKLUS.read_text(encoding="utf-8")
    detail = _abschnitt(text, "Tagesplan (Master)")

    for anlass in ("Annahme", "Beauftragung", "Phasenwechsel", "Abschluss", "Blockade",
                   "Tagesstart"):
        assert anlass in detail, f"Pflegeanlass „{anlass}“ fehlt im Tagesplan-Abschnitt"

    assert "Beleg" in detail, "Belegpflicht bei `erledigt` fehlt"
    assert "Fehler" in detail, "Gate-Konflikt als Fehler fehlt"
