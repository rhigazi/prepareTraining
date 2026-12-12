# A30: Zeit bis zum Knockout je Hebel – Report (P6)

Deskriptives Experiment auf allen 27 Rohdateien (9 Ticker × 3 Zeitrahmen). Dieser Report (Paket P6) liest ausschließlich die Ergebnis-CSVs in `results/` und `data_manifest.json`; es wurde nichts neu gemessen. Alle Kennzahlen unten stehen direkt in den Summary-CSVs, jede Zahl hat ihren Nenner (`n_einstiege` bzw. `n_ko`) dabei.

Konfigurationsversion: `a30_ko001-config-v1`; Konventionsversion: `a30_ko001-conventions-v1`.

## 1. Datenlage

- Dateien: **27** (9 Ticker × 3 Zeitrahmen), Bars gesamt: **54.000**, Rohzeilen: **54.000**.
- Drops bei der Transformation: `NaT` = **0**, doppelte Zeitstempel = **0** (also 0 Drops).
- Per-Entry-Zeilen: **432.000** (Bars × 8 Kombinationen aus 4 Hebeln × 2 Richtungen, s. Summenprobe in Abschnitt 6).

| Zeitrahmen | Ticker (Dateien) | Bars | Zeitraum (erster bis letzter Zeitstempel) | Drops NaT/Duplikat |
|---|---|---|---|---|
| 5Min | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2026-09-29T15:45:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |
| 15Min | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2026-07-20T15:45:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |
| 1Hour | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2025-09-17T14:00:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |

Die vollständige Dateiliste mit Zeiträumen und SHA-256-Hashes je Datei steht im Anhang (Abschnitt 8), Quelle ist `data_manifest.json`. **Wichtig für den Zeitrahmen-Vergleich:** Die drei Zeitrahmen decken unterschiedliche Kalenderzeiträume ab (s. Tabelle oben) – Unterschiede zwischen den Zeitrahmen sind daher nicht allein ein Zeitrahmen-Effekt, sondern mischen Zeitraum/Regime mit.

## 2. Methode und Konventionen

- **Einstieg:** hypothetisch zum **Open jeder Kerze** (`entry = open[i]`), Long und Short getrennt, je Hebel 20/30/40/50 (8 Kombinationen je Bar). Keine Strategie-Signale, keine echten Trades.
- **Reine Preisbarriere** mit Abstand `1/Hebel` (20x: 5 %, 30x: 3,33 %, 40x: 2,5 %, 50x: 2 %), ohne Gebühren/Spread/SL/TP/BE/Trail und ohne Zertifikatslogik: Long-KO bei `Low ≤ Einstieg × (1 − 1/Hebel)`, Short-KO bei `High ≥ Einstieg × (1 + 1/Hebel)` (Gleichheit zählt als Bruch).
- **Erste bruchende Kerze ab Einstiegskerze entscheidet;** `bars_to_ko = j − i + 1` (Bruch in der Einstiegskerze selbst = 1).
- **`elapsed_min` = Kalenderzeit** von Kerzenstart des Einstiegs bis zum **Kerzenende der KO-Kerze** (AN1: `t` = Kerzenstart-Annahme; AN2: Anrechnung am Kerzenende = Obergrenze innerhalb der Kerze, weil OHLC den Bruchzeitpunkt nicht hergibt). AN3: Kalenderzeit schließt Nacht-/Wochenend-/Fehlbaren-Lücken ein – Kalender-Mediane enthalten also Tage ohne Handel; als Hilfsspalte existiert je Einstieg `elapsed_trading_min = bars_to_ko × Zeitrahmen-Minuten` (reine Barzeit ohne Lücken).
- **Zensur:** Kein Bruch bis zur letzten Bar ⇒ `ko=false`, `censored=true`, Dauerfelder leer; Beobachtungslänge wird mitgeführt (`obs_bars` inkl. Einstiegskerze). Zensierte Einstiege gehen nicht in die Perzentile ein, wohl aber in alle Nenner/Anteile.
- **Lagewerte (Median/Mittel)** gelten **nur für KO-Fälle** (Nenner `n_ko`) und sind nur zusammen mit dem KO-Anteil (`n_ko/n_einstiege`) interpretierbar. **Anteile ≤1/5/20/60 Kerzen** haben immer **alle Einstiege** als Nenner (`n_einstiege`).
- **Ebenen:** 24 Primärgruppen (Hebel × Zeitrahmen × Richtung, Ticker gepoolt; je Gruppe `n_einstiege` in der Tabelle), 216 Gruppen je Ticker, 8 gepoolte Kerzen-Gruppen (Hebel × Richtung über alle Zeitrahmen; Minutenfelder dort bewusst leer, weil Minuten über Zeitrahmen nicht mischbar sind).
- **Kaplan-Meier (diskret, Zeitachse = Kerzen ab Einstieg):** `S(0)=1`, `S(k)=S(k−1)·(1−d(k)/at_risk(k))` mit `at_risk(k)` = Einstiege mit Beobachtungszeit ≥ k; in `k` zensierte Einstiege bleiben in `k` im Risikoset und werden erst danach entfernt. Keine Extrapolation über die maximale Beobachtungszeit hinaus.
- **Überlappende hypothetische Einstiege** (Einstieg an jeder Kerze, dieselben Kursbewegungen mehrfach gezählt) sind **keine unabhängigen Trades** – die Anteile sind deskriptive Häufigkeiten über Einstiegspunkte, keine Trefferquoten einer Strategie.

## 3. Grafiken

Alle Grafiken: PNG mit 300 DPI in `reports/figs/`.

![Überlebenskurven je Zeitrahmen und Richtung](figs/a30_fig_survival.png)

**Abbildung 1 – `a30_fig_survival.png`:** Überlebenskurven (Kaplan-Meier) in 6 Teilbildern (3 Zeitrahmen × 2 Richtungen), je 4 Linien für Hebel 20/30/40/50, Daten aus `a30_survival_primary.csv` (`k` gegen `survival`, `S(0)=1` angesetzt, Hilfslinien bei k=1/5/20/60). Große `k`-Werte sind dünn besetzt (wenige Einstiege haben so lange Beobachtungszeit) – die Kurvenenden bei großem `k` nicht überinterpretieren.

![Median der KO-Dauer in Kerzen](figs/a30_fig_median_bars.png)

**Abbildung 2 – `a30_fig_median_bars.png`:** Median der KO-Dauer in Kerzen je Hebel × Zeitrahmen (Long/Short in zwei Panels, Daten `bars_to_ko_median` aus `a30_summary_primary.csv`). **Die Mediane gelten nur für KO-Fälle** (Nenner `n_ko` je Gruppe in Abschnitt 4.1) und müssen neben den KO-Anteilen (Abschnitt 4.1 / Abbildung 4) gelesen werden – ein kleines Median bei kleinem KO-Anteil beschreibt nur die wenigen schnellen KO-Fälle.

