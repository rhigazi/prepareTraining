# A29: Strategie- & Verhältnis-Optimierung — Reporting

Status: vollständig (alle Pflichtartefakte vorhanden).

- Ausgewertete Läufe: `a29_c1_15m, a29_c1_1h`
- Eval-Ordner: `/content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_15m/eval, /content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_1h/eval`
- Erwartete Splits: `val, test, oot`
- Vorhandene Splits: `val, test, oot`
- OOT-Ticker (Checkpoint): `AAPL, AMZN`

## Datenquellen je Timeframe

| timeframe | Läufe (Datenquellen) |
|---|---|
| 1Hour | a29_c1_1h |
| 15Min | a29_c1_15m |
| 5Min | – |

Jeder Timeframe wird aus den dort genannten Läufen konsolidiert (1Hour und 15Min getrennt, keine Vermischung).

## Ausgangslage

Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`). Der A29-Eingriff hängt acht kausale Verhältniswerte an den State (KO-Puffer/ATR, Restweg zur Mitte in ATR und in Roundtrip-Gebühren, SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand. Datenquelle für `ml4t` ist `runs/eval_3ways/_data/ml4t_tol2/` mit 18/18 Feature-Spalten je Ticker und Timeframe; `prepared_data/` enthält nur 2/18 dieser Spalten und ist keine ml4t-Quelle. Zweiter OOT-Ticker neben AAPL ist AMZN (nur nach Datenverfügbarkeit).
Offene Lücke: die exakten Hauptlauf-Parameter des v6_mid_base-Laufs liegen in diesem Repo nicht mehr als Run vor und werden im Lauf-Manifest festgehalten statt geraten — siehe Abschnitt „Lücken“.

## A31 Ausgangslage & Eingriff

Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`); der A29-Eingriff hängt acht kausale Verhältniswerte an den State (KO-Puffer/ATR, Restweg zur Mitte in ATR und in Roundtrip-Gebühren, SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand.
Vorregistriert und unverändert: BC-Warmstart `--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`, `--a29-ratio` nur für C1, Seed 42, 100 Iterationen je C1-Lauf, OOT-Ticker AAPL+AMZN; keine Neuauswahl und keine Parameteränderung nach Sichtung von test/oot.
R31.0-Status: Wiederherstellung der C1-Artefakte durch exakte Replikation nach Manifest-Abschnitt 2.1/2.3/2.4 (Smoke, Training, Eval); der Abgleich gegen die eingefrorenen Werte in Manifest §5.1 steht in §8 mit MATCH (alle 6 Split-Aggregate exakt) – dieser Bericht ersetzt die Frozen-Werte in §5.1/§8 nicht und rechnet nur mit den vorliegenden Eval-Artefakten.
A31 selbst führt keine Trainingsläufe aus und verändert keine Parameter: Die Abschnitte unten sind eine rein diagnostische Auswertung der eingefrorenen C1-Eval-Artefakte auf val (Referenz), test und oot.


## Kernergebnisse

- Bevorzugter Schein (meiste Trades): 80x mit 124 Trades von 124 Trades in 4 Serien (Split `oot`).
- Mittlere Haltedauer: 33.04 Bars (Ø Hold, Nenner: trade_count).
- Exit an der Mitte (MID_EXIT): 41 Trades; SMA-Cross-Exits: 0 (unter `mr_only` wird der SMA-Restweg nur als Merkmal gezeigt, kein SMA-Exit ausgelöst).
- Trade-Frequenz: 124 Trades auf 4 Serien; Win-Rate 0.395, KO-Rate 0.347.
- Schein-Verteilung: 22x=0, 30x=0, 60x=0, 80x=124.

## Vergleich 1Hour vs. 15Min

### Timeframe-Tabelle (val)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | 7 | 42 | 2147 | 710 | 2857 | 0.25 | 13 | 0.310 | 20.0 | 38 | 4 |
| 15Min | 7 | 46 | -349 | 850 | 501 | 1.70 | 7 | 0.152 | 30.5 | 41 | 5 |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

### Timeframe-Tabelle (test)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | 7 | 49 | 15 | 740 | 755 | 0.98 | 24 | 0.490 | 22.3 | 48 | 1 |
| 15Min | 7 | 36 | -623 | 640 | 17 | 38.41 | 8 | 0.222 | 28.6 | 32 | 4 |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

### Timeframe-Tabelle (oot)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | 2 | 67 | 3209 | 1020 | 4229 | 0.24 | 32 | 0.478 | 31.2 | 67 | 0 |
| 15Min | 2 | 57 | -82 | 1030 | 948 | 1.09 | 11 | 0.193 | 35.2 | 55 | 2 |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

## Out-of-Ticker (AAPL + AMZN)

| ticker | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | win_rate | ko_count | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 2 | 64 | 2631 | 1080 | 3711 | 0.29 | 0.469 | 20 | 63 | 1 |
| AMZN | 2 | 60 | 496 | 970 | 1466 | 0.66 | 0.317 | 23 | 59 | 1 |

## Einordnung NVDA/GOOG/V

| ticker | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | win_rate | ko_count | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|
| NVDA | 2 | 15 | -988 | 220 | -768 | 0.29 | 0.133 | 8 | 15 | 0 |
| GOOG | 2 | 13 | -538 | 170 | -368 | 0.46 | 0.231 | 9 | 11 | 2 |
| V | 2 | 10 | -527 | 170 | -357 | 0.48 | 0.300 | 3 | 9 | 1 |

### Closed/Open je Ticker (closed_trade_count / open_at_end_count)

| ticker | series_count | closed_trade_count | open_at_end_count | trade_count |
|---|---|---|---|---|
| AAPL | 2 | 63 | 1 | 64 |
| AMZN | 2 | 59 | 1 | 60 |

Die Summe `closed_trade_count + open_at_end_count` ergibt je Ebene die `trade_count`; `open_at_end_count` zählt nur am Serienende offene Trades (exit_reason `eod`).

### Exit-Gründe (Mapping)

| Report-Label | Trades |
|---|---|
| MID_EXIT | 41 |
| BE_STOP | 0 |
| KNOCK_OUT | 43 |
| END_OPEN | 2 |
| SONSTIGE (close) | 38 |

Gemappte Summe: 124 Trades (Basis: `oot`-Aggregat, trade_count 124).

## A31-Kennzahlenmatrix (Split × TF × Ticker)

Jede Zelle ist disjunkt je Lauf (Split × TF des Laufs × Ticker) aus `eval_metrics.json` abgeleitet; TF-übergreifende Zeilen gibt es in dieser Matrix nicht. Fehlende Zellen/Felder stehen als „–“ und werden nicht mit 0 gefüllt; eine gespeicherte 0 bleibt 0. $-Werte mit 2 Nachkommastellen, Raten mit 3, Prozentwerte mit 2 Nachkommastellen und Einheit %.

### A31-Kennzahlenmatrix (val) – $/Zähler

| timeframe | ticker | series_count | trade_count | net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | fee_to_gross | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|
| 1Hour | NVDA | 1 | 10 | -191.40 | -41.40 | 150.00 | 3.62 | 9 | 1 |
| 1Hour | GOOG | 1 | 7 | 457.14 | 557.14 | 100.00 | 0.18 | 7 | 0 |
| 1Hour | V | 1 | 4 | 386.24 | 466.24 | 80.00 | 0.17 | 3 | 1 |
| 1Hour | MSFT | 1 | 6 | -151.06 | -51.06 | 100.00 | 1.96 | 5 | 1 |
| 1Hour | DIA | 1 | 4 | 87.83 | 157.83 | 70.00 | 0.44 | 3 | 1 |
| 1Hour | JNJ | 1 | 7 | 1122.93 | 1252.93 | 130.00 | 0.10 | 7 | 0 |
| 1Hour | JPM | 1 | 4 | 435.00 | 515.00 | 80.00 | 0.16 | 4 | 0 |
| 15Min | NVDA | 1 | 8 | -165.01 | -5.01 | 160.00 | 31.96 | 8 | 0 |
| 15Min | GOOG | 1 | 6 | -700.21 | -600.21 | 100.00 | 0.17 | 6 | 0 |
| 15Min | V | 1 | 8 | -903.74 | -763.74 | 140.00 | 0.18 | 7 | 1 |
| 15Min | MSFT | 1 | 5 | 121.43 | 211.43 | 90.00 | 0.43 | 4 | 1 |
| 15Min | DIA | 1 | 4 | -78.60 | 1.40 | 80.00 | 57.34 | 3 | 1 |
| 15Min | JNJ | 1 | 9 | 1093.62 | 1263.62 | 170.00 | 0.13 | 8 | 1 |
| 15Min | JPM | 1 | 6 | 283.33 | 393.33 | 110.00 | 0.28 | 5 | 1 |

### A31-Kennzahlenmatrix (val) – Raten/Verteilung

| timeframe | ticker | return_% | maxdd_mean_% | maxdd_worst_% | win_rate | avg_holding_bars (Bars) | ko_count | ko_rate | mid_exit_count | be_stop_count | cert_counts (22x/30x/60x/80x) | cert_shares_% (Nenner trade_count) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | NVDA | -1.91 % | 7.27 % | 7.27 % | 0.200 | 9.6 | 5 | 0.500 | 2 | 0 | 0/0/0/10 | 0.00/0.00/0.00/100.00 % (Nenner 10) |
| 1Hour | GOOG | 4.57 % | 3.83 % | 3.83 % | 0.429 | 32.3 | 4 | 0.571 | 2 | 0 | 0/0/0/7 | 0.00/0.00/0.00/100.00 % (Nenner 7) |
| 1Hour | V | 3.86 % | 1.99 % | 1.99 % | 0.750 | 27.2 | 0 | 0.000 | 2 | 0 | 0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4) |
| 1Hour | MSFT | -1.51 % | 4.95 % | 4.95 % | 0.333 | 9.5 | 2 | 0.333 | 1 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
| 1Hour | DIA | 0.88 % | 1.45 % | 1.45 % | 0.500 | 30.0 | 1 | 0.250 | 2 | 0 | 0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4) |
| 1Hour | JNJ | 11.23 % | 2.87 % | 2.87 % | 0.571 | 20.7 | 1 | 0.143 | 4 | 0 | 0/0/0/7 | 0.00/0.00/0.00/100.00 % (Nenner 7) |
| 1Hour | JPM | 4.35 % | 1.04 % | 1.04 % | 1.000 | 21.8 | 0 | 0.000 | 3 | 0 | 0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4) |
| 15Min | NVDA | -1.65 % | 3.35 % | 3.35 % | 0.500 | 26.5 | 0 | 0.000 | 2 | 0 | 0/0/0/8 | 0.00/0.00/0.00/100.00 % (Nenner 8) |
| 15Min | GOOG | -7.00 % | 7.00 % | 7.00 % | 0.000 | 33.0 | 2 | 0.333 | 0 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
| 15Min | V | -9.04 % | 9.13 % | 9.13 % | 0.000 | 28.5 | 2 | 0.250 | 0 | 0 | 0/0/0/8 | 0.00/0.00/0.00/100.00 % (Nenner 8) |
| 15Min | MSFT | 1.21 % | 2.03 % | 2.03 % | 0.600 | 46.0 | 1 | 0.200 | 2 | 0 | 0/0/0/5 | 0.00/0.00/0.00/100.00 % (Nenner 5) |
| 15Min | DIA | -0.79 % | 1.89 % | 1.89 % | 0.500 | 43.2 | 0 | 0.000 | 2 | 0 | 0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4) |
| 15Min | JNJ | 10.94 % | 2.10 % | 2.10 % | 0.667 | 23.4 | 1 | 0.111 | 5 | 0 | 0/0/0/9 | 0.00/0.00/0.00/100.00 % (Nenner 9) |
| 15Min | JPM | 2.83 % | 1.81 % | 1.81 % | 0.667 | 25.3 | 1 | 0.167 | 4 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
### A31-Kennzahlenmatrix (test) – $/Zähler

