# A48 – Marktstruktur (SMA5/SMA10-Segmente) + SMA(38/80) (Methoden-Korrektur, isolierte Mappe)

Experiment-ID: `20261230_a48_marktstruktur_sma005`. Diese Mappe setzt die von der
Projektleitung verbindlich korrigierte Methode um und ersetzt die überholte
Mappe `20261230_a48_marktstruktur_sma004/` (bleibt unverändert als Historie).
A45–A47 und RHCharting v2.0.0 bleiben byte-identisch.

## Inhalt

- `marktstruktur.py`: kausaler Kontext der vier SMAs (5/10/38/80), Segmente
  zwischen SMA5/SMA10-Crossovers, Segment-Extrema (SMA5>SMA10 → höchstes High,
  SMA5<SMA10 → tiefstes Low), Bestätigung erst am nächsten SMA5/SMA10-Cross,
  Struktur-Klassifikation (HH/LH/EQ, HL/LL/EQ), kausale und Ex-post-Variante,
  SMA38/80-Richtung + Cross + Spread, Konkordanz/Lead-Lag, Relevanzstatistik
  (`swing_high_low`-Labels, Tie-Gruppen-PR-AUC, Wilson-KI, vollständiges
  Zukunftsfenster), deterministischer Backtest mit 5+1 bps pro Positionswechsel,
  optionale ATR-Stop-/Haltedauer-Parameter.
- `a48_experiment.py`: 33 CSVs, chronologische Splits 70/15/15 + OOT-Ticker AAPL,
  Exit-Auswahl nur auf `val`, einmalige Test/OOT-Bewertung, Negativkontrolle
  (geshuffelt/verschoben, Seeds 42/43/44), Urteil und Report.
- `run_a48.py`: CLI-Reproduktion.
- `config.json`: **Snapshot der Defaults** (SMAs 5/10/38/80, Exit-Gitter),
  getrackt zur Dokumentation; wird **nicht zur Laufzeit gelesen** (die
  wirksamen Defaults stehen in `marktstruktur.py`/`a48_experiment.py` und im
  Lauf in `results.json`/`selected_params.json`).
- `results/run001/`: `results.json`, `selected_params.json`, `comparison.csv`.
- `results/reports/a48_marktstruktur_sma_report.md`: vollständiger Bericht.
- `source_manifest.json`: SHA-256-Snapshot der Code-/Konfigdateien (wird bei
  jedem Lauf automatisch geschrieben).

## Verbindliche Methode

1. Vier SMAs auf Close: SMA5, SMA10, SMA38, SMA80 (`5 < 10 < 38 < 80` validiert).
2. Segmente zwischen SMA5/SMA10-Crosses:
   - SMA5 > SMA10 (Golden bis Death): lokales High = höchstes High der Kerzen
     im Segment.
   - SMA5 < SMA10 (Death bis Golden): lokales Low = tiefstes Low der Kerzen
     im Segment.
3. Ein Segment-Extrem ist kausal erst am nächsten SMA5/SMA10-Cross bestätigt
   (Bestätigungsbar = Cross-Bar); vorher ist es unbekannt. `causal=False` ist
   nur die Ex-post-Lookahead-Obergrenze.
4. Struktur: benachbarte bestätigte Highs → HH/LH/EQ, benachbarte Lows →
   HL/LL/EQ; HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend; bei EQ/Mischung bleibt
   die vorherige Richtung (Hysterese, EQ-Toleranz relativ 1e-12).
5. Richtung bestimmt ausschließlich SMA38/SMA80 (`>` up, `<` down, Cross =
   Wechsel); keine zusätzliche Preis-/Struktur-Bedingung. Struktur ist
   Vergleich; aus den Abstandsmaßen wird keine Vorlauf-/Frühindikator-Aussage
   abgeleitet.
6. Daten/Backtest unverändert: 33 CSVs, Splits 70/15/15 + OOT AAPL, 5 bps
   Kommission + 1 bps Slippage pro Positionswechsel, Auswahl nur Validation,
   Test/OOT einmalig, Negativkontrolle, keine Profitabilitätsbehauptung.

## Ergebnisbericht (Lauf `results/run001`)

- **Gewählt auf Validation:** `max_hold_bars=None`, `atr_stop_mult=0.0`.
- **Konkordanz (kausal):** 70,76 % Übereinstimmung (44.260 von 62.546 beidseitig
  gerichteten Bars), 29,24 % Widerspruch; 15Min 70,91 %, 1Hour 70,66 %, 5Min
  70,72 %. Abstände (nicht vorzeichenbehaftet, jeweils Bars bis zum nächsten
  gleichgerichteten Gegenereignis ab t, max. 50 Bars): Struktur→SMA38/80
  Ø 17,92 (up, n=284) / 17,61 (down, n=301); SMA38/80→Struktur Ø 20,39
  (n=393). **Beide Maße sind asymmetrisch und >= 0; daraus ist keine
  Vorlauf-/Nachlauf- oder Frühindikator-Aussage ableitbar.**