![Median der KO-Dauer in Kalender-Minuten](figs/a30_fig_median_minutes.png)

**Abbildung 3 – `a30_fig_median_minutes.png`:** Median der KO-Dauer in **Kalender-Minuten** je Hebel × Zeitrahmen (Long/Short in zwei Panels, Daten `elapsed_min_median` aus `a30_summary_primary.csv`; AN3: inkl. Nacht/Wochenende). **Nur KO-Fälle** (Nenner `n_ko` je Gruppe in Abschnitt 4.1); Kerzen- und Minuten-Mediane nicht verwechseln (Abschnitt 5).

![KO-Anteil je Hebel und Zeitrahmen](figs/a30_fig_ko_share.png)

**Abbildung 4 – `a30_fig_ko_share.png`:** KO-Anteil `n_ko/n_einstiege` je Hebel × Zeitrahmen (Long/Short getrennt; Nenner je Primärgruppe in Abschnitt 4.1). Der Rest ist bis zum Datenende zensiert, nicht „überlebt für immer“.

## 4. Kerntabellen

### 4.1 Primär (24 Gruppen: Hebel × Zeitrahmen × Richtung, Ticker gepoolt)

Median/Mittel nur über KO-Fälle (Nenner `n_ko`); Anteile ≤1/5/20/60 und KO-/Zensur-Anteile über alle Einstiege (Nenner `n_einstiege`). Minuten = Kalender-Minuten (`elapsed_min`, s. AN1–AN3).

| Hebel | Zeitrahmen | Richtung | n_einstiege | n_ko | KO-Anteil | zensiert (n / Anteil) | Median Kerzen (nur KO) | Mittel Kerzen (nur KO) | Median Minuten (nur KO) | Mittel Minuten (nur KO) | ≤1 | ≤5 | ≤20 | ≤60 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 5Min | Long | 18.000 | 7.336 | 40,76 % | 10.664 / 59,24 % | 508 | 588,9 | 11.505 | 14.419,1 | 0,01 % | 0,06 % | 0,40 % | 1,04 % |
| 20 | 5Min | Short | 18.000 | 8.004 | 44,47 % | 9.996 / 55,53 % | 541 | 684,6 | 14.002,5 | 17.691,6 | 0,00 % | 0,04 % | 0,37 % | 2,01 % |
| 20 | 15Min | Long | 18.000 | 9.501 | 52,78 % | 8.499 / 47,22 % | 400 | 504,1 | 30.150 | 37.801,5 | 0,01 % | 0,12 % | 0,53 % | 2,96 % |
| 20 | 15Min | Short | 18.000 | 10.363 | 57,57 % | 7.637 / 42,43 % | 264 | 371,0 | 20.085 | 27.993,7 | 0,00 % | 0,17 % | 1,38 % | 5,51 % |
| 20 | 1Hour | Long | 18.000 | 11.463 | 63,68 % | 6.537 / 36,32 % | 98 | 160,1 | 27.360 | 44.274,7 | 0,03 % | 0,52 % | 5,84 % | 21,23 % |
| 20 | 1Hour | Short | 18.000 | 15.517 | 86,21 % | 2.483 / 13,79 % | 117 | 231,8 | 32.940 | 64.800,5 | 0,03 % | 0,69 % | 7,53 % | 26,89 % |
| 30 | 5Min | Long | 18.000 | 9.143 | 50,79 % | 8.857 / 49,21 % | 337 | 490,3 | 8.635 | 12.166,6 | 0,01 % | 0,14 % | 0,81 % | 3,28 % |
| 30 | 5Min | Short | 18.000 | 11.487 | 63,82 % | 6.513 / 36,18 % | 337 | 488,4 | 9.715 | 12.826,4 | 0,01 % | 0,11 % | 1,11 % | 4,01 % |
| 30 | 15Min | Long | 18.000 | 11.654 | 64,74 % | 6.346 / 35,26 % | 228 | 356,3 | 18.472,5 | 27.119,2 | 0,02 % | 0,26 % | 1,82 % | 10,64 % |
| 30 | 15Min | Short | 18.000 | 13.062 | 72,57 % | 4.938 / 27,43 % | 164 | 276,7 | 11.610 | 21.044,8 | 0,02 % | 0,48 % | 3,54 % | 14,87 % |
| 30 | 1Hour | Long | 18.000 | 13.332 | 74,07 % | 4.668 / 25,93 % | 56 | 118,3 | 15.840 | 32.752,9 | 0,12 % | 2,14 % | 16,74 % | 38,62 % |
| 30 | 1Hour | Short | 18.000 | 16.485 | 91,58 % | 1.515 / 8,42 % | 64 | 158,6 | 18.600 | 44.146,0 | 0,13 % | 2,72 % | 19,47 % | 44,58 % |
| 40 | 5Min | Long | 18.000 | 9.988 | 55,49 % | 8.012 / 44,51 % | 241,5 | 420,2 | 5.790 | 10.409,8 | 0,01 % | 0,22 % | 1,38 % | 6,45 % |
| 40 | 5Min | Short | 18.000 | 13.453 | 74,74 % | 4.547 / 25,26 % | 237 | 375,6 | 7.060 | 9.874,7 | 0,02 % | 0,34 % | 2,36 % | 8,45 % |
| 40 | 15Min | Long | 18.000 | 13.007 | 72,26 % | 4.993 / 27,74 % | 140 | 282,4 | 10.260 | 21.660,5 | 0,03 % | 0,68 % | 5,19 % | 20,06 % |
| 40 | 15Min | Short | 18.000 | 14.302 | 79,46 % | 3.698 / 20,54 % | 109 | 213,9 | 8.610 | 16.377,2 | 0,07 % | 1,27 % | 7,26 % | 25,83 % |
| 40 | 1Hour | Long | 18.000 | 14.408 | 80,04 % | 3.592 / 19,96 % | 37 | 96,5 | 10.140 | 26.786,0 | 0,32 % | 5,81 % | 27,63 % | 50,29 % |
| 40 | 1Hour | Short | 18.000 | 16.881 | 93,78 % | 1.119 / 6,22 % | 40 | 118,9 | 11.220 | 33.040,1 | 0,34 % | 6,66 % | 31,43 % | 56,34 % |
| 50 | 5Min | Long | 18.000 | 10.991 | 61,06 % | 7.009 / 38,94 % | 173 | 354,9 | 4.420 | 8.874,0 | 0,01 % | 0,41 % | 2,61 % | 11,71 % |
| 50 | 5Min | Short | 18.000 | 14.561 | 80,89 % | 3.439 / 19,11 % | 191 | 304,8 | 5.640 | 8.129,3 | 0,02 % | 0,66 % | 3,86 % | 12,62 % |
| 50 | 15Min | Long | 18.000 | 13.815 | 76,75 % | 4.185 / 23,25 % | 100 | 229,4 | 8.505 | 17.668,1 | 0,06 % | 1,44 % | 9,62 % | 29,16 % |
| 50 | 15Min | Short | 18.000 | 15.077 | 83,76 % | 2.923 / 16,24 % | 79 | 174,5 | 7.005 | 13.476,9 | 0,13 % | 2,24 % | 11,78 % | 35,02 % |
| 50 | 1Hour | Long | 18.000 | 15.013 | 83,41 % | 2.987 / 16,59 % | 27 | 81,5 | 8.340 | 22.653,3 | 0,71 % | 10,23 % | 36,41 % | 58,38 % |
| 50 | 1Hour | Short | 18.000 | 17.116 | 95,09 % | 884 / 4,91 % | 28 | 96,4 | 8.520 | 26.805,5 | 0,75 % | 11,03 % | 40,65 % | 64,79 % |

