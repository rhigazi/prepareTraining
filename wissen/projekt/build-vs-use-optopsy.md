---
type: Analysis
title: 'Build-vs-Use: optopsy 2.4.2 als optionale Research-/Cross-Check-Engine (A41-PoC)'
description: 'Isolierter PoC zu goldspanlabs/optopsy 2.4.2 gegen die A39-Optionssimulation: DoltHub-Schema-Adapter, S1-/S2-Beispielstrategien, Fills/Kosten/Early-Exit/Determinismus-Befunde, Lückenmatrix gegen A39 und Empfehlung. PoC-Dateien nur unter /tmp/opencode/a41_optopsy/.'
tags: [build-vs-use, optopsy, options, backtest, poc, a41, a39]
status: aktuell
generated: { by: "process:coder-subagent", at: "2026-12-20T07:37:49Z" }
---

# Ziel

Prüfen, ob `goldspanlabs/optopsy` (v2.4.2) als **optionale Research-/Cross-Check-Engine** für die Options-Simulation aus [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md) nutzbar ist. Der deterministische Eigenbau aus A39 bleibt der Kern; erstellt wurde ein isolierter, reproduzierbarer PoC ausschließlich unter `/tmp/opencode/a41_optopsy/` (kein Projekt-Dependency, keine Änderung an `vol_pipeline_standalone/` oder anderen Projektdateien).

**Nicht-Ziel:** These-Evidenz oder präregistrierte Auswertung. Die Zahlen unten sind reine Machbarkeits-/Plausibilitätsprüfung auf einer kleinen Stichprobe (2 Ticker, 11 Handelstage, 3 Verfallstermine). A39 lag zum PoC-Zeitpunkt noch nicht implementiert vor (Status `geplant`), daher kein Abgleich gegen eine A39-Engine, sondern gegen dokumentierte synthetische Referenzrechnungen.

# Kurzergebnis & Empfehlung

- **Machbarkeit bestätigt:** `optopsy==2.4.2` läuft unter Python 3.13.18 in eigener venv; DoltHub-EOD-Ketten lassen sich über einen kleinen Schema-Adapter als `DataFrame` einspeisen; S1-naher Long Straddle und S2-naher Iron Condor (plus Credit Vertical) liefen end-to-end mit nicht-leerem Raw-/Summary-Output, Exit-Code 0, deterministisch.
- **Kern-Grenzen bestätigt:** Keine IV-Zeit-Stopp-/Underlying-Stopp-Regeln, kein Extremstress-/IV-Schock-Repricing, kein Positionsgrößen-Cap `< 1 %`, kein Drei-Zonen-Circuit-Breaker, kein Smolinski-Journal-Vertrag, keine deterministischen Manifeste, Standard-Provider EODHD (kostenpflichtig).
- **Empfehlung: optionale Cross-Check-Engine übernehmen.** Konkret und begrenzt: optopsy nur als **isoliertes, optionales Cross-Check-Werkzeug** (eigene venv/Umgebung, separates Skript, kein Projekt-Dependency, keine Einbindung in `vol_pipeline_standalone/`) für Stichproben-Vergleiche von Fills, Slippage/Commission, Delta-/DTE-Auswahl und Kennzahlen nutzen; A39 bleibt führend und alleinige Quelle für Exits, Stress, Sizing, Circuit Breaker und Journal. Lizenz AGPL-3.0-or-later ist für persönliche Untersuchung unkritisch; **keine Codeübernahme** in den Projektbaum ohne ausdrückliche Freigabe. Falls der Wartungsaufwand einer zweiten Engine nicht gewünscht ist, ist die Rückfalloption „nur Methoden übernehmen“ (Slippage-/Commission-Formeln, Delta-Targeting, Exit-Priorität, Kennzahlen) ohne Abhängigkeit.

# Setup & Reproduktion

System: Python 3.13.18 (`/usr/bin/python3`), `ensurepip` fehlte → venv mit vorhandenem `uv` erstellt (Alternative: `python3 -m venv` + `get-pip.py`). Installation ohne `[ui]`-Extra.

