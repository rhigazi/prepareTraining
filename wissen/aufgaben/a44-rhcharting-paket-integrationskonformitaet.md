---
type: Task
title: 'A44: RHCharting-Paket-Konformität zu Integrationsabschnitt 11 (Upload, Installation, Chart-Anwendung)'
description: 'Nachtrag zu A43: Das RHCharting-Modellpaket so absichern, dass es zum RHCharting-Aufnahmeweg passt – ZIP-Upload mit Staging, Installation in isolierter venv mit Smoke-Test, wiederholbare Chart-Anwendung mit Parameter-Overrides, deklarierte Darstellbarkeit der Outputs und lokale End-to-End-Verifikation.'
task_status: abgeschlossen
phase: 7
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: Integrationskonformität Abschnitt 11 umgesetzt, E2E grün, zur Abnahme"
freigabe: true
---

# Ziel

Das unter A43 entstehende RHCharting-Modellpaket so absichern, dass es zum in Abschnitt 11 des Vertrags beschriebenen RHCharting-Aufnahmeweg passt: ZIP-Upload → Staging-/Prüfansicht → Installation in isolierter `.venv` → Smoke-Test → Anwendung im Chart mit Parameterdialog → Bewertung/Entfernen. A44 ergänzt A43 um die integrationsseitigen Auflagen; die RHCharting-Interna (Dialog, API, CLI) werden hier nicht implementiert.

# Akzeptanzkriterien

- **ZIP-Upload-Konformität (Abschnitt 11.1):** Das Paket ist als **rohes ZIP** einreichbar (kein Base64/JSON-Wrapping). Genau eine `model.json` an der Wurzel oder in genau einem Top-Level-Ordner; keine absoluten Pfade, keine `..`-Pfade, keine Symlinks aus dem Paket heraus; keine ZIP-Bomben-Struktur (plausible Kompressionsrate, entpackte Größe dokumentiert); keine `__pycache__`, `.pyc`, `.venv`, keine Secrets; Gesamtgröße ≤ 256 MB (realistisch deutlich darunter).
- **Manifest & Hashes:** `model.json` vollständig nach Abschnitt 2, alle `artifacts`-Pfade existieren innerhalb der Paketwurzel, `sha256` und `bytes` stimmen; `verification` verweist auf vorhandene Smoke-Dateien.
- **Wiederholbare, zustandslose Adapter-Ausführung (Abschnitt 11.3):** Der Adapter ist mehrfach für beliebige Chart-Datasets aufrufbar, ohne an einen Lauf gebunden zu sein oder Zustand zwischen Aufrufen zu halten. Er schreibt ausschließlich die vorgegebene Response-Datei und ggf. System-Temp; kein Netzwerk; liest außer der Request-Datei nur Dateien innerhalb der Paketwurzel.
- **Parameter aus dem Chart-Dialog:** `params.threshold` und `params.cooldown_bars` werden tatsächlich auf Signal und `meta` angewendet; unbekannte Parameter werden dokumentiert ignoriert oder mit Exit ≠ 0 abgelehnt.
- **Darstellbarkeit der Outputs (Abschnitt 11.3):** Die in `model.json` deklarierten Outputs passen zu RHCharting-Rendering (`prob_*` als eigenes Pane, `signal` z. B. als Histogramm, optional Overlay/Marker); `key`, `kind`, `semantic`, `range`, `values`, `nullable`, `pane`, `style` sind konsistent zum Response-JSON.
- **Installierbarkeit (Abschnitt 11.2):** Frische `.venv` + `pip install -r runtime/requirements.txt` läuft fehlerfrei; keine `system_packages` nötig (TA-Lib als Wheel nachweisen); Smoke-Test läuft nach der Installation im selben venv grün.
- **Lokale End-to-End-Verifikation:** Ein reproduzierbarer Check bildet den RHCharting-Fluss lokal nach: Paket-ZIP bauen → Struktur/Hashes validieren → frisches venv installieren → Adapter mit `smoke_request.json` ausführen und `smoke_expected.json` innerhalb der Toleranz reproduzieren → Adapter mit einem zweiten Dataset und überschriebenen Parametern ausführen und Response gegen das Schema validieren.
- **Abgrenzung:** Keine Änderung an RHCharting-Code; keine Umsetzung von `tools/modelctl.py` oder `/api/models/...` – nur die Erzeuger-Seite und deren lokale Verifikation.

