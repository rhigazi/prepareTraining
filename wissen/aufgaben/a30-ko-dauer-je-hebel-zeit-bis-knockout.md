---
type: Task
title: 'A30: Zeit bis zum Knockout je Hebel (20/30/40/50) über alle Zeitrahmen'
description: 'Deskriptives Experiment auf den 27 CSV-Testdaten (9 Ticker × 5Min/15Min/1Hour): hypothetischer Einstieg zum Open jeder Kerze, Long und Short getrennt, reine Preisbarriere mit Abstand 1/Hebel für Hebel 20/30/40/50; gemessen werden Kerzen und Minuten bis zum ersten Barriere-Bruch — Verteilung (Median/Mittel/p10/p90, Anteile ≤1/5/20/60 Kerzen) und Überlebenskurve je Hebel × Zeitrahmen × Richtung, zensierte Einstiege ausgewiesen. Isolierte Ablage unter rl_trader/experiments/<datum>_a30_ko001/, keine Änderung an env.py/train_rl.py/eval_rl.py.'
task_status: offen
phase: 1 Konzeption
priority: hoch
assigned_to: experimenter
user_story: /projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md
feature: /features/f23-ko-dauer-je-hebel.md
owner: ai
aktuell: "PM: Konzeption erstellt (Klärungen durch Projektleitung bestätigt), Planung durch planner folgt; Freigabe ausstehend"
---

# Ziel

Herausfinden, **wie lange es vom Einstieg bis zum Knockout dauert** — für die Hebel **20, 30, 40 und 50**, getrennt nach **Zeitrahmen (`5Min`, `15Min`, `1Hour`)** und **Richtung (Long/Short)**. Die reine KO-Distanz ist bekannt (5 %), 3,33 % (30x), 2,5 % (40x), 2 % (50x) — nicht aber, ob diese Distanz im 5Min-Rauschen in wenigen Kerzen durchlaufen ist und im 1Hour-Rahmen Stunden hält.

**Festlegungen (von der Projektleitung am 2026-12-12 bestätigt):**

1. **Einstiegspunkte:** hypothetischer Einstieg zum **Open jeder Kerze**, Long und Short getrennt ausgewertet, je Hebel 20/30/40/50. Keine Strategie-Signale, keine echten Trades aus bestehenden Runs.
2. **KO-Definition:** **reine Preisbarriere** ohne Gebühren/Spread/SL/TP/BE/Trail/Zertifikatslogik — Long-KO bei `Low ≤ Einstieg × (1 − 1/Hebel)`, Short-KO bei `High ≥ Einstieg × (1 + 1/Hebel)`. Die erste bruchende Kerze ab der Einstiegskerze entscheidet.
3. **Daten:** **alle 27 CSV-Rohdateien** aus `rl_trader/raw_data/` — 9 Ticker (AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V) × `5Min`/`15Min`/`1Hour` (vgl. `TIMEFRAME_CHOICES` in `rl_trader/env.py`), nur lesend.
4. **Auswertung:** **Verteilung + Überleben**: Median, Mittelwert, p10/p25/p75/p90 der KO-Dauer (Kerzen und Minuten, nur KO-Fälle und so gekennzeichnet), Anteile KO nach ≤1/5/20/60 Kerzen, KO-Anteil und zensierter Anteil; Überlebenskurve je Hebel × Zeitrahmen (Kaplan-Meier-artig, damit Einstiege nahe dem Datenende die Kurve nicht verfälschen).

**Messkonvention (vom planner als Testfälle zu pinnen):** Einstiegskerze `i` (Preis = Open von `i`) zählt mit (`bars_to_ko = j − i + 1`, KO in der Einstiegskerze selbst = 1); zusätzlich wird die verstrichene Kalenderzeit aus den Kerzenzeitstempeln berichtet (`elapsed_min`) — der planner legt Intrabar-Detailtiefe (nur OHLC, keine Tick-/Sekundendaten) und Zeitstempel-Interpretation (`t` = Kerzenstart, gegen `env.py`/`build_series` zu prüfen) verbindlich fest und testet sie.

**Ablage:** isoliertes Experimentverzeichnis `rl_trader/experiments/<datum>_a30_ko001/` (analog A28/A29-Bäume): Auswerteskript, Tests, Ergebnis-CSV je Einstieg, Summary-CSV, Report und Grafiken. Bestehender Code (`env.py`, `train_rl.py`, `eval_rl.py`) und bestehende Runs bleiben **unverändert** — A30 ist damit konfliktfrei zu A26/A28/A29 parallelisierbar.

# Akzeptanzkriterien

