# RHCharting Model Package v1 — `turning_point_baseline_opt`

Selbstbeschreibendes Modellpaket nach dem RHCharting-Schnittstellenvertrag v1
(`docs/rhcharting-model-package-v1.md`). Es liefert den Gewinner des
Eval_3ways-Laufs (`baseline_opt` / Trial `base_07`) als Turning-Point-Indikator
für Timeframes 5m, 15m und 1h.

## Inhalt

```
turning_point_baseline_opt/
├── model.json                      # Manifest (RHCharting Model Package v1)
├── runtime/
│   ├── adapter.py                  # CLI: --request req.json --response resp.json
│   ├── requirements.txt            # vollständig gepinnte Python-Abhängigkeiten
│   └── lib/                        # Feature-Pipeline, MLP-Klasse, Postprocessing
├── artifacts/
│   ├── turning_point_mlp.pt        # Original-Checkpoint aus dem Training
│   ├── feature_scaler.joblib       # StandardScaler (16 Features)
│   ├── model_config.json           # Architektur-, Daten- und Trainingskonfiguration
│   └── model_weights.npz           # aus dem Checkpoint extrahierte NumPy-Gewichte
├── reference/
│   ├── smoke_request.json          # gültiger rhcharting.model-request (200 AAPL-1h-Bars)
│   └── smoke_expected.json         # exakt dazu erzeugte rhcharting.model-output
└── README.md
```

## Training und Daten

- **Modell:** `TurningPointMLP` (16 Eingaben → 128 → 64 → 3 Klassen, SiLU,
  BatchNorm1d, Dropout 0.35; Klasse 0 = Extrem-Hoch `-1`, 1 = Neutral `0`,
  2 = Extrem-Tief `+1`).
- **Modell-ID / Version:** `turning_point_baseline_opt` / `1.0.1` (SemVer).
- **Training:** Trial `base_07` aus `run_eval_3ways.py`, 18 Epochen,
  Batch-Size 64, Learning Rate 5e-4, Weight Decay 5e-4,
  Class-Weight-Power 0.70, Label-Smoothing 0.05, Seed 42,
  Threshold 0.50, Cooldown 5 Bars (Quelle: `runs/eval_3ways/baseline_opt/best/`).
- **Daten:** 33 Roh-CSV-Dateien (11 Ticker: AAPL, AMZN, DIA, GOOG, JNJ, JPM,
  MSFT, NVDA, SPCX, V, WMT × Timeframes 5m, 15m, 1h), 62 353 vorbereitete
  Zeilen; chronologische Splits Train/Val/Test (70/15/15) und Out-of-Ticker
  AAPL (Details in `model.json` → `training.splits`).
- **Features:** 16 ATR-normalisierte Features (`feat_*`, siehe
  `artifacts/model_config.json`), ausschließlich kausal aus OHLCV (+ optionalem
  `vw`, sonst Close) selbst berechnet. Warmup: 79 Bars; `min_bars`: 100.
- **Label-Regel:** `swing_high_low` mit Fenster links/rechts 6, `min_move_atr`
  1.5, Wilder-ATR 14, `future_horizon_bars` 6; bei Konflikt gewinnt die größere
  Gegenbewegung in ATR-Einheiten, Gleichstand → neutral.
- **Referenzmetriken (Trainingslauf, Threshold 0.50 / Cooldown 5):**
  Val-F1 0.411, Test-F1 0.412, OOT-F1 (AAPL) 0.441; Hit-Rate avg 0.847,
  Extra-Rate 91.0 %, 9 335 Signale (alle 27 Dateien ohne OOT).

## Adapter

```bash
# Arbeitsverzeichnis = Paketwurzel
python runtime/adapter.py --request reference/smoke_request.json \
                          --response smoke_result.json
```

- Eingaben: `bars` mit `t` (Unix-Millisekunden, int), `o`, `h`, `l`, `c`, `v`
  und optional `vw`; alle 16 Features werden im Paket aus OHLCV berechnet.
- Parameter: `params.threshold` und `params.cooldown_bars` überschreiben die
  Defaults 0.50 / 5; unbekannte Parameter werden ignoriert (Warnung).
- Ausgaben: `prob_high`, `prob_neutral`, `prob_low` (auf Warmup-Bars `null`),
  `signal`, `raw_signal`, `confidence`, `valid_features`.
- Fehler (zu wenige Bars < 100, fehlende/inkonsistente OHLC-Felder, kaputtes
  JSON) → Exit-Code ≠ 0 mit Meldung auf `stderr`, keine Response-Datei.
- Der Adapter ist rein offline, deterministisch, schreibt ausschließlich die
  Response-Datei (kein `__pycache__`, kein Temp außer System-Temp) und liest
  nur innerhalb der Paketwurzel (plus der Request-Datei).

## Runtime

- **Python:** 3.13 (getestet mit 3.13.18).
- **Requirements:** `runtime/requirements.txt`, vollständig gepinnt
  (`numpy`, `pandas`, `scikit-learn`, `scipy`, `joblib`, `TA-Lib` u. a.).
  `TA-Lib==0.8.4` kommt als pip-Wheel mit statisch gebundener C-Bibliothek;
  ein `runtime.system_packages`-Eintrag ist daher nicht nötig.
