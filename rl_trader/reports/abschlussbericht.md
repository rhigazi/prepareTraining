# Abschlussbericht – Pflicht-Dokumentation Text + Bild & Wirkungsanalyse

## Index

- F1: reports/figures/f1_data_pipeline_overview.png
- F2: reports/figures/f2_model_training_loss.png
- F3: reports/figures/f3_hyperparameter_search.png
- F4: reports/figures/f4_annotation_quality.png
- F5: reports/figures/f5_production_bundles.png
- F6: reports/figures/f6_retraining_effect.png
- F7: reports/figures/f7_rl_prototype_pnl.png
- F8: reports/figures/f8_experiment_overview.png
- F9: reports/figures/f9_regime_filter_effect.png (Detail: reports/v2_ml4t_1h_regime_filter.md)
- F10: reports/figures/f10_eval_3ways_winner.png
- F11: reports/figures/f11_experiment_overview.png
- F12: reports/figures/f12_experiment_overview.png
- F13: reports/figures/f13_experiment_overview.png
- F15: reports/figures/f15_v8_ko_rate.png (Detail: reports/v8_mr_latebe_1h.md)
- F17: reports/figures/f17_v8b_net_by_ticker.png (Detail: reports/v8_variants_1h.md)
- F18: reports/figures/f18_v8c_net_by_ticker.png (Detail: reports/v8_variants_1h.md)
- F19: reports/figures/f19_v9_net_by_ticker.png (Detail: reports/v9_v6mid_1h.md)
- V6_mid_base: reports/figures/v6_mid_base_pnl_by_split.png (Detail: reports/v6_mid_1h.md)
- V6_mid_ko_cap: reports/figures/v6_mid_ko_cap_ko_rate_reduction.png (Detail: reports/v6_mid_ko_1h.md)
- V6_mid_safe_lev: reports/figures/v6_mid_safe_lev_leverage_safety.png (Detail: reports/v6_mid_ko_1h.md)
- V7A: reports/figures/v7a_gate_effect.png (Detail: reports/v7_variants_1h.md)
- V7B: reports/figures/v7b_ko_rate_by_variant.png (Detail: reports/v7_variants_1h.md)
- V7C: reports/figures/v7c_combined_effect.png (Detail: reports/v7_variants_1h.md)
- Regime-ATR: reports/figures/regime_atr_regime_atr_effect.png (Detail: reports/v7_regime_atr_nvda_v.md)

## Experiment: F1

### (1) Ausgangslage & Eingriff
Ausgangslage: Datenpipeline: Rohdaten → Prepared-Datensatz, NaN/Inf-Prüfung. Eingriff: Standardisierte Vorbereitung und Qualitätsfilter (NaN/Inf-Entfernung).

### (2) Wirkungs-Text
Wirkung: neutral – Datensätze 2000 → 1915 (−4.25 %), NaN/Inf 0; keine PnL-/Trades-Wirkung.

### (3) Bild
![F1](reports/figures/f1_data_pipeline_overview.png)

*Run: F1-Datenpipeline; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F1 Datenpipeline – Datenvolumen. Mechanismus: Vollständigkeits- und Konsistenzprüfung vor Modelltraining; fehlende/ungültige Zeilen werden entfernt. Grenze: nur Umfangs-Metrik, keine Modellwirkung; kleine Stichprobe, kein Handelssignal.

## Experiment: F2

### (1) Ausgangslage & Eingriff
Ausgangslage: Modelltraining (Turning-Point) auf Prepared-Daten. Eingriff: Training über 15 Epochen, Verlust-Tracking.

### (2) Wirkungs-Text
Wirkung: positiv – Train Loss 1.0486 → 0.9548 (−8.9 %); PnL/Trades noch nicht gemessen.

### (3) Bild
![F2](reports/figures/f2_model_training_loss.png)

*Run: F2-Modelltraining; Split: Train; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F2 Modelltraining – Trainingsverlust. Mechanismus: Gradientenbasierte Optimierung reduziert den Trainingsverlust monoton. Grenze: Trainingsverlust allein kein Generalisierungsmaß; kleine Stichprobe, kein Handelssignal.

