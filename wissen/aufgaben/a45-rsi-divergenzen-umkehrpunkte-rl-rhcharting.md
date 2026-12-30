---
type: Task
title: 'A45: RSI-Divergenzen als Umkehrpunkte – Relevanzprüfung, RL-Training & RHCharting-Export'
description: 'Auf allen 33 Rohdaten-CSVs (11 Ticker × 5Min/15Min/1Hour) die Relevanz von RSI-Divergenzen als Umkehrpunkte statistisch prüfen und per RL-Training ein neues, RHCharting-exportfähiges Modell mit einstellbaren Divergenz-Parametern trainieren.'
task_status: abgeschlossen
phase: 7
priority: hoch
assigned_to: coder
owner: ai
aktuell: ""
freigabe: true
---

# Ziel

Empirisch klären, ob **RSI-Divergenzen** (Preis macht tieferes Tief / höheres Hoch, RSI nicht) relevante Umkehrpunkte markieren, und daraus ein **neues, RHCharting-exportfähiges Modell** trainieren:

1. **Statistische Relevanz (Stufe 1):** Auf allen 33 CSVs in `raw_data/` (11 Ticker × 5Min/15Min/1Hour) prüfen, ob bullische/bärische RSI-Divergenzen gehäuft an tatsächlichen Wendepunkten auftreten (Trefferquote vs. Basisrate, Lift, pro Ticker/Timeframe und gepoolt).
2. **RL-Training & Parameter-Suche (Stufe 2):** In einer isolierten Experimentmappe auf Basis von `rl_trader/` (eigene `exp_id`, Snapshot, kein Overwrite) ein RL-Experiment mit/ohne Divergenz-Features trainieren und die besten Divergenz-Parameter suchen; Auswahl nur auf Validation, Test/OOT nur zur Bewertung.
3. **RHCharting-Export (Stufe 3):** Das Sieger-Modell als **RHCharting Model Package v1** (Manifest, Runtime-Adapter, Smoke-Referenz, Validator/E2E nach `docs/rhcharting-model-package-v1.md`, Werkzeuge aus A43/A44) paketieren, sodass es nach RHCharting exportiert werden kann.

**Grundsätze:** Divergenz-Berechnung strikt kausal (kein Lookahead). Parameter (RSI-Periode, Lookback, Mindestabstand der Extrema, Regular/Hidden, Toleranz/Schwelle) sind einstellbar und werden per RL-Training bzw. parameterisierter Suche optimiert. Ein **negatives Ergebnis ist ein valides Ergebnis** – keine Profitabilitätsbehauptung ohne Nachweis.

# Akzeptanzkriterien

