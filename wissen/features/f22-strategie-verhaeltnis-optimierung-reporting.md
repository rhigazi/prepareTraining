---
type: Feature
title: Strategie- & Verhältnis-Optimierung (1Hour vs. 15Min & Out-of-Ticker) mit Reporting-Lauf & Grafik
description: RL-Lauf auf Basis von v6_mid_base, der kausale Verhältnisgrößen im State nutzt (KO-Puffer/ATR, Restweg zu Mitte/SMA-Cross zu PnL/Gebühren, Haltedauer, Drawdown), Ziel-Exits an Mitte/SMA-Cross lernt und getrennt nach 1Hour/15Min sowie Out-of-Ticker (AAPL + weiterer Ticker) mit Pflicht-Reporting (a29_report.md + 3-Panel-Grafik, 300 DPI) ausgewertet wird.
status: umgesetzt
priority: hoch
---

# Ziel

Ratio-basierte Strategieoptimierung auf dem Knock-out-Framework (200 $ Einsatz, 10 $/Order, 20 $ Round-Trip): zügige Ziel-Exits an Mitte (Mean-Reversion) oder SMA-Cross lernen, KOs/Drawdowns bei anfälligen Werten (NVDA, GOOG, V) begrenzen, ohne starke Werte (MSFT, AAPL) abzuwürgen, und die Ergebnisse getrennt nach Timeframe und Out-of-Ticker belastbar prüfen.

# Umfang

- Kausale Verhältnis-Features im State (KO-Puffer zu ATR; Restweg zu Mitte/SMA-Cross im Verhältnis zu PnL und 10-$ Gebühren; Haltedauer; Drawdown) inkl. Schein-Wahl (22x/30x/60x/80x bzw. konfiguriert); Reward = Netto-PnL nach Gebühren abzüglich Risiko-/Drawdown-/KO-Effekte.
- Smoke-Test (1 Iteration, synthetische Daten), danach Trainings-/Evaluationsläufe (`val`, `test`, `oot` inkl. AAPL + weiterem Fremd-Ticker) unter `rl_trader/runs/a29_*` für `1Hour` und `15Min`.
- Eval-Ausgabe gesamt / je Ticker / je Timeframe mit allen Pflichtkennzahlen inkl. `closed_trade_count` vs. `open_at_end_count`.
- Pflicht-Reporting: `rl_trader/reports/a29_report.md` + `rl_trader/reports/a29_comparison.png` (300 DPI, 3 Panels) mit Wirkungs-/Mechanik-Erklärung; Lücken/Annahmen explizit dokumentieren.
- Isolation: bestehende Runs (`v2_*` bis `v9_*`, `ko*`, `*_1h_15m`) unberührt, Overwrite-Guard aktiv, P0-Golden/Legacy grün.

# Abgrenzung

- A29 ist kein neuer Gate-/BE-Trail-Aufguss (V8/V9-Linie bleibt A26): Der Eingriff liegt in Verhältnis-Features im State und der Exit-Steuerung (Mitte/SMA-Cross), nicht in einem breiten Hebel-Block.
- Keine Live-Orders; ausschließlich historische Simulation. Positive Rendite ist kein Akzeptanzkriterium.
- Datei-Konflikt: A26/A28 berühren voraussichtlich dieselben Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) — Umsetzung nur sequenziell, nie parallel zu deren Coder-Phasen.

# Verweise

- Aufgabe: [/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md](/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md)
- User Story: [/projekt/user-stories/us-8-strategie-verhaeltnis-optimierung-reporting.md](/projekt/user-stories/us-8-strategie-verhaeltnis-optimierung-reporting.md)
- Basis/Vorgänger: [V6/F11](/features/f11-rl-v6-neue-mitte.md), [V9/F19 (A26)](/features/f19-experiment-v9-ko-gebuehren-begrenzung.md), [Parameter-Suche/F21 (A28)](/features/f21-rl-mean-reversion-parameter-suche.md), [Pflicht-Doku/F14 (A21)](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
