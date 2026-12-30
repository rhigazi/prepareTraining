# A48 – Marktstruktur (HH/HL/LH/LL) + SMA(38/80) (isolierte Experimentmappe)

Experiment-ID: `20261230_a48_marktstruktur_sma004`. Vollständig isoliert: eigene
Code-Snapshots, keine Änderung an A45–A47, keine RHCharting-Interna, kein neues
RHCharting-Paket (v2.0.0 bleibt unverändert).

## Inhalt

- `marktstruktur.py`: kausale Swing-Erkennung über `k` Bars links/rechts
  (Bestätigung erst bei `i+k`; Gleichstände sind keine eindeutigen Pivots),
  Struktur-Klassifikation HH/HL/LH/LL, Trendwechsel per `pattern`
  (Musterwechsel) oder `break` (Bruch des letzten bestätigten Swing-Levels,
  BOS/CHoCH), kausaler SMA(fast/slow)-Kontext (Lage, Cross, Spread %/ATR),
  Konkordanz/Lead/Lag, Relevanzstatistik (`swing_high_low`-Labels wie A45/A46),
  deterministischer Backtest mit 5 bps Kommission + 1 bps Slippage pro
  Positionswechsel, optionale ATR-Stop-/Haltedauer-Parameter.
- `a48_experiment.py`: Datenladen (33 CSVs), chronologische Splits 70/15/15 +
  OOT-Ticker AAPL, Parameterwahl (k ∈ {2,3,5,10}, Modus, Exit-Optionen)
  ausschließlich auf `val`, einmalige Test/OOT-Bewertung, Negativkontrolle
  (geshuffelt/verschoben, Seeds 42/43/44), Urteil und Report.
- `run_a48.py`: CLI-Reproduktion.
- `config.json`: dokumentierte Default-Konfiguration (gitignored, aber im
  Experimentordner vorhanden; Parameter auch in `results.json`).
- `results/run001/`: `results.json`, `selected_params.json`, `comparison.csv`.
- `results/reports/a48_marktstruktur_sma_report.md`: vollständiger Bericht.
- `source_manifest.json`: SHA-256-Snapshot der Code-/Konfigdateien.

## Methodik (fest, dokumentiert)

- **Struktur:** Swing-High/-Low ist ein Pivot `i`, wenn sein Wert im Fenster
  `[i-k, i+k]` eindeutig maximal/minimal ist. Kausal bestätigt bei Bar `i+k`.
  HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend. `pattern` wechselt beim reinen
  Musterwechsel; `break` wechselt erst, wenn der Close das letzte bestätigte
  Swing-Hoch/-Tief bricht. `causal=False` ist nur die Ex-post-Obergrenze.
- **SMA(38/80):** kausal aus Bars ≤ `t`; Zustand `sma_fast > sma_slow`,
  Golden/Death-Cross, Preis über/unter SMA, Spread in %/ATR.
- **Kombination:** handeln nur bei Konkordanz (Struktur und SMA gleichgerichtet).
  Konkordanzquote, Widersprüche, Lead/Lag in Bars je Timeframe/Ticker.
- **Relevanz:** Richtungswechsel-Signale vs. Wendepunkt-Labels
  (`swing_high_low`, H=6), Trefferquote/Basisrate/Lift/PR-AUC mit
  Wilson-95%-KI; kausal und Ex-post (Lookahead) getrennt.
- **Backtest:** Ziel-Position am Close der Signalbar, Long/Short/Flat,
  Kosten 5 bps + 1 bps Slippage pro Positionswechsel (Flip = zwei Wechsel),
  Splits 70/15/15 + OOT AAPL; Vergleich Struktur, SMA, Kombination, Buy & Hold,
  Flat. Auswahl nur auf Validation, negativkontrolliert.

## Ergebnisbericht (Lauf `results/run001`)

- **Gewählt auf Validation:** `swing_k=2`, `mode=pattern`,
  `max_hold_bars=None`, `atr_stop_mult=0.0`.
