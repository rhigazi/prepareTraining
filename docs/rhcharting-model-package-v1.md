# RHCharting Model Package v1 — Schnittstellenvertrag

Dieser Vertrag beschreibt, wie ein trainiertes Modell (z. B. ein Turning-Point-Modell aus
`prepareTraining`) als **austauschbares Modellpaket** an RHCharting geliefert wird.

Ziel: RHCharting muss ein Modell **ohne Codeänderung** laden, in einer isolierten Umgebung
ausführen, im Chart darstellen, bewerten und wieder entfernen können. Der Modell-Erzeuger
liefert dafür ein selbstbeschreibendes Paket mit:

1. **Definition** (`model.json`),
2. **Modell-Artefakten** (Gewichte, Scaler, ggf. Konfiguration),
3. **fertigem Adapter-Code** (läuft ohne Anpassung in RHCharting),
4. **Abhängigkeitsliste** (welche Tools/Pakete RHCharting installieren muss),
5. **Referenz-Testvektoren** für einen automatischen Smoke-Test.

RHCharting kennt nur diesen Vertrag, nicht die Interna des Modells. Der Erzeuger braucht
keinen Code aus RHCharting zu importieren.

---

## 1. Paketstruktur

Ein Paket ist ein Ordner oder ZIP mit **genau einer** `model.json` an der Wurzel (oder in
genau einem Top-Level-Ordner). Alle Pfade in `model.json` sind relativ zur Paketwurzel.

Empfohlene Struktur (Pfade sind frei, solange sie im Manifest stehen):

```
<model-id>/
├── model.json                     # Pflicht: Definition
├── runtime/
│   ├── adapter.py                 # Pflicht (bei runtime.kind = "python")
│   └── requirements.txt           # Pflicht (bei runtime.kind = "python")
├── artifacts/
│   ├── turning_point_mlp.pt
│   ├── feature_scaler.joblib
│   └── model_config.json
├── reference/
│   ├── smoke_request.json         # Pflicht: Eingabe für Smoke-Test
│   └── smoke_expected.json        # Pflicht: erwartete Ausgabe
└── README.md                      # empfohlen: Training, Grenzen, Lizenz
```

Regeln:

- **Keine Installation durch Setup-Skripte.** RHCharting führt keine `setup.py`, `postinstall`
  oder Shell-Installer aus. Abhängigkeiten werden ausschließlich deklarativ über
  `runtime.requirements` (Python) und `runtime.system_packages` angegeben.
- **Keine Secrets** im Paket (API-Keys, Tokens, Zugangsdaten).
- **Keine Netzwerkzugriffe** des Adapters. Inferenz muss offline funktionieren.
- **Keine Schreibzugriffe** außer auf die vom Aufrufer vorgegebene Response-Datei und das
  System-Temp-Verzeichnis.
- Das Paket ist selbstständig: Der Adapter darf nur Dateien innerhalb der Paketwurzel lesen
  (außer der Request-Datei).
- ZIPs dürfen keine absoluten Pfade oder `..`-Pfade enthalten.

---

## 2. `model.json` — Definition

### 2.1 Pflichtfelder

| Feld | Typ | Beschreibung |
|---|---|---|
| `schema` | string | exakt `"rhcharting.model"` |
| `schema_version` | int | `1` |
| `id` | string | eindeutige Modell-ID, `^[a-z][a-z0-9_-]{2,63}$` |
| `name` | string | Anzeigename |
| `version` | string | SemVer, z. B. `"1.0.0"` |
| `task` | string | Aufgabentyp, z. B. `"turning_point"` |
| `runtime` | object | Laufzeit/Installation (siehe 2.2) |
| `inputs` | object | Erwartete Bar-Daten (siehe 2.3) |
| `outputs` | array | Ausgabereihen (siehe 2.4) |
| `artifacts` | array | Alle Modell-/Konfigurationsdateien mit Integritätsprüfung |
| `verification` | object | Referenzvektoren für den automatischen Smoke-Test |

### 2.2 `runtime` — Laufzeit und zu installierende Tools

RHCharting richtet pro Modell eine **isolierte Python-Umgebung** (`.venv` im Modellordner)
ein und installiert dort ausschließlich die deklarierten Python-Pakete. Es wird nichts in die
globale RHCharting-Umgebung installiert.

```json
"runtime": {
  "kind": "python",
  "python": "3.13",
  "requirements": "runtime/requirements.txt",
  "entrypoint": "runtime/adapter.py",
  "timeout_s": 180,
  "system_packages": [
    {
      "name": "libta-lib0",
      "reason": "TA-Lib-C-Bibliothek für das Python-Paket TA-Lib",
      "apt": "libta-lib0",
      "brew": "ta-lib"
    }
  ]
}
```

