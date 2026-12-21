# Thesis-Optionssimulation, Journal & Risikosteuerung (A39)

Dieses Dokument beschreibt die Module, Regeln und Artefakte der deterministischen
Optionsstruktur-, Journal- und Risikosimulation aus **A39** (`vol_pipeline_standalone`).
Sie baut auf A37 (Datenquellen/Machbarkeits-Gate) und A38 (`thesis_rules.yaml` /
`thesis_rules.schema.json`) auf und nutzt **QuantLib 1.44.1** ausschließlich in dieser
Thesis-Linie.

## Überblick

| Modul (`src/vol_pipeline/…`) | Zweck |
| --- | --- |
| `pricing/quantlib_pricer.py` | Europäische Call/Put-Preise, Greeks, IV-Inversion, Multi-Leg-Wert/Greeks, Schock-Repricing mit QuantLib 1.44.1; fail-closed bei fehlender/falscher Version (`PricingError`, Exit `1`) |
| `thesis_structures.py` | Erlaubte Strukturen S1/S2 aus der Regel-Config, Expiry-/Delta-Auswahl, Mid-vs.-Fill, Gebühren/Slippage je Leg, strikte Trennung `market_mid` / `quantlib_theory` |
| `thesis_journal.py` | Journal-Vertrag (50 Pflichtfelder je Trade), CSV/JSON-Ausgabe, Schema-Validierung fail-closed, strukturierte Exit-Regeln |
| `thesis_stress.py` | Empirische Extrem-Moves, 8 Stress-Szenarien, QuantLib-Repricing, `allowed_contracts`, `< 1 %`-Cap, Circuit-Breaker, Portfolio-Pfad |
| `thesis_simulation.py` | Verdrahtung der Bausteine zu `run_thesis_simulation(...)`, Artefakte, Manifest, deterministische PNGs |

**Abhängigkeit:** In `pyproject.toml` ist `QuantLib==1.44.1` (BSD-3-Clause) gepinnt.
`require_quantlib()` bricht bei fehlender oder abweichender Version mit klarer Meldung
ab; Tests rufen kein Netz auf.

## Aufruf

Die Simulation ist eine Bibliotheksfunktion (kein eigenes CLI); alle Argumente sind
Keyword-Argumente:

```python
from pathlib import Path

from vol_pipeline import thesis_rules
from vol_pipeline.thesis_simulation import run_thesis_simulation

rules = thesis_rules.load_rules_checked("config/thesis_rules.yaml")
result = run_thesis_simulation(
    out_dir=Path("artifacts/thesis/simulation"),
    run_date="2026-12-21",               # Lauf-Kennung, kein Wall-Clock-Zeitstempel
    rules=rules,                          # oder rules_path/default thesis_rules.yaml
    sources_dir=Path("artifacts/sources"),  # oder DataFrames direkt übergeben
    pricing_mode="quantlib_theory",       # "market_mid" oder "quantlib_theory"
    initial_capital_usd=100_000.0,
    max_extreme_event_loss_pct=1.0,       # < 1 %-Cap
    core_root=Path("."),
)
```

Alternativ zu `sources_dir` können `earnings`, `ohlcv`, `quotes`, `vix` und
`alpaca_snapshots` direkt als `pandas.DataFrame` übergeben werden; das ist der Weg der
Tests. `out_dir` wird über den Schreibziel-Guard geprüft (geschützte Pfade → Fehler) und
angelegt; ein frisches/leeres Zielverzeichnis wird empfohlen, vorhandene Dateien werden
deterministisch überschrieben. Es gibt keinen Aufruf in `artifacts/` aus dem Repository
heraus (Root-`.gitignore`: `vol_pipeline_standalone/artifacts/`).

### Eingaben

- **Pflicht:** `out_dir`, `run_date`, Regeln (`rules`, `rules_path` oder Default
  `config/thesis_rules.yaml`) sowie Earnings-Events und OHLCV (direkt oder über
  `sources_dir`). Fehlen Events/OHLCV → `SimulationError` (Exit `11`).
- **`sources_dir` (offline, read-only):** `sec_earnings/earnings_events.csv`,
  `yahoo/ohlcv.csv`, optional `dolt_options/option_chain.csv` und VIX
  (`cboe_vix/vix.csv` vorrangig, Fallback `yahoo/vix.csv` aus dem A37-Yahoo-Loader;
  Loader `thesis_event_study.load_event_study_sources`).
