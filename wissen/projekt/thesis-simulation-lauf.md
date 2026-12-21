---
type: Report
title: 'A42: Thesis-Simulationslauf mit realen Daten — Quellen, Coverage, Kennzahlen und Hashes'
description: 'Realer deterministischer Thesis-Simulationslauf (A42) auf freien Quellen: SEC-EDGAR-8-K-2.02-Earnings, Yahoo-OHLCV + CBOE VIX, DoltHub-EOD-Optionsketten und optionale Alpaca-Indicative-Gegenprobe; Laufkennzahlen und Artefakt-Hashes getrennt für quantlib_theory und market_mid, Coverage-/Lückenmatrix, Determinismus-Nachweis, Datenlimitationen und Bugfix-Transparenz — keine Profitabilitätsbehauptung.'
tags: [thesis, simulation, a42, a37, a38, a39, quantlib, coverage, hashes]
status: aktuell
generated: { by: "process:documenter-subagent", at: "2026-12-21" }
---

# Ziel & Einordnung

Dieser Bericht dokumentiert den **realen Thesis-Simulationslauf A42** auf freien Quellen (Datenfundament aus [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md), eingefrorene Regeln aus [A38](/aufgaben/a38-iv-event-study-regeldefinition.md), Engine aus [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md)). Die Roh- und Laufartefakte liegen unter `vol_pipeline_standalone/artifacts/` und sind **gitignored**; im Repo versioniert sind ausschließlich die hier festgehaltenen Kennzahlen, Hashes, Coverage/Lücken und Reproduktionskommandos.

**Wichtig:** Der Lauf liefert die empirische Datengrundlage für die abschließende Evidenzprüfung. Er ist **kein Live-Trading** und **keine Profitabilitätsbehauptung** — die Kennzahlen beider Läufe sind negativ und werden offen ausgewiesen. Die Regeln, die Pre-Registration und die Schutzpfade sind unverändert; es gibt keine neue Strategie, keine Parametersuche auf Test/OOT und keine neuen Abhängigkeiten außer dem bereits gepinnten `QuantLib==1.44.1`.

# Konfiguration & Unveränderlichkeit

| Gegenstand | Wert / Beleg |
| --- | --- |
| Regeln (`vol_pipeline_standalone/config/thesis_rules.yaml`) | byte-identisch, Datei-SHA-256 `4b870aaac798f2d6702a90f8e985671533f31302b5dde34ca01be1d600af0dc7` |
| Pre-Registration-Hash (A38) | `7d8b0ca8aafce2d659ec42818f38e0082edd787b3aa9059d26200dfe1c8b8389` (kanonisches JSON ohne `metadata`) |
| Quellen-Register (`vol_pipeline_standalone/config/data_sources.yaml`) | unverändert, SHA-256 `475efe874931ac9becaa4aa7e618b38a760519a239095d430ffecb1e2cbdc469` |
| Studienfenster | `2021-01-01..2026-11-04` |
| Earnings-Ticker | `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V` |
| ETF-Referenzen | `SPY, QQQ` |
| Splits | Explore `2021–2024`, Validation `2025`, Test `2026-01-01..2026-11-04`; OOT `AAPL, AMZN` |
| Lauf-Kennung (`run_date`) | `2026-12-21` (kein Wall-Clock-Zeitstempel in Artefakten) |
| Startkapital | `100000.0` USD |
| Stress-Cap | `max_extreme_event_loss_pct=1.0` (`< 1 %`-Cap) |
| QuantLib | `1.44.1`; Engine `quantlib_black_scholes_merton_analytic` |
| Preisdaten | `artifacts/sources/` (SEC-Earnings, Yahoo-OHLCV/VIX, DoltHub-EOD, Alpaca-Indicative) |

# Reproduktion

Alle Kommandos laufen relativ ab `vol_pipeline_standalone/`. Timeouts, Retries und Backoff sind die dokumentierten Loader-Defaults; SEC braucht einen gültigen Kontakt im User-Agent (`SEC_EDGAR_USER_AGENT`/`SEC_USER_AGENT`, kein Secret), Alpaca-Keys kommen nur aus ENV/`.env`.

