---
type: Task
title: 'A41: Build-vs-Use — Optopsy-PoC & Backtest-Cross-Check für die Options-Simulation'
description: 'Isolierter PoC für goldspanlabs/optopsy als optionale Research-/Cross-Check-Engine gegen die A39-Optionssimulation (eigene venv unter /tmp, kein Projekt-Dependency, keine Änderung an vol_pipeline_standalone/): DoltHub-EOD-Mapping auf das optopsy-Schema, S1/S2-Beispielstrategien, Fills/Kosten/Kennzahlen, Lückenanalyse (IV-Zeit-/Underlying-Stopp, Stress, Circuit Breaker, Journal) und dokumentierter Build-vs-Use-Entscheid.'
task_status: zur Abnahme
phase: 8 Abgeschlossen
priority: mittel
assigned_to: coder
owner: ai
aktuell: "PM: Abschluss dokumentiert, Abnahme durch Projektleitung ausstehend"
freigabe: true
---

# Ziel

Prüfen, ob `goldspanlabs/optopsy` (v2.4.x) als **optionale Research-/Cross-Check-Engine** für die Options-Simulation (A39) nutzbar ist. Der deterministische Eigenbau aus A39 bleibt der Kern der These-Prüfung; optopsy soll bekannte Backtest-Mechanik (Strategien, Fills, Slippage/Commission, Kennzahlen) liefern, die wir nicht neu erfinden müssen. Ergebnis ist ein reproduzierbarer, isolierter PoC plus klarer Build-vs-Use-Entscheid.

# Verbindliche Vorgaben (Projektleitung, 2026-12-20)

- **Lizenzfrage ist hier nicht entscheidungsrelevant:** persönliche Untersuchung, kein Produkt/keine Weitergabe. AGPL/GPL sind daher kein Ausschlussgrund; die Lizenzangaben werden nur dokumentiert.
- **Kandidatenprüfung (abgeschlossen, siehe Entscheidungslog):**
  - `goldspanlabs/optopsy` — einziger echter Options-Backtest-Kandidat: 40 Strategien (inkl. Straddles/Strangles, Vertical/Credit Spreads, Iron Condors, Butterflies, Calendars/Diagonals), Delta-Targeting je Leg, DTE-Fenster, `min_bid_ask`, Slippage-Modelle (Mid/Spread/Liquidity/Per-Leg), Commission pro Kontrakt/Share, `stop_loss`/`take_profit`/`max_hold`, Kennzahlen (Sharpe, Sortino, MaxDD, VaR/CVaR, Calmar, Profit Factor), IV-Rank-Signale, erwartete Spalten u. a. `underlying_symbol, quote_date, expiration, option_type, strike, bid, ask, delta, implied_volatility`; aktiv, Python `>=3.12,<3.14`, v2.4.2.
  - Abgelehnt als Kern/Backtest-Engine: `backtrader` (Event-Loop-Ideen, keine Optionslogik, alt), `backtesting.py` (Single-Asset), `qstrader` (Aktien/ETFs), `btgym` (RL/alt), `Finance` (kein Options-Backtest), `pyrust-bt` (kein Options-Support, Rust-Toolchain fehlt), `TauricResearch/TradingAgents` (LLM-Research-CLI, TypeScript, kein Backtesting/Optionen, externe API/LLM-Keys).
  - Aus `backtrader` ggf. nur Muster (Event-Loop/Broker-Ledger) als Referenz, keine Notwendigkeit für A39.
- **Grenzen von optopsy (vorab bekannt, im PoC zu bestätigen):** keine IV-Zeit-Stopp-/Underlying-Stopp-Regeln out of the box, kein Stress-Repricing (<1 %-Cap, Extrem-Move/IV-Schock), kein Drei-Zonen-Circuit-Breaker, kein Smolinski-Journal-Vertrag, Standard-Provider EODHD (kostenpflichtig) → eigene DoltHub-DataFrames einspeisen.
- **Isolation:** PoC nur unter `/tmp/opencode/a41_optopsy/` (eigene venv, pip nur dort); **kein** neues Projekt-Dependency, **keine** Änderung an `vol_pipeline_standalone/`, `rl_trader/`, `raw_data/`, `prepared_data/`, `runs/`, `production_models/`. Keine Secrets in Logs/Artefakten.
- **Datengrundlage PoC:** kleine DoltHub-`option_chain`-Stichprobe (z. B. `AAPL`/`AMZN`, 1–2 Earnings-Termine; API keylos, stückweise pro Symbol/Datum, Retry/Backoff, keine Massenabfragen). Falls A37-Cache vorhanden, lesend nutzen; sonst eigener Mini-Abruf.
- **Keine These-Evidenz:** PoC-Ergebnisse sind ausschließlich Machbarkeits-/Plausibilitätsprüfung, keine präregistrierte Strategie-Auswertung.

