import {
  getJson,
  getJsonLeise,
  loescheFehler,
  loescheMeldung,
  postJsonLeise,
  zeigeFehler,
  zeigeMeldung,
} from "./api.js";
import { STATUS_KNOEPFE } from "./status_aktionen.js";

const SPALTEN = ["Titel", "Status", "owner", "zuletzt geändert"];
// A31: eigene Wellen-Spalte für Übersicht und Aufgabenliste (nach dem Titel).
const WELLE_SPALTE = "Welle";
// Top 5 zuletzt geänderte Punkte gemäß US-1-AC4.
const ZULETZT_ANZAHL = 5;
const KEINE_ANGABE = "—";
// A64: API-Typwert für Aufgaben; die Übersicht führt nur diese Einträge.
const TYP_AUFGABE = "Task";
// A28: Marke für Aufgaben ohne gültige Kennung (``neu`` aus der Lese-API).
const MARKE_NEU = "neu";
// A29: Freigabe-Status der Wellen in der Titel-Zelle (nur Wellen-Ansicht, keine neue Spalte).
const MARKE_FREIGEGEBEN = "freigegeben";
const MARKE_NICHT_FREIGEGEBEN = "nicht freigegeben";
const LEER_TABELLE = "Keine Einträge.";
const LEER_TREFFER = "Keine Treffer.";
const LEER_KLARUNG = "Keine offenen Rückfragen.";
const LADE_FEHLER = "Einträge konnten nicht geladen werden.";
const FORMAT_FEHLER = "Einträge haben ein unerwartetes Format.";

// Wellen-Filter: „Alle" (leer) plus die Wellen des geladenen Bestands.
const WELLE_OHNE = "ohne";
const WELLE_ALLE_TEXT = "Alle";
const WELLE_OHNE_TEXT = "ohne Welle";
const WELLEN_ORDNER = "wellen/";

// A60 P5: lesender Tagesplan-Block in der Übersicht (kein eigener Endpunkt).
const TAGESPLAN_PFAD = "sessions/tagesplan.md";
const TAGESPLAN_URL = `/api/file?path=${TAGESPLAN_PFAD}`;
const TAGESPLAN_CONTAINER = "uebersicht-tagesplan";
const TAGESPLAN_FEHLT = "Tagesplan fehlt";

// A62: Mehrfachauswahl in der Übersicht (nur auswahlfähige Aufgaben).
const AUSWAHL_LEISTE_ID = "uebersicht-auswahl";
const AUSWAHL_ANZAHL_ID = "uebersicht-auswahl-anzahl";
const STATUS_ENDPUNKT = "/api/meta";
const NEULADE_FEHLER =
  "Die Übersicht konnte nach dem Statuswechsel nicht neu geladen werden.";

// Übersicht, Wellen und Aufgaben teilen sich dieselbe Listendarstellung.
const ANSICHTEN = {
  uebersicht: {
    pfad: "/api/overview",
    tabelle: "tabelle",
    formular: "filter",
    status: "filter-status",
    owner: "filter-owner",
    welle: "filter-welle",
    welleSpalte: true,
    freigabeMarke: false,
    suche: "suche-uebersicht",
    zuruecksetzen: "filter-zuruecksetzen",
    nurAufgaben: true,
  },
  wellen: {
    pfad: "/api/wellen",
    tabelle: "tabelle-wellen",
    formular: "filter-wellen",
    status: "filter-wellen-status",
    owner: "filter-wellen-owner",
    welle: null,
    welleSpalte: false,
    freigabeMarke: true,
    suche: "suche-wellen",
    zuruecksetzen: "filter-wellen-zuruecksetzen",
  },
  aufgaben: {
    pfad: "/api/aufgaben",
    tabelle: "tabelle-aufgaben",
    formular: "filter-aufgaben",
    status: "filter-aufgaben-status",
    owner: "filter-aufgaben-owner",
    welle: "filter-welle-aufgaben",
    welleSpalte: true,
    freigabeMarke: false,
    suche: "suche-aufgaben",
    zuruecksetzen: "filter-aufgaben-zuruecksetzen",
  },
};

const datenProAnsicht = new Map();
const initialisierteFilter = new Set();
// Für den Wellen-Filter ermittelte Wellen je Ansicht (A31-H1: unabhängig vom
// Filterformular gefüllt, damit die Spalte „Welle" auch ohne Formular Titel zeigt).
const wellenProAnsicht = new Map();

// Wellen-Metadaten aus bereits geladenen Daten (kein zusätzlicher Request):
// die Übersicht enthält alle Wellen, die Aufgabenliste referenziert sie.
let bekannteWellen = [];
// Pfad → Wellen-Titel für die Spalte „Welle" (aus denselben Daten gefüllt).
const wellenTitel = new Map();
// Vollständiger Wellen-Bestand bereits geladen (Übersicht/Wellenliste oder
// Nachladen per `/api/wellen`, A27-F1).
let wellenBestandVollstaendig = false;
let wellenNachtragAktiv = false;

// A62: Ausgewählte Pfade der Übersichtstabelle (nur auswahlfähige Aufgaben).
const auswahlUebersicht = new Set();
// Sperre gegen Doppel-/Parallelklick während laufender Statuswechsel (A62).
let statusAktionAktiv = false;

// Durchsuchbare Felder aus `/api/overview`; „zuletzt geändert" gehört bewusst
// nicht dazu (Datumsrecherche ist nicht Teil der Anforderung).
const SUCHFELDER = ["titel", "path", "typ", "status", "owner", "hinweis", "welle"];

/**
 * Normalisiert Text für den Vergleich: Kleinschreibung, `ß`→`ss` und
 * NFD-Faltung, damit „prufung" auch „Prüfung" und „strasse" auch „Straße" trifft.
 */
function normalisiere(wert) {
  return String(wert ?? "")
    .toLowerCase()
    .replace(/ß/g, "ss")
    .normalize("NFD")
    .replace(/\p{M}/gu, "");
}

/** Zerlegt die Sucheingabe in getrimmte Begriffe; Leerraum trennt (UND). */
function suchbegriffe(suche) {
  return normalisiere(suche).split(/\s+/).filter(Boolean);
}

/**
 * Prüft, ob ein Eintrag alle Suchbegriffe enthält. Verglichen wird literarisch
 * über `includes` — kein `RegExp`, damit Sonderzeichen nicht crashen.
 */
function passtZurSuche(eintrag, begriffe) {
  if (begriffe.length === 0) return true;

  const text = normalisiere(SUCHFELDER.map((feld) => eintrag?.[feld]).join("\n"));
  return begriffe.every((begriff) => text.includes(begriff));
}

