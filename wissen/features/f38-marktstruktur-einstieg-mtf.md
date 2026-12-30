---
type: Feature
title: 'F38: Marktstruktur als Einstiegsbestätigung im übergeordneten Trend (SMA5/SMA10-Segmente + SMA38/SMA80, Multi-Timeframe, A49)'
description: 'Prüft die Hypothese, dass die Marktstruktur aus SMA5/SMA10-Cross-Segmenten (HH/HL/LH/LL) als Einstiegsbestätigung im übergeordneten SMA38/SMA80-Trend dient: Multi-Timeframe 1Hour→15Min/5Min mit kausalem HTF-Mapping nur abgeschlossener Bars, Long aus bearish-Pullback-Ende, Short symmetrisch, Exit-Gitter nur auf Validation, kausaler Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle, Baselines; ehrliches Urteil ohne neues RHCharting-Paket.'
status: umgesetzt
priority: hoch
---

# Ziel
Die Hypothese der Projektleitung prüfen: Die Marktstruktur aus
SMA5/SMA10-Segmenten ist kein Frühindikator, sondern eine
**Einstiegsbestätigung im übergeordneten Trend** (SMA38/SMA80). Long im
Aufwärtstrend, wenn die untergeordnete Struktur nach einem Abwärtssegment auf
HH/HL dreht (Pullback-Ende); Short symmetrisch. Hauptfokus Multi-Timeframe
1Hour-Trend auf 15Min/5Min-Einstiege, dazu Same-Timeframe-Kontrolle.

# Umfang
- **HTF-Mapping:** SMA38/SMA80 auf 1Hour, kausal nur mit abgeschlossenem
  HTF-Bar (Bar-Start + 1 h ≤ LTF-Bar-Close) auf LTF gemappt; Lücken: letzter
  abgeschlossener Zustand bleibt bis zum nächsten HTF-Bar gültig; Leak-Test.
- **LTF-Struktur:** identisch zur validierten A48-Logik (vier SMAs 5/10/38/80,
  Segmente zwischen SMA5/SMA10-Crosses mit Bestätigung am nächsten Cross,
  HH/LH/HL/LL/EQ, `switch_up`/`switch_down`); initiale Struktur ohne
  vorherigen Gegenwechsel zählt nicht als Einstieg.
- **Einstiegsregel:** Long = HTF up + `switch_up` aus bearish; Short = HTF down
  + `switch_down` aus bullish; kein Einstieg gegen HTF-Trend.
- **Exit-Gitter (nur Validation):** entgegengesetzter LTF-Switch, HTF-Wechsel,
  ATR-Stop (2×ATR), Max-Haltedauer (50), Kombinationen = 16 Kandidaten.
- **Backtest:** deterministisch, Close-Fills, 5+1 bps pro Positionswechsel,
  Splits 70/15/15 + OOT AAPL, Test/OOT einmalig; Baselines Buy & Hold, Flat,
  SMA38/80 same TF/HTF, Struktur allein, A48-Kombination (reine Signalregeln
  ohne ATR-/Zeit-Stops); Relevanzstatistik mit Tie-Gruppen-PR-AUC,
  Wilson-KI, bull/bär getrennt; Negativkontrolle (HTF-/Struktur-Labels
  geshuffelt/verschoben, Seeds 42/43/44) über alle vier Splits.
- **Kein neues Paket:** Export-Kriterium nicht erfüllt → RHCharting v2.0.0
  unverändert.

# Befunde (Lauf `results/run001`)
- **Gewählt auf Validation:** `exit_structure_opposite=False`,
  `exit_htf_change=False`, `max_hold_bars=None`, `atr_stop_mult=2.0`
  (Val +0,913 %, 39 Trades).
