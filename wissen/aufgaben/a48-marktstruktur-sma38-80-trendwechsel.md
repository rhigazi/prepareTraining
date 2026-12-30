---
type: Task
title: 'A48: Marktstruktur (HH/HL/LH/LL) kombiniert mit SMA(38/80) – bewährte Richtungsbestimmung und gewinnbringende Nutzung?'
description: 'Empirische Prüfung der Kombination aus Marktstruktur-Regel (Higher High/ Higher Low = Aufwärtstrend, Lower High/ Lower Low = Abwärtstrend, Richtungswechsel bei Strukturbruch) und SMA(38/80) zur Marktrichtungsbestimmung: Konkordanz/Verzögerung der Verfahren, deskriptive Relevanz für Umkehrpunkte sowie kausaler Backtest mit Kosten (Val/Test/OOT, Negativkontrolle) – klare Antwort, ob die Kombination bewährt ist und netto gewinnbringend ausgenutzt werden kann.'
task_status: in Arbeit
phase: 1
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: A48 freigegeben und beauftragt; Umsetzung Marktstruktur + SMA(38/80)"
freigabe: true
---

# Ziel

Die Forschungsfrage der Projektleitung prüfen: **Ist die Kombination aus Marktstruktur-Regel (HH/HL vs. LH/LL) und SMA(38/80) eine bewährte Methode zur Bestimmung der Marktrichtung – und lässt sie sich gewinnbringend ausnutzen?**

