---
type: Task
title: 'A26: V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V auf Basis von v6_mid_base (1Hour)'
description: Entwicklung, Testung und Evaluierung von Experiment V9 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v9_v6mid_1h — extremes MR-Setup und zu geringer KO-Puffer werden gezielt geblockt, Übertrading/Gebühren begrenzt, ohne gute Setups breit herunterzustufen oder Gewinner per BE/Trail zu truncen.
task_status: geplant
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md
feature: /features/f19-experiment-v9-ko-gebuehren-begrenzung.md
owner: ai
aktuell: "PM: Aufgabe angenommen, Planung läuft; Umsetzung erst nach Freigabe"
---

# Ziel

Entwicklung, Testung und Evaluierung von Experiment V9 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5, 100 Iterationen, Seed 42) in einem getrennten Run-Ordner `rl_trader/runs/v9_*`, ohne bestehende Runs (`v2_*` bis `v8c_*`, `ko*`, `*_1h_15m`) zu überschreiben.

Ziel ist es, die wiederholt negativen Ergebnisse und hohen KO-Raten bzw. Fee/Gross-Verhältnisse bei **NVDA, GOOG und V** zu senken und den Upside-Verlust von Gewinnern zu vermeiden, ohne den OOT-Netto-Ertrag unnötig abzuwürgen.

# Akzeptanzkriterien

- Unit-, Integrations- und Regressionstests (inkl. Kausalität ohne Blick in zukünftige Bars, Reset bei `reset()`, Overwrite-Guard mit `FileExistsError` ohne `--allow-run-overwrite` sowie Legacy-Bit-Identität / P0-Golden: 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0) sind grün; `py_compile` über `env.py`, `train_rl.py` und `eval_rl.py` läuft fehlerfrei.
- Gemeinsame Dateien (`rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`) wurden seriell/konfliktfrei bearbeitet; bestehende Runs (`v2_*` bis `v8c_*`) blieben unberührt.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte sauber in `rl_trader/runs/v9_*` und lassen bestehende Runs unangetastet.
- Auswertung gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) über val, test und oot enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung sowie getrennte Zählung geschlossener vs. am Ende offener Positionen.
- Abschlussbericht und Wissensdatenbank enthalten erklärenden Text, ein passendes Chart/Bild mit Einheiten und Vergleichsbezug, eine Kausal-/Mechanik-Erklärung (inkl. Abgrenzung zu Scheingenauigkeit/kleinen Stichproben), die Regime-/Risiko-Notiz zu NVDA, GOOG und V sowie den Vergleich gegen v6_mid_base, V7A, V7B, V7C und V8 (V8A/V8B/V8C).
- Änderungen sind nach GitHub gepusht (Commit-Hash dokumentiert) und über `tools/telegram_send.py` gemeldet (falls `config.json` fehlt, im Chat dokumentieren).
- Pflicht-Dokumentation (Text + Bild + Wirkungsanalyse) liegt für den V9-Abschnitt vollständig vor.

# Testfälle (TDD)

Vorläufige Struktur vom PM — der `planner` schärft Reihenfolge, Fixtures und exakte Erwartungen (Red-Green-Refactor). Bestehende V6/V7/V8-Tests bleiben unverändert; V9-Tests werden additiv ergänzt.

## Regression (P0/P1)
- **R1:** `cd rl_trader && python -m pytest -q` grün (Baseline 192 passed + V9-Tests).
- **R2:** `python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- **R3:** P0-Golden unverändert (`EPISODE_SIGNATUR` = `9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `v9`-Flags deaktiviert → bit-identisch.
- **R4:** Bestehende Runs unverändert (SHA-256 vor/nach, insb. `v7a/b/c_*`, `v8_*`, `v8a_*`, `v8b_*`, `v8c_*`).
- **R5:** Overwrite-Guard: vorhandener `checkpoint.pt` in `runs/v9_v6mid_1h` bricht ohne `--allow-run-overwrite` mit `FileExistsError` ab.