- **Relevanz (H=6, MTF):** n=447, Trefferquote 34,00 % (95%-KI 29,77–38,52 %)
  vs. Basis 30,34 %, Lift 1,121, PR-AUC 0,301; bull 29,47 %/Lift 0,976,
  bear 37,92 %/Lift 1,245 (Lifts, nicht PR-AUC); 15Min Lift 1,082, 5Min 1,157. Same-Timeframe-
  Kontrolle 29,67 %/Lift 0,979; Struktur allein 34,20 %/Lift 1,128;
  SMA-Cross same TF 24,95 %/Lift 0,823; HTF-Trendwechsel 29,03 %/Lift 0,957.
  Das 95%-KI schließt die Basisrate ein.
- **Backtest netto:** MTF Val +0,913 %/Test −0,412 %/OOT −5,275 % (Ø 1,9/2,2/
  11,5 Trades); Same-Timeframe-Kontrolle +0,114 %/+0,332 %/−5,514 %;
  Buy & Hold +1,479 %/+3,176 %/−1,003 %; SMA same TF +2,636 %/−0,261 %/
  +1,415 %; SMA HTF −4,202 %/−1,264 %/−7,424 %; Struktur allein +2,596 %/
  +0,636 %/−5,587 %; A48-Kombination +2,657 %/+0,196 %/−2,025 % (auf den 22
  LTF-Serien ohne 1Hour neu berechnet, daher anders als A48 auf 33 Serien:
  +1,871 %/−1,006 %/−5,267 %); Flat 0.
- **Negativkontrolle:** Kriterium ja Familie (HTF/Struktur): Flag nur wenn
  geshuffelt **und** verschoben Buy & Hold um 0,5 % schlagen **und**
  `max(shuffled, shifted) >= clean`; Δ control−clean je Split sowie Per-Seed-
  Details in `results.json`/Report. Gesamt-`ok=False` nur wegen `train`
  (Buy & Hold dort −5,83 %; geshuffelte Labels schlagen die Baseline),
  `val`/`test`/`oot` ok (`ok_evaluation_splits=True`), `train` nur Diagnose.
- **Urteil:** Hypothese **teilweise/nicht bestätigt** – Relevanz-Punktwert
  leicht über Basis (statistisch nicht abgesichert), **kein kausaler
  Netto-Vorteil über Val/Test/OOT**, kein neues RHCharting-Paket.

# Tests
- `tests/test_marktstruktur_einstieg_a49.py` (T49.01–T49.08): Segmente/
  Struktur/EQ-Kausalität, HTF-Mapping inkl. Leak-Test/Lücken, Einstiegsregel
  inkl. initialer Struktur/HTF-Cross, Exit-Varianten/Auswahl nur Val,
  Backtest-Mechanik/Mehrfach-Trade-Regression/ATR-Stop/Flips, Relevanz/Ties,
  Split-Guard/Leak-Test, Negativkontrolle.
- `tests/test_rl_marktstruktur_einstieg_a49.py` (T49.09–T49.10): Isolation,
  Overwrite-Guard, Snapshot, getrackte `config.json`/Manifest, Bestandsschutz
  A45–A48/RHCharting, Urteil/Report/Export-Regel, OKF.

# Abgrenzung
- Keine Änderung an A45–A48, RHCharting-Paketen oder `raw_data/`; keine
  Secrets, keine Rohdaten/Artefakte im Git, keine neuen Abhängigkeiten.
- Mapping ist strikt kausal (nur abgeschlossene 1Hour-Bars); LTF-Extrema sind
  bestätigungsbasiert und damit verzögert; PR-AUC binär (Ties gruppiert),
  Aussagekraft begrenzt; keine Profitabilitätsbehauptung.
- Reproduktion: `python3 rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/run_a49.py --out-dir rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/results/run001`

# Verweise
- Aufgabe: [/aufgaben/a49-marktstruktur-einstiegsbestaetigung-higher-timeframe.md](/aufgaben/a49-marktstruktur-einstiegsbestaetigung-higher-timeframe.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/README.md)
- Bericht: [a49_marktstruktur_einstieg_report.md](../../rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/results/reports/a49_marktstruktur_einstieg_report.md)
- Vorgänger: [F37](/features/f37-marktstruktur-sma38-80.md)