```bash
cd vol_pipeline_standalone

# 1) SEC EDGAR 8-K Item 2.02 (Earnings-Timing) -> artifacts/sources/sec_earnings/
PYTHONPATH=src python -m vol_pipeline.sources.sec_earnings_loader \
  --tickers AAPL,AMZN,GOOG,JNJ,JPM,MSFT,NVDA,V \
  --start-date 2021-01-01 --end-date 2026-11-04 \
  --out-dir artifacts/sources/sec_earnings

# 2) Yahoo-OHLCV je Ticker + CBOE-VIX -> artifacts/sources/yahoo/
#    (CLI ist Einzel-Ticker; die kombinierten CSVs/Manifeste entstehen durch
#     Zusammenführen der 10 Läufe in artifacts/sources/yahoo/{ohlcv,vix}.csv)
for t in AAPL AMZN GOOG JNJ JPM MSFT NVDA V SPY QQQ; do
  PYTHONPATH=src python -m vol_pipeline.sources.yahoo_loader \
    --ticker "$t" --start 2021-01-01 --end 2026-11-04 \
    --out-dir "artifacts/sources/yahoo/_single/$t"
done
# VIX einmalig über --include-vix (CBOE-Tageshistorie, unadjustiert, 1d)
PYTHONPATH=src python -m vol_pipeline.sources.yahoo_loader \
  --ticker SPY --start 2021-01-01 --end 2026-11-04 \
  --include-vix --out-dir artifacts/sources/yahoo/_single/SPY_vix

# 2b) Yahoo-Merge: 10 Einzelticker + VIX -> yahoo/ohlcv.csv + vix.csv + Manifest
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
import pandas as pd
from vol_pipeline.sources import common

study_tickers = ["AAPL", "AMZN", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V", "SPY", "QQQ"]
base = Path("artifacts/sources/yahoo")
ohlcv = pd.concat(
    [pd.read_csv(base / "_single" / t / "ohlcv.csv") for t in sorted(study_tickers)],
    ignore_index=True,
)
vix = pd.read_csv(base / "_single" / "SPY_vix" / "vix.csv")
common.write_source_artifacts(
    base,
    {"ohlcv.csv": ohlcv, "vix.csv": vix},
    source="yahoo_cboe",
    parameters={
        "tickers": study_tickers,
        "start": "2021-01-01",
        "end": "2026-11-04",
        "interval": "1d",
        "adjusted": False,
        "include_vix": True,
    },
    core_root=Path("."),
)
PY

# 3) DoltHub EOD-Optionsketten (Entry-Date-Scope) -> artifacts/sources/dolt_options/
#    date_plan.json: je SEC-Earnings-Event t0 (pre_market: Event-Tag, sonst nächster
#    Handelstag) und t0-14 Handelstage auf dem SPY-Kalender aus yahoo/ohlcv.csv;
#    364 eindeutige Ticker-Tag-Paare (8 Ticker, 251 Daten; JPM 22,
#    AAPL/AMZN/MSFT/NVDA/V 48, GOOG 50, JNJ 52). Abgefragt werden genau diese Paare
#    einzeln (per_act_symbol_date, LIMIT 10000), kein Ticker-x-Daten-Kreuzprodukt.
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from vol_pipeline.sources import common, dolt_options_loader

sources = Path("artifacts/sources")
base = sources / "dolt_options"
base.mkdir(parents=True, exist_ok=True)

# 3a) Entry-Date-Plan aus SEC-Events + SPY-Handelstagskalender
ohlcv = pd.read_csv(sources / "yahoo" / "ohlcv.csv", usecols=["timestamp", "ticker"])
ohlcv["date"] = ohlcv["timestamp"].str[:10]
calendar = sorted(ohlcv[ohlcv["ticker"] == "SPY"]["date"].unique())
events = pd.read_csv(sources / "sec_earnings" / "earnings_events.csv")
events["event_date"] = pd.to_datetime(events["timestamp"], utc=True).dt.tz_convert(
    "America/New_York"
).dt.strftime("%Y-%m-%d")
plan: dict[str, set[str]] = {}
for event in events.itertuples(index=False):
    if event.session == "pre_market":
        t0 = next(day for day in calendar if day >= event.event_date)
    else:
        t0 = next(day for day in calendar if day > event.event_date)
    index = calendar.index(t0)
    plan.setdefault(event.ticker, set()).update({t0, calendar[max(0, index - 14)]})
date_plan = {ticker: sorted(dates) for ticker, dates in sorted(plan.items())}
common.write_json_deterministic(date_plan, base / "date_plan.json")

# 3b) 364 Ticker-Tag-Paare einzeln abrufen und deterministisch zusammenführen
pairs = [(ticker, date) for ticker in sorted(date_plan) for date in date_plan[ticker]]
client = dolt_options_loader.DoltClient(
    getter=dolt_options_loader._default_getter_factory(60.0)
)
frames = [
    dolt_options_loader.normalize_option_chain(
        client.fetch_option_chain(ticker, date, limit=10000)
    )
    for ticker, date in pairs
]
option_chain = (
    pd.concat(frames, ignore_index=True)
    .sort_values(["act_symbol", "date", "expiration", "strike", "call_put"], kind="mergesort")
    .reset_index(drop=True)
)

# 3c) Coverage-Matrix/-Summary je (ticker, date) bzw. Ticker ableiten
def coverage_row(ticker: str, date: str, sub: pd.DataFrame) -> dict:
    if len(sub) == 0:
        return {
            "ticker": ticker, "date": date, "rows": 0, "null_bid": 0, "null_ask": 0,
            "invalid_quotes": 0, "negative_spread": 0, "spread_median": float("nan"),
            "spread_p90": float("nan"), "spread_max": float("nan"), "iv_nan": 0,
            "iv_nonpositive": 0, "iv_above_500pct": 0, "delta_nan": 0,
            "expirations": 0, "strikes": 0, "query_status": "zero_rows",
        }
    mid = (sub["bid"] + sub["ask"]) / 2.0
    spread = (sub["ask"] - sub["bid"]) / mid.replace(0.0, float("nan"))
    return {
        "ticker": ticker, "date": date, "rows": int(len(sub)),
        "null_bid": int(sub["bid"].isna().sum()),
        "null_ask": int(sub["ask"].isna().sum()),
        "invalid_quotes": int(
            (~np.isfinite(sub["bid"]) | ~np.isfinite(sub["ask"]) | (sub["ask"] < sub["bid"])).sum()
        ),
        "negative_spread": int((sub["ask"] < sub["bid"]).sum()),
        "spread_median": float(spread.median()),
        "spread_p90": float(spread.quantile(0.9)),
        "spread_max": float(spread.max()),
        "iv_nan": int(sub["vol"].isna().sum()),
        "iv_nonpositive": int((sub["vol"] <= 0).sum()),
        "iv_above_500pct": int((sub["vol"] > 5.0).sum()),
        "delta_nan": int(sub["delta"].isna().sum()),
        "expirations": int(sub["expiration"].nunique()),
        "strikes": int(sub["strike"].nunique()),
        "query_status": "ok",
    }

coverage_matrix = pd.DataFrame([
    coverage_row(
        ticker, date,
        option_chain[(option_chain["act_symbol"] == ticker) & (option_chain["date"] == date)],
    )
    for ticker, date in pairs
])
by_ticker = {}
for ticker in sorted(date_plan):
    rows = coverage_matrix[coverage_matrix["ticker"] == ticker]
    with_rows = rows[rows["rows"] > 0]
    by_ticker[ticker] = {
        "requested_days": int(len(rows)),
        "days_with_rows": int(len(with_rows)),
        "zero_row_days": int((rows["rows"] == 0).sum()),
        "total_rows": int(rows["rows"].sum()),
        "invalid_quotes": int(rows["invalid_quotes"].sum()),
        "negative_spread": int(rows["negative_spread"].sum()),
        "null_bid": int(rows["null_bid"].sum()),
        "null_ask": int(rows["null_ask"].sum()),
        "iv_nan": int(rows["iv_nan"].sum()),
        "iv_nonpositive": int(rows["iv_nonpositive"].sum()),
        "iv_above_500pct": int(rows["iv_above_500pct"].sum()),
        "delta_nan": int(rows["delta_nan"].sum()),
        "spread_median": float(with_rows["spread_median"].median()),
        "spread_p90": float(with_rows["spread_p90"].median()),
        "spread_max": float(with_rows["spread_max"].max()),
        "first_date_with_rows": str(with_rows["date"].min()) if len(with_rows) else None,
        "last_date_with_rows": str(with_rows["date"].max()) if len(with_rows) else None,
    }
coverage_summary = {
    "scope": "S1/S2 entry dates (t0-14 trading days and t0) for 182 SEC earnings events across 8 tickers",
    "tickers": sorted(date_plan),
    "requested_days": int(len(coverage_matrix)),
    "days_with_rows": int((coverage_matrix["rows"] > 0).sum()),
    "zero_row_days": int((coverage_matrix["rows"] == 0).sum()),
    "total_rows": int(coverage_matrix["rows"].sum()),
    "total_option_rows": int(coverage_matrix["rows"].sum()),
    "missing_raw_files": [],
    "by_ticker": by_ticker,
}
common.write_json_deterministic(coverage_summary, base / "coverage_summary.json")

# 3d) option_chain.csv + coverage_matrix.csv + Manifest via common.write_source_artifacts
common.write_source_artifacts(
    base,
    {"option_chain.csv": option_chain, "coverage_matrix.csv": coverage_matrix},
    source="dolt_options",
    parameters={
        "coverage_scope": "S1/S2 entry dates (t0-14 trading days and t0) for 182 SEC earnings events across 8 tickers",
        "tickers": sorted(date_plan),
        "dates": sorted({d for dates in date_plan.values() for d in dates}),
        "dates_by_ticker": date_plan,
        "query_strategy": "per_act_symbol_date",
        "query_limit": 10000,
        "source": "dolt_options",
        "quote_type": "eod",
        "iv_source": "dolt_vol",
        "provenance": {
            "origin": "DoltHub community repo post-no-preference/options",
            "license": "not_explicitly_documented",
            "redistribution": "not_allowed",
            "intended_use": "internal_research_only",
        },
    },
    extra_files=["coverage_summary.json", "date_plan.json"],
    core_root=Path("."),
)
PY

# 4) Alpaca Basic/Indicative (optional, nur mit vorhandenen ENV/.env-Keys;
#    nicht für die Simulation verwendet) -> artifacts/sources/alpaca_indicative/
PYTHONPATH=src python -m vol_pipeline.sources.alpaca_options_loader \
  --ticker AAPL --start 2024-03-01 --end 2024-03-15 \
  --expiration-date 2024-03-15 --contract-status inactive --timeframe 5Min \
  --include-snapshots --snapshot-time 2026-12-21T00:00:00Z \
  --out-dir artifacts/sources/alpaca_indicative

# 5) Simulation (A39) — quantlib_theory und market_mid, jeweils zwei frische Läufe
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
from vol_pipeline import thesis_rules
from vol_pipeline.thesis_simulation import run_thesis_simulation

rules = thesis_rules.load_rules_checked("config/thesis_rules.yaml")
for out_dir, mode in [
    ("artifacts/thesis/simulation_quantlib", "quantlib_theory"),
    ("artifacts/thesis/simulation_quantlib_repro", "quantlib_theory"),
    ("artifacts/thesis/simulation_market_mid", "market_mid"),
    ("artifacts/thesis/simulation_market_mid_repro", "market_mid"),
]:
    result = run_thesis_simulation(
        out_dir=Path(out_dir),
        run_date="2026-12-21",
        rules=rules,
        sources_dir=Path("artifacts/sources"),
        pricing_mode=mode,
        initial_capital_usd=100_000.0,
        max_extreme_event_loss_pct=1.0,
        core_root=Path("."),
    )
    print(out_dir, result["meta"]["counts"], result["meta"]["exit_status"])
PY
```

