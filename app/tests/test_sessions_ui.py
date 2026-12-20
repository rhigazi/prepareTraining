"""TDD-Tests für den Sessions-Reiter (A49, Paket 3): UI und Router.

Die UI-Szenarien S1–S5 spielt der ``tester`` mit dem Moli-Browser durch; hier
wird ``sessions.js`` ohne Browser im DOM-Harness geprüft (Tabelle, Leer-/
Fehlerzustand, Bestätigungsdialog, XSS) und die Router-Verdrahtung über
``app.js`` (T8/T9). ``index.html`` bleibt dabei unverändert: Navigation und
Ansichtssektion legt ``sessions.js`` selbst an.
"""

import json
from pathlib import Path

import pytest

from dom_helfer import MINI_DOM, node_ausfuehren, ohne_node

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
INDEX_HTML = STATIC_DIR / "index.html"
APP_JS = STATIC_DIR / "js" / "app.js"
SESSIONS_JS = STATIC_DIR / "js" / "sessions.js"

SPALTEN = [
    "Session",
    "Rolle",
    "Verzeichnis",
    "Heartbeat",
    "Status",
    "Arbeitsstand",
    "Sperren",
    "Aktion",
]
MARKE_LOESCHEN = "zu löschen markiert"
AKTION_MARKIEREN = "Löschen markieren"
AKTION_ENTFERNEN = "Markierung entfernen"

HTML_PAYLOAD = "<img src=x onerror=alert(1)>"
SCRIPT_PAYLOAD = "<script>alert(1)</script>"


def _session(session_id: str, **felder) -> dict:
    eintrag = {
        "id": session_id,
        "rolle": "coder",
        "verzeichnis": "/content/pmTool",
        "heartbeat": "2026-12-12T09:55:00+00:00",
        "heartbeat_alter": "5 min 0 s",
        "status": "verwaist",
        "unter_agenten": [],
        "gehaltene_sperren": [],
        "markiert_loeschen": False,
    }
    eintrag.update(felder)
    return eintrag


LEBT = _session(
    "ses_lebt",
    rolle="PM",
    status="aktiv",
    heartbeat_alter="5 s",
    gehaltene_sperren=["a49", "a47"],
)
TOT = _session("ses_tot", rolle=SCRIPT_PAYLOAD, verzeichnis=HTML_PAYLOAD)
ENDE = _session("ses_ende", status="beendet")
MARKIERT = _session("ses_markiert", markiert_loeschen=True)
BENANNT = _session("ses_nam", name="A55 – Session-Namen", status="aktiv")
ALT = _session("ses_alt")
MARKIERT_BENANNT = _session("ses_mark", name="A – Markiert", markiert_loeschen=True)
AUFFAELLIG = _session(
    "ses_auff",
    status="aktiv",
    auffaellig=True,
    auffaellig_grund="Heartbeat älter als die Statusfrist",
    arbeitsstatus="blockiert",
    aufgabe="a54-master-worker-protokoll",
    taetigkeit="Warte auf Merge",
    unter_agenten_anzahl=2,
    ungelesene_nachrichten=3,
)
KAPUTT = _session(
    "ses_kaputt",
    status="unbekannt",
    hinweis="Registry-Datei ist fehlerhaft (ungültiges JSON).",
)

SEITEN_DOM = r"""
// Grundgerüst wie in index.html: Ansichtsbereich und Navigation. Die
// Sessions-Ansicht selbst fehlt – sie entsteht erst durch sessions.js.
const ansicht = document.createElement("section");
ansicht.id = "ansicht";
ansicht._imDokument = true;
const navigation = document.createElement("nav");
navigation.id = "navigation";
const navListe = document.createElement("ul");
navListe.classList.add("navigation-liste");
navigation.append(navListe);
for (const id of ["fehler", "meldung"]) {
  const bereich = document.createElement("div");
  bereich.id = id;
  bereich.hidden = true;
  bereich._imDokument = true;
}
"""


