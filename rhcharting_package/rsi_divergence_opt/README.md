# rsi_divergence_opt (A45)

RHCharting Model Package v1: kausales Turning-Point-Modell auf Basis von
RSI-Divergenzen und Marktfeatures.

- **Training:** 33 Rohdaten-CSVs (11 Ticker x 5m/15m/1h), chronischer Split
  70/15/15 pro Serie, Out-of-Ticker-Holdout AAPL. Trainiert wurde ein linearer
  Softmax-Kopf (12 kausale Features, reine Python-Standardbibliothek).
- **Divergenz-Parameter:** aus der A45-Validierung gewaehlt
  (`rl_trader/experiments/20261230_a45_rsi_divergence001`).
- **Runtime:** `runtime/adapter.py` berechnet RSI (Wilder), ATR (Wilder),
  SMA38/SMA80 und die kausale Divergenz-Erkennung selbst aus OHLCV; keine
  PyTorch-/TA-Lib-Abhaengigkeit, keine Netzwerkzugriffe.
- **Parameter (`params`):** `threshold` (Default 0.5) und `cooldown_bars`
  (Default 5) sind ueberschreibbar; unbekannte Parameter werden mit Warnung
  ignoriert.
- **Ausgaben:** `prob_high`, `prob_neutral`, `prob_low`, `signal`,
  `raw_signal`, `confidence`, `valid_features`; Warmup-Bars liefern `null`
  bzw. `0` und `valid_features: false`.
- **Grenzen:** kleine Stichprobe (33 Serien), keine Profitabilitaetszusage;
  RSI-Divergenzen sind ein schwaches, regimeabhaengiges Signal. Negative
  Befunde sind im A45-Bericht dokumentiert.
- **Lizenz:** projektintern (prepareTraining/A45), keine Weitergabe an Dritte.
