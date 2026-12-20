"""Prüfungen für die Übersicht „nur Aufgaben“ (A64 P2).

Die Übersicht wird in ``liste.js`` auf ``typ === "Task"`` eingeschränkt; die
Server-API bleibt unverändert. Gearbeitet wird mit dem gemeinsamen Mini-DOM-
Harness aus ``dom_helfer.py`` und einem eigenen Seiten-/Fetch-Gerüst; das echte
Bundle bleibt unberührt.
"""

import json
import sys
from pathlib import Path

import pytest

from dom_helfer import LISTE_JS, MINI_DOM, js_liste, lies, node_ausfuehren, ohne_node

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server

KEINE_EINTRAEGE = "Keine Einträge."
KEINE_TREFFER = "Keine Treffer."
KEINE_KLARUNG = "Keine offenen Rückfragen."
LADE_FEHLER = "Einträge konnten nicht geladen werden."
FORMAT_FEHLER = "Einträge haben ein unerwartetes Format."

WELLE_2 = "wellen/w2.md"
WELLE_3 = "wellen/w3.md"
TAGESPLAN_PFAD = "sessions/tagesplan.md"

TAGESPLAN_ANTWORT = {
    "path": TAGESPLAN_PFAD,
    "frontmatter": {"type": "Tagesplan", "title": "Tagesplan", "stand": "2026-12-18"},
    "markdown": "# Tagesplan\n",
    "nachtraege": [],
    "tagesplan": {
        "vorhanden": True,
        "stand": "2026-12-18",
        "anzahl": 2,
        "naechster": {"nr": 1, "schritt": "Schritt Eins", "blockiert_durch": []},
        "parallel": [],
        "blockiert": [],
        "fehler": [],
        "schritte": [
            {
                "nr": 1,
                "schritt": "Schritt Eins",
                "status": "offen",
                "abhaengig_von": [],
                "parallel_mit": [],
            },
            {
                "nr": 2,
                "schritt": "Schritt Zwei",
                "status": "offen",
                "abhaengig_von": [1],
                "parallel_mit": [],
            },
        ],
    },
}


def _aufgabe(pfad: str, titel: str, status: str = "Offen", **felder) -> dict:
    eintrag = {
        "path": pfad,
        "titel": titel,
        "typ": "Task",
        "status": status,
        "owner": "ai",
        "welle": None,
        "zuletzt_geaendert": "2026-12-10T10:00:00",
        "schreibgeschuetzt": False,
    }
    eintrag.update(felder)
    return eintrag


def _eintrag(pfad: str, titel, typ: str, status: str = "Offen", **felder) -> dict:
    eintrag = {
        "path": pfad,
        "titel": titel,
        "typ": typ,
        "status": status,
        "owner": "ai",
        "welle": None,
        "zuletzt_geaendert": "2026-12-11T10:00:00",
        "schreibgeschuetzt": False,
    }
    eintrag.update(felder)
    return eintrag


MIXED = [
    _aufgabe(
        "aufgaben/a1.md",
        "A1: Erste",
        status="Klarung",
        owner="mensch",
        welle=WELLE_2,
        zuletzt_geaendert="2026-12-12T10:00:00",
    ),
    _aufgabe(
        "aufgaben/a2.md",
        "A2: Zweite",
        welle=WELLE_3,
        zuletzt_geaendert="2026-12-16T10:00:00",
    ),
    _aufgabe(
        "aufgaben/archiv-a1.md",
        "Archiv A1",
        status="Geschlossen",
        welle=WELLE_2,
        zuletzt_geaendert="2026-12-08T10:00:00",
        schreibgeschuetzt=True,
    ),
    _eintrag(WELLE_2, "W2", "Welle", status="Klarung", zuletzt_geaendert="2026-12-18T10:00:00"),
    _eintrag(WELLE_3, "W3", "Welle", zuletzt_geaendert="2026-12-13T10:00:00"),
    _eintrag("sessions/tagesplan.md", "Tagesplan", "Tagesplan", zuletzt_geaendert="2026-12-17T10:00:00"),
    _eintrag(
        "projekt/spec.md",
        "Technische Spec",
        "Specification",
        status="Klarung",
        zuletzt_geaendert="2026-12-19T10:00:00",
    ),
    _eintrag("projekt/us1.md", "User Story 1", "User Story"),
    _eintrag("features/f1.md", "Feature 1", "Feature"),
    _eintrag("projekt/plan.md", "Plan", "Plan"),
    _eintrag("projekt/konzept.md", "Konzept", "Concept"),
    _eintrag("projekt/playbook.md", "Playbook", "Playbook"),
    _eintrag("sessions/log.md", None, "unbekannt", status=None, owner=None, zuletzt_geaendert="2026-12-20T10:00:00"),
]