Hinweis: Die Merge-Schritte sind deterministisch (feste Sortierung, relative Pfade, keine Wall-Clock-Zeit in Manifesten); die DoltHub-Anfragen in A42 liefen stückweise/parallel mit Retry/Backoff im `DoltClient` und wurden anschließend wie in 3b–3d zusammengeführt. Die Quellen sektorenübergreifend erneut abzurufen ist reproduzierbar, aber nicht Teil der Tests (dort keine Netzaufrufe).

# Quellen & Manifest-Hashes

Alle Quellen-Manifeste sind deterministisch (relative Pfade, SHA-256, Zeilen, Bytes; keine Wall-Clock-Zeit in hash-relevanten Feldern).

| Quelle | Datei | Zeilen | Bytes | SHA-256 der Datei | Manifest-SHA-256 |
| --- | --- | ---: | ---: | --- | --- |
| SEC EDGAR 8-K 2.02 (`sec_edgar_earnings`) | `sec_earnings/earnings_events.csv` | 182 | 17740 | `9b87f17c14c01e9b27d9db15f8832cce4d0135826196a482064e1a6dbea93bdb` | `109c1a20ede469c95be8804d179324c68ed8e6959526ed1dce4e6c87e62ddb9b` |
| Yahoo OHLCV (`yahoo_cboe`) | `yahoo/ohlcv.csv` | 14670 | 1626102 | `ed823db6d42a1350f6696a85a76a209c83ef4302533e85ec83033b549d32eb6c` | `6465c040812e443567256122b1b08a4ab571c7bac87c23dc03695aa81bc9e0e8` |
| CBOE VIX (`yahoo_cboe`) | `yahoo/vix.csv` | 9341 | 849824 | `bf4889135cdce79955c8585b9585c75f93a1a2c63a3f03e5eb58ee7f92817929` | (im Yahoo-Manifest oben) |
| DoltHub Option Chain (`dolt_options`) | `dolt_options/option_chain.csv` | 42176 | 6809799 | `072d41aacb636287ae26ff30b843d6f73556012f570fabc0fdfccc4fd1ff534a` | `5c25a83097c3974d9d8ec6e4b7ee6f62dd657bbd6e1ed31f45eaa4a0f5cef907` |
| DoltHub Coverage-Matrix | `dolt_options/coverage_matrix.csv` | 364 | 24221 | `608cdd07bde5b0eaea6cab8d401cf2b351d957efc2f0282142fb04e71fd0cca9` | (im Dolt-Manifest oben) |
| DoltHub Coverage-Summary | `dolt_options/coverage_summary.json` | — | 4511 | `7ade4efd061bd894368fb28a6144a3670d49678abf3c0f1d227a6cbffde430a0` | (im Dolt-Manifest oben) |
| DoltHub Date-Plan | `dolt_options/date_plan.json` | — | 6678 | `170b34ae01ff21451e3396d0019331c662405052b7f514d1b2186299dbca92cc` | (im Dolt-Manifest oben) |
| Alpaca Indicative (optional) | `alpaca_indicative/contracts.csv` | 154 | 19130 | `55313af0f6ddedddd19169ea48ab23d9157a5928c372699a529f1b3a7feb83f8` | `f1896f9cc02c94483e1c4da8aa8a6a6f945f1088392f464adfb86ffbd60f8b9d` |
| Alpaca Indicative (optional) | `alpaca_indicative/bars.csv` | 5000 | 794290 | `418dd83e27a207bb157450cc6b6881f38b64c44554ff05184426f3f3c34a1c06` | (im Alpaca-Manifest oben) |
| Alpaca Indicative (optional) | `alpaca_indicative/trades.csv` | 5000 | 453281 | `a294305d2994c9932af187b199c0cfb9459f5350473e2bfc40894d2f262d52db` | (im Alpaca-Manifest oben) |
| Alpaca Indicative (optional) | `alpaca_indicative/snapshots.csv` | 100 | 20009 | `02e2305816fe1c6be488d6e08020ec6ed2f3cbf1a147988095f24ccc77061d97` | (im Alpaca-Manifest oben) |

