# Integrationskonzept: Turning-Point-Modell als Indikator/Filter

**Stand:** 2026-12-29
**Quelle:** Trainingsprojekt Turning Points (A2/F2), Repo `prepareTraining`
**Zweck:** Dieses Dokument beschreibt vollständig, was geliefert wird, wie es verarbeitet werden muss und welche Ein-/Ausgaben das Ziel-Tool (Charting-Tool) erwarten kann. Es ist so geschrieben, dass es ohne Rückfragen an eine KI des Ziel-Tools übergeben werden kann.

---

## 1. Zielbild

Ein trainiertes MLP (Multilayer Perceptron) wird im Charting-Tool als **Indikator bzw. Filter** eingesetzt. Es erkennt wahrscheinliche Wendepunkte (Extrem-Hoch / Extrem-Tief) in OHLCV-Kerzendaten und liefert pro Bar:

- eine Wahrscheinlichkeit je Klasse,
- ein diskretes Signal (`-1` Hoch, `0` neutral, `+1` Tief),
- Metadaten für Anzeige und Weiterverarbeitung.

Das Modell erzeugt **keine Handelsentscheidung**. Es liefert eine Einschätzung, die das Ziel-Tool als Freigabe, Veto, Regime-Gate oder Positionsgrößen-Faktor nutzen kann.

**Wichtigster Grundsatz: Das Modell ist kein Orakel.** Die gemessene Güte liegt bei Val-F1 ≈ 0,41 und OOT-F1 ≈ 0,44 (baseline). Es markiert Bereiche mit erhöhter Wendewahrscheinlichkeit, nicht sichere Umkehrpunkte.

---

## 2. Was zur Verfügung gestellt wird

### 2.1 Modell-Bundle (das Herzstück)

Verzeichnis: `production_models_new/<strang>/active/`

| Datei | Inhalt | Pflicht |
|---|---|---|
| `turning_point_mlp.pt` | PyTorch-Checkpoint: Gewichte, `feature_cols`, `hidden_dims`, `dropout`, `best_threshold`, `cooldown_bars` | ja |
| `feature_scaler.joblib` | `StandardScaler`, auf Trainingsdaten gefittet (sklearn/joblib) | ja |
| `model_config.json` | Profil, Run-ID, Feature-Pipeline, Feature-Liste, Architektur, Post-Processing (Threshold/Cooldown/NMS) | ja |

Die drei verfügbaren Stränge:

| Strang | Features | Threshold | Cooldown | Val-F1 | Eignung |
|---|---|---|---|---|---|
| `baseline_opt` | 16 | 0.50 | 5 | **0.411** | **Empfohlen** (beste Güte) |
| `sma_auto_opt` | 11 | 0.45 | 5 | 0.120 | nur Vergleich |
| `ml4t_opt` | 18 | 0.50 | 8 | 0.117 | nur Vergleich |

**Empfehlung: `baseline_opt`.**

### 2.2 Inferenz-Software (Referenzimplementierung)

| Datei | Rolle |
|---|---|
| `predict_production.py` | CLI: CSV rein → Signal-CSV raus |
| `production_common.py` | Laden des Bundles, Feature-Berechnung, Vorhersage, NMS |
| `annotate_extremes.py` | Feature-Pipeline `baseline` (16 Features) |
| `prepare_sma5_data.py` | Feature-Pipeline `sma5` (nur für sma_auto) |
| `ml4t_features.py` | Feature-Pipeline `ml4t` (nur für ml4t) |

### 2.3 Referenz-Ausgaben

- `out_signals/baseline_all_signals.csv` – Signale für alle gelieferten Testdaten (65.158 Bars, 9.335 Signale).
- `runs/eval_3ways/baseline_opt/best/charts/` – PNG/HTML-Overlays, die Signale auf dem Kurs zeigen (visuelle Abnahme).

---

## 3. Eingabedaten

### 3.1 Format pro Datei

CSV, eine Zeile pro Bar, chronologisch aufsteigend.

| Spalte | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `t` | Zeitstempel (String oder Unix-Sekunden/ms) | ja | Bar-Zeit |
| `o` | float | ja | Open |
| `h` | float | ja | High |
| `l` | float | ja | Low |
| `c` | float | ja | Close |
| `v` | float | ja | Volumen |
| `vw` | float | optional | VWAP; fehlt sie, wird `c` verwendet |

Optionale bereits berechnete Indikatoren (`RSI(21)`, `SMA(38)`, `SMA(80)`, `CrossSMA(38,80)`) werden, falls vorhanden, wiederverwendet, sonst selbst berechnet.

### 3.2 Dateibenennung

`<TICKER>_<TIMEFRAME>_tool*.csv`, z. B. `AAPL_1Hour_tool.csv`.
Ticker und Timeframe werden für die Ausgabe aus dem Dateinamen gelesen. Fehlt das Muster, bleiben die Felder leer (kein Fehler).

### 3.3 Betriebliche Randbedingungen