| timeframe | ticker | series_count | trade_count | net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | fee_to_gross | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|
| 1Hour | NVDA | 1 | 10 | -647.39 | -517.39 | 130.00 | 0.25 | 10 | 0 |
| 1Hour | GOOG | 1 | 10 | -381.74 | -251.74 | 130.00 | 0.52 | 9 | 1 |
| 1Hour | V | 1 | 4 | -299.78 | -239.78 | 60.00 | 0.25 | 4 | 0 |
| 1Hour | MSFT | 1 | 6 | 1009.05 | 1119.05 | 110.00 | 0.10 | 6 | 0 |
| 1Hour | DIA | 1 | 3 | 125.39 | 185.39 | 60.00 | 0.32 | 3 | 0 |
| 1Hour | JNJ | 1 | 11 | 204.30 | 384.30 | 180.00 | 0.47 | 11 | 0 |
| 1Hour | JPM | 1 | 5 | 4.67 | 74.67 | 70.00 | 0.94 | 5 | 0 |
| 15Min | NVDA | 1 | 5 | -340.20 | -250.20 | 90.00 | 0.36 | 5 | 0 |
| 15Min | GOOG | 1 | 3 | -156.67 | -116.67 | 40.00 | 0.34 | 2 | 1 |
| 15Min | V | 1 | 6 | -227.09 | -117.09 | 110.00 | 0.94 | 5 | 1 |
| 15Min | MSFT | 1 | 6 | 151.09 | 251.09 | 100.00 | 0.40 | 5 | 1 |
| 15Min | DIA | 1 | 5 | 158.81 | 258.81 | 100.00 | 0.39 | 4 | 1 |
| 15Min | JNJ | 1 | 8 | -300.94 | -160.94 | 140.00 | 0.87 | 8 | 0 |
| 15Min | JPM | 1 | 3 | 91.65 | 151.65 | 60.00 | 0.40 | 3 | 0 |

