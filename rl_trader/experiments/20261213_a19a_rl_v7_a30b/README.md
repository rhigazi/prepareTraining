# A19.A — RL-Neuaufsetzung v7b (1Hour) mit A30/A30b, isoliert

Neuer RL-Lauf `a19a_v7b_1h` auf v7b-Basis (`v7b_v6mid_1h`, A17) mit A30/A30b-Parametern.
Alles A19.A-spezifische liegt in diesem Ordner; Core-Dateien (`env.py`, `train_rl.py`,
`eval_rl.py`), Bestands-Runs und die Legacy-Reports `v7_regime_atr_nvda_v.md` /
`v7_variants_1h.md` bleiben unverändert (SHA-256-Nachweis: `checksums_baseline.json`,
`verify_checksums.py`).

## Inhalt

- `config_manifest.json` — Parameter, Hypothesen (H-A30b-1..4), Isolation, Befehle, Lücken.
- `checksums_baseline.json` — SHA-256 aller geschützten Dateien vor Start
  (`rl_trader/runs/` existierte in diesem Checkout vor Start nicht).
- `make_a19a_report.py` — Vergleichsbericht (→ `reports/a19a_comparison_report.md`)
  und Haltedauer-CSV (→ `results/a19a_hold_summary.csv`), rein lesend, deterministisch.
- `verify_checksums.py` — Zero-Touch-Nachweis Core + Legacy-Reports.
- `reports/` — `a19a_comparison_report.md`, `a19a_hold_context.md` (aus
  `analyze_regime_atr.py --include-a30b-context`).
- `tests/` — Pytest: Isolation/Checksums, Report-Smoke (fehlender Run = Lücke).

## A19.A-Parameter (gegen v7b)

- `max_hold_bars=20` (A30b E7-1 Lev20/30 1Hour; KO-p25 Lev30 23/24h)
- `be_trigger_progress=0.33`, `trail_atr=0.75`, `be_fee_cover_usd=30` (A19-H2)
- Gate: `gate_max_atr_pct=0.6`, `gate_min_ko_atr=1.5`, `gate_max_dist_atr=2.5`, Fallback 60x/30x (A19-H1)

Basis wie v7b: ml4t, 1Hour, Mid-V6, BC 20k/8/Anchor 0.5, 100 Iterationen, Seed 42, 200 $, 10 $/Order.
Kombinierter Kandidat — keine Einzelfaktor-Attribution.

## Ausführen

```bash
# Daten isoliert bereitstellen (ml4t_tol2 aus lokalem Zip nach /tmp, raw_data lesend symlinken)
mkdir -p /tmp/opencode/a19a_data_root
unzip -o <prepareTraining_all_...zip> \
  'prepareTraining/runs/eval_3ways/_data/ml4t_tol2/*' \
  'prepareTraining/production_models/ml4t_opt/active/*' -d /tmp/opencode/a19a_data_root
# (prepareTraining/-Prefix flach machen, raw_data-Symlink setzen)
ln -sfn "$PWD/raw_data" /tmp/opencode/a19a_data_root/raw_data

cd rl_trader
RL_DATA_ROOT=/tmp/opencode/a19a_data_root python train_rl.py --env ko --profile ml4t \
  --run-name a19a_v7b_1h --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only \
  --variant v7b --lev-gate --gate-min-ko-atr 1.5 --gate-max-atr-pct 0.6 --gate-max-dist-atr 2.5 \
  --be-trigger-progress 0.33 --be-fee-cover-usd 30 --trail-atr 0.75 --max-hold-bars 20 \
  --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --iterations 100 \
  --n-envs 8 --rollout 128 --episode-len 256 --seed 42 --position-size 200 --trade-fee 10
RL_DATA_ROOT=/tmp/opencode/a19a_data_root python eval_rl.py --run-name a19a_v7b_1h --splits val,test,oot
python analyze_regime_atr.py --run-name a19a_v7b_1h --splits val,test,oot \
  --tickers NVDA,V,GOOG,MSFT,AMZN,AAPL --include-a30b-context \
  --output experiments/20261213_a19a_rl_v7_a30b/reports/a19a_hold_context.md
python experiments/20261213_a19a_rl_v7_a30b/make_a19a_report.py
python experiments/20261213_a19a_rl_v7_a30b/verify_checksums.py
python -m pytest -q
python -m pytest -q experiments/20261213_a19a_rl_v7_a30b/tests/
```

## Lücken (explizit)

- `rl_trader/runs/` lag vor Start nicht vor: Legacy-Runs fehlen als Ordner; Vergleich über
  A19-Report-Aggregate (`v7_regime_atr_nvda_v.md`, `v7_variants_1h.md`).
- v7c ohne `eval/`; OOT-Angaben widersprüchlich (s. Vergleichsbericht Abschnitt 5).
- A30b misst Hebel 20–50 ohne Kosten; 80x-Horizonte sind Anker, keine Messung.
- Kleine Stichproben je Ticker/Split (n im Bericht) — Risiko-Linse, kein Timing-Signal.