TOP5_DATEN = [
    _aufgabe(f"aufgaben/t{i}.md", f"T{i}", zuletzt_geaendert=f"2026-12-0{i}T10:00:00")
    for i in range(1, 7)
] + [_eintrag(WELLE_2, "W2", "Welle", status="Klarung", zuletzt_geaendert="2026-12-31T10:00:00")]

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

for (const [ansichtId, formularId, statusId, ownerId, resetId, tabelleId] of [
  [
    "ansicht-wellen",
    "filter-wellen",
    "filter-wellen-status",
    "filter-wellen-owner",
    "filter-wellen-zuruecksetzen",
    "tabelle-wellen",
  ],
  [
    "ansicht-aufgaben",
    "filter-aufgaben",
    "filter-aufgaben-status",
    "filter-aufgaben-owner",
    "filter-aufgaben-zuruecksetzen",
    "tabelle-aufgaben",
  ],
]) {
  const bereich = document.createElement("section");
  bereich.id = ansichtId;
  bereich._imDokument = true;
  const f = document.createElement("form");
  f.id = formularId;
  const s = document.createElement("select");
  s.id = statusId;
  const o = document.createElement("select");
  o.id = ownerId;
  const r = document.createElement("button");
  r.id = resetId;
  r.textContent = "Filter zurücksetzen";
  f.append(s, o, r);
  const t = document.createElement("div");
  t.id = tabelleId;
  bereich.append(f, t);
}

for (const id of ["fehler", "meldung"]) {
  const bereich = document.createElement("div");
  bereich.id = id;
  bereich.hidden = true;
  bereich._imDokument = true;
}

globalThis.window = { location: { hash: "#/uebersicht" }, addEventListener: () => {} };

const ANTWORTEN = __ANTWORTEN__;
const aufrufe = [];
let overviewStand = ANTWORTEN["/api/overview"]?.koerper ?? null;
globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  const methode = optionen.method || "GET";
  const koerper = optionen.body ? JSON.parse(optionen.body) : null;
  aufrufe.push({ pfad: adresse, methode, koerper });
  if (methode === "POST" && adresse === "/api/meta") {
    if (Array.isArray(overviewStand)) {
      const ziel = overviewStand.find((eintrag) => eintrag.path === koerper?.path);
      if (ziel && ziel.schreibgeschuetzt !== true) ziel.status = koerper?.status;
    }
    return {
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      text: async () => JSON.stringify({ ok: true }),
    };
  }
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

const zeilenDetails = (id) =>
  sammle(bei(id))
    .filter((knoten) => knoten.marke === "tr" && knoten.dataset.path)
    .map((zeile) => ({
      path: zeile.dataset.path,
      zellen: zeile.kinder.map((zelle) => ({ text: zelle.textContent, title: zelle.title || "" })),
    }));
const boxen = (id) =>
  sammle(bei(id)).filter(
    (knoten) =>
      knoten.marke === "input" && knoten.type === "checkbox" && knoten.classList.contains("auswahl"),
  );
