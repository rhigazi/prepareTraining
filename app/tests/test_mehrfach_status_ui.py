"""DOM-Prüfungen für Mehrfachauswahl und Statuswechsel in der Übersicht (A62 P4/P5).

Gearbeitet wird mit dem gemeinsamen Mini-DOM-Harness aus ``dom_helfer.py`` und
einem Fetch-Stab; das echte Bundle bleibt unberührt. P5 schreibt die
ausgewählten Aufgaben sequenziell über ``POST /api/meta`` (Menschen-Kanal).
"""

import json
import re
from pathlib import Path

import pytest

from dom_helfer import LISTE_JS, MINI_DOM, lies, node_ausfuehren, ohne_node

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
APP_JS = STATIC_DIR / "js" / "app.js"
DETAIL_JS = STATIC_DIR / "js" / "detail.js"
STYLE_CSS = STATIC_DIR / "style.css"
STATUS_AKTIONEN_JS = STATIC_DIR / "js" / "status_aktionen.js"

AUSWAHL_LEISTE_ID = "uebersicht-auswahl"
AUSWAHL_ANZAHL_ID = "uebersicht-auswahl-anzahl"

OVERVIEW = [
    {
        "path": "aufgaben/a1.md",
        "titel": "A1: Erste",
        "typ": "Task",
        "status": "Klarung",
        "owner": "mensch",
        "welle": "wellen/w1.md",
        "zuletzt_geaendert": "2026-12-10T10:00:00",
        "schreibgeschuetzt": False,
    },
    {
        "path": "aufgaben/a2.md",
        "titel": "A2: Zweite",
        "typ": "Task",
        "status": "Offen",
        "owner": "ai",
        "welle": None,
        "zuletzt_geaendert": "2026-12-11T10:00:00",
        "schreibgeschuetzt": False,
    },
    {
        "path": "wellen/w1.md",
        "titel": "W1: Welle",
        "typ": "Welle",
        "status": "Klarung",
        "owner": "ai",
        "welle": None,
        "zuletzt_geaendert": "2026-12-09T10:00:00",
        "schreibgeschuetzt": False,
    },
    {
        "path": "aufgaben/archiv-a1.md",
        "titel": "Archiv A1",
        "typ": "Task",
        "status": "Geschlossen",
        "owner": "ai",
        "welle": "wellen/w1.md",
        "zuletzt_geaendert": "2026-12-08T10:00:00",
        "schreibgeschuetzt": True,
    },
    {
        "path": "kaputt.md",
        "titel": "Unlesbar",
        "typ": "unbekannt",
        "status": None,
        "owner": None,
        "welle": None,
        "zuletzt_geaendert": None,
        "schreibgeschuetzt": False,
    },
]

WELLEN = [OVERVIEW[2]]
AUFGABEN = [OVERVIEW[0], OVERVIEW[1]]

