---
type: Task
title: 'A45: RSI-Divergenzen als Umkehrpunkte – Relevanzprüfung, RL-Training & RHCharting-Export'
description: 'Auf allen 33 Rohdaten-CSVs (11 Ticker × 5Min/15Min/1Hour) die Relevanz von RSI-Divergenzen als Umkehrpunkte statistisch prüfen und per RL-Training ein neues, RHCharting-exportfähiges Modell mit einstellbaren Divergenz-Parametern trainieren.'
task_status: in Planung
phase: 2 Planung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: freigegeben (Chat 2026-12-30), Startprompt für Worker bereit"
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
