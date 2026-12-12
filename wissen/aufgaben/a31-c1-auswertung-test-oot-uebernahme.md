---
type: Task
title: 'A31: Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/'
description: 'Diagnostische Auswertung der eingefrorenen C1-Läufe aus A29 (a29_c1_1h, a29_c1_15m; 200 $, 10 $/Order, ml4t) auf test und oot (AAPL, AMZN) je Timeframe/Ticker inkl. Diagnose 100-%-80x/0-BE-Stops, aktualisierter A29-Bericht + Grafik (300 DPI, 4 Pflichtbausteine); Übernahme der Baum-Module nach rl_trader/ nur mit gesondertem Gate 2.'
task_status: offen
phase: 1 Konzeption
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-10-c1-auswertung-test-oot.md
feature: /features/f24-c1-test-oot-auswertung.md
owner: ai
aktuell: "PM: Aufgabe angenommen, Push läuft; Planung folgt, Umsetzung erst nach Freigabe (Übernahme nach rl_trader/ gesondert Gate 2)"
freigabe: true
---

# Ziel

Folge-Aufgabe im Anschluss an **A29** (zur Abnahme vorgelegt, Commit `c667387`; Baum `rl_trader/experiments/20261212_a29_ratio001/`): Auswertung der eingefrorenen **`C1`-Läufe** (`a29_c1_1h`, `a29_c1_15m`; 200 $ Einsatz, 10 $/Order, `ml4t`) auf **`test`** und **`oot`** (`AAPL`, `AMZN`) sowie — nur bei gesonderter Freigabe — die Übernahme der Baum-Module nach `rl_trader/`.

Es werden **keine neuen Trainingsläufe** ausgeführt und **keine Parameter** nach test/oot-Ergebnissen verändert (keine Auswahl/Fishing auf den finalen Splits). Alle Kennzahlen stammen direkt aus den vorhandenen C1-Evaluationsartefakten; fehlende Werte/Artefaktlücken sind explizit auszuweisen (keine erfundenen Werte).

# Schutz-, Freigabe- & Transparenzregeln

- **Bestandsschutz:** Alle vorhandenen Runs (`v2_*` bis `v9_*`, `ko*`, `*_1h_15m`) und die im A29-Abschluss gesicherten Bestandsdateien bleiben unberührt; Overwrite-Guard (`FileExistsError` ohne `--allow-run-overwrite`) und P0-Golden (170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0) müssen grün bleiben. Die A29-Run-Artefakte im Baum werden nicht überschrieben — A31 arbeitet berichts-/auswertungsseitig auf Kopien bzw. lesend darauf.
- **Gate 1 (Auswertung):** Umsetzung erst nach `freigabe: true` für A31 durch die Projektleitung (Menschen-Kanal/App; die KI setzt `freigabe` nie; fehlendes Feld = nicht freigegeben, fail-closed). Keine Wellenzuordnung vorgesehen.
- **Gate 2 (Übernahme nach `rl_trader/`, gesondert):** Ein Zurückkopieren von Baum-Modulen oder Run-Artefakten nach `rl_trader/` darf nur mit ausdrücklicher, gesonderter PM-/Projektleitungs-Freigabe erfolgen, die im Entscheidungslog festgehalten wird — die A31-Aufgaben-Freigabe (Gate 1) deckt die Übernahme **nicht** ab. Zusätzlich muss Kollisionsfreiheit zu parallelen Änderungen anderer Aufgaben an `env.py`/`train_rl.py`/`eval_rl.py` (A26 geplant, A28 im Review, A30 in Umsetzung im eigenen Baum) zum Übernahmezeitpunkt geprüft sein. Ohne Gate 2 wird A31 mit der Auswertung abgeschlossen; der Übernahme-Schritt entfällt ersatzlos (keine stillschweigende Teilübernahme).

# Akzeptanzkriterien