const tabellen = (id) => sammle(bei(id)).filter((knoten) => knoten.marke === "table").length;
"""


def standard_antworten(overview=None) -> dict:
    daten = MIXED if overview is None else overview
    return {
        "/api/overview": {"status": 200, "koerper": daten},
        "/api/wellen": {"status": 200, "koerper": [e for e in MIXED if e["typ"] == "Welle"]},
        "/api/aufgaben": {
            "status": 200,
            "koerper": [e for e in MIXED if str(e["path"]).startswith("aufgaben/")],
        },
        f"/api/file?path={TAGESPLAN_PFAD}": {"status": 200, "koerper": TAGESPLAN_ANTWORT},
    }


def lauf(ablauf: str, antworten: dict | None = None) -> dict:
    skript = (
        MINI_DOM
        + SEITE.replace(
            "__ANTWORTEN__",
            json.dumps(antworten if antworten is not None else standard_antworten(), ensure_ascii=False),
        )
        + f"\nimport * as liste from {json.dumps(LISTE_JS.as_uri())};\n"
        + "const ergebnis = await (async () => {\n"
        + ablauf
        + "\n})();\n"
        + "console.log(JSON.stringify(ergebnis));\n"
    )
    return node_ausfuehren(skript)


# --- P2-T1: Reine Funktion ``nurAufgaben`` --------------------------------


@ohne_node
def test_p2_t1_nur_aufgaben_behaelt_nur_tasks():
    daten = [
        _aufgabe("aufgaben/a1.md", "A1: Mit Kennung"),
        _aufgabe("aufgaben/ohne-kennung.md", "Ohne Kennung", neu=True),
        _aufgabe("aufgaben/archiv.md", "Archiv", schreibgeschuetzt=True),
        _eintrag("wellen/w1.md", "W1", "Welle"),
        _eintrag("features/f1.md", "F1", "Feature"),
        _eintrag("projekt/plan.md", "Plan", "Plan"),
        _eintrag("projekt/konzept.md", "Konzept", "Concept"),
        _eintrag("projekt/playbook.md", "Playbook", "Playbook"),
        _eintrag("sessions/tagesplan.md", "Tagesplan", "Tagesplan"),
        _eintrag("projekt/spec.md", "Spec", "Specification"),
        _eintrag("projekt/us1.md", "US1", "User Story"),
        _eintrag("sessions/log.md", None, "unbekannt"),
        {"path": "aufgaben/ohne-typ.md", "titel": "Ohne Typ"},
        _eintrag("aufgaben/leer.md", "Leer", ""),
    ]
    ergebnis = js_liste(
        """(() => {
  const vorher = JSON.stringify(daten);
  const gefiltert = liste.nurAufgaben(daten);
  return {
    pfade: gefiltert.map((eintrag) => eintrag.path),
    vorher,
    nachher: JSON.stringify(daten),
  };
})()""",
        daten,
    )

    assert ergebnis["pfade"] == [
        "aufgaben/a1.md",
        "aufgaben/ohne-kennung.md",
        "aufgaben/archiv.md",
    ]
    assert ergebnis["vorher"] == ergebnis["nachher"]


@ohne_node
def test_p2_t1_nur_aufgaben_reicht_nichtlisten_durch():
    ergebnis = js_liste(
        """({
  nullWert: liste.nurAufgaben(null),
  objekt: liste.nurAufgaben({ error: "frei" }),
  zahl: liste.nurAufgaben(42),
  objektGleich: liste.nurAufgaben(daten) === daten,
})""",
        {"error": "frei"},
    )

    assert ergebnis["nullWert"] is None
    assert ergebnis["objekt"] == {"error": "frei"}
    assert ergebnis["zahl"] == 42
    assert ergebnis["objektGleich"] is True


# --- P2-T2: Tabelle zeigt nur Tasks ---------------------------------------


@ohne_node
def test_p2_t2_tabelle_zeigt_nur_tasks_und_keine_nicht_task_boxen():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  pfade: pfade("tabelle"),
  boxen: boxen("tabelle").map((box) => box.dataset.path),
  archivBoxen: boxen("tabelle")
    .filter((box) => box.dataset.path === "aufgaben/archiv-a1.md")
    .map((box) => box.dataset.path),
  allePfade: sammle(bei("tabelle"))
    .filter((knoten) => knoten.dataset.path)
    .map((knoten) => knoten.dataset.path),
};
"""
    )

    assert ergebnis["pfade"] == [
        "aufgaben/a1.md",
        "aufgaben/a2.md",
        "aufgaben/archiv-a1.md",
    ]
    assert "wellen/w2.md" not in ergebnis["allePfade"]
    assert "projekt/spec.md" not in ergebnis["allePfade"]
    assert "sessions/log.md" not in ergebnis["allePfade"]
    assert ergebnis["boxen"] == ["aufgaben/a1.md", "aufgaben/a2.md"]
    assert ergebnis["archivBoxen"] == []


