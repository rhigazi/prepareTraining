---
type: Feature
title: Experiment V8 — Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz
description: Nachfolge-Experiment auf Basis von v6_mid_base mit gezielter MR-/KO-Gate-Logik und späterem BE/Trail-Schutz, um KO-Raten bei NVDA/GOOG/V zu senken und Gewinner wie MSFT weniger stark zu begrenzen.
status: umgesetzt
priority: hoch
---

# Ziel

Entwicklung, Testung und Evaluierung von Experiment V8 (gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz) auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order) in einem getrennten Run-Ordner `rl_trader/runs/v8_*`, ohne bestehende Runs zu überschreiben. Ziel: KO-Rate und Verluste bei NVDA, GOOG und V senken und Upside-Verlust bei MSFT reduzieren, während OOT-Netto und Testsplit verbessert werden.

# Umfang

- V8-Hebel-/Regime-Logik: 80x nur bei ausreichendem KO-Puffer und nicht extremem entry_mr_ratio; Fallback-Kaskade (60x→30x) nur dort, wo KO-Wahrscheinlichkeit erhöht.
- V8-Schutz-/Exit-Logik: BE/Trail später armen (be_trigger_progress > 0.5) oder moderatere Kalibrierung, damit MSFT-ähnliche Läufe nicht früh abgewürgt werden.
- Basis: 1Hour, ml4t, 200 $, 10 $/Order, --mid-mode v6 --mid-target-exit --mr-only, BC 20k/8 Epochen + Anchor 0.5, 100 Iter, Seed 42.
- Pflicht-Auswertung: Gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) mit Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung.
- Regime-/KO-Befunde zu NVDA, GOOG und V sowie Vergleich gegen v6_mid_base, V7A, V7B, V7C dokumentiert.
- Pflicht-Dokumentation (F14/A21): Text + Bild (PNG) + Wirkungsanalyse pro Experiment-Abschnitt.

# Aufgaben

- [A22: Experiment V8: Gezieltes MR-/KO-Gate + späterer BE/Trail-Schutz](/aufgaben/a22-v8-mr-ko-gate-late-be-trail.md)

# Stand

Umgesetzt (A22). Run `rl_trader/runs/v8_mr_latebe_1h` (Train + Eval). Report `rl_trader/reports/v8_mr_latebe_1h.md`. OOT +6.92 % / Net 692 $ / MaxDD 7.46 % / KOs 7 (21.9 %); Test -1.85 % / -1483 $. Siehe Report für Details und Vergleich vs. v6_mid_base, V7A/B/C.