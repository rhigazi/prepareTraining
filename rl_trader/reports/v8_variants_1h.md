# V8: Varianten auf v6_mid_base (1Hour, ml4t)

## 1. Ziel & Basis

Basis aller V8-Varianten ist `v6_mid_base` (Einstieg→Gegenextrem-Mitte, 1Hour, ml4t, 200 $, 10 $/Order): OOT **+11.93 %** / Net **3579 $** / MaxDD 12.18 % / KOs 83 (45.4 %, 3 Serien AAPL/NVDA/MSFT) / Test **−2.02 %** / Net −1211 $ (6 Serien, A15-Auswertung).

Ziel der V8-Reihe: KO-Rate und MaxDD senken, den Testsplit entlasten und Gewinner wie MSFT weniger stark durch einen zu frühen Break-Even/Trail begrenzen. V8 isoliert das gezielte MR-/KO-Gate, V8A ergänzt die Risiko-/Zyklus-Diagnose, V8B isoliert den späteren/moderateren BE/Trail-Schutz ohne Gate. V8C kombiniert Gate und späten BE/Trail und ergänzt die Risiko-/Zyklus-Diagnose als nicht blockierende Beobachtung.

Gemeinsam: 1Hour, ml4t, V6-Mitte, `--mid-mode v6 --mid-target-exit --mr-only`, BC-Warmstart 20k/8 Epochen + Anchor 0.5, 100 Iterationen, Seed 42, 8 Envs, Rollout 128, Episode 256. Eval-Splits val / test / oot (OOT-Ticker = AAPL, sofern nicht anders angegeben).

## 2. Varianten

| Variante | Run | Mechanismus | Flags |
|---|---|---|---|
| v8 | `v8_mr_latebe_1h` | Gezieltes MR-/KO-Gate + späterer BE/Trail: 80x nur bei ausreichendem KO-Puffer; Downgrade 80→60 bei `entry_mr_ratio > 2.0`, Block ab ≥ 2.67; BE/Trail später (0.65 / 15 $ / 1.5 ATR) | `--variant v8` |
| v8a | `v8a_v6mid_1h` | Wie V8, zusätzlich zustandsbehaftete Risiko-/Zyklus-Diagnose (Verlust-/KO-Serien, Bars seit Equity-Peak, geschlossene vs. offene Positionen), nicht blockierend | `--variant v8a` |
| v8b | `v8b_v6mid_1h` | Nur späterer/moderaterer BE/Trail-Schutz, **kein** Hebel-Gate (`lev_gate=False`) | `--variant v8b --be-trigger-progress 0.65 --be-fee-cover-usd 15 --trail-atr 1.5` |
| v8c | `v8c_v6mid_1h` | Kombination aus gezieltem MR-/KO-Gate (V8A) und spätem/moderatem BE/Trail (V8B), inkl. nicht blockierender Risiko-/Zyklus-Diagnose | `--variant v8c` (Gate 2.0/2.67 + 1.0/0.8/3.0, Fallback 60→30; BE 0.65 / 15 $ / 1.5 ATR, `risk_cycle`) |

## 3. V8 – Ergebnisse (rl_agent)

| Split (Serien) | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Val (8) | +0.85 % | 2.57 % | 38 | 50.0 % | 20.5 | 11 | 28.9 % | 10 | 13 | 6 | 650 | 1332.81 | 682.81 | 0.49 | 60x:28 / 80x:10 |
| Test (8) | −1.85 % | 4.10 % | 53 | 43.4 % | 15.8 | 12 | 22.6 % | 10 | 20 | 10 | 940 | −543.45 | −1483.45 | 1.73 | 60x:38 / 80x:15 |
| OOT (1, AAPL) | +6.92 % | 7.46 % | 32 | 50.0 % | 19.7 | 7 | 21.9 % | 8 | 14 | 5 | 570 | 1261.52 | 691.52 | 0.45 | 60x:23 / 80x:9 |

V8 senkt die KO-Rate deutlich, blockt aber viele 80x-Setups (`lev_gated` 28 Val / 38 Test / 23 OOT) und verliert dadurch OOT-Ertrag. Details: `rl_trader/reports/v8_mr_latebe_1h.md`.

