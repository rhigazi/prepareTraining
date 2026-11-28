---
type: Task
title: "A13: RL V6 — Neue Mean-Reversion-Mitte & mehrere RL-Varianten"
description: Einstieg-zu-Gegenextrem-Mitte (Distanz/2 im Fenster der letzten zwei SMA-Crosses) und RL-Varianten v6_mid_base/ratio/sizing.
task_status: abgeschlossen
phase: 8 Abgeschlossen
freigabe: true
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-rl-v6.md
feature: /features/f11-rl-v6-neue-mitte.md
---

# Ziel

Neue kausale Mean-Reversion-Mitte (Einstieg → Gegenextrem, halber Abstand) als RL-Ziel einführen und in mehreren RL-Varianten (v6_mid_base, v6_mid_ratio, v6_mid_sizing) trainieren/evaluieren, um Trefferquote und Netto-Ertrag nach Gebühren zu verbessern.

# Akzeptanzkriterien

- Schritt 0: Aufgabe in der Wissensdatenbank angelegt (dieses Ticket) mit Ziel, Mitte-Definition, RL-Varianten, Evaluierungskriterien, Telegram-Benachrichtigung; bestehende Runs nicht überschrieben.
- Schritt 1: Neue Mean-Reversion-Mitte kausal implementiert:
  - Bei Einstiegssignal rückwärts in das Zeitfenster der letzten zwei SMA-Schnittpunkte (cross[-2]..cross[-1]).
  - Hoch-/oberes Extremum beim Einstieg → rückwärts Tief (Low) suchen; Tief-/unteres Extremum → rückwärts Hoch (High) suchen.
  - Mitte = halber Abstand zwischen Einstieg und Gegenextrem.
  - State enthält: Abstand/Restweg zur Mitte, KO-Abstand, erwarteter Netto-PnL nach 10 $ Ordergebühr / 20 $ Round-Trip bei 200 $ Einsatz.
- Schritt 2: RL-Varianten (primär 1Hour, ml4t-Signale, BC-Warmstart + BC-Anker gegen Flat-Kollaps) unter `rl_trader/runs/v6_*`:
  - v6_mid_base: direkter Ausstieg an der Mitte, ohne starren Ratio-Zwang.
  - v6_mid_ratio: abgestuftes Verhältnis Ziel-Mitte-Abstand/KO-Abstand + Kosten-Ratio (ohne harte 0-Trade-Blockade).
  - v6_mid_sizing: flexibler Hebel (22x/30x/60x/80x) und Positionsgröße/Exit-Timing.
- Schritt 3: Auswertung getrennt nach Testsplit und OOT (AAPL, NVDA, MSFT): Return, MaxDD, Trades, Win-Rate, Ø Haltedauer, KOs, KO-Rate, Fees $, Gross $, Net $, Fee/Gross, Schein-/Größen-Verteilung, Exit-Gründe. Status in Wissensdatenbank aktualisieren, Code + Ergebnisse pushen (rhigazi/prepareTraining), Zusammenfassung per notify.sh/Telegram.

# Testfälle (TDD)

- Unit-Test: Mitte-Berechnung bei Hoch-Einstieg (Tief im Fenster) und Tief-Einstieg (Hoch im Fenster) ohne Lookahead.
- Unit-Test: Fenster-Grenzen cross[-2]..cross[-1] korrekt; fehlendes Fenster → None/NaN.
- Smoke-Test: Training einer Variante läuft durch und schreibt Checkpoint + Metriken.

# Kontext