### A31-Kennzahlenmatrix (test) – Raten/Verteilung

| timeframe | ticker | return_% | maxdd_mean_% | maxdd_worst_% | win_rate | avg_holding_bars (Bars) | ko_count | ko_rate | mid_exit_count | be_stop_count | cert_counts (22x/30x/60x/80x) | cert_shares_% (Nenner trade_count) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | NVDA | -6.47 % | 10.22 % | 10.22 % | 0.100 | 14.9 | 7 | 0.700 | 1 | 0 | 0/0/0/10 | 0.00/0.00/0.00/100.00 % (Nenner 10) |
| 1Hour | GOOG | -3.82 % | 8.32 % | 8.32 % | 0.200 | 15.1 | 7 | 0.700 | 1 | 0 | 0/0/0/10 | 0.00/0.00/0.00/100.00 % (Nenner 10) |
| 1Hour | V | -3.00 % | 4.52 % | 4.52 % | 0.250 | 21.5 | 2 | 0.500 | 1 | 0 | 0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4) |
| 1Hour | MSFT | 10.09 % | 2.13 % | 2.13 % | 0.667 | 22.7 | 1 | 0.167 | 3 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
| 1Hour | DIA | 1.25 % | 2.33 % | 2.33 % | 0.667 | 48.3 | 0 | 0.000 | 2 | 0 | 0/0/0/3 | 0.00/0.00/0.00/100.00 % (Nenner 3) |
| 1Hour | JNJ | 2.04 % | 3.97 % | 3.97 % | 0.455 | 16.6 | 4 | 0.364 | 4 | 0 | 0/0/0/11 | 0.00/0.00/0.00/100.00 % (Nenner 11) |
| 1Hour | JPM | 0.05 % | 6.02 % | 6.02 % | 0.200 | 49.0 | 3 | 0.600 | 1 | 0 | 0/0/0/5 | 0.00/0.00/0.00/100.00 % (Nenner 5) |
| 15Min | NVDA | -3.40 % | 5.35 % | 5.35 % | 0.200 | 28.0 | 1 | 0.200 | 0 | 0 | 0/0/0/5 | 0.00/0.00/0.00/100.00 % (Nenner 5) |
| 15Min | GOOG | -1.57 % | 2.67 % | 2.67 % | 0.333 | 19.3 | 2 | 0.667 | 0 | 0 | 0/0/0/3 | 0.00/0.00/0.00/100.00 % (Nenner 3) |
| 15Min | V | -2.27 % | 3.12 % | 3.12 % | 0.333 | 37.3 | 1 | 0.167 | 1 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
| 15Min | MSFT | 1.51 % | 3.79 % | 3.79 % | 0.333 | 24.5 | 2 | 0.333 | 2 | 0 | 0/0/0/6 | 0.00/0.00/0.00/100.00 % (Nenner 6) |
| 15Min | DIA | 1.59 % | 0.88 % | 0.88 % | 0.800 | 41.8 | 0 | 0.000 | 4 | 0 | 0/0/0/5 | 0.00/0.00/0.00/100.00 % (Nenner 5) |
| 15Min | JNJ | -3.01 % | 4.80 % | 4.80 % | 0.250 | 27.9 | 2 | 0.250 | 0 | 0 | 0/0/0/8 | 0.00/0.00/0.00/100.00 % (Nenner 8) |
| 15Min | JPM | 0.92 % | 1.48 % | 1.48 % | 0.667 | 9.3 | 0 | 0.000 | 2 | 0 | 0/0/0/3 | 0.00/0.00/0.00/100.00 % (Nenner 3) |
### A31-Kennzahlenmatrix (oot) – $/Zähler

