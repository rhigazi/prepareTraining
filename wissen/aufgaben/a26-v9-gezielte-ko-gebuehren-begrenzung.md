---
type: Task
title: 'A26: V9: Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V auf Basis von v6_mid_base (1Hour)'
description: Entwicklung, Testung und Evaluierung von Experiment V9 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v9_v6mid_1h — extremes MR-Setup und zu geringer KO-Puffer werden gezielt geblockt, Übertrading/Gebühren begrenzt, ohne gute Setups breit herunterzustufen oder Gewinner per BE/Trail zu truncen.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md
feature: /features/f19-experiment-v9-ko-gebuehren-begrenzung.md
owner: ai
aktuell: ""
freigabe: true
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
- `rl_trader/generate_experiment_charts.py`, `rl_trader/reports/abschlussbericht.md` (F19-Sektion).
- `wissen/features/f19-experiment-v9-ko-gebuehren-begrenzung.md`, `wissen/features.md`.
- `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md`.
- `tools/telegram_send.py` (nur Aufruf).

# Plan (planner, 2026-11-29)

**Freigabe:** Der Plan ist umsetzungsreif; die Umsetzung bleibt bis `freigabe: true` der Projektleitung gesperrt (fail-closed). Der Referenzlink unter `# Nachträge` ist ohne Login nicht abrufbar und wurde nicht als Anforderung ausgewertet.

## 1. Datenlage (belegt)

| Lauf | Test Return | Test Net $ | Test KOs | OOT Return | OOT Net $ | OOT KOs |
|---|---:|---:|---:|---:|---:|---:|
| v6_mid_base | −2.02 % | −1211 | 27/66 (40.9 %) | +11.93 % | 3579 | 83/183 (45.4 %) |
| V8A | −1.97 % | −1577 | 17/50 (34.0 %) | +3.76 % | 376 | 8/30 (26.7 %) |
| V8B | −0.29 % | −234.14 | 25/79 (31.6 %) | +21.04 % | 2103.90 | 11/39 (28.2 %) |
| V8C | −1.85 % | −1483.45 | 12/53 (22.6 %) | +6.92 % | 691.52 | 7/32 (21.9 %) |

V8B-Test je Ticker (Ø `entry_mr_ratio`): MSFT 1.66 / 0 KOs / +1110.54 $ · NVDA 3.15 / 6 KOs / −1185.44 $ · GOOG 2.64 / 6 KOs (54.5 %) / −535.87 $ · V 2.11 / 4 KOs / −464.34 $ · AMZN 1.84 / +821.54 $. NVDA-KOs liegen bei Ratio **3.70** (Nicht-KOs 2.78).

**Gegenprobe auf realisierten V8B-Trades (read-only, Entry-KO-Puffer rekonstruiert; `min_ko_dist_atr` im Log ist Pfad-Minimum, nicht Entry):**

| Regel | Test: n / KOs / Netto entfernt | OOT: n / KOs / Netto entfernt |
|---|---:|---:|
| `entry_mr_ratio >= 2.67` | 22 / 8 / **+1094 $** | 15 / 5 / **+985 $** |
| `2.0 <= ratio < 2.67` | 11 / 5 / −553 $ | 6 / 2 / +145 $ |
| `ratio >= 2.67` **und** `entry_ko_atr < 1.75` | 5 / 4 / **+1 $** | 0 / 0 / 0 |
| `entry_ko_atr < 1.0` | 2 / 1 / +331 $ | 0 / 0 / 0 |
| `entry_expected_net_usd < 20` | 1 / 0 / +62 $ | 0 / 0 / 0 |
| `entry_expected_net_usd < 100` | 12 / 3 / **−191 $** | 3 / 0 / **−176 $** |

**Kernbefund:** Der unbedingte 2,67-Block trifft nicht nur Verlierer. Die Konjunktion „extreme Ratio **und** dünner KO-Puffer (< 1,75 ATR)“ entfernt im Test 5 Trades/4 KOs bei praktisch 0 $ Netto (−1 $) und 0 OOT-Trades — datenseitig die sauberere Zielregel. Der KO-Puffer allein trennt KOs nicht (Entry-KO-ATR KO vs. Nicht-KO: 2.46 vs. 2.71 Test; 2.49 vs. 2.49 OOT). Der 20-$-Fee-Filter ist nahezu inert (Median-Edge 216 $ Test / 270 $ OOT): Das Fee-Problem ist realisiert, nicht am Entry-Edge.