- **Datenbasis alle 33 CSVs:** Alle 11 Ticker × 3 Timeframes (5Min/15Min/1Hour) aus `raw_data/` werden verarbeitet; Daten bleiben gitignored und unverändert. RSI wird aus Close für die jeweils eingestellte Periode berechnet (nicht nur die mitgelieferte `RSI(21)`-Spalte), TA-Lib/NumPy zulässig.
- **Parametrisierte, kausale Divergenz-Erkennung:** RSI-Periode, Lookback-Fenster, Mindestabstand zwischen Extrema, Regular/Hidden und Toleranz/Schwelle sind konfigurierbar; Erkennung nutzt bei Bar `t` ausschließlich Bars ≤ `t` (Shift-/Leak-Test belegt).
- **Relevanz-Statistik:** Für jede Konfiguration werden Trefferquote (Divergenz → Wendepunkt innerhalb N Bars / ATR-Bewegung), Basisrate ohne Divergenz, Lift/PR-AUC sowie Stichproben `n` pro Ticker/Timeframe und gepoolt berichtet; Wendepunkt-Definition ist offengelegt und konsistent.
- **RL-Experiment isoliert & reproduzierbar:** Neue Experimentmappe unter `rl_trader/experiments/<exp_id>/` mit eigenem Code-/Konfig-Snapshot, Seed-Fixierung und Overwrite-Guard; bestehende Module/Runs/Reports bleiben byte-identisch. Split: Validation für Auswahl, Test/OOT einmalige Bewertung (Out-of-Ticker wie in A28/A29).
- **Vergleich mit/ohne Divergenz-Feature:** Baseline (ohne Divergenz) vs. Divergenz-Variante unter gleichen Seeds/Daten/Splits; Kennzahlen inkl. **Netto nach Gebühren**, Trades, Drawdown/KO-Rate; Parameter-Suche wählt auf Validation, kein Test-Leak.
- **RHCharting-Exportfähigkeit:** Sieger-Modell als eigenes Model Package v1 (`rhcharting_package/<id>/`) mit vollständigem Manifest, offline-deterministischer Runtime (ohne PyTorch-Zwang in der Paket-`.venv`), Smoke-Request/-Expected, Parametern (`params.*`) und deklarierten Outputs (`pane`/`style`); `validate_rhcharting_package.py` und `verify_rhcharting_e2e.py` (frisches venv + Smoke) grün.
- **Ehrlicher Abschlussbericht:** Ergebnis inkl. negativer Befunde dokumentiert (Statistik, RL-Netto, Vergleich, Grenzen/Stichproben, Reproduktionskommandos, Hashes); OKF-Pflege gebündelt (Aufgabe, Log, `features.md`, Entscheidung, neues Feature F34).
- **Abgrenzung:** Keine Änderung an RHCharting; keine Secrets; keine Rohdaten/Artefakte im Git; keine neuen externen Abhängigkeiten ohne dokumentierten Build-vs-Use-Entscheid.

# Testfälle (TDD)

- T45.01 Kausale Divergenz-Erkennung: Fixture mit bekannter bullischer/bärischer Regular-Divergenz wird erkannt; Änderung von Bar `t+1` beeinflusst das Signal bei `t` nicht (Leak-Test).
- T45.02 Parameter-Plumbing: RSI-Periode, Lookback, Mindestabstand, Regular/Hidden, Toleranz wirken nachweisbar und werden auf ungültige Werte validiert.
- T45.03 Relevanz-Statistik: Fixture mit kontrollierter Divergenz/Wendepunkt-Verteilung liefert exakte Trefferquote, Basisrate, Lift und `n`; identische Verteilung ohne Divergenz ergibt Lift ≈ 1.
- T45.04 Split-Disziplin: Auswahl ausschließlich auf Validation; Test/OOT werden nicht für Parameter-/Modellwahl verwendet (Guard/Test).
- T45.05 Isolation: Experimentmappe mit eigener `exp_id`, Snapshot und Overwrite-Guard; bestehende Runs/Reports bleiben unverändert.
- T45.06 Baseline vs. Divergenz: gleiche Seeds/Daten/Splits → deterministische Kennzahlen inkl. Netto nach Gebühren; Ergebnis als Vergleichstabelle.
- T45.07 Parameter-Suche: reproduzierbarer, seed-fixierter Lauf; bester Parametersatz wird auf Validation bestimmt und dokumentiert.
- T45.08 Negativkontrolle: geshuffelte/zeitlich verschobene Divergenz-Labels erzeugen keinen systematischen Vorteil; Bericht weist das aus.
- T45.09 RHCharting-Paket: Validator prüft ZIP/Manifest/Hashes; E2E installiert frisches venv, reproduziert Smoke innerhalb Toleranz und wendet Parameter-Overrides an.
- T45.10 Determinismus/Nebenwirkungsfreiheit: zwei Läufe mit gleicher Eingabe liefern identische Signale/Response; nur erlaubte Ausgabedateien, kein Netzwerk.
- T45.11 Keine Leaks/Secrets: keine Rohdaten/Artefakte/ZIPs im Git, keine absoluten Pfade/Tokens in Paket oder Response.