Quelle: `results/a30_summary_primary.csv`.

### 4.2 Gepoolte Kerzen-Ebene (8 Gruppen: Hebel × Richtung über alle Zeitrahmen)

Nur Kerzen-Kennzahlen (Minuten über Zeitrahmen nicht mischbar, daher leer). Median/Mittel nur über KO-Fälle (Nenner `n_ko`).

| Hebel | Richtung | n_einstiege | n_ko | KO-Anteil | zensiert (n / Anteil) | Median Kerzen (nur KO) | Mittel Kerzen (nur KO) | ≤1 | ≤5 | ≤20 | ≤60 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | Long | 54.000 | 28.300 | 52,41 % | 25.700 / 47,59 % | 252 | 386,7 | 0,01 % | 0,23 % | 2,26 % | 8,41 % |
| 20 | Short | 54.000 | 33.884 | 62,75 % | 20.116 / 37,25 % | 233 | 381,3 | 0,01 % | 0,30 % | 3,09 % | 11,47 % |
| 30 | Long | 54.000 | 34.129 | 63,20 % | 19.871 / 36,80 % | 155 | 299,2 | 0,05 % | 0,85 % | 6,45 % | 17,51 % |
| 30 | Short | 54.000 | 41.034 | 75,99 % | 12.966 / 24,01 % | 154 | 288,5 | 0,05 % | 1,11 % | 8,04 % | 21,15 % |
| 40 | Long | 54.000 | 37.403 | 69,26 % | 16.597 / 30,74 % | 106 | 247,6 | 0,12 % | 2,24 % | 11,40 % | 25,60 % |
| 40 | Short | 54.000 | 44.636 | 82,66 % | 9.364 / 17,34 % | 108 | 226,7 | 0,14 % | 2,76 % | 13,68 % | 30,21 % |
| 50 | Long | 54.000 | 39.819 | 73,74 % | 14.181 / 26,26 % | 74 | 208,3 | 0,26 % | 4,03 % | 16,21 % | 33,08 % |
| 50 | Short | 54.000 | 46.754 | 86,58 % | 7.246 / 13,42 % | 80 | 186,5 | 0,30 % | 4,64 % | 18,76 % | 37,48 % |

Quelle: `results/a30_summary_pooled_bars.csv`. Die Zeitrahmen werden hier über ihre unterschiedlichen Kalenderzeiträume hinweg gepoolt – als grobe Kerzen-Größe lesen, nicht als kausaler Effekt.

### 4.3 Auszug je Ticker: Hebel 50 (kompakt; vollständig in der CSV)

KO-Anteil und Median-Kerzen (nur KO-Fälle) für Hebel 50 je Ticker × Zeitrahmen × Richtung. Je Zeile `n_einstiege` = 2.000 (Bars je Datei, s. Anhang), Nenner `n_ko` in der Tabelle. Alle 216 Gruppen (4 Hebel) stehen in `results/a30_summary_by_ticker.csv`; Überlebens-Horizontwerte je Ticker in `results/a30_survival_by_ticker_horizons.csv`.