- **`earnings`:** Pflichtspalten `timestamp`, `ticker`, `session` (z. B. `pre_market`).
- **`ohlcv`:** `ticker`, `timestamp` oder `date`, `open`, `high`, `low`, `close`;
  Zeilen mit `close <= 0` werden verworfen, je `(ticker, date)` gewinnt die letzte Zeile.
- **`quotes`:** `ticker` (Alias `act_symbol`/`underlying_symbol`), `date`
  (`as_of`/`snapshot_time`), `expiry` (`expiration`/`expiration_date`), `option_type`
  (`call_put`), `source`; optional `strike`, `bid`, `ask`, `iv` (`vol`), `delta`.
  Für `market_mid` ist eine nichtleere Kette mit gültigen Bid/Ask nötig.
- **`vix`:** `date` (oder `timestamp`) und `close`; fehlt VIX, wird `low_vol` und eine
  Fallback-IV verwendet.
- **`expected_rules_hash`:** optional; bei Abweichung greift
  `thesis_rules.assert_rules_frozen` fail-closed.

### Ausgaben

`run_thesis_simulation` schreibt in `out_dir`:

| Artefakt | Inhalt |
| --- | --- |
| `thesis_trades.csv` / `thesis_trades.json` | Journal der tatsächlich eingegangenen Trades, 50 Pflichtspalten in fester Reihenfolge; JSON kanonisch sortiert/pretty, `allow_nan=False` |
| `thesis_summary.csv` | Gruppierung `split, strategy, structure_type` plus `ALL`-Zeile: `trade_count, win_rate_pct, gross_pnl_usd, fees_usd, slippage_usd, net_pnl_usd, max_drawdown_pct, blocked_entries, halt_blocked` |
| `thesis_portfolio_path.csv` | Portfolio-Pfad: `date, trade_id, action, phase, sizing_factor, drawdown_pct, open_risk_pct, capital_usd, equity_usd, pnl_usd, contracts` |
| `thesis_meta.json` | `tool_version`, `run_date`, `pricing_mode`, `pricing_engine`, `quantlib_version` (`1.44.1`), `rules_pre_registration_hash`, `input_hashes` (Earnings/OHLCV/Quotes/VIX), `counts`, `portfolio`, `stress` (inkl. Struktur-/Gate-Liste), `skipped`, `source_mix`, `exit_status` |
| `thesis_report.md` | Deterministischer Bericht (Regel-Hash, Pricing-Hinweise, Summary, Stress, übersprungene Kandidaten) |
| `thesis_equity.png`, `thesis_fees_vs_gross.png`, `thesis_exit_reasons.png`, `thesis_drawdown.png` | Deterministische Matplotlib-Grafiken, 300 DPI |
| `thesis_manifest.json` | Manifest mit SHA-256 der Artefakte (ohne Selbst-Hash), Parametern, `rules_pre_registration_hash` und `tool_version` |

Rückgabe: `out_dir`, `trades`, `candidates`, `blocked_entries`, `summary` (DataFrame),
`portfolio_path` (DataFrame), `portfolio_summary`, `meta` und die sortierte
`artifacts`-Liste.

## Pricing-Modi und ihre Grenzen

Es gibt genau zwei Modi (`PRICING_MODES`); sie sind strikt getrennt:

- **`market_mid`:** Der Entry-/Struktur-Fill nutzt ausschließlich marktliche Quotes
  (Alpaca Indicative, DoltHub-EOD, Markt-IV-/Options-Snapshots). Die Quote-Quelle wird
  normalisiert und im Journal als `pricing_source` geführt (je Leg `quote_source`);
  `structure.fill_is_theoretical` ist `False`, der Fill wird mit dem konfigurierten
  Slippage-Aufschlag auf die Mid berechnet. Voraussetzungen: endliche Bid/Ask mit
  `ask >= bid`; `quantlib_theory`-Quellen werden abgelehnt. Fehlt für einen Kandidaten
  die Quote, wird er als `skipped` (`market_mid_requires_quotes`) geführt; eine leere
  Gesamtkette bei `market_mid` bricht mit `SimulationError` (Exit `11`) ab.
  Für den Exit-Mark wird `market_mid` genutzt, wenn Tagesquotes vorliegen, sonst fällt
  die Bewertung auf `quantlib_theory` zurück (`exit_pricing_source=quantlib_theory`,
  `exit_mark.fill_is_theoretical=True`, je Exit-Leg `exit_quote_source`). Das
  Trade-Journal-Feld `fill_is_theoretical` ist konservativ das OR aus Entry- und
  Exit-Fill (`structure.fill_is_theoretical or exit_mark.fill_is_theoretical`) und
  daher bei Exit-Fallback `True`; der Entry-Fill bleibt eine Marktquote. Es gibt keine
  stille Vermischung — Quellen je Leg und Exit bleiben transparent.
