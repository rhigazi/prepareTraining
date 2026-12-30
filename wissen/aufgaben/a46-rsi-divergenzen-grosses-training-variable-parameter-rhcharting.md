---
type: Task
title: 'A46: RSI-Divergenzen größer trainieren – variabler Betrachtungszeitraum (10–100), variable RSI-Periode, SMA-Cross-Abstand, alle Parameter im RHCharting-Modell variierbar'
description: 'A45 auf größerem Format: extensives RL-Training und Parameter-Suche über alle 33 CSVs mit variablem Divergenz-Betrachtungszeitraum (z. B. 10, 20, 30, 40, 50 … 100 Datenpunkte rückwärts), variabler RSI-Periode (14, 21, X) und SMA(38/80)-Cross-Abstandsanalyse (wie viele Bars vor dem Cross-over tritt die Divergenz auf?); das neue RHCharting-Modell macht alle Parameter zur Laufzeit per params variierbar.'
task_status: in Planung
phase: 2 Planung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: freigegeben (Chat 2026-12-30), Startprompt für Worker bereit"
freigabe: true
---

# Ziel

A45 auf **größerem Format** fortsetzen und die beiden zentralen Einschränkungen aus A45 beheben:

1. **Variabler Betrachtungszeitraum & variable RSI-Periode:** Der Betrachtungszeitraum einer RSI-Divergenz (Fenster rückwärts in Datenpunkten) ist frei wählbar, insbesondere **10, 20, 30, 40, 50 … 100 Datenpunkte rückwärts**; die RSI-Periode ist variabel einstellbar (z. B. **14, 21, X**). Weitere Divergenz-Parameter (`min_gap`, `mode` regular/hidden/both, `tolerance`, `price_tolerance_atr`, `atr_period`) bleiben einstellbar.
2. **Alle Parameter im RHCharting-Modell variierbar:** Das exportierte RHCharting-Modell akzeptiert **alle** Divergenz-Parameter zur Laufzeit über `params` (deklariert im Manifest mit Typ/Default/Bereich), wendet sie im Adapter kausal an und lehnt ungültige Werte sauber ab – nicht nur `threshold`/`cooldown_bars` wie in A45 (`rsi_divergence_opt` v1.0.0).
3. **Extensives Training:** Deutlich größerer Suchraum und längere RL-Läufe als A45 (dort: 4 Iterationen, 1 Seed, 4 Kandidaten): Parametergitter-Statistik über alle 33 CSVs, RL-Training über mehrere Seeds und mehr Iterationen, Kandidaten-Suche nur auf Validation, Test/OOT einmalige Bewertung, Negativkontrolle, netto nach Gebühren.
4. **Neues RHCharting-Paket:** Sieger-Modell als aktualisiertes/neues RHCharting Model Package v1 (z. B. `rsi_divergence_opt` **v2.0.0** oder eigene ID), vollständig offline-deterministisch, mit Parameter-Overrides im E2E nachgewiesen.
5. **SMA(38)/SMA(80)-Crossovers als Kontext:** SMA 38 und SMA 80 zusätzlich als Indikatoren betrachten und prüfen, ob RSI-Divergenzen gehäuft in der Nähe von SMA(38/80)-Crossovers auftreten. Den **Abstand in Bars** zwischen Divergenz-Signal und Cross-over messen (insbesondere „wie viele Bars **vorher** tritt die Divergenz vor dem Cross-over auf?“), inkl. Verteilung (Median, IQR, Anteile z. B. 0–5 / 6–10 / 11–20 / >20 Bars), getrennt nach Richtung (bullisch/bärisch) und pro Timeframe/Ticker. Die SMA-Perioden sind ebenfalls einstellbar (Default 38/80).

**Grundsätze:** strikt kausal (kein Lookahead), Isolation (neue Experimentmappe, kein Overwrite von A45/Bestand), ehrliche Berichte inkl. negativer Befunde, keine Profitabilitätsbehauptung.

# Akzeptanzkriterien

