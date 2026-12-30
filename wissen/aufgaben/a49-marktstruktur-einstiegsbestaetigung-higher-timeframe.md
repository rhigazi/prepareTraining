---
type: Task
title: 'A49: Marktstruktur als Einstiegsbestätigung im übergeordneten Trend – SMA5/SMA10-Segmente + SMA38/SMA80 (Multi-Timeframe)'
description: 'Prüft die Hypothese der Projektleitung, dass die Marktstruktur aus SMA5/SMA10-Cross-Segmenten (HH/HL/LH/LL) nicht als Frühindikator, sondern als Einstiegsbestätigung im übergeordneten Trend (SMA38/SMA80) dient: Long, wenn der übergeordnete Trend aufwärts ist und die untergeordnete Struktur nach einem Abwärtssegment auf HH/HL dreht (Pullback-Ende), Short symmetrisch; Exit-Varianten, kausaler Backtest 5+1 bps, Splits Val/Test/OOT, Negativkontrolle, Vergleich mit Baselines.'
task_status: zur Abnahme
phase: 7
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: A49 Nacharbeit Review-Hinweise umgesetzt; Multi-Timeframe-Einstiegsbestätigung negatives Ergebnis, kein neues Paket; zur Abnahme"
freigabe: true
---

# Ziel

Die Hypothese der Projektleitung prüfen: **Marktstruktur aus SMA5/SMA10-Cross-Segmenten ist kein Frühindikator, sondern eine Einstiegsbestätigung im übergeordneten Trend (SMA38/SMA80).** Also: der übergeordnete Trend gibt die Richtung vor, ein bestätigter Struktur-Richtungswechsel auf der untergeordneten Ebene bestätigt den Einstieg (z. B. Long im Aufwärtstrend, wenn die untergeordnete Struktur nach einem Abwärtssegment auf HH/HL dreht = Pullback-Ende; Short symmetrisch).

1. **Zeitebenen (beide prüfen):**
   - **Hauptfokus Multi-Timeframe:** übergeordneter Trend = SMA38/SMA80 auf **1Hour**, Einstiegsbestätigung = Struktur aus SMA5/SMA10-Segmenten auf **15Min** bzw. **5Min** (gleiche Ticker). HTF-Zustand kausal aus dem letzten **abgeschlossenen** 1Hour-Bar auf den LTF-Zeitstempel gemappt (kein Lookahead).
   - **Kontrollvariante Same-Timeframe:** SMA38/SMA80 auf derselben Serie roh als übergeordneter Trend, Struktur aus SMA5/SMA10-Segmenten derselben Serie.
2. **Struktur (LTF, wie A48 korrigiert):** Vier SMAs auf Close (5/10/38/80); Segmente zwischen SMA5/SMA10-Crosses: SMA5 > SMA10 → lokales High = höchstes High im Segment, SMA5 < SMA10 → lokales Low = tiefstes Low im Segment; Bestätigung erst am nächsten SMA5/SMA10-Cross (kausal); benachbarte Highs/Lows → HH/LH/HL/LL (EQ definiert); Strukturwechsel = Wechsel von bearish (LH/LL) auf bullish (HH/HL) bzw. umgekehrt, `switch_up`/`switch_down` wie A48.
3. **Einstiegsregel:**
   - **Long:** übergeordneter Trend ist aufwärts (SMA38 > SMA80) **und** die untergeordnete Struktur wechselt von bearish auf bullish (erster bestätigter `switch_up` nach einem Abwärtssegment/Pullback). 
   - **Short:** übergeordneter Trend abwärts (SMA38 < SMA80) **und** untergeordnete Struktur wechselt von bullish auf bearish (`switch_down`).
   - Kein Einstieg gegen den übergeordneten Trend; keine Einstiege bei initialer Struktur ohne vorherigen Gegenwechsel (Startzustand definiert).