## 4. V8A – Ergebnisse (rl_agent)

| Split (Serien) | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Val (8) | +1.85 % | 2.61 % | 37 | 51.4 % | 22.1 | 11 | 29.7 % | 14 | 0 | 0 | 630 | 2108.01 | 1478.01 | 0.30 | 60x:28 / 80x:9 |
| Test (8) | −1.97 % | 4.65 % | 50 | 32.0 % | 17.4 | 17 | 34.0 % | 13 | 0 | 0 | 830 | −747.09 | −1577.09 | 1.11 | 60x:35 / 80x:15 |
| OOT (1, AAPL) | +3.76 % | 9.63 % | 30 | 40.0 % | 26.0 | 8 | 26.7 % | 10 | 0 | 0 | 520 | 895.69 | 375.69 | 0.58 | 60x:23 / 80x:7 |

V8A ergänzt gegenüber V8 nur Zähler/Trade-Log-Felder (nicht blockierend); der Run ist eigenständig trainiert, daher weichen Trades und Metriken ab. Details: `rl_trader/reports/v8a_v6mid_1h.md`.

## 5. V8B – Ergebnisse (rl_agent)

### 5.1 Aggregat und je Timeframe

Alle Splits laufen ausschließlich auf **1Hour**; `by_timeframe_*` enthält je Split genau eine Zeile. Die Aggregatwerte sind daher zugleich die Timeframe-Werte.

| Split (Serien) | TF | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine | Größen |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Val (8) | 1Hour | +1.69 % | 4.16 % | 66 | 39.4 % | 16.9 | 20 | 30.3 % | 11 | 12 | 5 | 1120 | 2469.51 | +1349.51 | 0.45 | 80x:66 | 50 %:66 |
| Test (8) | 1Hour | −0.29 % | 5.35 % | 79 | 40.5 % | 13.3 | 25 | 31.6 % | 15 | 27 | 10 | 1330 | 1095.86 | −234.14 | 1.21 | 80x:79 | 50 %:79 |
| OOT (1, AAPL) | 1Hour | +21.04 % | 11.53 % | 39 | 43.6 % | 21.6 | 11 | 28.2 % | 9 | 13 | 4 | 670 | 2773.90 | +2103.90 | 0.24 | 80x:39 | 50 %:39 |

Exit-Verteilung: Val `close` 24 / `knockout` 20 / `mid_target` 11 / `eod` 6 / `be_stop` 5; Test `close` 28 / `knockout` 25 / `mid_target` 15 / `be_stop` 10 / `eod` 1; OOT `close` 15 / `knockout` 11 / `mid_target` 9 / `be_stop` 4.

### 5.2 Test je Ticker (8 Serien, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| AMZN | +8.22 % | 3.77 % | 11 | 45.5 % | 12.1 | 3 | 27.3 % | 4 | 3 | 0 | 190 | 1011.54 | +821.54 | 0.19 | 80x:11 |
| DIA | −0.61 % | 2.88 % | 5 | 60.0 % | 22.8 | 1 | 20.0 % | 1 | 3 | 1 | 90 | 28.80 | −61.20 | 3.12 | 80x:5 |
| GOOG | −5.36 % | 7.42 % | 11 | 18.2 % | 11.2 | 6 | 54.5 % | 2 | 3 | 0 | 160 | −375.87 | −535.87 | 0.43 | 80x:11 |
| JNJ | +2.83 % | 3.74 % | 12 | 50.0 % | 10.6 | 3 | 25.0 % | 2 | 5 | 3 | 210 | 492.98 | +282.98 | 0.43 | 80x:12 |
| JPM | −2.02 % | 3.68 % | 7 | 57.1 % | 17.9 | 2 | 28.6 % | 0 | 3 | 3 | 120 | −82.34 | −202.34 | 1.46 | 80x:7 |
| MSFT | +11.11 % | 2.34 % | 9 | 77.8 % | 18.1 | 0 | 0.0 % | 4 | 7 | 2 | 180 | 1290.54 | +1110.54 | 0.14 | 80x:9 |
| NVDA | −11.85 % | 13.03 % | 15 | 13.3 % | 11.6 | 6 | 40.0 % | 1 | 1 | 0 | 240 | −945.44 | −1185.44 | 0.25 | 80x:15 |
| V | −4.64 % | 5.94 % | 9 | 33.3 % | 10.0 | 4 | 44.4 % | 1 | 2 | 1 | 140 | −324.34 | −464.34 | 0.43 | 80x:9 |

