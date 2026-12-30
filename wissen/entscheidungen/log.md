# Entscheidungslog

Alle Projektentscheidungen, neueste zuerst. Format: `## YYYY-MM-DD: Titel` mit **Entscheidung**, **Begründung** und **Auswirkung**.

## 2026-12-30: A49 Multi-Timeframe-Einstiegsbestätigung (1Hour→15Min/5Min) — negatives Ergebnis, kein neues RHCharting-Paket

**Entscheidung:** Die Hypothese „Marktstruktur aus SMA5/SMA10-Segmenten ist eine Einstiegsbestätigung im übergeordneten SMA38/SMA80-Trend“ wird in der isolierten Mappe `rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/` kausal geprüft: 1Hour-SMA38/80-Trend nur mit abgeschlossenem HTF-Bar auf 15Min/5Min gemappt, Long nur bei HTF up + LTF `switch_up` aus bearish (Pullback-Ende), Short symmetrisch; Exit-Gitter (LTF-Switch, HTF-Wechsel, ATR-Stop 2×, Max-Haltedauer 50) nur auf Validation; 5+1 bps pro Positionswechsel, Splits 70/15/15 + OOT AAPL, Baselines Buy & Hold/Flat/SMA same TF/HTF/Struktur/A48-Kombination, Negativkontrolle. Ergebnis: Relevanz-Punktwert MTF Lift 1,121 (n=447, 34,00 % vs. Basis 30,34 %, 95%-KI 29,77–38,52 % schließt Basis ein), aber netto Val +0,913 %/Test −0,412 %/OOT −5,275 % gegenüber Buy & Hold +1,479 %/+3,176 %/−1,003 % und SMA same TF +2,636 %/−0,261 %/+1,415 %; Negativkontrolle `ok=False` nur wegen `train` (Buy & Hold stark negativ), val/test/oot ok. Deshalb **kein neues RHCharting-Paket**, v2.0.0 unverändert; A49 wird zur Abnahme vorgelegt.

**Begründung:** Export-Kriterium verlangt positiven kausalen Netto-Vorteil über Val/Test/OOT, bessere Werte als alle Baselines (insbesondere Buy & Hold) und bestandene Negativkontrolle – nicht erfüllt. Eine statistisch nicht abgesicherte Relevanz-Punkt-Schätzung allein rechtfertigt kein Modellpaket.

**Auswirkung:** Neue isolierte Mappe `einstieg006`, F38, Aufgabe/Features/Log/Index aktualisiert; A45–A48 und RHCharting-Bestand byte-identisch; 10 fokussierte A49-Tests grün; Abnahme durch Projektleitung offen. **Nacharbeit Review (PASS mit Hinweisen):** Negativkontroll-Kriterium explizit dokumentiert, Δ control−clean je Split und Per-Seed-Details in `results.json`/Report, `ok_all_splits=False` vs. `ok_evaluation_splits=True` (train nur Diagnose, val/test/oot maßgeblich), Urteils-KI-Text aus `hit_rate_ci`/`base_rate` abgeleitet, A48-Kombinations-Baseline als Neuberechnung auf 22 LTF-Serien (ohne 1Hour) gekennzeichnet, PR-AUC-Klammer als Lift ausgewiesen, Relevanz-Schnitt auf `eval_mask` konsistent und Leerer-Pool-Schema ergänzt; Ergebnis/Urteil unverändert negativ.

## 2026-12-30: A48 Methoden-Korrektur umgesetzt — SMA5/SMA10-Segmente + SMA38/80, kein neues Paket

**Entscheidung:** Die A48-Berechnung erfolgt neu in `rl_trader/experiments/20261230_a48_marktstruktur_sma005/` nach der von der Projektleitung bestätigten Methode: SMA5/SMA10-Segmente (höchstes High bei SMA5>SMA10, tiefstes Low bei SMA5<SMA10, Bestätigung am nächsten Cross), HH/HL/LH/LL/EQ aus benachbarten Segment-Extrema, Richtung ausschließlich SMA38/SMA80; der alte Lauf `sma004` bleibt als überholte Historie unverändert. Ergebnis: Konkordanz 70,76 %; Abstände (nicht vorzeichenbehaftet) Struktur→SMA38/80 Ø 17,92/17,61 Bars, SMA38/80→Struktur Ø 20,39 Bars (keine Vorlauf-/Frühindikator-Aussage); Kombination-Relevanzlift 0,965 < 1 (bull 1,061/bear 0,849) und kein kausaler Netto-Vorteil über Val/Test/OOT (Kombination +1,871 %/−1,006 %/−5,267 %, PF 2,90/1,34/0,84); Struktur allein Lift 1,076, Backtest +1,742 %/−0,704 %/+0,248 %. Kein neues RHCharting-Paket; v2.0.0 unverändert.

**Begründung:** Die alte Fenster-Swing-/`k`-Heuristik war nicht die gemeinte Methode; die Projektleitung hat die Segmentdefinition verbindlich präzisiert („richtig genau so“). Export-Kriterium verlangt positiven kausalen Netto-Vorteil über alle Splits, bessere Werte als Struktur/SMA allein, Buy & Hold und Flat sowie bestandene Negativkontrolle – nicht erfüllt.

**Auswirkung:** Neue isolierte Mappe `sma005`, aktualisierte F37/Aufgabe/Features/Log/Index; A45–A47, RHCharting und `sma004` byte-identisch; Negativkontrolle ok, 10 fokussierte Tests grün; Abnahme durch Projektleitung offen.

## 2026-12-30: A49 abgeschlossen — Multi-Timeframe-Einstiegsbestätigung negativ, Review PASS mit Hinweisen, zur Abnahme

**Entscheidung:** A49 (Marktstruktur aus SMA5/SMA10-Segmenten als Einstiegsbestätigung im übergeordneten SMA38/80-Trend, Hauptfokus 1Hour→15Min/5Min) ist nach Review **PASS mit Hinweisen** und abgearbeiteten Hinweisen (Commit `43f01b7`) **zur Abnahme** durch die Projektleitung. Kein neues RHCharting-Paket, v2.0.0 unverändert; A45–A48 unverändert.

**Begründung:** Relevanz MTF leicht über Basis (Lift 1,121), aber 95%-KI schließt die Basis ein; kausaler Backtest netto 5+1 bps Val +0,913 %/Test −0,412 %/OOT −5,275 % gegen Buy & Hold +1,479/+3,176/−1,003 % und SMA same-TF +2,636/−0,261/+1,415 % → kein belastbarer Netto-Vorteil über alle Splits. Negativkontrolle val/test/oot ok (train nur Diagnose wegen schwachem Buy & Hold). A48-Kombinations-Baseline wurde auf 22 LTF-Serien neu berechnet und ist im Report gekennzeichnet.

**Auswirkung:** A49 `task_status: zur Abnahme`, `phase: 7`; Tagesplan-Schritt 12 erledigt, Schritt 13 (Abnahme) offen; 20 fokussierte Tests grün; Commit/Push durch Master; keine Profitabilitätsbehauptung.

## 2026-12-30: A49 angenommen und freigegeben — Marktstruktur als Einstiegsbestätigung im übergeordneten Trend (Multi-Timeframe)

**Entscheidung:** Neue Aufgabe A49 angelegt und auf Chat-Freigabe der Projektleitung (`freigabe: true`, „ja bitte A49 Session ist angelegt“, „freigegeben“) beauftragt. Geprüft wird: übergeordneter Trend SMA38/SMA80 (1Hour→15Min/5Min sowie Same-Timeframe-Kontrolle), Einstiegsbestätigung durch LTF-Strukturwechsel aus SMA5/SMA10-Segmenten (Long bei HTF up + switch_up aus bearish = Pullback-Ende; Short symmetrisch), Exit-Gitter nur auf Validation, kausaler Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle, Vergleich mit Baselines; ggf. neues RHCharting-Paket.

**Begründung:** Projektleitung stellte klar, dass die Struktur nicht als Frühindikator, sondern als Einstiegsbestätigung im übergeordneten Trend gedacht ist. A48 (gleicher Timeframe, einfacher Kombinationsfilter) beantwortet dieses Multi-Timeframe-/Pullback-Setup nicht; A49 schließt die Lücke. A48 bleibt als Historie unverändert.

**Auswirkung:** Neu: `wissen/aufgaben/a49-marktstruktur-einstiegsbestaetigung-higher-timeframe.md`, Index-Eintrag, Tagesplan-Schritte 12/13, Projekt-Log; Session `ses_d39faf246ffd4UI2wPnfB7H1kb` (A49) beauftragt; A45–A48 und RHCharting v2.0.0 unverändert; keine Profitabilitätsbehauptung.

## 2026-12-30: A48 korrigierte Methode abgeschlossen — Review PASS, negatives Urteil bestätigt, zur Abnahme

**Entscheidung:** A48 (korrigierte Methode: 4 SMAs 5/10/38/80, SMA5/SMA10-Segmente, Richtung SMA38/80) ist nach Review **PASS mit Hinweisen** und abgearbeiteten Hinweisen (Commit `51ba27b`) **zur Abnahme** durch die Projektleitung. Kein neues RHCharting-Paket, v2.0.0 unverändert; alter Lauf `sma004` bleibt überholte Historie.

**Begründung:** Hohe Konkordanz (70,76 %) und Struktur-Lift leicht über 1 (1,076), aber die Kombination hat Lift 0,965 < Basisrate und kausal nach 5+1 bps keinen Netto-Vorteil über Val/Test/OOT (Val +1,871 %/Test −1,006 %/OOT −5,267 % vs. Buy & Hold +0,097/+1,905/+11,969 %); Negativkontrolle ok. Review-Hinweis zur asymmetrischen Lead/Lag-Metrik wurde durch neutrale Formulierung behoben (keine Frühindikator-Behauptung).

**Auswirkung:** A48 `task_status: zur Abnahme`, `phase: 7`; Tagesplan-Schritt 11 offen; 47 fokussierte Tests grün; Commit/Push durch Master; keine Profitabilitätsbehauptung.

## 2026-12-30: A48 Methode korrigiert — SMA5/SMA10-Segmente + SMA38/80, Neustart der Umsetzung

**Entscheidung:** Die bisherige A48-Umsetzung (Fenster-Swings mit `k` Bars) wird als überholt markiert und nicht abgenommen. Verbindliche Methode laut Projektleitung: vier SMAs (5/10/38/80 auf Close); lokale Highs/Lows aus den Segmenten zwischen SMA5/SMA10-Crosses (SMA5>SMA10 → höchstes High, SMA5<SMA10 → tiefstes Low, Bestätigung am nächsten Cross); benachbarte Highs/Lows → HH/HL/LH/LL; Richtung über SMA38/SMA80. Neuberechnung in neuer isolierter Mappe (`20261230_a48_marktstruktur_sma005/`).

**Begründung:** Projektleitung hat die ursprüngliche Ermittlung als falsch eingeordnet und die Regel im Chat präzisiert und bestätigt („richtig genau so“). Ein Ergebnis auf Basis der falschen High/Low-Definition wäre nicht aussagekräftig.

**Auswirkung:** A48 `task_status: in Arbeit`, `phase: 1`; alter Lauf `sma004` bleibt als Historie, nicht Ergebnisgrundlage; Abnahme (Tagesplan Schritt 10) zurückgestellt, Schritt 11 neu; A48-Session erneut geclaimt und beauftragt; A45–A47/RHCharting v2.0.0 unverändert.

## 2026-12-30: A48 Review-Nacharbeit bestanden — negatives Urteil bestätigt, zur Abnahme

**Entscheidung:** Nach Review-FAIL (M1 Trade-Renditen/PF, M2 PR-AUC-Ties, M3 config/Manifest) und Nacharbeit in `5939388` + `db97472` ist A48 mit **PASS mit Hinweisen (kein Blocker)** zur Abnahme freigegeben. Kein neues RHCharting-Paket, v2.0.0 unverändert.

**Begründung:** Alle drei Muss-Befunde nachweislich behoben (Einzel-Trade-Renditen korrekt, PR-AUC tie-invariant, frischer Checkout 10 passed); Kernzahlen und Urteil unverändert. Nicht-blockierende Hinweise (aggregierter `mean_profit_factor`, Lead/Lag-Methodik, Manifest-Schreibort) sind dokumentiert/nachrangig.

**Auswirkung:** A48 `task_status: zur Abnahme`, `phase: 7`; Tagesplan-Schritt 9 erledigt, Schritt 10 (Abnahme) offen; fokussierte Tests 47 passed; Commit/Push durch Master.

## 2026-12-30: A48 umgesetzt — Marktstruktur + SMA(38/80): Methode nicht belastbar bestätigt, kausal kein Netto-Vorteil, kein neues RHCharting-Paket

**Entscheidung:** A48 liefert ein ehrliches negatives Ergebnis: Die Kombination aus HH/HL/LH/LL-Struktur und SMA(38/80) ist zwar mehrheitlich konkordant (58,05 %), trifft Richtungswechsel aber nicht besser als die Basisrate (Lift 0,851) und erzielt netto nach 5+1 bps über Validation/Test/OOT keinen Vorteil (Kombination `pattern` +1,571 % / −2,148 % / −7,764 %). Kein neues RHCharting-Paket; Bestand v2.0.0 bleibt unverändert.

**Begründung:** Projektleitung hat A48 mit der Frage nach „bewährt" und „gewinnbringend nutzbar" freigegeben. Die Testkriterien verlangen belastbare Out-of-Sample-Netto-Handelbarkeit über alle Splits und eine bestandene Negativkontrolle; beides ist nicht erfüllt. Ein Paketexport ohne kausalen Vorteil wäre irreführend.

**Auswirkung:** Neue isolierte Mappe `rl_trader/experiments/20261230_a48_marktstruktur_sma004/`, F37, Tests T48.01–T48.10; A45–A47 und RHCharting-Bestand byte-identisch unverändert. Aufgabe zur Abnahme durch die Projektleitung; Tagesplan-Hoheit bleibt beim Master.

**Nacharbeit nach Review:** Review-Befunde behoben: `trade_net` nutzt Equity vor Einstieg (korrekte Trade-Trefferquote/PF), PR-AUC mit Tie-Gruppen (Kombination 0,315, Lift 0,851 unverändert), A48-`config.json` getrackt und Manifest in `run_experiment` eingebunden; Report/OKF-Zahlen neu erzeugt. Urteil und Netto-Renditen bleiben unverändert negativ.

## 2026-12-30: A48 per Chat freigegeben und beauftragt

**Entscheidung:** Projektleitung hat A48 per Chat freigegeben („freigaben erteilt A48 Session ist vorhanden“); Master trägt `freigabe: true` ein und beauftragt die vorhandene Session `ses_d3a65c3ffffdvYfAoADyryd6Zb` (Titel „A48“) per Startprompt.

**Begründung:** Ausdrücklicher Freigabeauftrag der Projektleitung; Aufgabe war definiert und lag mit `freigabe: false` bereit.

**Auswirkung:** A48 `task_status: in Arbeit`, `phase: 1`, Aufgabe geclaimt; Tagesplan-Schritt 9 auf erledigt; Umsetzung durch Worker-Session (TDD, isolierte Experimentmappe, kausaler Backtest, Val/Test/OOT, Negativkontrolle, ggf. RHCharting-Paket).

## 2026-12-30: A48 angenommen — Marktstruktur (HH/HL/LH/LL) kombiniert mit SMA(38/80) prüfen

**Entscheidung:** Neue Aufgabe A48 angelegt (noch `freigabe: false`, wartet auf ausdrücklichen Freigabeauftrag der Projektleitung). Geprüft wird die Kombination aus Marktstruktur-Regel (HH/HL = Aufwärtstrend, LH/LL = Abwärtstrend, Richtungswechsel bei Strukturwechsel bzw. Bruch/CHoCH) und SMA(38/80) zur Richtungsbestimmung – methodisch (Konkordanz, Lead/Lag, Widersprüche) und empirisch (Relevanzstatistik, kausaler Backtest 5+1 bps, Splits 70/15/15 + OOT AAPL, Negativkontrolle).

**Begründung:** Projektleitung fragte am 2026-12-30, ob die Kombination mit SMA 38 und SMA 80 als Methode bewährt ist und sich gewinnbringend ausnutzen lässt. A45–A47 haben nur RSI-Divergenzen (mit/ohne SMA-Cross) geprüft; die Struktur-Regel selbst und ihre Kombination mit SMA(38/80) wurden noch nicht getestet. „Bewährt" wird operational als out-of-sample netto nach Kosten belastbar definiert, „gewinnbringend" als kausaler Netto-Vorteil über Validation und Test/OOT.

**Auswirkung:** Neu: `wissen/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md`, Aufgabenindex-Eintrag unter „Laufende Aufgaben", Tagesplan-Schritt 9, Projekt-Log. A45–A47 und RHCharting-Bestand (v2.0.0) bleiben unverändert; kein Worker beauftragt, bis freigegeben.

## 2026-12-30: A47 umgesetzt — Cross-in-H-Bedingung beschreibend teilweise, kausal kein Netto-Vorteil, kein RHCharting-Paket v3.0.0

**Entscheidung:** A47 wird in neuer, isolierter Experimentmappe `rl_trader/experiments/20261230_a47_rsi_cross_filter003/` umgesetzt (A45/A46 und RHCharting-Pakete byte-identisch unverändert). Bedingte Ex-post-Statistik über H ∈ {5,10,20,30,50} mit SMA(38/80)-Cross, getrennten Gruppen (Cross in H / kein Cross in H / alle / richtungsgleich / Golden / Death / Basisrate), Backtest mit 5 bps Kommission + 1 bps Slippage pro Positionswechsel, Splits 70/15/15 + OOT AAPL, Auswahl nur Validation, einmalige Test/OOT-Bewertung, Negativkontrolle (Seeds 42/43/44), strikte Trennung Ex-post-Lookahead vs. kausaler Schwellenfilter (nur Bars ≤ t). Ehrliches Urteil ohne Export: **kein RHCharting-Paket v3.0.0**, v2.0.0 bleibt Bestand.

**Begründung:** Die Projektleitung vermutete, nur RSI-Divergenzen vor einem SMA-Cross seien aussagekräftig. A46 hatte nur Häufigkeit/Abstand gemessen (keine Häufung), nicht die bedingte Relevanz. Die Auswertung zeigt: Beschreibend erhöht die Cross-in-H-Bedingung den Lift nur bei H=20/30/50 (z. B. H=30 n=57, Treffer 75,44 %, Lift 2,387 vs. alle 1,952; H=5/10 darunter). Die Ex-post-Gruppe (Lookahead, obere Grenze) schlägt alle Divergenzen in allen Splits (Val −0,093 %/Test +0,493 %/OOT +1,959 % vs. −0,458 %/+0,073 %/+1,357 %), ist aber nicht handelbar. Der kausale Filter (Val +0,129 %/Test −0,200 %/OOT −0,572 %, nur 6/7/8 Trades) liefert keinen belastbaren Netto-Vorteil über alle Splits und schlägt die Baseline nicht durchgehend; Negativkontrolle ok=True. Damit ist die Hypothese als handelbare Regel nicht bestätigt; ein v3.0.0-Paket wäre nicht durch die Akzeptanzkriterien gedeckt.

**Auswirkung:** Neu/geändert: `rl_trader/experiments/20261230_a47_rsi_cross_filter003/` (`a47_cross_filter.py`, `a47_experiment.py`, `run_a47.py`, `config.json`, `README.md`, `rsi_divergence.py`-Snapshot, `results/run001/*`, `results/reports/a47_cross_filter_report.md`, `source_manifest.json`), Tests `tests/test_rsi_divergence_cross_filter_a47.py` + `tests/test_rl_rsi_divergence_cross_filter_a47.py` (**15 passed**, inkl. 2 Review-Regressionstests), F36, Aufgabe A47 (`task_status: zur Abnahme`), Features-/Aufgabenindex, Projekt-Log. Keine Änderung an A45/A46/RHCharting-Interna/v2.0.0, keine neuen Abhängigkeiten, keine Secrets, Rohdaten/Artefakte nicht im Git. Tagesplan bleibt Master-Hoheit. Keine Profitabilitätsbehauptung.

**Review-Nachtrag (2026-12-30):** Unabhängiger Reviewer: **PASS mit Hinweisen, kein Blocker**. Behoben: (1) Trefferquoten-/PR-AUC-Aggregation zählt Serien ohne Trades/Signale nicht mehr mit Gewicht 1 als Fehltreffer (neue Regressionstests; korrigierte Trefferquoten z. B. kausal Val 5/6 = 83,3 %, Test 1/7 = 14,3 %, OOT 2/8 = 25,0 %; Kern-Nettozahlen unverändert); (2) OKF/README-Zahlen auf das gewählte Setup (rsi14/lb100) korrigiert und Kandidatenliste präzisiert (5 Kombinationen); (3) Reproduktionskommando auf `results/run002` bzw. `--allow-overwrite` umgestellt. Nicht-blockierende Hinweise (Cache-Key, `valid_future`, Report-Overwrite, hartkodierte Narrativ-Texte, gitignorierte `config.json`, `hash()` in Testdaten, Negativkontroll-Schwelle) im Review dokumentiert; Urteil unverändert.

## 2026-12-30: A46 umgesetzt — variables Parametergitter, SMA-Cross-Abstand, extensives RL, eigenes RHCharting-Paket v2.0.0

**Entscheidung:** A46 wird in neuer, isolierter Experimentmappe `rl_trader/experiments/20261230_a46_rsi_divergence002/` umgesetzt (A45-Bestand byte-identisch). A46-Parameterraum: `lookback` 10–100 (Validierung `validate_a46_params`, A45-Kompatibilität `validate_params` ab 1 bleibt für Bestandstests erhalten), `rsi_period` variabel (Gitter 14/21/28), `sma_fast`/`sma_slow` Default 38/80; Gitter über 30 Kombinationen × 33 CSVs, SMA-Cross-Abstandsanalyse (Lead vor/nach Cross, Bins, Median/IQR, Basisrate, bull/bear, Timeframe/Ticker/gepoolt). Extensives RL mit dokumentiertem Budget (3 Seeds, 50 Iterationen, 12 Kandidaten; 2 Envs × 32 Rollout = 64 Schritte je Iteration, 3.200 Env-Schritte je Lauf ≈ 16× A45 gesamt), Auswahl nur Validation, Test/OOT einmalig, Negativkontrolle. Neues RHCharting-Paketverzeichnis `rhcharting_package/rsi_divergence_opt_v2/` mit `id: rsi_divergence_opt` **version 2.0.0** (A45 `rsi_divergence_opt/` v1.0.0 bleibt unverändert); Manifest deklariert alle 11 Parameter mit Typ/Default/Bereich, Adapter validiert und wendet sie kausal an, 15 Features inkl. SMA-Cross-Kontext, Builder `build_rsi_divergence_package_v2.py`, E2E `--model rsi_divergence_v2`.

**Begründung:** A45 war auf Lookback 5/RSI 14 und 1 Seed/4 Iterationen begrenzt und das RHCharting-Paket konnte nur `threshold`/`cooldown_bars` variieren. Die Projektleitung verlangte variables Betrachtungsfenster (10–100), variable RSI-Periode, extensiveres Training und vollständige `params`-Variierbarkeit sowie die SMA(38/80)-Cross-Abstandsanalyse. Ein eigenes neues Paketverzeichnis mit Version 2.0.0 vermeidet Versionskollisionen und erhält den A45-Bestand; die Trennung von Gitterstatistik, RL und Export hält Befunde nachvollziehbar. Rechenbudget wurde bewusst über mehr Seeds/Iterationen/Kandidaten statt über teure Einzelrollouts skaliert und dokumentiert.