4. **Exit-Varianten (auf Validation auswählen, nicht auf Test/OOT):**
   - Ausstieg beim entgegengesetzten LTF-Strukturwechsel,
   - Ausstieg beim Wechsel des übergeordneten Trends (SMA38/80-Cross),
   - ATR-Stop (z. B. 2×ATR) und/oder Zeitstop/Max-Haltedauer,
   - Kombinationen (Gitter) mit identischem Rahmen.
   - Richtungswechsel (Long→Short) nur, wenn die jeweilige Einstiegsbedingung erfüllt ist; sonst Flat.
5. **Backtest & Vergleich:**
   - Kausaler Backtest, Kosten **5 bps Kommission + 1 bps Slippage** pro Positionswechsel, Entry/Exit am Close der Signalbar (oder definiert und getestet), Positionsgröße 1, Long/Short/Flat.
   - Splits 70/15/15 + OOT-Ticker AAPL wie A45–A48; Auswahl ausschließlich Validation; Test/OOT einmalig; keine Optimierung auf Test/OOT.
   - Baselines: Buy & Hold, Flat, SMA38/SMA80-Cross allein (HTF bzw. same TF), Struktur allein (LTF-Switches), A48-Kombination (gleiche Zeitreihe ohne HTF), sowie Multi-Timeframe-Einstiegsbestätigung.
   - Kennzahlen netto: Rendite, Trades, Trefferquote, Profit-Faktor, Max Drawdown, je Split und Seed; Negativkontrolle (geshuffelte/zeitlich verschobene Struktur- bzw. HTF-Trend-Labels).
6. **Ehrliches Gesamturteil:** Explizite Antwort: Bestätigt der kausale Multi-Timeframe-Einstiegstest die Hypothese „Strukturwechsel als Einstiegsbestätigung im übergeordneten Trend“? Zeigt die Kombination netto nach Kosten über Validation **und** Test/OOT einen belastbaren Vorteil gegenüber den Baselines (insbesondere Buy & Hold)? Falls ja: Sieger als neues RHCharting-Modellpaket exportieren (Parameter SMA-Perioden, Bestätigungsmodus, Exit-Parameter per `params` variierbar, Validator/E2E grün). Falls nein: negatives Ergebnis ehrlich dokumentieren, **kein** neues Paket; Bestand (v2.0.0) unverändert.

**Grundsätze:** kausale Berechnung, kein Lookahead (insbesondere HTF-Mapping nur abgeschlossene HTF-Bars), Isolation (neue Experimentmappe; A45–A48 und RHCharting-Bestand unverändert), keine Profitabilitätsbehauptung, keine Test-/OOT-Optimierung, keine erfundenen Fakten.

# Akzeptanzkriterien

