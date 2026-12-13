# A19.A: RL-Lauf `a19a_v7b_1h` (v7b-Basis + A30/A30b) vs. Legacy `v7b_v6mid_1h` (A19)

Isoliertes Experiment `rl_trader/experiments/20261213_a19a_rl_v7_a30b/`; Core-Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) und Bestands-Runs/-Reports unveraendert (Nachweis: `verify_checksums.py`). Legacy-Zahlen Val/Test stammen aus `rl_trader/reports/v7_regime_atr_nvda_v.md` (A19), OOT-Net aus `v7_variants_1h.md` Abschnitt 4, weil die Run-Ordner in diesem Checkout nicht vorliegen (`runs/` gitignored) — explizite Luecke, keine Rekonstruktion.

## 1. Was im A19.A-Lauf anders ist (gegen v7b)

- `max_hold_bars=20` aktive Handelsstunden auf 1Hour (A30b E7-1-Cap Lev20/30; KO-p25 Lev30 = 23/24h) statt unbegrenzt.
- Peak-/Giveback-Schutz schaerfer: `be_trigger_progress 0,33`, `trail_atr 0,75`, `be_fee_cover_usd 30` (A19-H2; MFE->KO-p25 Lev40 1Hour = 8h).
- Regime-Risiko-Linse als Gate: `gate_max_atr_pct 0,60`, `gate_min_ko_atr 1,5`, `gate_max_dist_atr 2,5` mit Fallback 60x/30x (A19-H1).
- Kombinierter Kandidaten-Lauf: Einzel-Effekte (Cap vs. BE vs. Gate) sind nicht attribuierbar. Kein Richtungs-Flag in der Core-Env - Short-Risiko nur deskriptiv ueber Gate/Cap adressiert.
- Uebrigens wie v7b: `1Hour, ml4t, 200 $, 10 $/Order`, Mid-V6, BC-Warmstart, 100 Iterationen, Seed 42, Zertifikate 22/30/60/80.

## 2. Kennzahlen je Ticker & Split: A19.A neu vs. v7b Legacy

### val

| Ticker | n (neu/alt) | Net $ neu | Net $ alt | ΔNet $ | KO% neu | KO% alt | ØHold neu | ØHold alt | MaxDD% neu | Fees $ neu | Gross $ neu | Fee/Gross neu | Hinweis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NVDA | 14/12 | -281 | -384 | +103 | 35.7 | 50.0 | 9.3 | 11.0 | 7.00 | 230 | -51 | 4.49 | kleine Stichprobe |
| V | 5/7 | -7 | 271 | -278 | 0.0 | 0.0 | 10.0 | 20.0 | 2.35 | 100 | 93 | 1.08 | kleine Stichprobe |
| GOOG | 9/8 | 190 | 438 | -248 | 11.1 | 50.0 | 9.0 | 17.9 | 1.74 | 170 | 360 | 0.47 | kleine Stichprobe |
| MSFT | 9/8 | -600 | -103 | -497 | 44.4 | 25.0 | 9.4 | 10.4 | 7.14 | 140 | -460 | 0.30 | kleine Stichprobe |
| AMZN | 8/9 | 897 | 785 | +112 | 12.5 | 11.1 | 13.4 | 15.2 | 1.97 | 150 | 1047 | 0.14 | kleine Stichprobe |
| AAPL | 0/0 | 0 | 0 | +0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |

### test