- **Datenbasis:** alle 33 CSVs aus `raw_data/` (11 Ticker × 5Min/15Min/1Hour), unverändert und gitignored.
- **Parameterraum Divergenz (kausal):**
  - `lookback` (Betrachtungszeitraum rückwärts in Bars) ist ganzzahlig einstellbar, mindestens **10–100** (Trainingsgitter z. B. 10, 20, 30, 40, 50, 60, 70, 80, 90, 100; Werte außerhalb des deklarierten Bereichs werden validiert/abgelehnt).
  - `rsi_period` ist ganzzahlig variabel (mindestens 14, 21 und weitere, z. B. 7/28; frei einstellbar im deklarierten Bereich).
  - `min_gap`, `mode` (regular/hidden/both), `tolerance`, `price_tolerance_atr`, `atr_period` bleiben einstellbar.
  - Signale zur Bar `t` nutzen ausschließlich Bars ≤ `t` (Leak-/Shift-Test belegt es für alle Lookback-/RSI-Werte).
- **Statistik über das Parametergitter:** Relevanzkennzahlen (Signale, Trefferquote, Basisrate, Lift, PR-AUC, `n`, bull/bear) für das Gitter über alle 33 CSVs, pro Timeframe und gepoolt; dokumentiert, welche Parameterkombinationen auf Validation am besten abschneiden.
- **SMA-Cross-Abstandsanalyse (kausal berechnet, Ex-post-Auswertung zulässig):** Für alle 33 CSVs werden SMA(38)/SMA(80)-Crossovers bestimmt (Parameter `sma_fast`/`sma_slow`, Default 38/80, einstellbar). Für jedes Divergenz-Signal wird der Abstand in Bars zum nächsten/vorherigen SMA-Cross gemessen, insbesondere: Wie viele Bars **vor** dem Cross-over liegt die Divergenz? Berichtet werden Häufigkeit von Divergenzen in Cross-Nähe (z. B. ±5/±10/±20 Bars), Abstandsverteilung (Median/IQR, Perzentile, Bins), getrennt bullisch/bärisch, pro Timeframe und gepoolt, plus Vergleich zur Zufalls-/Basisrate (Sind Divergenzen näher am Cross als erwartbar?). Kausale RL-Features dürfen nur vergangene Crossovers nutzen (z. B. Bars seit letztem SMA-Cross, SMA-Abstand in %/ATR, Cross-Richtung).
- **Extensives RL-Training:** Neue isolierte Experimentmappe `rl_trader/experiments/<exp_id>/` (eigener Code-/Config-Snapshot, Seed-Fixierung, Overwrite-Guard, bestehende Runs inkl. A45 byte-identisch). Deutlich umfangreicher als A45: **mindestens 3 Seeds**, **mindestens 50 Iterationen** je Lauf (oder dokumentiertes, nachvollziehbares Rechenbudget, das A45 klar übertrifft), mehr Envs/Rollout/Episoden, Kandidaten-Suche über das Parametergitter (mindestens 12 Kandidaten). Auswahl ausschließlich auf Validation, Test/OOT einmalige Bewertung (Split 70/15/15 + OOT-Ticker wie A45).
- **Vergleich & Negativkontrolle:** Baseline ohne Divergenz vs. beste Divergenz-Konfiguration(en) unter gleichen Seeds/Daten/Splits; Kennzahlen inkl. **Netto nach Gebühren**, Trades, Max DD, KO-Rate; geshuffelte und zeitlich verschobene Divergenz-Labels als Negativkontrolle; ehrliche Einordnung.
- **RHCharting-Modell mit variablen Parametern:** Manifest deklariert alle Divergenz-Parameter (`rsi_period`, `lookback`, `min_gap`, `mode`, `tolerance`, `price_tolerance_atr`, `atr_period`, `sma_fast`, `sma_slow` sowie `threshold`/`cooldown_bars`) mit Typ, Default und gültigem Bereich; der Adapter berechnet Features/Signale mit den übergebenen Werten (keine fest verdrahteten `divergence_params`), lehnt ungültige Werte mit klarer Fehlermeldung ab, ignoriert unbekannte Parameter dokumentiert. Zwei Läufe mit unterschiedlichen Parametern (z. B. `lookback=10` vs. `100`, `rsi_period=14` vs. `21`, `sma_fast`/`sma_slow` 38/80 vs. 20/50) liefern nachweisbar unterschiedliche Signale.
- **Paket-Verifikation:** `validate_rhcharting_package.py` (Folder + ZIP: Manifest/Hashes/Schema/Schutzlimits) und `verify_rhcharting_e2e.py` (frisches venv, Smoke, Parameter-Overrides, Paketbaum unverändert) grün; Runtime klein/offline/deterministisch (keine PyTorch-Pflicht).
- **OKF & Abschluss:** Ergebnisbericht in der Experimentmappe, neues Feature (F35), Aufgabe, Log, `features.md`, Entscheidungslog, Index, Tagesplan; Reproduktionskommandos und Hashes dokumentiert; keine Secrets, keine Rohdaten/Artefakte/ZIPs im Git; keine RHCharting-Interna geändert.
- **Abgrenzung:** Keine Änderung an A45-Ergebnissen/Artefakten (Bestandsschutz), keine neuen externen Abhängigkeiten ohne dokumentierten Build-vs-Use-Entscheid.

