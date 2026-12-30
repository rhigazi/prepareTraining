# A47 – RSI-Divergenzen vor SMA(38/80)-Cross (isolierte Experimentmappe)

Experiment-ID: `20261230_a47_rsi_cross_filter003`. Vollständig isoliert: eigene
Code-Snapshots, keine Änderung an A45/A46, keine RHCharting-Interna, kein neues
RHCharting-Paket (v2.0.0 bleibt unverändert).

## Inhalt

- `rsi_divergence.py`: mitgeführter Snapshot der kausalen Divergenz-/SMA-Cross-
  Funktionen aus A46 (unverändert).
- `a47_cross_filter.py`: Cross-in-H-Fenster (`lead_before_cross`), kausale
  Cross-Features (SMA-Spread/ATR, Bars seit letztem Cross, letzte Cross-Richtung,
  RSI, Momentum), Ex-post- und kausaler Filter, bedingte Relevanzstatistik
  (Cross in H / kein Cross in H / alle / Basisrate; bull/bär, Golden/Death,
  richtungsgleich), deterministischer Backtest mit 5 bps Kommission + 1 bps
  Slippage pro Positionswechsel, Negative-Control-Bausteine.
- `a47_experiment.py`: Datenladen (33 CSVs), chronologische Splits 70/15/15 +
  OOT-Ticker AAPL, Split-Disziplin (Auswahl nur `val`), Parametergitter,
  Ex-post-/kausal getrennte Auswertung, Negativkontrolle, Urteil, Report.
- `run_a47.py`: CLI-Reproduktion.
- `config.json`: dokumentierte Default-Konfiguration (Seeds 42/43/44, H-Gitter
  5/10/20/30/50, Divergenz-Kandidaten, Regelgitter, Backtest-Kosten).
- `results/run001/`: `results.json`, `selected_params.json`, `comparison.csv`.
- `results/reports/a47_cross_filter_report.md`: vollständiger Bericht.
- `source_manifest.json`: SHA-256-Snapshot der Code-/Konfigdateien.

## Methodik (fest, dokumentiert)

- **Cross-/Lead-Definition:** SMA(38/80)-Cross kausal aus Bars ≤ `t`; für jedes
  Signal `t` ist `lead_before_cross = cross_index − t` (nächster Cross ≥ `t`).
  „Cross in H“ gilt nur für `0 < lead ≤ H` (`lead=0` und `lead=H+1` nicht).
- **Bedingte Statistik:** Ex-post-Gruppen über H ∈ {5, 10, 20, 30, 50}, gepoolt,
  je Timeframe und je Ticker, mit getrennten Gruppen `Cross in H`,
  `kein Cross in H`, `alle`, `Cross in H richtungsgleich`, `Golden`, `Death`,
  Basisrate (Bars ohne Signal); Kennzahlen n, Trefferquote, Basisrate, Lift,
  PR-AUC (innerhalb der Gruppe), bull/bär. Wendepunkt-Label wie A45/A46
  (`swing_high_low`, Evaluationshorizont 6 Bars).
- **Ex-post-Filter (Lookahead, Theorietest/obere Grenze):** Einstieg nur bei
  Divergenz, wenn tatsächlich ein Cross in H folgt.
- **Kausaler Filter (handelbar):** nur Bars ≤ `t`; Regelgitter
  `|SMA-Spread|/ATR ≤ {0.5, 1, 2, 4, ohne}`, `Bars seit letztem Cross ≤
  {10, 20, 50, ohne, H}`, richtungsbewusst (bull + Spread ≤ 0, bear − Spread ≥ 0).
  Auswahl der Divergenz-Parameter (5 Kombinationen: RSI14/lb10, RSI14/lb20, RSI14/lb100, RSI21/lb20, RSI28/lb20; SMA 38/80),
  H und Regel **ausschließlich auf Validation**; Test/OOT einmalige Bewertung.
- **Backtest-Rahmen (identisch für alle Verfahren):** Einstieg am Close der
  Signalbar, nur wenn flat; Ausstieg bei Gegensignal, Cross gegen Position,
  Haltedauer 10 Bars oder kausalem ATR-Stop (2×ATR zum Entry); Kosten
  5 bps + 1 bps Slippage pro Positionswechsel (Einstieg/Ausstieg).
  Baseline ohne Divergenz: RSI ≤ 30 long / ≥ 70 short (A45/A46-Referenz).