| timeframe | ticker | series_count | trade_count | net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | fee_to_gross | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|
| 1Hour | AAPL | 1 | 36 | 2156.12 | 2736.12 | 580.00 | 0.21 | 36 | 0 |
| 1Hour | AMZN | 1 | 31 | 1052.88 | 1492.88 | 440.00 | 0.29 | 31 | 0 |
| 15Min | AAPL | 1 | 28 | 474.59 | 974.59 | 500.00 | 0.51 | 27 | 1 |
| 15Min | AMZN | 1 | 29 | -556.84 | -26.84 | 530.00 | 19.75 | 28 | 1 |

### A31-Kennzahlenmatrix (oot) – Raten/Verteilung

| timeframe | ticker | return_% | maxdd_mean_% | maxdd_worst_% | win_rate | avg_holding_bars (Bars) | ko_count | ko_rate | mid_exit_count | be_stop_count | cert_counts (22x/30x/60x/80x) | cert_shares_% (Nenner trade_count) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | AAPL | 21.56 % | 10.41 % | 10.41 % | 0.417 | 24.5 | 14 | 0.389 | 13 | 0 | 0/0/0/36 | 0.00/0.00/0.00/100.00 % (Nenner 36) |
| 1Hour | AMZN | 10.53 % | 9.50 % | 9.50 % | 0.226 | 39.1 | 18 | 0.581 | 7 | 0 | 0/0/0/31 | 0.00/0.00/0.00/100.00 % (Nenner 31) |
| 15Min | AAPL | 4.75 % | 4.72 % | 4.72 % | 0.536 | 40.1 | 6 | 0.214 | 13 | 0 | 0/0/0/28 | 0.00/0.00/0.00/100.00 % (Nenner 28) |
| 15Min | AMZN | -5.57 % | 7.75 % | 7.75 % | 0.414 | 30.4 | 5 | 0.172 | 8 | 0 | 0/0/0/29 | 0.00/0.00/0.00/100.00 % (Nenner 29) |

Hinweis zu Fee/Gross: Bei Gross ≤ 0 $ ist Fee/Gross rechnerisch, nicht interpretierbar (Fußnote zu `fee_to_gross`); Gross = 0 $ und Fees > 0 $ wird als `n/a` gezeigt, 0 Trades als „–“.

### A31 Split×TF-Aggregate (C1 disjunkt)

