---
type: Task
title: 'A47: RSI-Divergenzen vor SMA(38/80)-Cross – Backtest der bedingten Relevanz (nur Cross-nahe Divergenzen)'
description: 'Gezielter Backtest der Hypothese der Projektleitung, dass nur RSI-Divergenzen, die vor einem SMA(38/80)-Cross auftreten, als Umkehrpunkte aussagekräftig sind: bedingte Relevanzstatistik (Divergenz mit Cross innerhalb H Bars vs. alle/ohne Cross/Basisrate), Ex-post- vs. kausaler Backtest, Test/OOT, Negativkontrolle – mit klarer Trennung von Lookahead.'
task_status: zur Abnahme
phase: 7
priority: hoch
assigned_to: coder
owner: ai
aktuell: "coder: A47 umgesetzt; 13 fokussierte Tests grün; Hypothese als handelbare Regel nicht bestätigt, kein RHCharting-Paket v3.0.0; zur Abnahme"
freigabe: true
---

# Ziel

Die Hypothese der Projektleitung gezielt backtesten: **Nicht alle RSI-Divergenzen sind gleich relevant – nur die, die vor einem SMA(38/80)-Cross auftreten, sind als Umkehrpunkte aussagekräftig** („Divergenzen vor einem Cross werden von vielen Händlern gehandelt“).

1. **Bedingte Relevanzstatistik:** Divergenzen danach aufteilen, ob **nach** dem Signal ein SMA(38/80)-Cross innerhalb von `H` Bars folgt (Cross-Filter) oder nicht. Trefferquote/Basisrate/Lift/PR-AUC je Gruppe (`Cross in H`, `kein Cross in H`, `alle Divergenzen`, `Basisrate`) vergleichen – gepoolt, pro Timeframe, pro Ticker, getrennt nach bullisch/bärisch bzw. Golden/Death Cross. `H` und SMA-Perioden sind einstellbar (z. B. `H` = 5, 10, 20, 30, 50 Bars; SMA 38/80).
2. **Klar getrennte Backtests:**
   - **Ex-post-Filter (Theorietest):** Einstieg nur bei Divergenz, wenn tatsächlich ein Cross innerhalb `H` Bars folgt – beantwortet „Wären nur die Cross-nahen Divergenzen profitabel gewesen?“; ist **lookahead-behaftet** und wird ausdrücklich nur als obere Grenze/Theorieprüfung ausgewiesen.
   - **Kausaler Backtest:** Zum Signalzeitpunkt sind nur Bars ≤ `t` bekannt. Cross-Kontext muss kausal geschätzt werden (z. B. SMA-Abstand in %/ATR, Bars seit letztem Cross, Cross-Richtung, Momentum/RSI-Level, `H`, Divergenz-Parameter) als Regel-/Schwellenfilter oder kleines RL-/ML-Modell; keine Zukunftsinformation.
   - Beide mit identischem Backtest-Rahmen (Entry/Exit, Haltedauer/Cross-Ende/Gegensignal/ATR-Stop, Positionsgröße, Kosten **5 bps Kommission + 1 bps Slippage** pro Wechsel) und identischen Splits; Auswahl ausschließlich Validation, Test/OOT einmalig (70/15/15 + OOT-Ticker AAPL wie A45/A46).
3. **Vergleich:** Cross-nahe Divergenzen vs. alle Divergenzen vs. Divergenzen ohne Cross in `H` vs. Baseline ohne Divergenz (Referenz A45/A46), inkl. Netto nach Gebühren, Trades, Max DD, Trefferquote; Negativkontrolle (geshuffelte/verschobene Divergenz- oder Cross-Labels) und Stichprobengrößen.
4. **Ehrliches Gesamturteil:** Bestätigt/widerlegt der Backtest die Hypothese? Falls der kausale Filter netto nach Gebühren einen belastbaren Vorteil über Validation **und** Test/OOT zeigt: Sieger als neues RHCharting Model Package (**v3.0.0**) mit allen Parametern (inkl. Cross-Kontext/H) per `params` variierbar exportieren. Wenn nicht: negatives Ergebnis dokumentieren, kein neues Paket (v2.0.0 bleibt Bestand).