- **Negativkontrolle:** geshuffelte und um Lookback verschobene Divergenz-Labels
  (kausaler Filter), geshuffelte und um H verschobene Cross-Reihen (Ex-post),
  Seeds 42/43/44, systematischer Vorteil nur wenn beide Kontrollen Baseline
  schlagen und eine die saubere Variante erreicht.

## Ergebnisbericht (Lauf `results/run001`)

- **Gewählt auf Validation:** `rsi_period=14, lookback=100, sma_fast=38,
  sma_slow=80, H=30, max_abs_spread_atr=2.0, direction_aware=true`.
- **Bedingte Relevanz (ausgewähltes Setup, gepoolt alle 33 Serien, Ex-post):**
  - H=5: Cross in H n=16, Trefferquote 56,25 %, Lift 1,781 vs. alle Lift 1,952
    (Ratio 0,91) → keine Verbesserung.
  - H=10: n=22, 54,55 %, Lift 1,727 vs. 1,952 (Ratio 0,88) → keine Verbesserung.
  - H=20: n=35, 65,71 %, Lift 2,080 vs. 1,952 (Ratio 1,07).
  - H=30: n=57, 75,44 %, Lift 2,387 vs. 1,952 (Ratio 1,22); richtungsgleich
    n=27, 96,30 %, Lift 3,047.
  - H=50: n=164, 75,61 %, Lift 2,394 vs. 1,952 (Ratio 1,23).
  - Je Timeframe H=30 (gewähltes Setup rsi14/lb100): 15Min Lift 2,581 vs. 2,099;
    1Hour 2,205 vs. 2,005; 5Min 2,407 vs. 1,840 (Ticker-Details im Bericht).
- **Backtest netto (Mittel, Lauf `run001`):**

  | Methode | Val | Test | OOT |
  |---|---:|---:|---:|
  | Baseline (RSI 30/70) | −0,3498 % | −0,3398 % | +1,2315 % |
  | alle Divergenzen | −0,4580 % | +0,0726 % | +1,3575 % |
  | kausaler Filter (Gewinner) | +0,1292 % | −0,2005 % | −0,5720 % |
  | Ex-post Cross in H=30 (LOOKAHEAD) | −0,0928 % | +0,4930 % | +1,9587 % |
  | Ex-post kein Cross in H=30 (LOOKAHEAD) | −0,3261 % | −0,2175 % | −0,8882 % |

  Trades des kausalen Filters: 6 / 7 / 8 (Val/Test/OOT) – sehr kleine Stichprobe.
- **Negativkontrolle:** ok=True (kein systematischer Vorteil geshuffelt/verschoben).
- **Ehrliches Urteil:** Beschreibend teilweise Bestätigung (Cross-in-H erhöht
  bei H=20/30/50 den Lift, nicht bei H=5/10); der **kausale** Filter zeigt
  **keinen** belastbaren Netto-Vorteil über Validation, Test und OOT
  (Test/OOT negativ, schlägt weder Baseline noch alle Divergenzen durchgehend).
  **Die Hypothese ist als handelbare Regel nicht bestätigt; kein RHCharting-Paket
  v3.0.0, v2.0.0 bleibt unverändert.**

## Reproduktion

```bash
cd rl_trader/experiments/20261230_a47_rsi_cross_filter003
python3 run_a47.py --exp-dir . --out-dir results/run002  # run001 nur mit --allow-overwrite
# fokussierte Tests (aus Repo-Root):
python3 -m pytest tests/test_rsi_divergence_cross_filter_a47.py \
  tests/test_rl_rsi_divergence_cross_filter_a47.py -q
```

Hashes: Code-/Konfig-SHA-256 in `source_manifest.json`; Datenbasis 33 CSVs,
kombinierter SHA-256 `3884649ce99df621...` (vollständig in `results.json` unter
`data_manifest`). Laufzeit ca. 110 s (CPU).

## Grenzen

- Keine Profitabilitätsbehauptung; negative Befunde sind valide Ergebnisse.
- Kleine Stichprobe (11 Ticker × 3 Timeframes, OOT nur AAPL), ausgewählter
  kausaler Filter mit nur 6/7/8 Trades.
- Ex-post-Auswertung ist Lookahead und ausdrücklich nur Theorietest/obere Grenze.
- Keine Änderung an A45/A46-Ergebnissen, Rohdaten, RHCharting-Interna oder
  Paket v2.0.0; keine Secrets, keine Rohdaten/Artefakte im Git.
