import { getJson, postJson, zeigeFehler, zeigeMeldung } from "./api.js";

const ANSICHT = "sessions";
const ANSICHT_ID = "ansicht-sessions";
const TABELLE_ID = "tabelle-sessions";
const NAVIGATION_LISTE = "navigation-liste";
const NAVIGATION_LINK = "navigation-link";
const SESSIONS_ENDPUNKT = "/api/sessions";
const MARKIEREN_ENDPUNKT = "/api/session/loeschen-markieren";

const SPALTEN = [
  "Session",
  "Rolle",
  "Verzeichnis",
  "Heartbeat",
  "Status",
  "Arbeitsstand",
  "Sperren",
  "Aktion",
];
const KEINE_ANGABE = "—";
const LEER = "Keine Sessions registriert.";
const LADE_FEHLER = "Sessions konnten nicht geladen werden.";
const FORMAT_FEHLER = "Sessions haben ein unerwartetes Format.";
const MARKE_LOESCHEN = "zu löschen markiert";
const MARKE_AUFFAELLIG = "auffällig";
const AKTION_MARKIEREN = "Löschen markieren";
const AKTION_ENTFERNEN = "Markierung entfernen";
const STATUS_AKTIV = "aktiv";
const STATUS_VERWAIST = "verwaist";
const STATUS_BEENDET = "beendet";

const bestaetigungstext = (sessionId) =>
  `Session ${sessionId} lebt noch. Trotzdem zum Löschen markieren?`;

function text(wert) {
  return typeof wert === "string" ? wert.trim() : "";
}

/**
 * Legt Navigationspunkt und Ansichtssektion über JS an (A10-Vertrag:
 * `index.html` bleibt unverändert) und ist idempotent.
 */
export function montiereSessions() {
  const ansicht = document.getElementById("ansicht");
  if (!ansicht) return false;

  if (document.getElementById(ANSICHT_ID) === null) {
    const bereich = document.createElement("section");
    bereich.id = ANSICHT_ID;
    bereich.classList.add("ansicht-bereich");
    bereich.dataset.ansicht = ANSICHT;
    bereich.hidden = true;

    const titel = document.createElement("h2");
    titel.classList.add("ansicht-titel");
    titel.textContent = "Sessions";

    const tabelle = document.createElement("div");
    tabelle.id = TABELLE_ID;
    tabelle.classList.add("tabelle-bereich");

    bereich.append(titel, tabelle);
    ansicht.append(bereich);
  }

  const liste = document.querySelectorAll(`.${NAVIGATION_LISTE}`)[0];
  if (liste && !navigationspunktVorhanden()) {
    const punkt = document.createElement("li");
    const link = document.createElement("a");
    link.classList.add(NAVIGATION_LINK);
    link.href = `#/${ANSICHT}`;
    link.dataset.ansicht = ANSICHT;
    link.textContent = "Sessions";
    punkt.append(link);
    liste.append(punkt);
  }
  return true;
}

function navigationspunktVorhanden() {
  for (const link of document.querySelectorAll(`.${NAVIGATION_LINK}`)) {
    if (link.dataset.ansicht === ANSICHT) return true;
  }
  return false;
}

function erstelleHinweis(inhalt) {
  const hinweis = document.createElement("p");
  hinweis.classList.add("leer");
  hinweis.textContent = inhalt;
  return hinweis;
}

function erstelleZelle(inhalt) {
  const zelle = document.createElement("td");
  zelle.textContent = inhalt;
  return zelle;
}

function erstelleSessionZelle(eintrag) {
  const zelle = document.createElement("td");
  const sessionId = text(eintrag?.id) || KEINE_ANGABE;
  const name = text(eintrag?.name);

  // A55: Name ist der Haupttext, die technische ID steht klein daneben.
  // Ohne Namen (Altdaten) bleibt die ID wie bisher der einzige Inhalt.
  zelle.append(document.createTextNode(name || sessionId));
  if (name) {
    const idZusatz = document.createElement("span");
    idZusatz.classList.add("session-id");
    idZusatz.textContent = sessionId;
    zelle.append(document.createTextNode(" "), idZusatz);
  }

  if (eintrag?.markiert_loeschen === true) {
    const marke = document.createElement("span");
    marke.classList.add("status", "status--klarung");
    marke.textContent = MARKE_LOESCHEN;
    zelle.append(document.createTextNode(" "), marke);
  }
  return zelle;
}