### 5.3 OOT je Ticker (AAPL, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| AAPL | +21.04 % | 11.53 % | 39 | 43.6 % | 21.6 | 11 | 28.2 % | 9 | 13 | 4 | 670 | 2773.90 | +2103.90 | 0.24 | 80x:39 |

### 5.4 Wirkung des späteren/moderateren BE/Trail

Der Eingriff verschiebt ausschließlich den Schutzmechanismus, nicht die Einstiegslogik: BE/Trail armiert erst ab **65 %** des Wegs zur Mitte (statt 50 %), deckt **15 $** Gebühren (statt 20 $) und zieht mit **1.5 ATR** (statt 1.0 ATR) nach. Dadurch bleibt Trendgewinnern mehr Raum, während Verlierer später und weiter entfernt vom Einstieg geschützt werden.

Messbar: Im Test sinkt die BE-Stop-Quote gegenüber V7B von **23/73 (31.5 %)** auf **10/79 (12.7 %)** bei 27 Arming-Ereignissen; MSFT verbessert sich auf **+1110.54 $** (V7B: +947 $). Gleichzeitig steigen die KOs von 22/73 (30.1 %) auf 25/79 (31.6 %), und NVDA verliert **−1185.44 $** (V7B: −727 $). OOT-AAPL bleibt mit **+21.04 % / +2103.90 $** stark, liegt aber unter V7B (**+25.59 % / +2559.39 $**) und hat mit **11.53 %** einen höheren MaxDD als V7B (6.41 %). Die Mechanik wirkt also asymmetrisch: Sie hilft ruhigen Trendläufen (MSFT) und schadet volatilen Regimen (NVDA/GOOG), weil der Schutz dort zu spät greift.

![F17 V8B – Netto je Ticker (Test)](figures/f17_v8b_net_by_ticker.png)

*Abbildung: Netto-PnL je Ticker im Testsplit (rl_agent, 8 Serien, 79 Trades). x-Achse: Ticker (kategorial); y-Achse: Netto-PnL in US-Dollar nach 10 $/Order Gebühren; Balkenwerte aus `runs/v8b_v6mid_1h/eval/eval_metrics.json`.*

**Bild-Erklärung:** Das Diagramm zeigt die Streuung des Netto-Ergebnisses über die acht Test-Ticker. Der Testsummensaldo von **−234.14 $** entsteht aus zwei großen Gegenbewegungen: MSFT **+1110.54 $** (0 KOs, 7 Arming, 2 BE-Stops) und AMZN **+821.54 $** auf der Gewinnseite, NVDA **−1185.44 $** (6 KOs) und GOOG **−535.87 $** (6 KOs) auf der Verlustseite. Mechanismus: Ohne Hebel-Gate laufen alle Trades auf 80x; der späte BE/Trail lässt MSFT-Trends laufen, schützt NVDA/GOOG aber erst nach 65 % Weg zur Mitte – dort ist der KO bereits häufig eingetreten. Grenze: Eine Testperiode mit 79 Trades und acht Serien ist eine kleine Stichprobe; die Balken sind Punktwerte ohne Konfidenzintervall. Der Vergleich ist ein Soll-Ist-Bezug zum Testsaldo, keine Kausalitätsaussage und kein Handelssignal.

## 6. V8C – Ergebnisse (rl_agent)

### 6.1 Aggregat und je Timeframe

Alle Splits laufen ausschließlich auf **1Hour**; `by_timeframe_*` enthält je Split genau eine Zeile, die Aggregatwerte sind daher zugleich die Timeframe-Werte. `lev_gated` zählt die auf 60x herabgestuften Trades, `lev_blocked` die vom Gate blockierten Einstiege (kein Trade). MaxDD ist der Split-Mittelwert; der schlechteste Einzel-Ticker steht in Klammern.

