"""DOM-Prüfungen für den lesenden Tagesplan-Block in der Übersicht (A60 P5).

Gearbeitet wird mit dem gemeinsamen Mini-DOM-Harness aus ``dom_helfer.py`` und
einem Fetch-Stab; das echte Bundle bleibt unberührt.
"""

import json
from pathlib import Path

from dom_helfer import (
    LISTE_JS,
    MINI_DOM,
    lies,
    node_ausfuehren,
    ohne_node,
)

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
INDEX_HTML = STATIC_DIR / "index.html"

TAGESPLAN_ANTWORT = {
    "path": "sessions/tagesplan.md",
    "frontmatter": {
        "type": "Tagesplan",
        "title": "Tagesplan",
        "stand": "2026-12-14",
    },
    "markdown": "# Tagesplan\n",
    "nachtraege": [],
    "tagesplan": {
        "vorhanden": True,
        "stand": "2026-12-14",
        "anzahl": 3,
        "naechster": {
            "nr": 2,
            "schritt": "A60 P5 App-Block Übersicht",
            "blockiert_durch": [],
        },
        "parallel": [1],
        "blockiert": [
            {
                "nr": 3,
                "schritt": "A60 P3 Tagesstart-Anbindung",
                "grund": "extern: A56 ausstehend",
            }
        ],
        "fehler": [],
    },
}

SEITE = r"""
const ANSICHT = document.createElement("section");
ANSICHT.id = "ansicht-uebersicht";
ANSICHT._imDokument = true;

const formular = document.createElement("form");
formular.id = "filter";
const status = document.createElement("select");
status.id = "filter-status";
const owner = document.createElement("select");
owner.id = "filter-owner";
const zuruecksetzen = document.createElement("button");
zuruecksetzen.id = "filter-zuruecksetzen";
zuruecksetzen.textContent = "Filter zurücksetzen";
formular.append(status, owner, zuruecksetzen);

const tabelle = document.createElement("div");
tabelle.id = "tabelle";
tabelle.classList.add("tabelle-bereich");

const zuletzt = document.createElement("div");
zuletzt.id = "uebersicht-zuletzt";
const klarung = document.createElement("div");
klarung.id = "uebersicht-klarung";
const tagesplan = document.createElement("div");
tagesplan.id = "uebersicht-tagesplan";

ANSICHT.append(formular, tabelle, zuletzt, klarung, tagesplan);

for (const id of ["fehler", "meldung"]) {
  const bereich = document.createElement("div");
  bereich.id = id;
  bereich.hidden = true;
  bereich._imDokument = true;
}

const ANTWORTEN = __ANTWORTEN__;
const aufrufe = [];
globalThis.fetch = async (pfad) => {
  const adresse = String(pfad);
  aufrufe.push(adresse);
  const vorgabe = ANTWORTEN[adresse] ?? {
    status: 404,
    koerper: { error: "Nicht gefunden." },
  };
  return {
    ok: vorgabe.status < 400,
    status: vorgabe.status,
    headers: { get: () => "application/json" },
    text: async () => JSON.stringify(vorgabe.koerper ?? null),
  };
};
"""


def _lauf(ablauf: str, antworten: dict) -> dict:
    skript = (
        MINI_DOM
        + SEITE.replace("__ANTWORTEN__", json.dumps(antworten, ensure_ascii=False))
        + f"\nimport * as liste from {json.dumps(LISTE_JS.as_uri())};\n"
        + "const ergebnis = await (async () => {\n"
        + ablauf
        + "\n})();\n"
        + "console.log(JSON.stringify(ergebnis));\n"
    )
    return node_ausfuehren(skript)


def _antworten(tagesplan: dict) -> dict:
    datei = {**TAGESPLAN_ANTWORT, "tagesplan": tagesplan}
    return {
        "/api/overview": {"status": 200, "koerper": []},
        "/api/file?path=sessions/tagesplan.md": {"status": 200, "koerper": datei},
    }


