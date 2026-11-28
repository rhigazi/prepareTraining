---
type: Feature
title: RL V6 — KO-/Hebel-Disziplin & Testsplit-Diagnose
description: KO-/Hebel-Begrenzung auf v6_mid_base und Testsplit-Diagnose (A14).
status: in Umsetzung
priority: hoch
---

# Ziel

KO-Rate und MaxDD auf v6_mid_base senken, ohne den OOT-Netto-Ertrag (+11.93 % / 3579 $) unnötig zu opfern, und den Testsplit (-2.02 %) diagnostizieren.

# Umfang

- Diagnose der 83 KOs (45.4 %) und des 12.18 % MaxDD auf OOT (v6_mid_base): Hebel/Scheine, Marktphasen/Regime.
- Diagnose des Testsplits (-2.02 %).
- Varianten mit KO-/Hebel-Begrenzung auf v6_mid_base (Einstieg-zu-Gegenextrem-Mitte beibehalten):
  - Hebel-Begrenzung / Puffer-Bedingung (kein ungebremstes 80x ohne ausreichenden KO-Puffer in ATR/Distanz; Deckelung/Strafe bei extremem KO-Risiko).
  - Sauberes 50 %/100 %-Sizing (ohne 25 %-Stufe).
  - Schlanker Regime-/Einstiegsfilter aus der Testsplit-Diagnose.
- Auswertung vs. v6_mid_base und v2_ml4t_final (Test + OOT, AAPL/NVDA/MSFT): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, Fees, Gross, Net, Fee/Gross, je Ticker und Schein.
- Telegram-Benachrichtigung via notify.sh.

# Aufgaben

- [A14: KO-/Hebel-Disziplin & Testsplit-Diagnose](/aufgaben/a14-rl-v6-ko-disziplin.md)

# Stand

In Umsetzung.