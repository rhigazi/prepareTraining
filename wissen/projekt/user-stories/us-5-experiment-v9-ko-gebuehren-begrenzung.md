---
type: User Story
title: 'US-5: Experiment V9 — Gezielte Begrenzung von KOs & Gebühren bei NVDA, GOOG und V'
description: V9 als isolierter Lauf auf Basis von v6_mid_base, der extreme Mean-Reversion-Setups und zu geringe KO-Puffer gezielt blockt sowie Übertrading/Gebühren begrenzt, ohne gute MSFT-/AAPL-Setups breit herunterzustufen und ohne Gewinner-Upside durch einen frühen BE/Trail zu verlieren.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich Experiment V9 testen und auswerten lassen, um KO-Raten und Gebührenbelastung bei NVDA, GOOG und V zu senken und starke Gewinnerläufe zu schonen, ohne den OOT-Netto-Ertrag von v6_mid_base unnötig zu opfern.

# Akzeptanzkriterien

- Unit-, Integrations- und Regressionstests inkl. Kausalität (keine zukünftigen Bars), `reset()`, Overwrite-Guard (`FileExistsError` ohne `--allow-run-overwrite`) und Legacy-Bit-Identität / P0-Golden (170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0) sind grün; `py_compile` über `env.py`, `train_rl.py`, `eval_rl.py` fehlerfrei.
- Gemeinsame Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) seriell/konfliktfrei bearbeitet; bestehende Runs `v2_*` bis `v8c_*` unberührt.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte nach `rl_trader/runs/v9_*`.
- Auswertung gesamt und je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) über val/test/oot mit Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung sowie getrennter Zählung geschlossener vs. am Ende offener Positionen.
- Abschlussbericht und Wissensdatenbank enthalten Text, ein Chart/Bild mit Einheiten und Vergleichsbezug, eine Kausal-/Mechanik-Erklärung (inkl. Abgrenzung zu Scheingenauigkeit/kleinen Stichproben), die Regime-/Risiko-Notiz zu NVDA, GOOG und V sowie den Vergleich gegen v6_mid_base, V7A–V7C und V8 (V8A/V8B/V8C).
- Änderungen sind nach GitHub gepusht (Commit-Hash dokumentiert) und per `tools/telegram_send.py` gemeldet (fehlende `config.json` im Chat dokumentiert).
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse für den V9-Abschnitt vollständig.

# Technische Hinweise

- Basis: 1Hour, ml4t, 200 $, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC 20k/8 Epochen + Anchor 0.5, 100 Iterationen, Seed 42.
- Ansatz: gezieltes Blocken extremer `entry_mr_ratio`-Setups (insb. `>= 2,67`) und zu geringer KO-Puffer (`ko_dist_atr`), **kein** breites Herunterstufen guter 2,0–2,67-Setups (V8A-Lehre: Gate bremste OOT) und **kein** früher BE/Trail (V7C-Lehre: trunciert MSFT-Gewinner).
- Zusätzlich: Begrenzung von Übertrading/Fee-Frass (10 $/Order bzw. 20 $ Round-Trip auf 200 $ Position) über einen kostenbewussten Einstiegsfilter, nicht über ein globales Trade-Limit.
- Run-Name: `v9_v6mid_1h` (isoliert, Overwrite-Guard aktiv); bestehende Runs `v2_*` bis `v8c_*` dürfen nicht überschrieben werden.
- Offene Parameter (vom `planner`/`coder` zu kalibrieren, mit dokumentierter Begründung): Block-Schwelle (`gate_block_mr_ratio`-ähnlich), Mindest-`ko_dist_atr`, Kosten-/Edge-Schwelle und ggf. maximale Trades pro Episode/Bar.