# Testfälle (TDD)

- T44.01: ZIP-Struktur-Check – genau ein Wurzelkandidat mit `model.json`, keine absoluten/`..`-Pfade, keine verbotenen Dateien (`__pycache__`, `.pyc`, `.venv`), Größe ≤ Limit.
- T44.02: Kompressions-/Entpackgrößen-Plausibilität (Zip-Bomben-Schutz) dokumentiert und im Validator geprüft.
- T44.03: Manifest + Hash-Verifikation aller Artefakte (Pfad innerhalb der Wurzel, `sha256`, `bytes`).
- T44.04: Frisches venv, `pip install -r runtime/requirements.txt`, Adapter mit `smoke_request.json` → `smoke_expected.json` innerhalb der Toleranz (Exit 0).
- T44.05: Zweiter Dataset-Lauf mit `params.threshold`/`params.cooldown_bars`-Override → Signal/`meta` ändern sich gemäß Parameter.
- T44.06: Zwei aufeinanderfolgende Läufe mit gleicher Eingabe liefern identische Response (Determinismus, kein Zustand).
- T44.07: Response-Schema-Validierung – Länge exakt `len(bars)`, alle deklarierten Keys vorhanden, keine undeklarierten, `null`-Muster, Wertebereiche, `prob_*`-Summe ≈ 1 auf gültigen Bars.
- T44.08: Nebenwirkungsfreiheit – nur Response-Datei/Temp geschrieben, kein Netzwerkzugriff (Testdoppel/Review).
- T44.09: Keine Secrets, keine absoluten Pfade, keine Umgebungs-Pfade im ZIP und in der Response.
- T44.10: Warmup-Semantik im installierten Paket – `valid_features: false`, `prob_*: null`, `signal: 0`, danach gültige Bars.
- T44.11: Zu wenige Bars (< `min_bars`) → Exit ≠ 0, keine halb geschriebene Response.
- T44.12: Request ohne `vw` → Close wird verwendet, Exit 0 (Warnung erlaubt).

# Kontext

- **A43 läuft** (Session-Sperre); A44 ergänzt A43 um die Auflagen aus Abschnitt 11. Bei Abweichungen zwischen A43 und A44 gilt für den Integrationsteil A44.
- Vertrag: [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md). Die Datei wurde **nach dem A43-Claim** um Abschnitt 11 ergänzt (Commit `a3c3457`) – vor der Umsetzung neu lesen, nicht aus einer alten Kopie arbeiten.
- RHCharting-seitiger Ablauf (Abschnitt 11, nicht zu implementieren): Upload per „Modelle"-Button/Drag & Drop als rohes ZIP, serverseitige Prüfung + Staging, Installation erst auf Klick nach `.rhcharting/models/<id>/` mit isolierter `.venv` und asynchronem Smoke-Test (Status `bereit`/`fehler`/`deinstalliert`), Anwendung pro Dataset mit Parameterdialog, Darstellung gemäß Manifest, Bewerten/Entfernen; CLI/API-Pendant `tools/modelctl.py` und `/api/models/...`.
- Modellbasis: `baseline_opt`/`base_07` (Val-F1 0.411, Test 0.412, OOT 0.441, Threshold 0.5, Cooldown 5); Artefakte aus `runs/eval_3ways/baseline_opt/best/` bzw. `production_models_new/baseline_opt/active/`.
- Referenz-Inference: `predict_production.py`, `production_common.py`, `annotate_extremes.py`, `prepareTraining.py`, `train_turning_points.py`, `extremes_tool.py`, `fib_features.py`.

# Betroffene Dateien

- A43-Arbeitsstand: `rhcharting_package/turning_point_baseline_opt/` (`model.json`, `runtime/`, `artifacts/`, `reference/`, `README.md`) – Ergänzungen für Upload-/Installations-Konformität.
- `build_rhcharting_package.py` – ZIP-Erzeugung und Validierung (Struktur, Hashes, Größen).
- `tests/test_rhcharting_package.py` – T44.01–T44.12 ergänzen.
- Evtl. neu: `validate_rhcharting_package.py` – eigenständiger Validator (ZIP-Struktur, Hashes, Schema), nutzbar ohne RHCharting.
- Lesend: `docs/rhcharting-model-package-v1.md`, `runs/eval_3ways/baseline_opt/best/`, `production_models_new/baseline_opt/active/`, `predict_production.py`, `production_common.py`, `annotate_extremes.py`, `prepareTraining.py`, `train_turning_points.py`, `extremes_tool.py`, `fib_features.py`.

