# rsi_divergence_opt v2.0.0 (A46)

RHCharting Model Package v1 (stdlib-only, offline, deterministisch).

- Task: `turning_point` (swing_high_low-Labels, 15 kausale Features inkl.
  RSI-Divergenz und SMA-Cross-Kontext).
- Alle Parameter sind im Manifest (`evaluation.parameters`) mit Typ, Default
  und gueltigem Bereich deklariert und ueber `params` variierbar:
  `threshold`, `cooldown_bars`, `rsi_period`, `lookback` (10–100), `min_gap`,
  `mode` (`regular`/`hidden`/`both`), `tolerance`, `price_tolerance_atr`,
  `atr_period`, `sma_fast`, `sma_slow` (`sma_fast < sma_slow`).
- Unbekannte Parameter werden ignoriert und im Response-Feld `warnings`
  dokumentiert; ungueltige Werte brechen mit Exit-Code 1 und klarer Meldung ab.
- Das Paket ist die neue Version 2.0.0; das A45-Paket v1.0.0 bleibt unveraendert.
