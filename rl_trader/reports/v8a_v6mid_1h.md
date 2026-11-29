# V8A: Gezieltes MR-/KO-Gate + Risiko-/Zyklus-Diagnose (v8a_v6mid_1h)

## 1. Ziel & Basis

Basis: `v6_mid_base` (1Hour, ml4t, 200 $, 10 $/Order). V8A baut auf V8 auf und ergänzt eine zustandsbehaftete Risiko-/Zyklus-Diagnose (laufende Verlust-/KO-Serie, Abstand zum Equity-Peak/Bars seit Drawdown, geschlossene vs. am Ende offene Positionen) ohne starre Halt-Blockade. Run-Ordner `rl_trader/runs/v8a_v6mid_1h`.

## 2. Ergebnisse (rl_agent, aggregiert)

### Val (8 Serien)

| Metrik | Wert |
|---|---:|
| Return | +1.85 % |
| MaxDD | 2.61 % |
| Trades | 37 |
| Win-Rate | 51.4 % |
| Ø Hold | 22.1 |
| KOs | 11 (29.7 %) |
| Fees $ | 630 |
| Gross $ | 2108 |
| Net $ | 1478 |
| Geschlossen / Offen am Ende | 34 / 3 |

### Test (8 Serien)

| Metrik | Wert |
|---|---:|
| Return | -1.97 % |
| MaxDD | 4.65 % |
| Trades | 50 |
| Win-Rate | 32.0 % |
| Ø Hold | 17.4 |
| KOs | 17 (34.0 %) |
| Fees $ | 830 |
| Gross $ | -747 |
| Net $ | -1577 |
| Geschlossen / Offen am Ende | 49 / 1 |

### OOT (AAPL)

| Metrik | Wert |
|---|---:|
| Return | +3.76 % |
| MaxDD | 9.63 % |
| Trades | 30 |
| Win-Rate | 40.0 % |
| Ø Hold | 26.0 |
| KOs | 8 (26.7 %) |
| Fees $ | 520 |
| Gross $ | 896 |
| Net $ | 376 |
| Geschlossen / Offen am Ende | 30 / 0 |

> Exakte Werte: Gross 895.6863 $, Net 375.6863 $ (gerundet 896 $ / 376 $).

## 3. Risiko-/Zyklus-Diagnose

Die neuen Zähler (consec_loss_streak, consec_ko_streak, bars_since_peak, max_loss_streak, max_ko_streak, max_bars_since_peak, current_drawdown) sowie geschlossene vs. am Ende offene Positionen sind im Eval-Report (`eval/eval_report.md`) und in den Aggregaten ausgewiesen. Diagnose ist nicht-blockierend; V8A ändert keine Trades gegenüber dem Gate, nur Zähler/Trade-Log-Felder.

Vergleich gegen v6_mid_base, V7A, V7B, V7C und V8: siehe `rl_trader/reports/v8_mr_latebe_1h.md` und `rl_trader/reports/v7_variants_1h.md`.

## 4. Verifikation (Nachtests, 2026-11-29)

Die in diesem Report verwendeten V8A-Kennungen (Train-Log, Eval-Metrics/Log/Report, `max_*`-Aggregate als Maximum, bedingte `openAtEnd`-Spalte) sind durch die Nachtests abgesichert: A23.T1–T22 in `rl_trader/tests/test_v8a_risk_cycle.py` — **22 passed**; Gesamtsuite **192 passed, 0 failed** (Commit `149916e`). Der Run `v8a_v6mid_1h` blieb dabei unverändert.
