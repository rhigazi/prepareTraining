---
type: Feature
title: 'F35: RSI-Divergenzen größer trainieren — variable Parameter (Lookback 10–100, RSI 14/21/X), SMA-Cross-Abstand & RHCharting-Paket v2.0.0'
description: Parametergitter über 33 CSVs (Lookback 10–100, RSI 14/21/28, SMA 38/80), SMA-Cross-Abstandsanalyse, extensives isoliertes RL-Experiment (3 Seeds × 50 Iterationen × 12 Kandidaten) und neues RHCharting-Paket rsi_divergence_opt v2.0.0 mit allen Parametern per params variierbar.
status: umgesetzt
priority: hoch
---

# Ziel
A45 auf grösserem Format fortsetzen: variabler Divergenz-Betrachtungszeitraum
(`lookback` 10–100 Bars rückwärts), variable RSI-Periode (14/21/28), SMA(38/80)-
Crossovers als Kontext mit Abstandsanalyse (insbesondere Bars **vor** dem Cross),
extensives RL-Training und ein RHCharting-Modell, in dem alle Parameter zur Laufzeit
über `params` variierbar sind. Keine Profitabilitätsbehauptung; negative Befunde sind
valide.

# Umfang
- **A46-Parameterraum (`rsi_divergence.py`):** `validate_a46_params` erzwingt
  `lookback` 10–100 (A45-Kompatibilität mit `lookback` ab 1 bleibt in
  `validate_params` erhalten); `rsi_period` variabel (2–200); `min_gap`, `mode`,
  `tolerance`, `price_tolerance_atr`, `atr_period`, `sma_fast`/`sma_slow` (Default
  38/80, `sma_fast < sma_slow`) validiert. Signale/Features strikt kausal (Leak-Test
  über Lookback 10/100 und RSI 14/21).
- **SMA-Cross-Funktionen:** `sma_crosses` (kausal nur Bars ≤ t) und
  `analyze_sma_cross_distances` (Lead vor Cross, Lag, nearest, Bins 0–5/6–10/11–20/>20,
  Median/IQR/Perzentile, Basisrate, bull/bear, richtungsgleich golden/death,
  Aggregation je Timeframe/Ticker/gepoolt).
- **Parametergitter (`rl_trader/experiments/20261230_a46_rsi_divergence002/results/grid/`):**
  30 Kombinationen (10 Lookbacks × RSI 14/21/28) über alle 33 CSVs, Identifikation
  je Datei/Timeframe/gepoolt + Validation-Ranking (ohne OOT-Ticker AAPL).
  Top auf Validation: `rsi28_lb20` n=96, Trefferquote 67,71 % vs. Basis 31,75 %,
  Lift 2,132, PR-AUC 0,176 (gepoolt n=734, Lift 2,032, PR-AUC 0,320); `rsi14_lb10`
  pooled n=1116, Lift 2,093, PR-AUC 0,322. Kurze Lookbacks (10–30) liefern deutlich
  mehr Signale als lange (≥ 70); Lift fällt mit langem Lookback.
- **SMA-Cross-Abstandsanalyse (`results/sma_cross/` + Reports):** Für die gewählten
  Parameter (rsi 14, lookback 100) über 33 CSVs: 485 Signale, 845 SMA(38/80)-Crosses;
  Lead vor nächstem Cross Median 62,5 Bars (IQR 60,0); ±5 Bars 7,84 % vs. Basis
  14,40 %; ±10 Bars 11,13 % vs. Basis 26,46 % (Ratio 0,42); richtungsgleich
  (bull→golden, bear→death) ±5 nur 0,68 %/2,09 %. Über alle 30 Gitterkombinationen
  liegt die ±10-Bars-Rate unter der Basisrate (keine Kombination Ratio > 1) →
  **RSI-Divergenzen treten in diesem Datensatz nicht gehäuft in SMA(38/80)-Cross-Nähe
  auf, sondern eher seltener als Zufallsbars.**