# Testfälle (TDD)

- T46.01 `lookback`-Plumbing: Werte 10, 20, …, 100 werden akzeptiert und wirken kausal; Werte < 10 / > 100 oder ungültige Typen werden abgelehnt.
- T46.02 `rsi_period` variabel: 14, 21 und ein weiterer Wert (X) liefern unterschiedliche RSI-/Divergenz-Signale; ungültige Perioden werden abgelehnt.
- T46.03 Kausalität/Leak-Test über den Parameterraum: Änderung von Bar `t+1` ändert kein Signal/Feature bei `t` (Lookback 10 und 100, RSI 14 und 21).
- T46.04 Parametergitter-Statistik: Fixture mit kontrollierter Verteilung liefert exakte Trefferquote/Basisrate/Lift/PR-AUC/`n`; Lauf über alle 33 CSVs erzeugt vollständige Ergebnisdateien je Kombination/Timeframe/gepoolt.
- T46.05 Isolation: neue `exp_id`, Snapshot, Overwrite-Guard; A45-Experimentmappe und bestehende `rl_trader/`-Dateien bleiben unverändert.
- T46.06 Extensives RL-Setup: konfigurierte Anzahl Seeds (≥ 3), Iterationen (≥ 50 oder dokumentiertes Budget), Envs/Rollout/Episode, Kandidaten (≥ 12) sind wirksam und reproduzierbar (Seed-Fixierung).
- T46.07 Split-Disziplin: Auswahl nur auf Validation; Test/OOT werden nicht für Parameter-/Modellwahl verwendet (Guard/Test).
- T46.08 Baseline vs. Divergenz + Negativkontrolle: deterministische Vergleichstabelle inkl. Netto nach Gebühren, Trades, Max DD; geshuffelt/verschoben keine systematische Verbesserung.
- T46.09 RHCharting-Manifest: alle Divergenz-Parameter mit Typ/Default/Range deklariert; Schema-Validierung akzeptiert das Manifest.
- T46.10 Adapter-Parameter: `params.rsi_period`/`params.lookback`/... wirken auf Features/Signale; ungültige Werte → klarer Fehler (Exit ≠ 0, keine halbe Response); unbekannte Parameter dokumentiert.
- T46.11 E2E mit Overrides: frisches venv, Smoke reproduziert, zweiter Lauf mit `lookback=10` und `rsi_period=14` vs. `lookback=100` und `rsi_period=21` liefert unterschiedliche Signale, Paketbaum unverändert.
- T46.12 Determinismus/Nebenwirkungsfreiheit/keine Secrets/keine Rohdaten im Git.
- T46.13 SMA-Cross-Abstandsstatistik: Fixture mit bekannten SMA(38/80)-Crossovers und Divergenzen liefert exakte Bar-Abstände (vor/nach Cross), Bins/Mediane/Perzentile und Basisraten-Vergleich; Crossovers werden nur aus Bars ≤ `t` bestimmt; `sma_fast`/`sma_slow` konfigurierbar.
- T46.14 SMA-Cross-Features kausal & im RHCharting-Adapter variierbar: Bars seit letztem Cross/SMA-Abstand/Cross-Richtung nutzen keine Zukunft; `params.sma_fast`/`params.sma_slow` ändern Features/Signale nachweisbar; ungültige Werte (z. B. `sma_fast >= sma_slow`) werden abgelehnt.

# Kontext

