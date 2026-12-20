"""HTTP-Server der OKF-Projekt-Manager-SPA.

App-Factory ``create_app(bundle_root)`` liefert die statischen Dateien und einen
einheitlichen JSON-Fehlerhandler; ``main()`` startet den Server über
``BUNDLE_ROOT`` und ``PORT`` aus der Umgebung. Lokal und in Colab gleichermaßen.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException, default_exceptions

import freigabe
import meta
import nachtrag
import neu_aufgabe
import neu_welle
import okf_bundle
import overview
import sessions_api

STATIC_DIR = Path(__file__).resolve().parent / "static"

HOST = "0.0.0.0"
PORT_STANDARD = 5000

# A46-P4: periodischer Session-Abgleich im Server (best effort).
ABGLEICH_INTERVALL_ENV = "SESSION_ABGLEICH_INTERVALL"
ABGLEICH_INTERVALL_STANDARD = 60
ABGLEICH_WARNUNG = "Warnung: Session-Abgleich fehlgeschlagen."

# Deutsche Standardtexte; eigene Beschreibungen (z. B. per ``abort``) haben Vorrang.
DEUTSCHE_MELDUNGEN = {
    400: "Ungültige Anfrage.",
    403: "Zugriff nicht erlaubt.",
    404: "Nicht gefunden.",
    405: "Methode nicht erlaubt.",
    500: "Interner Serverfehler.",
}


class StartFehler(ValueError):
    """Konfigurationsfehler beim Start; die Meldung geht verständlich nach stderr."""


def create_app(bundle_root: str | os.PathLike[str]) -> Flask:
    """Erzeugt die App für das Bundle unter ``bundle_root``.

    Setzt ``okf_bundle.BUNDLE_ROOT``, damit alle Fachmodule dieselbe Wurzel
    verwenden. Wirft :class:`StartFehler`, wenn die Wurzel kein Verzeichnis ist.
    """
    wurzel = _pruefe_bundle_root(bundle_root)
    okf_bundle.BUNDLE_ROOT = str(wurzel)

    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config["BUNDLE_ROOT"] = str(wurzel)
    # Fehler werden immer als JSON beantwortet, nie als HTML-Traceback.
    app.config["PROPAGATE_EXCEPTIONS"] = False
    app.json.ensure_ascii = False

    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.errorhandler(HTTPException)
    def http_fehler(fehler: HTTPException):
        return jsonify(error=_fehler_meldung(fehler)), fehler.code or 500

    @app.errorhandler(Exception)
    def unerwarteter_fehler(fehler: Exception):
        app.logger.exception("Unbehandelter Fehler")
        return jsonify(error="Interner Serverfehler"), 500

    for fehler_typ, code in _domaenen_fehler():
        app.register_error_handler(fehler_typ, _domaenen_handler(code))

    @app.get("/api/overview")
    def api_overview():
        return jsonify(overview.liste())

    @app.get("/api/file")
    def api_file():
        pfad = (request.args.get("path") or "").strip()
        if not pfad:
            abort(400, description="Parameter path fehlt")
        # A50-F2: einzige Datenquelle der Sperr-Warnung in der Detailansicht.
        daten = overview.details(pfad)
        daten["sperre"] = sessions_api.sperre_fuer_pfad(pfad)
        return jsonify(daten)

    @app.get("/api/aufgaben")
    def api_aufgaben():
        return jsonify(overview.liste("aufgaben"))

    @app.get("/api/wellen")
    def api_wellen():
        return jsonify(overview.liste("wellen"))

    @app.post("/api/nachtrag")
    def api_nachtrag():
        daten = _json_nutzdaten()
        pfad = _pflicht_pfad(daten)
        sessions_api.pruefe_schreibsperre(pfad, _session_kopf())
        nachtrag.anfuegen(pfad, daten.get("text"))
        return jsonify({"path": pfad, **overview.details(pfad)})

    @app.post("/api/task")
    def api_task():
        daten = _json_nutzdaten()
        _ohne_pfadfeld(daten)
        # Unter-Aufgaben hängen an der Eltern-Aufgabe: nur die kann gesperrt sein.
        parent = daten.get("parent")
        if (
            isinstance(parent, str)
            and parent.strip().startswith("aufgaben/")
            and parent.strip().endswith(".md")
        ):
            sessions_api.pruefe_schreibsperre(parent.strip(), _session_kopf())
        return jsonify(path=neu_aufgabe.anlegen(daten))

    @app.post("/api/welle")
    def api_welle():
        daten = _json_nutzdaten()
        _ohne_pfadfeld(daten)
        # Der tatsächliche Kandidat zählt (ggf. ``-2``), nie der belegte Name (N1).
        # Defense-in-Depth: neue Wellen sind nie gesperrt, weil ``_freier_pfad``
        # einen freien Namen liefert; der Schutz gegen Überschreiben liegt dort.
        kandidat = neu_welle._freier_pfad(daten.get("titel"))
        sessions_api.pruefe_schreibsperre(kandidat, _session_kopf())
        return jsonify(path=neu_welle.anlegen(daten))

    @app.get("/api/sessions")
    def api_sessions():
        """Lese-API der Session-Registry (A49): Status, Sperren, Markierung."""
        return jsonify(sessions_api.liste())

    @app.post("/api/session/loeschen-markieren")
    def api_session_loeschen_markieren():
        """Menschen-Kanal: Lösch-Markierung setzen/entfernen (``{id, ...}``)."""
        daten = _json_nutzdaten()
        return jsonify(
            sessions_api.markiere(
                daten.get("id"),
                entfernen=daten.get("entfernen", False),
                bestaetigen=daten.get("bestaetigen", False),
            )
        )

    @app.post("/api/freigabe")
    def api_freigabe():
        """Menschen-Kanal: Freigabe setzen/entziehen (``{path, wert}``)."""
        daten = _json_nutzdaten()
        pfad = _pflicht_pfad(daten)
        if "wert" not in daten:
            raise okf_bundle.EingabeFehler("Feld wert fehlt")
        frontmatter = freigabe.setzen(pfad, daten["wert"], herkunft=freigabe.MENSCH)
        return jsonify(
            path=pfad,
            freigabe=freigabe.ist_freigegeben(frontmatter),
            frontmatter=frontmatter,
        )

    @app.post("/api/meta")
    def api_meta():
        daten = _json_nutzdaten()
        pfad = _pflicht_pfad(daten)
        # Fail-closed: ``freigabe`` ist ein Menschen-Recht, auch bei ``false``.
        if "freigabe" in daten:
            raise meta.RechteFehler(meta.MELDUNG_FREIGABE)
        # A50-F2: erst das Menschen-Recht (403), dann die fremde Sperre (409).
        sessions_api.pruefe_schreibsperre(pfad, _session_kopf())
        # Nur gesetzte Felder weitergeben: ``meta`` prüft die Whitelist strikt.
        ziele = {
            feld: daten[feld]
            for feld in ("owner", "status")
            if feld in daten and daten[feld] is not None
        }
        # ``welle`` auch als ``null`` durchreichen — das entfernt die Zuordnung.
        if "welle" in daten:
            ziele["welle"] = daten["welle"]
        if not ziele:
            raise okf_bundle.EingabeFehler("Keine setzbaren Felder")
        return jsonify(path=pfad, frontmatter=meta.setzen(pfad, **ziele))

    return app


def _json_nutzdaten() -> dict:
    """JSON-Body als Objekt; fehlender oder ungültiger Body ist ein Eingabefehler."""
    daten = request.get_json(silent=True)
    if not isinstance(daten, dict):
        raise okf_bundle.EingabeFehler("JSON-Body fehlt oder ist kein Objekt")
    return daten


def _session_kopf() -> str | None:
    """``X-Session-Id`` der Schreibanfrage; leer oder fehlend bedeutet Mensch."""
    return (request.headers.get("X-Session-Id") or "").strip() or None


def _pflicht_pfad(daten: dict) -> str:
    """Bundle-relativer ``path`` aus dem Body; fehlt er, ist die Eingabe ungültig.

    Der Laufzeitbereich der Sessions (A45) ist über die Datei-API nie
    schreibbar: ``markiert_loeschen`` ist ein Menschen-Kanal (A49).
    """
    pfad = daten.get("path")
    if not isinstance(pfad, str) or not pfad.strip():
        raise okf_bundle.EingabeFehler("Feld path fehlt")
    pfad = pfad.strip()
    # Vollständig dekodiert und aufgelöst prüfen: ``sessions%252F…`` oder ein
    # Symlink-Alias dürfen die Sessions-Schranke nicht umgehen (A49-W1).
    if sessions_api.ist_registry_pfad(pfad):
        raise meta.RechteFehler(sessions_api.MELDUNG_REGISTRY)
    return pfad


def _ohne_pfadfeld(daten: dict) -> None:
    """Anlegen-Endpunkte bestimmen ihren Pfad selbst; ein ``path`` im Body ist unzulässig."""
    if "path" in daten:
        raise okf_bundle.EingabeFehler("Feld path ist bei diesem Endpunkt nicht erlaubt")


def main() -> int:
    """Startet den Server aus der Umgebung; Rückgabe ist der Exit-Code."""
    try:
        bundle_root = _bundle_root_aus_umgebung()
        port = _port_aus_umgebung()
        app = create_app(bundle_root)
    except StartFehler as fehler:
        print(f"Start abgebrochen: {fehler}", file=sys.stderr)
        return 1

    if _port_belegt(HOST, port):
        print(f"Start abgebrochen: Port {port} ist bereits belegt.", file=sys.stderr)
        return 1

    _starte_abgleich()
    print(f"OKF Projekt-Manager startet auf http://{HOST}:{port}", flush=True)
    try:
        app.run(host=HOST, port=port, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        print("Server beendet.", flush=True)
    except OSError as fehler:
        print(f"Start abgebrochen: Port {port} ist bereits belegt ({fehler}).", file=sys.stderr)
        return 1
    return 0


def _fehler_meldung(fehler: HTTPException) -> str:
    """Eigene Beschreibung (aus ``abort``) vor dem deutschen Standardtext."""
    vorgabe = default_exceptions.get(fehler.code)
    eigene = fehler.description
    if eigene and (vorgabe is None or eigene != vorgabe.description):
        return eigene

    bekannt = DEUTSCHE_MELDUNGEN.get(fehler.code)
    if bekannt:
        return bekannt
    return f"Anfrage fehlgeschlagen ({fehler.code})."


def _domaenen_fehler() -> list[tuple[type[Exception], int]]:
    """Domänen-Exceptions mit HTTP-Code; optionale Typen nur, wenn vorhanden."""
    fehler: list[tuple[type[Exception], int]] = [
        (okf_bundle.BundlePfadFehler, 400),
        (okf_bundle.FrontmatterFehler, 400),
        (okf_bundle.EingabeFehler, 400),
        (meta.RechteFehler, 403),
        (sessions_api.SperreFehler, 409),
        (FileNotFoundError, 404),
    ]

    reserviert = getattr(okf_bundle, "ReservierteDateiFehler", None)
    if reserviert is not None:
        fehler.append((reserviert, 403))
    return fehler


def _domaenen_handler(code: int):
    """JSON-Fehlerhandler für Domänen-Exceptions mit verständlicher Meldung."""

    def handler(fehler: Exception):
        meldung = _sichere_meldung(fehler, code)
        return jsonify(error=meldung), code

    return handler


def _sichere_meldung(fehler: Exception, code: int) -> str:
    """Eigene Domänenmeldungen durchreichen; OS-Meldungen können Pfade enthalten.

    Echte Betriebssystemfehler (``errno`` gesetzt) werden durch den neutralen
    Standardtext ersetzt — Fehlermeldungen nennen nie Dateipfade oder OS-Details.
    """
    if isinstance(fehler, OSError) and fehler.errno is not None:
        return DEUTSCHE_MELDUNGEN.get(code) or "Anfrage fehlgeschlagen"
    meldung = str(fehler).strip()
    return meldung or DEUTSCHE_MELDUNGEN.get(code) or "Anfrage fehlgeschlagen"


def _pruefe_bundle_root(bundle_root: str | os.PathLike[str] | None) -> Path:
    """Liefert die absolute Bundle-Wurzel oder wirft :class:`StartFehler`.

    Die Meldungen nennen bewusst keinen Pfad: Startfehler gehen nach stderr und
    sollen keine absoluten Pfade/OS-Details preisgeben (A7-2).
    """
    if bundle_root is None or not str(bundle_root).strip():
        raise StartFehler("BUNDLE_ROOT ist nicht gesetzt (z. B. BUNDLE_ROOT=./wissen).")

    wurzel = Path(os.path.realpath(str(bundle_root).strip()))
    if not wurzel.is_dir():
        raise StartFehler("BUNDLE_ROOT ist kein Verzeichnis (z. B. BUNDLE_ROOT=./wissen).")
    return wurzel


def _bundle_root_aus_umgebung() -> str:
    wert = os.environ.get("BUNDLE_ROOT")
    if wert is None or not wert.strip():
        raise StartFehler("BUNDLE_ROOT ist nicht gesetzt (z. B. BUNDLE_ROOT=./wissen).")
    return wert.strip()


def _port_aus_umgebung() -> int:
    roh = os.environ.get("PORT", "").strip()
    if not roh:
        return PORT_STANDARD
    try:
        port = int(roh)
    except ValueError:
        raise StartFehler(f"PORT ist keine Zahl: {roh!r}") from None
    if not 1 <= port <= 65535:
        raise StartFehler(f"PORT liegt außerhalb von 1–65535: {port}")
    return port


def _port_belegt(host: str, port: int) -> bool:
    """Prüft vorab, ob der Port belegt ist (Werkzeug meldet das sonst erst spät)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return True
    return False