| Split (Serien) | TF | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | lev_gated | lev_blocked | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine | Größen |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Val (8) | 1Hour | +0.85 % | 2.57 % | 38 | 50.0 % | 20.5 | 11 | 28.9 % | 10 | 13 | 6 | 28 (73.7 %) | 27 (71.1 %) | 650 | 1332.81 | +682.81 | 0.49 | 60x:28 / 80x:10 | 50 %:38 |
| Test (8) | 1Hour | −1.85 % | 4.10 % (5.65 %) | 53 | 43.4 % | 15.8 | 12 | 22.6 % | 10 | 20 | 10 | 38 (71.7 %) | 29 (54.7 %) | 940 | −543.45 | −1483.45 | 1.73 | 60x:38 / 80x:15 | 50 %:53 |
| OOT (1, AAPL) | 1Hour | +6.92 % | 7.46 % | 32 | 50.0 % | 19.7 | 7 | 21.9 % | 8 | 14 | 5 | 23 (71.9 %) | 22 (68.8 %) | 570 | 1261.52 | +691.52 | 0.45 | 60x:23 / 80x:9 | 50 %:32 |

Exit-Verteilung: Val `mid_target` 10 / `knockout` 11 / `be_stop` 6 / `close` 7 / `eod` 4; Test `close` 20 / `knockout` 12 / `mid_target` 10 / `be_stop` 10 / `eod` 1; OOT `close` 12 / `mid_target` 8 / `knockout` 7 / `be_stop` 5.

### 6.2 Test je Ticker (8 Serien, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | lev_gated | lev_blocked | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| AMZN | +0.85 % | 3.29 % | 8 | 37.5 % | 11.6 | 3 | 37.5 % | 3 | 2 | 0 | 3 | 3 | 130 | 215.11 | +85.11 | 0.60 | 60x:3 / 80x:5 |
| DIA | +0.31 % | 2.65 % | 6 | 66.7 % | 33.0 | 0 | 0.0 % | 2 | 4 | 1 | 6 | 0 | 120 | 150.70 | +30.70 | 0.80 | 60x:6 / 80x:0 |
| GOOG | −3.47 % | 5.14 % | 8 | 25.0 % | 12.8 | 2 | 25.0 % | 2 | 3 | 0 | 7 | 5 | 140 | −206.86 | −346.86 | 0.68 | 60x:7 / 80x:1 |
| JNJ | +0.14 % | 2.91 % | 7 | 57.1 % | 14.1 | 1 | 14.3 % | 2 | 2 | 1 | 6 | 2 | 130 | 143.66 | +13.66 | 0.90 | 60x:6 / 80x:1 |
| JPM | −4.47 % | 5.65 % | 7 | 42.9 % | 12.9 | 1 | 14.3 % | 0 | 3 | 3 | 3 | 3 | 130 | −317.32 | −447.32 | 0.41 | 60x:3 / 80x:4 |
| MSFT | −2.47 % | 3.66 % | 7 | 57.1 % | 16.4 | 1 | 14.3 % | 0 | 3 | 3 | 4 | 2 | 130 | −116.65 | −246.65 | 1.11 | 60x:4 / 80x:3 |
| NVDA | −1.53 % | 4.59 % | 4 | 25.0 % | 25.5 | 3 | 75.0 % | 0 | 1 | 1 | 4 | 10 | 50 | −102.57 | −152.57 | 0.49 | 60x:4 / 80x:0 |
| V | −4.20 % | 4.94 % | 6 | 33.3 % | 6.3 | 1 | 16.7 % | 1 | 2 | 1 | 5 | 4 | 110 | −309.51 | −419.51 | 0.36 | 60x:5 / 80x:1 |

### 6.3 OOT je Ticker (AAPL, rl_agent)

| Ticker | Return | MaxDD | Trades | Win-Rate | Ø Hold | KOs | KO-Rate | Mid-Exits | BE-Armed | BE-Stops | lev_gated | lev_blocked | Fees $ | Gross $ | Net $ | Fee/Gross | Scheine |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| AAPL | +6.92 % | 7.46 % | 32 | 50.0 % | 19.7 | 7 | 21.9 % | 8 | 14 | 5 | 23 | 22 | 570 | 1261.52 | +691.52 | 0.45 | 60x:23 / 80x:9 |

### 6.4 Wirkung der Kombination aus Gate und spätem BE/Trail