1. **Methodische Klärung („bewährt"):**
   - **Struktur-Regel:** Swing-Highs/Lows kausal über ein Fenster `k` Bars links/rechts (Default `k=5`, variierbar 2–20); Aufwärtstrend = Higher Highs + Higher Lows (HH/HL), Abwärtstrend = Lower Highs + Lower Lows (LH/LL); Richtungswechsel entweder beim reinen Musterwechsel (erster LL nach HH/HL bzw. erster HH nach LH/LL) oder bestätigt per **Bruch** des letzten relevanten Swing-Highs/Lows (BOS/CHoCH) – beide Varianten getrennt ausweisen.
   - **SMA(38/80):** Marktrichtung als Lage (Preis über/unter SMA, `sma_fast > sma_slow` bzw. Golden/Death Cross) und ggf. Abstand in %/ATR; SMA-Perioden fest 38/80, für Robustheit variierbar.
   - **Kombination:** Übereinstimmung (Konkordanz) von Struktur- und SMA-Richtung, wie früh/spät werden Richtungswechsel erkannt (Lead/Lag in Bars), wie oft widersprechen sich die Verfahren, Vergleich **Struktur allein vs. SMA allein vs. Kombination** (z. B. nur handeln, wenn beide gleichgerichtet sind).
   - Kurze Einordnung in die bekannte Methodik (Dow-Theorie / Marktstruktur, SMA-Cross als Trendfilter) ohne Literaturbehauptungen als Empirieersatz.
2. **Deskriptive Relevanz:** Prüfen, ob Struktur, SMA und ihre Kombination Richtungswechsel/Umkehrpunkte (Turning-Point-Labels wie A45/A46) kausal oder ex post besser treffen als die Basisrate; Trefferquote, Basisrate, Lift, PR-AUC, Stichprobengrößen je Timeframe/Ticker, getrennt nach Aufwärts-/Abwärtsrichtung.
3. **Gewinnbringende Nutzung (kausaler Backtest):**
   - Handelbare Regeln (Long/Short bzw. Flat) entlang der Struktur-/SMA-Richtung, Entry bei bestätigtem Aufwärtstrend (symmetrisch short), Exit bei entgegengesetztem Signal/Richtungswechsel, optional ATR-Stop/Haltedauer; **keine** Zukunftsinformation (Leak-Test).
   - Vergleichsbaselines: Struktur allein, SMA(38/80)-Cross allein, Kombination (Konkordanzfilter), Buy & Hold bzw. Flat; identischer Rahmen, Kosten **5 bps Kommission + 1 bps Slippage** pro Positionswechsel.
   - Splits 70/15/15 + OOT-Ticker AAPL wie A45–A47; Parameter-/Regelauswahl ausschließlich auf Validation; Test/OOT einmalige Bewertung; keine Optimierung auf Test/OOT.
   - Kennzahlen netto: Rendite, Trades, Trefferquote, Max Drawdown, Profit-Faktor soweit sinnvoll, je Split und Seed; Negativkontrolle (geshuffelte/zeitlich verschobene Struktur-/SMA-Labels).
4. **Ehrliches Gesamturteil:** Explizite Antwort auf beide Fragen – (a) ist die Kombination als Methode zur Richtungsbestimmung bewährt (Konkordanz, Früherkennung, Robustheit über Timeframes/Ticker)? (b) lässt sie sich netto nach Kosten über Validation **und** Test/OOT gewinnbringend ausnutzen? Falls ein kausaler Vorteil belegt ist: Sieger als eigenes RHCharting-Modellpaket exportieren (Parameter `swing_k`, Bestätigungsmodus, `sma_fast`/`sma_slow`, optionale ATR-/Haltedauer-Parameter per `params` variierbar). Wenn nicht: negatives Ergebnis dokumentieren, **kein** neues Paket; v2.0.0 von A46 bleibt unverändert.

**Grundsätze:** kausale Berechnung, kein Lookahead, Isolation (neue Experimentmappe; A45–A47 und RHCharting-Bestand unverändert), keine Profitabilitätsbehauptung, keine Test-/OOT-Optimierung, keine erfundenen Fakten.

# Akzeptanzkriterien

- **Datenbasis:** alle 33 CSVs aus `raw_data/` (11 Ticker × 5Min/15Min/1Hour), unverändert und gitignored.
- **Struktur-Definition:** Swing-Punkte kausal aus Bars ≤ `t` (`k` Bars links/rechts, Default `k=5`, Gitter mind. {2,3,5,10}); HH/HL/LH/LL-Regel und beide Wechselvarianten (Musterwechsel vs. Bruch/CHoCH) sauber definiert und getestet; Grenzfälle gleicher Hochs/Tiefs definiert.
- **SMA(38/80):** kausal aus Bars ≤ `t`; Zustand (Preis über/unter SMA, `sma_fast > sma_slow`, Cross-Richtung, Abstand in %/ATR) dokumentiert; `sma_fast`/`sma_slow` validiert (z. B. `sma_fast < sma_slow`).
- **Methodenvergleich:** Konkordanzmatrix/Übereinstimmungsquote Struktur vs. SMA, Lead/Lag bei Richtungswechseln (Bars), Widerspruchshäufigkeit, Stabilität je Timeframe/Ticker; Struktur allein vs. SMA allein vs. Kombination.
- **Relevanzstatistik:** Trefferquote, Basisrate, Lift, PR-AUC für Aufwärts-/Abwärtsrichtung und Richtungswechsel, je Timeframe/Ticker und gepoolt, mit Stichprobengrößen und Konfidenz; keine Vermischung von Ex-post- und kausaler Sicht.
- **Backtest-Rahmen:** Kausale Regeln, reproduzierbar (Seeds), feste Entry-/Exit-Regeln, Kosten **5 bps + 1 bps** pro Positionswechsel; Kennzahlen netto, Trades, Max DD, Trefferquote je Split (Val/Test/OOT) und Seed; Vergleich mit Struktur allein, SMA allein, Kombination und Baseline.
- **Kausale Disziplin:** Nur Bars ≤ `t`; Leak-Test (Änderung von Bar `t+1` ändert Signal bei `t` nicht); Split-Guard (Test/OOT nicht für Auswahl).
- **Negativkontrolle:** Geshuffelte und zeitlich verschobene Struktur-/SMA-Labels ergeben keinen systematischen Vorteil; andernfalls Ergebnis entsprechend einordnen.
- **Urteil & Export:** Explizite Antwort auf „bewährt?" und „gewinnbringend nutzbar?" mit klarer Trennung von statistischer Relevanz und Netto-Handelbarkeit. Bei bestätigtem kausalem Netto-Vorteil über alle Splits: RHCharting-Paket (eigene ID, Manifest mit allen Parametern inkl. `swing_k`, Modus, `sma_fast`/`sma_slow`, stdlib-only, Validator/E2E grün). Sonst: kein neues Paket, Bestand unverändert.
- **OKF & Abschluss:** Bericht in der Experimentmappe, Aufgabe, Log, `features.md`, Entscheidungslog, Index, Tagesplan; Reproduktionskommandos und Hashes; keine Secrets, keine Rohdaten/Artefakte/ZIPs im Git; keine RHCharting-Interna geändert; keine Änderung an A45–A47.

# Testfälle (TDD)

- T48.01 Swing-Erkennung: Fixture mit bekannten Hochs/Tiefs liefert exakte Swing-Highs/Lows für `k`; Änderung von Bar `t+1` ändert Swing bei `t` nicht (Kausalität); `k`-Validierung.
- T48.02 Struktur-Klassifikation: Fixture liefert HH/HL/LH/LL und Trendrichtung; Musterwechsel vs. Bruch-Bestätigung (BOS/CHoCH) liefern die erwarteten Wechselzeitpunkte; Grenzfälle (gleiche Hochs/Tiefs) definiert.
- T48.03 SMA(38/80)-Zustand: kausale Berechnung, Preis-/Cross-/Spread-Features, ungültige Perioden (`sma_fast >= sma_slow`) abgelehnt.
- T48.04 Kombination/Konkordanz: Fixture mit kontrollierter Übereinstimmung liefert exakte Konkordanzquote, Widerspruchshäufigkeit und Lead/Lag in Bars.
- T48.05 Relevanzstatistik: Fixture mit kontrollierter Verteilung liefert exakte Trefferquote/Basisrate/Lift/PR-AUC für Struktur, SMA und Kombination.
- T48.06 Backtest-Mechanik: Fixture mit bekannten Preisen liefert exakte Netto-Returns, Trade-Anzahl, Max DD; Kosten 5+1 bps pro Positionswechsel korrekt; deterministisch.
- T48.07 Leak-Test & kausale Disziplin: Struktur-/SMA-/Kombinationssignale bei `t` nutzen nur Bars ≤ `t`; Split-Guard belegt, dass Test/OOT nicht für Auswahl verwendet werden.
- T48.08 Negativkontrolle: geshuffelte/verschobene Struktur- bzw. SMA-Labels erzeugen keinen systematischen Vorteil.
- T48.09 Isolation & Bestandsschutz: neue `exp_id`, Overwrite-Guard, Snapshot; A45–A47-Experiment- und Paketdateien byte-identisch.
- T48.10 Bericht/OKF/Export: ehrliches Urteil inkl. Stichproben/Grenzen; Aufgabe/Log/Features/Entscheidung/Index; falls positives Urteil: neues RHCharting-Paket mit Parameter-Overrides (Validator/E2E) grün, sonst Bestand unverändert.

# Kontext

- **Projektleitung (Chat 2026-12-30):** „… eine typische Regel unter Rädern [Tradern] ist Low low und Low high [Lower Low und Lower High] zeigen einen Abwärtstrend, Higher high und Higher low zeigen einen Aufwärtstrend, dementsprechend kann man einen Richtungswechsel feststellen, wenn ein Wechsel stattfindet." Nachfrage: „Die Frage ist, wenn man das mit SMA 38 und SMA 80 kombiniert, um die Richtung des Marktes festzulegen, ist die Kombination als Methode bewährt und lässt sie sich gewinnbringend ausnutzen?"
- **Ausgangspunkt/Bestand:** A45–A47 haben RSI-Divergenzen (mit/ohne SMA-38/80-Cross) geprüft; Ergebnis: Statistik teils positiv, kausal kein belastbarer Netto-Vorteil, RHCharting-Paket v2.0.0 (`rsi_divergence_opt`) bleibt Bestand. Diese Aufgabe prüft nun die **Struktur-Regel selbst** (HH/HL/LH/LL) und ihre Kombination mit SMA(38/80) zur Richtungsbestimmung – unabhängig von RSI-Divergenzen.
- **Daten/Parameter:** `raw_data/` (33 CSVs, gitignored); vorhandene Backtest-/Split-/Report-Infrastruktur aus A45–A47 (Experimentmappe mit `config.json`, `run_*.py`, `results/reports/`); RHCharting-Vertrag `docs/rhcharting-model-package-v1.md`, Builder/Validator/E2E aus A43/A44/A46.
- **Wichtige methodische Falle:** Swing-Punkte sind erst nach `k` Bars bestätigt (Lookahead-Gefahr, wenn ein Swing bei `t` verwendet wird, dessen rechtes Fenster erst `t+k` endet). Der Bestätigungszeitpunkt (Bruch) ist kausal zu definieren; Ex-post-Auswertungen nur klar markiert als obere Grenze. „Bewährt" heißt hier empirisch: out-of-sample netto nach Kosten über alle Splits belastbar, nicht nur In-Sample-Statistik.
- **Risikostufe:** groß/riskant (Geld-/Risikologik, Backtest, ggf. Modell/Export) → granularer TDD-Plan (planner), Umsetzung (coder), unabhängiger Reviewer und Tester; OKF gebündelt am Ende.
- **Hinweise:** Realistische Kosten (5+1 bps), Zeitraum/Timeframes wie A46/A47; mehrere `k`-Werte statt einer willkürlichen Schwelle; Struktur ist ein verzögertes, bestätigungsbasiertes Verfahren – Früherkennung vs. Bestätigung sauber trennen; Stichprobengrößen und Konfidenz mitberichten; keine Profitabilitätsbehauptung.

# Betroffene Dateien

- Neu (isoliert): `rl_trader/experiments/<neue_exp_id>/` (Struktur-/SMA-Modul, Statistik, Backtest, Config, Results, Reports, README; große Artefakte gitignored soweit nötig).
- Tests: `tests/test_marktstruktur_sma_a48.py`, ggf. `tests/test_rl_marktstruktur_sma_a48.py`, ggf. `tests/test_rhcharting_package_marktstruktur_a48.py` (nur falls Export).
- Nur falls positiv und exportiert: `rhcharting_package/<neue_id>/` + Builder/Validator-/E2E-Anpassung; sonst unverändert.
- Lesend: `raw_data/`, `rl_trader/experiments/20261230_a45_rsi_divergence001/`, `rl_trader/experiments/20261230_a46_rsi_divergence002/`, `rl_trader/experiments/20261230_a47_rsi_cross_filter003/`, `rhcharting_package/rsi_divergence_opt_v2/`, `docs/rhcharting-model-package-v1.md`.
- OKF: diese Aufgabe, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/features.md`, `wissen/entscheidungen/log.md`, `wissen/sessions/tagesplan.md`.

# Ergebnisse

- **2026-12-30 — Annahme (PM):** Aufgabe A48 aus der Chat-Frage der Projektleitung angelegt und definiert; Abgrenzung zu A45–A47 präzisiert (Marktstruktur HH/HL/LH/LL + SMA 38/80 zur Richtungsbestimmung, „bewährt" = empirisch out-of-sample nach Kosten belastbar, „gewinnbringend" = kausaler Netto-Vorteil über alle Splits). `freigabe: false` – wartet auf ausdrücklichen Freigabeauftrag der Projektleitung; noch nicht beauftragt.
- **2026-12-30 — Freigabe & Beauftragung (PM):** Projektleitung hat per Chat freigegeben („freigaben erteilt A48 Session ist vorhanden“); `freigabe: true` eingetragen und protokolliert. Session `ses_d3a65c3ffffdvYfAoADyryd6Zb` (Titel „A48“) vorhanden, per Startprompt beauftragt; Aufgabe geclaimt.
- **2026-12-30 — Umsetzung (coder, isolierte Mappe `rl_trader/experiments/20261230_a48_marktstruktur_sma004/`):** Neue Module `marktstruktur.py` (kausale Swing-Erkennung mit Bestätigung `i+k` und eindeutigen Extrema, HH/HL/LH/LL, Wechsel `pattern` vs. `break`/BOS/CHoCH, kausaler SMA(38/80)-Kontext, Konkordanz/Lead-Lag, `swing_high_low`-Relevanzstatistik mit Wilson-KI, deterministischer Backtest mit 5+1 bps, ATR-Stop/Haltedauer) und `a48_experiment.py` (33 CSVs, Splits 70/15/15 + OOT AAPL, Kandidatenwahl auf Val über `swing_k` {2,3,5,10} × Modus × Exit-Optionen, einmalige Test/OOT-Bewertung, Negativkontrolle geshuffelt/verschoben mit Seeds 42/43/44, Urteil/Report) plus `run_a48.py`, `config.json`, `README.md`; A45–A47 und RHCharting-Bestand byte-identisch unverändert (per Hash-Test belegt). 10 fokussierte Tests (T48.01–T48.10) grün.
- **Befunde (ehrlich):** Gewählt auf Validation `swing_k=2`, `mode=pattern`, `max_hold_bars=None`, `atr_stop_mult=0.0`. Konkordanz kausal 58,05 % (36.313/62.551 beidseitig gerichtete Bars; 15Min 59,13 %/1Hour 57,20 %/5Min 57,80 %), Widerspruch 41,95 %; Lead Struktur vor SMA Ø ~24,6 Bars (up)/~24,8 (down), SMA vor Struktur Ø ~22,0 Bars. Relevanz H=6: Kombination `pattern` n=1.241, Trefferquote 27,07 % (95%-KI 24,68–29,62 %) vs. Basisrate 31,83 %, Lift 0,851, PR-AUC 0,315; Struktur `pattern` Lift 0,825, SMA-Cross 0,858, Bruch 0,46–0,47, Ex-post-Struktur `pattern` (Lookahead) 26,72 %/Lift 0,849. Backtest netto (5+1 bps): Kombination `pattern` Val +1,571 % (8,5 Ø Trades)/Test −2,148 % (8,7)/OOT −7,764 % (53,0); Struktur `pattern` +1,085 %/−3,096 %/−6,172 %; SMA +1,869 %/−1,251 %/−9,856 %; Buy & Hold +0,097 %/+1,905 %/+11,969 %; Flat 0/0/0; Bruch-Kombination +0,606 %/+0,304 %/−12,721 %. Negativkontrolle ok=True (kein systematischer Vorteil). **Urteil:** (a) Kombination als Methode **nicht belastbar bestätigt** (mehrheitlich konkordant, aber Relevanzlift < 1 und keine Stabilität), (b) **nicht netto gewinnbringend nutzbar** über Validation, Test und OOT; **kein neues RHCharting-Paket, v2.0.0 unverändert**.
- **Belege/Reproduktion:** `python3 rl_trader/experiments/20261230_a48_marktstruktur_sma004/run_a48.py --out-dir rl_trader/experiments/20261230_a48_marktstruktur_sma004/results/run001` (ca. 46 s CPU; vorhandenes Ziel nur mit `--allow-overwrite`) erzeugt `results/run001/{results.json,selected_params.json,comparison.csv}` und `results/reports/a48_marktstruktur_sma_report.md`; Datenbasis 33 CSVs, kombinierter SHA-256 `3884649ce99df6211c0ddc4d8174343bd818c051990418f1480d17bcb3ecd992`, Code-Hashes in `source_manifest.json`. Tests: `tests/test_marktstruktur_sma_a48.py` (T48.01–T48.08, 8 passed) und `tests/test_rl_marktstruktur_sma_a48.py` (T48.09–T48.10, 2 passed) → **10 passed**.
- **2026-12-30 — Nacharbeit nach Review (coder):** Drei Muss-Befunde behoben: (M1) `equity_before_entry` wird im Entry-Block vor der Einstiegskosten-Buchung gesetzt; `trade_net` ist damit die individuelle Trade-Rendite relativ zum Equity vor Einstieg (vorher kumuliertes Equity − 1 ab Trade 2). Mehrfach-Trade-Regressionstest (Verlust vor Gewinn: `net_return`, `hit_rate`, `profit_factor`) in T48.06; korrigierte Backtest-Trefferquoten z. B. Kombination Test 40,23 %, OOT 35,85 %, PF 1,55/0,81; Netto-Renditen unverändert. (M2) `average_precision_binary` auf Tie-Gruppen (wie A46/A47) umgestellt, reihenfolgeunabhängig; T48.05 angepasst; neue PR-AUC-Werte (Kombination 0,315, Struktur 0,314, SMA 0,315, Ex-post 0,314) und alle OKF-/Report-Zahlen aktualisiert; Lift/Urteil unverändert negativ. (M3) `config.json` per Negationsregel in `.gitignore` für die A48-Mappe freigegeben und getrackt; `write_source_manifest` wird in `run_experiment` automatisch aufgerufen; T48.09 prüft Manifest und getrackte Konfiguration. Zusätzlich: Report mit Negativkontrolle OOT, Relevanz je Ticker und KI je Timeframe, ohne doppelte combination-Zeile, mit ATR-Fill- und Lead/Lag-Limitation; `valid_future` auf vollständiges Fenster `i+h < n` korrigiert; Basis-Rohzähler mitgeführt (kein `round(rate*n)`); Split-Guard-Test belegt, dass die Auswahl nur `pools["val"]` liest; Export-Kriterium um Buy & Hold ergänzt; Fallzahlen/Zahlen neu erzeugt und Report/README/OKF konsistent aktualisiert. Fokussierte Tests: **10 passed** (inkl. neuer Regressionstests); Lauf/Report/Zahlen neu erzeugt, lokal committed.
- **OKF:** Neues Feature [F37](../features/f37-marktstruktur-sma38-80.md), `features.md`, Entscheidungslog, Projekt-Log, Aufgabenindex aktualisiert; `task_status`/Tagesplan nicht editiert (Master-Hoheit), Abnahme durch Projektleitung offen. Keine neuen Abhängigkeiten, keine Secrets, Rohdaten/Artefakte nicht im Git.
