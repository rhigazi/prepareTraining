---
type: Task
title: 'A47: RSI-Divergenzen vor SMA(38/80)-Cross – Backtest der bedingten Relevanz (nur Cross-nahe Divergenzen)'
description: 'Gezielter Backtest der Hypothese der Projektleitung, dass nur RSI-Divergenzen, die vor einem SMA(38/80)-Cross auftreten, als Umkehrpunkte aussagekräftig sind: bedingte Relevanzstatistik (Divergenz mit Cross innerhalb H Bars vs. alle/ohne Cross/Basisrate), Ex-post- vs. kausaler Backtest, Test/OOT, Negativkontrolle – mit klarer Trennung von Lookahead.'
task_status: in Planung
phase: 2 Planung
priority: hoch
assigned_to: coder
owner: ai
aktuell: "PM: freigegeben (Chat 2026-12-30), Startprompt für Worker bereit"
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