- **Relevanzstatistik (kausal, H=6):** Kombination n=574, Trefferquote 30,66 %
  (95%-KI 27,03–34,55 %) vs. Basisrate 31,76 %, Lift 0,965, PR-AUC 0,315;
  bull n=315 Treffer 33,65 % / Basis 31,70 % / Lift 1,061 / PR-AUC 0,315;
  bear n=259 Treffer 27,03 % / Basis 31,83 % / Lift 0,849 / PR-AUC 0,315.
  Struktur allein n=1.361, 34,17 %, Lift 1,076 (bull 1,042 / bear 1,110),
  PR-AUC 0,315; SMA38/80-Cross n=844, 27,25 %, Lift 0,858 (bull 0,896 /
  bear 0,818), PR-AUC 0,315; Ex-post-Struktur `causal=False` (Lookahead)
  44,50 %, Lift 1,420 (bull 1,353 / bear 1,487), PR-AUC 0,317. Je Timeframe
  (Kombination): 15Min Lift 1,000 (PR-AUC 0,291), 1Hour 0,943 (0,344), 5Min
  0,961 (0,311). Je Ticker leicht über Basis: JPM 1,088, SPCX 1,087, NVDA
  1,044, DIA 1,020; andere 0,821–0,999 (Tabelle im Report).
- **Backtest netto (5+1 bps):** Kombination Val +1,871 % (Ø 5,3 Trades,
  Trefferquote 47,80 %, PF 2,90), Test −1,006 % (5,5, 35,54 %, PF 1,34),
  OOT −5,267 % (34,3, 36,89 %, PF 0,84). Struktur allein Val +1,742 % /
  Test −0,704 % / OOT +0,248 % (PF 2,65 / 2,92 / 0,93); SMA38/80 allein
  +1,869 % / −1,251 % / −9,856 %; Buy & Hold +0,097 % / +1,905 % / +11,969 %;
  Flat 0/0/0. **Kein kausaler Netto-Vorteil über alle Splits.** Profit-Faktor
  ist das Mittel über definierte Serien-PFs (nur Serien mit Trades und
  Verlusten; Spalte `mean_profit_factor` auch in `comparison.csv`).
- **Negativkontrolle:** ok=True über alle vier Splits (train/val/test/oot;
  kein systematischer Vorteil; geshuffelte Kontrollen deutlich negativ auch
  OOT, verschobene ohne durchgängigen Vorteil).
- **Urteil:** (a) **teilweise/nicht bestätigt:** hohe Konkordanz, aber die
  Kombination trifft Richtungswechsel nicht besser als die Basisrate
  (Lift 0,965 < 1); Struktur allein bleibt nur knapp darüber (1,076), nicht
  durchgängig robust; (b) **nein – kein kausaler Netto-Vorteil über Validation,
  Test und OOT**; **kein neues RHCharting-Paket**, v2.0.0 unverändert.
- **Annahmen/Limitationen:** Segment-Extrema sind erst am Cross bestätigt und
  verzögert; initiale SMA-Gleichheit (0) und Gleichheit im Verlauf erzeugen
  keinen Pseudo-Cross; Segmentlänge 1 wird korrekt am Folge-Cross bestätigt;
  Ex-post ist Lookahead-Obergrenze; EQ-Toleranz 1e-12/Hysterese; Abstandsmaße
  asymmetrisch/nicht vorzeichenbehaftet (nächstes gleichgerichtetes
  Gegenereignis, max. 50 Bars); ATR einmal je Gesamtserie und je Split
  geslict; ATR-Stop-Fill exakt zum Stop-Preis, keine Gaps/Slippage darüber
  hinaus; PR-AUC mit binärem Score `|signal|` (0/1) statt kontinuierlicher
  Stärke (Ties gruppiert, Aggregat nach `n_bars_evaluated` gewichtet) – nur
  eingeschränkt aussagekräftig.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a48_marktstruktur_sma005/run_a48.py \
  --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma005/results/run001
```

Der Lauf dauert ca. 30–45 s CPU. Vorhandenes Zielverzeichnis nur mit
`--allow-overwrite` überschreiben. Datenbasis: 33 CSVs (`raw_data/`, gitignored),
kombinierter SHA-256 `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`.

## Tests

- `tests/test_marktstruktur_sma_a48.py` — T48.01–T48.08 (SMA5/10-Segmente,
  Cross-Bestätigung, HH/HL/LH/LL/EQ, SMA38/80, Konkordanz, Relevanz,
  Backtest inkl. Trade-Rendite-Regression, Leak-Test/Split-Guard,
  Negativkontrolle).
- `tests/test_rl_marktstruktur_sma_a48.py` — T48.09–T48.10 (Isolation,
  Overwrite-Guard, Manifest/getrackte Konfiguration, Bestandsschutz A45–A47/
  RHCharting/sma004, Urteil/Report/Export-Regel, OKF-Check).