- **Kennzahlen aus den C1-Artefakten:** Je Split (`test`, `oot`), Timeframe (`1Hour` vs. `15Min`) und Ticker (`AAPL`, `AMZN` sowie die im Lauf vorhandenen Ticker inkl. `NVDA`, `GOOG`, `V`): Return (%), MaxDD (%), Trades, Win-Rate (%), Ø Haltedauer, KOs, KO-Rate (%), `MID_EXIT`/Ziel-Exits, `BE_STOP`, Fees ($) / Gross ($) / Net ($), Fee/Gross-Verhältnis, Schein-Verteilung (22x/30x/60x/80x) sowie getrennte Zählung abgeschlossener Trades vs. am Episodenende offener Positionen (`open_at_end`/`eod`). Quelle je Wert benannt (`eval_metrics.json`/`by_ticker_*`/`by_timeframe_*`/`trades_*`/`per_series_*` unter `runs/a29_c1_*/eval/` im A29-Baum); fehlende Felder als Lücke ausgewiesen.
- **Diagnose der Paket-6-Auffälligkeiten:** (a) 100-%-80x-Anteil & 0 BE-Stops: Wirkung der starken 80x-Konzentration und fehlender BE-Stops auf `test` und `oot` (AAPL vs. AMZN) bei Drawdowns, KO-Raten und Gebührenlast (20 $ Round-Trip je Trade) — mit Nennern (Trade-/Serienzahlen), ohne Kausalitätsbehauptung aus reinen Verteilungen. (b) Timeframe- & Ticker-Vergleich: `1Hour` vs. `15Min` vor dem Hintergrund der `val`-Werte von C1 (1Hour +2.146,69 $ Net, 15Min −349,18 $ Net) sowie Einordnung von AAPL, AMZN und risikobehafteten Tickern wie NVDA, GOOG, V.
- **Bericht & Grafik aktualisiert:** `reports/a29_report.md` und Multi-Panel-Vergleichsgrafik (300 DPI) im A29-Baum enthalten die test-/oot-Ergebnisse (AAPL/AMZN) und die vier Pflichtbausteine: **Ausgangslage & Eingriff**, **Wirkungs-Text**, **passendes Bild/Diagramm mit Einheiten/Vergleichsbezug**, **Bild-/Mechanik-Erklärung**. Wo `C1` auf `test` bzw. `oot` geholfen oder geschadet hat, ist klar benannt (Wirkungs- statt Scheingenauigkeit); Stichproben-/Datenlücken sind benannt. Generator-Lauf deterministisch, Unvollständigkeit wird korrekt ausgewiesen statt mit Nullen/Werten gefüllt.
- **Übernahme (nur Gate 2):** Falls freigegeben: Zielpfade und betroffene Dateien vorab prüfen (Diff Baum ↔ `rl_trader/`), additiv/seriell vorgehen (keine Überschreibung fremder paralleler Änderungen), `cd rl_trader && python -m pytest -q` und `python -m py_compile env.py train_rl.py eval_rl.py` grün; P0-Golden/Legacy unverändert. Ohne Gate 2: kein einziger Schreibzugriff nach `rl_trader/`.
- **Abschluss:** Relevante Wissens-/Log-Dateien aktualisiert (diese Aufgabe, `features.md`, Entscheidungslog, Projekt-Log), Änderungen committet und nach GitHub gepusht (Commit-Hash im Ergebnisprotokoll); Statusmeldung über `tools/telegram_send.py` — fehlt `config.json` (Ist-Stand bei Anlage), wird die Meldung im Chat dokumentiert.

# Testfälle (TDD)

Vorläufige Struktur vom PM — der `planner` schärft. A31 ist eine Auswertungs-/Bericht-Aufgabe **ohne neue Trainingsläufe**; vorhandene Suiten (Baum: 232 Tests; Original: P0-Golden) bleiben grün.

