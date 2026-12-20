# Aufgaben

Alle Aufgaben liegen als eigene Dateien in diesem Verzeichnis. Das Format ist in [/projekt/phasen.md](/projekt/phasen.md) definiert; jede Aufgabe ist so dokumentiert, dass ein `coder` sie eigenständig abarbeiten kann.

# Offene Aufgaben

* [A41: Build-vs-Use — Optopsy-PoC & Backtest-Cross-Check für die Options-Simulation](a41-build-vs-use-optopsy-poc.md) — **abgeschlossen** (Abnahme Projektleitung 2026-12-20; isolierter PoC `/tmp/opencode/a41_optopsy`: optopsy 2.4.2 in eigener venv, DoltHub-Stichprobe 1.332 Zeilen, Schema-Adapter, S1/S2-Läufe, Lückenmatrix, Reviewer/Tester PASS; Empfehlung bestätigt: optionale Cross-Check-Engine, kein Projekt-Dependency, keine Codeübernahme; Bericht `build-vs-use-optopsy.md`; Abgleich mit A39 und DoltHub-Provenienz bleiben Folgepunkte)
* [A37: Thesis-Datenfundament & Machbarkeits-Gate (freie Quellen: DoltHub-options, Alpaca Basic, Yahoo Finance, SEC EDGAR)](a37-thesis-datenfundament-machbarkeit.md) — **zur Abnahme** (umgesetzt: 7 Quellen-Loader/Proxy/Gate-Module unter `vol_pipeline_standalone/src/vol_pipeline/sources/`, Register `config/data_sources.yaml`, Betriebsdoku `docs/THESIS_DATA_SOURCES.md`, 232 Tests grün, 21 fokussiert; Live-Gate alle Quellen ok, Urteile je These-Element `prüfbar` mit Einschränkungen, DoltHub-Provenienz ungeklärt → nur interne Forschung; Review/Tester bestanden; **DoltHub `post-no-preference/options` primär: EOD-Optionsketten 2019–2026 mit Bid/Ask/IV/Greeks**, Provenienz/Qualität im Gate prüfen; Yahoo-OHLCV 2021–2026; SEC-EDGAR-8-K-2.02; Alpaca Basic/Indicative ab Feb 2024 als Intraday-/Validierungsergänzung; CBOE nur VIX/Volumen; OptionsDX/Kaggle optional; keine bezahlten Daten; OOT AAPL/AMZN)
* [A38: IV-Event-Study & Regeldefinition (Pre-Earnings IV-Ramp, Post-Earnings IV-Crush)](a38-iv-event-study-regeldefinition.md) — **geplant** (Event-Study T-14…T+5, Proxy/IV getrennt; S1 Long Vol Pre-Earnings, S2 Short Premium Post-Earnings, S0 Baseline; Regeln pre-registriert)
* [A39: Optionsstruktur-, Journal- & Risikosimulation mit QuantLib (Extremstress < 1 %)](a39-optionsstruktur-journal-risikosimulation.md) — **geplant** (QuantLib==1.44.1; Journal-Vertrag nach Smolinski; IV-Zeit-/Underlying-Stopp; Extrem-Move- + IV-Schock-Repricing, Cap < 1 %, Circuit Breaker)
* [A40: Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These](a40-evidenz-gate-abschlussbericht.md) — **geplant** (Stichproben-/Power-Gate, Bootstrap/Permutation, Multiple-Testing, Splits + OOT, Urteil je These-Element)
* [A34: QMD-Metadata-Frontmatter reparieren (8 Dateien mit ungültigem YAML)](a34-qmd-metadata-frontmatter-reparieren.md) — **abgeschlossen** (8 `title:`/`description:`-Zeilen single-quotiert; YAML 8→0 Fehler, QMD 0 Metadata-Fehler, `verify.sh` Exit 0; T34.04-Auslegung ohne `qmd.metadata`-Scope von Projektleitung bestätigt; Abnahme durch Projektleitung 2026-12-13; Commit `2fd385b`)
* [A33: PM-Tool neue Version integrieren (wissen/ unverändert)](a33-pm-tool-neue-version-integrieren.md) — **zur Abnahme** (P0–P5 umgesetzt: `reviewer` P3 PASS nach Cleanup + `tester` P4 PASS — app/tests 1677/96, tools/tests 188/38, 0 failed, `verify.sh` Exit 0; Doku P5/F26 gesetzt; PM-Commit P6 erfolgt mit diesem Stand — Abnahme durch Projektleitung ausstehend)
* [A26: V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V](a26-v9-gezielte-ko-gebuehren-begrenzung.md) — **zur Abnahme** (Run `v9_v6mid_1h`: Val −0.27 %/−216.45 $, Test −1.89 %/−1510.11 $/11 KOs (52.4 %)/3 Blocks (12.5 %), OOT AAPL +5.97 %/+596.54 $/1 KO; Ticker-Ziel 1/3 verfehlt → negatives Kalibrierergebnis ohne Nachoptimierung; 230 Tests grün, Review+Tester PASS, Generator/Validator 0 Fehler; Commit `4411ce9`; Abnahme durch Projektleitung ausstehend)

