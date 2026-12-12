---
type: Task
title: 'A30: Zeit bis zum Knockout je Hebel (20/30/40/50) über alle Zeitrahmen'
description: 'Deskriptives Experiment auf den 27 CSV-Testdaten (9 Ticker × 5Min/15Min/1Hour): hypothetischer Einstieg zum Open jeder Kerze, Long und Short getrennt, reine Preisbarriere mit Abstand 1/Hebel für Hebel 20/30/40/50; gemessen werden Kerzen und Minuten bis zum ersten Barriere-Bruch — Verteilung (Median/Mittel/p10/p90, Anteile ≤1/5/20/60 Kerzen) und Überlebenskurve je Hebel × Zeitrahmen × Richtung, zensierte Einstiege ausgewiesen. Isolierte Ablage unter rl_trader/experiments/<datum>_a30_ko001/, keine Änderung an env.py/train_rl.py/eval_rl.py.'
task_status: in Umsetzung
phase: 4 Umsetzung
priority: hoch
assigned_to: experimenter
user_story: /projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md
feature: /features/f23-ko-dauer-je-hebel.md
owner: ai
aktuell: "experimenter: P6 (Report/Grafiken aus P5-CSVs); P1-P5 abgeschlossen (39 Tests grün, Voll-Lauf 432.000 Einträge)"
freigabe: true
---

# Ziel

Herausfinden, **wie lange es vom Einstieg bis zum Knockout dauert** — für die Hebel **20, 30, 40 und 50**, getrennt nach **Zeitrahmen (`5Min`, `15Min`, `1Hour`)** und **Richtung (Long/Short)**. Die reine KO-Distanz ist bekannt (5 %), 3,33 % (30x), 2,5 % (40x), 2 % (50x) — nicht aber, ob diese Distanz im 5Min-Rauschen in wenigen Kerzen durchlaufen ist und im 1Hour-Rahmen Stunden hält.

**Festlegungen (von der Projektleitung am 2026-12-12 bestätigt):**

1. **Einstiegspunkte:** hypothetischer Einstieg zum **Open jeder Kerze**, Long und Short getrennt ausgewertet, je Hebel 20/30/40/50. Keine Strategie-Signale, keine echten Trades aus bestehenden Runs.
2. **KO-Definition:** **reine Preisbarriere** ohne Gebühren/Spread/SL/TP/BE/Trail/Zertifikatslogik — Long-KO bei `Low ≤ Einstieg × (1 − 1/Hebel)`, Short-KO bei `High ≥ Einstieg × (1 + 1/Hebel)`. Die erste bruchende Kerze ab der Einstiegskerze entscheidet.
3. **Daten:** **alle 27 CSV-Rohdateien** aus `raw_data/` (Projekt-Root, nicht `rl_trader/raw_data/` — Pfadkorrektur des planner, s. Plan §1.1) — 9 Ticker (AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V) × `5Min`/`15Min`/`1Hour` (vgl. `TIMEFRAME_CHOICES` in `rl_trader/env.py`), nur lesend.
4. **Auswertung:** **Verteilung + Überleben**: Median, Mittelwert, p10/p25/p75/p90 der KO-Dauer (Kerzen und Minuten, nur KO-Fälle und so gekennzeichnet), Anteile KO nach ≤1/5/20/60 Kerzen, KO-Anteil und zensierter Anteil; Überlebenskurve je Hebel × Zeitrahmen (Kaplan-Meier-artig, damit Einstiege nahe dem Datenende die Kurve nicht verfälschen).

**Messkonvention (vom planner als Testfälle zu pinnen):** Einstiegskerze `i` (Preis = Open von `i`) zählt mit (`bars_to_ko = j − i + 1`, KO in der Einstiegskerze selbst = 1); zusätzlich wird die verstrichene Kalenderzeit aus den Kerzenzeitstempeln berichtet (`elapsed_min`) — der planner legt Intrabar-Detailtiefe (nur OHLC, keine Tick-/Sekundendaten) und Zeitstempel-Interpretation (`t` = Kerzenstart, gegen `env.py`/`build_series` zu prüfen) verbindlich fest und testet sie.

**Ablage:** isoliertes Experimentverzeichnis `rl_trader/experiments/<datum>_a30_ko001/` (analog A28/A29-Bäume): Auswerteskript, Tests, Ergebnis-CSV je Einstieg, Summary-CSV, Report und Grafiken. Bestehender Code (`env.py`, `train_rl.py`, `eval_rl.py`) und bestehende Runs bleiben **unverändert** — A30 ist damit konfliktfrei zu A26/A28/A29 parallelisierbar.

# Akzeptanzkriterien