V8C aktiviert beide Mechanismen zugleich: Das Gate prüft den KO-Puffer und die Mean-Reversion-Dehnung, stuft 80x bei `entry_mr_ratio > 2.0` auf 60x herab und blockt Einstiege ab `entry_mr_ratio ≥ 2.67` (Fallback 60→30). Der BE/Trail-Schutz armiert erst ab **65 %** des Wegs zur Mitte, deckt **15 $** Gebühren und zieht mit **1.5 ATR** nach. Die `risk_cycle`-Diagnose zählt Verlust-/KO-Serien sowie Bars seit Equity-Peak, greift aber nicht blockierend in die Entscheidung ein.

Messbar: Im Test werden **38 von 53** Trades (71.7 %) auf 60x herabgestuft und **29 Einstiege** blockiert; 20 Trades armieren den BE, 10 enden als BE-Stop. Die Schein-Verteilung verschiebt sich vollständig auf 60x/80x (38/15), die 30x-Fallback-Stufe wird nicht genutzt. Die KO-Rate sinkt auf **22.6 %** (12/53), der mittlere Test-MaxDD auf **4.10 %** (schlechtester Ticker JPM 5.65 %). Der Preis dafür ist Ertrag: Gross **−543.45 $**, Net **−1483.45 $** und Fee/Gross **1.73** — das Gate blockt profitable 80x-Setups, während die verbleibenden Trades die Gebührenlast nicht verdienen. Im OOT (AAPL) bleibt das Bild positiv (**+6.92 % / +691.52 $**, MaxDD 7.46 %, KO-Rate 21.9 %), liegt aber deutlich unter v6_mid_base (+11.93 % / 3579 $).

V8C ist in den **Handelsmetriken identisch zu V8** (`by_ticker_*` byte-gleich, gleiche Trades/Returns/KOs): V8 trug Gate und späten BE/Trail bereits vollständig; V8C ergänzt nur die `risk_cycle`-Zähler, die das Handelsverhalten nicht verändern (`risk_cycle` ist diagnostisch). Der Unterschied zu V8B ist dagegen mechanisch: V8B hat kein Gate und deshalb mehr Trades, höhere KO-Rate und höheren MaxDD, aber auch den besseren Netto-Ertrag.

![F18 V8C – Netto je Ticker (Test)](figures/f18_v8c_net_by_ticker.png)

*Abbildung: Netto-PnL je Ticker im Testsplit (rl_agent, 8 Serien, 53 Trades). x-Achse: Ticker (kategorial); y-Achse: Netto-PnL in US-Dollar nach 10 $/Order Gebühren; Balkenwerte aus `runs/v8c_v6mid_1h/eval/eval_metrics.json` (`by_ticker_test.csv`).*

**Bild-Erklärung:** Das Diagramm zeigt die Streuung des Netto-Ergebnisses über die acht Test-Ticker. Der Testsummensaldo von **−1483.45 $** entsteht aus fünf Verlustträgern — JPM **−447.32 $**, V **−419.51 $**, GOOG **−346.86 $**, MSFT **−246.65 $** und NVDA **−152.57 $** — gegenüber nur drei positiven Tickern (AMZN **+85.11 $**, DIA **+30.70 $**, JNJ **+13.66 $**). Mechanismus: Das Gate senkt zwar die KO-Zahl (12/53 = 22.6 %), indem es 80x-Setups auf 60x herabstuft oder blockt, doch die verbleibenden Trades tragen die fixen 10 $-Gebühren nicht — bei 53 Trades sind das 940 $ Fees gegen nur −543.45 $ Gross. Der späte BE/Trail rettet einzelne Gewinner (DIA, JNJ), kann die Fee/Gross-Last von 1.73 aber nicht drehen. Grenze: Eine Testperiode mit 53 Trades und acht Serien ist eine kleine Stichprobe; die Balken sind Punktwerte ohne Konfidenzintervall. Der Vergleich ist ein Soll-Ist-Bezug zum Testsaldo, keine Kausalitätsaussage und kein Handelssignal.

### 6.5 Ehrlicher Befund V8C