**Eckdaten der Quellen:**

- **SEC 8-K 2.02:** 182 Events, 8 Ticker (`JNJ` 26, `GOOG` 25, `MSFT` 24, `AAPL` 24, `V` 24, `AMZN` 24, `NVDA` 24, `JPM` 11), Sessions `after_market` 144 / `pre_market` 38, Zeitraum `2021-01-26..2026-11-02`; Manifest mit `user_agent_configured=true` (gültiger Kontakt, kein Secret); 30 Archiv-Payloads, 8 Recent-Payloads, 412 Events außerhalb des Fensters verworfen.
- **Yahoo OHLCV:** 10 Ticker (8 Earnings + `SPY, QQQ`), **je 1467 Zeilen** (`2021-01-04..2026-11-04`, unadjustiert, `interval=1d`), insgesamt 14670 Zeilen.
- **CBOE VIX (in `yahoo/vix.csv`):** 9341 Zeilen, `1990-01-02..2026-12-18`, freie Tageshistorie.
- **DoltHub `post-no-preference/options` (EOD):** 42176 Zeilen aus 364 gezielten Ticker-Tag-Abfragen (Entry-Date-Scope: t0-14 Handelstage und t0 je Event); 285 Tage mit Zeilen, **79 Nullzeilen-Tage**, `missing_raw_files=[]`; Provenienz: Community-Repo, Lizenz nicht explizit dokumentiert → **nur interne Forschung, keine Redistribution**.
- **Alpaca Basic/Indicative (optional, nicht für die Simulation genutzt):** `feed=indicative`, Zeitraum `2024-03-01..2024-03-15`, `AAPL` Verfall `2024-03-15`, `snapshot_time=2026-12-21T00:00:00Z`; Contracts 154, Bars 5000, Trades 5000, Snapshots 100; keine Secret-Ausgaben.