| Ticker | n (neu/alt) | Net $ neu | Net $ alt | ΔNet $ | KO% neu | KO% alt | ØHold neu | ØHold alt | MaxDD% neu | Fees $ neu | Gross $ neu | Fee/Gross neu | Hinweis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NVDA | 12/12 | -60 | -727 | +667 | 8.3 | 58.3 | 10.8 | 15.2 | 3.49 | 230 | 170 | 1.35 | kleine Stichprobe |
| V | 7/9 | -429 | -494 | +65 | 28.6 | 44.4 | 8.7 | 9.6 | 4.98 | 120 | -309 | 0.39 | kleine Stichprobe |
| GOOG | 13/11 | -813 | -272 | -541 | 30.8 | 27.3 | 10.4 | 8.5 | 8.54 | 220 | -593 | 0.37 | kleine Stichprobe |
| MSFT | 10/9 | 663 | 947 | -284 | 0.0 | 0.0 | 7.3 | 11.9 | 1.99 | 200 | 863 | 0.23 | kleine Stichprobe |
| AMZN | 11/10 | 482 | 724 | -242 | 18.2 | 20.0 | 9.2 | 11.8 | 3.28 | 200 | 682 | 0.29 | kleine Stichprobe |
| AAPL | 0/0 | 0 | 0.0 | +0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |

### oot

| Ticker | n (neu/alt) | Net $ neu | Net $ alt | ΔNet $ | KO% neu | KO% alt | ØHold neu | ØHold alt | MaxDD% neu | Fees $ neu | Gross $ neu | Fee/Gross neu | Hinweis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NVDA | 0/n/v | 0 | -245 | n/v | 0.0 | - | 0.0 | - | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |
| V | 0/n/v | 0 | n/v | n/v | 0.0 | - | 0.0 | - | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |
| GOOG | 0/n/v | 0 | n/v | n/v | 0.0 | - | 0.0 | - | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |
| MSFT | 0/n/v | 0 | 2251 | n/v | 0.0 | - | 0.0 | - | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |
| AMZN | 0/n/v | 0 | n/v | n/v | 0.0 | - | 0.0 | - | 0.00 | 0 | 0 | 0.00 | keine Trades/OOT-Luecke |
| AAPL | 38/n/v | 124 | 1125 | n/v | 23.7 | - | 11.8 | - | 11.80 | 670 | 794 | 0.84 |  |

## 3. A30/A30b-Abgleich: Haltedauer, max_hold, Giveback/MFE, Short-Risiko

- A30b-Anker (1Hour, aktive Handelsstunden): KO-p25 Lev40 long/short = 14/15h, Lev30 = 23/24h; MFE->KO-p25 Lev40 = 8h; E7-1-Caps Lev20/30 = 20h, Lev40/50 = 5h (Grid brutto ohne Kosten; 80x nicht gemessen).
- Im neuen Lauf ist `holding_bars` per Konstruktion auf <=20 begrenzt (`max_hold`-Exits in den Trade-Logs pruefbar); Anteile >14/>15/>24h sind deshalb strukturelle Nullen fuer >20h und nur fuer <=20h interpretierbar.
- Giveback-Warnung (A30b E7): Giveback-Regel schlaegt passives Halten brutto deutlich, ist aber ohne Kosten gerechnet; im RL-Lauf mit 10 $/Order und BE-Fee-Cover 30 $ gegenpruefen (Fee/Gross in Tabelle 2), kein blindes Aussitzen und kein ueberenger Exit ohne diese Kostenpruefung.
- Asymmetrie: 1Hour/Short und hohe Hebel bleiben A30b zufolge die KO-gefaehrdetsten Gruppen; Richtungs-Splits der Haltedauer stehen in `results/a19a_hold_summary.csv` bzw. im A19.A-Abschnitt von `reports/a19a_hold_context.md` (analyze_regime_atr --include-a30b-context).

### Haltedauer-Ausschnitt (gesamt, je Split)

| Split | n | KO n | ØHold | Median | KO-ØHold | Anteil >14h | Anteil >20h |
|---|---:|---:|---:|---:|---:|---:|---:|
| val | 64 | 12 | 10.3 | 8.5 | 8.2 | 0.312 | 0.000 |
| test | 80 | 12 | 10.1 | 9.0 | 8.9 | 0.275 | 0.000 |
| oot | 38 | 9 | 11.8 | 12.0 | 9.7 | 0.395 | 0.000 |