## 2. Design-Entscheidungen

| ID | Entscheidung | Begründung |
|---|---|---|
| D1 | Ein Master-Flag `v9_filter` (Default `False`); additive Parameter/Zähler, **keine Obs-Änderung** (60 legacy / 68 mit `mid_mode=v6`). | Legacy-Bit-Identität. |
| D2 | MR-Block ist **setup-level** gegen den höchsten Hebel (`max(cert_leverages)`), nicht gegen den angefragten Cert. | Sonst umgeht 60x den Block (`entry_mr_ratio ∝ 1/ko_dist`) = verstecktes V8A-Downgrade. |
| D3 | Prüfreihenfolge: **Cap → MR → KO → Fee**; genau ein Grund wird gezählt. | Eindeutige, summierbare Zähler. |
| D4 | KO-Gate per Cert, Schwelle **1.0 ATR**. | Sicherheitsnetz (2/79 Test, 0/39 OOT), keine Ertragsbremse. |
| D5 | Fee-Gate per Cert auf `entry_expected_net_usd`, Block bei `<= 20 $`. | AC-konform (10 $ × 2 auf 200 $); Sicherheitsnetz. |
| D6 | Trade-Cap implementieren, im Preset **aus** (`0`). | US-5: kein globales Trade-Limit; Mechanik bleibt testbar. |
| D7 | Preset `v9` enthält **kein** `lev_gate`, keine `gate_*`-, `be_*`- oder `trail_atr`-Keys. | Abgrenzung zu V8A/V8B/V8C. |
| D8 | `bc_action` respektiert V9 (`_v9_entry_block`, ggf. nächster Cert). | BC-Anker 0.5 darf nicht gegen den Filter lernen. |
| D9 | Neue Trade-Log-Felder `entry_ko_dist_atr` (kausal), `v9_mr_ratio_ref`, `v9_filter`. | Pfad-Minimum ist für Entry-Kalibrierung unbrauchbar. |
| D10 | Zwei minimale Bestandsanpassungen: `test_t72` (Preset-Map + `v9`), `EXPECTED_SCOPE` der Charts (+ `F19`). | Exakte Dict-/Scope-Vergleiche. |

## 3. Pakete

| Paket | Ziel | Schreibende Dateien | Abhängigkeit | Aufwand |
|---|---|---|---|---|
| **V9.000** | Baseline-Freeze & Regression-Gate (R1–R4) | keine (Doku/Log) | — | S |
| **V9.001** | Env-Skelett: Parameter, Zähler, Reset, Info, Log-Felder; Filter no-op | `env.py`, `tests/test_env_v9.py` (neu) | V9.000 | M |
| **V9.002** | MR-Block 2,67 setup-level; 2,0–2,67 bleibt 80x; BC | `env.py`, `test_env_v9.py` | V9.001 | S/M |
| **V9.003** | KO-Puffer-Gate + Fee/Edge-Gate + Kausalität | `env.py`, `test_env_v9.py` | V9.002 | M |
| **V9.004** | Optionaler Cap, closed/open, Mid-Target-Vorrang | `env.py`, `test_env_v9.py` | V9.003 | M |
| **V9.005** | Train-Wiring: Preset `v9`, CLI, `--env ko`, Log, R5 | `train_rl.py`, `test_train_rl_v7.py` | V9.001 | M |
| **V9.006** | Eval-Wiring: Schwellen, Zähler, Report-Block, Guard | `eval_rl.py`, `test_eval_v7.py` | V9.001 (T17: V9.004) | M |
| **V9.007** | Smoke Training + Eval (T20/T21) | nur `runs/_smoke_v9*` | V9.004–006 | S |
| **V9.008** | Voller Trainingslauf (T22) | `runs/v9_v6mid_1h/` (gitignored) | V9.007 | L |
| **V9.009** | Evaluierung val/test/oot (T23) | `runs/v9_v6mid_1h/eval/` | V9.008 | M |
| **V9.010** | Report, Chart F19, KB, Push/Telegram (T24/T25) | `reports/v9_v6mid_1h.md`, `generate_experiment_charts.py`, `abschlussbericht.md`, `wissen/*`, `test_generate_experiment_charts.py` | V9.009 | L |