```bash
mkdir -p /tmp/opencode/a41_optopsy
cd /tmp/opencode/a41_optopsy
uv venv --python /usr/bin/python3 .venv
uv pip install --python .venv/bin/python "optopsy==2.4.2"
uv pip freeze --python .venv/bin/python > requirements-freeze.txt

# PoC-Kommandos
.venv/bin/python fetch_dolthub.py          # DoltHub-Stichprobe Teil 1 (754 Zeilen)
.venv/bin/python fetch_dolthub_feb23.py    # DoltHub-Stichprobe Teil 2 (578 Zeilen, 2024-02-23)
.venv/bin/python fetch_yahoo.py            # Underlying-Tageskurse AAPL/AMZN (Yahoo Chart API)
.venv/bin/python run_strategies.py         # S1-/S2-Läufe, Raw/Summary, Determinismus
.venv/bin/python run_simulate.py           # optionale simulate()-Läufe
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python verify_poc.py             # T41.1–T41.8, schreibt results/verification.json
```

`verify_poc.py` endete mit Exit-Code 0; alle 19 Unit-Tests (7 Adapter + 12 Semantik/Determinismus) waren grün.

## Dependency- & Laufzeit-Footprint

- `optopsy==2.4.2`, `Requires-Python: <3.14,>=3.12`, 22 Pakete in `pip freeze`, venv-Größe **262 MB** (site-packages 262 MB). Kein `[ui]`, kein `pyarrow`/`requests`/`yfinance`.
- Kernabhängigkeiten: `pandas==3.1.2`, `numpy==2.5.5`, `pydantic==2.14.4`, `scipy==1.18.1`, `empyrical-reloaded==0.7.3`, `bottleneck==1.6.1`, `pandas-ta-classic==0.3.78`, `peewee==3.17.3`, `rich==14.3.4`, `tabulate==0.10.0`; vollständige Liste: `/tmp/opencode/a41_optopsy/requirements-freeze.txt`.
- **Lizenz:** Package-Metadaten `License-Expression: AGPL-3.0-or-later`. Für persönliche Untersuchung/kein Produkt/keine Weitergabe unkritisch; Code nicht in den Projektbaum übernehmen.
- **Laufzeit Strategien** auf 1.332 Zeilen / 5 Fälle: Raw-Läufe 0,065–0,144 s, Summary-Läufe 0,099–0,156 s; `simulate()` je Lauf < 1 s. Gesamt-PoC inkl. Netzabruf dominiert von DoltHub-Latenz (14 Datenabruf-Queries, 0,5–43,4 s je Query, alle im 1. Versuch erfolgreich; zusätzlich 32 kleine Metadatenproben zur Verfalls-Verfügbarkeit; Retry/Backoff implementiert, aber nicht benötigt).
- **Isolation:** globales `/usr/bin/python3 -c "import optopsy"` → `ModuleNotFoundError`; Projekt-venv und Projektabhängigkeiten unverändert, keine A41-Referenzen unter `vol_pipeline_standalone/`/`rl_trader/`. Hinweis T41.1: `git status` zeigt dort Änderungen aus der parallelen A36-Session bzw. Altbeständen (untracked), nicht aus A41; der Nachweis ist daher über Import-Check, unveränderte Projektabhängigkeiten und Inhaltsprüfung geführt. Keine Secrets, kein API-Key nötig.
- **Versionsabfrage T41.2:** `optopsy 2.4.2` exportiert kein `optopsy.__version__`; die Version wird stattdessen über `importlib.metadata.version("optopsy")` geprüft (in `verify_poc.py`).

# DoltHub-Stichprobe, Daten und Schema-Adapter

## DoltHub-Abruf

- Quelle: öffentliche keylose SQL-API `https://www.dolthub.com/api/v1alpha1/post-no-preference/options/master`, Tabelle `option_chain`, stückweise pro Symbol + 2 Quote-Daten + Verfallstermine; `fetch_dolthub.py` mit Retry/Backoff (5 Versuche, Timeout 180 s).
- Beobachtungen zur Quelle (Anekdote aus der Erkundung, nicht in Manifesten archiviert): Abfragen mit reinem `count(*)` über ein Datum liefen in „context deadline exceeded“ (~54 s); mit `act_symbol` + `date`-Filter gingen kleine Slices (0,5–43 s). Snapshot-Muster in der Probe: nur Mo/Mi/Fr, je Tag 3 Verfallstermine (Verfügbarkeit in `data/dolthub_expiration_availability.json`); einzelne Tage fehlen (z. B. 2024-01-16/18, 2024-02-01).
- Rohdaten und Manifeste:
  - `data/dolthub_option_chain_sample.csv` — 754 Zeilen, SHA-256 `51c93f77c2e72da6…`, `data/dolthub_fetch_manifest.json` (8 Queries, SQL + Laufzeit + SHA-256).
  - `data/dolthub_option_chain_feb23.csv` — 578 Zeilen, SHA-256 `6d8cce705d8cb603…`, `data/dolthub_feb23_fetch_manifest.json` (6 Queries).
  - Zusammengeführt: **1.332 Zeilen**, AAPL/AMZN, 11 Quote-Daten (2024-01-22 bis 2024-02-16), Verfälle 2024-02-16 / 2024-02-23 / 2024-03-15, 0 verworfene Zeilen im Adapter.
