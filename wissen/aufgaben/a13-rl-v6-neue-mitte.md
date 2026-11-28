---
type: Task
title: "A13: RL V6 — Neue Mean-Reversion-Mitte & mehrere RL-Varianten"
description: Einstieg-zu-Gegenextrem-Mitte (Distanz/2 im Fenster der letzten zwei SMA-Crosses) und RL-Varianten v6_mid_base/ratio/sizing.
task_status: offen
phase: 1 Konzeption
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

# Ergebnisse

Noch keine (Aufgabe neu angelegt).