function erstelleHeartbeatZelle(eintrag) {
  const zelle = erstelleZelle(text(eintrag?.heartbeat_alter) || KEINE_ANGABE);
  const heartbeat = text(eintrag?.heartbeat);
  if (heartbeat) zelle.title = heartbeat;
  return zelle;
}

function erstelleStatusZelle(eintrag) {
  const zelle = document.createElement("td");
  const status = text(eintrag?.status) || KEINE_ANGABE;
  const marke = document.createElement("span");
  marke.classList.add("status");
  if (status === STATUS_VERWAIST) marke.classList.add("status--klarung");
  if (status === STATUS_BEENDET) marke.classList.add("status--geschlossen");
  marke.textContent = status;
  zelle.append(marke);

  // A54/P8: Auffällige Worker (Wache) sind sichtbar markiert.
  if (eintrag?.auffaellig === true) {
    const auffaellig = document.createElement("span");
    auffaellig.classList.add("status", "status--klarung");
    auffaellig.textContent = MARKE_AUFFAELLIG;
    const grund = text(eintrag?.auffaellig_grund);
    if (grund) auffaellig.title = grund;
    zelle.append(document.createTextNode(" "), auffaellig);
  }

  const hinweis = text(eintrag?.hinweis);
  if (hinweis) zelle.append(document.createTextNode(` (${hinweis})`));
  return zelle;
}

/**
 * A54/P8: Arbeitsstand einer Session – Arbeitsstatus, Aufgabe, Tätigkeit,
 * Subagenten und ungelesene Nachrichten kompakt in einer Zelle.
 */
function erstelleArbeitsstandZelle(eintrag) {
  const teile = [];
  const arbeitsstatus = text(eintrag?.arbeitsstatus);
  if (arbeitsstatus) teile.push(arbeitsstatus);
  const aufgabe = text(eintrag?.aufgabe);
  if (aufgabe) teile.push(aufgabe);
  const taetigkeit = text(eintrag?.taetigkeit);
  if (taetigkeit) teile.push(taetigkeit);
  const unterAgenten = eintrag?.unter_agenten_anzahl;
  if (Number.isInteger(unterAgenten) && unterAgenten > 0) {
    teile.push(`${unterAgenten} Subagent${unterAgenten === 1 ? "" : "en"}`);
  }
  const ungelesen = eintrag?.ungelesene_nachrichten;
  if (Number.isInteger(ungelesen) && ungelesen > 0) teile.push(`${ungelesen} ungelesen`);
  return erstelleZelle(teile.join(" · ") || KEINE_ANGABE);
}

function sperrenText(eintrag) {
  const sperren = Array.isArray(eintrag?.gehaltene_sperren)
    ? eintrag.gehaltene_sperren.map(text).filter(Boolean)
    : [];
  return sperren.length > 0 ? sperren.join(", ") : KEINE_ANGABE;
}

function erstelleAktionZelle(eintrag) {
  const zelle = document.createElement("td");
  // Nur laufende und verwaiste Sessions sind markierbar: beendete nicht, und
  // Hinweis-Einträge (Status unbekannt) erst recht nicht – der Server würde
  // sie mit 400 abweisen.
  const status = text(eintrag?.status);
  if (status !== STATUS_AKTIV && status !== STATUS_VERWAIST) {
    zelle.textContent = KEINE_ANGABE;
    return zelle;
  }

  const knopf = document.createElement("button");
  knopf.type = "button";
  knopf.classList.add("knopf");
  knopf.textContent =
    eintrag?.markiert_loeschen === true ? AKTION_ENTFERNEN : AKTION_MARKIEREN;
  knopf.addEventListener("click", () => markiere(eintrag, knopf));
  zelle.append(knopf);
  return zelle;
}