- **Underlying-Preise:** Yahoo Finance Chart API (keylos) für AAPL/AMZN, Tages-Close 2024-01-16 bis 2024-02-16, 48 Zeilen → `data/yahoo_underlying_daily.csv` + `data/yahoo_fetch_manifest.json`. Optionaler Join über exakt gleiches `(quote_date, underlying_symbol)` als `underlying_price`; keine Vorwärtsverwendung späterer Tage. Einschränkung: Tages-Close ist selbst EOD und für Entry-Signale nur als Referenz geeignet; in den Strategieläufen nicht für Signalentscheidungen genutzt.

## Schema-Mapping DoltHub → optopsy

Adapter: `/tmp/opencode/a41_optopsy/schema_adapter.py`; danach Validierung über `optopsy.options_data()`.

| DoltHub `option_chain` | optopsy-Schema | Behandlung |
|---|---|---|
| `act_symbol` | `underlying_symbol` | String, getrimmt |
| `date` | `quote_date` | datetime64, auf Tag normalisiert |
| `expiration` | `expiration` | datetime64, auf Tag normalisiert |
| `strike` | `strike` | float64, muss `> 0` |
| `call_put` | `option_type` | kleingeschrieben, nur `call`/`put` |
| `bid`, `ask` | `bid`, `ask` | float64, `>= 0`, `ask >= bid` |
| `delta` | `delta` | float64, `[-1, 1]` (Pflicht für Delta-Targeting) |
| `vol` | `implied_volatility` | float64, `>= 0` |
| optional `gamma`, `theta`, `vega` | gleichnamig | übernommen; `rho` verworfen |
| Yahoo-`close` (Join) | `underlying_price` | optional, float64 |

Pflichtquellspalten: `date, act_symbol, expiration, strike, call_put, bid, ask, delta, vol`. Fehlende Spalten oder ungültige Werte (NaN, falscher `call_put`, `expiration < quote_date`, `ask < bid`, Delta außerhalb `[-1,1]`, negative IV) lösen `AdapterError` mit Spalten-/Zählhinweis aus; optional `on_invalid="drop"` verwirft ungültige Zeilen mit Report. Leerer Input und doppelte Indizes werden sauber behandelt. Danach prüft `op.options_data()` Pflichtspalten/Datentypen (8 Pflichtspalten; `delta` immer Pflicht). Fixture-Tests (T41.3): 7 Tests in `tests/test_schema_adapter.py`, Fixture `tests/fixtures/dolthub_fixture.csv`.

# Strategieläufe S1/S2 (DoltHub-Stichprobe)

Gemeinsame Annahmen: `min_bid_ask=0.10`, `delta_interval=0.05`, `stop_loss=-0.50`, `take_profit=0.50`, `max_hold_days=10`, Entry-/Exit-Datumssignale je Strategie. Earnings-Annahme AAPL/AMZN: 2024-02-01 nach US-Börsenschluss (nur als Datumsgrenze für die Stichprobe verwendet, kein Earnings-Event-Modell in optopsy).

## S1-nah: Long Straddle (Pre-Earnings Long Vol)

