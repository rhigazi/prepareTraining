# A49 – Marktstruktur als Einstiegsbestätigung im übergeordneten Trend (Multi-Timeframe)

Experiment-ID: `20261230_a49_marktstruktur_einstieg006`. Isolierte neue Mappe;
A45–A48, die RHCharting-Pakete (v2.0.0) und `raw_data/` bleiben byte-identisch
unverändert.

## Inhalt

- `einstieg.py`: isolierte Kopie der validierten A48-Kernlogik (vier SMAs
  5/10/38/80, SMA5/SMA10-Segmente mit Bestätigung am nächsten Cross,
  HH/HL/LH/LL/EQ, SMA38/80-Richtung, Relevanzstatistik mit Tie-Gruppen-PR-AUC,
  Target-Backtest) plus A49-Erweiterungen:
  - `map_htf_trend`: kausales Mapping des 1Hour-SMA38/80-Trends auf 5Min/15Min
    nur mit abgeschlossenem HTF-Bar (Bar-Start + 1 h ≤ LTF-Bar-Close); Lücken:
    letzter abgeschlossener HTF-Zustand bleibt bis zum nächsten gültig;
  - `structure_entry_signals`: Long nur bei HTF up + LTF `switch_up` aus
    vorherigem bearish, Short symmetrisch; kein Einstieg gegen den HTF-Trend
    und keiner aus initialer Struktur (0 → ±1);
  - `run_entry_backtest`: deterministischer Entry-/Exit-Backtest mit
    Exit-Optionen (entgegengesetzter LTF-Switch, HTF-Wechsel, ATR-Stop,
    Max-Haltedauer) und 5 bps Kommission + 1 bps Slippage pro Positionswechsel.
- `a49_experiment.py`: 33 CSVs, 22 LTF-Serien (11 Ticker × 15Min/5Min) mit
  1Hour als HTF; Splits 70/15/15 chronologisch + OOT AAPL; Exit-Gitter (16
  Kombinationen) nur auf `val`; Test/OOT einmalig; Baselines Buy & Hold, Flat,
  SMA38/80 same TF/HTF, Struktur allein, A48-Kombination; Relevanzstatistik,
  Negativkontrolle (HTF-/Struktur-Labels geshuffelt/verschoben, Seeds 42/43/44),
  Urteil/Report.
- `run_a49.py`: CLI-Reproduktion.
- `config.json`: **Snapshot der Defaults** (nur Parameter, keine Secrets,
  getrackt); wird nicht zur Laufzeit gelesen.
- `results/run001/`: `results.json`, `selected_params.json`, `comparison.csv`.
- `results/reports/a49_marktstruktur_einstieg_report.md`: vollständiger Bericht.
- `source_manifest.json`: SHA-256-Snapshot der Code-/Konfigdateien.

## Methode

1. **LTF-Struktur** (15Min/5Min): SMA5/SMA10-Segmente (SMA5>SMA10 → höchstes
   High; SMA5<SMA10 → tiefstes Low), Bestätigung erst am nächsten
   SMA5/SMA10-Cross; benachbarte Highs/Lows → HH/LH/EQ bzw. HL/LL/EQ;
   HH/HL = bullish, LH/LL = bearish (EQ/Mischung: Hysterese).
2. **HTF-Trend:** SMA38/SMA80 auf 1Hour; Mapping auf LTF nur mit abgeschlossenem
   1Hour-Bar; Same-Timeframe-Kontrollvariante nutzt SMA38/SMA80 derselben Serie.
3. **Einstieg:** Long = HTF up + `switch_up` von bearish auf bullish
   (Pullback-Ende); Short = HTF down + `switch_down` von bullish auf bearish.
   Kein Einstieg gegen den HTF-Trend, keine Einstiege ohne vorherigen
   Gegenwechsel.
4. **Exit-Gitter (nur Validation):** entgegengesetzter LTF-Switch (an/aus),
   HTF-Trendwechsel (an/aus), ATR-Stop (0/2×ATR), Max-Haltedauer (aus/50) =
   16 Kandidaten; Score = mittlere Netto-Rendite auf `val`, Tie: weniger Trades.
5. **Backtest/Baselines:** Close-Fills, 5+1 bps pro Positionswechsel; Baselines
   sind reine Signalregeln ohne zusätzliche ATR-/Zeit-Stops (Buy & Hold hält
   bis Split-Ende); Negativkontrolle prüft alle vier Splits.

## Ergebnisbericht (Lauf `results/run001`)