- **Kennzahlen-Herkunft:** Jede berichtete Zahl ist per Skript/Test gegen `eval_metrics.json` bzw. die CSV-Aggregate der C1-Läufe reproduzierbar (Stichproben je Split/TF/Ticker inkl. Return/MaxDD/Fee-Gross/closed-open); fehlende Felder erscheinen als Lücke, nicht als 0.
- **Diagnose-Nenner:** 80x-Anteil, BE_STOP=0 und KO-Raten werden mit Trade-/Serienzahlen je Split/TF/Ticker belegt; Gegenprobe AAPL vs. AMZN (`oot`) und NVDA/GOOG/V (`test`).
- **Generator/Regression:** Aktualisierter Generator erzeugt `a29_report.md` + `a29_comparison.png` (300 DPI) fehlerfrei aus den C1-Artefakten; bestehende Baum-Tests + P0-Golden grün (`pytest -q` im Baum; bei Gate 2 zusätzlich volle Suite in `rl_trader/`).
- **Schutz:** Hash-/Status-Gegenprobe: Bestands-Runs und A29-Run-Artefakte vor/nach unverändert (kein `a29_*` neu im Original-`rl_trader/runs/` ohne Gate 2); Overwrite-Guard intakt.
- **Gate-2-Checks (nur falls freigegeben):** Diff-Inventur Baum ↔ Zielpfade, Kollisionsprüfung zu A26/A28/A30, volle Suite + `py_compile` in `rl_trader/` grün.

# Kontext

- Vorgänger: [A29](/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md) (`zur Abnahme`; C1 = Ratio-Läufe `a29_c1_1h`/`a29_c1_15m`, Auswahl nur über `val`; `val`-Netto 1Hour +2.146,69 $, 15Min −349,18 $; Schein-Verteilung überall 100 % 80x, BE-Stops 0 — Manifest `A29_PAKET6_MANIFEST.md` im Baum). A31 baut auf den eingefrorenen Artefakten auf und ändert keine Läufe.
- User Story: [US-10](/projekt/user-stories/us-10-c1-auswertung-test-oot.md); Feature: [F24](/features/f24-c1-test-oot-auswertung.md).
- Datenbasis (nur lesend): `rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_1h/eval/` und `.../a29_c1_15m/eval/` (`eval_metrics.json`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`), Generator `generate_a29_report.py` im Baum, Bericht/Grafik `reports/a29_report.md` / `reports/a29_comparison.png`.
- Konfliktlage: A26 (`geplant`) und A28 (`im Review`) berühren voraussichtlich `env.py`/`train_rl.py`/`eval_rl.py`; A30 läuft isoliert im eigenen Baum. Die Auswertung in A31 ist davon konfliktfrei (Baum, lesend); allein die optionale Übernahme (Gate 2) ist zeitlich zu sequenzieren.
- **Offene Punkte für den `planner`:** exakte Diagnosemetriken/-tabellen für die 80x-/BE-Frage (mit Nennern), Panel-Anpassungen der Grafik für test/oot-Tiefe, und die präzise Gate-2-Checkliste (Zielliste, Diff-Verfahren, Abbruchkriterien bei Kollision).

# Betroffene Dateien

- `rl_trader/experiments/20261212_a29_ratio001/` — Auswertungs-/Generator-Anpassungen (nur im Baum), `reports/a29_report.md`, `reports/a29_comparison.png`; `runs/a29_c1_*/eval/` nur lesend.
- Nur bei Gate 2: `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py` (additiv/seriell), ggf. `rl_trader/tests/` (additiv), ggf. `rl_trader/reports/` — vorher Diff-Inventur im Ergebnisprotokoll.
- Wissen: diese Aufgabe, [Aufgabenindex](/aufgaben/index.md), [Features-Überblick](/features.md), Entscheidungslog `/entscheidungen/log.md`, Projekt-Log `/log.md`.

# Ergebnisse

- **2026-12-12 — PM (Anlage):** Aufgabe A31 als Folge-Aufgabe zu A29 aus der Anweisung der Projektleitung angelegt (nächste freie Kennung — A30 ist die KO-Dauer-Aufgabe), dazu US-10 und Feature F24. Keine Freigabe gesetzt (fail-closed; Feld fehlt) — Auswertung erst nach `freigabe: true` durch die Projektleitung; Übernahme nach `rl_trader/` zusätzlich nur mit gesondertem Gate 2 (Entscheidungslog). Telegram-Konfiguration (`config.json`) fehlt im Projektroot → Statusmeldung erfolgt im Chat.