## Experiment: F3

### (1) Ausgangslage & Eingriff
Ausgangslage: Hyperparameter-Suche über drei Stränge. Eingriff: Vergleich baseline_opt / sma_auto_opt / ml4t_opt.

### (2) Wirkungs-Text
Wirkung: neutral – Score baseline_opt 49.47 vs. ml4t_opt 41.18; PnL/Trades nicht anwendbar.

### (3) Bild
![F3](reports/figures/f3_hyperparameter_search.png)

*Run: F3-Hyperparam-Suche; Split: Val/Test; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F3 Hyperparameter-Suche – Score. Mechanismus: Grid-/Suchraum über Modellparameter; Score als Auswahlkriterium. Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.

## Experiment: F4

### (1) Ausgangslage & Eingriff
Ausgangslage: Annotation-Qualität der Event-Labels. Eingriff: Vergleich der Stränge nach Event-Präzision.

### (2) Wirkungs-Text
Wirkung: positiv – Event-Präzision 9.30 % → 17.75 %; PnL/Trades nicht anwendbar.

### (3) Bild
![F4](reports/figures/f4_annotation_quality.png)

*Run: F4-Annotation; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F4 Annotation – Event-Präzision. Mechanismus: ml4t-Feature-Set verbessert die Event-Erkennung gegenüber Baseline. Grenze: kleine Stichprobe; Annotation-Qualität ≠ Handelserfolg, kein Handelssignal.

## Experiment: F5

### (1) Ausgangslage & Eingriff
Ausgangslage: Produktions-Bundles: Feature-Anzahl pro Profil. Eingriff: Vergleich baseline / sma_auto / ml4t.

### (2) Wirkungs-Text
Wirkung: neutral – Features 16/11/18; PnL/Trades nicht anwendbar.

### (3) Bild
![F5](reports/figures/f5_production_bundles.png)

*Run: F5-Produktions-Bundles; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F5 Produktions-Bundles – Feature-Anzahl. Mechanismus: Bündelung der Modell-/Feature-Artefakte für Produktion. Grenze: Feature-Anzahl allein keine Qualitätsaussage; kleine Stichprobe, kein Handelssignal.

## Experiment: F6

### (1) Ausgangslage & Eingriff
Ausgangslage: Re-Training: Val/Test/OOT-F1 und Hit-Raten. Eingriff: Re-Training mit ml4t-Features.

### (2) Wirkungs-Text
Wirkung: neutral – Val-F1 13.7 %, Test-F1 11.3 %, OOT-F1 11.7 %; Fees 0 $ (kein Trading).

### (3) Bild
![F6](reports/figures/f6_retraining_effect.png)

*Run: F6-Re-Training; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F6 Re-Training – Aktive Referenzmetriken. Mechanismus: Re-Training aktualisiert Modellgewichte auf neuen Daten; F1 als Gütemaß. Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.

## Experiment: F7

### (1) Ausgangslage & Eingriff
Ausgangslage: RL-Prototyp (PnL). Eingriff: RL-Agent auf Val/Test/OOT.

### (2) Wirkungs-Text
Wirkung: positiv – Net PnL Val 1758.58 $, Test 126.55 $, OOT 2559.39 $.

### (3) Bild
![F7](reports/figures/f7_rl_prototype_pnl.png)

*Run: F7-RL-Prototyp; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F7 RL-Prototyp – Net PnL. Mechanismus: Reinforcement-Learning-Policy optimiert PnL über Reward-Signal. Grenze: kleine Stichprobe, Pfad-Abhängigkeit; kein Handelssignal.

## Experiment: F8

### (1) Ausgangslage & Eingriff
Ausgangslage: Experiment-Übersicht (Platzhalter-Chart). Eingriff: Dokumentation des Experiments.

### (2) Wirkungs-Text
Wirkung: neutral – PnL 0.0 $, Trades 1→2 (Übersicht).