/**
 * A64: Behält nur Aufgaben (``typ === "Task"``); Nichtlisten werden
 * unverändert durchgereicht, die Eingabe bleibt unberührt.
 */
export function nurAufgaben(eintraege) {
  return Array.isArray(eintraege)
    ? eintraege.filter((eintrag) => eintrag?.typ === TYP_AUFGABE)
    : eintraege;
}

/**
 * Filtert Einträge nach UI-Status, owner, Suchbegriffen und Welle; leere Werte
 * bedeuten „alle". `owner: "ohne"` trifft Einträge ohne Zuständigkeit,
 * `welle: "ohne"` Einträge ohne Wellen-Zuordnung.
 */
export function filtereEintraege(
  eintraege,
  { status = "", owner = "", suche = "", welle = "" } = {},
) {
  if (!Array.isArray(eintraege)) return [];

  const begriffe = suchbegriffe(suche);

  return eintraege.filter((eintrag) => {
    if (!passtZurSuche(eintrag, begriffe)) return false;
    if (status && eintrag?.status !== status) return false;
    if (!passtZurWelle(eintrag, welle)) return false;
    if (!owner) return true;
    if (owner === "ohne") return !eintrag?.owner;
    return eintrag?.owner === owner;
  });
}

/** Wellen-Filter: exakte Pfadgleichheit; „ohne" trifft Einträge ohne ``welle``. */
function passtZurWelle(eintrag, welle) {
  if (!welle) return true;
  if (welle === WELLE_OHNE) return !eintrag?.welle;
  return eintrag?.welle === welle;
}

/**
 * Entscheidet, was die Tabelle zeigt: Fehlerzustand hat Vorrang vor Filter- und
 * Leerzustand. Eine Antwort, die kein Array ist, wird als Formatfehler gemeldet
 * statt als leere Liste getarnt.
 */
export function waehleAnzeige(
  daten,
  { status = "", owner = "", suche = "", welle = "" } = {},
) {
  if (daten === null) return { art: "fehler", text: LADE_FEHLER, eintraege: [] };
  if (!Array.isArray(daten)) return { art: "fehler", text: FORMAT_FEHLER, eintraege: [] };

  const eintraege = filtereEintraege(daten, { status, owner, suche, welle });
  if (eintraege.length === 0) {
    // „Keine Treffer." nur bei gesetztem Suchbegriff und vorhandenen Daten;
    // sonst bleibt es beim A11-Leerzustand „Keine Einträge.".
    const ohneTreffer = daten.length > 0 && suchbegriffe(suche).length > 0;
    return { art: "leer", text: ohneTreffer ? LEER_TREFFER : LEER_TABELLE, eintraege };
  }

  return { art: "tabelle", text: "", eintraege };
}

/** Formatiert einen ISO-Zeitstempel lokal; fehlende/ungültige Werte als „—". */
export function formatiereZeitstempel(wert) {
  if (!wert) return KEINE_ANGABE;

  const datum = new Date(wert);
  if (Number.isNaN(datum.getTime())) return KEINE_ANGABE;

  return new Intl.DateTimeFormat("de-DE", {
    dateStyle: "short",
    timeStyle: "short",
  }).format(datum);
}

/**
 * Formatiert den abgeleiteten Arbeitsstatus als „<Label>: <Text>".
 * Fehlt eines der Teile, steht nur das andere; ohne Angabe bleibt es leer
 * (dann entsteht keine Zeile). Unbekannte Rollen kommen unverändert an.
 */
export function formatiereArbeitsstand(quelle) {
  if (quelle === null || typeof quelle !== "object" || Array.isArray(quelle)) return "";

  const label = textWert(quelle.arbeitsrolle_label) || textWert(quelle.arbeitsrolle);
  const inhalt = textWert(quelle.arbeitsstatus);
  if (label && inhalt) return `${label}: ${inhalt}`;
  return label || inhalt;
}

function textWert(wert) {
  return typeof wert === "string" ? wert.trim() : "";
}

/** Sortiert absteigend nach „zuletzt geändert", Tie-Breaker `path`. */
export function sortiereNachAenderung(eintraege) {
  if (!Array.isArray(eintraege)) return [];

  return [...eintraege].sort((links, rechts) => {
    const zeitLinks = zeitwert(links);
    const zeitRechts = zeitwert(rechts);
    if (zeitLinks !== zeitRechts) return zeitRechts - zeitLinks;
    return String(links?.path ?? "").localeCompare(String(rechts?.path ?? ""));
  });
}

function zeitwert(eintrag) {
  const datum = new Date(eintrag?.zuletzt_geaendert ?? "");
  return Number.isNaN(datum.getTime()) ? 0 : datum.getTime();
}

function erstelleZelle(text, tag = "td") {
  const zelle = document.createElement(tag);
  zelle.textContent = text;
  return zelle;
}

function erstelleStatusZelle(eintrag) {
  const zelle = document.createElement("td");
  const status = eintrag?.status;
  if (!status) {
    zelle.textContent = KEINE_ANGABE;
    return zelle;
  }

  const marke = document.createElement("span");
  marke.classList.add("status");
  if (status === "Klarung") marke.classList.add("status--klarung");
  if (status === "Geschlossen") marke.classList.add("status--geschlossen");
  marke.textContent = status;
  zelle.append(marke);

  if (eintrag?.hinweis) {
    zelle.append(document.createTextNode(` (${eintrag.hinweis})`));
  }

  // Arbeitsstatus (A30): nur Aufgaben, nur bei ableitbarer Angabe.
  const arbeitsstand = eintrag?.typ === "Task" ? formatiereArbeitsstand(eintrag) : "";
  if (arbeitsstand) {
    const zeile = document.createElement("div");
    zeile.classList.add("arbeitsstand");
    zeile.textContent = arbeitsstand;
    zelle.append(zeile);
  }
  return zelle;
}

function erstelleOwnerZelle(eintrag) {
  const zelle = document.createElement("td");
  const owner = eintrag?.owner;
  if (!owner) {
    zelle.textContent = KEINE_ANGABE;
    return zelle;
  }

  const marke = document.createElement("span");
  marke.classList.add("owner");
  marke.textContent = owner;
  zelle.append(marke);
  return zelle;
}

function erstelleZeitZelle(eintrag) {
  const zelle = erstelleZelle(formatiereZeitstempel(eintrag?.zuletzt_geaendert));
  if (eintrag?.zuletzt_geaendert) zelle.title = eintrag.zuletzt_geaendert;
  return zelle;
}