# Ergebnisse

- **2026-12-29 — Umsetzung und Verifikation (Nachtrag zu A43, Session `ses_d3f001f98ffd9NxOwqoKxLl1Yv`):** Freigabe per Chat („A44 kannst du gleich mit erledigen“) und `freigabe: true`; Vertrag inklusive Abschnitt 11 (`a3c3457`) neu gelesen und umgesetzt; keine RHCharting-Interna/`tools/modelctl.py`/`/api/models/...` angefasst.
- **ZIP-Upload-Konformität:** Rohes ZIP mit genau einem Top-Level-Ordner `turning_point_baseline_opt/` und genau einer `model.json`; keine absoluten/`..`-Pfade, keine Symlinks, keine `__pycache__`/`.pyc`/`.venv`, keine Secrets/Umgebungspfade; 14 Dateien, ZIP 115 941 B, entpackt 186 811 B, Kompressionsrate 1,647:1; Limits im Validator dokumentiert (ZIP ≤ 256 MiB, entpackt ≤ 256 MiB, ≤ 2000 Einträge, Ratio ≤ 100:1) und getestet.
- **Manifest/Hashes/Darstellbarkeit:** `artifacts` (Checkpoint, Scaler, Config, Gewichte) mit korrekten sha256/bytes; Outputs enthalten `key`, `kind`, `semantic`, `range`, `values`, `nullable`, `pane`, `style`: `prob_*` separat/Linie, `signal`/`raw_signal` separat/Histogramm, `confidence` separat/Linie, `valid_features` separat/Linie.
- **Installation/Chart-Anwendung:** `validate_rhcharting_package.py` (eigenständiger Validator), `verify_rhcharting_e2e.py` (Builder → ZIP-Validierung → Staging-Extract → frisches `.venv` → `pip install -r runtime/requirements.txt` → Smoke-Test → zweiter Dataset-Lauf mit Parameter-Overrides → Schema-/Nebenwirkungsprüfung). Parameter `params.threshold`/`params.cooldown_bars` wirken auf Signale und `meta` (Override 0.6/10: 29→17 Signale; `cooldown_bars=1` → `signal == raw_signal`); unbekannte Parameter werden ignoriert und als Warnung dokumentiert; Request ohne `vw` nutzt Close mit Warnung.
- **Tests:** `tests/test_rhcharting_package.py` um T44.01–T44.12 ergänzt (Gesamt 22 passed, inkl. T43.01–T43.10); T44.04 weist frisches venv + Import von TA-Lib/numpy/pandas/sklearn/joblib + Smoke-Reproduktion innerhalb Toleranz nach; Warmup (`valid_features: false`, `prob_*: null`, `signal: 0`, danach gültig) im installierten Paket geprüft; zu wenige Bars (< `min_bars`) → Exit ≠ 0 und keine Response-Datei geschrieben/überschrieben; Determinismus und Nebenwirkungsfreiheit (Paketbaum vor/nach Lauf identisch, nur Response-Datei, keine Netzwerkimporte).
- **Abgrenzung:** Keine Änderung an RHCharting; keine Secrets; pre-existing `tools/tests`-Altfehler (2, unabhängig) unverändert; paketierte ZIP-Datei lokal und per `.gitignore` nicht versioniert; Paketordner + Builder/Validator/E2E + Tests sind versioniert.
- **RHCharting-Prüfung (2026-12-29):** Integrationskonformität bestätigt (Manifest `rhcharting.model` v1, ein Top-Level-Ordner, `.venv` + Requirements, Smoke `bereit`, Chart-Anwendung mit unabhängiger Bewertung). Einzige Nachbesserung: Paketversion auf `1.0.1` erhöht und Smoke-Request/-Expected/Hashes neu erzeugt, Handover-Paket `v1.0.1` neu gebaut.