### (3) Bild
![F8](reports/figures/f8_experiment_overview.png)

*Run: F8-Experiment; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F8 Experiment – Übersicht. Mechanismus: Zentrale Wirkung des Experiments als Übersichts-Chart. Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.

## Experiment: F9

### (1) Ausgangslage & Eingriff
Ausgangslage: RL-Regime-Filter (v2): OOT-Return. Eingriff: Regime-Filter vor Einstieg (ATR/MSFT-KO-Analyse).

### (2) Wirkungs-Text
Wirkung: positiv – OOT Return 6.80 % → 8.70 % (+1.90 pp).

### (3) Bild
![F9](reports/figures/f9_regime_filter_effect.png)

*Run: v2_ml4t_final; Split: OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F9 RL-Regime-Filter – OOT-Return. Mechanismus: Blockiert Short-Einstiege bei überdehnten Uptrends (d80/ATR > 5) und fordert ml4t-Confidence ≥ 0.65. Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.

## Experiment: F10

### (1) Ausgangslage & Eingriff
Ausgangslage: Eval-3Ways: Gewinner-Strang nach Score. Eingriff: Vergleich baseline_opt / sma_auto_opt / ml4t_opt.

### (2) Wirkungs-Text
Wirkung: neutral – Score 49.47/41.49/41.18; PnL/Trades nicht anwendbar.

### (3) Bild
![F10](reports/figures/f10_eval_3ways_winner.png)

*Run: F10-Eval-3Ways; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F10 Eval-3Ways – Gewinner (Score). Mechanismus: Bewertung der Stränge über gemeinsamen Score. Grenze: kleine Stichprobe; Score ≠ Handelserfolg, kein Handelssignal.

## Experiment: F11

### (1) Ausgangslage & Eingriff
Ausgangslage: Experiment-Übersicht (Platzhalter-Chart). Eingriff: Dokumentation des Experiments.

### (2) Wirkungs-Text
Wirkung: neutral – PnL 0.0 $, Trades 1→2 (Übersicht).

### (3) Bild
![F11](reports/figures/f11_experiment_overview.png)

*Run: F11-Experiment; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F11 Experiment – Übersicht. Mechanismus: Zentrale Wirkung des Experiments als Übersichts-Chart. Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.

## Experiment: F12

### (1) Ausgangslage & Eingriff
Ausgangslage: Experiment-Übersicht (Platzhalter-Chart). Eingriff: Dokumentation des Experiments.

### (2) Wirkungs-Text
Wirkung: neutral – PnL 0.0 $, Trades 1→2 (Übersicht).

### (3) Bild
![F12](reports/figures/f12_experiment_overview.png)

*Run: F12-Experiment; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F12 Experiment – Übersicht. Mechanismus: Zentrale Wirkung des Experiments als Übersichts-Chart. Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.

## Experiment: F13

### (1) Ausgangslage & Eingriff
Ausgangslage: Experiment-Übersicht (Platzhalter-Chart). Eingriff: Dokumentation des Experiments.

### (2) Wirkungs-Text
Wirkung: neutral – PnL 0.0 $, Trades 1→2 (Übersicht).

### (3) Bild
![F13](reports/figures/f13_experiment_overview.png)

*Run: F13-Experiment; Split: Gesamt; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F13 Experiment – Übersicht. Mechanismus: Zentrale Wirkung des Experiments als Übersichts-Chart. Grenze: Platzhalter-Chart, keine echten Run-Daten; kleine Stichprobe, kein Handelssignal.

## Experiment: F15

### (1) Ausgangslage & Eingriff
Ausgangslage: V8 MR-/KO-Gate + späterer BE/Trail-Schutz. Eingriff: Gezieltes Gate auf extreme MR-Spitzen (entry_mr_ratio), späterer BE/Trail.

### (2) Wirkungs-Text
Wirkung: positiv – KO-Rate V8 21.9 % vs. v6_mid_base 45.4 % (−23.5 pp); V7A 40.9 %, V7B 43.4 %.