| Ticker | Zeitrahmen | Richtung | n_einstiege | n_ko | KO-Anteil | Median Kerzen (nur KO) |
|---|---|---|---|---|---|---|
| AAPL | 5Min | Long | 2.000 | 1.816 | 90,80 % | 793 |
| AAPL | 5Min | Short | 2.000 | 1.776 | 88,80 % | 227 |
| AAPL | 15Min | Long | 2.000 | 1.415 | 70,75 % | 145 |
| AAPL | 15Min | Short | 2.000 | 1.921 | 96,05 % | 86 |
| AAPL | 1Hour | Long | 2.000 | 1.625 | 81,25 % | 34 |
| AAPL | 1Hour | Short | 2.000 | 1.979 | 98,95 % | 28 |
| AMZN | 5Min | Long | 2.000 | 1.675 | 83,75 % | 178 |
| AMZN | 5Min | Short | 2.000 | 1.922 | 96,10 % | 185,5 |
| AMZN | 15Min | Long | 2.000 | 1.882 | 94,10 % | 72,5 |
| AMZN | 15Min | Short | 2.000 | 1.808 | 90,40 % | 70 |
| AMZN | 1Hour | Long | 2.000 | 1.906 | 95,30 % | 19 |
| AMZN | 1Hour | Short | 2.000 | 1.953 | 97,65 % | 20 |
| DIA | 5Min | Long | 2.000 | 110 | 5,50 % | 466,5 |
| DIA | 5Min | Short | 2.000 | 1.660 | 83,00 % | 496 |
| DIA | 15Min | Long | 2.000 | 1.221 | 61,05 % | 259 |
| DIA | 15Min | Short | 2.000 | 1.145 | 57,25 % | 201 |
| DIA | 1Hour | Long | 2.000 | 1.383 | 69,15 % | 103 |
| DIA | 1Hour | Short | 2.000 | 1.759 | 87,95 % | 69 |
| GOOG | 5Min | Long | 2.000 | 1.664 | 83,20 % | 145,5 |
| GOOG | 5Min | Short | 2.000 | 883 | 44,15 % | 128 |
| GOOG | 15Min | Long | 2.000 | 1.876 | 93,80 % | 88 |
| GOOG | 15Min | Short | 2.000 | 1.441 | 72,05 % | 60 |
| GOOG | 1Hour | Long | 2.000 | 1.932 | 96,60 % | 25 |
| GOOG | 1Hour | Short | 2.000 | 1.764 | 88,20 % | 18 |
| JNJ | 5Min | Long | 2.000 | 1.008 | 50,40 % | 106 |
| JNJ | 5Min | Short | 2.000 | 1.853 | 92,65 % | 118 |
| JNJ | 15Min | Long | 2.000 | 1.635 | 81,75 % | 102 |
| JNJ | 15Min | Short | 2.000 | 1.919 | 95,95 % | 66 |
| JNJ | 1Hour | Long | 2.000 | 1.449 | 72,45 % | 28 |
| JNJ | 1Hour | Short | 2.000 | 1.977 | 98,85 % | 29 |
| JPM | 5Min | Long | 2.000 | 561 | 28,05 % | 107 |
| JPM | 5Min | Short | 2.000 | 1.927 | 96,35 % | 219 |
| JPM | 15Min | Long | 2.000 | 1.522 | 76,10 % | 110 |
| JPM | 15Min | Short | 2.000 | 1.361 | 68,05 % | 80 |
| JPM | 1Hour | Long | 2.000 | 1.630 | 81,50 % | 24,5 |
| JPM | 1Hour | Short | 2.000 | 1.827 | 91,35 % | 27 |
| MSFT | 5Min | Long | 2.000 | 1.820 | 91,00 % | 197 |
| MSFT | 5Min | Short | 2.000 | 1.910 | 95,50 % | 228 |
| MSFT | 15Min | Long | 2.000 | 1.227 | 61,35 % | 59 |
| MSFT | 15Min | Short | 2.000 | 1.969 | 98,45 % | 68 |
| MSFT | 1Hour | Long | 2.000 | 1.716 | 85,80 % | 19 |
| MSFT | 1Hour | Short | 2.000 | 1.993 | 99,65 % | 25 |
| NVDA | 5Min | Long | 2.000 | 1.898 | 94,90 % | 99 |
| NVDA | 5Min | Short | 2.000 | 696 | 34,80 % | 85,5 |
| NVDA | 15Min | Long | 2.000 | 1.898 | 94,90 % | 59 |
| NVDA | 15Min | Short | 2.000 | 1.535 | 76,75 % | 49 |
| NVDA | 1Hour | Long | 2.000 | 1.882 | 94,10 % | 16 |
| NVDA | 1Hour | Short | 2.000 | 1.869 | 93,45 % | 16 |
| V | 5Min | Long | 2.000 | 439 | 21,95 % | 172 |
| V | 5Min | Short | 2.000 | 1.934 | 96,70 % | 147,5 |
| V | 15Min | Long | 2.000 | 1.139 | 56,95 % | 87 |
| V | 15Min | Short | 2.000 | 1.978 | 98,90 % | 105,5 |
| V | 1Hour | Long | 2.000 | 1.490 | 74,50 % | 27 |
| V | 1Hour | Short | 2.000 | 1.995 | 99,75 % | 40 |

## 5. Interpretation (mit Nennern)

Jede Aussage unten nennt `n_einstiege` und – bei Lagewerten – `n_ko` der jeweiligen Gruppe. Zeitrahmen-Vergleiche immer mit dem Vorbehalt aus Abschnitt 1 lesen (unterschiedliche Kalenderzeiträume je Zeitrahmen; Kalender-Minuten inkl. Nacht/Wochenende, AN3).

