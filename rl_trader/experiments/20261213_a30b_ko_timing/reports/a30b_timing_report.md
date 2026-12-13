# A30b: KO-Handelszeiten & Peak-/Reversal-Fenster (ko_timing) – Report (E5)

Konfigurationsversion: `a30b_ko_timing-config-v1`; Konventionsversion: `a30b_ko_timing-conventions-v1`. Dieser Report liest ausschliesslich die Ergebnis-CSVs und das Manifest; es wurde nichts neu gemessen. Jede Kennzahl fuehrt ihren Nenner (`n_einstiege` fuer Anteile, `n_ko` fuer Lagewerte nur ueber KO-Faelle).

## 1. Datenlage

- Dateien: **27**, Bars gesamt: **54.000**, Rohzeilen: **54.000**, Drops NaT/Duplikat: **0/0**.

| Zeitrahmen | Ticker (Dateien) | Bars | Zeitraum (erster bis letzter Zeitstempel) | Drops NaT/Duplikat |
|---|---|---:|---|---:|
| 5Min | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2026-09-29T15:45:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |
| 15Min | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2026-07-20T15:45:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |
| 1Hour | AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V | 18.000 | 2025-09-17T14:00:00+00:00 bis 2026-11-04T21:00:00+00:00 | 0/0 |

**Wichtig:** Die Zeitrahmen decken unterschiedliche Kalenderzeitraeume ab (5Min ab 2026-09-29, 15Min ab 2026-07-20, 1Hour ab 2025-09-17, jeweils bis 2026-11-04) — Unterschiede zwischen Zeitrahmen mischen Zeitraum/Regime mit und sind kein reiner TF-Effekt.

## 2. Methode und Konventionen