- **`quantlib_theory` (Default):** QuantLib-Black-Scholes-Merton-Modellpreise aus der
  IV (Median der Tagesquotes, sonst VIX/100, sonst `0.30`). Alle Strukturen werden als
  `quantlib_theory` markiert; `fill_is_theoretical` ist `True`. Modellpreise sind
  ausdrücklich **keine echten Fills** und dienen der klar gekennzeichneten Ergänzung.

**Grenzen, die im Journal stehen:**

- **Indicative ≠ OPRA:** `alpaca_indicative` ist kein OPRA-Feed, hat 15-Minuten-
  Verzögerung, in den ersten 30 Handelsminuten weite Spreads; Mid-Fill ist nicht
  garantiert (`feed_quality=indicative_not_opra`, `execution_warning`).
- **EOD ≠ Intraday:** `dolt_options` ist EOD ohne Intraday/OI/Volumen; Mid-Fill ist
  nicht garantiert (`feed_quality=eod_not_intraday`).
- **Theorie ≠ Fill:** `quantlib_theory` trägt `feed_quality=theoretical_model` und
  `execution_warning` „kein echter ausführbarer Fill“.
- **Flat-IV-Grenze:** Ein einzelner Flat-IV-Wert je Tag ist eine Modellannahme
  (kein Skew/Term Structure); wo Markt-IV/Quotes vorliegen, hat `market_mid` Vorrang
  und die Quelle wird ausgewiesen.

**QuantLib-Annahmen (`MarketAssumptions`):** `valuation_date`, `risk_free_rate=0.04`,
`dividend_yield=0.0`, `day_count="Actual/365 (Fixed)"` (unterstützt auch `Actual/365`,
`Actual/360`), `multiplier=100.0`; europäische Plain-Vanilla-Optionen. IV-Inversion:
Grenzen `0.0001..5.0`, Genauigkeit `1e-8`, max. 200 Iterationen; unlösbare Preise →
`PricingError` fail-closed. Greeks: `delta`, `gamma`, `vega` je 1.0 Vol, `theta_per_year`,
`theta_per_day` (Tagesnormierung) und `rho` je 1.0 Zins; `option_greeks` liefert zudem
`expiry_years` und `price`.

## Strukturen, Gebühren und Slippage

Erlaubte Strukturen je Strategie (`ALLOWED_STRUCTURES`; Erweiterung nur mit Test):

- **S1:** `long_straddle`, `long_strangle`, `debit_vertical_spread`
- **S2:** `credit_vertical_spread`, `iron_condor`, `short_straddle`, `short_strangle`
- **S0:** keine Optionsstruktur (Baseline)

Short Straddle/Strangle (S2) sind **nur** mit bestandenem Stress-Gate zulässig;
`build_structure` ohne `for_stress_test`/`stress_gate` bricht fail-closed mit Exit `20`
ab, die Simulation ruft `assert_short_structure_allowed` zusätzlich auf und führt
blockierte Kandidaten als `blocked` (`short_premium_stress_gate`) in `meta.skipped`.
**A42-Hinweis (Bugfix):** Frühe Skip-/Block-Notizen (u. a. `market_mid_requires_quotes`,
`short_premium_stress_gate`, `structure_error`) wurden zuvor an falscher Tupelposition
zurückgegeben und gingen in `skipped`/Report verloren; `_simulate_one` liefert sie jetzt
korrekt als 3-Tupel (Regressionstests in `tests/test_thesis_pricing_journal_stress.py`).

Die Regel-Config liefert Kosten je Strategie (`commission_per_order_usd`,
`commission_per_leg_usd`, `slippage_pct_of_mid`; S1/S2-Defaults `0.65`/`0.65`/`0.01`,
S0 `0.0`). Die Order-Gebühr wird auf die Legs verteilt, jede Leg trägt `fees_usd`,
`slippage_usd` und `slippage_pct`; Entry/Exit-Mid, Entry/Exit-Fill und die Summen
stehen in `ThesisStructure`/`StructureMark`.