| Feld | Pflicht | Beschreibung |
|---|---|---|
| `kind` | ja | `"python"` (Standard, empfohlen) oder `"command"` |
| `python` | bei `python` | getestete Python-Minor-Version, z. B. `"3.13"` |
| `requirements` | bei `python` | relativer Pfad zur `requirements.txt` |
| `entrypoint` | bei `python` | relativer Pfad zum Adapter-Skript |
| `command` | bei `command` | Befehlsliste; Platzhalter `{request}`, `{response}`, `{package}` erlaubt |
| `timeout_s` | nein | Timeout pro Inferenzlauf, Default `180` |
| `system_packages` | nein | Liste nicht-Python-Abhängigkeiten; siehe unten |

Hinweise:

- `requirements.txt` muss **alle** Python-Abhängigkeiten enthalten und sollte auf getestete
  Versionen gepinnt sein (z. B. `torch==2.x.y`, `numpy==...`). Keine `-e`-Installationen,
  keine Git-URLs, keine lokalen Pfade außerhalb des Pakets.
- `system_packages` sind Pakete, die nicht per `pip` installiert werden können (z. B.
  Systembibliotheken). RHCharting kann sie nicht automatisch systemweit installieren; es
  prüft die Installation und meldet bei Fehlern die deklarierten Installationshinweise
  (`apt`/`brew`) sowie `name`/`reason`. **Möglichst vermeiden** – wenn eine reine
  `pip`-Lösung existiert (z. B. `ta` statt `TA-Lib`), diese bevorzugen.
- `kind: "command"` ist für selbstständig lauffähige Adapter gedacht (andere Sprache,
  vorkompiliertes Binary). Bei `command` installiert RHCharting keine Python-Pakete; der
  Befehl muss ohne weitere Installation funktionieren. Bevorzugt bleibt `kind: "python"`,
  weil dann das Paket vollständig und automatisch installierbar ist.
- Der Adapter wird mit **Arbeitsverzeichnis = Paketwurzel** gestartet.

### 2.3 `inputs` — Erwartete Eingabedaten

```json
"inputs": {
  "columns": ["t", "o", "h", "l", "c", "v"],
  "optional_columns": ["vw"],
  "warmup_bars": 80,
  "min_bars": 100,
  "timeframes": ["5m", "15m", "1h"],
  "notes": "VWAP fehlt -> Close verwenden; alle Features aus OHLCV selbst berechnen."
}
```

- RHCharting liefert **immer nur** die Spalten `t, o, h, l, c, v` (und `vw`, falls im
  Dataset vorhanden). Weitere Spalten aus Trainings-CSVs (z. B. `RSI(21)`, `SMA(38)`,
  `CrossSMA(38,80)`) sind **nicht garantiert**. Der Adapter muss alle Modell-Features selbst
  aus den gelieferten Bars berechnen.
- `t` ist ein Unix-Zeitstempel in **Millisekunden** (int, UTC).
- Bars sind aufsteigend nach `t` sortiert, Duplikate entfernt und abgeschlossen (keine
  laufende Kerze). Der Adapter darf die Reihenfolge nicht verändern und keine Bars
  hinzufügen/entfernen.
- `warmup_bars` gibt an, wie viele Bars am Anfang keine gültigen Features liefern;
  `min_bars` ist die minimale Eingabelänge, ab der der Adapter sinnvoll laufen kann.
- `timeframes` listet die trainierten Timeframes. Läufe außerhalb dieser Liste sind nicht
  Teil der Qualitätszusage (RHCharting darf sie zulassen, aber markieren).

### 2.4 `outputs` — Ausgabereihen

Jede Ausgabe wird im Manifest deklariert und im Response-JSON als gleich lange Liste
geliefert (siehe Abschnitt 4).

```json
"outputs": [
  {"key": "prob_high", "label": "P(Hoch)", "kind": "probability",
   "semantic": "high_probability", "range": [0, 1], "nullable": true},
  {"key": "prob_neutral", "label": "P(Neutral)", "kind": "probability",
   "semantic": "neutral_probability", "range": [0, 1], "nullable": true},
  {"key": "prob_low", "label": "P(Tief)", "kind": "probability",
   "semantic": "low_probability", "range": [0, 1], "nullable": true},
  {"key": "signal", "label": "Signal", "kind": "signal",
   "semantic": "signal", "values": [-1, 0, 1], "nullable": false},
  {"key": "raw_signal", "label": "Rohsignal", "kind": "signal",
   "semantic": "raw_signal", "values": [-1, 0, 1], "nullable": false},
  {"key": "confidence", "label": "Konfidenz", "kind": "value",
   "semantic": "confidence", "range": [0, 1], "nullable": true},
  {"key": "valid_features", "label": "Features gültig", "kind": "boolean",
   "semantic": "valid", "nullable": false}
]
```