| split | timeframe | series_count | trade_count | net_pnl_usd ($) | gross_pnl_usd ($) | fees_usd ($) | fee_to_gross | return_% | maxdd_mean_% | maxdd_worst_% |
|---|---|---|---|---|---|---|---|---|---|---|
| val | 1Hour | 7 | 42 | 2146.69 | 2856.69 | 710.00 | 0.25 | 3.07 % | 3.34 % | 7.27 % |
| val | 15Min | 7 | 46 | -349.18 | 500.82 | 850.00 | 1.70 | -0.50 % | 3.90 % | 9.13 % |
| test | 1Hour | 7 | 49 | 14.50 | 754.50 | 740.00 | 0.98 | 0.02 % | 5.36 % | 10.22 % |
| test | 15Min | 7 | 36 | -623.34 | 16.66 | 640.00 | 38.41 | -0.89 % | 3.16 % | 5.35 % |
| oot | 1Hour | 2 | 67 | 3209.00 | 4229.00 | 1020.00 | 0.24 | 16.05 % | 9.96 % | 10.41 % |
| oot | 15Min | 2 | 57 | -82.24 | 947.76 | 1030.00 | 1.09 | -0.41 % | 6.23 % | 7.75 % |

### Quellen-Legende (A31-Kennzahlenmatrix)

- Return % / MaxDD (Ø und Worst): `eval_metrics.json: splits.<split>.by_ticker.rl_agent.<ticker>.mean_return`, `.mean_max_drawdown`, `.worst_max_drawdown` (Gegenprobe `per_series_<split>_rl_agent.csv`: `total_return`, `max_drawdown`)
- Trades/Serien: `.trade_count` / `.series_count` in `eval_metrics.json: splits.<split>.by_ticker.rl_agent` (Nenner jeder Rate)
- Winrate / Ø Haltedauer: `.win_rate`, `.avg_holding_bars` (Gegenprobe `trades_<split>_rl_agent.csv` mit `net_pnl_usd > 0` bzw. `holding_bars`)
- KO / KO-Rate: `.ko_count`; KO-Rate neu gerechnet als `ko_count/trade_count` (gespeicherte `.ko_rate` nur Gegenprobe; Nenner 0 → „–“)
- MID_EXIT / BE_STOP: `.mid_exit_count` (Fallback `exit_reason_counts[mid_target]`), `.be_stop_count`, Gegenprobe `exit_reason_counts` und `trades_<split>_rl_agent.csv: exit_reason`
- Fees/Gross/Net ($): `.fees_usd`, `.gross_pnl_usd`, `.net_pnl_usd` in `eval_metrics.json: splits.<split>.by_ticker.rl_agent`; Probe `gross − fees = net` je Zelle (Abweichung → Lücke, keine Korrektur)
- Fee/Gross: neu gerechnet `fees_usd/abs(gross_pnl_usd)` aus denselben Feldern (Gross ≤ 0 → Fußnote; Gross = 0 → `n/a` bzw. `0.00`; 0 Trades → „–“)
- Schein-Verteilung: `cert_counts` und `cert_stats` (`cert_stats[].share`) in `eval_metrics.json: splits.<split>.by_ticker.rl_agent`; A31-Anteile mit Nenner `trade_count`
- closed / open_at_end: `.closed_trade_count`, `.open_at_end_count` (Gegenprobe `eod_count` / `exit_reason=eod` in `trades_<split>_rl_agent.csv`); Summe muss `trade_count` ergeben
- Split×TF-Aggregate: `eval_metrics.json: splits.<split>.by_timeframe.rl_agent.<timeframe>`
- Gegenproben: `trades_<split>_rl_agent.csv` und `per_series_<split>_rl_agent.csv` (Summen/Mittel gegen die JSON-Zelle; fehlende Datei/Spalte → Gegenprobe ist Lücke, JSON-Werte bleiben)


### Gegenproben & Summenproben (A31)

- Alle geprüften Summen- und CSV-Gegenproben ohne Abweichung; eine fehlende Gegenprobe-Quelldatei wäre oben als Lücke benannt.

## A31 Diagnose (a): 80x-Konzentration & BE-Stops auf test/oot

Vergleichsmaßstab ist ein nominaler Round-Trip 20 $ (10 $/Order × 2), fee_basis 2. Jeder Fees/Trade-Wert ist ein Ist-Wert aus den Artefakten (`fees_usd/trade_count`) und wird niemals auf 20 $ normiert; Abweichungen vom Nominalwert werden in der Tabelle markiert.