- **Warmup:** Die Features brauchen Historie (SMA80, ADX, ATR). In den ersten ca. 80 Bars ist `valid_features = false`. Das Tool muss diese Zeilen anzeigen bzw. ignorieren können, nicht als Signal werten.
- **Eine Timeframe pro Modelllauf:** 5Min/15Min/1Hour werden getrennt verarbeitet. Nicht mischen.
- **Keine Zukunftsdaten:** Alle Features sind kausal. Das Ziel-Tool darf nur abgeschlossene Kerzen übergeben.
- **Reihenfolge:** Sortiert nach `t`, Duplikate entfernen.

---

## 4. Verarbeitung (Pipeline)

Jede Bar durchläuft exakt diese Schritte:

1. **Feature-Berechnung** über die Pipeline `baseline` → 16 Spalten `feat_*`, ATR-normiert:
   `feat_body_atr`, `feat_upper_wick_atr`, `feat_lower_wick_atr`, `feat_close_pos_in_candle`,
   `feat_dist_sma38_atr`, `feat_dist_sma80_atr`, `feat_diff_sma38_80_atr`, `feat_dist_vwap_atr`,
   `feat_sma38_slope`, `feat_rsi21`, `feat_rsi21_diff`, `feat_cross_sma`, `feat_adx14`,
   `feat_stoch_k`, `feat_stoch_d`, `feat_rel_volume`.
2. **Gültigkeit prüfen:** `valid = alle Features endlich (nicht NaN/inf)`.
3. **Skalieren** mit `feature_scaler.joblib` (Features in der Reihenfolge `feature_cols`).
4. **Forward-Pass** durch das MLP (`hidden_dims` aus dem Checkpoint, 3 Ausgaben).
5. **Softmax** → `prob_high`, `prob_neutral`, `prob_low`.
6. **Post-Processing:**
   - `raw_pred` = argmax-Klasse, wenn `max(prob) ≥ threshold`, sonst neutral.
   - `filtered_pred` = wie `raw_pred`, aber mit Cluster-Unterdrückung (NMS): pro Klasse nur das stärkste Signal, danach `cooldown_bars` Sperre.
7. **Ungültige Bars** erhalten neutral (`0`).

**Pseudocode:**

```python
for bar in sorted_bars:
    feats = compute_baseline_features(bar_history)      # 16 Werte
    if not all_isfinite(feats):
        emit(bar, valid=False, signal=0); continue
    x = scaler.transform([feats])
    p = softmax(mlp(torch.tensor(x)))[0]                # [p_high, p_neutral, p_low]
    raw = pick_class(p, threshold)                       # -1 / 0 / +1
    filt = nms_cooldown(raw, p, cooldown_bars)
    emit(bar, probs=p, raw=raw, signal=filt, valid=True)
```

### 4.1 Wichtige Fallstricke

- **Feature-Reihenfolge und -namen müssen exakt zum Checkpoint passen** (`feature_cols`), sonst liefert das Modell plausibel aussehende, aber falsche Signale.
- **Der Scaler ist Pflicht.** Ohne ihn sind die ATR-normierten Features falsch verteilt.
- **Threshold und Cooldown aus dem Checkpoint/Config verwenden**, nicht frei erfinden (Baseline: 0.5 / 5).
- **Klassen-Mapping:** Checkpoint-Ausgabeindex 0 = Hoch, 1 = Neutral, 2 = Tief.

---

## 5. Ausgabeparameter

### 5.1 Signal-CSV (bereits implementiert)

`predict_production.py` schreibt pro Bar:

| Spalte | Werte | Bedeutung |
|---|---|---|
| `source_file` | String | Herkunftsdatei |
| `meta_t` | Zeitstempel | Bar-Zeit |
| `meta_ticker`, `meta_timeframe` | String | aus Dateiname |
| `meta_open/high/low/close` | float | OHLC |
| `prob_-1`, `prob_0`, `prob_1` | 0–1 | Wahrscheinlichkeiten Hoch/Neutral/Tief |
| `raw_pred` | -1/0/+1 | ohne Cooldown |
| `filtered_pred` | -1/0/+1 | finales Signal (Threshold + NMS) |
| `valid_features` | bool | alle Features berechenbar |
| `model_profile` | String | z. B. `baseline` |
| `threshold`, `cooldown_bars` | float/int | verwendete Parameter |

### 5.2 Semantik für das Ziel-Tool

- `filtered_pred = -1` → potenzieller **Hoch-Bereich** (Umkehr nach unten)
- `filtered_pred = +1` → potenzieller **Tief-Bereich** (Umkehr nach oben)
- `filtered_pred = 0` → kein Signal
- `valid_features = false` → Bar nicht als Signal interpretieren

### 5.3 Zusätzliche Felder (seit 2026-12-29 implementiert)

Für „Bereiche" statt Punkte und für Filter-Logik liefert die Signal-CSV zusätzlich:

