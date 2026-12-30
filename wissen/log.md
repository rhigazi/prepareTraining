## 2026-12-30: A49 umgesetzt — Multi-Timeframe-Einstiegsbestätigung (1Hour→15Min/5Min): Relevanz-Punktwert leicht über Basis, aber kein kausaler Netto-Vorteil, kein neues Paket

- **Umsetzung (coder):** Isolierte neue Mappe `rl_trader/experiments/20261230_a49_marktstruktur_einstieg006/` (`einstieg.py`, `a49_experiment.py`, `run_a49.py`, `config.json`, `README.md`, `source_manifest.json`, `results/run001/`, `results/reports/a49_marktstruktur_einstieg_report.md`). 33 CSVs geladen (22 LTF-Serien 15Min/5Min, 1Hour als HTF); SMA5/SMA10-Segmente/Struktur identisch zur validierten A48-Logik; HTF-SMA38/80-Trend kausal nur mit abgeschlossenem 1Hour-Bar (Bar-Start + 1 h ≤ LTF-Close) gemappt (44.000/44.000 Bars; Lücken: letzter abgeschlossener Zustand bleibt); Long = HTF up + LTF `switch_up` aus vorherigem bearish, Short = HTF down + `switch_down` aus bullish, kein Einstieg gegen HTF-Trend und keiner aus initialer Struktur; Exit-Gitter 16 Kombinationen (LTF-Switch, HTF-Wechsel, ATR-Stop 2×, Max-Haltedauer 50) nur auf Validation; 5+1 bps pro Positionswechsel; Splits 70/15/15 + OOT AAPL; Test/OOT einmalig; Baselines Buy & Hold, Flat, SMA38/80 same TF/HTF, Struktur allein, A48-Kombination (reine Signalregeln ohne ATR-/Zeit-Stops); Relevanzstatistik (H=6, Tie-PR-AUC, Wilson-KI, bull/bär), Negativkontrolle (HTF-/Struktur-Labels geshuffelt/verschoben, Seeds 42/43/44), ehrliches Urteil; A45–A48 und RHCharting v2.0.0 unverändert.
- **Befunde (ehrlich):** Val gewählt `exit_structure_opposite=False`, `exit_htf_change=False`, `max_hold_bars=None`, `atr_stop_mult=2.0` (Val +0,913 %, 39 Trades, Ø MaxDD 1,90 %). Relevanz MTF H=6: n=447, Trefferquote 34,00 % (95%-KI 29,77–38,52 %) vs. Basis 30,34 %, Lift 1,121, PR-AUC 0,301 (bull n=207 29,47 %/Lift 0,976, bear n=240 37,92 %/Lift 1,245; 15Min 31,72 %/Lift 1,082, 5Min 36,36 %/Lift 1,157); Same-Timeframe-Kontrolle n=391 29,67 %/Lift 0,979; Struktur allein 34,20 %/Lift 1,128; SMA-Cross same TF 24,95 %/Lift 0,823; HTF-Trendwechsel 29,03 %/Lift 0,957. 95%-KI schließt die Basisrate ein. Backtest netto 5+1 bps: MTF Val +0,913 % (Ø 1,9 Trades, Treffer 25,64 %, PF 1,89)/Test −0,412 % (2,2, 17,78 %, PF 0,59)/OOT −5,275 % (11,5, 4,35 %, PF 0,19); je Timeframe 15Min +2,638 %/−0,941 %/−9,778 %, 5Min −0,812 %/+0,117 %/−0,772 %; Same-TF-Kontrolle +0,114 %/+0,332 %/−5,514 %; Buy & Hold +1,479 %/+3,176 %/−1,003 %; Flat 0/0/0; SMA same TF +2,636 %/−0,261 %/+1,415 %; SMA HTF −4,202 %/−1,264 %/−7,424 %; Struktur allein +2,596 %/+0,636 %/−5,587 %; A48-Kombination +2,657 %/+0,196 %/−2,025 %. Negativkontrolle `ok=False` über alle vier Splits nur wegen `train` (Buy & Hold dort −5,83 %, geshuffelte HTF-/Struktur-Labels +1,18 %/+0,49 % schlagen die Baseline; saubere MTF −0,52 %); val/test/oot jeweils ok. Urteil: Hypothese **teilweise/nicht bestätigt** (Relevanz-Punktwert über Basis, KI schließt Basis ein; kein kausaler Netto-Vorteil über Val/Test/OOT und nicht durchgängig besser als Buy & Hold/Baselines); **kein neues RHCharting-Paket**, v2.0.0 unverändert.
- **Status:** A49 `task_status: zur Abnahme`, `phase: 7`; 10 fokussierte A49-Tests + 10 A48-Nachbartests = 20 passed; OKF (F38, features.md, Log, Entscheidungslog, Index, Aufgabe) aktualisiert; Tagesplan nicht editiert (Master-Hoheit).

## 2026-12-30: A49 angenommen, freigegeben und beauftragt — Marktstruktur als Einstiegsbestätigung im übergeordneten Trend

- **Annahme/Freigabe (Projektleitung, Chat):** Projektleitung bestätigte die präzisierte Hypothese („Ich sehe es nicht als frühindikator, sondern als eine Möglichkeit zu erkennen wann ein Trend in eine andere Richtung umschlägt, und ob man ihn in Kombination mit einem übergeordneten Trend handeln kann also quasi den Einstieg zu bestätigen“) und freigab A49 („ja bitte A49 Session ist angelegt“, „freigegeben“) → `freigabe: true` eingetragen und protokolliert.
- **Aufgabe:** Neue Datei `wissen/aufgaben/a49-marktstruktur-einstiegsbestaetigung-higher-timeframe.md`; Hypothese: Struktur aus SMA5/SMA10-Segmenten (HH/HL/LH/LL) bestätigt Einstiege im übergeordneten Trend (SMA38/SMA80); Hauptfokus Multi-Timeframe 1Hour→15Min/5Min plus Same-Timeframe-Kontrolle; Long bei HTF up + LTF `switch_up` aus bearish (Pullback-Ende), Short symmetrisch; Exit-Gitter (LTF-Switch, HTF-Cross, ATR-Stop, Max-Haltedauer), Auswahl nur Validation; kausaler Backtest 5+1 bps; Splits 70/15/15 + OOT AAPL; Negativkontrolle; Vergleich mit Buy & Hold, SMA allein, Struktur allein, A48-Kombination; ggf. RHCharting-Paket, sonst negativ und Bestand unverändert. A48 bleibt als Historie stehen.
- **Beauftragung:** Session `ses_d39faf246ffd4UI2wPnfB7H1kb` (Titel „A49“) registriert, Aufgabe geclaimt und per Startprompt beauftragt; Tagesplan-Schritte 12 (erledigt) und 13 (Abnahme offen) ergänzt; keine Änderung an A45–A48/RHCharting v2.0.0.

## 2026-12-30: A48 korrigierte Methode — Review PASS mit Hinweisen, Hinweise abgearbeitet, negatives Urteil, zur Abnahme

- **Review:** Unabhängiger Reviewer **PASS mit Hinweisen, keine Muss-Befunde** (4 SMAs 5/10/38/80, SMA5/SMA10-Segmente, Bestätigung am nächsten Cross, kausal/leak-frei, HH/HL/LH/LL, Richtung SMA38/80, Splits/Backtest/Kosten korrekt, frischer Checkout 10 passed).
- **Hinweise abgearbeitet (Commit `51ba27b`):** „Struktur führt/früher Indikator“-Aussage gestrichen (Asymmetrie der Abstandsmetrik: Bars bis zum nächsten gleichgerichteten Gegenereignis, nicht vorzeichenbehaftet, max 50 Bars); bull/bär-Relevanz (Treffer/Basis/Lift/PR-AUC) im Report; Profit-Faktor in Report/`comparison.csv`; `config.json` als Snapshot dokumentiert; ATR aus Gesamtserie; Negativkontrolle inkl. `train`; Pseudo-Cross 0→±1 behoben; Bestandshash inkl. `turning_point_baseline_opt`; Grenzfalltests; PR-AUC-Limitation (binärer Score/Seriengewichtung).
- **Ergebnis (ehrlich):** Konkordanz 70,76 % (15Min 70,91/1Hour 70,66/5Min 70,72), Widerspruch 29,24 %; Relevanz H=6 Kombination n=574, Treffer 30,66 % (KI 27,03–34,55) vs. Basis 31,76 %, Lift 0,965 (bull 1,061, bear 0,849); Struktur allein Lift 1,076, SMA 0,858, Ex-post 1,420. Backtest 5+1 bps: Kombination Val +1,871 %/Test −1,006 %/OOT −5,267 % (PF 2,90/1,34/0,84); Struktur +1,742/−0,704/+0,248 %; SMA +1,869/−1,251/−9,856 %; Buy & Hold +0,097/+1,905/+11,969 %; Negativkontrolle ok (alle vier Splits). Urteil: als Methode höchstens teilweise (hohe Konkordanz, Struktur-Lift leicht >1, aber Kombination <1), **nicht netto gewinnbringend über alle Splits, kein neues RHCharting-Paket** (v2.0.0 unverändert). Fokussierte Tests selbst: **47 passed**.
- **Status:** A48 `task_status: zur Abnahme`, `phase: 7`; Tagesplan-Schritt 9 erledigt, Schritt 10 (alter Lauf) entfällt, Schritt 11 (Abnahme) offen; Commits `e3ed049`, `51ba27b` + Master-Commit gepusht; Telegram-Fertigmeldung.

## 2026-12-30: A48 Methoden-Korrektur durch Projektleitung — Neustart mit SMA5/SMA10-Segmenten + SMA38/80

- **Korrektur (Projektleitung, Chat):** A48 hatte Highs/Lows als Fenster-Extrema (`k` Bars links/rechts) berechnet – das war nicht die gemeinte Regel. Verbindlich bestätigt („richtig genau so“): 4 SMAs (5/10/38/80 auf Close); Segmente zwischen SMA5/SMA10-Crossovers; bei SMA5 > SMA10 ist das höchste High im Segment das lokale High, bei SMA5 < SMA10 das tiefste Low; Bestätigung erst am nächsten SMA5/SMA10-Cross; benachbarte Highs/Lows ergeben HH/HL/LH/LL; Richtung bestimmt SMA38/SMA80 (SMA38 > SMA80 = up, < = down).
- **Auswirkung:** A48 zurück auf `task_status: in Arbeit`, `phase: 1`; Abnahme zurückgestellt. Alter Lauf `rl_trader/experiments/20261230_a48_marktstruktur_sma004/` ist als falsche Methode überholt; Neuberechnung in neuer isolierter Mappe `..._sma005/`, A45–A47/RHCharting v2.0.0 unverändert. Aufgabe, Index, Tagesplan (Schritt 9 neu, Schritt 10 zurückgestellt, Schritt 11 Abnahme) aktualisiert; A48-Session erneut beauftragt.

## 2026-12-30: A48 Master-Abschluss — Review PASS mit Hinweisen, negatives Urteil bestätigt, zur Abnahme

- **Review:** Unabhängiger Reviewer zunächst **FAIL** (3 Muss-Befunde: M1 Trade-Renditen/Trefferquote/PF ab Trade 2 durch falsches `equity_before_entry`; M2 PR-AUC zerreißt Ties/reihenfolgeabhängig; M3 gitignorierte `config.json` vs. Manifest/T48.09) → Nacharbeit durch A48-Session in Commits `5939388` + `db97472` (M1 Einzel-Trade-Renditen + Mehrfach-Trade-Regressionstest, M2 Tie-Gruppen-PR-AUC, M3 config getrackt/Manifest eingebunden; zusätzlich OOT-Negativkontrolle, Ticker-/Timeframe-Tabellen, `valid_future`, Rohzähler, Split-Guard, Export-Kriterium, Wortlaut). Nachreview: **PASS mit Hinweisen, kein Blocker**.
- **Tests:** Fokussierte Suite selbst ausgeführt: **47 passed** (A48 sowie Nachbartests A46/A47). Lauf/Report/OKF-Zahlen neu erzeugt und konsistent.
- **Urteil unverändert:** (a) Methode nicht belastbar bestätigt (Konkordanz 58,05 %, Relevanz Lift 0,851 unter Basisrate 31,83 %), (b) kausal kein Netto-Vorteil über Val/Test/OOT (Kombination +1,571 %/−2,148 %/−7,764 % vs. Buy & Hold +0,097/+1,905/+11,969 %), Negativkontrolle ok, **kein neues RHCharting-Paket** (v2.0.0 unverändert). `task_status: zur Abnahme`; Tagesplan-Schritt 10 (Abnahme A48) offen; Commit/Push durch Master.

## 2026-12-30: A48 Methoden-Korrektur umgesetzt — SMA5/SMA10-Segmente + SMA(38/80): Konkordanz hoch, aber kein kausaler Netto-Vorteil

- **Umsetzung (coder):** Neue isolierte Mappe `rl_trader/experiments/20261230_a48_marktstruktur_sma005/` setzt die verbindliche Methode um: vier SMAs 5/10/38/80 auf Close; Segmente zwischen SMA5/SMA10-Crosses (SMA5>SMA10 → höchstes High, SMA5<SMA10 → tiefstes Low), Bestätigung erst am nächsten Cross (Cross-Bar, kausal; `causal=False` nur Ex-post-Lookahead); benachbarte Highs/Lows → HH/LH/EQ bzw. HL/LL/EQ (EQ-Toleranz 1e-12, Hysterese); Richtung ausschließlich SMA38/SMA80 (Cross = Wechsel); SMA38/80-Spread %/ATR; Relevanz mit Tie-Gruppen-PR-AUC, Wilson-KI, vollständigem Zukunftsfenster und Basis-Rohzählern; deterministischer Backtest 5+1 bps, Exit-Gitter nur auf Validation, Splits 70/15/15 + OOT AAPL, Negativkontrolle (Seeds 42/43/44), Export-Kriterium inkl. Buy & Hold/Flat. Alter Lauf `sma004` bleibt als überholte Historie byte-identisch, ebenso A45–A47 und RHCharting v2.0.0.
- **Befunde (ehrlich):** Val gewählt `max_hold_bars=None`, `atr_stop_mult=0.0`. Konkordanz Struktur vs. SMA38/80 70,76 % (44.260/62.546 beidseitig gerichtete Bars; 15Min 70,91 %/1Hour 70,66 %/5Min 70,72 %), Widerspruch 29,24 %; Abstände (nicht vorzeichenbehaftet, Bars bis zum nächsten gleichgerichteten Gegenereignis ab t, max. 50): Struktur→SMA38/80 Ø 17,92 (up, n=284)/17,61 (down, n=301), SMA38/80→Struktur Ø 20,39 (n=393) – keine Vorlauf-/Frühindikator-Aussage daraus. Relevanz H=6: Kombination n=574 Treffer 30,66 % (95%-KI 27,03–34,55 %) vs. Basis 31,76 %, Lift 0,965, PR-AUC 0,315 (bull n=315 33,65 %/Basis 31,70 %/Lift 1,061/PR-AUC 0,315; bear n=259 27,03 %/Basis 31,83 %/Lift 0,849/PR-AUC 0,315); Struktur allein 34,17 %, Lift 1,076 (bull 1,042/bear 1,110), PR-AUC 0,315; SMA-Cross 27,25 %, Lift 0,858; Ex-post-Struktur (Lookahead) 44,50 %, Lift 1,420, PR-AUC 0,317. Je Timeframe Kombination 15Min Lift 1,000/PR-AUC 0,291, 1Hour 0,943/0,344, 5Min 0,961/0,311; Ticker über Basis JPM 1,088, SPCX 1,087, NVDA 1,044, DIA 1,020, andere 0,821–0,999. Backtest netto: Kombination Val +1,871 % (5,3 Ø Trades, Treffer 47,80 %, PF 2,90)/Test −1,006 % (5,5, 35,54 %, PF 1,34)/OOT −5,267 % (34,3, 36,89 %, PF 0,84); Struktur +1,742 %/−0,704 %/+0,248 % (PF 2,65/2,92/0,93); SMA +1,869 %/−1,251 %/−9,856 %; Buy & Hold +0,097 %/+1,905 %/+11,969 %; Flat 0/0/0. Negativkontrolle ok=True über alle vier Splits (train/val/test/oot); PR-AUC binärer Score |signal| (Ties gruppiert, nach n_bars_evaluated gewichtet).
- **Urteil/Export:** (a) **teilweise/nicht bestätigt:** hohe Konkordanz, aber die Kombination trifft Richtungswechsel nicht besser als die Basisrate (Lift 0,965 < 1; Struktur allein knapp darüber 1,076, nicht durchgängig robust); (b) **nein – kein kausaler Netto-Vorteil über Validation, Test und OOT**; **kein neues RHCharting-Paket**, v2.0.0 unverändert. F37, `features.md`, Entscheidungslog, Aufgabenindex und Aufgabe aktualisiert; 10 fokussierte Tests grün (T48.01–T48.10 inkl. Grenzfälle initiale Gleichheit/Gleichheit im Verlauf/Segmentlänge 1, bull/bär, ATR-Durchreichung). Tagesplan nicht editiert (Master-Hoheit).

## 2026-12-30: A48 umgesetzt — Marktstruktur (HH/HL/LH/LL) + SMA(38/80): bewährt und gewinnbringend nutzbar?

- **Umsetzung (coder):** Isolierte Mappe `rl_trader/experiments/20261230_a48_marktstruktur_sma004/` mit `marktstruktur.py`, `a48_experiment.py`, `run_a48.py`, `config.json`, `README.md`, `source_manifest.json`, `results/run001/` und Bericht; kausale Swing-/Struktur-Erkennung (`k` 2/3/5/10, Fensterbestätigung `i+k`, eindeutige Extrema), HH/HL/LH/LL, Musterwechsel `pattern` vs. Bruch `break` (BOS/CHoCH), kausaler SMA(38/80)-Kontext, Konkordanz/Lead-Lag, Relevanzstatistik `swing_high_low` (kausal vs. Ex-post), deterministischer Backtest 5+1 bps mit optionalem ATR-Stop/Haltedauer, Splits 70/15/15 + OOT AAPL, Auswahl nur Validation, Negativkontrolle (Seeds 42/43/44). A45–A47 und RHCharting-Bestand byte-identisch unverändert.
- **Befunde (ehrlich):** Gewählt auf Validation `swing_k=2`, `mode=pattern`, `max_hold_bars=None`, `atr_stop_mult=0.0`. Konkordanz 58,05 % (36.313/62.551 Bars; 15Min 59,13 %/1Hour 57,20 %/5Min 57,80 %), Widerspruch 41,95 %; Lead Struktur vor SMA Ø ~24,6 (up)/~24,8 (down) Bars, SMA vor Struktur Ø ~22,0 Bars. Relevanz H=6: Kombination `pattern` n=1.241, Trefferquote 27,07 % (95%-KI 24,68–29,62 %) vs. Basisrate 31,83 %, Lift 0,851, PR-AUC 0,315; Struktur `pattern` Lift 0,825, SMA-Cross 0,858, Bruch 0,46–0,47, Ex-post-Struktur `pattern` (Lookahead) 26,72 %/Lift 0,849. Backtest netto: Kombination `pattern` Val +1,571 %/Test −2,148 %/OOT −7,764 %; Struktur `pattern` +1,085 %/−3,096 %/−6,172 %; SMA +1,869 %/−1,251 %/−9,856 %; Buy & Hold +0,097 %/+1,905 %/+11,969 %; Flat 0/0/0; Bruch-Kombination +0,606 %/+0,304 %/−12,721 %. Negativkontrolle ok=True.
- **Urteil/Export:** (a) Methode **nicht belastbar bestätigt**, (b) **nicht netto gewinnbringend nutzbar** über alle Splits; **kein neues RHCharting-Paket, v2.0.0 unverändert**. F37, `features.md`, Entscheidungslog, Aufgabenindex und Aufgabe aktualisiert; 10 fokussierte Tests grün (T48.01–T48.10). Tagesplan nicht editiert (Master-Hoheit).
- **Nacharbeit Review:** M1 `equity_before_entry` im Entry-Block gesetzt (`trade_net` je Trade korrekt; Backtest-Trefferquoten z. B. Kombination Test 40,23 %/OOT 35,85 %, PF 1,55/0,81); M2 PR-AUC mit Tie-Gruppen wie A46/A47 (Kombination 0,315, Struktur 0,314, SMA 0,315, Ex-post 0,314; Lift 0,851, Urteil unverändert negativ); M3 `config.json` für A48 in `.gitignore` freigegeben und getrackt, `write_source_manifest` in `run_experiment` eingebunden. Zusätzlich Report um OOT-Negativkontrolle, Relevanz je Ticker/KI je Timeframe, ATR-Fill-/Lead-Lag-Limitation, `valid_future` (`i+h < n`), Basis-Rohzähler, Split-Guard-Nachweis und Buy-&-Hold-Exportkriterium ergänzt; Lauf/Report/OKF-Zahlen konsistent neu erzeugt.