| Feld | Pflicht | Beschreibung |
|---|---|---|
| `key` | ja | Bezeichner der Reihe; wird als Schlüssel in `outputs` verwendet |
| `label` | ja | Anzeigename für Chart/Report |
| `kind` | ja | `probability`, `signal`, `value`, `boolean` |
| `semantic` | nein | Standardbedeutung für RHCharting-Evaluator/Visualisierung |
| `range` | nein | `[min, max]` für `probability`/`value` |
| `values` | nein | erlaubte diskrete Werte für `signal` |
| `nullable` | nein | ob `null` vorkommen darf (Default `false`) |
| `pane` | nein | `"separate"` (Default) oder `"overlay"` für die Visualisierung |
| `color` | nein | Hex-Farbe oder Lumen-Token für die Visualisierung |
| `style` | nein | `line` (Default), `histogram`, `area` |

Kanonische Semantiken für `task: "turning_point"` (Pflicht):

- `high_probability` (`prob_high`), `neutral_probability` (`prob_neutral`),
  `low_probability` (`prob_low`): Zahlen in `[0, 1]`, auf gültigen Bars Summe ≈ 1
  (Toleranz 1e-4), auf ungültigen Bars `null`.
- `signal`: finales Signal `-1` (Hoch), `0` (neutral), `+1` (Tief); auf ungültigen Bars `0`.
- `raw_signal`: optional, Signal ohne Cooldown.
- `confidence`: optional, `max(prob_*)`.
- `valid`: optional/empfohlen (`valid_features`), boolesche Liste; Warmup/ungültige Bars `false`.

Weitere Modelltypen können beliebige `key`s verwenden; ohne bekannte Semantik laufen
Darstellung/Smoke-Test trotzdem, eine automatische fachliche Bewertung ist dann ggf. nicht
verfügbar.

### 2.5 `evaluation` — Bewertungsregeln

Für `task: "turning_point"` Pflicht, damit RHCharting die Modellgüte unabhängig und mit
identischen Labels nachrechnen kann:

```json
"evaluation": {
  "type": "turning_point",
  "label_rule": {
    "type": "swing_high_low",
    "window_left": 6,
    "window_right": 6,
    "min_move_atr": 1.5,
    "atr_period": 14,
    "future_horizon_bars": 6
  },
  "threshold": 0.5,
  "cooldown_bars": 5,
  "parameters": {
    "threshold": {"min": 0.4, "max": 0.7, "step": 0.05},
    "cooldown_bars": {"min": 1, "max": 20}
  }
}
```

Die Label-Regel muss exakt der Trainingsdefinition entsprechen (`swing_high_low`, siehe
Abschnitt 6). `threshold`/`cooldown_bars` sind Defaults; der Aufrufer kann sie über
`params` überschreiben.

### 2.6 `training` und `reference_metrics` — Herkunft und Vergleichswerte

Empfohlen (für `turning_point` stark empfohlen), damit RHCharting Overfitting/Leakage
erkennen und Ergebnisse einordnen kann:

```json
"training": {
  "symbols": ["AAPL", "MSFT", "NVDA"],
  "timeframes": ["5m", "15m", "1h"],
  "rows": 62353,
  "splits": {
    "train": {"start": "2025-11-21T15:00:00Z", "end": "2026-12-01T17:35:00Z"},
    "val":   {"start": "2026-12-01T17:40:00Z", "end": "2026-12-14T16:55:00Z"},
    "test":  {"start": "2026-12-14T17:00:00Z", "end": "2026-12-28T20:40:00Z"},
    "oot":   {"symbols": ["AAPL"], "start": "2026-01-20T18:00:00Z", "end": "2026-12-28T20:25:00Z"}
  }
},
"reference_metrics": {
  "val_f1": 0.419,
  "test_f1": 0.424,
  "oot_f1": 0.439,
  "event_f1": 0.143,
  "hit_avg": 0.837,
  "signals": 8673,
  "notes": "Referenzlauf auf den Trainingsdaten mit Threshold 0.50 / Cooldown 5."
}
```

RHCharting nutzt `training.splits`, um bei Bewertungen auf Überlappung mit Trainings-/
Testzeiträumen hinzuweisen. `reference_metrics` sind die vom Erzeuger gemessenen Werte; sie
ersetzen nicht die unabhängige RHCharting-Bewertung.

### 2.7 `artifacts` — Integrität

Jede Datei, die zum Modell gehört (Gewichte, Scaler, Konfiguration), muss hier mit
Prüfsumme stehen. Der Adapter selbst und `requirements.txt` stehen zusätzlich im Manifest,
können aber auch als Artefakt gelistet werden.

