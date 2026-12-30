---
type: Feature
title: 'F37: Marktstruktur (HH/HL/LH/LL) + SMA(38/80) — Konkordanz, Relevanz und kausaler Backtest (A48)'
description: 'Isolierte Prüfung der Kombination aus Marktstruktur-Regel (HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend, Musterwechsel vs. Bruch/CHoCH) und SMA(38/80): Konkordanz/Lead-Lag, Relevanzstatistik (kausal vs. Ex-post), kausaler Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle, klares Urteil ohne neues RHCharting-Paket.'
status: umgesetzt
priority: hoch
---

# Ziel
Die Forschungsfrage der Projektleitung prüfen: Ist die Kombination aus
Marktstruktur-Regel (Higher High/Higher Low = Aufwärtstrend, Lower Low/Lower
High = Abwärtstrend, Richtungswechsel bei Musterwechsel oder Bruch) und
SMA(38/80) eine bewährte Methode zur Richtungsbestimmung und lässt sie sich
netto gewinnbringend ausnutzen?

# Umfang
- **Isolierte Experimentmappe** `rl_trader/experiments/20261230_a48_marktstruktur_sma004/`
  mit `marktstruktur.py`, `a48_experiment.py`, `run_a48.py`, `config.json`,
  `README.md`, `source_manifest.json`, `results/`.
- **Struktur (kausal):** Swing-High/Low über Fenster `k` links/rechts (Default
  5, Gitter {2,3,5,10}; Bestätigung erst bei `i+k`; eindeutige Extrema, keine
  Gleichstände); HH/HL/LH/LL; Wechsel `pattern` (Musterwechsel) und `break`
  (Bruch des letzten bestätigten Swing-Hochs/-Tiefs, BOS/CHoCH) getrennt;
  `causal=False` nur als Ex-post-Lookahead-Obergrenze markiert.
- **SMA(38/80):** kausal (Lage, Golden/Death-Cross, Spread %/ATR, Validierung
  `sma_fast < sma_slow`).
- **Kombination:** Konkordanzquote/Widersprüche, Lead/Lag in Bars je
  Timeframe/Ticker, Vergleich Struktur allein vs. SMA allein vs. Kombination.
- **Relevanzstatistik:** Richtungswechsel-Signale vs. `swing_high_low`-Labels
  (H=6), Trefferquote/Basisrate/Lift/PR-AUC mit Wilson-95%-KI, getrennt
  kausal/Ex-post und bull/bär.
- **Backtest:** Ziel-Position am Close, Long/Short/Flat, 5 bps Kommission +
  1 bps Slippage pro Positionswechsel, optionale ATR-Stop-/Haltedauer-Parameter,
  Splits 70/15/15 + OOT-Ticker AAPL, Auswahl nur auf Validation, Test/OOT
  einmalig, Negativkontrolle (geshuffelt/verschoben, Seeds 42/43/44).
- **Status/Export:** Kein neues RHCharting-Paket; v2.0.0 bleibt unverändert.

# Befunde (Lauf `results/run001`)
- **Gewählt auf Validation:** `swing_k=2`, `mode=pattern`,
  `max_hold_bars=None`, `atr_stop_mult=0.0`.
- **Konkordanz (kausal):** 58,05 % Übereinstimmung (36.313 von 62.551
  beidseitig gerichteten Bars), 41,95 % Widerspruch; 15Min 59,13 %, 1Hour
  57,20 %, 5Min 57,80 %. Lead Struktur vor SMA im Mittel ~24,6 Bars (up) /
  ~24,8 (down), SMA vor Struktur ~22,0 Bars.
- **Relevanz (H=6, kausal):** Kombination `pattern` n=1.243, Trefferquote
  27,03 % (95%-KI 24,64–29,57 %) vs. Basisrate 31,83 %, Lift 0,849, PR-AUC
  0,314; Struktur `pattern` Lift 0,823; SMA-Cross Lift 0,857; Bruch-Varianten
  Lift 0,46–0,47. Ex-post-Struktur `pattern` (Lookahead) 26,67 % / Lift 0,847
  – keine Verbesserung. Keine Methode schlägt die Basisrate.
- **Backtest netto (5+1 bps):** Kombination `pattern` Val +1,571 % (8,5 Ø
  Trades)/Test −2,148 % (8,7)/OOT −7,764 % (53,0); Struktur `pattern`
  +1,085 %/−3,096 %/−6,172 %; SMA +1,869 %/−1,251 %/−9,856 %; Buy & Hold
  +0,097 %/+1,905 %/+11,969 %; Flat 0/0/0; Bruch-Kombination
  +0,606 %/+0,304 %/−12,721 %.
- **Negativkontrolle:** ok=True (kein systematischer Vorteil).
- **Urteil:** (a) Als Methode zur Richtungsbestimmung **nicht belastbar
  bestätigt** (mehrheitlich konkordant, aber Relevanzlift < 1, keine Stabilität
  über Timeframes); (b) **nicht netto gewinnbringend nutzbar** über Validation,
  Test und OOT. **Kein neues RHCharting-Paket.**

# Tests
- `tests/test_marktstruktur_sma_a48.py` (T48.01–T48.08, 8 passed): Swing-/
  Struktur-Fixtures, SMA-Kausalität, Konkordanz/Lead-Lag exakt, Relevanzstatistik
  exakt, Backtest-Kosten/Trades/Max-DD/Flip/ATR-Stop/Haltedauer, Leak-Test,
  Split-Guard, Negativkontrolle.
- `tests/test_rl_marktstruktur_sma_a48.py` (T48.09–T48.10, 2 passed): Isolation,
  Overwrite-Guard, Snapshot, Bestandsschutz A45–A47/RHCharting (byte-identisch),
  Urteil/Report/Export-Regel.

# Abgrenzung
- Keine Änderung an A45–A47, Rohdaten oder RHCharting-Paketen v1/v2; keine
  Secrets, keine neuen Abhängigkeiten, keine Rohdaten/Artefakte im Git.
- Struktur ist bestätigungsbasiert und verzögert; Ex-post-Werte sind klar als
  Lookahead-Obergrenze markiert. Keine Profitabilitätsbehauptung; negatives
  Ergebnis ist valides Ergebnis.
- Reproduktion: `python3 rl_trader/experiments/20261230_a48_marktstruktur_sma004/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/run001`
  (ca. 46 s CPU; Zielordner nur mit `--allow-overwrite` überschreiben).

# Verweise
- Aufgabe: [/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md](/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a48_marktstruktur_sma004/README.md)
- Bericht: [a48_marktstruktur_sma_report.md](../../rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/reports/a48_marktstruktur_sma_report.md)
- Vorgänger: [F36](/features/f36-rsi-divergenzen-vor-sma-cross.md), [F35](/features/f35-rsi-divergenzen-grosses-training-parameter-rhcharting.md)
