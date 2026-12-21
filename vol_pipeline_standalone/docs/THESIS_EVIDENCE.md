# Evidenz-Gate, Statistik & Abschlussbericht (A40)

Dieses Dokument beschreibt das deterministische Evidenz-Gate (`thesis_evidence.py`)
und den Abschlussbericht (`thesis_final_report.py`) der Thesis-Linie in
`vol_pipeline_standalone`. Es baut auf **A37** (Datenfundament/Machbarkeit), **A38**
(Event-Study und eingefrorene Regeln) und **A39** (Journal, Simulation, Stress) auf.

## Überblick

| Modul (`src/vol_pipeline/…`) | Zweck |
| --- | --- |
| `thesis_evidence.py` | Kennzahlen, Bootstrap-95%-CI, Vorzeichen-/Permutationstest, Holm-/Benjamini-Hochberg-Korrektur, Stichproben-Gate, Stabilitätsmatrix (Ticker/Quartal/Regime), Single-Ticker-Bias, strikte Split-/OOT-Trennung; alles deterministisch mit Seed |
| `thesis_final_report.py` | Urteilslogik je These-Element (1–4) und Strategie (S1/S2), Abschlussbericht `final_report.md`, `final_summary.csv`, `final_manifest.json` und fünf 300-DPI-Grafiken |

Es werden **keine** neuen Abhängigkeiten eingeführt (nur `numpy`, `pandas`,
`matplotlib`). Tests rufen kein Netz auf und schreiben ausschließlich nach `tmp_path`.

## Aufruf

Alle Argumente sind Keyword-Argumente; `rules`/`trades`/`events`/`meta` können direkt
als `DataFrame`/`dict` oder über Pfade geladen werden:

```python
from pathlib import Path

from vol_pipeline import thesis_rules
from vol_pipeline.thesis_final_report import run_thesis_final_report

rules = thesis_rules.load_rules_checked("config/thesis_rules.yaml")
result = run_thesis_final_report(
    out_dir=Path("artifacts/thesis"),
    run_date="2026-12-21",                 # Lauf-Kennung, kein Wall-Clock-Zeitstempel
    rules=rules,
    expected_rules_hash=None,              # optionaler Pre-Registration-Gate
    trades_path=Path("artifacts/thesis/thesis_trades.json"),
    events_path=Path("artifacts/thesis/event_study_events.csv"),
    meta_path=Path("artifacts/thesis/thesis_meta.json"),
    seed=20261221,
    n_bootstrap=2000,
    n_permutations=2000,
    core_root=Path("."),
)
```

Alternativ als CLI (Exit-Codes `0,1,10,11,12`):

```bash
cd vol_pipeline_standalone
PYTHONPATH=src python -m vol_pipeline.thesis_final_report \
  --trades artifacts/thesis/thesis_trades.json \
  --events artifacts/thesis/event_study_events.csv \
  --meta artifacts/thesis/thesis_meta.json \
  --out-dir artifacts/thesis \
  --run-date 2026-12-21 \
  --seed 20261221
```

- **Exit `0`:** Erfolg; Artefakte geschrieben.
- **Exit `1`:** ungültige Argumente/Regel-Hash-Widerspruch (`pre_registration_hash`).
- **Exit `10`:** Eingabedatei fehlt/nicht lesbar.
- **Exit `11`:** Datenfehler (z. B. leere/ungültige Trades, unbekannter Split,
  `evidence_tag`/`is_oot_ticker` widerspricht den Regeln).
- **Exit `12`:** geschütztes Zielverzeichnis (`raw_data/**`, `prepared_data/**`,
  `runs/**`, `production_models/**`, `rl_trader/reports/**` o. ä.).

### Eingaben