- **Hebel 20, 5Min, Long:** Von 18.000 Einstiegen kam es bei 7.336 zum KO (40,76 %), 10.664 blieben zensiert (59,24 % von 18.000). Unter den 7.336 KO-Fällen: Median 508 Kerzen / 11.505 Kalender-Minuten, Mittel 588,9 Kerzen / 14.419,1 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,06 % / 0,40 % / 1,04 % von 18.000 Einstiegen.
- **Hebel 20, 5Min, Short:** Von 18.000 Einstiegen kam es bei 8.004 zum KO (44,47 %), 9.996 blieben zensiert (55,53 % von 18.000). Unter den 8.004 KO-Fällen: Median 541 Kerzen / 14.002,5 Kalender-Minuten, Mittel 684,6 Kerzen / 17.691,6 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,00 % / 0,04 % / 0,37 % / 2,01 % von 18.000 Einstiegen.
- **Hebel 20, 15Min, Long:** Von 18.000 Einstiegen kam es bei 9.501 zum KO (52,78 %), 8.499 blieben zensiert (47,22 % von 18.000). Unter den 9.501 KO-Fällen: Median 400 Kerzen / 30.150 Kalender-Minuten, Mittel 504,1 Kerzen / 37.801,5 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,12 % / 0,53 % / 2,96 % von 18.000 Einstiegen.
- **Hebel 20, 15Min, Short:** Von 18.000 Einstiegen kam es bei 10.363 zum KO (57,57 %), 7.637 blieben zensiert (42,43 % von 18.000). Unter den 10.363 KO-Fällen: Median 264 Kerzen / 20.085 Kalender-Minuten, Mittel 371,0 Kerzen / 27.993,7 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,00 % / 0,17 % / 1,38 % / 5,51 % von 18.000 Einstiegen.
- **Hebel 20, 1Hour, Long:** Von 18.000 Einstiegen kam es bei 11.463 zum KO (63,68 %), 6.537 blieben zensiert (36,32 % von 18.000). Unter den 11.463 KO-Fällen: Median 98 Kerzen / 27.360 Kalender-Minuten, Mittel 160,1 Kerzen / 44.274,7 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,03 % / 0,52 % / 5,84 % / 21,23 % von 18.000 Einstiegen.
- **Hebel 20, 1Hour, Short:** Von 18.000 Einstiegen kam es bei 15.517 zum KO (86,21 %), 2.483 blieben zensiert (13,79 % von 18.000). Unter den 15.517 KO-Fällen: Median 117 Kerzen / 32.940 Kalender-Minuten, Mittel 231,8 Kerzen / 64.800,5 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,03 % / 0,69 % / 7,53 % / 26,89 % von 18.000 Einstiegen.
- **Hebel 30, 5Min, Long:** Von 18.000 Einstiegen kam es bei 9.143 zum KO (50,79 %), 8.857 blieben zensiert (49,21 % von 18.000). Unter den 9.143 KO-Fällen: Median 337 Kerzen / 8.635 Kalender-Minuten, Mittel 490,3 Kerzen / 12.166,6 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,14 % / 0,81 % / 3,28 % von 18.000 Einstiegen.
- **Hebel 30, 5Min, Short:** Von 18.000 Einstiegen kam es bei 11.487 zum KO (63,82 %), 6.513 blieben zensiert (36,18 % von 18.000). Unter den 11.487 KO-Fällen: Median 337 Kerzen / 9.715 Kalender-Minuten, Mittel 488,4 Kerzen / 12.826,4 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,11 % / 1,11 % / 4,01 % von 18.000 Einstiegen.
- **Hebel 30, 15Min, Long:** Von 18.000 Einstiegen kam es bei 11.654 zum KO (64,74 %), 6.346 blieben zensiert (35,26 % von 18.000). Unter den 11.654 KO-Fällen: Median 228 Kerzen / 18.472,5 Kalender-Minuten, Mittel 356,3 Kerzen / 27.119,2 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,02 % / 0,26 % / 1,82 % / 10,64 % von 18.000 Einstiegen.
- **Hebel 30, 15Min, Short:** Von 18.000 Einstiegen kam es bei 13.062 zum KO (72,57 %), 4.938 blieben zensiert (27,43 % von 18.000). Unter den 13.062 KO-Fällen: Median 164 Kerzen / 11.610 Kalender-Minuten, Mittel 276,7 Kerzen / 21.044,8 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,02 % / 0,48 % / 3,54 % / 14,87 % von 18.000 Einstiegen.
- **Hebel 30, 1Hour, Long:** Von 18.000 Einstiegen kam es bei 13.332 zum KO (74,07 %), 4.668 blieben zensiert (25,93 % von 18.000). Unter den 13.332 KO-Fällen: Median 56 Kerzen / 15.840 Kalender-Minuten, Mittel 118,3 Kerzen / 32.752,9 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,12 % / 2,14 % / 16,74 % / 38,62 % von 18.000 Einstiegen.
- **Hebel 30, 1Hour, Short:** Von 18.000 Einstiegen kam es bei 16.485 zum KO (91,58 %), 1.515 blieben zensiert (8,42 % von 18.000). Unter den 16.485 KO-Fällen: Median 64 Kerzen / 18.600 Kalender-Minuten, Mittel 158,6 Kerzen / 44.146,0 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,13 % / 2,72 % / 19,47 % / 44,58 % von 18.000 Einstiegen.
- **Hebel 40, 5Min, Long:** Von 18.000 Einstiegen kam es bei 9.988 zum KO (55,49 %), 8.012 blieben zensiert (44,51 % von 18.000). Unter den 9.988 KO-Fällen: Median 241,5 Kerzen / 5.790 Kalender-Minuten, Mittel 420,2 Kerzen / 10.409,8 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,22 % / 1,38 % / 6,45 % von 18.000 Einstiegen.
- **Hebel 40, 5Min, Short:** Von 18.000 Einstiegen kam es bei 13.453 zum KO (74,74 %), 4.547 blieben zensiert (25,26 % von 18.000). Unter den 13.453 KO-Fällen: Median 237 Kerzen / 7.060 Kalender-Minuten, Mittel 375,6 Kerzen / 9.874,7 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,02 % / 0,34 % / 2,36 % / 8,45 % von 18.000 Einstiegen.
- **Hebel 40, 15Min, Long:** Von 18.000 Einstiegen kam es bei 13.007 zum KO (72,26 %), 4.993 blieben zensiert (27,74 % von 18.000). Unter den 13.007 KO-Fällen: Median 140 Kerzen / 10.260 Kalender-Minuten, Mittel 282,4 Kerzen / 21.660,5 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,03 % / 0,68 % / 5,19 % / 20,06 % von 18.000 Einstiegen.
- **Hebel 40, 15Min, Short:** Von 18.000 Einstiegen kam es bei 14.302 zum KO (79,46 %), 3.698 blieben zensiert (20,54 % von 18.000). Unter den 14.302 KO-Fällen: Median 109 Kerzen / 8.610 Kalender-Minuten, Mittel 213,9 Kerzen / 16.377,2 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,07 % / 1,27 % / 7,26 % / 25,83 % von 18.000 Einstiegen.
- **Hebel 40, 1Hour, Long:** Von 18.000 Einstiegen kam es bei 14.408 zum KO (80,04 %), 3.592 blieben zensiert (19,96 % von 18.000). Unter den 14.408 KO-Fällen: Median 37 Kerzen / 10.140 Kalender-Minuten, Mittel 96,5 Kerzen / 26.786,0 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,32 % / 5,81 % / 27,63 % / 50,29 % von 18.000 Einstiegen.
- **Hebel 40, 1Hour, Short:** Von 18.000 Einstiegen kam es bei 16.881 zum KO (93,78 %), 1.119 blieben zensiert (6,22 % von 18.000). Unter den 16.881 KO-Fällen: Median 40 Kerzen / 11.220 Kalender-Minuten, Mittel 118,9 Kerzen / 33.040,1 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,34 % / 6,66 % / 31,43 % / 56,34 % von 18.000 Einstiegen.
- **Hebel 50, 5Min, Long:** Von 18.000 Einstiegen kam es bei 10.991 zum KO (61,06 %), 7.009 blieben zensiert (38,94 % von 18.000). Unter den 10.991 KO-Fällen: Median 173 Kerzen / 4.420 Kalender-Minuten, Mittel 354,9 Kerzen / 8.874,0 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,01 % / 0,41 % / 2,61 % / 11,71 % von 18.000 Einstiegen.
- **Hebel 50, 5Min, Short:** Von 18.000 Einstiegen kam es bei 14.561 zum KO (80,89 %), 3.439 blieben zensiert (19,11 % von 18.000). Unter den 14.561 KO-Fällen: Median 191 Kerzen / 5.640 Kalender-Minuten, Mittel 304,8 Kerzen / 8.129,3 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,02 % / 0,66 % / 3,86 % / 12,62 % von 18.000 Einstiegen.
- **Hebel 50, 15Min, Long:** Von 18.000 Einstiegen kam es bei 13.815 zum KO (76,75 %), 4.185 blieben zensiert (23,25 % von 18.000). Unter den 13.815 KO-Fällen: Median 100 Kerzen / 8.505 Kalender-Minuten, Mittel 229,4 Kerzen / 17.668,1 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,06 % / 1,44 % / 9,62 % / 29,16 % von 18.000 Einstiegen.
- **Hebel 50, 15Min, Short:** Von 18.000 Einstiegen kam es bei 15.077 zum KO (83,76 %), 2.923 blieben zensiert (16,24 % von 18.000). Unter den 15.077 KO-Fällen: Median 79 Kerzen / 7.005 Kalender-Minuten, Mittel 174,5 Kerzen / 13.476,9 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,13 % / 2,24 % / 11,78 % / 35,02 % von 18.000 Einstiegen.
- **Hebel 50, 1Hour, Long:** Von 18.000 Einstiegen kam es bei 15.013 zum KO (83,41 %), 2.987 blieben zensiert (16,59 % von 18.000). Unter den 15.013 KO-Fällen: Median 27 Kerzen / 8.340 Kalender-Minuten, Mittel 81,5 Kerzen / 22.653,3 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,71 % / 10,23 % / 36,41 % / 58,38 % von 18.000 Einstiegen.
- **Hebel 50, 1Hour, Short:** Von 18.000 Einstiegen kam es bei 17.116 zum KO (95,09 %), 884 blieben zensiert (4,91 % von 18.000). Unter den 17.116 KO-Fällen: Median 28 Kerzen / 8.520 Kalender-Minuten, Mittel 96,4 Kerzen / 26.805,5 Minuten. KO nach ≤1/5/20/60 Kerzen: 0,75 % / 11,03 % / 40,65 % / 64,79 % von 18.000 Einstiegen.