- **Vollständigkeit:** Alle 27 Dateien × 9 Ticker × 3 Zeitrahmen sind inventarisiert (Datei, Zeilen, Zeitraum); jede wird verarbeitet oder hat einen dokumentierten Fehler (fail-closed statt still überspringen). Die Roh-Spalten (Zeitstempel, Open, High, Low) werden aus der tatsächlichen Datei/`build_series`-Logik belegt, nicht angenommen.
- **Korrektheit der Messung:** Barriereformeln Long/Short, erste bruchende Kerze ab Einstiegskerze, Zählung in Kerzen und Minuten sowie Umgang mit Einstiegen ohne KO (zensiert, mit Beobachtungslänge) sind durch TDD-Testfälle mit handgerechneten Erwartungswerten belegt; höhere Hebel ergeben auf synthetischen monotonen Serien nicht längere KO-Dauern als niedrigere (Monotonie-Plausibilitätscheck).
- **Ergebnis je Hebel × Zeitrahmen × Richtung:** Tabelle mit `n_einstiege`, `n_ko`, KO-Anteil, zensiertem Anteil, Median/Mittel/p10/p25/p75/p90 der Dauer in Kerzen und Minuten sowie Anteilen KO nach ≤1/5/20/60 Kerzen; ergänzend je Ticker und gepoolt je Zeitrahmen. Keine Zahl ohne Nenner.
- **Überlebenskurve:** Je Hebel × Zeitrahmen (Long/Short getrennt oder gepoolt, planner legt fest) mit korrekter Zensur-Behandlung.
- **Bericht:** `a30_ko_report.md` im Experimentverzeichnis mit Datenlage, Methode (Konventionen oben), Kerntabellen, Interpretation (z. B. „50x überlebt im 5Min-Rahmen median nur X Kerzen/Minuten, im 1Hour-Rahmen Y“) und expliziten Grenzen (OHLC statt Tickdaten, reine Barriere ohne Spread/Gebühren, überlappende hypothetische Einstiege sind keine unabhängigen Trades).
- **Isolation & Reproduzierbarkeit:** Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py` und kein Überschreiben bestehender Artefakte; Lauf ist deterministisch (gleiche Eingangsdaten → gleiche Ergebnisse, Daten-Manifest mit Dateiliste/Zeilenzahlen/Zeiträumen); bestehende Testsuite bleibt grün, neue Tests liegen additiv im Experimentverzeichnis (oder `rl_trader/tests/`, planner entscheidet).
- **Abnahme:** Tester prüft Testfälle + Stichprobe der Kennzahlen durch unabhängige Nachrechnung an einer Datei; Stand wird committet und nach GitHub gepusht (Hash im Ergebnisprotokoll). Umsetzung erst nach `freigabe: true` durch die Projektleitung (Menschen-Kanal/App) — die KI setzt `freigabe` nie.

## Plan und Umsetzungspakete

> Planungsstand Phase 2 (2026-12-12), nur Planung nach TDD (Red-Green-Refactor je Paket). Keine Umsetzung, keine Experimentläufe, keine Freigabe in diesem Schritt; Frontmatter unverändert (`freigabe`/`task_status`/`phase`/`aktuell` nur durch PM/Projektleitung). `env.py`/`train_rl.py`/`eval_rl.py` bleiben unverändert; A30 importiert aus `env.py` **keinen** Code (kein Torch-/Env-Import), sondern spiegelt nur die belegten Datenregeln in eigenen Moduln im Experimentverzeichnis.

### 1. Klärungen mit Code-Belegen und verbindliche Konventionen

#### 1.1 Datenquelle, Pfad und Rohspalten (belegt, nicht angenommen)

- **Zeitrahmen:** `TIMEFRAME_CHOICES = ("1Hour", "15Min", "5Min")` in `rl_trader/env.py:90`. Kanonische Minuten je Zeitrahmen für A30: `5Min=5`, `15Min=15`, `1Hour=60` (Namen exakt wie Datei-/Env-Schlüssel, keine Umbenennung auf `1H` o. ä.).
- **Rohdatenverzeichnis (Pfadkorrektur):** `build_series` liest `<data_root>/raw_data/*.csv` (`env.py:19`, `:455-463`, `FileNotFoundError` bei fehlendem Verzeichnis). `<data_root>` löst `_find_data_root` (`env.py:52-70`) über `RL_DATA_ROOT` bzw. Kandidaten `rl_trader/`, Elternverzeichnis, `../prepareTraining`, Arbeitsverzeichnis auf (Bedingung: `raw_data/` **und** `prepared_data/` vorhanden). Im vorliegenden Repo ist das Ergebnis daher **`raw_data/` im Projekt-Root** (`/content/prepareTraining/raw_data/`), **nicht** `rl_trader/raw_data/`. Die in Aufgabe/F23 verkürzt genannte Schreibweise `rl_trader/raw_data/` ist damit nur relativ zum Daten-Root zu verstehen. **Festlegung:** Der A30-Loader (`resolve_raw_dir`) spiegelt `_find_data_root` inkl. `RL_DATA_ROOT`, akzeptiert optional `--data-root`, und bricht fail-closed ab, wenn kein Verzeichnis mit `raw_data/` gefunden wird. Es wird **keine Kopie** der Rohdaten nach `rl_trader/raw_data/` angelegt (nur lesend, keine Duplikation von 27 Dateien).
- **Dateinamen/Schlüssel:** `_parse_key` (`env.py:175-180`) splittet den Dateibasename an `_`: Teil 0 = Ticker, Teil 1 = Zeitrahmen. Reale Dateien: `<TICKER>_<ZEITRAHMEN>_tool.csv`, z. B. `AAPL_5Min_tool.csv`. Erwartete Matrix ist exakt **9 Ticker (AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V) × 3 Zeitrahmen = 27 Dateien**; fehlende oder zusätzliche `*.csv` sind ein Inventurfehler (s. T30.02/T30.03).
- **Rohspalten (echte Belege):** Es existieren **keine** ausgeschriebenen deutschen Spalten (`Zeitstempel`/`Open`/…). Die reale Kopfzeile (Stichprobe `raw_data/AAPL_5Min_tool.csv`, `…_15Min_tool.csv`, `…_1Hour_tool.csv`, `NVDA_1Hour_tool.csv`) lautet:
  `c,h,l,n,o,t,v,vw,RSI(21),SMA(38),SMA(80),CorrectedSig,"CrossSMA(38,80)"`.
  `build_series` (`env.py:467-494`) belegt die Semantik eindeutig:

  | Rohspalte | Bedeutung für A30 | Beleg in `env.py` |
  |---|---|---|
  | `t` | Kerzenzeitstempel | `pd.to_datetime(df["t"], utc=True, errors="coerce")` (`:469`) |
  | `o` | Open (Einstiegspreis) | `open=df["o"]…` (`:490`) |
  | `h` | High (Short-Barriereprüfung) | `high=df["h"]…` (`:491`, `mr_mid_targets(df["h"]…) :482`) |
  | `l` | Low (Long-Barriereprüfung) | `low=df["l"]…` (`:492`, `:483`) |
  | `c` | Close (für A30 **nicht benötigt**, wird ignoriert) | `close=df["c"]…` (`:473,493`) |
  | `v` | Volume (ignoriert) | `volume=df["v"]…` (`:494`) |
  | `n,vw,RSI(21),SMA(38),SMA(80),CorrectedSig,CrossSMA(38,80)` | übrige Features (ignoriert) | Altbestands-Spalten, für A30 ohne Rolle |

  **Pflichtspalten des A30-Loaders sind nur `t,o,h,l`**; ihr Fehlen ist fail-closed (T30.04). Reihenfolge der Spalten und Zusatzspalten sind egal (Zugriff per Name wie in `build_series`).
- **Zeitstempel-Transformation wie `build_series` (`env.py:467-471`):** `t` als UTC parsen (`errors="coerce"`), Zeilen mit `NaT` verwerfen, stabil nach `t` sortieren (`mergesort`), Duplikate auf `_t` mit `keep="last"` entfernen, Index zurücksetzen. Für A30 wird anders als in `env.py` **jede Transformation gezählt** (`rows_raw`, `rows_dropped_nat`, `rows_dropped_duplicate_t`, `n_bars`) und im Manifest ausgewiesen statt still zu normalisieren. Nach der Transformation müssen `o,h,l` endlich und `> 0` sein, sonst Fehler für diese Datei (T30.07); `t` muss strikt aufsteigend (nach Deduplizierung per Konstruktion) und ohne Lücke im Sinne eines Parsfehlers sein. Zeitstempel in den Dateien liegen als naive Strings vor (z. B. `2026-10-02 15:05:00`) und werden wie in `env.py` als UTC interpretiert.
- **Zeitstempel-Semantik — Annahme mit Beleglücke:** `env.py` legt nirgends fest, ob `t` Kerzen**start** oder Kerzen**ende** ist; es dient nur als geordnete Zeitachse (`_to_utc_ns`, `:183-185`) — die Env führt Aktionen sogar am `close_t` aus (`:12-15`), ohne `t` als Start/Ende zu benennen. **Verbindliche A30-Konvention (Annahme AN1, im Report offenzulegen):** `t` = Start der Kerze; Einstieg zum Open der Kerze `i` erfolgt zu `t_i`. Die KO-Kerze `j` wird mit ihrem **Ende** angerechnet (s. 1.2), weil der Bruchzeitpunkt innerhalb der Kerze aus OHLC nicht bestimmbar ist. Würde der Datenlieferant `t` als Kerzenende liefern, verschöbe sich `elapsed_min` um exakt einen Zeitrahmen, `bars_to_ko` und die KO-Identifikation blieben unverändert — Sensitivität ist über die Hilfsspalte `elapsed_trading_min` ablesbar. Keine Tick-/Sekundendaten vorhanden.

#### 1.2 Messkonvention (eindeutig, testgepinnt)

- **Einstiege:** Jede Bar `i = 0 … N-1` einer Datei ist ein hypothetischer Einstieg, Preis `open[i]`, getrennt je Richtung (`long`/`short`) und Hebel (20/30/40/50) → **8 Kombinationen je Bar**. Keine Strategie-Signale, keine Gebühren/Spread/SL/TP/BE/Trail, keine Zertifikatslogik.
- **Barrieren (rein preisbasiert, Abstand `1/Hebel`, inklusiv):**
  - Long: `barrier = entry * (1 - 1/leverage)`; KO in Bar `j`, wenn `low[j] <= barrier`. Werte bei `entry=100`: Hebel 20→95,0; 30→96,666…; 40→97,5; 50→98,0.
  - Short: `barrier = entry * (1 + 1/leverage)`; KO in Bar `j`, wenn `high[j] >= barrier`. Bei `entry=100`: Hebel 20→105,0; 30→103,333…; 40→102,5; 50→102,0.
  - Gleichheit zählt als Bruch (`<=` bzw. `>=`, exakt wie Festlegung). Fließkomma: Vergleich direkt auf `float64`-Werten ohne Rundung/Epsilon (T30.10/T30.11 pinnen die Grenze).
- **Erstes bruchendes Bar:** `j` = kleinster Index `>= i` mit Bruch. Spätere Brüche werden ignoriert (T30.14).
- **`bars_to_ko = j - i + 1`** (Einstiegskerze zählt mit; Bruch in der Einstiegskerze selbst = 1).
- **`elapsed_min` (primär, Kalenderzeit aus Zeitstempeln):** `elapsed_min = (t_j - t_i) in Minuten + timeframe_minutes`. Begründung: Einstieg zu `t_i` (Kerzenstart), Bruch wird mangels Intrabar-Detailtiefe erst am Ende der Bruchkerze `j` angerechnet (Obergrenze innerhalb der Kerze). Bei lückenlosen Zeitstempeln ist das identisch zu `bars_to_ko * timeframe_minutes`; Nacht-/Wochenend-/Fehlbaren-Lücken gehen als Kalenderzeit ein (bewusst so, und von T30.18 gegen die Handelszeit-Konvention abgegrenzt).
- **Hilfsspalte (nicht primär):** `elapsed_trading_min = bars_to_ko * timeframe_minutes` (reine Barzeit ohne Kalenderlücken) wird je Einstieg mitgeschrieben, damit die Report-Interpretation beide Lesarten zeigen kann; Summary-Minutenverteilungen basieren auf `elapsed_min`.
- **Zensur:** Kein Bruch bis zur letzten Bar `N-1` → `ko=false`, `censored=true`, `bars_to_ko`/`elapsed_min`/`elapsed_trading_min` leer, `ko_idx`/`ko_time` leer. Beobachtungslänge: `obs_bars = N - i` (inkl. Einstiegskerze), `obs_elapsed_min = (t_{N-1} - t_i) in Minuten + timeframe_minutes`, `obs_trading_min = obs_bars * timeframe_minutes`. Zensierte Einstiege gehen **nicht** in Perzentile der KO-Dauer ein, wohl aber in Nenner, Anteile und Kaplan-Meier (Zensurzeit = `obs_bars`).
- **Letzte Bar je Datei:** Sie ist ein regulärer Einstieg (`i = N-1`, `obs_bars = 1`); Bruch in ihr selbst → `bars_to_ko = 1`, sonst zensiert mit Beobachtungslänge 1 (T30.16). Kein Einstieg wird wegen Datenende ausgeschlossen.
- **Perzentile:** Nur KO-Fälle der jeweiligen Gruppe, lineare Interpolation (`numpy.percentile`, Methode `linear`): Mittelwert (=arithmetisch), p50=Median, p10, p25, p75, p90 — je in Kerzen (`bars_to_ko`) und in Minuten (`elapsed_min`, dieselbe KO-Teilmenge). Bei `n_ko = 0` sind alle Lagewerte leer (nicht 0), Anteile 0 (T30.23).
- **Anteile ≤ 1/5/20/60 Kerzen:** Nenner ist immer `n_einstiege` (alle Einstiege der Gruppe, KO + zensiert): `anteil_ko_le_{1,5,20,60} = #{ko und bars_to_ko <= Schwelle} / n_einstiege`. Zusätzlich werden `ko_share = n_ko / n_einstiege` und `censored_share = n_censored / n_einstiege` berichtet (keine Zahl ohne Nenner).
- **Schema der Ergebnisdatei je Einstieg** (`a30_per_entry.csv`, sortiert nach Ticker, Zeitrahmen, `entry_idx`, Richtung `long` vor `short`, Hebel aufsteigend — deterministische Reihenfolge): `ticker, timeframe, entry_idx, entry_time, entry_open, direction, leverage, barrier_price, ko, censored, ko_idx, ko_time, bars_to_ko, elapsed_min, elapsed_trading_min, obs_bars, obs_elapsed_min, obs_trading_min`.

#### 1.3 Aggregations-Ebenen und Kaplan-Meier-Definition

- **Primär (Haupttabellen + Kurven):** Hebel × Zeitrahmen × Richtung, Ticker gepoolt = 4 × 3 × 2 = **24 Gruppen**.
- **Sekundär je Ticker:** Hebel × Zeitrahmen × Richtung × Ticker = **216 Gruppen** (gleiche Kennzahlen; Kaplan-Meier dort nur als Überlebenswerte an Horizonten 1/5/20/60 Kerzen, keine 216 Einzelkurven-Grafiken).
- **Gepoolt über Zeitrahmen (nur Kerzen):** Hebel × Richtung über alle Zeitrahmen = **8 Gruppen**, ausschließlich `bars_*`-Kennzahlen; Minutenfelder leer, weil Minuten über Zeitrahmen nicht mischbar sind (T30.25). Die Primärebene ist bereits über Ticker gepoolt.
- **Kaplan-Meier (diskret, Zeitachse = Kerzen ab Einstieg, Ereignis = KO):** Für jede Gruppe und jede Kerze `k = 1, 2, …` bis zur maximalen beobachteten Zeit: `at_risk(k)` = Einstiege mit Beobachtungszeit `>= k` (Beobachtungszeit = `bars_to_ko` bei KO, sonst `obs_bars`), `d(k)` = KO-Ereignisse in `k`, `c(k)` = in `k` zensiert (zuletzt beobachtete Bar war `k`, kein KO — diese Einstiege sind in `k` noch im Risikoset und werden erst danach entfernt). Überleben: `S(0) = 1`, `S(k) = S(k-1) * (1 - d(k)/at_risk(k))`. Kurve endet an `max(Beobachtungszeit)`; bleibt `S(k) > 0`, wird nichts extrapoliert. **Horizontwerte** `S(1), S(5), S(20), S(60)` sind leer, wenn `k` größer als die maximale Beobachtungszeit der Gruppe ist (kein Fortschreiben, T30.28). **Median-Überleben** = kleinstes `k` mit `S(k) <= 0,5`, sonst leer.
- **Ausgaben (alle neu im Experimentverzeichnis, s. Paket 5/6):** `results/a30_per_entry.csv` (432.000 Zeilen erwartet), `results/a30_summary_primary.csv` (24 Zeilen), `results/a30_summary_by_ticker.csv` (216 Zeilen), `results/a30_summary_pooled_bars.csv` (8 Zeilen), `results/a30_survival_primary.csv` (Langformat je Primärgruppe × `k`), `results/a30_survival_by_ticker_horizons.csv` (216 Zeilen), `data_manifest.json`, `reports/a30_ko_report.md`, `reports/figs/*.png`.

#### 1.4 Annahmen und offene Punkte (explizit, keine erfundenen Werte)

- **AN1 Zeitstempel-Start:** `t` = Kerzenstart ist Annahme (s. 1.1); `env.py` belegt nur UTC-Parsing/Ordnung. Abweichung verschiebt nur `elapsed_min` um ±1 Zeitrahmen.
- **AN2 KO-Zeitpunkt innerhalb der Kerze:** OHLC lässt den Bruchzeitpunkt nicht zu; Anrechnung am Kerzenende ist die Obergrenze der Überlebensdauer in Minuten. Kerzenzählung ist davon unberührt.
- **AN3 Kalender- vs. Handelszeit:** Primäre Minuten sind Kalenderzeit inkl. über Nacht/Wochenende/Fehlbars; `elapsed_trading_min` liegt je Einstieg bei. Vor Paket 2 keine Rückfrage nötig (Festlegung „aus Zeitstempeln"), aber PM kann die primäre Minutenlesart vor Freigabe umentscheiden — dann ändern sich nur Summary-Minutenfelder, keine Messlogik.
- **AN4 Datenqualität real:** Kopf, 27 Dateien und je 2.000 Datenzeilen sind an Stichproben belegt (s. 1.1/4.); vollständige Prüfung (Duplikate/`NaT`/ungültige OHLC je Datei) erfolgt erst in Paket 1/5 am Gesamtbestand. Ergibt die Inventur ungültige Werte, stoppt der Lauf fail-closed und der Befund geht an den PM — kein stilles Filtern über das `build_series`-Normalisieren hinaus.
- **AN5 Pfad:** Zielpfad ist `<data_root>/raw_data` (Repo-Root), nicht `rl_trader/raw_data/` (s. 1.1). Sollte die Projektleitung eine Kopie unter `rl_trader/raw_data/` erwarten, ist das eine eigene, hier **nicht** eingeplante Aufgabe.
- **AN6 Laufzeit:** Schätzung in Abschnitt 4 ist eine Annahme bis zur Benchmark-Messung in Paket 5 (1 Datei) — kein fixer Wert vor Umsetzung behauptbar.
- **AN7 Experimentdatum:** `<datum>` im Verzeichnisnamen ist das Erstellungsdatum bei Umsetzung (`YYYYMMDD_a30_ko001`, Stil wie `20261212_a28_p2_data001`/`20261212_a29_ratio001`), wird erst beim Anlegen konkret.

### 2. Umsetzungspakete (Reihenfolge: Test zuerst, dann Minimum, dann Refactor)

Konfliktregel: Pakete 1–4 schreiben je eine eigene Moduldatei und sind über die in 1.2/1.3 eingefrorenen Schnittstellen (`load_series`-Rückgabe, Per-Entry-Schema, KM-Eingabe `(beobachtungszeit, ereignis)`) parallelisierbar; Pakete 5–7 sind sequenziell, weil sie auf den Artefakten der Vorgänger aufsetzen. Überschneidungen gibt es nur an den eingefrorenen Schnittstellen — wer sie ändert, stoppt die parallelen Pakete und meldet es dem PM.

| Paket | Titel | Rolle | Priorität | Aufwand | Abhängigkeit |
|---|---|---|---|---|---|
| P1 | Dateninventur/Guard (`ko_data.py`) | coder | hoch | 3 h | keine |
| P2 | Kern-Messfunktion (`ko_measure.py`) | coder | hoch | 4 h | keine (Schnittstelle 1.2), Parallel zu P1 |
| P3 | Aggregation/Perzentile (`ko_aggregate.py`) | coder | hoch | 3 h | Per-Entry-Schema aus P2 (parallel mit synthetischen Records möglich) |
| P4 | Überleben/Kaplan-Meier (`ko_survival.py`) | coder | hoch | 3 h | Per-Entry-Schema aus P2 (parallel möglich) |
| P5 | Voll-Lauf über 27 Dateien + Manifest (`run_a30_ko.py`) | experimenter | hoch | 2 h + Laufzeit (s. 4.) | P1–P4 |
| P6 | Summary-Report/Grafiken (`make_a30_report.py`) | experimenter | hoch | 4 h | P5 |
| P7 | Abnahme/Nachrechnung (Tester, nur Prüfprotokoll) | tester | hoch | 3 h | P5, P6 |

Gesamtaufwand Planungswert: **ca. 22 h zuzüglich Rechenlaufzeit** (keine Trainingsläufe).

**P1 — Dateninventur/Guard.** Umfang: `resolve_raw_dir` (Spiegel von `env._find_data_root`, inkl. `RL_DATA_ROOT`/`--data-root`), erwartete 9×3-Matrix, `inventory_raw_data` (Datei, Ticker/Zeitrahmen aus `_parse_key`-Logik, `rows_raw`, `rows_dropped_nat`, `rows_dropped_duplicate_t`, `n_bars`, erster/letzter Zeitstempel, SHA-256 der Datei), `load_series` (Pflichtspalten `t,o,h,l`, `build_series`-Transformation, Validierung endlich/`>0`). Betroffene Dateien (neu): `rl_trader/experiments/<datum>_a30_ko001/ko_data.py`, `…/tests/test_ko_data.py`. Akzeptanz: T30.01–T30.08 grün; fehlende/zusätzliche Datei oder fehlende Spalte → Fehler mit Dateiname, kein Teil-Ergebnis. Risiken: Pfadabweichung `rl_trader/raw_data` (s. AN5); unerwartete Duplikate/`NaT` im Realbestand → Zählung im Manifest macht sie sichtbar, kein stilles Verwerfen.

**P2 — Kern-Messfunktion.** Umfang: `barrier_price(entry, leverage, direction)`, `measure_entries(t, o, h, l, timeframe)` → Per-Entry-Records nach Schema 1.2 (inkl. `elapsed_min`, `elapsed_trading_min`, Zensur, letzter Bar), reine Funktion ohne Dateizugriff (synthetisch voll testbar). Betroffene Dateien (neu): `…/ko_measure.py`, `…/tests/test_ko_measure.py`. Akzeptanz: T30.09–T30.20 grün mit handgerechneten Werten; Monotonie über Hebel auf synthetischer Serie (T30.20). Risiken: Grenz-Gleichheit bei Fließkomma (durch T30.10/T30.11 gepinnt, kein Epsilon); Intrabar-Unschärfe (AN2) ist definitionsbedingt, kein Implementierungsfehler.

**P3 — Aggregation/Perzentile.** Umfang: Gruppenbildung Primär (24) / je Ticker (216) / gepoolt Kerzen (8), Kennzahlen nach 1.2 (Lagewerte nur KO, Anteile ≤1/5/20/60 mit Nenner `n_einstiege`, `ko_share`/`censored_share`), leere Lagewerte bei `n_ko=0`. Betroffene Dateien (neu): `…/ko_aggregate.py`, `…/tests/test_ko_aggregate.py`. Akzeptanz: T30.21–T30.25 grün; Ausgabe deterministisch sortiert. Risiken: falscher Nenner bei Anteilen → durch T30.22 explizit verriegelt.

**P4 — Überleben/Kaplan-Meier.** Umfang: diskrete KM-Tabelle je Gruppe (`k, at_risk, n_events, n_censored_at_k, survival`), Horizontwerte 1/5/20/60 und Median-Überleben nach 1.3, Eingabe nur `(beobachtungszeit, ko)` je Einstieg. Betroffene Dateien (neu): `…/ko_survival.py`, `…/tests/test_ko_survival.py`. Akzeptanz: T30.26–T30.28 grün (handgerechnetes Mini-Beispiel mit Zensur). Risiken: Zensierte in `k` falsch aus dem Risikoset entfernt → durch T30.26 verriegelt.

**P5 — Voll-Lauf + Manifest.** Umfang: CLI `run_a30_ko.py` (Standard: Daten-Root wie P1 aufgelöst, Ausgabe `results/` im Experimentverzeichnis relativ zum Skriptpfad — nicht zum Aufruf-CWD), Verarbeitung aller 27 Dateien, Schreiben von `a30_per_entry.csv`, den drei Summary-CSVs, `a30_survival_primary.csv`, `a30_survival_by_ticker_horizons.csv`, `data_manifest.json` (Dateiliste mit Hash/Zeilen/Zeitraum je Datei, Konfigurations- und Konventionsversion, **keine** Zeitstempel/Wall-Clock und keine absoluten Pfade — Voraussetzung für Determinismus T30.32). Zuerst 1-Datei-Benchmark + Laufzeitmessung, dann Voll-Lauf; naive Python-Schleife darf zugunsten vektorisiierter Suche (`numpy`, bereits Projektabhängigkeit) ersetzt werden, Semantik/Tests bleiben unverändert (Refactor-Schritt). Betroffene Dateien (neu): `…/run_a30_ko.py`, `…/tests/test_a30_run_integration.py`, `…/results/*.csv`, `…/data_manifest.json`, `…/README.md` (Startbefehle/Konventionen in Kurzform). Akzeptanz: T30.29–T30.33 grün, Manifest deckt sich mit `wc -l`/Hash-Abgleich, Laufzeit im Protokoll notiert. Risiken: Laufzeit (s. 4.), Plattengröße der Ergebnis-CSV (~432k Zeilen, unkritisch); bei Inventurfehler stoppt der Lauf **vor** Schreiben einer Summary (fail-closed, T30.33).

**P6 — Report/Grafiken.** Umfang: `make_a30_report.py` liest **ausschließlich** die Ergebnis-CSVs aus P5 (keine Neumessung) und erzeugt `reports/a30_ko_report.md` (Datenlage aus Manifest, Methode/Konventionen nach 1.1–1.3, Kerntabellen primär + Auszug je Ticker, Interpretation je Hebel/Zeitrahmen/Richtung mit Nennern, Grenzen: OHLC statt Tick, reine Barriere ohne Spread/Gebühren, überlappende Einstiege sind keine unabhängigen Trades, AN1–AN3) sowie Grafiken unter `reports/figs/` (Überlebenskurven: 6 Teilbilder Zeitrahmen×Richtung mit 4 Hebel-Linien; Median-Kerzen je Hebel×Zeitrahmen gruppiert; `matplotlib` ist im Projekt bereits verwendet, keine neue Abhängigkeit — Import-Guard mit klarer Fehlermeldung, falls im Ausführungs-Env nicht vorhanden). Betroffene Dateien (neu): `…/make_a30_report.py`, `…/reports/a30_ko_report.md`, `…/reports/figs/*.png`. Akzeptanz: Jede Zahl im Report ist per Summenprobe aus den CSVs ableitbar (P7 prüft das); keine Zahl ohne Nenner. Risiken: Report driftet von CSVs ab → dadurch verhindert, dass der Report-Generator die Messlogik dupliziert.

**P7 — Abnahme/Nachrechnung.** Umfang: Tester rechnet unabhängig (eigenes, wegwerfbares Prüfskript außerhalb der Ergebnisartefakte bzw. als Protokollanhang, **keine** Änderung an P1–P6-Code) eine Stichprobe nach: Inventur (27 Dateien), Barriere/Messung an einer Realdatei (z. B. `AAPL_5Min_tool.csv`, Einträge manuell/vectorisiert gegengeprüft), Summenprobe Summary↔Per-Entry (T30.31), Determinismus (T30.32), Isolation (`git status`/`git diff`: nur neues Experimentverzeichnis, `env.py`/`train_rl.py`/`eval_rl.py` unverändert), bestehende Testsuite des Projekts grün (Umfang meldet Tester dem PM). Betroffene Dateien (neu): `…/reports/a30_acceptance.md` (Prüfprotokoll mit Datum, Stichprobe, Hash der Summary aus P5). Akzeptanz: Alle T30-Testfälle einmal vom Tester ausgeführt grün, Stichprobe ohne Abweichung, Protokoll vollständig; Befunde gehen an PM (Nachbesserung durch coder/experimenter, keine Eigenkorrektur durch Tester). Risiken: Stichprobe zu klein → Mindestumfang oben festgeschrieben.

### 3. TDD-Testfälle T30.01–T30.33 (Red zuerst, handgerechnete Erwartungswerte)

Unit-Tests mit synthetischen Fixtures/temp-Verzeichnissen (Stil wie A28-P2: `unittest`, keine Läufe auf Echtdaten, keine Netzwerk-/Torch-Abhängigkeit); nur T30.30/T30.31 (Vollbestand) und T30.32 (zweiter End-to-End-Lauf) sind Integrationsprüfungen. Jeder Fall ist direkt beobachtbar (Assert auf Wert/Datei/Fehler).

| Nr. | Paket | Fall | Erwartetes Ergebnis (handgerechnet) |
|---|---|---|---|
| T30.01 | P1 | Erwartungsmatrix & Schlüssel-Parsing | Aus Fixture-Dateinamen (`AAPL_5Min_tool.csv`, `V_1Hour_tool.csv`) folgen Ticker `AAPL`/`V`, Zeitrahmen `5Min`/`1Hour`; die Konstanten ergeben exakt 9 Ticker × 3 Zeitrahmen = 27 erwartete Dateien. |
| T30.02 | P1 | Fehlende Datei fail-closed | Fixture mit 26 statt 27 Dateien → Fehler, der die fehlende Datei (z. B. `AAPL_5Min_tool.csv`) benennt; keine Summary-Ausgabe. |
| T30.03 | P1 | Zusätzliche/unbekannte Datei fail-closed | Fixture mit 27 Soll-Dateien + `FOO_2Hour_tool.csv` → Fehler, der die Zusatzdatei benennt. |
| T30.04 | P1 | Fehlende Pflichtspalte fail-closed | Datei ohne Spalte `l` (bzw. parametrisiert `t`/`o`/`h`) → Fehler mit Dateiname und Spaltenname `l`. |
| T30.05 | P1 | Spaltenmapping am echten Kopfzeilenformat | Kopf `c,h,l,n,o,t,v,…`, Zeile `c=10,h=12,l=9,o=11,t=2026-01-05 09:30:00,v=100` → Loader liefert `o=11,h=12,l=9`, Zeitpunkt 2026-01-05 09:30 UTC; Zusatzspalten ignoriert. |
| T30.06 | P1 | `build_series`-Transformation gespiegelt und gezählt | Fixture: 5 Rohzeilen (1× ungültiger Zeitpunkt, 2× gleicher Zeitpunkt mit unterschiedlichem `l`, Reihenfolge vertauscht) → 3 Bars, strikt aufsteigend, Duplikat behält letzte Zeile, Zähler `rows_dropped_nat=1`, `rows_dropped_duplicate_t=1`. |
| T30.07 | P1 | Ungültige OHLC fail-closed | Fixture mit `o=0` (parametrisiert: negatives `h`, leeres/`NaN`-`l`) → Fehler, der Datei und Wert nennt. |
| T30.08 | P1 | Zeitrahmen→Minuten-Mapping | `{5Min:5, 15Min:15, 1Hour:60}`; unbekannter Zeitrahmen (`2Hour`) → Fehler. |
| T30.09 | P2 | Barrierepreise je Hebel/Richtung bei Eintritt 100 | Long: 95,0 / 96,666… / 97,5 / 98,0 für Hebel 20/30/40/50; Short: 105,0 / 103,333… / 102,5 / 102,0 (Toleranz 1e-9 relativ). |
| T30.10 | P2 | Barriere-Grenze Long (Gleichheit = KO) | Eintritt 100, Hebel 20: `low=95,0` → KO in dieser Bar; `low=95,01` → kein KO in dieser Bar. |
| T30.11 | P2 | Barriere-Grenze Short (Gleichheit = KO) | Eintritt 100, Hebel 20: `high=105,0` → KO; `high=104,99` → kein KO (analog Hebel 50: 102,0 vs. 101,99). |
| T30.12 | P2 | KO in der Einstiegskerze selbst | Bar 0: `o=100,h=101,l=94` → Long Hebel 20 `bars_to_ko=1`, `ko_idx=0`, `elapsed_min=timeframe_minutes`; Short mit `h=106` analog `bars_to_ko=1`. |
| T30.13 | P2 | KO erst in Folkerze (hebelspezifisch) | Eintritt 100; Bar 0 `l=99`, Bar 1 `l=97,9`, Bar 2 `l=94`: Hebel 50 → `bars_to_ko=2`; Hebel 40 (97,5) → 3 (korrigiert 2026-12-12 durch PM nach Coder-Befund: Low 97,9 in Bar 1 liegt über 97,5); Hebel 20 (95,0) → 3. |
| T30.14 | P2 | Erste bruchende Kerze gewinnt | Brüche in Bar 1 und Bar 3 → gemeldet wird Bar 1, spätere ignoriert. |
| T30.15 | P2 | Kein KO bis Datenende (Zensur) | 3 Bars (`15Min`, `t=0/15/30`, kein Bruch für Hebel 20 Long ab Eintritt 0) → `ko=false`, `censored=true`, `bars_to_ko`/`elapsed_min` leer, `obs_bars=3`, `obs_elapsed_min=45`, `obs_trading_min=45`. |
| T30.16 | P2 | Einstieg in letzter Bar | `i=N-1`: Bruch in dieser Bar → `bars_to_ko=1`; ohne Bruch → zensiert mit `obs_bars=1`. |
| T30.17 | P2 | Minuten-Umrechnung je Zeitrahmen (lückenlos) | KO bei `bars_to_ko=3` mit exakt `timeframe_minutes`- Abstand der Zeitstempel → `elapsed_min` = 15 (`5Min`) / 45 (`15Min`) / 180 (`1Hour`), identisch zu `elapsed_trading_min`. |
| T30.18 | P2 | `elapsed_min` ist Kalenderzeit (mit Lücke) | `5Min`-Fixture, KO in Folkerze, Zeitstempel-Differenz `t_j-t_i=25` min (Lücke) → `bars_to_ko=2`, `elapsed_min=30`, `elapsed_trading_min=10` (beide Spalten nebeneinander verriegelt). |
| T30.19 | P2 | Eintrittspreis ist Open, nicht Close | Bar 0: `o=100,l=96,c=100` → Long Hebel 20 kein KO (Barriere 95), Hebel 50 KO (Barriere 98) in Bar 0; Close-Wert ändert daran nichts. |
| T30.20 | P2 | Monotonie der KO-Dauer über Hebel | Long, Eintritt 100, fallende Lows `99 / 98,5 / 97,8 / 96 / 94` → `bars_to_ko` Hebel 20/30/40/50 = 5/4/4/3 (nicht steigend); Short gespiegelt mit steigenden Highs `101/102/103/106/110` → 4/4/3/2 (korrigiert 2026-12-12 durch PM nach Coder-Befund: High 102 in Bar 1 erreicht Hebel-50-Barriere 102,0, Gleichheit = KO). |
| T30.21 | P3 | Perzentile/Median an Mini-Serie (nur KO) | KO-Dauern `[1..10]` → `n_ko=10`, Median/p50=5,5, Mittel=5,5, p10=1,9, p25=3,25, p75=7,75, p90=9,1 (lineare Interpolation). |
| T30.22 | P3 | Nenner & KO-only-Lagewerte | 4 Einstiege: KO bei 1 und 5 Kerzen, 2 zensiert → `n_einstiege=4`, `n_ko=2`, `ko_share=0,5`, `censored_share=0,5`, Median nur KO = 3,0 Kerzen, Anteile ≤1/5/20/60 = 0,25/0,5/0,5/0,5 (von allen Einstiegen); Minuten-Median aus `elapsed_min` der 2 KO-Fälle analog. |
| T30.23 | P3 | Gruppe ohne KO | Alle Einstiege zensiert → `n_ko=0`, sämtliche Lagewerte leer (kein 0), `ko_share=0`, `censored_share=1`, Anteile ≤… = 0. |
| T30.24 | P3 | Gruppierung ohne Vermischung | Records zweier Ticker mit gleichen Schlüsseln → getrennte Gruppenzeilen mit korrekten `n_einstiege` je Ticker; Primärgruppen entstehen erst durch Poolen über Ticker. |
| T30.25 | P3 | Gepoolt-über-Zeitrahmen-Ebene | Gepoolte Summary (Hebel×Richtung) enthält `bars_*`-Lagewerte, Minutenfelder leer (nicht gemischt/gemittelt). |
| T30.26 | P4 | Kaplan-Meier Mini-Beispiel mit Zensur | Beobachtungen: KO@1 ×1, KO@2 ×2, zensiert@2 ×1, KO@3 ×1, zensiert@4 ×1 → `at_risk=[6,5,2,1]`, `n_events=[1,2,1,0]`, `n_censored_at_k=[0,1,0,1]`, `S=[0,8333…, 0,5, 0,25, 0,25]` für `k=1..4`. |
| T30.27 | P4 | KM-Randfälle: alle KO / alle zensiert | KO-Zeiten `[1,2,2]` → `S(1)=2/3`, `S(2)=0`. Zwei Zensuren@3 → `S(1)=S(2)=S(3)=1`, Ereignisse 0. |
| T30.28 | P4 | KM-Horizonte & Median-Überleben | Aus T30.26: `S(1)=0,8333…`, Median-Überleben = 2 (erstes `k` mit `S<=0,5`); `S(5)` leer, weil maximale Beobachtungszeit 4 < 5 (kein Fortschreiben über das Datenende). |
| T30.29 | P5 | End-to-End auf Mini-Inventur (Fixture) | Temporäres Mini-Rohdatenverzeichnis (1 Ticker × 1 Zeitrahmen, 2 Bars mit handgerechnetem Bruch) → Runner schreibt Per-Entry-Zeilen = Bars × 8, Primär-Summary-Zeilen = 8, Manifest mit 1 Datei (Zeilen/Hash); KO-Zahlen stimmen mit Handrechnung der Fixture überein. (Produktiv-Standard bleibt die 27er-Matrix; die Matrix ist parametrisierbar nur für Tests.) |
| T30.30 | P5/P7 | Inventur des echten Bestands | `inventory_raw_data` auf dem real aufgelösten `raw_data` → exakt 27 Dateien (9×3, Namen wie 1.1), je Datei `rows_raw` = Datenzeilen ohne Kopfzeile (Ist-Befund 2026-12-12: je 2.000, `wc -l` = 2.001), strikt aufsteigende Zeitstempel, Hash vorhanden; Abweichung vom Ist-Befund wird als Befund gemeldet, nicht geglättet. |
| T30.31 | P5/P7 | Summenprobe Summary ↔ Roh-Ergebnisse | Aus `a30_per_entry.csv` unabhängig neu aggregiert: je Gruppe `n_einstiege`/`n_ko`/`n_censored` und Anteile ≤1/5/20/60 stimmen mit beiden Summary-CSVs überein (exakt bei Zählern, ≤1e-12 bei Anteilen); Primärwerte = Summe der Tickerwerte je Schlüssel; Gesamtzeilen Per-Entry = Σ `n_bars` × 8 aus dem Manifest. |
| T30.32 | P5/P7 | Determinismus | Zweiter Lauf (Fixtures bzw. Vollbestand) in zweites Ausgabeverzeichnis → Summary-, Per-Entry-, Survival-CSVs und Manifest byte-identisch (Hash-Vergleich). |
| T30.33 | P5 | Fail-closed ohne Teil-Artefakte | Lauf gegen unvollständiges Inventur-Fixture (s. T30.02) → Abbruch **vor** Schreiben von Summary/Report; im Ausgabeverzeichnis entsteht keine als vollständig erkennbare Summary. |

### 4. Datenmengen, Laufzeit-Schätzung und Ausführung

- **Datenmenge (belegt):** 27 Dateien × je 2.000 Datenzeilen (Ist-Befund `wc -l` = 2.001 inkl. Kopfzeile, alle 27 Dateien gleich) = **54.000 Bars**. Je Bar 8 Kombinationen (4 Hebel × 2 Richtungen) → **432.000 Per-Entry-Records**. Summary-Zeilen: 24 + 216 + 8; Survival-Primärtabelle höchstens 24 × 2.000 `k`-Werte (real weniger). Speicher je Datei trivial (2.000 Bars); die Ergebnis-CSV ist der größte Schreibposten.
- **Rechnerisch:** Naiver Vorwärtsscan je Eintrag bis zum ersten Bruch ist im Worst Case ~432k × Ø~1.000 Bars ≈ 4×10⁸ Barprüfungen in Python **zu langsam**; mit frühem Abbruch bei KO (bei hohem Hebel typisch nach wenigen Bars) deutlich weniger, für Hebel 20/Zensuren aber bis 2.000 Bars je Eintrag. **Festlegung für P5:** Zuerst Korrektheit mit einfacher Schleife + Benchmark auf 1 Datei; falls die Hochrechnung > ~10 min ergibt, vektorisierte Suche (`numpy`-Booleans/`argmax` je Eintrag über die bereits im Projekt genutzte Bibliothek) als Refactor bei unveränderten Tests. **Laufzeit-Schätzung (AN6, unverbindlich):** vektorisiert wenige Minuten inkl. CSV-Schreiben, naive Schleife zweistelliger Minutenbereich — verbindlich erst die Messung in P5; Abbruchkriterium/Timeout meldet der Experimenter dem PM, kein stilles Kürzen des Datenumfangs.
- **Tests ausführen** (Repo-Root, Stil wie A28-P2; `<datum>` = tatsächlicher Verzeichnisname):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/<datum>_a30_ko001/tests \
  -p 'test_*.py' -v
```

- **Voll-Lauf ausführen:**

```bash
python3 rl_trader/experiments/<datum>_a30_ko001/run_a30_ko.py
# optional: --data-root <pfad-mit-raw_data>  (Standard: Auflösung wie env._find_data_root)
python3 rl_trader/experiments/<datum>_a30_ko001/make_a30_report.py
```

Beide Skripte schreiben relativ zu ihrem eigenen Verzeichnis (`results/` bzw. `reports/`), unabhängig vom Aufrufort. Vor dem Voll-Lauf muss die Testsuite grün sein (Red-Green-Reihenfolge je Paket); der Voll-Lauf startet erst nach `freigabe: true` der Projektleitung (Gate in den Akzeptanzkriterien, hier nicht gesetzt).

- **Abhängigkeiten:** Nur Projektbestand (`pandas`, `numpy`, `matplotlib` — in `env.py`/Chart-Skripten bereits verwendet, lokal beobachtet: pandas 2.2.3, numpy 2.4.6, matplotlib 3.10.0). Keine neuen Abhängigkeiten; falls `matplotlib` im Ausführungs-Env fehlen sollte, erzeugt P6 die CSVs/den Report-Text trotzdem und meldet die fehlenden Grafiken als offenen Punkt (kein stiller Ersatz).

# Testfälle (TDD)

Detailtestfälle T30.01 bis T30.33 mit handgerechneten Erwartungswerten: siehe Abschnitt „## Plan und Umsetzungspakete“, Teil 3 (dort sind auch die unten nur noch referenzierten Pflichtfälle Barriereformeln je Hebel, KO in Einstiegskerze/Folkerze, Zensur, Minuten 5/15/60, Perzentile, Kaplan-Meier, Monotonie, 27-Datei-Inventur fail-closed, Summenprobe und Determinismus einzeln nummeriert). Keine Doppelpflege an dieser Stelle.

# Kontext

- [F23: KO-Dauer je Hebel](/features/f23-ko-dauer-je-hebel.md), [US-9](/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md).
- Vorgänger/Abgrenzung: A14 (KO-/Hebel-Disziplin, distanzbasiert), A26/V9 (KO-Begrenzung in der Strategie, Env-Logik), A29 (Verhältnis-Optimierung 1Hour vs. 15Min). A30 ändert die Handelslogik nicht, sondern misst isoliert die Preisbarriere über der Zeit.
- Technik: `rl_trader/env.py` (`TIMEFRAME_CHOICES = ("1Hour", "15Min", "5Min")`, `build_series`/Rohdaten in `raw_data/`, 27 Dateien) — nur als Datenquelle/Spaltenbeleg lesen, nicht ändern. Python/pandas-Umfeld des Projekts, keine neuen Abhängigkeiten ohne vorherige Begründung.

# Betroffene Dateien

- Neu: `wissen/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md` (diese Datei), `wissen/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md`, `wissen/features/f23-ko-dauer-je-hebel.md`, Einträge in `wissen/features.md`, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/entscheidungen/log.md`.
- Neu bei Umsetzung (isoliert): `rl_trader/experiments/<datum>_a30_ko001/` (Skript, Tests, Ergebnis-/Summary-CSVs, `a30_ko_report.md`, Grafiken; genaue Namen durch planner).
- Nur lesend: `raw_data/*.csv` (27 Dateien, Projekt-Root), `rl_trader/env.py` (Spalten-/Zeitrahmenbeleg).
- Ausdrücklich unverändert: `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, alle bestehenden Runs/Reports.

# Ergebnisse

- 2026-12-12 (PM): Konzeption erstellt und durch die Projektleitung in 4 Punkten bestätigt (Einstieg je Kerze Long+Short; reine Preisbarriere; alle 27 Dateien; Verteilung + Überlebenskurve). Nächster Schritt: Planung durch `planner` (TDD-Pakete/Testfälle), danach Status `geplant`; Umsetzung erst nach Freigabe der Projektleitung.
- 2026-12-12 (planner/PM): Planung abgeschlossen — 7 Pakete P1–P7 (~22 h, P1–P4 parallelisierbar, P5–P7 sequenziell), 33 TDD-Testfälle T30.01–T30.33 mit Handwerten; Festlegungen/Annahmen AN1–AN7 und Pfadkorrektur `raw_data/` (Projekt-Root) im Plan §1 dokumentiert. Status durch PM auf `geplant` gesetzt; `freigabe` weiterhin nicht gesetzt (fail-closed) — Umsetzung erst nach `freigabe: true` durch die Projektleitung.
- 2026-12-12 (coder/PM): **P1 abgeschlossen** — `ko_data.py` (`resolve_raw_dir`, 9×3-Inventur mit Hash/Zählern, `load_series` mit `t,o,h,l`-Pflichtspalten und gezählter Transformation) + `tests/test_ko_data.py` (T30.01–T30.08 + 2 `resolve_raw_dir`-Zusatztests, vom PM unabhängig nachgefahren: 10 tests OK). Plausibilisierung am echten Bestand: 27 Dateien × 2.000 Zeilen = 54.000 Bars, 0 NaT-/Duplikat-Drops (formaler T30.30-Nachweis bleibt P5/P7). Bewusste Mini-Abweichung: Kandidaten-Auflösung ohne `prepared_data/`-Bedingung im zweiten Durchlauf, per Test verriegelt. Freigabe (`freigabe: true`) war zuvor durch die Projektleitung in der App gesetzt und vom PM verifiziert worden; P2 läuft parallel weiter.
- 2026-12-12 (coder/PM): **P2 abgeschlossen** — `ko_measure.py` (`barrier_price`, `measure_entries`, 18-Felder-Per-Entry-Schema: `ticker, timeframe, entry_idx, entry_time, entry_open, direction, leverage, barrier_price, ko, censored, ko_idx, ko_time, bars_to_ko, elapsed_min, elapsed_trading_min, obs_bars, obs_elapsed_min, obs_trading_min`) + `tests/test_ko_measure.py` (T30.09–T30.20); Gesamtsuite vom PM nachgefahren: 22 tests OK. **Plan-Korrekturen durch PM akzeptiert und in der Tabelle oben berichtigt** (Fixtures unverändert): T30.13 Hebel 40 = 3 statt 2 (Low 97,9 > Barriere 97,5 in Bar 1), T30.20 Short/Hebel 50 = 2 statt 3 (High 102 = Barriere 102,0, Gleichheit zählt); Monotonie über Hebel bleibt in beiden Fällen gewahrt. `env.py`/`train_rl.py`/`eval_rl.py` unverändert.
- 2026-12-12 (coder/PM): **P3 abgeschlossen** — `ko_aggregate.py` + `tests/test_ko_aggregate.py` (T30.21–T30.25, 5 Tests; vom PM nachgefahren). Feld-Konstanten `PRIMARY_FIELDS`/`BY_TICKER_FIELDS`/`POOLED_BARS_FIELDS`: Gruppen (24/216/8) mit `n_einstiege/n_ko/n_censored`, `ko_share/censored_share`, `anteil_ko_le_1/5/20/60` (Nenner `n_einstiege`), `bars_to_ko_*`/`elapsed_min_*` (Mittel/Median/p10/p25/p75/p90, nur KO, `None` in gepoolter Minuten-Ebene bzw. bei `n_ko=0`), deterministische Sortierung. Zusatz-Sanitycheck des coder gegen echte P2-Records fehlerfrei.
- 2026-12-12 (coder/PM): **P4 abgeschlossen** — `ko_survival.py` + `tests/test_ko_survival.py` (T30.26–T30.28 + Zusatztests, 7 Tests; Gesamtsuite vom PM nachgefahren: 34 tests OK). API: `kaplan_meier_table(observations)` mit `KM_FIELDS=(k, at_risk, n_events, n_censored_at_k, survival)`, `survival_at_horizons` (1/5/20/60, `None` jenseits der Maximalbeobachtung), `median_survival`, `observations_from_records`. Keine Planabweichung; `env.py`/`train_rl.py`/`eval_rl.py` unverändert.
- 2026-12-12 (experimenter/PM): **P5 abgeschlossen** — `run_a30_ko.py` + `tests/test_a30_run_integration.py` (T30.29–T30.33; Gesamtsuite vom PM nachgefahren: 39 tests OK); Voll-Lauf über alle 27 Dateien ausgeführt: `results/a30_per_entry.csv` (432.000 Einträge = 54.000 Bars × 8), Summaries primär 24 / je Ticker 216 / gepoolt 8 Zeilen, `a30_survival_primary.csv` (46.944 Zeilen) + Horizonte je Ticker (216), `data_manifest.json` (27 Dateien, je 2.000 Bars, 0 NaT-/Duplikat-Drops, SHA-256 je Datei). `env.py`/`train_rl.py`/`eval_rl.py` unverändert. Danach P6 (Report/Grafiken nur aus den CSVs) an `experimenter`, danach P7 Abnahme-Nachrechnung (`tester`). Ergänzung experimenter (P5-Details): TDD Red per `ModuleNotFoundError: run_a30_ko` nachgewiesen, dann Green — neue Integrationssuite T30.29 (Mini-E2E 1×1, Handwerte), T30.30 (echte Inventur 27×2.000, Hash-Abgleich, strikt aufsteigend), T30.31 (Summenprobe Fixture Summary↔Per-Entry + Primär=Summe je Ticker), T30.32 (Determinismus Fixture), T30.33 (fail-closed ohne Teil-Summary) = 5 neue Tests, Gesamtsuite 39/39 grün. Benchmark vor Voll-Lauf: 1 Datei (`AAPL_5Min_tool.csv`, langsamste Zeitrahmenklasse) über Runner 6,6 s → Hochrechnung ×27 ≈ 3,0 min, mit Verdopplung für parallele CPU-Last ≈ 6 min < 10 min, daher **keine** Vektorisierung (P2–P4-Semantik/Code unverändert). Voll-Lauf real 1m17s (Zweitlauf Determinismus-Check in `/tmp/opencode` 2m01s, alle 6 CSVs + Manifest per `cmp` byte-identisch). Ist-Zeilenzahlen Datenzeilen (`wc -l` inkl. Kopf): `a30_per_entry.csv` 432.000 (432.001), `a30_summary_primary.csv` 24 (25), `a30_summary_by_ticker.csv` 216 (217), `a30_summary_pooled_bars.csv` 8 (9), `a30_survival_primary.csv` 46.944 (46.945), `a30_survival_by_ticker_horizons.csv` 216 (217); Manifest-Summen 27 Dateien / 54.000 Rohzeilen / 54.000 Bars / 0 Drops. Abweichungen: keine fachliche — nur konkrete Festlegungen (Manifest im Experiment-Root `data_manifest.json` neben `results/` wie Plan §1.3/P5; Booleans in CSV als `True`/`False`; Horizont-Felder `survival_1/5/20/60` + `median_survival`); `README.md` im A30-Baum um Startbefehle ergänzt; kein Commit (PM).