## Env V9 — gezielte Einstiegs-/Kostenfilter (P2) (`rl_trader/tests/test_env_v9.py`, neu)
- **V9.T1 `v9_defaults_neutral`:** Alle V9-Flags aus → Verhalten/Obs/Zähler unverändert (Legacy-Layout 60; `mid_mode=v6` 68), keine neuen Zähler > 0.
- **V9.T2 `v9_blocks_extreme_mr`:** `entry_mr_ratio >=` Block-Schwelle (Vorschlag 2.67) → kein Trade, Blockzähler steigt, `trade_log` leer, identische Geometrie mit Schwelle 99 → Trade findet statt.
- **V9.T3 `v9_keeps_good_setups`:** `entry_mr_ratio` im Bereich 2.0–2.67 bei ausreichendem KO-Puffer → **kein** Downgrade, Trade mit 80x (Abgrenzung zu V8A).
- **V9.T4 `v9_ko_dist_gate`:** `ko_dist_atr` unter Mindestschwelle → Block (eigener Zähler); darüber → Trade; Kausalität (nur Bars ≤ t).
- **V9.T5 `v9_fee_aware_entry`:** Erwarteter Edge ≤ Round-Trip-Gebühren (20 $ auf 200 $) → kein Trade; Edge > Kosten → Trade; Zähler `fee_blocked`/`fee_ok` korrekt.
- **V9.T6 `v9_overtrading_cap`:** Falls umgesetzt: maximal N Trades je Episode/Bar werden eingehalten, Cap-Zähler korrekt; kein Cap bei deaktiviertem Flag.
- **V9.T7 `v9_closed_open_counters`:** Geschlossene vs. am Ende offene Positionen werden getrennt und exakt gezählt (Summe = Trades), inkl. `reset()` → 0.
- **V9.T8 `v9_mid_target_precedence`:** Mid-Target bleibt vorrangig; V9-Filter greift nur beim Einstieg, nicht beim Exit.
- **V9.T9 `v9_reset_clears`:** `reset()` setzt alle V9-Zähler/Flags/Entry-Snapshots auf 0/False.
- **V9.T10 `v9_legacy_bit_identity`:** Deaktivierte Flags reproduzieren P0-Golden exakt (Signatur, Trades, Equity, Net, Fees).
- **V9.T11 `v9_causality`:** Manipulation zukünftiger Bars ändert Einstiegsentscheidung/Zähler nicht.

## Train-Wiring (P3) (`rl_trader/tests/test_train_rl_v7.py`, additiv)
- **V9.T12 `v9_preset_present`:** `VARIANT_PRESETS["v9"]` mit dokumentierten Schwellen; V7-/V8-Presets unverändert (T72-Map minimal ergänzen).
- **V9.T13 `v9_smoke`:** `--variant v9` schreibt `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`; Config enthält `variant="v9"` und alle V9-Schwellen.
- **V9.T14 `v9_cli_override`:** Explizite Flags gewinnen gegen das Preset.
- **V9.T15 `v9_requires_ko_env`:** `--variant v9` bzw. V9-Flags verlangen `--env ko`.

## Eval-Wiring (P4) (`rl_trader/tests/test_eval_v7.py`, additiv)
- **V9.T16 `v9_eval_loads_thresholds`:** Eval lädt V9-Schwellen aus der Checkpoint-Config; Log/Report weist sie aus (Block nur bei `variant == "v9"`, keine V8B/V8C-Etiketten).
- **V9.T17 `v9_eval_counters`:** Block-/Fee-/Closed-Open-Zähler in Gesamt- und Ticker-/Timeframe-Aggregaten; Summen konsistent.
- **V9.T18 `v9_eval_report_block`:** Report enthält V9-Abschnitt mit Schwellen und Zählern; Gegenprobe V7-Lauf ohne V9-Block.
- **V9.T19 `v9_eval_overwrite_guard`:** Eval-Ausgaben geschützt (`FileExistsError` ohne `--allow-run-overwrite`, keine Truncation vor der Prüfung).

## Smoke / Ausführung (P5/P6)
- **V9.T20 `smoke_train_1iter`:** 1 Iteration (`--iterations 1 --n-envs 2 --rollout 4 --episode-len 32`) läuft fehlerfrei und erzeugt alle Artefakte.
- **V9.T21 `smoke_eval`:** Eval auf synthetischer Serie erzeugt `eval_metrics.json`, `eval_report.md`, `by_ticker_*`, `by_timeframe_*`, `trades_*`, `per_series_*`.
- **V9.T22 `full_train_v9`:** Voller Lauf 1Hour/ml4t/200 $/10 $, 100 Iter, Seed 42 → `rl_trader/runs/v9_v6mid_1h`; bestehende Runs unverändert.
- **V9.T23 `eval_v9`:** `eval_rl.py --run-name v9_v6mid_1h --splits val,test,oot` erzeugt vollständige Eval-Artefakte.