# Abgrenzung / Nicht-Ziel

- Kein Ersatz für A39 (QuantLib, Exits, Stress, Circuit Breaker, Journal).
- Keine Produktiv-Integration in `vol_pipeline_standalone/` in dieser Aufgabe; eine spätere optionale Einbindung (z. B. separates Cross-Check-Skript) entscheidet die Projektleitung nach Bericht.
- Keine Änderungen an A36–A40/Aufgabenindex außer dem Eintrag zu A41; keine Fremd-Core-Dateien.

# Abhängigkeiten & Reihenfolge

- **Vorgänger:** keiner für den isolierten PoC; für einen Abgleich gegen die A39-Engine muss A39 vorliegen (dann gegen ausgewählte A39-Ergebnisse/Fills vergleichen; falls A39 noch nicht fertig: gegen eine dokumentierte Referenzrechnung des PoC).
- **Eigene Session:** `worker-a41`; keine parallelen Schreibzugriffe auf `vol_pipeline_standalone/` (PoC schreibt nur `/tmp`).
- **Freigabe:** `freigabe: true` (per Chat durch die Projektleitung am 2026-12-20 erteilt).
- **Abschluss-Gate:** reproduzierbarer PoC-Bericht mit Schema-Mapping, mindestens zwei Strategieläufen, Lückenmatrix, Empfehlung an die Projektleitung und ohne Projekt-Dependency-Reste.

# Arbeitspakete

1. **Isolierte Umgebung:** `/tmp/opencode/a41_optopsy/` mit eigener venv (Python 3.13); `optopsy==2.4.2` (oder aktuelle Version) ohne `[ui]` installieren; `pip freeze` festhalten; keine Projektdateien verändern.
2. **DoltHub-Stichprobe & Schema-Adapter:** Mini-Abruf über die öffentliche DoltHub-SQL-API (keylos, stückweise) für 1–2 Ticker/Termine; Mapping `act_symbol→underlying_symbol`, `date→quote_date`, `expiration`, `strike`, `call_put→option_type`, `bid`, `ask`, `delta`, `vol→implied_volatility` (+ ggf. `underlying_price` aus Yahoo/Dolt-Join); Validierung gegen die von optopsy erwarteten Pflichtspalten.
3. **S1/S2-Beispielstrategien:** je eine repräsentative Strategie aus dem Pre-Earnings-Long-Vol- bzw. Post-Earnings-Short-Premium-Spektrum (z. B. Long Straddle/Strangle oder Debit Vertical; Iron Condor oder Credit Vertical) mit `max_entry_dte`/`exit_dte`, `delta`-Targeting, `min_bid_ask`, Commission, Slippage-Modus; `stop_loss`/`take_profit`/`max_hold` testen; Outputs (raw/summary) und Laufzeit erfassen.
4. **Fills/Kosten/Determinismus prüfen:** Mid-vs-Spread-Slippage, Commission-Verhalten, Early-Exit-Priorität (`stop_loss > take_profit > max_hold`), Reproduzierbarkeit bei gleichem Input; Umgang mit fehlenden/NaN-Zeilen und mehreren Exits dokumentieren.
5. **Lückenanalyse gegen A39-Anforderungen:** explizite Gegenüberstellung: IV-Zeit-Stopp, Underlying-Stopp, Extrem-Move-/IV-Schock-Repricing, Positionsgrößen-Cap <1 %, Drei-Zonen-Circuit-Breaker, Journal-Vertrag, Point-in-Time/no-Lookahead, Deterministische Manifeste, A39-Datenquellen. Klar markieren, was optopsy liefert und was bei uns bleibt.
6. **Bericht & Entscheidungsvorlage:** `wissen/projekt/build-vs-use-optopsy.md` mit Befunden, Schema-Mapping, PoC-Kommandos, Ergebnissen, Grenzen, Lizenz-/Footprint-Hinweis und Empfehlung (`optionale Cross-Check-Engine übernehmen` / `nur Methoden übernehmen` / `ablehnen`); Zusammenfassung im Abschnitt `# Ergebnisse` dieser Aufgabe; Entscheidung durch Projektleitung → `wissen/entscheidungen/log.md` (durch PM).

# Akzeptanzkriterien (Definition of Done)