SEITE = r"""
const ANSICHT = document.createElement("section");
ANSICHT.id = "ansicht-uebersicht";
ANSICHT.dataset.ansicht = "uebersicht";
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
const zuletzt = document.createElement("div");
zuletzt.id = "uebersicht-zuletzt";
const klarung = document.createElement("div");
klarung.id = "uebersicht-klarung";
const tagesplan = document.createElement("div");
tagesplan.id = "uebersicht-tagesplan";
ANSICHT.append(formular, tabelle, zuletzt, klarung, tagesplan);

const ANSICHT_WELLEN = document.createElement("section");
ANSICHT_WELLEN.id = "ansicht-wellen";
ANSICHT_WELLEN._imDokument = true;
const formularWellen = document.createElement("form");
formularWellen.id = "filter-wellen";
const statusWellen = document.createElement("select");
statusWellen.id = "filter-wellen-status";
const ownerWellen = document.createElement("select");
ownerWellen.id = "filter-wellen-owner";
const zuruecksetzenWellen = document.createElement("button");
zuruecksetzenWellen.id = "filter-wellen-zuruecksetzen";
formularWellen.append(statusWellen, ownerWellen, zuruecksetzenWellen);
const tabelleWellen = document.createElement("div");
tabelleWellen.id = "tabelle-wellen";
ANSICHT_WELLEN.append(formularWellen, tabelleWellen);

const ANSICHT_AUFGABEN = document.createElement("section");
ANSICHT_AUFGABEN.id = "ansicht-aufgaben";
ANSICHT_AUFGABEN._imDokument = true;
const formularAufgaben = document.createElement("form");
formularAufgaben.id = "filter-aufgaben";
const statusAufgaben = document.createElement("select");
statusAufgaben.id = "filter-aufgaben-status";
const ownerAufgaben = document.createElement("select");
ownerAufgaben.id = "filter-aufgaben-owner";
const zuruecksetzenAufgaben = document.createElement("button");
zuruecksetzenAufgaben.id = "filter-aufgaben-zuruecksetzen";
formularAufgaben.append(statusAufgaben, ownerAufgaben, zuruecksetzenAufgaben);
const tabelleAufgaben = document.createElement("div");
tabelleAufgaben.id = "tabelle-aufgaben";
ANSICHT_AUFGABEN.append(formularAufgaben, tabelleAufgaben);

for (const id of ["fehler", "meldung"]) {
  const bereich = document.createElement("div");
  bereich.id = id;
  bereich.hidden = true;
  bereich._imDokument = true;
}

globalThis.window = { location: { hash: "#/uebersicht" }, addEventListener: () => {} };

const ANTWORTEN = __ANTWORTEN__;
const aufrufe = [];
globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  aufrufe.push({ pfad: adresse, methode: optionen.method || "GET" });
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


def standard_antworten() -> dict:
    return {
        "/api/overview": {"status": 200, "koerper": OVERVIEW},
        "/api/wellen": {"status": 200, "koerper": WELLEN},
        "/api/aufgaben": {"status": 200, "koerper": AUFGABEN},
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


# --- P5: zustandsbehafteter Fetch-Stab ------------------------------------

P5_STUB = r"""
const antworte = (status, koerper) => ({
  ok: status >= 200 && status < 300,
  status,
  headers: { get: () => "application/json" },
  text: async () => JSON.stringify(koerper ?? null),
});
const stand = ANTWORTEN["/api/overview"].koerper.map((eintrag) => ({ ...eintrag }));
const posts = [];
const abrufe = [];
let postNummer = 0;
let overviewAbrufe = 0;
let metaAntwort = null;
let overviewAntwort = null;
globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  const methode = optionen.method || "GET";
  const koerper = optionen.body ? JSON.parse(optionen.body) : null;
  abrufe.push({ pfad: adresse, methode, koerper });
  if (methode === "POST" && adresse === "/api/meta") {
    postNummer += 1;
    posts.push(koerper);
    if (metaAntwort) {
      const antwort = metaAntwort(postNummer, koerper);
      if (antwort) return antwort;
    }
    const ziel = stand.find((eintrag) => eintrag.path === koerper.path);
    if (ziel && ziel.schreibgeschuetzt !== true) ziel.status = koerper.status;
    return antworte(200, { ok: true });
  }
  if (methode === "GET" && adresse === "/api/overview") {
    overviewAbrufe += 1;
    if (overviewAntwort) {
      const antwort = overviewAntwort(overviewAbrufe);
      if (antwort) return antwort;
    }
    return antworte(200, stand);
  }
  if (methode === "GET" && adresse === "/api/wellen") {
    return antworte(200, ANTWORTEN["/api/wellen"].koerper);
  }
  if (methode === "GET" && adresse === "/api/aufgaben") {
    return antworte(200, ANTWORTEN["/api/aufgaben"].koerper);
  }
  return antworte(404, { error: "Nicht gefunden." });
};
const warteBis = async (bedingung) => {
  for (let versuch = 0; versuch < 200; versuch += 1) {
    if (bedingung()) return true;
    await new Promise((fertig) => setTimeout(fertig, 1));
  }
  return false;
};
const boxen = () =>
  sammle(bei("tabelle")).filter(
    (k) => k.marke === "input" && k.type === "checkbox" && k.classList.contains("auswahl"),
  );
const waehle = async (pfad) => {
  const box = boxen().find((k) => k.dataset.path === pfad);
  box.checked = true;
  await box.ausloesen("change");
};
const statusKnopf = (status) =>
  sammle(bei("uebersicht-auswahl")).find((k) => k.marke === "button" && k.dataset.status === status);
const sichtbarePfade = () =>
  sammle(bei("tabelle"))
    .filter((k) => k.marke === "tr" && k.dataset.path)
    .map((k) => k.dataset.path);
const statusVon = (pfad) => {
  const zeile = sammle(bei("tabelle")).find((k) => k.marke === "tr" && k.dataset.path === pfad);
  if (!zeile) return null;
  return zeile.kinder.filter((k) => k.marke === "td")[2]?.textContent ?? null;
};
const meldeStand = () => ({
  meldung: { sichtbar: bei("meldung").hidden === false, text: bei("meldung").textContent },
  fehler: { sichtbar: bei("fehler").hidden === false, text: bei("fehler").textContent },
});
"""


# --- P4-T1: Checkboxen nur für auswahlfähige Aufgaben ----------------------


@ohne_node
def test_p4_t1_checkboxen_nur_fuer_auswahlfaehige_aufgaben():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const knoten = sammle(bei("tabelle"));
const boxen = knoten.filter(
  (k) => k.marke === "input" && k.type === "checkbox" && k.classList.contains("auswahl"),
);
const zeilen = knoten.filter((k) => k.marke === "tr" && k.dataset.path);
return {
  pfade: boxen.map((k) => k.dataset.path),
  aria: boxen.map((k) => k.getAttribute("aria-label")),
  alleInputs: knoten.filter((k) => k.marke === "input").length,
  zeilen: zeilen.map((z) => z.dataset.path),
  zeilenMitBox: zeilen
    .filter((z) => sammle(z).some((k) => k.marke === "input" && k.type === "checkbox"))
    .map((z) => z.dataset.path),
};
"""
    )

    assert sorted(ergebnis["pfade"]) == ["aufgaben/a1.md", "aufgaben/a2.md"]
    assert ergebnis["alleInputs"] == 2
    assert ergebnis["zeilen"] == [
        "aufgaben/a1.md",
        "aufgaben/a2.md",
        "aufgaben/archiv-a1.md",
    ]
    assert ergebnis["zeilenMitBox"] == ["aufgaben/a1.md", "aufgaben/a2.md"]
    assert ergebnis["aria"] == ["Aufgabe A1: Erste auswählen", "Aufgabe A2: Zweite auswählen"]