- **Kein PyTorch zur Laufzeit:** Die MLP-Inferenz ist als reine
  NumPy-Implementierung im Paket (`runtime/lib/model.py`) enthalten; die
  Gewichte werden aus `artifacts/turning_point_mlp.pt` nach
  `artifacts/model_weights.npz` extrahiert (Abweichung zur PyTorch-Referenz
  < 1e-6). Der Original-Checkpoint bleibt als Provenienz im Paket.

## Smoke-Test

`reference/smoke_request.json` enthält 200 echte AAPL-1h-Bars (inkl. `vw`).
`reference/smoke_expected.json` wurde mit genau diesem Paket und denselben
gepinnten Abhängigkeiten erzeugt. Toleranzen laut `model.json`:
Wahrscheinlichkeiten 1e-4, Werte 1e-6, Signale/Booleans exakt.

## Upload und Installation (Vertrag Abschnitt 11)

- **Einreichung:** rohes ZIP (`Content-Type: application/zip`), kein
  Base64/JSON-Wrapping; genau ein Top-Level-Ordner `turning_point_baseline_opt/`
  mit genau einer `model.json` an dessen Wurzel.
- **Größen (Richtwerte, exakte Werte druckt `validate_rhcharting_package.py`):**
  ZIP ca. 116 KB, entpackt ca. 187 KB (14 Dateien), Kompressionsrate ca. 1,6:1.
  Validator-Limits: ZIP ≤ 256 MiB, entpackt ≤ 256 MiB, ≤ 2000 Einträge,
  Kompressionsrate ≤ 100:1 (Schutz vor ZIP-Bomben; dokumentiert in
  `validate_rhcharting_package.py`).
- **Sicherheit:** keine absoluten/`..`-Pfade, keine Symlinks, keine
  `__pycache__`/`.pyc`/`.venv`-Einträge, keine Secrets, keine Umgebungs-Pfade.
- **Installation:** RHCharting entpackt das ZIP in ein Staging, prüft Manifest
  und Hashes, übernimmt das Paket nach `.rhcharting/models/<id>/`, legt dort
  eine isolierte `.venv` an und installiert `runtime/requirements.txt`
  (Python-Minor 3.13); `runtime.system_packages` ist nicht nötig, weil
  `TA-Lib==0.8.4` als Wheel mit statisch gebundener C-Bibliothek geliefert wird.
- **Lokale Verifikation (Erzeuger-Seite):**
  `python3 build_rhcharting_package.py --zip rhcharting_package/turning_point_baseline_opt.zip`,
  `python3 validate_rhcharting_package.py rhcharting_package/turning_point_baseline_opt.zip`,
  `python3 verify_rhcharting_e2e.py` (bildet ZIP-Upload →
  Validierung → frisches venv → Smoke-Test → zweiten Dataset-Lauf mit
  Parameter-Overrides nach).
- **Chart-Darstellung:** `outputs` deklarieren `pane`/`style`
  (`prob_*` separates Pane/Linie, `signal`/`raw_signal` separates
  Pane/Histogramm, `confidence` separat/Linie, `valid_features` separat/Linie).

## Bekannte Grenzen

- Trainiert ausschließlich auf 5m/15m/1h und den 11 oben genannten Tickern;
  andere Timeframes oder Märkte sind nicht Teil der Qualitätszusage.
- OOT-Test nur auf AAPL; kleine Stichproben, keine Profitabilitäts- oder
  Live-Trading-Zusage. Die Precision ist gering (viele Extra-Signale).
- Warmup: die ersten 79 Bars liefern `valid_features: false` und `null`-
  Wahrscheinlichkeiten; mindestens 100 Bars pro Request.
- Kein Lookahead: Features zur Bar `i` nutzen nur Bars `<= i`; die
  Label-Regel (`evaluation`) wird nur vom RHCharting-Evaluator verwendet.
- Das Paket ist für den Turning-Point-Task (`task: "turning_point"`)
  spezialisiert; `zones` werden nicht geliefert (RHCharting kann sie aus
  `signal` bilden).
- Keine Secrets, keine absoluten Pfade; das Paket ist zur Laufzeit
  selbstständig (kein Import aus dem Trainings-Repo).

## Reproduzierbarkeit

`build_rhcharting_package.py` erzeugt `artifacts/model_weights.npz`,
`artifacts/model_config.json`, `model.json` (Hashes/Größen) sowie
`reference/smoke_request.json` und `reference/smoke_expected.json`
reproduzierbar aus den Trainingsartefakten unter
`runs/eval_3ways/baseline_opt/best/` und `raw_data/AAPL_1Hour_tool.csv`.
Die Runtime-Quellen (`runtime/`), diese README und die Tests
(`tests/test_rhcharting_package.py`) werden im Repo gepflegt.

## Versionshistorie

- **1.0.1 (2026-12-29):** Versionssprung nach RHCharting-Prüfung, damit das geänderte
  Paket (NumPy-Inferenz mit `model_weights.npz`, Abschnitt-11-Metadaten) nicht mit einem
  bereits vorhandenen `1.0.0`-Paket derselben ID kollidiert; `model_version` in
  `reference/smoke_request.json` und `reference/smoke_expected.json` sowie alle Hashes
  neu erzeugt. Modellgewichte und Referenzmetriken unverändert zu `base_07`.

## Lizenz

Keine separate Open-Source-Lizenzdatei im Projekt `prepareTraining` vorhanden;
Nutzung projektintern (prepareTraining/RHCharting), keine Gewährleistung,
keine Anlageberatung.