## 2026-12-30: Abnahme A45/A46/A47 durch Projektleitung

- **Abnahme (Projektleitung, Chat):** „Abnahmen erteilt: A45, A46, A47“ → `task_status: abgeschlossen` in den drei Aufgaben gesetzt, `aktuell` geleert, Aufgabenindex nach „Abgeschlossene Aufgaben“ verschoben, Tagesplan-Schritte 4/6/8 auf erledigt nachgezogen. Ergebnis unverändert ehrlich: A45/A46 Statistik positiv, RL-Kriterium nicht erfüllt; A47 beschreibend teilweise, kausal kein Netto-Vorteil; RHCharting-Bestand v2.0.0.

## 2026-12-30: A48 freigegeben und beauftragt

- **Freigabe (Projektleitung, Chat):** „freigaben erteilt A48 Session ist vorhanden“ → `freigabe: true` in A48 eingetragen und protokolliert.
- **Beauftragung:** Session `ses_d3a65c3ffffdvYfAoADyryd6Zb` (Titel „A48“) mit Startprompt beauftragt; Aufgabe geclaimt, Tagesplan-Schritt 9 auf erledigt, `task_status: in Arbeit`/`phase: 1`.

## 2026-12-30: A48 angenommen — Marktstruktur (HH/HL/LH/LL) + SMA(38/80): bewährt und gewinnbringend?

- **Annahme (PM):** Neue Aufgabe A48 aus der Chat-Frage der Projektleitung definiert und angelegt (`wissen/aufgaben/a48-marktstruktur-sma38-80-trendwechsel.md`), `freigabe: false` (wartet auf ausdrücklichen Freigabeauftrag). Forschungsfrage: Ist die Kombination aus Marktstruktur-Regel (Higher High/ Higher Low = Aufwärtstrend, Lower High/ Lower Low = Abwärtstrend, Richtungswechsel bei Strukturwechsel/Bruch) und SMA(38/80) als Methode zur Richtungsbestimmung bewährt und netto gewinnbringend nutzbar?
- **Plan:** Methodenvergleich (Konkordanz Struktur vs. SMA, Lead/Lag bei Richtungswechseln, Widersprüche), Relevanzstatistik (Trefferquote/Basisrate/Lift/PR-AUC), kausaler Backtest mit 5+1 bps über Splits 70/15/15 + OOT AAPL, Negativkontrolle; ggf. neues RHCharting-Paket, sonst negatives Ergebnis und Bestand unverändert. Aufgabe, Index und Tagesplan-Schritt 9 nachgezogen; noch kein Worker beauftragt.

## 2026-12-30: Abnahme A43/A44 durch Projektleitung

- **Abnahme:** Projektleitung hat A43 (RHCharting-Modellpaket v1) und A44 (Integrationskonformität Abschnitt 11) abgenommen; Aufgaben auf `task_status: abgeschlossen` gesetzt (Projektleitung), Aufgabenindex (nach „Abgeschlossene Aufgaben“ verschoben) und Tagesplan-Schritte 2/3 auf erledigt nachgezogen; Commit der Abnahme.

## 2026-12-30: A47 umgesetzt — RSI-Divergenzen vor SMA(38/80)-Cross: bedingte Relevanz, Ex-post vs. kausal, kein v3-Paket

- **Umsetzung:** Neue isolierte Experimentmappe `rl_trader/experiments/20261230_a47_rsi_cross_filter003/` (`a47_cross_filter.py`, `a47_experiment.py`, `run_a47.py`, `config.json`, `README.md`, `rsi_divergence.py`-Snapshot); A45/A46 und RHCharting-Pakete unverändert. Bedingte Statistik (Cross in H / kein Cross in H / alle / richtungsgleich / Golden / Death / Basisrate; H 5/10/20/30/50; gepoolt, je Timeframe/Ticker), Ex-post-Filter (Lookahead, Theorietest) und kausaler Schwellenfilter (SMA-Spread/ATR, Bars seit Cross, Cross-Richtung, H; nur Bars ≤ t) getrennt; identischer Backtest-Rahmen (5 bps Kommission + 1 bps Slippage pro Positionswechsel, ATR-Stop 2×ATR, Haltedauer 10, Gegensignal/Cross-Ausstieg), Splits 70/15/15 + OOT AAPL, Auswahl nur Validation, Test/OOT einmalig, Negativkontrolle (Seeds 42/43/44).
- **Befunde (ehrlich):** Gewinner auf Validation `rsi_period=14, lookback=100, sma_fast=38, sma_slow=80, H=30, max_abs_spread_atr=2.0, direction_aware=true`. Bedingte Ex-post-Statistik: Lift-Gewinn Cross in H gegenüber allen Divergenzen nur bei H=20/30/50 (H=30 n=57, Treffer 75,44 %, Lift 2,387 vs. 1,952, richtungsgleich n=27, 96,30 %, Lift 3,047), bei H=5/10 darunter (Ratio 0,91/0,88). Je Timeframe H=30 (gewähltes Setup rsi14/lb100): 15Min 2,581 vs. 2,099; 1Hour 2,205 vs. 2,005; 5Min 2,407 vs. 1,840. Ex-post obere Grenze schlägt alle Divergenzen in allen Splits (Val −0,093 %/Test +0,493 %/OOT +1,959 % vs. −0,458 %/+0,073 %/+1,357 %), aber Val negativ und Lookahead. Kausaler Filter netto Val +0,129 % (6 Trades)/Test −0,200 % (7)/OOT −0,572 % (8) → **kein kausaler Netto-Vorteil über alle Splits** (Baseline −0,350 %/−0,340 %/+1,232 %); Negativkontrolle ok=True. **Hypothese beschreibend teilweise, als handelbare Regel nicht bestätigt; kein RHCharting-Paket v3.0.0, v2.0.0 unverändert.** Keine Profitabilitätsbehauptung.
- **Belege:** Lauf `python3 run_a47.py --exp-dir . --out-dir results/run002` (~80 s CPU; `run001` nur mit `--allow-overwrite`) → `results/run001/{results.json,selected_params.json,comparison.csv}`, `results/reports/a47_cross_filter_report.md`; Datenbasis 33 CSVs, kombinierter SHA-256 `3884649ce99df621...` (in `results.json`), Code-Hashes in `source_manifest.json`. Tests: `tests/test_rsi_divergence_cross_filter_a47.py` 9 passed (T47.01–T47.08) + `tests/test_rl_rsi_divergence_cross_filter_a47.py` 4 passed (T47.09–T47.10) = **15 passed** (inkl. 2 Review-Regressionstests); Nachbartests A45/A46 (`test_rsi_divergence.py`, `test_rl_rsi_divergence.py`, `test_rsi_divergence_a46.py`, `test_rl_rsi_divergence_a46.py`) **40 passed** (13,2 s).
- **Doku/OKF:** Neues Feature [F36](features/f36-rsi-divergenzen-vor-sma-cross.md), `wissen/features.md`, Entscheidungslog, Aufgabenindex, Aufgabe [A47](aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md) (`task_status: zur Abnahme`), Projekt-Log; Tagesplan nicht editiert (Master-Hoheit). Reproduktion in `rl_trader/experiments/20261230_a47_rsi_cross_filter003/README.md`; keine Secrets, keine Rohdaten/Artefakte im Git.

## 2026-12-30: A47 angenommen und freigegeben — RSI-Divergenzen nur vor SMA-Cross backtesten

- **Annahme/Freigabe:** Neue Aufgabe [A47](aufgaben/a47-rsi-divergenzen-vor-sma-cross-backtest.md) angelegt; Projektleitung per Chat 2026-12-30 freigegeben (`freigabe: true`): Hypothese „nur RSI-Divergenzen vor einem SMA(38/80)-Cross sind aussagekräftig“ – bedingte Relevanzstatistik (Cross in H vs. kein Cross vs. alle vs. Basisrate; H 5/10/20/30/50), Ex-post- vs. kausaler Backtest (5+1 bps, Val/Test/OOT), Negativkontrolle; ggf. RHCharting-Paket v3.0.0.
- **Doku:** Aufgabenindex (laufend), Entscheidungslog 2026-12-30, Tagesplan 2026-12-30 Schritt 7; Risikostufe groß/riskant (planner/coder/reviewer/tester), F36 am Aufgabenende.
- **Nächster Schritt:** Worker-Session beauftragen (`claim a47-rsi-divergenzen-vor-sma-cross-backtest`).

## 2026-12-30: A46 umgesetzt — variables RSI-Divergenz-Gitter, SMA-Cross-Abstand, extensives RL & RHCharting-Paket v2.0.0

- **Umsetzung:** `rsi_divergence.py` um A46-Validierung (`lookback` 10–100, `rsi_period` variabel, `sma_fast`/`sma_slow` Default 38/80) und kausale SMA-Cross-Funktionen + Abstandsanalyse erweitert (A45-Kompatibilität erhalten). Neue isolierte Experimentmappe `rl_trader/experiments/20261230_a46_rsi_divergence002/` mit Grid-Skript (`run_grid.py`, 30 Kombinationen aus 10 Lookbacks × RSI 14/21/28 über alle 33 CSVs), extensivem RL (`run_a46.py`: 3 Seeds 42/43/44, 50 Iterationen, 12 Kandidaten, Split 70/15/15 + OOT AAPL, Negativkontrolle) und SMA-Detailreport (`run_sma_report.py`). Neues RHCharting-Paket `rhcharting_package/rsi_divergence_opt_v2/` (`id: rsi_divergence_opt`, **v2.0.0**, 15 Features inkl. SMA-Cross-Kontext, alle 11 Parameter im Manifest deklariert und per `params` variierbar), Builder `build_rsi_divergence_package_v2.py`, E2E-Erweiterung `--model rsi_divergence_v2`; A45-Paket v1.0.0 und A45-Experimentmappe unverändert.
- **Befunde (ehrlich):** Gitter Top-Validation `rsi28_lb20` (n=96, Treffer 67,71 % vs. Basis 31,75 %, Lift 2,132, PR-AUC 0,176; pooled n=734, Lift 2,032, PR-AUC 0,320); `rsi14_lb10` pooled n=1116, Lift 2,093, PR-AUC 0,322. SMA(38/80)-Cross-Abstand (Gewinner-Parameter rsi14/lookback100): 485 Signale, 845 Crosses, Lead vor Cross Median 62,5 Bars (IQR 60,0); ±10 Bars 11,13 % vs. Basis 26,46 % (Ratio 0,42); in **allen 30 Gitterkombinationen** liegt die ±10-Bars-Rate unter der Basisrate → keine Häufung von Divergenzen an SMA-Crossovers, Gegenteil beobachtet. RL: Val Baseline +0,107 % vs. Gewinner lookback100 +0,047 % → **RL-Kriterium nicht erfüllt**; Test −0,171 % vs. +0,340 %, OOT −0,862 % vs. −0,603 %; Negativkontrolle val geshuffelt/verschoben +0,011 %/+0,011 % (ok=True); Gewinner-Relevanz val n=3, test n=1, OOT n=43 (Lift 1,91). Keine Profitabilitätsbehauptung.
- **Belege:** `tests/test_rsi_divergence_a46.py` 12 passed, `tests/test_rl_rsi_divergence_a46.py` 10 passed, `tests/test_rhcharting_package_rsi_divergence_a46.py` 11 passed (inkl. Range-Parität Manifest↔Code und frischem venv E2E mit Overrides) + A45-Bestand 23 passed → **56 passed** fokussiert; unabhängiger Reviewer ohne Blocker, Range-Paritätsbefund behoben. Paket v2.0.0: Smoke 300 Bars/14 Signale, F1 Val/Test/OOT 0,360/0,359/0,372, ZIP 25 933 B SHA-256 `3078cb0d4868c8018114d914845d7432be7cda82c1ec8ee488b5a75d0ad0c885` (gitignored), Validator Folder+ZIP grün; `raw_data` unverändert/gitignored, keine Secrets.
- **Doku/OKF:** Neues Feature [F35](features/f35-rsi-divergenzen-grosses-training-parameter-rhcharting.md), `wissen/features.md`, Entscheidungslog, Aufgabenindex, Aufgabe A46 (Ergebnisse), Projekt-Log; Tagesplan bleibt Master-Hoheit. Reproduktion in `rl_trader/experiments/20261230_a46_rsi_divergence002/README.md`.
- **Master-Abschluss (2026-12-30):** Reviewer ohne Blocker (Follow-up `bb64c9e`), fokussierte Tests 56 passed (33 A46 + 23 A45, selbst gelaufen, 73,75 s); Commits `13b8bf8` + `bb64c9e` + Master-Commit nach GitHub `main` gepusht; A46 auf `task_status: zur Abnahme`, Tagesplan 2026-12-30 Schritt 5 erledigt, Abnahme A46 als Schritt 6 offen; keine Profitabilitätsbehauptung.

## 2026-12-30: A46 angenommen und freigegeben — RSI-Divergenzen größer trainieren, variable Parameter

- **Annahme/Freigabe:** Neue Aufgabe [A46](aufgaben/a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting.md) angelegt; Projektleitung per Chat 2026-12-30 freigegeben (`freigabe: true`): Betrachtungszeitraum rückwärts variabel (10, 20, …, 100 Bars), RSI-Periode variabel (14, 21, X), SMA(38/80)-Cross-Abstandsanalyse (Häufigkeit in Cross-Nähe, Abstand in Bars „wie viel vorher“, SMA-Perioden variierbar), alle Parameter im RHCharting-Modell per `params` variierbar, Training extensiver (≥ 3 Seeds, ≥ 50 Iterationen, ≥ 12 Kandidaten), neues/aktualisiertes RHCharting-Paket mit Parameter-Overrides.
- **Doku:** Aufgabenindex (laufend), Entscheidungslog 2026-12-30, Tagesplan 2026-12-30 Schritt 5; Risikostufe groß/riskant (planner/coder/reviewer/tester), F35 am Aufgabenende.
- **Nächster Schritt:** Worker-Session beauftragen (`claim a46-rsi-divergenzen-grosses-training-variable-parameter-rhcharting`).

## 2026-12-30: A45 umgesetzt — RSI-Divergenz-Relevanz, isoliertes RL-Experiment & RHCharting-Paket rsi_divergence_opt

- **Umsetzung:** Neues Kernmodul `rsi_divergence.py` (kausale Wilder-RSI/Divergenz-Erkennung mit `rsi_period`, `lookback`, `min_gap`, `mode`, `tolerance`, `price_tolerance_atr`, `atr_period`; `swing_high_low`-Labels; Trefferquote/Basisrate/Lift/PR-AUC). Isolierte Experimentmappe `rl_trader/experiments/20261230_a45_rsi_divergence001/` (`a45_env.py`, `a45_ppo.py`, `a45_experiment.py`, `run_relevance.py`, `run_a45.py`, `config.json`, `source_manifest.json`, `results/`, `results/reports/`); bestehende `rl_trader/`-Module und Runs unverändert. Neues RHCharting-Paket `rhcharting_package/rsi_divergence_opt/` (v1.0.0, stdlib-only Adapter, 12 kausale Features, Softmax-Linear-Gewichte, Smoke 300 Bars/31 Signale), `build_rsi_divergence_package.py`, Erweiterung `verify_rhcharting_e2e.py --model rsi_divergence`.
- **Befunde (ehrlich):** Statistik über 33 CSVs: Gewinnerparameter 14/5/5/regular/tol2 → n=1366, Trefferquote 66,8 % vs. Basisrate 31,5 %, Lift 2,12, PR-AUC 0,324. RL auf Validation: Baseline ohne Divergenz +1,41 % vs. bester Divergenz-Kandidat +0,04 % (26 Trades) → **Erfolgskriterium nicht erfüllt**; Test/OOT +1,50 %/+7,19 % (OOT nur 3 Trades) vs. Baseline −1,75 %/−3,76 %, aber Negativkontrollen auf Test ebenfalls positiv (+1,64 % geshuffelt / +1,96 % verschoben), Validation-Negativkontrolle −0,62 %/−0,79 % (ok). Keine Profitabilitätsbehauptung. Divergenz-Relevanz Test/OOT: Lift 2,13/2,27, Trefferquote 65,4 %/72,4 %.
- **Belege:** `tests/test_rsi_divergence.py` 9 passed, `tests/test_rl_rsi_divergence.py` 9 passed, `tests/test_rhcharting_package_rsi_divergence.py` 5 passed (inkl. frischem venv E2E) → **23 passed**; `validate_rhcharting_package.py` Folder+ZIP OK (12 Dateien, ZIP 27 327 B, Ratio 4,415:1); `verify_rhcharting_e2e.py --model rsi_divergence` → E2E OK (Smoke reproduziert, Determinismus, Override 0.6/10: 17→15 Signale, Paketbaum unverändert). Hashes in Aufgabe/F34; ZIP per `*.zip` gitignored, Rohdaten unverändert.
- **Doku/OKF:** Aufgabe [A45](aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md) auf `task_status: zur Abnahme`, Phase 7, Ergebnisse + Reproduktion; neues Feature [F34](features/f34-rsi-divergenzen-umkehrpunkte.md), `wissen/features.md`, Entscheidungslog, Aufgabenindex, Projekt-Log. Keine RHCharting-Interna, keine Secrets, keine neuen externen Abhängigkeiten.
- **Master-Abschluss (2026-12-30):** Postfach-Meldung gelesen/quittiert; Gesamtlauf `python3 -m pytest tests/ -q` = **32 passed, 10 failed, 3 errors** (alle Fehlschläge in `tests/test_rhcharting_package.py` A43/A44: fehlende `runs/eval_3ways/baseline_opt/best/metrics.json` bzw. fehlendes systemweites `talib` – Umgebungsbefunde, nicht A45); A45-fokussiert 23 passed + E2E `rsi_divergence` grün; Master-Commit und Push nach GitHub `main`; Tagesplan 2026-12-30 Schritt 1 erledigt, Abnahme A45 als Schritt 4 offen.

## 2026-12-30: A45 angenommen und freigegeben — RSI-Divergenzen als Umkehrpunkte, RL-Training & RHCharting-Export

- **Annahme/Freigabe:** Neue Aufgabe [A45](aufgaben/a45-rsi-divergenzen-umkehrpunkte-rl-rhcharting.md) angelegt; Projektleitung per Chat 2026-12-30 freigegeben (`freigabe: true`) mit Rahmen: alle 33 CSVs, Divergenz-Parameter per RL, zweistufig (Statistik → RL), isolierte Experimentmappe + Split Val/Test/OOT, Erfolgskriterium netto nach Gebühren, Ziel RHCharting-exportfähiges Modell.
- **Daten:** 33 Rohdaten-CSVs (11 Ticker × 5Min/15Min/1Hour) aus `/content/csv.zip` nach `raw_data/` entpackt (gitignored, 2026-12-30).
- **Doku:** Aufgabenindex (laufend), Entscheidungslog 2026-12-30, Tagesplan 2026-12-30; Risikostufe groß/riskant (planner/coder/reviewer/tester), F34 am Aufgabenende.
- **Nächster Schritt:** Worker-Session beauftragen (`claim A45`).