**Grundsätze:** kausale Berechnung, kein Lookahead (Ex-post-Teil klar markiert), Isolation (neue Experimentmappe, A45/A46-Bestand unverändert), keine Profitabilitätsbehauptung, keine Test-/OOT-Optimierung.

# Akzeptanzkriterien

- **Datenbasis:** alle 33 CSVs aus `raw_data/` (11 Ticker × 5Min/15Min/1Hour), unverändert und gitignored.
- **Cross-/Lead-Definition:** SMA(38/80)-Crossovers kausal aus Bars ≤ `t`; `lead_before_cross = cross_index − signal_index`; „Cross in H“ gilt für `0 < lead ≤ H` (Grenzfälle definiert: gleiche Bar, `lead = 0`, `lead = H+1`). Cross-Richtung (Golden/Death) wird getrennt ausgewertet.
- **Bedingte Statistik:** Kennzahlen (n, Trefferquote, Basisrate, Lift, PR-AUC, bull/bär) für `Cross in H` vs. `kein Cross in H` vs. `alle` vs. `Basisrate`, über ein H-Gitter (mind. 5, 10, 20, 30, 50), pro Timeframe/Ticker und gepoolt; dokumentiert, ob die Cross-Bedingung den Lift erhöht (Differenz/Verhältnis zur Gesamtmenge) und ob die Stichprobe tragfähig ist.
- **Backtest-Rahmen:** Ex-post-Filter und kausaler Filter/Modell getrennt, reproduzierbar (Seeds), mit festen, dokumentierten Entry-/Exit-Regeln und Kosten (**5 bps + 1 bps**); Kennzahlen netto, Trades, Max DD, Trefferquote je Split (Val/Test/OOT) und Seed.
- **Kausale Disziplin:** Kausaler Filter/Modell nutzt ausschließlich Bars ≤ `t` (Leak-Test); Performance-Unterschied Ex-post vs. kausal wird ausgewiesen (theoretischer Upper Bound vs. handelbar).
- **Split & Parameter:** Auswahl nur Validation; Test/OOT einmalige Bewertung; Parameter (RSI-Periode 14/21/X, Lookback 10–100, SMA 38/80, H, Schwelle) einstellbar; keine Optimierung auf Test/OOT.
- **Negativkontrolle:** Geshuffelte und zeitlich verschobene Labels/Cross-Reihen ergaben keinen systematischen Vorteil; andernfalls wird das Ergebnis entsprechend eingeordnet.
- **Urteil & Export:** Explizite Antwort auf die Hypothese (bestätigt/widerlegt, je H/Timeframe). Bei bestätigtem kausalem Netto-Vorteil über alle Splits: RHCharting-Paket v3.0.0 (Manifest mit allen Parametern inkl. Cross-Kontext/H, Adapter validiert Ranges, stdlib-only, Validator/E2E grün). Sonst: kein neues Paket, v2.0.0 unverändert.
- **OKF & Abschluss:** Bericht in der Experimentmappe, F36, Aufgabe, Log, `features.md`, Entscheidungslog, Index, Tagesplan; Reproduktionskommandos und Hashes; keine Secrets, keine Rohdaten/Artefakte/ZIPs im Git; keine RHCharting-Interna geändert; keine Änderung an A45/A46.

# Testfälle (TDD)