@ohne_node
def test_p4_t1_aufgabe_ohne_schreibgeschuetzt_feld_ist_auswahlfaehig():
    ohne_feld = {
        "path": "aufgaben/ohne-feld.md",
        "titel": "A3: Ohne Feld",
        "typ": "Task",
        "status": "Offen",
        "owner": "ai",
        "welle": None,
        "zuletzt_geaendert": "2026-12-12T10:00:00",
    }
    antworten = standard_antworten()
    antworten["/api/overview"] = {"status": 200, "koerper": [ohne_feld]}
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
return sammle(bei("tabelle"))
  .filter((k) => k.marke === "input" && k.type === "checkbox")
  .map((k) => k.dataset.path);
""",
        antworten,
    )
    assert ergebnis == ["aufgaben/ohne-feld.md"]


# --- P4-T2: Aktionsleiste, Zähler, Aufheben --------------------------------


@ohne_node
def test_p4_t2_aktionsleiste_erscheint_mit_zwei_ausgewaehlten():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const knoten = () => sammle(bei("tabelle"));
const boxen = () =>
  knoten().filter((k) => k.marke === "input" && k.type === "checkbox" && k.classList.contains("auswahl"));
const leiste = bei("uebersicht-auswahl");
const anzahl = () =>
  leiste ? sammle(leiste).find((k) => k.id === "uebersicht-auswahl-anzahl") : null;
const knoepfe = leiste ? sammle(leiste).filter((k) => k.marke === "button") : [];
const statusKnoepfe = knoepfe.filter((k) => k.dataset.status);

const vorher = { vorhanden: Boolean(leiste), verborgen: leiste ? leiste.hidden === true : null };

const erste = boxen()[0];
erste.checked = true;
await erste.ausloesen("change");
const nachEins = { verborgen: leiste.hidden === true, text: anzahl()?.textContent ?? null };

const zweite = boxen()[1];
zweite.checked = true;
await zweite.ausloesen("change");
const nachZwei = {
  verborgen: leiste.hidden === true,
  text: anzahl()?.textContent ?? null,
  statusWerte: statusKnoepfe.map((k) => k.dataset.status),
  statusTexte: statusKnoepfe.map((k) => k.textContent),
  sichtbareStatus: statusKnoepfe.filter((k) => !k.hidden && !k.disabled).length,
};

const aufheben = knoepfe.find((k) => k.textContent === "Auswahl aufheben");
await aufheben.ausloesen("click");
return {
  vorher,
  nachEins,
  nachZwei,
  nachAufheben: {
    verborgen: leiste.hidden === true,
    text: anzahl()?.textContent ?? null,
    boxen: boxen().map((k) => k.checked),
  },
};
"""
    )

    assert ergebnis["vorher"] == {"vorhanden": True, "verborgen": True}
    assert ergebnis["nachEins"] == {"verborgen": False, "text": "1 ausgewählt"}
    assert ergebnis["nachZwei"] == {
        "verborgen": False,
        "text": "2 ausgewählt",
        "statusWerte": ["Klarung", "Geschlossen", "Offen"],
        "statusTexte": ["Klarung", "Geschlossen", "Offen"],
        "sichtbareStatus": 3,
    }
    assert ergebnis["nachAufheben"] == {
        "verborgen": True,
        "text": "0 ausgewählt",
        "boxen": [False, False],
    }


# --- P4-T3: Auswahlbereinigung bei Filter-/Such-/Wellenwechsel -------------


@ohne_node
def test_p4_t3_filter_und_suche_bereinigen_die_auswahl():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const leiste = bei("uebersicht-auswahl");
const anzahl = () =>
  sammle(leiste).find((k) => k.id === "uebersicht-auswahl-anzahl")?.textContent ?? null;
const boxen = () =>
  sammle(bei("tabelle"))
    .filter((k) => k.marke === "input" && k.type === "checkbox" && k.classList.contains("auswahl"))
    .map((k) => ({ pfad: k.dataset.path, checked: k.checked }));
const sichtbar = () =>
  sammle(bei("tabelle"))
    .filter((k) => k.marke === "tr" && k.dataset.path)
    .map((k) => k.dataset.path);

for (const index of [0, 1]) {
  const box = sammle(bei("tabelle")).filter(
    (k) => k.marke === "input" && k.type === "checkbox" && k.classList.contains("auswahl"),
  )[index];
  box.checked = true;
  await box.ausloesen("change");
}
const start = { anzahl: anzahl(), boxen: boxen() };

const suche = bei("suche-uebersicht");
suche.value = "Erste";
await suche.ausloesen("input");
const nachSuche = { anzahl: anzahl(), sichtbar: sichtbar(), boxen: boxen() };