**Wellen:** W0 = V9.000 · W1 = V9.001 · W2 = V9.002 → V9.003 → V9.004 **seriell** (`env.py`), parallel V9.005/V9.006 · W3 = V9.006b (T17) · W4 = V9.007 · W5 = V9.008 · W6 = V9.009 · W7 = V9.010.

**Kritischer Pfad:** V9.000 → 001 → 002 → 003 → 004 → 007 → 008 → 009 → 010.
**Seriell zwingend:** alle `env.py`-Pakete; V9.008/V9.009 (gleicher Run-Ordner); V9.010 erst nach V9.009.

## 4. Env-Schnittstelle (V9.001)

```
v9_filter: bool = False
v9_block_mr_ratio: float = 2.67
v9_min_ko_atr: float = 0.0
v9_min_expected_net_usd: float = 0.0
v9_max_trades_per_episode: int = 0
```
Zähler: `v9_entries_allowed`, `v9_mr_blocked`, `v9_ko_blocked`, `v9_fee_blocked`, `v9_cap_blocked`, `v9_entries_taken`; Info zusätzlich `v9_blocked_total`.
Helfer: `_v9_mr_ratio_ref`, `_v9_expected_net_usd`, `_v9_entry_block(...) -> Optional[str]`, `_v9_reset_counters()`.
Semantik: MR `ratio_ref >= threshold` (setup-level); KO `ko_atr < threshold` (per Cert); Fee `expected_usd <= threshold` (per Cert); Cap `cap > 0 and taken >= cap`.

## 5. Testfälle (TDD)