- PoC ausschließlich in `/tmp/opencode/a41_optopsy/` reproduzierbar; Projekt-venv/Projektabhängigkeiten unverändert; `git status` zeigt nur beabsichtigte Doku-/Aufgabenänderungen (keine `vol_pipeline_standalone/`-Änderung durch A41).
- Schema-Mapping DoltHub → optopsy dokumentiert und validiert; mindestens ein S1-nahes und ein S2-nahes Strategielauf end-to-end auf der DoltHub-Stichprobe mit nicht-leerem Raw-/Summary-Output.
- Bericht enthält Lückenmatrix (liefert optopsy / bleibt A39), Laufzeit-/Dependency-Footprint, Lizenzhinweis (AGPL-3.0-or-later, für persönliche Untersuchung unkritisch) und eine klare Empfehlung.
- Keine Secrets in Logs/Artefakten; keine Live-Tests in Projekt-Suiten, da kein Projekt-Dependency.
- Entscheidungsvorlage liegt der Projektleitung vor; A41 `# Ergebnisse` vom `documenter` gepflegt.

# Testfälle (TDD)

- **T41.1 — Projekt-Isolation:** `git status` nach PoC zeigt keine Änderungen unter `vol_pipeline_standalone/`, `rl_trader/` o. ä.; globales `python3 -c "import optopsy"` schlägt fehl bzw. Projekt-venv unverändert.
- **T41.2 — Venv-Setup:** `/tmp/opencode/a41_optopsy/.venv/bin/python -c "import optopsy; print(optopsy.__version__)"` liefert Version ≥ 2.4.2; `pip freeze` enthält die Kernabhängigkeiten (pandas, numpy, pydantic, etc.).
- **T41.3 — Schema-Mapping-Fixture:** gegebene DoltHub-Stichprobe (CSV/Parquet) wird zu einem optopsy-tauglichen DataFrame mit allen Pflichtspalten; fehlende Spalte/ungültige Werte werden erkannt und gemeldet.
- **T41.4 — Strategielauf S1-nah:** z. B. Long Straddle/Strangle oder Debit Vertical auf Fixture/Stichprobe liefert nicht-leeren Raw-Output mit erwarteten Spalten (`quote_date_entry`, `expiration`, `strike`, `entry`, `exit`, `pct_change`, …) und Summary-Kennzahlen; Exit-Code 0.
- **T41.5 — Strategielauf S2-nah:** z. B. Iron Condor oder Credit Vertical liefert nicht-leeren Output; Multi-Leg-Fills/Kosten sichtbar; Exit-Code 0.
- **T41.6 — Early-Exit-Semantik:** `stop_loss`/`take_profit`/`max_hold` erzeugen gesetzte `exit_type`-Werte gemäß Doku; Prioritätsreihenfolge geprüft (synthetischer Datensatz).
- **T41.7 — Determinismus:** gleicher Input/Parameterlauf ergibt reproduzierbare Kennzahlen (keine Zufalls-/Zeitabhängigkeit im Ergebnis).
- **T41.8 — Lücken-Nachweis:** Prüfung belegt explizit, welche A39-Anforderungen optopsy nicht abdeckt (IV-Zeit-Stopp, Underlying-Stopp, Stress-Repricing/Cap/Circuit-Breaker, Journal) — als Dokument-Nachweis, nicht als stillschweigende Annahme.

# Kontext

- Quellenkatalog: [Datenquellen-Katalog](/projekt/datenquellen-katalog.md)
- Recherche-/Build-vs-Use-Regel: `docs/agents/build-vs-use.md`
- Geprüfte Kandidaten (Stand 2026-12-20): optopsy (AGPL-3.0-or-later, aktiv, Python 3.12–3.13), backtrader (GPL-3.0, alt, keine Optionslogik), backtesting.py (AGPL-3.0, Single-Asset), qstrader (MIT, Aktien/ETFs), btgym (LGPL-3.0, alt/RL), Finance (MIT, kein Options-Backtest), pyrust-bt (keine Lizenz, Rust), TradingAgents (Apache-2.0, LLM-Research-CLI, kein Backtest).
- A39 bleibt Kern: Optionsstruktur-/Journal-/Risikosimulation mit QuantLib 1.44.1, IV-Zeit-/Underlying-Stopp, Extrem-Move-/IV-Schock-Repricing, Cap <1 %, Drei-Zonen-Circuit-Breaker.
- Vorprüfung außerhalb des Repos: `https://github.com/goldspanlabs/optopsy` (README/Doku/pyproject, Stand 2026-12-20); PyPI `optopsy==2.4.2`.