- Parameter: `long_straddles`, `max_entry_dte=32`, `exit_dte=14`, `exit_dte_tolerance=3`, Delta-Ziele Leg1/Leg2 je `target=0.50, min=0.40, max=0.60`; Entry-Signal nur Pre-Earnings-Daten (2024-01-22/24/26/29/31), Exit-Signale alle Stichprobendaten.
- Ergebnis (Mid, ohne Commission): **7 Raw-Trades** (AAPL 4, AMZN 3), **6 Summary-Gruppen**, Exit-Code 0, Laufzeit 0,131 s. `exit_type`: 5× `expiration`, 2× `max_hold` (AMZN, Entry 2024-01-24/26, geplanter `quote_date_exit=2024-02-09`, tatsächlicher Frühausstieg `_early_exit_date=2024-02-07`). `win_rate=0.2857`, `profit_factor=0.6302`, `max_drawdown=-0.5975` (bei n=7 nur Plausibilität).
- Mit Spread + Commission (`slippage="spread"`, `commission=0.65`): gleiche 7 Trades, `total_commission=2.60` je Straddle (2 Legs × 0,65 × Entry+Exit), pct_change sinkt z. B. AAPL 01-22 von +6,19 % auf +2,37 %, AMZN 01-22 von +44,69 % auf +40,94 %; `win_rate=0.2857`, `profit_factor=0.4501`, `max_drawdown=-0.6684`; Laufzeit 0,144 s.
- Dateien: `results/s1_long_straddle_mid_raw.csv` / `_summary.csv`, `results/s1_long_straddle_spread_comm_raw.csv` / `_summary.csv` (jeweils plus `_raw_repeat.csv`, SHA-256 im Manifest).
- **Beobachtete Abweichung vom Aufgabenbeispiel:** Das Multi-Leg-Raw-Schema enthält **nicht** `quote_date_entry`, `entry`/`exit` je Leg oder `implied_volatility_entry`; vorhanden sind u. a. `underlying_symbol, expiration, quote_date_exit, dte_entry, option_type_leg1/2, strike, total_entry_cost, total_exit_proceeds, pct_change, delta_entry_leg1/2, exit_type, _early_exit_date` (+ `total_commission`). Die Entry-Date ist nur aus `expiration - dte_entry` ableitbar (wie `simulator._derive_entry_date` es tut). Einzelleg-Outputs haben dagegen `quote_date_entry`, `entry`, `exit`.

## S2-nah: Iron Condor & Credit Vertical (Post-Earnings Short Premium)

- Iron Condor: `iron_condor`, `max_entry_dte=16`, `exit_dte=14`, `exit_dte_tolerance=3`, Delta-Ziele Leg1/4 `0.10 (0.03–0.25)`, Leg2/3 `0.30 (0.15–0.45)`; Entry-Signal nur Post-Earnings-Daten (2024-02-02/07/09).
  - Mid: **3 Raw-Trades** (AAPL 1, AMZN 2), **3 Summary-Gruppen**, Exit-Code 0, 0,107 s; alle `exit_type=expiration`. Beispiele: AAPL 2024-02-23 (Legs 177.5/185/192.5/200) Entry `-2.210`, Exit `-1.815`, pct `+17,87 %`; AMZN 2024-02-23 (160/167.5/175/185) `-2.675` → `-2.965`, pct `-10,84 %`; AMZN 2024-02-16 (162.5/167.5/177.5/185) `-2.060` → `-1.770`, pct `+14,08 %`. Multi-Leg-Fills, Strikes, Deltas und Gesamtkosten sichtbar.
  - Spread + Commission: gleiche 3 Trades, `total_commission=5.20` (4 Legs × 0,65 × 2 Seiten), Entry/Exit zu Bid/Ask; pct: AAPL `+9,72 %`, AMZN Feb23 `-23,13 %`, AMZN Feb16 `-3,13 %`; `win_rate=0.333`, `profit_factor=0.3702`; 0,118 s.
  - Dateien: `results/s2_iron_condor_mid_raw.csv` / `_summary.csv`, `results/s2_iron_condor_spread_comm_raw.csv` / `_summary.csv`.
- Ergänzung Credit Vertical (`short_put_spread`, Delta Leg1 `0.20 (0.05–0.35)`, Leg2 `0.40 (0.20–0.60)`, Spread + Commission): **2 Trades** (AAPL + AMZN, Verfall 2024-02-23, Entry 2024-02-07 → Exit 2024-02-09/12), pct `-7,72 %` / `+26,83 %`, `total_commission=2.60`; 0,065 s. Dateien: `results/s2_short_put_spread_spread_comm_raw.csv` / `_summary.csv`.
- **Datenbedingte Einschränkung:** optopsy joined Entry/Exit strikt über `(underlying_symbol, expiration, strike)`. Die DoltHub-Stichprobe ändert das Strike-Raster zwischen Tagen (z. B. fehlt AMZN-Strike 160 am 2024-02-12, AAPL-Strike 195 am 2024-02-09); dadurch entstehen deutlich weniger Trades als Zeilen, und AAPL/AMZN sind je Strategie unterschiedlich stark vertreten. Das ist kein Adapterfehler, sondern reale Vertragsschnitt-Menge der Stichprobe.