STAB = r"""
const aufrufe = [];
let sessionDaten = __SESSIONS__;
let bestaetigung = __BESTAETIGUNG__;
let zweiterPost = "__ZWEITER_POST__";
const bestaetigungen = [];
const ausfuehrungen = [];
globalThis.alert = (wert) => ausfuehrungen.push(String(wert));
globalThis.confirm = (text) => {
  bestaetigungen.push(text);
  return bestaetigung;
};

globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  const methode = optionen.method || "GET";
  const nutzlast = typeof optionen.body === "string" ? JSON.parse(optionen.body) : null;
  aufrufe.push({ methode, endpunkt: adresse.split("?")[0], nutzlast });
  const antworte = (status, koerper) => ({
    ok: status < 400,
    status,
    headers: { get: () => "application/json" },
    text: async () => JSON.stringify(koerper ?? null),
  });
  if (methode === "GET" && adresse === "/api/sessions") {
    if (__GET_STATUS__ >= 400) return antworte(__GET_STATUS__, { error: "Sessions kaputt." });
    return antworte(200, sessionDaten);
  }
  if (methode === "POST" && adresse === "/api/session/loeschen-markieren") {
    const ziel = sessionDaten.find((eintrag) => eintrag.id === nutzlast.id);
    if (nutzlast.bestaetigen) {
      if (zweiterPost === "fehler") {
        return antworte(500, { error: "Markieren fehlgeschlagen." });
      }
      if (zweiterPost === "ohne_wirkung") {
        return antworte(200, { id: ziel.id, lebt: true, markiert_loeschen: false });
      }
      if (zweiterPost === "wurf") {
        const antwort = antworte(200, { id: ziel.id, lebt: true, markiert_loeschen: true });
        antwort.text = async () => {
          throw new Error("kaputte Antwort");
        };
        return antwort;
      }
    }
    if (nutzlast.entfernen) {
      ziel.markiert_loeschen = false;
      return antworte(200, { id: ziel.id, lebt: ziel.status === "aktiv", markiert_loeschen: false });
    }
    if (ziel.status === "aktiv" && !nutzlast.bestaetigen) {
      return antworte(200, {
        id: ziel.id,
        lebt: true,
        markiert_loeschen: ziel.markiert_loeschen,
      });
    }
    ziel.markiert_loeschen = true;
    return antworte(200, {
      id: ziel.id,
      lebt: ziel.status === "aktiv",
      markiert_loeschen: true,
    });
  }
  return antworte(404, { error: "Nicht gefunden." });
};

const datenzeilen = () =>
  sammle(bei("tabelle-sessions"))
    .filter((knoten) => knoten.marke === "tr" && knoten.kinder.some((kind) => kind.marke === "td"))
    .map((zeile) => {
      const zellen = zeile.kinder.map((zelle) => zelle.textContent);
      const knopf = sammle(zeile).find((knoten) => knoten.marke === "button") ?? null;
      return { zellen, knopf, knopfText: knopf ? knopf.textContent : null };
    });
const zeileFuer = (id) => datenzeilen().find((zeile) => zeile.zellen[0].includes(id));
"""


def ui_lauf(
    ablauf: str,
    sessions,
    *,
    bestaetigung: bool = True,
    get_status: int = 200,
    zweiter_post: str = "ok",
) -> dict:
    """Führt einen Ablauf in ``sessions.js`` mit Fetch-Stab aus."""
    skript = (
        MINI_DOM
        + SEITEN_DOM
        + STAB.replace("__SESSIONS__", json.dumps(sessions, ensure_ascii=False))
        .replace("__BESTAETIGUNG__", "true" if bestaetigung else "false")
        .replace("__ZWEITER_POST__", zweiter_post)
        .replace("__GET_STATUS__", str(get_status))
        + f"\nimport * as sessions from {json.dumps(SESSIONS_JS.as_uri())};\n"
        + "const ergebnis = await (async () => {\n"
        + ablauf
        + "\n})();\n"
        + "console.log(JSON.stringify(ergebnis));\n"
    )
    return node_ausfuehren(skript)


# --- T8: Tabelle, Markierung und Aktionen --------------------------------


@ohne_node
def test_t8_tabelle_rendert_alle_spalten_und_aktionen():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
const nav = sammle(bei("navigation"))
  .filter((knoten) => knoten.marke === "a")
  .map((link) => ({ text: link.textContent, href: link.href, ansicht: link.dataset.ansicht }));