## Dokumentation & Abschluss (P7)
- **V9.T24 `report_kb_consistency`:** Report- und KB-Zahlen stimmen mit `eval_metrics.json`/`by_ticker_*.csv` überein (±1e-2); Vergleich vs. v6_mid_base, V7A–V7C, V8/V8A/V8B/V8C; Regime-Notiz NVDA/GOOG/V; Pflicht-Dokumentation F14/A21.
- **V9.T25 `push_telegram`:** Git-Push erfolgt (Commit-Hash dokumentiert); Telegram abgesetzt oder fehlende `config.json` dokumentiert.

# Kontext

- **Ausgangslage:** v6_mid_base bleibt die beste Gesamtbasis (OOT +11.93 % / 3579 $). V7A/V8A/V8C zeigen: ein breites Hebel-Gate senkt KO/MaxDD, kostet aber OOT-Ertrag. V7C/V8B zeigen: BE/Trail trunciert Gewinner (MSFT) und erhöht teils MaxDD. V8B ist im Test am besten (−0.29 %), aber ohne Gate laufen alle Trades auf 80x; NVDA/GOOG/V bleiben die Verlusttreiber.
- **Befundlage NVDA/GOOG/V:** NVDA-Test −11.85 % (6 KOs, 40 %), GOOG −5.36 % (6 KOs, 54.5 %), V −4.64 % (4 KOs, 44.4 %) im V8B-Lauf; KOs clustern in volatilen, weit gedehnten MR-Setups (`entry_mr_ratio` hoch, `entry_atr_pct` hoch, geringer KO-Puffer). Fee/Gross im Test 1.21–1.73.
- **V9-Hypothese:** Nicht der Hebel pauschal, sondern die **Einstiegsqualität** ist das Problem. Gezieltes Blocken extremer Ratios (≥ 2.67) und zu geringer KO-Puffer sollte NVDA/GOOG/V treffen, gute 2.0–2.67-Setups (MSFT/AAPL) aber unangetastet lassen; ein kostenbewusster Edge-Filter adressiert Fee-Frass ohne Exit-Eingriff.
- **Abgrenzung:** Kein breites Downgrade (V8A-Lehre), kein BE/Trail (V7C-Lehre), kein neuer Run-Overwrite. V9 ist ein Einstiegs-/Kosten-Experiment auf v6_mid_base.
- **Welle:** Welle 1 / V9 (laut Projektleitung; keine Wellen-Datei im Bundle angelegt).
- **Freigabe:** Die Projektleitung bereitet die Aufgabe vor und führt den Test später durch — **Umsetzung erst nach ausdrücklicher Freigabe** (fail-closed).
- Verweise: [US-5](/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md), [F19](/features/f19-experiment-v9-ko-gebuehren-begrenzung.md), [Phasenmodell](/projekt/phasen.md), [A23](/aufgaben/a23-v8a-mr-ko-gate-risiko-zyklus.md), [A24](/aufgaben/a24-v8b-spaeterer-be-trail.md), [A25](/aufgaben/a25-v8c-kombinierter-lauf.md).

# Betroffene Dateien

- `rl_trader/env.py` — gezielter MR-/KO-Puffer-Block und kostenbewusster Einstiegsfilter; Zähler closed/open; strikt seriell (keine parallelen Env-Änderungen).
- `rl_trader/train_rl.py` — Preset `v9`, CLI-Flags, `--env ko`-Pflicht, Log-Zeile.
- `rl_trader/eval_rl.py` — Laden der V9-Schwellen, V9-Block in Log/Report, Zähler in Aggregaten, geschlossen/offen.
- `rl_trader/tests/test_env_v9.py` (neu) — V9.T1–T11.
- `rl_trader/tests/test_train_rl_v7.py` — additiv V9.T12–T15.
- `rl_trader/tests/test_eval_v7.py` — additiv V9.T16–T19.
- `rl_trader/runs/v9_v6mid_1h` (neu, gitignored; Overwrite-Guard).
- `rl_trader/reports/v9_v6mid_1h.md` bzw. `rl_trader/reports/v9_variants_1h.md` (neu).
- `rl_trader/generate_experiment_charts.py`, `rl_trader/reports/abschlussbericht.md` (F20-Sektion).
- `wissen/features/f19-experiment-v9-ko-gebuehren-begrenzung.md`, `wissen/features.md`.
- `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md`.
- `tools/telegram_send.py` (nur Aufruf).

# Plan (planner)

_Folgt — der `planner` erstellt die granulare TDD-Planung (Pakete, Reihenfolge, Parallelisierung, Fixtures)._

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.

# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** link
> https://gemini.google.com/app/f7f1e4938ef43d16
