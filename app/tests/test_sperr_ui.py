"""Prüfungen für A50-F3: Warnhinweis bei fremder Session-Sperre (Detailansicht).

Der Harness (Mini-DOM + Node-Runner) liegt in ``dom_helfer.py``; diese Datei
bringt ein eigenes Seiten-/Fetch-Gerüst mit. Geprüft werden T1–T5: sichtbare
Warnung mit Halter und Dateien, keine Warnung ohne Sperre, XSS-Sicherheit,
unveränderte Aktionen und Eindeutigkeit beim erneuten Zeichnen.

Die Warnung informiert nur — die Barriere bleibt der Server. Alle Läufe
arbeiten gegen Fetch-Antworten aus dem Stab, nie gegen ``wissen/``.
"""

import json
from pathlib import Path

from dom_helfer import DETAIL_JS, MINI_DOM, lies, node_ausfuehren, ohne_node

APP_PFAD = "aufgaben/a50-sperre.md"
WELLEN_PFAD = "wellen/w50-sperre.md"
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"

HINWEIS_ID = "detail-session-sperre-hinweis"
HTML_PAYLOAD = "<script>alert(1)</script>"

# --- Detail-Gerüst: Seite und Fetch-Stab mit Sperr-Feld ------------------

DETAIL_SEITE = r"""
const fehler = document.createElement("div");
fehler.id = "fehler";
fehler.hidden = true;
fehler._imDokument = true;
const meldung = document.createElement("div");
meldung.id = "meldung";
meldung.hidden = true;
meldung._imDokument = true;
const ziel = document.createElement("div");
ziel.id = "detail";
ziel._imDokument = true;

const antworte = (status, koerper) => ({
  ok: status < 400,
  status,
  headers: { get: () => "application/json" },
  text: async () => JSON.stringify(koerper ?? null),
});

globalThis.fetch = async (pfad, optionen = {}) => {
  const adresse = String(pfad);
  const methode = optionen.method || "GET";
  if (methode === "GET" && adresse.startsWith("/api/file")) return antworte(200, DATEI);
  if (methode === "GET" && adresse === "/api/wellen") return antworte(200, []);
  if (methode === "GET" && adresse === "/api/aufgaben") return antworte(200, []);
  return antworte(404, { error: "Nicht gefunden." });
};
"""


def detail_lauf(ablauf: str, datei: dict) -> dict:
    skript = (
        MINI_DOM
        + f"const DATEI = {json.dumps(datei, ensure_ascii=False)};\n"
        + DETAIL_SEITE
        + f"\nimport * as detail from {json.dumps(DETAIL_JS.as_uri())};\n"
        + "const ergebnis = await (async () => {\n"
        + ablauf
        + "\n})();\n"
        + "console.log(JSON.stringify(ergebnis));\n"
    )
    return node_ausfuehren(skript)


def _aufgabe(sperre=..., typ: str = "Task", **felder) -> dict:
    """``/api/file``-Antwort einer Aufgabe; ``sperre`` liegt wie in der API top-level."""
    frontmatter = {
        "type": typ,
        "title": "A50: Sperr-Warnung",
        "task_status": "in Umsetzung",
        "owner": "ai",
    }
    daten = {
        "frontmatter": frontmatter,
        "markdown": "# Ziel\n\nFixture.\n",
        "nachtraege": [],
        "freigabe": True,
        "wirksam_freigegeben": True,
    }
    if sperre is not ...:
        daten["sperre"] = sperre
    daten.update(felder)
    return daten


def _sperre(**felder) -> dict:
    eintrag = {
        "aufgabe": APP_PFAD,
        "halter": "s123",
        "rolle": "coder",
        "unter_agenten": [],
        "dateien": [],
        "seit": "2026-12-13T10:00:00",
        "erneuert": "2026-12-13T10:05:00",
    }
    eintrag.update(felder)
    return eintrag


def _lies_hinweis(ablauf: str, datei: dict) -> dict:
    return detail_lauf(ablauf, datei)


# --- T1: Warnung sichtbar mit Halter und Dateien ------------------------


@ohne_node
def test_t1_warnung_nennt_halter_und_dateien():
    ergebnis = _lies_hinweis(
        f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
const hinweis = bei({json.dumps(HINWEIS_ID)});
return {{
  text: hinweis?.textContent ?? null,
  role: hinweis?.getAttribute("role") ?? null,
  klasse: hinweis?.klassen() ?? [],
  anzahl: anzahl("detail", {json.dumps(HINWEIS_ID)}),
}};
""",
        _aufgabe(sperre=_sperre(dateien=["a.md"])),
    )

    assert ergebnis["text"] is not None
    assert "s123" in ergebnis["text"]
    assert "a.md" in ergebnis["text"]
    assert ergebnis["role"] == "status"
    assert "hinweis" in ergebnis["klasse"]
    assert ergebnis["anzahl"] == 1


@ohne_node
def test_t1_warnung_ohne_dateien_nennt_nur_den_halter():
    ergebnis = _lies_hinweis(
        f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
const hinweis = bei({json.dumps(HINWEIS_ID)});
return {{ text: hinweis?.textContent ?? null }};
""",
        _aufgabe(sperre=_sperre(halter="s77", dateien=[])),
    )

    assert "s77" in ergebnis["text"]


