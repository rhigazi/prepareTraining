---
type: Feature
title: 'F37: Marktstruktur (SMA5/SMA10-Segmente) + SMA(38/80) — Konkordanz, Relevanz und kausaler Backtest (A48, Methoden-Korrektur)'
description: 'Korrigierte Prüfung der Kombination aus Marktstruktur-Regel (SMA5/SMA10-Segmente: lokales High = höchstes High bei SMA5>SMA10, lokales Low = tiefstes Low bei SMA5<SMA10, Bestätigung am nächsten Cross; HH/HL/LH/LL) und SMA(38/80)-Richtung: Konkordanz/Abstände, Relevanzstatistik (kausal vs. Ex-post, bull/bär), kausaler Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle alle vier Splits, klares Urteil ohne neues RHCharting-Paket.'
status: umgesetzt
priority: hoch
---

# Ziel
Die Forschungsfrage der Projektleitung prüfen: Ist die Kombination aus
Marktstruktur-Regel (HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend) und
SMA(38/80) eine bewährte Methode zur Richtungsbestimmung und lässt sie sich
netto gewinnbringend ausnutzen?

**Methoden-Korrektur (Projektleitung, Chat 2026-12-30, bestätigt):** Die
ursprüngliche A48-Umsetzung in `..._sma004/` nutzte Fenster-Extrema mit `k`
Bars links/rechts und war nicht die gemeinte Methode. Sie bleibt als überholte
Historie unverändert; Ergebnisgrundlage ist die neue isolierte Mappe
`rl_trader/experiments/20261230_a48_marktstruktur_sma005/`.

# Umfang (korrigierte Methode)
- **Vier SMAs auf Close:** SMA5, SMA10, SMA38, SMA80 (`2 <= 5 < 10 < 38 < 80 <= 200`
  validiert); initiale SMA-Gleichheit (0) und Gleichheit im Verlauf erzeugen
  keinen Pseudo-Cross.
- **Segmente zwischen SMA5/SMA10-Crossovers:** SMA5>SMA10 → lokales High =
  höchstes High der Kerzen im Segment; SMA5<SMA10 → lokales Low = tiefstes Low;
  Bestätigung erst am nächsten SMA5/SMA10-Cross (Bestätigungsbar = Cross-Bar,
  kausal). `causal=False` ist nur Ex-post-Lookahead-Obergrenze; Segmentlänge 1
  wird korrekt am Folge-Cross bestätigt.
- **Struktur:** benachbarte bestätigte Highs → HH/LH/EQ, benachbarte Lows →
  HL/LL/EQ; HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend; EQ/Mischung hält die
  vorherige Richtung (Hysterese); EQ relative Toleranz 1e-12.
- **Richtung:** ausschließlich SMA38/SMA80 (`>` up, `<` down, Cross = Wechsel),
  keine zusätzliche Preis-/Struktur-Bedingung; Struktur dient als Vergleich.
- **Konkordanz/Abstände:** Übereinstimmungsquote/Widersprüche; Abstände sind
  nicht vorzeichenbehaftet und asymmetrisch (Bars ab t bis zum nächsten
  gleichgerichteten Gegenereignis, max. 50 Bars). Daraus wird keine
  Vorlauf-/Nachlauf- oder Frühindikator-Aussage abgeleitet.
- **Relevanzstatistik:** Richtungswechsel-Signale vs. `swing_high_low`-Labels
  (H=6), Trefferquote/Basisrate/Lift/PR-AUC, bull/bär getrennt (inkl. Lift und
  PR-AUC je Richtung), Wilson-95%-KI, vollständiges Zukunftsfenster `i+h<n`,
  kausal vs. Ex-post getrennt, Basis-Rohzähler, je Timeframe/Ticker.
  PR-AUC nutzt einen binären Score `|signal|` (0/1; Ties gruppiert) und ist
  nach `n_bars_evaluated` gewichtet – als Aussagekraft-Limitation dokumentiert.
- **Backtest:** Ziel-Position am Close, Long/Short/Flat, 5 bps Kommission +
  1 bps Slippage pro Positionswechsel, ATR je Gesamtserie berechnet und in den
  Split geslict, Exit-Gitter (Haltedauer/ATR-Stop) nur auf Validation gewählt;
  Splits 70/15/15 + OOT AAPL; Test/OOT einmalig; Profit-Faktor (Mittel über
  definierte Serien-PFs) in Report/`comparison.csv`; Negativkontrolle
  geshuffelt/verschoben (Seeds 42/43/44, `ok` über alle vier Splits
  train/val/test/oot); Export-Kriterium netto positiv über alle Splits,
  besser als Struktur/SMA allein, Buy & Hold und Flat, Negativkontrolle bestanden.
- **Status/Export:** Kein neues RHCharting-Paket; v2.0.0 bleibt unverändert.
  `config.json` ist ein getrackter Snapshot der Defaults und wird nicht zur
  Laufzeit gelesen.

# Befunde (Lauf `sma005/results/run001`)
- **Gewählt auf Validation:** `max_hold_bars=None`, `atr_stop_mult=0.0`.
- **Konkordanz (kausal):** 70,76 % Übereinstimmung (44.260 von 62.546
  beidseitig gerichteten Bars), 29,24 % Widerspruch; 15Min 70,91 %, 1Hour
  70,66 %, 5Min 70,72 %. Abstände (nicht vorzeichenbehaftet, >=0): Struktur→
  SMA38/80 Ø 17,92 Bars (up, n=284) / 17,61 (down, n=301); SMA38/80→Struktur
  Ø 20,39 Bars (n=393). Keine Vorlauf-/Frühindikator-Aussage daraus.