- **Konkordanz (kausal):** 58,05 % Übereinstimmung (36.313 von 62.551
  beidseitig gerichteten Bars), 41,95 % Widerspruch; je Timeframe 15Min
  59,13 %, 1Hour 57,20 %, 5Min 57,80 %. Lead Struktur vor SMA im Mittel
  ~24,6 Bars (up) / ~24,8 Bars (down), SMA vor Struktur ~22,0 Bars.
- **Relevanzstatistik (kausal, H=6, vollständiges Zukunftsfenster):**
  Kombination `pattern` n=1.241, Trefferquote 27,07 % (95%-KI 24,68–29,62 %)
  vs. Basisrate 31,83 %, Lift 0,851, PR-AUC 0,315 (Tie-Gruppen-Methode wie
  A46/A47); Struktur `pattern` Lift 0,825, SMA-Cross Lift 0,858;
  Bruch-Varianten deutlich schlechter (Lift 0,46–0,47). Ex-post-Struktur
  `pattern` (Lookahead) 26,72 % / Lift 0,849 — leicht über kausal (0,825),
  bleibt aber ebenfalls unter der Basisrate. Je Timeframe: 15Min Lift 0,899
  (PR-AUC 0,290), 1Hour 0,885 (0,344, n=422, Treffer 30,81 %), 5Min 0,764
  (0,310). Je Ticker ist nur JPM leicht über Basis (Lift 1,021), alle anderen
  0,685–0,935 (Tabelle im Report).
- **Backtest netto (5+1 bps):** Kombination `pattern`: Val +1,571 %
  (8,5 Ø Trades, Trefferquote 41,41 %), Test −2,148 % (8,7, Treffer 40,23 %,
  PF 1,55), OOT −7,764 % (53,0, Treffer 35,85 %, PF 0,81). Struktur
  `pattern`: +1,085 % / −3,096 % / −6,172 %. SMA: +1,869 % / −1,251 % /
  −9,856 %. Buy & Hold: +0,097 % / +1,905 % / +11,969 %; Flat 0,00 %.
  Bruch-Variante: +0,606 % / +0,304 % / −12,721 % (OOT klar negativ).
  **Kein kausaler Netto-Vorteil über alle Splits.**
- **Negativkontrolle:** ok (kein systematischer Vorteil; geshuffelte Kontrollen
  deutlich negativ auch OOT, verschobene ohne durchgängigen Vorteil).
- **Urteil:** (a) Kombination als Methode zur Richtungsbestimmung **nicht
  belastbar bestätigt** (mehrheitlich konkordant, aber Relevanzlift < 1 und
  keine Stabilität), (b) **nicht netto gewinnbringend nutzbar** über Val/Test/OOT.
  **Kein neues RHCharting-Paket; v2.0.0 bleibt unverändert.**
- **Annahmen/Limitationen:** ATR-Stop-Fill exakt zum Stop-Preis, keine
  Gaps/Slippage darüber hinaus; Lead/Lag paart jedes Ereignis mit dem nächsten
  gleichgerichteten Gegenereignis innerhalb von max. 50 Bars (nicht paarige
  Ereignisse gehen nicht ein); Ex-post-Werte sind Lookahead-Obergrenze.

## Reproduktion

```bash
python3 rl_trader/experiments/20261230_a48_marktstruktur_sma004/run_a48.py \
  --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/run001
```

Der Lauf dauert ca. 45–70 s CPU. Vorhandenes Zielverzeichnis nur mit
`--allow-overwrite` überschreiben; `config.json` ist getrackt und
`source_manifest.json` wird bei jedem Lauf automatisch geschrieben.
Datenbasis: 33 CSVs (`raw_data/`, gitignored), kombinierter SHA-256
`3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`.

## Tests

- `tests/test_marktstruktur_sma_a48.py` — T48.01–T48.08 (Swing/Struktur,
  SMA, Konkordanz, Relevanz, Backtest, Leak-Test/Split-Guard, Negativkontrolle).
- `tests/test_rl_marktstruktur_sma_a48.py` — T48.09–T48.10 (Isolation,
  Overwrite-Guard, Snapshot, Bestandsschutz A45–A47/RHCharting, Urteil/Report/
  Export-Regel).