# Coverage & Lücken (DoltHub EOD, Entry-Date-Scope)

Der Scope umfasst ausschließlich die Entry-Datumsfenster der 182 Earnings-Events (t0-14 Handelstage und t0): **364 angefragte Ticker-Tag-Paare**, davon **285 Tage mit Zeilen** und **79 Nullzeilen-Tage** (`zero_rows`). Die vollständige Matrix je Ticker/Tag steht in `artifacts/sources/dolt_options/coverage_matrix.csv`, die Summen in `coverage_summary.json`, der Abfrageplan in `date_plan.json`.

| Ticker | angefragt | Tage mit Zeilen | Nullzeilen-Tage | Zeilen | Spread-Median | Spread-P90 | Spread-Max | erster Tag | letzter Tag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| AAPL | 48 | 41 | 7 | 5860 | 0.0565 | 0.5455 | 2.0 | 2021-04-09 | 2026-11-03 |
| AMZN | 48 | 45 | 3 | 6612 | 0.0529 | 0.2737 | 2.0 | 2021-01-13 | 2026-10-30 |
| GOOG | 50 | 43 | 7 | 6236 | 0.0900 | 0.9137 | 2.0 | 2021-01-13 | 2026-10-29 |
| JNJ | 52 | 27 | 25 | 3560 | 0.1650 | 2.0000 | 2.0 | 2021-06-30 | 2026-10-13 |
| JPM | 22 | 22 | 0 | 3382 | 0.1017 | 1.6371 | 2.0 | 2024-03-22 | 2026-10-13 |
| MSFT | 48 | 39 | 9 | 6140 | 0.0784 | 0.7417 | 2.0 | 2021-01-06 | 2026-10-29 |
| NVDA | 48 | 28 | 20 | 4146 | 0.0341 | 0.1100 | 2.0 | 2021-05-07 | 2026-08-27 |
| V | 48 | 40 | 8 | 6240 | 0.1082 | 1.9151 | 2.0 | 2021-01-08 | 2026-10-28 |
| **Summe** | **364** | **285** | **79** | **42176** | — | — | — | — | — |

**Qualität der Zeilen:** 4 ungültige Quotes und 4 negative Spreads (jeweils AAPL 2, MSFT 2), 22 nichtpositive IVs (`iv_nonpositive`, alle bei JPM), 0 fehlende Bid/Ask (`null_bid`/`null_ask` 0), 0 `iv_nan`, 0 `iv_above_500pct`, 0 `delta_nan` — IV und Delta sind also bis auf die genannten 22 nichtpositiven IV-Werte vollständig. Die Spreads sind teils weit (P90 bis 2.0 relativer Spread, besonders JNJ/V/JPM), was die Mid-Fill-Annahme zusätzlich einschränkt. **79 Tage liefern 0 Zeilen** — die Quote-Abdeckung ist lückenhaft und nicht gleichmäßig über Ticker/Zeiträume verteilt (z. B. JNJ 25/52, NVDA 20/48, JPM 0/22).

# Simulationsläufe (strikte Trennung)

Beide Läufe nutzen dieselben Quellen, Regeln und `run_date`; `exit_status` ist jeweils `0`. Die Preise sind **Modellpreise** bzw. **EOD-Mid-Quotes**, keine echten Fills. Die Artefakte liegen unter `vol_pipeline_standalone/artifacts/thesis/<lauf>/` (gitignored).

## Lauf `quantlib_theory` (Modellpreise, Default)

- **Artefaktordner:** `artifacts/thesis/simulation_quantlib/` (Wiederholungslauf `simulation_quantlib_repro/`)
- **Pricing-Modus:** `quantlib_theory`, Engine `quantlib_black_scholes_merton_analytic`, QuantLib `1.44.1`; alle Trades `fill_is_theoretical=true`.
- **Counts:** `events=182`, `candidates=1057`, `trades=210`, `blocked_entries=847`, `skipped=1064`.
- **Skipped-Gründe:** `short_premium_stress_gate=217`, `portfolio_gate=847` (alle Aktionen `blocked`).
- **Quellen-Mix der Trades:** `quantlib_theory=210` (kein `dolt_options`, kein `alpaca_indicative`).
- **Portfolio:** Start `100000.00` USD, Ende `94655.73` USD, Return **−5.34 %**, Max Drawdown **11.13 %**, Win-Rate **40.95 %**, Halt-Block `false`.
- **Summary ALL:** `net_pnl_usd=-5344.27`, `gross_pnl_usd=-2519.37`, `fees_usd=2824.90`, `slippage_usd=2308.51`.
- **Trade-Splits:** Explore 185, Validation 21, Test 4.
- **Regime:** `high_vol` 105, `low_vol` 105.
- **Exit-Gründe:** `iv_time_stop` 104, `underlying_stop` 48, `time_exit` 32, `target` 26.
- **Pricing-Quellen:** Entry und Exit jeweils `quantlib_theory` (210/210).