- **Projektleitung (Chat 2026-12-30):** „Ich möchte, dass du das auf größerem Format trainierst. Wichtig ist der Betrachtungszeitraum, in dem eine Divergenz auftritt, muss variabel sein zum Beispiel zehn, 20, 30, 40, 50 … 100 Datenpunkte rückwärts, der RSI muss variabel einstellbar sein. 14, 21, X, alle Parameter müssen später auch in RHcharting Modell variiert werden können, lass das Training noch mal extensiver laufen. Mach gerne eine neue Aufgabe dafür.“ Ergänzung (Chat 2026-12-30): „Wenn wir SMA 38 und SMA 80 als zusätzliche Indikatoren mit betrachten, dann sollten wir sehen, dass RSI Divergenzen in der Nähe der Cross-over stattfinden sollten. Hier wäre interessant zu sehen, wie weit der Abstand zwischen Ihnen ist. Also d.h. wie viel vorher tritt eine Divergenz auf.“ → Aufgabe A46, per Chat freigegeben (`freigabe: true`), Umsetzung beauftragt.
- **A45-Stand (Basis):** Aufgabe `a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md` (`zur Abnahme`), Experiment `rl_trader/experiments/20261230_a45_rsi_divergence001/` (Seed 42, 4 Iterationen, 4 Kandidaten; Gewinner 14/5/regular/tol 2; Statistik Lift 2,12; RL-Validierungskriterium nicht erfüllt), RHCharting-Paket `rhcharting_package/rsi_divergence_opt/` **v1.0.0** (stdlib-only, Parameter derzeit nur `threshold`/`cooldown_bars`; Divergenz-Parameter fest in `artifacts/model_config.json`; übrige `params` werden ignoriert).
- **RHCharting-Vertrag:** `docs/rhcharting-model-package-v1.md` (Manifest, Parameterdialog, Outputs, Abschnitt 11); Builder/Validator/E2E `build_rhcharting_package.py`, `build_rsi_divergence_package.py`, `validate_rhcharting_package.py`, `verify_rhcharting_e2e.py`.
- **Daten:** `raw_data/` (33 CSVs, gitignored), Spalten `c,h,l,n,o,t,v,vw,RSI(21),SMA(38),SMA(80),CrossSMA(38,80)`; RSI wird für die jeweilige Periode aus Close berechnet (TA-Lib/NumPy zulässig).
- **Risikostufe:** groß/riskant (Geld-/Risikologik, extensives Training, Modell-/Schema-Änderung, RHCharting-Export) → granularer TDD-Plan (planner), Umsetzung (coder), unabhängiger Reviewer und Tester; OKF-Doku gebündelt am Ende.
- **Hinweise:** Rechenbudget realistisch wählen (Hintergrund-/Langläufe erlaubt, Zwischenstände sichern, nichts überschreiben); keine Test-/OOT-Optimierung; Parameter-Ranges im Manifest und Adapter identisch validieren; RHCharting-Paketversionierung beachten (Versionskollision vermeiden, bestehende `1.0.1`/`1.0.0`-Pakete nicht überschreiben).

# Betroffene Dateien

- Neu (isoliert): `rl_trader/experiments/<neue_exp_id>/` (eigener Snapshot von `rsi_divergence.py`/Env/PPO/Config, Läufe, Reports, Charts; große Artefakte gitignored soweit nötig).
- Neu/erweitert: `rhcharting_package/rsi_divergence_opt/` (Version 2.0.0, Manifest-Parameter, Adapter/Features; oder neues Paketverzeichnis) + `build_rsi_divergence_package.py` + ggf. `validate_rhcharting_package.py`/`verify_rhcharting_e2e.py`.
- Tests: `tests/test_rsi_divergence_a46.py`, `tests/test_rl_rsi_divergence_a46.py`, `tests/test_rhcharting_package_rsi_divergence_a46.py` (oder bestehende A45-Testdateien erweitert, ohne A45-Abdeckung zu verlieren).
- Lesend: `raw_data/`, `rl_trader/experiments/20261230_a45_rsi_divergence001/`, `rhcharting_package/rsi_divergence_opt/`, `docs/rhcharting-model-package-v1.md`, `rsi_divergence.py`, A45-Aufgabe.
- OKF: diese Aufgabe, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/features.md`, `wissen/features/f35-*.md`, `wissen/entscheidungen/log.md`, `wissen/sessions/tagesplan.md`.

# Ergebnisse

- **2026-12-30 — Annahme & Freigabe (PM):** Aufgabe A46 angelegt; per Chat freigegeben („lass das Training noch mal extensiver laufen. Mach gerne eine neue Aufgabe dafür.“), `freigabe: true` eingetragen und protokolliert; Umsetzung wird an eine Worker-Session beauftragt.
