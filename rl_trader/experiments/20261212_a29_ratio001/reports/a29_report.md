# A29: Strategie- & Verhältnis-Optimierung — Reporting

Status: vollständig (alle Pflichtartefakte vorhanden).

- Ausgewertete Läufe: `a29_c1_1h, a29_c1_15m`
- Eval-Ordner: `/content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_1h/eval, /content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_15m/eval`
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

## Wirkung und Mechanik

Verteilung ≠ Kausalität: Eine Verteilung der Scheine, Haltedauern oder Exit-Gründe aus diesem Bericht beweist keine Kausalität und keine Wirkung der Verhältniswerte. Jede Aussage braucht ihre Nenner — `series_count` (Serien) und `trade_count` (Trades) stehen in den Tabellen; Prozent- und Ratenwerte sind nur mit diesen Nennern lesbar. `mean_return` ist ein Mittel über Serien, kein kumulierter Return. Dass ein Schein häufiger gewählt wird, kann an Signal, Restweg oder Gebührenschwelle liegen — der Bericht trennt diese Mechanismen nicht und erhebt keinen Anspruch auf Schein-Genauigkeit aus reinen Verteilungen.

## Lücken

### Fehlstellen

- Keine Fehlstellen: alle Pflichtartefakte vorhanden.

### Nicht ausgewertet / Hinweise

- Keine Hinweise: alle gefundenen Läufe wurden ausgewertet.

Bekannte Grenzen: Panel 1 zeigt je Serie nur deren eigene Trades in exit_idx-Reihenfolge (keine gemeinsame Kalenderzeit, kein Verketten fremder Accounts); Kandidaten-Auswahl (C0/C1) erfolgt nur über `val` nach dem im Manifest angegebenen Verfahren und wird hier nicht aus Test-/OOT-Werten abgeleitet.