### Artefakt-Hashes `simulation_quantlib`

Manifest `thesis_manifest.json`: SHA-256 `c5ba5c3414fc3ceef5a4de844f546b472933ed8af5fe93b27150e274a0d40b29`.

| Artefakt | Bytes | SHA-256 |
| --- | ---: | --- |
| `thesis_trades.csv` | 597519 | `43bc1114bd9fa2e0af4ddd6c3daed70f0882e83a8c1d41aa1585fd7d2b7f87a4` |
| `thesis_trades.json` | 987143 | `824cb6b8e26ac0e7712f91e798a25397d0d0a1b381876360d97362dc464a4cec` |
| `thesis_summary.csv` | 1707 | `420aa13ef8451deb3e051fe33b4ac26ee5b53acfa7720e0d07e08a4d860a0ee1` |
| `thesis_portfolio_path.csv` | 183741 | `70756fa87fde9790716f59f68531ca95c6f8e6a7d5c5305966fa94a3e4e91ab5` |
| `thesis_report.md` | 233035 | `b81604cd3f0590fd397d05f37535d3cc6a125cfadc36c7814c7a32ce69792214` |
| `thesis_meta.json` | 701217 | `88ac486b077ed8ee995a53a052ba177929b1d2cb74f917bb4cd6a80b1bca516f` |
| `thesis_equity.png` | 121205 | `30a5c6f2d66a00565a18577bb70db32cae9ea0813eed4986968c6204a8996c01` |
| `thesis_drawdown.png` | 106743 | `ffe85619f6f62a68446e9a296c526ee2911ad8324507060e894c629cff7b123d` |
| `thesis_exit_reasons.png` | 65992 | `8577683a23238765da876b9eb06960b1e5245170c524ced6c9f88d79faf1ac33` |
| `thesis_fees_vs_gross.png` | 128330 | `e19a8db2eacaa92ad47e973c74f94a13168dee66648061f04c0bf7786fb83546` |

## Lauf `market_mid` (Marktquotes, Gegenprobe)

- **Artefaktordner:** `artifacts/thesis/simulation_market_mid/` (Wiederholungslauf `simulation_market_mid_repro/`)
- **Pricing-Modus:** `market_mid`; **alle 87 Trades** haben Entry `pricing_source=dolt_options` und Entry-Legs `quote_source=dolt_options` (Entry-/Struktur-Fill also `structure.fill_is_theoretical=False`; fehlende Quotes werden als `skipped` geführt); Exit-Bewertung fällt laut A39 auf `quantlib_theory` zurück (`exit_pricing_source=quantlib_theory` für alle 87 Trades, Exit-Legs `exit_quote_source=quantlib_theory`, `exit_mark.fill_is_theoretical=True`), weil Tagesquotes außerhalb der Entry-Dates fehlen. Das Trade-Journal-Feld `fill_is_theoretical` ist konservativ das OR aus Entry- und Exit-Fill (`structure.fill_is_theoretical or exit_mark.fill_is_theoretical`) und daher bei allen 87 Trades `true`; der Entry-Fill bleibt eine Marktquote (keine stille Vermischung).
- **Counts:** `events=182`, `candidates=701`, `trades=87`, `blocked_entries=614`, `skipped=1187`.
- **Skipped-Gründe:** `market_mid_requires_quotes=271`, `short_premium_stress_gate=253`, `structure_error: no expiry within configured DTE range for S2=48`, `structure_error: quote missing usable IV=1`, `portfolio_gate=614` (Aktionen `skipped=320`, `blocked=867`).
- **Quellen-Mix der Trades:** `dolt_options=87` (Entry: `pricing_source=dolt_options`, Entry-Legs `quote_source=dolt_options`), `quantlib_theory=0` (kein Entry-Mix); Exit-Quellen `quantlib_theory=87` (`exit_pricing_source=quantlib_theory`, dokumentierter Fallback); Trade-`fill_is_theoretical=true` für alle 87 (OR-Semantik).
- **Portfolio:** Start `100000.00` USD, Ende `90013.29` USD, Return **−9.99 %**, Max Drawdown **10.03 %**, Win-Rate **28.74 %**, Halt-Block `false`.
- **Summary ALL:** `net_pnl_usd=-9986.71`, `gross_pnl_usd=-9418.61`, `fees_usd=568.10`, `slippage_usd=4227.84`.
- **Trade-Splits:** Explore 81, Validation 6, Test 0.
- **Regime:** `high_vol` 28, `low_vol` 59.
- **Exit-Gründe:** `iv_time_stop` 45, `time_exit` 21, `underlying_stop` 15, `target` 6.

### Artefakt-Hashes `simulation_market_mid`