# --- P2-T3: Begleitblöcke zeigen nur Tasks --------------------------------


@ohne_node
def test_p2_t3_zuletzt_und_rueckfragen_nur_tasks():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  zuletzt: pfade("uebersicht-zuletzt"),
  zuletztTexte: zeilenDetails("uebersicht-zuletzt").map((zeile) =>
    zeile.zellen.map((zelle) => zelle.text),
  ),
  rueckfragen: links("uebersicht-klarung"),
  rueckfragenText: bei("uebersicht-klarung").textContent,
  zuletztSichtbar: bei("uebersicht-zuletzt").hidden !== true,
  klarungSichtbar: bei("uebersicht-klarung").hidden !== true,
};
""",
        standard_antworten(TOP5_DATEN),
    )

    assert ergebnis["zuletzt"] == [
        "aufgaben/t6.md",
        "aufgaben/t5.md",
        "aufgaben/t4.md",
        "aufgaben/t3.md",
        "aufgaben/t2.md",
    ]
    assert "wellen/w2.md" not in ergebnis["zuletzt"]
    assert ergebnis["zuletztSichtbar"] is True
    assert ergebnis["klarungSichtbar"] is True


@ohne_node
def test_p2_t3_rueckfragen_ohne_nicht_task_klarung():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  links: links("uebersicht-klarung"),
  text: bei("uebersicht-klarung").textContent,
  zuletzt: pfade("uebersicht-zuletzt"),
};
"""
    )

    assert ergebnis["links"] == [
        {"text": "A1: Erste", "href": "#/detail/aufgaben%2Fa1.md"}
    ]
    assert "W2" not in ergebnis["text"]
    assert "Technische Spec" not in ergebnis["text"]
    assert ergebnis["zuletzt"] == [
        "aufgaben/a2.md",
        "aufgaben/a1.md",
        "aufgaben/archiv-a1.md",
    ]


@ohne_node
def test_p2_t3_keine_task_klarung_bleibt_leerhinweis():
    daten = [
        _aufgabe("aufgaben/a2.md", "A2: Zweite"),
        _eintrag(WELLE_2, "W2", "Welle", status="Klarung"),
        _eintrag("projekt/spec.md", "Technische Spec", "Specification", status="Klarung"),
    ]
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  text: bei("uebersicht-klarung").textContent,
  zuletzt: pfade("uebersicht-zuletzt"),
  klarungSichtbar: bei("uebersicht-klarung").hidden !== true,
};
""",
        standard_antworten(daten),
    )

    assert ergebnis["text"] == KEINE_KLARUNG
    assert ergebnis["zuletzt"] == ["aufgaben/a2.md"]
    assert ergebnis["klarungSichtbar"] is True


# --- P2-T4: Wellen-Metadaten und Titel aus der Rohantwort -----------------


@ohne_node
def test_p2_t4_wellen_titel_und_filter_ohne_zusatz_request():
    daten = [
        _aufgabe("aufgaben/a1.md", "A1: Mit Welle", welle=WELLE_2),
        _eintrag(WELLE_2, "W2", "Welle"),
        _eintrag(WELLE_3, "W3", "Welle"),
    ]
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  zeilen: zeilenDetails("tabelle"),
  optionen: optionenwerte(bei("filter-welle")),
  optionstexte: optionstexte(bei("filter-welle")),
  aufrufe: aufrufe.map((aufruf) => aufruf.pfad),
};
""",
        standard_antworten(daten),
    )

    assert [zeile["path"] for zeile in ergebnis["zeilen"]] == ["aufgaben/a1.md"]
    assert ergebnis["zeilen"][0]["zellen"][1] == {"text": "W2", "title": WELLE_2}
    assert WELLE_2 in ergebnis["optionen"]
    assert WELLE_3 in ergebnis["optionen"]
    assert "W2 (wellen/w2.md)" in ergebnis["optionstexte"]
    assert ergebnis["aufrufe"].count("/api/overview") == 1
    assert not any(pfad.startswith("/api/wellen") for pfad in ergebnis["aufrufe"])
    assert not any(pfad.startswith("/api/aufgaben") for pfad in ergebnis["aufrufe"])