### (3) Bild
![F15](reports/figures/f15_v8_ko_rate.png)

*Run: v8_mr_latebe_1h; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F15 V8 – KO-Rate nach Variante. Mechanismus: 80x nur bei ausreichendem KO-Puffer; Downgrade 80→60 bei entry_mr_ratio > 2.0; Block ≥ 2.67; BE/Trail später (0.65, 15 $, 1.5 ATR). Grenze: kleine Stichprobe, Regime-/Pfad-Effekte; kein Handelssignal.

## Experiment: F17

### (1) Ausgangslage & Eingriff
Ausgangslage: V8B: isolierter späterer/moderaterer BE/Trail-Schutz auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne Hebel-Gate. Eingriff: BE/Trail später armen (Trigger 0.65), Cover 15 $, Trail 1.5 ATR; lev_gate=False.

### (2) Wirkungs-Text
Wirkung: neutral – Test −0.29 % / Net −234 $ (BE-Stops 10/79 = 12.7 %); OOT +21.04 % / Net 2104 $ / MaxDD 11.53 %; MSFT +11.11 % / 0 KOs, NVDA −11.85 % / 6 KOs.

### (3) Bild
![F17](reports/figures/f17_v8b_net_by_ticker.png)

*Run: v8b_v6mid_1h; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F17 V8B – Netto je Ticker (Test). Mechanismus: Späteres Arming (65 % Weg zur Mitte) und weiterer Trail (1.5 ATR) lassen Trendgewinner länger laufen und halbieren die BE-Stop-Quote gegenüber V7B; Verlierer werden aber später geschützt, wodurch volatile Ticker (NVDA/GOOG) mehr KOs kassieren. Grenze: kleine Stichprobe (Test 79 Trades/8 Serien, OOT 39 Trades/1 Ticker), keine Gates, Regime-/Pfad-Effekte; kein Handelssignal.

## Experiment: F18

### (1) Ausgangslage & Eingriff
Ausgangslage: V8C: Kombination aus gezieltem MR-/KO-Gate (V8A) und späterem/moderaterem BE/Trail (V8B) auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order). Eingriff: Gate 80→60 bei entry_mr_ratio > 2.0, Block ab 2.67 (Fallback 60→30), BE/Trail ab 65 % Weg, Cover 15 $, Trail 1.5 ATR; risk_cycle-Diagnose aktiv.

### (2) Wirkungs-Text
Wirkung: neutral – Test −1.85 % / Net −1483 $ / MaxDD 4.10 % (schlechtester Ticker 5.65 %) / KOs 12 (22.6 %); OOT +6.92 % / Net 692 $ / MaxDD 7.46 % / KOs 7 (21.9 %); MSFT −2.47 % / 1 KO, NVDA −1.53 % / 3 KOs.

### (3) Bild
![F18](reports/figures/f18_v8c_net_by_ticker.png)

*Run: v8c_v6mid_1h; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: F18 V8C – Netto je Ticker (Test). Mechanismus: Das Gate blockt extrem gedehnte MR-Setups bzw. stuft 80x auf 60x herab, der späte BE/Trail sichert erst nach 65 % des Wegs zur Mitte; risk_cycle zählt Verlust-/KO-Serien und Bars seit Equity-Peak, greift aber nicht blockierend ein. Dadurch sinken KO-Rate und MaxDD, während der OOT-Ertrag gegenüber v6_mid_base deutlich leidet. Grenze: kleine Stichprobe (Test 53 Trades/8 Serien, OOT 32 Trades/1 Ticker), Regime-/Pfad-Effekte, risk_cycle rein diagnostisch; kein Handelssignal.

## Experiment: F19

### (1) Ausgangslage & Eingriff
Ausgangslage: V9: gezielter Einstiegs-/Kostenfilter auf v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), ohne Hebel-Gate und ohne BE/Trail. Eingriff: MR-Block setup-level ratio_ref >= 2.67 (gegen max. Hebel), KO-Puffer-Gate < 1.0 ATR per Cert, Fee-Gate expected Net <= 20 $ per Cert; Cap implementiert, im Preset aus (0).