# Betroffene Dateien

- `wissen/aufgaben/a41-build-vs-use-optopsy-poc.md` (diese Aufgabe)
- `wissen/aufgaben/index.md` (Eintrag)
- `wissen/projekt/build-vs-use-optopsy.md` (neuer Bericht, vom Documenter-Subagenten/PoC zu erstellen)
- `wissen/entscheidungen/log.md` (Entscheid nach Bericht, durch PM)
- PoC nur außerhalb des Repos: `/tmp/opencode/a41_optopsy/`

# Ergebnisse

## Abschluss (Dokumentation, 2026-12-20)

**Status:** umgesetzt, geprüft und dokumentiert — **zur Abnahme** durch die Projektleitung. **Empfehlung:** optopsy 2.4.2 als **optionale Cross-Check-Engine** übernehmen (isoliert, eigene venv, kein Projekt-Dependency, keine Änderung an `vol_pipeline_standalone/`; AGPL-3.0-or-later nur für persönliche Untersuchung, keine Codeübernahme).

- **Bericht:** [Build-vs-Use: optopsy 2.4.2](/projekt/build-vs-use-optopsy.md) (Befunde, Schema-Mapping, PoC-Kommandos, Lückenmatrix, Empfehlung, offene Punkte).
- **Prüfung:** Reviewer **PASS**, Tester **PASS**; `verify_poc.py` (T41.1–T41.8) Exit 0 (`results/verification.json`, `all_ok: true`); **19/19 Unit-Tests** grün (7 Schema-Adapter + 12 Semantik/Determinismus).
- **PoC-Pfad:** ausschließlich `/tmp/opencode/a41_optopsy/` (nicht dauerhaft versioniert); im Repo nur [wissen/projekt/build-vs-use-optopsy.md](/projekt/build-vs-use-optopsy.md) neu angelegt.

### Setup & Isolation
- Eigene venv unter `/tmp/opencode/a41_optopsy/.venv` (Python 3.13.18), `optopsy==2.4.2` ohne `[ui]`; 22 Pakete in `requirements-freeze.txt`, venv-Größe 262 MB. Kein `optopsy.__version__` → Version über `importlib.metadata.version("optopsy")`.
- Isolation belegt (T41.1): global `import optopsy` → `ModuleNotFoundError`; Projekt-venv/Projektabhängigkeiten unverändert, keine A41-Änderungen in `vol_pipeline_standalone/`/`rl_trader/`; keine Secrets.
- Laufzeit auf 1.332 Zeilen: Raw-Läufe 0,065–0,144 s, Summary-Läufe 0,099–0,156 s; `simulate()` je Lauf < 1 s.

### DoltHub-Stichprobe & Schema-Adapter
- Öffentliche keylose DoltHub-SQL-API (`post-no-preference/options`, `option_chain`), stückweise pro Symbol/Datum mit Retry/Backoff: **1.332 Zeilen** (754 + 578), AAPL/AMZN, 11 Quote-Daten (2024-01-22 bis 2024-02-16), Verfälle 2024-02-16/23 und 2024-03-15; Adapter: 1.332 → 1.332 Zeilen, 0 verworfen, `optopsy.options_data()` OK. Underlying-Tages-Close via Yahoo Chart API (48 Zeilen, optionaler Join).
- Schema-Adapter `schema_adapter.py`: `act_symbol→underlying_symbol`, `date→quote_date`, `expiration`, `strike`, `call_put→option_type`, `bid`, `ask`, `delta`, `vol→implied_volatility`, optional `underlying_price`; Pflichtspalten- und Wertvalidierung mit `AdapterError` (bzw. `on_invalid="drop"` mit Report); Fixture-Tests T41.3.