- **`trades` (Pflicht, A39-Journal-Ausschnitt):** benötigt `strategy`, `split`, `ticker`,
  `realized_net_pnl_usd`; optional/fachlich genutzt `earnings_date`, `entry_date`,
  `exit_date`, `evidence_tag`, `regime_tag`, `quarter`, `is_oot_ticker`, `exit_reason`,
  `gross_pnl_usd`, `fees_usd`, `slippage_usd`, `contracts`, `capital_usd`,
  `risk_per_contract_usd`, `pricing_source`.
- **`events` (optional, A38-Event-Study-Events):** `event_id`, `ticker`, `split`,
  `is_oot_ticker`, `evidence_level` (`market_iv`/`proxy_not_iv`/`theoretical_model`/
  `missing`), `ramp_rel`, `crush_pct`; optional `event_date`, `quarter`, `regime`,
  `iv_source`. Fehlen Events, wird These-Element 1 als `nicht prüfbar (Datenlage)`
  ausgewiesen.
- **`meta` (optional, A39-`thesis_meta.json`):** `stress.max_extreme_event_loss_pct`,
  `stress.structures[*].{max_loss_pct, allowed_contracts, entered_contracts}` und
  `portfolio.max_drawdown_pct` für These-Element 4.
- **`rules`:** Standard `config/thesis_rules.yaml`; der SHA-256-Pre-Registration-Hash
  (ohne `metadata`) wird berechnet und im Manifest geführt. `expected_rules_hash`
  erzwingt den A38-Gate-Check fail-closed.

## Split- und OOT-Schutz

- Splits werden gegen `explore`, `validation`, `test` validiert; unbekannte Splits
  sind ein Datenfehler (`EvidenceError(11)`).
- `evidence_tag` wird aus dem Split abgeleitet (`explore` → `exploration`,
  `validation`/`test` → `confirmation`) und bei Widerspruch abgelehnt.
- OOT-Ticker (`AAPL, AMZN` aus `thesis_rules.oot_tickers`) werden anhand der Regeln
  geprüft; ein widersprüchliches `is_oot_ticker` wird abgelehnt.
- Die primäre Bestätigungsstichprobe nutzt ausschließlich `validation`+`test` **ohne**
  OOT-Holdout. Exploration dient nur dem Tuning und geht nie in ein Urteil ein.
  Der OOT-Holdout wird separat als Tabelle ausgewiesen.
- `assert_tuning_scope(splits, is_oot)` verbietet Tuning auf `test` oder OOT
  fail-closed.

## Statistik

- **Kennzahlen (`compute_trade_metrics`):** kostenbereinigter Erwartungswert (mean,
  median, Summe), Trefferquote, Payoff-Ratio (Ø Gewinn / |Ø Verlust|), Max Drawdown
  aus dem kumulierten Netto-Pfad, KO-/Stop-Raten (`underlying_stop` + `risk_halt`),
  IV-Zeit-Stopp-/Target-/Time-Exit-/Earnings-Exit-/Risk-Halt-Raten sowie Gebühren- und
  Slippage-Anteile und Kostenanteil am Bruttoergebnis.
- **Bootstrap-95%-CI (`bootstrap_ci`):** Percentile-Bootstrap des Mittelwerts mit
  `numpy.random.default_rng(seed)`; feste Sortierung der Eingaben, deterministisch.
- **Vorzeichen-/Permutationstest:** exakter zweiseitiger Vorzeichentest (`sign_test`)
  und zweiseitiger Vorzeichen-Permutationstest des Mittelwerts (`permutation_test`),
  deterministisch mit Seed.
- **Multiple Testing (`multiple_testing_correction`):** Holm-Bonferroni (Standard)
  oder Benjamini-Hochberg; monotone Adjustierung, `rejected` bei `p_adj <= alpha`.
  Im Bericht werden `p_roh`, `p_adj` und das Verfahren ausgewiesen; Urteile mit
  statistischer Evidenz werden gegen `p_adj <= alpha` geprüft.