# --- P2-T5: Filter, Suche und Tagesplan wirken auf die Tasks --------------


@ohne_node
def test_p2_t5_filter_suche_reset_und_tagesplan():
    daten = [
        _aufgabe(
            "aufgaben/a1.md",
            "A1: Klärung",
            status="Klarung",
            owner="mensch",
            welle=WELLE_3,
        ),
        _aufgabe("aufgaben/a2.md", "A2: Offen"),
        _eintrag(WELLE_2, "W2", "Welle", status="Klarung", owner="mensch"),
        _eintrag("projekt/spec.md", "Technische Spec", "Specification", status="Klarung"),
    ]
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const filterStatus = bei("filter-status");
const filterOwner = bei("filter-owner");
const filterWelle = bei("filter-welle");
const suche = bei("suche-uebersicht");
const zuruecksetzen = bei("filter-zuruecksetzen");

filterStatus.value = "Klarung";
await ausloesen(filterStatus, "change");
const nachStatus = pfade("tabelle");
await ausloesen(zuruecksetzen, "click");

filterOwner.value = "ai";
await ausloesen(filterOwner, "change");
const nachOwner = pfade("tabelle");
await ausloesen(zuruecksetzen, "click");

filterWelle.value = "wellen/w3.md";
await ausloesen(filterWelle, "change");
const nachWelle = pfade("tabelle");
await ausloesen(zuruecksetzen, "click");

suche.value = "W2";
await ausloesen(suche, "input");
const sucheW2 = { text: bei("tabelle").textContent, tabellen: tabellen("tabelle") };
suche.value = "Technische Spec";
await ausloesen(suche, "input");
const sucheSpec = { text: bei("tabelle").textContent, tabellen: tabellen("tabelle") };

await ausloesen(zuruecksetzen, "click");
const nachReset = pfade("tabelle");
const tagesplan = {
  text: bei("uebersicht-tagesplan").textContent,
  marken: sammle(bei("uebersicht-tagesplan")).map((knoten) => knoten.marke),
};
return {
  nachStatus,
  nachOwner,
  nachWelle,
  sucheW2,
  sucheSpec,
  nachReset,
  tagesplan,
  aufrufe: aufrufe.map((aufruf) => aufruf.pfad),
};
""",
        standard_antworten(daten),
    )

    assert ergebnis["nachStatus"] == ["aufgaben/a1.md"]
    assert ergebnis["nachOwner"] == ["aufgaben/a2.md"]
    assert ergebnis["nachWelle"] == ["aufgaben/a1.md"]
    assert ergebnis["sucheW2"] == {"text": KEINE_TREFFER, "tabellen": 0}
    assert ergebnis["sucheSpec"] == {"text": KEINE_TREFFER, "tabellen": 0}
    assert ergebnis["nachReset"] == ["aufgaben/a1.md", "aufgaben/a2.md"]
    assert "Schritt Eins" in ergebnis["tagesplan"]["text"]
    assert "svg" in ergebnis["tagesplan"]["marken"]
    assert f"/api/file?path={TAGESPLAN_PFAD}" in ergebnis["aufrufe"]


@ohne_node
def test_p2_t5_nur_nicht_tasks_ergibt_keine_eintraege():
    daten = [
        _eintrag(WELLE_2, "W2", "Welle"),
        _eintrag("features/f1.md", "Feature 1", "Feature"),
        _eintrag("projekt/spec.md", "Technische Spec", "Specification"),
    ]
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  tabelle: bei("tabelle").textContent,
  tabellen: tabellen("tabelle"),
  klarung: bei("uebersicht-klarung").textContent,
  zuletzt: pfade("uebersicht-zuletzt"),
  fehler: bei("fehler").textContent,
  tagesplan: bei("uebersicht-tagesplan").textContent,
};
""",
        standard_antworten(daten),
    )

    assert ergebnis["tabelle"] == KEINE_EINTRAEGE
    assert ergebnis["tabellen"] == 0
    assert ergebnis["klarung"] == KEINE_KLARUNG
    assert ergebnis["zuletzt"] == []
    assert ergebnis["fehler"] == ""
    assert "Schritt Eins" in ergebnis["tagesplan"]