- Exit-Gruende test: `be_stop`=32, `close`=16, `eod`=1, `knockout`=12, `max_hold`=13, `mid_target`=6 (max_hold-Exits = direkt durch Cap 20h erzwungen).

## 4. Stichproben- & Risiko-Hinweis

- Kleine n: NVDA/V je Split liegen im ein-/zweistelligen Bereich (Legacy Test: NVDA n=12, V n=9). KO-Raten/ØHold sind Risiko-Linse und beschreibend - keine statistisch gesicherten Timing-Signale; Ticker ohne Trades (n=0) und fehlende Splits sind als Luecke markiert.
- Legacy A19-Kernzahlen bleiben unveraendert Referenz: NVDA Test Net -727 $, KO 7/12 = 58,3 %, Ø ATR-Pct KO 0,64 vs. Non-KO 0,41; V Test Net -494 $, KO 4/9 = 44,4 %, Ø ATR-Pct KO 0,70 vs. Non-KO 0,50.
- Serien-Zusammensetzung beachten: Legacy-v7b-Test = 6 Serien, A19.A-Test/Val = 8 Serien (ohne OOT-Ticker AAPL, inkl. DIA/JNJ/JPM) - Gesamt-Aggregate sind daher nicht 1:1 vergleichbar; massgeblich ist der Per-Ticker-Vergleich in Abschnitt 2.

## 5. Datenluecken (explizit, kein stiller Fallback)

- `rl_trader/runs/` lag in diesem Checkout vor Start nicht vor (`v7b_v6mid_1h`, `v7a_v6mid_1h`, `v7c_v6mid_1h`, `v6_mid_base` fehlen als Run-Ordner) - Legacy-Vergleich ueber A19-Report-Aggregate.
- v7c ohne `eval/` (A19-Befund). OOT-Widerspruch dokumentiert: `v7_variants_1h.md` fuehrt OOT fuer AAPL/NVDA/MSFT (v7b-Net +1125/-245/+2251 $), der A19-Report vermerkt 'OOT in v7b nur AAPL' - ohne Run-Ordner nicht aufloesbar; A19.A-OOT ist nur AAPL (OOT-Default).
- A30b deckt Hebel 20-50 ab; 80x-Horizonte werden extrapoliert/als Anker genutzt, nicht als gemessene 80x-Werte.

## 6. Reproduzierbarkeit & Zero-Touch

```bash
cd rl_trader && RL_DATA_ROOT=/tmp/opencode/a19a_data_root \
  python train_rl.py --env ko --profile ml4t --run-name a19a_v7b_1h \
    --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only --variant v7b \
    --lev-gate --gate-min-ko-atr 1.5 --gate-max-atr-pct 0.6 --gate-max-dist-atr 2.5 \
    --be-trigger-progress 0.33 --be-fee-cover-usd 30 --trail-atr 0.75 --max-hold-bars 20 \
    --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --iterations 100 \
    --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \
    --position-size 200 --trade-fee 10
cd rl_trader && RL_DATA_ROOT=/tmp/opencode/a19a_data_root \
  python eval_rl.py --run-name a19a_v7b_1h --splits val,test,oot
python rl_trader/experiments/20261213_a19a_rl_v7_a30b/make_a19a_report.py
python rl_trader/experiments/20261213_a19a_rl_v7_a30b/verify_checksums.py
cd rl_trader && python -m pytest -q
```

- Datenquelle isoliert: `ml4t_tol2` + `ml4t_opt/active` aus lokalem `prepareTraining_all_20261129_0729.zip` nach `/tmp/opencode/a19a_data_root` extrahiert (`raw_data` dorthin symlinkt, nur lesend genutzt).
- Ohne `--allow-run-overwrite` bricht ein zweiter Train-Lauf auf denselben Run-Namen ab (Overwrite-Guard der Core-CLI).