## `simulate()`-Ergänzung

`results/simulate_s1_long_straddle_trade_log.csv` (1 Trade bei `max_positions=1`, AAPL: `entry_cost 9.45`, `exit_proceeds 9.70`, `commission 2.60`, `realized_pnl 22.40`, `equity 100022.40`) und `results/simulate_s2_iron_condor_trade_log.csv` (2 Trades, AMZN/AAPL, `realized_pnl -6.20` / `+20.80`). Summary enthält u. a. `total_trades, win_rate, total_return, max_drawdown, sharpe_ratio, sortino_ratio, var_95, cvar_95, calmar_ratio, profit_factor, omega_ratio, tail_ratio`. Trade-Log-Spalten (`simulator.py:73-99`): `trade_id, underlying_symbol, entry_date, exit_date, days_held, expiration, entry_cost, exit_proceeds, quantity, multiplier, dollar_cost, dollar_proceeds, commission, realized_pnl, pct_change, cumulative_pnl, equity, description, exit_type`. Bei Multi-Leg fehlen auch hier Entry-Datum im Raw, Per-Leg-Fills, Per-Leg-Fees und Slippage-Beträge. Hinweis: `results/simulate_s1_long_straddle_summary.json` enthält für `profit_factor` den Python-JSON-Wert `Infinity` (kein striktes JSON; bei Bedarf normalisieren).

# Fills-, Kosten-, Early-Exit-, Determinismus- & NaN-Befunde

- **Slippage** (`pricing.py:21-92`, verifizierte Formeln): `mid = (bid+ask)/2`; `spread` = voller Half-Spread (Long kauft Ask, Long-Exit verkauft Bid); `per_leg` skaliert mit `fill_ratio + per_leg_slippage*(num_legs-1)`; `liquidity` braucht zwingend `volume` (fehlt in DoltHub → `ValueError: Column 'volume' not found in DataFrame. Required for liquidity-based slippage.`; `checks.py` prüft das). Mit synthetischem `volume=100`, `reference_volume=1000`, `fill_ratio=0.5` ergab sich Füll-Ratio `0.95` (Long-Entry 10,19 statt Mid 10,00), Test grün. `liquidity` ist auf DoltHub-Daten also nicht einsetzbar, `mid`/`spread`/`per_leg` schon.
- **Commission** (`pricing.py:203-245`): Konfiguration als `Commission(per_contract, base_fee, min_fee, per_share)` oder Zahl; bei Strategien wird `total_commission = per_side * 2` gesetzt und in `pct_change` über `/100` (Contract-Multiplier) abgezogen. Test: Long Straddle, `per_contract=0.65` → `total_commission=2.60`; `pct_change = ((exit-entry) - 2.60/100)/entry`. `simulate` skaliert `per_contract` mit `quantity` (`simulator.py:118-146`).
- **Early-Exit-Parameter:** heißen `stop_loss` (muss `< 0`), `take_profit` (muss `> 0`), `max_hold_days` (positiver Integer) — nicht `max_hold`; falsche Vorzeichen/Typen werden per Pydantic abgewiesen (`types.py:169-173`). `exit_type`-Werte: `stop_loss`, `take_profit`, `max_hold`, sonst `expiration`.
- **Early-Exit-Priorität:** `_find_first_threshold_crossing` (`exits.py:571-633`): erster chronologischer Crossing-Termin je Trade; bei mehreren Bedingungen am gleichen Datum gilt `stop_loss > take_profit > max_hold` (`np.select`-Reihenfolge, Docstring Zeilen 579–582). Synthetisch getestet (`tests/test_semantics.py`): Stop-Loss schlägt Max-Hold am selben Tag; Take-Profit schlägt Max-Hold am selben Tag; erster chronologischer Crossing gewinnt; ohne Crossing bleibt `expiration`. Hinweis: Stop-Loss und Take-Profit können wegen der Vorzeichenbedingung nicht am selben Datum gleichzeitig wahr sein; die Reihenfolge ist im Code explizit und über Max-Hold-Tests belegt.
- **Frühausstieg-Semantik:** `exit_type` und `_early_exit_date` werden gesetzt; `quote_date_exit` bleibt der geplante Exit-Termin (nicht der tatsächliche). Im realen S1-Lauf: AMZN `quote_date_exit=2024-02-09`, `_early_exit_date=2024-02-07`, `exit_type=max_hold`. Unrealisiertes P&L für die Trigger wird in `exits.py` auf **Mid** (`_mid`) berechnet; die Exit-Fills danach gemäß Slippage-Modell. Kein IV-/Underlying-Trigger, keine Intraday-Pfade.
- **Determinismus:** 5 Strategiefälle je zweimal identisch ausgeführt → Raw-CSV byte-identisch (SHA-256-Vergleich in `results/runs_summary.json`: alle `determinism_sha256_equal=true`). Zusätzlich Unit-Test: identischer Lauf identisch; permutierte Input-Zeilen liefern nach Sortierung dasselbe Ergebnis. Keine Zufalls-/Wall-Clock-Abhängigkeit im Ergebnis beobachtet.
- **NaN / fehlende Zeilen:** Adapter lehnt ungültige Werte standardmäßig ab oder verwirft sie mit Report; optopsy filtert NaN-delta/bid/ask aus Entry-Auswahl/`min_bid_ask` (Test: kaputte Entry-Leg-Zeile → kein Trade, kein Absturz). `drop_nan=True` verwirft Summary-Gruppen, deren Statistiken komplett NaN sind. Fehlen Zwischen-Quote-Daten, findet an dem Tag kein Early-Exit-Scan statt; fehlt ein Exit-Datum für einen Kontrakt, entsteht kein Trade.