# --- P2-T6: Andere Ansichten und API bleiben unverändert ------------------


def test_p2_t6_server_uebersicht_bleibt_gemischt(bundle):
    dateien = {
        "aufgaben/a1.md": "---\ntype: Task\ntitle: \"A1: Aufgabe\"\nstatus: Offen\nowner: ai\n---\n\n# Ziel\n",
        "wellen/w2.md": "---\ntype: Welle\ntitle: \"W2\"\nstatus: Offen\nowner: ai\n---\n\n# Ziel\n",
        "features/f1.md": "---\ntype: Feature\ntitle: \"Feature 1\"\nstatus: Offen\nowner: ai\n---\n\n# Ziel\n",
    }
    for pfad, text in dateien.items():
        ziel = bundle / pfad
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(text, encoding="utf-8")
    kaputt = bundle / "aufgaben/kaputt.md"
    kaputt.write_bytes(b"\xff\xfe\x00kaputt")

    client = server.create_app(bundle).test_client()
    uebersicht = {eintrag["path"]: eintrag for eintrag in client.get("/api/overview").get_json()}
    aufgaben = {eintrag["path"]: eintrag for eintrag in client.get("/api/aufgaben").get_json()}
    wellen = {eintrag["path"]: eintrag for eintrag in client.get("/api/wellen").get_json()}

    assert {"aufgaben/a1.md", "wellen/w2.md", "features/f1.md", "aufgaben/kaputt.md"} <= set(uebersicht)
    assert set(aufgaben) == {"aufgaben/a1.md", "aufgaben/kaputt.md"}
    assert set(wellen) == {"wellen/w1.md", "wellen/w2.md"}
    assert aufgaben["aufgaben/kaputt.md"]["typ"] == "unbekannt"
    assert aufgaben["aufgaben/kaputt.md"]["hinweis"] == "nicht lesbar"


@ohne_node
def test_p2_t6_andere_ansichten_und_filterlogik_unveraendert():
    wellen = [_eintrag(WELLE_2, "W2", "Welle"), _eintrag(WELLE_3, "W3", "Welle")]
    aufgaben = [
        _aufgabe("aufgaben/a1.md", "A1: Aufgabe"),
        _eintrag("aufgaben/kaputt.md", "Unlesbar", "unbekannt", schreibgeschuetzt=True),
    ]
    ergebnis = lauf(
        r"""
await liste.ladeWellen();
const wellenPfade = pfade("tabelle-wellen");
await liste.ladeAufgaben();
const aufgabenPfade = pfade("tabelle-aufgaben");
return { wellenPfade, aufgabenPfade };
""",
        {
            "/api/wellen": {"status": 200, "koerper": wellen},
            "/api/aufgaben": {"status": 200, "koerper": aufgaben},
        },
    )

    assert ergebnis["wellenPfade"] == [WELLE_2, WELLE_3]
    assert ergebnis["aufgabenPfade"] == ["aufgaben/a1.md", "aufgaben/kaputt.md"]

    filter_ergebnis = js_liste(
        'liste.filtereEintraege(daten, { status: "Klarung" }).map((eintrag) => eintrag.path)',
        [
            {"path": "aufgaben/a1.md", "typ": "Task", "status": "Klarung"},
            {"path": "wellen/w2.md", "typ": "Welle", "status": "Klarung"},
            {"path": "features/f1.md", "typ": "Feature", "status": "Offen"},
        ],
    )
    assert filter_ergebnis == ["aufgaben/a1.md", "wellen/w2.md"]


# --- P2-T7: Fehler- und Leerfälle -----------------------------------------