- **Gewählt auf Validation:** `exit_structure_opposite=False`,
  `exit_htf_change=False`, `max_hold_bars=None`, `atr_stop_mult=2.0`
  (Val-Rendite +0,913 %, 39 Trades, Ø MaxDD 1,90 %).
- **Mapping:** 44.000 von 44.000 LTF-Bars kausal mit abgeschlossenem
  1Hour-Bar gemappt (22 Serien).
- **Relevanz (H=6, kausal):** MTF-Einstieg n=447, Trefferquote 34,00 %
  (95%-KI 29,77–38,52 %) vs. Basis 30,34 %, Lift 1,121, PR-AUC 0,301;
  bull n=207 29,47 %/Lift 0,976, bear n=240 37,92 %/Lift 1,245.
  Same-Timeframe-Kontrolle n=391, 29,67 %, Lift 0,979. Struktur allein
  n=924, 34,20 %, Lift 1,128; SMA-Cross same TF 24,95 %, Lift 0,823;
  HTF-Trendwechsel 29,03 %, Lift 0,957. Je Timeframe MTF: 15Min n=227,
  31,72 %, Lift 1,082; 5Min n=220, 36,36 %, Lift 1,157. Das 95%-KI schließt
  die Basisrate ein → Relevanzvorteil statistisch nicht abgesichert.
- **Backtest netto (5+1 bps, MTF-Einstiegsbestätigung):** Val +0,913 %
  (Ø 1,9 Trades, Trefferquote 25,64 %, PF 1,89), Test −0,412 % (2,2,
  17,78 %, PF 0,59), OOT −5,275 % (11,5, 4,35 %, PF 0,19); je Timeframe
  15Min Val +2,638 %/Test −0,941 %/OOT −9,778 %, 5Min Val −0,812 %/
  Test +0,117 %/OOT −0,772 %. Same-Timeframe-Kontrolle +0,114 %/+0,332 %/
  −5,514 %. Buy & Hold +1,479 %/+3,176 %/−1,003 %; Flat 0/0/0; SMA same TF
  +2,636 %/−0,261 %/+1,415 %; SMA HTF −4,202 %/−1,264 %/−7,424 %; Struktur
  allein +2,596 %/+0,636 %/−5,587 %; A48-Kombination +2,657 %/+0,196 %/
  −2,025 %. Die A48-Kombinations-Baseline wird hier auf den **22 LTF-Serien**
  (15Min+5Min, ohne 1Hour) neu berechnet; deshalb weichen die Zahlen von A48
  ab (A48 auf 33 Serien inkl. 1Hour: +1,871 %/−1,006 %/−5,267 %).
- **Negativkontrolle:** Kriterium: systematischer Vorteil je Familie
  (HTF/Struktur) nur, wenn geshuffelt **und** verschoben die
  Buy-&-Hold-Baseline um die Toleranz (0,5 %) schlagen **und**
  `max(shuffled, shifted) >= clean`; je Split `ok` = kein Flag. Δ control−clean
  wird in `results.json` und im Report je Split ausgewiesen (negativ = Kontrolle
  schlechter als die saubere MTF-Regel); per-Seed-Details (mind.
  `mean_net_return`, `mean_trades`) stehen in `results.json` und im Report.
  **Gesamt-`ok=False`** über alle vier Splits, weil **nur `train`** geflaggt ist:
  dort ist Buy & Hold stark negativ (−5,83 %), sodass geshuffelte
  HTF-/Struktur-Labels die Baseline schlagen (saubere MTF −0,52 %, shuffled
  HTF +1,18 %, shuffled Struktur +0,49 %); `val`/`test`/`oot` sind jeweils ok
  (`ok_evaluation_splits=True`). `train` ist nur Diagnose, Bewertungssplits
  sind maßgeblich; kein systematischer Vorteil in den Bewertungssplits, das
  negative Urteil bleibt.
- **Urteil (ehrlich):** Hypothese **teilweise/nicht bestätigt** – die
  Punkt-Schätzung der Trefferquote liegt leicht über der Basisrate (Lift 1,121,
  95%-KI schließt Basis ein), aber es gibt **keinen kausalen Netto-Vorteil
  über Validation, Test und OOT** und die MTF-Regel schlägt Buy & Hold bzw.
  die Baselines nicht durchgängig. **Kein neues RHCharting-Paket**, v2.0.0
  unverändert.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/run_a49.py \
  --out-dir rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/results/run001
```

Laufzeit ca. 8–15 s CPU; Zielordner nur mit `--allow-overwrite` überschreiben.
Keine Anlageberatung, keine Profitabilitätsbehauptung.
