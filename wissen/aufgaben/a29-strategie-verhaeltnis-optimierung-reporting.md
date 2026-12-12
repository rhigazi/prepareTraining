---
type: Task
title: 'A29: Strategie- & Verhältnis-Optimierung (1Hour vs. 15Min & Out-of-Ticker) mit Reporting-Lauf & Grafik'
description: 'RL-Aufgabe auf Basis von v6_mid_base (ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only): kausale Verhältnis-Features im State (KO-Puffer/ATR, Restweg zu Mitte/SMA-Cross zu PnL/Gebühren, Haltedauer, Drawdown), Schein-Wahl 22x/30x/60x/80x, getrennte Auswertung 1Hour vs. 15Min und Out-of-Ticker (AAPL + weiterer Ticker), Pflicht-Reporting a29_report.md + a29_comparison.png (300 DPI) unter rl_trader/runs/a29_*.'
task_status: offen
phase: 1 Konzeption
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-8-strategie-verhaeltnis-optimierung-reporting.md
feature: /features/f22-strategie-verhaeltnis-optimierung-reporting.md
owner: ai
aktuell: "PM: Freigabe erteilt (freigabe: true), planner: TDD-Planung läuft; Coder-Start erst nach Plan + sequenziell zu A28/A26"
freigabe: true
---

# Ziel