- **Vollständigkeit:** Alle 27 Dateien × 9 Ticker × 3 Zeitrahmen sind inventarisiert (Datei, Zeilen, Zeitraum); jede wird verarbeitet oder hat einen dokumentierten Fehler (fail-closed statt still überspringen). Die Roh-Spalten (Zeitstempel, Open, High, Low) werden aus der tatsächlichen Datei/`build_series`-Logik belegt, nicht angenommen.
- **Korrektheit der Messung:** Barriereformeln Long/Short, erste bruchende Kerze ab Einstiegskerze, Zählung in Kerzen und Minuten sowie Umgang mit Einstiegen ohne KO (zensiert, mit Beobachtungslänge) sind durch TDD-Testfälle mit handgerechneten Erwartungswerten belegt; höhere Hebel ergeben auf synthetischen monotonen Serien nicht längere KO-Dauern als niedrigere (Monotonie-Plausibilitätscheck).
- **Ergebnis je Hebel × Zeitrahmen × Richtung:** Tabelle mit `n_einstiege`, `n_ko`, KO-Anteil, zensiertem Anteil, Median/Mittel/p10/p25/p75/p90 der Dauer in Kerzen und Minuten sowie Anteilen KO nach ≤1/5/20/60 Kerzen; ergänzend je Ticker und gepoolt je Zeitrahmen. Keine Zahl ohne Nenner.
- **Überlebenskurve:** Je Hebel × Zeitrahmen (Long/Short getrennt oder gepoolt, planner legt fest) mit korrekter Zensur-Behandlung.
- **Bericht:** `a30_ko_report.md` im Experimentverzeichnis mit Datenlage, Methode (Konventionen oben), Kerntabellen, Interpretation (z. B. „50x überlebt im 5Min-Rahmen median nur X Kerzen/Minuten, im 1Hour-Rahmen Y“) und expliziten Grenzen (OHLC statt Tickdaten, reine Barriere ohne Spread/Gebühren, überlappende hypothetische Einstiege sind keine unabhängigen Trades).
- **Isolation & Reproduzierbarkeit:** Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py` und kein Überschreiben bestehender Artefakte; Lauf ist deterministisch (gleiche Eingangsdaten → gleiche Ergebnisse, Daten-Manifest mit Dateiliste/Zeilenzahlen/Zeiträumen); bestehende Testsuite bleibt grün, neue Tests liegen additiv im Experimentverzeichnis (oder `rl_trader/tests/`, planner entscheidet).
- **Abnahme:** Tester prüft Testfälle + Stichprobe der Kennzahlen durch unabhängige Nachrechnung an einer Datei; Stand wird committet und nach GitHub gepusht (Hash im Ergebnisprotokoll). Umsetzung erst nach `freigabe: true` durch die Projektleitung (Menschen-Kanal/App) — die KI setzt `freigabe` nie.

# Testfälle (TDD)

Werden vom `planner` granular mit Handwerten ausgearbeitet (Red → Green → Refactor je Paket). Pflicht-Abdeckung der Planung: Barriereformeln Long/Short je Hebel (20/30/40/50), KO in der Einstiegskerze selbst, KO erst in Folkerze, kein KO bis Datenende (Zensur), Minuten-Umrechnung je Zeitrahmen (5/15/60), Perzentile/Median an handgerechneter Mini-Serie, Kaplan-Meier-Überleben an Mini-Beispiel mit Zensur, Monotonie der KO-Dauer über Hebel auf monotoner synthetischer Serie, Inventur aller 27 Dateien (fail-closed bei fehlender Spalte), Konsistenz Summary ↔ Roh-Ergebnis-CSV (Summenprobe), Determinismus (zwei Läufe → identische Summary).

# Kontext

- [F23: KO-Dauer je Hebel](/features/f23-ko-dauer-je-hebel.md), [US-9](/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md).
- Vorgänger/Abgrenzung: A14 (KO-/Hebel-Disziplin, distanzbasiert), A26/V9 (KO-Begrenzung in der Strategie, Env-Logik), A29 (Verhältnis-Optimierung 1Hour vs. 15Min). A30 ändert die Handelslogik nicht, sondern misst isoliert die Preisbarriere über der Zeit.
- Technik: `rl_trader/env.py` (`TIMEFRAME_CHOICES = ("1Hour", "15Min", "5Min")`, `build_series`/Rohdaten in `raw_data/`, 27 Dateien) — nur als Datenquelle/Spaltenbeleg lesen, nicht ändern. Python/pandas-Umfeld des Projekts, keine neuen Abhängigkeiten ohne vorherige Begründung.

# Betroffene Dateien

- Neu: `wissen/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md` (diese Datei), `wissen/projekt/user-stories/us-9-ko-dauer-je-hebel-zeit-bis-knockout.md`, `wissen/features/f23-ko-dauer-je-hebel.md`, Einträge in `wissen/features.md`, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/entscheidungen/log.md`.
- Neu bei Umsetzung (isoliert): `rl_trader/experiments/<datum>_a30_ko001/` (Skript, Tests, Ergebnis-/Summary-CSVs, `a30_ko_report.md`, Grafiken; genaue Namen durch planner).
- Nur lesend: `rl_trader/raw_data/*.csv` (27 Dateien), `rl_trader/env.py` (Spalten-/Zeitrahmenbeleg).
- Ausdrücklich unverändert: `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, alle bestehenden Runs/Reports.

# Ergebnisse

- 2026-12-12 (PM): Konzeption erstellt und durch die Projektleitung in 4 Punkten bestätigt (Einstieg je Kerze Long+Short; reine Preisbarriere; alle 27 Dateien; Verteilung + Überlebenskurve). Nächster Schritt: Planung durch `planner` (TDD-Pakete/Testfälle), danach Status `geplant`; Umsetzung erst nach Freigabe der Projektleitung.