- T47.01 Lead-/Cross-in-H-Fenster: Fixture mit Divergenz bei `t` und Cross bei `t+k` liefert `lead=k`; `cross_in_horizon(H)` ist true nur für `0 < k ≤ H`; Grenzfälle `k=0`, `k=H`, `k=H+1` korrekt.
- T47.02 Kausale Cross-Bestimmung: Änderung von Bar `t+1` ändert kein Cross/Signal bei `t`; `sma_fast`/`sma_slow` konfigurierbar, ungültige Werte (z. B. `sma_fast ≥ sma_slow`) abgelehnt.
- T47.03 Bedingte Statistik: Fixture mit kontrollierter Verteilung liefert exakte Trefferquote/Basisrate/Lift/PR-AUC für `Cross in H`, `kein Cross in H`, `alle`, `Basisrate`.
- T47.04 H-Gitter & Parameter: H ∈ {5, 10, 20, 30, 50} und RSI-/Lookback-/SMA-Parameter wirken nachweisbar und werden validiert.
- T47.05 Backtest-Mechanik: Fixture mit bekannten Preisen liefert exakte Netto-Returns, Trade-Anzahl, Max DD; Kosten 5+1 bps pro Positionswechsel korrekt; deterministisch.
- T47.06 Ex-post vs. kausal: Ex-post-Filter darf die Zukunft nutzen (als solcher markiert); kausaler Filter/Modell ist Leak-frei (Shift-/Lookahead-Test) und nutzt nur Bars ≤ `t`.
- T47.07 Split-Disziplin: Auswahl nur auf Validation; Test/OOT werden nicht für Parameter-/Modellwahl verwendet; Guard/Test belegt es.
- T47.08 Negativkontrolle: geshuffelte/verschobene Divergenz- bzw. Cross-Labels erzeugen keinen systematischen Vorteil.
- T47.09 Isolation & Bestandsschutz: neue `exp_id`, Overwrite-Guard, Snapshot; A45/A46-Experiment- und Paketdateien byte-identisch.
- T47.10 Bericht/OKF/Export: ehrliches Urteil inkl. Stichproben/Grenzen; F36, Aufgabe/Log/Features/Entscheidung/Index; falls positives Urteil: RHCharting-Paket v3.0.0 mit Parameter-Overrides (Validator/E2E) grün, sonst v2.0.0 unverändert.

# Kontext

- **Projektleitung (Chat 2026-12-30):** „Das kann ich so nicht bestätigen. Vielleicht betrachten wir die Sache nicht richtig. Meine Erfahrung nach sind Divergenzen vor einem Cross aussagekräftig und werden von vielen Händlern gehandelt. Vielleicht sollten wir nicht alle RSI Divergenzen betrachten, sondern nur die, die vor einem SMA Cross auftauchen. Kannst du das noch mal als neue Aufgabe back testen lassen? Definiere diese Aufgabe?“ → Aufgabe A47, per Chat freigegeben (`freigabe: true`), Umsetzung beauftragt.
- **A46-Befund (Ausgangspunkt):** A46 hat alle Divergenzen betrachtet und die **Häufigkeit/Abstände** in Cross-Nähe gemessen: keine Häufung (z. B. rsi14/lookback100: ±10 Bars 11,13 % vs. Basis 26,46 %, Lead-Median 62,5 Bars; alle 30 Gitter-Kombis unter Basis). Die **bedingte Relevanz** (nur Divergenzen *mit* Cross in `H`) wurde damit noch **nicht** getestet – genau diese Lücke schließt A47. Statistik-Gitter A46: Lift 2,03–2,13 (alle Divergenzen); RL-Validierung A46: Baseline +0,1065 % vs. Divergenz +0,0466 % (Kriterium nicht erfüllt).
- **Daten/Parameter:** `raw_data/` (33 CSVs, gitignored); `rsi_divergence.py` (kausale RSI-/Divergenz-Erkennung, Validierung lookback 10–100, rsi_period variabel, SMA-Cross-Funktionen); A46-Paket `rhcharting_package/rsi_divergence_opt_v2/` v2.0.0; A45-Paket v1.0.0; RHCharting-Vertrag `docs/rhcharting-model-package-v1.md`, Builder/Validator/E2E `build_rsi_divergence_package_v2.py`, `validate_rhcharting_package.py`, `verify_rhcharting_e2e.py`.
- **Wichtige methodische Falle:** „Divergenz vor einem Cross“ ist zum Signalzeitpunkt nur ex post bekannt (Zukunft). Deshalb ist die Ex-post-Auswertung eine Theorieprüfung/obere Grenze, kein handelbares Ergebnis; handelbar ist nur der kausale Filter/Modell (SMA-Abstand, Bars seit letztem Cross, Cross-Richtung, RSI-Level, ATR, Momentum). Beide Teile sind unbedingt getrennt auszuweisen.
- **Risikostufe:** groß/riskant (Geld-/Risikologik, Backtest, ggf. Modell/Export) → granularer TDD-Plan (planner), Umsetzung (coder), unabhängiger Reviewer und Tester; OKF gebündelt am Ende.
- **Hinweise:** Kleine Stichprobe (Cross-nahe Divergenzen sind selten: in A46 nur 11,13 % innerhalb ±10 Bars) → Stichprobengrößen und Konfidenz mitberichten; mehrere H-Fenster statt einer willkürlichen Schwelle; keine Lookahead-Vermischung; Kosten realistisch; Seeds fixieren.