```json
"artifacts": [
  {"path": "artifacts/turning_point_mlp.pt", "role": "model",
   "sha256": "<64 hex>", "bytes": 52111},
  {"path": "artifacts/feature_scaler.joblib", "role": "scaler",
   "sha256": "<64 hex>", "bytes": 999},
  {"path": "artifacts/model_config.json", "role": "config",
   "sha256": "<64 hex>", "bytes": 6923}
]
```

RHCharting prüft vor der Installation/Ausführung, dass alle Pfade existieren, innerhalb der
Paketwurzel liegen und Größe + SHA-256 übereinstimmen.

### 2.8 `verification` — automatischer Smoke-Test

Pflicht. Damit ist „einladen und es funktioniert" überprüfbar, ohne das Modell auf echte
Datasets loszulassen.

```json
"verification": {
  "smoke_request": "reference/smoke_request.json",
  "smoke_expected": "reference/smoke_expected.json",
  "tolerance": {
    "probability_abs": 0.0001,
    "value_abs": 0.000001,
    "signal_exact": true
  }
}
```

- `smoke_request.json` ist ein gültiger `rhcharting.model-request` (Abschnitt 3) mit
  realistischen Bars (mindestens `warmup_bars + 50`, möglichst inkl. mindestens eines
  Nicht-Neutral-Signals).
- `smoke_expected.json` ist die vom Erzeuger mit genau dieser Eingabe und denselben
  gepinnten Abhängigkeiten erzeugte `rhcharting.model-output`-Datei.
- RHCharting führt den Adapter nach der Installation automatisch mit dem Smoke-Request aus
  und vergleicht:
  - `probability`-Ausgaben: maximale absolute Abweichung ≤ `probability_abs`,
  - `value`-Ausgaben: ≤ `value_abs`,
  - `signal`: exakte Gleichheit,
  - `boolean`: exakte Gleichheit,
  - Listenlänge und `null`-Muster müssen exakt passen.
