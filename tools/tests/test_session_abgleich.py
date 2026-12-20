"""Tests für Lebendigkeitsprüfung und Aufräumen der Sessions (A46-P1/P2/P3).

Die Umgebungsprobe wird injiziert (``PID existiert``, ``Prozess-Startzeit``,
``Boot-ID``); die Tests brauchen weder echte Prozesse noch Uhrzeiten.
``pid``/``prozess_start``/``boot_id`` folgen dem Registry-Format aus A45
(``session.py``). ``jetzt`` wird ebenfalls injiziert. Aufgeräumt wird
ausschließlich auf ``tmp_path``-Bundles; ``wissen/sessions/`` des echten
Bundles wird nie beschrieben.
"""

import builtins
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import session  # noqa: E402
import session_abgleich  # noqa: E402

JETZT = datetime(2026, 12, 12, 12, 0, 0, tzinfo=timezone.utc)
PID = 4242
STARTZEIT = "4242.17"
BOOT = "boot-test"


def _eintrag(**aenderungen):
    """Registry-Eintrag im A45-Format, standardmäßig mit lebendiger Identität."""
    daten = {
        "id": "abc",
        "pid": PID,
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "heartbeat": JETZT.isoformat(),
    }
    daten.update(aenderungen)
    return daten


def _probe(pid_existiert=True, prozess_start=STARTZEIT, boot_id=BOOT):
    """Injizierte Probe; liefert das Ergebnis der Umgebungsabfrage für einen PID."""
    aufrufe = []

    def probe(pid):
        aufrufe.append(pid)
        return session_abgleich.Probe(
            pid_existiert=pid_existiert,
            prozess_start=prozess_start,
            boot_id=boot_id,
        )

    probe.aufrufe = aufrufe
    return probe


# --- T1: alter Heartbeat, Prozess lebt --------------------------------------


def test_alter_heartbeat_ist_lebendig():
    eintrag = _eintrag(heartbeat=(JETZT - timedelta(hours=2)).isoformat())
    probe = _probe()

    assert session_abgleich.ist_lebendig(eintrag, probe, JETZT) is True
    # Die Probe wird mit dem gespeicherten PID befragt.
    assert probe.aufrufe == [PID]


# --- T2: PID fehlt ----------------------------------------------------------


def test_fehlender_pid_ist_tot():
    assert session_abgleich.ist_lebendig(_eintrag(), _probe(pid_existiert=False), JETZT) is False


# --- T3: Startzeit weicht ab (PID-Wiederverwendung) -------------------------


def test_abweichende_startzeit_ist_tot():
    assert session_abgleich.ist_lebendig(_eintrag(), _probe(prozess_start="9999.99"), JETZT) is False


# --- T4: Boot-ID weicht ab (Container-Neustart) ----------------------------


def test_abweichende_boot_id_ist_tot():
    assert session_abgleich.ist_lebendig(_eintrag(), _probe(boot_id="boot-neu"), JETZT) is False


# --- T5: frischer Heartbeat täuscht nicht ----------------------------------


def test_frischer_heartbeat_taeuscht_nicht():
    eintrag = _eintrag(heartbeat=JETZT.isoformat())

    assert session_abgleich.ist_lebendig(eintrag, _probe(pid_existiert=False), JETZT) is False


# --- T6: Reinheit (kein Prozess-, Datei- oder Uhrzugriff) ------------------


def _verboten(name):
    def verboten(*args, **kwargs):
        raise AssertionError(f"ist_lebendig darf {name} nicht aufrufen")

    return verboten


class _VerboteneZeit:
    """Ersatz für ``datetime``: Systemzeit lesen ist in der reinen Funktion verboten."""

    @classmethod
    def now(cls, *args, **kwargs):
        raise AssertionError("ist_lebendig darf die Systemzeit nicht lesen")


def test_ist_rein_ohne_prozess_datei_und_uhrzugriff(monkeypatch):
    monkeypatch.setattr(os, "kill", _verboten("os.kill"))
    monkeypatch.setattr(os, "stat", _verboten("os.stat"))
    monkeypatch.setattr(builtins, "open", _verboten("open"))
    monkeypatch.setattr(Path, "open", _verboten("Path.open"))
    monkeypatch.setattr(Path, "read_text", _verboten("Path.read_text"))
    monkeypatch.setattr(session_abgleich, "datetime", _VerboteneZeit)

    assert session_abgleich.ist_lebendig(_eintrag(), _probe(), JETZT) is True
    assert session_abgleich.ist_lebendig(_eintrag(), _probe(pid_existiert=False), JETZT) is False


