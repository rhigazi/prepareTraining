---
type: Task
title: 'A43: RHCharting-Modellpaket v1 für den Turning-Point-Indikator (Adapter, Manifest, Smoke-Test)'
description: 'Turning-Point-Bundle baseline_opt als selbstbeschreibendes RHCharting-Modellpaket nach dem Schnittstellenvertrag v1 verpacken: model.json, JSON-Adapter (--request/--response), gepinnte Runtime, Referenz-Smoke-Test und Abnahme der Checkliste.'
task_status: läuft
phase: 2 Umsetzung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: Umsetzung RHCharting-Modellpaket v1"
freigabe: true
---

# Ziel

Das bestehende Turning-Point-Modell (`baseline_opt`, Gewinner aus dem Eval_3ways-Lauf) als **RHCharting Model Package v1** liefern, sodass RHCharting es ohne Codeänderung laden, in einer isolierten Umgebung ausführen, im Chart darstellen und bewerten kann. Maßgeblich ist der Vertrag [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md).

# Akzeptanzkriterien

- **Paketstruktur** nach Vertrag: genau eine `model.json` an der Wurzel, `runtime/adapter.py` + `runtime/requirements.txt`, `artifacts/` (Checkpoint, Scaler, Config), `reference/smoke_request.json` + `reference/smoke_expected.json`, `README.md`.
- **`model.json`** mit `schema: "rhcharting.model"`, `schema_version: 1`, `id: turning_point_baseline_opt` (Muster `^[a-z][a-z0-9_-]{2,63}$`), SemVer-Version, `task: "turning_point"`, `runtime`, `inputs`, `outputs`, `artifacts` (je Pfad `sha256` + `bytes`), `verification`; dazu `evaluation`, `training` und `reference_metrics`.
- **Adapter** `runtime/adapter.py`:
  - Aufruf `python adapter.py --request <req.json> --response <resp.json>`, Arbeitsverzeichnis Paketwurzel, Exit 0 bei Erfolg, Response-Datei geschrieben.
  - Liest die Request-Bars (`t` Unix-Millisekunden, `o/h/l/c/v`, optional `vw`), berechnet **alle** Features selbst aus OHLCV (keine Zusatzspalten wie `RSI(21)`/`SMA(38)` voraussetzen), skaliert mit `feature_scaler.joblib` und führt das MLP aus.
  - Kein Netzwerkzugriff, keine Schreibzugriffe außer Response-Datei und System-Temp, kein interaktiver Input; liest nur Dateien innerhalb der Paketwurzel (außer Request).
  - Deterministisch: gleiche Eingabe + Parameter → gleiche Ausgabe.
  - **Warmup/ungültige Bars:** `valid_features: false`, `prob_*: null`, `signal: 0`, `raw_signal: 0`; unter `min_bars` Exit ≠ 0 mit klarer Meldung.
  - `params.threshold`/`params.cooldown_bars` überschreiben die Defaults aus dem Manifest (0.5 / 5).
- **Response** `rhcharting.model-output` v1: `bars == len(request.bars)`, jede deklarierte Ausgabe als Liste gleicher Länge, `prob_*` auf gültigen Bars Summe ≈ 1 (Toleranz 1e-4) und auf ungültigen Bars `null`, `signal`/`raw_signal` aus `[-1, 0, 1]`, `confidence = max(prob_*)`, `valid_features` boolesch; optional `zones`, `warnings`, `meta`.
- **Runtime:** `requirements.txt` vollständig gepinnt, installiert fehlerfrei in frischem `venv`; TA-Lib als pip-Wheel (kein `system_packages`-Eintrag notwendig, im frischen venv nachweisen); Python-Minor-Version im Manifest.
- **Selbstständigkeit:** Feature-Code und Modellklasse liegen im Paket (kein Import aus dem Trainings-Repo), Abhängigkeiten nur aus `requirements.txt`.
- **Evaluation:** `label_rule` `swing_high_low` exakt der Trainingsdefinition (Fenster 6/6, `min_move_atr` 1.5, ATR 14, `future_horizon_bars` 6, Konfliktregel über größere Gegenbewegung).
- **Training/Referenzmetriken** aus dem Gewinnerlauf: `baseline_opt`/`base_07`, Val-F1 0.411, Test-F1 0.412, OOT-F1 0.441 (AAPL), Threshold 0.5, Cooldown 5; Timeframes 5m/15m/1h, Splits aus dem chronologischen Lauf.
- **Smoke-Test:** `smoke_request.json` ist ein gültiger Request mit ≥ `warmup_bars + 50` Bars (realistische Daten, möglichst mit mindestens einem Nicht-Neutral-Signal); `smoke_expected.json` ist die exakt dazu erzeugte Response; der Adapter reproduziert sie innerhalb der Toleranzen (Wahrscheinlichkeit 1e-4, Wert 1e-6, Signale exakt).
- **README** nennt Training, Daten, Timeframes, bekannte Grenzen und Lizenz.
- **Upload-Kompatibilität (Abschnitt 11 des Vertrags):** das ZIP-Archiv ist per `POST /api/models/import` (rohes ZIP, ≤ 256 MB) einreichbar – genau eine `model.json` an der Wurzel oder in genau einem Top-Level-Ordner, keine absoluten oder `..`-Pfade, keine ZIP-Bomben-Struktur, keine `__pycache__`/`.venv`-Altlasten. Der Adapter ist mehrfach für beliebige Chart-Dataset-Bars aufrufbar (nicht an einen Lauf gebunden) und respektiert `params` aus dem Chart-Dialog.
- **Abnahme-Checkliste** aus Abschnitt 9 des Vertrags vollständig erfüllt; keine Secrets, keine absoluten Pfade, kein `__pycache__`/`.venv` im ZIP.

