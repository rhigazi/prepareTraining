# RHCharting-Modellpaket v1 – Übergabe- und Testpaket

**Modell:** `turning_point_baseline_opt` · Version `1.0.0` · Task `turning_point`
**Quelle:** `prepareTraining`, Gewinnerlauf `baseline_opt` / Trial `base_07`
**Stand:** 2026-12-29

## Inhalt dieses Testpakets

- `turning_point_baseline_opt.zip` — **Upload-Datei für RHCharting** (rohes ZIP;
  bitte genau diese Datei im Modelle-Dialog hochladen, nicht vorher entpacken).
- `validate_rhcharting_package.py` — optionaler eigenständiger Erzeuger-Validator
  (nur Python-Standardbibliothek):
  `python3 validate_rhcharting_package.py turning_point_baseline_opt.zip`.
- `testdata/` — optionale Testvektoren für einen direkten Adapter-Lauf und den
  Parameterdialog (MSFT 15m, 300 Bars; Default und Override `threshold=0.6`,
  `cooldown_bars=10`).
- `CHECKSUMS.sha256` — SHA-256-Prüfsummen aller Dateien dieses Testpakets.
- `README_UEBERGABE.md` — dieses Dokument.

## Testablauf in RHCharting

1. **Upload (Staging):** `turning_point_baseline_opt.zip` per „Modelle“-Button
   oder Drag & Drop als rohes ZIP hochladen.
   Erwartung in der Prüfansicht: ID `turning_point_baseline_opt`, Version
   `1.0.0`, Task `turning_point`, Runtime `python` / Python `3.13`,
   `runtime/requirements.txt`, **keine** `system_packages`, Timeframes
   `5m, 15m, 1h`, `warmup_bars: 79`, `min_bars: 100`, 7 Outputs.
2. **Installieren & testen:** Installation in isolierter `.venv` starten;
   RHCharting installiert `runtime/requirements.txt` und führt den Smoke-Test
   `reference/smoke_request.json` gegen `reference/smoke_expected.json` aus.
   Erwartung: Status **`bereit`**, Smoke-Test grün.
   Referenz Smoke-Request: 200 echte AAPL-1h-Bars; erste 79 Bars
   `valid_features: false` mit `prob_*: null` und `signal: 0`, danach 121 gültige
   Bars; 16 Nicht-Neutral-Signale (9 Hoch `-1`, 7 Tief `+1`).
3. **Im Chart anwenden:** Modell auf ein Dataset mit Timeframe `5m`, `15m` oder
   `1h` anwenden; Defaults `threshold=0.5`, `cooldown_bars=5`.
   Erwartete Darstellung laut Manifest: `prob_high/prob_neutral/prob_low` als
   eigenes Pane/Linie, `signal`/`raw_signal` als eigenes Pane/Histogramm,
   `confidence` und `valid_features` separat/Linie. Parameter im Dialog ändern
   (z. B. `threshold=0.6`, `cooldown_bars=10`) und prüfen, dass sich Signale und
   `meta.threshold`/`meta.cooldown_bars` ändern.
4. **Optionaler direkter Adapter-Test** (nach Installation in der Modell-`.venv`
   oder in einer Umgebung mit `runtime/requirements.txt`; Arbeitsverzeichnis =
   Paketwurzel):
   - Default-Request: `testdata/msft_15m_300bars_request_default.json` →
     erwartet `msft_15m_300bars_expected_default.json` (221 gültige Bars,
     29 Signale: 16 Hoch `-1`, 13 Tief `+1`, `meta.threshold=0.5`,
     `meta.cooldown_bars=5`).
   - Override-Request:
     `testdata/msft_15m_300bars_request_override_threshold06_cooldown10.json` →
     erwartet `msft_15m_300bars_expected_override_threshold06_cooldown10.json`
     (17 Signale: 10 Hoch `-1`, 7 Tief `+1`, `meta.threshold=0.6`,
     `meta.cooldown_bars=10`).
   - Toleranzen wie im Manifest: Wahrscheinlichkeiten `1e-4`, Werte `1e-6`,
     Signale/Booleans exakt.

## Modell-Referenz und Grenzen

- Referenzmetriken des Trainingslaufs: Val-F1 `0.411`, Test-F1 `0.412`,
  OOT-F1 (AAPL) `0.441` bei Threshold `0.50` / Cooldown `5`.
- Label-Regel: `swing_high_low`, Fenster 6/6, `min_move_atr` 1.5, Wilder-ATR 14,
  `future_horizon_bars` 6, Konfliktregel über größere Gegenbewegung.
- Trainiert auf 33 Rohdateien (11 Ticker × 5m/15m/1h, 62 353 Zeilen); **Grenzen:**
  nur diese Timeframes/Ticker, OOT nur AAPL, geringe Precision/viele
  Extra-Signale, Warmup 79 Bars, mindestens 100 Bars pro Request, keine
  Profitabilitäts- oder Live-Trading-Zusage.
- Adapter ist offline, deterministisch und schreibt nur die vorgegebene
  Response-Datei (kein `__pycache__` im Paket). Request ohne `vw` nutzt Close mit
  Warnung; `params.threshold`/`params.cooldown_bars` überschreiben die Defaults;
  unbekannte Parameter werden ignoriert und als Warnung gemeldet.

## Rückmeldung bei Auffälligkeiten

Bitte beim Testen melden: Schritt (Upload / Installation / Smoke / Chart),
RHCharting-Version, Fehlermeldung bzw. Log-Ausschnitt, verwendetes
Request-/Dataset (Symbol, Timeframe, Baranzahl), gesetzte Parameter und ob
`validate_rhcharting_package.py` auf dem ZIP fehlerfrei durchläuft.