Auf Basis von `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC-Warmstart nur gegen „Flat-Kollaps“, danach RL-Lernen) soll der Agent **Verhältnisgrößen im State** nutzen, um

1. zügige Ziel-Exits an **Mitte (Mean-Reversion)** oder **SMA-Cross** zu lernen, ohne den Trade durch hohe Ordergebühren (20 $ Round-Trip) oder zu späten/zu frühen Schutz zu entwerten,
2. Knock-outs und Drawdowns bei anfälligen Werten (wie **NVDA, GOOG, V**) zu begrenzen, ohne starke Werte (wie **MSFT** oder **AAPL**) abzuwürgen, und
3. die Ergebnisse getrennt nach **Timeframe (`1Hour` vs. `15Min`)** sowie auf **Out-of-Ticker (`AAPL` + mindestens einem weiteren, im Training nicht enthaltenen Ticker)** belastbar zu prüfen.

Repository/Ziel: `rl_trader/` in `rhigazi/prepareTraining`; neue Run-Artefakte **ausschließlich** in einem eigenen Verzeichnis `rl_trader/runs/a29_*`.

**Herkunft/Lücke:** In den Quellen des Notebooks *Deep Reinforcement Learning in 60 Days* sind Aufgaben bis **A25/V9** dokumentiert; eine explizite Definition für **A29** taucht in den bisherigen Auszügen noch nicht auf. Diese Aufgabe ist daher auf das bestehende `rl_trader`-Framework zugeschnitten. Falls A29 im Repo/Log bereits durch ein spezielles Preset oder eine bestimmte Konfiguration vorbestimmt ist oder Daten-Splits/`15Min`-Dateien fehlen, ist das im Laufprotokoll explizit als Lücke/Annahme zu dokumentieren — **keine Werte erfinden**.

**Datei-Konflikt (beachten):** A26 (V9) und A28 berühren voraussichtlich dieselben Dateien (`env.py`, `train_rl.py`, `eval_rl.py`). Die Umsetzung von A29 darf **nicht parallel** zu deren Coder-Phasen laufen; der PM beauftragt sequenziell.

# Akzeptanzkriterien

- **Bestands- & Regressionsschutz:** Bestehende Runs (`v2_*` bis `v9_*`, `ko*`, `*_1h_15m`) werden nicht überschrieben (Overwrite-Guard `FileExistsError` ohne `--allow-run-overwrite`). P0-Golden (170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0), Legacy-Verhalten bei deaktivierten Flags und bestehende Tests bleiben grün.
- **Kausalität:** Alle State-Features, KO-Checks (`Low` bei Long, `High` bei Short) und Exit-Entscheidungen arbeiten strikt kausal ohne Blick in zukünftige Bars; `reset()` setzt alle Serien-, Peak-, Drawdown- und Positionszähler sauber zurück.
- **Environment/Training/Evaluation:** Verhältnisgrößen kausal im State; Reward bildet Netto-PnL nach 10-$ Ordergebühren sowie Risiko-/Drawdown-/KO-Effekte ab. `eval_rl.py` gibt Kennzahlen **gesamt**, **je Ticker** (`AAPL`, `NVDA`, `MSFT`, `GOOG`, `V` sowie zusätzliche Out-of-Ticker-Werte) und **getrennt nach Timeframe (`1Hour` vs. `15Min`)** aus: Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung sowie `closed_trade_count` vs. `open_at_end_count`.
- **Läufe:** Erst Smoke-Test (1 Iteration, synthetische Daten), danach Trainings-/Evaluationsläufe (`val`, `test`, `oot` inklusive `AAPL` und weiterem Fremd-Ticker) für `1Hour` **und** `15Min` unter `rl_trader/runs/a29_*`. Alle Artefakte (`checkpoint.pt`, `train_meta.json`, `learning_curve.*`, `training_run.log`, `eval/*`) vorhanden.
- **Pflicht-Reporting:** `rl_trader/reports/a29_report.md` (Ausgangslage & Eingriff inkl. Lücken; Kernergebnisse: bevorzugte Verhältnisse Schein/Hebel, Haltedauer, Exit an Mitte/SMA-Cross, Trade-Frequenz, Vergleich `1Hour` vs. `15Min`, `AAPL` + weitere(r) OOT-Ticker inkl. Einordnung `NVDA`/`GOOG`/`V`; Wirkungs- & Mechanik-Erklärung ohne Schein-Genauigkeit aus reinen Verteilungen) und `rl_trader/reports/a29_comparison.png` (300 DPI, Panel 1: Netto-Equity `$` über Zeit `1Hour` vs. `15Min`/OOT; Panel 2: Netto-PnL `$` und Gebührenlast Fees $ vs. Gross $ je Ticker/Timeframe; Panel 3: Exit-Gründe `MID_EXIT`/`BE_STOP`/`KNOCK_OUT`/`END_OPEN` und Hebelverteilung).
- **Abnahme:** `cd rl_trader && python -m pytest -q` und `python -m py_compile env.py train_rl.py eval_rl.py` grün. Änderungen/Dokumentation sauber committet und nach GitHub gepusht (Commit-Hash festhalten), per `tools/telegram_send.py` gemeldet bzw. fehlende `config.json` im Chat dokumentiert.

# Testfälle (TDD)

Vorläufige Struktur vom PM — der `planner` schärft Reihenfolge, Fixtures und exakte Erwartungen (Red-Green-Refactor). Bestehende Tests bleiben unverändert; A29-Tests werden additiv in `rl_trader/tests/` ergänzt.

- **Kausalität & `reset()` (Verhältnis-Features):** Manipulation zukünftiger Bars ändert keine frühere Feature-/Entscheidungsgrundlage; `reset()` setzt Serien/Peaks/Drawdown/Positionszähler auf 0. Geprüfte Verhältnisse: KO-Puffer zu ATR, Restweg zu Mitte/SMA-Cross im Verhältnis zu aktuellem PnL und 10-$ Gebühren, Haltedauer, Drawdown.
- **Schein-Wahl:** Gewählter Schein aus 22x/30x/60x/80x bzw. konfigurierten Scheinen wird korrekt bestimmt, gezählt (Schein-Verteilung) und im Reward/State konsistent abgebildet.
- **Overwrite-Guard:** Vorhandenes `runs/a29_*`-Artefakt bricht ohne `--allow-run-overwrite` mit `FileExistsError` ab, ohne vorbestehende Inhalte zu verändern.
- **Closed vs. Open:** Abgeschlossene Trades und am Episodenende offene Positionen (`exit_reason == "eod"`) werden getrennt und exakt gezählt (`closed_trade_count` vs. `open_at_end_count`, Summe = Trades).
- **Reporting- & Plot-Lauf:** Generator erzeugt `.md` und `.png` aus den Eval-Artefakten fehlerfrei (3 Panels, Einheiten/Beschriftung); fehlende Artefakte kennzeichnen den Bericht als unvollständig statt still zu scheitern.
- **Regression:** `python -m pytest -q` (inkl. P0-Golden/Legacy-Identität) und `py_compile` grün; bestehende Runs vor/nach unverändert (SHA-256-Gegenprobe).
- **Smoke:** 1 Iteration auf synthetischen Daten läuft fehlerfrei und erzeugt alle Pflichtartefakte, bevor Hauptläufe starten.

# Kontext

- User Story: [US-8](/projekt/user-stories/us-8-strategie-verhaeltnis-optimierung-reporting.md); Feature: [F22](/features/f22-strategie-verhaeltnis-optimierung-reporting.md).
- Technische Spec: [/projekt/technische-spec.md](/projekt/technische-spec.md) (Framework `rl_trader`: `env.py`, `train_rl.py`, `eval_rl.py`; Knock-out-Scheine, 200 $ Einsatz, 10 $/Order, `1Hour`/`15Min`, OOT inkl. `AAPL` plus weiterem Ticker, Pflicht-Reporting inkl. Grafik gemäß F14/A21).
- Ausgangslage aus V6–V8 (siehe A26-Kontext): `v6_mid_base` ist die beste Gesamtbasis; breite Hebel-Gates (V8A) und früher BE/Trail (V7C/V8B) haben OOT-Ertrag/Gewinner gekostet; NVDA/GOOG/V bleiben die Verlusttreiber. A29 darf diese Lehren nicht wiederholen, sondern setzt auf Verhältnis-Features im State.
- Beobachteter Ist-Stand bei Anlage (PM, 2026-12-12): `prepared_data/` enthält `*_15Min_tool_prepared.csv` für alle neun Ticker (AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V); `rl_trader/runs/` enthält noch keinen `15Min`-/`a29_*`-Run. Ob die für `ml4t` benötigten Feature-Spalten in den 15Min-Dateien vollständig vorliegen, muss die Planungs-/Umsetzungsinventur belegen — fehlende Daten werden als Lücke dokumentiert, nicht still als neutrale Signale gewertet.
- **Offene Festlegungen (planner klärt vor Läufen):** (1) Ist A29 im Repo bereits durch ein Preset/feste Schwellen vorbestimmt? (2) Zweiter OOT-Ticker neben AAPL — Vorschlag **AMZN** (analog A28-Entscheidung, nur nach Datenverfügbarkeit, nie nach Performance); falls AMZN nicht vollständig verfügbar ist, deterministisch der nächste vollständig verfügbare Nicht-AAPL-Ticker. (3) Konkrete Verhältnis-Schwellen/Reward-Gewichte und Auswahlregel (nur Train/Val; Test/OOT nie zur Auswahl).

# Betroffene Dateien

- `rl_trader/env.py` — Verhältnis-Features, Reward (Netto-PnL/Risiko/KO), Schein-Wahl, Kausalität/`reset()`, Closed/Open-Zähler.
- `rl_trader/train_rl.py` — A29-Presets/Flags, Wiring, Overwrite-Guard für `runs/a29_*`.
- `rl_trader/eval_rl.py` — Auswertung gesamt/je Ticker/je Timeframe, `closed_trade_count` vs. `open_at_end_count`.
- `rl_trader/tests/` (additiv, neue/geänderte Testmodule), ggf. Reporting-Generator analog F14/A21.
- Neu: `rl_trader/runs/a29_*` (Run-Artefakte), `rl_trader/reports/a29_report.md`, `rl_trader/reports/a29_comparison.png`.
- Wissen: diese Aufgabe, [Aufgabenindex](/aufgaben/index.md), [Features-Überblick](/features.md), Entscheidungslog `/entscheidungen/log.md`, Projekt-Log `/log.md`.

# Ergebnisse

- **2026-12-12 — PM (Anlage):** Aufgabe A29 aus der Anweisung der Projektleitung angelegt (Kennung + Titel + Datei `a29-strategie-verhaeltnis-optimierung-reporting.md`), dazu US-8 und Feature F22. Keine Freigabe gesetzt (fail-closed; Feld fehlt) — Umsetzung erst nach `freigabe: true` durch die Projektleitung und ohne Datei-Konflikt zu A26/A28. Telegram-Konfiguration (`config.json`) fehlt im Projektroot → Statusmeldung erfolgt im Chat.
