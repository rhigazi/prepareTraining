# A46 – RSI-Divergenzen grösser trainieren (isolierte Experimentmappe)

Experiment-ID: `20261230_a46_rsi_divergence002`. Vollständig isoliert: eigene
Code-Snapshots, kein Overwrite von A45 oder `rl_trader/`-Kernmodulen.

## Inhalt

- `rsi_divergence.py`: Snapshot der kausalen Divergenz-Erkennung, Relevanz-Statistik
  sowie SMA-Cross-Funktionen (`sma_crosses`, `analyze_sma_cross_distances`) und
  A46-Parametervalidierung (`lookback` 10–100, `rsi_period`, `sma_fast/sma_slow`).
- `a46_env.py`: kausale Trading-Umgebung (33 CSVs), Marktfeatures inkl. kausaler
  SMA-Cross-Features (Bars seit Cross, SMA-Spread/ATR, Cross-Richtung) und
  optionalem Divergenz-Block; Split 70/15/15 chronologisch, OOT-Ticker AAPL.
- `a46_ppo.py`: PPO-Kern (eigener Snapshot).
- `a46_experiment.py`: Isolation/Overwrite-Guard, Source-Manifest, Split-Disziplin
  (Auswahl nur `val`), 3 Seeds × 50 Iterationen × 12 Kandidaten, negative Kontrolle
  (geshuffelt/zeitlich verschoben), Reports.
- `run_grid.py`: Stufe 1 – Parametergitter (10 Lookbacks × 3 RSI-Perioden) über alle
  33 CSVs, Relevanz je Timeframe/Ticker/gepoolt + Validierungs-Ranking, SMA-Cross-
  Abstandskennzahlen.
- `run_a46.py`: Stufe 2 – extensives RL-Training, Parameter-Suche, einmalige
  Test/OOT-Bewertung, Negativkontrolle.
- `run_sma_report.py`: Stufe 3 – detaillierte SMA(38/80)-Cross-Abstandsanalyse
  (Lead vor Cross, Lags, Bins, Median/IQR/Perzentile, Basisraten, bull/bear,
  Timeframe, Ticker, per Datei).
- `config.json`: fixierte Parameter (Seeds 42/43/44, 50 Iterationen, 12 Kandidaten,
  Gitter, Split, Kosten).

## Rechenbudget (A45 klar übertreffend)

- A45: 1 Seed, 4 Iterationen, 4 Kandidaten, 7 Trainingsläufe (inkl. Baseline und
  Negativkontrollen), insgesamt ~7.168 Env-Schritte.
- A46: 3 Seeds, 50 Iterationen je Lauf, 12 Kandidaten (36 Kandidaten-Läufe plus
  Baseline-/Negativkontroll-Läufe über 3 Seeds), 2 Envs × 32 Rollout = 64 Schritte
  je Iteration → 3.200 Env-Schritte je Lauf (50 Episoden), > 130.000 Env-Schritte
  gesamt. Damit 12,5× mehr Iterationen, 3× mehr Seeds und 3× mehr Kandidaten als A45.

## Reproduktion

```bash
cd rl_trader/experiments/20261230_a46_rsi_divergence002
python3 run_grid.py --exp-dir . --out-dir results/grid
python3 run_a46.py --exp-dir . --out-dir results/run001
python3 run_sma_report.py --exp-dir . --out-dir results/sma_cross
```

Der Overwrite-Guard verweigert nicht-leere Zielordner ohne `--allow-overwrite`.
Ergebnisse:

- `results/grid/{grid_pooled.json,grid_by_file.csv,grid_by_timeframe.csv}`
- `results/run001/{results.json,best_params.json,comparison.csv}`
- `results/sma_cross/sma_cross_report.json`
- `results/reports/{a46_grid_report.md,a46_experiment_report.md,a46_sma_cross_report.md}`

## Grenzen

- Kleine Stichprobe (11 Ticker × 3 Timeframes), OOT nur AAPL; keine
  Profitabilitätszusage. Negative oder nulle Befunde sind valide Ergebnisse.
- Divergenz-Parameter werden ausschließlich auf `val` gewählt; Test/OOT werden
  nach der Auswahl einmalig bewertet.
- SMA-Cross-Zuordnung Signal→Cross ist eine zulässige Ex-post-Auswertung; die
  Cross-Reihe selbst wird strikt kausal aus Bars ≤ t berechnet.