# Testfälle (TDD)

- T43.01: `model.json` validiert gegen die Pflichtfelder/Constraints aus Abschnitt 2 (Schema, ID-Muster, SemVer, Pfade relativ und innerhalb der Wurzel).
- T43.02: `artifacts`-Einträge stimmen mit tatsächlicher Dateigröße und SHA-256 überein.
- T43.03: Adapter läuft mit `smoke_request.json` und reproduziert `smoke_expected.json` innerhalb der Toleranz (Exit 0, Response geschrieben).
- T43.04: Warmup-Sondierung: erste Bars `valid_features: false`, `prob_*: null`, `signal: 0`; danach gültige Bars mit Summe ≈ 1.
- T43.05: zu wenige Bars (< `min_bars`) → Exit ≠ 0, keine halb geschriebene Response.
- T43.06: Determinismus: zweimaliger Lauf auf gleicher Eingabe liefert identische Werte.
- T43.07: Parameter-Override `threshold`/`cooldown_bars` wirkt auf `signal`/`meta`.
- T43.08: Request ohne `vw` → Adapter verwendet Close (Warnung in `warnings` erlaubt), Exit 0.
- T43.09: Kein Netzwerk- und kein Fremd-Schreibzugriff im Adapter (Code-Review/Testdoppel).
- T43.10: `bash verify.sh`-relevante Nachbartests unverändert grün; Paket-ZIP enthält keine verbotenen Pfade/Artefakte.

# Kontext

- Vertrag: [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md) (Schnittstellenvertrag RHCharting Model Package v1 inkl. Abschnitt 11 „Integration in RHCharting").
- RHCharting-seitiger Ablauf (Abschnitt 11, vom Erzeuger nicht zu implementieren): Upload als rohes ZIP mit Staging-/Prüfansicht, Installation erst auf Klick nach `.rhcharting/models/<id>/` mit isolierter `.venv` und Smoke-Test (Status `bereit`/`fehler`/`deinstalliert`), Anwendung im Chart mit Parameterdialog (`threshold`, `cooldown_bars`) und Darstellung gemäß `outputs`/`pane`/`style`, Bewerten und Entfernen; CLI/API-Pendant (`tools/modelctl.py`, `/api/models/...`).
- Gewinner-Artefakte: `runs/eval_3ways/baseline_opt/best/` (`turning_point_mlp.pt`, `feature_scaler.joblib`, `metrics.json`, `README.md`); gebündelte Fassung `production_models_new/baseline_opt/active/` (Checkpoint, Scaler, `model_config.json`).
- Referenz-Inference: `predict_production.py`, `production_common.py`; Feature-Pipeline `annotate_extremes.py` (16 `feat_*`, ATR-normiert), gemeinsame Basis `prepareTraining.py`, Modellklasse `train_turning_points.py` (`TurningPointMLP`, `suppress_signal_clusters`), Hilfsmodule `extremes_tool.py`, `fib_features.py`.
- Eingabedaten des Laufs: 33 CSVs (11 Ticker × 5Min/15Min/1Hour) aus `raw_data/`, OOT-Ticker AAPL.
- Bekannte Abweichung zum Vertrag, die der Adapter beheben muss: die aktuelle CSV-Ausgabe liefert auf ungültigen Bars Neutralwerte statt `null` und Zeitstempel als String statt Millisekunden.
- Referenz-Signaltabelle aller Dateien: `out_signals/baseline_all_signals.csv` (nur als Plausibilitätsreferenz; nicht Teil des Pakets).
- Das RHCharting-Paket ist vom allgemeinen Liefer-Zip (`turning_point_indicator_delivery.zip`) zu unterscheiden: dieses erfüllt den Vertrag noch nicht.

# Betroffene Dateien

- Neu: `rhcharting_package/turning_point_baseline_opt/` (bzw. vom PM festgelegter Ablageort) mit `model.json`, `runtime/adapter.py`, `runtime/requirements.txt`, `runtime/lib/` (Feature-/Modellcode), `artifacts/`, `reference/`, `README.md`.
- Neu: `tests/test_rhcharting_package.py` (oder projektüblicher Testort) für T43.01–T43.10.
- Evtl. neu: `build_rhcharting_package.py` als reproduzierbarer Paket-Builder (Manifest, Hashes, Smoke-Test erzeugen).
- Lesend: `runs/eval_3ways/baseline_opt/best/`, `production_models_new/baseline_opt/active/`, `predict_production.py`, `production_common.py`, `annotate_extremes.py`, `prepareTraining.py`, `train_turning_points.py`, `extremes_tool.py`, `fib_features.py`, `docs/rhcharting-model-package-v1.md`.

# Ergebnisse