- **Stabilität (`stability_matrix`):** je Ticker, Quartal (`YYYY-Qn`) und Regime
  Anzahl, Mittelwert, Median, Trefferquote und Summe.
- **Single-Ticker-Bias (`detect_single_ticker_bias`):** positiver Befund nur aus einem
  Ticker oder einem Quartal → `single_ticker_bias` bzw. `single_episode_bias`; das
  Urteil lautet dann `widerlegt` mit `reason_code: single_ticker_bias` (nicht robust).

## Stichproben-Gate

- Mindestens **100 Earnings-Events** gesamt (aus `events.event_id`; ohne Events aus
  eindeutigen `(ticker, earnings_date)` der Trades).
- Mindestens **30 Trades je Strategie und Split** (`S1`, `S2`, jeweils `explore`,
  `validation`, `test`; Standardwerte `MIN_EARNINGS_EVENTS=100`,
  `MIN_TRADES_PER_STRATEGY_SPLIT=30`, per Argument überschreibbar).
- Unterschreitung führt fail-closed zu `nicht prüfbar (Datenlage)` mit
  `reason_code: insufficient_sample` und den konkreten Fehlschlägen; es gibt kein
  „bestanden“ auf kleiner Stichprobe.

## Urteilslogik (je These-Element und Strategie)

Urteile sind ausschließlich `gestützt`, `widerlegt` oder `nicht prüfbar (Datenlage)`;
jedes Urteil enthält Begründung, `reason_code`, Konfidenz (`hoch`/`mittel`/`niedrig`),
Datenbasis, Stichprobe, Split, Kosten, Datenlimitation, Quellenreferenzen und
`single_ticker_bias`.

1. **Systematische Volatilitätsmuster:** basiert auf `events` mit
   `evidence_level == market_iv` in der Bestätigungsstichprobe (ohne OOT). S1 prüft
   `ramp_rel` (Pre-Earnings-Ramp), S2 prüft `crush_pct` (Post-Earnings-Crush) mit
   Bootstrap-CI/Permutationstest; `gestützt` nur bei positivem CI unterhalb `p_adj`.
   Ohne Markt-IV-Historie und nur mit `proxy_not_iv` → `nicht prüfbar (Datenlage)`,
   `reason_code: proxy_only_no_market_iv` und der Limitation „nicht historisch prüfbar
   mit freien Quellen“.
2. **Prozessdisziplin & LLN:** Mindeststichprobe erfüllt, kein Single-Ticker-/Episode-
   Bias, max Risiko je Trade `<= 1 %` (`risk_per_contract_usd * contracts /
   capital_usd`), mindestens zwei Ticker und zwei Quartale in der Bestätigung.
3. **Empirische Quantifizierung & Ausstieg:** Mindeststichprobe erfüllt, kein
   Single-Ticker-Bias; `gestützt` nur bei positivem kostenbereinigtem Erwartungswert,
   Bootstrap-CI unterhalb `> 0` und `p_adj <= alpha`; sonst `widerlegt` mit
   nachvollziehbarem `reason_code`.
4. **Kontrolliertes Risiko/Stresstesting:** Mindeststichprobe erfüllt; prüft
   `stress.max_extreme_event_loss_pct <= 1 %`, `max_loss_pct <= 1 %` je Struktur,
   `allowed_contracts >= 1`, `entered_contracts <= allowed_contracts`, max Risiko je
   Trade `<= 1 %` und Drawdown `<= 12 %` (Halt-Zone). Verletzung → `widerlegt`
   (`risk_cap_breach`); fehlende Stress-/Risikodaten → `nicht prüfbar (Datenlage)`.

**Keine Promotion:** Der Bericht enthält keine Promotion-Empfehlung; keine Änderung an
Produktionsmodellen oder Alt-Runs. Jede Promotion setzt eine ausdrückliche menschliche
Freigabe voraus.

## Datenlimitationen (explizit in jedem Bericht)