await sessions.ladeSessionsAnsicht();
return {
  nav,
  sektion: bei("ansicht-sessions") !== null,
  kopf: kopfzeilen("tabelle-sessions"),
  zeilen: datenzeilen().map(({ zellen, knopfText }) => ({ zellen, knopfText })),
  marken: marken(bei("tabelle-sessions")),
  ausfuehrungen,
};
""",
        [LEBT, TOT, ENDE, MARKIERT, KAPUTT],
    )

    assert ergebnis["nav"] == [
        {"text": "Sessions", "href": "#/sessions", "ansicht": "sessions"}
    ]
    assert ergebnis["sektion"] is True
    assert ergebnis["kopf"] == SPALTEN
    zeilen = ergebnis["zeilen"]
    assert len(zeilen) == 5
    assert [zeile["zellen"][0].split(" ")[0] for zeile in zeilen] == [
        "ses_lebt",
        "ses_tot",
        "ses_ende",
        "ses_markiert",
        "ses_kaputt",
    ]
    # Aktion nur bei nicht beendeten, intakten Sessions; markierte bieten das
    # Entfernen an, Hinweis-Einträge (Status unbekannt) gar keine (H3).
    assert [zeile["knopfText"] for zeile in zeilen] == [
        AKTION_MARKIEREN,
        AKTION_MARKIEREN,
        None,
        AKTION_ENTFERNEN,
        None,
    ]
    assert "unbekannt (Registry-Datei ist fehlerhaft" in zeilen[4]["zellen"][4]
    assert MARKE_LOESCHEN not in zeilen[0]["zellen"][0]
    assert MARKE_LOESCHEN in zeilen[3]["zellen"][0]
    # Sperren als Liste, Heartbeat-Alter sichtbar, Status in der Status-Zelle.
    assert zeilen[0]["zellen"][3] == "5 s"
    assert zeilen[0]["zellen"][4] == "aktiv"
    assert zeilen[0]["zellen"][6] == "a49, a47"
    assert zeilen[1]["zellen"][6] == "—"
    # XSS: Payloads bleiben Text, es entstehen keine img/script-Knoten.
    assert SCRIPT_PAYLOAD in zeilen[1]["zellen"][1]
    assert HTML_PAYLOAD in zeilen[1]["zellen"][2]
    assert "img" not in ergebnis["marken"]
    assert "script" not in ergebnis["marken"]
    assert ergebnis["ausfuehrungen"] == []


@ohne_node
def test_a54_p8_arbeitsstand_und_auffaelligkeit_sichtbar():
    """A54/P8: Arbeitsstand-Spalte und Auffällig-Marke im Sessions-Reiter."""
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
return datenzeilen().map(({ zellen }) => zellen);
""",
        [AUFFAELLIG],
    )

    zeile = ergebnis[0]
    assert "auffällig" in zeile[4]
    assert zeile[5] == (
        "blockiert · a54-master-worker-protokoll · Warte auf Merge"
        " · 2 Subagenten · 3 ungelesen"
    )


@ohne_node
def test_t6_session_spalte_zeigt_name_und_id():
    """A55: Name als Haupttext, ID als Zusatz; Altdaten zeigen nur die ID."""
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
const zeilen = sammle(bei("tabelle-sessions"))
  .filter((knoten) => knoten.marke === "tr" && knoten.kinder.some((kind) => kind.marke === "td"));
const ersteZelle = (index) => zeilen[index].kinder[0];
const zusatz = (index) =>
  ersteZelle(index).kinder
    .filter((knoten) => knoten.classList.contains("session-id"))
    .map((knoten) => knoten.textContent);
return {
  namen: [0, 1, 2].map((index) => ersteZelle(index).textContent),
  zusaetze: [0, 1, 2].map(zusatz),
  marken: marken(bei("tabelle-sessions")),
};
""",
        [BENANNT, ALT, MARKIERT_BENANNT],
    )

    namen, alt, markiert = ergebnis["namen"]
    assert namen.startswith("A55 – Session-Namen")
    assert "ses_nam" in namen
    # Altdaten ohne Namen: nur die ID, kein Zusatz-Element.
    assert alt == "ses_alt"
    assert ergebnis["zusaetze"] == [["ses_nam"], [], ["ses_mark"]]
    # Die Markierung bleibt neben Name und ID sichtbar.
    assert markiert.startswith("A – Markiert")
    assert MARKE_LOESCHEN in markiert
    assert "img" not in ergebnis["marken"]
    assert "script" not in ergebnis["marken"]


@ohne_node
def test_t7_unicode_und_html_name_bleiben_text():
    """A55/T7: Sonderzeichen überleben; HTML-Payload wird nicht zu Knoten."""
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
const zelle = sammle(bei("tabelle-sessions"))
  .filter((knoten) => knoten.marke === "tr" && knoten.kinder.some((kind) => kind.marke === "td"))[0]
  .kinder[0];
return { text: zelle.textContent, marken: marken(bei("tabelle-sessions")) };
""",
        [_session("ses_x", name=f"äöü – {HTML_PAYLOAD}")],
    )

    assert "äöü – " in ergebnis["text"]
    assert HTML_PAYLOAD in ergebnis["text"]
    assert "img" not in ergebnis["marken"]