- **Einstieg:** hypothetisch zum Open jeder Kerze, Long/Short getrennt, Hebel 20/30/40/50, reine Preisbarriere `1/Hebel` (Long: `low <= entry*(1-1/Hebel)`; Short: `high >= entry*(1+1/Hebel)`, Gleichheit zaehlt). Keine Gebuehren/Spread/SL/TP/Zertifikatslogik; keine Aenderung an `env.py`/`train_rl.py`/`eval_rl.py`.
- **Kerzen:** `bars_to_ko = ko_idx - entry_idx + 1` (KO in der Einstiegskerze = 1).
- **Handelsminuten/-stunden:** `ko_trading_min = bars_to_ko * TF-Minuten` (5/15/60), `ko_trading_hours = ko_trading_min / 60`. Aktive Handelszeit ohne Nacht-/Wochenendluecken.
- **Handelstage (kalendarisch):** `trading_days_calendar` = Anzahl eindeutiger UTC-Daten vorhandener Bars in `[entry..ko]` (Einstiegstag zaehlt als 1; Wochenende ohne Bars zaehlt nicht).
- **Handelstage (Session-normiert):** `trading_days_session = ko_trading_hours / session_hours_per_day`. `session_hours_per_day` je Ticker/TF aus den Daten: median bars per present UTC date * timeframe_minutes / 60, per ticker/timeframe (Werte im Manifest, Feld `session_hours_per_day`).
- **Kalender-Minuten:** `elapsed_min` wie in A30 (inkl. Nacht/Wochenende) bleibt Vergleichswert, damit die Abweichung Kalenderzeit vs. aktive Handelszeit sichtbar bleibt.
- **MFE (retrospektiv):** guenstigstes Extrem im Fenster `[entry..ko_idx]` (KO) bzw. `[entry..Datenende]` (zensiert): Long = hoechstes High, Short = tiefstes Low, erster Index bei Gleichstand. `mfe_pct` in %, `mfe_atr` normiert durch kausalen ATR(14 am Einstieg (causal mean TR over last up-to-period bars ending at entry; prev close if c present, else prev open proxy; min_periods=1). `bars_to_mfe`/`trading_hours_to_mfe` ab Einstieg bis zum Extrem (inklusive Kerzenzaehlung wie `bars_to_ko`).
- **Reversal-Fenster:** `bars_mfe_to_ko = ko_idx - mfe_idx` (Intervall, 0 moeglich), entsprechend Handelsstunden- und Tage-Intervallfelder (kalendarisch = Datumswechsel in `(mfe..ko]`, 0 am selben Tag). Nur KO-Faelle.
- **Bestaetigter Wendepunkt (retrospektive Auswertung, KEIN Feature):** K=3 Folgekerzen ohne neues guenstiges Extrem ODER Ruecklauf vom Extrem >= 0.005 x Entry UND >= 0.5 x ATR(Einstieg) (retracement >= reversal_pct*entry AND >= reversal_atr_mult*ATR(entry), or turn_k bars without new favourable extreme; data-end <k unconfirmed). Am Datenende mit weniger als K Folgekerzen bleibt der Turn unbestaetigt. Die Suche endet an `ko_idx` — Turns nach dem KO zaehlen nicht.
- **Nenner:** Anteile immer ueber `n_einstiege`; Lagewerte nur ueber KO-Faelle (`n_ko`), Turn-Lags nur ueber bestaetigte KO-Faelle. Zensierte Faelle bleiben zensiert. Ueberlappende hypothetische Einstiege sind deskriptiv, keine unabhaengigen Trades. OHLC statt Tick: Bruchzeitpunkt/Minuten sind Obergrenzen innerhalb der Kerze.

## 3. Grafik

![Handelsstunden bis MFE und MFE bis KO](a30b_timing_overview.png)

**Abbildung 1 – `a30b_timing_overview.png`:** Je TF × Richtung (6 Teilbilder) gruppierte Balken je Hebel: Median Handelsstunden Einstieg->MFE und MFE->KO, nur KO-Faelle (Nenner je Gruppe in den Tabellen 4/5). Mediansummanden sind nicht additiv — die Balken sind getrennt zu lesen, ihre Summe ist kein exakter Median bis KO.

## 4. Kerntabellen Handelszeiten (24 Primaergruppen)

Median/p25/p75 nur KO-Faelle; Anteile ueber alle Einstiege. Quelle: `a30b_summary_primary.csv`.

| Hebel | TF | Richtung | n | nKO | KO-Anteil | Med. Handelsstunden | p25–p75 Handelsstunden | Med. Kalendertage | Med. Sessiontage | Anteil KO <=8h | Anteil KO <=1 Kalendertag |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 18.000 | 7.336 | 40,76 % | 42,3 | 20,8–72,1 | 7 | 6,25 | 2,39 % | 0,91 % |
| 30 | 5Min | long | 18.000 | 9.143 | 50,79 % | 28,1 | 13,7–61,1 | 5 | 4,17 | 6,37 % | 1,36 % |
| 40 | 5Min | long | 18.000 | 9.988 | 55,49 % | 20,1 | 9,1–43,7 | 4 | 3,01 | 12,13 % | 2,67 % |
| 50 | 5Min | long | 18.000 | 10.991 | 61,06 % | 14,4 | 6,2–36,3 | 3 | 2,15 | 19,68 % | 5,01 % |
| 20 | 5Min | short | 18.000 | 8.004 | 44,47 % | 45,1 | 23,2–87,3 | 8 | 6,86 | 3,55 % | 0,58 % |
| 30 | 5Min | short | 18.000 | 11.487 | 63,82 % | 28,1 | 14,5–59,8 | 6 | 4,25 | 7,41 % | 0,94 % |
| 40 | 5Min | short | 18.000 | 13.453 | 74,74 % | 19,8 | 10,1–44,1 | 4 | 2,99 | 14,49 % | 1,31 % |
| 50 | 5Min | short | 18.000 | 14.561 | 80,89 % | 15,9 | 7,9–36,8 | 4 | 2,41 | 20,58 % | 2,26 % |
| 20 | 15Min | long | 18.000 | 9.501 | 52,78 % | 100 | 46–189,5 | 16 | 14,62 | 1,06 % | 0,39 % |
| 30 | 15Min | long | 18.000 | 11.654 | 64,74 % | 57 | 22–123,2 | 9 | 8,31 | 4,13 % | 0,86 % |
| 40 | 15Min | long | 18.000 | 13.007 | 72,26 % | 35 | 13,5–91,2 | 6 | 5,14 | 9,78 % | 1,82 % |
| 50 | 15Min | long | 18.000 | 13.815 | 76,75 % | 25 | 9,5–65 | 5 | 3,71 | 16,67 % | 3,56 % |
| 20 | 15Min | short | 18.000 | 10.363 | 57,57 % | 66 | 30,2–137,5 | 11 | 9,73 | 2,64 % | 0,47 % |
| 30 | 15Min | short | 18.000 | 13.062 | 72,57 % | 41 | 18–101 | 7 | 6 | 6,68 % | 1,05 % |
| 40 | 15Min | short | 18.000 | 14.302 | 79,46 % | 27,2 | 11,8–70,8 | 5 | 3,96 | 12,83 % | 1,92 % |
| 50 | 15Min | short | 18.000 | 15.077 | 83,76 % | 19,8 | 8,5–52,2 | 4 | 2,88 | 19,82 % | 3,01 % |
| 20 | 1Hour | long | 18.000 | 11.463 | 63,68 % | 98 | 45–216 | 14 | 13 | 1,10 % | 0,43 % |
| 30 | 1Hour | long | 18.000 | 13.332 | 74,07 % | 56 | 23–142 | 8 | 7,5 | 4,83 % | 1,29 % |
| 40 | 1Hour | long | 18.000 | 14.408 | 80,04 % | 37 | 14–104 | 6 | 4,94 | 11,05 % | 2,99 % |
| 50 | 1Hour | long | 18.000 | 15.013 | 83,41 % | 27 | 10–76 | 5 | 3,53 | 17,69 % | 5,02 % |
| 20 | 1Hour | short | 18.000 | 15.517 | 86,21 % | 117 | 47–283 | 17 | 15,62 | 1,67 % | 0,33 % |
| 30 | 1Hour | short | 18.000 | 16.485 | 91,58 % | 64 | 24–178 | 10 | 8,57 | 5,98 % | 1,37 % |
| 40 | 1Hour | short | 18.000 | 16.881 | 93,78 % | 40 | 15–122 | 6 | 5,29 | 12,26 % | 2,92 % |
| 50 | 1Hour | short | 18.000 | 17.116 | 95,09 % | 28 | 10–84 | 5 | 3,71 | 19,24 % | 5,09 % |

## 5. Kerntabelle Peak-/Reversal-Fenster (nur KO-Fälle)

Alle Lagewerte nur KO-Faelle (Nenner `n_ko` je Zeile); Turn-Anteil bezogen auf `n_ko`. Quelle: `a30b_reversal_summary.csv`.

| Hebel | TF | Richtung | nKO | Med. MFE % | Med. MFE in ATR | Med. Kerzen bis MFE | Med. Handelsstunden bis MFE | Med. Handelsstunden MFE->KO | p25 MFE->KO | Turn bestaetigt (Anteil von nKO) | davon Retracement (nKO) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 7.336 | 1,92 | 11,19 | 161 | 13,4 | 22,2 | 14,2 | 99,99 % | 6.063 |
| 30 | 5Min | long | 9.143 | 1,81 | 10,54 | 117 | 9,8 | 18,2 | 7 | 99,99 % | 7.400 |
| 40 | 5Min | long | 9.988 | 1,67 | 9,28 | 91 | 7,6 | 9,9 | 4,8 | 99,98 % | 7.648 |
| 50 | 5Min | long | 10.991 | 1,32 | 7,21 | 63 | 5,2 | 6,9 | 3,5 | 99,98 % | 7.984 |
| 20 | 5Min | short | 8.004 | 1,46 | 10,08 | 102 | 8,5 | 25,9 | 18,6 | 100,00 % | 5.068 |
| 30 | 5Min | short | 11.487 | 1,19 | 8,94 | 74 | 6,2 | 19,5 | 9,2 | 99,98 % | 6.401 |
| 40 | 5Min | short | 13.453 | 1,06 | 8,02 | 61 | 5,1 | 13,1 | 6,5 | 99,98 % | 6.950 |
| 50 | 5Min | short | 14.561 | 1,02 | 7,58 | 54 | 4,5 | 9,2 | 5,4 | 99,97 % | 7.315 |
| 20 | 15Min | long | 9.501 | 2,38 | 7,97 | 96 | 24 | 52,5 | 31 | 99,99 % | 8.435 |
| 30 | 15Min | long | 11.654 | 1,94 | 6,81 | 57 | 14,2 | 35,8 | 14,2 | 99,97 % | 9.738 |
| 40 | 15Min | long | 13.007 | 1,69 | 5,87 | 43 | 10,8 | 20,8 | 8 | 99,95 % | 10.461 |
| 50 | 15Min | long | 13.815 | 1,43 | 5,02 | 30 | 7,5 | 14 | 6 | 99,86 % | 10.969 |
| 20 | 15Min | short | 10.363 | 1,96 | 6,27 | 58 | 14,5 | 38,5 | 20,8 | 100,00 % | 9.319 |
| 30 | 15Min | short | 13.062 | 1,77 | 5,94 | 44 | 11 | 26 | 11,2 | 99,98 % | 11.237 |
| 40 | 15Min | short | 14.302 | 1,51 | 5,09 | 31 | 7,8 | 17,5 | 7 | 99,86 % | 11.809 |
| 50 | 15Min | short | 15.077 | 1,29 | 4,35 | 24 | 6 | 12,5 | 5,5 | 99,74 % | 12.153 |
| 20 | 1Hour | long | 11.463 | 2,84 | 4 | 32 | 32 | 58 | 26 | 99,74 % | 11.236 |
| 30 | 1Hour | long | 13.332 | 2,27 | 3,3 | 19 | 19 | 30 | 14 | 99,25 % | 12.824 |
| 40 | 1Hour | long | 14.408 | 1,91 | 2,78 | 13 | 13 | 20 | 8 | 98,80 % | 13.703 |
| 50 | 1Hour | long | 15.013 | 1,61 | 2,34 | 9 | 9 | 14 | 6 | 98,00 % | 14.172 |
| 20 | 1Hour | short | 15.517 | 3,44 | 5,12 | 38 | 38 | 66 | 29 | 99,82 % | 15.413 |
| 30 | 1Hour | short | 16.485 | 2,53 | 3,79 | 22 | 22 | 36 | 14 | 99,45 % | 16.301 |
| 40 | 1Hour | short | 16.881 | 1,96 | 3,02 | 14 | 14 | 22 | 8 | 98,99 % | 16.611 |
| 50 | 1Hour | short | 17.116 | 1,63 | 2,5 | 10 | 10 | 15 | 6 | 98,25 % | 16.716 |

## 6. Ticker-Einordnung & Out-of-Ticker-Check

Verglichen werden die zurückgehaltenen Ticker AAPL, NVDA, GOOG, V gegen die übrigen Ticker (AMZN, DIA, JNJ, JPM, MSFT — maßgeblich ist die Ticker-Spalte je Zeile). Kenngröße: `trading_hours_mfe_to_ko`, nur KO-Fälle.

Quelle: `a30b_per_entry.csv`, gepoolte Mediane über KO-Fälle (Nenner je Zelle angegeben).

| TF | Richtung | Median MFE->KO Handelsstunden (Held-out, nKO) | Median MFE->KO Handelsstunden (Rest, nKO) |
|---|---|---:|---:|
| 5Min | long | 15,4 (20.977) | 13,2 (16.481) |
| 5Min | short | 12,5 (16.072) | 19,5 (31.433) |
| 15Min | long | 24,2 (21.934) | 34,5 (26.043) |
| 15Min | short | 19,5 (24.990) | 25,2 (27.814) |
| 1Hour | long | 22 (25.603) | 32 (28.613) |
| 1Hour | short | 28 (29.495) | 35 (36.504) |

Ticker-Details (216 Gruppen) stehen in `a30b_summary_by_ticker.csv` / `a30b_reversal_by_ticker.csv` (je Gruppe `n_einstiege`/`n_ko` als Nenner). Der OOT-Vergleich oben duerfte keine gegensaetzliche Zeitstruktur zeigen: das MFE->KO-Fenster muss in beiden Ticker-Mengen in derselben Groessenordnung liegen, sonst ist die Exit-Regel tickerabhaengig und nicht uebertragbar.

## 7. Empfehlungen: max_hold & Exit nach dem Peak (Kandidaten, keine Strategie-Aussage)

Ableitung aus den gemessenen Verteilungen (Tabelle 4/5):
- **Kandidat `max_hold` (Handelsstunden):** `ko_trading_hours_p25` je Gruppe — wer bei diesem Wert hart aussteigt, haette bei rund einem Viertel der eventualen KO-Faelle schon vor dem KO geschlossen (p25 der KO-Verteilung, Nenner `n_ko`); der Median (`ko_trading_hours_median`) ist die weichere Obergrenze (Haelfte). Als CT (Kalendertage) gilt `trading_days_calendar_p25` analog. Welcher Perzentilwert taugt, entscheidet die Env-/Kostenrechnung (A29/A32), nicht A30b.
- **Exit nach dem Peak:** Das verbleibende Fenster MFE->KO ist die Obergrenze fuer einen verzögerten Exit nach dem Extrem: `trading_hours_mfe_to_ko_p25_ko` (25 % der KO-Faelle knocken schon innerhalb dieses Fensters nach dem Peak) ist die enge, der Median die weiche Kandidaten-Schranke fuer ein Exit-Limit nach bestaetigtem Turn. Ein Exit muss am Turn-Bestaetigungsbalken (`bars_mfe_to_turn`, in der Reversal-CSV) ansetzen koennen — das MFE selbst ist retrospektiv und kein handelbares Signal.

| Hebel | TF | Richtung | nKO | Kandidat max_hold p25 (Handelsstunden) | Median bis KO (Handelsstunden) | Kandidat Exit-Fenster nach Peak p25 MFE->KO (Handelsstunden) | Median MFE->KO (Handelsstunden) |
|---:|---|---|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 7.336 | 20,8 | 42,3 | 14,2 | 22,2 |
| 30 | 5Min | long | 9.143 | 13,7 | 28,1 | 7 | 18,2 |
| 40 | 5Min | long | 9.988 | 9,1 | 20,1 | 4,8 | 9,9 |
| 50 | 5Min | long | 10.991 | 6,2 | 14,4 | 3,5 | 6,9 |
| 20 | 5Min | short | 8.004 | 23,2 | 45,1 | 18,6 | 25,9 |
| 30 | 5Min | short | 11.487 | 14,5 | 28,1 | 9,2 | 19,5 |
| 40 | 5Min | short | 13.453 | 10,1 | 19,8 | 6,5 | 13,1 |
| 50 | 5Min | short | 14.561 | 7,9 | 15,9 | 5,4 | 9,2 |
| 20 | 15Min | long | 9.501 | 46 | 100 | 31 | 52,5 |
| 30 | 15Min | long | 11.654 | 22 | 57 | 14,2 | 35,8 |
| 40 | 15Min | long | 13.007 | 13,5 | 35 | 8 | 20,8 |
| 50 | 15Min | long | 13.815 | 9,5 | 25 | 6 | 14 |
| 20 | 15Min | short | 10.363 | 30,2 | 66 | 20,8 | 38,5 |
| 30 | 15Min | short | 13.062 | 18 | 41 | 11,2 | 26 |
| 40 | 15Min | short | 14.302 | 11,8 | 27,2 | 7 | 17,5 |
| 50 | 15Min | short | 15.077 | 8,5 | 19,8 | 5,5 | 12,5 |
| 20 | 1Hour | long | 11.463 | 45 | 98 | 26 | 58 |
| 30 | 1Hour | long | 13.332 | 23 | 56 | 14 | 30 |
| 40 | 1Hour | long | 14.408 | 14 | 37 | 8 | 20 |
| 50 | 1Hour | long | 15.013 | 10 | 27 | 6 | 14 |
| 20 | 1Hour | short | 15.517 | 47 | 117 | 29 | 66 |
| 30 | 1Hour | short | 16.485 | 24 | 64 | 14 | 36 |
| 40 | 1Hour | short | 16.881 | 15 | 40 | 8 | 22 |
| 50 | 1Hour | short | 17.116 | 10 | 28 | 6 | 15 |

## 8. E6: Entscheidungskurven — Maximal-Potenzial bis KO (ohne Kosten) & Realitätscheck

Fenster je Einstieg: `[entry..ko_idx]` bei KO, `[entry..Datenende]` bei Zensur. `mfe_underlying_pct` = maximaler günstiger Basiswert-Ausschlag in % ab Entry-Open (Long: max High, Short: min Low, ≥0). `mfe_leveraged_pct_gross = Hebel × mfe_underlying_pct` ist eine **theoretische Brutto-Obergrenze ohne Kosten/Spread/Exit-Timing** — kein realisierbarer Durchschnitts-Scheinwert bei passivem Halten bis zum KO (dort ist der Schein an der reinen Barriere wertlos). Endpreis für Giveback: close[end_idx] if c column present, else open[end_idx] proxy (per-entry end_price_source). Alle Lagewerte unten sind getrennt als **alle Einstiege** (Nenner `n_einstiege`) und **nur KO-Fälle** (Nenner `n_ko`) ausgewiesen; Schwellen-Anteile immer über `n_einstiege`. Zeitrahmen decken unterschiedliche Kalenderzeiträume ab (Abschnitt 1) — keine Kosten, keine Spreads, keine Zertifikatslogik in E6.

![E6 Entscheidungskurven](a30b_decision_curves.png)

**Abbildung 2 – `a30b_decision_curves.png` (300 DPI):** Reihe 1: medianes MFE (Basiswert %, alle Einstiege) über dem Hebel (Balken je Richtung) plus KO-Anteil (Linien, % von `n_einstiege`). Reihe 2: Anteil der Einstiege (% von `n_einstiege`), die mindestens die Basiswert-Schwelle erreichen (Linien Hebel × Richtung). Reihe 3: mittleres Horizont-MFE (alle) über Handelsstunden (nur Hebel 20/50 zur Lesbarkeit; alle Hebel stehen als Kurvenpunkte in der CSV, kumulierte KO-Anteile in Tabelle E6-3).

### E6-1: Potenzial & Giveback je Primärgruppe (24)

| Hebel | TF | Richtung | n | nKO | KO-Anteil | Med. MFE Basis % (alle) | Med. MFE Basis % (nur KO) | Med. MFE brutto Hebel-% (alle) | Med. Giveback Basis % (alle) | Med. Giveback brutto Hebel-% (alle) | Med. Verhältnis MFE/KO-Distanz (alle) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 18.000 | 7.336 | 40,76 % | 3,81 | 1,92 | 76,2 | 2,14 | 42,7 | 0,76 |
| 30 | 5Min | long | 18.000 | 9.143 | 50,79 % | 3,33 | 1,81 | 100 | 3,28 | 98,5 | 1 |
| 40 | 5Min | long | 18.000 | 9.988 | 55,49 % | 2,99 | 1,67 | 119,7 | 2,72 | 108,8 | 1,2 |
| 50 | 5Min | long | 18.000 | 10.991 | 61,06 % | 2,58 | 1,32 | 128,9 | 2,38 | 119 | 1,29 |
| 20 | 5Min | short | 18.000 | 8.004 | 44,47 % | 2,39 | 1,46 | 47,8 | 5,59 | 111,9 | 0,48 |
| 30 | 5Min | short | 18.000 | 11.487 | 63,82 % | 1,89 | 1,19 | 56,6 | 4,18 | 125,5 | 0,57 |
| 40 | 5Min | short | 18.000 | 13.453 | 74,74 % | 1,49 | 1,06 | 59,7 | 3,49 | 139,4 | 0,6 |
| 50 | 5Min | short | 18.000 | 14.561 | 80,89 % | 1,34 | 1,02 | 66,9 | 3,2 | 160 | 0,67 |
| 20 | 15Min | long | 18.000 | 9.501 | 52,78 % | 4,64 | 2,38 | 92,7 | 5,18 | 103,5 | 0,93 |
| 30 | 15Min | long | 18.000 | 11.654 | 64,74 % | 3,5 | 1,94 | 104,9 | 3,95 | 118,5 | 1,05 |
| 40 | 15Min | long | 18.000 | 13.007 | 72,26 % | 2,66 | 1,69 | 106,5 | 3,32 | 132,8 | 1,07 |
| 50 | 15Min | long | 18.000 | 13.815 | 76,75 % | 2,18 | 1,43 | 109,1 | 2,9 | 145,2 | 1,09 |
| 20 | 15Min | short | 18.000 | 10.363 | 57,57 % | 3,44 | 1,96 | 68,7 | 6,72 | 134,5 | 0,69 |
| 30 | 15Min | short | 18.000 | 13.062 | 72,57 % | 2,65 | 1,77 | 79,4 | 5,29 | 158,7 | 0,79 |
| 40 | 15Min | short | 18.000 | 14.302 | 79,46 % | 2,11 | 1,51 | 84,3 | 4,32 | 172,7 | 0,84 |
| 50 | 15Min | short | 18.000 | 15.077 | 83,76 % | 1,7 | 1,29 | 85 | 3,55 | 177,7 | 0,85 |
| 20 | 1Hour | long | 18.000 | 11.463 | 63,68 % | 5,29 | 2,84 | 105,8 | 6,21 | 124,1 | 1,06 |
| 30 | 1Hour | long | 18.000 | 13.332 | 74,07 % | 3,75 | 2,27 | 112,6 | 4,74 | 142,3 | 1,13 |
| 40 | 1Hour | long | 18.000 | 14.408 | 80,04 % | 2,79 | 1,91 | 111,7 | 4,04 | 161,5 | 1,12 |
| 50 | 1Hour | long | 18.000 | 15.013 | 83,41 % | 2,28 | 1,61 | 114 | 3,34 | 167,2 | 1,14 |
| 20 | 1Hour | short | 18.000 | 15.517 | 86,21 % | 3,91 | 3,44 | 78,1 | 8,06 | 161,2 | 0,78 |
| 30 | 1Hour | short | 18.000 | 16.485 | 91,58 % | 2,84 | 2,53 | 85,1 | 5,85 | 175,6 | 0,85 |
| 40 | 1Hour | short | 18.000 | 16.881 | 93,78 % | 2,17 | 1,96 | 86,9 | 4,65 | 186 | 0,87 |
| 50 | 1Hour | short | 18.000 | 17.116 | 95,09 % | 1,78 | 1,63 | 88,8 | 3,9 | 194,8 | 0,89 |

### E6-2: Erreichbarkeit (Anteil von `n_einstiege`, bei dem das MFE die Schwelle bis KO/Datenende erreicht)

| Hebel | TF | Richtung | n | >=1,0 % Basis | >=2,0 % Basis | >=0,50× KO-Distanz | >=1,00× KO-Distanz |
|---:|---|---|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 18.000 | 84,23 % | 72,12 % | 64,16 % | 37,61 % |
| 30 | 5Min | long | 18.000 | 80,90 % | 67,13 % | 71,93 % | 49,98 % |
| 40 | 5Min | long | 18.000 | 76,83 % | 63,22 % | 73,56 % | 55,79 % |
| 50 | 5Min | long | 18.000 | 70,57 % | 57,88 % | 70,57 % | 57,88 % |
| 20 | 5Min | short | 18.000 | 72,26 % | 55,04 % | 49,29 % | 37,42 % |
| 30 | 5Min | short | 18.000 | 66,41 % | 48,41 % | 53,59 % | 37,57 % |
| 40 | 5Min | short | 18.000 | 61,10 % | 42,03 % | 55,16 % | 36,41 % |
| 50 | 5Min | short | 18.000 | 57,46 % | 37,76 % | 57,46 % | 37,76 % |
| 20 | 15Min | long | 18.000 | 83,96 % | 73,49 % | 67,93 % | 47,23 % |
| 30 | 15Min | long | 18.000 | 77,68 % | 65,13 % | 69,38 % | 51,26 % |
| 40 | 15Min | long | 18.000 | 71,94 % | 58,11 % | 68,29 % | 51,68 % |
| 50 | 15Min | long | 18.000 | 66,68 % | 52,66 % | 66,68 % | 52,66 % |
| 20 | 15Min | short | 18.000 | 78,46 % | 63,66 % | 58,57 % | 39,30 % |
| 30 | 15Min | short | 18.000 | 73,49 % | 57,02 % | 61,76 % | 43,48 % |
| 40 | 15Min | short | 18.000 | 68,09 % | 51,34 % | 63,32 % | 45,56 % |
| 50 | 15Min | short | 18.000 | 63,04 % | 45,83 % | 63,04 % | 45,83 % |
| 20 | 1Hour | long | 18.000 | 84,28 % | 74,16 % | 69,42 % | 51,81 % |
| 30 | 1Hour | long | 18.000 | 77,78 % | 65,30 % | 69,03 % | 53,07 % |
| 40 | 1Hour | long | 18.000 | 72,07 % | 58,38 % | 68,01 % | 52,73 % |
| 50 | 1Hour | long | 18.000 | 67,33 % | 53,10 % | 67,33 % | 53,10 % |
| 20 | 1Hour | short | 18.000 | 80,22 % | 67,06 % | 62,26 % | 43,79 % |
| 30 | 1Hour | short | 18.000 | 74,05 % | 58,47 % | 62,83 % | 45,65 % |
| 40 | 1Hour | short | 18.000 | 68,96 % | 51,99 % | 63,93 % | 46,72 % |
| 50 | 1Hour | short | 18.000 | 64,03 % | 46,71 % | 64,03 % | 46,71 % |

### E6-3: Zeitkurve (mittleres Horizont-MFE und kumulierter KO-Anteil, Nenner `n_einstiege`)

| TF | Richtung | Horizont Kerzen | Horizont Handelsstunden | n | Mittl. MFE % Lev20 (alle) | Mittl. MFE % Lev50 (alle) | Kumul. KO % Lev20 | Kumul. KO % Lev50 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 5Min | long | 1 | 0,1 | 18.000 | 0,08 | 0,08 | 0,01 % | 0,01 % |
| 5Min | long | 5 | 0,4 | 18.000 | 0,22 | 0,22 | 0,06 % | 0,41 % |
| 5Min | long | 20 | 1,7 | 18.000 | 0,51 | 0,51 | 0,40 % | 2,61 % |
| 5Min | long | 60 | 5 | 18.000 | 1,02 | 1,02 | 1,04 % | 11,71 % |
| 5Min | long | 240 | 20 | 18.000 | 2,26 | 2,07 | 9,71 % | 35,57 % |
| 5Min | short | 1 | 0,1 | 18.000 | 0,08 | 0,08 | 0,00 % | 0,02 % |
| 5Min | short | 5 | 0,4 | 18.000 | 0,22 | 0,22 | 0,04 % | 0,66 % |
| 5Min | short | 20 | 1,7 | 18.000 | 0,5 | 0,49 | 0,37 % | 3,86 % |
| 5Min | short | 60 | 5 | 18.000 | 0,98 | 0,98 | 2,01 % | 12,62 % |
| 5Min | short | 240 | 20 | 18.000 | 2,11 | 1,94 | 8,69 % | 47,80 % |
| 15Min | long | 1 | 0,2 | 18.000 | 0,14 | 0,14 | 0,01 % | 0,06 % |
| 15Min | long | 5 | 1,2 | 18.000 | 0,41 | 0,41 | 0,12 % | 1,44 % |
| 15Min | long | 20 | 5 | 18.000 | 0,98 | 0,97 | 0,53 % | 9,62 % |
| 15Min | long | 60 | 15 | 18.000 | 1,89 | 1,79 | 2,96 % | 29,16 % |
| 15Min | long | 240 | 60 | 18.000 | 3,57 | 3,01 | 17,11 % | 55,93 % |
| 15Min | short | 1 | 0,2 | 18.000 | 0,14 | 0,14 | 0,00 % | 0,13 % |
| 15Min | short | 5 | 1,2 | 18.000 | 0,39 | 0,39 | 0,17 % | 2,24 % |
| 15Min | short | 20 | 5 | 18.000 | 0,89 | 0,89 | 1,38 % | 11,78 % |
| 15Min | short | 60 | 15 | 18.000 | 1,58 | 1,52 | 5,51 % | 35,02 % |
| 15Min | short | 240 | 60 | 18.000 | 3 | 2,51 | 26,44 % | 65,72 % |
| 1Hour | long | 1 | 1 | 18.000 | 0,33 | 0,33 | 0,03 % | 0,71 % |
| 1Hour | long | 5 | 5 | 18.000 | 0,93 | 0,92 | 0,52 % | 10,23 % |
| 1Hour | long | 20 | 20 | 18.000 | 2,08 | 1,95 | 5,84 % | 36,41 % |
| 1Hour | long | 60 | 60 | 18.000 | 3,76 | 3,09 | 21,23 % | 58,38 % |
| 1Hour | long | 240 | 240 | 18.000 | 6,91 | 4,64 | 49,81 % | 74,94 % |
| 1Hour | short | 1 | 1 | 18.000 | 0,33 | 0,33 | 0,03 % | 0,75 % |
| 1Hour | short | 5 | 5 | 18.000 | 0,89 | 0,89 | 0,69 % | 11,03 % |
| 1Hour | short | 20 | 20 | 18.000 | 1,89 | 1,78 | 7,53 % | 40,65 % |
| 1Hour | short | 60 | 60 | 18.000 | 3,17 | 2,62 | 26,89 % | 64,79 % |
| 1Hour | short | 240 | 240 | 18.000 | 5,12 | 3,52 | 60,93 % | 85,48 % |

Ticker-Übersicht (216 Gruppen in `a30b_potential_curves.csv`, `group_level=by_ticker`): Für 50x/1Hour/Short reicht der Median des MFE (Basiswert %, alle Einstiege) über die 9 Ticker von 1,46 % bis 2,25 % (Nenner je Ticker `n_einstiege` in der CSV).

**Realitätscheck:** Passives Halten bis zum KO endet an der reinen Barriere (Basiswert −`100/Hebel` % zum Entry) — die Brutto-MFE-Werte oben wären nur mit aktivem Exit am günstigsten Punkt realisierbar und sind deshalb Obergrenzen, keine Erwartungswerte. Der Giveback zeigt, wie viel vom Peak bis KO/Datenende wieder verloren geht; hohe Ziel-Schwellen (E6-2) werden umso seltener erreicht und dort, wo sie erreicht werden, typischerweise erst nach längerer Haltedauer mit gleichzeitig steigendem kumulierten KO-Anteil (E6-3).

## 9. E7: Konkrete Exit- & Haltedauer-Regeln für A29/A32

**Kausale Giveback-Regel (brutto, ohne Kosten/Spreads):** Das laufende günstige Extrem wird nur aus Kerzen bis `t-1` gebildet; am Balken `t` löst ein Rücklauf vom Extrem ≥ `0.005` × Entry **und** ≥ `0.5` × ATR14(Einstieg) den Exit zum ungünstigsten Preis des Trigger-Balkens aus (Long: Low, Short: High — OHLC-konservativ). Der KO-Balken ist von der Suche ausgenommen (KO hat Vorrang; passiver KO = −100 % Brutto-Scheinwert an der reinen Barriere). Zensierte Fälle ohne Trigger enden am Datenende. **max_hold-Policy:** größte Stützstelle (1/5/20/60/240 Kerzen) mit kumuliertem KO-Anteil ≤ `0.2` (Anteil von `n_einstiege`), sonst kleinste Stützstelle — eine dokumentierte Kandidaten-Policy für A29/A32, kein Optimalitätsnachweis. Alle Anteile über `n_einstiege`, KO-Teilmengen-Nenner (`n_ko`) explizit benannt.

![E7 Exit- und Haltedauer-Kurven](a30b_exit_rules_curves.png)

**Abbildung 3 – `a30b_exit_rules_curves.png` (300 DPI):** Reihe 1–2: kumulierter KO-Anteil bzw. medianes gedeckeltes MFE (Basiswert %, alle) über den max_hold-Stützstellen je Hebel × Richtung. Reihe 3: mediane gepaarte Differenz Giveback-Regel minus passiv (Brutto Hebel-%) je Hebel.

### E7-1: Entscheidungsmatrix max_hold (Primärgruppen)

| Hebel | TF | Richtung | n | nKO | Empfohlene max_hold Kerzen | = Handelsstunden | Kumul. KO bei Cap | Vermiedene KO (Anteil von n) | Med. gedeckeltes MFE Basis % bei Cap (alle) | Median ungenutztes Potenzial Basis % (alle) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 18.000 | 7.336 | 240 | 20 | 9,71 % | 31,05 % | 1,86 | 1,04 |
| 30 | 5Min | long | 18.000 | 9.143 | 240 | 20 | 19,33 % | 31,46 % | 1,82 | 0,43 |
| 40 | 5Min | long | 18.000 | 9.988 | 60 | 5 | 6,45 % | 49,04 % | 0,69 | 1,77 |
| 50 | 5Min | long | 18.000 | 10.991 | 60 | 5 | 11,71 % | 49,36 % | 0,68 | 1,36 |
| 20 | 5Min | short | 18.000 | 8.004 | 240 | 20 | 8,69 % | 35,78 % | 1,33 | 0 |
| 30 | 5Min | short | 18.000 | 11.487 | 60 | 5 | 4,01 % | 59,81 % | 0,62 | 0,9 |
| 40 | 5Min | short | 18.000 | 13.453 | 60 | 5 | 8,45 % | 66,29 % | 0,61 | 0,49 |
| 50 | 5Min | short | 18.000 | 14.561 | 60 | 5 | 12,62 % | 68,27 % | 0,61 | 0,24 |
| 20 | 15Min | long | 18.000 | 9.501 | 240 | 60 | 17,11 % | 35,67 % | 2,81 | 0 |
| 30 | 15Min | long | 18.000 | 11.654 | 60 | 15 | 10,64 % | 54,10 % | 1,4 | 1,39 |
| 40 | 15Min | long | 18.000 | 13.007 | 20 | 5 | 5,19 % | 67,07 % | 0,65 | 1,63 |
| 50 | 15Min | long | 18.000 | 13.815 | 20 | 5 | 9,62 % | 67,13 % | 0,65 | 1,15 |
| 20 | 15Min | short | 18.000 | 10.363 | 60 | 15 | 5,51 % | 52,07 % | 1,17 | 1,45 |
| 30 | 15Min | short | 18.000 | 13.062 | 60 | 15 | 14,87 % | 57,69 % | 1,16 | 0,66 |
| 40 | 15Min | short | 18.000 | 14.302 | 20 | 5 | 7,26 % | 72,20 % | 0,63 | 1 |
| 50 | 15Min | short | 18.000 | 15.077 | 20 | 5 | 11,78 % | 71,98 % | 0,62 | 0,57 |
| 20 | 1Hour | long | 18.000 | 11.463 | 20 | 20 | 5,84 % | 57,84 % | 1,56 | 3,03 |
| 30 | 1Hour | long | 18.000 | 13.332 | 20 | 20 | 16,74 % | 57,33 % | 1,54 | 1,36 |
| 40 | 1Hour | long | 18.000 | 14.408 | 5 | 5 | 5,81 % | 74,23 % | 0,64 | 1,79 |
| 50 | 1Hour | long | 18.000 | 15.013 | 5 | 5 | 10,23 % | 73,17 % | 0,64 | 1,18 |
| 20 | 1Hour | short | 18.000 | 15.517 | 20 | 20 | 7,53 % | 78,68 % | 1,39 | 1,59 |
| 30 | 1Hour | short | 18.000 | 16.485 | 20 | 20 | 19,47 % | 72,11 % | 1,37 | 0,43 |
| 40 | 1Hour | short | 18.000 | 16.881 | 5 | 5 | 6,66 % | 87,12 % | 0,63 | 1,12 |
| 50 | 1Hour | short | 18.000 | 17.116 | 5 | 5 | 11,03 % | 84,06 % | 0,62 | 0,72 |

### E7-2: Kausale Giveback-Regel vs. passives Halten (brutto, ohne Kosten)

| Hebel | TF | Richtung | n | Early-Exit Anteil (von n) | Early vor KO (Anteil von nKO) | KO nach Regel (von n) | Med. Ergebnis Regel Hebel-% (alle) | Med. Ergebnis passiv Hebel-% (alle) | Med. gepaarte Diff. Hebel-% (alle) | Regel schlägt passiv (von n) | Ex-post Obergrenze Med. Hebel-% (alle, nur Referenz) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 5Min | long | 18.000 | 98,35 % | 99,86 % | 0,06 % | -5,4 | 38,8 | -37,7 | 44,43 % | 76,2 |
| 30 | 5Min | long | 18.000 | 97,91 % | 99,02 % | 0,50 % | -8,2 | -100 | 48,9 | 53,27 % | 100 |
| 40 | 5Min | long | 18.000 | 97,72 % | 98,77 % | 0,68 % | -10,9 | -100 | 69,9 | 57,32 % | 119,7 |
| 50 | 5Min | long | 18.000 | 97,53 % | 98,56 % | 0,88 % | -13,6 | -100 | 72 | 62,56 % | 128,9 |
| 20 | 5Min | short | 18.000 | 98,76 % | 99,99 % | 0,01 % | -5,9 | -78,8 | 70,6 | 77,46 % | 47,8 |
| 30 | 5Min | short | 18.000 | 98,72 % | 99,93 % | 0,04 % | -8,8 | -100 | 84,2 | 79,95 % | 56,6 |
| 40 | 5Min | short | 18.000 | 98,10 % | 99,11 % | 0,67 % | -11,8 | -100 | 81,9 | 82,52 % | 59,7 |
| 50 | 5Min | short | 18.000 | 96,74 % | 97,50 % | 2,02 % | -14,7 | -100 | 79,1 | 83,15 % | 66,9 |
| 20 | 15Min | long | 18.000 | 99,40 % | 99,95 % | 0,03 % | -6,5 | -100 | 76,8 | 54,69 % | 92,7 |
| 30 | 15Min | long | 18.000 | 99,17 % | 99,61 % | 0,26 % | -9,8 | -100 | 81,9 | 65,47 % | 104,9 |
| 40 | 15Min | long | 18.000 | 98,87 % | 99,23 % | 0,56 % | -13,1 | -100 | 79,1 | 72,56 % | 106,5 |
| 50 | 15Min | long | 18.000 | 98,34 % | 98,58 % | 1,09 % | -16,4 | -100 | 75,4 | 76,65 % | 109,1 |
| 20 | 15Min | short | 18.000 | 99,56 % | 99,92 % | 0,04 % | -6,6 | -100 | 85,5 | 79,59 % | 68,7 |
| 30 | 15Min | short | 18.000 | 99,42 % | 99,76 % | 0,18 % | -9,9 | -100 | 84,9 | 82,51 % | 79,4 |
| 40 | 15Min | short | 18.000 | 98,68 % | 98,84 % | 0,92 % | -13,2 | -100 | 81,6 | 84,72 % | 84,3 |
| 50 | 15Min | short | 18.000 | 97,58 % | 97,59 % | 2,02 % | -16,5 | -100 | 78,4 | 85,75 % | 85 |
| 20 | 1Hour | long | 18.000 | 99,69 % | 99,81 % | 0,12 % | -8,4 | -100 | 81,6 | 64,14 % | 105,8 |
| 30 | 1Hour | long | 18.000 | 99,24 % | 99,22 % | 0,58 % | -12,7 | -100 | 79,5 | 74,04 % | 112,6 |
| 40 | 1Hour | long | 18.000 | 98,02 % | 97,75 % | 1,80 % | -16,9 | -100 | 75,5 | 78,98 % | 111,7 |
| 50 | 1Hour | long | 18.000 | 96,21 % | 95,67 % | 3,61 % | -21,1 | -100 | 71,1 | 81,16 % | 114 |
| 20 | 1Hour | short | 18.000 | 99,72 % | 99,83 % | 0,15 % | -8,5 | -100 | 89,4 | 92,81 % | 78,1 |
| 30 | 1Hour | short | 18.000 | 99,29 % | 99,36 % | 0,58 % | -12,8 | -100 | 85,3 | 93,72 % | 85,1 |
| 40 | 1Hour | short | 18.000 | 98,11 % | 98,12 % | 1,76 % | -17,1 | -100 | 81 | 95,17 % | 86,9 |
| 50 | 1Hour | short | 18.000 | 96,24 % | 96,18 % | 3,63 % | -21,4 | -100 | 76,7 | 93,62 % | 88,8 |

**Risiko-Hinweis:** Höchste Hebel und 1Hour/Short bleiben auch mit Regel die KO-gefährdetsten Gruppen (siehe Tabellen: hoher `n_ko`-Anteil, frühe Caps, großer Abstand zur ex-post Obergrenze). Die Giveback-Ergebnisse sind Brutto-Werte — Gebühren/Spreads würden frühe Exits belasten und sind in A29/A32 zu modellieren, nicht hier. Zeitrahmen decken unterschiedliche Kalenderzeiträume ab (Abschnitt 1); max_hold-/Exit-Werte sind je TF getrennt zu übernehmen, nicht über Zeitrahmen zu mitteln. Die Regeln sind Kandidaten für A29/A32-Tests (kausal, nur Information bis `t`), keine validierte Strategie.

## 10. Grenzen und Reproduzierbarkeit

- OHLC statt Tick, reine Barriere ohne Spread/Gebuehren/Zertifikatslogik, ueberlappende Einstiege, unterschiedliche Zeitraume je TF, Datenende-Zensur (s. Abschnitt 2). Retrospektive MFE-/Turn-Spalten sind Auswertung/Labels — niemals Modell-Features (Look-Ahead-Verbot).
- Artefakte: `results/a30b_per_entry.csv`, `a30b_summary_primary.csv`, `a30b_summary_by_ticker.csv`, `a30b_reversal_summary.csv`, `a30b_reversal_by_ticker.csv`, `a30b_potential_curves.csv` (E6), `a30b_exit_rules.csv` (E7), `data_manifest.json`, `reports/a30b_timing_report.md`, `reports/a30b_timing_overview.png`, `reports/a30b_decision_curves.png` (E6), `reports/a30b_exit_rules_curves.png` (E7).
- Befehle (Repo-Root `prepareTraining`):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/20261213_a30b_ko_timing/tests -p 'test_*.py' -v
python3 rl_trader/experiments/20261213_a30b_ko_timing/run_a30b_timing.py
python3 rl_trader/experiments/20261213_a30b_ko_timing/make_a30b_report.py
```

Zweiter Lauf in ein separates `--output-dir`/`--manifest` erzeugt byte-identische CSVs/Manifest (Determinismus-Test in `tests/test_e4_aggregate.py`); ohne `--overwrite` bricht der Lauf mit `FileExistsError` ab, statt Artefakte zu ueberschreiben.