# Lückenmatrix gegen A39

| A39-Anforderung | optopsy 2.4.2 | Beleg / Befund |
|---|---|---|
| IV-Zeit-Stopp | **nicht geliefert** | `StrategyParams` (`types.py:124-177`) kennt nur `stop_loss`, `take_profit`, `max_hold_days`; `exits.py:571-633` prüft nur P&L/Zeit. IV nur als Entry-Signal (`iv_rank_above/below`, `signals/iv.py`), kein Exit. |
| Underlying-Stopp | **nicht geliefert** | Keine Underlying-Preis-Exit-Regel; `underlying_price` ist nur optionale Eingabespalte (Delta-Targeting/Signale), `exits.py` nutzt ihn nicht. |
| Extrem-Move-/IV-Schock-Repricing | **nicht geliefert** | Kein Pricing-Modell/QuantLib/Black-Scholes, keine Schockszenarien; `pricing.py` rechnet nur Bid/Ask-Fills und Kommission. |
| Positionsgrößen-Cap `< 1 %` | **nicht geliefert** | `simulate` (`simulator.py:946-958`) nur `capital/quantity/max_positions/multiplier`; feste Kontraktzahl, keine `allowed_contracts`/Extremverlustbasis, kein Fail-closed bei 1-Kontrakt-Überschreitung. `max_positions` begrenzt nur parallele Positionen. |
| Drei-Zonen-Circuit-Breaker | **nicht geliefert** | Keine `Normal/Caution/Halt`-Logik, keine Entry-Sperre bei Drawdown; `max_drawdown` existiert nur als Kennzahl im Summary. |
| Journal-Vertrag (Smolinski) | **nicht geliefert** | Raw-/Trade-Log-Schema (`definitions.py:51-78`, `simulator.py:73-99`) enthält u. a. weder `earnings_date`, `strategy` (`S0/S1/S2`), `pricing_mode`, `split`, `evidence_tag`, `regime_tag`, `profit_mechanism`, `signal_timestamp`, `iv_rank/percentile/source`, `expected_move`, Per-Leg-Mid/Fill/Fees, `slippage_usd/pct`, `portfolio_phase`, `drawdown_pct`, `open_risk_pct` noch vollständige `exit_reason`-Werte (`exit_type` nur `expiration/stop_loss/take_profit/max_hold`). Multi-Leg-Raw hat zudem keine Entry-Date und keine Per-Leg-Fills. |
| Point-in-Time / no-Lookahead | **teilweise / nicht garantiert** | Exit-Matching ist kausal: `dte_exit < dte_entry` erzwungen (`filters.py:47-52`), Zwischen-Exits strikt zwischen Entry und geplantem Exit (`exits.py`, `_prepare_chain_for_exits`), Delta-Auswahl nur je `quote_date`. Aber: keine PIT-Prüfung/Zeitstempel der Eingabedaten, keine Earnings-/Session-Logik, Entry-/Exit-Signale kommen vom Aufrufer; Feed-Qualität muss separat abgesichert werden. |
| Deterministische Manifeste | **nicht geliefert** | Keine Manifest-/SHA-256-Erzeugung für Backtest-Eingaben/-Outputs (nur generischer Tool-Result-Hash in `data/providers/result_store.py`). Determinismus der Rechnung ist gegeben; Manifeste im PoC selbst ergänzt. |
| A39-Datenquellen (DoltHub/EOD, Alpaca, Yahoo, SEC) | **nur generisch / EODHD** | Standard-Downloader ist EODHD mit API-Key (`data/cli.py:146-159`, `data/providers/eodhd.py:52,148,161`), kein DoltHub-Provider; generische Einspeisung per `csv_data`/`options_data` funktioniert (PoC-Adapter). Kein Volume/OI in DoltHub → `liquidity`-Slippage nicht nutzbar; keine Intraday-/Quote-vs-Trade-Semantik. |