/** Spaltenköpfe je Ansicht; ohne Wellen-Spalte bleibt es bei den vier A11-Spalten. */
function spaltenFuer(mitWelle) {
  if (!mitWelle) return SPALTEN;
  return [SPALTEN[0], WELLE_SPALTE, ...SPALTEN.slice(1)];
}

/**
 * Zelle „Welle": sichtbarer Wellen-Titel, Tooltip = Pfad; ohne Zuordnung „—";
 * ist kein Titel bekannt (dangling, Deep-Link), steht der Pfad als Fallback.
 */
function erstelleWelleZelle(eintrag) {
  const zelle = document.createElement("td");
  const pfad = typeof eintrag?.welle === "string" ? eintrag.welle.trim() : "";
  if (!pfad) {
    zelle.textContent = KEINE_ANGABE;
    return zelle;
  }

  zelle.textContent = wellenTitel.get(pfad) || pfad;
  zelle.title = pfad;
  return zelle;
}

/** Marke in der Titel-Zelle (bestehende Status-Pille, keine neue Spalte). */
function erstelleMarke(text) {
  const marke = document.createElement("span");
  marke.classList.add("status");
  marke.textContent = text;
  return marke;
}

/**
 * A62: Nur Aufgaben ohne Schreibschutz sind auswahlfähig; Wellen, unlesbare
 * Einträge und schreibgeschützte Zeilen bleiben außen vor.
 */
function istAuswahlfaehig(eintrag) {
  return eintrag?.typ === "Task" && eintrag?.schreibgeschuetzt !== true;
}

function erstelleAuswahlBox(eintrag) {
  const box = document.createElement("input");
  box.type = "checkbox";
  box.classList.add("auswahl");
  box.dataset.path = eintrag.path;
  box.checked = auswahlUebersicht.has(eintrag.path);
  box.disabled = statusAktionAktiv;
  box.setAttribute("aria-label", `Aufgabe ${eintrag?.titel || KEINE_ANGABE} auswählen`);
  box.addEventListener("change", () => {
    if (box.checked) auswahlUebersicht.add(eintrag.path);
    else auswahlUebersicht.delete(eintrag.path);
    aktualisiereAuswahlLeiste();
  });
  return box;
}

/**
 * Titel-Zelle mit optionalen Marken: „neu" für Aufgaben ohne Kennung (A28),
 * „freigegeben"/„nicht freigegeben" für Wellen (A29, nur Wellen-Ansicht) und
 * einer Checkbox für auswahlfähige Aufgaben der Übersicht (A62).
 */
function erstelleTitelZelle(eintrag, { mitFreigabeMarke = false, mitAuswahl = false } = {}) {
  const titel = eintrag?.titel || KEINE_ANGABE;
  const marken = [];
  if (eintrag?.neu === true) marken.push(MARKE_NEU);
  if (mitFreigabeMarke && eintrag?.typ === "Welle") {
    marken.push(eintrag?.freigabe === true ? MARKE_FREIGEGEBEN : MARKE_NICHT_FREIGEGEBEN);
  }
  const auswahlBox = mitAuswahl && istAuswahlfaehig(eintrag) ? erstelleAuswahlBox(eintrag) : null;
  if (marken.length === 0 && !auswahlBox) return erstelleZelle(titel);

  const zelle = document.createElement("td");
  if (auswahlBox) zelle.append(auswahlBox);
  zelle.append(document.createTextNode(titel));
  for (const text of marken) {
    zelle.append(document.createTextNode(" "), erstelleMarke(text));
  }
  return zelle;
}

/**
 * Baut die Tabelle aus API-Einträgen; `mitWelle` ergänzt die Spalte „Welle",
 * `mitAuswahl` ergänzt die Checkbox auswahlfähiger Aufgaben (nur Übersicht).
 */
export function erstelleTabelle(
  eintraege,
  { mitWelle = false, mitFreigabeMarke = false, mitAuswahl = false } = {},
) {
  const tabelle = document.createElement("table");
  tabelle.classList.add("tabelle");

  const kopf = tabelle.createTHead().insertRow();
  for (const spalte of spaltenFuer(mitWelle)) {
    const zelle = erstelleZelle(spalte, "th");
    zelle.scope = "col";
    kopf.append(zelle);
  }

  const koerper = tabelle.createTBody();
  for (const eintrag of eintraege) {
    const zeile = koerper.insertRow();
    if (eintrag?.path) zeile.dataset.path = eintrag.path;
    if (eintrag?.status === "Klarung") zeile.classList.add("klarung");
    zeile.append(erstelleTitelZelle(eintrag, { mitFreigabeMarke, mitAuswahl }));
    if (mitWelle) zeile.append(erstelleWelleZelle(eintrag));
    zeile.append(
      erstelleStatusZelle(eintrag),
      erstelleOwnerZelle(eintrag),
      erstelleZeitZelle(eintrag),
    );
  }
  return tabelle;
}

function erstelleHinweis(text) {
  const hinweis = document.createElement("p");
  hinweis.classList.add("leer");
  hinweis.textContent = text;
  return hinweis;
}

function zeichneTabelle(bereich, eintraege, mitWelle) {
  if (!bereich) return;

  // Kein eigener Leerzustand: den trägt bereits die Haupttabelle, sonst
  // erscheint „Keine Einträge." doppelt auf der Übersicht (A25-Befund 2).
  bereich.replaceChildren();
  if (eintraege.length === 0) return;
  bereich.append(erstelleTabelle(eintraege, { mitWelle }));
}

function zeichneRueckfragen(bereich, eintraege) {
  if (!bereich) return;

  bereich.replaceChildren();
  if (eintraege.length === 0) {
    bereich.append(erstelleHinweis(LEER_KLARUNG));
    return;
  }

  const liste = document.createElement("ul");
  liste.classList.add("liste");
  for (const eintrag of eintraege) {
    const punkt = document.createElement("li");
    const titel = eintrag?.titel || KEINE_ANGABE;
    if (eintrag?.path) {
      const link = document.createElement("a");
      link.href = `#/detail/${encodeURIComponent(eintrag.path)}`;
      link.textContent = titel;
      punkt.append(link);
    } else {
      punkt.textContent = titel;
    }
    liste.append(punkt);
  }
  bereich.append(liste);
}

function tagesplanZeile(beschriftung, inhalt) {
  const punkt = document.createElement("li");
  const label = document.createElement("strong");
  label.textContent = `${beschriftung}: `;
  punkt.append(label, document.createTextNode(inhalt));
  return punkt;
}

