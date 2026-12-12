# A29: Strategie- & Verhaeltnis-Optimierung — Reporting

Status: UNVOLLSTÄNDIG — fehlende Artefakte siehe Abschnitt „Luecken“; fehlende Kennzahlen stehen als „–“ und wurden nicht erfunden.

- Ausgewerteter Lauf: `–`
- Eval-Ordner: `–`
- Splits: `–`
- OOT-Ticker (Checkpoint): `–`
- Timeframes (Checkpoint): `1Hour, 15Min, 5Min`

## Ausgangslage

Basis ist `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`). Der A29-Eingriff haengt acht kausale Verhaeltniswerte an den State (KO-Puffer/ATR, Restweg zu Mitte in ATR und in Roundtrip-Gebuehren, SMA-Restweg, Restweg minus PnL, Haltedauer, Drawdown, Mitte-Fortschritt); Scheine 22x/30x/60x/80x bleiben Bestand. Datenquelle fuer `ml4t` ist `runs/eval_3ways/_data/ml4t_tol2/` mit 18/18 Feature-Spalten je Ticker und Timeframe; `prepared_data/` enthaelt nur 2/18 dieser Spalten und ist keine ml4t-Quelle. Zweiter OOT-Ticker neben AAPL ist AMZN (nur nach Datenverfuegbarkeit).
Offene Luecke: die exakten Hauptlauf-Parameter des v6_mid_base-Laufs liegen in diesem Repo nicht mehr als Run vor und werden im Lauf-Manifest festgehalten statt geraten — siehe Abschnitt „Luecken“.

## Kernergebnisse

- Keine Kennzahlen vorhanden (–).

## Vergleich 1Hour vs. 15Min

### Timeframe-Tabelle ()

| timeframe | series_count | trade_count | net_pnl_usd | fees_usd | gross_pnl_usd | fee_to_gross | ko_count | ko_rate | avg_holding_bars | closed_trade_count | open_at_end_count |
|---|---|---|---|---|---|---|---|---|---|---|---|
| – | – | – | – | – | – | – | – | – | – | – | – |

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

Die Summe `closed_trade_count + open_at_end_count` ergibt je Ebene die `trade_count`; `open_at_end_count` zaehlt nur am Serienende offene Trades (exit_reason `eod`).

### Exit-Gruende (Mapping)

| Report-Label | Trades |
|---|---|
| MID_EXIT | 0 |
| BE_STOP | 0 |
| KNOCK_OUT | 0 |
| END_OPEN | 0 |

Gemappte Summe: 0 Trades (Basis: `None`-Aggregat, trade_count –).

## Wirkung und Mechanik

Verteilung ≠ Kausalität: Eine Verteilung der Scheine, Haltedauern oder Exit-Gruende aus diesem Bericht beweist keine Kausalitaet und keine Wirkung der Verhaeltniswerte. Jede Aussage braucht ihre Nenner — `series_count` (Serien) und `trade_count` (Trades) stehen in den Tabellen; Prozent- und Ratenwerte sind nur mit diesen Nennern lesbar. `mean_return` ist ein Mittel ueber Serien, kein kumulierter Return. Dass ein Schein haeufiger gewaehlt wird, kann an Signal, Restweg oder Gebuehrenschwelle liegen — der Bericht trennt diese Mechanismen nicht und erhebt keinen Anspruch auf Schein-Genauigkeit aus reinen Verteilungen.

## Luecken

Fehlende Pflichtartefakte / Hinweise:

- `/content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/runs/a29_*/eval/eval_metrics.json`

Bekannte Grenzen: Panel 1 nutzt den Serien-/Exit-Index je Timeframe getrennt (keine gemeinsame Kalenderzeit); Kandidaten-Auswahl (C0/C1) erfolgt nur ueber `val` nach dem im Manifest angegebenen Verfahren und wird hier nicht aus Test-/OOT-Werten abgeleitet.