## 2026-12-29: A43/A44 umgesetzt — RHCharting-Modellpaket v1 (Abschnitt 11) zur Abnahme

- **Umsetzung:** `rhcharting_package/turning_point_baseline_opt/` mit `model.json` (id `turning_point_baseline_opt`, v1.0.1, task `turning_point`), `runtime/adapter.py` + `runtime/lib/` (16 Features aus OHLCV, NumPy-MLP, NMS/Threshold/Cooldown), gepinnten `runtime/requirements.txt` (numpy 2.4.6, pandas 2.2.3, scikit-learn 1.6.1, scipy 1.16.3, joblib 1.6.0, TA-Lib 0.8.4 u. a.), `artifacts/` (Checkpoint, Scaler, Config, Gewichte-NPZ), `reference/` (200 echte AAPL-1h-Bars, 79 Warmup, 121 gültig, 16 Signale) und `README.md` (Training, Daten, Timeframes, Grenzen, Lizenz).
- **Werkzeuge:** `build_rhcharting_package.py` (deterministischer Builder inkl. ZIP), `validate_rhcharting_package.py` (Manifest/Hashes/ZIP-Upload-Sicherheit/Response-Schema), `verify_rhcharting_e2e.py` (Staging-Extract → frisches `.venv` → `pip install` → Smoke → zweiter Dataset-Lauf mit Overrides → Nebenfreiheit); Outputs mit `pane`/`style` (prob_* separat/Linie, Signal separat/Histogramm, confidence/valid separat/Linie); keine `system_packages` (TA-Lib-Wheel).
- **Belege:** `python3 -m pytest tests/test_rhcharting_package.py -q` → **22 passed** (T43.01–T43.10 + T44.01–T44.12, 165 s); `python3 validate_rhcharting_package.py rhcharting_package/turning_point_baseline_opt.zip` → OK (14 Dateien, ZIP 115 941 B, entpackt 186 811 B, Ratio 1,647:1); `python3 verify_rhcharting_e2e.py` → E2E OK (frisches venv: Python 3.13.18, numpy 2.4.6, pandas 2.2.3, sklearn 1.6.1, joblib 1.6.0, TA-Lib 0.8.4; Smoke-Reproduktion, Determinismus, MSFT-15m-Override threshold 0.6/cooldown 10 → 29→17 Signale, Paketbaum unverändert). `app/tests` grün; `tools/tests` 564 passed, 2 vorbestehende unabhängige Altfehler unverändert.
- **RHCharting-Prüfung (2026-12-29):** Format/Installation/Smoke/Datasets bestanden (AAPL 1h Turn-F1 0.5147, MSFT 15m Turn-F1 0.4200); auf Hinweis Versionskollision Version auf **1.0.1** erhöht (Smoke `model_version` 1.0.1, Hashes neu, Gewichte/Metriken unverändert), Handover `v1.0.1` neu gebaut (SHA-256 `00f2219a...880e059`).
- **Doku/OKF:** Aufgaben [A43](aufgaben/a43-rhcharting-modellpaket-v1.md) und [A44](aufgaben/a44-rhcharting-paket-integrationskonformitaet.md) auf `task_status: zur Abnahme`, Phase 7, Ergebnisse + Abschnitt-9-Checkliste; neues Feature [F33](features/f33-rhcharting-modellpaket-v1.md) und `wissen/features.md`; Entscheidungslog 2026-12-29; Aufgabenindex (laufend/zur Abnahme); Tagesplan 2026-12-29; keine RHCharting-Interna geändert, keine Profitabilitätsbehauptung.

## 2026-12-26: Regelwerk auf risikobasierten, schlanken Workflow umgestellt

- **Änderung:** Pflicht-Stafette über fünf Subagenten durch Risikostufen (klein/mittel/groß-riskant) ersetzt; eine Arbeitssession erledigt kleine/mittlere Aufgaben end-to-end. Planungstiefe nach Aufgabentyp, Build-vs-Use nur bei neuer Abhängigkeit/größerem Eigenbau, ein Freigabe-Gate (Welle optional), Status/OKF gebündelt, Master-Prüfung ereignisbasiert bzw. 10–15 Min., gebündelte Commits, Tagesplan nur bei Parallelität. Master darf kleine risikolose Änderungen selbst umsetzen.
- **Belege:** Entscheidungslog 2026-12-26; angepasste Dateien `AGENTS.md`, `docs/agents/aufgaben-lebenszyklus.md`, `docs/agents/build-vs-use.md`, `docs/agents/tagesstart-sessions.md`, `docs/agents/okf-pflege.md`, `.opencode/agents/*.md`.

## 2026-12-21: A42 abgeschlossen — realer Thesis-Simulationslauf mit freien Quellen

- **Abnahme:** Die Projektleitung hat A42 am 2026-12-21 per Chat als fertig/abgenommen bestätigt („A42 ist fertig“). Master-Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → **321 passed**; Commit `e46b10b` gepusht; `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabenindex (zu den abgeschlossenen Aufgaben verschoben), F32/`wissen/features.md`, Entscheidungslog und Tagesplan Schritt 7 (`erledigt`) aktualisiert.
- **Ergebnisse:** Reale Quellen über die A37-Loader beschafft (SEC 182 Events; Yahoo 10 Ticker + VIX 1467/9341 Zeilen; DoltHub 42.176 Zeilen aus 364 Entry-Date-Abfragen mit 285 Tagen/79 Nullzeilen-Tagen; Alpaca Indicative optional, nicht für die Simulation). Deterministische A39-Läufe: `quantlib_theory` 210 Trades, 1064 Skips, netto −5344.27 USD (−5.34 %), MaxDD 11.13 %; `market_mid` 87 Trades, 1187 Skips, netto −9986.71 USD (−9.99 %), MaxDD 10.03 %; beide `exit_status=0`, QuantLib 1.44.1, byte-identische Wiederholungsläufe inkl. PNGs/Manifest-Hashes; 3 testgedeckte Bugfixes (Dolt-CLI-Getter, VIX-Pfad-Fallback `yahoo/vix.csv`, Skip-Notizen). **Keine Profitabilitätsbehauptung.**
- **Doku/OKF:** `wissen/projekt/thesis-simulation-lauf.md` (Hashes, Repro-Kommandos, Coverage/Lücken, Kennzahlen getrennt nach Pricing-Modus, Datenlimitationen, DoltHub nur interne Forschung/keine Redistribution); F32/`features.md`; `docs/THESIS_DATA_SOURCES.md`/`THESIS_SIMULATION.md` um Bugfix-Hinweise ergänzt. Schutzpfade/Configs/`thesis_rules.yaml` unverändert, keine Secrets; Rohartefakte unter `artifacts/` gitignored.

## 2026-12-21: A42 Thesis-Simulationslauf mit realen Daten umgesetzt — zur Abnahme

- **Umsetzung/Artefakte (gitignored unter `vol_pipeline_standalone/artifacts/`):** Quellen über die A37-Loader beschafft — SEC-EDGAR-8-K-2.02 **182 Events** (8 Ticker, `after_market` 144/`pre_market` 38, `2021-01-26..2026-11-02`, Datei-SHA-256 `9b87f17c…a93bdb`), Yahoo-OHLCV **14670 Zeilen** (10 Ticker inkl. `SPY, QQQ`, je 1467, `2021-01-04..2026-11-04`) + CBOE VIX **9341 Zeilen** (`yahoo/vix.csv`, `1990-01-02..2026-12-18`), DoltHub EOD `option_chain.csv` **42176 Zeilen** aus 364 gezielten Ticker-Tag-Abfragen (Entry-Date-Scope t0-14 und t0 je Event; **285 Tage mit Zeilen, 79 Nullzeilen-Tage**; 4 ungültige Quotes/negative Spreads, 22 nichtpositive IVs), Alpaca Basic/Indicative optional (Contracts 154, Bars 5000, Trades 5000, Snapshots 100, `feed=indicative`, nicht für Simulation genutzt); Manifest-Hashes überliefert. Regeln unverändert (`thesis_rules.yaml` SHA-256 `4b870aaa…af0dc7`, Pre-Registration `7d8b0ca8…1c8b8389`, `data_sources.yaml` SHA-256 `475efe87…cbdc469`).
- **Simulation `quantlib_theory`:** 182 Events, 1057 Kandidaten, **210 Trades**, blocked_entries 847, skipped 1064 (`short_premium_stress_gate` 217, `portfolio_gate` 847), source_mix `quantlib_theory` 210, `exit_status=0`, QuantLib `1.44.1`; Portfolio `100000 → 94655.73` USD (**−5.34 %**), Max Drawdown **11.13 %**, Win-Rate 40.95 %, netto −5344.27 USD (fees 2824.90, slippage 2308.51); Splits 185/21/4, Regime 105/105, Exits `iv_time_stop` 104/`underlying_stop` 48/`time_exit` 32/`target` 26; Manifest-SHA-256 `c5ba5c34…a0d40b29`.
- **Simulation `market_mid`:** 182 Events, 701 Kandidaten, **87 Trades**, blocked_entries 614, skipped 1187 (`market_mid_requires_quotes` 271, `short_premium_stress_gate` 253, 48 S2-DTE-Strukturfehler, 1 IV-Strukturfehler, `portfolio_gate` 614), Entry source_mix `dolt_options` 87, Exit-Quellen `quantlib_theory` 87 (dokumentierter A39-Exit-Fallback wegen fehlender Tagesquotes außerhalb der Entry-Dates), `exit_status=0`; Portfolio `100000 → 90013.29` USD (**−9.99 %**), Max Drawdown **10.03 %**, Win-Rate 28.74 %, netto −9986.71 USD (fees 568.10, slippage 4227.84); Splits 81/6/0, Regime 28/59, Exits `iv_time_stop` 45/`time_exit` 21/`underlying_stop` 15/`target` 6; Manifest-SHA-256 `df90f2bc…f0b7c3dda`.
- **Determinismus:** je Modus ein zweiter Lauf in frisches Zielverzeichnis → Textartefakte und PNGs byte-identisch, Manifest-Hashes identisch. **Keine Profitabilitätsbehauptung** (beide Läufe netto negativ, kleine Stichproben, kein Live-Trading).
- **Bugfixes (testgedeckt):** (1) `dolt_options_loader.main()` ohne Getter → CLI-Exit 10, jetzt `_default_getter_factory(args.timeout)` + Regressionstest (`test_thesis_data_sources.py` **22 passed**); (2) `thesis_event_study.load_event_study_sources` VIX-Fallback auf `yahoo/vix.csv` (`cboe_vix` vorrangig) + Regressionstest (`test_thesis_event_study.py` **44 passed**); (3) `thesis_simulation._simulate_one` Skip-/Block-Notizen an falscher Tupelposition korrigiert (drei 2→3-Tupel) + Regressionstests (`test_thesis_pricing_journal_stress.py` **21 passed**). Neue Vertragsdatei `tests/test_thesis_real_run_contract.py` deckt T42.1–T42.12 ab (**8 passed**); Gesamtsuite `cd vol_pipeline_standalone && python3 -m pytest -q` **321 passed** (Stand 2026-12-21).
- **Doku/OKF:** neu `wissen/projekt/thesis-simulation-lauf.md` (Quellen-/Input-/Artefakt-Hashes, Konfiguration, Reproduktionskommandos, Coverage-/Lückenmatrix, Kennzahlen getrennt `quantlib_theory`/`market_mid`, Determinismus, Datenlimitationen EOD/Indicative/Proxy/Modellpreis/DoltHub-Provenienz, Bugfix-Transparenz); neues Feature [F32](features/f32-thesis-simulationslauf-reale-daten.md), `wissen/features.md`, Entscheidungslog, Aufgabenindex; `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md` und `THESIS_SIMULATION.md` minimal um Bugfix-Hinweise ergänzt. Aufgabe [A42](aufgaben/a42-thesis-simulationslauf-reale-daten.md) auf `task_status: zur Abnahme`, Phase 7, `aktuell` gesetzt. Keine Änderungen an Schutzpfaden/Configs/Secrets; kein Commit/Push durch `documenter`; Review/Tester/Abnahme offen.

## 2026-12-21: A40 Evidenz-Gate, Statistik & Abschlussbericht umgesetzt — zur Abnahme

- **Umsetzung:** Neue Module `vol_pipeline_standalone/src/vol_pipeline/thesis_evidence.py` (kostenbereinigte Kennzahlen inkl. Payoff-Ratio/Max Drawdown/KO-Stop-Raten/Gebühren- und Slippage-Anteile, Bootstrap-95%-CI, Vorzeichen-/Permutationstest, Holm-/Benjamini-Hochberg-Korrektur, Stichproben-Gate `>=100 Earnings-Events` und `>=30 Trades je Strategie/Split`, Stabilitätsmatrix je Ticker/Quartal/Regime, Single-Ticker-/Episode-Bias, Split-/OOT-Schutz mit `explore`/`validation`/`test` und OOT `AAPL, AMZN`, feste Seeds) und `thesis_final_report.py` (Urteilslogik je These-Element 1–4 × Strategie S1/S2 mit `gestützt`/`widerlegt`/`nicht prüfbar (Datenlage)`, Begründung, `reason_code`, Konfidenz, Datenbasis, Stichprobe, Split, Kosten, Datenlimitation, Quellen; Proxy-only für Element 1 → `nicht historisch prüfbar mit freien Quellen`; keine Promotion-Empfehlung; CLI-Exit-Codes `0,1,10,11,12`; geschützter Ziel-Guard).
- **Artefakte (gitignored):** `final_report.md`, `final_summary.csv`, `final_manifest.json`, fünf 300-DPI-PNGs (`final_equity.png`, `final_drawdown.png`, `final_exit_reasons.png`, `final_iv_proxy_curves.png`, `final_coverage.png`); Manifest mit SHA-256, Pre-Registration-Hash, Eingabe-Hashes und geschützten Pfaden. Offline-Fixture-Lauf A38/A39 → A40 erzeugt `vol_pipeline_standalone/artifacts/thesis/final_*`; wegen kleiner Fixture-Stichprobe ehrlich alle Urteile `nicht prüfbar (Datenlage)` (reale Daten folgen mit A42).
- **Tests/Verifikation:** `tests/test_thesis_evidence.py` **15 Tests** grün (Bootstrap/CI, Permutation, Multiple-Testing, Stichproben-Gate, Split-/OOT-Schutz, Urteilsfixtures gestützt/widerlegt/unzureichend/Single-Ticker-Bias, Proxy-only, Stress-Cap-Breach, Byte-Identität inkl. PNGs/Manifest, 300 DPI, CLI); Gesamtsuite `cd vol_pipeline_standalone && python3 -m pytest -q` → **308 passed** (143 s); `git status`/`git diff` ohne Änderungen an `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**`; keine Netzaufrufe.
- **Doku/OKF:** neu `vol_pipeline_standalone/docs/THESIS_EVIDENCE.md`; `vol_pipeline_standalone/README.md` um A40-Abschnitt ergänzt; Aufgabe [A40](aufgaben/a40-evidenz-gate-abschlussbericht.md) `# Ergebnisse` gepflegt; neues Feature [F31](features/f31-evidenz-gate-abschlussbericht.md), `wissen/features.md`, Entscheidungslog und dieses Log ergänzt. `task_status`/`freigabe` unverändert (Abnahme durch Projektleitung ausstehend).

## 2026-12-21: A40 abgeschlossen und A42 freigegeben

- **A40:** Projektleitung hat A40 („Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These“) am 2026-12-21 per Chat als fertig/abgenommen bestätigt („A40 ist fertig“). Master-Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → **308 passed**; Commit `c55b74e` gepusht; `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabenindex (zu den abgeschlossenen Aufgaben verschoben), F31/`wissen/features.md`, Entscheidungslog und Tagesplan Schritt 4 (`erledigt`) aktualisiert.
- **A42:** Projektleitung hat zugleich die nächste Aufgabe (A42) per Chat angestoßen („Okay, dann gib mir den prompt für die nächste Aufgabe. A40 ist fertig.“); als ausdrückliche Chat-Freigabe gewertet und protokolliert: `freigabe: true` in `wissen/aufgaben/a42-thesis-simulationslauf-reale-daten.md` eingetragen, `aktuell: PM: freigegeben 2026-12-21 per Chat; wartet auf Worker-Start`, Tagesplan Schritt 7 auf `offen`; Startprompt für Session `worker-a42` an die Projektleitung ausgegeben. Keine Code-/Datenänderungen.

## 2026-12-21: A42 Thesis-Simulationslauf mit realen Daten angelegt

- **Creation:** Projektleitung hat am 2026-12-21 die Einplanung eines realen Thesis-Simulationslaufs nach A40 beauftragt („danach diese Simulation laufen lassen“). Neue Aufgabe [A42](aufgaben/a42-thesis-simulationslauf-reale-daten.md) angelegt: Datenbeschaffung über die A37-Loader (SEC-EDGAR-8-K-2.02-Earnings, Yahoo-OHLCV + CBOE VIX, DoltHub-EOD-Optionsketten, optional Alpaca Indicative) nach `vol_pipeline_standalone/artifacts/sources/`, danach deterministischer Lauf von `run_thesis_simulation` (A39) mit eingefrorenen A38-Regeln (`quantlib_theory`, `market_mid`-Gegenprobe soweit Quotes), Coverage-/Lückenbericht und OKF-Laufdoku `wissen/projekt/thesis-simulation-lauf.md`.
- **Plan/Status:** Arbeitspakete P1–P6, Akzeptanzkriterien und Testfälle T42.1–T42.12 festgelegt; `task_status: geplant`, `freigabe` nicht gesetzt (fail-closed); Vorgänger A40; Tagesplan Schritt 7 (blockiert), Aufgabenindex und Entscheidungslog aktualisiert. Kein neuer Build-vs-Use-Bedarf (nur vorhandene A37-/A39-Module, keine neuen Abhängigkeiten); Artefakte bleiben gitignored (keine DoltHub-Redistribution).

## 2026-12-21: A28-Statusabgleich (Altbestand)

- **Abgleich:** A28 war laut Entscheidungslog (2026-12-12, „A28 und A29 durch die Projektleitung abgenommen“), Aufgabenindex und `features.md`/F21 bereits abgeschlossen; nur das Datei-Frontmatter (`im Review`) und F21 (`status: offen`) waren stehengeblieben. Auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert und F21 auf `umgesetzt` gesetzt; Tagesplan Schritt 6 erledigt. Keine inhaltliche Änderung, keine neuen Läufe.

## 2026-12-21: A39 durch die Projektleitung abgenommen

- **Abnahme:** Projektleitung hat A39 („Optionsstruktur-, Journal- & Risikosimulation mit QuantLib“) am 2026-12-21 per Chat abgenommen („A39 Abgenommen“). `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabendatei, Aufgabenindex (A39/A33/A34/A41 bei den abgeschlossenen Aufgaben), F30, `wissen/features.md`, Entscheidungslog und dieses Log aktualisiert.
- **Stand:** QuantLib `1.44.1` nur in der Thesis-Linie; Pricing/Strukturen/Journal (50 Pflichtfelder)/Stress (`< 1 %`-Cap, Circuit Breaker)/Simulation; 19 fokussierte Tests, Gesamtlauf **293 passed**; deterministische Artefakte inkl. 300-DPI-PNGs; Doku `vol_pipeline_standalone/docs/THESIS_SIMULATION.md`; Commits `29309ff`, `58326eb`, `c883c0e`, Master-Commit `4b62434`.
- **Folge:** A40 (Evidenz-Gate, Statistik & Abschlussbericht) ist einzige startbereite Folgeaufgabe (`freigabe: true`); Worker-Session wird von der Projektleitung gestartet. A28 (Altbestand) bleibt im Status „im Review“ zur Klärung.