**Auswirkung:** Ergebnis: Gitter Top-Validation `rsi28_lb20` (Lift 2,132, PR-AUC 0,176; pooled Lift 2,032), `rsi14_lb10` pooled Lift 2,093/PR-AUC 0,322; SMA-Cross-Abstand zeigt systematisch **keine** Häufung (Gewinner ±10 Bars 11,13 % vs. Basis 26,46 %; alle 30 Kombinationen unter Basis) — ehrlicher negativer Befund zur Ausgangserwartung. RL-Gewinner auf Validation `rsi_period=14, lookback=100` schlägt Baseline nicht (+0,047 % vs. +0,107 %) → Kriterium nicht erfüllt; Negativkontrolle ok. Paket v2.0.0: Smoke 300 Bars/14 Signale, F1 0,360/0,359/0,372, Validator/E2E (inkl. lookback/rsi/sma-Overrides) grün; **56 fokussierte Tests passed** (33 neu + 23 A45; inkl. Range-Paritätstest Manifest↔Code). Neu/geändert: `rsi_divergence.py`, `verify_rhcharting_e2e.py`, `build_rsi_divergence_package_v2.py`, `rhcharting_package/rsi_divergence_opt_v2/`, Experimentmappe, drei neue Testdateien, F35 + OKF-Doku. Keine neuen Abhängigkeiten, keine RHCharting-Interna, keine Secrets, Rohdaten/ZIP ignored; keine Profitabilitätsbehauptung.

## 2026-12-30: A47 angenommen und per Chat freigegeben — RSI-Divergenzen nur vor SMA(38/80)-Cross backtesten (bedingte Relevanz, Ex-post vs. kausal)

**Entscheidung:** Neue Aufgabe A47 wird angelegt und auf ausdrücklichen Chat-Auftrag der Projektleitung freigegeben (`freigabe: true`; Projektleitung 2026-12-30: „Meine Erfahrung nach sind Divergenzen vor einem Cross aussagekräftig und werden von vielen Händlern gehandelt. Vielleicht sollten wir nicht alle RSI Divergenzen betrachten, sondern nur die, die vor einem SMA Cross auftauchen. Kannst du das noch mal als neue Aufgabe back testen lassen? Definiere diese Aufgabe?“). Rahmen: (1) nur Divergenzen mit SMA(38/80)-Cross innerhalb `H` Bars nach dem Signal („Cross-Filter“) vs. `kein Cross in H` vs. `alle` vs. Basisrate; H-Gitter mind. {5,10,20,30,50}; (2) Ex-post-Filter (Lookahead, Theorietest/obere Grenze) und kausaler Filter/Modell (nur Bars ≤ t: SMA-Abstand, Bars seit letztem Cross, Cross-Richtung, RSI-Level, ATR, Momentum) strikt getrennt; (3) gemeinsamer Backtest-Rahmen mit 5 bps Kommission + 1 bps Slippage, Val/Test/OOT (70/15/15 + OOT-Ticker AAPL), Auswahl nur Validation; (4) Negativkontrolle (geshuffelt/verschoben), Stichprobengrößen; (5) ehrliches Urteil; nur bei bestätigtem kausalem Netto-Vorteil über alle Splits Export als RHCharting-Paket v3.0.0 (mit Cross-Kontext/H-Params), sonst v2.0.0 unverändert; (6) A45/A46-Bestand unverändert.

**Begründung:** A46 hatte alle Divergenzen betrachtet und die Häufigkeit/Abstände in Cross-Nähe gemessen (keine Häufung: ±10 Bars 11,13 % vs. Basis 26,46 %). Die **bedingte Relevanz** – sind die wenigen Cross-nahen Divergenzen besser als alle anderen? – wurde damit noch nicht getestet. Die Projektleitung hält Cross-nahe Divergenzen aus Händlererfahrung für aussagekräftig; A47 schließt diese Lücke sauber, trennt aber zwingend zwischen Ex-post-Theorieprüfung (Cross in Zukunft bekannt) und handelbarem kausalem Filter, um Lookahead-Bias zu vermeiden.

**Auswirkung:** Neu `wissen/aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md` (`freigabe: true`, `task_status: in Planung`, `phase: 2 Planung`), Aufgabenindex-Eintrag unter „Laufende Aufgaben“, Projekt-Log-Eintrag, Tagesplan 2026-12-30 Schritt 7. Risikostufe groß/riskant (planner/coder/reviewer/tester). Nächster Schritt: Worker-Session beauftragen (`claim a47-…`); F36 am Aufgabenende.

## 2026-12-30: A46 angenommen und per Chat freigegeben — RSI-Divergenzen größer trainieren, variable Parameter (Lookback 10–100, RSI 14/21/X), RHCharting-Parameter variierbar

**Entscheidung:** Neue Aufgabe A46 wird angelegt und auf ausdrücklichen Chat-Auftrag der Projektleitung freigegeben (`freigabe: true`; Projektleitung 2026-12-30: „Ich möchte, dass du das auf größerem Format trainierst … Betrachtungszeitraum … variabel … zehn, 20, 30, 40, 50 … 100 Datenpunkte rückwärts, der RSI muss variabel einstellbar sein. 14, 21, X, alle Parameter müssen später auch in RHcharting Modell variiert werden können, lass das Training noch mal extensiver laufen. Mach gerne eine neue Aufgabe dafür.“). Rahmen: (1) `lookback` (Betrachtungszeitraum rückwärts in Bars) ganzzahlig 10–100, Trainingsgitter 10, 20, …, 100; (2) `rsi_period` variabel (mind. 14, 21, X); (3) alle Divergenz-Parameter im RHCharting-Modell zur Laufzeit über `params` variierbar (Manifest-Deklaration + Adapter, nicht nur `threshold`/`cooldown_bars`); (4) extensives RL-Training über alle 33 CSVs (≥ 3 Seeds, ≥ 50 Iterationen oder dokumentiertes Budget, ≥ 12 Kandidaten), Auswahl nur Validation, Test/OOT einmalig, Negativkontrolle, netto nach Gebühren; (5) SMA(38/80)-Crossovers als zusätzliche Indikatoren: Häufung von RSI-Divergenzen in Cross-Nähe und Abstand in Bars (insbesondere wie viele Bars **vor** dem Cross-over die Divergenz auftritt) analysieren, SMA-Perioden ebenfalls variierbar (Default 38/80); (6) neues/aktualisiertes RHCharting-Paket (z. B. `rsi_divergence_opt` v2.0.0) mit E2E-Parameter-Overrides; (7) A45-Bestand bleibt unverändert.

**Begründung:** A45 zeigte den belastbaren Statistik-Befund (Lift ~2,1) bei festem Lookback 5/RSI 14 und nur 4 RL-Iterationen/1 Seed; das RL-Validierungskriterium wurde nicht erfüllt. Die Projektleitung will den parameterfreien Betrachtungszeitraum (10–100 Bars rückwärts) und variable RSI-Perioden systematisch trainieren und später im RHCharting-Modell über `params` variieren können. Das erfordert ein extensiveres Training, ein parametrisiertes Modell/Manifest und eine neue Paketversion; Isolation und Split-Disziplin verhindern Overfitting/Leaks.

**Auswirkung:** Neu `wissen/aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md` (`freigabe: true`, `task_status: in Planung`, `phase: 2 Planung`), Aufgabenindex-Eintrag unter „Laufende Aufgaben“, Projekt-Log-Eintrag, Tagesplan 2026-12-30 Schritt 5. Risikostufe groß/riskant (planner/coder/reviewer/tester). Nächster Schritt: Worker-Session beauftragen (`claim a46-…`); F35 am Aufgabenende.

## 2026-12-30: A45 umgesetzt — kausale RSI-Divergenzen, isoliertes RL-Experiment, RHCharting-Paket `rsi_divergence_opt`

**Entscheidung:** A45 wird zweistufig umgesetzt: (1) kausale, parametrisierte RSI-Divergenz-Erkennung (`rsi_period`, `lookback`, `min_gap`, `mode` regular/hidden/both, `tolerance`, `price_tolerance_atr`, `atr_period`; Signale zur Bar `t` nur aus Bars ≤ `t`; Pivot-Bestätigung erst nach rechtem Fenster) mit `swing_high_low`-Wendepunkten (Fenster 6/6, 1,5 ATR, ATR 14, Horizont 6) und Relevanzstatistik (Trefferquote, Basisrate, Lift, PR-AUC, n je Serie/Ticker/Timeframe/gepoolt) auf allen 33 CSVs; (2) isolierte Experimentmappe `rl_trader/experiments/20261230_a45_rsi_divergence001/` (eigener Code-/Konfig-Snapshot, Seed 42, Overwrite-Guard, 70/15/15-Split + OOT `AAPL`, Auswahl nur auf `val`, Test/OOT einmalige Bewertung, Negativkontrollen geshuffelt/verschoben) auf Basis eines eigenen kausalen Umgebungs-/PPO-Snapshots (Marktfeatures + optionaler Divergenz-Block) statt Änderung von `rl_trader/`-Bestandsmodulen; (3) Export als eigenes RHCharting Model Package v1 `rhcharting_package/rsi_divergence_opt/` (v1.0.0, Adapter in reiner Python-Standardbibliothek, 12 kausale Features, Softmax-Linear-Gewichte als JSON, Stdlib-only `requirements.txt`, Smoke 300 Bars/31 Signale), Builder `build_rsi_divergence_package.py`, `verify_rhcharting_e2e.py --model rsi_divergence`. Gewählter Divergenz-Parametersatz (nur Validation): `rsi_period=14, lookback=5, min_gap=5, mode=regular, tolerance=2.0, price_tolerance_atr=0.0, atr_period=14`.

**Begründung:** Die Zweistufigkeit trennt statistische Relevanz (Lift 2,12–2,27, PR-AUC 0,25–0,33 → Divergenzen treffen Wendepunkte deutlich über Basisrate) vom Handelsnutzen. Im RL-Vergleich schlägt die Baseline ohne Divergenz-Feature auf Validation (+1,41 %) die beste Divergenz-Variante (+0,04 %); Test/OOT der Divergenz-Variante sind positiv (+1,50 %/+7,19 %, OOT nur 3 Trades), aber die Negativkontrollen auf Test ebenfalls (+1,64 %/+1,96 %) → kein belastbarer RL-Vorteil, negatives Ergebnis wird ehrlich dokumentiert. Die stdlib-only Laufzeit vermeidet PyTorch/TA-Lib in RHChartings isolierter `.venv`; die eigene Experimentmappe erhält Bestandsruns und Reproduzierbarkeit.

**Auswirkung:** Neu `rsi_divergence.py`, `build_rsi_divergence_package.py`, `rhcharting_package/rsi_divergence_opt/` (Manifest, Adapter, Runtime-lib, Artefakte, Smoke, README), Experimentmappe mit Ergebnissen/Bericht (`results/run001/`, `results/relevance/`, `results/reports/`), Tests `tests/test_rsi_divergence.py` (9), `tests/test_rl_rsi_divergence.py` (9), `tests/test_rhcharting_package_rsi_divergence.py` (5) → **23 passed**; `verify_rhcharting_e2e.py --model rsi_divergence` E2E OK; F34/`features.md`, Aufgabe A45 (`zur Abnahme`), Log, Aufgabenindex aktualisiert. Keine RHCharting-Interna, keine Secrets, keine neuen externen Abhängigkeiten; ZIP/`raw_data` gitignored. Keine Profitabilitätsbehauptung.

## 2026-12-30: A45 angenommen und per Chat freigegeben — RSI-Divergenzen als Umkehrpunkte, RL-Training & RHCharting-Export

**Entscheidung:** Neue Aufgabe A45 wird angelegt und auf ausdrücklichen Chat-Auftrag der Projektleitung freigegeben (`freigabe: true`; Projektleitung 2026-12-30: „ja“ auf alle Rückfragen incl. Anlegen, Freigeben und Starten). Rahmen laut Projektleitung: (1) alle 33 Rohdaten-CSVs (11 Ticker × 5Min/15Min/1Hour) in `raw_data/` nutzen; (2) RSI-Divergenz-Parameter (RSI-Periode, Lookback, Mindestabstand, Regular/Hidden, Toleranz/Schwelle) sind einstellbar bzw. werden per RL-Training gesucht; (3) zweistufig: zuerst statistische Relevanzprüfung, dann RL-Experiment; (4) isolierte Experimentmappe auf Basis `rl_trader/` mit Split Validation/Test/OOT; (5) Erfolgskriterium: Divergenz erhöht Wendepunkt-Trefferquote über Basisrate UND RL-Netto nach Gebühren schlägt Baseline (negatives Ergebnis zulässig); (6) Ziel: neues Modell, das als RHCharting Model Package v1 exportiert werden kann. Risikostufe groß/riskant → granularer TDD-Plan, Reviewer und Tester.

**Begründung:** Die Projektleitung möchte die Relevanz von RSI-Divergenzen als Umkehrpunkte nicht nur statistisch prüfen, sondern daraus ein belastbares, exportierbares Handels-/Indikator-Modell ableiten. Die Zweistufigkeit trennt Interpretierbarkeit (Statistik) von Handelsnutzen (RL netto nach Gebühren); die Isolation erhält das bestehende `rl_trader/`-Bestandsrecht und Reproduzierbarkeit; der RHCharting-Vertrag stellt die Anschlussfähigkeit an den Chart-Export sicher.

**Auswirkung:** Neu `wissen/aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md` (`freigabe: true`, `task_status: in Planung`, `phase: 2 Planung`), Aufgabenindex-Eintrag unter „Laufende Aufgaben“, Projekt-Log-Eintrag und Tagesplan-Schnitt 2026-12-30. Nächster Schritt: Beauftragung einer Worker-Session (`coder`/`planner`) mit `claim A45`. F34 und Umsetzungsdetails werden gebündelt am Aufgabenende gepflegt.

## 2026-12-29: A43/A44 umgesetzt — RHCharting-Modellpaket v1 (inkl. Abschnitt 11) zur Abnahme

**Entscheidung:** Der Gewinner `baseline_opt`/`base_07` wird als `rhcharting_package/turning_point_baseline_opt` (Model Package v1, Version `1.0.1`) geliefert. Die Laufzeitinferenz erfolgt in reinem NumPy (`runtime/lib/model.py`) aus aus dem Checkpoint extrahierten Gewichten (`artifacts/model_weights.npz`); PyTorch ist keine Laufzeitabhängigkeit, der Checkpoint bleibt Provenienz. `runtime/system_packages` entfällt, weil `TA-Lib==0.8.4` als Wheel mit statisch gebundener C-Bibliothek installiert. Parameter `params.threshold`/`params.cooldown_bars` überschreiben die Manifest-Defaults 0.5/5; unbekannte Parameter werden ignoriert und als Warnung gemeldet. Die Outputs deklarieren `pane`/`style` (Wahrscheinlichkeiten separat/Linie, Signale separat/Histogramm, Confidence/Valid separat/Linie). Für ZIP-Uploads gelten dokumentierte Schutzlimits (ZIP ≤ 256 MiB, entpackt ≤ 256 MiB, ≤ 2000 Einträge, Ratio ≤ 100:1), geprüft durch `validate_rhcharting_package.py`; `verify_rhcharting_e2e.py` verifiziert den Abschnitt-11-Fluss lokal. Freigaben: A43 per Chat („starte A43“), A44 per Chat („A44 kannst du gleich mit erledigen“) und `freigabe: true` in beiden Aufgaben.

**Begründung:** Der Vertrag verlangt ein selbstständiges, offline deterministisches Paket, das RHCharting in einer isolierten `.venv` installieren und im Chart anwenden kann (Abschnitt 1–11). Die NumPy-Inferenz vermeidet eine mehrere GB große PyTorch/CUDA-Installation in der Modell-`.venv` und hält die Abweichung zur PyTorch-Referenz unter 1e-6; deterministische Gewichts-/ZIP-Erzeugung macht Builds reproduzierbar. Die Output-Metadaten und ZIP-Schutzprüfungen sind Auflagen des A44-Nachtrags.

**Nachprüfung (RHCharting, 2026-12-29):** Format/Manifest/Hashes, ZIP-Erkennung, `.venv`-Installation, Smoke-Test (`bereit`) und unabhängige Ausführung/Bewertung bestanden (AAPL 1h Turn-F1 0.5147, MSFT 15m Turn-F1 0.4200). Wegen Versionskollision mit dem bestehenden `1.0.0`-Beispielpaket derselben ID wurde die Version auf **`1.0.1`** erhöht und `model_version` in Smoke-Request/-Expected sowie alle Hashes neu erzeugt (Modellgewichte/Metriken unverändert).

**Auswirkung:** Neu `rhcharting_package/turning_point_baseline_opt/` (Manifest, Adapter, Runtime-lib, Requirements, Artefakte, Smoke-Referenz, README), `build_rhcharting_package.py`, `validate_rhcharting_package.py`, `verify_rhcharting_e2e.py`, `tests/test_rhcharting_package.py`; `python3 -m pytest tests/test_rhcharting_package.py -q` **22 passed** (T43.01–T43.10, T44.01–T44.12); E2E OK (ZIP 115 941 B / entpackt 186 811 B / 1,647:1, frisches venv mit Python 3.13.18, TA-Lib 0.8.4, Smoke reproduziert, MSFT-15m-Override 29→17 Signale, Paketbaum unverändert); A43/A44 auf `task_status: zur Abnahme`, F33/`features.md`, Log, Aufgabenindex und Tagesplan aktualisiert. Keine RHCharting-Interna geändert; `tools/tests` hat 2 vorbestehende unabhängige Altfehler (Postfach-gitignore-Archiv, Tagesplan-Tag 2026-12-14), unverändert.

## 2026-12-26: Schlanker, risikobasierter Projekt-Workflow (Regeln 1–8)

**Entscheidung:** Die Projektleitung hat am 2026-12-26 den Workflow auf Durchsatz statt Pflicht-Zeremonie umgestellt: (1) Risikostufen klein/mittel/groß-risikant statt 5er-Subagenten-Kette; eine Arbeitssession erledigt kleine/mittlere Aufgaben end-to-end, Subagenten nur bei Bedarf, für Parallelität oder unabhängige Prüfung. (2) Planungstiefe nach Aufgabentyp: granularer TDD-Plan nur für große/riskante Aufgaben und Produktionscode, Experimente leichtgewichtig. (3) Build-vs-Use nur bei neuer externer Abhängigkeit oder größerem Eigenbau; der Master darf zeitboxed (ca. 10 Min.) selbst recherchieren. (4) Ein Freigabe-Gate: `freigabe: true` in der Aufgabe; Wellen sind nur ein optionaler Sammelschalter. (5) Status/`aktuell` nur bei Annahme, Start, Blockade und Abschluss; OKF gebündelt am Aufgabenende; Postfach nach Subagenten nur bei paralleler Arbeit. (6) Master-Statusprüfung ereignisbasiert bzw. alle 10–15 Minuten statt alle 2 Minuten. (7) Commits gebündelt: ein Abschluss-Commit je Aufgabe, ein Abnahme-Commit; Zwischenstände nur zur Sicherung. (8) Tagesplan nur bei mehreren parallelen Sessions/Aufgaben; bei Einzelstrang genügt die Aufgabenliste. Der Master darf kleine, risikolose Änderungen selbst umsetzen.

**Begründung:** Die bisherige Pflicht-Kette planner→coder→reviewer→tester→documenter plus Mikro-Statuspflege, Doppel-Freigabe und 2-Minuten-Polling kostete bei 42 Aufgaben/236 Commits und überwiegend sequenziellen Läufen mehr Koordinations- als Fachzeit; Subagenten auf demselben Modell brachten bei kleinen Aufgaben wenig unabhängigen Prüfwert. Tests, Freigabe-Recht, Git-Sicherung und OKF-Pflege bleiben erhalten.

**Auswirkung:** Root-`AGENTS.md`, `docs/agents/aufgaben-lebenszyklus.md`, `build-vs-use.md`, `tagesstart-sessions.md`, `okf-pflege.md` sowie `.opencode/agents/{planner,coder,reviewer,tester,documenter}.md` angepasst. Keine Code-/Tool-Änderungen.

## 2026-12-21: A42 durch die Projektleitung abgenommen

**Entscheidung:** Die Projektleitung hat A42 („Thesis-Simulationslauf mit realen Daten (A37-Quellen, A38-Regeln, A39-Simulation)“) am 2026-12-21 per Chat abgenommen („A42 ist fertig“). Die Abnahme gilt auf Basis der dokumentierten Grenzen: reale freie Quellen mit Lücken (DoltHub EOD 79 Nullzeilen-Tage, EOD statt Intraday, Alpaca Indicative kein OPRA, Modellpreise kein Fill, DoltHub nur interne Forschung/keine Redistribution); **keine Profitabilitätsbehauptung** (beide Läufe netto negativ).