# --- A46-P4: Periodischer Session-Abgleich ---------------------------------


def _abgleich_intervall() -> int:
    """Intervall des periodischen Abgleichs in Sekunden (Default 60, per Env).

    Ungültige oder nicht positive Werte werden gewarnt und durch den
    Standardwert ersetzt (fail-safe statt stiller Fehlkonfiguration).
    """
    roh = os.environ.get(ABGLEICH_INTERVALL_ENV, "").strip()
    if not roh:
        return ABGLEICH_INTERVALL_STANDARD
    try:
        sekunden = int(roh)
    except ValueError:
        sekunden = 0
    if sekunden <= 0:
        print(
            f"Warnung: {ABGLEICH_INTERVALL_ENV}={roh!r} ist unzulässig, "
            f"nutze {ABGLEICH_INTERVALL_STANDARD} s.",
            file=sys.stderr,
        )
        return ABGLEICH_INTERVALL_STANDARD
    return sekunden


def _abgleich_erlaubt() -> bool:
    """Unter pytest keinen Hintergrundabgleich starten (Testschutz)."""
    return not os.environ.get("PYTEST_CURRENT_TEST")


def _abgleich_einmal() -> bool:
    """Ein Abgleich, best effort: Fehler werden gewarnt, nie weitergereicht."""
    try:
        import session_abgleich

        session_abgleich.aufraeumen()
        return True
    except Exception:
        print(ABGLEICH_WARNUNG, file=sys.stderr)
        return False


def _abgleich_schleife(intervall: int, ende: threading.Event) -> None:
    """Ruft den Abgleich periodisch auf, bis ``ende`` gesetzt ist."""
    while not ende.wait(intervall):
        _abgleich_einmal()


def _starte_abgleich() -> threading.Thread | None:
    """Startet den periodischen Abgleich als Daemon-Thread (best effort)."""
    if not _abgleich_erlaubt():
        return None
    ende = threading.Event()
    thread = threading.Thread(
        target=_abgleich_schleife,
        args=(_abgleich_intervall(), ende),
        name="session-abgleich",
        daemon=True,
    )
    thread.start()
    return thread


if __name__ == "__main__":
    sys.exit(main())