**Querschnitts-Befunde (alle Werte aus Abschnitt 4.1, Nenner dort je Gruppe):**

- Der KO-Anteil (`n_ko`/`n_einstiege`) steigt in jeder Zeitrahmen×Richtungs-Kombination mit dem Hebel von 20 auf 50 (24 Gruppen, Nenner je Gruppe in Tabelle 4.1) – die engere Barriere wird mechanisch häufiger gebrochen.
- Der Median der KO-Dauer in Kerzen (nur KO-Fälle, Nenner `n_ko` je Gruppe) fällt in jeder Zeitrahmen×Richtungs-Kombination mit steigendem Hebel (Tabelle 4.1) – höhere Hebel knocken, wenn sie knocken, typischerweise in weniger Kerzen.
- Der Short-KO-Anteil liegt in allen 12 Hebel×Zeitrahmen-Paaren über dem Long-Anteil (je Paar Nenner `n_einstiege` in Tabelle 4.1) – im Beobachtungszeitraum brachen die Aufwärts-Barrieren häufiger als die Abwärts-Barrieren. Das ist eine Aussage über diese Daten/Zeiträume, keine Richtungs-True-Quote für die Zukunft.
- Kleinster KO-Anteil: Hebel 20, 5Min, Long mit 7.336 KO von 18.000 Einstiegen (40,76 %); Median dort 508 Kerzen (nur diese 7.336 KO-Fälle). Größter KO-Anteil: Hebel 50, 1Hour, Short mit 17.116 KO von 18.000 Einstiegen (95,09 %); Median dort 28 Kerzen (nur diese 17.116 KO-Fälle).
- Median-Kerzen und Median-Minuten erzählen Verschiedenes (AN3): In 1Hour fällt der Kerzen-Median gegenüber 5Min (in allen Hebel×Richtungs-Paaren, Nenner `n_ko` in Tabelle 4.1), während der Kalender-Minuten-Median in 5Min kleiner ist als in 1Hour (Kalenderzeit inkl. Nacht/Wochenende). Für reine Barzeit die Hilfsspalte `elapsed_trading_min` je Einstieg heranziehen, nicht die Kalender-Mediane.

### 5.1 Einordnung: Was A30 für Verhältnis-Features/Env (A29/A32) bedeutet — und was nicht

Dieser Abschnitt ist **qualitativ** und nur ein Prüfauftrag an A29/A32; alle Zahlen unten stammen aus Tabelle 4.1 (`a30_summary_primary.csv`), Nenner jeweils dabei. A30 bleibt deskriptiv/isoliert und **ändert `env.py`/`train_rl.py`/`eval_rl.py` nicht** (keine Zertifikatslogik in A30, keine ATR im A30-Datensatz – zu ATR/KO-Puffer-Verhältnissen gibt es in A30 keine Aussage und keine Zahl).

| Vergleich | n_einstiege | n_ko | KO-Anteil | Median Kerzen (nur KO) | Median Minuten (nur KO) | Anteil KO ≤60 Kerzen |
|---|---|---|---|---|---|---|
| Hebel 20, 5Min, Long | 18.000 | 7.336 | 40,76 % | 508 | 11.505 | 1,04 % |
| Hebel 20, 5Min, Short | 18.000 | 8.004 | 44,47 % | 541 | 14.002,5 | 2,01 % |
| Hebel 20, 1Hour, Long | 18.000 | 11.463 | 63,68 % | 98 | 27.360 | 21,23 % |
| Hebel 20, 1Hour, Short | 18.000 | 15.517 | 86,21 % | 117 | 32.940 | 26,89 % |
| Hebel 50, 5Min, Long | 18.000 | 10.991 | 61,06 % | 173 | 4.420 | 11,71 % |
| Hebel 50, 5Min, Short | 18.000 | 14.561 | 80,89 % | 191 | 5.640 | 12,62 % |
| Hebel 50, 1Hour, Long | 18.000 | 15.013 | 83,41 % | 27 | 8.340 | 58,38 % |
| Hebel 50, 1Hour, Short | 18.000 | 17.116 | 95,09 % | 28 | 8.520 | 64,79 % |