function beschreibeTagesplanNaechster(naechster) {
  if (!naechster || typeof naechster !== "object" || Array.isArray(naechster)) {
    return "kein offener Schritt";
  }
  const nr = Number.isFinite(naechster.nr) ? `Nr ${naechster.nr}` : `Nr ${KEINE_ANGABE}`;
  const schritt = textWert(naechster.schritt) || KEINE_ANGABE;
  const blocker = Array.isArray(naechster.blockiert_durch)
    ? naechster.blockiert_durch.map((grund) => textWert(grund)).filter(Boolean)
    : [];
  const zusatz = blocker.length > 0 ? ` (blockiert durch: ${blocker.join(", ")})` : "";
  return `${nr} – ${schritt}${zusatz}`;
}

function beschreibeTagesplanParallel(parallel) {
  if (!Array.isArray(parallel) || parallel.length === 0) return KEINE_ANGABE;
  return parallel.map((nr) => `Nr ${nr}`).join(", ");
}

function beschreibeTagesplanBlockiert(blockiert) {
  if (!Array.isArray(blockiert) || blockiert.length === 0) return KEINE_ANGABE;
  return blockiert
    .map((eintrag) => {
      const nr = Number.isFinite(eintrag?.nr) ? `Nr ${eintrag.nr}` : `Nr ${KEINE_ANGABE}`;
      const schritt = textWert(eintrag?.schritt) || KEINE_ANGABE;
      const grund = textWert(eintrag?.grund);
      return grund ? `${nr} – ${schritt} (${grund})` : `${nr} – ${schritt}`;
    })
    .join("; ");
}

const SVG_NS = "http://www.w3.org/2000/svg";
const TAGESPLAN_STATUS = new Set(["offen", "laeuft", "wartet", "erledigt", "blockiert"]);
const TAGESPLAN_KNOTEN = { breite: 190, hoehe: 44, lueckeX: 24, lueckeY: 44, randX: 20, randY: 18 };

function svgElement(marke, attribute = {}) {
  const element = document.createElementNS(SVG_NS, marke);
  for (const [name, wert] of Object.entries(attribute)) {
    if (wert !== undefined && wert !== null) element.setAttribute(name, String(wert));
  }
  return element;
}

function tagesplanStatusKlasse(status) {
  const wert = typeof status === "string" ? status.trim().toLowerCase() : "";
  return TAGESPLAN_STATUS.has(wert) ? wert : "offen";
}

function kuerzeText(text, laenge) {
  const wert = String(text ?? "");
  return wert.length > laenge ? `${wert.slice(0, laenge - 1)}…` : wert;
}

function tagesplanSchritte(block) {
  if (!Array.isArray(block?.schritte)) return [];
  const nachNummer = new Map();
  for (const roh of block.schritte) {
    if (!roh || typeof roh !== "object" || Array.isArray(roh)) continue;
    const nr = Number(roh.nr);
    if (!Number.isInteger(nr) || nr < 1 || nachNummer.has(nr)) continue;
    const nummern = (wert) =>
      Array.isArray(wert)
        ? wert.map(Number).filter((eintrag) => Number.isInteger(eintrag) && eintrag >= 1)
        : [];
    nachNummer.set(nr, {
      nr,
      titel: textWert(roh.schritt) || `Schritt ${nr}`,
      status: roh.status,
      abhaengig_von: nummern(roh.abhaengig_von),
      parallel_mit: nummern(roh.parallel_mit),
    });
  }
  return [...nachNummer.values()].sort((a, b) => a.nr - b.nr);
}

function tagesplanEbenen(schritte) {
  const nachNummer = new Map(schritte.map((schritt) => [schritt.nr, schritt]));
  const ebenen = new Map();
  const aktiv = new Set();
  const berechne = (schritt) => {
    if (ebenen.has(schritt.nr)) return ebenen.get(schritt.nr);
    if (aktiv.has(schritt.nr)) return 0;
    aktiv.add(schritt.nr);
    let wert = 0;
    for (const nummer of schritt.abhaengig_von) {
      if (nummer === schritt.nr) continue;
      const vorgaenger = nachNummer.get(nummer);
      if (vorgaenger) wert = Math.max(wert, berechne(vorgaenger) + 1);
    }
    aktiv.delete(schritt.nr);
    ebenen.set(schritt.nr, wert);
    return wert;
  };
  for (const schritt of schritte) berechne(schritt);
  return ebenen;
}