- **Datenbasis:** alle 33 CSVs aus `raw_data/` (11 Ticker × 5Min/15Min/1Hour), unverändert und gitignored; Multi-Timeframe-Paarung je Ticker (1Hour→15Min, 1Hour→5Min) sauber über Zeitstempel, inkl. definierter Behandlung von Lücken/Fehlzeiten.
- **Struktur-Definition:** SMA5/SMA10-Segmente kausal (Bestätigung am nächsten Cross), höchstes High / tiefstes Low je Segment, HH/LH/HL/LL/EQ, `switch_up`/`switch_down`; identisch zur validierten A48-Logik (`sma005`) bzw. nachvollziehbar übernommen/getestet.
- **HTF-Trend:** SMA38/SMA80 auf 1Hour kausal; Mapping auf LTF nur mit abgeschlossenem HTF-Bar (Leak-Test: Änderung eines HTF-Bars nach `t` ändert LTF-Signal bei `t` nicht); Initialzustand/Warmup definiert.
- **Einstiegsregel:** Long nur bei HTF up + LTF `switch_up` (aus bearish), Short nur bei HTF down + LTF `switch_down` (aus bullish); keine Einstiege ohne vorherigen Gegenwechsel; genau definierte und getestete Grenzfälle (Switch auf Cross-Bar, HTF-Cross auf derselben Bar, erste Bars).
- **Exit-Varianten:** definiertes, begrenztes Gitter (entgegengesetzter LTF-Switch, HTF-Trendwechsel, ATR-Stop, Max-Haltedauer, Kombinationen); Auswahl nur Validation; Test/OOT einmalig.
- **Backtest-Rahmen:** Kosten **5 bps + 1 bps** pro Positionswechsel; Kennzahlen netto, Trades, Trefferquote, Profit-Faktor, Max Drawdown je Split (Val/Test/OOT) und Seed; deterministisch; Trade-Renditen je Trade korrekt (Mehrfach-Trade-Regressionstest).
- **Vergleich:** Multi-Timeframe-Hypothese vs. Buy & Hold, Flat, SMA38/80 allein, Struktur allein, A48-Kombination; je Timeframe/Ticker und gepoolt; Stichprobengrößen und Konfidenz.
- **Kausale Disziplin:** Nur Bars ≤ `t`, HTF nur abgeschlossene Bars; Leak-Test (Bar `t+1` ändert Signal bei `t` nicht); Split-Guard (Test/OOT nicht für Auswahl).
- **Negativkontrolle:** Geshuffelte/zeitlich verschobene Struktur- bzw. HTF-Labels erzeugen keinen systematischen Vorteil; Ergebnis entsprechend einordnen.
- **Urteil & Export:** Explizite Antwort auf die Hypothese mit klarer Trennung von Trefferquote und Netto-Handelbarkeit. Bei bestätigtem kausalem Netto-Vorteil über alle Splits: neues RHCharting-Paket (eigene ID, stdlib-only, Manifest/Validator/E2E grün, Parameter per `params` variierbar). Sonst: kein neues Paket, Bestand unverändert.
- **OKF & Abschluss:** Bericht in der Experimentmappe, Aufgabe, Log, `features.md`, Entscheidungslog, Index, Tagesplan; Reproduktionskommandos und Hashes; keine Secrets, keine Rohdaten/Artefakte/ZIPs im Git; keine RHCharting-Interna geändert; keine Änderung an A45–A48.

# Testfälle (TDD)

- T49.01 SMA5/SMA10-Segmente & Struktur: Fixture liefert exakte Segmente/Highs/Lows und HH/HL/LH/LL; Kausalität (Bestätigung erst am nächsten Cross); EQ-Grenzfälle.
- T49.02 HTF-Mapping: 1Hour-SMA38/80-Zustand wird nur mit abgeschlossenem HTF-Bar auf 15Min/5Min gemappt; Änderung eines späteren HTF-Bars ändert Signal bei `t` nicht (Leak-Test); Lückenbehandlung dokumentiert/getestet.
- T49.03 Einstiegsregel: Fixture liefert Long nur bei HTF up + LTF `switch_up` aus bearish, Short symmetrisch; kein Einstieg gegen HTF-Trend; kein Einstieg ohne vorherigen Gegenwechsel; Grenzfälle (gleiche Bar) getestet.
- T49.04 Exit-Varianten & Auswahl: definiertes Gitter (LTF-Switch, HTF-Wechsel, ATR-Stop, Max-Haltedauer, Kombinationen) wird exakt geprüft; Auswahl nur auf Validation.
- T49.05 Backtest-Mechanik: Fixture mit bekannten Preisen liefert exakte Netto-Returns, Trade-Anzahl, Max DD; Kosten 5+1 bps pro Positionswechsel korrekt; deterministisch; Mehrfach-Trades (Verlust vor Gewinn) prüfen `net_return`, `hit_rate`, `profit_factor`.
- T49.06 Relevanz/Statistik (falls berichtet): Trefferquote/Basisrate/Lift/PR-AUC korrekt und tie-invariant; Aufwärts-/Abwärtsrichtung getrennt.
- T49.07 Split-Disziplin & Leak-Test: Test/OOT nicht für Parameter-/Exit-Auswahl; Signale bei `t` nutzen nur Bars ≤ `t` (inkl. HTF); Split-Guard-Test.
- T49.08 Negativkontrolle: geshuffelte/verschobene Struktur- bzw. HTF-Labels erzeugen keinen systematischen Vorteil.
- T49.09 Isolation & Bestandsschutz: neue `exp_id`, Overwrite-Guard, Snapshot/Hash; A45–A48-Experiment- und Paketdateien byte-identisch; `config.json` getrackt.
- T49.10 Bericht/OKF/Export: ehrliches Urteil inkl. Stichproben/Grenzen; Aufgabe/Log/Features/Entscheidung/Index; falls positives Urteil: neues RHCharting-Paket mit Parameter-Overrides (Validator/E2E) grün, sonst Bestand unverändert.