Manifest `thesis_manifest.json`: SHA-256 `df90f2bc90960f444337ee1e4182a21c25ae0d1e880108e731e53f8f0b7c3dda`.

| Artefakt | Bytes | SHA-256 |
| --- | ---: | --- |
| `thesis_trades.csv` | 246266 | `fb944d2139ccbceaf2e06dc14db40307c3634dd631d6574e3cc15b7e19c6c3d6` |
| `thesis_trades.json` | 405315 | `cccc58a2cfe4815df089225175080bbd05567f6143e9fe3248fb98659c82534b` |
| `thesis_summary.csv` | 1189 | `c5af25deb8754bcad676e6a6fd9ff0b364dd5823e62d6b40605dfbef7b3a65b7` |
| `thesis_portfolio_path.csv` | 115066 | `73e61d558218bd02b11ad34aa9bda4e9c5485d56207be3ebb31bc335301bed72` |
| `thesis_report.md` | 202287 | `0d884177ccb25b756b4b5e9198efa5a403cc607c2f0afb76c45a77004c08a6b0` |
| `thesis_meta.json` | 528667 | `e0c88b617ee00374d3d75734f192ede4d3ebc27c98b0485ca1ff018c37e5d835` |
| `thesis_equity.png` | 98784 | `1805fd98c6a600467a8167413a642d7a104ddee890386cc96922491fbe3c23b7` |
| `thesis_drawdown.png` | 84592 | `5ab81eacc47d685ea3d57e84f06a13203594da8806a594069c1f7567cc8b56b5` |
| `thesis_exit_reasons.png` | 62297 | `002d3bf8d5ff399646bc148d37327c8616ae63a4b5cc7a50ee3733eb2240f214` |
| `thesis_fees_vs_gross.png` | 125848 | `f54df36c7d223dd6da6cb18702da5ab91499275e2e454bf17f816c1ef363808d` |

## Eingabe-Hashes der Simulation

Beide Läufe weisen in `thesis_meta.json` dieselben `input_hashes` aus (Hash der ingestierten DataFrames, unabhängig von den Datei-SHA-256 oben):

| Eingabe | SHA-256 |
| --- | --- |
| `earnings` | `5b49ff96daaa134118ac3c440fc63228cdb75c3fe3ff2a3734197cb9eaee3327` |
| `ohlcv` | `4f614ae0da874ad559bd3bfeabbb3d82e957863fe61e609432c14986e1869110` |
| `option_chain` | `a5f28f6e74feccc04dd8b1c13fed6ffb63abfae56a405b86b086f323d8c9fe48` |
| `vix` | `136ef5f1941f557951f001efdee465556cb7174d2b58948729a31d6f3cc2da15` |

# Determinismus-Nachweis

Für jeden Modus wurde ein zweiter Lauf in ein frisches, leeres Zielverzeichnis ausgeführt (`simulation_quantlib_repro`, `simulation_market_mid_repro`):

- **Textartefakte byte-identisch:** `thesis_trades.csv`, `thesis_trades.json`, `thesis_summary.csv`, `thesis_portfolio_path.csv`, `thesis_report.md`, `thesis_meta.json`, `thesis_manifest.json` stimmen je Modus byte-genau überein.
- **PNGs byte-identisch:** alle vier 300-DPI-PNGs je Modus sind byte-identisch.
- **Manifest-Hashes identisch:** `quantlib_theory` `c5ba5c34…d40b29`, `market_mid` `df90f2bc…f0b7c3dda` (vollständige Werte siehe oben) — auch die Artefakt-Hash-Listen sind deckungsgleich.
- Keine Wall-Clock-Zeitstempel, keine absoluten Pfade in Artefakten/Manifesten; Manifeste führen nur relative Pfade und enthalten keinen Selbst-Hash.

# Datenlimitationen

- **EOD statt Intraday:** DoltHub liefert Tagesend-Optionen ohne Intraday, Open Interest, Volumen oder Last; Mid-Fills sind nicht garantiert. Entry- und Exit-Bewertung auf EOD-Basis bilden keine tatsächliche Orderausführung ab.
- **Indicative ≠ OPRA:** Alpaca Basic/Indicative ist kein OPRA-Feed (15 Minuten verzögert, keine Greeks in Snapshots, `feed` nur bei Snapshots) und wurde in A42 nur als optionale Gegenprobe gelaufen, **nicht** für die Simulation verwendet.
- **Proxy ≠ IV:** Der kausale Realized-Vol-/Gap-Proxy ist ausdrücklich keine implizite Volatilität (`proxy_not_iv`); historische echte IV-Reihen mit Skew/Term Structure fehlen über weite Teile des Fensters. Die Simulation nutzt Flat-IV-/Tages-IV-Näherungen, wo echte Ketten fehlen.
- **Modellpreis ≠ Fill:** `quantlib_theory` sind Black-Scholes-Merton-Modellpreise aus der Tages-IV (Median der Tagesquotes, sonst VIX/100, sonst `0.30`) — ausdrücklich **keine echten Fills** (`fill_is_theoretical=true`, `feed_quality=theoretical_model`). Auch `market_mid` ist eine Mid-Annahme mit Slippage-Aufschlag, kein garantierter Fill.
- **DoltHub-Provenienz & keine Redistribution:** `post-no-preference/options` ist ein Community-Repo mit nicht explizit dokumentierter Lizenz/ToS → **nur interne Forschung, keine Redistribution** der Rohdaten. Die Rohdaten bleiben gitignored unter `artifacts/`.
- **Entry-Date-basierte Quote-Abdeckung:** DoltHub wurde gezielt für die Entry-Datumsfenster (t0-14 Handelstage und t0) abgefragt, nicht für alle Handelstage zwischen Entry und Exit. Deshalb fehlen Tagesquotes für die Exit-Bewertung; `market_mid` fällt dort auf `quantlib_theory` zurück (`exit_pricing_source=quantlib_theory`). 79 von 364 Tagen liefern 0 Zeilen, JNJ/NVDA besonders lückenhaft; EOD-Spreads sind teils sehr weit (P90 bis 2.0).
- **IV-/Greeks-Qualität:** 4 ungültige Quotes/negative Spreads, 22 nichtpositive IVs (JPM); IV/Delta sonst vollständig. Eine lückenlose historische IV-Oberfläche ist mit den freien Quellen nicht gegeben.
- **Keine Profitabilitätsbehauptung:** Beide Läufe sind netto negativ (`quantlib_theory` −5344.27 USD / −5.34 %, `market_mid` −9986.71 USD / −9.99 %). Die Stichproben (210 bzw. 87 Trades; Test nur 4 bzw. 0 Trades) sind klein und erlauben keine Erfolgsaussage. Der Lauf ist Grundlage für die Evidenzprüfung, nicht deren Ergebnis; eine Promotion-Empfehlung ist nicht abgeleitet.