function zeichneTagesplanDiagramm(block) {
  const schritte = tagesplanSchritte(block);
  if (schritte.length === 0) return null;
  const ebenen = tagesplanEbenen(schritte);
  const gruppen = [];
  for (const schritt of schritte) {
    const ebene = ebenen.get(schritt.nr) ?? 0;
    if (!gruppen[ebene]) gruppen[ebene] = [];
    gruppen[ebene].push(schritt);
  }
  const { breite, hoehe, lueckeX, lueckeY, randX, randY } = TAGESPLAN_KNOTEN;
  const maxAnzahl = Math.max(1, ...gruppen.map((gruppe) => gruppe.length));
  const gesamtBreite = Math.max(
    640,
    randX * 2 + maxAnzahl * breite + Math.max(0, maxAnzahl - 1) * lueckeX,
  );
  const gesamtHoehe = randY * 2 + gruppen.length * hoehe + Math.max(0, gruppen.length - 1) * lueckeY;
  const positionen = new Map();
  gruppen.forEach((gruppe, ebene) => {
    const reiheBreite = gruppe.length * breite + Math.max(0, gruppe.length - 1) * lueckeX;
    const startX = (gesamtBreite - reiheBreite) / 2;
    const y = randY + ebene * (hoehe + lueckeY);
    gruppe.forEach((schritt, index) => {
      const x = startX + index * (breite + lueckeX);
      positionen.set(schritt.nr, { x, y, mitteX: x + breite / 2, mitteY: y + hoehe / 2 });
    });
  });

  const container = document.createElement("div");
  container.classList.add("tagesplan-diagramm");
  const titel = document.createElement("p");
  titel.classList.add("tagesplan-diagramm-titel");
  titel.textContent = "Abhängigkeiten & Reihenfolge";
  container.append(titel);
  const svg = svgElement("svg", {
    viewBox: `0 0 ${gesamtBreite} ${gesamtHoehe}`,
    class: "tagesplan-diagramm-svg",
    role: "img",
    "aria-label": "Tagesplan: Abhängigkeiten und Reihenfolge",
    preserveAspectRatio: "xMidYMid meet",
  });
  const defs = svgElement("defs");
  const marker = svgElement("marker", {
    id: "tagesplan-pfeil",
    viewBox: "0 0 10 10",
    refX: "9",
    refY: "5",
    markerWidth: "7",
    markerHeight: "7",
    orient: "auto-start-reverse",
  });
  marker.append(svgElement("path", { d: "M 0 0 L 10 5 L 0 10 z", class: "tagesplan-pfeil" }));
  defs.append(marker);
  svg.append(defs);

  for (const schritt of schritte) {
    const ziel = positionen.get(schritt.nr);
    for (const nummer of schritt.abhaengig_von) {
      if (nummer === schritt.nr) continue;
      const quelle = positionen.get(nummer);
      if (!quelle) continue;
      const y1 = quelle.y + hoehe;
      const y2 = ziel.y;
      const pfad = `M ${quelle.mitteX} ${y1} C ${quelle.mitteX} ${y1 + 20}, ${ziel.mitteX} ${y2 - 20}, ${ziel.mitteX} ${y2}`;
      svg.append(
        svgElement("path", {
          d: pfad,
          class: "tagesplan-kante tagesplan-kante--abhaengig",
          "marker-end": "url(#tagesplan-pfeil)",
          "data-von": nummer,
          "data-nach": schritt.nr,
        }),
      );
    }
  }
  const parallele = new Set();
  for (const schritt of schritte) {
    for (const nummer of schritt.parallel_mit) {
      if (nummer === schritt.nr || !positionen.has(nummer)) continue;
      const a = Math.min(schritt.nr, nummer);
      const b = Math.max(schritt.nr, nummer);
      const schluessel = `${a}-${b}`;
      if (parallele.has(schluessel)) continue;
      parallele.add(schluessel);
      const pa = positionen.get(a);
      const pb = positionen.get(b);
      svg.append(
        svgElement("line", {
          x1: pa.mitteX,
          y1: pa.mitteY,
          x2: pb.mitteX,
          y2: pb.mitteY,
          class: "tagesplan-kante tagesplan-kante--parallel",
          "data-von": a,
          "data-nach": b,
        }),
      );
    }
  }
  const naechsteNr = Number(block?.naechster?.nr);
  for (const schritt of schritte) {
    const position = positionen.get(schritt.nr);
    const status = tagesplanStatusKlasse(schritt.status);
    const klassen = ["tagesplan-knoten", `tagesplan-knoten--${status}`];
    if (Number.isInteger(naechsteNr) && naechsteNr === schritt.nr) {
      klassen.push("tagesplan-knoten--naechster");
    }
    const gruppe = svgElement("g", {
      class: klassen.join(" "),
      "data-nr": schritt.nr,
      "data-status": status,
    });
    const beschreibung = svgElement("title");
    beschreibung.textContent = `Nr ${schritt.nr}: ${schritt.titel} (${status})`;
    const rechteck = svgElement("rect", {
      x: position.x,
      y: position.y,
      width: breite,
      height: hoehe,
      rx: 8,
    });
    const text = svgElement("text", {
      x: position.mitteX,
      y: position.mitteY,
      "text-anchor": "middle",
      "dominant-baseline": "central",
    });
    text.textContent = `Nr ${schritt.nr} · ${kuerzeText(schritt.titel, 24)}`;
    gruppe.append(beschreibung, rechteck, text);
    svg.append(gruppe);
  }
  container.append(svg);
  return container;
}

/**
 * Zeichnet den kompakten Tagesplan-Block: nächster Schritt, parallel
 * Laufendes, Blockiertes und Link auf die Datei — rein lesend. Fehlt der Plan,
 * erscheint nur ein Hinweis, keine leere Tabelle.
 */
function zeichneTagesplan(bereich, daten) {
  if (!bereich) return;
  bereich.replaceChildren();
  const block =
    daten && typeof daten === "object" && !Array.isArray(daten) ? daten.tagesplan : null;
  if (!block || typeof block !== "object" || Array.isArray(block) || block.vorhanden !== true) {
    bereich.append(erstelleHinweis(TAGESPLAN_FEHLT));
    return;
  }

  const liste = document.createElement("ul");
  liste.classList.add("liste", "tagesplan-liste");
  liste.append(
    tagesplanZeile("Nächster", beschreibeTagesplanNaechster(block.naechster)),
    tagesplanZeile("Parallel", beschreibeTagesplanParallel(block.parallel)),
    tagesplanZeile("Blockiert", beschreibeTagesplanBlockiert(block.blockiert)),
  );

  const fehler = Array.isArray(block.fehler)
    ? block.fehler.map((eintrag) => textWert(eintrag?.meldung)).filter(Boolean)
    : [];
  if (fehler.length > 0) {
    liste.append(tagesplanZeile("Fehler", fehler.join("; ")));
  }

  const fuss = document.createElement("p");
  fuss.classList.add("tagesplan-link");
  const link = document.createElement("a");
  link.href = `#/detail/${encodeURIComponent(TAGESPLAN_PFAD)}`;
  link.textContent = "Tagesplan-Datei";
  fuss.append(link);
  const diagramm = zeichneTagesplanDiagramm(block);
  bereich.append(liste);
  if (diagramm) bereich.append(diagramm);
  bereich.append(fuss);
}

async function ladeTagesplan() {
  const bereich = document.getElementById(TAGESPLAN_CONTAINER);
  if (!bereich) return;
  const daten = await getJsonLeise(TAGESPLAN_URL);
  zeichneTagesplan(bereich, daten);
}

function zeichneUebersichtZusatz(daten) {
  const anzeige = waehleAnzeige(daten);
  if (anzeige.art === "fehler") {
    for (const id of ["uebersicht-zuletzt", "uebersicht-klarung"]) {
      const bereich = document.getElementById(id);
      if (bereich) bereich.replaceChildren(erstelleHinweis(anzeige.text));
    }
    return;
  }

  zeichneTabelle(
    document.getElementById("uebersicht-zuletzt"),
    sortiereNachAenderung(anzeige.eintraege).slice(0, ZULETZT_ANZAHL),
    ANSICHTEN.uebersicht.welleSpalte,
  );
  zeichneRueckfragen(
    document.getElementById("uebersicht-klarung"),
    anzeige.eintraege.filter((eintrag) => eintrag?.status === "Klarung"),
  );
}

/**
 * Hängt das Suchfeld dynamisch vor die Tabelle. Es liegt außerhalb des
 * Filterformulars (kein Submit-/Reload-Pfad) und wird nur einmal montiert.
 */
