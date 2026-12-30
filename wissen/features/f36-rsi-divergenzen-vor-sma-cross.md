---
type: Feature
title: 'F36: RSI-Divergenzen vor SMA(38/80)-Cross — bedingte Relevanz, Ex-post- vs. kausaler Backtest (A47)'
description: 'Gezielter isolierter Backtest der Hypothese, dass nur RSI-Divergenzen vor einem SMA(38/80)-Cross aussagekräftig sind: Cross-in-H-Statistik über H 5/10/20/30/50, Ex-post-Filter (Lookahead) vs. kausaler Schwellenfilter, Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle, ehrliches Urteil ohne v3-Paket.'
status: umgesetzt
priority: hoch
---

# Ziel
Die Hypothese der Projektleitung gezielt backtesten: Nur RSI-Divergenzen, die vor
einem SMA(38/80)-Cross auftreten, sind als Umkehrpunkte aussagekräftig. Die
bedingte Relevanz (Cross in H vs. kein Cross in H vs. alle vs. Basisrate) und
zwei getrennt ausgewiesene Backtests (Ex-post-Lookahead als obere Grenze,
kausaler Filter nur aus Bars ≤ t) werden über alle 33 CSVs geprüft; kein
Lookahead im handelbaren Teil, keine Optimierung auf Test/OOT.

# Umfang
- **Isolierte Experimentmappe** `rl_trader/experiments/20261230_a47_rsi_cross_filter003/`
  mit `a47_cross_filter.py`, `a47_experiment.py`, `run_a47.py`, `config.json`,
  `README.md`, `rsi_divergence.py`-Snapshot, `source_manifest.json`, `results/`.
- **Cross-/Lead-Definition:** Kausale SMA(38/80)-Crosses; `lead_before_cross =
  cross_index − signal_index`; Cross in H nur für `0 < lead ≤ H` (lead 0 und
  H+1 ausgeschlossen). H-Gitter {5, 10, 20, 30, 50}, SMA-Parameter validiert und
  konfigurierbar.
- **Bedingte Relevanzstatistik:** Gruppen Cross in H, kein Cross in H, alle,
  richtungsgleich, Golden/Death, Basisrate (Bars ohne Signal); n, Trefferquote,
  Basisrate, Lift, PR-AUC, bull/bär; gepoolt, je Timeframe und je Ticker.
- **Ex-post-Filter (LOOKAHEAD, Theorietest):** Einstieg nur bei tatsächlichem
  Cross in H; ausdrücklich nicht handelbar.
- **Kausaler Filter (handelbar):** Nur Bars ≤ t; Regelgitter `|SMA-Spread|/ATR`,
  Bars seit letztem Cross, Cross-Richtung, H als Bars-seit-Cross-Grenze;
  Divergenz-Parameter (5 Kombinationen: RSI14/lb10, RSI14/lb20, RSI14/lb100, RSI21/lb20, RSI28/lb20; SMA 38/80), H und Regel
  ausschließlich auf Validation gewählt; Test/OOT einmalig bewertet.
- **Backtest-Rahmen:** Identisch für alle Verfahren; Einstieg am Close der
  Signalbar (nur wenn flat), Ausstieg bei Gegensignal, Cross gegen Position,
  Haltedauer 10 Bars oder kausalem ATR-Stop (2×ATR); Kosten 5 bps Kommission +
  1 bps Slippage pro Positionswechsel; Baseline RSI ≤ 30/≥ 70 (A45/A46-Referenz).
- **Negativkontrolle:** Geshuffelte/um Lookback verschobene Divergenz-Labels und
  geshuffelte/um H verschobene Cross-Reihen (Seeds 42/43/44).
- **Status/Export:** Kein neues RHCharting-Paket; v2.0.0 bleibt unverändert.

# Befunde (Lauf `results/run001`)
- **Gewählt auf Validation:** `rsi_period=14, lookback=100, sma_fast=38,
  sma_slow=80, H=30, max_abs_spread_atr=2.0, direction_aware=true`.