@ohne_node
def test_t8_montage_ist_idempotent():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
sessions.montiereSessions();
return {
  links: sammle(bei("navigation")).filter((knoten) => knoten.marke === "a").length,
  sektionen: document.querySelectorAll(".ansicht-bereich").filter(
    (sektion) => sektion.id === "ansicht-sessions"
  ).length,
};
""",
        [LEBT],
    )

    assert ergebnis == {"links": 1, "sektionen": 1}


# --- T8: Leer- und Fehlerzustand ----------------------------------------


@ohne_node
def test_t8_leerzustand():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
return {
  text: bei("tabelle-sessions").textContent,
  tabellen: sammle(bei("tabelle-sessions")).filter((knoten) => knoten.marke === "table").length,
};
""",
        [],
    )

    assert ergebnis == {"text": "Keine Sessions registriert.", "tabellen": 0}


@ohne_node
def test_t8_fehlerzustand_bei_kaputter_api():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
return {
  text: bei("tabelle-sessions").textContent,
  fehler: { sichtbar: !bei("fehler").hidden, text: bei("fehler").textContent },
};
""",
        [LEBT],
        get_status=500,
    )

    assert ergebnis["text"] == "Sessions konnten nicht geladen werden."
    assert ergebnis["fehler"] == {"sichtbar": True, "text": "Sessions kaputt."}


@ohne_node
def test_t8_formatfehler_statt_leerer_liste():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
return { text: bei("tabelle-sessions").textContent };
""",
        {"unerwartet": True},
    )

    assert ergebnis["text"] == "Sessions haben ein unerwartetes Format."


# --- T8: Bestätigungsdialog ---------------------------------------------


@ohne_node
def test_t8_lebende_session_erst_nach_bestaetigung_markieren():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
await zeileFuer("ses_lebt").knopf.ausloesen("click");
return {
  aufrufe: aufrufe.map((eintrag) => ({
    methode: eintrag.methode,
    endpunkt: eintrag.endpunkt,
    nutzlast: eintrag.nutzlast,
  })),
  bestaetigungen,
  marke: zeileFuer("ses_lebt").zellen[0],
  meldung: { sichtbar: !bei("meldung").hidden, text: bei("meldung").textContent },
};
""",
        [LEBT, TOT],
    )

    assert ergebnis["bestaetigungen"] == [
        "Session ses_lebt lebt noch. Trotzdem zum Löschen markieren?"
    ]
    assert ergebnis["aufrufe"] == [
        {"methode": "GET", "endpunkt": "/api/sessions", "nutzlast": None},
        {
            "methode": "POST",
            "endpunkt": "/api/session/loeschen-markieren",
            "nutzlast": {"id": "ses_lebt"},
        },
        {
            "methode": "POST",
            "endpunkt": "/api/session/loeschen-markieren",
            "nutzlast": {"id": "ses_lebt", "bestaetigen": True},
        },
        {"methode": "GET", "endpunkt": "/api/sessions", "nutzlast": None},
    ]
    assert MARKE_LOESCHEN in ergebnis["marke"]
    assert ergebnis["meldung"] == {
        "sichtbar": True,
        "text": "Session ses_lebt zum Löschen markiert.",
    }


@ohne_node
def test_t8_abgelehnte_bestaetigung_sendet_nichts():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
await zeileFuer("ses_lebt").knopf.ausloesen("click");
return {
  posts: aufrufe.filter((eintrag) => eintrag.methode === "POST").map((eintrag) => eintrag.nutzlast),
  bestaetigungen,
  marke: zeileFuer("ses_lebt").zellen[0],
  meldung: { sichtbar: !bei("meldung").hidden, text: bei("meldung").textContent },
};
""",
        [LEBT],
        bestaetigung=False,
    )

    assert ergebnis["posts"] == [{"id": "ses_lebt"}]
    assert len(ergebnis["bestaetigungen"]) == 1
    assert MARKE_LOESCHEN not in ergebnis["marke"]
    # H4: abgelehnter Dialog wird zurückgemeldet.
    assert ergebnis["meldung"] == {"sichtbar": True, "text": "Markierung abgebrochen."}