**Begründung:** A42 stand auf `task_status: zur Abnahme`; Review und Tester PASS, 8 A42-Vertragstests (T42.1–T42.12) und der Master-Gesamtlauf mit **321 passed** sind grün, Commit `e46b10b` enthält neben Quellen-/Laufdoku/OKF auch die 3 testgedeckten Bugfixes. Determinismus (byte-identische Text-/PNG-Artefakte und Manifest-Hashes je Modus) und Schutzpfaden (keine Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`, `config/thesis_rules.yaml`; keine Secrets) sind belegt. Die Abnahme durch die Projektleitung erfüllt das Menschen-Recht.

**Auswirkung:** A42 auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabenindex (zu den abgeschlossenen Aufgaben), F32/`wissen/features.md`, Projekt-Log und Tagesplan Schritt 7 (`erledigt`) aktualisiert; Commit `e46b10b` und Doku-Commit nach GitHub gepusht. Rohartefakte unter `vol_pipeline_standalone/artifacts/` bleiben gitignored (keine Redistribution). Keine neue offene Aufgabe: Ein Neu-Lauf des A40-Abschlussberichts (`thesis_final_report`) auf den realen A42-Artefakten ist nicht Teil von A42 und wäre eine eigene, von der Projektleitung zu beauftragende Aufgabe.

## 2026-12-21: A42 reale Quellen, Entry-Date-Quote-Scope, Provenienz und Bugfixes

**Entscheidung:** Der reale Thesis-Simulationslauf A42 wird deterministisch auf den freien A37-Quellen mit unveränderten A38-Regeln und der A39-Engine (QuantLib `1.44.1`) gefahren. DoltHub-EOD-Optionen werden gezielt über den **Entry-Date-Scope** (t0-14 Handelstage und t0 je Event, 364 Ticker-Tag-Paare) abgefragt; fehlende Tagesquotes außerhalb der Entry-Dates führen zu einem dokumentierten `market_mid`-Exit-Fallback auf `quantlib_theory` (Entry strikt Marktquotes). DoltHub bleibt wegen unklarer Lizenz **nur interne Forschung, keine Redistribution**. Alpaca Basic/Indicative wird optional mit vorhandenen ENV/`.env`-Keys als Gegenprobe gelaufen, nicht für die Simulation verwendet. Bei echten Daten gefundene Fehler in A36–A39-Modulen werden minimal und testgedeckt in A42 behoben und im Log ausgewiesen. Beide Läufe sind negativ; es gilt **keine Profitabilitätsbehauptung**.

**Begründung:** Die Vorgaben der Projektleitung (2026-12-21) verlangen ausschließlich vorhandene A37-Loader/A39-Module, keine neuen Abhängigkeiten außer dem gepinnten QuantLib, unveränderte Regeln und offene Coverage-/Lücken-Dokumentation. Der Entry-Date-Scope konzentriert die lückenhafte DoltHub-Abdeckung auf die handelsrelevanten Entry-Fenster und macht den Exit-Fallback transparent; die gezielten Loader-Fixes (Dolt-CLI-Getter, VIX-Pfad `yahoo/vix.csv`, Skip-Notizen in `skipped`/Report) waren ohne Regeländerung nötig, damit die realen Läufe vollständig und reproduzierbar sind. `artifacts/` bleibt gitignored; Kennzahlen/Hashes/Coverage werden im OKF versioniert. Kein neuer Build-vs-Use-Bedarf.

**Auswirkung:** Neue Doku `wissen/projekt/thesis-simulation-lauf.md` (Quellen-/Input-/Artefakt-Hashes, Konfiguration, Reproduktionskommandos, Coverage-Matrix inkl. 79 Nullzeilen-Tage, Kennzahlen getrennt `quantlib_theory`/`market_mid`, Determinismus, Datenlimitationen, Bugfix-Transparenz); Feature F32, `wissen/features.md`, `wissen/log.md`, Aufgabenindex; A42 auf `zur Abnahme`. Bugfixes in `dolt_options_loader.py`, `thesis_event_study.py`, `thesis_simulation.py` plus Regressionstests (`test_thesis_data_sources.py` 22 passed, `test_thesis_event_study.py` 44 passed, `test_thesis_pricing_journal_stress.py` 21 passed) und neue Vertragsdatei `tests/test_thesis_real_run_contract.py` (T42.1–T42.12). Doku-Klärung (2026-12-21): Im `market_mid`-Lauf bleiben alle 87 Entry-Fills Marktquotes (`pricing_source=dolt_options`, Entry-Legs `quote_source=dolt_options`), die Exits fallen auf `quantlib_theory` zurück (`exit_pricing_source=quantlib_theory`); das Trade-Feld `fill_is_theoretical` ist konservativ das OR aus Entry- und Exit-Fill und daher dort `true` — keine stille Vermischung, Quellen je Leg/Exit transparent. Keine Änderungen an `config/thesis_rules.yaml`/`config/data_sources.yaml`, Schutzpfaden oder Secrets.

## 2026-12-21: A40 Evidenz-Gate — Standardannahmen zu Stichprobe, Signifikanz und Urteilen

**Entscheidung:** Für das A40-Evidenz-Gate gelten dokumentierte Standardannahmen: Mindeststichprobe **>=100 Earnings-Events gesamt** und **>=30 Trades je Strategie und Split** (unterschritten → `nicht prüfbar (Datenlage)`, kein Bestehen auf kleiner Stichprobe). Primäre Bestätigungsstichprobe ist `validation`+`test` **ohne OOT-Holdout** (`AAPL, AMZN` separat); `explore` ist reines Tuning und geht nie in ein Urteil ein; Tuning auf `test`/OOT ist fail-closed verboten. Statistik: Bootstrap-95%-CI, zweiseitiger Vorzeichen-/Permutationstest, Holm-Korrektur über alle getesteten Hypothesen mit `alpha=0.05`, fester Seed `20261221`. Positiver Befund nur aus einem Ticker/Quartal → `widerlegt` (`single_ticker_bias`, „nicht robust“). Element 1 mit ausschließlich `proxy_not_iv` → `nicht prüfbar (Datenlage)` mit „nicht historisch prüfbar mit freien Quellen“. Keine Promotion-Empfehlung ohne ausdrückliche menschliche Freigabe.

**Begründung:** Die Vorgaben der Aufgabe nennen Mindeststichprobe, Bootstrap/Permutation, Multiple-Testing-Korrektur, Stabilität und die Trennung von Evidenz und Vermutung, überlassen die exakten Schwellen aber dem Plan. Die Werte schließen Zufallstreffer/Overfitting aus, halten Split- und OOT-Grenzen ein und sind deterministisch reproduzierbar; die Urteilslogik bleibt transparent (`reason_code`, Konfidenz, Datenbasis, Limitationen) und unterscheidet Evidenz von Vermutung.

**Auswirkung:** `vol_pipeline_standalone/src/vol_pipeline/thesis_evidence.py`, `thesis_final_report.py`, `tests/test_thesis_evidence.py` (15 Tests, Gesamtsuite 308 passed), `docs/THESIS_EVIDENCE.md`, Feature F31; Fixture-Offline-Lauf in `artifacts/thesis/final_*` (gitignored) weist ehrlich `nicht prüfbar (Datenlage)` aus; reale Daten folgen mit A42. Keine Änderungen an Produktionsmodellen/Alt-Runs/Schutzpfaden.

## 2026-12-21: A40 abgenommen, A42 per Chat freigegeben

**Entscheidung:** Die Projektleitung hat A40 („Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These“) am 2026-12-21 per Chat abgenommen („A40 ist fertig“) und im selben Auftrag die nächste Aufgabe **A42** freigegeben („Okay, dann gib mir den prompt für die nächste Aufgabe. A40 ist fertig.“). Der Master hat A40 auf `task_status: abgeschlossen` (Phase 8, `aktuell` geleert) und A42 auf `freigabe: true` gesetzt.

**Begründung:** A40 stand auf `zur Abnahme`; Commit `c55b74e`, 15 fokussierte Tests und der Master-Gesamtlauf mit 308 passed sind grün, Doku/F31/Logs liegen vor, Review/Tester PASS. Die Chat-Nachricht bezieht sich eindeutig auf die einzige nächste Aufgabe A42 (nach A40); sie wird gemäß Entscheidung 2026-12-13 als ausdrückliche Chat-Freigabe dokumentiert. A42 nutzt nur bestehende A37-/A39-Module (kein neuer Build-vs-Use-Bedarf, keine neuen Abhängigkeiten); Vorgänger A40 ist abgeschlossen.

**Auswirkung:** A40 in den abgeschlossenen Aufgaben, F31/`features.md` und Tagesplan Schritt 4 (`erledigt`) aktualisiert. A42 `freigabe: true`, `task_status: geplant`, `aktuell: PM: freigegeben 2026-12-21 per Chat; wartet auf Worker-Start`; Tagesplan Schritt 7 `offen`; Worker-Session `worker-a42` kann durch die Projektleitung gestartet werden. Keine Änderungen an Code, Daten oder `config/thesis_rules.yaml`.

## 2026-12-21: A42 angelegt — Thesis-Simulationslauf mit realen Daten nach A40

**Entscheidung:** Nach Abschluss von A40 wird ein realer, deterministischer Thesis-Simulationslauf als neue Aufgabe **A42** durchgeführt: Datenbeschaffung ausschließlich über die vorhandenen A37-Loader (SEC EDGAR 8-K Item 2.02, Yahoo-OHLCV + CBOE VIX, DoltHub `post-no-preference/options` EOD, optional Alpaca Indicative nur mit vorhandenen ENV/`.env`-Keys) nach `vol_pipeline_standalone/artifacts/sources/`; danach `run_thesis_simulation` (A39, QuantLib `1.44.1`) mit unveränderten A38-Regeln (`quantlib_theory`, soweit Marktquotes vorliegen auch `market_mid`-Gegenprobe). Ergebnisse/Artefakte bleiben gitignored; Hashes, Coverage/Lücken und Kennzahlen werden in `wissen/projekt/thesis-simulation-lauf.md` dokumentiert.

**Begründung:** Die Projektleitung hat die Einplanung ausdrücklich beauftragt („danach diese Simulation laufen lassen“). Bisher existieren nur Fixture-/Testläufe; reale Quellen fehlen in `artifacts/` (gitignored). A40 (Evidenz-Gate/Statistik/Abschlussbericht) bleibt davon unberührt und ist Vorgänger. Es wird keine neue Komponente und keine neue Abhängigkeit benötigt (Build-vs-Use nicht erneut erforderlich); A37/A38/A39 sind abgeschlossen und abgenommen. DoltHub-Daten dürfen nur intern genutzt, nicht redistributiert werden; keine Secrets/Keys im Repo.

**Auswirkung:** Neue Datei `wissen/aufgaben/a42-thesis-simulationslauf-reale-daten.md` (Arbeitspakete P1–P6, AKs, T42.1–T42.12), `task_status: geplant`, `freigabe` nicht gesetzt (fail-closed — Start erst nach ausdrücklicher Freigabe durch die Projektleitung und A40-Abschluss); Aufgabenindex und Tagesplan Schritt 7 (blockiert) aktualisiert; keine Änderungen an Bestandsmodulen, `config/thesis_rules.yaml` bleibt unverändert.

## 2026-12-21: A39 durch die Projektleitung abgenommen

**Entscheidung:** Die Projektleitung hat A39 („Optionsstruktur-, Journal- & Risikosimulation mit QuantLib (Extremstress < 1 %)“) am 2026-12-21 per Chat abgenommen („A39 Abgenommen“). Die Abnahme gilt auf Basis der dokumentierten Grenzen (Modellpreise `quantlib_theory` sind keine echten Fills; Alpaca Indicative ist kein OPRA-Feed; DoltHub-EOD nur interne Forschung).

**Begründung:** A39 stand auf `task_status: zur Abnahme`; Review und Tester haben alle AKs PASS gemeldet (keine kritischen offenen Befunde), die fokussierten 19 Tests und der Master-Gesamtlauf mit 293 passed sind grün, zwei Läufe erzeugen byte-identische Artefakte, 300-DPI-PNGs und Manifest liegen vor. Die Abnahme durch die Projektleitung erfüllt das Menschen-Recht.

**Auswirkung:** A39 auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgaben-Index bereinigt (A39, A33, A34, A41 zu den abgeschlossenen Aufgaben), F30/`wissen/features.md`, Projekt-Log und dieses Log aktualisiert. A40 (Evidenz-Gate, Statistik & Abschlussbericht) ist damit als einzige Folgeaufgabe startbereit (`freigabe: true`); Worker-Session für A40 wird von der Projektleitung gestartet. Keine Änderungen an umgesetzten Modulen oder Bestandsdaten.

## 2026-12-21: A39-Sperre per Projektleitungsauftrag freigegeben

**Entscheidung:** Die Projektleitung hat im Chat angeordnet, die A39-Sperre zu entfernen, damit die neue A39-Worker-Session arbeiten kann. Die alte Halter-Session `ses_d69cf7623ffdT5StRXoj2rYWMR` (Heartbeat seit 01:21:39 eingefroren, Teilstand uncommittet) wurde per `session.py release` freigegeben und per `session.py ende` beendet; die Datei-Sperren gingen mit frei. Die neue Session `ses_d69c00fecffdpcV3evCsM52CZ7` hat die Aufgabe anschließend geclaimt und den uncommitteten Teilstand übernommen.

**Begründung:** Die alte Session war ~26 Minuten ohne Heartbeat und blockierte den Fortschritt; der Master darf fremde Sperren nicht eigenmächtig brechen, sondern nur über den Menschen-Kanal. Die Projektleitung hat die Freigabe ausdrücklich erteilt. Ein paralleler Weiterlauf zweier Sessions auf denselben Dateien ist ausgeschlossen.

**Auswirkung:** A39-Sperre und Datei-Sperren neu bei `ses_d69c00fecffdpcV3evCsM52CZ7`; alte Session `beendet`; Tagesplan Schritt 3 und `aktuell` in A39 aktualisiert; Teilstand (273 passed, 1 failed wegen QuantLib-Allowlist) bleibt uncommittet zur Weiterarbeit durch die neue Session.

## 2026-12-21: A26, A37 und A38 durch die Projektleitung abgenommen

**Entscheidung:** Die Projektleitung hat A26 („V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V“), A37 („Thesis-Datenfundament & Machbarkeits-Gate“) und A38 („IV-Event-Study & Regeldefinition“) am 2026-12-21 per Chat abgenommen („Abgenommen“). Die Abnahme gilt für A37/A38 auf Basis der dokumentierten Einschränkungen (DoltHub-Community-Daten nur interne Forschung/keine Redistribution; optionaler A38-Offline-Lauf gegen `artifacts/sources` bleibt Folgeschritt) und für A26 als negatives Kalibrierergebnis ohne Nachoptimierung bzw. ohne V9b-Start.

**Begründung:** Alle drei Aufgaben standen auf `task_status: zur Abnahme`; die jeweiligen Gates sind bestanden: A26 mit 230 grünen Tests, Review/Tester PASS und Generator/Validator 0 Fehler; A37 mit 232 grünen Tests (21 fokussiert), Review/Tester bestanden und Live-Gate alle Quellen `ok`; A38 mit 180 passed (42 A38), Review PASS inkl. Review-Fix `session`-Pflichtspalte und ohne echte Netzaufrufe. Die Abnahme durch die Projektleitung erfüllt das Menschen-Recht.

**Auswirkung:** A26, A37 und A38 auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index-Einträge zu den abgeschlossenen Aufgaben verschoben; Features F19/F28/F29, `wissen/features.md`, Projekt-Log und Entscheidungslog aktualisiert. Keine Änderungen an umgesetzten Modulen oder Bestandsdaten. A39/A40 bleiben Folgeaufgaben; V9b bleibt registrierter Fallback ohne Start.

## 2026-12-20: A38 IV-Event-Study — Pre-Registration, strikte Proxy-Trennung und transparente Expected-Move
**Entscheidung:** Die Regeln für S0/S1/S2 und die Event-Study-Parameter sind in `config/thesis_rules.yaml` pre-registriert (Explore-Parameter festgezurrt, `parameters_frozen_before_validation: true`); der Pre-Registration-Hash ist SHA-256 über das kanonische JSON **ohne `metadata`** (`hash_scope=canonical_json_without_metadata`) und wird vor jedem Lauf über `expected_rules_hash` geprüft. Test- und OOT-Zeilen (Split `validation`/`test`, OOT-Ticker `AAPL`/`AMZN`) sind ausschließlich Kennzeichnungs-/Auswertungsdaten und nie Quelle der Parameterableitung. Proxy-Werte (`proxy_not_iv`) sind streng von Markt-IV getrennt: `iv_value` ist nur bei `market_iv` befüllt, `assert_no_proxy_as_iv` verhindert Proxy-als-IV, Proxy-only-Läufe markieren die IV-Hypothese als „nicht historisch prüfbar mit freien Quellen“. Der Expected Move wird transparent als annualisierte IV bzw. Proxy / √252 berechnet (kein QuantLib, keine neue Abhängigkeit). S0 trägt bewusst Kosten von `0.0`.
**Begründung:** Nur ein metadata-unabhängiger Hash macht die eingefrorenen Parameter revisionsfest (Titel-/Datums-/Formatänderungen dürfen den Hash nicht verändern); die strikte Evidenz-Trennung verhindert Scheinbelege aus dem Proxy; Test/OOT dürfen nicht in die Kalibrierung zurückfließen; ohne QuantLib bleibt A38 ohne neue Abhängigkeit und die Expected-Move-Limitation transparent; S0 dient als kostenfreie Baseline (Cash/Buy-and-Hold).
**Auswirkung:** Regeln `config/thesis_rules.yaml` + Schema, Module `thesis_rules.py`/`thesis_event_study.py`, Fixtures `event_study_*`, 42 Tests (inkl. Review-Fix: `session`-Pflichtspalte auch bei Direktübergabe `earnings=<DataFrame>` erzwungen, `EventStudyError(11)`); Event-Study-Artefakte nur offline/fixture-basiert, reale `artifacts/thesis/event_study_*` noch nicht erzeugt; A38 zur Abnahme vorgelegt.

## 2026-12-20: A37-Datenfundament — freie Quellen verbindlich, DoltHub primär, Provenienz nur interne Forschung
**Entscheidung:** Das Datenfundament der Smolinski-These (A37) nutzt ausschließlich freie Quellen in fester Rollenverteilung: **DoltHub `post-no-preference/options`** ist die primäre historische EOD-Optionsquelle (Bid/Ask/IV/Greeks, keylose SQL-API, chunked pro Symbol/Datum), **Alpaca Basic/Indicative** dient nur als Intraday-Gegenprobe ab Feb 2024, **SEC EDGAR 8-K Item 2.02** ist die primäre Earnings-Timing-Quelle (`acceptanceDateTime` UTC), **Yahoo Finance** liefert Multi-Jahres-OHLCV, **CBOE** nur die freie VIX-Tageshistorie. Keine bezahlten Abos (OPRA, CBOE DataShop), kein Scraping gegen ToS, keine erfundene IV-Historie. Wegen nicht dokumentierter Lizenz/ToS der DoltHub-Community-Daten gilt: **nur interne Forschung, keine Redistribution**, mit Stichprobenvalidierung und Qualitätsmessung. Urteile je These-Element (alle **prüfbar** mit Einschränkungen): (1) IV-Ramp/Crush mit DoltHub-EOD 2019–2026, Alpaca-Indicative ab 2024 nur als Gegenprobe; (2) Prozessdisziplin/LLN mit SEC-Timing (Stichprobe ~8 Aktien × 23 Quartale begrenzt); (3) Quantifizierung/regelbasierter Ausstieg nur tagesweise (EOD) bzw. ab 2024 5-Min-Indicative; (4) Stresstesting kombiniert historische Extrem-Gaps mit Options-Repricing (EOD/Proxy), `< 1 %`-Cap ist Modellannahme.
**Begründung:** Der Live-Gate-Lauf (2026-12-20) bestätigt die Quellen: DoltHub-Stichprobe AAPL 254 Zeilen (`2024-02-16` 144, `2024-10-31` 110; Tagesabdeckung lückenhaft, einzelne Tage 0 Zeilen), SEC 182 Events im Studienfenster `2021-01-01..2026-11-04`, CBOE VIX 9341 Zeilen (`1990-01-02..2026-12-18`), Yahoo AAPL 1467 Zeilen bis inkl. `2026-11-04`, Alpaca Basic `ok` (154 Contracts, 70 Bars, 100 Trades, 100 Snapshots; `bars` und `trades` lehnen `feed` mit HTTP 400 ab, nur Snapshots akzeptieren `feed=indicative`, ohne Greeks). Dolt-vs-Alpaca-Stichprobe `AAPL240315C00180000`: Dolt-Mid `5.875000` vs. Alpaca-5-Min-Close `5.800000` (`-1.2766 %`). DoltHub-Qualität der Stichprobe: keine Null-Bid/Ask, keine negativen Spreads, keine IV-Artefakte (`iv_nonpositive`/`iv_above_500pct`/`iv_nan` = 0), Spread-Median `0.062829`. Daraus folgen die fachlichen Grenzen: EOD statt Intraday, keine echten OPRA-Fills, keine NYSE-Feiertagskalender-Klassifikation der SEC-Sessions, Proxy ist keine echte IV, Earnings-Gap nur als Overnight-Gap. Der SEC-User-Agent braucht einen gültigen Kontakt (der Config-Platzhalter wird mit HTTP 403 abgelehnt); Alpaca-Keys bleiben ausschließlich in ENV/`.env`.
**Auswirkung:** Quellen-Register `vol_pipeline_standalone/config/data_sources.yaml`, Loader/Gate unter `vol_pipeline_standalone/src/vol_pipeline/sources/`, Betriebsdoku `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`; Report `vol_pipeline_standalone/artifacts/thesis/feasibility_report.md` (gitignored). A37 auf `task_status: zur Abnahme`; A38 (IV-Event-Study) und A39 (Optionsstruktur/Journal/Risikosimulation) bauen auf dem Urteil und den Artefakten auf. Befunde im [Datenquellen-Katalog](/projekt/datenquellen-katalog.md) präzisiert.

## 2026-12-20: A36 abgenommen — Standalone-Vol-Pipeline freigegeben
**Entscheidung:** Die Projektleitung hat A36 („Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling)“) am 2026-12-20 per Chat abgenommen („abgenommen“). Die Umsetzung unter `vol_pipeline_standalone/` wird als eigenständiges, zero-coupling Paket ohne neue Abhängigkeiten und ohne Core-/Bestandsänderungen freigegeben; A37–A40 und AP5 bleiben ausdrücklich Folgeaufgaben.
**Begründung:** Alle Akzeptanzkriterien sind belegt (211 Tests grün, keine Skips/xFails, Read-only-Probelauf `/content/prepareTraining` Exit 0, Review-Befunde M1–M5/G1/G2 behoben, Re-Review freigabefähig, keine Secrets, kein echtes Netz in Tests, deterministisches Reporting). Die Abnahme durch die Projektleitung erfüllt das Menschen-Recht; Build-vs-Use ist als vorgegebener Eigenbau mit vorhandenen Paketen dokumentiert.
**Auswirkung:** A36 auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index-Eintrag zu den abgeschlossenen Aufgaben verschoben; Feature F27/Features-Überblick, Projekt-Log und Entscheidungslog aktualisiert; Commit `de6687d` auf `main` nach `prepareTraining` gepusht. Keine Änderungen an Core-/Bestandsdaten oder anderen Aufgaben.

## 2026-12-20: A36 Standalone-Pipeline abgeschlossen und zur Abnahme vorgelegt
**Entscheidung:** A36 („Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling)“) wird auf Basis der verbindlichen Projektleitungs-Vorgaben vom 2026-12-20 als **zero-coupling Eigenbau** unter `vol_pipeline_standalone/` umgesetzt und abgeschlossen (AP1–AP4: Config-Guard/Schema/Contract, read-only Inventur/Manifest, Stresstest/Circuit Breaker, 6-Schritt-Dry-Run, SEC-EDGAR-8-K-2.02-Importer, Alpha-Vantage-Adapter, News-Validator, Hybrid-A/B-Replay, Demo-SMA-Signale, Reporting). Das ist die dokumentierte Build-vs-Use-Einordnung: A36 ist explizit als Eigenbau mit ausschließlich bereits vorhandenen Paketen vorgegeben; **keine neuen Abhängigkeiten, kein neues venv** (genutzt: `pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`). A37–A40 (Options-/IV-Daten, Event-Study, QuantLib-Risikosimulation, Evidenz-Gate) und AP5 sind ausdrücklich nicht Teil von A36; keine Änderungen an Bestandsdaten oder Core.
**Begründung:** Die Projektleitungs-Vorgaben (Isolation/Zero-Coupling, erlaubte Paketliste, Core-Drift per SHA-256-Snapshot, Overwrite-Guard ohne Override, Secret-Hygiene, keine Live-Netzaufrufe in Tests, deterministisches Reporting) schließen externe Abhängigkeiten oder Altcode-Importe aus und verlangen eine eigenständige, deterministisch testbare Pipeline; die Umsetzung ist mit 211 passed (keine Skips/xFails), grünem isoliertem `real_data_root_readonly_optional`-Probelauf und Re-Review „freigabefähig“ (M1–M5/G1/G2 behoben) nachweisbar. Die Abnahme bleibt Menschen-Recht.
**Auswirkung:** A36 auf `task_status: zur Abnahme`, Phase 8; `# Ergebnisse` im Aufgaben-Dokument, Feature F27 (`wissen/features/f27-standalone-vol-replay-pipeline.md`), `wissen/features.md`, `wissen/log.md` und Aufgabenindex gepflegt; keine Änderung an Core-/Bestandsdaten, keine Secrets, kein Commit/Push durch den `documenter`. Abnahme durch die Projektleitung steht aus.

## 2026-12-20: A41 abgenommen — optopsy als optionale Cross-Check-Engine

**Entscheidung:** Die Projektleitung hat A41 („Build-vs-Use — Optopsy-PoC & Backtest-Cross-Check für die Options-Simulation“) am 2026-12-20 per Chat abgenommen („abgenommen“). Die Empfehlung des Berichts wird bestätigt: `goldspanlabs/optopsy` 2.4.2 wird als **optionale, isolierte Cross-Check-/Research-Engine** genutzt (eigene venv/Umgebung, separates Werkzeug außerhalb `vol_pipeline_standalone/`), **kein Projekt-Dependency, keine Codeübernahme** in den Projektbaum; A39 bleibt führend für Exits, Stress, Sizing, Circuit Breaker und Journal. Die Lizenzfrage (AGPL-3.0-or-later) bleibt für diese persönlichen Untersuchungen ohne Produktabsicht nicht entscheidungsrelevant.

**Begründung:** Der PoC hat Machbarkeit, Determinismus und Lückenmatrix belegt; Review/Tester PASS, T41.1–T41.8 grün (19/19 Unit-Tests). Die Engine ergänzt bekannte Backtest-Mechanik (Strategien, Delta-/DTE-Auswahl, Slippage/Commission, Kennzahlen), ersetzt aber die A39-Eigenlogik (IV-Zeit-/Underlying-Stopp, Extremstress-Repricing, Cap `< 1 %`, Circuit Breaker, Journal) nicht. Ein Abgleich mit echten A39-Ergebnissen folgt, sobald A39 vorliegt.

**Auswirkung:** A41 auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index-Eintrag aktualisiert. Bericht `wissen/projekt/build-vs-use-optopsy.md` bleibt Referenz. Offene Folgepunkte: Abgleich optopsy vs. A39-Engine nach A39-Abschluss; DoltHub-Provenienz-/Qualitätsprüfung im A37-Gate; PoC-Dateien liegen nur unter `/tmp/opencode/a41_optopsy/` (nicht versioniert).

## 2026-12-20: A41 per Chat freigegeben

**Entscheidung:** Die Projektleitung hat A41 („Build-vs-Use — Optopsy-PoC & Backtest-Cross-Check für die Options-Simulation“) am 2026-12-20 per Chat ausdrücklich freigegeben („kannst loslegen“). In `wissen/aufgaben/a41-build-vs-use-optopsy-poc.md` steht `freigabe: true`; die Umsetzung startet.

**Begründung:** Chat-Freigabe ist gemäß Entscheidung 2026-12-13 gleichwertig zur App; die Nachricht beantwortet die Frage nach der Freigabe von A41 eindeutig. Keine Wellen-Zuordnung vorhanden, daher genügt das Aufgaben-Gate.

**Auswirkung:** A41 `task_status: in Umsetzung`, `freigabe: true`; PoC isoliert unter `/tmp/opencode/a41_optopsy/`, Bericht nach `wissen/projekt/build-vs-use-optopsy.md`.

## 2026-12-20: Build-vs-Use Backtesting — Optopsy-PoC (A41), TradingAgents abgelehnt

**Entscheidung:** Für die Options-Simulation (A39) bleibt der deterministische Eigenbau der Kern. `goldspanlabs/optopsy` (v2.4.2, AGPL-3.0-or-later, aktiv, Python 3.12–3.13) wird in einem isolierten PoC (eigene venv unter `/tmp`, kein Projekt-Dependency) als optionale Research-/Cross-Check-Engine geprüft; die Aufnahme in den Kern entscheidet die Projektleitung nach dem Bericht. Die übrigen Kandidaten werden als Kern-/Backtest-Engine abgelehnt: `backtrader` (GPL-3.0, alt, keine Optionslogik), `backtesting.py` (Single-Asset), `qstrader` (Aktien/ETFs), `btgym` (RL/alt), `Finance` (kein Options-Backtest), `pyrust-bt` (kein Options-Support, Rust-Toolchain fehlt), `TauricResearch/TradingAgents` (Apache-2.0, TypeScript-LLM-Research-CLI mit externen API/LLM-Keys, kein Backtesting/Optionen). **Lizenzfrage ist laut Projektleitung für diese persönlichen Untersuchungen ohne Produktabsicht nicht entscheidungsrelevant** (AGPL/GPL kein Ausschlussgrund; Lizenzangaben nur dokumentieren). Neue Aufgabe **A41** legt den PoC fest.

**Begründung:** „Build vs. Use“ soll unnötiges Nachbauen vermeiden. `optopsy` deckt 40 Optionsstrategien, Delta-Targeting, DTE-Fenster, Slippage-/Commission-Modelle, Early Exits und gängige Risikokennzahlen ab und akzeptiert ein DataFrame-Schema, das sich aus DoltHub `option_chain` mappen lässt. Es ersetzt aber A39 nicht: IV-Zeit-/Underlying-Stopps, Extremstress-Repricing (<1 %-Cap), Drei-Zonen-Circuit-Breaker und der Journal-Vertrag fehlen bzw. bleiben unsere Eigenlogik. `TradingAgents` ist ein LLM-gestütztes Research-Werkzeug (Equity/Macro/Quant/Risk-Agents, Tauric-/Modell-API-Keys, kein Backtest/Optionen) und deshalb für die deterministische Simulation ungeeignet.

**Auswirkung:** A41 angelegt (`wissen/aufgaben/a41-build-vs-use-optopsy-poc.md`, Index-Eintrag, `task_status: geplant`, **ohne** `freigabe: true`). PoC nur unter `/tmp/opencode/a41_optopsy/`; keine Änderung an `vol_pipeline_standalone/` oder Projekt-Dependencies. Ergebnis: Bericht `wissen/projekt/build-vs-use-optopsy.md` mit Schema-Mapping, S1/S2-Beispielstrategien, Lückenmatrix und Empfehlung; danach Entscheidung im Log.

## 2026-12-20: A26 (V9) umgesetzt und evaluiert — negatives Kalibrierergebnis, zur Abnahme

**Entscheidung:** A26/V9 wird als vordefinierter Hauptlauf (V9a: MR-Block `entry_mr_ratio >= 2.67`, KO-Puffer `< 1.0` ATR, Fee-Gate `<= 20 $`, Cap aus) ohne Nachoptimierung abgeschlossen und als **negatives Kalibrierergebnis** dokumentiert; kein Threshold-Sweep, V9b (`ratio >= 2.67` UND `entry_ko_atr < 1.75`) bleibt ausschließlich vorab registrierter Fallback ohne Start. Aufgabe auf `zur Abnahme` gesetzt.

**Begründung:** Test −1.89 %/−1510.11 $ (21 Trades, 11 KOs = 52.4 %, 3 Blocks = 12.5 %), Val −0.27 %/−216.45 $, OOT AAPL +5.97 %/+596.54 $ (11 Trades, 1 KO); die Kalibrierkriterien (Trades ≥50/≥25, Test-Net >−234.14 $, KO-Rate <31.6 %, OOT-Net ≥1500 $, Ticker-Ziel 2/3) wurden überwiegend verfehlt, nur attempts>0, Blockanteil 5–35 %, Fee/Gross formal und OOT-KO-Rate erfüllt. Der Agent handelte sehr wenig und nur 80x/50 %, sodass die Filter kaum auslösten (max. `entry_mr_ratio` 2.57 < 2.67; KO-Gate 0 Blocks) — Hypothese nicht bestätigt, aber auch nicht isoliert widerlegt. Umsetzung/Review/Tester/Doku sind grün (230 Tests, P0-Golden, Generator/Validator 0 Fehler).

**Auswirkung:** V9-Code in `env.py`/`train_rl.py`/`eval_rl.py` (Preset `v9`, bei `v9_filter=False` bit-identisch), Tests, Lauf/Eval `rl_trader/runs/v9_v6mid_1h/` (gitignored), Report/Chart/Abschlussbericht F19, KB F19/Features/Log/Task/Index aktualisiert; Commit `4411ce9` (Code/Tests/Reports/Chart) plus Doku-Commit, Push nach GitHub `prepareTraining` (`main`). Abnahme durch die Projektleitung steht aus; ein V9b-Start oder neue Läufe bedürfen eigener Freigabe.

## 2026-12-20: --no-rerank als CPU-Standard für QMD-frage/query

**Entscheidung:** `frage` und `suche --modus query` sind auf CPU-Umgebungen ohne LLM-Rerank nutzbar: explizit per neuem Flag `--no-rerank` sowie automatisch als Fallback mit stderr-Warnung, wenn das Reranker-Modell im QMD-Cache fehlt (Cache-Erkennung, kein Download). Gerankt wird dann per RRF statt LLM-Reranking. BM25-`suche` bleibt der schnellere Primärweg. Auf CPU-Umgebungen kein `qmd pull` und keine Modell-Downloads (Umsetzung A35).

**Begründung:** Das Reranker-Modell fehlt im Cache, und auf dem 1-CPU-Kern hing `qmd query` im Reranking-Schritt, statt Ergebnisse zu liefern. Die RRF-Qualität ist für die Wissenssuche ausreichend; die Hybrid-Treffer (BM25 + Vektor) bleiben erhalten, nur das LLM-Reranking entfällt. Aufgabe A35 wurde per Chat freigegeben.

**Auswirkung:** Wrapper `tools/qmd_wissen.py` akzeptiert `--no-rerank` und ergänzt es bei fehlendem Reranker-Modell automatisch mit der Warnung „Reranker-Modell fehlt im QMD-Cache — --no-rerank wird automatisch ergänzt“ (stderr, nur bei Auto-Fallback; bei explizitem Flag keine Warnung). Kein `qmd pull`, keine Modell-Downloads.

## 2026-12-20: A26 per Chat freigegeben und in Umsetzung

**Entscheidung:** Die Projektleitung hat A26 („V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V“) am 2026-12-20 per Chat ausdrücklich freigegeben („mach A26“). In `wissen/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md` steht `freigabe: true`; der bestehende planner-Plan (10 Pakete, V9.000–V9.010) ist umsetzungsreif.

**Begründung:** Chat-Freigabe ist gemäß Entscheidung 2026-12-13 gleichwertig zur App; die Nachricht benennt die Aufgabe eindeutig. Keine Wellen-Zuordnung vorhanden, daher genügt das Aufgaben-Gate.

**Auswirkung:** Umsetzung von A26 beauftragt (coder → reviewer → tester → documenter); V9a als Hauptlauf gemäß PM-Entscheidung Q1, OOT AAPL-only (Q2), Fee-Schwelle 20 $ (Q3), Cap aus (Q4), Feature-ID F19 (Q5).

## 2026-12-20: A30, A31, A32 durch die Projektleitung abgenommen

**Entscheidung:** Die Projektleitung hat A30 (KO-Dauer je Hebel), A31 (C1-Auswertung test & oot, Gate 1) und A32 (BC-Dosierung/Stake-Hebel/Reward-Sweep) am 2026-12-20 per Chat abgenommen („alle abgenommen“). A31 ist nur mit Gate 1 abgenommen; Gate 2 (Übernahme nach `rl_trader/`) bleibt geschlossen.

**Begründung:** Die Projektleitung ist Abnahmeinstanz; alle drei Aufgaben hatten `task_status: zur Abnahme` und die jeweiligen Gates bestanden (A30: 43 Tests, Nachrechnung 7/7; A31: Review+Tester PASS 267 Tests; A32: P0–P8, Tester PASS 33/326).

**Auswirkung:** A30, A31 und A32 stehen auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Index, Features (F23/F24/F25) und Projekt-Log sind nachgetragen.

## 2026-12-20: A35 per Chat freigegeben

**Entscheidung:** Die Projektleitung hat A35 („QMD-frage ohne Reranking nutzbar machen — `--no-rerank` im Wrapper, CPU-Umgebung“) am 2026-12-20 per Chat ausdrücklich freigegeben („mach A35“). In `wissen/aufgaben/a35-qmd-frage-no-rerank-cpu.md` steht `freigabe: true`.

**Begründung:** Chat-Freigabe ist gemäß Entscheidung 2026-12-13 gleichwertig zur App; die Nachricht benennt die Aufgabe eindeutig. Keine Wellen-Zuordnung vorhanden, daher genügt das Aufgaben-Gate.

**Auswirkung:** Umsetzung von A35 darf beauftragt werden (planner → coder → reviewer → tester → documenter), Whitelist laut Aufgaben-Datei; kein `qmd pull`, keine Modell-Downloads.

## 2026-12-13: Freigaben auch per Chat — App bleibt gleichwertig, fail-closed bleibt

**Entscheidung:** Die Projektleitung darf Aufgaben- und Wellen-Freigaben (und Entzüge) ab sofort **per Chat** geben — explizit und die Aufgabe/Welle eindeutig benennend. Der PM trägt dann `freigabe: true` (bzw. Entzug) in die Datei ein und protokolliert die Chat-Freigabe hier im Entscheidungslog. Der App-Kanal (`POST /api/freigabe`) bleibt gleichwertig gültig. Die KI setzt `freigabe` weiterhin nie selbst (KI-Weg `POST /api/meta` = 403); vage Signale ohne eindeutigen Bezug sind keine Freigabe (fail-closed).

**Begründung:** Anordnung der Projektleitung am 2026-12-13 per Chat („Freigaben dürfen ab jetzt auch per Chat gegeben werden, nicht nur in der App“), verbunden mit dem Auftrag, alle Regeln nachzuschärfen und Erfahrungen zu sichern, damit ein Neustart nicht bei Null beginnt. Die Chat-Nachricht der Projektleitung ist ein Menschen-Kanal wie die App; Eindeutigkeit + Protokoll ersetzen die App-Auditspur.

**Auswirkung:** AGENTS.md (Freigabe-/Wellen-Gate), `wissen/projekt/phasen.md` + Vorlage in `definitions/wissen-vorlage/projekt/phasen.md` und das QMD-Skill-Beispiel sind angepasst; Historie (dieses Log, alte Aufgaben) bleibt unverändert und wird durch diese Entscheidung ab 2026-12-13 ersetzt. Neustart-/Erfahrungswissen liegt in [erfahrungen-neustart.md](/projekt/erfahrungen-neustart.md); Trainingsdaten wurden am 2026-12-13 per Zip gesichert (SHA256 dort dokumentiert). App-UI-/Docstring-Texte sind eine offene Nachschärfung.

## 2026-12-13: A19.A als isolierter RL-Lauf mit A30b-Parametern, Zero-Touch-Bestand

**Entscheidung:** A19.A wird als komplett neuer, isolierter Lauf `a19a_v7b_1h` im Experimentverzeichnis `rl_trader/experiments/20261213_a19a_rl_v7_a30b/` ausgeführt (kein Overwrite, keine Core-Änderung): v7b-Basis plus `max_hold_bars=20` (A30b E7-1 Lev20/30 1Hour; KO-p25 Lev30 23/24h), schärferer Peak-Schutz (`be_trigger_progress=0.33`, `trail_atr=0.75`, `be_fee_cover_usd=30`) und Regime-Gate (0,60/1,5/2,5). Bestehende Runs/Reports (`v7b_v6mid_1h`, `v7_variants_1h.md`, `v7_regime_atr_nvda_v.md`) bleiben per SHA-256-Baseline nachweislich unverändert; nur `analyze_regime_atr.py` (additiv) und dessen Tests werden erweitert.

**Begründung:** A30b liefert aktive Handelsstunden-Horizonte (KO-p25, MFE→KO-p25 = 8h bei Lev40/1Hour), die gegen `holding_bars` der A19-Trades gelesen werden müssen — das ist eine neue Parametrisierung (max_hold/Peak-Fenster), kein reiner Report-Anhang am alten Lauf. Ein kombinierter Kandidaten-Lauf bündelt Cap + BE + Gate; dafür wird explizit keine Einzelfaktor-Attribution behauptet.

**Auswirkung:** Test NVDA KO 8,3 % statt 58,3 % (Net -60 $ statt -727 $, n=12), V KO 28,6 % statt 44,4 % (Net -429 $ statt -494 $, Gross weiter negativ), GOOG schlechter (-813 $); Gesamt-KO-Rate 15,0 % bei Fee/Gross 1,00. Kleine Stichproben und fehlende Legacy-Run-Ordner (runs/ gitignored) bleiben dokumentierte Lücken; Folgeentscheidungen (z. B. Lev40/50-5h-Cap, V-spezifischer Filter) brauchen eigene Läufe.

## 2026-12-13: A33: PM-Tool neue Version integriert, `wissen/` geschützt

**Entscheidung:** Die neue pmTool-Version wird per `setup.sh --force` **ohne** `--wissen` vollständig nach prepareTraining verteilt (`definitions/setup.sh` aus `/content/pmTool` als Single Source of Truth); `wissen/` bleibt dabei unangetastet. Erhalt-Ziel für die Modelle ist der per App gesetzte Stand aus Commit `df4441e` (nicht die pmTool-Modellwerte). Das QMD-/Graphify-Setup durfte im selben Lauf mitlaufen und wurde erfolgreich eingerichtet. Das Fremdschreiber-Artefakt aus P3 (`opencode.jsonc.bak` sowie die umformulierte `opencode.jsonc`-Kommentarzeile) wurde per `coder`-Cleanup bereinigt (`opencode.jsonc` wortgenau auf `HEAD` `df4441e` zurückgeführt) und anschließend per Delta-Review (`reviewer` P3) bestätigt; `reviewer` und `tester` (P4) sind PASS.

**Begründung:** Die Verteilung kommt aus einer einzigen Quelle (pmTool), statt Änderungen von Hand in prepareTraining nachzuziehen. Der Wissensschutz ist per Hash-Snapshot der 78 `wissen/`-Dateien vor dem Lauf bewiesen: Nachher-Abweichungen gibt es nur in den ausdrücklich erlaubten Dateien (A33-Aufgabendatei PM-Statusfelder, Entscheidungslog, `features.md`, Projekt-`log.md`, Aufgaben-Index). Die prepareTraining-Eigenheiten — Agent `experimenter`, `tools/bootstrap.sh`, Trainings-Einträge in `.gitignore` und die Modellwahl aus `df4441e` — bleiben erhalten.

**Auswirkung:** A33 ist umgesetzt und in Doku (P5); Abnahme durch die Projektleitung und Commit/Push durch den PM in P6 stehen aus. Künftige pmTool-Verteilungen laufen weiter ohne `--wissen` in dieses Projekt.

## 2026-12-12: A32 zur Abnahme vorgelegt — Tester PASS, Sicherungs-Commit/Push

**Entscheidung:** A32 erfüllt das DoD (alle Pakete P0–P8, Review + Nachbesserungen, Tester-**PASS MIT HINWEISEN** mit Protokoll `reports/a32_acceptance.md`: T22-Nachrechnung max. 0,0048 pp Abweichung, Auswahl-Reproduktion aller Stufen, hlk-Gegenprobe, Determinismus + Panel-Sichtung, T23 Hashes/Grep sauber; Suites 33 A32-Tests + 326 bereinigt grün). Der PM setzt `zur Abnahme` / `8 Abgeschlossen`, F25 auf `umgesetzt`, und committet+pusht den Stand in dieser Runde (Sicherungs-Push nach grünem Tester). Zwei nicht-blockierende Hinweise bleiben offen vermerkt: B1 (alter Generator-SHA/Banner-Text in `summary_results.md` — per PM-Nachtrag dort als überholt ausgewiesen, Zahlen unverändert) und B2 (Panel-D-Beschriftung überlagert — optionaler `coder`-Polish vor externer Präsentation, keine neue Aufgabe ohne Weisung). Ergebnis bleibt wie berichtet (keine Profitabilitätsbehauptung): 1h Final test −0,72 % / oot +22,04 % (~40 % KO), 15m FLAT; Caveats (BC0 diagnostisch, Stake50-FLAT literal, Reward\*-15m fragil) sind dokumentierte Methodenvermerke für die Abnahme-Deutung.

**Begründung:** DoD + unabhängige Tester-Nachrechnung sind die vertraglichen Abschlusskriterien; die Hinweise sind kosmetisch/historisch und ändern keine Zahl. Der Push sichert den geprüften Stand gegen Container-Verlust, bevor die Abnahme erfolgt.

**Auswirkung:** A32 `zur Abnahme` — Abnahme ist Sache der Projektleitung (Events: „abgenommen" → PM setzt `abgeschlossen`; Änderungswünsche → neue Aufgaben). Telegram mit Kurzbericht an die Projektleitung.

## 2026-12-12: A32 — K1-Vollständigkeit auf echte Split-Semantik korrigiert (test = Pool-Aggregat, oot = AAPL/AMZN)

**Entscheidung:** Nach dem Final-Pool-Fix (31 Tests, Endbericht deterministisch neu erzeugt) blieben exakt 4 Banner-Lücken `test/AAPL` + `test/AMZN` je TF. Der PM verifiziert an den echten `eval_final`-Artefakten (`by_ticker.rl_agent`): **`test`-Ticker sind strukturell DIA/GOOG/JNJ/JPM/MSFT/NVDA/V (Pool), `oot`-Ticker sind AAPL/AMZN** (`eval_rl.py`: oot = held-out AAPL/AMZN-Serien; test = Pool-Ticker). Die K1-Forderung „test×AAPL/AMZN" ist damit in den Daten nie erfüllbar — sie war eine zu scharfe Generator-Annahme aus dem Review, kein Datenmangel. Der PM korrigiert die Vollständigkeitsdefinition per `coder`-Folge-Fix: `eval_final` vollständig je TF = beide Splits mit Aggregat (`rl_agent`) vorhanden **und** oot-`by_ticker` enthält AAPL+AMZN **und** test-`by_ticker` nicht leer; fehlende Teile bleiben benannte Lücken + Banner. Zusätzlich muss §8 die Test-**Aggregat**werte ausweisen (bisher nur OOT-Tickerzeilen; der 1h-Testwert −0,72 % fehlte in der Tabelle) — Zeilen je TF: test-Aggregat, oot-Aggregat, oot AAPL, oot AMZN; Panel G zeigt dieselben Aggregat-Balken. Keine neuen Eval-/Trainingsläufe (die Finals sind gefahren und vollständig im Artefakt-Sinn), keine Umbuchung der Werte.

**Begründung:** T21 („`eval_final` genau test+oot, `by_ticker` AAPL+AMZN") ist im Lichte der `eval_rl.py`-Splitdefinition zu lesen: AAPL/AMZN sind die OOT-Ticker und stehen in `by_ticker` des oot-Splits; der test-Split misst per Definition die Pool-Ticker (Aggregat ist die Final-Aussage des Test-Splits). Ein dauerhaftes `UNVOLLSTÄNDIG` für eine strukturell unmögliche Zelle würde den Abschluss-Status falsch negativ machen; umgekehrt darf die Korrektur die echten Pflichtteile (beide Splits, Aggregate, OOT-Ticker) nicht aufweichen — sie bleiben banner-wirksam.

**Auswirkung:** `coder`-Folge-Fix (K1-Semantik + §8/Panel-G-Aggregate + Tests), Endbericht neu erzeugen (Banner soll danach leer sein bis auf ehrliche Restpunkte), PM-Verifikation (Tests + Banner + §8-Werte gegen Artefakte), dann `tester` P8 inkl. Panel-Sichtung. Die Finalwerte ändern sich nicht: 1h test −0,72 % (70 Trades) / oot +22,04 % (84), 15m FLAT.

## 2026-12-12: A32-Serie abgeschlossen — `eval_final` gehört auf den C1-Bestätigungssieger, Generator wird korrigiert

**Entscheidung:** Die Serie (47 Läufe + 2 Finals, keine ungültigen Läufe, Hash-Gates je Stufe bytegleich, ~1,75 h gemessen) ist abgeschlossen und PM-stichproben-geprüft (Modul-Hashes, Bericht-SHA, Finalwerte gegen `eval_final`-Artefakte). Zur Diskrepanz Generator ↔ gefahrene Finals entscheidet der PM: **`eval_final` (test/oot) gehört auf den C1-Bestätigungssieger Seed 42 (100 Iterationen)** — wie vom `experimenter` auftragsgemäss gefahren (P7: Bestätigung mit 100 Iterationen/2 Seeds, danach Final nur Gewinner). Der Generator, der `eval_final` auf den Screening-Siegern (60 Iterationen) erwartet, wird per `coder`-Rücklauf korrigiert: Final-Pool (§8/Panel G + K1-Gaps) = C1-`win`-Sieger Seed 42 (`a32_c1_win_<prof>_<tf>_s42_i100`); der Screening-Winner-Pool (W2-Fix: S1–S4/Seed 42/60) bleibt für Stufen-Auswahl/§7/Panel E massgeblich. Konfigurationen sind je TF identisch (1h R0/ml4t; 15m hlkx2/ml4t) — es ändert sich nur, welcher Checkpoint final ausgewertet berichtet wird, keine Datenauswahl. Caveats werden wie gefahren berichtet: (a) BC0-Flat 15Min vorregistriert nur diagnostisch (nicht BC\*); (b) Stake50-Flat 15Min literal-metrisch Stake\* (keine nachträgliche handelnd-only-Regel; FLAT-Markierung im Bericht, Deutung P8/Abnahme); (c) Reward\*-15Min (hlkx2, 1 Trade) in Bestätigung/Final FLAT — fragiler Befund, kein Glattbügeln.

**Begründung:** P7 ist der abschliessende Modellschritt (100 Iterationen, Seed-Robustheit); ein Final auf dem 60-Iterationen-Screening-Artefakt würde den bestätigten Stand nicht abbilden und die Bestätigungsläufe entwerten. Die Alternative (zusätzliche Finals auf Screening-Siegern) erzeugte zwei Final-Aussagen je TF ausserhalb der Vorregistrierung. Die Caveats (a)/(b) sind exakt die im Plan/Registry angelegten Fälle (BC0 diagnostisch; Flat-Definition + Markierung statt Auswahl-Ausschluss ausser bei BC0) — eine Umkehr nach Ergebnis-Sicht verstiesse gegen die Vorregistrierung und liefe auf vergebene Run-Namen.

**Auswirkung:** `coder`-Fix (Final-Pool + Tests, Bericht neu erzeugen, Banner muss danach leer sein ausser ehrlicher Restlücken), danach `tester`-P8-Nachrechnung gegen `summary_results.md`/Generator-MD inkl. hlk-Gegenprobe und Panel-Sichtung, dann PM-Commit/Push. Keine neuen Trainingsläufe, kein Test/OOT ausserhalb der 2 gefahrenen Finals. Ergebnis (keine Profitbehauptung): 1h Final test −0,72 % / oot +22,04 % bei ~40 % KO; 15m Final vollständig FLAT.

## 2026-12-12: A32-Review NACHBESSERUNG NÖTIG (Generator W1–W3) — Rücklauf an `coder`, Serie läuft weiter

**Entscheidung:** Das lesende Review (Registry/P2 ohne Befund; Generator 7 Tests grün) ergibt **NACHBESSERUNG NÖTIG, eng eingegrenzt auf den Berichtsgenerator vor P8, kein Stopp der laufenden `experimenter`-Serie**. Der PM verifiziert W1–W3 am Code (`select_winners` ohne Pool-Filter, §6-Loop ohne `_s4_`-Filter, Incomplete-Logik nur an `missing`) und beauftragt den `coder` als Rücklauf mit: W1 Platzhalter-/Skip-Behandlung (bedingte Namen ≠ `missing`; `<winprof>` gegen entdeckte C1-Läufe bzw. Registry-v2 auflösbar), W2 Gewinner-Pool = nur Screening Seed 42/60 Iter. S1–S4 (Smoke/`_c1_` ausgeschlossen, `expected_order` auch in der Grafik, Flat-Gewinner markiert), W3 §6 nur `_s4_`, dazu K1 `eval_final`-Fehlen im Banner, K2 externe Ankerwerte in MD/Panel A (aus Registry), K3 Exit-Mismatch sichtbar + fehlende `cert_stats`/`n/a` statt Nullen, K4 korruptes JSON als benannte Lücke statt Traceback, H1 Test-Assertions schärfen, H3 Hash-Wortlaut („aus Registry übernommen") + §4-CSV. H2 (Panels B–G nur bei Komplett-Leere Platzhalter) bleibt offen — folgenlos, weil der MD-Banner global deckt und der Endbericht vollständig sein soll. Die Rohdaten der Serie sind von allen Befunden unberührt; der `experimenter` fährt unverändert weiter und erzeugt den Bericht am Ende mit dem dann aktuellen (gefirxten oder vom PM in P8 regenerierten) Generator.

**Begründung:** W1–W3 erzeugen im finalen Bericht falsche Status/Gewinner/Tabellen trotz korrekter Läufe — jetztrund zu fixen, solange die Serie CPU-Zeit bindet; der Fix ist generatorseitig isoliert und testbar, ohne Prozessrisiko für die Läufe. Registry/Smoke sind vom Review explizit ohne Befund bestätigt (Hashes, Inventur, Ankerwerte, Pausen-Logik nachgerechnet).

**Auswirkung:** `coder`-Rücklauf parallel zur Serie (nur `make_a32_report.py` + Tests im A32-Baum; keine `runs/a32_*`-Artefakte berühren, Endbericht erst nach Serienende final). `assigned_to` bleibt `experimenter`; `aktuell` vermerkt beide Spuren. Danach Kurz-Review der Nachbesserung + Tester-Nachrechnung in P8.

## 2026-12-12: A32 P0–P2 abgenommen — doku-basierte Anker akzeptiert, `experimenter` startet P3–P7

**Entscheidung:** Der PM nimmt P0–P2 ab (Registry 49 Namen/0 Duplikate, Modul-Hashes vom PM nachgerechnet, 7 A32-Generator-Tests im PM-Nachlauf grün, Smoke exakt, Guard/Bestandsschutz belegt) und beauftragt den `experimenter` mit der Sweep-Serie P3–P7 strikt sequenziell. **Anker:** Die 4 A28-Anker-Dokus liegen vollständig vor (T3 erfüllt, Werte transkribiert und stichproben-geprüft); die A28-Anker-Checkpoints fehlen im Container — der PM akzeptiert die doku-basierten externen Anker (5k/20k) als Lücke im Bericht statt eines Stopps, weil T3 in der Planung auf die Dokus zielt und S1 die übrigen BC-Stufen (0/2k/10k) ohnehin neu fährt. **Suite-Baseline:** `cd rl_trader && python3 -m pytest -q` bleibt durch die vorbestehende A29-Conftest-Kollision blockiert (Exit 2, 0 ausgeführt); der bereinigte Lauf ohne genau diese Collection ist grün (300 passed inkl. A32) und gilt als T9-Baseline — die Kollision ist kein A32-Befund und wird nicht im A32-Baum gefixt. Parallel prüft der `reviewer` Generator/Registry lesend; Funde gehen an den `coder`, ohne die Rohdaten-Serie zu stoppen.

**Begründung:** Alle P2-Gates (T9 dokumentierte Baseline, T10 Smoke-Steuerbarkeit, T11 Guard, T12 Bestandsschutz) sind belegt; die zwei offenen Punkte (Checkpoint-Lücke, Conftest-Kollision) sind vorbestehend/fremd und im Plan als Lücken- statt Stopp-Fälle vorgesehen. Die 6-h-Grenze + Hash-Gates je Stufe schützen die Serie.

**Auswirkung:** `experimenter` fährt S1→S4→Bestätigung/Final mit den vorregistrierten Stop-Regeln; `assigned_to: experimenter`. Bericht bleibt bis zum Abschluss `UNVOLLSTÄNDIG` (48 Serienläufe). Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.

## 2026-12-12: A28 und A29 durch die Projektleitung abgenommen

**Entscheidung:** Die Projektleitung hat A28 (RL Mean-Reversion & systematische Parameter-Suche) und A29 (Strategie- & Verhältnis-Optimierung mit Reporting) am 2026-12-12 abgenommen (Chat). A28: Sweep Stufe 2 abgeschlossen, Gewinner 1Hour `v8b`/`ml4t` (Val +1,72 % / Test −0,59 % / OOT +20,23 %), 15Min negativ; kein robuster Profitnachweis, keine Profitabilitätsbehauptung. A29: Pakete 1–8 abgeschlossen, Tester PASS (232 Tests, `35a5c72`), C1-Val-Sieger je TF, Bericht vollständig. Beide `task_status: abgeschlossen`, Phase 8; F21 auf `umgesetzt` gesetzt (F22 war bereits umgesetzt).

**Begründung:** Die Abnahme ist Sache der Projektleitung und wurde ausdrücklich erteilt; Grundlage sind die dokumentierten Testergebnisse (A29 Paket-8 PASS, committet) und die abgeschlossenen Sweep-Stufen (A28). Bei A29 lief die zusätzliche Tester-Nachprüfung (Baum-Suite/Artefakte) bei der Abnahme noch; findet sie einen Mangel, öffnet der PM A29 wieder (Vermerk in der Aufgabendatei).

**Auswirkung:** Keine Freigabeänderung für A26/A30/A31/A32. A31-Gate 2 (Übernahme der Baum-Module nach `rl_trader/`) bleibt geschlossen und ist nicht Teil der A29-Abnahme; die A28-Folgelücken (BC-Dosierung, Stake/Hebel/Reward) laufen über A32. Der Commit der Abnahme-Dokumentation erfolgt nicht in dieser Runde, weil eine parallele PM-Session gerade uncommittet an A26/A31/A32 schreibt — deren Halbstand wird von hier nicht mit-committet. Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.

## 2026-12-12: A32 gestartet — Freigabe liegt vor, `coder` beauftragt mit P0–P2

**Entscheidung:** Die Projektleitung hat A32 (BC-Dosierung/Stake/Hebel/Reward-Sweep, US-11/F25) zum Start freigegeben (`freigabe: true` liegt in der Aufgaben-Datei vor; Startanweisung „starteA32" im Chat). Der PM setzt A32 auf `in Umsetzung` / `4 Umsetzung` und beauftragt den `coder` sequenziell mit P0 (Vorregistrierung/Registry + Hash-Gates + Anker-Beleg), P1 (Berichtsgenerator test-first, nur lesend) und P2 (Pre-Flight/Suite/Guard/Smoke). Erst danach startet der `experimenter` die Sweep-Serie P3–P7 (40 Screening + 8 Bestätigung, strikt sequenziell, 6-h-Grenze nach erstem S1-Lauf). Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py` (CLI-only), keine `--allow-run-overwrite`, Auswahl nur über Validation. A26/A31 berühren diese Module aktuell nicht aktiv (`geplant`) — Hash-Gate aus P0 schützt die Serie; Drift während der Serie = Stopp an den PM (§6).

**Begründung:** TDD-Plan P0–P8/T1–T23 ist abgeschlossen und per Codebelege verifiziert (Entscheidungslog 2026-12-12 zu D1–D5); die Freigabe-Gates (Aufgabe `freigabe: true`, keine Wellen-Zuordnung) sind erfüllt. P0–P2 sind die verifizierbaren Voraussetzungen, bevor CPU-Zeit in die 48 Läufe investiert wird.

**Auswirkung:** A32 `in Umsetzung`; alle neuen Artefakte nur unter `rl_trader/experiments/20261212_a32_sweep001/` plus gitignored `rl_trader/runs/a32_*`. Parallel läuft A30-P7 (`tester`) weiter; keine Datei-Überschneidung mit A32. Telegram-`config.json` fehlt im Projektroot von `prepareTraining/` → Meldung im Chat (Konfiguration im übergeordneten `/content/config.json` wird ohne Weisung der Projektleitung nicht verwendet).

## 2026-12-12: Verhältnis-/Risiko-Hinweis der Projektleitung — Zuordnung zu A29/A31/A32/A30, Lücken vermerkt

**Entscheidung:** Der Hinweis der Projektleitung (Verhältnis-Features KO-Puffer/ATR, Restweg vs. Kosten/PnL, Drawdown/Haltedauer im State; Hebel/Stake/Exit als Trade-offs, Selektivität statt Churning, BC nur als dosierte Starthilfe; getrennte Auswertung je Timeframe, strikte OOT-/Out-of-Ticker-Checks, vorregistrierte Promotions-/Abbruchregeln) wird **berücksichtigt, ohne den A30-Scope zu ändern**: A30 bleibt deskriptiv/isoliert, `env.py`/`train_rl.py`/`eval_rl.py` bleiben unverändert. Die Zuordnung nach PM-Prüfung: **State-Verhältnisse** → A29 (im isolierten Baum umgesetzt: 8 kausale Ratio-Werte inkl. `ko_atr_ratio`, Restweg/Gebühren, Haltedauer, Drawdown; Übernahme nach `rl_trader/` nur mit A31-Gate 2). **Hebel/Stake/Reward/BC-Dosierung** → A32 (geplant, gestaffeltes OFAT, BC-Kurve, Stake 50/100/200 $, Hebel-Teilmengen — Umsetzung erst nach `freigabe: true`). **Timeframe-Trennung + OOT** → A29-Reporting (1Hour/15Min, AAPL+AMZN), A31 (C1 test/oot inkl. NVDA/GOOG/V-Diagnose, Gate 1 erteilt), A32 (Auswahl nur über Validation). **A30 liefert die empirische Basis** (KO-Dauer-Verteilung je Hebel 20/30/40/50 × Zeitrahmen inkl. 5Min) — der laufende P6-Report erhält einen kurzen Einordnungs-Abschnitt dazu (Nachtrag an den `experimenter`); A30 selbst misst keine ATR/Zertifikate (Hebel 20/30/40/50 reine Barriere ≠ Env-Scheine 22x/30x/60x/80x, keine 1:1-Übertragung). **Als offene Lücken vermerkt** (nicht als erledigt behandelt): (1) geglättete laufende Trade-Statistik (Trefferquote/Payoff) im State — in A29s 8 Werten nicht enthalten; (2) Drawdown-**Dauer** getrennt von der DD-Tiefe; (3) formale vorregistrierte Promotions-/Abbruchregeln jenseits des A32-Screening-Budgets (Mindest-Netto nach Kosten, DD-Deckel, Seed-/Ticker-Stabilität, Verwerfen nach fixer Laufzahl); (4) systematische Out-of-Ticker-Prüfung über AAPL/AMZN hinaus (NVDA/GOOG/V bislang nur Diagnose in A31). Diese vier Punkte gehen als Prüfpunkte in die Gate-2-Entscheidung zu A31 bzw. die A32-Freigabe/Plan-Schärfung ein — Umsetzung nur nach jeweiliger Freigabe.

**Begründung:** Die vier Blöcke des Hinweises überschneiden sich belegt mit US-8/F22 (A29), US-10/F24 (A31) und F25 (A32); eine Neuauflage als neue Aufgabe hätte Doppelarbeit und Kennungskollisionen zu A26/A28/A29/A30/A31/A32 erzeugt (vgl. A32-Anlage-Begründung). Die vier Lücken sind dagegen von keiner der laufenden Aufgaben abgedeckt und gehören an die bestehenden Gates (Gate 2 bzw. A32-Freigabe), nicht in die isolierte A30-Messung.

**Auswirkung:** Keine Status-/Freigabe-Änderung; A32/A26 bleiben ohne `freigabe: true` gesperrt (fail-closed), A30-P6 läuft mit dem Einordnungs-Nachtrag weiter. Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.

## 2026-12-12: A31 — Review: Auslegungen a–c akzeptiert, Nachbesserung M1+M2 auferlegt

**Entscheidung:** Das Review zu A31 P1–P7 ist im Übrigen freigabereif (Realbericht, Zahlen, Schutz/Scope, Testqualität ohne Befund); zwei latente Mängel werden per Rücklauf an den `coder` geschlossen: **M1** TF-übergreifende „Summe beider TFs“ bei fehlender TF-Zelle nur als Teilsumme ausgewiesen → Summe nur bei vollständigen Zellen beider TFs/Ticker, sonst „keine Angabe“ + Regressionstest. **M2** A31-Plotdaten (`series_curves_a31`/`panel2_a31`) ohne C1-Filter → nur aus gefilterten C1-Läufen bauen + C0-Regressionstest. Die drei Coder-Auslegungen werden als PM akzeptiert: **(a)** Panel-Daten additiv unter `*_a31`-Schlüsseln (Bestandsvertrag/T29.67/68 unverändert, F1-Vorrang vor Plan-Wortlaut), **(b)** T31.28-Unterscheidung fehlende `by_ticker_*` (Zelle „–“) vs. `trades_*` (nur Gegenprobe-Lücke) als plan-konform, **(c)** P4-Präzisierung (Gleichstand bei höchster KO-Rate datengetrieben, NVDA/GOOG gleichauf) als nötig/vertretbar. Geringe Punkte G1 (doppelte Fußnote/Nominal-Satz) und G2 (`realpath` statt `abspath` im Guard) darf der Coder im selben Rücklauf bereinigen; G3 bleibt.

**Begründung:** M1 verstößt latent gegen die Lücken-Regel (unvollständige Daten würden als vollständige Summe erscheinen), M2 latent gegen die C1-Disjunktheit der Grafik; beides im Realbestand folgenlos (vollständige C1-Daten), aber bei unvollständigen/versehentlich gemischten Eingaben irreführend. Die Auslegungen a–c wahren höherrangige Verträge (F1, Plan-interner Unterschied, reale Gleichstände) und werden daher nachträglich freigegeben statt den Coder auf wortlautgetreue, aber falsche Umsetzung zu zwingen.

**Auswirkung:** `coder` fixt M1+M2 (ggf. G1/G2) mit Regressionstests, regeneriert Reports (§2.5-Kommando, Realbestand muss gleich bleiben); danach `tester` (gezielt + volle Suite). Kein erneutes Voll-Review nötig (PM-Akzeptanz hiermit). Start des Rücklaufs erst nach Abschluss der laufenden Tester-Prüfung (keine Dateiänderungen während deren Suite). Gate 2 bleibt geschlossen.

## 2026-12-12: A31 — TDD-Plan abgenommen, Festlegungen F1–F5 entschieden

**Entscheidung:** Der `planner`-Plan für A31 (Paket R31.0 Wiederherstellung/Abgleich, Pakete P1–P7 Umsetzung im A29-Baum, P8 Gate-2-Checkliste nur definiert; 30 TDD-Fälle T31.01–T31.30 + R31.0a–e/R31.07–09) wird übernommen. **F1:** Grafik bleibt 3 Panels (Panels 1–2 split-erweitert, Bestandstestvertrag unverändert). **F2:** Bei R31.0e-Abweichung Fallback als maschinenlesbare `c1_frozen_values.json` im Baum mit Provenienz je Wert (nicht nur Text-Annex). **F3:** Nur fehlende Smoke-Verzeichnisse ausführen, vorhandene unverändert lassen (kein Umbenennen). **F4:** Toleranzklassen wie im Plan vor Sichtung der replizierten Werte fixiert (exakt: Zähler/$/cert/Exits; Rundungs-Gleichheit: Raten/DD/Hold); nachträgliche Ausweitung nur per PM-Logeintrag. **F5:** MaxDD als Ø- und Worst-Spalte.

**Begründung:** Die Empfehlungen minimieren Vertragsänderungen am Bestand (3-Panel-/DPI-Vertrag, T29-Tests) und halten die Zellen auch im Fallback testbar; F3/F4 schützen vor Doppel-Start bzw. Toleranzdrift nach Sichtung der neuen Werte.

**Auswirkung:** A31 (`geplant`/`2 Planung`, `assigned_to: coder`): Der `coder` startet P1–P7 erst nach grünem R31.0-Abgleich (oder PM-Fallback-Entscheid bei Abweichung). Gate 2 bleibt geschlossen. Warten auf parallele R31.0-Replikation läuft.

## 2026-12-12: A29-Nachprüfung + A31-Start — C1-Artefakte per vorregistrierter Replikation wiederherstellen (keine Neuauswahl)

**Entscheidung:** Die Projektleitung lässt A29 nachprüfen und die Folge-Aufgabe A31 (Gate 1) parallel zu A30 (P5) laufen. Befund der PM-Prüfung: Die eingefrorenen C1-Run-Artefakte (`runs/a29_c1_1h|15m/eval/`, 40 Dateien je Lauf) liegen im frischen Container **nicht** vor — sie sind gitignored (`runs/`) und existierten nur lokal im alten Container; committet sind dagegen Code, Tests, Bericht+Grafik (`reports/a29_report.md`, `a29_comparison.png`, Status „vollständig") und das Paket-6-Manifest mit allen Schlüsselmetriken (§5.1) sowie den exakten Kommandos (§2.3/2.4, Seed 42, 100 Iterationen). A31 stellt die Artefakte daher durch **Replikation exakt der vorregistrierten C1-Kommandos** (nur C1-Paar, keine C0-Neuauflage, keine Auswahl/Parameteränderung nach test/oot) wieder her und gleicht die regenerierten Aggregate (`eval_metrics.json` je Split/Ticker) gegen die eingefrorenen Manifest-/Berichtswerte ab. Stimmen sie nicht überein, wird die Abweichung als Befund an den PM gemeldet und A31 rechnet nur mit den committeten Werten bei ausgewiesener Lücke — nichts wird stillschweigend überschrieben oder geglättet. Gate 2 (Übernahme nach `rl_trader/`) bleibt geschlossen.

**Begründung:** Ohne die Eval-Artefakte fehlt A31 die spezifizierte Datenbasis (Kennzahlen je Split×TF×Ticker aus `eval_metrics.json`/`by_ticker_*`/`trades_*`); das Manifest allein enthält nicht alle Zellen (u. a. Ø-Haltedauer/MID/BE je Ticker, Return %/MaxDD je Zelle). Die Replikation ist keine neue Trainingsauswahl, sondern Wiederherstellung eingefrorener, vorregistrierter Läufe mit anschließender Zahlen-Gegenprobe gegen den committeten Stand — die Frozen-Werte bleiben die Wahrheit, falls die Replikation abweicht.

**Auswirkung:** Parallel laufen: `tester` (A29-Nachprüfung im Baum, lesend), `planner` (TDD-Plan A31 inkl. Wiederherstellungs-/Abgleichschritt, Status `geplant`/`2 Planung`), `experimenter` (A30 P5 im eigenen Baum). Danach sequenziell: C1-Replikation + Abgleich → A31-`coder` (nur Baum, Gate 1) → Review/Test → PM-Commit/Push. A32/A26 bleiben ohne `freigabe: true` gesperrt (fail-closed). Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.

## 2026-12-12: A32 TDD-Planung abgeschlossen — gestaffeltes OFAT (D1–D5 per Planner-Empfehlung), keine Freigabe

**Entscheidung:** Der `planner`-Plan für A32 (Pakete P0–P8, Testfälle A32.T1–T23) wird übernommen. Es gilt ein gestaffeltes OFAT statt Vollfaktoriell: 40 Screening-Läufe (60 Iterationen, Seed 42) + 8 Bestätigungen (100 Iterationen, Seeds 42+7) = 48 neue Läufe,; A28-Anker BC 5k/20k (`v8b`/ml4t) werden extern wiederverwendet, nicht neu gefahren. **D1:** Referenz R0 mit `--variant v8b` wie der A28-Gewinner (Vergleichbarkeit). **D2:** `--trade-penalty` wird ausgeschlossen (per Codebeleg stiller No-Op im KO-Pfad: nur classic-Zweig übergibt ihn, `KOTradingEnv` hat keinen Parameter) und als Lücke im Bericht ausgewiesen; wirksam fahren nur `dd/ko/ko_event/high_lev_ko`-Penalty {0, 2×Ref}. **D3:** Dimensionen erst auf `ml4t` je TF klären, Profil-Transfer (S4) erst mit der Gewinnerkonfiguration. **D4:** Screening 60 Iterationen (A28-vergleichbar). **D5:** Hebel-Teilmengen {22,30}/{60,80}/{30}. Harte Grenze: projizierte Gesamtzeit nach dem ersten S1-Lauf > 6 h Wall-Clock ⇒ Stopp und Rückmeldung an den PM. **Keine Freigabe gesetzt** (fail-closed) — Umsetzung erst nach `freigabe: true` durch die Projektleitung.

**Begründung:** Alle Flag-Namen/-Defaults, Hebel-Semantik (null-gepolsterte 4er-Obs-Slots, positionales `mr_ko_ratios` bleibt `None`/`0.0`), getrennte Train-/Eval-Overwrite-Guards und Checkpoint-Erbe der Eval sind per Codebeleg in `train_rl.py`/`eval_rl.py`/`env.py` verifiziert; eine CLI-only-Änderung für `trade_penalty` widerspräche der A32-Prämisse und wäre eine eigene Aufgabe. Das gestaffelte OFAT hält das Budget auf 2 Kernen ausführbar (≈40 Screening-Läufe ≈68 min reine PPO-Zeit zzgl. Evals), während ein Vollfaktoriell Profil×Dimension (≈144 Läufe) die Grenze sprengen würde.

**Auswirkung:** A32 wird durch den `documenter` als `geplant`/`2 Planung` eingetragen (Plan in der Aufgaben-Datei); der PM committet/pusht den Planungsstand. `coder`/`experimenter` starten erst nach menschlicher Freigabe und nach Prüfung der Hash-Gates aus P0 (keine parallele Änderung an `env.py`/`train_rl.py`/`eval_rl.py` durch A26/A31-Gate-2 während der Serie). Abweichungen der Projektleitung zu D1–D5 korrigiert der PM im Log nach.

## 2026-12-12: A32 angenommen — BC-Dosierung/Stake/Hebel/Reward als Lücken-Sweep, keine Freigabe gesetzt

**Entscheidung:** Die kopierbare Aufgabenbeschreibung der Projektleitung („A28 Stufe 2 — BC-Warmstart & Parameter-/Verhältnis-Suche“) wird als **A32** (US-11, F25) angenommen, strikt auf die gegenüber Bestand offenen Lücken zugeschnitten: BC-Dosierungskurve (0/2k/5k/10k/20k), Stake-Stufen (50/100/200 $), Hebel-Teilmengen und Reward-Gewichte als vorregistrierter CLI-Sweep auf der bestehenden Pipeline, danach final Test/OOT nur für Gewinner und Bericht MD+PNG (TF-Vergleich, Fee/Gross, BC-Grenzen). **Keine Freigabe gesetzt** (fail-closed, Feld fehlt) — Umsetzung erst nach `freigabe: true` durch die Projektleitung; zunächst läuft nur die `planner`-Planung.

**Begründung:** Der Brief überschneidet sich weitgehend mit bereits Abgeschlossenem/Laufendem: A28 Stufe 2 lieferte BC 5k/20k/50k an `v8b`/ml4t samt Gewinnern je TF; A29 lieferte Ratio-Features + Bericht/Grafik im isolierten Baum (zur Abnahme); A31 wertet C1 auf test/oot aus (Gate 1 erteilt). Eine wörtliche Neuauflage als „A28 Stufe 2“ hätte Doppelarbeit und Kennungskollisionen erzeugt. Die vier Lücken sind dagegen von keiner der drei Aufgaben abgedeckt und per CLI ohne Code-Konflikt zu A26/A29/A30/A31 prüfbar.

**Auswirkung:** A32 steht auf `offen`/`1 Konzeption`; Aufgabe, US-11 und F25 werden sofort committet und gepusht. Nach der Planung setzt der PM den Status auf `geplant`; der Start von `coder`/`experimenter` erfolgt erst nach menschlicher Freigabe. Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.

## 2026-12-12: A31 — Gate 1 erteilt (Auswertung), Gate 2 bleibt geschlossen

**Entscheidung:** Die Projektleitung hat A31 freigegeben (`freigabe: true` über den Menschen-Kanal in der Aufgaben-Datei; keine Welle). Damit ist **Gate 1** (Auswertung) erfüllt; die TDD-Planung läuft noch, die Umsetzung startet erst danach. **Gate 2** (Übernahme der Baum-Module nach `rl_trader/`) ist damit ausdrücklich **nicht** erteilt und bleibt geschlossen, bis eine gesonderte Freigabe im Entscheidungslog festgehalten wird.

**Begründung:** Die beiden Gates trennen bewusst die risikoarme Auswertung im A29-Baum von der berührenden Übernahme in die gemeinsamen Module (Kollisionsschutz zu A26/A28/A30).

**Auswirkung:** Nach Planungsabschluss setzt der PM A31 auf `geplant` und beauftragt die Auswertung; der Übernahme-Block wird ohne Gate 2 nicht ausgeführt.

## 2026-12-12: A31 angelegt — C1-Auswertung test/oot, Übernahme nur mit Gate 2

**Entscheidung:** Die Folge-Aufgabe zu A29 wird als **A31** angelegt (A30 ist bereits die KO-Dauer-Aufgabe): diagnostische Auswertung der eingefrorenen C1-Läufe (`a29_c1_1h`/`a29_c1_15m`) auf `test`/`oot` (AAPL+AMZN) je Timeframe/Ticker inkl. Diagnose der 100-%-80x-/0-BE-Auffälligkeiten und aktualisiertem Bericht/Grafik im A29-Baum. Die Übernahme der Baum-Module nach `rl_trader/` ist ein **gesondertes Gate 2** (ausdrückliche PM-/Projektleitungs-Freigabe im Entscheidungslog + Kollisionsfreiheitsprüfung zu A26/A28/A30) und wird durch die A31-Aufgaben-Freigabe nicht abgedeckt. Keine neuen Läufe, keine Auswahl nach test/oot, keine erfundenen Werte.

**Begründung:** A29 ist methodisch abgeschlossen (zur Abnahme); die test/oot-Diagnose ist die von der Projektleitung gewünschte Vertiefung der Paket-6-Auffälligkeiten, ohne die eingefrorenen Läufe zu verändern. Die Trennung der Gates verhindert eine versehentliche Übernahme in die gemeinsamen Module während laufender A26/A28-Arbeiten.

**Auswirkung:** A31 steht auf `offen`/`1 Konzeption`; als Nächstes folgt die TDD-Planung durch den `planner`, danach `geplant`. Anlage wird sofort committet/gepusht. Telegram-Konfiguration (`config.json`) fehlt → Meldung im Chat.

## 2026-12-12: A29 — Paket 6 Hauptläufe vorregistriert (C0/C1 je Timeframe)

**Entscheidung:** Nach Re-Review (freigegeben) und Re-Test (232 passed) startet Paket 6 im isolierten Baum mit vorab fixierten Parametern: **C0** = `v6_mid_base` ohne `--a29-ratio` (Basiskontrolle), **C1** = mit `--a29-ratio`, je getrennt für `1Hour` und `15Min` (4 Trainingsläufe, 100 Iterationen, Seed 42, Profil `ml4t`, 200 $ Einsatz, 10 $/Order, `--env ko --mid-mode v6 --mid-target-exit --mr-only`, BC-Warmstart `--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5` wie die handelnden Referenz-Runs, OOT-Ticker AAPL+AMZN). Evaluation je Lauf für `val,test,oot`; die C0-vs.-C1-Einordnung erfolgt ausschließlich über `val`, Test/OOT werden nur final berichtet und steuern keine Auswahl. Für den Pflichtbericht (Generator) werden ausschließlich die eingefrorenen C1-Finalläufe je Timeframe übergeben (kein Summieren gleicher TFs aus C0+C1). Vorher Hash-Gegenprobe der bestehenden Runs (R29.07) und Smoke je Timeframe (R29.01); exakte Kommandos werden vor Laufbeginn in `A29_PAKET6_MANIFEST.md` im Baum festgehalten.

**Begründung:** Ohne BC-Warmstart kollabiert die Policy flat (A28-Befund, per `train_meta.json`-Diff belegt) — die BC-Werte der handelnden Referenz-Runs sind daher Pflichtbestandteil von C0 wie C1. Ohne vorregistrierte Parameter wäre die C0/C1-Einordnung angreifbar; die disjunkte Generator-Eingabe folgt dem Re-Review-Betriebshinweis. 100 Iterationen/Seed 42 entsprechen der v6_mid_base-/A26-Basislinie.

**Auswirkung:** `experimenter` führt die Läufe sequenziell im Baum aus, dokumentiert im Manifest (Kommandos, Zeiten, Schlüsselmetriken je Split/Ticker/TF, Hash-Gegenprobe) und regeneriert Bericht+Grafik. Positive Rendite ist kein Akzeptanzkriterium.

## 2026-12-12: A28 Stufe 1 ergebnislos (Flat-Policy) — Stufe 2 mit BC-Warmstart vorregistriert

**Entscheidung:** Der Stufe-1-Sweep (48 Läufe, alle vier Profile, beide Zeiteinheiten) ist vollständig ausgeführt und dokumentiert (`rl_trader/experiments/20261212_a28_runs001/summary_results.md`, 49 Lauf-Dokus), aber ergebnislos: **jeder** Lauf endet greedy-flat mit 0 Trades/0,00 % — es gibt keinen „besten“ Parameter-Satz mit Output; die formalen Gewinner (`base`/`baseline`) sind reine Fallback-Artefakte der Registry-Reihenfolge. Der PM hat die Ursache per `train_meta.json`-Diff verifiziert: die handelnden Referenz-Runs (z. B. `v8b_v6mid_1h`, Val +1,69 %/66 Trades) nutzten `--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`, Stufe 1 den Default `bc_samples=0` — alle übrigen Config-Werte identisch. Stufe 2 wird daher als neue Hypothese mit exakt diesen BC-Werten vorregistriert (`20261212_a28_runs002/sweep_registry_stufe2.md`), gleicher Kandidatenmenge plus BC-Größenvarianten (5k/50k), gleicher Val-only-Auswahl und einer Stop-Regel: bleibt Phase A2 erneut durchgehend flat, wird nicht expandiert, sondern mit Diagnose abgebrochen.

**Begründung:** Ohne BC-Warmstart kollabiert die greedy Policy nach dem Training auf Flat (Smoke-Lauf mit 5 Iterationen handelte noch: 94 Val-Trades). Ein „Sweep“ über flache Läufe würde nur Reihenfolgen-Artefakte produzieren. Die BC-Änderung ist durch die Referenz-Metadaten belegt, erfolgt vor Stufe-2-Ergebnissen und bleibt durch die Stop-Regel gegen nachträgliches Fischen geschützt.

**Auswirkung:** Stufe 1 ist als Negativbefund abgeschlossen (keine Profitabilitätsbehauptung). `experimenter` führt Stufe 2 aus; A28 bleibt `in Umsetzung`. Stufe-1-Dokumente werden mit diesem Eintrag committet.

## 2026-12-12: A28 Stufe 2 abgeschlossen — Gewinner je Zeiteinheit, aber kein robuster Profitnachweis

**Entscheidung:** Der vorregistrierte Stufe-2-Sweep (52 Läufe, BC-Warmstart 20000/8/0.5 bzw. 5k/50k-Varianten, Auswahl nur über Validation) ist vollständig ausgeführt und dokumentiert (`rl_trader/experiments/20261212_a28_runs002/summary_results.md`, 52 Lauf-Dokus). Bestes Profil je Zeiteinheit: `ml4t`. Gewinner 1Hour: **`v8b` auf ml4t** (Bestätigung 150 Iterationen, Mittel Val +1,72 % über Seeds 42/7; final Test −0,59 %/−411 $ bei 42,4 % KO-Rate, OOT AAPL+AMZN +20,23 %/+4.047 $). Gewinner 15Min: **`v8b_bc5k` auf ml4t** (Mittel Val −0,88 % — durchgehend negativ, keine Empfehlung; final Test −0,99 %, OOT −3,18 %). Der höchste Val-Output insgesamt ist damit 1Hour/`v8b`/`ml4t`; wegen des negativen finalen Tests und der hohen KO-Raten (≈42 %) gilt das **nicht** als robuster Profitnachweis. Feature F21/A28 bleiben offen bis zur Abnahme durch die Projektleitung.

**Begründung:** Die Auswahl folgte strikt der Vorregistrierung (Validation, Tie-Breaks, Bestätigung über zwei Seeds, Test/OOT erst final). Die Profilwahl per bestem Einzel-A2-Lauf statt Profil-Mittelwert ist als Sensitivität dokumentiert (15Min: Mittelwert-Profil wäre knapp `baseline`) und wurde nicht nachträglich geändert. BC-Datensatzgrößen wurden in allen Logs gegen das Soll geprüft (47× 20.000, 3× 5.000, 2× 50.000).

**Auswirkung:** Stufe-2-Dokumente und dieser Eintrag werden committet. Nächste sinnvolle Schritte (jeweils nur mit eigener Vorregistrierung): mehr Seeds/Iterationen für den 1Hour-Gewinner, KO-Reduktion (Gate/BE-Kalibrierung) bei Erhalt des Val-Outputs, gesonderte 15Min-Hypothese statt Übertragung der 1Hour-Logik. Keine Live-Orders; keine Profitabilitätsbehauptung.

## 2026-12-12: A29 — Umsetzungsstart im isolierten Baum (Serien-Gate durch Isolation ersetzt)

**Entscheidung:** Auf ausdrückliche Anweisung der Projektleitung läuft A29 in einem **eigenen Verzeichnisbaum** `rl_trader/experiments/20261212_a29_ratio001/`: Die benötigten Dateien (`env.py`, `train_rl.py`, `eval_rl.py` inkl. lokaler Imports wie `mid_targets.py`, Test-Helfer) werden dorthin **kopiert**; alle Änderungen, Läufe (`runs/a29_*`), Reports (`reports/a29_report.md`, `a29_comparison.png`) bleiben im Baum. Die gemeinsamen Originalmodule werden nicht verändert (per Git-Status zu belegen) — damit ersetzt die Isolation das Serien-Gate zu A28/A26, und der `coder` startet sofort. Ein späteres Zurückkopieren in die gemeinsamen Module entscheidet der PM erst nach Review/Test.

**Begründung:** Die Isolation verhindert Konflikte mit dem laufenden A28-Sweep und der geplanten A26-Umsetzung; die Planungsreihenfolge (Paket 1 → 8) und alle Testfälle T29.*/R29.* gelten im Baum unverändert, nur die Pfade liegen unter dem Baum.

**Auswirkung:** A29 steht auf `in Umsetzung`/`4 Umsetzung`; der `coder` legt den Baum an, kopiert die Dateien, setzt Paket 1 (Daten-Guard) und danach die Pakete 2–5/7 per TDD um; Hauptläufe (Paket 6) erst nach PM-Beauftragung nach Review/Test. Originale `rl_trader/*.py`, A28-Bäume und bestehende Runs bleiben unberührt.

## 2026-12-12: A29 — Planung abgeschlossen (OOT=AMZN, Quelle ml4t_tol2, Serien-Gate)

**Entscheidung:** Die `planner`-Planung für A29 (8 sequenzielle TDD-Pakete, 35 neue Testfälle T29.01–T29.65 + 7 Laufchecks R29.01–R29.07) wird übernommen. Festlegungen: Kein A29-Preset/Schwellenbestand im Repo (0 Treffer) → opt-in Ratio-Block (+8) statt neuer fester Schwellen; ml4t-Datenquelle ist `runs/eval_3ways/_data/ml4t_tol2/` (18/18 Spalten, 9 Ticker × 1Hour/15Min) — `prepared_data/*_15Min*` (nur 2/18) ist keine ml4t-Quelle, Paket 1 sichert das fail-closed; zweiter OOT-Ticker neben AAPL ist **AMZN** (nur Datenverfügbarkeit, Fallback alphabetisch). A29 steht auf `geplant`/`2 Planung` mit `freigabe: true`; der Coder-Start erfolgt erst sequenziell, wenn A28/A26 keine gemeinsamen Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) mehr berühren.

**Begründung:** Alle drei Klärungen sind im Code/Datenbestand belegt; erfundene Schwellen oder still neutrale Null-Signale sind ausgeschlossen. Das Serien-Gate schützt die Vergleichbarkeit der laufenden A28-Läufe.

**Auswirkung:** Nächster Schritt ist die gesonderte Coder-Beauftragung durch den PM nach Freigabe der Sequenz; exakte Hauptlauf-Parameter werden vor Paket 6 im Manifest vorregistriert.

## 2026-12-12: A29 — Freigabe erteilt, Umsetzung wartet auf Plan und Sequenz

**Entscheidung:** Die Projektleitung hat A29 freigegeben (`freigabe: true` in der Aufgaben-Datei über den Menschen-Kanal eingetragen; keine Wellenzuordnung, daher ist das Aufgaben-Gate allein maßgeblich). Die Freigabe hebt die Reihenfolge nicht auf: TDD-Planung durch den `planner` läuft noch, erst danach `geplant` und Coder-Start. Wegen der gemeinsam berührten Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) startet die A29-Umsetzung außerdem erst sequenziell, wenn keine laufende A26-/A28-Coder-Phase dieselben Dateien verändert.

**Begründung:** Freigabe ist ein Menschen-Recht und wurde von der Projektleitung erteilt; sie ersetzt aber weder die Planung noch die Datei-Sequenzierung.

**Auswirkung:** Aufgaben-Gate erfüllt; Laufzeitbasis bleibt die Planung (`planner`, Modell-Override `opencode-go/muse-ember-1.1-free` nach Ausfall des Standardmodells). Keine Codeänderung durch diese Freigabe selbst.

## 2026-12-12: A29 angelegt — Verhältnis-Optimierung mit Reporting, Freigabe ausstehend

**Entscheidung:** Aufgabe **A29: Strategie- & Verhältnis-Optimierung (`1Hour` vs. `15Min` & Out-of-Ticker) mit Reporting-Lauf & Grafik** wird aus der Anweisung der Projektleitung angenommen (Titel + Datei `wissen/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md` im Moment der Annahme), dazu US-8 und Feature F22. Basis bleibt `v6_mid_base` (`ml4t`, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`); neue Artefakte nur unter `rl_trader/runs/a29_*`, Pflicht-Reporting `rl_trader/reports/a29_report.md` + `a29_comparison.png` (300 DPI). Zweiter OOT-Ticker neben AAPL wird vom `planner` nur nach Datenverfügbarkeit fixiert (Vorschlag AMZN analog A28), feste Schwellen/Presets werden im Repo geprüft statt angenommen. **Keine Freigabe gesetzt** (fail-closed) — Umsetzung erst nach `freigabe: true` durch die Projektleitung; wegen der gemeinsam berührten Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) nur sequenziell zu A26/A28.

**Begründung:** Eine explizite A29-Definition liegt in den dokumentierten Quellen bis A25/V9 noch nicht vor; die Anweisung ist daher auf das bestehende `rl_trader`-Framework maßgeschneidert. Lücken (vorbestimmte Schwellen, 15Min-Feature-Vollständigkeit) werden offen dokumentiert statt mit erfundenen Werten geschlossen.

**Auswirkung:** A29 steht auf `offen`/`1 Konzeption`; als Nächstes folgt die TDD-Planung durch den `planner`, danach `geplant`. Anlage wird sofort committet und gepusht, bevor geplant/beauftragt wird. Telegram-Konfiguration (`config.json`) fehlt → Meldung im Chat.

## 2026-12-12: A28 — Sweep-Änderung vor erstem Lauf (ZIP-Daten, alle Profile)

**Entscheidung:** Vor Einsicht in irgendein Ergebnis (der erste `experimenter`-Start scheiterte ohne Lauf am nicht verfügbaren Modell `opencode-go/nemotron-3.5-lightning-free`) wird die Vorregistrierung geändert: Die fehlenden Feature-Daten für `ml4t_tol2`/`sma5_tol2` wurden auf ausdrückliche Anweisung aus `/content/prepareTraining_all_20261129_0729.zip` wiederhergestellt (je 27 CSVs; Feature-Vollständigkeit 18/18, 11/11, 16/16 per Header-Prüfung belegt) und Referenz-Checkpoints der V7/V8-Runs selektiv nach `rl_trader/runs/` geholt. Der Sweep läuft zweiphasig: Phase A vergleicht `base`/`v8b` auf allen vier Profilen (`baseline`, `ml4t`, `sma_auto`, `all_3`) je Zeiteinheit; Phase B fährt die volle 12er-Kandidatenmenge auf dem per Validation besten Profil je Zeiteinheit. Die Basis erhält die bewährten V6-Flags `--mr-only --mid-target-exit` (Beleg: `train_meta.json` der ZIP-Runs). Für den `experimenter` wird das verfügbare Modell `opencode-go/muse-ember-1.1-free` per Override verwendet; die uncommitteten Modelländerungen in `.opencode/agents/*.md` bleiben unberührt und werden der Projektleitung gemeldet.

**Begründung:** Die ZIP-Wiederherstellung wurde von der Projektleitung ausdrücklich angeordnet und beseitigt vor jedem Lauf die Ursache der früheren Profil-Beschränkung; eine Änderung vor Ergebnis-Sicht verletzt die Vorregistrierungs-Logik nicht. Alle übrigen Regeln (Auswahl nur über Validation, Test/OOT erst final, keine Erweiterung nach Sichtung) gelten fort.

**Auswirkung:** Registry `20261212_a28_runs001/sweep_registry.md` trägt den Änderungsabschnitt; `runs/` und `rl_trader/runs/` sind gitignored und werden nicht committet. Neuer `experimenter`-Start mit vollständigem Zweiphasen-Plan; Laufzeitbasis aus den ZIP-Metadaten: 100 Iterationen ≈ 170 s.

## 2026-12-12: A28 — Laufpause aufgehoben, Sweep Stufe 1 vorregistriert

**Entscheidung:** Die ausdrückliche menschliche Anweisung „Training starten und Experimente durchlaufen, um die besten Parameter mit dem höchsten Output zu finden“ hebt die Laufpause vom 2026-12-12 auf. Vor Einsicht in irgendein Ergebnis wird der Sweep schriftlich fixiert: Pipeline `rl_trader/train_rl.py` + `eval_rl.py` (`--env ko --mid-mode v6`), Profil **nur `baseline`** (die Feature-Daten für `ml4t_opt`/`sma_auto_opt`/`all_3` fehlen in diesem Container; ein Lauf damit würde still mit neutralen Signalen rechnen — das Profil-Gate bleibt für diese Profile geschlossen), Zeiteinheiten `1Hour` und `15Min` getrennt, OOT = AAPL+AMZN (Datenverfügbarkeit, keine Performance), Fee 10 $, Position 200 $, Seed 42. Endliche Kandidatenmenge (12 je Zeiteinheit, One-Factor-at-a-Time um `v8b` plus Presets `base/v7a/v7b/v8b/v8`, `lr` 1e-4/6e-4, `gamma` 0.95, `ent-coef` 0.03, Hebel-Cap 60, BE-Trigger 0.5/0.8) in `rl_trader/experiments/20261212_a28_runs001/sweep_registry.md`. Auswahl **ausschließlich** über Validation-Netto-Return (höchster „Output“ nach Gebühren); Tie-Break: niedrigerer Val-MaxDD. Test/OOT werden erst final für den Sieger ausgewertet und steuern keine Auswahl. Bestätigungsstufe: Top 3 je Zeiteinheit, 150 Iterationen, Seeds 42+7, Mittelwert. Screening-Iterationen 60 (40 nur, wenn der Zeit-Smoke-Test vor Ergebnis-Sicht das vorgibt).

**Begründung:** Die harten A28-Gates verlangen Vorabregistrierung ohne Test-/Holdout-Sichtung; „höchster Output“ darf daher nur auf Train/Val gemessen werden. Ehrliche Standkorrektur: Paket 1 (Config/Run-Isolation) und Paket 2 (Profile/Splits) sind echte, getestete Codepakete; die Verzeichnisse zu Paket 3–5 enthalten bisher nur synthetische Tests gegen die bestehende `env.py`, **keine** eigenen Simulator-/Sweep-/Report-Module. Die bestehende, testgeprüfte Pipeline (192 Tests, Runs V2–V8C) ist der belastbare Ausführungspfad, statt fast zeitgleich eine zweite Simulator-Implementierung zu erfinden. Positive Rendite wird nicht garantiert.

**Auswirkung:** `experimenter` startet mit Zeit-Smoke-Test, dann sequenziell (2 CPU-Kerne — keine Parallel-Läufe) den vorregistrierten Satz; jeder Lauf wird unter `20261212_a28_runs001/` dokumentiert. Feature-Erzeugung für `ml4t_opt`/`sma_auto_opt` ist ein separater Folgeschritt und keine Voraussetzung dieser Stufe. Telegram-Konfiguration (`config.json`) fehlt → Meldung im Chat.

## 2026-12-12: A28 — Programmierung fortsetzen, Läufe pausieren

**Entscheidung:** Gemäß neuer Nutzeranweisung werden die noch offenen Programmierpakete mit synthetischen Unit-Tests fortgesetzt. Nach Abschluss der Programmierung wird angehalten. Bis zu einer weiteren ausdrücklichen menschlichen Anweisung erfolgen keine reale Daten-/Feature-Generierung, Trainings-, Evaluations-, Sweep- oder Experimentläufe. Die bereits menschlich gesetzte `freigabe: true` für A28 bleibt unverändert, gilt aber nicht als Aufhebung dieser spezifischen Laufpause.

**Begründung:** Der Nutzer möchte die Programmierung abschließen, Training und Experimentlauf aber später gemeinsam starten. Das Profil-Daten-Gate für `ml4t_opt`, `sma_auto_opt` und `all_3` ist außerdem noch offen.

**Auswirkung:** Paket 1 ist programmiert, reviewed, durch 21 isolierte Tests geprüft und mit Commit `e2a3177` gepusht. Paket 2 wird als Codeänderung mit synthetischen Tests fortgesetzt; reale Profil-Datengenerierung und alle Training-/Experimentläufe bleiben pausiert.

## 2026-12-12: A28 — Quellmanifest-Drift als Paket-1-Gate

**Entscheidung:** Paket 1 wird für einen letzten mittleren Review-Befund an den Coder zurückgegeben: Run-Erzeugung muss die gespeicherten `source_manifest.json`-Hashes gegen die tatsächlichen Quellbytes prüfen und bei Drift vor Veröffentlichung fail-closed abbrechen; ein Regressionstest muss dies belegen.

**Begründung:** Ein Run muss den exakten, zuvor inventarisierten Codezustand abbilden. Hashes, die zwar neu berechnet, aber nicht mit dem statischen Quellmanifest abgeglichen werden, verbergen unbeabsichtigte Änderungen vor dem Lauf.

**Auswirkung:** A28 steht wieder auf `in Umsetzung`. Der PM hat repositoryweit geprüft, dass der Git-Status nur das neue untracked Codeversuchsverzeichnis enthält; gemeinsame Module und Daten haben keine Änderungen. Das Profil-Daten-Gate bleibt offen.

## 2026-12-12: A28 — Paket 1 Review-Befunde zurück an Coder

**Entscheidung:** Paket 1 wird nach Review zur Nachbesserung an den Coder zurückgegeben. Run-Roots müssen kanonisch auf das isolierte Versuchsverzeichnis begrenzt sein (inkl. Symlink-Prüfung), Run-Veröffentlichung muss nach Fehlern ohne partielle Zielartefakte erfolgen, und jeder Run benötigt einen nachprüfbaren Code-Snapshot/Hashnachweis. Die drei Schutzkanten sind durch synthetische Tests abzudecken.

**Begründung:** Der akzeptierte Parameter `--runs-root` konnte außerhalb des isolierten Codeverzeichnisses schreiben; ein Snapshot-Schreibfehler konnte ein partielles Run-Verzeichnis hinterlassen. Das vorläufige Manifest belegte zwar Hashes, aber archiverte den exakt verwendeten Code nicht per Run.

**Auswirkung:** A28 steht wieder auf `in Umsetzung`, `phase: 4 Umsetzung`; menschliche Freigabe bleibt `true`. Paket 1 wird erst nach Nachbesserung, erneutem Review und Tester-Verifikation abgeschlossen. Das Profil-Daten-Gate bleibt für Paket 2 offen.

## 2026-12-12: A28 — Paket 1 starten, Profil-Daten-Gate für Paket 2 halten

**Entscheidung:** Nach abgeschlossener Paket-0-Inventur darf Paket 1 (Config/CLI und Run-Isolation) starten, da es nicht von den noch fehlenden Profil-Feature-CSV-Dateien abhängt. Alle Codeversuche werden als repository-lokale, eindeutige Snapshots unter `rl_trader/experiments/<timestamp>_a28_<paket>_<config-id>/` angelegt; gemeinsame Bestandsmodule werden nicht verändert. Paket 2 und alle Simulationen bleiben bis zur kollisionsgeschützten Generierung und vollständigen Validierung der ML4T-/SMA-Features gesperrt.

**Begründung:** Paket 1 dient der Konfiguration und dem Schutz von Experimenten. Ein früheres Schreiben/Training mit fehlenden `ml4t_opt`-/`sma_auto_opt`-Features könnte in der bestehenden Env neutrale Signale statt eines klaren Fehlers liefern und wäre deshalb unsicher.

**Auswirkung:** `freigabe: true` der Projektleitung gilt für A28. Paket 1 wurde an den Coder übergeben. Seine isolierten Config-/Run-Guard-Unit-Tests dürfen synthetische Fixtures verwenden; Trainings- oder Experimentläufe bleiben bis zur Erfüllung des Daten-/Profil-Gates gesperrt.

## 2026-12-12: A28 — Repository-lokaler Experimentspiegel und OOT-Ticker

**Entscheidung:** Da `/content/rl_trader/` in der Umgebung fehlt und der Nutzer einen sauberen Spiegel ausdrücklich zulässt, werden neue A28-Code-/Run-Versuche unter `rl_trader/experiments/<exp_id>/` im Repository angelegt; gemeinsame Bestandsmodule und bestehende Runs bleiben unverändert. OOT wird AAPL + AMZN, sofern die vollständig benötigte Profil-/Zeiteinheitenabdeckung sicher verfügbar ist; andernfalls wird vor Training deterministisch der alphabetisch nächste vollständig verfügbare Nicht-AAPL-Ticker eingesetzt. Die Wahl erfolgt ausschließlich nach Datenverfügbarkeit, nicht nach Ergebnissen.

**Begründung:** Die vorhandenen CSVs belegen Daten für neun Ticker und drei Zeiteinheiten, aber nicht die für `ml4t_opt` und `sma_auto_opt` erwarteten Profil-Features. Die erwarteten tol2-Datensätze fehlen; Generatorcode ist vorhanden, aber wurde nicht ausgeführt. Eine isolierte, kollisionsgeschützte Feature-Erzeugung ist nötig; bestehende bzw. potenziell löschbare Ziele dürfen nicht verwendet werden.

**Auswirkung:** Paket 0 hat Pfade, Profile und Datenverfügbarkeit inventarisiert. Das Profil-Daten-Gate bleibt offen bis die Erstellung aller erforderlichen Quellen in einem neuen Versuchsverzeichnis sicher und mit Feature-Vollständigkeitstests bestätigt ist. Externe `/content/rl_trader/`-Inhalte wurden nicht gelesen oder verändert.

## 2026-12-12: A28 — Menschliche Freigabe und Start von Paket 0

**Entscheidung:** Die Projektleitung hat A28 über den Business-Management-Kanal freigegeben (`freigabe: true`). Da keine Welle zugeordnet ist, ist das Aufgaben-Gate erfüllt. Begonnen wird ausschließlich mit Paket 0 (Inventur und Schutzgates); die nachfolgenden Pakete bleiben abhängig vom Inventurergebnis.

**Begründung:** Die Freigabe ist ein ausschließlich menschliches Recht. Paket 0 muss tatsächliche Code-/Daten-/Testpfade, verfügbare Ticker/Zeiteinheiten, Testbefehle und bestehende Runs belegen, bevor Implementierung oder Experimente verantwortbar sind.

**Auswirkung:** A28 steht auf `in Umsetzung`, `phase: 4 Umsetzung`; `aktuell` nennt Paket 0. Es sind noch keine Codeänderungen, Trainings-/Experimentläufe oder Tests gestartet.

## 2026-12-12: A28 — Planung und sequenzielle Umsetzungspakete

**Entscheidung:** A28 wird mit sechs strikt abhängigen TDD-Paketen in einer Aufgabe geführt; vorerst werden keine Unteraufgaben angelegt. Konkrete Code-/Daten-/Testpfade, ausführbare Testbefehle und die Sweep-Auswahlregel werden vor der Umsetzung bzw. vor dem Sweep inventarisiert und vorab festgelegt. Die Parameterliste wurde in Aufgabe und Technischer Spec explizit gemacht.

**Begründung:** Pfade und Schnittstellengrenzen sind durch die Planungsquellen nicht belegt; mehrere Pakete teilen Daten-/Simulator-/Sweep-Schnittstellen. Ein serialisierter Ablauf verhindert Dateikonflikte. Test und Holdout müssen vor jeder nachträglichen Auswahl geschützt bleiben.

**Auswirkung:** A28 wurde zunächst auf `geplant` gesetzt und blieb bis zur nachfolgenden menschlichen Freigabe gesperrt. Es wurden zu diesem Zeitpunkt keine Experimente, Codeänderungen oder Projekt-/TDD-Tests gestartet; lediglich die Dokumentation wurde geprüft.

## 2026-12-12: A28 — RL Mean-Reversion & systematische Parameter-Suche

**Entscheidung:** Die neue Forschungsaufgabe wird als A28 mit zugehöriger User Story US-7 und Feature F21 geführt. Sie umfasst isolierte historische RL-/Baseline-Experimente, konfigurierbare Parameter, zeitliche Splits und Out-of-Ticker-Holdouts. `freigabe: false` bleibt gesetzt; Code-Änderungen und Experimentläufe starten erst nach ausdrücklicher Freigabe der Projektleitung.

**Begründung:** Die Anforderungen verlangen eine breite, reproduzierbare Parameterstudie, während bestehende Runs geschützt und Test-/Holdout-Daten vor Optimierung bewahrt werden müssen. Positive Rendite wird nicht garantiert oder als Voraussetzung für Erfolg angenommen.

**Auswirkung:** Aufgabe A28 wurde über Business Management angelegt und zunächst samt Index in Commit `fa17724` nach GitHub gepusht. User Story, Feature und technische Randbedingungen sind in Commit `9239506` ergänzt; der detaillierte TDD-Plan ist dokumentiert.

## 2026-12-12: A27 — Projekt-Subagenten auf gpt-6-luna umstellen

**Entscheidung:** A27 umfasst die fünf projektdefinierten Subagenten `planner`, `coder`, `reviewer`, `tester` und `documenter`. Sie sollen auf `opencode-go/gpt-6-luna` wechseln; das Hauptagent-Modell bleibt unverändert.

**Begründung:** Die Modellwahl der Subagenten steht separat in `.opencode/agents/*.md`; die Anfrage bezieht sich auf die Subagenten, nicht auf den Hauptagenten.

**Auswirkung:** A27 und F20 sind umgesetzt und A27 nach Review/Test abgeschlossen (Commit `f65d9c3`). Die Projektleitung setzte nach abgeschlossener Planung `freigabe: true`. **Nachtrag:** A27.T6 prüft den Konfigurations-Diff der sechs A27-U1-Dateien separat; die zugehörige Aufgabendokumentation in `wissen/aufgaben/` ist erwarteter Prozessnachweis und zählt nicht zum Konfigurations-Diff.

## 2026-12-12: OKF-Skill global installiert, opencode-okf-Plugin abgelehnt

**Entscheidung:** `okf-knowledge-base` wird global unter `~/.agents/skills/` installiert. Das OpenCode-Plugin `opencode-okf` (0.7.0) wird **nicht** eingeführt.

**Begründung:** `definitions/verify.sh` prüft `$HOME/.agents/skills`; der Skill lag nur unter `/content/.agents/skills` und wurde deshalb als „nicht installiert" gemeldet. Die Installation per `npx skills add inkeep/open-knowledge-skills --skill okf-knowledge-base` schließt diese Lücke. Das Plugin erzwingt Log-Überschriften exakt als `## YYYY-MM-DD` und meldet gegen die in `AGENTS.md` vorgeschriebene Form `## YYYY-MM-DD: Titel` 33 Fehlalarme; die OKF-v0.2-Spec erlaubt den Zusatz ausdrücklich. Der Nutzen (kontinuierliche Prüfung) wiegt das Rauschen nicht auf.

**Auswirkung:** Skill in allen Projekten verfügbar; `definitions/verify.sh` Abschnitt 6 grün; keine Änderung an Projektdateien außer diesem Log.

## 2026-12-12: Tooling — QMD und Graphify verbindlich in den Projektregeln

**Entscheidung:** Die installierten Werkzeuge werden verbindlich genutzt und in `AGENTS.md` geregelt: QMD (`tools/qmd_wissen.py`, Skill `qmd-wissenssuche`) für die Wissensdatenbank `wissen/`, Graphify (`graphify`, Skill `graphify`, Graph unter `graphify-out/`) für den Programmiercode, `rg` als Fallback. Der Graph wird per `tools/graphify_setup.sh` best effort und idempotent gebaut/aktualisiert (`--code-only`, `GRAPHIFY_BACKEND=none`, nur bei fehlendem Graphen); `graphify-out/` und `.qmd/` sind gitignored. `definitions/verify.sh` meldet beide Werkzeuge als optionale Abschnitte (nur `✓`/`!`).

**Begründung:** Beide Werkzeuge sind installiert, wurden aber von keiner Regel referenziert — sie wären ungenutzt geblieben. Die Regeln halten den Kontext klein (gezielt suchen statt Bäume lesen), vermeiden LLM-Kosten (Code-Graph deterministisch), und die optionalen Verify-Abschnitte machen den Zustand sichtbar, ohne ein fehlendes Werkzeug als Setup-Fehler zu werten.

**Auswirkung:** `AGENTS.md` (Abschnitte „Wissenssuche (QMD)" und „Code-Navigation (Graphify)"), `tools/graphify_setup.sh` (neu, 11 Tests), `definitions/verify.sh` (Abschnitte 8/9). Keine Änderung an Projekt-Features, Aufgaben oder Freigaben; die Wissensdatenbank bleibt inhaltlich unverändert.

## 2026-11-29: A26 (V9) — Planung abgeschlossen, V9a Hauptlauf, V9b nur als Fallback

**Entscheidung:** Der planner-Plan (10 Pakete V9.000–V9.010, 25 Testfälle, Datei-Konfliktmatrix, harte Stopps) ist übernommen. Die fünf planner-Fragen sind entschieden:
- **Q1:** **V9a** (unbedingter Block `entry_mr_ratio >= 2.67`) ist der Hauptlauf gemäß Projektleitungs-Definition. **V9b** (Konjunktion `ratio >= 2.67` **und** `entry_ko_atr < 1.75`) wird nur als vorab registrierte Fallback-Variante dokumentiert und erst nach ausdrücklicher Freigabe als eigene Aufgabe gestartet.
- **Q2:** OOT = **AAPL-only** (Vergleichbarkeit mit V8A/B/C). Ein 3-Ticker-OOT wäre nur mit neuem Training sauber.
- **Q3:** Fee-Schwelle **20 $** im Hauptlauf (AC-konform); **100 $** nur als explizite Kalibriervariante nach Freigabe.
- **Q4:** Trade-Cap **implementieren, im Preset aus** (`0`); T6 sichert die Mechanik.
- **Q5:** Feature-ID durchgängig **F19** (die frühere „F20“-Nennung war ein PM-Schreibfehler).

**Begründung (Q1):** Die Gegenprobe auf den realisierten V8B-Trades zeigt, dass der unbedingte 2,67-Block viele Gewinner entfernt (Test +1094 $, OOT +985 $), während die Konjunktion mit dünnem KO-Puffer im Test 5 Trades/4 KOs bei ≈0 $ Netto entfernt. Die Projektleitung hat V9a ausdrücklich definiert; deshalb wird die Hypothese wie beauftragt getestet, aber die Risikoschranke und die datenseitig sauberere Alternative offen dokumentiert — kein stiller Wechsel, kein Threshold-Sweep auf Test/OOT.

**Auswirkung:** Plan steht in [A26](/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md); `task_status: geplant`, `phase: 2 Planung`, `aktuell: "PM: Planung abgeschlossen, Freigabe ausstehend"`. **Keine Freigabe gesetzt** (fail-closed); Umsetzung und Test erfolgen erst nach Menschen-Freigabe durch die Projektleitung.

## 2026-11-29: A26 (V9) angenommen — Einstiegs-/Kostenfilter, noch keine Freigabe

**Entscheidung:** Die Projektleitung hat V9 als Aufgabe A26 definiert; der PM hat sie angenommen (Kennung + Titel + Datei `a26-v9-gezielte-ko-gebuehren-begrenzung.md`, US-5, F19) und die vorläufige Teststruktur V9.T1–T25 festgehalten. V9 greift auf der **Einstiegsseite** an: extreme MR-Setups (`entry_mr_ratio >= 2,67`) und zu geringe KO-Puffer (`ko_dist_atr`) werden gezielt geblockt, Übertrading/Fee-Frass über einen kostenbewussten Edge-Filter begrenzt. **Kein** breites Hebel-Downgrade guter 2,0–2,67-Setups und **kein** BE/Trail.

**Begründung:** Die V8-Reihe zeigt die Grenzen beider Eingriffe: V8A/V8C senken KO/MaxDD, kosten aber OOT-Ertrag durch breites Gating; V7C/V8B truncieren Gewinner per BE/Trail (MSFT). NVDA, GOOG und V bleiben die Verlusttreiber und clustern in volatilen, weit gedehnten MR-Setups mit geringem KO-Puffer. V9 adressiert genau diese Setups und lässt gute Einstiege unangetastet.

**Auswirkung:** `task_status: geplant`, Phase `2 Planung`; der `planner` schärft die TDD-Planung. **Umsetzung erst nach ausdrücklicher Freigabe der Projektleitung** (Feld `freigabe` bleibt ungesetzt, fail-closed) — die Projektleitung führt den Test später durch. Run-Isolation: `rl_trader/runs/v9_v6mid_1h`; bestehende Runs `v2_*` bis `v8c_*` dürfen nicht überschrieben werden.

## 2026-11-29: A25 — V8C als V8 plus nicht blockierende Diagnose, AK-T4-Korrektur und Testschärfungen

**Entscheidung (a):** V8C wird als **V8 + nicht blockierende `risk_cycle`-Diagnose** dokumentiert. Die Handelsmetriken sind konstruktionsbedingt **identisch zu V8** (`by_ticker_*` byte-gleich), weil V8 Gate und späten BE/Trail bereits vollständig enthielt. Der Befund wird im Report (§6/§7), in F18 und in den A25-Ergebnissen offen benannt und nicht als neuer Handelseffekt verkauft.

**Entscheidung (b):** Der Wortlaut von AK T4 wird von „Stopp bleibt ≥ engeres 1.0-ATR-Level" auf **≤** korrigiert. Fachlich liegt der 1.5-ATR-Stopp weiter weg vom Kurs als das engere 1.0-ATR-Level (bei Long also auf einem niedrigeren Preisniveau) und erzeugt dadurch weniger Treffer.

**Entscheidung (c):** Die vom Review als optional markierten Testschärfungen **T17, T19 und T2** werden als Qualitätsmaßnahme nachgezogen. Sie sind nicht Voraussetzung für den A25-Abschluss, wurden aber vollständig umgesetzt: T17 prüft drei getrennte Ticker-/Timeframe-Gruppen statt einer trivialen Gruppe, T19 prüft Spaltennamen statt einer festen Spaltenanzahl, und T2 belegt den Fallback-Bypass real (identische Geometrie ohne Blockschwelle → 60x-Fallback handelt; mit Blockschwelle → blockiert). Die Gesamtsuite bleibt mit **192 passed, 0 failed** grün.

**Begründung:** (a) Eine identische Handelsmetrik darf nicht als eigenständiger V8C-Effekt interpretiert werden; die ehrliche Einordnung verhindert Fehlschlüsse in Report und KB. (b) Die bisherige Formulierung war mechanisch falsch und hätte die Trail-Richtung invertiert. (c) Die drei Stellen prüfen Randfälle nur unscharf; die Schärfung erhöht die Aussagekraft, ohne den freigegebenen Stand zu blockieren.

**Auswirkung:** A25 steht auf `task_status: abgeschlossen`, `phase: 8 Abgeschlossen`, `aktuell: ""`; der Aufgabenindex führt A25 unter Abgeschlossene Aufgaben, „Offene Aufgaben" ist leer. F18 ist `umgesetzt`. Run-Zahlen: Test −1.85 % / −1483.45 $ / MaxDD 4.10 %, Val +0.85 % / +682.81 $, OOT-AAPL +6.92 % / +691.52 $. Belege: Commits `f460719`, `03dad9a`, `531f025`, `5afb032`; Report `rl_trader/reports/v8_variants_1h.md`; Figur `reports/figures/f18_v8c_net_by_ticker.png`. Push/Commit durch den PM.

## 2026-11-29: A23 Nachtests abgeschlossen

**Entscheidung:** A23 wird nach den gezielten Nachtests endgültig abgeschlossen. Die A23.T1–T22 sind als eigenständige pytest-Funktionen in `rl_trader/tests/test_v8a_risk_cycle.py` nachgewiesen (22 passed); die Gesamtsuite steht bei 192 passed, 0 failed. Stand ist mit Commit `149916e` gepusht („A23-Nachtests: V8A-Log/Eval-Kennungen, openAtEnd-Spalte, Streak-Aggregate (192 passed, 0 failed)").

**Begründung:** Die zuvor fehlende Testnachweisbarkeit war der Grund für die Wiedereröffnung. Mit T16 (V8A-Train-Log), T19 (Eval-Metrics/Log/Report-Parameter), T20 (`max_*`-Aggregation als Maximum statt Summe) und T21 (bedingte `openAtEnd`-Spalte) sind die vier offenen Befunde behoben. Das Obs-Layout 68 (V8A, `mid_mode=v6`) vs. 60 (Neutral/Legacy) ist kein Defekt, sondern erwartet und wird getrennt geprüft.

**Auswirkung:** A23 steht auf `task_status: abgeschlossen`, `phase: 8 Abgeschlossen`; der Aufgabenindex führt A23 unter Abgeschlossene Aufgaben. Die OOT-Netto-Rundung ist vereinheitlicht: Report `rl_trader/reports/v8a_v6mid_1h.md` und `eval/eval_summary.txt` weisen **376 $** aus (exakt 375.6863246157904 USD); der Report nennt die exakten OOT-Werte zusätzlich (Gross 895.6863 $ / Net 375.6863 $). Die gespeicherten Eval-Artefakte in `runs/v8a_v6mid_1h/eval/` wurden nicht überschrieben (Re-Eval-Probe nach `/tmp/opencode/v8a_verify`). Feature F16 bleibt `umgesetzt` und ist nachtestgeprüft.

## 2026-11-29: A24 V8B — Overwrite-Guard, V8B-Etikett und Paketabschluss

**Entscheidung (a):** Der Overwrite-Guard schützt die Eval-Ausgaben, nicht den Checkpoint. `checkpoint.pt` bleibt Eingabe für die Evaluation; ein zweiter Eval-Lauf auf demselben Run bricht ohne `--allow-run-overwrite` ab.

**Entscheidung (b):** Der V8B-Reportblock erscheint nur bei `variant == "v8b"`. V7B/V7C/V8-Läufe erhalten keinen V8B-Block, um keine falsche Etikettierung zu erzeugen.

**Entscheidung (c):** A24.002 wurde nachgezogen, weil die Tests trotz „abgeschlossen"-Markierung fehlten. Lehre: Ein Paketabschluss ist nur mit sichtbarem Testbeleg zulässig.

**Begründung:** (a) Die Eval-Artefakte sind das schützenswerte Ergebnis; der Checkpoint ist reproduzierbarer Input und darf gelesen werden. (b) Ein variantenunabhängiger Block würde Läufe fälschlich als V8B ausweisen und Report/KB verfälschen. (c) Die Statusmarkierung ohne laufende Tests untergräbt die Nachvollziehbarkeit; der Review hatte die Lücke aufgedeckt.

**Auswirkung:** Eval-Wiederholungen sind nur explizit möglich; Reports bleiben variantenscharf; künftige Paketabschlüsse verlangen einen dokumentierten Testlauf. Review A24.002–004 nach Fix `d2bcbcd` freigegeben; A24 abgeschlossen.

## 2026-11-29: A23 für gezielte Nachtests wieder geöffnet

**Entscheidung:** A23 wird trotz des zuvor dokumentierten Abschlusses für gezielte Nachtests wieder geöffnet. Der vorhandene Umsetzungsstand, Run `v8a_v6mid_1h` und Report bleiben als abgeschlossene Basis erhalten; A23 ist mit Status `in Umsetzung`, Phase `3 Umsetzung` und `aktuell: "coder: A23.T1–T22 als separate pytest-Datei ausformulieren"` wieder in Umsetzung und im Aufgabenindex unter Laufende Aufgaben einsortiert.

**Begründung:** Die aktuelle Suite hat zwar 127 bestandene Tests, die ausdrücklich spezifizierten A23.T1–T22 sind jedoch nicht als eigenständige pytest-Funktionen nachweisbar. Außerdem nutzt der V8A-Run wegen `mid_mode=v6` `obs_dim=68`, während das Neutral-/Legacy-Layout 60 hat. Für eine belastbare Verifikation müssen beide Layouts explizit getrennt getestet werden. Das exakte OOT-Netto beträgt 375.6863246157904 USD; Report (375) und `eval_summary` (376) weichen durch Rundung voneinander ab.

**Umfang:** Nachtests in einer separaten neuen Testdatei, ohne gemeinsame Produktionsdateien parallel zur laufenden A24.003-Umsetzung zu ändern. Run und abgeschlossene Ergebnisse bleiben unverändert; A23 ist wieder als laufende Aufgabe geführt.

**Nächster Schritt:** A23.T1–T22 als eigenständige pytest-Funktionen in der neuen Testdatei umsetzen und ausführen, das 68er V8A-Layout getrennt vom 60er Neutral-/Legacy-Layout prüfen sowie die OOT-Netto-Rundung vor der finalen Meldung vereinheitlichen.

## 2026-11-29: A21 Pflicht-Dokumentation Text + Bild & Wirkungsanalyse abgeschlossen

**Entscheidung:** A21 (Pflicht-Dokumentation Text + Bild & Wirkungsanalyse) abgeschlossen. Zentraler Abschlussbericht `rl_trader/reports/abschlussbericht.md` mit je Experiment genau vier Bausteinen (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung), Index aller Experimente und Caption-Metadaten (`Run:`/`Split:`/`Skript:`). Generator `rl_trader/generate_experiment_charts.py` (21 Chart-Specs, matplotlib `Agg`, deterministische PNGs) in `rl_trader/reports/figures/`. Parser `parse_experiment_sections` und Validator `validate_report` (0 Fehler). Tests: `test_generate_experiment_charts.py` 11 passed; Gesamtsuite rl_trader 127 passed. Runs/Prepared-Data/eval_3ways bleiben read-only (Generator ist rein lesend). Datenlücken für frühe Experimente (F2/F6) als Lücke ausgewiesen (keine erfundenen Zahlen). A21.008 (Doku/KB/Push/Telegram) abgeschlossen; Telegram-Konfiguration (`config.json`) fehlt → Meldung im Chat dokumentiert.

**Begründung:** Die Pflicht-Dokumentation soll jeden Eingriff/Parameter mit Wirkung auf PnL, Drawdown, KOs/Exits und Splits nachvollziehbar machen und Grenzen der Aussage (kleine Stichproben, Regime-/Pfad-Effekte, fehlende Splits) explizit benennen. Die Vier-Baustein-Struktur und Caption-Metadaten sichern Reproduzierbarkeit; deterministische Figuren vermeiden Drift; read-only Runs schützen bestehende Artefakte. Fehlende Datenquellen werden als Lücke ausgewiesen (analog A19), statt Zahlen zu erfinden.

**Auswirkung:** Feature `f14` auf umgesetzt; Aufgabe A21 abgeschlossen. Neue Standbasis für künftige Läufe (A20/A22) und Nachdokumentationen; Generator bleibt erweiterbar. Push nach GitHub erfolgt; Telegram-Meldung mangels `config.json` nicht gesendet (im Chat dokumentiert).

## 2026-11-29: A16 V7A Isolationsergebnis

**Entscheidung:** V7A als isolierte Aufgabe (A16) auf Basis von v6_mid_base ausgeführt
(Run `v7a_v6mid_1h`, 100 Iter, Seed 42). Ergebnis: Test -1.10 % (Net -878 $),
OOT-AAPL +13.90 % (Net +1390 $, MaxDD 6.49 %), KOs 23/70 Test (32.9 %) /
15/38 OOT (39.5 %), lev_gated 55 Test (78.6 %) / 26 OOT (68.4 %),
lev_blocked 0, BE-Stops 0. NVDA bleibt schwächster Ticker (Test Net -675 $,
KO-Rate 70.0 %). Lev-Gate aktiv, Fallback 60→30 greift (kein Trade blockiert).

**Begründung:** Isolierte Verifikation bestätigt, dass das Hebel-/Regime-Gate
MaxDD (Test 5.10 %, OOT 6.49 %) und KO-Rate (Test 32.9 %, OOT 39.5 %)
gegenüber v6_mid_base senkt und den Testsplit leicht verbessert (-1.10 % vs.
-2.02 %). Der OOT-AAPL-Ertrag (+13.90 %) liegt über der A15-v7a-Aggregat-
Auswertung (+7.67 %, Net 2300 $, 3 Ticker) auf AAPL-Basis. NVDA profitiert
nicht — 9/10 Trades auf 60x, 7 KOs auf 60x; Regime-/Volatilitätsanalyse
(ATR-Perzentil) für NVDA empfohlen. lev_blocked=0 zeigt, dass der Fallback
60→30 immer greift (kein Trade vollständig blockiert).

**Auswirkung:** Report `rl_trader/reports/v7_variants_1h.md` Abschnitt 9 aktualisiert;
Features `f13` Stand aktualisiert; Task A16 auf abgeschlossen. Push + Telegram
nach Abschluss (PM).

## 2026-11-29: A17 V7B isoliert verifiziert (Break-Even-/Trailing-Schutz)

**Entscheidung:** V7B als isolierte Aufgabe (A17) auf Basis von v6_mid_base ausgeführt
(Run `v7b_v6mid_1h`, 100 Iter, Seed 42). Ergebnis: Test +0.16 % (Net +127 $),
OOT-AAPL +25.59 % (Net +2559 $, MaxDD 6.41 %), BE-Stops 10/33 OOT (30.3 %),
BE-Arming 16/33. NVDA/V bleiben schwach (Test Net -727 $ / -494 $, KO-Raten
58.3 % / 44.4 %). Lev-Gate inaktiv wie konfiguriert.

**Begründung:** Isolierte Verifikation bestätigt, dass der Break-Even-/Trail-Schutz
den Testsplit ins Plus dreht und den OOT-AAPL-Ertrag bei niedrigerem MaxDD hält,
ohne Hebel-Gate. NVDA/V profitieren nicht — Regime-Analyse (ATR-Perzentil)
empfohlen, analog V7A.

**Auswirkung:** Report `rl_trader/reports/v7_variants_1h.md` Abschnitt 8 aktualisiert;
Features `f13` Stand aktualisiert; Task A17 auf abgeschlossen. Push + Telegram
nach Abschluss.

## 2026-11-28: Neue Mean-Reversion-Mitte (Einstieg→Gegenextrem, Fenster der letzten zwei SMA-Crosses)

**Entscheidung:** Die bisherige bewegte Mitte (`SeriesData.mid` = rollierender Mittelwert) wird für V6 durch eine beim Einstieg fixierte Mitte ersetzt: rückwärts in das Zeitfenster der letzten zwei SMA-Schnittpunkte (`cross[-2]`..`cross[-1]`), bei Hoch-/oberem Extremum das Tief (Low) suchen, bei Tief-/unterem Extremum das Hoch (High); Ziel-Mitte = halber Abstand zwischen Einstieg und Gegenextrem. Die Legacy-Mitte bleibt im `legacy`-Modus unangetastet (D4).

**Begründung:** Die bewegte Mitte wandert mit dem Preis und ist kein stabiles Ziel. Die Einstieg-zu-Gegenextrem-Mitte ist kausal, fixiert und richtungsabhängig; sie nutzt bereits vorhandene Cross-Indizes ohne neue Indikatorik.

**Auswirkung:** Neues Modul `rl_trader/mid_targets.py`; Env-Erweiterung (Obs +8 im V6-Modus, fixiertes Ziel, `mid_target`-Exit, Ratio-Shaping); drei RL-Varianten (v6_mid_base/ratio/sizing). OOT-Ergebnis verbessert (+6.80 % → +11.93 %, Net 2039 $ → 3579 $), aber höhere KO-Rate (80x) und negativer Testsplit. Defaults D1–D6 im Plan dokumentiert.

## 2026-11-28: KO-/Hebel-Disziplin (A14) — Hebel-Deckelung vs. dynamisches KO-Management

**Entscheidung:** Reine Hebel-Deckelung (60x/30x) löst das Ertrag-vs-Sicherheit-Dilemma nicht: 60x senkt MaxDD leicht (12.18→10.14 %) aber Netto sinkt (3579→2809 $); 30x senkt KOs drastisch (45.4→11.5 %) aber OOT wird negativ (-2.25 %). Empfehlung: dynamisches KO-Management (Hebel nur bei ausreichendem KO-Puffer in ATR) statt starrer Deckelung, plus separate Regime-Analyse für den Testsplit.

**Begründung:** Diagnose zeigt, dass alle Trades 80x nutzen (certPref 80x:100 %). Der 80x-Hebel ist für den hohen OOT-Ertrag nötig, verursacht aber die hohen KOs. Eine reine Hebel-Deckelung opfert Ertrag für Sicherheit oder umgekehrt.

**Auswirkung:** Zwei neue Varianten (v6_mid_ko_cap, v6_mid_safe_lev) unter `rl_trader/runs/`. Report `rl_trader/reports/v6_mid_ko_1h.md`. Nächster Schritt: dynamisches KO-Management und Regime-Filter für Testsplit.

## 2026-11-28: A15 V7-Varianten — Gate vs. Break-Even/Trail vs. Kombination

**Entscheidung:** Drei Varianten auf Basis von v6_mid_base implementiert und durchgetestet. V7b (Break-Even/Trail) ist die beste V7-Variante: Test +0.49 % (erstmals positiv), OOT +10.44 % (Net 3131 $), MaxDD 10.58 %, KOs 43.4 %, BE-Stops 23.6 %. V7a/V7c (Gate) senken MaxDD (8.56 %) und KOs (40.9 %), aber OOT-Return sinkt (+7.67 %, Net 2300 $). Keine Variante übertrifft v6_mid_base auf OOT-Netto (+11.93 % / 3579 $).

**Begründung:** Der Break-Even/Trail-Schutz (V7b) schützt angelaufene Gewinne und dreht den Testsplit ins Plus, ohne den OOT-Ertrag stark zu opfern. Das ATR-/Regime-Gate (V7a) ist zu restriktiv und blockiert profitable 80x-Setups.

**Auswirkung:** V7b als Basis für weitere Iterationen; Gate-Schwellen neu kalibrieren (weniger restriktiv); NVDA-spezifische Regime-Analyse; Testsplit-Diagnose für V und GOOG. Report `rl_trader/reports/v7_variants_1h.md`.

## 2026-11-29: A18 V7C kombinierter Lauf — Gate + Break-Even/Trail (3 OOT-Ticker)

**Entscheidung:** V7C isoliert auf Basis von v6_mid_base mit `lev_gate=True` + `be_trail=True` und `--oot-tickers AAPL,NVDA,MSFT` ausgeführt (Run `v7c_v6mid_1h`, 100 Iter, Seed 42). Ergebnis: Test -0.99 % (Net -596 $), OOT (3 Ticker) +6.03 % (Net +1809 $, MaxDD 8.32 %), KOs 62/147 (42.2 %), BE-Stops 32/147 (21.8 %), Lev-Gated 114/147 (77.6 %). Beide Mechanismen sind im Checkpoint/Eval nachweislich aktiv (`lev_gate=True`, `be_trail=True`); die A15-Report-Zahlen (V7C exakt auf V7A-Niveau, 43 BE-Stops) waren stale/inkonsistent und werden durch den A18-Lauf ersetzt.

**Begründung:** Die Diagnose (Checkpoint-Flags, Env-Zähler, per-Ticker-Auswertung) zeigt, dass die Kombination nicht additiv wirkt: BE/Trail trunciert MSFT-Gewinner (Net +820 $ vs. V7A +2141 $) und senkt die KOs nicht (42.2 % vs. 36.5 %), weil viele KOs vor dem BE-Arming (vor 50 % Fortschritt) fallen. Der Gate-Mechanismus dominiert weiterhin das Profil.

**Auswirkung:** Report `rl_trader/reports/v7_variants_1h.md` Abschnitt 9 (V7C A18 + Diagnose + Vergleich). Empfehlung: Gate beibehalten, BE/Trail neu kalibrieren (Trigger 0.6–0.7, Trail 1.5 ATR) oder BE nur auf 80x-Trades; NVDA/V-Regime separat analysieren. Tests 101 passed (A18.T1–A18.T12).

## 2026-11-29: A19 Regime- & ATR-Analyse NVDA/V abgeschlossen

**Entscheidung:** Regime-/ATR-Analyse auf Basis von `v7b_v6mid_1h` (Val/Test) durchgeführt und dokumentiert. NVDA (Test Net -727 $, KO-Rate 58,3 %) und V (Test Net -494 $, KO-Rate 44,4 %) konzentrieren KOs in High-Vol-Regimen (ATR-Perzentil 0,64/0,70 vs. Non-KO 0,41/0,50). Regime-Befunde als Risiko-Linse (nicht Timing-Signal) mit 4 Schwellen-Hypothesen für V7A (`gate_max_atr_pct` 0,80→0,60, `gate_min_ko_atr` 1,0→1,5, `gate_max_dist_atr` 3,0→2,5), V7B (`be_trigger_progress` 0,50→0,33, `trail_atr` 1,0→0,75, `be_fee_cover_usd` 20→30) und V7C (Kombination + ticker-spezifische Filter: NVDA Hebelcap 60x bei atr_pct>0,6; V Shorts blockieren bei d80>5). Implementierung als lesendes Skript `rl_trader/analyze_regime_atr.py` (15 Tests) plus Detailreport `rl_trader/reports/v7_regime_atr_nvda_v.md`; Report Abschnitt 10.

**Begründung:** High-ATR/erratische Regime korrelieren mit KO-Ereignissen trotz ausreichendem KO-Puffer (≥1 ATR) — schnelle adverse Bewegungen. NVDA läuft durchgehend 80x ohne Gate, V überwiegend Short in Aufwärtstrends. Regime-Labels beschreiben Risiko, keine Trading-Signale.

**Auswirkung:** Grundlage für nächste Variantenläufe (V7A neu kalibriert, V7B schnellerer BE/Trail, V7C kombiniert). Bestehende Runs unverändert. Artefakte: `rl_trader/reports/v7_variants_1h.md` §10, `rl_trader/reports/v7_regime_atr_nvda_v.md`.

## 2026-11-29: A23 V8A MR-/KO-Gate + Risiko-/Zyklus-Diagnose abgeschlossen

**Entscheidung:** V8A isoliert auf Basis von v6_mid_base mit `lev_gate=True`, `risk_cycle=True`, `gate_max_mr_ratio=2.0`, `gate_block_mr_ratio=2.67`, `be_trail=False` ausgeführt (Run `v8a_v6mid_1h`, 100 Iter, Seed 42). Neue Risiko-/Zyklus-Diagnose (`consec_loss_streak`, `consec_ko_streak`, `bars_since_peak`, `max_*`, `current_drawdown`, `closed_trade_count`/`open_at_end_count`, Entry-Snapshot) in `env.py` ergänzt; Env-Parameter `risk_cycle` (Default False) steuert nur Diagnose, keine Obs-/Reward-/Aktions-Änderung (Legacy-Bit-Identität gewahrt). Eval-Aggregate und Report-Block erweitert. Ergebnis: Val Return +1.85 % / Net 1478 $, Test -1.97 % / Net -1577 $, OOT (AAPL) +3.76 % / Net 375 $.

**Begründung:** Diagnose soll KO-/Verlustserien und Drawdown-Zyklen sichtbar machen, ohne die Policy zu verändern (keine starre Halt-Blockade). V8A isoliert Gate + Diagnose, BE/Trail bleibt für V8B/V8C.

**Auswirkung:** Report `rl_trader/reports/v8a_v6mid_1h.md`, KB `wissen/features/f16-...md` auf umgesetzt, A23 abgeschlossen.

## 2026-12-12: A30 KO-Dauer — reine Preisbarriere je Kerze über alle Zeitrahmen

**Entscheidung:** Neues deskriptives Experiment A30 (F23/US-9): Für Hebel 20/30/40/50 wird an jeder Kerze hypothetisch zum Open eingestiegen (Long und Short getrennt) und die Zeit bis zum ersten Bruch einer reinen Preisbarriere (Abstand 1/Hebel) gemessen — in Kerzen und Minuten, auf allen 27 CSV-Rohdateien (9 Ticker × 5Min/15Min/1Hour). KO-Auslösung: Long `Low ≤ Einstieg × (1 − 1/Hebel)`, Short `High ≥ Einstieg × (1 + 1/Hebel)`, ab der Einstiegskerze; keine Gebühren/Spread/SL/TP/BE/Zertifikatslogik. Auswertung als Verteilung (Median/Mittel/p10/p25/p75/p90, Anteile KO nach ≤1/5/20/60 Kerzen) plus Kaplan-Meier-Überlebenskurve; Einstiege ohne KO bis zum Datenende werden zensiert behandelt. Ablage isoliert unter `rl_trader/experiments/<datum>_a30_ko001/`; `env.py`/`train_rl.py`/`eval_rl.py` bleiben unverändert.

**Begründung:** Die KO-Distanz je Hebel (5 %/3,33 %/2,5 %/2 %) allein sagt nicht, wie schnell sie im 5Min-Rauschen vs. 1Hour-Rahmen durchlaufen wird. Hypothetische Einstiege an jeder Kerze liefern die volle Verteilung (statt weniger Strategie-Trades) und machen Hebel × Zeitrahmen direkt vergleichbar; die reine Barriere isoliert den Preiseffekt von Gebühren- und Env-Logik.

**Auswirkung:** Grundlage für realistische Hebel-/Haltedauer-Einschätzung in A26/A28/A29-Folgeentscheidungen. Umsetzung erst nach `freigabe: true` durch die Projektleitung (Menschen-Kanal); Planung durch `planner` mit TDD-Testfällen (Barriereformeln, Einstiegskerze, Zensur, Perzentile, Kaplan-Meier, Monotonie-Check, 27-Datei-Inventur).

## 2026-12-20: A36 Standalone-Volatilitäts-/Orchestrator-/Hybrid-News-Pipeline angelegt

**Entscheidung:** A36 wird als strikt entkoppelte Pipeline unter `vol_pipeline_standalone/` angelegt (AP1–AP4); AP5 (eigene RL-/Ablation) sowie alte Artefakte/Options-IV-Journal sind ausdrücklich out of scope. Verbindliche Defaults aus der Grillrunde übernommen: 27 Raw- und 27 ML4T-Dateien inkl. `5Min` mit 18 `feat_*`-Spalten; Rohdaten-Zeitstempel naiv UTC; Core-Drift per SHA-256 vor/nach statt `git diff` gegen `HEAD` (Bestand `M rl_trader/env.py`); kein Overwrite-Override; SEC EDGAR 8-K Item 2.02 als freie Standard-Event-Quelle, Alpha Vantage nur optionaler Premium-Adapter (Exit 21), `session_proxy` Mo–Fr 09:30–16:00 America/New_York; Circuit Breaker `Normal <5 %`, `Caution 5–12 % linear`, `Halt >=12 %` (ohne `caution_max_dd_pct` im Schema).

**Begründung:** Recherche 2026-12-20 (Doku + Live-MCP + DuckDuckGo/Moli + Repo-Prüfung) ergab: Alpha-Vantage-Free-Tier 25 Requests/Tag und 1/s; `NEWS_SENTIMENT`/`EARNINGS` sind Premium-Endpoints, `EARNINGS_CALENDAR` frei aber nur kommende Termine; `tickers`-Batching bedeutet „simultaneously mention“; SEC-EDGAR-Submissions-API ist frei und liefert historische 8-K-2.02-Zeitpunkte; im Repo liegen 27 Raw-/27 ML4T-Dateien inkl. 5Min und `rl_trader/env.py` ist bereits uncommittet geändert. Aufgabe ist ohne `freigabe: true` angelegt (fail-closed).

**Auswirkung:** Aufgaben-Datei `wissen/aufgaben/a36-standalone-vol-pipeline.md`, Index-Eintrag unter Offene Aufgaben; Umsetzung erst nach Planung und menschlicher Freigabe.

## 2026-12-20: Thesis-Roadmap A37–A40 beschlossen (freie Datenquellen, QuantLib in A39)

**Entscheidung:** Die Prüfung der Smolinski-These wird als Roadmap A37–A40 an A36 angehängt (A36 liefert nur die entkoppelte Infrastruktur). Daten ausschließlich aus freien Quellen: **DoltHub `post-no-preference/options` als primäre historische EOD-Optionsquelle** (täglich ab 2019-02-09, Bid/Ask/IV/Greeks/expired Contracts, kein OI/Volumen/Intraday, öffentliche SQL-API ohne Key; Provenienz/Lizenz/Qualität im Gate prüfen), **Alpaca Basic/Indicative ab Feb 2024** als Intraday-/Validierungsergänzung (5-Min-Bars/Quotes/Greeks; kein OPRA; 200 Calls/min), Yahoo Finance/`yfinance` für Multi-Jahres-OHLCV, SEC EDGAR 8-K Item 2.02 für Earnings-Events, CBOE nur VIX/Volumen (keine Chains), Alpha Vantage nur freie Endpoints; OptionsDX/Kaggle nur optional. Vorschlag Zeitraum/Universum: primäre EOD-Options-Simulation 2021-01-01–2026-11-04 mit Splits Explore 2021–2024 / Validierung 2025 / Test 2026-01–2026-11; Alpaca-Intraday ab 2024-02 als Gegenprobe; Earnings-Aktien `AAPL, AMZN, GOOG, JNJ, JPM, MSFT, NVDA, V`, Markt-Referenzen `SPY, QQQ` (`DIA` nur ETF-Referenz), OOT `AAPL, AMZN`. Strategien: S1 Pre-Earnings IV-Ramp (Long Straddle/Strangle/Debit Vertical, Exit T-1/T-2, IV-Zeit-Stopp 3–5 Tage), S2 Post-Earnings IV-Crush (Credit Vertical/Iron Condor, Short Straddle/Strangle nur mit `<1 %`-Stressnachweis, Underlying-Stopp). `QuantLib==1.44.1` (BSD-3, cp39-abi3-manylinux-Wheel, Python 3.13) wird nur in der Thesis-Linie (A39, optional A38) als Abhängigkeit gepinnt, nicht in A36. Reddit-Thread (`1rucjoq`) bestätigt: realistische Options-Backtests brauchen echte Quotes/Spreads/IV-Verschiebungen; Flat-IV-BS und Mid-Fills sind zu optimistisch; Alpaca Indicative ist eine indikative Annäherung, kein OPRA. David-Arias-/QVeris-Recherche: DoltHub-Options als Community-Mirror entdeckt; CBOE free = VIX/Volumen, nicht Chains; NSE Indien nicht relevant; Survivorship-/Lizenz-/Provenienz-Checks in A37.

**Begründung:** Ohne Options-/IV-Daten ist Element 1 der These nicht historisch prüfbar; `NEWS_SENTIMENT`/`HISTORICAL_OPTIONS` bei Alpha Vantage sind Premium. Yahoo liefert live aktuelle Optionsketten mit IV/Bid/Ask, aber keine Historie; daher Proxy + Forward-Snapshot-Sammlung und ehrliches Machbarkeits-Gate. QuantLib liefert Pricing/Greeks/IV-Inversion/Stress-Repricing für A39.

**Auswirkung:** A36 um Thesis-Roadmap-Abschnitt ergänzt; A37–A40 als eigene Aufgaben unter `wissen/aufgaben/` angelegt; Index/Doku-Einträge vorbereitet (Commit durch fremde Datei-Sperren blockiert, bis A35/A26 freigeben oder Menschen-Kanal bestätigt).

## 2026-12-13: A34 QMD-Metadata-Frontmatter repariert — T34.04-Auslegung ohne qmd.metadata-Scope

**Entscheidung:** Nur die 8 betroffenen `title:`-/`description:`-Zeilen werden single-quotiert (f23 `description:`, 7 US-Dateien `title:`) — kein `qmd.metadata`-Block, keine Scope-Erweiterung; die T34.04-Auslegung ohne `qmd.metadata`-Scope ist von der Projektleitung bestätigt.

**Begründung:** QMD filtert nur `qmd.metadata`-Keys (sammlungsweit 0 nicht-leere `metadata_json`, `document_metadata_values=0`); das Top-Level-`title:` ist kein Filterkey, daher ist ein positives `title`-eq-Beispiel ohne Scope-Erweiterung nicht erfüllbar. Der Kernzweck — die 8 Dateien werden nicht mehr von `--filter`-Suchen ausgeschlossen — ist durch `extraction_error=0` plus die `exists:false`-Probe belegt.

**Auswirkung:** 8 Dateien repariert (YAML-Fehler 8→0), `qmd status` meldet 0 Metadata-Fehler; A34 ist zur Abnahme vorgelegt (Commit/Push durch PM, Abnahme durch die Projektleitung ausstehend).