- **Bedingte Statistik (Ex-post, ausgewähltes Setup):** H=5 n=16, Treffer 56,25 %,
  Lift 1,781 vs. alle 1,952 (Ratio 0,91); H=10 n=22, 54,55 %, 1,727 vs. 1,952
  (0,88); H=20 n=35, 65,71 %, 2,080 vs. 1,952 (1,07); H=30 n=57, 75,44 %, 2,387
  vs. 1,952 (1,22), richtungsgleich n=27, 96,30 %, Lift 3,047; H=50 n=164,
  75,61 %, 2,394 vs. 1,952 (1,23). Je Timeframe H=30 (gewähltes Setup rsi14/lb100): 15Min 2,581 vs. 2,099;
  1Hour 2,205 vs. 2,005; 5Min 2,407 vs. 1,840 (Ticker im Bericht).
- **Backtest netto (Mittel Val/Test/OOT):** Baseline −0,350 %/−0,340 %/+1,232 %;
  alle Divergenzen −0,458 %/+0,073 %/+1,357 %; kausaler Filter **+0,129 %/−0,200 %
  /−0,572 %** (6/7/8 Trades); Ex-post Cross in H (LOOKAHEAD, obere Grenze)
  −0,093 %/+0,493 %/+1,959 %; Ex-post kein Cross in H −0,326 %/−0,218 %/−0,888 %.
- **Negativkontrolle:** ok=True; kein systematischer Vorteil.
- **Urteil:** Hypothese beschreibend teilweise (Lift-Gewinn erst H=20/30/50,
  nicht H=5/10); Ex-post obere Grenze schlägt alle Divergenzen in allen Splits,
  aber der kausale Filter liefert **keinen** Netto-Vorteil über Validation, Test
  und OOT (kleine Stichprobe 6/7/8 Trades). **Als handelbare Regel nicht
  bestätigt; kein RHCharting-Paket v3.0.0.**

# Tests
- `tests/test_rsi_divergence_cross_filter_a47.py` (T47.01–T47.08, 9 passed):
  Lead-/Cross-in-H-Grenzfälle, kausale Cross-Bestimmung/SMA-Validierung,
  exakte bedingte Statistik (Lift/PR-AUC/Basisrate), H-Gitter/Parameterwirkung,
  exakte Backtest-Netto-Returns/Trades/Max-DD/Kosten, Ex-post-vs-kausal-Leak-Test,
  Split-Disziplin, Negativkontrolle.
- `tests/test_rl_rsi_divergence_cross_filter_a47.py` (T47.09–T47.10, 4 passed):
  Isolation/Overwrite-Guard/Snapshot/A45-A46-Bestandsschutz, Mini-End-to-End-Lauf
  mit 33-Format-Fixture, Bericht/CSV/Urteil, OKF-Check, kein v3-Paket.

# Abgrenzung
- Keine Änderung an A45/A46-Ergebnissen, Rohdaten oder RHCharting-Paketen v1/v2;
  keine RHCharting-Interna, keine Secrets, keine neuen Abhängigkeiten.
- Kleine Stichprobe (11 Ticker × 3 Timeframes, OOT nur AAPL), keine
  Profitabilitätsbehauptung; negative Befunde sind valide Ergebnisse.
- Reproduktion: `cd rl_trader/experiments/20261230_a47_rsi_cross_filter003 &&
  python3 run_a47.py --exp-dir . --out-dir results/run002` (frischer Ordner; `run001` nur mit `--allow-overwrite`).

# Verweise
- Aufgabe: [/aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md](/aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a47_rsi_cross_filter003/README.md)
- Bericht: [a47_cross_filter_report.md](../../rl_trader/experiments/20261230_a47_rsi_cross_filter003/results/reports/a47_cross_filter_report.md)
- Vorgänger: [F35](/features/f35-rsi-divergenzen-grosses-training-parameter-rhcharting.md), [F34](/features/f34-rsi-divergenzen-umkehrpunkte.md)