suche.value = "";
await suche.ausloesen("input");
const nachSucheLeer = { anzahl: anzahl(), boxen: boxen() };

const status = bei("filter-status");
status.value = "Klarung";
await status.ausloesen("change");
const nachStatusFilter = { anzahl: anzahl(), sichtbar: sichtbar(), boxen: boxen() };

status.value = "";
await status.ausloesen("change");
const zweite = sammle(bei("tabelle")).filter(
  (k) => k.marke === "input" && k.type === "checkbox" && k.dataset.path === "aufgaben/a2.md",
)[0];
zweite.checked = true;
await zweite.ausloesen("change");
const vorWelle = { anzahl: anzahl(), boxen: boxen() };

const welle = bei("filter-welle");
welle.value = "wellen/w1.md";
await welle.ausloesen("change");
return {
  start,
  nachSuche,
  nachSucheLeer,
  nachStatusFilter,
  vorWelle,
  nachWelle: { anzahl: anzahl(), sichtbar: sichtbar(), boxen: boxen(), welleWert: welle.value },
};
"""
    )

    assert ergebnis["start"] == {
        "anzahl": "2 ausgewählt",
        "boxen": [
            {"pfad": "aufgaben/a1.md", "checked": True},
            {"pfad": "aufgaben/a2.md", "checked": True},
        ],
    }
    assert ergebnis["nachSuche"]["anzahl"] == "1 ausgewählt"
    assert ergebnis["nachSuche"]["sichtbar"] == ["aufgaben/a1.md"]
    assert ergebnis["nachSuche"]["boxen"] == [{"pfad": "aufgaben/a1.md", "checked": True}]
    assert ergebnis["nachSucheLeer"]["anzahl"] == "1 ausgewählt"
    assert ergebnis["nachSucheLeer"]["boxen"] == [
        {"pfad": "aufgaben/a1.md", "checked": True},
        {"pfad": "aufgaben/a2.md", "checked": False},
    ]
    assert ergebnis["nachStatusFilter"]["anzahl"] == "1 ausgewählt"
    assert ergebnis["nachStatusFilter"]["sichtbar"] == ["aufgaben/a1.md"]
    assert ergebnis["nachStatusFilter"]["boxen"] == [{"pfad": "aufgaben/a1.md", "checked": True}]
    assert ergebnis["vorWelle"]["anzahl"] == "2 ausgewählt"
    assert ergebnis["nachWelle"]["anzahl"] == "1 ausgewählt"
    assert ergebnis["nachWelle"]["sichtbar"] == ["aufgaben/a1.md", "aufgaben/archiv-a1.md"]
    assert ergebnis["nachWelle"]["boxen"] == [{"pfad": "aufgaben/a1.md", "checked": True}]
    assert ergebnis["nachWelle"]["welleWert"] == "wellen/w1.md"


# --- P4-T4: Keine Checkboxen in anderen Ansichten und Bereichen ------------


@ohne_node
def test_p4_t4_keine_checkboxen_in_anderen_ansichten_und_bereichen():
    ergebnis = lauf(
        r"""
await liste.ladeUebersicht();
const bereich = (id) => sammle(bei(id));
const uebersicht = {
  kopf: kopfzeilen("tabelle"),
  zuletztInputs: bereich("uebersicht-zuletzt").filter((k) => k.marke === "input").length,
  zuletztLeiste: bereich("uebersicht-zuletzt").some((k) => k.id === "uebersicht-auswahl"),
  klarungInputs: bereich("uebersicht-klarung").filter((k) => k.marke === "input").length,
  klarungLeiste: bereich("uebersicht-klarung").some((k) => k.id === "uebersicht-auswahl"),
  leisten: bereich("ansicht-uebersicht").filter((k) => k.id === "uebersicht-auswahl").length,
};
await liste.ladeWellen();
const wellen = {
  inputs: bereich("tabelle-wellen").filter((k) => k.marke === "input").length,
  leiste: bereich("ansicht-wellen").some((k) => k.id === "uebersicht-auswahl"),
  zeilen: bereich("tabelle-wellen").filter((k) => k.marke === "tr" && k.dataset.path).length,
};
await liste.ladeAufgaben();
const aufgaben = {
  inputs: bereich("tabelle-aufgaben").filter((k) => k.marke === "input").length,
  leiste: bereich("ansicht-aufgaben").some((k) => k.id === "uebersicht-auswahl"),
  zeilen: bereich("tabelle-aufgaben").filter((k) => k.marke === "tr" && k.dataset.path).length,
};
return { uebersicht, wellen, aufgaben };
"""
    )

    assert ergebnis["uebersicht"]["kopf"] == ["Titel", "Welle", "Status", "owner", "zuletzt geändert"]
    assert ergebnis["uebersicht"]["zuletztInputs"] == 0
    assert ergebnis["uebersicht"]["zuletztLeiste"] is False
    assert ergebnis["uebersicht"]["klarungInputs"] == 0
    assert ergebnis["uebersicht"]["klarungLeiste"] is False
    assert ergebnis["uebersicht"]["leisten"] == 1
    assert ergebnis["wellen"]["inputs"] == 0
    assert ergebnis["wellen"]["leiste"] is False
    assert ergebnis["wellen"]["zeilen"] > 0
    assert ergebnis["aufgaben"]["inputs"] == 0
    assert ergebnis["aufgaben"]["leiste"] is False
    assert ergebnis["aufgaben"]["zeilen"] > 0


# --- P4-T5: Zeilenklick-Schutz in app.js -----------------------------------


def test_p4_t5_app_js_kennzeichnet_interaktive_ziele():
    quelle = lies(APP_JS)
    treffer = re.search(r'INTERAKTIVE_ZIELE\s*=\s*"([^"]+)"', quelle)
    assert treffer, "INTERAKTIVE_ZIELE fehlt"
    assert [teil.strip() for teil in treffer.group(1).split(",")] == [
        "a",
        "button",
        "input",
        "label",
        "select",
        "textarea",
    ]
    assert re.search(r"export\s+function\s+istInteraktivesZiel\b", quelle)
    assert "istInteraktivesZiel(event.target)" in quelle


@ohne_node
def test_p4_t5_klick_auf_checkbox_oder_knopf_oeffnet_kein_detail():
    skript = (
        MINI_DOM
        + 'document.readyState = "loading";\n'
        + f"const app = await import({json.dumps(APP_JS.as_uri())});\n"
        + r"""
