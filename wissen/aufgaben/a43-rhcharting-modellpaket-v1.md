---
type: Task
title: 'A43: RHCharting-Modellpaket v1 für den Turning-Point-Indikator (Adapter, Manifest, Smoke-Test)'
description: 'Turning-Point-Bundle baseline_opt als selbstbeschreibendes RHCharting-Modellpaket nach dem Schnittstellenvertrag v1 verpacken: model.json, JSON-Adapter (--request/--response), gepinnte Runtime, Referenz-Smoke-Test und Abnahme der Checkliste.'
task_status: abgeschlossen
phase: 7
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: RHCharting-Paket v1 umgesetzt, Tests grün, zur Abnahme"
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

- **2026-12-29 — Umsetzung und Verifikation (Session `ses_d3f001f98ffd9NxOwqoKxLl1Yv`):** Freigabe per Chat („starte A43“) und `freigabe: true`; Umsetzung gemeinsam mit dem A44-Nachtrag (Abschnitt 11).
- **Paket `rhcharting_package/turning_point_baseline_opt/`:** `model.json` (`schema: rhcharting.model`, `schema_version: 1`, id `turning_point_baseline_opt`, Version `1.0.1`, task `turning_point`), `runtime/adapter.py` (`--request`/`--response`, Offline, deterministisch, kein `__pycache__`/Fremdschreibzugriff), `runtime/lib/` (eigenständige Feature-Pipeline `features.py`, NumPy-`TurningPointMLP` `model.py`, Postprocessing `postproc.py`), `runtime/requirements.txt` (vollständig gepinnt: numpy 2.4.6, pandas 2.2.3, python-dateutil 2.9.0.post0, pytz 2025.2, tzdata 2026.6, six 1.17.0, scikit-learn 1.6.1, scipy 1.16.3, joblib 1.6.0, threadpoolctl 3.8.0, TA-Lib 0.8.4), `artifacts/` (Checkpoint, Scaler, `model_config.json`, `model_weights.npz`), `reference/smoke_request.json` (200 echte AAPL-1h-Bars, 79 Warmup, 121 gültige Bars, 16 Nicht-Neutral-Signale) + `smoke_expected.json`, `README.md` (Training, Daten, Timeframes, Grenzen, Lizenz).
- **Inferenz ohne PyTorch zur Laufzeit:** Die MLP-Gewichte werden vom Builder verlustfrei aus `turning_point_mlp.pt` nach `model_weights.npz` extrahiert und in `runtime/lib/model.py` in reinem NumPy ausgeführt (Abweichung zur PyTorch-Referenz < 1e-6). Dadurch keine CUDA-/PyTorch-Riesenabhängigkeit in RHChartings isolierter `.venv`; TA-Lib kommt als pip-Wheel mit statisch gebundener C-Bibliothek, `runtime.system_packages` ist leer/weggelassen.
- **Builder/Validator/E2E:** `build_rhcharting_package.py` erzeugt Gewichte/Config/Manifest/Hashes/Smoke-Dateien und ZIP deterministisch (feste ZIP-/NPZ-Zeitstempel); `validate_rhcharting_package.py` prüft Manifest, Pfade, Hashes/Größen, Output-Rendering-Metadaten, ZIP-Upload-Sicherheit (256 MiB/256 MiB/2000 Einträge/100:1, keine absoluten/`..`-Pfade, keine Symlinks, kein `__pycache__`/`.pyc`/`.venv`/Secrets) und Response-Schema; `verify_rhcharting_e2e.py` bildet den Abschnitt-11-Fluss lokal nach.
- **Tests:** `python3 -m pytest tests/test_rhcharting_package.py -q` → **22 passed** (T43.01–T43.10 und T44.01–T44.12, 165 s); `python3 validate_rhcharting_package.py rhcharting_package/turning_point_baseline_opt.zip` → OK (14 Dateien, ZIP 115 941 B, entpackt 186 811 B, Ratio 1,647:1); `python3 verify_rhcharting_e2e.py` → E2E OK (ZIP-Validierung, frisches venv mit `--without-pip` + `pip --python` wegen fehlendem `ensurepip` im Image, Imports Python 3.13.18 / numpy 2.4.6 / pandas 2.2.3 / sklearn 1.6.1 / joblib 1.6.0 / TA-Lib 0.8.4, Smoke reproduziert, Determinismus, zweiter Dataset MSFT 15m mit Override threshold 0.6/cooldown 10: 29→17 Signale, Paketbaum unverändert). `app/tests` grün; `tools/tests` 564 passed, 2 vorbestehende unabhängige Fehler (`test_postfach` gitignore-archiv, `test_tagesplan_bestand` Tag 2026-12-14) unverändert, daher `verify.sh` im Altstand rot.
- **Abnahme-Checkliste Abschnitt 9:** [x] `model.json` Schema/Version; [x] id/version eindeutig/SemVer; [x] alle Pfade relativ/existent/innerhalb Wurzel; [x] `artifacts` sha256/bytes korrekt; [x] `requirements.txt` vollständig gepinnt, in frischem venv installiert (nachgewiesen); [x] keine `system_packages` nötig (TA-Lib-Wheel im frischen venv importiert); [x] Adapter `--request`/`--response`, Exit 0, offline, nur Response-Datei; [x] Smoke-Request gültig, Smoke-Expected exakt erzeugt; [x] Reproduktion innerhalb Toleranz; [x] Outputs vollständig/Listenlänge/Null-Muster/Wertebereiche/ungültige Bars `signal: 0`; [x] Warmup getestet; [x] `label_rule` = `swing_high_low` 6/6/1.5/ATR14/Horizont 6 mit Konfliktregel, Defaults 0.5/5 überschreibbar; [x] `training.splits` + `reference_metrics` (Val 0.411/Test 0.412/OOT 0.441) konsistent; [x] README nennt Training/Daten/Timeframes/Grenzen/Lizenz; [x] keine Secrets/absoluten Pfade/`__pycache__`/`.venv` im ZIP.
- **Hinweise:** ZIP-Datei `rhcharting_package/turning_point_baseline_opt.zip` ist lokal gebaut und per `.gitignore` (`*.zip`) nicht versioniert; der Paketordner ist die Quelle und Builder reproduziert das ZIP. Vorbestehende uncommittete Änderungen (`production_common.py`, `production_models/registry.json`, `production_models_new/` u. a.) wurden nicht verändert und sind nicht Teil des Abschluss-Commitstands. Keine RHCharting-Interna geändert, keine Profitabilitätsbehauptung.
- **Übergabe-/Testpaket (2026-12-29):** `build_rhcharting_handover.py` erzeugt `rhcharting_turning_point_baseline_opt_v1.0.1_handover.zip` (lokal, per `.gitignore` nicht versioniert) mit Modell-Upload-ZIP `turning_point_baseline_opt.zip`, `README_UEBERGABE.md` (Testleitfaden, `docs/rhcharting-uebergabe-testpaket.md`), `validate_rhcharting_package.py`, Testvektoren `testdata/msft_15m_300bars_*` (Default 29 Signale / Override 0.6/10 17 Signale) und `CHECKSUMS.sha256`; extrahiert geprüft: Checksummen OK, Modell-ZIP-Validator OK, Adapter-Testvektor reproduziert erwartete Override-Response exakt.
- **RHCharting-Prüfung (2026-12-29):** Format/Manifest/Hashes, ZIP-Erkennung, frische `.venv`-Installation, Smoke-Test (`bereit`) und Ausführung auf RHCharting-Datasets (AAPL 1h: 1874 Bars, 95,8 % valide, 277 Signale, Turn-F1 0,5147; MSFT 15m: Turn-F1 0,4200) wurden bestätigt; einzige Auflage war die Versionskollision mit dem bestehenden Beispielpaket `1.0.0` derselben ID. Daraufhin Version auf **`1.0.1`** erhöht (gleiche ID, `model_version` in `smoke_request.json`/`smoke_expected.json` = 1.0.1, `model_config.package_version` = 1.0.1, alle Hashes neu; Smoke unverändert 200 Bars / 121 valide / 16 Signale), Handover-/Testpaket `v1.0.1` neu gebaut (SHA-256 `00f2219a3b3a8d55cfe9a0db3af65172dc7341d845cbdfb8942f9a1d4880e059`), Modell-ZIP 116 110 B / entpackt 187 255 B / SHA-256 `b9d8f4a97e9e9c9b44702c092d43f662744d1b4b17d197c934291457359ebc5e`.