## 2026-12-21: A39 Optionsstruktur-, Journal- & Risikosimulation umgesetzt — Doku ergänzt

- **Umsetzung (Commits `29309ff`, `58326eb`):** `QuantLib==1.44.1` (BSD-3-Clause, nur Thesis-Linie) in `pyproject.toml`; `pricing/quantlib_pricer.py` (BSM-Pricing/Greeks/IV-Inversion/Repricing), `thesis_structures.py` (S1/S2-Strukturen, strikte `market_mid`/`quantlib_theory`-Trennung, Gebühren/Slippage je Leg), `thesis_journal.py` (Journal-Vertrag mit 50 Pflichtfeldern, Schema-Validierung, Exit-Regeln), `thesis_stress.py` (Extremstress, `allowed_contracts` mit `< 1 %`-Cap, Drei-Zonen-Circuit-Breaker, Portfolio-Pfad) und `thesis_simulation.py` (`run_thesis_simulation(...)`).
- **Tests:** `tests/test_thesis_pricing_journal_stress.py` **19 passed**; Gesamtsuite **293 passed** (Stand 2026-12-21), keine Netzaufrufe. Review-Korrekturen: S1-`max_holding_days` (IV-Zeit-Stopp erreichbar), Stress-Metadaten (`worst_scenario`/`max_loss_pct`/`allowed_contracts` statt Platzhalter), IV-Rang und Extremprofil ex-ante ohne Look-ahead, gültiger QuantLib-Day-Count, Journal-Kosteninvarianten und Multiplikator aus Annahmen.
- **Artefakte (Simulationsvertrag, `artifacts/` gitignored):** `thesis_trades.csv/.json`, `thesis_summary.csv`, `thesis_meta.json`, `thesis_report.md`, `thesis_portfolio_path.csv`, vier 300-DPI-PNGs, `thesis_manifest.json`; Determinismus/Byte-Identität im Test belegt.
- **Doku/OKF:** neu `vol_pipeline_standalone/docs/THESIS_SIMULATION.md`; `vol_pipeline_standalone/README.md` um A39-Abschnitt ergänzt; Aufgabe [A39](aufgaben/a39-optionsstruktur-journal-risikosimulation.md) `# Ergebnisse` gepflegt; neues Feature [F30](features/f30-optionsstruktur-journal-risikosimulation.md), `wissen/features.md` und dieses Log ergänzt. `task_status`/`freigabe` unverändert; Review/Tester/Abnahme stehen aus.
- **Master-Abschluss:** Gesamtlauf `cd vol_pipeline_standalone && python3 -m pytest -q` → 293 passed; A39 auf `task_status: zur Abnahme`, Phase 8, `aktuell: PM: Abschluss dokumentiert, Abnahme durch Projektleitung ausstehend`; Tagesplan Schritt 3 auf `erledigt`; Push nach GitHub.

## 2026-12-21: A39-Sperre freigegeben, neue Worker-Session übernimmt

- **Sperre:** Projektleitung hat die Freigabe der A39-Sperre angeordnet; alte Halter-Session `ses_d69cf7623ffdT5StRXoj2rYWMR` freigegeben (`release`) und beendet (`ende`), Datei-Sperren mit frei. Neue Session `ses_d69c00fecffdpcV3evCsM52CZ7` hat A39 geclaimt und übernimmt den uncommitteten Teilstand (273 passed, 1 failed wegen QuantLib-Allowlist).
- **Doku:** Tagesplan Schritt 3 (Session-Notiz) und `aktuell` in A39 aktualisiert; Entscheidungslog ergänzt.

## 2026-12-21: A26, A37, A38 durch die Projektleitung abgenommen

- **Abnahme:** Projektleitung hat A26 („V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V“), A37 („Thesis-Datenfundament & Machbarkeits-Gate“) und A38 („IV-Event-Study & Regeldefinition“) am 2026-12-21 per Chat abgenommen („Abgenommen“). `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabendateien, Aufgabenindex, Features F19/F28/F29, `wissen/features.md`, Entscheidungslog und Projekt-Log aktualisiert.
- **Stand:** A26 negatives Kalibrierergebnis ohne Nachoptimierung/V9b-Start (230 Tests grün, Review/Tester PASS, Commit `4411ce9`); A37 232 Tests grün (21 fokussiert), Live-Gate alle Quellen ok, Review/Tester bestanden, Commit `53a17b6`; A38 180 passed (42 A38), Review PASS (Review-Fix `session`-Pflichtspalte), Commit `7ff90cb`.
- **Folge:** A39 (QuantLib-Optionssimulation) und A40 (Evidenz-Gate/Abschlussbericht) bleiben eigene offene Aufgaben; DoltHub nur interne Forschung/keine Redistribution; optionaler A38-Offline-Lauf gegen `artifacts/sources` bleibt Folgeschritt.

## 2026-12-20: A38 IV-Event-Study & Regeldefinition umgesetzt — zur Abnahme

- **Umsetzung:** Neue Module `vol_pipeline_standalone/src/vol_pipeline/thesis_rules.py` (JSON-Schema-/Semantikprüfung, `RulesError` Exit 1, Pre-Registration-Hash SHA-256 über kanonisches JSON ohne `metadata`, `assert_rules_frozen`, Split-/OOT-Helfer, CLI) und `thesis_event_study.py` (Handelskalender, T0-Regel, Offsets T-14…T+5, Evidenz-Trennung `market_iv`/`proxy_not_iv`/`theoretical_model`/`missing`, Regime-/Split-/Quartalszuordnung, Ramp-/Crush-/Expected-Move-/Gap-Kennzahlen mit Coverage, Summary mit Leaf-/Rollup-Zellen, deterministischer Report, 300-DPI-PNGs, Manifest mit SHA-256, Offline-Loader, `run_event_study`, CLI `main` mit Exit-Codes `0,1,10,11,12`); Regeln `config/thesis_rules.yaml` + `config/thesis_rules.schema.json` (Splits, Universum, Event-Study, S0/S1/S2, `additionalProperties: false`); Fixtures `tests/fixtures/thesis/event_study_{earnings_events,ohlcv,market_iv,proxy,vix}.csv`; **42 Tests** in `tests/test_thesis_event_study.py`.
- **Methodik:** Pre-Registration-Parameter aus Explore festgezurrt, Hash ohne `metadata`, Test-/OOT-Zeilen nie zur Parameterableitung; Proxy strikt von IV getrennt (`assert_no_proxy_as_iv`, `iv_value` nur bei `market_iv`, Proxy-only-Lauf weist IV-Hypothese als nicht historisch prüfbar aus); Expected Move transparent als annualisierte IV bzw. Proxy / √252 ohne QuantLib; S0-Kosten bewusst `0.0`.
- **Tests/Review:** **180 passed** im fokussierten Lauf `pytest tests/test_thesis_event_study.py tests/test_thesis_data_sources.py tests/test_config_and_dry_run.py -q` (davon 42 A38); Review **PASS**; keine echten Netzaufrufe, keine Änderungen an A36-/A37-Dateien.
- **Review-Fix:** Pflichtspalte `session` wird auch bei Direktübergabe `earnings=<DataFrame>` in `assign_event_offsets`/`build_event_timeline`/`run_event_study` erzwungen (`EventStudyError(11)`, Test `test_direct_earnings_missing_session_column_rejected`).
- **Doku/OKF:** Aufgabe [A38](aufgaben/a38-iv-event-study-regeldefinition.md) auf `task_status: zur Abnahme`, `aktuell` geleert, `# Ergebnisse` gepflegt; Feature [F29](features/f29-iv-event-study-regeldefinition.md) neu, `wissen/features.md`, `wissen/entscheidungen/log.md` und `wissen/aufgaben/index.md` aktualisiert. Keine realen `artifacts/thesis/event_study_*` erzeugt (gitignored, optionaler Offline-Lauf gegen `artifacts/sources` offen); kein Commit/Push durch `documenter`.

## 2026-12-20: A37 Thesis-Datenfundament & Machbarkeits-Gate umgesetzt — zur Abnahme

- **Umsetzung:** Neues Paket `vol_pipeline_standalone/src/vol_pipeline/sources/` mit sieben Modulen (`dolt_options_loader`, `alpaca_options_loader`, `yahoo_loader`, `sec_earnings_loader`, `options_snapshot_collector`, `realized_vol_proxy`, `thesis_feasibility`) plus `common.py` (Manifest/SHA-256, Secret-Scrubbing, UTC, `mid`/`relative_spread`, Schreibziel-Guard), Quellen-Register `config/data_sources.yaml` und Fixtures unter `tests/fixtures/thesis/`; Betriebsdoku `vol_pipeline_standalone/docs/THESIS_DATA_SOURCES.md`.
- **Live-Gate (`artifacts/thesis/feasibility_report.md`, gitignored):** alle Quellen `ok` — DoltHub `option_chain` AAPL 254 Zeilen Stichprobe (`2024-02-16` 144, `2024-10-31` 110; lückenhaft, einzelne Tage 0 Zeilen), SEC EDGAR 8-K 2.02 **182 Events** im Studienfenster `2021-01-01..2026-11-04` (`after_market` 144, `pre_market` 38), CBOE VIX **9341 Zeilen** (`1990-01-02..2026-12-18`), Yahoo OHLCV AAPL **1467 Zeilen** bis inkl. `2026-11-04`, Alpaca Basic/Indicative `ok` (Contracts 154, Bars 70, Trades 100, Snapshots 100; `bars`/`trades` lehnen `feed` mit HTTP 400 ab, nur Snapshots akzeptieren `feed=indicative`, ohne Greeks). Dolt-vs-Alpaca-Stichprobe `AAPL240315C00180000`: Dolt-Mid `5.875000` vs. Alpaca-5-Min-Close `5.800000` (Diff `-1.2766 %`). Urteile: alle vier These-Elemente `prüfbar` mit Einschränkungen. DoltHub-Provenienz/Lizenz nicht dokumentiert → nur interne Forschung, keine Redistribution.
- **Tests:** **232 grün** (211 A36 + **21 fokussiert** in `tests/test_thesis_data_sources.py`), keine echten Netzaufrufe in Tests; Review und Test durch `reviewer`/`tester` abgenommen.
- **Doku/OKF:** Aufgabe [A37](aufgaben/a37-thesis-datenfundament-machbarkeit.md) auf `task_status: zur Abnahme`, `aktuell` geleert, `# Ergebnisse` gepflegt; Feature [F28](features/f28-thesis-datenfundament-machbarkeits-gate.md) neu, `wissen/features.md`, `wissen/projekt/datenquellen-katalog.md` (Live-Befunde präzisiert) und `wissen/entscheidungen/log.md` aktualisiert. Keine Secrets, keine Änderungen an A36-Modulen/Altcode; Commit durch PM ausstehend.

## 2026-12-20: A36 abgenommen — Standalone-Vol-Pipeline freigegeben

- **Abnahme:** Projektleitung hat A36 am 2026-12-20 per Chat abgenommen („abgenommen“). `task_status: abgeschlossen`, Phase 8, `aktuell` geleert; Aufgabendatei, Index (verschoben zu Abgeschlossene Aufgaben), Feature F27, Entscheidungslog und Projekt-Log aktualisiert.
- **Stand:** `vol_pipeline_standalone/` mit 10 Modulen; 211 Tests grün; Review-Befunde M1–M5/G1/G2 behoben, Re-Review freigabefähig; keine Änderungen an Core-/Bestandsdaten, keine Secrets.
- **Commit/Push:** `de6687d` auf `main` nach `prepareTraining` gepusht.
- **Folge:** A37–A40 und AP5 bleiben eigene Aufgaben.

## 2026-12-20: A36 Standalone-Pipeline umgesetzt — Review freigabefähig, zur Abnahme

- **Umsetzung:** `vol_pipeline_standalone/` (Zero-Coupling, 10 Module unter `src/vol_pipeline/`, Config/Schema/Contract, Tests/Fixtures, `README.md`, `PLAN.md` des `planner`): Config-Guard/Schema/Contract, read-only Dateninventur mit SHA-256-Manifest, Stresstest/Positionsgrößen-Cap `< 1 %` und Drei-Zonen-Circuit-Breaker, 6-Schritt-Dry-Run, SEC-EDGAR-8-K-2.02-Importer, optionaler Alpha-Vantage-Adapter (Premium/Rate-Limit → Exit `21`), News-Validator, Hybrid-A/B-Replay (News vs. `session_proxy` mit `America/New_York`/DST), Demo-SMA-Signale, deterministisches Reporting (`scenario_summary.csv`, `scenario_meta.json`, `scenario_report.md`, `scenario_manifest.json`, 300-DPI-PNG). Exit-Codes `0,1,10,11,12,13,20,21,30,40,50` (+ argparse `2`); Validator `0/10/11/12/13`. Kein neues venv, keine neuen Abhängigkeiten (vorhandene `pandas`, `numpy`, `PyYAML`, `jsonschema`, `matplotlib`, `pytest`).
- **Review:** 5 mittlere Befunde M1–M5 und G1/G2, alle durch `coder` behoben: M1 AV-Marker nur Top-Level außerhalb `feed`, M2 Ablehnung von Windows-Drive-Pfaden, M3 zentraler Schreibziel-Guard in allen schreibenden CLIs (Exit `12`), M4 `is_ko`-bool-Parsing, M5 Contract-Prüfung `--scenario-summary`, G1 guarded `google.colab`-Import, G2 Cache-Pfad-Doku. Re-Review: **freigabefähig**.
- **Tests:** `cd vol_pipeline_standalone && python -m pytest -q` → **211 passed** (keine Skips/xFails); `-k real_data_root_readonly_optional` → 1 passed; read-only Probelauf gegen `/content/prepareTraining` Exit 0; keine Änderungen an Core-/Bestandsdaten (`rl_trader/env.py` etc. unverändert), keine Secrets, kein echtes Netz in Tests. Determinismus: vier Text-/Manifest-Artefakte byte-identisch über zwei leere Zielordner, PNG 300 DPI separat geprüft.
- **Abgrenzung:** A37–A40 (Options-/IV-Daten, Event-Study, QuantLib-Risikosimulation, Evidenz-Gate) und AP5 sind ausdrücklich nicht in A36; keine Änderungen an Bestandsdaten/Core.
- **Doku:** Aufgabe [A36](aufgaben/a36-standalone-vol-pipeline.md) auf `task_status: zur Abnahme`, Phase 8, `# Ergebnisse` ergänzt; neues Feature [F27](features/f27-standalone-vol-replay-pipeline.md), `wissen/features.md`, Entscheidungslog, Aufgabenindex und dieses Log aktualisiert.

## 2026-12-20: A41 abgenommen — optopsy als optionale Cross-Check-Engine

- **Abnahme:** Projektleitung hat A41 am 2026-12-20 abgenommen; `wissen/aufgaben/a41-build-vs-use-optopsy-poc.md` auf `task_status: abgeschlossen`, Phase 8, `aktuell` geleert, Index aktualisiert. Empfehlung bestätigt: optopsy 2.4.2 als optionale, isolierte Cross-Check-Engine (kein Projekt-Dependency, keine Codeübernahme); A39 bleibt Kern. Folgepunkte: Abgleich gegen echte A39-Ergebnisse nach A39-Abschluss; DoltHub-Provenienz/Qualität im A37-Gate.

## 2026-12-20: A41 Optopsy-PoC — umgesetzt, Bericht und Empfehlung, zur Abnahme

- **PoC (`/tmp/opencode/a41_optopsy/`, isoliert):** `optopsy==2.4.2` in eigener venv (Python 3.13.18, 22 Pakete, 262 MB, kein `[ui]`/Projekt-Dependency, keine Änderung an `vol_pipeline_standalone/`/`rl_trader/`), keyloser DoltHub-Abruf (`option_chain`, 1.332 Zeilen: AAPL/AMZN, 11 Quote-Daten, 3 Verfälle) + Yahoo-Underlying-Tageskurse (48 Zeilen), getesteter Schema-Adapter (`act_symbol→underlying_symbol`, `date→quote_date`, `call_put→option_type`, `vol→implied_volatility`; 0 verworfene Zeilen, `optopsy.options_data()` OK). Läufe S1 Long Straddle **7 Raw-Trades / 6 Summary-Gruppen** (Mid; mit Spread+Commission `total_commission=2.60`, 7 Trades), S2 Iron Condor **3 Trades / 3 Summary-Gruppen** (Spread+Commission `5.20`) plus Credit Vertical **2 Trades**; `simulate()`-Ergänzung 1/2 Trades; Laufzeiten 0,065–0,156 s.
- **Befunde:** Slippage `mid`/`spread`/`per_leg` nutzbar, `liquidity` scheitert ohne `volume`; Early-Exit `stop_loss`/`take_profit`/`max_hold_days` mit Priorität `stop_loss > take_profit > max_hold` und gesetztem `exit_type`; Determinismus über 5 Fälle byte-identisch (SHA-256); NaN/kaputte Entry-Zeilen führen zu keinem Trade statt Absturz. **Lückenmatrix gegen A39:** optopsy liefert IV-Zeit-Stopp, Underlying-Stopp, Extremstress/IV-Schock-Repricing, Cap `< 1 %`, Drei-Zonen-Circuit-Breaker, Smolinski-Journal und deterministische Manifeste nicht (PIT nur teilweise, Datenquellen generisch/EODHD). **Empfehlung:** optopsy als **optionale Cross-Check-Engine** isoliert übernehmen (kein Projekt-Dependency, keine Codeübernahme; AGPL-3.0-or-later für persönliche Untersuchung unkritisch), Rückfalloption „nur Methoden übernehmen“.
- **Tests/Review:** **19/19 Unit-Tests** grün (7 Adapter + 12 Semantik/Determinismus), `verify_poc.py` Exit 0 (T41.1–T41.8, `all_ok: true`), Reviewer **PASS**, Tester **PASS**.
- **Doku:** Bericht [wissen/projekt/build-vs-use-optopsy.md](projekt/build-vs-use-optopsy.md), Aufgabe [A41](aufgaben/a41-build-vs-use-optopsy-poc.md) auf `task_status: zur Abnahme`, Phase 8, `# Ergebnisse` vom `documenter` gepflegt. **Offen:** Abgleich gegen echte A39-Ergebnisse (A39 noch `geplant`, Vergleich gegen synthetische Referenz), DoltHub-Provenienz/Quote-Qualität im A37-Gate, Projektleitungs-Entscheid zur Empfehlung (Entscheidungslog durch PM).

## 2026-12-20: A41 angelegt — Build-vs-Use Optopsy-PoC (Backtest-Cross-Check)

- **Recherche/Entscheidung:** Backtesting-Frameworks geprüft (`backtrader`, `backtesting.py`, `qstrader`, `btgym`, `optopsy`, `Finance`, `pyrust-bt`, `TradingAgents`); `optopsy` ist der einzige echte Options-Backtest-Kandidat und wird als optionale Research-/Cross-Check-Engine in einem isolierten `/tmp`-PoC geprüft. Kern der A39-Optionssimulation bleibt der Eigenbau. `TradingAgents` (LLM-Research-CLI, keine Backtests/Optionen) und die übrigen Kandidaten wurden als Kern abgelehnt; Lizenzfrage laut Projektleitung für persönliche Untersuchungen ohne Produktabsicht nicht entscheidend. Details: `wissen/entscheidungen/log.md`, neue Aufgabe [A41](aufgaben/a41-build-vs-use-optopsy-poc.md), `task_status: geplant` (Freigabe ausstehend).

## 2026-12-20: A26 V9 Gezielte KO-/Gebühren-Begrenzung — umgesetzt, negatives Kalibrierergebnis, zur Abnahme

