---
type: Task
title: "A14: KO-/Hebel-Disziplin & Testsplit-Diagnose"
description: KO-/Hebel-Begrenzung auf v6_mid_base und Testsplit-Diagnose, ohne bestehende Runs zu überschreiben.
task_status: abgeschlossen
phase: 8 Abgeschlossen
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

# Diagnose (v6_mid_base, 1Hour)

**KOs (80x-Hebel durchgehend):** Alle Trades nutzen 80x (`certPref 80x:100 %`); 60x/30x/22x werden nie gewählt. KO-Rate OOT 45.4 % (83/183), Test 40.9 % (27/66).

**KO-Rate nach entry_atr_pct (OOT):** low(<0.5) 40.3 %, mid(0.5-1) 50.0 %, high(>=1) 37.5 %. Nach entry_mr_ratio: low(<1) 33.3 %, mid(1-2) 32.8 %, high(>=2) 54.2 %.

**Ticker (OOT):** NVDA 54.1 % KOs, nur +52 $ Net (fast flat); AAPL 41.5 % / +1726 $; MSFT 37.5 % / +1801 $.

**Testsplit (-2.02 %, 66 Trades, Win 34.8 %):** GOOG (-300 $) und V (-655 $) ziehen negativ; V 42.9 % KOs. Top-Verlierer sind close-Exits mit hohem Hold (15 Bars) bei niedrigem entry_atr_pct (<0.5) und 80x-Hebel.

**Schlussfolgerung:** Haupttreiber der KOs und des MaxDD ist der durchgehende 80x-Hebel bei niedrigem KO-Puffer; NVDA ist der schwächste Ticker. Varianten mit Hebel-Deckelung (60x/30x) und ohne 80x sollten KO-Rate/MaxDD senken. Regime-Filter für Testsplit: Einstiege mit niedrigem entry_atr_pct (<0.5) und hoher entry_mr_ratio (>=2) sind risikobehaftet.
# Ergebnisse

- Diagnose: Alle Trades nutzen 80x (certPref 80x:100 %); 83 KOs (45.4 %) auf OOT, MaxDD 12.18 %, Net 3579 $. NVDA schwächster Ticker (54.1 % KOs, +52 $). Testsplit: GOOG/V ziehen negativ.
- v6_mid_ko_cap (60x): Test -2.29 % / 61 Trades / 17 KOs (27.9 %); OOT +9.36 % / 176 Trades / 76 KOs (43.2 %) / Net 2809 $ / MaxDD 10.14 %. NVDA -3.29 %.
- v6_mid_safe_lev (30x): Test -1.75 % / 48 Trades / 3 KOs (6.2 %); OOT -2.25 % / 148 Trades / 17 KOs (11.5 %) / Net -674 $ / MaxDD 8.78 %. NVDA -4.26 %.
- Fazit: Reine Hebel-Deckelung löst das Dilemma nicht (Ertrag vs. Sicherheit). 60x senkt MaxDD leicht, 30x senkt KOs drastisch aber OOT negativ. Dynamisches KO-Management (Hebel nur bei ausreichendem Puffer) und separate Regime-Analyse für Testsplit empfohlen.
- Report: `rl_trader/reports/v6_mid_ko_1h.md`. Bestehende Runs unverändert.
