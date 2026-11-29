---
type: Task
title: 'A25: V8C: Kombinierter Lauf Gezieltes Gate + Späterer BE/Trail (v8c_combined_v8) auf Basis von v6_mid_base (1Hour)'
description: Testen und evaluieren von V8C (Kombination aus gezieltem Gate und späterem BE/Trail) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in rl_trader/runs/v8c_v6mid_1h, ohne bestehende Runs zu überschreiben.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md
feature: /features/f18-experiment-v8c-kombinierter-lauf.md
owner: ai
freigabe: false
aktuell: "PM: angenommen, Freigabe ausstehend"
---

# Ziel

Testen und evaluieren von V8C (Kombination aus der gezielten Gate-Logik von V8A und dem späteren/moderateren BE-/Trailing-Schutz von V8B) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order, 100 Iterationen, Seed 42) im getrennten Run-Ordner `rl_trader/runs/v8c_v6mid_1h`, ohne bestehende Runs (`v2_*` bis `v8b_`, `ko`, `*_1h_15m`) zu überschreiben. Geprüft wird, ob die Kombination MaxDD und KO-Raten (insbesondere bei NVDA, GOOG und V) senkt, ohne OOT-Netto und Gewinner-Trades wie in V7C zu stark auszubremsen.

# Akzeptanzkriterien

- Kombinations- und Integrations-Tests für das Zusammenspiel beider Mechanismen, Overwrite-Guard, `py_compile`, P0-Golden sowie die gesamte Testsuite sind grün und bestehende Runs blieben unberührt.
- Training und Evaluation auf 1Hour (ml4t, 200 $, 10 $/Order) schreiben alle Artefakte sauber in `rl_trader/runs/v8c_v6mid_1h`.
- Auswertung Gesamt sowie je Ticker (AAPL, NVDA, MSFT, plus Einordnung GOOG und V) enthält Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross und Schein-Verteilung.
- Abschlussbericht (`rl_trader/reports/v8_variants_1h.md`) und Wissensdatenbank enthalten Text, ein passendes Vergleichsdiagramm mit Kausal-/Mechanik-Erklärung, Fehler-/Regime-Notiz zu NVDA, GOOG und V sowie den Gesamtvergleich gegen v6_mid_base, V7A, V7B, V7C, V8A und V8B.
- Push nach GitHub (Commit-Hash dokumentiert) und Telegram-Meldung via `tools/telegram_send.py` (oder fehlende `config.json` im Chat dokumentiert) sind erfolgt.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse pro Experiment-Abschnitt.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [US-4](/projekt/user-stories/us-4-experiment-v8c-kombinierter-lauf.md)
- Feature: [F18](/features/f18-experiment-v8c-kombinierter-lauf.md)
- Vorgänger: A13–A24 (A24 = V8B, geplant, Freigabe ausstehend).
- Reihenfolge: V8A → V8B → V8C sequenziell. `rl_trader/env.py` seriell bearbeiten.
- Konkrete Ausführungsregeln: Training `python train_rl.py --env ko --profile ml4t --run-name v8c_v6mid_1h --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --iterations 100 --n-envs 8 --rollout 128 --episode-len 256 --seed 42 --position-size 200 --trade-fee 10` (ergänzt um V8-Flags). Evaluation: `python eval_rl.py --run-name v8c_v6mid_1h --splits val,test,oot`.
- Pflicht-Inhalt Bericht: Text zur Wirkung, passendes Bild/Chart mit Achsen/Einheiten/Vergleichsbezug, Erklärung zum Bild (Mechanik, keine Scheingenauigkeit).

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle, Ergebnis, Befunde, offene Punkte und Belege.