@ohne_node
@pytest.mark.parametrize("zweiter_post", ["fehler", "ohne_wirkung"])
def test_h4_keine_erfolgsmeldung_ohne_wirkung(zweiter_post):
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
await zeileFuer("ses_lebt").knopf.ausloesen("click");
return {
  meldung: { sichtbar: !bei("meldung").hidden, text: bei("meldung").textContent },
  fehler: { sichtbar: !bei("fehler").hidden, text: bei("fehler").textContent },
  marke: zeileFuer("ses_lebt").zellen[0],
};
""",
        [LEBT],
        zweiter_post=zweiter_post,
    )

    assert ergebnis["meldung"] == {"sichtbar": False, "text": ""}
    assert MARKE_LOESCHEN not in ergebnis["marke"]


@ohne_node
def test_h4_fehler_im_klick_handler_wird_abgefangen():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
await zeileFuer("ses_lebt").knopf.ausloesen("click");
return {
  abgeschlossen: true,
  fehler: { sichtbar: !bei("fehler").hidden, text: bei("fehler").textContent },
  knopfWiederBedienbar: zeileFuer("ses_lebt").knopf.disabled === false,
};
""",
        [LEBT],
        zweiter_post="wurf",
    )

    assert ergebnis["abgeschlossen"] is True
    assert ergebnis["fehler"]["sichtbar"] is True
    assert "Aktion fehlgeschlagen" in ergebnis["fehler"]["text"]
    assert ergebnis["knopfWiederBedienbar"] is True


@ohne_node
def test_t8_markierung_entfernen():
    ergebnis = ui_lauf(
        r"""
sessions.montiereSessions();
await sessions.ladeSessionsAnsicht();
await zeileFuer("ses_markiert").knopf.ausloesen("click");
return {
  posts: aufrufe.filter((eintrag) => eintrag.methode === "POST").map((eintrag) => eintrag.nutzlast),
  bestaetigungen,
  marke: zeileFuer("ses_markiert").zellen[0],
};
""",
        [MARKIERT],
    )

    assert ergebnis["posts"] == [{"id": "ses_markiert", "entfernen": True}]
    assert ergebnis["bestaetigungen"] == []
    assert MARKE_LOESCHEN not in ergebnis["marke"]


# --- T9: Router ---------------------------------------------------------


APP_UMGEBUNG = r"""
// Navigation und Ansichten wie in index.html – ohne Sessions-Punkt: den legt
// sessions.js selbst an (A10-Vertrag, index.html bleibt unverändert).
const ansicht = document.createElement("section");
ansicht.id = "ansicht";
ansicht._imDokument = true;
const navigation = document.createElement("nav");
navigation.id = "navigation";
const navListe = document.createElement("ul");
navListe.classList.add("navigation-liste");
navigation.append(navListe);
for (const basis of ["uebersicht", "aufgaben"]) {
  const punkt = document.createElement("li");
  const link = document.createElement("a");
  link.classList.add("navigation-link");
  link.href = `#/${basis}`;
  link.dataset.ansicht = basis;
  link.textContent = basis;
  punkt.append(link);
  navListe.append(punkt);
}
const uebersicht = document.createElement("section");
uebersicht.id = "ansicht-uebersicht";
uebersicht.classList.add("ansicht-bereich");
uebersicht.dataset.ansicht = "uebersicht";
uebersicht._imDokument = true;
ansicht.append(uebersicht);
for (const id of ["fehler", "meldung"]) {
  const bereich = document.createElement("div");
  bereich.id = id;
  bereich.hidden = true;
  bereich._imDokument = true;
}
document.querySelectorAll = (auswahl) => {
  const name = auswahl.replace(/^\./, "");
  return ALLE.filter((knoten) => knoten.classList.contains(name));
};
const dokumentHoerer = {};
document.addEventListener = (art, hoerer) => {
  if (!dokumentHoerer[art]) dokumentHoerer[art] = [];
  dokumentHoerer[art].push(hoerer);
};
document.readyState = "loading";
const fensterHoerer = {};
globalThis.window = {
  location: { hash: "#/sessions" },
  addEventListener: (art, hoerer) => {
    if (!fensterHoerer[art]) fensterHoerer[art] = [];
    fensterHoerer[art].push(hoerer);
  },
};
const warte = () => new Promise((fertig) => setTimeout(fertig, 5));
const warteAuf = async (bedingung) => {
  for (let versuch = 0; versuch < 100; versuch += 1) {
    if (bedingung()) return true;
    await warte();
  }
  return false;
};
globalThis.fetch = async (pfad) => {
  const adresse = String(pfad);
  const bekannt = adresse === "/api/sessions" || adresse === "/api/overview";
  return {
    ok: bekannt,
    status: bekannt ? 200 : 404,
    headers: { get: () => "application/json" },
    text: async () => JSON.stringify(bekannt ? [] : { error: "Nicht gefunden." }),
  };
};
"""