- **Hebel-Wirkung (innerhalb Zeitrahmen×Richtung, aus Tabelle 4.1 belegt):** Mit steigendem Hebel steigt der KO-Anteil (`n_ko`/`n_einstiege`), der Anteil KO ≤60 Kerzen steigt und der Median in Kerzen (nur KO-Fälle) fällt – z. B. 5Min/Long: Hebel 20 mit 7.336 KO von 18.000 (40,76 %; Median 508 Kerzen, nur diese 7.336 KO-Fälle; ≤60: 1,04 % von 18.000) gegenüber Hebel 50 mit 10.991 KO von 18.000 (61,06 %; Median 173 Kerzen, nur diese 10.991 KO-Fälle; ≤60: 11,71 % von 18.000). Ebenso 1Hour/Short: Hebel 20 15.517/18.000 (86,21 %; Median 117 Kerzen) gegenüber Hebel 50 17.116/18.000 (95,09 %; Median 28 Kerzen) – Nenner `n_ko` jeweils die KO-Fälle des Medians.
- **Zeitrahmen-Lesart differenzieren (nicht pauschal „kurz = schnell in Kerzen“):** In **Kerzen** ist 1Hour schneller als 5Min (Median-Kerzen kleiner, Anteil ≤60 größer, s. Tabelle oben und Tabelle 4.1, Nenner `n_ko`/`n_einstiege` je Gruppe); in **Kalender-Minuten** ist der Median in 5Min kleiner als in 1Hour (ebenfalls Tabelle oben). Dazu kommen die unterschiedlichen Kalenderzeiträume je Zeitrahmen (Abschnitt 1) und AN3 (Kalender- inkl. Nacht/Wochenende). Für Verhältnis-Features heißt das: Haltedauer/KO-Nähe immer in der Einheit führen, in der Env/Belohnung rechnet (Kerzen/Schritte vs Minuten), und Zeitrahmen-Effekte nicht ohne Zeitraum-Vorbehalt übertragen.
- **Prüfauftrag an A29/A32 (Folgerung, keine A30-Messung):** 5Min und hohe Hebel müssen kosten- und KO-seitig besonders hart geprüft werden – z. B. Hebel 50/5Min/Short mit 14.561 KO von 18.000 (80,89 %; Median 191 Kerzen / 5.640 Kalender-Minuten, nur diese 14.561 KO-Fälle; ≤60: 12,62 % von 18.000) steht vielen kurzen Haltefenstern in Kalenderzeit und einer hohen Barfrequenz gegenüber – ob Gebühren/Spread den Restweg fressen, misst A30 nicht (keine Kosten modelliert) und ist Sache der A29-Ratio-Features (KO-Puffer/ATR, Restweg vs Gebühren, Haltedauer, Drawdown) bzw. der A32-Sweeps (Stake/Hebel/Reward). Umgekehrt ist auch 1Hour/Hebel 50 in Kerzen extrem KO-nah (17.116/18.000, 95,09 %; Median 28 Kerzen, nur diese 17.116 KO-Fälle; ≤60: 64,79 % von 18.000), also in Schritt-Einheiten ebenfalls besonders hart zu prüfen.
- **Hebel-Mengen beachten (keine 1:1-Übertragung auf die Scheine):** A30 misst die Hebel **20/30/40/50** mit reiner Barriere `1/Hebel`; die Env-Zertifikate in A29/A32 verwenden andere Hebelstufen und Definitionen (Details dort, nicht in A30 gemessen). A30-Werte sind daher Orientierung/Empirie zur Barriere-Dauer (Verteilung, keine Zertifikatslogik), keine 1:1-Übertragung auf diese Scheine – auch nicht für einen zahlenmäßig überlappenden Hebel, weil Env/Zertifikat/Haltedauer/Kosten dort anders definiert sind.
- **Was A30 nicht entscheidet:** Promotion-/Auswahlregeln (Netto nach Kosten, Drawdown-Grenze, OOT-Ticker) sind Sache von A29/A31/A32, nicht von A30. A30 liefert nur die deskriptive Verteilungsbasis (KO-Anteil, Dauer in Kerzen/Kalender-Minuten, Überleben) für Ratio- und Sweep-Entscheidungen.

## 6. Grenzen und Summenprobe

- **OHLC statt Tick:** Der Bruchzeitpunkt innerhalb der Kerze ist unbekannt (AN2); Kerzenzählung ist davon unberührt, Minuten sind Obergrenzen. Was zuerst kam (High oder Low innerhalb der Kerze) entscheidet hier nicht – es gibt nur eine Richtung je Einstieg.
- **Reine Barriere ohne Spread/Gebühren/Zertifikatslogik:** Reale KO-Schwellen liegen mit Spread/Gebühren ungünstiger; die Abstände `1/Hebel` sind hier ausschließlich Preisdistanzen.
- **AN1–AN3:** `t` = Kerzenstart ist Annahme (`env.py` belegt nur Parsing/Ordnung); eine Abweichung verschöbe nur `elapsed_min` um einen Zeitrahmen. Kalender- statt Handelsminuten sind die primäre Lesart – Hilfsspalte `elapsed_trading_min` liegt je Einstieg bei.
- **Datenende-Zensur:** Späte Einstiege haben kurze Beobachtungszeit. KO-Median und Median-Überleben sind nur zusammen mit KO-Anteil bzw. zensiertem Anteil interpretierbar; die Kaplan-Meier-Kurve korrigiert die Zensur, extrapoliert aber nichts über das Datenende hinaus.
- **Überlappung:** Einstiege an jeder Kerze überlappen stark – Häufigkeiten sind deskriptiv, keine unabhängigen Stichproben mit Standardfehlern im üblichen Sinn.
- **Zeiträume je Zeitrahmen verschieden** (Abschnitt 1): Zeitrahmen-Vergleiche mischen Regime/Zeitraum mit; Ticker-Auswahl (9 Werte) ist die des Datenbestands, keine Zufallsstichprobe der Börse.

**Summenprobe (vom Generator ausgeführt):** `a30_per_entry.csv` wurde zeilenweise nur gezählt (432.000 Zeilen = 432.000 Manifest-Bars × 8) und je Primärgruppe gegen `a30_summary_primary.csv` abgeglichen: 24/24 Gruppen mit übereinstimmendem `n_einstiege`, `n_ko` und `n_censored`. Bei Abweichung bricht der Generator fail-closed ab, ohne Report zu schreiben.

## 7. Reproduzierbarkeit und Artefakte