- **Relevanz (H=6, kausal):** Kombination n=574, Trefferquote 30,66 %
  (95%-KI 27,03–34,55 %) vs. Basisrate 31,76 %, Lift 0,965, PR-AUC 0,315;
  bull n=315 Treffer 33,65 %/Basis 31,70 %/Lift 1,061/PR-AUC 0,315;
  bear n=259 Treffer 27,03 %/Basis 31,83 %/Lift 0,849/PR-AUC 0,315.
  Struktur allein n=1.361, 34,17 %, Lift 1,076 (bull 1,042/bear 1,110),
  PR-AUC 0,315; SMA38/80-Cross n=844, 27,25 %, Lift 0,858 (bull 0,896/bear
  0,818), PR-AUC 0,315; Ex-post-Struktur `causal=False` (Lookahead) 44,50 %,
  Lift 1,420 (bull 1,353/bear 1,487), PR-AUC 0,317. Je Timeframe (Kombination):
  15Min Lift 1,000 (PR-AUC 0,291), 1Hour 0,943 (0,344), 5Min 0,961 (0,311).
  Je Ticker über Basis: JPM 1,088, SPCX 1,087, NVDA 1,044, DIA 1,020; andere
  0,821–0,999.
- **Backtest netto (5+1 bps):** Kombination Val +1,871 % (5,3 Ø Trades,
  Treffer 47,80 %, PF 2,90)/Test −1,006 % (5,5, 35,54 %, PF 1,34)/OOT −5,267 %
  (34,3, 36,89 %, PF 0,84); Struktur allein +1,742 %/−0,704 %/+0,248 %
  (PF 2,65/2,92/0,93); SMA38/80 allein +1,869 %/−1,251 %/−9,856 %;
  Buy & Hold +0,097 %/+1,905 %/+11,969 %; Flat 0/0/0.
- **Negativkontrolle:** ok=True über alle vier Splits (train/val/test/oot);
  kein systematischer Vorteil.
- **Urteil:** (a) **teilweise/nicht bestätigt:** hohe Konkordanz, aber die
  Kombination trifft Richtungswechsel nicht besser als die Basisrate
  (Lift 0,965 < 1); Struktur allein knapp darüber (1,076), nicht durchgängig
  robust. (b) **nein – kein kausaler Netto-Vorteil über Validation, Test und
  OOT**. **Kein neues RHCharting-Paket.**

# Tests
- `tests/test_marktstruktur_sma_a48.py` (T48.01–T48.08, 8 passed): SMA5/SMA10-
  Segmente/Extrema/Cross-Bestätigung und Kausalität inkl. initialer Gleichheit,
  Gleichheit im Verlauf und Segmentlänge 1; Struktur HH/HL/LH/LL/EQ inkl.
  Ex-post-Abgrenzung; SMA38/80-Richtung/Cross/Validierung; Konkordanz/Abstände;
  Relevanzstatistik inkl. bull/bär, Tie-PR-AUC/Rohzähler; Backtest inkl.
  Mehrfach-Trade-Regression und ATR-Durchreichung; Leak-Test/Split-Guard;
  Negativkontrolle.
- `tests/test_rl_marktstruktur_sma_a48.py` (T48.09–T48.10, 2 passed): Isolation,
  Overwrite-Guard, Snapshot, getrackte `config.json`/Manifest, Bestandsschutz
  A45–A47/RHCharting (inkl. `turning_point_baseline_opt`)/sma004 (byte-identisch),
  Urteil/Report/Export-Regel, OKF.

# Abgrenzung
- Keine Änderung an A45–A47, RHCharting-Paketen v1/v2 oder am überholten Lauf
  `..._sma004/`; keine Secrets, keine neuen Abhängigkeiten, keine Rohdaten/
  Artefakte im Git.
- Segment-Extrema sind bestätigungsbasiert und verzögert; Ex-post-Werte sind
  Lookahead-Obergrenze. Abstandsmaße asymmetrisch/nicht vorzeichenbehaftet;
  ATR-Stop-Fill exakt zum Stop-Preis (keine Gaps/Slippage darüber hinaus).
- Keine Profitabilitätsbehauptung; negatives Ergebnis ist valides Ergebnis.
- Reproduktion: `python3 rl_trader/experiments/20261230_a48_marktstruktur_sma005/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma005/results/run001`
  (ca. 15–45 s CPU; Zielordner nur mit `--allow-overwrite` überschreiben).

# Verweise
- Aufgabe: [/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md](/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md)
- Experiment: [README](../../rl_trader/experiments/20261230_a48_marktstruktur_sma005/README.md)
- Bericht: [a48_marktstruktur_sma_report.md](../../rl_trader/experiments/20261230_a48_marktstruktur_sma005/results/reports/a48_marktstruktur_sma_report.md)
- Vorgänger: [F36](/features/f36-rsi-divergenzen-vor-sma-cross.md), [F35](/features/f35-rsi-divergenzen-grosses-training-parameter-rhcharting.md)