**Was optopsy liefert und für einen Cross-Check nützlich ist:** 40 Strategien (u. a. Straddles/Strangles, Vertical/Credit Spreads, Iron Condor/Butterfly, Calendars/Diagonals), per-Leg-Delta-Targeting mit `TargetRange`, DTE-Fenster inkl. Toleranz, `min_bid_ask`, Slippage-Modelle (`mid/spread/liquidity/per_leg`), Commission-Modelle, P&L-basierte Early-Exits mit klarer Priorität, Kennzahlen (Sharpe, Sortino, MaxDD, VaR/CVaR, Calmar, Profit Factor, Omega, Tail Ratio), IV-Rank-Signale, optionale `simulate()`-Schicht mit Equity-Kurve/Positionslimit.

# Empfehlung

**optionale Cross-Check-Engine übernehmen — isoliert und ohne Projekt-Dependency.**

Begründung: Der PoC zeigt, dass optopsy mit einem kleinen, getesteten DoltHub-Adapter end-to-end nutzbare S1/S2-Ergebnisse mit nachvollziehbaren Fills, Slippage, Commission, Early-Exit-Semantik und deterministischen Outputs liefert. Gleichzeitig deckt es zentrale A39-Anforderungen nachweislich nicht ab (IV-Zeit-/Underlying-Stopp, Extremstress/IV-Schock, `< 1 %`-Cap, Drei-Zonen-Circuit-Breaker, Journal-Vertrag, Manifeste). Eine Einbindung als Kern-Engine oder Projektabhängigkeit wäre daher falsch; als **optionales Cross-Check-Skript** (eigene venv, eigener Adapter, keine Änderung an `vol_pipeline_standalone/`) kann es später A39-Ergebnisse stichprobenartig plausibilisieren. Wegen AGPL-3.0-or-later bleibt die Nutzung auf persönliche Untersuchung/Referenz beschränkt; keine Codeübernahme ohne Freigabe.

# Offene Punkte

- Abgleich gegen echte A39-Ergebnisse/Fills steht aus, sobald A39 implementiert ist (dann gleiche DoltHub-Slices und identische Annahmen verwenden).
- DoltHub-Provenienz/Lizenz und Quote-Qualität sind im A37-Gate zu klären; die Stichprobe ist klein (2 Ticker, 11 Tage, 3 Verfälle, Mo/Mi/Fr-Snapshots) und Strike-Raster variieren je Tag.
- `slippage="liquidity"` bleibt auf DoltHub-Daten ohne `volume` nicht nutzbar; Alternative `mid`/`spread`/`per_leg`.
- Parameter-Namensunterschied: optopsy nutzt `max_hold_days` (nicht `max_hold`); Multi-Leg-Raw liefert keine Entry-Date/Per-Leg-Fills/IV-Entry; Calendar-/Diagonal-Strategien wurden nicht getestet.
- PoC-Dateien liegen ausschließlich unter `/tmp/opencode/a41_optopsy/` (nicht dauerhaft versioniert); im Repo wurde nur diese Berichtsdatei angelegt.