Vom Repo-Root (`/content/prepareTraining`) ausführen:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/20261212_a30_ko001/tests -p 'test_*.py' -v
python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py
python3 rl_trader/experiments/20261212_a30_ko001/make_a30_report.py
```

`run_a30_ko.py` und `make_a30_report.py` schreiben relativ zu ihrem eigenen Verzeichnis (nicht zum Aufruf-CWD). Der Report enthält keine Wall-Clock/Absolutpfade und ist bei gleichen CSVs byte-identisch reproduzierbar (zweimaliger Lauf geprüft, s. Paket-Rückmeldung).

**Artefakte dieses Pakets (P6):**

- `make_a30_report.py` – dieser Generator (liest nur `results/` + `data_manifest.json`).
- `reports/a30_ko_report.md` – dieser Report.
- `reports/figs/a30_fig_survival.png` – Grafik (PNG, 300 DPI).
- `reports/figs/a30_fig_median_bars.png` – Grafik (PNG, 300 DPI).
- `reports/figs/a30_fig_median_minutes.png` – Grafik (PNG, 300 DPI).
- `reports/figs/a30_fig_ko_share.png` – Grafik (PNG, 300 DPI).

**Eingangs-Artefakte (P5, unverändert gelesen):**

- `results/a30_per_entry.csv` (432.000 Zeilen, nur gezählt/Summenprobe).
- `results/a30_summary_primary.csv` (24 Zeilen).
- `results/a30_summary_by_ticker.csv` (216 Zeilen).
- `results/a30_summary_pooled_bars.csv` (8 Zeilen).
- `results/a30_survival_primary.csv` (46.944 Zeilen).
- `results/a30_survival_by_ticker_horizons.csv` (216 Zeilen).
- `data_manifest.json` (27 Dateien, Hashes/Zeiträume/Zähler).

## 8. Anhang: Dateiliste aus dem Manifest (mit SHA-256)

| Datei | Ticker | Zeitrahmen | Bars | Rohzeilen | Drops NaT | Drops Duplikat | Erster Zeitstempel | Letzter Zeitstempel | SHA-256 |
|---|---|---|---|---|---|---|---|---|---|
| AAPL_5Min_tool.csv | AAPL | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-10-02T15:05:00+00:00 | 2026-11-04T21:00:00+00:00 | `8efefde406f85e88eee739001b8d6a4b7c8315e308ec7738dac03ea6bda6df35` |
| AAPL_15Min_tool.csv | AAPL | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-30T17:15:00+00:00 | 2026-11-04T21:00:00+00:00 | `b524aa763ec325bb71956c495d6654c76ca47d4389937fa9ddf599e2a683cd27` |
| AAPL_1Hour_tool.csv | AAPL | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-11-04T17:00:00+00:00 | 2026-11-04T21:00:00+00:00 | `f5b1d5557a566dd46e8ca1e4884a03ed6e1dd303f5c7431febfe251c865e9ea3` |
| AMZN_5Min_tool.csv | AMZN | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-10-01T17:50:00+00:00 | 2026-11-04T21:00:00+00:00 | `b3253101af3f66e219968fc8b1b0d9a1416329e5a5b39175a9d5922a46bca0bc` |
| AMZN_15Min_tool.csv | AMZN | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-27T16:00:00+00:00 | 2026-11-04T21:00:00+00:00 | `1cf93d14004668252148ff54f062799576c582cad8eefe889e6af1eb1424240b` |
| AMZN_1Hour_tool.csv | AMZN | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-10-10T19:00:00+00:00 | 2026-11-04T21:00:00+00:00 | `90f046bca905828e4028abd9028d899e128a157745cffb434cab522b347edca3` |
| DIA_5Min_tool.csv | DIA | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-09-29T15:45:00+00:00 | 2026-11-04T20:55:00+00:00 | `52c738a26148941e2badc0d0139828db310ddf67b1b568ba6e45dc1c88b9aa27` |
| DIA_15Min_tool.csv | DIA | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-21T17:15:00+00:00 | 2026-11-04T20:45:00+00:00 | `1a939a14f4fb40da0083ed4a1b2f0aa8ffdb7430b8573352edff603318025bf4` |
| DIA_1Hour_tool.csv | DIA | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-10-09T16:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `86316839b83a810e6b152f4b40394449d42860c849183bdaa3f24d0a41922d0b` |
| GOOG_5Min_tool.csv | GOOG | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-10-02T14:15:00+00:00 | 2026-11-04T20:55:00+00:00 | `7eb3835a8c46e2a0a956fe2bc7cedf3141f427cc03d33be610b7aa2571a1e8f4` |
| GOOG_15Min_tool.csv | GOOG | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-30T14:15:00+00:00 | 2026-11-04T20:45:00+00:00 | `b52ab44d7d8330f90c81d66dc982111e60db08132831c341ef8a3f214a924c3c` |
| GOOG_1Hour_tool.csv | GOOG | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-10-28T14:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `9dbd2dd68edbd4f85bfd398c0b41699e0b47e2a587900ab5e9f9e5a064998a2b` |
| JNJ_5Min_tool.csv | JNJ | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-09-30T15:30:00+00:00 | 2026-11-04T20:55:00+00:00 | `d2434df50940277baf1f413086270636128db05b8c06d8f1f497cbc4d978ef10` |
| JNJ_15Min_tool.csv | JNJ | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-20T15:45:00+00:00 | 2026-11-04T20:45:00+00:00 | `195a521b013788ec14f9db235f6393f925b0c77fc7ae5bf848a3468f6fae6fbd` |
| JNJ_1Hour_tool.csv | JNJ | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-09-17T14:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `603eb0b3abb3440948bb29eb040e85d26c89143a3333bb93fee59f7964ce046c` |
| JPM_5Min_tool.csv | JPM | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-09-30T16:00:00+00:00 | 2026-11-04T20:55:00+00:00 | `d15e1df54bcc3c1bf24f41100e5d96c48d726665ab1d2a425285d768910c10d4` |
| JPM_15Min_tool.csv | JPM | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-20T16:00:00+00:00 | 2026-11-04T20:45:00+00:00 | `24866c09c0ae00b443ff3c23f477cd6ff8ba4992b383b87f27d70c356f781166` |
| JPM_1Hour_tool.csv | JPM | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-09-19T14:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `ac96ed356e84993df7645945bebd77fa7b599025e592b5079e89f0171ea16746` |
| MSFT_5Min_tool.csv | MSFT | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-10-01T17:35:00+00:00 | 2026-11-04T20:55:00+00:00 | `4673883a02eb8e67d271eaff26972a533f448544632885935d461ddbc16bb958` |
| MSFT_15Min_tool.csv | MSFT | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-28T18:00:00+00:00 | 2026-11-04T20:45:00+00:00 | `b729f01e746c5221dc4137156e0832ad979eedeb0310d864bae4725a3ce782e4` |
| MSFT_1Hour_tool.csv | MSFT | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-11-12T16:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `95ead46513cd79b21d4c9267bd0b949f2ef03334ab26428f95f92fdc32e7394d` |
| NVDA_5Min_tool.csv | NVDA | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-10-01T19:35:00+00:00 | 2026-11-04T20:55:00+00:00 | `ae6d0e21eaa8219c5aba511e570122d810ca58a7f156f558e39ded519a165a1a` |
| NVDA_15Min_tool.csv | NVDA | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-29T18:45:00+00:00 | 2026-11-04T20:45:00+00:00 | `38221850466d109f6c58b8b3d76d66ba39c0056adeff219db71d0f7b50257472` |
| NVDA_1Hour_tool.csv | NVDA | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-11-24T16:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `c2ed02cf1db36a588908b214b32b10065bfd74adf2d8e9bd72469168549bca86` |
| V_5Min_tool.csv | V | 5Min | 2.000 | 2.000 | 0 | 0 | 2026-09-30T16:10:00+00:00 | 2026-11-04T20:55:00+00:00 | `2909d0265f71429ffe8939ad9405afc76922c9cf40e0237987d48e575b0ef65f` |
| V_15Min_tool.csv | V | 15Min | 2.000 | 2.000 | 0 | 0 | 2026-07-20T16:00:00+00:00 | 2026-11-04T20:45:00+00:00 | `e200e2aaf51e4622d96d469bfd54bf0b2d6f07746303632ac10d95c915d32f2d` |
| V_1Hour_tool.csv | V | 1Hour | 2.000 | 2.000 | 0 | 0 | 2025-09-17T19:00:00+00:00 | 2026-11-04T20:00:00+00:00 | `3168c8d692c7f6ec55b47d481eedb6990a294d1430411017130a78b9b7d8b21f` |