# Kontext

- **Projektleitung (Chat 2026-12-30):** Daten = alle 33 CSVs; Divergenz-Parameter einstellbar bzw. beste per RL-Training suchen; zweistufig (Statistik, dann RL) ja; isolierte Experimentmappe mit Split Val/Test/OOT ja; Erfolgskriterium ja; Aufgabe anlegen, per Chat freigeben und starten ja; Ziel = neues Modell, das nach RHCharting exportiert werden kann.
- **Daten:** `raw_data/` (gitignored, 2026-12-29 aus `/content/csv.zip` entpackt): 33 Dateien `<TICKER>_<TIMEFRAME>_tool.csv`, Ticker AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, SPCX u. a., Timeframes 5Min/15Min/1Hour; Spalten u. a. `c,h,l,n,o,t,v,vw,RSI(21),SMA(38),SMA(80),CrossSMA(38,80)`. Namensschema passt zu `prepareTraining.py`.
- **RL-Basis:** `rl_trader/` (`env.py`, `train_rl.py`, `eval_rl.py`, `mid_targets.py`, `tests/`), Experimente isoliert unter `rl_trader/experiments/<exp_id>/` mit eigener Codekopie/-version, Konfiguration und Artefakten (siehe `wissen/projekt/technische-spec.md` §Isolation/Reproduzierbarkeit); bestehende Runs nie überschreiben. Vorbilder: A28/A29 (Split, Bewertung), A13/A15/A24 (Varianten), A30/A32 (Sweeps/Berichte).
- **Turning-Point/Baseline-Bezug:** `prepareTraining.py`, `production_common.py`, `predict_production.py`, `train_turning_points.py`, `extremes_tool.py`; RHCharting-Vertrag `docs/rhcharting-model-package-v1.md`; vorhandene Referenz-Pakete `rhcharting_package/turning_point_baseline_opt/` (Version 1.0.1) sowie Builder/Validator/E2E `build_rhcharting_package.py`, `validate_rhcharting_package.py`, `verify_rhcharting_e2e.py`, Tests `tests/test_rhcharting_package.py`.
- **Risikostufe:** groß/riskant (Geld-/Risikologik, neues Modell, RL-Training, Export) → granularer TDD-Plan (planner), Umsetzung (coder), unabhängiger Reviewer und Tester vor Abschluss; OKF-Doku gebündelt am Ende.
- **Hinweise:** Kein Lookahead; Stichproben-/Überanpassungsvorsicht (viele Ticker×Timeframes); Divergenz-Parameter nicht auf Test/OOT optimieren; RHCharting-Outputs pro Bar deklarieren; Runtime-Größe klein halten (keine PyTorch-Pflicht).

# Betroffene Dateien