- **Test:** **−1.85 % / −1483.45 $** bei 53 Trades, Win-Rate 43.4 %, Gross −543.45 $, Fees 940 $, Fee/Gross **1.73**; 12 KOs (22.6 %), 10 Mid-Exits, 20 BE-Armed, 10 BE-Stops. Der Testsplit bleibt klar negativ und entspricht exakt V8.
- **OOT (AAPL):** **+6.92 % / +691.52 $** / MaxDD **7.46 %** bei 32 Trades und 7 KOs (21.9 %). Positiv, aber nur ein Ticker und weit unter v6_mid_base (+11.93 % / 3579 $, 3 OOT-Ticker) sowie V7B (+25.59 % / 2559 $).
- **Kernziel:** Das Ziel „MaxDD/KO senken“ ist erreicht — Test-MaxDD **4.10 %** (schlechtester Ticker 5.65 %) und KO-Rate **22.6 %** gegenüber v6_mid_base (MaxDD 5.95 %, KO-Rate 40.9 %, Test 6 Serien). Der Ertrag leidet jedoch: Der Testsplit wird nicht positiv, der OOT-Netto bricht gegenüber der Basis ein.
- **Mechanik:** Gate und später BE/Trail wirken wie beabsichtigt auf das Risiko, aber das Gate ist zu restriktiv für den Ertrag: 29 von 53 Test-Einstiegen werden blockiert, 38 weitere auf 60x herabgestuft; nur 15 Trades laufen auf 80x. Die Kombination schützt also, handelt aber zu wenig und zu klein.

## 7. Vergleich vs. v6_mid_base, V7A, V7B, V7C, V8, V8A, V8B, V8C

Alle Werte aus den jeweiligen `eval_metrics.json` (V7A/B/C, V8, V8A, V8B, V8C: Test 8 Serien, OOT AAPL sofern nicht anders markiert; v6_mid_base aus dem A15-Report, Test 6 Serien / OOT 3 Serien). Die Serienanzahl ist mitgeführt, weil sie die Vergleichbarkeit begrenzt.

| Variante | Test-Serien | Test Return | Test Net $ | Test KOs | OOT-Ticker | OOT Return | OOT Net $ | OOT MaxDD | OOT KOs |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| v6_mid_base (A15) | 6 | −2.02 % | −1211 | 27 (40.9 %) | AAPL, NVDA, MSFT | +11.93 % | 3579 | 12.18 % | 83 (45.4 %) |
| V7A (Gate) | 8 | −1.10 % | −878 | 23 (32.9 %) | AAPL | +13.90 % | 1390 | 6.49 % | 15 (39.5 %) |
| V7B (BE/Trail) | 8 | **+0.16 %** | **+127** | 22 (30.1 %) | AAPL | **+25.59 %** | **2559** | 6.41 % | 8 (24.2 %) |
| V7C (Kombi) | 8 | −0.99 % | −596 | 9 (15.8 %) | AAPL, NVDA, MSFT | +6.03 % | 1809 | 8.32 % | 62 (42.2 %) |
| V8 (MR-Gate + late BE) | 8 | −1.85 % | −1483 | 12 (22.6 %) | AAPL | +6.92 % | 692 | 7.46 % | 7 (21.9 %) |
| V8A (V8 + Diagnose) | 8 | −1.97 % | −1577 | 17 (34.0 %) | AAPL | +3.76 % | 376 | 9.63 % | 8 (26.7 %) |
| **V8B (late BE, kein Gate)** | 8 | **−0.29 %** | **−234** | 25 (31.6 %) | AAPL | **+21.04 %** | **2104** | 11.53 % | 11 (28.2 %) |
| V8C (Gate + late BE + Diagnose) | 8 | −1.85 % | −1483 | 12 (22.6 %) | AAPL | +6.92 % | 692 | 7.46 % | 7 (21.9 %) |