@ohne_node
def test_t11_dom_zeigt_naechsten_und_blockierte():
    ergebnis = _lauf(
        r"""
await liste.ladeUebersicht();
const bereich = document.getElementById("uebersicht-tagesplan");
return {
  text: bereich.textContent,
  marken: bereich.alleKnoten().map((knoten) => knoten.marke),
  links: bereich.alleKnoten()
    .filter((knoten) => knoten.marke === "a")
    .map((knoten) => ({ text: knoten.textContent, href: knoten.href })),
  aufrufe,
};
""",
        _antworten(TAGESPLAN_ANTWORT["tagesplan"]),
    )

    assert "Nächster" in ergebnis["text"]
    assert "A60 P5 App-Block Übersicht" in ergebnis["text"]
    assert "Parallel" in ergebnis["text"]
    assert "Blockiert" in ergebnis["text"]
    assert "A60 P3 Tagesstart-Anbindung" in ergebnis["text"]
    assert "table" not in ergebnis["marken"]
    assert any(
        "sessions%2Ftagesplan.md" in link["href"] and link["text"]
        for link in ergebnis["links"]
    )
    assert "/api/file?path=sessions/tagesplan.md" in ergebnis["aufrufe"]


@ohne_node
def test_t11_dom_hinweis_bei_fehlendem_plan():
    ohne_plan = {
        "vorhanden": False,
        "stand": None,
        "anzahl": 0,
        "naechster": None,
        "parallel": [],
        "blockiert": [],
        "fehler": [],
    }
    ergebnis = _lauf(
        r"""
await liste.ladeUebersicht();
const bereich = document.getElementById("uebersicht-tagesplan");
return {
  text: bereich.textContent,
  marken: bereich.alleKnoten().map((knoten) => knoten.marke),
};
""",
        _antworten(ohne_plan),
    )

    assert "Tagesplan fehlt" in ergebnis["text"]
    assert "table" not in ergebnis["marken"]


def test_t11_dom_ohne_innerhtml():
    quelle = lies(LISTE_JS)
    assert "innerHTML" not in quelle
    assert "outerHTML" not in quelle
    assert "insertAdjacentHTML" not in quelle


def test_t11_index_html_hat_tagesplan_container():
    html = lies(INDEX_HTML)
    assert 'id="uebersicht-tagesplan"' in html
    assert "Tagesplan" in html

def test_t11_dom_tagesplanblock_steht_vor_der_tabelle():
    html = lies(INDEX_HTML)
    assert html.index('id="uebersicht-tagesplan"') < html.index('id="tabelle"'), (
        "Der Tagesplan-Block muss in der Übersicht vor der langen Tabelle stehen"
    )


@ohne_node
def test_t11_dom_svg_diagramm_mit_abhaengigkeiten_und_parallel():
    schritte = [
        {"nr": 1, "schritt": "Erster Schritt", "status": "erledigt", "abhaengig_von": [], "parallel_mit": [2]},
        {"nr": 2, "schritt": "Zweiter Schritt", "status": "laeuft", "abhaengig_von": [], "parallel_mit": [1]},
        {"nr": 3, "schritt": "Dritter Schritt", "status": "offen", "abhaengig_von": [1, 2], "parallel_mit": []},
    ]
    tagesplan = {**TAGESPLAN_ANTWORT["tagesplan"], "schritte": schritte}
    ergebnis = _lauf(
        r"""
await liste.ladeUebersicht();
const bereich = document.getElementById("uebersicht-tagesplan");
const alle = bereich.alleKnoten();
const svg = alle.find((knoten) => knoten.marke === "svg");
const gruppen = alle.filter((knoten) => knoten.marke === "g" && knoten.classList.contains("tagesplan-knoten"));
const kanten = alle.filter((knoten) => knoten.marke === "path" && knoten.classList.contains("tagesplan-kante--abhaengig"));
const parallel = alle.filter((knoten) => knoten.marke === "line" && knoten.classList.contains("tagesplan-kante--parallel"));
return {
  text: bereich.textContent,
  svgNamespace: svg?.namespace ?? null,
  gruppen: gruppen.map((knoten) => ({
    nr: knoten.getAttribute("data-nr"),
    klassen: knoten.className,
  })),
  kanten: kanten.map((knoten) => [knoten.getAttribute("data-von"), knoten.getAttribute("data-nach")]),
  parallel: parallel.map((knoten) => [knoten.getAttribute("data-von"), knoten.getAttribute("data-nach")]),
};
""",
        _antworten(tagesplan),
    )
    assert ergebnis["svgNamespace"] == "http://www.w3.org/2000/svg"
    assert "Abhängigkeiten & Reihenfolge" in ergebnis["text"]
    assert len(ergebnis["gruppen"]) == 3
    assert any("tagesplan-knoten--naechster" in g["klassen"] for g in ergebnis["gruppen"] if g["nr"] == "2")
    assert sorted(ergebnis["kanten"]) == [["1", "3"], ["2", "3"]]
    assert ergebnis["parallel"] == [["1", "2"]]
    quelle = lies(LISTE_JS)
    assert "innerHTML" not in quelle
