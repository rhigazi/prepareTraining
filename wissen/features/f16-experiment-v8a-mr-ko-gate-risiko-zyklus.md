---
type: Feature
title: Experiment V8A — Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose
description: V8A als isolierter Lauf auf Basis von v6_mid_base mit gezieltem MR-/KO-Gate und zustandsbehafteter Risiko-/Zyklus-Diagnose, um KO-Raten bei NVDA/GOOG/V zu senken.
status: umgesetzt
priority: hoch
---

# Ziel

Implementieren, testen und evaluieren von Experiment V8A auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8a_v6mid_1h`, um KO-Raten und Verluste bei NVDA, GOOG und V zu senken, ohne den OOT-Netto-Ertrag unnötig abzuwürgen.

# Umfang

- MR-/KO-Gate: entry_mr_ratio (Schwelle aus V7-Befunden, z. B. >= 2.67) und ko_dist_atr statt breitem ATR-Downgrade.
- Risiko-/Zyklus-Diagnose: laufende Verlust-/KO-Serie, Abstand zum Equity-Peak bzw. Bars seit Drawdown, getrennte Auswertung KO/Mid-Exit/BE-Stop/offene Positionen (Referenz: stefan-jansen stateful_strategies.ipynb).
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit allen Pflichtmetriken inkl. getrennter Zählung abgeschlossener vs. am Ende offener Positionen.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.

# Aufgaben

- [A23: V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose](/aufgaben/a23-v8a-mr-ko-gate-risiko-zyklus.md)

# Stand

Umgesetzt (A23). Run `rl_trader/runs/v8a_v6mid_1h` (Training + Eval abgeschlossen). Report `rl_trader/reports/v8a_v6mid_1h.md`. Risiko-/Zyklus-Zähler und geschlossene/offene Positionen in Eval-Aggregaten. User Story: [US-2](/projekt/user-stories/us-2-experiment-v8a-mr-ko-gate-risiko-zyklus.md). Vorgänger: A13–A22.

**Nachtests abgeschlossen (2026-11-29):** A23.T1–T22 in `rl_trader/tests/test_v8a_risk_cycle.py` — 22 passed; Gesamtsuite 192 passed, 0 failed; Commit `149916e`. Behoben: V8A-Train-Log-Kennungen (T16), Eval-Metrics/Log/Report-Parameter (T19), `max_*`-Aggregation als Maximum statt Summe (T20), bedingte `openAtEnd`-Spalte (T21). Obs-Layout: V8A (`mid_mode=v6`) 68 vs. Neutral/Legacy 60, getrennt geprüft. Keine Runs überschrieben; die gespeicherten Eval-Artefakte in `runs/v8a_v6mid_1h/eval/` bleiben unverändert (Re-Eval-Probe nach `/tmp/opencode/v8a_verify`). OOT-Netto exakt 375.6863246157904 USD, in Report und `eval_summary` einheitlich 376 $. Status `umgesetzt`, nachtestgeprüft.