| split | timeframe | ticker | Trades (Nenner) | 80x (Zähler/Nenner) | 80x-Anteil | BE_STOP (Zähler/Nenner) | KO-Rate | MaxDD Ø/Worst % | Fees/Trade $ |
|---|---|---|---|---|---|---|---|---|---|
| test | 1Hour | NVDA | 10 | 10/10 | 100.00 % | 0/10 | 7/10 = 70.00 % | 10.22 % / 10.22 % | 13.00 $ (Abweichung zu 20 $ nominal) |
| test | 1Hour | GOOG | 10 | 10/10 | 100.00 % | 0/10 | 7/10 = 70.00 % | 8.32 % / 8.32 % | 13.00 $ (Abweichung zu 20 $ nominal) |
| test | 1Hour | V | 4 | 4/4 | 100.00 % | 0/4 | 2/4 = 50.00 % | 4.52 % / 4.52 % | 15.00 $ (Abweichung zu 20 $ nominal) |
| test | 1Hour | MSFT | 6 | 6/6 | 100.00 % | 0/6 | 1/6 = 16.67 % | 2.13 % / 2.13 % | 18.33 $ (Abweichung zu 20 $ nominal) |
| test | 1Hour | DIA | 3 | 3/3 | 100.00 % | 0/3 | 0/3 = 0.00 % | 2.33 % / 2.33 % | 20.00 $ |
| test | 1Hour | JNJ | 11 | 11/11 | 100.00 % | 0/11 | 4/11 = 36.36 % | 3.97 % / 3.97 % | 16.36 $ (Abweichung zu 20 $ nominal) |
| test | 1Hour | JPM | 5 | 5/5 | 100.00 % | 0/5 | 3/5 = 60.00 % | 6.02 % / 6.02 % | 14.00 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | NVDA | 5 | 5/5 | 100.00 % | 0/5 | 1/5 = 20.00 % | 5.35 % / 5.35 % | 18.00 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | GOOG | 3 | 3/3 | 100.00 % | 0/3 | 2/3 = 66.67 % | 2.67 % / 2.67 % | 13.33 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | V | 6 | 6/6 | 100.00 % | 0/6 | 1/6 = 16.67 % | 3.12 % / 3.12 % | 18.33 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | MSFT | 6 | 6/6 | 100.00 % | 0/6 | 2/6 = 33.33 % | 3.79 % / 3.79 % | 16.67 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | DIA | 5 | 5/5 | 100.00 % | 0/5 | 0/5 = 0.00 % | 0.88 % / 0.88 % | 20.00 $ |
| test | 15Min | JNJ | 8 | 8/8 | 100.00 % | 0/8 | 2/8 = 25.00 % | 4.80 % / 4.80 % | 17.50 $ (Abweichung zu 20 $ nominal) |
| test | 15Min | JPM | 3 | 3/3 | 100.00 % | 0/3 | 0/3 = 0.00 % | 1.48 % / 1.48 % | 20.00 $ |
| oot | 1Hour | AAPL | 36 | 36/36 | 100.00 % | 0/36 | 14/36 = 38.89 % | 10.41 % / 10.41 % | 16.11 $ (Abweichung zu 20 $ nominal) |
| oot | 1Hour | AMZN | 31 | 31/31 | 100.00 % | 0/31 | 18/31 = 58.06 % | 9.50 % / 9.50 % | 14.19 $ (Abweichung zu 20 $ nominal) |
| oot | 15Min | AAPL | 28 | 28/28 | 100.00 % | 0/28 | 6/28 = 21.43 % | 4.72 % / 4.72 % | 17.86 $ (Abweichung zu 20 $ nominal) |
| oot | 15Min | AMZN | 29 | 29/29 | 100.00 % | 0/29 | 5/29 = 17.24 % | 7.75 % / 7.75 % | 18.28 $ (Abweichung zu 20 $ nominal) |

### AAPL vs. AMZN auf oot (Gegenprobe)

- OOT 1Hour: AAPL Netto +2156.12 $ (36 Trades, KO-Rate 14/36 = 38.89 %), AMZN Netto +1052.88 $ (31 Trades, KO-Rate 18/31 = 58.06 %) – AMZN hat die höhere KO-Rate.
- OOT 15Min: AAPL Netto +474.59 $ (28 Trades, KO-Rate 6/28 = 21.43 %), AMZN Netto -556.84 $ (29 Trades, KO-Rate 5/29 = 17.24 %) – AAPL hat die höhere KO-Rate.
- OOT TF-übergreifend (Summe beider TFs, als TF-übergreifend beschriftet): AAPL Netto +2630.71 $ (64 Trades, KO-Rate 20/64 = 31.25 %), AMZN Netto +496.05 $ (60 Trades, KO-Rate 23/60 = 38.33 %) – AMZN hat die höhere KO-Rate.

Zu BE_STOP liegt für alle vorhandenen test/oot-Zellen eine Angabe vor (gespeicherte 0 bleibt 0).

Abweichung vom nominalen Round-Trip 20 $ (Ist-Werte): test/1Hour/NVDA Ist-Wert 13.00 $/Trade statt nominal 20 $; test/1Hour/GOOG Ist-Wert 13.00 $/Trade statt nominal 20 $; test/1Hour/V Ist-Wert 15.00 $/Trade statt nominal 20 $; test/1Hour/MSFT Ist-Wert 18.33 $/Trade statt nominal 20 $; test/1Hour/JNJ Ist-Wert 16.36 $/Trade statt nominal 20 $; test/1Hour/JPM Ist-Wert 14.00 $/Trade statt nominal 20 $; test/15Min/NVDA Ist-Wert 18.00 $/Trade statt nominal 20 $; test/15Min/GOOG Ist-Wert 13.33 $/Trade statt nominal 20 $; test/15Min/V Ist-Wert 18.33 $/Trade statt nominal 20 $; test/15Min/MSFT Ist-Wert 16.67 $/Trade statt nominal 20 $; test/15Min/JNJ Ist-Wert 17.50 $/Trade statt nominal 20 $; oot/1Hour/AAPL Ist-Wert 16.11 $/Trade statt nominal 20 $; oot/1Hour/AMZN Ist-Wert 14.19 $/Trade statt nominal 20 $; oot/15Min/AAPL Ist-Wert 17.86 $/Trade statt nominal 20 $; oot/15Min/AMZN Ist-Wert 18.28 $/Trade statt nominal 20 $.