- DoltHub-Optionsdaten: EOD-Community-Daten, keine Intraday-/OPRA-Fills, Provenienz/
  Lizenz ungeklärt → nur interne Forschung, keine Redistribution.
- Alpaca-Indicative ab 2024-02-01: kein OPRA-Feed, 15-Minuten-Verzögerung, kleinere
  Stichprobe → als Gegenprobe separat.
- Proxy (`proxy_not_iv`) ist keine echte IV; ohne echte IV-Historie ist Element 1 ggf.
  „nicht historisch prüfbar mit freien Quellen“.
- QuantLib-Theoriepreise (`quantlib_theory`) sind Flat-IV-Modellpreise, keine Fills.
- `< 1 %`-Cap und Circuit Breaker sind Modell-/Simulationsannahmen.

## Ausgaben

`run_thesis_final_report` schreibt deterministisch in `out_dir`:

| Artefakt | Inhalt |
| --- | --- |
| `final_summary.csv` | eine Zeile je These-Element × Strategie (8 Zeilen bei S1/S2) mit Urteil, Begründung, Konfidenz, Stichproben-/Splitzahlen, Kennzahlen, CI, p-Werten, Kostenanteilen, `single_ticker_bias`, Limitierungen |
| `final_report.md` | Abschlussbericht mit Kurzurteil, explizitem Urteil je Element/Strategie (Datenbasis, Stichprobe, Split, Kosten, Statistik, Datenlimitation, Quellen), Stabilitätsmatrix, OOT-Holdout, A37-Datenlimitationen, Evidenz-vs-Vermutung, Keine-Promotion-Hinweis, Reproduktionskommandos, offenen Datenlücken, berührten/geschützten Pfaden und Quellen-/Manifest-Hashes |
| `final_equity.png` | Equity/Netto nach Kosten (kumuliert) |
| `final_drawdown.png` | Drawdown-Pfad |
| `final_exit_reasons.png` | Exit-Gründe |
| `final_iv_proxy_curves.png` | IV-/Proxy-Kurven (Ramp je Quartal, `market_iv` getrennt von `proxy_not_iv`) |
| `final_coverage.png` | Coverage: Trades je Split und Strategie |
| `final_manifest.json` | SHA-256/Byte-Größen aller Artefakte (ohne Selbst-Hash), Parameter (`run_date`, `seed`, `n_bootstrap`, `n_permutations`, `alpha`, Holm, Mindeststichproben), `rules_pre_registration_hash`, `tool_version`, `input_hashes`, Urteilsübersicht, Stichproben-Gate, Liste geschützter unveränderter Pfade |

Alle PNGs werden mit Matplotlib `Figure(..., dpi=300)` und
`metadata={"Software": "vol_pipeline_standalone"}` ohne Wall-Clock-Zeit und ohne
absolute Pfade erzeugt. Textartefakte werden von Secrets und absoluten Pfaden bereinigt.

## Determinismus

- Keine Wall-Clock-Zeit, keine absoluten Pfade in Artefakten; `run_date` ist eine
  übergebene Lauf-Kennung.
- Feste Sortierung der Trades/Events/Stabilitätszeilen und fester Seed für Bootstrap/
  Permutation; JSON kanonisch (`sort_keys=True`, `indent=2`, `allow_nan=False`) mit
  abschließendem `\n`; CSV UTF-8/LF/feste Spaltenfolge.
- Der Test `test_final_report_artifacts_byte_identical_manifest_and_pngs` belegt über
  zwei getrennte Zielverzeichnisse byte-identische `final_summary.csv`,
  `final_report.md`, `final_manifest.json` und alle PNGs sowie passende SHA-256-Hashes.

## Tests

```bash
cd /content/prepareTraining/vol_pipeline_standalone

# fokussiert (A40, ohne Netz, synthetische Fixtures in tmp_path)
python -m pytest -q tests/test_thesis_evidence.py

# Gesamtsuite
python -m pytest -q
```