### (2) Wirkungs-Text
Wirkung: negativ – Test −1.89 % / Net −1510.11 $ / MaxDD 3.32 % / KOs 11 (52.4 %) bei 21 Trades; OOT +5.97 % / Net +596.54 $ / MaxDD 4.98 % / KOs 1 (9.1 %) bei 11 Trades; Val −0.27 % / Net −216.45 $; Test 3 Blocks (12.5 %), OOT 0.

### (3) Bild
![F19](reports/figures/f19_v9_net_by_ticker.png)

*Run: v9_v6mid_1h; Split: Val/Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-12-20*

### (4) Bild-Erklärung
Zeigt: F19 V9 – Netto je Ticker (Test). Mechanismus: Die Filter greifen nur bei Einstiegsversuchen: MR-Block am Setup-Ratio, KO-Puffer und Expected-Net per Cert. Der Agent handelt im Voll-Lauf aber sehr wenig (Test 21 Trades) und ausschließlich 80x/50 %, sodass die Filter kaum auslösen (Test 3 Blocks: 2 MR, 1 Fee; NVDA/GOOG/V kein Block). NVDA (1 Trade, 1 KO, −110 $) und V (3 Trades, 2 KOs, −366.06 $) bleiben negativ; GOOG (+360.88 $, 3 Trades, 0 KO) positiv. Grenze: sehr kleine Stichprobe (Val 12, Test 21, OOT 11 Trades; 8/8/1 Serien, alle 80x/50 %), OOT AAPL-only, keine Signifikanz; Filterwirkung im Voll-Lauf kaum getestet; kein Handelssignal.

## Experiment: V6_mid_base

### (1) Ausgangslage & Eingriff
Ausgangslage: V6: Einstieg→Gegenextrem-Mitte (1h, ml4t), 80x-Hebel. Eingriff: Fixierte Mitte als Ziel (kein Ratio-Zwang).

### (2) Wirkungs-Text
Wirkung: positiv OOT – Net PnL 3579 $, Return +11.93 %; Test −1211 $; KO-Rate 45.4 %, MaxDD 12.18 %.

### (3) Bild
![V6_mid_base](reports/figures/v6_mid_base_pnl_by_split.png)

*Run: v6_mid_base; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V6 Mid-Base – PnL nach Split. Mechanismus: Rückwärts-Suche des Gegenextrems im Fenster der letzten zwei SMA-Schnittpunkte; Mitte fixiert beim Einstieg. Grenze: hohe KO-Rate/MaxDD, negativer Testsplit; kleine Stichprobe, kein Handelssignal.

## Experiment: V6_mid_ko_cap

### (1) Ausgangslage & Eingriff
Ausgangslage: V6-Basis mit 80x-Hebel (45.4 % KOs, MaxDD 12.18 %). Eingriff: Hebel-Deckelung auf 60x (kein 80x).

### (2) Wirkungs-Text
Wirkung: neutral – KO-Rate 45.4 % → 43.2 % (−2.2 pp); Test Net −1375 $ vs. −1211 $; MaxDD 6.04 %.

### (3) Bild
![V6_mid_ko_cap](reports/figures/v6_mid_ko_cap_ko_rate_reduction.png)

*Run: v6_mid_ko_cap; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V6 Mid-KO-Cap – KO-Rate. Mechanismus: Begrenzung des Hebels reduziert KO-Puffer-Abhängigkeit und MaxDD. Grenze: Netto sinkt im Test; kleine Stichprobe, kein Handelssignal.

## Experiment: V6_mid_safe_lev

### (1) Ausgangslage & Eingriff
Ausgangslage: V6-Basis mit 80x-Hebel. Eingriff: Konservativer Hebel (max 30x), sauberes Sizing.

