# A14: KO-/Hebel-Disziplin auf v6_mid_base (1Hour, ml4t)

## 1. Diagnose (v6_mid_base)

- **Alle Trades nutzen 80x** (`certPref 80x:100 %`); 60x/30x/22x werden nie gewählt.
- **OOT:** 83 KOs (45.4 %), MaxDD 12.18 %, Net 3579 $. KO-Rate nach `entry_mr_ratio`: high (>=2) 54.2 %. Nach `entry_atr_pct`: mid (0.5–1) 50.0 %.
- **Ticker (OOT):** NVDA 54.1 % KOs, nur +52 $ Net (fast flat); AAPL 41.5 % / +1726 $; MSFT 37.5 % / +1801 $.
- **Testsplit (-2.02 %, 66 Trades, Win 34.8 %):** GOOG (-300 $) und V (-655 $) ziehen negativ; V 42.9 % KOs. Top-Verlierer sind close-Exits mit hohem Hold (15 Bars) bei niedrigem `entry_atr_pct` (<0.5) und 80x-Hebel.

**Schlussfolgerung:** Haupttreiber der KOs und des MaxDD ist der durchgehende 80x-Hebel bei niedrigem KO-Puffer; NVDA ist der schwächste Ticker. Hebel-Deckelung sollte KO-Rate/MaxDD senken.

## 2. Varianten (Einstieg-zu-Gegenextrem-Mitte beibehalten)

| Variante | Hebel | Sizing | Wirkung |
|---|---|---|---|
| v6_mid_ko_cap | 22x/30x/60x (kein 80x) | 100 %/50 % | Hebel-Deckelung auf 60x |
| v6_mid_safe_lev | 22x/30x (max 30x) | 100 %/50 % | Konservativer Hebel, sauberes Sizing |

Gemeinsam: 1Hour, ml4t, V6-Mitte, BC-Warmstart + Anchor, 100 Iterationen, Seed 42. Bestehende Runs unverändert.

## 3. Ergebnisse (Test, 6 Serien)

| Metrik | v6_mid_base | v6_mid_ko_cap | v6_mid_safe_lev |
|---|---:|---:|---:|
| Return | -2.02 % | -2.29 % | -1.75 % |
| MaxDD | 5.95 % | 6.04 % | **3.47 %** |
| Trades | 66 | 61 | 48 |
| Win-Rate | 34.8 % | 41.0 % | **52.1 %** |
| Ø Hold | 15.2 | 20.0 | 27.1 |
| KOs | 27 (40.9 %) | 17 (27.9 %) | **3 (6.2 %)** |
| Fees $ | 1050 | 1050 | 930 |
| Gross $ | -161 | -325 | -122 |
| Net $ | -1211 | -1375 | -1052 |
| Fee/Gross | 6.51 | 3.23 | 7.65 |
| Mid-Exits | 13 (19.7 %) | 14 (23.0 %) | 15 (31.2 %) |

## 4. Ergebnisse (OOT, 3 Serien: AAPL, NVDA, MSFT)

| Metrik | v6_mid_base | v6_mid_ko_cap | v6_mid_safe_lev |
|---|---:|---:|---:|
| Return | **+11.93 %** | +9.36 % | -2.25 % |
| MaxDD | 12.18 % | **10.14 %** | **8.78 %** |
| Trades | 183 | 176 | 148 |
| Win-Rate | 32.2 % | 39.2 % | **50.0 %** |
| Ø Hold | 18.2 | 20.6 | 29.6 |
| KOs | 83 (45.4 %) | 76 (43.2 %) | **17 (11.5 %)** |
| Fees $ | 2830 | 2760 | 2790 |
| Gross $ | 6409 | 5569 | 2116 |
| Net $ | **3579** | 2809 | -674 |
| Fee/Gross | 0.44 | 0.50 | 1.32 |
| Mid-Exits | 47 (25.7 %) | 53 (30.1 %) | 53 (35.8 %) |

**OOT je Ticker (Net $):**

| Ticker | v6_mid_base | v6_mid_ko_cap | v6_mid_safe_lev |
|---|---:|---:|---:|
| AAPL | +1726 | +1665 | -277 |
| NVDA | +52 | -329 | -426 |
| MSFT | +1801 | +1473 | +29 |

## 5. Vergleich (OOT)

| Variante | Return | Net $ | MaxDD | KOs | KO-Rate |
|---|---:|---:|---:|---:|---:|
| v2_ml4t (Legacy) | +6.80 % | 2039 | 6.02 % | 9 | 15.0 % |
| v6_mid_base (80x) | **+11.93 %** | **3579** | 12.18 % | 83 | 45.4 % |
| v6_mid_ko_cap (60x) | +9.36 % | 2809 | 10.14 % | 76 | 43.2 % |
| v6_mid_safe_lev (30x) | -2.25 % | -674 | 8.78 % | 17 | 11.5 % |

## 6. Fazit

- **Hebel-Deckelung auf 60x** senkt MaxDD leicht (12.18 % → 10.14 %) und KOs marginal (45.4 % → 43.2 %), aber Netto sinkt deutlich (3579 $ → 2809 $). NVDA bleibt negativ.
- **30x-Hebel** senkt die KO-Rate drastisch (11.5 %) und den MaxDD (8.78 %), aber OOT wird negativ (-2.25 %) — zu konservativ, der Ertrag geht verloren.
- **Kernproblem:** Der 80x-Hebel ist für den hohen OOT-Ertrag nötig, verursacht aber die hohen KOs. Eine reine Hebel-Deckelung löst das Dilemma nicht (entweder Ertrag oder Sicherheit).
- **Testsplit** bleibt bei allen Varianten negativ (-2.29 % / -1.75 %); der 30x-Hebel verbessert Win-Rate (52.1 %) und MaxDD (3.47 %), aber Netto bleibt negativ.
- **Empfehlung:** Dynamisches KO-Management (Hebel nur bei ausreichendem KO-Puffer in ATR, sonst niedrigerer Hebel) statt starrer Deckelung; separate Regime-Analyse für den Testsplit (NVDA, V, GOOG). Die neue Mitte (Einstieg→Gegenextrem) bleibt die stärkste Komponente.

Quelle: `rl_trader/runs/v6_mid_ko_cap/eval/`, `rl_trader/runs/v6_mid_safe_lev/eval/`, `rl_trader/runs/v6_mid_base/eval/`.