function montiereSuche(basis) {
  const konfiguration = ANSICHTEN[basis];
  const tabelle = document.getElementById(konfiguration.tabelle);
  if (!tabelle?.parentElement) return null;

  const vorhanden = document.getElementById(konfiguration.suche);
  // Ein verwaistes Feld (Container neu aufgebaut) wird ersetzt (A25-Befund 1).
  if (vorhanden && vorhanden.isConnected !== false) return vorhanden;

  const bereich = document.createElement("div");
  bereich.classList.add("filter");
  const reihe = document.createElement("div");
  reihe.classList.add("filter-feld");
  const beschriftung = document.createElement("label");
  beschriftung.htmlFor = konfiguration.suche;
  beschriftung.textContent = "Suche";
  const eingabe = document.createElement("input");
  eingabe.type = "search";
  eingabe.id = konfiguration.suche;
  eingabe.value = "";

  reihe.append(beschriftung, eingabe);
  bereich.append(reihe);
  tabelle.parentElement.insertBefore(bereich, tabelle);

  eingabe.addEventListener("input", () => wendeFilterAn(basis));
  return eingabe;
}

/** Wellen-Einträge aus dem geladenen Bestand (Präfix `wellen/`, wie `/api/wellen`). */
function wellenAusBestand(daten) {
  if (!Array.isArray(daten)) return [];
  return daten.filter(
    (eintrag) => typeof eintrag?.path === "string" && eintrag.path.startsWith(WELLEN_ORDNER),
  );
}

/** In Aufgaben referenzierte Wellen-Pfade (ohne Titel — Anzeige dann als Pfad). */
function wellenAusVerweisen(daten) {
  if (!Array.isArray(daten)) return [];
  const gefunden = [];
  for (const eintrag of daten) {
    const pfad = typeof eintrag?.welle === "string" ? eintrag.welle.trim() : "";
    if (!pfad) continue;
    if (!gefunden.some((kandidat) => kandidat.path === pfad)) gefunden.push({ path: pfad });
  }
  return gefunden;
}

function fuehreWellenZusammen(...quellen) {
  const ergebnis = [];
  for (const quelle of quellen) {
    for (const eintrag of quelle) {
      const pfad = typeof eintrag?.path === "string" ? eintrag.path.trim() : "";
      if (!pfad) continue;
      const index = ergebnis.findIndex((kandidat) => kandidat.path === pfad);
      if (index === -1) ergebnis.push({ ...eintrag, path: pfad });
      else if (!ergebnis[index].titel && eintrag?.titel) ergebnis[index] = { ...eintrag, path: pfad };
    }
  }
  return ergebnis;
}

/**
 * Wellen für eine Ansicht: die Übersicht liefert alle Wellen, die Aufgabenliste
 * ergänzt den bekannten Bestand um die in den Aufgaben referenzierten Pfade.
 * Auch die Wellenliste liefert den vollständigen Bestand und erneuert den Cache
 * (A27-K2) — so erscheinen in der Sitzung neu angelegte Wellen im Filter.
 * Die Titel landen in ``wellenTitel`` — Grundlage der Spalte „Welle".
 */
function ermittleWellen(basis, daten) {
  const ausBestand = wellenAusBestand(daten);
  if (basis === "uebersicht" || basis === "wellen") {
    bekannteWellen = ausBestand;
    wellenBestandVollstaendig = true;
    merkeWellenTitel(basis, ausBestand);
    return ausBestand;
  }
  const wellen = fuehreWellenZusammen(bekannteWellen, ausBestand, wellenAusVerweisen(daten));
  merkeWellenTitel(basis, wellen);
  return wellen;
}

/**
 * Pfad → Titel für die Spalte „Welle". Die Übersicht ist die vollständige
 * Quelle und baut die Map neu auf; andere Ansichten ergänzen sie nur.
 */
// Cache-Verhalten nach Wellen-Loeschen (A31-H2): ``wellenTitel`` wird nur bei
// einem frischen Uebersichts-Laden geleert und neu aufgebaut; eine in der Sitzung
// geloeschte Welle bleibt bis zum naechsten Uebersichts-Reload als Stale-Titel in
// der Map. Die Spalte zeigt dann den (veralteten) Titel statt des Pfad-Fallbacks.
// Bewusste Grenze: kein explizites Entfernen aus ``wellenTitel`` bei Loeschung
// (kein Extra-Request, A25-Request-Budget bleibt unveraendert); der Titel
// aktualisiert sich beim naechsten ``ladeUebersicht()``.
function merkeWellenTitel(basis, wellen) {
  if (basis === "uebersicht") wellenTitel.clear();
  for (const eintrag of wellen) {
    const pfad = typeof eintrag?.path === "string" ? eintrag.path.trim() : "";
    const titel = typeof eintrag?.titel === "string" ? eintrag.titel.trim() : "";
    if (pfad && titel) wellenTitel.set(pfad, titel);
  }
}

function erstelleOption(wert, beschriftung) {
  const option = document.createElement("option");
  option.value = wert;
  option.textContent = beschriftung;
  return option;
}

function fuelleWellenAuswahl(auswahl, wellen) {
  const optionen = [erstelleOption("", WELLE_ALLE_TEXT), erstelleOption(WELLE_OHNE, WELLE_OHNE_TEXT)];
  for (const eintrag of wellen) {
    const titel = typeof eintrag?.titel === "string" ? eintrag.titel.trim() : "";
    // Pfad im Label, damit Titel-Duplikate unterscheidbar bleiben (A13).
    optionen.push(erstelleOption(eintrag.path, titel ? `${titel} (${eintrag.path})` : eintrag.path));
  }
  auswahl.replaceChildren(...optionen);
}

/**
 * Hängt den Wellen-Filter je Ansicht idempotent in das bestehende Filterformular
 * ein (vor „Filter zurücksetzen"); `index.html` bleibt ohne Markup. Die Optionen
 * stammen aus den bereits geladenen Listen (``wellenProAnsicht``) — kein
 * zusätzlicher Request beim Anzeigen.
 */
