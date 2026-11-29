---
type: Task
title: 'A22: Experiment V8: Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz auf Basis von v6_mid_base (1Hour)'
description: Entwicklung, Testung und Evaluierung von Experiment V8 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner rl_trader/runs/v8_*, ohne bestehende Runs (v2_* bis v7c_*, ko*, *_1h_15m) zu überschreiben.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md
feature: /features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md
owner: ai
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
---

# Ziel

Entwicklung, Testung und Evaluierung von Experiment V8 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8_*`, ohne bestehende Runs (`v2_*` bis `v7c_*`, `ko*`, `*_1h_15m`) zu überschreiben. Ziel ist es, KO-Rate und Verluste bei NVDA, GOOG und V zu senken und den Upside-Verlust von Break-Even/Trailing bei starken Gewinnern wie MSFT (bekannt aus V7C) zu reduzieren, während OOT-Netto und Testsplit im Vergleich zu v6_mid_base (OOT +11,93 % / 3.579 $ Net / Test -2,02 %) sowie V7A–V7C verbessert werden.

Hypothese: Wenn ein Hebel-/Regime-Filter gezielter auf extreme Mean-Reversion-Spitzen (`entry_mr_ratio` / KO-Puffer) statt pauschal auf `atr_pct` achtet und Break-Even-/Trailing erst später bzw. weniger aggressiv greift (damit MSFT-ähnliche Läufe Richtung Mitte nicht früh abgewürgt werden), lassen sich KO-Rate und Drawdown bei NVDA, GOOG und V senken, ohne den OOT-Netto-Ertrag stark zu opfern.

- V8-Hebel-/Regime-Logik (statt breitem ATR-Downgrade): `80x` nur freigeben, wenn KO-Puffer (`ko_dist_atr`) ausreicht und extreme Überdehnung (`entry_mr_ratio`) nicht im Hoch-KO-Bereich liegt; Fallback-Kaskade (`60x → 30x` bzw. gezielter Trade-Verzicht bei extremem `entry_mr_ratio`) nur dort anwenden, wo die KO-Wahrscheinlichkeit tatsächlich erhöht ist.
- V8-Schutz-/Exit-Logik (Gewinner laufen lassen): Break-Even-/Trailing später armen (z. B. `be_trigger_progress > 0.5`) oder `be_fee_cover_usd` / `trail_atr` moderater kalibrieren, damit starke Mid-Target-Läufe (MSFT) nicht vorzeitig ausgestoppt werden.
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42. Overwrite-Guard aktiv.

# Akzeptanzkriterien

- TDD- und Regressionstests (inkl. Legacy-Bit-Identität / P0-Golden und Overwrite-Guard für v8_*) sind grün und gemeinsame Dateien (env.py, train_rl.py, eval_rl.py) wurden seriell/konfliktfrei koordiniert.
- Train- und Eval-Lauf auf 1Hour (ml4t, 200 $, 10 $/Order) schreibt Artefakte sauber in `rl_trader/runs/v8_*` und lässt bestehende Runs unangetastet.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Regime-/KO-Befunde zu NVDA, GOOG und V sowie der Vergleich gegen v6_mid_base, V7A, V7B und V7C sind im Report und in der Wissensdatenbank dokumentiert.
- Push nach GitHub ist erfolgt und Telegram-Meldung via tools/telegram_send.py ist abgesetzt (bzw. fehlende config.json dokumentiert).
- Pflicht-Dokumentation (F14/A21): Text + Bild (PNG) + Wirkungsanalyse pro Experiment-Abschnitt (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung).

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Feature: [F14](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Vorgänger: A13 (V6), A14 (KO-/Hebel-Disziplin), A15 (V7), A16 (V7A), A17 (V7B), A18 (V7C), A19 (Regime-ATR-Analyse).
- Notebook: https://gemini.google.com/notebook/90afc2be-98ae-4884-8de4-e0d5c45bab3b
- Bestehende Runs: v6_mid_base, v7a_v6mid_1h, v7b_v6mid_1h, v7c_v6mid_1h (read-only).
- Kalibrierungs-/Regime-Hinweis: Hohe entry_mr_ratio-Werte (ab ≥ 2,67 rund 67,6 % KOs auf OOT) fielen als starker KO-Treiber auf, während entry_atr_pct allein keinen klaren Zusammenhang zeigte; Regime-Linse für NVDA, GOOG und V als Risiko-Filter statt als reines Entry-Signal.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.