# Laufende Aufgaben


# Abgeschlossene Aufgaben

* [A36: Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling)](a36-standalone-vol-pipeline.md) — **abgeschlossen** (Abnahme durch Projektleitung 2026-12-20; umgesetzt unter `vol_pipeline_standalone/`: 10 Module, Config/Schema/Contract, Inventur/Manifest, Stresstest/Circuit Breaker, 6-Schritt-Dry-Run, SEC-EDGAR-8-K-2.02-Importer, Alpha-Vantage-Adapter, News-Validator, Hybrid-A/B-Replay mit `session_proxy`/DST, Demo-SMA-Signale, deterministisches Reporting/PNG; 211 Tests passed, `-k real_data_root_readonly_optional` 1 passed, read-only Probelauf `/content/prepareTraining` Exit 0, keine Core-/Bestandsdaten-Änderungen, keine neuen Abhängigkeiten; Review-Befunde M1–M5/G1/G2 behoben, Re-Review freigabefähig; A37–A40/AP5 ausdrücklich nicht in A36; Commit `de6687d`)

* [A35: QMD-frage ohne Reranking nutzbar machen (--no-rerank im Wrapper, CPU-Umgebung)](a35-qmd-frage-no-rerank-cpu.md) — **abgeschlossen** (P0–P7 umgesetzt: `--no-rerank`-Flag + Auto-Fallback im Wrapper, 75 Tests grün, Funktionsproben S1/S2 Exit 0, BM25-`suche` unverändert, `verify.sh` Exit 0, Doku/Entscheidung/Log gepflegt; Abweichung T35.04: A33-Datei nicht in Top-Treffern wegen vorbestehendem Index 20/87 Embeddings — kein A35-Codefehler; pmTool bleibt lokal ohne Push; Abnahme durch Projektleitung 2026-12-20; Commit `c2290ed`)
* [A27: Subagenten auf gpt-6-luna umstellen](a27-subagenten-auf-gpt-6-luna-umstellen.md) — **abgeschlossen** (T1–T4/T6 bestanden; `definitions/verify.sh` erfolgreich; Commit `f65d9c3`; T8 optional, nicht ausgeführt)

* [A32: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte (Sweep + Bericht/PNG)](a32-bc-dosierung-stake-hebel-reward-sweep.md) — **abgeschlossen** (P0–P8 abgeschlossen: Sweep 47 Läufe + Finals, Bericht banner-frei, `tester` PASS 33/326 Tests; Abnahme durch Projektleitung 2026-12-20; Commit `7fabf12`)
* [A31: Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/](a31-c1-auswertung-test-oot-uebernahme.md) — **abgeschlossen** (Gate-1-Auswertung P1–P7: Review+Tester PASS 267 Tests, Bericht/Grafik aktualisiert; Abnahme durch Projektleitung 2026-12-20; Commit `f5b5890`; Gate 2 Übernahme nach `rl_trader/` bleibt geschlossen)
* [A30: Zeit bis zum Knockout je Hebel (20/30/40/50) über alle Zeitrahmen](a30-ko-dauer-je-hebel-zeit-bis-knockout.md) — **abgeschlossen** (Pakete P1–P7, 43 Tests; Voll-Lauf 432.000 Einträge über 27 Dateien, Report + 4 Figuren @300 DPI, Abnahme-Nachrechnung BESTANDEN 7/7; Abnahme durch Projektleitung 2026-12-20; Commit `ed58c40`)
* [A29: Strategie- & Verhältnis-Optimierung (1Hour vs. 15Min & Out-of-Ticker) mit Reporting-Lauf & Grafik](a29-strategie-verhaeltnis-optimierung-reporting.md) — **abgeschlossen** (Pakete 1–8, Tester PASS 232 Tests; C1 val-Sieger je TF; Bericht vollständig `35a5c72`; Abnahme Projektleitung 2026-12-12 — Tester-Nachprüfung lief bei Abnahme noch, Wiederöffnung bei Mangel vermerkt)
* [A28: RL Mean-Reversion & systematische Parameter-Suche](a28-rl-mean-reversion-systematische-parameter-suche.md) — **abgeschlossen** (Sweep Stufe 2: 1Hour `v8b`/`ml4t` Val +1,72 % / Test −0,59 % / OOT +20,23 %; 15Min negativ; Abnahme Projektleitung 2026-12-12)

* [A25: V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail](a25-v8c-kombinierter-lauf.md) — **abgeschlossen** (Run `v8c_v6mid_1h`: Test −1.85 % / −1483.45 $ / MaxDD 4.10 %, Val +0.85 % / +683 $, OOT-AAPL +6.92 % / +691.52 $; Review A25.002–005 freigegeben; 192 passed, 0 failed; Belege `f460719`, `03dad9a`, `531f025`, `5afb032`. Befund: Handelsmetriken identisch zu V8, V8C ergänzt nur die `risk_cycle`-Diagnose.)