function montiereWellenFilter(basis, daten) {
  const konfiguration = ANSICHTEN[basis];
  const feldId = konfiguration.welle;
  if (!feldId) return null;

  const formular = document.getElementById(konfiguration.formular);
  const zuruecksetzen = document.getElementById(konfiguration.zuruecksetzen);
  if (!formular || !zuruecksetzen) return null;

  let auswahl = document.getElementById(feldId);
  if (auswahl && auswahl.isConnected === false) auswahl = null;
  if (!auswahl) {
    const reihe = document.createElement("div");
    reihe.classList.add("filter-feld");
    const beschriftung = document.createElement("label");
    beschriftung.htmlFor = feldId;
    beschriftung.textContent = "Welle";
    auswahl = document.createElement("select");
    auswahl.id = feldId;
    auswahl.setAttribute("aria-label", "Welle");
    reihe.append(beschriftung, auswahl);
    formular.insertBefore(reihe, zuruecksetzen);
    auswahl.addEventListener("change", () => wendeFilterAn(basis));
    // A27-F1: Beim Deep-Link (z. B. `#/aufgaben` als erster Aufruf) fehlen Wellen
    // ohne Aufgaben. Der vollständige Bestand wird erst bei der ersten Interaktion
    // nachgeladen — beim reinen Anzeigen bleibt das Request-Budget unverändert.
    for (const art of ["focus", "pointerdown"]) {
      auswahl.addEventListener(art, () => ergaenzeWellenBestand(basis));
    }
  }

  const vorher = auswahl.value;
  if (Array.isArray(daten)) {
    fuelleWellenAuswahl(auswahl, wellenProAnsicht.get(basis) ?? []);
    auswahl.disabled = false;
  } else {
    // Fail-loud: ohne Daten wird nicht still weggefiltert, nur „Alle" bleibt.
    auswahl.replaceChildren(erstelleOption("", WELLE_ALLE_TEXT));
    auswahl.disabled = true;
  }
  auswahl.value = optionenEnthaelt(auswahl, vorher) ? vorher : "";
  return auswahl;
}

/**
 * Lädt den vollständigen Wellen-Bestand nach (A27-F1) und ergänzt Filter und
 * Spalte „Welle" der aktuellen Ansicht. Läuft höchstens einmal je Sitzung.
 */
async function ergaenzeWellenBestand(basis) {
  if (wellenBestandVollstaendig || wellenNachtragAktiv) return;
  wellenNachtragAktiv = true;
  try {
    const daten = await getJson(ANSICHTEN.wellen.pfad);
    // Fehler meldet api.js bereits; die Auswahl bleibt dann unverändert.
    if (!Array.isArray(daten)) return;

    bekannteWellen = wellenAusBestand(daten);
    wellenBestandVollstaendig = true;
    const eigene = datenProAnsicht.get(basis);
    wellenProAnsicht.set(basis, ermittleWellen(basis, Array.isArray(eigene) ? eigene : []));
    montiereWellenFilter(basis, eigene ?? null);
    wendeFilterAn(basis);
  } finally {
    wellenNachtragAktiv = false;
  }
}

function optionenEnthaelt(auswahl, wert) {
  if (!wert) return true;
  return Array.from(auswahl.options ?? []).some((option) => option.value === wert);
}

/**
 * Hängt die Aktionsleiste der Mehrfachauswahl dynamisch oberhalb von `#tabelle`
 * ein (nur Übersicht). Bei leerer Auswahl bleibt sie verborgen (A62).
 */
function montiereAuswahlLeiste() {
  const tabelle = document.getElementById(ANSICHTEN.uebersicht.tabelle);
  if (!tabelle?.parentElement) return null;

  const vorhanden = document.getElementById(AUSWAHL_LEISTE_ID);
  if (vorhanden && vorhanden.isConnected !== false) return vorhanden;

  const leiste = document.createElement("div");
  leiste.id = AUSWAHL_LEISTE_ID;
  leiste.classList.add("auswahl-leiste");
  leiste.hidden = true;
  leiste.setAttribute("role", "group");
  leiste.setAttribute("aria-label", "Mehrfachauswahl");

  const anzahl = document.createElement("span");
  anzahl.id = AUSWAHL_ANZAHL_ID;
  anzahl.classList.add("auswahl-anzahl");
  leiste.append(anzahl);

  for (const status of STATUS_KNOEPFE) {
    const knopf = document.createElement("button");
    knopf.type = "button";
    knopf.classList.add("knopf", "auswahl-status");
    knopf.dataset.status = status;
    knopf.textContent = status;
    knopf.addEventListener("click", () => setzeStatusFuerAuswahl(status));
    leiste.append(knopf);
  }

  const aufheben = document.createElement("button");
  aufheben.type = "button";
  aufheben.classList.add("knopf", "auswahl-aufheben");
  aufheben.textContent = "Auswahl aufheben";
  aufheben.addEventListener("click", hebeAuswahlAuf);
  leiste.append(aufheben);

  tabelle.parentElement.insertBefore(leiste, tabelle);
  return leiste;
}

function hebeAuswahlAuf() {
  auswahlUebersicht.clear();
  for (const box of document.querySelectorAll(".auswahl")) box.checked = false;
  aktualisiereAuswahlLeiste();
}

function setzeAuswahlBedienbar(bedienbar) {
  for (const box of document.querySelectorAll(".auswahl")) box.disabled = !bedienbar;
  for (const knopf of document.querySelectorAll(".auswahl-status")) knopf.disabled = !bedienbar;
  for (const knopf of document.querySelectorAll(".auswahl-aufheben")) knopf.disabled = !bedienbar;
}

function titelFuerAuswahl(pfade) {
  const daten = datenProAnsicht.get("uebersicht");
  const titel = new Map();
  for (const pfad of pfade) {
    const eintrag = Array.isArray(daten)
      ? daten.find((kandidat) => kandidat?.path === pfad)
      : null;
    titel.set(pfad, eintrag?.titel || KEINE_ANGABE);
  }
  return titel;
}

function titelListe(pfade, titelProPfad) {
  return pfade.map((pfad) => `„${titelProPfad.get(pfad) ?? KEINE_ANGABE}“`).join(", ");
}

function erfolgsMeldung(anzahl, status) {
  const aufgaben = anzahl === 1 ? "Aufgabe" : "Aufgaben";
  return `${anzahl} ${aufgaben} auf „${status}“ gesetzt.`;
}

function fehlerMeldung(geaendert, fehlgeschlagen, titelProPfad) {
  const geaendertTeil =
    geaendert.length > 0
      ? `Geändert (${geaendert.length}): ${titelListe(geaendert, titelProPfad)}.`
      : "Keine Aufgabe geändert.";
  return `${geaendertTeil} Nicht geändert (${fehlgeschlagen.length}): ${titelListe(
    fehlgeschlagen,
    titelProPfad,
  )}.`;
}