- Neu (isoliert): `rl_trader/experiments/<exp_id>/` (Code, Config, Artefakte, Bericht/Charts; Artefakte gitignored soweit groß).
- Neu/erweitert: `tests/test_rsi_divergence*.py`, `tests/test_rl_rsi_divergence*.py`, ggf. `tests/test_rhcharting_package.py` (neues Paket).
- Neu: `rhcharting_package/<neue_paket-id>/` (Manifest, Runtime-Adapter, Artefakte, Smoke) + zugehörige Build-/Validierungsanpassungen.
- Lesend: `raw_data/` (gitignored), `rl_trader/env.py`, `train_rl.py`, `eval_rl.py`, `prepareTraining.py`, `production_common.py`, `docs/rhcharting-model-package-v1.md`, A43/A44-Paket.
- OKF: diese Aufgabe, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/features.md`, `wissen/features/f34-*.md`, `wissen/entscheidungen/log.md`.

# Ergebnisse

- **2026-12-30 — Annahme & Freigabe (PM):** Aufgabe angelegt (A45), per Chat freigegeben („ja“ auf Freigabe und Start; Ziel: neues nach RHCharting exportierbares Modell), `freigabe: true` eingetragen und protokolliert; Umsetzung wird an eine Worker-Session beauftragt.
- **2026-12-30 — Umsetzung (Worker-Session `ses_d3b20e021ffdWjUuRqrivCOtf8`):** `freigabe: true` geprüft; alle 33 CSVs (11 Ticker × 5Min/15Min/1Hour) unverändert gelesen.
  - **Kernmodul:** `rsi_divergence.py` — kausale Wilder-RSI/Divergenz-Erkennung (`rsi_period`, `lookback`, `min_gap`, `mode` regular/hidden/both, `tolerance`, `price_tolerance_atr`, `atr_period`, Validierung), strikt nur Bars ≤ t; Wendepunkt-Labels `swing_high_low` (6/6, 1,5 ATR, ATR 14, Horizont 6); Relevanzstatistik (Trefferquote, Basisrate, Lift, PR-AUC, n je Serie/Ticker/Timeframe/gepoolt).
  - **Stufe 1 Statistik:** `rl_trader/experiments/20261230_a45_rsi_divergence001/run_relevance.py` auf 33 CSVs: bester Kandidat `rsi_period=14, lookback=5, min_gap=5, regular, tolerance=2.0` → n=1366, Trefferquote 66,8 %, Basisrate 31,5 %, Lift 2,12, PR-AUC 0,324; pro Timeframe/Ticker in `results/relevance/relevance_pooled.json` und `relevance_by_file.csv`.
  - **Stufe 2 RL (isoliert):** `a45_env.py`, `a45_ppo.py`, `a45_experiment.py`, `run_a45.py`, `config.json`, `source_manifest.json` (SHA-256) unter `rl_trader/experiments/20261230_a45_rsi_divergence001/`; keine Änderung an `rl_trader/env.py`, `train_rl.py`, `eval_rl.py`, Bestandsruns/-reports. Chronologischer Split 70/15/15 + OOT `AAPL`; Auswahl nur `val` (Guard), Test/OOT einmalig. Kandidaten-Ergebnisse val: `cand0` +0,04 % (26 Trades), `cand1` −0,08 %, `cand2` −0,62 %, `cand3` −0,69 %; Baseline ohne Divergenz +1,41 % (77 Trades) → **RL-Erfolgskriterium auf Validation nicht erfüllt**. Gewählt (nur val, bester Divergenz-Kandidat): `cand0_14_5_regular` → Params `rsi_period=14, lookback=5, min_gap=5, mode=regular, tolerance=2.0, price_tolerance_atr=0.0, atr_period=14`. Test: Divergenz +1,50 % / 30 Trades / MaxDD 4,69 % vs. Baseline −1,75 % / 102 / 5,78 %; OOT: +7,19 % / 3 Trades / 11,11 % vs. −3,76 % / 46 / 13,74 %; Netto nach 5 bps + 1 bps Slippage, KO-Rate im Spot-Env 0 (nicht anwendbar). **Negativkontrolle:** val geshuffelt −0,62 %, verschoben −0,79 % (kein systematischer Vorteil, ok=true); Test geshuffelt +1,64 % / verschoben +1,96 % → Testvorsprung ist nicht spezifisch für echte Divergenzlabels. Ehrlich dokumentiert in `results/reports/a45_experiment_report.md`.
  - **Relevanz des Gewinners:** val n=169, Trefferquote 66,86 %, Basisrate 31,43 %, Lift 2,13, PR-AUC 0,299; test n=179, 65,36 %/30,64 %, Lift 2,13, PR-AUC 0,250; OOT n=127, 72,44 %/31,88 %, Lift 2,27, PR-AUC 0,332.
  - **Stufe 3 RHCharting-Paket:** `rhcharting_package/rsi_divergence_opt/` (id `rsi_divergence_opt`, v1.0.0, task `turning_point`): Manifest, pures-Python-Adapter (`runtime/adapter.py`, `runtime/lib/features.py`, `runtime/lib/model.py`, keine externen Laufzeitpakete), Artefakte `model_weights.json`/`feature_scaler.json`/`model_config.json`, Smoke 300 Bars (31 Signale), README; `requirements.txt` bewusst stdlib-only (keine PyTorch-/TA-Lib-Pflicht). Builder `build_rsi_divergence_package.py` deterministisch; `verify_rhcharting_e2e.py --model rsi_divergence` unterstützt neues Paket. Validator Folder+ZIP grün; E2E grün (frisches venv, Smoke reproduziert, Determinismus, Override 0.6/10: 17→15 Signale, Paketbaum unverändert). Referenz-Metriken Val/Test/OOT-Macro-F1 0,375/0,368/0,382.
  - **Tests:** `tests/test_rsi_divergence.py` 9 passed (T45.01–T45.03), `tests/test_rl_rsi_divergence.py` 9 passed (T45.04–T45.08, T45.10/11), `tests/test_rhcharting_package_rsi_divergence.py` 5 passed (T45.09–T45.11 inkl. frischem venv E2E) → **23 passed** fokussiert; `verify_rhcharting_e2e.py --model rsi_divergence` → E2E OK.
  - **Hashes:** `rsi_divergence.py` sha256 `45d1f5b9…6a1855`; Builder `2cecb2fc…8934719f`; `model.json` `26b337c2…2a83`; ZIP `rhcharting_package/rsi_divergence_opt.zip` 27 327 B sha256 `494a0e7e…6ff46`; `results.json` `ddaaac8b…06e9`; `relevance_pooled.json` `52b64a34…26b5`. ZIP lokal per `*.zip` gitignored; Rohdaten unverändert gitignored.
  - **Reproduktion:** `cd rl_trader/experiments/20261230_a45_rsi_divergence001 && python3 run_relevance.py --exp-dir . --out-dir results/relevance --allow-overwrite && python3 run_a45.py --exp-dir . --out-dir results/run001 --allow-overwrite`; `python3 build_rsi_divergence_package.py --zip rhcharting_package/rsi_divergence_opt.zip`; `python3 validate_rhcharting_package.py rhcharting_package/rsi_divergence_opt.zip`; `python3 verify_rhcharting_e2e.py --model rsi_divergence`.
  - **OKF/Abschluss:** F34 neu, `features.md`, Entscheidungslog, Projekt-Log, Aufgabenindex aktualisiert; keine neuen externen Abhängigkeiten, keine Secrets, keine RHCharting-Interna geändert. Offen für Master: Gesamtlauf und Push.
- **2026-12-30 — Master-Abschluss (PM):** Worker-Meldung per Postfach gelesen/quittiert (A45 umgesetzt, lokal committed `1d9465e`, released). Gesamtlauf `python3 -m pytest tests/ -q`: **32 passed, 10 failed, 3 errors**; alle Fehlschläge liegen in `tests/test_rhcharting_package.py` (A43/A44) und sind Umgebungsbefunde, nicht durch A45 verursacht: `runs/eval_3ways/baseline_opt/best/metrics.json` fehlt für den Baseline-Builder bzw. `talib` ist im System-Python (`/usr/bin/python3`) nicht installiert. A45-fokussiert **23 passed** (`tests/test_rsi_divergence.py` 9, `tests/test_rl_rsi_divergence.py` 9, `tests/test_rhcharting_package_rsi_divergence.py` 5) und `verify_rhcharting_e2e.py --model rsi_divergence` grün. Master-Commit + Push nach GitHub `main`; `task_status: zur Abnahme`, Abnahme durch Projektleitung offen.
- **2026-12-30 — Abnahme (Projektleitung):** Projektleitung hat die Aufgabe abgenommen (`task_status: abgeschlossen`); Master-Abschluss-Status nachgezogen.