| ID | Paket | Erwartung (exakt) |
|---|---|---|
| V9.T1 `defaults_neutral` | 001 | `v9_filter False`; 2.67/0/0/0; Zähler 0; `obs_dim` 60/68; `n_actions` 18; kein Trade |
| V9.T1b | 001 | Filter aus + extreme Schwellen → Trade findet statt; `v9_*` 0 |
| V9.T9 `reset_clears` | 001 | `reset()` setzt alle `v9_*` und Entry-Snapshots auf 0/False, `trade_log` leer |
| V9.T10 `legacy_bit_identity` | 001 | P0-Golden exakt (Signatur, 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0); `v9_*` 0 |
| V9.T2 `blocks_extreme_mr` | 002 | `ratio_ref ≈ 2.857`; kein Trade; `v9_mr_blocked 1`; Info gleich |
| V9.T2-60x | 002 | gleiche Geometrie, cert 2 → ebenfalls blockiert (kein 60x-Schlupfloch) |
| V9.T2-Gegenprobe | 002 | Schwelle 99 → Trade 80x; `v9_mr_blocked 0` |
| V9.T2b `bc_respects_filter` | 002 | `bc_action` wählt kein geblocktes Setup (`==0`); Gegenprobe `>=2` |
| V9.T3 `keeps_good_setups` | 002 | ratio 2.286 → 80x, `lev_gated/blocked 0`, kein BE/Trail |
| V9.T3b Grenze | 002 | 2.6686 → Trade; 2.6743 → blockiert (`>=`) |
| V9.T3c 60x-Band | 002 | 60x-Trade, `v9_mr_ratio_ref ≈ 2.286`, `entry_mr_ratio ≈ 1.846` |
| V9.T4 `ko_dist_gate` | 003 | `ko_atr 1.947 < 2.0` → Block `ko`; Schwelle 1.9 → Trade |
| V9.T5 `fee_aware_entry` | 003 | exp 12 $ → Block; 20 $ → Block (`<=`); 28 $ → Trade |
| V9.T11 `causality` | 003 | Zukunfts-Mutation ändert Entscheidung nicht; Sensitivität an `idx` wechselt auf `mr` |
| V9.T6 `overtrading_cap` | 004 | Cap 1 → zweiter Einstieg blockiert (`v9_cap_blocked 1`); Cap 0 → Trade |
| V9.T7 `closed_open_counters` | 004 | `closed + open == len(trade_log)`; EOD → open 1; `reset()` → 0 |
| V9.T8 `mid_target_precedence` | 004 | Mid-Target schließt, `mid_exit_count 1`, keine V9-Blocks, kein BE-Stop |
| V9.T12 `preset_present` | 005 | `VARIANT_PRESETS["v9"]` exakt; keine Gate-/BE-Keys; V7/V8 unverändert |
| V9.T13 `smoke` | 005 | Artefakte + Log `V9: filter=True`; Config `variant="v9"`, 2.67/1.0/20/0, `lev_gate False`, `be_trail False`, `mid_mode v6` |
| V9.T14 `cli_override` | 005 | Overrides gewinnen; `unused_v9_flags` korrekt |
| V9.T15 `requires_ko_env` | 005 | `--env classic` → `ValueError` mit `--env ko` (variant + alle Einzelflags) |
| R5 `overwrite_guard` | 005 | `FileExistsError`, Meldung mit `checkpoint.pt`/`nicht überschrieben`/`allow-run-overwrite`; Bytes unverändert |
| V9.T16 `eval_loads_thresholds` | 006 | Env-Kwargs + Reportfelder; Log/Report `V9`; **kein** V8B/V8C-Etikett |
| V9.T17 `eval_counters` | 006 | `mr_blocked > 0`, `allowed == 0`, `blocked_total == attempts`; Summen je Ticker/Timeframe == Gesamt; `closed+open == trade_count` |
| V9.T18 `eval_report_block` | 006 | V9-Report enthält Schwellen/Zähler; V7-Report enthält **kein** `V9` |
| V9.T19 `eval_overwrite_guard` | 006 | zweiter Lauf `FileExistsError`; Dateien byte-gleich; `--allow-run-overwrite` erlaubt |
| V9.T20 `smoke_train_1iter` | 007 | 1 Iteration, alle Artefakte, Log `V9:` |
| V9.T21 `smoke_eval` | 007 | Eval-Artefakte vollständig, V9-Zähler vorhanden |
| V9.T22 `full_train_v9` | 008 | `runs/v9_v6mid_1h` vollständig, 100 Iter, Seed 42, bestehende Runs unverändert |
| V9.T23 `eval_v9` | 009 | val/test/oot vollständig; Zähler konsistent; `closed+open == trade_count` |
| V9.T24 `report_kb_consistency` | 010 | Zahlen ±1e-2; Vergleich v6/V7A–C/V8A–C; NVDA/GOOG/V-Notiz; Chart mit Einheit/Quelle; F14/A21 |
| V9.T25 `push_telegram` | 010 | Commit-Hash dokumentiert; Push; Telegram oder fehlende `config.json` dokumentiert |

## 6. Parameter (Preset `v9`), Begründung, Gegenprobe

| Parameter | Wert | Begründung | Gegenprobe |
|---|---:|---|---|
| `v9_filter` | `True` | Master-Schalter | `False` → P0-Golden (T10) |
| `v9_block_mr_ratio` | **2.67** | NVDA/GOOG-Extreme über 2,67, MSFT 1,66 darunter; 2,0 würde V (2,11) treffen = V8A-Lehre | `99.0` → kein Block (T2) |
| `v9_min_ko_atr` | **1.0** | Sicherheitsnetz; 1,5+ würde Gewinner löschen (+393/+471 $) | `0.0` → aus (T4) |
| `v9_min_expected_net_usd` | **20.0** | AC (2 × 10 $ auf 200 $); Median-Edge 216/270 $ → inert | `0.0` → aus (T5) |
| `v9_max_trades_per_episode` | **0 (aus)** | US-5: kein globales Limit | `1` → Cap greift (T6) |

## 7. Abgrenzung (explizit getestet)

Kein V8A-Downgrade (2,0–2,67 bleibt 80x; 60x-Band bleibt 60x) · kein 60x-Schlupfloch · kein BE/Trail (keine Arming-/Stop-Zähler, kein `be_stop`-Exit) · Preset ohne Gate-/BE-Keys · V8A/B/C unverändert · Legacy bit-identisch · bestehende Runs per SHA unverändert.

## 8. Risiken & harte Stopps