### Strategieläufe S1/S2 (End-to-End, Exit-Code 0)
- **S1 Long Straddle** (Pre-Earnings, Mid): **7 Raw-Trades** (AAPL 4, AMZN 3), **6 Summary-Gruppen**, `win_rate=0.2857`, `profit_factor=0.6302`; `exit_type`: 5× `expiration`, 2× `max_hold` (Frühausstieg `_early_exit_date` gesetzt). Spread + Commission: gleiche 7 Trades, `total_commission=2.60` je Straddle, `profit_factor=0.4501`.
- **S2 Iron Condor** (Post-Earnings): **3 Raw-Trades**, 3 Summary-Gruppen, alle `expiration`; Spread + Commission (4 Legs): `total_commission=5.20`, `win_rate=0.333`, `profit_factor=0.3702`. **Credit Vertical** (`short_put_spread`, Spread + Commission): **2 Trades**, `total_commission=2.60`.
- **`simulate()`-Ergänzung:** S1 1 Trade (`realized_pnl 22.40`, `equity 100022.40` bei `max_positions=1`), S2 2 Trades (`realized_pnl -6.20`/`+20.80`); Kennzahlen u. a. Sharpe, Sortino, MaxDD, VaR/CVaR, Calmar, Profit Factor. Hinweis: `simulate_s1_long_straddle_summary.json` enthält `Infinity` (kein striktes JSON).
- Datenbedingte Einschränkung: strikter Join über `(underlying_symbol, expiration, strike)` und wechselnde Strike-Raster je Tag reduzieren die Trade-Zahl; kein Adapterfehler. Multi-Leg-Raw enthält keine Entry-Date/Per-Leg-Fills/Fees/IV-Entry (Entry-Date nur aus `expiration - dte_entry` ableitbar).

### Fills-, Kosten-, Early-Exit-, Determinismus- & NaN-Befunde
- **Slippage:** `mid`, `spread`, `per_leg` nutzbar; `liquidity` verlangt `volume` und scheitert auf DoltHub-Daten (`ValueError`), mit synthetischem `volume` getestet.
- **Commission:** `total_commission = per_side * 2`, Abzug in `pct_change` über `/100`; `simulate()` skaliert mit `quantity`.
- **Early-Exit:** Parameter `stop_loss` (`< 0`), `take_profit` (`> 0`), `max_hold_days` (nicht `max_hold`); `exit_type` ∈ {`stop_loss`, `take_profit`, `max_hold`, `expiration`}; Priorität am selben Datum `stop_loss > take_profit > max_hold`, erster chronologischer Crossing gewinnt (synthetisch getestet); `quote_date_exit` bleibt geplanter Termin, `_early_exit_date` setzt den tatsächlichen.
- **Determinismus:** 5 Strategiefälle je zweimal → Raw-CSV byte-identisch (SHA-256, `determinism_sha256_equal=true`); keine Zufalls-/Wall-Clock-Abhängigkeit.
- **NaN/fehlende Zeilen:** ungültige Werte werden im Adapter abgelehnt/verworfen; kaputte Entry-Leg-Zeile → kein Trade, kein Absturz; `drop_nan=True` verwirft komplett-NaN-Summary-Gruppen; fehlende Quote-/Exit-Daten verhindern Trade oder Early-Exit-Scan.

### Lückenmatrix gegen A39
- **Nicht geliefert (bleibt A39):** IV-Zeit-Stopp, Underlying-Stopp, Extrem-Move-/IV-Schock-Repricing, Positionsgrößen-Cap `< 1 %`, Drei-Zonen-Circuit-Breaker, Smolinski-Journal-Vertrag, deterministische Manifeste; Point-in-Time/no-Lookahead nur teilweise (kausales Exit-Matching, aber keine PIT-Prüfung/Feed-Sicherung); Datenquellen nur generisch/EODHD statt DoltHub/EOD, Alpaca, Yahoo, SEC.
- **Geliefert/nützlich:** 40 Strategien, per-Leg-Delta-Targeting, DTE-Fenster, `min_bid_ask`, Slippage-/Commission-Modelle, P&L-basierte Early-Exits, Kennzahlen, IV-Rank-Signale, optionale `simulate()`-Schicht.

### Offene Punkte
- Abgleich gegen echte A39-Ergebnisse/Fills steht aus (A39 war zum PoC-Zeitpunkt `geplant`; Vergleich erfolgte gegen dokumentierte synthetische Referenzrechnungen; bei Vorliegen von A39 gleiche DoltHub-Slices und Annahmen verwenden).
- DoltHub-Provenienz/Lizenz und Quote-Qualität sind im **A37-Gate** zu klären; Stichprobe ist klein (2 Ticker, 11 Tage, 3 Verfälle, Mo/Mi/Fr-Snapshots, variierende Strike-Raster).
- `slippage="liquidity"` ohne `volume` nicht nutzbar; Parameter-Name `max_hold_days`; Calendar-/Diagonal-Strategien nicht getestet; PoC-Dateien nicht dauerhaft versioniert.
- **Projektleitungs-Entscheidung** zur Empfehlung „optionale Cross-Check-Engine“ (bzw. Rückfalloption „nur Methoden übernehmen“) steht aus; Eintrag ins Entscheidungslog durch PM.
