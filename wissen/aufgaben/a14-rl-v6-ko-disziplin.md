---
type: Task
title: "A14: KO-/Hebel-Disziplin & Testsplit-Diagnose"
description: KO-/Hebel-Begrenzung auf v6_mid_base und Testsplit-Diagnose, ohne bestehende Runs zu überschreiben.
task_status: in Umsetzung
phase: 3 Umsetzung
priority: hoch
assigned_to: coder
freigabe: true
feature: /features/f12-rl-v6-ko-disziplin.md
---

# Ziel

KO-Rate und MaxDD auf v6_mid_base senken, ohne den OOT-Netto-Ertrag (+11.93 % / 3579 $) unnötig zu opfern, und den Testsplit (-2.02 %) diagnostizieren.

# Akzeptanzkriterien

- Schritt 0: Ticket in Wissensdatenbank angelegt (dieses Ticket) mit Ziel, Varianten, Evaluierung auf Test und OOT (AAPL, NVDA, MSFT) sowie Telegram-Benachrichtigung.
- Schritt 1: Diagnose der Knock-outs & des Testsplits:
  - Welche Scheine/Hebel (80x vs. 60x/30x/22x) verursachen den Großteil der 83 KOs (45.4 %) und des 12.18 % MaxDD auf OOT?
  - Welche Trades/Marktphasen/Regime ziehen den Testsplit auf -2.02 %?
- Schritt 2: KO-/Hebel-Begrenzung & Schutz auf v6_mid_base (Einstieg-zu-Gegenextrem-Mitte beibehalten):
  - Hebel-Begrenzung / Puffer-Bedingung (kein ungebremstes 80x ohne ausreichenden KO-Puffer in ATR/Distanz; Deckelung/Strafe bei extremem KO-Risiko).
  - Sauberes 50 %/100 %-Sizing (ohne 25 %-Stufe).
  - Schlanker Regime-/Einstiegsfilter aus der Testsplit-Diagnose.
  - Neue Runs unter `rl_trader/runs/v6_mid_ko_cap` / `v6_mid_safe_lev` (bestehende Runs nicht überschreiben).
- Schritt 3: Auswertung vs. v6_mid_base und v2_ml4t_final (Test + OOT, AAPL/NVDA/MSFT): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees $, Gross $, Net $, Fee/Gross, je Ticker und Schein. Status aktualisieren, Code+Ergebnisse pushen, Zusammenfassung per Telegram (notify.sh).

# Testfälle (TDD)

- Diagnose-Skript/Analyse der Trade-Logs (v6_mid_base) ohne Codeänderung.
- Smoke: Training einer neuen Variante läuft durch und schreibt Artefakte.
- Regression: P0-P4-Suite (45 Tests) grün.

# Kontext

Wieder aufgenommene Anweisung der Projektleitung (A14). Basis: v6_mid_base (1Hour, ml4t). Bestehende Runs (v2_* bis v6_*, ko*, *_1h_15m) nicht überschreiben. Telegram via `tools/telegram_send.py` (config.json vorhanden). Diagnose auf Trade-Logs in `rl_trader/runs/v6_mid_base/eval/trades_*_rl_agent.csv`.

# Betroffene Dateien

- `rl_trader/env.py` (ggf. neue Env-Flags für KO-Cap/Sizing)
- `rl_trader/train_rl.py` (ggf. neue Flags)
- `rl_trader/runs/v6_mid_ko_cap`, `v6_mid_safe_lev` (neu)
- `rl_trader/reports/v6_mid_ko_1h.md` (neu)
- `wissen/features/f12-rl-v6-ko-disziplin.md`, `wissen/aufgaben/a14-rl-v6-ko-disziplin.md`

# Ergebnisse

Noch keine.