## Journal-Vertrag und Exit-Regeln

- **50 Pflichtfelder** (`TRADE_COLUMNS` = `required` in
  `config/thesis_journal.schema.json`), darunter:
  Identität (`trade_id`, `ticker`, `earnings_date`, `strategy`, `pricing_mode`,
  `pricing_source`, `split`, `evidence_tag`, `regime_tag`, `feed_quality`,
  `execution_warning`), Profit Mechanism (`profit_mechanism`, `hypothesis`), Signal
  Overlay (`signal_timestamp`, `dte`, `iv_rank`, `iv_percentile`, `iv_source`,
  `expected_move`, `underlying_status`), Structure Overlay (`structure_type`, `legs`,
  `entry_mid`, `entry_fill`, `exit_mid`, `exit_fill`, `fees_usd`, `entry_fees_usd`,
  `exit_fees_usd`, `slippage_usd`, `slippage_pct`, `entry_slippage_usd`,
  `exit_slippage_usd`, `fill_is_theoretical`), Sequenzieller Zustand und Ergebnis
  (`portfolio_phase`, `drawdown_pct`, `open_risk_pct`, `capital_usd`, `exit_reason`,
  `realized_net_pnl_usd`, `gross_pnl_usd`, `contracts`,
  `risk_per_contract_usd`), Daten/Historie (`entry_date`, `exit_date`,
  `holding_trading_days`, `price_history`, `entry_iv`, `exit_iv`,
  `exit_pricing_source`).
- **Validierung:** `validate_trade_record` / `validate_trade_records` prüfen Schema
  und Semantik fail-closed (`JournalError`, Exit `11`), u. a. Summenkonsistenz der
  Gebühren; `write_journal_csv` und `write_journal_json` validieren vor dem Schreiben.
  `evidence_tag` wird aus dem Split abgeleitet (`explore` → `exploration`,
  `validation`/`test` → `confirmation`); `profit_mechanism` aus der Strategie.
- **Exit-Regeln (`evaluate_exit`, Reihenfolge):** `risk_halt` (Phase `Halt`) →
  `iv_time_stop` (S1, 3–5 Handelstage und `iv_change_pct <= min_ramp_pct`, **unabhängig
  vom P&L**) → `underlying_stop` (ATR-Multiple, v. a. 1,5, oder Prozent-Move) →
  `target` (S2-Gewinnziel in % des Credits aus der Config, S1-Ziel 0) →
  `earnings_exit` (vor dem nächsten Earnings) → `time_exit` (Exit-Fenster erreicht,
  S2 `dte <= 5`, oder `max_holding_days`).
- **Exit-Gründe:** `iv_time_stop`, `underlying_stop`, `target`, `time_exit`,
  `earnings_exit`, `risk_halt`. Portfolio-Phasen: `Normal`, `Caution`, `Halt`.

## Stress-, Sizing- und Circuit-Breaker-Regeln

- **Extrem-Moves (`extract_extreme_moves`):** größter Earnings-Gap, p99-Gap und
  p99-Intraday-Range aus OHLCV des Tickers; `extreme_move` = Maximum daraus.
- **8 Szenarien (`build_stress_scenarios`):** `spot_down_extreme`, `spot_up_extreme`,
  `iv_crush` (Default −50 %), `iv_spike` (Default +100 %) sowie die vier Kombinationen
  Spot ± Extrem mit IV-Crush/IV-Spike.
- **Repricing (`stress_test_structure`):** jede Struktur wird mit QuantLib unter Spot-
  und IV-Schock neu bewertet und zusätzlich im Terminal-Intrinsic bewertet. Bei
  definiertem Risiko kommen Terminal-Punkte nahe 0 (`0,01×Min-Strike` bzw. `1e-6`),
  `0,5×Min-Strike`, alle Strikes, Spot und `1,5×Max-Strike` dazu; Short
  Straddle/Strangle sind `unbounded_tail` und werden ohne Terminal-Grid nur über
  Repricing + Schock-Terminal bewertet. `extreme_loss_per_contract_usd` ist der maximale
  Verlust (≥ 0) über alle Szenarien.