**Einordnung:** V8B ist die beste V8-Variante im Testsplit (−0.29 % vs. V8/V8C −1.85 %, V8A −1.97 %) und beim OOT-Netto (+2104 $ vs. 692 $ / 376 $), bleibt aber hinter V7B (+0.16 % / +127 $ Test; +25.59 % / +2559 $ OOT) und beim MaxDD deutlich hinter V7A/V7B/V8/V8C (11.53 % vs. 6.41–7.46 %). V8C ist im Eval-Ergebnis identisch zu V8 (gleiche Trades, gleiche 53 Test-Trades, gleiche KO-Rate 22.6 %), weil V8 Gate und späten BE/Trail bereits enthielt und V8C nur die nicht blockierende `risk_cycle`-Diagnose ergänzt. Gegenüber V8B erkauft V8C den niedrigeren Test-MaxDD (4.10 % vs. 5.35 % im Mittel; schlechtester Ticker 5.65 % vs. 13.03 %) und die niedrigere KO-Rate (22.6 % vs. 31.6 %) mit einem um 1249 $ schlechteren Test-Netto und einem um 1412 $ schlechteren OOT-Netto. Gegenüber v6_mid_base ist der Testsplit besser, der OOT-Vergleich ist wegen 1 vs. 3 Tickern nicht direkt belastbar; auf AAPL-Basis liegt V8B (+2103.90 $) über dem v6-AAPL-Anteil (+1726 $), aber unter V7B-AAPL (+2559.39 $). Die älteren A15-Aggregate für V7A/V7B/V7C (6 Serien / 3 OOT-Ticker) sind in `reports/v7_variants_1h.md` dokumentiert und weichen wegen des anderen Eval-Scopes ab.

## 8. Fehler-/Regime-Notiz (NVDA, GOOG, V)

**V8C (Gate + später BE/Trail, Test):** NVDA **−1.53 %**, Net −152.57 $, **3/4 KOs (75.0 %)**, 4 Trades, **10 Blocks**, 1 BE-Armed, 1 BE-Stop. GOOG **−3.47 %**, Net −346.86 $, **2/8 KOs (25.0 %)**, 5 Blocks, 3 Arming, 0 BE-Stops. V **−4.20 %**, Net −419.51 $, **1/6 KO (16.7 %)**, 4 Blocks, 2 Arming, 1 BE-Stop. Gegenprobe MSFT **−2.47 %**, Net −246.65 $, **1/7 KO (14.3 %)**, **3 BE-Stops**, 2 Blocks, Fee/Gross 1.11. Die ATR-Analyse (`analyze_regime_atr.py`, Test) zeigt für die drei NVDA-KOs ein mittleres `entry_atr_pct` von **0.427** gegenüber **0.030** beim einzigen Non-KO und einen kleineren KO-Puffer (`min_ko_dist_atr` 1.328 vs. 2.866): Das Gate reduziert die Zahl der NVDA-Trades drastisch (10 Blocks bei nur 4 verbleibenden Trades), die verbleibenden Setups bleiben aber hochvolatil und werden zu 75 % geknockt. GOOG und V verlieren trotz gesenkter KO-Zahl über Fee/Gross (0.68 bzw. 0.36) und fehlende Gewinner; MSFT verliert bei Fee/Gross 1.11, weil 3 BE-Stops nur den Einstieg sichern und die 130 $ Fees nicht hereingeholt werden. Die Kombination schützt also die Breite (KO-Rate 22.6 %), löst aber das NVDA-Einzelrisiko nicht.

**V8B (ohne Gate, Test, Vergleich):**

- **NVDA (Test):** **−11.85 %**, Net −1185.44 $, **6/15 KOs (40.0 %)**, Win-Rate 13.3 %, MaxDD 13.03 %. Nur 1 Arming, 0 BE-Stops — der späte Trigger greift vor dem KO nicht. Die ATR-Analyse (`analyze_regime_atr.py`, Test) zeigt für KOs ein höheres `entry_atr_pct` (Mittel 0.658 vs. 0.530 bei Non-KO) und ein höheres `entry_mr_ratio` (3.70 vs. 2.78): NVDA-KOs clustern in volatilen, weit gedehnten Mean-Reversion-Setups. Ohne Gate laufen alle Trades auf 80x.
- **GOOG (Test):** **−5.36 %**, Net −535.87 $, **6/11 KOs (54.5 %)**, Win-Rate 18.2 %, MaxDD 7.42 %. 3 Arming, aber 0 BE-Stops — die Positionen werden geknockt, bevor der Schutz armiert. Der späte BE/Trail hilft GOOG nicht; hier braucht es eine Einstiegs-/Regime-Filterung, nicht nur einen späteren Exit.
- **V (Test):** **−4.64 %**, Net −464.34 $, **4/9 KOs (44.4 %)**, Win-Rate 33.3 %, MaxDD 5.94 %. 2 Arming, 1 BE-Stop. V verliert trotz moderater ATR vor allem über KOs und die Gebührenlast (Fee/Gross 0.43); die KO-Rate bleibt gegenüber V7B unverändert (44.4 %).
- **MSFT (Gegenprobe):** **+11.11 %**, Net +1110.54 $, **0/9 KOs**, Win-Rate 77.8 %, MaxDD 2.34 %. 7 Arming, 2 BE-Stops. Der späte Trigger und der weite Trail lassen den Trendlauf laufen — genau der beabsichtigte Upside-Effekt.