# Bugfixes in A42 (testgedeckt)

Bei der Arbeit mit realen Daten wurden drei Fehler in bestehenden A36–A39-Modulen minimal und testgedeckt behoben (keine Regel-/Engine-Änderung):

1. **`dolt_options_loader.main()` erzeugte keinen Getter → CLI-Exit 10.** Die CLI rief `run_dolt_options_loader` ohne `getter` auf; der Loader verlangt einen expliziten Getter. Fix: `getter=_default_getter_factory(args.timeout)` in `main()`; Regressionstest in `tests/test_thesis_data_sources.py` (fokussiert **22 passed**).
2. **VIX-Ladepfad im Event-Study-Loader:** `thesis_event_study.load_event_study_sources` las VIX nur aus `cboe_vix/vix.csv`, während der A37-Yahoo-Loader nach `yahoo/vix.csv` schreibt. Fix: Fallback auf `yahoo/vix.csv`, `cboe_vix/vix.csv` bleibt vorrangig; Fehlermeldung nennt den tatsächlich gelesenen Pfad. Regressionstest in `tests/test_thesis_event_study.py` (fokussiert **44 passed**).
3. **`thesis_simulation._simulate_one` gab frühe Skip-/Block-Notizen an falscher Tupelposition zurück:** Dadurch verloren `skipped`/Report Einträge (u. a. `market_mid_requires_quotes`, `short_premium_stress_gate`). Fix: Tupel-Reihenfolge korrigiert und drei frühe 2-Tupel-Rückgaben auf 3 Tupel erweitert; Regressionstests in `tests/test_thesis_pricing_journal_stress.py` (fokussiert **21 passed**).

Zusätzlich deckt die neue Vertrags-Testdatei `tests/test_thesis_real_run_contract.py` die Testfälle **T42.1–T42.12** ab (Quellen-/Regel-Hashes, Secret-Scan, Artefaktvollständigkeit/Meta, Byte-Identität, `market_mid`-Trennung/`skipped`, Schutzpfade/OKF-Doku). Die fokussierten A42-bezogenen Läufe sind grün; die Artefakt-Checks werden in einem frischen Checkout ohne `artifacts/` sauber übersprungen.

# Abgrenzung & Schutzpfade

- Keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; `config/thesis_rules.yaml` und `config/data_sources.yaml` byte-identisch.
- Keine neuen Abhängigkeiten außer dem bereits gepinnten `QuantLib==1.44.1`; keine neuen Strategien/Parameter; keine Live-Orders.
- `artifacts/` bleibt gitignored; keine Secrets, Tokens oder Key-Werte in Quellen, Artefakten oder Dokumentation (SEC-User-Agent enthält nur einen Kontakt, Alpaca-Keys ausschließlich aus ENV/`.env`).
- Offen bleiben Review/Tester und die Abnahme durch die Projektleitung.

# Verweise

- Aufgabe: [A42](/aufgaben/a42-thesis-simulationslauf-reale-daten.md)
- Vorgänger: [A37](/aufgaben/a37-thesis-datenfundament-machbarkeit.md), [A38](/aufgaben/a38-iv-event-study-regeldefinition.md), [A39](/aufgaben/a39-optionsstruktur-journal-risikosimulation.md), [A40](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
- Betriebsdokus: [THESIS_DATA_SOURCES.md](../../vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md), [THESIS_SIMULATION.md](../../vol_pipeline_standalone/docs/THESIS_SIMULATION.md), [THESIS_EVIDENCE.md](../../vol_pipeline_standalone/docs/THESIS_EVIDENCE.md)
- Quellenübersicht: [Datenquellen-Katalog](/projekt/datenquellen-katalog.md)
- Feature: [F32](/features/f32-thesis-simulationslauf-reale-daten.md)
