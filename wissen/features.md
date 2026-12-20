---
type: Feature Overview
title: Features-Überblick
description: Zeigt für jedes Feature, ob es umgesetzt ist oder noch offen, mit Verweis auf die zugehörigen Aufgaben.
tags: [features, steuerung]
---

# Statuswerte

`offen` · `in Umsetzung` · `umgesetzt` · `pausiert`

# Regeln

* Jeder Eintrag verlinkt auf seine Feature-Datei unter `/features/` und auf die zugehörigen Aufgaben unter `/aufgaben/`.
* Jeder Feature-Eintrag trägt eine Priorität (`hoch`/`mittel`/`niedrig`); die Planung leitet daraus Reihenfolge und Meilensteine ab.
* Zu jedem offenen Punkt müssen die Aufgaben so dokumentiert sein, dass ein `coder` sie eigenständig abarbeiten kann (siehe [Phasenmodell](/projekt/phasen.md)).
* Jede Umsetzung wird hier eingetragen und ins [Projekt-Log](/log.md) protokolliert.

# Offene Features


# Umgesetzte Features

* [Datenpipeline (Feature-Engineering)](features/f1-datenpipeline.md) — umgesetzt · Priorität **hoch** · [A1](aufgaben/a1-datenpipeline.md)
* [Modelltraining (Turning Points)](features/f2-modelltraining.md) — umgesetzt · Priorität **hoch** · [A2](aufgaben/a2-modelltraining.md)
* [Hyperparameter-/Feature-Suche](features/f3-hyperparameter-suche.md) — umgesetzt · Priorität **mittel** · [A3](aufgaben/a3-hyperparameter-suche.md)
* [Annotation & Validierung vs. SMA-Segmenten](features/f4-annotation-validierung.md) — umgesetzt · Priorität **mittel** · [A4](aufgaben/a4-annotation-validierung.md)
* [Produktions-Bundles & Inferenz](features/f5-produktions-bundles.md) — umgesetzt · Priorität **hoch** · [A5](aufgaben/a5-produktions-bundles.md)
* [Re-Training mit Gate](features/f6-retraining-gate.md) — umgesetzt · Priorität **mittel** · [A6](aufgaben/a6-retraining-gate.md)
* [RL-Trading-Prototyp](features/f7-rl-trading.md) — umgesetzt · Priorität **niedrig** · [A7](aufgaben/a7-rl-trading.md)
* [Projektmanagement-/OKF-Tooling](features/f8-projektmanagement-tooling.md) — umgesetzt · Priorität **hoch** · [A8](aufgaben/a8-projektmanagement-tooling.md)
* [RL-Experimente & Regime-Filter](features/f9-rl-experimente.md) — umgesetzt · Priorität **mittel** · [A9](aufgaben/a9-rl-regime-filter.md)
* [Hyperparameter-Suchergebnisse (eval_3ways)](features/f10-hyperparameter-ergebnisse.md) — umgesetzt · Priorität **mittel** · [A10](aufgaben/a10-baseline-opt.md) [A11](aufgaben/a11-sma-auto-opt.md) [A12](aufgaben/a12-ml4t-opt.md)
* [RL V6 — Neue Mean-Reversion-Mitte & Varianten](features/f11-rl-v6-neue-mitte.md) — umgesetzt · Priorität **hoch** · [A13](aufgaben/a13-rl-v6-neue-mitte.md)
* [RL V6 — KO-/Hebel-Disziplin & Testsplit-Diagnose](features/f12-rl-v6-ko-disziplin.md) — umgesetzt · Priorität **hoch** · [A14](aufgaben/a14-rl-v6-ko-disziplin.md)
* [RL V7 — Drei Varianten (ATR-Gate, BE/Trail, Kombination)](features/f13-rl-v7-varianten.md) — umgesetzt · Priorität **hoch** · [A15](aufgaben/a15-rl-v7-varianten.md)
* [Pflicht-Dokumentation mit Text + Bild & Wirkungsanalyse für Experimente](features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md) — umgesetzt · Priorität **hoch** · [A21](aufgaben/a21-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
* [Experiment V8: Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz](features/f15-experiment-v8-mr-ko-gate-late-be-trail.md) — umgesetzt · Priorität **hoch** · [A22](aufgaben/a22-v8-mr-ko-gate-late-be-trail.md)
* [Experiment V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose](features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md) — umgesetzt · Priorität **hoch** · [A23](aufgaben/a23-v8a-mr-ko-gate-risiko-zyklus.md) (nachtestsgeprüft: A23.T1–T22 22 passed, Suite 192/0, Commit `149916e`)
* [Experiment V8B: Späterer/Moderaterer Break-Even- & Trailing-Schutz](features/f17-experiment-v8b-spaeterer-be-trail.md) — umgesetzt · Priorität **hoch** · [A24](aufgaben/a24-v8b-spaeterer-be-trail.md)
* [Experiment V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail](features/f18-experiment-v8c-kombinierter-lauf.md) — umgesetzt · Priorität **hoch** · [A25](aufgaben/a25-v8c-kombinierter-lauf.md) (Run `v8c_v6mid_1h`: Test −1.85 % / −1483.45 $, OOT +6.92 % / +691.52 $; V8C≡V8 handelsmetrisch, nur `risk_cycle`-Diagnose ergänzt; 192 passed / 0 failed; Beleg `5afb032`)
* [Einheitliches Modell für Projekt-Subagenten](features/f20-subagenten-modell.md) — umgesetzt · Priorität **mittel** · [A27](aufgaben/a27-subagenten-auf-gpt-6-luna-umstellen.md)
* [Strategie- & Verhältnis-Optimierung (1Hour vs. 15Min & Out-of-Ticker) mit Reporting](features/f22-strategie-verhaeltnis-optimierung-reporting.md) — umgesetzt · Priorität **hoch** · [A29](aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md) (Baum `20261212_a29_ratio001`: C1 val-Sieger je TF — 1Hour +2146.69 $, 15Min −349.18 $; Bericht vollständig; 232 Tests PASS; `35a5c72`; Abnahme Projektleitung 2026-12-12)

* [RL Mean-Reversion & systematische Parameter-Suche](features/f21-rl-mean-reversion-parameter-suche.md) — umgesetzt · Priorität **hoch** · [A28](aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md) (Sweep Stufe 2 abgeschlossen: 1Hour-Gewinner `v8b`/`ml4t` Val-Mittel +1,72 %, final Test −0,59 % / OOT +20,23 %; 15Min durchgehend negativ; Abnahme Projektleitung 2026-12-12)
* [KO-Dauer je Hebel — Zeit bis zum Knockout über alle Zeitrahmen](features/f23-ko-dauer-je-hebel.md) — umgesetzt · Priorität **hoch** · [A30](aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md) (Pakete P1–P7, 43 Tests; Voll-Lauf 432.000 Einträge über 27 Dateien; Abnahme Projektleitung 2026-12-20; `ed58c40`)
* [Auswertung C1 auf test & oot (AAPL, AMZN) und Übernahmebedingungen für rl_trader/](features/f24-c1-test-oot-auswertung.md) — umgesetzt · Priorität **hoch** · [A31](aufgaben/a31-c1-auswertung-test-oot-uebernahme.md) (Gate 1: C1 test/oot-Diagnose + Bericht/Grafik, Review+Tester PASS 267 Tests; Abnahme Projektleitung 2026-12-20; `f5b5890`; Gate 2 Übernahme nach `rl_trader/` bleibt geschlossen)
* [BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte](features/f25-bc-dosierung-stake-hebel-reward-sweep.md) — umgesetzt · Priorität **hoch** · [A32](aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md) (Sweep P0–P8 abgeschlossen, 47 Läufe + Finals, Bericht banner-frei; Final 1h Test −0,72 % / OOT +22,04 % ~40 % KO, 15Min FLAT — keine Profitbehauptung; Tester PASS 33/326; Abnahme Projektleitung 2026-12-20; `7fabf12`)
* **F26:** PM-Tool neue Version integriert (`wissen/` unverändert) — umgesetzt · Priorität **hoch** · [A33](aufgaben/a33-pm-tool-neue-version-integrieren.md) (volle Verteilung per pmTool `setup.sh --force` ohne `--wissen`; neu/verändert u. a. `tools/session.py` + `tools/session_abgleich.py`, `app/sessions_api.py` + Sessions-UI, Skills `duckdb-docs` + `okf-knowledge-base`, neues `definitions/verify.sh`; prepare-Modelle = App-Stand aus `df4441e`, `experimenter`/`tools/bootstrap.sh` erhalten; Verifikation Tester P4 PASS: `app/tests` 1677 passed/96 skipped, `tools/tests` 188 passed/38 skipped, 0 failed — Baseline 1611/79 bzw. 137/13 —, `verify.sh` Exit 0, Smoke `/` + `/api/sessions` 200; `wissen/` gegenüber Vorher-Snapshot unverändert bis auf diese Doku-Einträge + A33-PM-Statusfelder; Abnahme durch Projektleitung ausstehend, Commit folgt in P6)
* **QMD-Metadata-Frontmatter repariert (8 Dateien)** — umgesetzt · Priorität **mittel** · [A34](aufgaben/a34-qmd-metadata-frontmatter-reparieren.md) (nur je eine `title:`-/`description:`-Zeile single-quotiert; YAML 8→0 Fehler, QMD 0 Metadata-Fehler, `definitions/verify.sh` Exit 0; T34.04-Auslegung ohne `qmd.metadata`-Scope von Projektleitung bestätigt — positives `title`-eq-Beispiel nicht erfüllbar, Kernzweck per `extraction_error=0` + `exists:false`-Probe belegt; zur Abnahme vorgelegt, Commit folgt durch PM)
* **QMD-Wissenssuche ohne Reranking nutzbar (`--no-rerank`, CPU-Standard)** — umgesetzt · Priorität **mittel** · [A35](aufgaben/a35-qmd-frage-no-rerank-cpu.md) (`frage` und `suche --modus query`: explizites `--no-rerank` plus Auto-Fallback per Cache-Erkennung mit stderr-Warnung, wenn das Reranker-Modell fehlt; RRF-Ranking statt LLM-Reranking; BM25-`suche` bleibt schneller Primärweg; kein `qmd pull`/Modell-Download. 59 Tests in `test_qmd_wissen` + 16 Struktur = 75 passed; Funktionsproben S1/S2 Exit 0, S3 BM25 Exit 0 ohne Warnung, `verify.sh` Exit 0. Abweichung T35.04: A33-Datei nicht unter den Top-Treffern — vorbestehender projektlokaler Index nur 20/87 Dokumente embeddet, `qmd embed` auf 1 CPU in 9 bzw. 25 min ohne Indexänderung abgebrochen; kein A35-Codefehler, Kernaussage Exit 0 + Warnung belegt; Abnahme Projektleitung 2026-12-20; `c2290ed`)
* [Experiment V9: Gezielte KO-/Gebühren-Begrenzung bei NVDA, GOOG und V](features/f19-experiment-v9-ko-gebuehren-begrenzung.md) — umgesetzt · Priorität **hoch** · [A26](aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md) (Run `v9_v6mid_1h`: Val −0.27 %/−216.45 $, Test −1.89 %/−1510.11 $/11 KOs (52.4 %)/3 Blocks (12.5 %), OOT AAPL +5.97 %/+596.54 $/1 KO; Ticker-Ziel 1/3 verfehlt, negatives Kalibrierergebnis ohne Nachoptimierung, V9b nur registrierter Fallback; 230 Tests grün, Generator/Validator 0 Fehler; Commit `4411ce9`; zur Abnahme durch Projektleitung ausstehend)
* **F27:** Standalone-Volatilitäts-, Orchestrator- & Hybrid-News-Replay-Pipeline (Zero-Coupling) — umgesetzt · Priorität **hoch** · [A36](aufgaben/a36-standalone-vol-pipeline.md) (eigenständiges Paket `vol_pipeline_standalone/` ohne Altcode-Imports und ohne neue Abhängigkeiten: Config-Guard/Schema/Contract, read-only Inventur + deterministisches SHA-256-Manifest, Stresstest/Circuit Breaker mit Cap `< 1 %`, 6-Schritt-Dry-Run, SEC-EDGAR-8-K-2.02-Importer, optionaler Alpha-Vantage-Adapter, News-Validator, Hybrid-A/B-Replay mit `session_proxy`/DST, Demo-SMA-Signale, deterministisches Reporting/300-DPI-PNG; Exit-Codes `0,1,10,11,12,13,20,21,30,40,50` (+ argparse `2`); **211 passed**, `-k real_data_root_readonly_optional` 1 passed, read-only Probelauf gegen `/content/prepareTraining` Exit 0, keine Core-/Bestandsdaten-Änderungen; Review-Befunde M1–M5/G1/G2 behoben, Re-Review freigabefähig; A37–A40/AP5 ausdrücklich nicht in A36; abgenommen durch die Projektleitung 2026-12-20, Commit `de6687d`)