- **Umsetzung (`variant v9`):** Einstiegs-/Kostenfilter in `rl_trader/env.py` (MR-Block setup-level `entry_mr_ratio >= 2.67` gegen max. Cert-Hebel; KO-Puffer-Gate `< 1.0` ATR per Cert; Fee-Gate `expected Net <= 20 $` per Cert; Trade-Cap implementiert und im Preset aus `0`; kein Hebel-Gate, kein BE/Trail; Reihenfolge Cap→MR→KO→Fee; `v9_filter=False` bit-identisch/P0-Golden), CLI/Preset `v9` in `rl_trader/train_rl.py` (`--env ko`-Pflicht, Flags mit Sentinel, Config/Checkpoint/Meta), Eval-Wiring in `rl_trader/eval_rl.py` (V9-Schwellen nur bei `variant=="v9"`, Zähler in Gesamt-/Ticker-/Timeframe-/Per-Series-/CSV-Ausgaben, `closed_trade_count`/`open_at_end_count`, Reportblock, Overwrite-Guard). Tests: neu `rl_trader/tests/test_env_v9.py`; additiv `test_train_rl_v7.py`, `test_eval_v7.py`.
- **Verifikation:** `cd rl_trader && python -m pytest -q` → **230 passed** (43.83 s); `py_compile env.py train_rl.py eval_rl.py` grün; P0-Golden exakt (Signatur `9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); Review PASS mit Hinweisen, Tester PASS; F19-Chart deterministisch (SHA-256 `25b56be…11af`), `validate_report` 0 Fehler, `abschlussbericht.md` generator-identisch; Kennzahlen gegen `eval_metrics.json`/CSVs ±1e-2 geprüft.
- **Lauf & Ergebnis (negatives Kalibrierergebnis):** Run `rl_trader/runs/v9_v6mid_1h/` (1Hour/ml4t/`ml4t_tol2`/200 $/10 $/Order, 100 Iter, Seed 42, BC 20k/8 Epochen/Anchor 0.5, 442.2 s; `--mid-mode v6 --mid-target-exit --mr-only --variant v9`); Eval val,test,oot: **Val** 12 Trades/−0.27 %/−216.45 $/5 KOs (41.7 %)/1 Block (Fee, 7.7 %); **Test** 21 Trades/−1.89 %/−1510.11 $/MaxDD 3.32 %/11 KOs (52.4 %)/Fees 310 $/Gross −1200.11 $/3 Blocks (2 MR, 1 Fee; 12.5 %); **OOT AAPL** 11 Trades/+5.97 %/+596.54 $/MaxDD 4.98 %/1 KO (9.1 %)/0 Blocks; alle Trades 80x/50 %, closed/open 9+3/21+0/11+0. Test je Ticker: GOOG +360.88 $ (0 KO) einziger positiver; AMZN −387.46, DIA −231.88, JNJ −359.68, JPM −330.00, MSFT −85.92, NVDA −110.00, V −366.06. Kriterien überwiegend verfehlt (Trades/Net/KO-Rate/OOT-Net/Ticker-Ziel 1/3); Agent handelt zu wenig, Filter greifen kaum (max. ratio 2.57 < 2.67, KO-Gate nie); keine Nachoptimierung, V9b nur registrierter Fallback ohne Start.
- **Doku & Belege:** `rl_trader/reports/v9_v6mid_1h.md`, `rl_trader/reports/figures/f19_v9_net_by_ticker.png`, `rl_trader/reports/abschlussbericht.md` (F19), `generate_experiment_charts.py`, `wissen/features/f19-experiment-v9-ko-gebuehren-begrenzung.md`, `wissen/features.md`, `wissen/entscheidungen/log.md`, `wissen/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md`, `wissen/aufgaben/index.md`. Umsetzungs-Commit `4411ce9`; Push nach GitHub `prepareTraining` (`main`); zur Abnahme durch die Projektleitung.

## 2026-12-20: A35 QMD-frage ohne Reranking nutzbar (--no-rerank, CPU-Standard)

- **Umsetzung (pmTool-Quelle, Review FREIGEGEBEN):** `tools/qmd_wissen.py` akzeptiert `--no-rerank` für `frage` und `suche --modus query` (Durchreiche nur an `qmd query`); Auto-Fallback per Cache-Erkennung ergänzt das Flag bei fehlendem Reranker-Modell mit stderr-Warnung „Warnung: Reranker-Modell fehlt im QMD-Cache — --no-rerank wird automatisch ergänzt (RRF-Ranking statt LLM-Reranking).“ (bei explizitem Flag keine Warnung). 18 neue Tests → **59 in `test_qmd_wissen` + 16 Struktur = 75 passed**. Whitelist eingehalten (pmTool: 5 Dateien inkl. Root-Spiegel `AGENTS.md` per D1; prepareTraining: `tools/qmd_wissen.py`, `AGENTS.md`, `.opencode/skills/qmd-wissenssuche/SKILL.md`).
- **Verteilung byte-identisch nach prepareTraining:** SHA-256 `tools/qmd_wissen.py` `400259a8…`, `AGENTS.md` `b7dd4d54…`, `SKILL.md` `2174aed5…`; altes Testfile in prepareTraining bleibt bewusst unverändert (41 Tests grün).
- **Tester:** Alt-Tests 41 passed; **S1** explizit `--no-rerank` Exit 0 in 53 s; **S2** Auto-Fallback Exit 0 in 54 s mit exakter Warnung und `--no-rerank` im qmd-Aufruf; **S3** BM25-`suche` Exit 0 in 2,39 s ohne Warnung; **S4** `verify.sh` Exit 0 (QMD-Abschnitt grün).
- **Befund/Abweichung T35.04 (kein A35-Codefehler):** A33-Datei nicht unter den Top-Treffern, weil der vorbestehende projektlokale Index nur 20/87 Dokumente embeddet hat (A33 ohne Vektor); `qmd embed`-Versuche liefen auf 1 CPU in 9 bzw. 25 min in einen Timeout ohne Indexänderung (kein `qmd pull`/Download); direkte `qmd query`-Gegenprobe des Testers zeigte identische Top-Treffer. Kein `qmd pull`, keine Modell-Downloads; Cache unverändert 2 Modelle.
- **Abnahme (2026-12-20):** Durch die Projektleitung per Chat („ja“) abgenommen; Aufgabenstatus `abgeschlossen`, Phase 8, `aktuell` geleert; `wissen/aufgaben/index.md` und `wissen/features.md` auf Abnahmestand synchronisiert (Commit `c2290ed`, Doku `9079b1a`).

## 2026-12-20: A30, A31, A32 durch die Projektleitung abgenommen

- **Update** A30 abgeschlossen: KO-Dauer je Hebel (20/30/40/50) über alle Zeitrahmen — Abnahme durch die Projektleitung am 2026-12-20 (Chat); Pakete P1–P7, 43 Tests, Voll-Lauf 432.000 Einträge über 27 Dateien, Abnahme-Nachrechnung 7/7 bestanden; Aufgabenstatus `abgeschlossen`, Phase 8, `aktuell` geleert.
- **Update** A31 abgeschlossen: Auswertung C1 auf test & oot (AAPL, AMZN) — Gate 1 durch die Projektleitung am 2026-12-20 abgenommen (Review+Tester PASS 267 Tests; Commit `f5b5890`); Gate 2 (Übernahme nach `rl_trader/`) bleibt geschlossen; Aufgabenstatus `abgeschlossen`, Phase 8, `aktuell` geleert.
- **Update** A32 abgeschlossen: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte — Abnahme durch die Projektleitung am 2026-12-20 (P0–P8, Tester PASS 33/326, Commit `7fabf12`); Aufgabenstatus `abgeschlossen`, Phase 8, `aktuell` geleert.
- **Update** `wissen/aufgaben/index.md`, `wissen/features.md`, F23/F24/F25 auf Abnahmestand synchronisiert.

## 2026-12-13: Regeln nachgeschärft — Freigabe per Chat erlaubt, Neustart-Handbuch + Trainings-Zip gesichert

- **Entscheidung (Projektleitung per Chat):** Freigaben/Entzüge per App **oder per Chat** (explizit, eindeutig benannt; PM trägt ein + protokolliert); KI setzt nie selbst, fail-closed. Eingetragen im [Entscheidungslog](/entscheidungen/log.md), [AGENTS.md](/AGENTS.md), `projekt/phasen.md` (live + `definitions/wissen-vorlage/`) und QMD-Skill (`hyd:`-Beispiel).
- **Neu:** [Erfahrungen & Neustart](/projekt/erfahrungen-neustart.md) — Neustart-Checkliste, Repo-Karte, PM-Workflow, Freigabe-Regel, Tool-Fallstricke (QMD/A33/A34), Sicherungsstand; verlinkt in `wissen/index.md`.
- **Sicherung wegen fast erreichtem Limit:** `prepareTraining_sicherung_2026-12-13.zip` (77,8 MB, 658 Einträge, SHA256 `e277b665…fbfc8`, `testzip` OK) in `/tmp/opencode/` + `/content/` — Trainingsdaten (`raw_data`, `prepared_data`, `production_models`, `rl_trader`) + Code/Wissen, ohne `.git`/`graphify-out`.
- **Offen vermerkt:** phasen-Spannung „keine Freigabe-Phase“ vs. AGENTS-Gate in nächster Regelrunde versöhnen; App-Texte schärfen; vorgefundenes uncommittetes `status: Geschlossen` (konzept/technische-spec) mit Projektleitung klären; A35 ohne `freigabe: true`.

## 2026-12-13: A19.A isolierter RL-Lauf a19a_v7b_1h mit A30/A30b-Parametern

- **Isoliertes Experiment** `rl_trader/experiments/20261213_a19a_rl_v7_a30b/`: neuer Run `a19a_v7b_1h` (100 Iter., Seed 42, ml4t/1Hour) mit `max_hold_bars=20`, BE 0,33/Trail 0,75/Cover 30 $ und Regime-Gate 0,60/1,5/2,5; Daten isoliert aus lokalem Zip nach `/tmp/opencode/a19a_data_root`. Core-Dateien, Bestands-Runs/-Reports per SHA-256 unverändert verifiziert (`verify_checksums.py` OK).
- **Ergebnis Test (Per-Ticker vs. v7b-Legacy):** NVDA Net -60 $ (alt -727 $), KO 1/12 = 8,3 % (58,3 %), MaxDD 3,49 %; V Net -429 $ (alt -494 $), KO 28,6 % (44,4 %), Gross weiter negativ; GOOG -813 $ (Verschlechterung). Gesamt Test: KO 12/80 = 15,0 %, 13 `max_hold`-Exits, Fee/Gross 1,00. Kleine n — Risiko-Linse, keine Attribution.
- **Analyse additiv erweitert:** `hold_vs_a30b_context` + `--include-a30b-context` in `analyze_regime_atr.py`; Berichte `reports/a19a_comparison_report.md` + `a19a_hold_context.md` im Experimentordner (Legacy-Reports unverändert).
- **Tests:** `cd rl_trader && python -m pytest -q` 197 passed (inkl. T19.A1–A19.A3), Experiment-Tests 6 passed, `py_compile` fehlerfrei.

## 2026-12-13: A34 QMD-Metadata-Frontmatter repariert — zur Abnahme (T34.04-Auslegung bestätigt)

- **Update (documenter P7):** A34 abgeschlossen dokuseitig — nur die 8 `title:`-/`description:`-Zeilen single-quotiert (kein `qmd.metadata`-Block, keine Scope-Erweiterung; von Projektleitung bestätigt), YAML-Fehler 8→0, `qmd status` 0 Metadata-Fehler, `definitions/verify.sh` Exit 0; A34 auf `zur Abnahme` gesetzt. Commit/Push durch PM und Abnahme durch Projektleitung stehen aus.
- **Coder P1–P4:** Red `SUMMARY total=80 ok=68 no_frontmatter=4 errors=8`, Exit 1, `ERR` exakt die 8 Dateien, `apos_in_value=0`; Green `total=80 ok=76 no_frontmatter=4 errors=0`, Exit 0, `numstat` je `1/1`. `tools/qmd_wissen.py update` → „Indexed: 2 new, 9 updated, 69 unchanged, 0 removed“ (11 unique hashes need vectors); Embed-Nachlauf `aktualisieren`: „Embedded 28 chunks from 11 documents in 2m 58s“ (178 s, Exit 0) — 11 statt 8, weil das Update zwangsläufig auch dirty/neue Bestandsdateien (fremde `projekt/*.md`, A34 selbst) mitindexierte; reine `.qmd/index.sqlite` (gitignored), keine Datei-Edits. Finalstatus: Total 80, Vectors 514, keine Metadata-/Pending-Zeile, SQLite `extraction_error=0`.
- **Reviewer P5 PASS / Tester P6:** Nur Zielzeilen geändert, Wert bis auf äußere Quotes bytegenau, Body-Diff leer, keine neue Datei. Tester: `verify.sh` EXIT=0 (QMD-Abschnitt alle ✓); Primärprobe `title`-eq EXIT=0 mit 0 Treffern (Wert gegen Datei geprüft, kein Tippfehler); Discovery `qmd collection metadata wissen` → „No metadata found. Add qmd.metadata frontmatter and run 'qmd update'“; sammlungsweit 0 nicht-leere `metadata_json`, `document_metadata_values=0`, `documents.title` von us-10 = „Story“. Nachtrag: `exists:false`-Probe und or-Probe (`title`-eq ODER `exists:false`) je EXIT=0, `us-10-c1-auswertung-test-oot.md` als 2. von 5 Treffern (#1a7415, 0.78). Revidiertes Verdikt: PASS im Kernzweck (Dateien nicht mehr ausgeschlossen) mit Einschränkung — positives `title`-eq-Beispiel ohne `qmd.metadata`-Scope nicht erfüllbar; Auslegung von Projektleitung bestätigt.

## 2026-12-13: A33 PM-Tool neue Version integriert — Reviewer/Tester PASS, Doku (P5), Abnahme ausstehend

- **Integration (`coder` P2, Reviewer P3 PASS nach Cleanup, Tester P4 PASS):** Volle pmTool-Verteilung per `setup.sh --force` ohne `--wissen` — u. a. `tools/session.py` + `tools/session_abgleich.py`, `app/sessions_api.py` + Sessions-UI, Skills `duckdb-docs` + `okf-knowledge-base`, neues `definitions/verify.sh`; prepare-Modelle = App-Stand aus `df4441e`, `experimenter`/`tools/bootstrap.sh` erhalten; Fremdschreiber-Artefakt (`opencode.jsonc.bak` + Kommentarzeile) bereinigt. Tester P4: `app/tests` 1677 passed/96 skipped, `tools/tests` 188 passed/38 skipped, 0 failed (Baseline 1611/79 bzw. 137/13), `verify.sh` Exit 0, Smoke `/` + `/api/sessions` 200.
- **Wissen-Schutz:** Hashvergleich gegen Vorher-Snapshot (78 Dateien unter `wissen/`): Änderungen nur in den erlaubten Dateien (A33-PM-Statusfelder, Entscheidungslog, `features.md` F26, Projekt-Log, Aufgaben-Index) — übrige `wissen/`-Dateien hash-identisch. Doku-Einträge durch `documenter` (P5) ergänzt.
- **Nächster Schritt:** Commit/Push durch PM in P6 (Commit folgt in P6); Abnahme durch Projektleitung ausstehend.

## 2026-12-12: A32 Tester PASS — zur Abnahme vorgelegt, Sicherungs-Commit/Push

- **Tester P8 PASS MIT HINWEISEN** (Protokoll `reports/a32_acceptance.md`): T22-Nachrechnung (27 Läufe + Vollvergleich §9/Val; max 0,0048 pp), Auswahl aller Stufen reproduziert, hlk-Gegenprobe + Ankerzählung ok, Determinismus/Panels ok, T23 Hashes/Grep/Git sauber; Suites **33 + 326 passed** (Originalbefehl weiter durch A29-Conftest-Kollision blockiert, Baseline dokumentiert). Hinweise: B1 summary-SHA-Historie per PM-Nachtrag gekennzeichnet, B2 Panel-D-Beschriftung (optional, nicht blockierend).
- **PM:** A32 auf `zur Abnahme`/`8 Abgeschlossen`, F25 `umgesetzt`; Commit + Push des A32-Stands in dieser Runde. Abnahme durch Projektleitung ausstehend (Telegram-Kurzbericht gesendet).

## 2026-12-12: A32 Endbericht banner-frei — `tester` P8-Nachrechnung startet

- **Generator final (`coder`, PM-verifiziert):** K1 auf Split-Semantik (test-Aggregat/Pool, oot-AAPL/AMZN), §8 mit Test-/OOT-Aggregaten, Panel G Aggregate. Tests 31→**33 passed** (PM-Nachlauf). Endbericht: Banner frei, MD-SHA `afbe833a…` deterministisch (2 Läufe), PNG 5400×3900 @300 DPI. §8: 1h test −0,72 %/70, oot +22,04 %/84; 15m FLAT.
- **Start:** `tester` P8 — unabhängige Stichproben-Nachrechnung (Val/Fee/Exit je Stufe gegen MD + `summary_results.md`), hlk-Gegenprobe (§5-Basiszeile vs. Stufen-Doku), Ankerzählung §3 (=4), Panel-A/G-Sichtung, T23 (Hashes/Bestandsschutz/kein Overwrite-Flag-Grep), Suite-Lauf; Protokoll `reports/a32_acceptance.md`. Bei PASS committet der PM + Push (Sicherungs-Regel).

## 2026-12-12: A32 Final-Pool gefixt — K1-Split-Semantik korrigiert, §8-Testwerte nachgezogen

- **Final-Pool-Fix (`coder`):** Final-Winner getrennt = C1-`win` Seed42/100 Iter. (§8/Panel G/K1-Gaps), Screening-Pool unverändert; 28→31 Tests, Endbericht 2× deterministisch erzeugt (MD-SHA `c04b7a86…`), PNG 300 DPI. Banner: 0 missing, nur 4 strukturelle `test/AAPL-AMZN`-Lücken.
- **PM-Entscheid (K1-Korrektur):** Artefakt-geprüft — test-Ticker = Pool (7), oot-Ticker = AAPL/AMZN; „test×AAPL" nie erfüllbar. Vollständig = beide Splits mit Aggregat + oot-AAPL/AMZN + test-by_ticker nicht leer. §8 erhält Test-/OOT-Aggregatzeilen (1h test −0,72 % fehlte in der Tabelle). `coder`-Folge-Fix beauftragt, danach PM-Verifikation → `tester` P8.

## 2026-12-12: A32 Sweep-Serie abgeschlossen — Final-Pool Korrektur beauftragt, dann P8

- **Serie (`experimenter`, PM-geprüft):** 47 Läufe + 2 Finals, keine ungültigen Läufe, Hashes je Stufe bytegleich. Gewinner (nur Val): BC\* 1h 20k-extern / 15m 2k; Stake\*/Hebel\* 1h 200/voll, 15m 50-FLAT/voll (literal); Reward\* 1h R0-Basis / 15m hlkx2 (1 Trade, fragil); Profil\* je TF ml4t. Bestätigung 1h win=ref (+2,02 % 2-Seed-Mittel), 15m win −0,13 %. **Final:** 1h test −0,72 % / oot +22,04 % (~40 % KO), 15m FLAT — keine Profitabilitätsbehauptung.
- **Diskrepanz gelöst (PM-Entscheid):** `eval_final` liegt korrekt auf den C1-Bestätigungssiegern (100 Iter.); Generator erwartete Screening-Sieger → `coder`-Fix (Final-Pool getrennt), Bericht neu erzeugen. Caveats (BC0 diagnostisch, Stake50-Flat literal, Reward\*-15m fragil) wie gefahren berichtet. Danach `tester` P8 → Commit/Push → Abnahme. Telegram-Status an Projektleitung.

## 2026-12-12: A32 P8-Sperre aufgehoben — Generator review-frei, Serie in S2

- **Bestätigungs-Review:** `hlk`-Verschärfung + Ankerzähl-Gap bestätigt (Basis je TF aus geladenen Runs, Tier-1-S3-Priorität korrekt, §5-Basiszeile/Anhang tester-tauglich) — **Sperrvermerk GESCHLOSSEN**, Generator abschliessend review-frei (28 Tests PM-grün). Verbleibend nur die normale P8-Tester-Gegenprobe (hlk vs. Stufen-Doku, Panel-A/G-Sichtung).
- **Serie:** S1 komplett, S2 Stake 50/100 je 1h fertig (`runs/a32_s2_stake*_ml4t_1h_s42`), Hebel-Teilmengen laufen; danach S3/S4/Bestätigung/Final durch den `experimenter`, dann `tester` P8.

## 2026-12-12: A32 `hlk`-Verschärfung fertig — 28 Tests grün, Serie in S2

- **Generator:** `hlk`-Status je TF aus Hebel*-Basis (voll → `missing`+Banner bei Fehlen, Teilmenge → bedingt mit Basis-Ausweis, unbestimmbar → `unresolved` fail-closed) + Ankerzähl-Gap (<4 Anker → Lücke/`incomplete`). Tests 22→28, PM-Nachlauf **28 passed**; nur Generator/Tests geändert. `reviewer` bestätigt die Sperr-Schließung knapp; P8-Tester-Gegenprobe gegen Stufen-Doku bleibt als zweite Absicherung.
- **Serie:** S1 abgeschlossen (`s1_bc_summary.md` liegt vor), S2 folgt. Telegram-Status an Projektleitung.

## 2026-12-12: A32 Kurz-Review FREIGEGEBEN MIT HINWEISEN — `hlk`-Verschärfung als P8-Sperre beauftragt

- **Kurz-Review:** W1–W3/K1/K3/K4/H1/H3 bestätigt, echter Registry-Parser 4/4 Anker; Pool-Ausschluss ohne Meta fail-closed akzeptabel; Zwischenstand ehrlich `UNVOLLSTÄNDIG`. Einzige Sperre für die finale P8-Vollständigkeitsaussage: `hlk` nicht ausnahmslos bedingt führen.
- **PM:** `coder` verschärft `hlk` per Code (volle Hebel*-Basis → fehlendes `hlk` = `missing`+Banner; Teilbasis → bedingt; Basis unbestimmbar → `unresolved`) + Ankerzähl-Gap (<4 geparste Anker → Gap); P8-Tester prüft `hlk` zusätzlich gegen die `experimenter`-Stufen-Doku, zählt §3-Ankerzeilen (=4), Panel-A/G-Sichtung. Serie läuft unverändert (S1/15Min).

## 2026-12-12: A32 Generator-Nachbesserung fertig — 22 Tests grün, Kurz-Review läuft

- **Coder-Rücklauf erledigt:** W1–W3 + K1–K4 + H1/H3 im Generator gefixt (Platzhalter-Auflösung/bedingt≠missing, Winner-Pool nur Screening Seed 42/60, §6 nur S4, `eval_final`-Gaps im Banner, Ankerwerte in MD/Panel A, Exit-Mismatch/`n/a (fehlt)`/korruptes-JSON-Lücken). Tests 7→22, PM-Nachlauf **22 passed**; nur Generator/Tests geändert, Serie/`runs/a32_*` unberührt.
- **Parallel:** `experimenter` S1/1Hour fertig (bc0/2k/10k), 15Min läuft; `reviewer` Kurz-Bestätigung der Nachbesserung (inkl. Urteil zu „hlk immer bedingt“ + Pool-Konservativismus). Telegram-Status an Projektleitung gesendet.

## 2026-12-12: Telegram freigegeben — Statusmeldungen an die Projektleitung

- **Anweisung der Projektleitung (Chat):** „schick mir eine Telegram Message wenn du was brauchst, gib mir zwischendurch einen Status“ — damit ist die Nutzung der vorhandenen Konfiguration (`/content/config.json`, per `--config` an `tools/telegram_send.py`; `prepareTraining/config.json` fehlt weiterhin) freigegeben. Erste Status-Telegramm zur A32-Serie gesendet (Erfolg). Weiterhin offen: Blockierende Fragen/Entscheidungen und Meilensteine (Serienende, Testergebnis, Abnahme-Reife) per Telegram; Zwischenstände bei Phasenwechseln.
- **A32-Stand zum Zeitpunkt:** `experimenter` in S1 (bc0/1h fertig+dokumentiert, bc2k/1h läuft), `coder`-Rücklauf (Review-Fix W1–W3) parallel.

## 2026-12-12: A32-Review NACHBESSERUNG NÖTIG (Generator) — `coder`-Rücklauf parallel zur Serie

- **Review (`reviewer`, lesend, PM-verifiziert):** Registry/Hashes/Inventur/Anker/Smoke ohne Befund. Generator-Befunde: W1 Platzhalter/bedingte Läufe ewig `missing` → falsches `UNVOLLSTÄNDIG`; W2 Gewinner-Pool ohne Filter (Smoke/C1 können gewinnen — im Zwischenbericht bereits der Fall); W3 §6 Profilvergleich ungefiltert; K1 fehlendes `eval_final` ohne Banner, K2 externe Ankerwerte fehlen in MD/PNG, K3 Exit-Probe ohne Bewertung/`cert_stats`-Nullen, K4 korruptes JSON = Traceback; H1/H3 Hinweise. 7 Tests grün.
- **Rücklauf (`coder`):** Fix W1–W3 + K1–K4 + H1/H3 vor P8, nur Generator/Tests im A32-Baum, parallel zur unverändert laufenden `experimenter`-Serie (Rohdaten unberührt). H2 offen (folgenlos im vollständigen Endbericht).

## 2026-12-12: A30 — Abnahme durch die Projektleitung, abgeschlossen

- **Abnahme:** Projektleitung hat A30 abgenommen → `task_status: abgeschlossen`, Phase `8 Abgeschlossen`, `aktuell` geleert; F23 auf `umgesetzt`, Index-Eintrag nach „Abgeschlossene Aufgaben" verschoben. Commit `ed58c40` (P6+P7-Artefakte) war bereits gepusht.

## 2026-12-12: A30 — P7 BESTANDEN (Abnahme-Nachrechnung), zur Abnahme vorgelegt

- **P7 (tester):** Alle 7 Prüfpunkte BESTANDEN (Protokoll `reports/a30_acceptance.md`): Inventur 27/27 Hash-gleich; unabhängige Gegenmessung `AAPL_5Min` komplett (16.000) + `NVDA_1Hour`-Stichprobe (32), 0 Abweichungen; Summenprobe 24/24 exakt; Determinismus-Zweitlauf byte-identisch (7/7); Isolation Diff 0 Bytes auf `env.py`/`train_rl.py`/`eval_rl.py`.
- **PM-Re-Baseline (B1/B2 erledigt):** Während P7 wurde der Report parallel überarbeitet — finale Fassung 298 Zeilen/4 Figuren (inkl. Median-Minuten) ist das Soll (SHA-256 `6a94cbcc…`); PM-Rerun byte-identisch, **43 Tests OK**. Der P6-Eintrag unten (293 Zeilen/3 Figuren) ist durch diese Fassung ersetzt.
- **Status:** `zur Abnahme` (Phase 7) — Abnahme durch die Projektleitung ausstehend. Commit/Push nur der A30-Artefakte im Experimentbaum (parallele Session schreibt an A26/A31/A32/`wissen/` und wird nicht mit-committet); `a30_per_entry.csv` bleibt uncommitted (SHA-256 `0bfa4358…` im Protokoll).

## 2026-12-12: A32 P0–P2 abgeschlossen — `experimenter`-Serie P3–P7 startet, Review parallel

- **P0–P2 (`coder`, PM-geprüft):** Registry (49 Namen, 0 Duplikate), Modul-Hashes eingefroren + PM-Gegenprobe, Dateninventur je 27 CSVs, 4 A28-Anker-Dokus transkribiert (Checkpoints fehlen = Lücke, doku-basierte Anker per PM-Entscheid akzeptiert). Generator `make_a32_report.py`: T4–T8, 7 Tests grün (PM-Nachlauf bestätigt). P2: Suite-Bereinigungslauf 300 passed (Originalbefehl durch vorbestehende A29-Conftest-Kollision blockiert, als Baseline dokumentiert), Smoke `a32_smokeP2_ml4t_1h` exakt (BC 512, certs 22/30/60/80, n_actions 18), Overwrite-Guard + Bestandsschutz belegt.
- **Start:** `experimenter` P3–P7 strikt sequenziell (S1 BC → S2 Stake/Hebel → S3 Reward-OFAT → S4 Profil → Bestätigung + `eval_final` nur Gewinner, 6-h-Stopp, Hash-Gate je Stufe); `reviewer` prüft parallel lesend den P1-Generator/die Registry. `assigned_to: experimenter`.

## 2026-12-12: A31 — Gate-1-Auswertung abgeschlossen (Review+Tester PASS), zur Abnahme

- **Umsetzung (coder, nur A29-Baum):** P1–P7 (Zellmatrix Split×TF×Ticker, Kennzahlenmatrix mit Quellen-Legende, Diagnosen 80x/BE + TF-Vergleich, 3-Panel-Grafik split-erweitert, Bericht mit 4 Pflichtbausteinen, Ausgabepfad-Guard) + Review-Rücklauf M1 (keine TF-Teilsummen) / M2 (A31-Plots nur C1) / G1 / G2 mit 5 Regressionstests. Baum-Suite **267 passed** (232 + 35 A31/R31), MD `2186026d…`, PNG `8cbc2f5e…` (4800×1350 @ ~300 DPI), 80/80 C1-eval-Hashes unverändert, keine `rl_trader/`-Schreibzugriffe (Gate 2 geschlossen, P8 nur Checkliste).
- **Tester (Finalprüfung):** PASS — Suite 267, byte-identische Reproduktion in beiden Dir-Reihenfolgen, alle Zahlen-Stichproben Soll=Ist. Kern: test +14,50 $ (1H) / −623,34 $ (15M), oot +3.209,00 $ (1H) / −82,24 $ (15M); 80x 100 % + BE 0 in allen 18 test/oot-Zellen, AMZN-15Min-OOT −556,84 $ als einzige negative OOT-Zelle.
- **Status:** A31 `zur Abnahme` (Abnahme Projektleitung ausstehend). Telegram-`config.json` fehlt → Meldung im Chat.

## 2026-12-12: A32 gestartet — `coder` P0–P2, danach `experimenter`-Serie

- **Freigabe:** `freigabe: true` der Projektleitung liegt in [A32](aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md) vor (Startanweisung „starteA32"); PM setzt `in Umsetzung` / `4 Umsetzung`. Die KI hat `freigabe` nicht gesetzt.
- **Beauftragung:** `coder` P0 (Registry/Hashes/Anker) → P1 (Berichtsgenerator TDD T4–T8) → P2 (Suite/Guard/Smoke T9–T12); erst bei Grün danach `experimenter` P3–P7 (S1–S4 + Bestätigung, nur Validation im Screening, final Test/OOT nur Gewinner, 6-h-Stopp-Regel). Alle Artefakte nur `rl_trader/experiments/20261212_a32_sweep001/` + `rl_trader/runs/a32_*`, Module `env.py`/`train_rl.py`/`eval_rl.py` bleiben unverändert.
- Telegram-`config.json` fehlt im Projektroot → Statusmeldung im Chat.

## 2026-12-12: A30 — Paket P6 abgeschlossen (Report/Grafiken), P7 läuft

- **P6 (experimenter, vom PM nachgefahren):** `make_a30_report.py` (nur CSVs/Manifest, keine Neumessung) + `reports/a30_ko_report.md` (293 Zeilen) + 3 Grafiken @300 DPI (Überleben 6 Panels, Median-Kerzen, KO-Anteil). Kernzahlen mit Nennern: 5Min/Long 20x 7.336/18.000 KO (Median 508 Kerzen) vs. 50x 10.991/18.000 (173); Extrem 50x/1Hour/Short 17.116/18.000 = 95,09 % (Median 28 Kerzen); Short-KO-Anteil in allen 12 Hebel×TF-Paaren über Long. Abschnitt 5.1 (Projektleitungs-Nachtrag): Einordnung für A29-Ratio-Features/A32, keine 1:1-Übertragung (A30 20/30/40/50 vs. Scheine 22x/30x/60x/80x). Summenprobe 432.000 Zeilen/24 Gruppen OK, Report byte-identisch regeneriert, 39 Tests OK.
- **Start:** P7 Abnahme-Nachrechnung an `tester` (unabhängige Gegenmessung an Realdateien, Summenprobe, Determinismus-Zweitlauf, Isolation) — Protokoll `reports/a30_acceptance.md`; Commit/Push des A30-Baums erst nach grünem P7.

## 2026-12-12: A28 + A29 — Abnahme durch die Projektleitung

- **A28:** `abgeschlossen` (Phase 8) — Sweep Stufe 2 abgeschlossen (1Hour `v8b`/`ml4t` Val +1,72 % / Test −0,59 % / OOT +20,23 %; 15Min negativ, keine Empfehlung, kein Profitnachweis). Folgelücken (BC-Dosierung, Stake/Hebel/Reward) → A32.
- **A29:** `abgeschlossen` (Phase 8) — Pakete 1–8, Tester PASS 232 (`35a5c72`); die parallel laufende Tester-Nachprüfung war bei der Abnahme noch nicht abgeschlossen (Wiederöffnung bei Mangel vermerkt). Baum-Übernahme bleibt A31-Gate 2.
- **Features/Index:** F21 auf `umgesetzt` (F22 bereits umgesetzt), Aufgabenindex angepasst. Kein Commit/Push in dieser Runde — parallele PM-Session schreibt uncommittet an A26/A31/A32; deren Stand wird hier nicht mit-committet.

## 2026-12-12: Projektleitungs-Hinweis Verhältnisse/Risiko — A29/A31/A32 zugeordnet, 4 Lücken vermerkt

- **Zuordnung (PM-Prüfung):** State-Verhältnisse (KO-Puffer/ATR, Restweg vs. Gebühren/PnL, Haltedauer, Drawdown) → A29 (Baum, Gate-2-Übernahme offen); Hebel/Stake/Exit/Reward/BC-Dosierung → A32 (geplant, ohne Freigabe gesperrt); TF-getrennte + OOT-Auswertung → A29/A31/A32 (Auswahl nur Validation). Entscheidung im [Entscheidungslog](/entscheidungen/log.md) festgehalten; **keine** Änderung an A30-Scope/`env.py`.
- **Offene Lücken:** geglättete Trade-Statistik im State, Drawdown-Dauer, formale Promotions-/Abbruchregeln, systematische Out-of-Ticker-Checks über AAPL/AMZN hinaus — als Prüfpunkte für A31-Gate 2 bzw. A32-Freigabe vorgemerkt.
- **A30:** P6-Report erhält per Nachtrag an den `experimenter` einen Einordnungs-Abschnitt (KO-Dauer empirisch je Hebel/Zeitrahmen; keine ATR-/Zertifikat-Aussage in A30).

## 2026-12-12: A30 — Paket P5 abgeschlossen (Voll-Lauf), P6 läuft

- **P5 (experimenter, vom PM nachgefahren):** `run_a30_ko.py` + Integrationstests T30.29–T30.33 — Gesamtsuite **39 tests OK** (34 + 5 Integration). Voll-Lauf über alle 27 Dateien: `a30_per_entry.csv` mit 432.000 Einträgen (54.000 Bars × 8 Kombinationen), Summaries 24/216/8, Survival primär (46.944 Zeilen) + Horizonte je Ticker (216), `data_manifest.json` (27×2.000 Bars, 0 Drops, SHA-256 je Datei). PM-Sicherung: Code/Tests/Manifest/Summary-CSVs committet; `a30_per_entry.csv` (54 MB) bewusst nicht committet — deterministisch per Runner regenerierbar (Zweitlauf byte-identisch).
- **Start:** P6 (Report/Grafiken `make_a30_report.py`, liest nur die P5-CSVs) an `experimenter`; danach P7 Abnahme-Nachrechnung (`tester`) und erst nach grünem Testergebnis Commit/Push des A30-Baums.

## 2026-12-12: A32 — Planung abgeschlossen, auf `geplant` gesetzt (Freigabe ausstehend)

- **Plan (planner):** TDD-Plan P0–P8 mit T1–T23 in der Aufgaben-Datei geschärft (Codebelege §1, Referenz/Stop-Regeln §2, gestaffelte Kandidatenmatrix §3 mit 48 neuen Läufen, Befehlsmuster/Run-Namen und Bericht/Grafik §5, Konflikte §6); als belegte Lücken ausgewiesen: `--trade-penalty` No-Op im KO-Pfad (kein OFAT unter `--env ko`), `--mid-target-exit` nur protokollierend, Stake-OFAT bündelt Ökonomie + Reward-Skale, `high_lev_ko_penalty` erst ab Hebel ≥ 60.
- **Entscheidungen:** D1–D5 nach Planner-Empfehlung per Eintrag 2026-12-12 im Entscheidungslog entschieden (`v8b`, `trade_penalty`-Ausschluss, gestaffelt 48 statt ~144, Screening 60, Hebel {22,30}/{60,80}/{30}); D6 Freigabe nur Projektleitung, offen.
- **Status:** `geplant`, Phase `2 Planung`; `freigabe` weiterhin **nicht** gesetzt (fail-closed) — Umsetzung erst nach `freigabe: true` durch die Projektleitung. Keine Läufe ausgeführt, kein Code geändert.

## 2026-12-12: A31 — Freigabe erteilt (Gate 1), Planung läuft

- **Freigabe:** Projektleitung setzte `freigabe: true` über den Menschen-Kanal; keine Wellenzuordnung → Aufgaben-Gate erfüllt. **Gate 2 (Übernahme nach `rl_trader/`) bleibt geschlossen** — gesonderte Freigabe erforderlich.
- **Planung:** `planner` erstellt die TDD-Pakete (Kennzahlen-Herkunft, 80x/BE-Diagnose, Bericht/Grafik, optionaler Gate-2-Block); danach PM auf `geplant` + Coder-Beauftragung nur für die Auswertung.

## 2026-12-12: A31 — Folge-Aufgabe zu A29 angelegt (C1-Auswertung test/oot, Freigabe ausstehend)

- **Anlage:** A31 auf Anweisung der Projektleitung angenommen (A30 war bereits vergeben: KO-Dauer). Inhalt: Auswertung der eingefrorenen C1-Läufe (`a29_c1_1h`/`a29_c1_15m`) auf `test`/`oot` (AAPL, AMZN) je Timeframe/Ticker, Diagnose 100 % 80x / 0 BE-Stops (AAPL vs. AMZN, NVDA/GOOG/V), aktualisierter A29-Bericht + 300-DPI-Grafik mit den 4 Pflichtbausteinen.
- **Gates:** Gate 1 = A31-Freigabe (fehlt, fail-closed) für die Auswertung; Gate 2 = gesonderte Freigabe für jede Übernahme nach `rl_trader/` (wird nicht mit erteilt). Keine neuen Läufe, Bestandsschutz inkl. P0-Golden.
- **Status:** `offen`, Phase `1 Konzeption`; Planung durch `planner` folgt. Telegram-Konfiguration (`config.json`) fehlt → Meldung im Chat.

## 2026-12-12: A30 — Pakete P3+P4 abgeschlossen (Aggregation + Kaplan-Meier), P5 gestartet

- **P3 (coder):** `ko_aggregate.py` + Tests T30.21–T30.25 (5 OK); Summary-Ebenen Primär (24) / je Ticker (216) / gepoolt Kerzen (8) mit Feld-Konstanten (`PRIMARY_FIELDS` etc.), Anteilen mit Nenner `n_einstiege` und KO-only-Lagewerten (`None` bei `n_ko=0` bzw. gepoolten Minuten).
- **P4 (coder):** `ko_survival.py` + Tests T30.26–T30.28 (+Zusatztests, 7 OK); diskrete Kaplan-Meier-Tabelle (`KM_FIELDS`), Horizonte 1/5/20/60 und Median-Überleben, zensierte korrekt im Risikoset. Gesamtsuite P1–P4 vom PM nachgefahren: **34 tests OK**, `env.py`/`train_rl.py`/`eval_rl.py` unverändert.
- **Start:** P5 (Voll-Lauf über 27 Dateien + Manifest, T30.29–T30.33) an `experimenter` — inkl. 1-Datei-Benchmark und ggf. Vektorisierung vor dem Voll-Lauf; danach P6 Report/Grafiken, P7 Abnahme-Nachrechnung (`tester`).

## 2026-12-12: A30 — Paket P2 abgeschlossen (Kern-Messfunktion), P3+P4 gestartet

- **P2 (coder):** `ko_measure.py` + `tests/test_ko_measure.py` (T30.09–T30.20); Gesamtsuite 22 tests OK (PM-Nachfahren). Per-Entry-Schema mit 18 Feldern eingefroren (je Bar 8 Records: Hebel 20/30/40/50 × long/short).
- **Plan-Korrektur (PM, nachgerechnet/acceptiert):** Zwei Erwartungswerte im Plan waren falsch — T30.13 Hebel 40 = 3 statt 2 (Low 97,9 über Barriere 97,5 in Bar 1), T30.20 Short/50 = 2 statt 3 (High 102 = Barriere, Gleichheit = KO). Fixtures unverändert, Plan-Tabelle berichtigt, Monotonie bleibt gewahrt.
- **Start:** P3 (Aggregation/Perzentile, `ko_aggregate.py`, T30.21–T30.25) und P4 (Kaplan-Meier, `ko_survival.py`, T30.26–T30.28) parallel an `coder`; danach P5 Voll-Lauf (`experimenter`).

## 2026-12-12: A30 — Paket P1 abgeschlossen (Dateninventur/Guard), P2 läuft

- **P1 (coder):** `ko_data.py` + `tests/test_ko_data.py` im isolierten Baum `rl_trader/experiments/20261212_a30_ko001/`; T30.01–T30.08 (+2 Zusatztests) grün — vom PM unabhängig nachgefahren (10 tests OK). `resolve_raw_dir` spiegelt `env._find_data_root` (Projekt-`raw_data/`), Inventur über die 9×3-Matrix mit Hash/Zählern, `load_series` nur `t,o,h,l` mit gezählter Transformation; Plausibilisierung: 27×2.000 = 54.000 Bars, 0 Drops. `env.py`/`train_rl.py`/`eval_rl.py` unverändert.
- **Stand:** P2 (Kern-Messfunktion) läuft parallel weiter; danach P3+P4, dann P5–P7.

## 2026-12-12: A30 — Freigabe erhalten, Umsetzung gestartet (P1+P2 parallel)

- **Freigabe:** Projektleitung hat `freigabe: true` in der App gesetzt (im Ticket und per API verifiziert, keine Wellen-Zuordnung → Aufgaben-Gate erfüllt). Status durch PM auf `in Umsetzung`, Phase `4 Umsetzung`.
- **Start:** `coder` beauftragt mit P1 (Dateninventur/Guard, `ko_data.py`, T30.01–T30.08) und P2 (Kern-Messfunktion, `ko_measure.py`, T30.09–T30.20) parallel — eigene Moduldateien im isolierten Verzeichnis `rl_trader/experiments/20261212_a30_ko001/`, eingefrorene Schnittstellen aus dem Plan. P3–P7 folgen sequenziell nach den Gates.

## 2026-12-12: A30 — Planung abgeschlossen, auf `geplant` gesetzt (Freigabe ausstehend)

- **Plan (planner):** 7 Pakete P1–P7 (Dateninventur/Guard `ko_data.py` → Kern-Messfunktion `ko_measure.py` → Aggregation/Perzentile → Kaplan-Meier-Überleben → Voll-Lauf 27 Dateien + Manifest → Report/Grafiken → Abnahme-Nachrechnung), alle Priorität hoch, ~22 h zuzüglich Laufzeit; P1–P4 parallelisierbar (eigene Moduldateien, eingefrorene Schnittstellen), P5–P7 sequenziell. 33 TDD-Testfälle T30.01–T30.33 mit Handwerten in der Aufgaben-Datei (keine Doppelpflege).
- **Klärungen:** Rohspalten einstellig real `t,o,h,l` (+ ignorierte `c,v,…`, Beleg `env.py:467-494`); **Pfadkorrektur:** Rohdaten liegen in `raw_data/` im Projekt-Root (27 Dateien × 2.000 Zeilen = 54.000 Bars → 432.000 Per-Entry-Records), nicht unter `rl_trader/raw_data/` — Loader spiegelt `_find_data_root` der `env.py`, keine Datenkopie. Konventionen: `bars_to_ko = j−i+1` inkl. Einstiegskerze, Barriere inklusiv, Zensur mit `obs_bars`, `elapsed_min` = Kalenderzeit bis Kerzenende (Annahme `t` = Kerzenstart, AN1–AN7 im Plan offengelegt).
- **Status:** `geplant`, Phase `2 Planung`; `freigabe` weiterhin **nicht** gesetzt (fail-closed, s. Eintrag unten) — Umsetzung erst nach `freigabe: true` durch die Projektleitung in der App.

## 2026-12-12: A30 — Bitte um stellvertretendes Freigeben abgelehnt (Menschen-Recht, fail-closed)

- **Projektleitung (im Chat):** Kein Zugriff auf die App vom Telefon aus; Bitte, die Freigabe stellvertretend für sie zu setzen.
- **PM:** Abgelehnt und dokumentiert — `freigabe` setzt ausschließlich die Projektleitung über die App (`POST /api/freigabe`, Menschen-Kanal); die KI setzt `freigabe` nie (KI-Weg `meta.setzen`/`POST /api/meta` liefert 403; ein Setzen per Hand oder per Aufruf des Menschen-Kanals durch die KI wäre die Umgehung genau dieser Schutzregel). Das Feld bleibt nicht `true`, A30 gilt weiter als nicht freigegeben; die Planung durch `planner` läuft unverändert weiter, die Umsetzung startet erst nach der Freigabe durch die Projektleitung in der App selbst.
- **App-Check:** Server lauscht auf allen Schnittstellen (Port 5000); vom Telefon ist die App aus dem hiesigen Netz offenbar nicht erreichbar — Zugangsweg (weitergeleiteten URL/VPN) mit der Projektleitung klären statt das Gate zu umgehen.

## 2026-12-12: A30 — Freigabe im Chat erklärt, Gate in Datei noch nicht erfüllt (fail-closed)

- **Projektleitung (im Chat):** „A30 ist freigegeben“ erklärt, jedoch **kein Zugriff auf die einzelnen Tickets** in der App.
- **Prüfung (PM):** App-Server läuft (Port 5000, `/api/aufgaben` und `/api/file` für A30 liefern 200, A30 in der Übersicht sichtbar); in der Aufgaben-Datei ist `freigabe` aber **nicht** `true` (API: `freigabe: false`). Nach der Freigabe-Regel gilt A30 damit weiterhin als **nicht freigegeben** (fail-closed) — die KI setzt `freigabe` nie selbst und nutzt den Menschen-Kanal (`POST /api/freigabe`) nicht stellvertretend.
- **Folge:** Planung durch `planner` läuft weiter (TDD-Pakete/Testfälle); die Umsetzung startet erst, sobald das Feld durch die Projektleitung in der App auf `freigabe: true` gesetzt ist. Die Chat-Erklärung ist hier und in der Aufgabe dokumentiert, ersetzt das Feld aber nicht.

## 2026-12-12: A30 — KO-Dauer je Hebel angelegt (Konzeption bestätigt, Freigabe ausstehend)

- **Anlage:** A30 auf Anweisung der Projektleitung angenommen: Zeit bis zum Knockout für Hebel 20/30/40/50 über alle Zeitrahmen (5Min/15Min/1Hour) messen. Dazu US-9 und F23; Aufgabe `wissen/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md`.
- **Klärungen (Projektleitung bestätigt):** Einstieg hypothetisch zum Open jeder Kerze, Long+Short getrennt, je Hebel 20/30/40/50; KO = reine Preisbarriere (Abstand 1/Hebel, Long `Low ≤ Einstieg×(1−1/Hebel)`, Short `High ≥ Einstieg×(1+1/Hebel)`), ohne Gebühren/Spread/SL/TP; Daten = alle 27 Rohdateien in `rl_trader/raw_data/` (9 Ticker × 3 Zeitrahmen); Auswertung = Verteilung (Median/Mittel/p10/p90, Anteile ≤1/5/20/60 Kerzen) + Überlebenskurve, Einstiege ohne KO zensiert ausgewiesen.
- **Status:** `offen`, Phase `1 Konzeption`, **keine Freigabe gesetzt** (fail-closed) — `planner` plant granular nach TDD, Umsetzung erst nach Menschen-Freigabe. Isolierte Ablage `rl_trader/experiments/<datum>_a30_ko001/` geplant, keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py`.

## 2026-12-12: A29 — Paket 6/8 abgeschlossen, zur Abnahme vorgelegt

- **Paket 6:** 4 Hauptläufe (C0/C1 × 1Hour/15Min, 100 Iterationen, Seed 42, BC-Warmstart, OOT AAPL+AMZN) Exit 0, kein Flat-Kollaps; Auswahl nur über `val`: C1 (Ratio an) gewinnt je TF (1Hour +2146.69 vs. +2060.08 $; 15Min −349.18 vs. −465.76 $). Test/OOT gemischt (OOT zugunsten C0), ohne Gegensteuerung dokumentiert. Scheine überall 100 % 80x, BE-Stops 0.
- **Paket 8:** Tester PASS (232 Tests, 40 Eval-Dateien je Lauf, Manifest-Werte exakt, Generator `Vollständig: True` Exit 0, PNG 4800×1350 @ ~300 DPI, Hash-Probe 122/122 Bestandsdateien unverändert). Manifest+Reports committet: `35a5c72`; Run-Artefakte gitignored im Baum.
- **Status:** `zur Abnahme` — Abnahme durch die Projektleitung ausstehend. Zurückkopieren der Baum-Module nach `rl_trader/` ist eine gesonderte Entscheidung (nicht Teil von A29).
- **Meldung:** Telegram-Konfiguration (`config.json`) fehlt → Status im Chat.

## 2026-12-12: A29 — Re-Review/Re-Test PASS, Paket 6 Hauptläufe gestartet

- **Re-Review:** Alle K1/K2/M1–M5/G1–G3-Befunde geschlossen → freigegeben für Pakete 1–5/7 (nur Kosmetik-Reste).
- **Re-Test:** 232 passed (A29: 40), Generator leer/synthetisch/Baum-Standard wie erwartet, Isolation sauber. Baumstand gesichert: `0bbe762`.
- **Paket 6:** `experimenter` beauftragt — Manifest mit C0 (ohne Ratio) vs. C1 (mit `--a29-ratio`) je `1Hour`/`15Min`, 100 Iterationen, Seed 42, OOT AAPL+AMZN; Auswahl nur über `val`; Generator nur mit eingefrorenen C1-Läufen.

## 2026-12-12: A29 — Pakete 1–5/7 getestet (PASS), Review-Fixes an Coder zurück

- **Tester:** Gesamtsuite im Baum 227 passed, A29-Tests 35/35, Smoke/Reporting/Isolation PASS (Bericht erwartungsgemäß `UNVOLLSTÄNDIG`, Paket 6 offen). Baumstand gesichert: Commit `c6eeb3c`.
- **Review:** Pakete 1–5 freigabefähig; Paket 7 nicht abnahmefähig — K1 Multi-Run (nur erster Eval-Ordner), K2 Panel-1-Serienvermischung, M1–M5 (Guard-Default, Panel-3-Achsen, Panel-2-TF-Mischung, Vollständigkeit, Nullen statt „–").
- **Nächster Schritt:** `coder`-Nachbesserung K1/K2 + M1–M5/G1/G3 mit neuen Tests; danach Re-Review/Test. Hauptläufe (Paket 6) erst danach.

## 2026-12-12: A29 — Umsetzung gestartet (isolierter Baum, Coder beauftragt)

- **Anweisung:** A29 in eigenem Verzeichnisbaum mit kopierten Dateien umsetzen und sofort starten.
- **Baum:** `rl_trader/experiments/20261212_a29_ratio001/` — Kopien von `env.py`/`train_rl.py`/`eval_rl.py` (+ lokale Imports/Test-Helfer); Originale und A28-Bäume unberührt. Läufe/Reports im Baum (`runs/a29_*`, `reports/`).
- **Status:** `in Umsetzung`, Phase `4 Umsetzung`, `freigabe: true`; Serien-Gate durch Isolation ersetzt (Entscheidungslog). `coder` beginnt mit Paket 1 (Daten-Guard, T29.01–T29.04), dann Pakete 2–5/7 per TDD; Hauptläufe (Paket 6) erst nach Review/Test und gesonderter PM-Beauftragung.

## 2026-12-12: A29 — Planung abgeschlossen, auf `geplant` gesetzt

- **Plan:** 8 sequenzielle TDD-Pakete (Dateninventur/Guard → Ratio-Features → Schein/Reward → Train-Wiring/Smoke → Eval-Aggregate → Läufe 1Hour/15Min+OOT → Reporting → Abnahme), 35 Testfälle T29.* + 7 Checks R29.* in der Aufgaben-Datei.
- **Klärungen:** Keine A29-Presets/Schwellen im Repo (opt-in Ratio-Block, keine neuen Festwerte); ml4t-Quelle `ml4t_tol2` 18/18 (15Min-`prepared_data` nur 2/18 → fail-closed Guard); OOT = AAPL+AMZN nach Datenverfügbarkeit.
- **Status:** `geplant`, Phase `2 Planung`, `freigabe: true` (keine Welle). Coder-Start erst sequenziell nach A28/A26 (Serien-Gate, gleiche Dateien) — PM beauftragt gesondert.

## 2026-12-12: A29 — Freigabe erteilt, Planung läuft

- **Freigabe:** Projektleitung setzte `freigabe: true` über den Menschen-Kanal; keine Wellenzuordnung → Aufgaben-Gate erfüllt.
- **Planung:** `planner` (Modell-Override `opencode-go/muse-ember-1.1-free`, Standardmodell nicht verfügbar) erstellt die TDD-Pakete; danach setzt der PM auf `geplant`.
- **Sequenz:** Coder-Start erst nach fertigem Plan und nicht parallel zu A26/A28-Änderungen an `env.py`/`train_rl.py`/`eval_rl.py`.

## 2026-12-12: A29 — Strategie- & Verhältnis-Optimierung angelegt (Freigabe ausstehend)

- **Anlage:** A29 auf Anweisung der Projektleitung angenommen: Verhältnis-Features im State (KO-Puffer/ATR, Restweg zu Mitte/SMA-Cross zu PnL/Gebühren, Haltedauer, Drawdown), Schein-Wahl 22x/30x/60x/80x, getrennte Auswertung `1Hour` vs. `15Min` + OOT (AAPL + weiterer Ticker), Pflicht-Reporting `a29_report.md` + `a29_comparison.png` (300 DPI). Dazu US-8 und F22; Aufgabe `wissen/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md`.
- **Status:** `offen`, Phase `1 Konzeption`, **keine Freigabe gesetzt** (fail-closed) — Planung folgt, Umsetzung erst nach Menschen-Freigabe und sequenziell zu A26/A28 (gleiche Dateien).
- **Ist-Stand bei Anlage:** `prepared_data/*_15Min*` für alle 9 Ticker vorhanden; in `rl_trader/runs/` noch kein `15Min`-/`a29_*`-Run. Feature-Vollständigkeit und vorbestimmte A29-Schwellen prüft der `planner`; Lücken werden dokumentiert, nicht erfunden.
- **Meldung:** Telegram-Konfiguration (`config.json`) fehlt → Status im Chat.

## 2026-12-12: A28 — Paket 1 abgeschlossen, Läufe auf Nutzerwunsch pausiert

- **Ergebnis Paket 1:** Config/CLI und Run-Isolation unter `rl_trader/experiments/20261212_a28_p1_cfg001/`; Review ohne offene codebezogene Befunde, Tester 21/21 isolierte Tests PASS.
- **Commit/Push:** `e2a3177` (`Add isolated A28 config and run isolation package`).
- **Nutzeranweisung:** Programmierung fortsetzen und nach Fertigstellung anhalten. Bis zu weiterer ausdrücklicher Anweisung keine reale Daten-/Feature-Generierung, kein Training, keine Evaluation und keine Experimente/Sweeps. Synthetische Unit-Tests sind erlaubt.
- **Schutz:** Profil-Daten-Gate bleibt offen; gemeinsame Module, CSVs und Runs unverändert.
- **Nächster Schritt:** Paket 2 (isolierte Profil-/Split-Pipeline) wird nur programmatisch mit synthetischen Fixtures umgesetzt; echte Daten- und Feature-Generierung bleibt bis zu neuer menschlicher Anweisung pausiert.

## 2026-12-12: A28 — Freigabe erteilt, Paket 0 gestartet

- **Freigabe:** Projektleitung setzte `freigabe: true` über Business Management; keine Wellenzuordnung, daher Aufgaben-Gate erfüllt.
- **Paket 0:** Inventur abgeschlossen. Externer `/content/rl_trader/`-Pfad fehlt; repository-lokale CSVs/Profile und fehlende ML4T-/SMA-Feature-Daten sind dokumentiert.
- **Review:** Paket 1 hat High-Pfadescape und Medium-Partial-Run-Befunde; zurück an Coder für Pfad-/Symlinksicherheit, atomare Veröffentlichung und Code-Snapshot je Run. Coder meldete zunächst 11 isolierte Unit-Tests grün.
- **Nachreview:** Die drei ursprünglichen Befunde sind geschlossen; ein mittlerer Manifest-Drift-Befund bleibt. Coder erhält letzte Nachbesserung mit fail-closed Hashvergleich und Regressionstest. Repositoryweiter Git-Status weist nur das neue Experimentverzeichnis als untracked aus.
- **Arbeitsstatus:** A28 steht wieder auf `in Umsetzung`, `phase: 4 Umsetzung`; Paket 1 wird nachgebessert.
- **Schutz:** Profil-Daten-Gate bleibt vor Paket 2 offen. Keine Trainings-/Experimentläufe gestartet; bestehende Module und Daten unverändert.

## 2026-12-12: A28 — RL Mean-Reversion & systematische Parameter-Suche angelegt

- **Planung:** Sechs sequenzielle TDD-Pakete dokumentiert; A28 steht auf `geplant`, Freigabe ausstehend. Die konkreten Code-/Daten-/Testpfade sowie Sweep-Auswahlregeln müssen vor Umsetzung inventarisiert/fixiert werden. Keine Projekt-/TDD-Tests oder Experimente wurden ausgeführt.
- **Entscheidung:** Keine Unteraufgaben vorerst, weil Datei-/Schnittstellengrenzen noch nicht belegt sind; Pakete bleiben seriell in A28.
- **Anlage:** A28 über Business Management erstellt; Task und Index in Commit `fa17724` gepusht.
- **Schutz:** `freigabe: false`; keine Umsetzung, Datenläufe oder Änderungen an bestehenden Runs.
- **Projektwissen:** US-7, F21 und Randbedingungen für A28 in der Technischen Spec ergänzt; commits `9239506` und `fa17724`.

## 2026-12-12: A27 — Projekt-Subagenten auf gpt-6-luna umgestellt

- **Ergebnis** F20 auf `umgesetzt` gesetzt: alle fünf projektdefinierten Subagenten verwenden `opencode-go/gpt-6-luna`; das Hauptagentmodell blieb unverändert. US-6 erfüllt.
- **Verifikation** Tester: A27.T1–T4 PASS, T6 Scope-Abgrenzung PASS; `bash definitions/verify.sh .` erfolgreich, Abschnitt 2 bestätigt alle fünf Agentdateien. T7 bestätigt den vollständigen Endzustand ohne weitere offene Aufgabe mit Dateikonflikt; historische Einzelschritt-Atomarität ist durch den einzelnen A27-U1-Coder-Auftrag und den vollständigen finalen Diff belegt, aber unabhängig nur eingeschränkt rekonstruierbar.
- **Abschluss** A27 nach Review und Test als abgeschlossen markiert; `duckdb-docs` global nicht installiert, nicht blockernd.
- **Beleg** Commit `f65d9c3`.

## 2026-12-12: QMD-Embeddings aktiviert, OKF-Skill global installiert

- **Update** QMD: `qmd pull` hat die drei Modelle geladen (embeddinggemma-300M, Query-Expansion-1.7B, Qwen3-Reranker-0.6B; ca. 2,2 GB unter `~/.cache/qmd/models`); `qmd embed` erzeugt die Vektoren für die 59 Wissensdokumente. Damit stehen hybride Suche und Reranking zur Verfügung (CPU-Modus).
- **Update** `okf-knowledge-base` liegt jetzt korrekt unter `~/.agents/skills/okf-knowledge-base` (vorher nur `/content/.agents/skills`); `definitions/verify.sh` Abschnitt 6 meldet den Skill als vorhanden.
- **Entscheidung** Kein `opencode-okf`-Plugin: es erzwingt `## YYYY-MM-DD` ohne Titel und widerspricht damit `AGENTS.md` (33 Fehlalarme).
- **Status** QMD-CLI 2.9.0 mit Modell-Cache; Skill-Frontmatter von `okf-knowledge-base`, `qmd-wissenssuche` und `graphify` valide. Keine Änderung an Projekt-Features oder Aufgaben.

## 2026-12-12: Tooling — QMD- und Graphify-Regeln in AGENTS.md, Setup-Skript und Verify-Abschnitte

- **Update** Die installierten Werkzeuge sind jetzt verbindlich verdrahtet: `AGENTS.md` hat die Abschnitte „Wissenssuche (QMD)" (erst suchen, dann gezielt lesen; `tools/qmd_wissen.py`) und „Code-Navigation (Graphify)" (Graph nur bei vorhandenem `graphify-out/graph.json`; `query`/`path`/`explain`/`def`/`callers`/`outline`, `DATEI:NAME` bei Mehrdeutigkeit, `--update` nach Code-Änderungen, `rg` als Fallback).
- **Neu** `tools/graphify_setup.sh`: best-effort und idempotent — findet die CLI (GRAPHIFY_BIN → PATH → ~/.local), installiert per `uv tool install graphifyy` (Fallback pipx), baut nur bei fehlendem Graphen `extract . --code-only` mit `GRAPHIFY_BACKEND=none`, `--update` aktualisiert inkrementell; 11 Tests in `tools/tests/test_graphify_setup.py` (Fake-CLI, kein Netz).
- **Novum** `definitions/verify.sh` meldet in den neuen Abschnitten „8) Wissenssuche (QMD, optional)" und „9) Code-Graph (Graphify, optional)" nur `✓`/`!`; der Exit-Code bleibt unverändert.
- **Status** Installiert und grün: Graphify 0.9.129, Graph (3647 Knoten/9164 Kanten), QMD 2.9.0 mit Index, Skills `graphify` und `qmd-wissenssuche`; `graphify-out/` und `.qmd/` gitignored. Keine Änderung an Projekt-Features oder Aufgaben.

## 2026-11-29: A26 V9 Planung abgeschlossen (Freigabe ausstehend)

- **Update** Planner-Plan für A26/V9 übernommen: 10 Pakete (V9.000–V9.010), 25 Testfälle (V9.T1–T25), Datei-Konfliktmatrix, Wellen/ kritischer Pfad, harte Stopps und Erfolgskriterien. Seriell zwingend: alle `env.py`-Pakete; parallel möglich: Train-Wiring (V9.005) und Eval-Wiring (V9.006) ab V9.001.
- **Befund (Risikoschranke)** Gegenprobe auf den realisierten V8B-Trades: Der unbedingte 2,67-Block hätte Test 22 Trades/8 KOs/**+1094 $** und OOT 15/5/**+985 $** Netto entfernt; die Konjunktion „ratio ≥ 2,67 **und** `entry_ko_atr < 1,75`“ entfernt Test 5/4 bei ≈0 $. Der 20-$-Fee-Filter ist nahezu inert (Median-Edge 216/270 $).
- **PM-Entscheidungen** V9a (unbedingter 2,67-Block) bleibt Hauptlauf gemäß Projektleitungs-Definition; V9b nur als vorab registrierte Fallback-Variante nach Freigabe. OOT = AAPL-only; Fee-Schwelle 20 $; Cap implementiert, im Preset aus; Feature-ID F19.
- **Status** `geplant`, Phase `2 Planung`, `aktuell: "PM: Planung abgeschlossen, Freigabe ausstehend"`. **Keine Freigabe gesetzt** — Umsetzung/Test erst nach Menschen-Freigabe.

## 2026-11-29: A26 V9 angenommen (Test später)

- **Creation** A26 „V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V" auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) angelegt. Ansatz: extremes MR-Setup (`entry_mr_ratio >= 2,67`) und zu geringen KO-Puffer (`ko_dist_atr`) gezielt blocken, Übertrading/Fee-Frass über einen kostenbewussten Einstiegsfilter begrenzen — **kein** breites Downgrade guter 2,0–2,67-Setups (V8A-Lehre) und **kein** BE/Trail (V7C-Lehre). Run-Isolation `rl_trader/runs/v9_v6mid_1h`, bestehende Runs `v2_*` bis `v8c_*` bleiben unberührt.
- **Status** `task_status: geplant`, Phase `2 Planung`, `aktuell: "PM: Aufgabe angenommen, Planung läuft; Umsetzung erst nach Freigabe"`. **Keine Freigabe gesetzt** (fail-closed): Die Projektleitung bereitet die Aufgabe vor und führt den Test später durch.
- **Angelegt** User Story [US-5](/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md), Feature [F19](/features/f19-experiment-v9-ko-gebuehren-begrenzung.md), Aufgabe [A26](/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md) mit vorläufigen Testfällen V9.T1–T25 (der `planner` schärft die TDD-Planung).

## 2026-11-29: A25 V8C abgeschlossen

- **Update** A25 (V8C: Kombinierter Lauf aus gezieltem Gate und spätem BE/Trail) abgeschlossen. Run `rl_trader/runs/v8c_v6mid_1h` (100 Iter, Seed 42, `--variant v8c`, 1Hour/ml4t, 200 $, 10 $/Order): Val +0.85 % / +682.81 $ / MaxDD 2.57 %; Test **−1.85 % / −1483.45 $** / MaxDD 4.10 % (schlechtester Ticker 5.65 %) / 53 Trades / 12 KOs (22.6 %) / 10 BE-Stops / 38 gated / 29 blocked; OOT-AAPL **+6.92 % / +691.52 $** / MaxDD 7.46 % / 32 Trades / 7 KOs (21.9 %). Test je Ticker: MSFT −2.47 % (1 KO, 3 BE), NVDA −1.53 % (3/4 KOs = 75 %), GOOG −3.47 % (2 KOs), V −4.20 % (1 KO).
- **Befund** V8C ist handelsmetrisch **identisch zu V8** (`by_ticker_*` byte-gleich), weil V8 Gate und späten BE/Trail bereits vollständig enthielt; V8C ergänzt ausschließlich die **nicht blockierende** `risk_cycle`-Diagnose. Im Report (§6/§7) und in F18 ehrlich als solcher benannt, nicht als neuer Effekt verkauft. Das Risikoziel (KO-Rate/MaxDD) ist erreicht, der Ertrag nicht.
- **Review** A25.002–A25.005 **FREIGEGEBEN** (2 Doku-Präzisierungen; 3 optionale Testschärfungen T17/T19/T2-Klammer laufen separat). Tests final **192 passed, 0 failed**; `py_compile` OK. Belege: Commits `f460719`, `03dad9a`, `531f025`, `5afb032`; Report `rl_trader/reports/v8_variants_1h.md`, Figur `reports/figures/f18_v8c_net_by_ticker.png`. A25 auf `abgeschlossen` / `8 Abgeschlossen`, Feature F18 auf `umgesetzt`. Push/Commit durch PM; Telegram `config.json` fehlt → im Chat dokumentiert.

## 2026-11-29: A23 Nachtests abgeschlossen

- **Update** A23 endgültig abgeschlossen: Nachtests A23.T1–T22 in `rl_trader/tests/test_v8a_risk_cycle.py` — 22 passed; Gesamtsuite 192 passed, 0 failed; Commit `149916e`. Behoben: T16 V8A-Train-Log-Kennungen, T19 Eval-Metrics/Log/Report-Parameter, T20 `max_*`-Aggregation (Maximum statt Summe), T21 bedingte `openAtEnd`-Spalte. Obs-Layout 68 (V8A, `mid_mode=v6`) vs. 60 (Neutral/Legacy) getrennt geprüft. Keine Runs überschrieben; die gespeicherten Eval-Artefakte in `runs/v8a_v6mid_1h/eval/` bleiben unverändert (Re-Eval-Probe nach `/tmp/opencode/v8a_verify`). OOT-Netto-Rundung vereinheitlicht: Report und `eval_summary` nennen 376 $ (exakt 375.6863246157904 USD). A23 auf `abgeschlossen` / `8 Abgeschlossen`, Feature F16 bleibt `umgesetzt` und ist nachtestgeprüft.

## 2026-11-29: A24 V8B abgeschlossen

- **Update** A24 (V8B: späterer/moderaterer BE/Trail-Schutz) abgeschlossen. Run `rl_trader/runs/v8b_v6mid_1h` (100 Iter, Seed 42, CPU, 1Hour/ml4t, 200 $, 10 $/Order, `lev_gate=False`): Val +1.69 % / +1349.51 $ / MaxDD 4.16 % / 66 Trades / 20 KOs; Test −0.29 % / −234.14 $ / MaxDD 5.35 % / 79 Trades / 25 KOs / 10 BE-Stops; OOT-AAPL +21.04 % / +2103.90 $ / MaxDD 11.53 % / 39 Trades. Test je Ticker: MSFT +11.11 %, NVDA −11.85 %, GOOG −5.36 %, V −4.64 %, AMZN +8.22 %. Review A24.002–004 erst NACHBESSERUNG, nach Fix `d2bcbcd` FREIGEGEBEN. Tests: 80 passed in den drei V7-Testdateien; volle Suite 169 passed / 4 failed (nur unversionierter A23-WIP, `test_v8a_risk_cycle.py` T16/T19/T20/T21). Report/KB mit Commit `857ce90`; Overwrite-Guard schützt Eval-Ausgaben (`--allow-run-overwrite` nötig); Telegram `config.json` fehlt → im Chat dokumentiert.

## 2026-11-29: A23 für Nachtests wieder geöffnet

- **Update** Projektleitung hat A23 trotz zuvor dokumentiertem Abschluss für gezielte Nachtests wieder geöffnet. Die Verifikation startet in einer separaten neuen Testdatei: eigenständige A23.T1–T22, getrennte Prüfung von V8A (`mid_mode=v6`, `obs_dim=68`) und Neutral-/Legacy (60) sowie Vereinheitlichung der OOT-Netto-Rundung (exakt 375.6863246157904 USD; Report 375, `eval_summary` 376) vor der finalen Meldung. Keine parallelen Änderungen gemeinsamer Produktionsdateien zu A24.003; A23 steht mit Status `in Umsetzung`, Phase `3 Umsetzung` und `aktuell: "coder: A23.T1–T22 als separate pytest-Datei ausformulieren"` unter Laufende Aufgaben. Bestehende Run- und Ergebnisartefakte bleiben unverändert.

## 2026-11-29: A23 V8A abgeschlossen

- Implementierung `risk_cycle` in `rl_trader/env.py`, Train-/Eval-Wiring, Run `v8a_v6mid_1h` (Training + Eval), Report `rl_trader/reports/v8a_v6mid_1h.md`, KB aktualisiert.

## 2026-11-29

- **Update** A21.008 abgeschlossen: Doku/KB/Push & Telegram. Feature `f14` Stand aktualisiert (Abschlussbericht Vier Bausteine + Generator + `validate_report` 0 Fehler + 127 Tests). Entscheidungslog: neuer Eintrag A21. Aufgaben-Ergebnisse ergänzt. Push nach GitHub durchgeführt. Telegram-Meldung nicht möglich (`config.json` fehlt) → im Chat dokumentiert.

## 2026-11-29

- **Update** A21 abgeschlossen: Pflicht-Dokumentation Text + Bild & Wirkungsanalyse. Generator `rl_trader/generate_experiment_charts.py` (21 Chart-Specs, matplotlib Agg, deterministische PNGs), Zentralreport `rl_trader/reports/abschlussbericht.md` (je Experiment vier Bausteine, Index, Caption-Metadaten Run:/Split:/Skript:), 21 Figuren in `rl_trader/reports/figures/`. Parser/Validator `parse_experiment_sections`/`validate_report`. Tests `test_generate_experiment_charts.py` 11 passed; Gesamtsuite rl_trader 127 passed. Feature f14 auf umgesetzt; A21 im Aufgaben-Index als abgeschlossen.

## 2026-11-29

- **Update** A19 abgeschlossen: Regime- & ATR-Analyse NVDA/V. Lesendes Skript `rl_trader/analyze_regime_atr.py` (15 Tests; Gesamtsuite 116 passed) plus Detailreport `rl_trader/reports/v7_regime_atr_nvda_v.md` und Report Abschnitt 10. Befunde: NVDA Test Net -727 $, KO 7/12 (58,3 %); V Test Net -494 $, KO 4/9 (44,4 %); KOs konzentrieren sich in High-Vol-Regimen (ATR-Perzentil 0,64/0,70 vs. Non-KO 0,41/0,50). 4 Schwellen-Hypothesen für V7A/V7B/V7C dokumentiert. Bestehende Runs unverändert.

## 2026-11-29

- **Update** A22 abgeschlossen: Experiment V8 (gezieltes MR-/KO-Gate + späterer BE/Trail). Code: `env.py` (`gate_max_mr_ratio`, `gate_block_mr_ratio`, MR-Kriterium in `_lev_gate_allows`, Blockschwelle in `_resolve_lev_gate`), `train_rl.py` (Preset `v8`, CLI-Flags), `eval_rl.py` (Laden + Log). Run `v8_mr_latebe_1h` (100 Iter, Seed 42): OOT +6.92 % / Net 692 $ / MaxDD 7.46 % / KOs 7 (21.9 %); Test -1.85 % / -1483 $. Report `rl_trader/reports/v8_mr_latebe_1h.md`, KB f15 auf umgesetzt. Tests 116 grün.

# Update-Log Wissensdatenbank

<!-- Einträge neueste zuerst; Format: ## YYYY-MM-DD (ISO-Datum), darunter Stichpunkte mit **Update**/**Creation**/**Deprecation** -->
## 2026-11-29

- **Update** A18 abgeschlossen: Test V7C kombinierter Lauf (Gate + Break-Even/Trailing). Run `v7c_v6mid_1h`: 100 Iter, Seed 42, `--oot-tickers AAPL,NVDA,MSFT`, 101 Tests grün. Ergebnis: Test -0.99 % (Net -596 $), OOT (3 Ticker) +6.03 % (Net +1809 $, MaxDD 8.32 %), KOs 62/147 (42.2 %), BE-Stops 32/147 (21.8 %), Lev-Gated 114/147 (77.6 %). Checkpoint/Eval bestätigen `lev_gate=True` + `be_trail=True`. Diagnose: BE/Trail trunciert MSFT-Gewinner; A15-Report-Zahlen stale ersetzt. Report Abschnitt 9, Features f13, Aufgabe A18 aktualisiert.


## 2026-11-29

- **Update** A17 abgeschlossen: Test V7B isoliert (Break-Even-/Trailing-Schutz). Run `v7b_v6mid_1h`: 100 Iter, Seed 42, 84 Tests grün. Ergebnis: Test +0.16 % (Net +127 $), OOT-AAPL +25.59 % (Net +2559 $, MaxDD 6.41 %), BE-Stops 10/33 OOT (30.3 %), BE-Arming 16/33. NVDA/V Test Net -727 $ / -494 $, KO-Raten 58.3 % / 44.4 %. Report Abschnitt 8, Features f13 aktualisiert.
- **Update** A16 abgeschlossen: Test V7A isoliert (Hebel-/Regime-Gate). Run `v7a_v6mid_1h`: 100 Iter, Seed 42, 84 Tests grün. Ergebnis: Test -1.10 % (Net -878 $), OOT-AAPL +13.90 % (Net +1390 $, MaxDD 6.49 %), KOs 23/70 Test (32.9 %) / 15/38 OOT (39.5 %), lev_gated 55 Test (78.6 %) / 26 OOT (68.4 %), lev_blocked 0, BE-Stops 0. NVDA Test Net -675 $, KO-Rate 70.0 %. Report Abschnitt 9, Features f13 aktualisiert.

## 2026-11-28

- **Creation** Wissensdatenbank (OKF) für prepareTraining angelegt: Projektstruktur, Regeln, Subagenten, App und Werkzeuge übernommen.
- **Creation** Historische Umsetzung in 8 Features (f1–f8) und 8 abgeschlossene Aufgaben (A1–A8) dokumentiert (Status „abgeschlossen"), basierend auf `arbeit.md` und vorhandenem Code/Artefakten.
- **Creation** Feature f9 (RL-Experimente & Regime-Filter) und Aufgabe A9 dokumentiert (Bericht `rl_trader/reports/v2_ml4t_1h_regime_filter.md`).
- **Creation** Feature f10 und Aufgaben A10–A12 dokumentiert (eval_3ways-Gewinner baseline_opt/sma_auto_opt/ml4t_opt mit Metriken).
- **Update** A13 abgeschlossen: RL V6 (neue Mean-Reversion-Mitte, 3 Varianten) — P0–P5, 45 Tests grün; bestes Ergebnis v6_mid_base/ratio OOT +11.93 % / Net 3579 $; Report `rl_trader/reports/v6_mid_1h.md`.
- **Update** A14 abgeschlossen: KO-/Hebel-Disziplin & Testsplit-Diagnose. v6_mid_ko_cap (60x): OOT +9.36 % / Net 2809 $ / MaxDD 10.14 % / KOs 43.2 %. v6_mid_safe_lev (30x): OOT -2.25 % / Net -674 $ / KOs 11.5 %. Fazit: reine Hebel-Deckelung löst Dilemma nicht; dynamisches KO-Management empfohlen. Report `rl_trader/reports/v6_mid_ko_1h.md`.
- **Update** A15 abgeschlossen: RL V7 (drei Varianten V7A/V7B/V7C) — P0-P5, 84 Tests grün. V7b (BE/Trail) beste V7: Test +0.49 % / OOT +10.44 % / Net 3131 $ / MaxDD 10.58 % / KOs 43.4 %. V7a/V7c: OOT +7.67 % / 2300 $ / MaxDD 8.56 %. Keine Variante übertrifft v6_mid_base (+11.93 % / 3579 $). Report `rl_trader/reports/v7_variants_1h.md`.
- **Creation** `features.md` und `aufgaben/index.md` auf den aktuellen Stand gebracht.