Wieder aufgenommene Anweisung der Projektleitung (RL V6). Bestehende Runs (v2_*, v3_*, v4_*, v5_*, ko*, *_1h_15m) dürfen nicht überschrieben werden — neue Läufe unter `rl_trader/runs/v6_*`. Telegram-Benachrichtigung via `tools/telegram_send.py` (config.json vorhanden). Basis: `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, ml4t-Signale.

# Betroffene Dateien

- `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`
- `rl_trader/runs/v6_*` (neu)
- `wissen/features/f11-rl-v6-neue-mitte.md`, `wissen/aufgaben/a13-rl-v6-neue-mitte.md`

# Plan (planner, 2026-11-28)

Granulare TDD-Planung (siehe Subagent-Ergebnis). Pakete:

- **P0** Baseline-Freeze (Charakterisierungs-Tests, `rl_trader/tests/`, kein Prod-Code) — Sicherheitsnetz.
- **P1** `rl_trader/mid_targets.py` (neu): kausale Mitte-Berechnung (Fenster der letzten zwei SMA-Crosses, Hoch/Tief → Gegenextrem, halber Abstand), 12 Unit-Tests.
- **P2** `rl_trader/env.py`: V6-Obs-Block (+8), fixiertes Ziel je Trade, `mid_target`-Exit, Ratio-Shaping, Edge-Filter; Legacy bit-identisch; 13 Tests.
- **P3** `rl_trader/train_rl.py`: V6-Flags durchreichen, Run-Overwrite-Guard (`ensure_run_dir`), Smoke-Lauf; 7 Tests.
- **P4** `rl_trader/eval_rl.py`: V6-Metriken, Summary-Text (pure Funktion), CSV-/Report-Erweiterung; 7 Tests.
- **P5** Ausführung: drei Varianten `v6_mid_base/ratio/sizing` (1Hour, ml4t, BC-Warmstart+Anchor) + Eval + Report `rl_trader/reports/v6_mid_1h.md`; 6 Szenarien.
- **P6** Dokumentation, Telegram, Commit+Push.

Reihenfolge: P0 → P1 → P2 → (P3 ∥ P4) → P5 → P6. Kritischer Pfad: P0→P1→P2→P3→P5→P6.

Offene Design-Entscheidungen (Defaults im Plan, PM-Bestätigung erbeten): D1 Extremdefinition (Extremwert im Fenster, Gleichstand → frühester Index), D2 Fenstergrenze inklusiv, D3 Mid-Exit Close-Trigger, D4 Obs anhängen (Legacy unangetastet), D5 keine harte Rendite-Schwelle (explorativ), D6 `mean_revert_target` in V6 exklusiv.

Risiken: Obs-Dim-Bruch (Mitigation: anhängen nur V6), Flat-Kollaps (BC-Warmstart + Anchor), kleine Trainingsbasis (6 Serien, Varianz ausweisen), Run-Overwrite (Guard).

# Ergebnisse

**Gesamtergebnis (A13 abgeschlossen):** P0–P4: 45 Tests grün. P5: drei Varianten trainiert+evaluiert. Bestes Ergebnis v6_mid_base/ratio OOT **+11.93 %** / Net **3579 $** (vs. v2 +6.80 %/2039 $, v5 +8.70 %/2609 $). Testsplit bleibt negativ (−2.02 %). Report `rl_trader/reports/v6_mid_1h.md`. Alle bestehenden Runs unverändert.

## P5 — Ausführung (abgeschlossen)
- Drei Varianten trainiert (100 Iter., 1Hour, ml4t, BC-Warmstart+Anchor) + Eval + Report.
- v6_mid_base: Test −2.02 % / 66 Trades / 27 KOs; OOT **+11.93 %** / 183 Trades / 83 KOs / Net **3579 $**; Mid-Exits 13 (Test) / 47 (OOT).
- v6_mid_ratio: identisch zu base (Ratio-Bonus ohne messbare Wirkung).
- v6_mid_sizing: Test −1.28 %; OOT **−1.07 %** / 195 Trades / 85 KOs / Net **−320 $** (25 %-Stufe ungenutzt).
- Report: `rl_trader/reports/v6_mid_1h.md`. Bestehende Runs unverändert.

## P4 — Evaluierung (abgeschlossen)
- `rl_trader/eval_rl.py`: V6-Kennzahlen (`mid_exit_count`, `mid_exit_rate`, `mid_hit_rate`, `avg_entry_mid_ratio`, `avg_entry_expected_net_usd`, `avg_mid_rest_frac_at_exit`, `avg_max_mid_proximity`, `mid_realized_vs_expected`) in `ko_env_result` und `ko_aggregate`; CSV-Spalten (`trades_*`, `by_ticker_*`, `by_timeframe_*`); V6-Reportblock; `format_summary_text(report)` pure Funktion; Flags `--mid-mode`, `--mid-ratio-no-block` mit Checkpoint-Fallback; Summary als `eval_summary.txt`.
- Neue Tests `rl_trader/tests/test_eval_v6.py`: T4.1–T4.7 (8 Tests) grün.
- Gesamtsuite: **45 passed** (37 P0-P3 + 8 P4); Legacy-Eval unverändert (Golden net −3606.23, 170 Trades, Fees 3400).

## P3 — Training-Wiring (abgeschlossen)
- `rl_trader/train_rl.py`: `ensure_run_dir` (Run-Overwrite-Guard), V6-Flags (`--mid-mode`, `--mid-target-exit`, `--mid-ratio-bonus`, `--mid-ratio-ref`, `--mid-ratio-no-block`, `--mid-window-max`, `--allow-run-overwrite`), V6-Kwargs signaturbasiert an Env, `checkpoint["mid_mode"]`, `train_meta.json` mit `mid_mode`/`obs_dim`/`n_actions`/`run_name`.
- Neue Tests `rl_trader/tests/test_train_rl_v6.py`: T3.1–T3.7 (7 Tests) grün.
- Smoke-Lauf (1 Iteration) erzeugt alle 4 Artefakte; Guard blockt zweiten Lauf.
- Hinweis: `--mid-target-exit`, `--mid-ratio-ref`, `--mid-window-max` haben aktuell keine Env-Wirkung (P2 hat keine Parameter dafür) — Defaults im Plan; Entscheidung beim PM.

## P2 — Env-Integration V6 (abgeschlossen)
- `rl_trader/env.py` (einziger Prod-Code): `SeriesData` +5 V6-Felder, `build_series()` füllt sie kausal via `mr_mid_targets`; `KOTradingEnv(mid_mode="legacy"|"v6", mid_ratio_no_block=...)`, V6-Obs-Block +8 (1 Profil 60→68, 3 Profile 76→84; legacy 49/65 unverändert), fixiertes Ziel je Trade, `mid_target`-Exit, Ratio-Shaping, Edge-Filter richtungsabhängig, drei Size-Tiers → 26 Actions, Trade-Log erweitert, Zähler `mid_target_entries`/`mid_exit_count`.
- Neue Tests `rl_trader/tests/test_env_v6.py`: T2.1–T2.13 (13 Tests) grün; Legacy bit-identisch (P0-Signatur `9a9856…`).
- Gesamtsuite: **30 passed** (17 P0+P1 + 13 P2).
- Smoke: 239-Schritte-Episode über 3 Profile in v6 und legacy ohne Exception, Mid-Exits treten auf.

## P1 — Mitte-Kern (abgeschlossen)
- Neue Datei `rl_trader/mid_targets.py`: `MidTargets` (frozen dataclass), `mr_window_start`, `mr_mid_targets` (kausal, O(n) mit monotone Deques, max_window=500, Gleichstand → frühester Index).
- Neue Tests `rl_trader/tests/test_mid_targets.py`: T1.1–T1.12 (12 Tests) grün.
- Gesamtsuite: **17 passed** (12 P1 + 5 P0).
- Prod-Code und Runs unverändert.

## P0 — Baseline-Freeze (abgeschlossen)
- Neue Testdateien: `rl_trader/tests/__init__.py`, `conftest.py`, `helpers.py` (`make_series`), `test_env_baseline.py`.
- Tests T0.1–T0.5: **5 passed** (`python3 -m pytest rl_trader/tests -q`), `py_compile` ohne Fehler.
- Golden-Werte dokumentiert: `_entry_edge(100,0,0)` = (5.0715, 4.9867, 0.4569, 4.0715); `_causal_mid` Stichproben (idx0→100.0, 20→102.2854, 100→102.5472, 239→106.6287); Episode: 170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0, 0 KOs, SHA-1 `9a98563646d172db456409c3d37c7c53b53af2ee`.
- Prod-Code und bestehende Runs unverändert.