# Kontext

- **Projektleitung (Chat 2026-12-30):** „Ich sehe es nicht als frühindikator, sondern als eine Möglichkeit zu erkennen wann ein Trend in eine andere Richtung umschlägt, und ob man ihn in Kombination mit einem übergeordneten Trend handeln kann also quasi den Einstieg zu bestätigen.“ Rückfrage bestätigt: übergeordneter Trend = SMA38/SMA80, untergeordnete Einstiegsbestätigung = Struktur aus SMA5/SMA10-Segmenten; Long im Aufwärtstrend nach Abwärtssegment-Drehung auf HH/HL (Pullback-Ende), Short symmetrisch; A48 bleibt als Historie stehen, A49 ist die neue Aufgabe.
- **A48-Befund (Ausgangspunkt):** Mit korrigierter Methode (4 SMAs 5/10/38/80, SMA5/SMA10-Segmente, Richtung SMA38/80, gleicher Timeframe) ergab A48: Konkordanz 70,76 %, Kombination-Lift 0,965 < Basis 31,76 %, Struktur allein Lift 1,076, kausaler Backtest 5+1 bps Kombination Val +1,871 %/Test −1,006 %/OOT −5,267 % vs. Buy & Hold +0,097/+1,905/+11,969 %, kein neues Paket. A48 testete aber **keinen höheren Timeframe** und keine explizite Pullback-/Einstiegsbestätigungslogik; genau diese Lücke schließt A49.
- **Daten/Parameter:** `raw_data/` (33 CSVs, gitignored); validierte A48-Logik in `rl_trader/experiments/20261230_a48_marktstruktur_sma005/`; Split-/Backtest-/Report-Infrastruktur aus A45–A48; RHCharting-Vertrag `docs/rhcharting-model-package-v1.md`, Builder/Validator/E2E aus A43/A44/A46.
- **Wichtige methodische Falle:** Multi-Timeframe-Lookahead durch unvollständige HTF-Bars (1Hour-Bar darf erst nach seinem Close verwendet werden) und durch LTF-Struktur-Bestätigung erst am nächsten SMA5/SMA10-Cross; beides sauber testen. „Gewinnbringend“ heißt: netto nach Kosten über Validation und Test/OOT belastbar, nicht nur In-Sample.
- **Risikostufe:** groß/riskant (Geld-/Risikologik, Backtest, ggf. Modell/Export) → granularer TDD-Plan (planner), Umsetzung (coder), unabhängiger Reviewer und Tester; OKF gebündelt am Ende.
- **Hinweise:** Realistische Kosten (5+1 bps), Timeframes wie A46–A48; Exit-Gitter begrenzt halten und nur auf Validation auswählen; Stichprobengrößen und Konfidenz mitberichten; keine Profitabilitätsbehauptung.

# Betroffene Dateien