Exit-Summenprobe je Zelle (`mid_target`/`be_stop`/`knockout`/`close`/`eod` gegen `trade_count`):
- Ohne Meldung für alle Zellen mit `exit_reason_counts`.

Gleichzeitiges Auftreten statt Kausalität: 80x-Anteil, BE_STOP, Drawdown, KO-Rate und Gebührenlast werden je Zelle gemeinsam berichtet – das beschreibt gleichzeitiges Auftreten in derselben Zelle. Verteilung ≠ Kausalität: Aus diesen Verteilungen folgt kein Kausalnachweis und keine Wirkursache.

Kontext ohne Wirkungsbehauptung: Ohne `--be-trail` ist BE_STOP = 0 erwartbar (Manifest §5.4); das ist Kontext zur Mechanik, keine gemessene Wirkung in diesen Zellen. Fehlende BE-Angaben stehen als „– (keine Angabe)“ und werden nicht als 0 gelesen.


## A31 Diagnose (b): Timeframe- & Ticker-Vergleich

Der val-Anker ist ein Netto-$ (kein Return %); jede Zeile nennt ihre Einheit. Die Auswahl (C0/C1, Timeframe) folgt allein dem vorregistrierten val-Verfahren – es erfolgt keine Auswahl und keine Parameteränderung nach test/oot.

### val-Anker je Timeframe (Referenz, Netto-$)

- val-Anker 1Hour: Netto +2146.69 $ (42 Trades, KO-Rate 13/42 = 30.95 %)
- val-Anker 15Min: Netto -349.18 $ (46 Trades, KO-Rate 7/46 = 15.22 %)
- Δ val (1Hour − 15Min): Netto +2495.87 $ (1Hour minus 15Min, mit Vorzeichen)

### test/oot je Timeframe (Gegenüberstellung)

| split | timeframe | Netto $ | Gross $ | Fees $ | Trades | KO-Rate |
|---|---|---|---|---|---|---|
| test | 1Hour | 14.50 | 754.50 | 740.00 | 49 | 24/49 = 48.98 % |
| test | 15Min | -623.34 | 16.66 | 640.00 | 36 | 8/36 = 22.22 % |
| oot | 1Hour | 3209.00 | 4229.00 | 1020.00 | 67 | 32/67 = 47.76 % |
| oot | 15Min | -82.24 | 947.76 | 1030.00 | 57 | 11/57 = 19.30 % |

Es erfolgt keine Auswahl und keine Parameteränderung nach test/oot (kein Fischen auf den finalen Splits); die Gegenüberstellung dient nur der Diagnose.

### OOT TF×Ticker (AAPL/AMZN je TF getrennt)

| timeframe | ticker | Netto $ | Trades | KO-Rate |
|---|---|---|---|---|
| 1Hour | AAPL | 2156.12 | 36 | 14/36 = 38.89 % |
| 1Hour | AMZN | 1052.88 | 31 | 18/31 = 58.06 % |
| 15Min | AAPL | 474.59 | 28 | 6/28 = 21.43 % |
| 15Min | AMZN | -556.84 | 29 | 5/29 = 17.24 % |

TF-übergreifend (Summe beider TFs, als TF-übergreifend beschriftet): AAPL Netto +2630.71 $, AMZN Netto +496.05 $. Maßgeblich getrennt bleiben die vier TF×Ticker-Zellen oben.

### Risikoticker auf test (NVDA/GOOG/V)

| timeframe | ticker | Trades | KO-Rate | MaxDD Ø/Worst % | Fees/Trade $ |
|---|---|---|---|---|---|
| 1Hour | NVDA | 10 | 7/10 = 70.00 % | 10.22 % / 10.22 % | 13.00 $ |
| 1Hour | GOOG | 10 | 7/10 = 70.00 % | 8.32 % / 8.32 % | 13.00 $ |
| 1Hour | V | 4 | 2/4 = 50.00 % | 4.52 % / 4.52 % | 15.00 $ |
| 15Min | NVDA | 5 | 1/5 = 20.00 % | 5.35 % / 5.35 % | 18.00 $ |
| 15Min | GOOG | 3 | 2/3 = 66.67 % | 2.67 % / 2.67 % | 13.33 $ |
| 15Min | V | 6 | 1/6 = 16.67 % | 3.12 % / 3.12 % | 18.33 $ |
- Rechnerisch höchste KO-Rate unter NVDA/GOOG/V auf test: NVDA (1Hour, 7/10 = 70.00 %), GOOG (1Hour, 7/10 = 70.00 %) – aus den Daten gerechnet, keine Auswahl.
- Übrige vorhandene test-Ticker (MSFT, DIA, JNJ, JPM) stehen vollständig in der Kennzahlenmatrix oben.


## A31 Wirkung auf test/oot