### (2) Wirkungs-Text
Wirkung: positiv – KO-Rate 45.4 % → 11.5 % (−33.9 pp); MaxDD 12.18 % → 8.78 %; Win-Rate 34.8 % → 52.1 %.

### (3) Bild
![V6_mid_safe_lev](reports/figures/v6_mid_safe_lev_leverage_safety.png)

*Run: v6_mid_safe_lev; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V6 Mid-Safe-Lev – Sicherheit. Mechanismus: Niedrigerer Hebel vergrößert KO-Puffer und senkt MaxDD deutlich. Grenze: weniger Trades (48 vs. 66), Netto −1052 $; kleine Stichprobe, kein Handelssignal.

## Experiment: V7A

### (1) Ausgangslage & Eingriff
Ausgangslage: V6-Basis (OOT +11.93 %, 45.4 % KOs). Eingriff: ATR-/Regime-Gating (80x nur bei ausreichendem KO-Puffer).

### (2) Wirkungs-Text
Wirkung: positiv – KO-Rate 45.4 % → 40.9 %; Test Net −1211 $ → −104 $; Win-Rate 34.8 % → 54.1 %.

### (3) Bild
![V7A](reports/figures/v7a_gate_effect.png)

*Run: v7a_v6mid_1h; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V7A Gate – Effekt. Mechanismus: Gate auf KO-Distanz/ATR ≥ 1.0 und atr_pct ≤ 0.8, |dist80| ≤ 3.0; sonst Downgrade. Grenze: OOT-Netto sinkt (3579 $ → 2300 $); kleine Stichprobe, kein Handelssignal.

## Experiment: V7B

### (1) Ausgangslage & Eingriff
Ausgangslage: V6-Basis (OOT +11.93 %, 45.4 % KOs). Eingriff: Break-Even-/Trailing-Schutz Richtung Mitte.

### (2) Wirkungs-Text
Wirkung: positiv – KO-Rate 45.4 % → 43.4 %; Test Net −1211 $ → +297 $ (positiv).

### (3) Bild
![V7B](reports/figures/v7b_ko_rate_by_variant.png)

*Run: v7b_v6mid_1h; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V7B KO-Rate nach Variante. Mechanismus: BE/Trail ab 50 % Weg, Cover 20 $, Trail 1.0 ATR. Grenze: OOT-Netto 3131 $ < 3579 $; kleine Stichprobe, kein Handelssignal.

## Experiment: V7C

### (1) Ausgangslage & Eingriff
Ausgangslage: V6-Basis. Eingriff: Kombination V7A + V7B.

### (2) Wirkungs-Text
Wirkung: neutral – KO-Rate 45.4 % → 40.9 %; Test Net −104 $; OOT-Netto 2300 $.

### (3) Bild
![V7C](reports/figures/v7c_combined_effect.png)

*Run: v7c_v6mid_1h; Split: Test/OOT; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: V7C Kombi – Effekt. Mechanismus: Kombiniertes Gate + BE/Trail. Grenze: keine additive Verbesserung gegenüber V7A; kleine Stichprobe, kein Handelssignal.

## Experiment: Regime-ATR

### (1) Ausgangslage & Eingriff
Ausgangslage: Regime-/ATR-Analyse auf v7b (test). Eingriff: ATR-Perzentil-/Regime-Auswertung je Ticker.

### (2) Wirkungs-Text
Wirkung: negativ – Net PnL NVDA −727 $, V −494 $, GOOG −272 $; positiv MSFT +947 $, AMZN +724 $.

### (3) Bild
![Regime-ATR](reports/figures/regime_atr_regime_atr_effect.png)

*Run: v7b_v6mid_1h; Split: Test; Skript: generate_experiment_charts.py; Datum: 2026-11-29*

### (4) Bild-Erklärung
Zeigt: Regime-ATR – Effekt. Mechanismus: Ticker-/Regime-abhängige PnL-Verteilung; NVDA höchste KO-Rate (58.3 %). Grenze: kleine Stichprobe, Pfad-Abhängigkeit; kein Handelssignal.
