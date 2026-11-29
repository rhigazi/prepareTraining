---
type: Feature
title: Experiment V9 — Gezielte KO-/Gebühren-Begrenzung bei NVDA, GOOG und V
description: V9 als isolierter Lauf auf Basis von v6_mid_base, der extreme Mean-Reversion-Setups und zu geringe KO-Puffer gezielt blockt sowie Übertrading/Gebühren begrenzt, ohne gute Setups breit herunterzustufen und ohne Gewinner-Upside durch frühen BE/Trail zu verlieren.
status: offen
priority: hoch
---

# Ziel

Entwicklung, Testung und Evaluierung von V9 auf Basis von v6_mid_base (1Hour, ml4t, 200 $, 10 $/Order), um die wiederholt negativen Ergebnisse, hohen KO-Raten und Fee/Gross-Verhältnisse bei NVDA, GOOG und V zu senken und den Upside-Verlust von Gewinnern zu vermeiden, ohne den OOT-Netto-Ertrag unnötig abzuwürgen.

# Umfang

- Gezieltes Blocken extremer `entry_mr_ratio`-Setups (insb. `>= 2,67`) und zu geringer KO-Puffer (`ko_dist_atr`).
- Kein breites Herunterstufen guter 2,0–2,67-Setups und kein früher BE/Trail (Lehren aus V8A/V7C).
- Kostenbewusster Einstiegsfilter gegen Übertrading/Fee-Frass (10 $/Order, 20 $ Round-Trip auf 200 $).
- Getrennte Zählung geschlossener vs. am Ende offener Positionen.
- Pflicht-Auswertung gesamt + je Ticker (AAPL, NVDA, MSFT, plus GOOG und V) über val/test/oot.
- Pflicht-Dokumentation (F14/A21): Text + Bild + Wirkungsanalyse.
- Isolation: Run `rl_trader/runs/v9_v6mid_1h`, bestehende Runs `v2_*` bis `v8c_*` unberührt.

# Abgrenzung

- V9 ist **kein** weiterer Gate-/BE-Trail-Aufguss von V8: Der Hebel wird nicht breit gedrosselt, und es gibt keinen Break-Even-/Trailing-Eingriff in laufende Gewinner.
- Der Eingriff liegt auf der Einstiegsseite (Setup-Auswahl + Kosten-/Edge-Schwelle); die Exit-Mechanik von v6_mid_base bleibt erhalten.

# Verweise

- Aufgabe: [/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md](/aufgaben/a26-v9-gezielte-ko-gebuehren-begrenzung.md)
- User Story: [/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md](/projekt/user-stories/us-5-experiment-v9-ko-gebuehren-begrenzung.md)
- Vorgänger: [V8A](/features/f16-experiment-v8a-mr-ko-gate-risiko-zyklus.md), [V8B](/features/f17-experiment-v8b-spaeterer-be-trail.md), [V8C](/features/f18-experiment-v8c-kombinierter-lauf.md)
- Befundlage: `rl_trader/reports/v8_variants_1h.md`, `rl_trader/reports/v7_variants_1h.md`, `rl_trader/reports/v6_mid_1h.md`
