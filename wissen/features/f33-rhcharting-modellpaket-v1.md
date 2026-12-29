---
type: Feature
title: 'F33: RHCharting-Modellpaket v1 für den Turning-Point-Indikator (A43/A44)'
description: Selbstbeschreibendes RHCharting Model Package v1 für baseline_opt/base_07 mit Manifest, Offline-Adapter, gepinnter Runtime, Smoke-Test, ZIP-Upload-Konformität (Abschnitt 11), Parameter-Overrides, Output-Rendering-Metadaten und lokaler End-to-End-Verifikation.
status: umgesetzt
priority: hoch
---
# Ziel
Das Turning-Point-Modell `baseline_opt`/`base_07` so als RHCharting-Modellpaket v1 verpacken, dass RHCharting es ohne Codeänderung per rohem ZIP hochladen, in einer isolierten `.venv` installieren, per Smoke-Test prüfen und im Chart mit Parameterdialog anwenden kann.

# Umfang
- **Paket `rhcharting_package/turning_point_baseline_opt/`:** `model.json` (Schema `rhcharting.model` v1, `turning_point_baseline_opt` v1.0.1, Inputs/Outputs/Evaluation/Training/Reference-Metrics/Verifikation/Artefakte), `runtime/adapter.py` (`--request`/`--response`, Offline, deterministisch, keine Fremdschreibzugriffe), `runtime/lib/` (16 ATR-normierte Features aus OHLCV, reine NumPy-MLP-Inferenz, NMS/Threshold/Cooldown), `runtime/requirements.txt` (vollständig gepinnt), `artifacts/` (Checkpoint, Scaler, Config, extrahierte Gewichte), `reference/` (Smoke-Request mit 200 echten AAPL-1h-Bars, Smoke-Expected), `README.md`.
- **Runtime:** TA-Lib 0.8.4 als pip-Wheel mit statisch gebundener C-Bibliothek (kein `runtime.system_packages`); keine PyTorch-Abhängigkeit zur Laufzeit, Referenz-Checkpoint bleibt als Provenienz im Paket.
- **Evaluation/Parameter:** `swing_high_low` 6/6, `min_move_atr` 1.5, Wilder-ATR 14, Horizont 6, Konfliktregel über größere Gegenbewegung; Defaults Threshold 0.5 / Cooldown 5; `params.threshold`/`params.cooldown_bars` überschreiben und erscheinen in `meta`.
- **ZIP-Upload/Integration (Abschnitt 11):** rohes ZIP mit einem Top-Level-Ordner, genau einer `model.json`, relativen Pfaden, keinen Symlinks/`..`/Caches/.venv/Secrets; Validator prüft Größen-/Kompressionslimits (256 MiB/256 MiB/2000/100:1); Outputs deklarieren `pane`/`style` (prob_* separat/Linie, Signal separat/Histogramm, confidence/valid separat/Linie).
- **Werkzeuge/Tests:** `build_rhcharting_package.py` (deterministischer Builder inkl. ZIP), `validate_rhcharting_package.py` (eigenständiger Paket-/ZIP-/Response-Validator), `verify_rhcharting_e2e.py` (lokale End-to-End-Verifikation mit frischem venv), `tests/test_rhcharting_package.py` (T43.01–T43.10, T44.01–T44.12, **22 passed**).

# Abgrenzung
- Keine RHCharting-Interna (`tools/modelctl.py`, `/api/models/...`, UI) implementiert; nur Erzeuger-Seite und lokale Verifikation.
- Keine Profitabilitätsbehauptung; bekannte Grenzen (nur 5m/15m/1h, 11 Ticker, OOT nur AAPL, geringe Precision/Extra-Rate, Warmup 79 Bars, min 100 Bars) stehen im Paket-README und Manifest.
- ZIP-Datei ist lokal gebaut und per `.gitignore` (`*.zip`) nicht versioniert; der Paketordner + Builder sind die Quelle.

# Verweise
- Aufgaben: [/aufgaben/a43-rhcharting-modellpaket-v1.md](/aufgaben/a43-rhcharting-modellpaket-v1.md), [/aufgaben/a44-rhcharting-paket-integrationskonformitaet.md](/aufgaben/a44-rhcharting-paket-integrationskonformitaet.md)
- Vertrag: [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md)
- Paket: [README](../../rhcharting_package/turning_point_baseline_opt/README.md)
- Vorgänger: [F5](/features/f5-produktions-bundles.md), [F10](/features/f10-hyperparameter-ergebnisse.md)
