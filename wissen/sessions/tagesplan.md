---
type: Tagesplan
title: 'Tagesplan'
stand: 2026-12-30
---

## 2026-12-30

| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | A45 RSI-Divergenzen als Umkehrpunkte: Relevanzprüfung, RL-Training, RHCharting-Export umsetzen | [A45](aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md) | coder | — | 2, 3 | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-30); Commit 1d9465e + Master-Abschluss; 23 fokussierte Tests grün, E2E rsi_divergence grün; Lift 2,12, RL-Validierungskriterium nicht erfüllt (ehrlich dokumentiert); RHCharting-Paket `rsi_divergence_opt` v1.0.0; Gesamtlauf 32 passed/10 failed/3 errors (A43/A44-Tests, Umgebung: runs-Metrik + talib fehlen); zur Abnahme |
| 2 | Abnahme A43 durch Projektleitung | [A43](aufgaben/a43-rhcharting-modellpaket-v1.md) | PM | extern: A43 umgesetzt 2026-12-29 | 1, 3, 4, 5, 6, 7, 8 | Abnahme | erledigt | Abnahme durch Projektleitung 2026-12-30 (Status abgeschlossen) |
| 3 | Abnahme A44 durch Projektleitung | [A44](aufgaben/a44-rhcharting-paket-integrationskonformitaet.md) | PM | extern: A44 umgesetzt 2026-12-29 | 1, 2, 4, 5, 6, 7, 8 | Abnahme | erledigt | Abnahme durch Projektleitung 2026-12-30 (Status abgeschlossen) |
| 4 | Abnahme A45 durch Projektleitung | [A45](aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md) | PM | 1 | 2, 3, 5, 6, 7, 8 | Abnahme | erledigt | zur Abnahme (Commit 1d9465e + Master-Abschluss); ehrlicher Befund: Statistik ja, RL-Validierungskriterium nein, RHCharting-Paket v1.0.0 – Abnahme durch Projektleitung 2026-12-30 (Status abgeschlossen) |
| 5 | A46 RSI-Divergenzen größer trainieren: variabler Betrachtungszeitraum (10–100), variable RSI-Periode, SMA-Cross-Abstand, alle Parameter im RHCharting-Modell variierbar | [A46](aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md) | coder | 1 | 2, 3, 4 | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-30); Commits `13b8bf8` + `bb64c9e` + Master-Abschluss; Reviewer ohne Blocker; 56 fokussierte Tests grün; Gitter 30 Kombis Top `rsi28_lb20` Lift 2,132; SMA-Cross-Abstand negativ (keine Häufung); RL-Kriterium Val nicht erfüllt; RHCharting-Paket v2.0.0 (11 variable Params); zur Abnahme |
| 6 | Abnahme A46 durch Projektleitung | [A46](aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md) | PM | 5 | 2, 3, 4, 7, 8 | Abnahme | erledigt | zur Abnahme (Commits `13b8bf8` + `bb64c9e` + Master-Abschluss); ehrlich: Statistik-Gitter ja, SMA-Cross-Abstand negativ, RL-Kriterium nicht erfüllt, RHCharting-Paket v2.0.0 – Abnahme durch Projektleitung 2026-12-30 (Status abgeschlossen) |
| 7 | A47 RSI-Divergenzen nur vor SMA(38/80)-Cross: Backtest der bedingten Relevanz (Cross-Filter, Ex-post vs. kausal) | [A47](aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md) | coder | 5 | 2, 3, 4, 6 | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-30); Commit `624e4ad` + Master-Abschluss; Reviewer PASS mit Hinweisen (Aggregationsfix, OKF-Zahlen, Reproduktion); 71 fokussierte Tests grün; Ex-post Lift-Gewinn nur H=20/30/50 (H30 n=57, 75,44 %, Lift 2,387 vs. 1,952); kausal Val +0,129 %/Test −0,200 %/OOT −0,572 % → kein Netto-Vorteil, kein RHCharting v3.0.0; zur Abnahme |
| 8 | Abnahme A47 durch Projektleitung | [A47](aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md) | PM | 7 | 2, 3, 4, 6 | Abnahme | erledigt | zur Abnahme (Commits `624e4ad` + Master-Abschluss); ehrlich: Hypothese beschreibend teilweise (H 20/30/50), als handelbare Regel nicht bestätigt, kein RHCharting-Paket v3.0.0 – Abnahme durch Projektleitung 2026-12-30 (Status abgeschlossen) |
| 9 | A48 Marktstruktur (HH/HL/LH/LL) + SMA(38/80) – bewährte Richtungsbestimmung und gewinnbringende Nutzung prüfen | [A48](aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md) | coder | — | — | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-30); Session `ses_d3a65c3ffffdvYfAoADyryd6Zb` vorhanden und per Startprompt beauftragt; kausaler Backtest 5+1 bps, Val/Test/OOT, Negativkontrolle, ggf. RHCharting-Paket |