@pytest.mark.parametrize(
    ("koerper", "erwartet"),
    [
        (None, LADE_FEHLER),
        ({}, FORMAT_FEHLER),
        (42, FORMAT_FEHLER),
    ],
)
@ohne_node
def test_p2_t7_fehlerantworten_bleiben_fehler(koerper, erwartet):
    antworten = standard_antworten()
    antworten["/api/overview"] = {"status": 200, "koerper": koerper}
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  tabelle: bei("tabelle").textContent,
  zuletzt: bei("uebersicht-zuletzt").textContent,
  klarung: bei("uebersicht-klarung").textContent,
  aufrufe: aufrufe.map((aufruf) => aufruf.pfad),
};
""",
        antworten,
    )

    assert ergebnis["tabelle"] == erwartet
    assert ergebnis["zuletzt"] == erwartet
    assert ergebnis["klarung"] == erwartet
    assert KEINE_EINTRAEGE not in ergebnis["tabelle"]
    assert ergebnis["aufrufe"].count("/api/overview") == 1
    assert not any(pfad.startswith("/api/wellen") for pfad in ergebnis["aufrufe"])


@ohne_node
def test_p2_t7_leere_liste_ergibt_keine_eintraege():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return {
  tabelle: bei("tabelle").textContent,
  klarung: bei("uebersicht-klarung").textContent,
  aufrufe: aufrufe.map((aufruf) => aufruf.pfad),
};
""",
        standard_antworten([]),
    )

    assert ergebnis["tabelle"] == KEINE_EINTRAEGE
    assert ergebnis["klarung"] == KEINE_KLARUNG
    assert ergebnis["aufrufe"].count("/api/overview") == 1


# --- P2-T8: Auswahl bleibt auf Tasks beschränkt ---------------------------


@ohne_node
def test_p2_t8_auswahl_interplay_nur_tasks():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const sichtbareBoxen = boxen("tabelle").map((box) => box.dataset.path);
const a1Box = boxen("tabelle").find((box) => box.dataset.path === "aufgaben/a1.md");
a1Box.checked = true;
await ausloesen(a1Box, "change");
const nachWahl = {
  leisteSichtbar: bei("uebersicht-auswahl").hidden === false,
  anzahl: bei("uebersicht-auswahl-anzahl").textContent,
  zuletzt: pfade("uebersicht-zuletzt"),
  rueckfragen: links("uebersicht-klarung").map((link) => link.href),
};
const aufheben = sammle(bei("uebersicht-auswahl")).find(
  (knoten) => knoten.marke === "button" && knoten.classList.contains("auswahl-aufheben"),
);
await ausloesen(aufheben, "click");
const nachAufheben = {
  leisteSichtbar: bei("uebersicht-auswahl").hidden === false,
  anzahl: bei("uebersicht-auswahl-anzahl").textContent,
};
const a2Box = boxen("tabelle").find((box) => box.dataset.path === "aufgaben/a2.md");
a2Box.checked = true;
await ausloesen(a2Box, "change");
bei("filter-status").value = "Geschlossen";
await ausloesen(bei("filter-status"), "change");
const nachFilter = {
  leisteSichtbar: bei("uebersicht-auswahl").hidden === false,
  anzahl: bei("uebersicht-auswahl-anzahl").textContent,
  zeilen: pfade("tabelle"),
};
return { sichtbareBoxen, nachWahl, nachAufheben, nachFilter };
"""
    )

    assert ergebnis["sichtbareBoxen"] == ["aufgaben/a1.md", "aufgaben/a2.md"]
    assert ergebnis["nachWahl"]["leisteSichtbar"] is True
    assert ergebnis["nachWahl"]["anzahl"] == "1 ausgewählt"
    assert ergebnis["nachWahl"]["zuletzt"] == [
        "aufgaben/a2.md",
        "aufgaben/a1.md",
        "aufgaben/archiv-a1.md",
    ]
    assert ergebnis["nachWahl"]["rueckfragen"] == ["#/detail/aufgaben%2Fa1.md"]
    assert ergebnis["nachAufheben"]["leisteSichtbar"] is False
    assert ergebnis["nachAufheben"]["anzahl"] == "0 ausgewählt"
    assert ergebnis["nachFilter"]["zeilen"] == ["aufgaben/archiv-a1.md"]
    assert ergebnis["nachFilter"]["leisteSichtbar"] is False
    assert ergebnis["nachFilter"]["anzahl"] == "0 ausgewählt"


def test_p2_ohne_innerhtml():
    quelle = lies(LISTE_JS)
    assert "innerHTML" not in quelle
    assert "outerHTML" not in quelle
    assert "insertAdjacentHTML" not in quelle