- **Extensives RL-Experiment (`rl_trader/experiments/20261230_a46_rsi_divergence002/`):**
  isolierte Mappe mit Snapshot, Overwrite-Guard, Split 70/15/15 + OOT AAPL, Auswahl
  nur Validation, Test/OOT einmalig. Budget: 3 Seeds (42/43/44), 50 Iterationen je
  Lauf, 12 Kandidaten (10 Lookbacks mit RSI 14 + RSI 21/lb30 + RSI 28/lb60), 2 Envs ×
  32 Rollout = 64 Schritte/Iteration (3.200 Env-Schritte je Lauf, 50 Episoden; A45:
  1 Seed/4 Iterationen/4 Kandidaten). Gewinner auf Validation:
  `rsi_period=14, lookback=100, min_gap=5, regular, tolerance=2.0` (Val netto
  +0,047 % vs. Baseline +0,107 % → **RL-Kriterium auf Validation nicht erfüllt**);
  Test −0,171 % vs. Baseline +0,340 %; OOT −0,862 % vs. Baseline −0,603 %;
  Negativkontrolle geshuffelt/verschoben val +0,011 %/+0,011 % (ok=True, kein
  systematischer Vorteil). Gewinner-Relevanz: val n=3 (Hit 0 %), test n=1 (Hit 100 %),
  OOT n=43 (Hit 60,47 %, Lift 1,91, PR-AUC 0,269) — kleine Stichproben ehrlich
  ausgewiesen.
- **RHCharting-Paket v2.0.0 (`rhcharting_package/rsi_divergence_opt_v2/`):**
  `id: rsi_divergence_opt`, Version **2.0.0** in neuem Verzeichnis (A45 v1.0.0 bleibt
  byte-identisch). Manifest deklariert alle 11 Parameter mit Typ/Default/Bereich:
  `threshold`, `cooldown_bars`, `rsi_period`, `lookback` (10–100), `min_gap`, `mode`
  (enum), `tolerance`, `price_tolerance_atr`, `atr_period`, `sma_fast`, `sma_slow`.
  Adapter (stdlib-only, 15 kausale Features inkl. SMA-Cross-Kontext) validiert gegen
  Manifest, wendet Overrides kausal an, lehnt ungültige Werte mit Exit 1 ohne halbe
  Response ab und ignoriert dokumentiert unbekannte Parameter (`warnings`).
  Smoke 300 Bars / 14 Signale / 95 gültige Bars; Referenz-Macro-F1 Val/Test/OOT
  0,360/0,359/0,372; ZIP 25 933 B, SHA-256 `3078cb0d...0ad0c885` (gitignored);
  Builder `build_rsi_divergence_package_v2.py`, E2E `verify_rhcharting_e2e.py --model
  rsi_divergence_v2` (frisches venv, Smoke, Determinismus, Overrides lookback 10/100,
  rsi 14/21, sma 20/50, Paketbaum unverändert) grün.

# Tests
- `tests/test_rsi_divergence_a46.py` (T46.01–T46.03, T46.13, 12 passed)
- `tests/test_rl_rsi_divergence_a46.py` (T46.04–T46.08, T46.12, 10 passed)
- `tests/test_rhcharting_package_rsi_divergence_a46.py` (T46.09–T46.11, T46.14 inkl. Range-Parität, 11 passed)
- A45-Bestand weiter grün: 9 + 9 + 5 = 23 passed; Gesamt fokussiert **56 passed**.

# Abgrenzung
- Keine Änderung an A45-Ergebnissen/Artefakten/Paket v1.0.0; keine RHCharting-Interna;
  keine neuen externen Abhängigkeiten; keine Secrets; `raw_data`/ZIPs gitignored.
- Kleine Stichprobe (33 Serien), OOT nur AAPL; keine Profitabilitätszusage.

# Verweise
- Aufgabe: [/aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md](/aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a46_rsi_divergence002/README.md)
- Paket: [README](../../rhcharting_package/rsi_divergence_opt_v2/README.md)
- Vertrag: [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md)
- Vorgänger: [F34](/features/f34-rsi-divergenzen-umkehrpunkte.md)