## 2026-12-29

| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | A43 RHCharting-Modellpaket v1 (Adapter, Manifest, Smoke-Test) umsetzen | [A43](aufgaben/a43-rhcharting-modellpaket-v1.md) | coder | — | 2 | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-29); Paket `rhcharting_package/turning_point_baseline_opt/`, Builder/Validator/E2E; 22 Tests (T43.01–T43.10 + T44.01–T44.12) grün; Version 1.0.1 nach RHCharting-Prüfung; Abschluss-Commit; zur Abnahme |
| 2 | A44 RHCharting-Paket-Konformität Abschnitt 11 (Upload, Installation, E2E) umsetzen | [A44](aufgaben/a44-rhcharting-paket-integrationskonformitaet.md) | coder | 1 | 1 | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-29); Nachtrag zu A43; ZIP-Validator-Limits, frisches venv + Smoke, Overrides, pane/style, E2E OK; Version 1.0.1 nach RHCharting-Prüfung; Abschluss-Commit; zur Abnahme |
| 3 | Abnahme A43 durch Projektleitung | [A43](aufgaben/a43-rhcharting-modellpaket-v1.md) | PM | 1 | 4 | Abnahme | offen | wartet auf Projektleitung (gemeinsam mit A44) |
| 4 | Abnahme A44 durch Projektleitung | [A44](aufgaben/a44-rhcharting-paket-integrationskonformitaet.md) | PM | 2 | 3 | Abnahme | offen | wartet auf Projektleitung (Nachtrag zu A43) |

## 2026-12-21

| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | Abnahme A37 (Thesis-Datenfundament) durch Projektleitung | [A37](aufgaben/a37-thesis-datenfundament-machbarkeit.md) | PM | — | — | Abnahme | erledigt | Commit 53a17b6; 232 Tests grün; Live-Gate ok; Review/Tester bestanden; Abnahme 2026-12-21 durch Projektleitung („Abgenommen“) |
| 2 | Abnahme A38 (IV-Event-Study & Regeldefinition) durch Projektleitung | [A38](aufgaben/a38-iv-event-study-regeldefinition.md) | PM | — | — | Abnahme | erledigt | Commit 7ff90cb; 180 passed (42 A38); Review PASS; Abnahme 2026-12-21 durch Projektleitung („Abgenommen“) |
| 3 | A39 Optionsstruktur, Journal & Risikosimulation umsetzen | [A39](aufgaben/a39-optionsstruktur-journal-risikosimulation.md) | coder | 1, 2 | — | Aufgabe-Freigabe | erledigt | freigabe true; Umsetzung/Review/Tester/Doku fertig; Commits 29309ff, 58326eb, c883c0e; Gesamtlauf 293 passed (Master); Abnahme durch Projektleitung 2026-12-21 („A39 Abgenommen“) |
| 4 | A40 Evidenz-Gate, Statistik & Abschlussbericht | [A40](aufgaben/a40-evidenz-gate-abschlussbericht.md) | coder | 2, 3 | — | Aufgabe-Freigabe | erledigt | Commit c55b74e; 15 fokussierte Tests, Gesamtlauf 308 passed (Master); Abnahme durch Projektleitung 2026-12-21 („A40 ist fertig“); Worker-Session ses_d6950e09fffdZR4HJSFLE4Ryaf fertig, Sperre frei |
| 5 | Abnahme A26 (V9) durch Projektleitung klären | [A26](aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md) | PM | — | — | Abnahme | erledigt | Commit 4411ce9; negatives Kalibrierergebnis; Abnahme 2026-12-21 durch Projektleitung („Abgenommen“) |
| 6 | Abschluss A28 (Stufe-2-Ergebnisse) klären | [A28](aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md) | PM | — | — | Abnahme | erledigt | Bereits 2026-12-12 durch Projektleitung abgenommen (Entscheidungslog/Index/F21); Datei-Frontmatter und F21 nachgezogen |
| 7 | A42 Thesis-Simulationslauf mit realen Daten (A37-Quellen, A38-Regeln, A39-Simulation) | [A42](aufgaben/a42-thesis-simulationslauf-reale-daten.md) | coder | 4 | — | Aufgabe-Freigabe | erledigt | freigabe true (Chat 2026-12-21); Commits e46b10b + Master-Abschluss; Gesamtlauf 321 passed; reale Quellen (SEC 182 Events, Yahoo 10 Ticker+VIX, DoltHub 42176 Zeilen/79 Nullzeilen-Tage), Läufe quantlib_theory 210 Trades (−5.34 %) und market_mid 87 Trades (−9.99 %), deterministisch reproduziert; Review/Tester PASS; Abnahme durch Projektleitung 2026-12-21 („A42 ist fertig“) |