const knoten = (marke, eltern = null) => ({
  marke,
  eltern,
  closest(auswahl) {
    const selektoren = String(auswahl)
      .split(",")
      .map((teil) => teil.trim().split("[")[0]);
    let k = this;
    while (k) {
      if (selektoren.includes(k.marke)) return k;
      k = k.eltern;
    }
    return null;
  },
});
const zeile = knoten("tr");
const zelle = knoten("td", zeile);
const faelle = {
  titel: knoten("span", zelle),
  zeile,
  checkbox: knoten("input", zelle),
  knopf: knoten("button", zelle),
  link: knoten("a", zelle),
  label: knoten("label", zelle),
  select: knoten("select", zelle),
  textarea: knoten("textarea", zelle),
};
const ergebnis = {};
for (const [name, ziel] of Object.entries(faelle)) {
  ergebnis[name] = app.istInteraktivesZiel(ziel);
}
ergebnis.null = app.istInteraktivesZiel(null);
ergebnis.ohneClosest = app.istInteraktivesZiel({});
console.log(JSON.stringify(ergebnis));
"""
    )
    ergebnis = node_ausfuehren(skript)
    assert ergebnis["titel"] is False
    assert ergebnis["zeile"] is False
    for name in ("checkbox", "knopf", "link", "label", "select", "textarea"):
        assert ergebnis[name] is True, name
    assert ergebnis["null"] is False
    assert ergebnis["ohneClosest"] is False


# --- P4-T6: Kein innerHTML, keine neue Abhängigkeit, CSS -------------------


@pytest.mark.parametrize("datei", [LISTE_JS, APP_JS])
def test_p4_t6_keine_html_senken_und_keine_neue_abhaengigkeit(datei):
    quelle = lies(datei)
    for senke in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write(", "eval("):
        assert senke not in quelle, f"{datei.name}: {senke}"
    for modul in re.findall(r'from\s+"([^"]+)"', quelle):
        assert not re.match(r"^(https?:)?//", modul), f"{datei.name}: externe URL {modul}"
        assert modul.startswith("."), f"{datei.name}: {modul}"


def test_p4_t6_liste_nutzt_gemeinsame_statusliste():
    assert STATUS_AKTIONEN_JS.is_file()
    quelle = lies(LISTE_JS)
    assert re.search(
        r'import\s*\{[^}]*\bSTATUS_KNOEPFE\b[^}]*\}\s*from\s*"\./status_aktionen\.js"', quelle
    )
    assert not re.search(r'\[\s*"Klarung"\s*,\s*"Geschlossen"\s*,\s*"Offen"\s*\]', quelle)


@pytest.mark.parametrize(
    "klasse",
    [".auswahl-leiste", ".auswahl-anzahl", ".auswahl-status", "input.auswahl"],
)
def test_p4_t6_css_klassen_vorhanden(klasse):
    assert klasse in lies(STYLE_CSS), f"{klasse} fehlt in style.css"


# --- P5-T1: Zwei Aufgaben auf „Geschlossen“ setzen -------------------------


@ohne_node
def test_p5_t1_zwei_aufgaben_auf_geschlossen_setzen():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await waehle("aufgaben/a2.md");
await statusKnopf("Geschlossen").ausloesen("click");
return {
  posts,
  freigabeFelder: posts.filter((post) => "freigabe" in post).length,
  status: { a1: statusVon("aufgaben/a1.md"), a2: statusVon("aufgaben/a2.md") },
  leisteVerborgen: bei("uebersicht-auswahl").hidden === true,
  boxen: boxen().map((k) => k.checked),
  ...meldeStand(),
  hash: window.location.hash,
  pfade: sichtbarePfade(),
  overviewAbrufe,
  postMethoden: abrufe.filter((a) => a.methode === "POST").map((a) => a.pfad),
};
"""
    )

    assert ergebnis["posts"] == [
        {"path": "aufgaben/a1.md", "status": "Geschlossen"},
        {"path": "aufgaben/a2.md", "status": "Geschlossen"},
    ]
    assert ergebnis["freigabeFelder"] == 0
    assert ergebnis["postMethoden"] == ["/api/meta", "/api/meta"]
    assert ergebnis["overviewAbrufe"] == 2
    assert ergebnis["status"] == {"a1": "Geschlossen", "a2": "Geschlossen"}
    assert ergebnis["leisteVerborgen"] is True
    assert ergebnis["boxen"] == [False, False]
    assert ergebnis["meldung"] == {
        "sichtbar": True,
        "text": "2 Aufgaben auf „Geschlossen“ gesetzt.",
    }
    assert ergebnis["fehler"] == {"sichtbar": False, "text": ""}
    assert ergebnis["hash"] == "#/uebersicht"