| Feld | Bedeutung |
|---|---|
| `confidence` | `max(prob_*)` – für Positionsgröße |
| `regime` | `argmax(prob_*)` als Klasse (-1/0/+1) – Kontext |
| `bars_since_signal` | Bars seit dem letzten Signal (NaN vor dem ersten) |
| `zone_id` | laufende Nummer der zusammengefassten Zone |
| `zone_start`, `zone_end` | Bereich um Wendepunkte: ±6 Bars (Trainingsfenster), überlappende Fenster werden zusammengefasst |

Zonen werden nur aus `filtered_pred` gebildet (also nach Threshold, NMS und Cooldown).

---

## 6. Nutzung als Filter im Charting-Tool

Drei bewährte Muster:

1. **Entry-Freigabe:** Long nur, wenn in den letzten N Bars ein Tief-Signal war und `prob_1 ≥ threshold`.
2. **Veto:** Trade blockieren, wenn ein starkes Gegensignal vorliegt (z. B. `prob_-1 ≥ 0.8`).
3. **Regime-Gate / Größe:** nur in Wendephasen handeln oder Positionsgröße mit `confidence` skalieren.

Hinweis: `filtered_pred` ist durch den Cooldown träge. Für ein Entry direkt am Signal eignet sich `raw_pred` besser, für Zustandslogik `filtered_pred`.

---

## 7. Integrationswege

| Weg | Beschreibung | Geeignet für |
|---|---|---|
| **A: Vorgerechnete Signale** | CSV/JSON aus `predict_production.py` als Overlay/Marker im Chart | jedes Tool mit CSV/JSON-Datenquelle |
| **B: Service/API** | `predict_production.py` als kleiner HTTP-Endpoint (z. B. FastAPI/Docker), Chart fragt Signale ab | Live-Charts, mehrere Clients |
| **C: ONNX/TorchScript** | MLP exportieren, im Zielsystem ausführen | Zielsystem ohne PyTorch |

**Nicht möglich:** Ausführung des PyTorch-Modells in TradingView-Pine – dort nur A/B bzw. Nachbau der Logik.

### 7.1 Laufzeitumgebung

Python 3.13 mit `pandas`, `numpy`, `torch` (CPU genügt), `scikit-learn`, `joblib`, `talib` (baseline/sma5) bzw. `ta` (ml4t).

Beispielaufruf:

```bash
python3 predict_production.py \
  --input  raw_data/AAPL_1Hour_tool.csv \
  --output out_signals/AAPL_signals.csv \
  --model-dir production_models_new/baseline_opt/active
```

Optionale Overrides: `--threshold 0.55`, `--cooldown-bars 8`.

---

## 8. Qualitätskontrolle und bekannte Grenzen

**Referenzwerte des empfohlenen Bundles (baseline, base_07):**

| Metrik | Wert |
|---|---|
| Val-F1 | 0.411 |
| Test-F1 | 0.412 |
| OOT-F1 (AAPL) | 0.441 |
| Threshold / Cooldown | 0.50 / 5 |
| Wendepunkt-Anteil in Trainingsdaten | ca. 9 % (2.865 Hoch / 2.854 Tief von 63.000+) |

**Kontrollen im Ziel-Tool:**
- Anteil `valid_features = true` sollte nach dem Warmup ~99 % sein.
- Signalrate sollte grob im Bereich von 10–20 % der gültigen Bars liegen (Referenz: 9.335 von 65.158).
- Bei deutlich mehr Signalen: Threshold/Scaler/Feature-Reihenfolge prüfen.

**Grenzen:**
- F1 ≈ 0,41 heißt: Precision/Recall ca. 0,36/0,44 bei der Baseline – viele Treffer, aber auch Fehlsignale.
- Das Modell wurde auf den gelieferten 11 Tickern × 3 Timeframes trainiert; für andere Märkte/Ticker ist die Übertragbarkeit ungeprüft.
- Der `sma_auto`- und `ml4t`-Strang sind deutlich schwächer (F1 ≈ 0,12) und nur für Vergleichszwecke gedacht.
- Keine Handelslogik, keine Stop-Loss-Level, keine Garantie – nur ein Indikator.

---

## 9. Übergabe-Checkliste an die KI des Ziel-Tools

Damit die Integration gelingt, braucht sie:

- [ ] das Bundle-Verzeichnis (`turning_point_mlp.pt`, `feature_scaler.joblib`, `model_config.json`),
- [ ] die Feature-Pipeline (`annotate_extremes.py` für baseline),
- [ ] die Inferenz-Referenz (`predict_production.py`, `production_common.py`),
- [ ] Eingabebeispiele (`raw_data/*.csv`) und Referenzausgabe (`out_signals/baseline_all_signals.csv`),
- [ ] die Python-Laufzeit mit den Abhängigkeiten aus Abschnitt 7.1,
- [ ] eine Entscheidung, welcher Integrationsweg (A/B/C) und welches Ausgabeformat das Ziel-Tool braucht.