- Abweichungen führen zu einer klaren Fehlermeldung („Smoke-Test fehlgeschlagen") und das
  Modell wird nicht als einsatzbereit registriert.

---

## 3. Adapter-Aufruf und Request-Format

### 3.1 Aufruf

Bei `runtime.kind = "python"` startet RHCharting:

```bash
<venv>/bin/python <entrypoint> --request <request.json> --response <response.json>
```

- Arbeitsverzeichnis: Paketwurzel.
- Der Adapter muss bei Erfolg Exit-Code `0` liefern und die Response-Datei schreiben.
- Bei Fehler: Exit-Code ≠ `0`, kurze verständliche Meldung auf `stderr`; keine halb
  geschriebene Response-Datei.
- Ausgabe auf `stdout` wird ignoriert (kann für Debug-Logs genutzt werden, aber klein halten).
- Kein interaktiver Input, kein Netzwerk.

Bei `runtime.kind = "command"` wird die deklarierte `command`-Liste mit eingesetzten
Platzhaltern `{request}`, `{response}`, `{package}` ausgeführt.

### 3.2 Request (`rhcharting.model-request` v1)

```json
{
  "schema": "rhcharting.model-request",
  "schema_version": 1,
  "model_id": "turning_point_baseline_opt",
  "model_version": "1.0.0",
  "symbol": "AAPL",
  "timeframe": "1h",
  "bars": [
    {"t": 1767638400000, "o": 100.0, "h": 101.2, "l": 99.4, "c": 100.8, "v": 45210, "vw": 100.5}
  ],
  "params": {
    "threshold": 0.5,
    "cooldown_bars": 5
  },
  "meta": {
    "request_id": "req-20261229-0001",
    "source": "rhcharting"
  }
}
```

Regeln:

- `bars` ist nichtleer, aufsteigend nach `t`, ohne Duplikate, nur abgeschlossene Bars.
- `t` ist Unix-Millisekunden (int). `o/h/l/c/v` sind endliche Zahlen; `v >= 0`;
  `h >= max(o,c)`, `l <= min(o,c)`.
- `vw` ist optional. Fehlt es, muss der Adapter den Dokumentationshinweis in `inputs.notes`
  beachten (bei der Baseline: `c` als VWAP verwenden).
- `params` enthält optionale Overrides (z. B. `threshold`, `cooldown_bars`). Fehlende
  Parameter werden mit den Defaults aus `model.json`/Artefakten belegt. Der Adapter darf
  unbekannte Parameter ignorieren oder mit Exit-Code ≠ 0 ablehnen; dokumentierte Parameter
  müssen funktionieren.
- `bars` kann bis zu 200 000 Einträge enthalten. Der Adapter soll auch kleine Läufe
  (≥ `min_bars`) zuverlässig verarbeiten.

---

## 4. Response (`rhcharting.model-output` v1)

```json
{
  "schema": "rhcharting.model-output",
  "schema_version": 1,
  "model_id": "turning_point_baseline_opt",
  "model_version": "1.0.0",
  "bars": 2000,
  "outputs": {
    "prob_high": [null, null, 0.08, 0.12],
    "prob_neutral": [null, null, 0.84, 0.80],
    "prob_low": [null, null, 0.08, 0.08],
    "signal": [0, 0, 0, -1],
    "raw_signal": [0, 0, 0, -1],
    "confidence": [null, null, 0.84, 0.80],
    "valid_features": [false, false, true, true]
  },
  "zones": [
    {"id": 1, "kind": "high", "start_bar": 3, "end_bar": 15}
  ],
  "warnings": [],
  "meta": {
    "runtime_ms": 420,
    "threshold": 0.5,
    "cooldown_bars": 5
  }
}
```

Regeln:

- `bars` muss exakt `len(request.bars)` entsprechen.
- Jede in `model.json` deklarierte Ausgabe muss in `outputs` vorkommen; keine zusätzlichen
  Ausgaben ohne Manifest-Deklaration.
- Jede Liste hat exakt die Länge `bars` und dieselbe Bar-Reihenfolge wie der Request.
  Der Adapter darf weder sortieren noch filtern noch Bars zusammenfassen.
- Werte müssen endlich sein oder `null` (kein `NaN`, kein `Infinity`). `null` ist nur erlaubt,
  wenn `nullable: true` deklariert ist.
- `signal`/`raw_signal`: Werte aus der deklarierten `values`-Liste; auf ungültigen Bars `0`.
- `probability`-Ausgaben auf gültigen Bars: Summe ≈ 1 (Toleranz 1e-4).
- `valid_features`: auf Warmup-/ungültigen Bars `false`, sonst `true`.
- `zones` ist optional. Wenn geliefert: `start_bar`/`end_bar` sind 0-basierte inklusive
  Indizes in `bars`, `kind` z. B. `"high"`/`"low"`; Zonen dürfen nicht außerhalb
  `[0, bars-1]` liegen. RHCharting kann Zonen auch selbst aus `signal` bilden.
- `warnings`: optionale Liste kurzer Strings (z. B. „vw fehlt, Close verwendet").
- `meta`: optionales Objekt mit Diagnosewerten; keine Secrets.

---

## 5. Fehler- und Randfallverhalten

- **Warmup/ungültige Features:** Der Adapter bricht nicht ab, sondern liefert für diese Bars
  `valid_features: false`, `prob_*: null`, `signal: 0`.
- **Zu wenige Bars (< `min_bars`):** Exit-Code ≠ `0` mit klarer Meldung.
- **Fehlende Spalte / kaputte OHLC-Daten:** Exit-Code ≠ `0` mit klarer Meldung.
- **Numerische Stabilität:** `NaN`/`Inf` vor der Ausgabe in `null` (bei nullable) bzw.
  `0` (bei Signalen) überführen; keine stillen falschen Zahlen.
- **Determinismus:** Gleiche Eingabe + gleiche Paketversion + gleiche Parameter müssen
  (innerhalb der deklarierten Toleranz) dieselbe Ausgabe liefern. Falls das Modell
  stochastisch ist: Seed fixieren und im Manifest dokumentieren.
- **Kausalität (kein Lookahead):** Modell-Features zur Bar `i` dürfen ausschließlich Bars
  `<= i` verwenden. Zukünftige Bars dürfen nur im **Evaluator** für Labels genutzt werden,
  niemals im Adapter.

---

## 6. Turning-Point-Labels (Evaluator, `swing_high_low`)

RHCharting berechnet die Ground Truth unabhängig vom Modell aus denselben Bars. Für
`evaluation.type = "turning_point"` mit `label_rule.type = "swing_high_low"` gilt exakt
die Trainingsdefinition:

- ATR: Wilder-ATR mit `atr_period` (Default 14) auf `h, l, c`.
- Für Bar `i` mit vollständigem Fenster `[i-wl, i+wr]` (`wl=window_left`, `wr=window_right`):
  - `roll_max_h` = Maximum von `h` über `[i-wl, i+wr]`,
  - `roll_min_l` = Minimum von `l` über `[i-wl, i+wr]`,
  - `fut_min_low` = Minimum von `l` über die nächsten `wr` Bars `[i+1, i+wr]`,
  - `fut_max_high` = Maximum von `h` über die nächsten `wr` Bars `[i+1, i+wr]`,
  - `drop = h[i] - fut_min_low`, `rise = fut_max_high - l[i]`.
- **Hoch-Kandidat (`-1`):** `h[i] == roll_max_h` und `drop >= min_move_atr * atr[i]`.
- **Tief-Kandidat (`+1`):** `l[i] == roll_min_l` und `rise >= min_move_atr * atr[i]`.
- **Konflikt (beide Kandidaten):** größere Gegenbewegung in ATR-Einheiten gewinnt:
  `drop/atr > rise/atr` → Hoch, `rise/atr > drop/atr` → Tief, Gleichstand → neutral.
- Sonst `0` (neutral). Bars mit unvollständigem Fenster, ungültigem ATR oder fehlenden
  Future-Werten werden nicht bewertet (ausgeschlossen, nicht als neutral gezählt).

`future_horizon_bars` entspricht `wr` und muss konsistent sein.

RHCharting wird mindestens berichten: Signalrate, Precision/Recall/F1 (Hoch/Tief, Macro),
Event-Precision/Recall/F1, Hit-Rate (Bull/Bear), Extra-Rate, mean ATR-Abstand,
ATR-Qualität, `valid_features`-Quote, Anzahl Signale sowie – falls `training.splits`
vorliegt – eine Warnung bei überlappenden Zeiträumen.

---

## 7. Vollständiges Minimalbeispiel (`model.json`)

```json
{
  "schema": "rhcharting.model",
  "schema_version": 1,
  "id": "turning_point_baseline_opt",
  "name": "Turning Point Baseline (MLP)",
  "version": "1.0.0",
  "provider": "prepareTraining",
  "created_at": "2026-12-29T09:00:00Z",
  "description": "MLP-Turning-Point-Indikator, 16 Features, Schwelle 0.50, Cooldown 5.",
  "task": "turning_point",
  "runtime": {
    "kind": "python",
    "python": "3.13",
    "requirements": "runtime/requirements.txt",
    "entrypoint": "runtime/adapter.py",
    "timeout_s": 180,
    "system_packages": [
      {
        "name": "libta-lib0",
        "reason": "TA-Lib-C-Bibliothek für das Python-Paket TA-Lib",
        "apt": "libta-lib0",
        "brew": "ta-lib"
      }
    ]
  },
  "inputs": {
    "columns": ["t", "o", "h", "l", "c", "v"],
    "optional_columns": ["vw"],
    "warmup_bars": 80,
    "min_bars": 100,
    "timeframes": ["5m", "15m", "1h"],
    "notes": "Fehlt vw, Close als VWAP verwenden. Alle Features aus OHLCV berechnen."
  },
  "outputs": [
    {"key": "prob_high", "label": "P(Hoch)", "kind": "probability",
     "semantic": "high_probability", "range": [0, 1], "nullable": true},
    {"key": "prob_neutral", "label": "P(Neutral)", "kind": "probability",
     "semantic": "neutral_probability", "range": [0, 1], "nullable": true},
    {"key": "prob_low", "label": "P(Tief)", "kind": "probability",
     "semantic": "low_probability", "range": [0, 1], "nullable": true},
    {"key": "signal", "label": "Signal", "kind": "signal",
     "semantic": "signal", "values": [-1, 0, 1], "nullable": false},
    {"key": "raw_signal", "label": "Rohsignal", "kind": "signal",
     "semantic": "raw_signal", "values": [-1, 0, 1], "nullable": false},
    {"key": "confidence", "label": "Konfidenz", "kind": "value",
     "semantic": "confidence", "range": [0, 1], "nullable": true},
    {"key": "valid_features", "label": "Features gültig", "kind": "boolean",
     "semantic": "valid", "nullable": false}
  ],
  "evaluation": {
    "type": "turning_point",
    "label_rule": {
      "type": "swing_high_low",
      "window_left": 6,
      "window_right": 6,
      "min_move_atr": 1.5,
      "atr_period": 14,
      "future_horizon_bars": 6
    },
    "threshold": 0.5,
    "cooldown_bars": 5,
    "parameters": {
      "threshold": {"min": 0.4, "max": 0.7, "step": 0.05},
      "cooldown_bars": {"min": 1, "max": 20}
    }
  },
  "training": {
    "symbols": ["AAPL", "MSFT"],
    "timeframes": ["5m", "15m", "1h"],
    "rows": 62353,
    "splits": {
      "train": {"start": "2025-11-21T15:00:00Z", "end": "2026-12-01T17:35:00Z"},
      "val": {"start": "2026-12-01T17:40:00Z", "end": "2026-12-14T16:55:00Z"},
      "test": {"start": "2026-12-14T17:00:00Z", "end": "2026-12-28T20:40:00Z"},
      "oot": {"symbols": ["AAPL"], "start": "2026-01-20T18:00:00Z",
              "end": "2026-12-28T20:25:00Z"}
    }
  },
  "reference_metrics": {
    "val_f1": 0.419,
    "test_f1": 0.424,
    "oot_f1": 0.439
  },
  "verification": {
    "smoke_request": "reference/smoke_request.json",
    "smoke_expected": "reference/smoke_expected.json",
    "tolerance": {
      "probability_abs": 0.0001,
      "value_abs": 0.000001,
      "signal_exact": true
    }
  },
  "artifacts": [
    {"path": "artifacts/turning_point_mlp.pt", "role": "model",
     "sha256": "<64 hex>", "bytes": 52111},
    {"path": "artifacts/feature_scaler.joblib", "role": "scaler",
     "sha256": "<64 hex>", "bytes": 999},
    {"path": "artifacts/model_config.json", "role": "config",
     "sha256": "<64 hex>", "bytes": 6923}
  ]
}
```

---

## 8. Adapter-Skeleton (Python)

Der Erzeuger liefert einen fertigen Adapter in dieser Form (Beispiel, nur Gerüst):

```python
#!/usr/bin/env python3
"""RHCharting Model Package v1 adapter skeleton."""
import argparse, json, math
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent.parent


def load_bars(request):
    bars = request["bars"]
    if len(bars) < 100:  # min_bars aus model.json
        raise ValueError("Zu wenige Bars")
    return bars


def run_model(bars, params, manifest):
    # Hier das Modell aus PACKAGE_ROOT / "artifacts" laden und vorhersagen.
    # Alle Features ausschliesslich aus bars berechnen (kein Lookahead).
    # Warmup/ungueltige Bars: prob_* = None, signal = 0, valid_features = False.
    raise NotImplementedError


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--request", required=True)
    ap.add_argument("--response", required=True)
    args = ap.parse_args()

    manifest = json.loads((PACKAGE_ROOT / "model.json").read_text(encoding="utf-8"))
    request = json.loads(Path(args.request).read_text(encoding="utf-8"))
    bars = load_bars(request)
    outputs = run_model(bars, request.get("params", {}), manifest)

    n = len(bars)
    for out in manifest["outputs"]:
        vals = outputs[out["key"]]
        if len(vals) != n:
            raise ValueError(f"Laenge von {out['key']} passt nicht zu bars")
        for v in vals:
            if isinstance(v, float) and not math.isfinite(v):
                raise ValueError(f"Nicht-endlicher Wert in {out['key']}")

    response = {
        "schema": "rhcharting.model-output",
        "schema_version": 1,
        "model_id": manifest["id"],
        "model_version": manifest["version"],
        "bars": n,
        "outputs": outputs,
        "warnings": [],
        "meta": {"threshold": request.get("params", {}).get(
            "threshold", manifest["evaluation"]["threshold"])},
    }
    Path(args.response).write_text(
        json.dumps(response, allow_nan=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
```

---

## 9. Abnahme-Checkliste für den Modell-Erzeuger

Vor der Übergabe muss das Paket in einer frischen Umgebung funktionieren:

- [ ] `model.json` entspricht `schema: "rhcharting.model"`, `schema_version: 1`.
- [ ] IDs/Versionen eindeutig; `id` entspricht dem Muster; `version` ist SemVer.
- [ ] Alle Pfade sind relativ, existieren und liegen innerhalb der Paketwurzel.
- [ ] `artifacts` enthalten korrekte `sha256` und `bytes`.
- [ ] `runtime.requirements` ist vollständig gepinnt und installiert in einem frischen
      `venv` fehlerfrei.
- [ ] System-Abhängigkeiten sind in `runtime.system_packages` deklariert (mit `apt`/`brew`-
      Hinweis) oder – besser – durch reine `pip`-Pakete ersetzt.
- [ ] Adapter läuft mit `--request`/`--response`, Exit-Code 0, kein Netzwerk, keine
      Schreibzugriffe außer Response/Temp.
- [ ] `reference/smoke_request.json` ist ein gültiger `rhcharting.model-request`;
      `reference/smoke_expected.json` ist die exakt dazu erzeugte Response.
- [ ] Der Adapter reproduziert `smoke_expected.json` innerhalb der deklarierten Toleranz.
- [ ] `outputs` enthält exakt alle deklarierten Keys, Listenlänge = `len(bars)`,
      `null`-Muster und Wertebereiche eingehalten; `signal` auf ungültigen Bars `0`.
- [ ] Warmup-Verhalten (`valid_features: false`, `prob_*: null`, `signal: 0`) ist getestet.
- [ ] `evaluation.label_rule` entspricht der Trainingsdefinition; `threshold`/`cooldown_bars`
      sind Defaults und über `params` überschreibbar.
- [ ] `training.splits` und `reference_metrics` sind aktuell und konsistent zu den Artefakten.
- [ ] `README.md` nennt Training, Daten, Timeframes, bekannte Grenzen und Lizenz.
- [ ] Keine Secrets, keine absoluten Pfade, kein `__pycache__`/`.venv` im ZIP.

RHCharting akzeptiert ein Modell erst nach erfolgreicher Validierung, Installation und
Smoke-Test. Die Modell-ID bleibt über Versionen stabil; Änderungen an Artefakten oder
Adapter erfordern eine neue `version` (SemVer).

---

## 10. Versionierung

- `schema_version` des Pakets ist `1`. Breaking Changes erfordern `schema_version: 2`.
- Neue optionale Felder innerhalb von v1 sind erlaubt; RHCharting ignoriert unbekannte
  Felder, solange die Pflichtfelder gültig sind.
- Modell-Updates: gleiche `id`, neue `version`, neue Artefakt-Hashes, neuer Smoke-Test.
- Entfernen eines Modells erfolgt ausschließlich über RHCharting (Paket + `.venv` +
  abhängige Caches/Ergebnisse); der Erzeuger muss dafür nichts bereitstellen.

---

## 11. Integration in RHCharting (Upload, Dialog, Ablauf)

Dieser Abschnitt beschreibt die RHCharting-seitige Aufnahme des Pakets. Der Modell-Erzeuger
muss nichts davon implementieren, aber das Paket muss zu diesem Ablauf passen.

### 11.1 Upload

- Header-Button **„Modelle"** öffnet einen Dialog im bestehenden `data-dialog`-Stil.
- Upload per Datei-Auswahl (`accept=".zip"`) und Drag-&-Drop-Zone; beide nutzen denselben
  Endpunkt.
- Transport: **rohes ZIP** als Request-Body (`Content-Type: application/zip`), kein
  Base64-Wrapping in JSON.
- Serverseitig: Größenlimit (Default 256 MB), Magic-Bytes-Prüfung, Entpacken in ein
  Temp-Verzeichnis, Schutz vor absoluten Pfaden/`..`-Pfaden/ZIP-Bomben, dann Manifest- und
  Hash-Validierung. Eine ungültige ZIP wird mit klarer Meldung abgelehnt.
- Der Upload installiert noch nichts. Er liefert eine **Prüfansicht** (Staging) mit
  Modell-Metadaten, Abhängigkeiten, Systempaketen, Warnungen (z. B. bereits installierte
  ID/Version) und der Aktion **„Installieren & testen"** bzw. **„Abbrechen"**.

### 11.2 Installation und Smoke-Test

- Erst auf ausdrücklichen Klick wird das Paket nach `.rhcharting/models/<id>/` übernommen.
- RHCharting erstellt eine isolierte `.venv`, installiert `runtime.requirements` und führt
  den Smoke-Test (`verification.smoke_request` vs. `smoke_expected`) aus.
- Installation und Smoke-Test laufen asynchron (Job/Statusabfrage bzw. SSE); der Dialog
  zeigt Fortschritt und bei Fehlern das Log.
- Status eines Modells: `bereit`, `fehler` (mit Grund/Log), `deinstalliert`. Nur `bereit`
  kann im Chart angewendet oder bewertet werden.
- Nach Erfolg: Aktionen **„Im Chart anwenden"**, **„Bewerten"**, **„Details"**,
  **„Entfernen"**.

### 11.3 Anwendung im Chart

- Die Modellwahl erfolgt pro Dataset/Chart-Zustand, nicht global fest verdrahtet.
- „Im Chart anwenden" fragt Parameter ab (z. B. `threshold`, `cooldown_bars`) und ruft den
  Adapter für die Bars des aktiven Datasets auf.
- Die Ausgaben werden gemäß `outputs`/`pane`/`style` als Chart-Indikatoren dargestellt
  (z. B. Wahrscheinlichkeiten als separates Pane, Signal als Histogramm, optional
  Overlay/Marker). Zusätzlich werden Kennzahlen-Karten aus der Bewertung angezeigt.
- Mehrere Modelle können parallel installiert und auf demselben Dataset verglichen werden.

### 11.4 Entfernen

- „Entfernen" erfordert Bestätigung und löscht Paketordner, `.venv`, zugehörige Caches und
  optional die erzeugten Ergebnis-/Dataset-Dateien. Der Vorgang ist im Dialog sichtbar.

### 11.5 CLI-/API-Pendant

Dieselben Schritte sind über CLI und HTTP verfügbar (für Tests/Automatisierung):

- `python3 tools/modelctl.py add <zip>` / `list` / `validate <zip>` / `install <id>` /
  `remove <id>` / `run <id> --dataset <dataset>` / `evaluate <id> --dataset <dataset>`
- HTTP: `GET /api/models`, `POST /api/models/import` (rohes ZIP, Staging),
  `POST /api/models/install/<stagedId>`, `GET /api/models/jobs/<jobId>`,
  `POST /api/models/<id>/run`, `POST /api/models/<id>/evaluate`,
  `DELETE /api/models/<id>` (mit Bestätigung).