- **Zu strenge Filter:** 2,67-Block entfernt auf V8B 28 % Test-/38 % OOT-Trades (+1094/+985 $). Gegenmaßnahme: Abbruchkriterien, V9b nur nach Freigabe, kein Threshold-Sweep auf Test/OOT.
- **Kleine Stichproben** (79 Test-Trades/8 Serien; OOT 39/1 Ticker) → keine Signifikanzbehauptung.
- **Intrabar-Ambiguität** unverändert; **`env.py` exklusiv** → seriell; **Threshold-Overfit** → eine Vorab-Hypothese, ein Lauf.
- **Harte Stopps:** P0-Golden/Signatur abweichend · `v9_*` > 0 bei `v9_filter=False` · `py_compile`/Suite rot · `obs_dim`-Mismatch · Guard greift nicht/Run verändert · `v9_block_*` im vollen Lauf komplett 0.
- **Kalibrier-/Erfolgskriterien (vor Report):** `v9_attempts > 0`, Blockanteil Test 5–35 %, Test-Trades ≥ 50, OOT-Trades ≥ 25. Erfolg = (Test-Net > −234.14 $ **und** Test-KO-Rate < 31.6 %) oder Test-Net > 0; OOT-Net ≥ 1500 $ **und** OOT-KO-Rate ≤ 28.2 %; Test-Fee/Gross < 1.21; Ticker-Ziel 2 von 3 (NVDA/GOOG/V). Bei Verfehlung: negativ dokumentieren, keine iterative Optimierung.

## 9. PM-Entscheidungen zu den planner-Fragen (2026-11-29)

- **Q1 (Hauptlauf):** **V9a** wie von der Projektleitung definiert (unbedingter Block `entry_mr_ratio >= 2.67`) wird der Hauptlauf. **V9b** (Konjunktion `ratio >= 2.67` **und** `entry_ko_atr < 1.75`) wird nur als **vorab registrierte Fallback-Variante** dokumentiert und erst nach ausdrücklicher Freigabe der Projektleitung als eigene Aufgabe gestartet — kein stiller Wechsel, kein Threshold-Sweep.
- **Q2 (OOT-Scope):** **AAPL-only** für die direkte V8-Vergleichbarkeit. Ein 3-Ticker-OOT (AAPL/NVDA/MSFT) wäre nur mit neuem Training sauber; falls gewünscht, als klar gekennzeichnete Nebenrechnung, nicht als Holdout-Behauptung.
- **Q3 (Fee-Schwelle):** **20 $** im Hauptlauf (AC-konform); 100 $ nur als explizite Kalibriervariante nach Freigabe.
- **Q4 (Cap):** **implementieren, im Preset aus** (`0`); T6 sichert die Mechanik ab.
- **Q5 (Feature-ID):** durchgängig **F19** (Feature-/KB-ID); der Abschlussbericht führt „F19 (V9)“. Die frühere Formulierung „F20“ in dieser Datei war ein PM-Schreibfehler und ist korrigiert.

# Ergebnisse

## Abschluss (PM, 2026-12-20)

**Status:** umgesetzt, geprüft und dokumentiert — **abgenommen** durch die Projektleitung am 2026-12-21 per Chat („Abgenommen“). **Negatives Kalibrierergebnis** (keine Nachoptimierung, keine Threshold-Änderung, kein V9b-Start). Commits: `4411ce9` (Code, Tests, Reports, Chart) und Doku-Commit für Wissen/Aufgabe auf `main`; Push nach GitHub `prepareTraining` erfolgt.