# Betroffene Dateien

- Neu (isoliert): `rl_trader/experiments/<neue_exp_id>/` (Backtest-/Statistik-Modul, Config, Results, Reports, README; große Artefakte gitignored soweit nötig).
- Tests: `tests/test_rsi_divergence_cross_filter_a47.py`, ggf. `tests/test_rl_rsi_divergence_cross_filter_a47.py`, `tests/test_rhcharting_package_cross_filter_a47.py` (nur falls Export).
- Nur falls positiv und exportiert: `rhcharting_package/rsi_divergence_cross_opt/` (v3.0.0) + Builder/Validator-/E2E-Anpassung; sonst unverändert.
- Lesend: `raw_data/`, `rl_trader/experiments/20261230_a45_rsi_divergence001/`, `rl_trader/experiments/20261230_a46_rsi_divergence002/`, `rsi_divergence.py`, `rhcharting_package/rsi_divergence_opt_v2/`, `docs/rhcharting-model-package-v1.md`.
- OKF: diese Aufgabe, `wissen/aufgaben/index.md`, `wissen/log.md`, `wissen/features.md`, `wissen/features/f36-*.md`, `wissen/entscheidungen/log.md`, `wissen/sessions/tagesplan.md`.

# Ergebnisse

- **2026-12-30 — Annahme & Freigabe (PM):** Aufgabe A47 angelegt; per Chat freigegeben („Kannst du das noch mal als neue Aufgabe back testen lassen? Definiere diese Aufgabe?“), `freigabe: true` eingetragen und protokolliert; Umsetzung wird an eine Worker-Session beauftragt.
- **2026-12-30 — Umsetzung (coder, isolierte Mappe `rl_trader/experiments/20261230_a47_rsi_cross_filter003/`):** Neue Module `a47_cross_filter.py` (Lead-/Cross-in-H-Fenster `0 < lead ≤ H`, kausale Cross-Features SMA-Spread/ATR, Bars seit Cross, Cross-Richtung, RSI, Momentum, Ex-post- vs. kausaler Schwellenfilter, bedingte Relevanzstatistik mit Lift/PR-AUC/Basisrate/Golden-Death/richtungsgleich, deterministischer Backtest mit 5+1 bps pro Positionswechsel, ATR-Stop/Haltedauer/Gegensignal/Cross-Ausstieg) und `a47_experiment.py` (33 CSVs, Splits 70/15/15 + OOT AAPL, Auswahl nur Val, einmalige Test/OOT-Bewertung, Negativkontrolle, Urteil, Report) plus `run_a47.py`, `config.json`, `README.md`; `rsi_divergence.py` nur als lokaler Snapshot kopiert, A45/A46 und RHCharting-Pakete unverändert (byte-identisch geprüft). Divergenz-Kandidaten RSI 14/21/28 × Lookback 10/20/100 (SMA 38/80), H-Gitter {5,10,20,30,50}, Regelgitter Spread/ATR {0.5,1,2,4,ohne} × Bars-seit-Cross {10,20,50,ohne} × richtungsbewusst, H als kausale Bars-seit-Cross-Grenze; Seeds 42/43/44 für Negativkontrollen.
- **Befunde (ehrlich):** Gewählt auf Validation: `rsi_period=14, lookback=100, sma_fast=38, sma_slow=80, H=30, max_abs_spread_atr=2.0, direction_aware=true`. Bedingte Ex-post-Statistik (ausgewähltes Setup, gepoolt alle 33 Serien): Cross in H vs. alle Divergenzen — H=5 n=16, Treffer 56,25 %, Lift 1,781 vs. 1,952 (Ratio 0,91); H=10 n=22, 54,55 %, Lift 1,727 vs. 1,952 (0,88); H=20 n=35, 65,71 %, Lift 2,080 vs. 1,952 (1,07); H=30 n=57, 75,44 %, Lift 2,387 vs. 1,952 (1,22), richtungsgleich n=27, 96,30 %, Lift 3,047; H=50 n=164, 75,61 %, Lift 2,394 vs. 1,952 (1,23). Je Timeframe H=30: 15Min 2,837 vs. 2,181; 1Hour 2,284 vs. 2,045; 5Min 2,728 vs. 2,103; Ticker-Details im Bericht. Ex-post-Backtest H=30 (LOOKAHEAD, obere Grenze) schlägt alle Divergenzen in allen Splits (Val −0,093 % vs. −0,458 %, Test +0,493 % vs. +0,073 %, OOT +1,959 % vs. +1,357 %), aber Val selbst negativ und nicht handelbar. Kausaler Filter (nur Bars ≤ t) netto: Val +0,129 % (6 Trades), Test −0,200 % (7), OOT −0,572 % (8) — **kein kausaler Netto-Vorteil über alle Splits** (schlägt weder Baseline −0,350 %/−0,340 %/+1,232 % noch alle Divergenzen durchgehend; sehr kleine Stichprobe 6/7/8 Trades). Negativkontrolle ok=True (geshuffelte/verschobene Divergenz- und Cross-Labels ohne systematischen Vorteil). **Urteil: Hypothese beschreibend teilweise (Lift-Gewinn nur H=20/30/50), als handelbare kausale Regel nicht bestätigt; kein RHCharting-Paket v3.0.0, v2.0.0 bleibt unverändert.**
- **Belege/Reproduktion:** Lauf `python3 run_a47.py --exp-dir . --out-dir results/run001` (ca. 110 s CPU) erzeugt `results/run001/{results.json,selected_params.json,comparison.csv}` und `results/reports/a47_cross_filter_report.md`; Datenbasis 33 CSVs, kombinierter SHA-256 `3884649ce99df621...` (vollständig in `results.json`), Code-Hashes in `source_manifest.json`. Tests: `tests/test_rsi_divergence_cross_filter_a47.py` (9 passed: T47.01–T47.08 inkl. exakter Statistik-/Backtest-Fixtures, Leak-Test, Split-Guard, Negativkontrolle) und `tests/test_rl_rsi_divergence_cross_filter_a47.py` (4 passed: T47.09–T47.10 inkl. Mini-E2E, Overwrite-Guard, Isolation, OKF-Check) → **13 passed**; fokussierte Nachbartests A45/A46 (`test_rsi_divergence.py`, `test_rl_rsi_divergence.py`, `test_rsi_divergence_a46.py`, `test_rl_rsi_divergence_a46.py`) **40 passed** → zusammen 53 fokussierte Tests grün.
- **OKF:** Neues Feature [F36](../features/f36-rsi-divergenzen-vor-sma-cross.md), `features.md`, Entscheidungslog, Projekt-Log, Aufgabenindex aktualisiert; Tagesplan nicht editiert (Master-Hoheit), daher von der Projektleitung/dem Master auf erledigt zu setzen. Keine Änderung an A45/A46/RHCharting-Interna, keine neuen Abhängigkeiten, keine Secrets, Rohdaten/Artefakte nicht im Git.