export function erstelleTabelle(eintraege) {
  const tabelle = document.createElement("table");
  tabelle.classList.add("tabelle");

  const kopf = tabelle.createTHead().insertRow();
  for (const spalte of SPALTEN) {
    const zelle = document.createElement("th");
    zelle.scope = "col";
    zelle.textContent = spalte;
    kopf.append(zelle);
  }

  const koerper = tabelle.createTBody();
  for (const eintrag of eintraege) {
    const zeile = koerper.insertRow();
    zeile.append(
      erstelleSessionZelle(eintrag),
      erstelleZelle(text(eintrag?.rolle) || KEINE_ANGABE),
      erstelleZelle(text(eintrag?.verzeichnis) || KEINE_ANGABE),
      erstelleHeartbeatZelle(eintrag),
      erstelleStatusZelle(eintrag),
      erstelleArbeitsstandZelle(eintrag),
      erstelleZelle(sperrenText(eintrag)),
      erstelleAktionZelle(eintrag),
    );
  }
  return tabelle;
}

function frageBestaetigung(sessionId) {
  if (typeof globalThis.confirm !== "function") return false;
  return globalThis.confirm(bestaetigungstext(sessionId)) === true;
}

/**
 * Markiert eine Session zum Löschen bzw. entfernt die Markierung.
 * Meldet der Server `lebt: true`, wird erst nach Bestätigung erneut gesendet.
 */
async function markiere(eintrag, knopf) {
  const sessionId = text(eintrag?.id);
  if (!sessionId) return;

  const entfernen = eintrag.markiert_loeschen === true;
  const nutzlast = entfernen ? { id: sessionId, entfernen: true } : { id: sessionId };

  knopf.disabled = true;
  try {
    const antwort = await postJson(MARKIEREN_ENDPUNKT, nutzlast);
    if (antwort === null) return;

    if (!entfernen && antwort.lebt === true && antwort.markiert_loeschen !== true) {
      if (!frageBestaetigung(sessionId)) {
        zeigeMeldung("Markierung abgebrochen.");
        return;
      }
      const bestaetigt = await postJson(MARKIEREN_ENDPUNKT, {
        id: sessionId,
        bestaetigen: true,
      });
      // Erfolgsmeldung nur, wenn die Markierung wirklich gesetzt ist.
      if (bestaetigt === null || bestaetigt.markiert_loeschen !== true) return;
    }

    zeigeMeldung(
      entfernen
        ? `Markierung für Session ${sessionId} entfernt.`
        : `Session ${sessionId} zum Löschen markiert.`,
    );
    await ladeSessionsAnsicht();
  } catch (fehler) {
    // Keine unbehandelte Promise-Rejection aus dem Klick-Handler.
    zeigeFehler(`Aktion fehlgeschlagen: ${fehler?.message ?? "unbekannter Fehler"}`);
  } finally {
    knopf.disabled = false;
  }
}

/** Ansichts-Loader „Sessions": Tabelle, Leer- oder Fehlerzustand. */
export async function ladeSessionsAnsicht() {
  const ziel = document.getElementById(TABELLE_ID);
  if (!ziel) return { ok: false };

  const daten = await getJson(SESSIONS_ENDPUNKT);
  if (daten === null) {
    ziel.replaceChildren(erstelleHinweis(LADE_FEHLER));
    return { ok: false };
  }
  if (!Array.isArray(daten)) {
    ziel.replaceChildren(erstelleHinweis(FORMAT_FEHLER));
    return { ok: false };
  }
  if (daten.length === 0) {
    ziel.replaceChildren(erstelleHinweis(LEER));
    return { ok: true };
  }

  ziel.replaceChildren(erstelleTabelle(daten));
  return { ok: true };
}