Wirkungs-Text (nur Vorzeichen des jeweiligen Split×TF-Aggregats, mit Nennern in Klammern):
- test/1Hour (Split×TF-Aggregat, 49 Trades): Netto +14.50 $ – C1 hat auf diesem Split×TF-Aggregat geholfen.
- test/15Min (Split×TF-Aggregat, 36 Trades): Netto -623.34 $ – C1 hat auf diesem Split×TF-Aggregat geschadet.
- oot/1Hour (Split×TF-Aggregat, 67 Trades): Netto +3209.00 $ – C1 hat auf diesem Split×TF-Aggregat geholfen.
- oot/15Min (Split×TF-Aggregat, 57 Trades): Netto -82.24 $ – C1 hat auf diesem Split×TF-Aggregat geschadet.

Die Vorzeichen stammen aus den jeweiligen Split×TF-Aggregaten (kein Fischen, keine Auswahl nach test/oot); die Ticker-Ebene steht in der Matrix oben.


## A31 Bild mit Einheiten & Vergleichsbezug

Das Bild `a29_comparison.png` (300 DPI, 3 Panels) zeigt Panel 1 als kumuliertes Netto je Serie in $ über exit_idx (Bars), Panel 2 Netto-PnL $, Gebühren $ und Gross $ je Gruppe `<split>:<Ticker>/<TF>` in $, Panel 3 Exit-Gründe in Trades (Anzahl) und Schein-Anteil in %. Achsen mit Einheiten: $, %, Trades, Bars.
Vergleichsbezug val-Anker (Netto-$): 1Hour +2146.69 $, 15Min -349.18 $. Panels 1–2 sind auf test und oot getrennt erweitert; Panel 3 behält den Primär-Split.
Panel 3: Basis-Split `oot` – Panel 3 behält den Primär-Split (oot > test > val); die test-Werte stehen zusätzlich in den Tabellen (die Grafikbasis wird benannt, nicht verschwiegen).


## A31 Bild-/Mechanik-Erklärung

Gleichzeitig beobachtet (keine Ursache): In 18 von 18 test/oot-Zellen mit Trades beträgt der 80x-Anteil 100.00 % bei BE_STOP = 0 – Drawdown, KO-Rate und Fees/Trade stehen in derselben Zeile der Diagnose (a). Das beschreibt gleichzeitiges Auftreten von Konzentration und Verlustquellen, ohne dass daraus eine Ursache folgt.
Zur Mechanik: Die Scheinwahl wird bei dieser Policy vom BC-Anker (`bc_anchor=0.5`) bzw. der Regel-Policy dominiert (Manifest §5.4) – die Ratio-Features ändern die Verteilung hier nicht nachweislich. Konzentriert sich die Wahl auf 80x, treffen KO-Exits und die Ist-Gebührenlast (nominal 20 $ Round-Trip je Trade, Ist-Werte in der Diagnose) die Zellen gemeinsam mit den dort gezeigten DD-/KO-Werten; MID_EXIT-Ziele können Gewinne begrenzen. Das ist eine Beschreibung des Zusammenspiels, kein Kausalnachweis aus der Verteilung.
BE-Mechanik: Ohne `--be-trail` wird kein BE-Stop ausgelöst (BE_STOP = 0 ist hier erwartbar, Manifest §5.4) – ein nicht vorhandener BE-Stop kann einen Trade nicht vor KO schützen; ob ein BE-Stop geholfen hätte, misst dieser Bericht nicht. Grenzen der Aussage: Reine Verteilungen beweisen keine Ursache; Fees sind Ist-Werte (kein 20-$-Soll in den Zellen); jede Zelle hat nur wenige Serien (`series_count` steht in der Matrix).


## Wirkung und Mechanik

Verteilung ≠ Kausalität: Eine Verteilung der Scheine, Haltedauern oder Exit-Gründe aus diesem Bericht beweist keine Kausalität und keine Wirkung der Verhältniswerte. Jede Aussage braucht ihre Nenner — `series_count` (Serien) und `trade_count` (Trades) stehen in den Tabellen; Prozent- und Ratenwerte sind nur mit diesen Nennern lesbar. `mean_return` ist ein Mittel über Serien, kein kumulierter Return. Dass ein Schein häufiger gewählt wird, kann an Signal, Restweg oder Gebührenschwelle liegen — der Bericht trennt diese Mechanismen nicht und erhebt keinen Anspruch auf Schein-Genauigkeit aus reinen Verteilungen.

## Lücken

### Fehlstellen

- Keine Fehlstellen: alle Pflichtartefakte vorhanden.

### Nicht ausgewertet / Hinweise

- Keine Hinweise: alle gefundenen Läufe wurden ausgewertet.

### A31-Lücken und -Hinweise

- Keine A31-Lücken: alle erwarteten Zellen vorhanden und alle Summenproben ohne Abweichung.

Bekannte Grenzen: Panel 1 zeigt je Serie nur deren eigene Trades in exit_idx-Reihenfolge (keine gemeinsame Kalenderzeit, kein Verketten fremder Accounts); Kandidaten-Auswahl (C0/C1) erfolgt nur über `val` nach dem im Manifest angegebenen Verfahren und wird hier nicht aus Test-/OOT-Werten abgeleitet.

