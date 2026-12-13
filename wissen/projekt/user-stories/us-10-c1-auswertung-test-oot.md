---
type: User Story
title: 'US-10: Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/'
description: Die eingefrorenen C1-Läufe aus A29 werden auf test und oot (AAPL+AMZN) je Timeframe/Ticker diagnostisch ausgewertet (80x-Konzentration, 0 BE-Stops, Gebührenlast), der A29-Bericht/die Grafik werden mit Wirkungsanalyse aktualisiert — eine Übernahme der Baum-Module nach rl_trader/ erfolgt nur mit gesonderter Freigabe.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich nach A29 eine belastbare Diagnose der C1-Ergebnisse auf `test` und `oot`, damit klar ist, wo der Ratio-Eingriff auf den finalen Splits geholfen oder geschadet hat (insbesondere 100-%-80x und 0 BE-Stops bei AAPL vs. AMZN), ohne nach Test/OOT-Ergebnissen Parameter zu drehen — und eine spätere Übernahme nach `rl_trader/` nur unter gesonderten Schutzbedingungen erfolgt.

# Akzeptanzkriterien

- Alle Kennzahlen stammen direkt aus den vorhandenen C1-Artefakten (`a29_c1_1h`, `a29_c1_15m` im A29-Baum): je Split (`test`, `oot`), Timeframe (`1Hour`/`15Min`) und Ticker (AAPL, AMZN + vorhandene inkl. NVDA, GOOG, V) Return (%), MaxDD (%), Trades, Win-Rate (%), Ø Haltedauer, KOs, KO-Rate (%), MID_EXIT/Ziel-Exits, BE_STOP, Fees/Gross/Net ($), Fee/Gross, Schein-Verteilung (22x/30x/60x/80x), closed vs. open_at_end (`eod`). Fehlende Werte/Lücken werden explizit ausgewiesen, nichts erfunden.
- Diagnose der Auffälligkeiten: Auswirkung der 100-%-80x-Konzentration und 0 BE-Stops auf Drawdowns, KO-Raten und Gebührenlast (20 $ Round-Trip) auf `test`/`oot` (AAPL vs. AMZN); Timeframe-/Ticker-Vergleich (C1-`val`: 1Hour +2.146,69 $, 15Min −349,18 $) inkl. Einordnung NVDA/GOOG/V.
- Bericht `a29_report.md` und Vergleichsgrafik (300 DPI) im A29-Baum sind mit den vier Pflichtbausteinen aktualisiert (Ausgangslage & Eingriff, Wirkungs-Text, Bild/Diagramm mit Einheiten/Vergleichsbezug, Bild-/Mechanik-Erklärung) — Wirkungs- statt Scheingenauigkeit, Stichproben-/Datenlücken benannt.
- Bestandsschutz: bestehende Runs (`v2_*`–`v9_*`, `ko*`, `*_1h_15m`) und A29-Bestandsdateien unberührt; Overwrite-Guard und P0-Golden grün.
- Übernahme nach `rl_trader/` nur mit gesonderter ausdrücklicher PM-/Projektleitungs-Freigabe (Gate 2, im Entscheidungslog festgehalten) und ohne Kollision mit parallelen Änderungen an `env.py`/`train_rl.py`/`eval_rl.py`; vorher Zielpfade prüfen, additiv/seriell vorgehen, `cd rl_trader && python -m pytest -q` + `py_compile` grün.
- Abschluss: Wissens-/Log-Dateien aktualisiert, committen + pushen (Hash angegeben); Telegram-Meldung über `tools/telegram_send.py` bzw. fehlende `config.json` im Chat dokumentieren.

# Technische Hinweise

- Datenbasis ausschließlich: `rl_trader/experiments/20261212_a29_ratio001/runs/a29_c1_1h/eval/` und `a29_c1_15m/eval/` (`eval_metrics.json`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`) sowie Manifest `A29_PAKET6_MANIFEST.md`; keine neuen Trainingsläufe, keine Parameteränderung, keine Auswahl nach test/oot.
- Generator: `generate_a29_report.py` im A29-Baum (C1-Paar-Eingabe eingefroren, disjunkt je TF).
- Gate 2 (Übernahme) ist von der Aufgaben-Freigabe getrennt; die Auswertung (Gate 1) darf ohne Gate 2 abgeschlossen werden.