def router_lauf() -> dict:
    ablauf = r"""
await import(__APP__);
for (const hoerer of dokumentHoerer.DOMContentLoaded || []) await hoerer();
await warteAuf(() => bei("tabelle-sessions") !== null);
const sessionsLink = () =>
  sammle(bei("navigation")).find(
    (knoten) => knoten.marke === "a" && knoten.dataset.ansicht === "sessions"
  );
const stand = () => ({
  link: sessionsLink()
    ? {
        text: sessionsLink().textContent,
        aktiv: sessionsLink().classList.contains("aktiv"),
        aria: sessionsLink().getAttribute("aria-current"),
      }
    : null,
  sektionen: document
    .querySelectorAll(".ansicht-bereich")
    .map((sektion) => ({ id: sektion.id, hidden: sektion.hidden })),
});
const erster = stand();
window.location.hash = "#/uebersicht";
for (const hoerer of fensterHoerer.hashchange || []) await hoerer();
await warte();
const zweiter = stand();
return { erster, zweiter };
""".replace("__APP__", json.dumps(APP_JS.as_uri()))
    skript = (
        MINI_DOM
        + APP_UMGEBUNG
        + "const ergebnis = await (async () => {\n"
        + ablauf
        + "\n})();\n"
        + "console.log(JSON.stringify(ergebnis));\n"
    )
    return node_ausfuehren(skript)


@ohne_node
def test_t9_router_erreicht_sessions_und_markiert_navigation():
    ergebnis = router_lauf()

    erst = ergebnis["erster"]
    assert erst["link"] == {"text": "Sessions", "aktiv": True, "aria": "page"}
    assert {sektion["id"]: sektion["hidden"] for sektion in erst["sektionen"]} == {
        "ansicht-uebersicht": True,
        "ansicht-sessions": False,
    }

    zweit = ergebnis["zweiter"]
    assert zweit["link"] == {"text": "Sessions", "aktiv": False, "aria": None}
    assert {sektion["id"]: sektion["hidden"] for sektion in zweit["sektionen"]} == {
        "ansicht-uebersicht": False,
        "ansicht-sessions": True,
    }


# --- Struktur und A10-Vertrag -------------------------------------------


def test_index_html_bleibt_ohne_sessions_markup():
    html = INDEX_HTML.read_text(encoding="utf-8")

    assert "ansicht-sessions" not in html
    assert "tabelle-sessions" not in html
    assert ">Sessions</a>" not in html


@pytest.mark.parametrize(
    "senke", ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write(", "eval("]
)
def test_sessions_js_vermeidet_html_senken(senke):
    quelle = SESSIONS_JS.read_text(encoding="utf-8")

    assert senke not in quelle
    assert "textContent" in quelle


def test_app_js_verdrahtet_sessions():
    quelle = APP_JS.read_text(encoding="utf-8")

    assert 'from "./sessions.js"' in quelle
    assert 'registriereAnsicht("sessions"' in quelle
    assert "montiereSessions()" in quelle
    assert "sessions:" in quelle