- Neu (isoliert): `rl_trader/experiments/<neue_exp_id>/` (Multi-Timeframe-Struktur-/SMA-Modul, Statistik, Backtest, Config, Results, Reports, README; große Artefakte gitignored soweit nötig).
- Tests: `tests/test_marktstruktur_einstieg_a49.py`, ggf. `tests/test_rl_marktstruktur_einstieg_a49.py`, ggf. `tests/test_rhcharting_package_marktstruktur_a49.py` (nur falls Export).
- Nur falls positiv und exportiert: `rhcharting_package/<neue_id>/` + Builder/Validator-/E2E-Anpassung; sonst unverändert.
- Lesend: `raw_data/`, `rl_trader/experiments/20261230_a48_marktstruktur_sma005/`, `rl_trader/experiments/20261230_a45_rsi_divergence001/`, `rl_trader/experiments/20261230_a46_rsi_divergence002/`, `rl_trader/experiments/20261230_a47_rsi_cross_filter003/`, `rhcharting_package/rsi_divergence_opt_v2/`, `docs/rhcharting-model-package-v1.md`.
- OKF: diese Aufgabe, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/features.md`, `wissen/entscheidungen/log.md`, `wissen/sessions/tagesplan.md`.

# Ergebnisse

- **2026-12-30 — Annahme, Freigabe & Beauftragung (PM):** Neue Aufgabe A49 aus der präzisierten Hypothese der Projektleitung angelegt (Marktstruktur als Einstiegsbestätigung im übergeordneten SMA38/80-Trend, Multi-Timeframe 1Hour→15Min/5Min + Same-Timeframe-Kontrolle, Pullback-Einstieg, Exit-Gitter, kausaler Backtest 5+1 bps, Val/Test/OOT, Negativkontrolle). Projektleitung hat per Chat bestätigt („ja bitte A49 Session ist angelegt“); `freigabe: true` eingetragen und protokolliert. Session `ses_d39faf246ffd4UI2wPnfB7H1kb` (Titel „A49“) vorhanden, per Startprompt beauftragt; Aufgabe geclaimt.
- **2026-12-30 — Umsetzung (coder):** Isolierte Mappe `rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/` angelegt (`einstieg.py`, `a49_experiment.py`, `run_a49.py`, `config.json`, `README.md`, `source_manifest.json`, `results/run001/`, `results/reports/a49_marktstruktur_einstieg_report.md`). 33 CSVs (22 LTF-Serien 15Min/5Min, 1Hour als HTF); A48-Strukturlogik isoliert kopiert; kausales HTF-Mapping nur mit abgeschlossenem 1Hour-Bar (44.000/44.000 Bars gemappt, Lücken: letzter Zustand bleibt); Long = HTF up + `switch_up` aus bearish, Short symmetrisch, kein Einstieg gegen Trend/aus initialer Struktur; Exit-Gitter 16 Kandidaten nur auf Validation; 5+1 bps; Splits 70/15/15 + OOT AAPL; Baselines Buy & Hold, Flat, SMA same TF/HTF, Struktur, A48-Kombination; Relevanz (H=6, Tie-PR-AUC, KI, bull/bär), Negativkontrolle (geshuffelt/verschoben, Seeds 42/43/44), Urteil; 10 fokussierte Tests (`tests/test_marktstruktur_einstieg_a49.py`, `tests/test_rl_marktstruktur_einstieg_a49.py`), Bestandshash `tests/a49_bestand_sha256.json`, A45–A48/RHCharting v2.0.0 unverändert.
- **Ergebnis (ehrlich):** Val gewählt `exit_structure_opposite=False`, `exit_htf_change=False`, `max_hold_bars=None`, `atr_stop_mult=2.0` (Val +0,913 %, 39 Trades). Relevanz MTF n=447 34,00 % (95%-KI 29,77–38,52 %) vs. Basis 30,34 % Lift 1,121, PR-AUC 0,301; **Lift bull 0,976 / bear 1,245** (nicht PR-AUC), 15Min Lift 1,082, 5Min 1,157; Same-TF 29,67 %/Lift 0,979; Struktur allein 1,128; SMA 0,823; HTF-Cross 0,957; KI schließt Basis ein. Backtest netto: MTF Val +0,913 %/Test −0,412 %/OOT −5,275 % vs. Buy & Hold +1,479 %/+3,176 %/−1,003 %, SMA same TF +2,636 %/−0,261 %/+1,415 %, SMA HTF −4,202 %/−1,264 %/−7,424 %, Struktur +2,596 %/+0,636 %/−5,587 %, A48-Kombination +2,657 %/+0,196 %/−2,025 % (auf den 22 LTF-Serien neu berechnet, daher anders als A48 auf 33 Serien inkl. 1Hour: +1,871 %/−1,006 %/−5,267 %); Same-TF-Kontrolle +0,114 %/+0,332 %/−5,514 %; Flat 0. Negativkontrolle Gesamt-`ok=False` nur wegen `train` (Buy & Hold −5,83 %; geshuffelte Labels schlagen die Baseline), `val`/`test`/`oot` ok (`ok_evaluation_splits=True`), Kriterium/Δ control−clean/per-Seed in Report/`results.json`; `train` nur Diagnose. **Urteil:** Hypothese teilweise/nicht bestätigt; kein kausaler Netto-Vorteil über alle Splits/Baselines; **kein neues RHCharting-Paket**, v2.0.0 unverändert. OKF F38/Features/Log/Entscheidungslog/Index aktualisiert; `task_status: zur Abnahme`.
- **2026-12-30 — Nacharbeit Review-Hinweise (coder):** Review PASS mit Hinweisen, keine Muss-Befunde. (1) Negativkontroll-Kriterium explizit dokumentiert, Δ control−clean je Split in `results.json`/Report, `ok` (alle vier Splits) vs. `ok_evaluation_splits` (val/test/oot maßgeblich) plus `train` nur Diagnose erklärt. (2) Urteilstext leitet KI-Hinweis aus `hit_rate_ci.low`/`base_rate` ab (`relevance_ci_note`, `ci_low_above_base`), kein hardcodierter Satz. (3) Per-Seed-Details der geshuffelten Kontrollen (`seed_details`: Seed, mean_net_return, mean_trades, total_trades, hit_rate, maxDD, PF) in `results.json`/Report. (4) A48-Kombinations-Baseline im Report/README als Neuberechnung auf 22 LTF-Serien (ohne 1Hour) gekennzeichnet. (5) PR-AUC-Klammer in dieser Aufgabe eindeutig als Lift (bull/bear) ausgewiesen. (6) Nitpicks: Fixture-Kommentare bereinigt, `einstieg.py`-Docstring auf A49, README-`ok=False`-Formulierung geklärt, `git check-ignore` toleriert git-archive-Fall, Relevanz-Schnitt nutzt `eval_mask` konsistent (Signale/PR-AUC nur auf bewerteten Bars), Leerer-Pool-Schema um `profit_factor` ergänzt. Lauf/Report/OKF neu erzeugt; Tests grün (A49 10 + A48 10 = 20).
- **2026-12-30 — Master-Abschluss (PM):** Postfach-Meldung gelesen/quittiert; unabhängiger Reviewer **PASS mit Hinweisen, keine Muss-Befunde** (HTF-Mapping nur abgeschlossene 1Hour-Bars/kein Lookahead, LTF-Struktur identisch A48, Einstiegsregel korrekt, Exit-Gitter nur Val, Kosten 5+1 bps, Reproduktion bit-identisch, Bestandsschutz grün, frischer Checkout 10 passed). Hinweise in `43f01b7` umgesetzt: Negativkontroll-Kriterium/Δ je Split/Per-Seed-Zahlen, dynamischer KI-Text, A48-Baseline als Neuberechnung auf 22 LTF-Serien gekennzeichnet, PR-AUC-Klammer als Lift korrigiert, Nitpicks. Fokussierte Tests selbst: **20 passed** (10 A49 + 10 A48). Urteil unverändert: Hypothese teilweise/nicht bestätigt, kausal kein Netto-Vorteil über Val/Test/OOT, kein neues RHCharting-Paket (v2.0.0 unverändert). `task_status: zur Abnahme`; Abnahme durch Projektleitung offen (Tagesplan-Schritt 13).