# --- P5-T2: Einzelne Aufgabe auf „Offen“ (Singular) ------------------------


@ohne_node
def test_p5_t2_einzelne_aufgabe_auf_offen_setzen():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await statusKnopf("Offen").ausloesen("click");
return {
  posts,
  status: { a1: statusVon("aufgaben/a1.md"), a2: statusVon("aufgaben/a2.md") },
  leisteVerborgen: bei("uebersicht-auswahl").hidden === true,
  boxen: boxen().map((k) => k.checked),
  ...meldeStand(),
  hash: window.location.hash,
  hatTabelle: sammle(bei("tabelle")).some((k) => k.marke === "table"),
};
"""
    )

    assert ergebnis["posts"] == [{"path": "aufgaben/a1.md", "status": "Offen"}]
    assert ergebnis["status"] == {"a1": "Offen", "a2": "Offen"}
    assert ergebnis["leisteVerborgen"] is True
    assert ergebnis["boxen"] == [False, False]
    assert ergebnis["meldung"] == {"sichtbar": True, "text": "1 Aufgabe auf „Offen“ gesetzt."}
    assert ergebnis["fehler"] == {"sichtbar": False, "text": ""}
    assert ergebnis["hash"] == "#/uebersicht"
    assert ergebnis["hatTabelle"] is True


# --- P5-T3: Filter, Suche und Welle bleiben erhalten -----------------------


@ohne_node
def test_p5_t3_filter_suche_und_welle_bleiben_erhalten():
    a1 = {**OVERVIEW[0]}
    a3 = {
        "path": "aufgaben/a3.md",
        "titel": "A3: Erste Zusatz",
        "typ": "Task",
        "status": "Klarung",
        "owner": "ai",
        "welle": "wellen/w1.md",
        "zuletzt_geaendert": "2026-12-07T10:00:00",
        "schreibgeschuetzt": False,
    }
    w1 = {**OVERVIEW[2]}
    antworten = standard_antworten()
    antworten["/api/overview"] = {"status": 200, "koerper": [a1, a3, w1]}
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
const suche = bei("suche-uebersicht");
suche.value = "Erste";
await suche.ausloesen("input");
const status = bei("filter-status");
status.value = "Klarung";
await status.ausloesen("change");
const welle = bei("filter-welle");
welle.value = "wellen/w1.md";
await welle.ausloesen("change");
const vorher = { sichtbar: sichtbarePfade(), suche: suche.value, status: status.value, welle: welle.value };
await waehle("aufgaben/a1.md");
await statusKnopf("Geschlossen").ausloesen("click");
return {
  vorher,
  nachher: {
    sichtbar: sichtbarePfade(),
    suche: suche.value,
    status: status.value,
    welle: welle.value,
    ...meldeStand(),
    leisteVerborgen: bei("uebersicht-auswahl").hidden === true,
    hash: window.location.hash,
    standStatus: stand.find((e) => e.path === "aufgaben/a1.md")?.status ?? null,
  },
  posts,
};
""",
        antworten,
    )

    assert ergebnis["vorher"] == {
        "sichtbar": ["aufgaben/a1.md", "aufgaben/a3.md"],
        "suche": "Erste",
        "status": "Klarung",
        "welle": "wellen/w1.md",
    }
    assert ergebnis["posts"] == [{"path": "aufgaben/a1.md", "status": "Geschlossen"}]
    assert ergebnis["nachher"] == {
        "sichtbar": ["aufgaben/a3.md"],
        "suche": "Erste",
        "status": "Klarung",
        "welle": "wellen/w1.md",
        "meldung": {"sichtbar": True, "text": "1 Aufgabe auf „Geschlossen“ gesetzt."},
        "fehler": {"sichtbar": False, "text": ""},
        "leisteVerborgen": True,
        "hash": "#/uebersicht",
        "standStatus": "Geschlossen",
    }


# --- P5-T4: Alle 403 (kein Erfolg, kein falscher Status) -------------------


