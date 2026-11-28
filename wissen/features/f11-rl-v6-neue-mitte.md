---
type: Feature
title: RL V6 — Neue Mean-Reversion-Mitte & mehrere RL-Varianten
description: Einstieg-zu-Gegenextrem-Mitte (Distanz/2 im Fenster der letzten zwei SMA-Crosses) und RL-Varianten v6_mid_base/ratio/sizing.
status: in Umsetzung
priority: hoch
---

# Ziel

Neue kausale Mean-Reversion-Mitte (Einstieg → Gegenextrem, halber Abstand) als RL-Ziel einführen und in mehreren RL-Varianten (v6_mid_base, v6_mid_ratio, v6_mid_sizing) trainieren/evaluieren, um Trefferquote und Netto-Ertrag nach Gebühren zu verbessern.

# Umfang

- Neue Mitte: kausal, Fenster der letzten zwei SMA-Schnittpunkte (cross[-2]..cross[-1]); bei Hoch-Einstieg Tief suchen, bei Tief-Einstieg Hoch suchen; Mitte = halber Abstand (Einstieg↔Gegenextrem). State: Abstand/Restweg zur Mitte, KO-Abstand, erwarteter Netto-PnL nach 10 $/20 $ Gebühren bei 200 $ Einsatz.
- RL-Varianten (primär 1Hour, ml4t-Signale, BC-Warmstart + BC-Anker gegen Flat-Kollaps):
  - v6_mid_base: direkter Ausstieg an der Mitte, ohne starren Ratio-Zwang.
  - v6_mid_ratio: abgestuftes Verhältnis Ziel-Mitte-Abstand/KO-Abstand + Kosten-Ratio (ohne harte 0-Trade-Blockade).
  - v6_mid_sizing: flexibler Hebel (22x/30x/60x/80x) und Positionsgröße/Exit-Timing.
- Evaluierung: Test + OOT (AAPL, NVDA, MSFT): Return, MaxDD, Trades, Win-Rate, Ø Haltedauer, KOs, KO-Rate, Fees, Gross, Net, Fee/Gross, Schein-/Größen-Verteilung, Exit-Gründe.
- Bestehende Runs (v2_*, v3_*, v4_*, v5_*, ko*, *_1h_15m) nicht überschreiben.
- Telegram-Benachrichtigung via notify.sh bei Abschluss.

# Aufgaben

- [A13: RL V6 — Neue Mean-Reversion-Mitte & Varianten](/aufgaben/a13-rl-v6-neue-mitte.md)

# Stand

Offen (wieder aufgenommene Anweisung der Projektleitung).