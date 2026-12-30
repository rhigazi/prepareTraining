# A45 – RSI-Divergenzen als Umkehrpunkte (isolierte Experimentmappe)

Experiment-ID: `20261230_a45_rsi_divergence001` (Seed 42, keine Überlagerung
bestehender `rl_trader/`-Runs oder -Module).

## Inhalt

- `rsi_divergence.py`: Snapshot der kausalen RSI-/Divergenz-Erkennung und
  Relevanz-Statistik (`swing_high_low`, Trefferquote, Basisrate, Lift, PR-AUC).
- `a45_env.py`: kausale Trading-Umgebung auf `raw_data/*.csv` (33 Serien),
  Marktfeatures + optionaler Divergenz-Feature-Block; chronischer Split
  70/15/15 pro Serie, Out-of-Ticker-Holdout `AAPL`.
- `a45_ppo.py`: PPO-Kern (Actor/Critic, Rollout, BC-Warmstart), an
  `rl_trader/train_rl.py` angelehnt, aber eigener Snapshot.
- `a45_experiment.py`: Isolation/Overwrite-Guard, Source-Manifest,
  Split-Disziplin (Auswahl ausschließlich `val`), Parameter-Suche,
  Negativkontrolle (geshuffelt/zeitlich verschoben), Report-Erzeugung.
- `run_relevance.py`: Stufe 1 – Relevanzstatistik über alle 33 CSVs.
- `run_a45.py`: Stufe 2 – RL-Vergleich Baseline (ohne Divergenz) vs.
  Divergenz-Variante inkl. Parameter-Suche und Test/OOT-Einmalbewertung.
- `config.json`: fixierte Experimentparameter und Divergenz-Kandidaten.
- `results/`, `reports/`: erzeugte Artefakte (Klartext-JSON/CSV/MD).

## Reproduktion

```bash
cd rl_trader/experiments/20261230_a45_rsi_divergence001
python3 run_relevance.py --exp-dir . --out-dir results/relevance
python3 run_a45.py --exp-dir . --out-dir results/run001
```

Der Overwrite-Guard verweigert nicht-leere Zielordner ohne `--allow-overwrite`.
`run_a45.py` schreibt/aktualisiert `source_manifest.json` (SHA-256-Snapshot).
Ergebnisse: `results/relevance/relevance_pooled.json`,
`results/run001/{results.json,best_params.json,comparison.csv}`,
`results/reports/a45_relevance_report.md`, `results/reports/a45_experiment_report.md`.

## Grenzen

- Klassische Spot-Umgebung mit 6 bps Kosten pro Positionswechsel; KO-Rate ist
  dort nicht anwendbar und wird als 0 ausgewiesen.
- Kleine Stichprobe (33 Serien, OOT nur AAPL). Negative oder nulle Befunde
  sind valide Ergebnisse; keine Profitabilitätszusage.
- Divergenz-Parameter werden nur auf `val` gewählt; Test/OOT werden erst nach
  der Auswahl einmalig bewertet.