@ohne_node
def test_p5_t4_alle_403_melden_keine_aenderung():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await waehle("aufgaben/a2.md");
metaAntwort = () => antworte(403, { error: "Schreibgeschützt." });
await statusKnopf("Geschlossen").ausloesen("click");
return {
  posts,
  overviewAbrufe,
  status: { a1: statusVon("aufgaben/a1.md"), a2: statusVon("aufgaben/a2.md") },
  boxen: boxen().map((k) => k.checked),
  leiste: {
    verborgen: bei("uebersicht-auswahl").hidden === true,
    text: sammle(bei("uebersicht-auswahl")).find((k) => k.id === "uebersicht-auswahl-anzahl")?.textContent ?? null,
  },
  ...meldeStand(),
};
"""
    )

    assert ergebnis["posts"] == [
        {"path": "aufgaben/a1.md", "status": "Geschlossen"},
        {"path": "aufgaben/a2.md", "status": "Geschlossen"},
    ]
    assert ergebnis["overviewAbrufe"] == 1
    assert ergebnis["status"] == {"a1": "Klarung", "a2": "Offen"}
    assert ergebnis["boxen"] == [True, True]
    assert ergebnis["leiste"] == {"verborgen": False, "text": "2 ausgewählt"}
    assert ergebnis["meldung"] == {"sichtbar": False, "text": ""}
    assert ergebnis["fehler"] == {
        "sichtbar": True,
        "text": "Keine Aufgabe geändert. Nicht geändert (2): „A1: Erste“, „A2: Zweite“.",
    }
    assert "Schreibgeschützt." not in ergebnis["fehler"]["text"]


# --- P5-T5: Teilfehler (erste 200, zweite 409) -----------------------------


@ohne_node
def test_p5_t5_teilfehler_trennt_geaendert_und_nicht_geaendert():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await waehle("aufgaben/a2.md");
metaAntwort = (nummer) => (nummer === 2 ? antworte(409, { error: "Gesperrt." }) : null);
await statusKnopf("Geschlossen").ausloesen("click");
return {
  posts,
  overviewAbrufe,
  status: { a1: statusVon("aufgaben/a1.md"), a2: statusVon("aufgaben/a2.md") },
  boxen: boxen().map((k) => ({ pfad: k.dataset.path, checked: k.checked })),
  leiste: {
    verborgen: bei("uebersicht-auswahl").hidden === true,
    text: sammle(bei("uebersicht-auswahl")).find((k) => k.id === "uebersicht-auswahl-anzahl")?.textContent ?? null,
  },
  suche: bei("suche-uebersicht").value,
  statusFilter: bei("filter-status").value,
  ...meldeStand(),
};
"""
    )

    assert ergebnis["posts"] == [
        {"path": "aufgaben/a1.md", "status": "Geschlossen"},
        {"path": "aufgaben/a2.md", "status": "Geschlossen"},
    ]
    assert ergebnis["overviewAbrufe"] == 2
    assert ergebnis["status"] == {"a1": "Geschlossen", "a2": "Offen"}
    assert ergebnis["boxen"] == [
        {"pfad": "aufgaben/a1.md", "checked": False},
        {"pfad": "aufgaben/a2.md", "checked": True},
    ]
    assert ergebnis["leiste"] == {"verborgen": False, "text": "1 ausgewählt"}
    assert ergebnis["meldung"] == {"sichtbar": False, "text": ""}
    fehler = ergebnis["fehler"]
    assert fehler["sichtbar"] is True
    assert "Geändert (1): „A1: Erste“" in fehler["text"]
    assert "Nicht geändert (1): „A2: Zweite“" in fehler["text"]
    assert "Gesperrt." not in fehler["text"]
    assert ergebnis["suche"] == ""
    assert ergebnis["statusFilter"] == ""


# --- P5-T6: Busy-Schutz gegen Doppel-/Parallelklick ------------------------