### Umsetzung (Code & Tests)
- `rl_trader/env.py`: V9-Parameter/Defaults (`v9_filter=False`, `v9_block_mr_ratio=2.67`, `v9_min_ko_atr=0.0`, `v9_min_expected_net_usd=0.0`, `v9_max_trades_per_episode=0`), Zähler + `info`, `_v9_mr_ratio_ref` (setup-level gegen `max(cert_leverages)`), `_v9_expected_net_usd`, `_v9_entry_block` (Reihenfolge Cap→MR→KO→Fee; Fee nur bei Schwelle `>0` = „aus“, KO `<`, Fee `<=`), `step()`-Integration (genau ein Blockzähler + `v9_blocked_total`, kein Trade-Log bei Block), `bc_action()` respektiert Filter nur bei `v9_filter=True`, `reset()`, Entry-Snapshots, Trade-Log-Felder `entry_ko_dist_atr`, `v9_mr_ratio_ref`, `v9_filter`; Obs/Actions unverändert (60/68, 18); `v9_filter=False` bit-identisch/P0-Golden.
- `rl_trader/train_rl.py`: V9-CLI-Flags mit Sentinel `None` (`--v9-filter`, `--v9-block-mr-ratio`, `--v9-min-ko-atr`, `--v9-min-expected-net-usd`, `--v9-max-trades-per-episode`), `V9_FLAG_NAMES`/`V9_FLAG_DEFAULTS`, `resolve_v9_flags`, `v9_env_kwargs`, `unused_v9_flags`, `VARIANT_PRESETS["v9"]` exakt ohne Gate-/BE-/Trail-/Risk-Cycle-Keys, `--env ko`-Pflicht für Variante und alle expliziten V9-Flags, Log `V9: filter=True ...`, Config/Checkpoint/Meta.
- `rl_trader/eval_rl.py`: V9-Schwellen aus Checkpoint-Config nur bei `variant=="v9"` in Env-Kwargs; V9-Log/Reportblock `v9_report_block`; keine V8B/V8C-Etiketten bei V9; V9-Zähler in `ko_env_result`/`ko_aggregate`/Ticker-/Timeframe-/Per-Series-/CSV-Ausgaben (`closed_trade_count`/`open_at_end_count` konsistent); Eval-Overwrite-Guard vor Truncation bestätigt.
- Tests: neu `rl_trader/tests/test_env_v9.py` (V9.T1–T11 inkl. Gegenproben, 60x, KO-Gleichheit, MR-Priorität); additiv `test_train_rl_v7.py` (V9.T12–T15 + R5) und `test_eval_v7.py` (V9.T16–T19).

### Verifikation (PM-Nachlauf 2026-12-20)
- `cd rl_trader && python -m py_compile env.py train_rl.py eval_rl.py` fehlerfrei.
- `cd rl_trader && python -m pytest -q` → **230 passed** (43.83 s).
- P0-Golden exakt: Signatur `9a98563646d172db456409c3d37c7c53b53af2ee`, 170 Trades, Equity `6393.774837543565`, Net `-3606.225162456435`, Fees `3400.0`.
- Review: PASS mit Hinweisen (Muss-Fix Fee-Gate `0.0=aus` umgesetzt/getestet; unkritisch: BC-Fallback „nächster Cert“ nur im `mr_only`-Zweig, `v9_entries_allowed`/`v9_attempts` zählen durchgelassene Versuche, `entry_ko_dist_atr` formelgleich zu `initial_ko_dist_atr`). Tester: PASS.
- F19-Generator: `f19_v9_net_by_ticker.png` deterministisch (SHA-256 `25b56becec06cb0ffff38fe089216c50f2db0581b956302d199e3509924911af`), `validate_report` 0 Fehler, `abschlussbericht.md` identisch zur Generatorausgabe; Zahlen gegen `eval_metrics.json`/CSVs geprüft (±1e-2).

