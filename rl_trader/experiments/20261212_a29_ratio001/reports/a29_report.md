# A29: Strategie- & Verhältnis-Optimierung — Reporting

Status: UNVOLLSTÄNDIG — fehlende Artefakte siehe Abschnitt „Lücken“; fehlende Kennzahlen stehen als „–“ und wurden nicht erfunden.

- Ausgewertete Läufe: `–`
- Eval-Ordner: `–`
- Erwartete Splits: `val, test, oot`
- Vorhandene Splits: `–`
- OOT-Ticker (Checkpoint): `–`

## Datenquellen je Timeframe

| timeframe | Läufe (Datenquellen) |
|---|---|
| 1Hour | – |
| 15Min | – |
| 5Min | – |

Jeder Timeframe wird aus den dort genannten Läufen konsolidiert (1Hour und 15Min getrennt, keine Vermischung).

## Ausgangslage

Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`). Der A29-Eingriff hängt acht kausale Verhältniswerte an den State (KO-Puffer/ATR, Restweg zur Mitte in ATR und in Roundtrip-Gebühren, SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand. Datenquelle für `ml4t` ist `runs/eval_3ways/_data/ml4t_tol2/` mit 18/18 Feature-Spalten je Ticker und Timeframe; `prepared_data/` enthält nur 2/18 dieser Spalten und ist keine ml4t-Quelle. Zweiter OOT-Ticker neben AAPL ist AMZN (nur nach Datenverfügbarkeit).
Offene Lücke: die exakten Hauptlauf-Parameter des v6_mid_base-Laufs liegen in diesem Repo nicht mehr als Run vor und werden im Lauf-Manifest festgehalten statt geraten — siehe Abschnitt „Lücken“.

## Kernergebnisse

- Keine Kennzahlen vorhanden (–).

## Vergleich 1Hour vs. 15Min

### Timeframe-Tabelle (val)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | – | – | – | – | – | – | – | – | – | – | – |
| 15Min | – | – | – | – | – | – | – | – | – | – | – |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

### Timeframe-Tabelle (test)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | – | – | – | – | – | – | – | – | – | – | – |
| 15Min | – | – | – | – | – | – | – | – | – | – | – |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

### Timeframe-Tabelle (oot)

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Hour | – | – | – | – | – | – | – | – | – | – | – |
| 15Min | – | – | – | – | – | – | – | – | – | – | – |
| 5Min | – | – | – | – | – | – | – | – | – | – | – |

## Out-of-Ticker (AAPL + AMZN)

| ticker | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | win_rate | ko_count | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | – | – | – | – | – | – | – | – | – | – |
| AMZN | – | – | – | – | – | – | – | – | – | – |

## Einordnung NVDA/GOOG/V

| ticker | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | win_rate | ko_count | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|
| NVDA | – | – | – | – | – | – | – | – | – | – |
| GOOG | – | – | – | – | – | – | – | – | – | – |
| V | – | – | – | – | – | – | – | – | – | – |

### Closed/Open je Ticker (closed_trade_count / open_at_end_count)

| ticker | series_count | closed_trade_count | open_at_end_count | trade_count |
|---|---|---|---|---|
| – | – | – | – | – |

Die Summe `closed_trade_count + open_at_end_count` ergibt je Ebene die `trade_count`; `open_at_end_count` zählt nur am Serienende offene Trades (exit_reason `eod`).

### Exit-Gründe (Mapping)

| Report-Label | Trades |
|---|---|
| MID_EXIT | – |
| BE_STOP | – |
| KNOCK_OUT | – |
| END_OPEN | – |

Gemappte Summe: – Trades (Basis: `–`-Aggregat, trade_count –).

## Wirkung und Mechanik

Verteilung ≠ Kausalität: Eine Verteilung der Scheine, Haltedauern oder Exit-Gründe aus diesem Bericht beweist keine Kausalität und keine Wirkung der Verhältniswerte. Jede Aussage braucht ihre Nenner — `series_count` (Serien) und `trade_count` (Trades) stehen in den Tabellen; Prozent- und Ratenwerte sind nur mit diesen Nennern lesbar. `mean_return` ist ein Mittel über Serien, kein kumulierter Return. Dass ein Schein häufiger gewählt wird, kann an Signal, Restweg oder Gebührenschwelle liegen — der Bericht trennt diese Mechanismen nicht und erhebt keinen Anspruch auf Schein-Genauigkeit aus reinen Verteilungen.

## Lücken

### Fehlstellen

- `/content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_*/eval/eval_metrics.json`

### Nicht ausgewertet / Hinweise

- Keine Hinweise: alle gefundenen Läufe wurden ausgewertet.

Bekannte Grenzen: Panel 1 zeigt je Serie nur deren eigene Trades in exit_idx-Reihenfolge (keine gemeinsame Kalenderzeit, kein Verketten fremder Accounts); Kandidaten-Auswahl (C0/C1) erfolgt nur über `val` nach dem im Manifest angegebenen Verfahren und wird hier nicht aus Test-/OOT-Werten abgeleitet.