- **Sizing (`evaluate_stress_gate`, baut auf A36 `stress_sizing`):**
  `allowed_contracts = floor(portfolio_usd * max_extreme_event_loss_pct / 100 /
  extreme_loss_per_contract_usd)`. Ein einzelner Kontrakt über dem Cap
  (`allowed_contracts < 1`) ist ein Breach → fail-closed, Exit `20`.
  `requested_contracts > allowed_contracts` ist ebenfalls Breach.
- **Circuit Breaker (`circuit_breaker_zone`):** Drawdown `< 5 %` Normal (Faktor 1),
  `5 %..< 12 %` Caution (linearer Sizing-Faktor), `>= 12 %` Halt (blockiert neue
  Entries). Die Zonen stammen aus den A36-Grenzen.
- **Portfolio-Pfad (`simulate_portfolio_path`):** Events werden nach `(Datum, Exit vor
  Entry, trade_id)` sortiert; am Entry entscheidet der aktuelle Drawdown über
  Sizing/Faktor und Blockade. Halt blockiert neue Entries (`blocked_entries`,
  `halt_blocked`), Caution skaliert die Kontrakte; offenes Risiko, Equity, Drawdown
  und P&L werden je Schritt geführt.
- **Ex-ante:** Das Extremprofil wird ausschließlich aus OHLCV/Events bis zum Entry-Datum
  gebildet (`meta.stress.ex_ante_only_data_until_entry = true`); keine Future-Daten
  fließen in Sizing/Gate ein.
- **`allowed_contracts` vs. `entered_contracts`:** Ersteres ist das Gate-Ergebnis am
  Entry, Letzteres die tatsächlich aus dem Portfolio-Pfad gesetzte Kontraktzahl; beide
  stehen je Struktur in `meta.stress.structures` und im Bericht (zusätzlich
  `worst_scenario` und `max_loss_pct`).

## Determinismus

- Keine Wall-Clock-Zeit, keine absoluten Pfade in Artefakten; `run_date` ist eine
  übergebene Lauf-Kennung und Eingabe-Hashes sind deterministisch aus den
  Quell-DataFrames gebildet. `iv_rank`/`iv_percentile` werden nur aus Quotes bis zum
  Entry-Datum berechnet (kein Look-ahead).
- CSV: UTF-8, LF, feste Spaltenfolge, deterministische Sortierung; JSON: kanonisch
  (`sort_keys=True`, `indent=2`, `allow_nan=False`) mit abschließendem `\n`; Manifest
  ohne Selbst-Hash.
- Der Test `test_simulation_artifacts_and_byte_identity` prüft über zwei getrennte
  Ziellaufwerke, dass **alle** Artefakte inklusive der vier PNGs byte-identisch sind,
  die Manifest-Hashes zu den Dateien passen und die PNGs 300 DPI tragen.

## Tests

```bash
cd /content/prepareTraining/vol_pipeline_standalone

# fokussiert (A39, ohne Netz, synthetische Fixtures in tmp_path; Stand A42: 21 passed)
python -m pytest -q tests/test_thesis_pricing_journal_stress.py

# A42-Vertragstests (T42.1–T42.12; Artefakt-Checks werden ohne artifacts/ sauber übersprungen)
python -m pytest -q tests/test_thesis_real_run_contract.py

# Gesamtsuite
python -m pytest -q
```

Stand A39 (2026-12-21): **19 passed** fokussiert, **293 passed** gesamt.
Stand A42 (2026-12-21): **21 passed** fokussiert (A39 inkl. Regressionstests für die
Skip-/Block-Notizen), **8 passed** A42-Vertragstests, **321 passed** gesamt; Details zum
realen Lauf in `wissen/projekt/thesis-simulation-lauf.md`. Abgedeckt sind:
QuantLib-Version/Fail-closed-Import, Referenzpreis/Put-Call-Parität/Greeks,
IV-Roundtrip, strikte Pricing-Modus-Trennung, Stress-Gate für Short-Strukturen,
vollständiger Journal-Vertrag, `iv_time_stop` unabhängig vom P&L, `underlying_stop`,
Stress-Report/`allowed_contracts`/Cap, 1-Kontrakt-Breach, Circuit-Breaker-Zonen,
Halt-Block im Portfolio-Pfad, Artefakt-Byte-Identität/Manifest/PNG-DPI,
Journal/keine absoluten Pfade sowie die Ablehnung von `market_mid` ohne Quotes.