### Lauf, Daten & Ergebnis
- Datenlücke gelöst: `runs/eval_3ways/_data/ml4t_tol2/` mit 27 CSVs (53.298 Zeilen, 0 NaNs) über temporär installierte TA-Lib 0.8.4 + ta 0.11.0 in `/tmp/opencode/pydeps` erzeugt (nicht im Repo); bei Reset neu erzeugen.
- Smoke `rl_trader/runs/_smoke_v9_20261220_01/` grün. Voll-Lauf `rl_trader/runs/v9_v6mid_1h/` (100 Iter, Seed 42, 8 Envs, Rollout 128, Episode 256, BC 20k/8 Epochen/Anchor 0.5, 1Hour/ml4t/200 $/10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only --variant v9`, Dauer 442.2 s); Config `v9_filter=True`, `block_mr_ratio=2.67`, `min_ko_atr=1.0`, `min_expected_net_usd=20.0`, `max_trades_per_episode=0`.
- Eval `rl_trader/runs/v9_v6mid_1h/eval/` (`val,test,oot`, 40 Artefakte): **Val** 12 Trades / −0.27 % / Net −216.45 $ / MaxDD 1.72 % / KO 5 (41.7 %) / 13 Versuche, 1 Block (Fee); **Test** 21 Trades / −1.89 % / Net −1510.11 $ / MaxDD 3.32 % / KO 11 (52.4 %) / Fees 310 $ / Gross −1200.11 $ / 24 Versuche, 3 Blocks (2 MR, 1 Fee; 12.5 %); **OOT AAPL** 11 Trades / +5.97 % / Net +596.54 $ / MaxDD 4.98 % / KO 1 (9.1 %) / 0 Blocks. Alle Trades 80x/50 %; closed/open: Val 9+3=12, Test 21+0=21, OOT 11+0=11.
- Test je Ticker (Net/Trades/KOs): AMZN −387.46/3/1; DIA −231.88/2/1; GOOG +360.88/3/0; JNJ −359.68/3/2; JPM −330.00/3/3; MSFT −85.92/3/1; NVDA −110.00/1/1; V −366.06/3/2. Ticker-Ziel 2/3 verfehlt (nur GOOG positiv/0 KO); NVDA und V negativ mit KOs.
- **Kalibrier-/Erfolgskriterien überwiegend verfehlt** → negatives Ergebnis (keine Nachoptimierung/V9b): erreicht attempts>0, Blockanteil 12.5 % (5–35 %), Fee/Gross 0.2583 (nur formal); verfehlt Test-Trades 21<50, OOT-Trades 11<25, Test-Net −1510.11 vs. >−234.14, Test-KO 52.4 % vs. <31.6 %, OOT-Net 596.54<1500, Ticker-Ziel 1/3 statt 2/3. Agent handelt sehr wenig (12/21/11) und nur 80x/50 %; max. `entry_mr_ratio` 2.33/2.57/1.83 < 2.67, KO-Puffer-Gate löste nie aus — Filterwirkung im Voll-Lauf kaum getestet, Hypothese nicht bestätigt. V9b bleibt vorab registrierter Fallback ohne Start.

### Dokumentation & Belege
- `rl_trader/reports/v9_v6mid_1h.md`, `rl_trader/reports/figures/f19_v9_net_by_ticker.png`, `rl_trader/reports/abschlussbericht.md` (F19), `generate_experiment_charts.py`, `tests/test_generate_experiment_charts.py`, `wissen/features/f19-experiment-v9-ko-gebuehren-begrenzung.md` (umgesetzt + Ergebnisse), `wissen/features.md` (F19 umgesetzt), `wissen/log.md`, `wissen/entscheidungen/log.md`, `wissen/aufgaben/index.md` (zur Abnahme).
- Beleg-Kommandos:
```bash
cd /content/prepareTraining/rl_trader
python -m py_compile env.py train_rl.py eval_rl.py
python -m pytest -q
# Generator/Validator: generate_experiment_charts.py / validate_report('reports/abschlussbericht.md')
# Voll-Lauf (historisch):
RL_DATA_ROOT=/content/prepareTraining python train_rl.py --env ko --profile ml4t \
  --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only --variant v9 \
  --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \
  --position-size 200 --trade-fee 10 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \
  --run-name v9_v6mid_1h
RL_DATA_ROOT=/content/prepareTraining python eval_rl.py --run-name v9_v6mid_1h --splits val,test,oot
```
- Reset-Hinweis: `rl_trader/runs/` ist gitignored; bei Verlust ml4t_tol2 neu erzeugen und Smoke/Voll/Eval wie oben fahren.

## 2026-12-21 — Abnahme (Projektleitung)

- **Abnahme:** Die Projektleitung hat A26 am 2026-12-21 per Chat abgenommen („Abgenommen“).
- **Stand:** negatives Kalibrierergebnis ohne Nachoptimierung, keine Threshold-Änderung, kein V9b-Start; 230 Tests grün, Review/Tester PASS, Generator/Validator 0 Fehler; Commit `4411ce9`.
- **Folge:** V9b bleibt vorab registrierter Fallback ohne Start; A39/A40 bleiben eigene Folgeaufgaben.

# Nachträge

> **Nachtrag (Mensch, 2026-11-29):** link
> https://gemini.google.com/app/f7f1e4938ef43d16