@ohne_node
def test_t1_warnung_auch_bei_wellen_neutral_formuliert():
    """N5: der Hinweis erscheint auch für `wellen/*.md` — Wortlaut bleibt neutral."""
    ergebnis = _lies_hinweis(
        f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(WELLEN_PFAD)} }});
const hinweis = bei({json.dumps(HINWEIS_ID)});
return {{ text: hinweis?.textContent ?? null }};
""",
        _aufgabe(
            sperre=_sperre(aufgabe=WELLEN_PFAD, halter="s9", dateien=[WELLEN_PFAD]),
            typ="Welle",
        ),
    )

    assert "s9" in ergebnis["text"]
    assert "Datei" in ergebnis["text"]
    assert "Aufgabe" not in ergebnis["text"]


# --- T2: Keine Warnung ohne Sperre -------------------------------------


@ohne_node
def test_t2_keine_warnung_ohne_sperre():
    for datei in (_aufgabe(sperre=None), _aufgabe()):
        ergebnis = _lies_hinweis(
            f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
return {{
  vorhanden: bei({json.dumps(HINWEIS_ID)}) !== null,
  anzahl: anzahl("detail", {json.dumps(HINWEIS_ID)}),
}};
""",
            datei,
        )
        assert ergebnis["vorhanden"] is False
        assert ergebnis["anzahl"] == 0


# --- T3: XSS-Sicherheit -------------------------------------------------


@ohne_node
def test_t3_halter_wird_als_text_angezeigt():
    ergebnis = _lies_hinweis(
        f"""
const ausfuehrungen = [];
globalThis.alert = (wert) => ausfuehrungen.push(String(wert));
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
const hinweis = bei({json.dumps(HINWEIS_ID)});
return {{
  text: hinweis?.textContent ?? null,
  marken: marken(bei("detail")),
  ausfuehrungen,
}};
""",
        _aufgabe(sperre=_sperre(halter=HTML_PAYLOAD)),
    )

    assert HTML_PAYLOAD in ergebnis["text"]
    assert "script" not in ergebnis["marken"]
    assert ergebnis["ausfuehrungen"] == []


# --- T4: Keine Aktionsänderung -----------------------------------------


AKTIONEN = r"""
const bedienung = () => ({
  knoepfe: sammle(bei("detail"))
    .filter((knoten) => knoten.marke === "button")
    .map((knoten) => ({
      id: knoten.id,
      text: knoten.textContent,
      status: knoten.dataset.status ?? null,
      disabled: knoten.disabled,
    })),
  auswahlen: sammle(bei("detail"))
    .filter((knoten) => knoten.marke === "select")
    .map((knoten) => ({ id: knoten.id, value: knoten.value })),
  formulare: sammle(bei("detail"))
    .filter((knoten) => knoten.marke === "form")
    .map((knoten) => knoten.id),
});
"""


@ohne_node
def test_t4_gesperrt_und_ungesperrt_haben_gleiche_aktionen():
    ablauf = (
        AKTIONEN
        + f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
return bedienung();
"""
    )
    gesperrt = detail_lauf(ablauf, _aufgabe(sperre=_sperre(dateien=["a.md"])))
    ungesperrt = detail_lauf(ablauf, _aufgabe(sperre=None))

    assert gesperrt == ungesperrt
    assert gesperrt["knoepfe"], "Aufgabe ohne Schreibaktionen unerwartet"
    assert "nachtrag-formular" in gesperrt["formulare"]


# --- T5: Eindeutig beim erneuten Zeichnen -------------------------------


@ohne_node
def test_t5_erneutes_rendern_zeigt_genau_einen_hinweis():
    ergebnis = _lies_hinweis(
        f"""
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
const ersterLauf = anzahl("detail", {json.dumps(HINWEIS_ID)});
await detail.ladeDetail({{ unterpunkt: {json.dumps(APP_PFAD)} }});
return {{
  ersterLauf,
  zweiterLauf: anzahl("detail", {json.dumps(HINWEIS_ID)}),
}};
""",
        _aufgabe(sperre=_sperre(dateien=["a.md"])),
    )

    assert ergebnis["ersterLauf"] == 1
    assert ergebnis["zweiterLauf"] == 1


# --- Abgrenzung: keine neuen Senken, Rahmen unverändert -----------------


def test_rahmen_dateien_unveraendert():
    for name in ("index.html", "style.css"):
        quelle = lies(STATIC_DIR / name)
        assert HINWEIS_ID not in quelle

    detail = lies(DETAIL_JS)
    for senke in ("innerHTML", "insertAdjacentHTML", "document.write(", "eval("):
        assert senke not in detail
    assert HINWEIS_ID in detail
    # A29-Freigabe-Sperre bleibt unverändert daneben bestehen.
    assert "detail-sperre-hinweis" in detail