# --- Gemeinsame Helfer für A46-P2/P3 ----------------------------------------


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """Leeres OKF-Bundle unter ``tmp_path/wissen`` als ``BUNDLE_ROOT``."""
    wurzel = tmp_path / "wissen"
    wurzel.mkdir()
    monkeypatch.setenv("BUNDLE_ROOT", str(wurzel))
    return wurzel


def _registriere(session_id, pid, sperren=(), bundle=None):
    """Schreibt einen vollständigen Registry-Eintrag im A45-Format."""
    eintrag = {
        "id": session_id,
        "rolle": "coder",
        "verzeichnis": ".",
        "pid": pid,
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "gestartet": JETZT.isoformat(),
        "heartbeat": JETZT.isoformat(),
        "unter_agenten": [],
        "sperren": list(sperren),
        "status": "aktiv",
        "markiert_loeschen": False,
    }
    session.schreibe_registry(eintrag)
    return eintrag


def _probe_mit(lebendige_pids):
    """Injizierte Probe: nur die genannten PIDs existieren (Startzeit/Boot-ID passen)."""

    def probe(pid):
        lebt = pid in lebendige_pids
        return session_abgleich.Probe(
            pid_existiert=lebt,
            prozess_start=STARTZEIT if lebt else "",
            boot_id=BOOT if lebt else "",
        )

    return probe


def _sperrdatei(bundle, name, halter):
    """Generisches Sperrformat bis A47: JSON mit ``halter`` (Session-ID)."""
    verzeichnis = bundle / "sessions" / "sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"{name}.lock"
    pfad.write_text(json.dumps({"halter": halter, "art": name}), encoding="utf-8")
    return pfad


def _reaper_lock(bundle, pid, lease_bis=None):
    """Vorhandenes ``aufraeumen.lock`` mit Halter-Identität und Lease."""
    pfad = bundle / "sessions" / "aufraeumen.lock"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    inhalt = {
        "pid": pid,
        "prozess_start": STARTZEIT,
        "boot_id": BOOT,
        "erworben": JETZT.isoformat(),
        "lease_bis": (lease_bis if lease_bis is not None else JETZT).isoformat(),
    }
    pfad.write_text(json.dumps(inhalt), encoding="utf-8")
    return pfad


def _logzeilen(bundle):
    pfad = bundle / "sessions" / "log.md"
    if not pfad.is_file():
        return []
    return pfad.read_text(encoding="utf-8").splitlines()


def _registry_datei(bundle, session_id="abc"):
    return bundle / "sessions" / f"s{session_id}.json"


# --- A46-P2: Aufräumen toter Sessions ---------------------------------------