* [A23: V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose](a23-v8a-mr-ko-gate-risiko-zyklus.md) — **abgeschlossen** (Nachtests A23.T1–T22: 22 passed; Gesamtsuite 192 passed, 0 failed; Commit `149916e`)

* [A24: V8B: Späterer BE/Trail-Schutz](a24-v8b-spaeterer-be-trail.md) — **abgeschlossen** (Run `v8b_v6mid_1h`: Test −0.29 % / −234 $, Val +1.69 % / +1350 $, OOT +21.04 % / +2104 $; Review nach Nachbesserung freigegeben; 80 V7-Tests, 192 passed / 0 failed im Endstand nach A23-Nachtests)
* [A21: Pflicht-Dokumentation Text + Bild & Wirkungsanalyse für alle Experimente](a21-pflicht-dokumentation-text-bild-wirkungsanalyse.md) — **abgeschlossen** (Generator 11 Tests grün, 21 Figuren, Abschlussbericht)
* [A19: Regime- & ATR-Analyse für NVDA und V auf Basis von v7b_v6mid_1h / v6_mid_base (1Hour)](a19-regime-atr-analyse-nvda-v.md) — **abgeschlossen** (Skript + 15 Tests, Report §10, Detailreport v7_regime_atr_nvda_v.md)
* [A1: Datenpipeline (Feature-Engineering)](a1-datenpipeline.md) — **abgeschlossen** (prepareTraining.py, prepare_sma5_data.py, ml4t_features.py, fib_features.py)
* [A2: Modelltraining (Turning Points)](a2-modelltraining.md) — **abgeschlossen** (train_turning_points.py, train_sma5_model.py, Notebook)
* [A3: Hyperparameter-/Feature-Suche](a3-hyperparameter-suche.md) — **abgeschlossen** (run_eval_3ways.py, run_ml4t_extremes_experiments.py, run_visual_opt_search.py, run_fib_opt_search.py, auto_optimize_extremes.py)
* [A4: Annotation & Validierung](a4-annotation-validierung.md) — **abgeschlossen** (annotate_extremes.py, extremes_tool.py, compare_sma5_tool.py)
* [A5: Produktions-Bundles & Inferenz](a5-produktions-bundles.md) — **abgeschlossen** (build_production_bundles.py, production_common.py, predict_production.py, run_batch_3models.py)
* [A6: Re-Training mit Gate](a6-retraining-gate.md) — **abgeschlossen** (retrain_production.py)
* [A7: RL-Trading-Prototyp](a7-rl-trading.md) — **abgeschlossen** (rl_trader/env.py, train_rl.py, eval_rl.py)
* [A8: Projektmanagement-/OKF-Tooling](a8-projektmanagement-tooling.md) — **abgeschlossen** (app/*, tools/*, definitions/*, wissen/*)
* [A9: RL-Regime-Filter-Analyse & Evaluation](a9-rl-regime-filter.md) — **abgeschlossen** (rl_trader/reports/v2_ml4t_1h_regime_filter.md)
* [A10: baseline_opt Gewinner (base_05)](a10-baseline-opt.md) — **abgeschlossen** (runs/eval_3ways/baseline_opt/best)
* [A11: sma_auto_opt Gewinner (sma_05)](a11-sma-auto-opt.md) — **abgeschlossen** (runs/eval_3ways/sma_auto_opt/best)
* [A12: ml4t_opt Gewinner (ml4t_04)](a12-ml4t-opt.md) — **abgeschlossen** (runs/eval_3ways/ml4t_opt/best)
* [A13: RL V6 — Neue Mean-Reversion-Mitte & Varianten](a13-rl-v6-neue-mitte.md) — **abgeschlossen** (rl_trader/reports/v6_mid_1h.md)
* [A14: KO-/Hebel-Disziplin & Testsplit-Diagnose](a14-rl-v6-ko-disziplin.md) — **abgeschlossen** (rl_trader/reports/v6_mid_ko_1h.md)
* [A15: RL V7 — Drei Varianten definieren & durchtesten](a15-rl-v7-varianten.md) — **abgeschlossen** (rl_trader/reports/v7_variants_1h.md)
* [A16: Test V7A: Hebel- & Regime-Gate (v7a_atr_regime_gate)](a16-v7a-hebel-regime-gate.md) — **abgeschlossen** (rl_trader/runs/v7a_v6mid_1h, rl_trader/reports/v7_variants_1h.md §9)
* [A17: Test V7B: Break-Even- & Trailing-Schutz Richtung Mitte (v7b_mid_breakeven_trail)](a17-v7b-break-even-trailing-schutz-richtung-mitte.md) — **abgeschlossen** (rl_trader/runs/v7b_v6mid_1h, Report Abschnitt 8)
* [A18: Test V7C: Kombinierter Lauf Gate + Break-Even/Trailing (v7c_combined_gate_be)](a18-v7c-kombinierter-lauf-gate-break-even-trailing-v7c-comb.md) — **abgeschlossen** (rl_trader/runs/v7c_v6mid_1h, Report §9, Tests 101 passed)
