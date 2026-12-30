---
type: Feature
title: 'F34: RSI-Divergenzen als Umkehrpunkte — Relevanzprüfung, RL-Experiment & RHCharting-Paket'
description: Kausale RSI-Divergenz-Erkennung mit parametrisierter Relevanzstatistik über alle 33 Rohdaten-CSVs, isoliertes RL-Experiment (Baseline vs. Divergenz-Features mit Val/Test/OOT und Negativkontrolle) sowie exportfähiges RHCharting Model Package v1 rsi_divergence_opt.
status: umgesetzt
priority: hoch
---

# Ziel
Empirisch prüfen, ob RSI-Divergenzen gehäuft an Wendepunkten auftreten, und daraus ein
kausales, RHCharting-exportfähiges Turning-Point-Modell (`rsi_divergence_opt`) ableiten.
Negatives RL-Ergebnis ist ein valides Ergebnis; keine Profitabilitätsbehauptung.

# Umfang
- **Kausale Divergenz-Erkennung (`rsi_divergence.py`):** Wilder-RSI aus Close für
  einstellbare `rsi_period`; Pivots erst nach abgeschlossenem rechtem Fenster
  (`lookback`) bestätigt; Parameter `lookback`, `min_gap`, `mode` (`regular`/`hidden`/`both`),
  `tolerance`, `price_tolerance_atr`, `atr_period` validiert; Signale zur Bar `t` nur aus
  Bars ≤ `t` (Leak-Test T45.01).
- **Wendepunkt/Statistik:** `swing_high_low` (Fenster 6/6, `min_move_atr` 1,5, Wilder-ATR 14,
  Horizont 6); Trefferquote, Basisrate, Lift, PR-AUC, `n` je Ticker/Timeframe und gepoolt.
- **Stufe 1 (33 CSVs):** 4 Kandidaten über 11 Ticker × 5Min/15Min/1Hour; bester Kandidat
  `rsi_period=14, lookback=5, min_gap=5, regular, tolerance=2.0` → n=1366, Trefferquote
  66,8 %, Basisrate 31,5 %, Lift 2,12, PR-AUC 0,324 (Weitere Details
  `rl_trader/experiments/20261230_a45_rsi_divergence001/results/relevance/`).
- **Stufe 2 RL (`rl_trader/experiments/20261230_a45_rsi_divergence001/`):** isolierte
  Experimentmappe mit eigenem Code-/Konfig-Snapshot (`source_manifest.json`), Seed 42,
  Overwrite-Guard, chronischem 70/15/15-Split und OOT `AAPL`; Auswahl ausschließlich auf
  Validation. Baseline (Marktfeatures ohne Divergenz) +1,41 % vs. bester Divergenz-Kandidat
  +0,04 % auf Validation → **RL-Erfolgskriterium nicht erfüllt**; Test/OOT der
  Divergenz-Variante positiv (+1,50 % / +7,19 %, OOT nur 3 Trades), aber Negativkontrollen
  auf Test ebenfalls positiv (+1,64 % geshuffelt / +1,96 % verschoben) → Testvorsprung
  nicht spezifisch; Validierungs-Negativkontrolle ok (−0,62 % / −0,79 %). Dokumentiert in
  `results/reports/a45_experiment_report.md`.
- **Stufe 3 RHCharting-Paket (`rhcharting_package/rsi_divergence_opt/`):** Model Package v1
  (`id: rsi_divergence_opt`, v1.0.0, `task: turning_point`), pures-Python-Adapter (stdlib-only,
  keine PyTorch-/TA-Lib-Pflicht), 12 kausale Features, Softmax-Linear-Gewichte als JSON,
  Smoke 300 Bars / 31 Signale, `params.threshold`/`params.cooldown_bars` überschreibbar;
  Validator Folder/ZIP grün; `verify_rhcharting_e2e.py --model rsi_divergence` grün
  (frisches venv, Smoke, Determinismus, Override, keine Paket-Schreibzugriffe).
  Referenz-Macro-F1 Val/Test/OOT 0,375/0,368/0,382.

# Tests
- `tests/test_rsi_divergence.py` (T45.01–T45.03, 9 passed), `tests/test_rl_rsi_divergence.py`
  (T45.04–T45.08, T45.10/11, 9 passed), `tests/test_rhcharting_package_rsi_divergence.py`
  (T45.09–T45.11 inkl. E2E, 5 passed) → **23 passed**.

# Abgrenzung
- Keine RHCharting-Interna geändert; keine Secrets; Rohdaten/Artefakte-ZIPs bleiben
  gitignored; keine neuen externen Abhängigkeiten.
- Kleine Stichprobe (33 Serien à 2000 Bars, SPCX 1Hour 1158); keine Profitabilitätszusage.

# Verweise
- Aufgabe: [/aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md](/aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a45_rsi_divergence001/README.md)
- Paket: [README](../../rhcharting_package/rsi_divergence_opt/README.md)
- Vertrag: [docs/rhcharting-model-package-v1.md](../../docs/rhcharting-model-package-v1.md)
- Vorgänger: [F33](/features/f33-rhcharting-modellpaket-v1.md)