/**
 * Schreibt den Status aller ausgewählten Aufgaben sequenziell über den
 * Menschen-Kanal `POST /api/meta` (nur `path` und `status`, A62). Bei Erfolg
 * wird die Übersicht unter Erhalt der Filter neu geladen; Fehler werden je
 * Aufgabe gesammelt und klar getrennt gemeldet.
 */
async function setzeStatusFuerAuswahl(status) {
  if (statusAktionAktiv || auswahlUebersicht.size === 0) return;

  const pfade = [...auswahlUebersicht].sort();
  const titelProPfad = titelFuerAuswahl(pfade);
  statusAktionAktiv = true;
  setzeAuswahlBedienbar(false);
  loescheFehler();
  loescheMeldung();

  const geaendert = [];
  const fehlgeschlagen = [];
  try {
    for (const pfad of pfade) {
      const antwort = await postJsonLeise(STATUS_ENDPUNKT, { path: pfad, status });
      if (antwort) geaendert.push(pfad);
      else fehlgeschlagen.push(pfad);
    }

    auswahlUebersicht.clear();
    for (const pfad of fehlgeschlagen) auswahlUebersicht.add(pfad);

    if (geaendert.length > 0) {
      const neuGeladen = await ladeListe("uebersicht");
      if (!Array.isArray(neuGeladen)) {
        zeigeFehler(NEULADE_FEHLER);
        return;
      }
    } else {
      aktualisiereAuswahlLeiste();
    }

    if (fehlgeschlagen.length === 0) {
      zeigeMeldung(erfolgsMeldung(geaendert.length, status));
    } else {
      zeigeFehler(fehlerMeldung(geaendert, fehlgeschlagen, titelProPfad));
    }
  } finally {
    statusAktionAktiv = false;
    setzeAuswahlBedienbar(true);
  }
}

function aktualisiereAuswahlLeiste() {
  const leiste = document.getElementById(AUSWAHL_LEISTE_ID);
  if (!leiste) return;
  const anzahl = auswahlUebersicht.size;
  leiste.hidden = anzahl === 0;
  const text = document.getElementById(AUSWAHL_ANZAHL_ID);
  if (text) text.textContent = `${anzahl} ausgewählt`;
}

/** Entfernt Pfade aus der Auswahl, die aktuell nicht sichtbar/auswahlfähig sind. */
function bereinigeAuswahl(eintraege) {
  const sichtbar = new Set();
  for (const eintrag of eintraege) {
    if (istAuswahlfaehig(eintrag) && eintrag?.path) sichtbar.add(eintrag.path);
  }
  for (const pfad of [...auswahlUebersicht]) {
    if (!sichtbar.has(pfad)) auswahlUebersicht.delete(pfad);
  }
}

function wendeFilterAn(basis) {
  if (!datenProAnsicht.has(basis)) return;

  const konfiguration = ANSICHTEN[basis];
  const daten = datenProAnsicht.get(basis);
  const status = document.getElementById(konfiguration.status)?.value ?? "";
  const owner = document.getElementById(konfiguration.owner)?.value ?? "";
  const suche = document.getElementById(konfiguration.suche)?.value ?? "";
  const welle = konfiguration.welle
    ? document.getElementById(konfiguration.welle)?.value ?? ""
    : "";
  const anzeige = waehleAnzeige(daten, { status, owner, suche, welle });

  const bereich = document.getElementById(konfiguration.tabelle);
  if (!bereich) return;

  if (basis === "uebersicht") {
    bereinigeAuswahl(anzeige.art === "tabelle" ? anzeige.eintraege : []);
  }

  bereich.replaceChildren();
  if (anzeige.art === "tabelle") {
    bereich.append(
      erstelleTabelle(anzeige.eintraege, {
        mitWelle: konfiguration.welleSpalte,
        mitFreigabeMarke: konfiguration.freigabeMarke,
        mitAuswahl: basis === "uebersicht",
      }),
    );
  } else {
    bereich.append(erstelleHinweis(anzeige.text));
  }

  if (basis === "uebersicht") aktualisiereAuswahlLeiste();
}

function initialisiereFilter(basis) {
  if (initialisierteFilter.has(basis)) return;

  const konfiguration = ANSICHTEN[basis];
  const formular = document.getElementById(konfiguration.formular);
  const status = document.getElementById(konfiguration.status);
  const owner = document.getElementById(konfiguration.owner);
  const zuruecksetzen = document.getElementById(konfiguration.zuruecksetzen);
  if (!formular || !status || !owner || !zuruecksetzen) return;

  const neuZeichnen = () => wendeFilterAn(basis);
  status.addEventListener("change", neuZeichnen);
  owner.addEventListener("change", neuZeichnen);
  zuruecksetzen.addEventListener("click", () => {
    status.value = "";
    owner.value = "";
    const welle = konfiguration.welle ? document.getElementById(konfiguration.welle) : null;
    if (welle) welle.value = "";
    const suche = document.getElementById(konfiguration.suche);
    if (suche) suche.value = "";
    neuZeichnen();
  });

  initialisierteFilter.add(basis);
}

async function ladeListe(basis) {
  const konfiguration = ANSICHTEN[basis];
  initialisiereFilter(basis);
  montiereSuche(basis);
  if (basis === "uebersicht") montiereAuswahlLeiste();

  const daten = await getJson(konfiguration.pfad);
  // A31-H1: Den Titel-Cache unabhängig vom Filterformular füllen — sonst zeigt die
  // Spalte „Welle" Pfade, wenn das Formular fehlt. Bei Fehlern bleibt der Cache.
  // A64: Wellen-Metadaten stammen aus der Rohantwort, bevor die Übersicht auf
  // Aufgaben eingeschränkt wird; so bleiben Titel und Filter ohne Zusatz-Request.
  wellenProAnsicht.set(basis, Array.isArray(daten) ? ermittleWellen(basis, daten) : []);
  const eintraege = konfiguration.nurAufgaben ? nurAufgaben(daten) : daten;
  // Gefilterte Anzeigeantwort pro Ansicht merken: Fehler-/Formatzustand bleibt
  // so auch bei Filteränderungen erhalten, bis neu geladen wird.
  datenProAnsicht.set(basis, eintraege ?? null);
  montiereWellenFilter(basis, daten ?? null);
  wendeFilterAn(basis);

  if (basis === "uebersicht") {
    zeichneUebersichtZusatz(eintraege ?? null);
    await ladeTagesplan();
  }
  return daten;
}

export function ladeUebersicht() {
  return ladeListe("uebersicht");
}

export function ladeWellen() {
  return ladeListe("wellen");
}

export function ladeAufgaben() {
  return ladeListe("aufgaben");
}