## 9. Ehrlicher Befund & Fazit

- **V8B – Test:** **−0.29 % / −234.14 $** bei 79 Trades, Win-Rate 40.5 %, 25 KOs (31.6 %), 10 BE-Stops (12.7 %). Der Testsplit bleibt leicht negativ; die Verbesserung gegenüber V8/V8A ist messbar, aber kein positiver Testsplit wie bei V7B (+0.16 % / +127 $).
- **V8B – OOT:** **+21.04 % / +2103.90 $** / MaxDD **11.53 %** bei 39 AAPL-Trades und 11 KOs (28.2 %). Stark, aber nur ein Ticker, höherer Drawdown als V7A/V7B/V8 und unter V7B-Netto.
- **V8C – Test:** **−1.85 % / −1483.45 $** bei 53 Trades, Win-Rate 43.4 %, Gross −543.45 $, Fees 940 $, Fee/Gross 1.73; 12 KOs (22.6 %), 10 Mid-Exits, 20 BE-Armed, 10 BE-Stops, 38 Gated / 29 Blocks. MaxDD **4.10 %** (schlechtester Ticker 5.65 %). Das Risikoziel ist erreicht, der Ertrag nicht.
- **V8C – OOT:** **+6.92 % / +691.52 $** / MaxDD **7.46 %** bei 32 AAPL-Trades und 7 KOs (21.9 %). Positiv, aber nur ein Ticker und deutlich unter v6_mid_base (+11.93 % / 3579 $) und V7B (+25.59 % / 2559 $).
- **Mechanik:** Der spätere/moderatere BE/Trail halbiert die BE-Stop-Quote und rettet MSFT-Upside in V8B; in V8C senkt das Gate KO-Rate und MaxDD, blockt aber 29 von 53 Test-Einstiegen und stutzt 38 weitere auf 60x. V8C ist numerisch identisch zu V8, weil V8 beide Mechanismen bereits enthielt und `risk_cycle` nur diagnostiziert. NVDA/GOOG/V bleiben die Problemfälle; ohne Gate laufen alle V8B-Trades auf 80x.
- **Konsequenz:** V8B ist als BE/Trail-Baustein brauchbar (besserer Ertrag als V8/V8A), V8C als Risiko-/MaxDD-Baustein (niedrigste KO-Rate und niedrigster Test-MaxDD der V8-Reihe), aber keiner der beiden liefert einen positiven Testsplit. Nötig ist eine weniger restriktive Gate-Kalibrierung (z. B. `gate_block_mr_ratio` > 2.67) bzw. eine NVDA/GOOG-spezifische Einstiegsfilterung, die den Ertrag nicht vollständig abschneidet.

Quellen: `rl_trader/runs/v8c_v6mid_1h/eval/` (`eval_metrics.json`, `by_ticker_*`, `by_timeframe_*`, `trades_*`), `rl_trader/runs/v8b_v6mid_1h/eval/`, `rl_trader/runs/v8_mr_latebe_1h/eval/`, `rl_trader/runs/v8a_v6mid_1h/eval/`, `rl_trader/runs/v7{a,b,c}_v6mid_1h/eval/`, `rl_trader/reports/v6_mid_1h.md`, `rl_trader/reports/v7_variants_1h.md`, `rl_trader/reports/v8_mr_latebe_1h.md`, `rl_trader/reports/v8a_v6mid_1h.md`. Lernkurve: `rl_trader/runs/v8c_v6mid_1h/learning_curve.png`.