@ohne_node
def test_p5_t6_doppelklick_erzeugt_je_aufgabe_nur_einen_post():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await waehle("aufgaben/a2.md");
const originalFetch = globalThis.fetch;
const offene = [];
globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  const methode = optionen.method || "GET";
  if (methode === "POST" && adresse === "/api/meta") {
    const koerper = JSON.parse(optionen.body);
    posts.push(koerper);
    await new Promise((fertig) => offene.push(fertig));
    const ziel = stand.find((eintrag) => eintrag.path === koerper.path);
    if (ziel) ziel.status = koerper.status;
    return antworte(200, { ok: true });
  }
  return originalFetch(pfad, optionen);
};
const knopf = statusKnopf("Geschlossen");
const lauf1 = knopf.ausloesen("click");
const lauf2 = knopf.ausloesen("click");
await warteBis(() => posts.length === 1 && offene.length === 1);
const waehrend = {
  posts: posts.length,
  knoepfeDisabled: sammle(bei("uebersicht-auswahl"))
    .filter((k) => k.marke === "button")
    .every((k) => k.disabled === true),
  boxenDisabled: boxen().every((k) => k.disabled === true),
};
offene.shift()();
await warteBis(() => posts.length === 2 && offene.length === 1);
const nachErstemPost = posts.length;
offene.shift()();
await Promise.all([lauf1, lauf2]);
return {
  waehrend,
  nachErstemPost,
  danach: {
    posts: posts.length,
    pfade: posts.map((p) => p.path),
    knoepfeDisabled: sammle(bei("uebersicht-auswahl"))
      .filter((k) => k.marke === "button")
      .some((k) => k.disabled === true),
    boxenDisabled: boxen().some((k) => k.disabled === true),
  },
  ...meldeStand(),
};
"""
    )

    assert ergebnis["waehrend"] == {
        "posts": 1,
        "knoepfeDisabled": True,
        "boxenDisabled": True,
    }
    assert ergebnis["nachErstemPost"] == 2
    assert ergebnis["danach"] == {
        "posts": 2,
        "pfade": ["aufgaben/a1.md", "aufgaben/a2.md"],
        "knoepfeDisabled": False,
        "boxenDisabled": False,
    }
    assert ergebnis["meldung"] == {
        "sichtbar": True,
        "text": "2 Aufgaben auf „Geschlossen“ gesetzt.",
    }


# --- P5-T7: Fehlerquelle und Neulade-Fehler --------------------------------


@ohne_node
def test_p5_t7_fehler_nur_aus_zusammenfassung_und_neuladefehler_kein_erfolg():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
metaAntwort = () => antworte(403, { error: "Schreibgeschützt." });
await statusKnopf("Offen").ausloesen("click");
const nachSchreibfehler = { ...meldeStand(), checkbox: boxen()[0].checked };

await waehle("aufgaben/a1.md");
metaAntwort = null;
overviewAntwort = (nummer) => (nummer >= 2 ? antworte(500, { error: "Server kaputt." }) : null);
await statusKnopf("Offen").ausloesen("click");
return {
  nachSchreibfehler,
  posts,
  afterReload: {
    ...meldeStand(),
    leisteVerborgen: bei("uebersicht-auswahl").hidden === true,
  },
};
"""
    )

    assert ergebnis["nachSchreibfehler"] == {
        "meldung": {"sichtbar": False, "text": ""},
        "fehler": {
            "sichtbar": True,
            "text": "Keine Aufgabe geändert. Nicht geändert (1): „A1: Erste“.",
        },
        "checkbox": True,
    }
    assert "Schreibgeschützt." not in ergebnis["nachSchreibfehler"]["fehler"]["text"]
    assert ergebnis["posts"][0] == {"path": "aufgaben/a1.md", "status": "Offen"}
    after = ergebnis["afterReload"]
    assert after["meldung"] == {"sichtbar": False, "text": ""}
    assert after["fehler"] == {
        "sichtbar": True,
        "text": "Die Übersicht konnte nach dem Statuswechsel nicht neu geladen werden.",
    }
    assert "gesetzt." not in after["fehler"]["text"]
    assert after["leisteVerborgen"] is True


# --- P5-T8: Detail, Zeilenklick und andere Ansichten bleiben unverändert ---


def test_p5_t8_detail_statuswechsel_unveraendert():
    quelle = lies(DETAIL_JS)
    assert re.search(r'import\s*\{[^}]*\bpostJson\b[^}]*\}\s*from\s*"\./api\.js"', quelle)
    assert 'postJson("/api/meta"' in quelle
    assert "STATUS_KNOEPFE" in quelle
    # A36-Kommentar spiegelt die neue Wahrheit der Listen (A62).
    assert "Listen haben keine Schreibaktionen" not in quelle


@ohne_node
def test_p5_t8_nach_reload_bleiben_zeilen_klickbar_und_andere_ansichten_ohne_bulk():
    ergebnis = lauf(
        P5_STUB
        + r"""
await liste.ladeUebersicht();
await waehle("aufgaben/a1.md");
await statusKnopf("Offen").ausloesen("click");
const zeilen = sichtbarePfade();
const ersteZelle = (() => {
  const zeile = sammle(bei("tabelle")).find((k) => k.marke === "tr" && k.dataset.path === "aufgaben/a1.md");
  return zeile ? zeile.kinder.filter((k) => k.marke === "td")[0]?.textContent ?? null : null;
})();
const tagesplanInhalt = bei("uebersicht-tagesplan").kinder.length;
await liste.ladeWellen();
await liste.ladeAufgaben();
const bereich = (id) => sammle(bei(id));
return {
  zeilen,
  ersteZelle,
  tagesplanInhalt,
  wellenBulk: bereich("ansicht-wellen").filter(
    (k) => k.classList.contains("auswahl") || k.classList.contains("auswahl-status"),
  ).length,
  aufgabenBulk: bereich("ansicht-aufgaben").filter(
    (k) => k.classList.contains("auswahl") || k.classList.contains("auswahl-status"),
  ).length,
  uebersichtLeiste: bereich("ansicht-uebersicht").filter((k) => k.id === "uebersicht-auswahl").length,
};
"""
    )

    assert ergebnis["zeilen"] == [
        "aufgaben/a1.md",
        "aufgaben/a2.md",
        "aufgaben/archiv-a1.md",
    ]
    assert "A1: Erste" in ergebnis["ersteZelle"]
    assert ergebnis["tagesplanInhalt"] > 0
    assert ergebnis["wellenBulk"] == 0
    assert ergebnis["aufgabenBulk"] == 0
    assert ergebnis["uebersichtLeiste"] == 1