def test_tote_session_gibt_alle_sperren_frei_und_loggt(bundle):
    """Aufgaben- und Datei-Sperre einer toten Session: beide weg, je eine Log-Zeile."""
    _registriere("abc", 9999, sperren=["aufgabe:A45", "datei:planung.md"], bundle=bundle)
    _sperrdatei(bundle, "aufgabe:A45", "abc")
    _sperrdatei(bundle, "datei:planung.md", "abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not _registry_datei(bundle).exists()
    assert not list((bundle / "sessions" / "sperren").glob("*.lock"))
    zeilen = _logzeilen(bundle)
    assert len(zeilen) == 2
    assert all(JETZT.isoformat() in zeile for zeile in zeilen)
    assert any("aufgabe:A45" in zeile for zeile in zeilen)
    assert any("datei:planung.md" in zeile for zeile in zeilen)


def test_lebende_session_bleibt_unangetastet(bundle):
    """Eine lebende Session behält Registry und Sperre; keine Log-Zeile."""
    _registriere("abc", PID, sperren=["aufgabe:A45"], bundle=bundle)
    sperre = _sperrdatei(bundle, "aufgabe:A45", "abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit({PID}), jetzt=JETZT) == 0

    assert _registry_datei(bundle).is_file()
    assert sperre.is_file()
    assert _logzeilen(bundle) == []


def test_aufraeumen_ist_idempotent(bundle):
    """Der zweite Lauf ändert nichts und schreibt keine doppelten Log-Zeilen."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    _sperrdatei(bundle, "aufgabe:A45", "abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0
    nach_erstem = _logzeilen(bundle)
    assert len(nach_erstem) == 1

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert _logzeilen(bundle) == nach_erstem
    assert not _registry_datei(bundle).exists()


def test_bereits_freigegebene_sperre_wird_nicht_doppelt_geloggt(bundle):
    """Abbruch nach dem Löschen, vor dem Loggen: nächster Lauf loggt nicht doppelt."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert _logzeilen(bundle) == []
    assert not _registry_datei(bundle).exists()


def test_abbruch_mitten_in_freigabe_raeumt_naechster_lauf_rest(bundle, monkeypatch):
    """Stirbt ein Lauf mitten in der Freigabe, räumt der nächste den Rest ohne Doppel-Logs."""
    _registriere("abc", 9999, sperren=["a-lock", "b-lock"], bundle=bundle)
    erste = _sperrdatei(bundle, "a-lock", "abc")
    zweite = _sperrdatei(bundle, "b-lock", "abc")

    echt_unlink = Path.unlink

    def kaputt(pfad, *args, **kwargs):
        if pfad == zweite:
            raise OSError("Abbruch mitten in der Freigabe")
        return echt_unlink(pfad, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", kaputt)
    with pytest.raises(OSError):
        session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT)

    assert not erste.exists()
    assert zweite.exists()
    assert len(_logzeilen(bundle)) == 1

    monkeypatch.setattr(Path, "unlink", echt_unlink)
    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not zweite.exists()
    assert not _registry_datei(bundle).exists()
    zeilen = _logzeilen(bundle)
    assert len(zeilen) == 2
    assert len(set(zeilen)) == 2


def test_fremde_sperren_bleiben(bundle):
    """Nur Sperren der toten Session werden freigegeben, nie fremde Halter."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    eigene = _sperrdatei(bundle, "aufgabe:A45", "abc")
    fremde = _sperrdatei(bundle, "aufgabe:A47", "xyz")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not eigene.exists()
    assert fremde.exists()


def test_abweichende_id_erzeugt_keine_zweite_registry_datei(bundle):
    """K4: Der Dateistamm ist die Identität – Markieren schreibt nie unter fremder id."""
    sessions = bundle / "sessions"
    sessions.mkdir()
    pfad = sessions / "sabc.json"
    pfad.write_text(
        json.dumps({"id": "fremd", "pid": 9999, "prozess_start": "0.0", "boot_id": "x"}),
        encoding="utf-8",
    )

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not pfad.exists()
    assert not (sessions / "sfremd.json").exists()


def test_eigene_session_wird_nie_entfernt(bundle):
    """Selbstschutz: die aufrufende Session lebt per Definition, auch bei toter Probe."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    eigene_sperre = _sperrdatei(bundle, "aufgabe:A45", "abc")
    _registriere("xyz", 8888, bundle=bundle)

    assert (
        session_abgleich.aufraeumen(
            probe=_probe_mit(set()), jetzt=JETZT, eigene_id="abc"
        )
        == 0
    )

    assert _registry_datei(bundle, "abc").is_file()
    assert eigene_sperre.is_file()
    assert not _registry_datei(bundle, "xyz").exists()
    assert _logzeilen(bundle) == []


# --- A46-P3: Nebenläufiger Abgleich (aufraeumen.lock) ----------------------


def test_zweiter_abgleich_meldet_laeuft_bereits(bundle, capsys):
    """Simulierte Nebenläufigkeit: Das lebende Reaper-Lock hält den zweiten Lauf ab.

    Statt echter Subprozesse (Tests dürfen keine echten Prozesse brauchen) wird
    das Lock wie von einem laufenden Abgleich gehalten: Der zweite Lauf muss
    sauber mit Exit 0 enden und darf nichts freigeben oder loggen.
    """
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    sperre = _sperrdatei(bundle, "aufgabe:A45", "abc")
    lock = _reaper_lock(bundle, os.getpid(), lease_bis=JETZT + timedelta(minutes=5))
    probe = _probe_mit({os.getpid()})

    assert session_abgleich.aufraeumen(probe=probe, jetzt=JETZT) == 0

    assert "läuft bereits" in capsys.readouterr().out
    assert sperre.is_file()
    assert _registry_datei(bundle).is_file()
    assert _logzeilen(bundle) == []
    assert lock.is_file()


def test_verwaistes_reaper_lock_wird_uebernommen(bundle):
    """Totes Reaper-Lock: Übernahme erst nach Lebendigkeitsprüfung, mit Log."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    _sperrdatei(bundle, "aufgabe:A45", "abc")
    _reaper_lock(bundle, 8888, lease_bis=JETZT + timedelta(minutes=5))

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    zeilen = _logzeilen(bundle)
    assert any("übernommen" in zeile for zeile in zeilen)
    assert not (bundle / "sessions" / "aufraeumen.lock").exists()
    assert not _registry_datei(bundle).exists()


def test_lebendes_reaper_lock_wird_nicht_uebernommen(bundle, capsys):
    """Lebender Halter: keine Übernahme, auch wenn die Lease abgelaufen ist."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    sperre = _sperrdatei(bundle, "aufgabe:A45", "abc")
    lock = _reaper_lock(bundle, os.getpid(), lease_bis=JETZT - timedelta(minutes=5))
    vorher = lock.read_bytes()

    assert session_abgleich.aufraeumen(probe=_probe_mit({os.getpid()}), jetzt=JETZT) == 0

    assert "läuft bereits" in capsys.readouterr().out
    assert lock.read_bytes() == vorher
    assert sperre.is_file()
    assert _logzeilen(bundle) == []


def test_abgelaufene_lease_mit_totem_halter_wird_uebernommen(bundle):
    """Abgelaufene Lease plus toter Halter: Übernahme mit Log."""
    _registriere("abc", 9999, sperren=["aufgabe:A45"], bundle=bundle)
    _sperrdatei(bundle, "aufgabe:A45", "abc")
    _reaper_lock(bundle, 8888, lease_bis=JETZT - timedelta(minutes=5))

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    uebernahme = [zeile for zeile in _logzeilen(bundle) if "übernommen" in zeile]
    assert len(uebernahme) == 1
    assert "Lease abgelaufen" in uebernahme[0]
    assert not (bundle / "sessions" / "aufraeumen.lock").exists()


# --- A46-P4: Automatik bei ``start`` ----------------------------------------


def test_start_raeumt_vor_der_registrierung_auf(bundle, monkeypatch):
    """Reihenfolge: erst Abgleich, dann Registry-Schreiben."""
    aufrufe = []
    monkeypatch.setattr(
        session_abgleich,
        "aufraeumen",
        lambda *args, **kwargs: aufrufe.append("aufraeumen"),
    )
    echt_schreibe = session.schreibe_registry
    monkeypatch.setattr(
        session,
        "schreibe_registry",
        lambda eintrag: aufrufe.append("registrieren") or echt_schreibe(eintrag),
    )

    assert session.main(["start", "--session", "abc"]) == session.EXIT_OK

    assert aufrufe == ["aufraeumen", "registrieren"]


def test_start_dry_run_raeumt_nicht_auf(bundle, monkeypatch):
    """``start --dry-run`` zeigt nur: kein Abgleich, keine Registrierung."""
    aufrufe = []
    monkeypatch.setattr(
        session_abgleich,
        "aufraeumen",
        lambda *args, **kwargs: aufrufe.append("aufraeumen"),
    )

    assert session.main(["start", "--session", "abc", "--dry-run"]) == session.EXIT_OK

    assert aufrufe == []
    assert not _registry_datei(bundle).exists()


# --- A50-F7: A47-Sperren beim Abgleich einsammeln ---------------------------
#
# Seit A47 liegen Aufgaben-Sperren unter ``wissen/aufgaben/.sperren/<aufgabe>.lock``
# (JSON mit ``halter``/``aufgabe``). Der Abgleich muss sie über den Halter oder
# den Registry-Namen ``aufgabe:<stamm>`` finden; das Legacy-Verzeichnis
# ``wissen/sessions/sperren/`` bleibt zweite Quelle für Alt-Sperren.


def _a47_sperrdatei(bundle, name, halter=None, inhalt=None):
    """A47-Sperrdatei unter ``wissen/aufgaben/.sperren/<name>.lock`` anlegen."""
    verzeichnis = bundle / "aufgaben" / ".sperren"
    verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = verzeichnis / f"{name}.lock"
    if inhalt is None:
        inhalt = {"aufgabe": name, "halter": halter, "rolle": "coder"}
    text = inhalt if isinstance(inhalt, str) else json.dumps(inhalt)
    pfad.write_text(text, encoding="utf-8")
    return pfad


def test_a47_sperre_toter_session_wird_freigegeben(bundle):
    """A47-Sperre über den Halter: Sperre und Registry weg, genau eine Log-Zeile."""
    _registriere("abc", 9999, sperren=["aufgabe:a45"], bundle=bundle)
    sperre = _a47_sperrdatei(bundle, "a45", halter="abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not sperre.exists()
    assert not _registry_datei(bundle).exists()
    zeilen = _logzeilen(bundle)
    assert len(zeilen) == 1
    assert "a45" in zeilen[0]


def test_a47_sperre_wird_ueber_den_registry_namen_gefunden(bundle):
    """Registry-Name ``aufgabe:a45`` findet das Lock auch bei fremdem/unlesbarem Halter."""
    _registriere("abc", 9999, sperren=["aufgabe:a45"], bundle=bundle)
    sperre = _a47_sperrdatei(bundle, "a45", inhalt="{kaputtes json")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not sperre.exists()
    assert not _registry_datei(bundle).exists()


def test_lebende_halterin_behaelt_a47_sperre_und_registry(bundle):
    """Lebende Halterin: Lock und Registry bleiben, keine Log-Zeile."""
    _registriere("abc", PID, sperren=["aufgabe:a45"], bundle=bundle)
    sperre = _a47_sperrdatei(bundle, "a45", halter="abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit({PID}), jetzt=JETZT) == 0

    assert sperre.is_file()
    assert _registry_datei(bundle).is_file()
    assert _logzeilen(bundle) == []


def test_legacy_verzeichnis_bleibt_zweite_quelle(bundle):
    """Alt-Sperre unter ``wissen/sessions/sperren/`` wird weiterhin freigegeben."""
    _registriere("abc", 9999, bundle=bundle)
    alt = _sperrdatei(bundle, "alt", "abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert not alt.exists()
    assert len(_logzeilen(bundle)) == 1


def test_dedupe_gibt_dieselbe_sperre_nur_einmal_frei(bundle, monkeypatch):
    """Gleiche Datei über Registry-Name, A47-Pfad und Legacy-Pfad: ein ``unlink``, eine Zeile."""
    _registriere("abc", 9999, sperren=["aufgabe:a45"], bundle=bundle)
    _a47_sperrdatei(bundle, "a45", halter="abc")
    # Das Legacy-Verzeichnis zeigt auf die A47-Ablage: dieselbe Datei, zwei Pfade.
    legacy = bundle / "sessions" / "sperren"
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.symlink_to(bundle / "aufgaben" / ".sperren", target_is_directory=True)

    aufrufe = []
    echt_unlink = Path.unlink

    def zaehlend(pfad, *args, **kwargs):
        aufrufe.append(pfad)
        return echt_unlink(pfad, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", zaehlend)

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert [pfad for pfad in aufrufe if pfad.name == "a45.lock"] == [
        bundle / "aufgaben" / ".sperren" / "a45.lock"
    ]
    assert len(_logzeilen(bundle)) == 1


def test_kaputtes_a47_lock_stuerzt_nicht_ab_und_gibt_nichts_frei(bundle):
    """Ungültiges JSON, Halter unlesbar, nicht registriert: kein Absturz, keine Freigabe."""
    _registriere("abc", 9999, bundle=bundle)
    sperre = _a47_sperrdatei(bundle, "fremd", inhalt="{kein json")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert sperre.is_file()
    assert _logzeilen(bundle) == []


def test_a47_abgleich_ist_idempotent(bundle):
    """Zweiter Lauf ändert nichts und schreibt keine doppelten Log-Zeilen."""
    _registriere("abc", 9999, sperren=["aufgabe:a45"], bundle=bundle)
    _a47_sperrdatei(bundle, "a45", halter="abc")

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0
    nach_erstem = _logzeilen(bundle)

    assert session_abgleich.aufraeumen(probe=_probe_mit(set()), jetzt=JETZT) == 0

    assert _logzeilen(bundle) == nach_erstem
