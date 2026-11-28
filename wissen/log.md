# Update-Log Wissensdatenbank

<!-- Einträge neueste zuerst; Format: ## YYYY-MM-DD (ISO-Datum), darunter Stichpunkte mit **Update**/**Creation**/**Deprecation** -->

## 2026-11-28

- **Creation** Wissensdatenbank (OKF) für prepareTraining angelegt: Projektstruktur, Regeln, Subagenten, App und Werkzeuge übernommen.
- **Creation** Historische Umsetzung in 8 Features (f1–f8) und 8 abgeschlossene Aufgaben (A1–A8) dokumentiert (Status „abgeschlossen"), basierend auf `arbeit.md` und vorhandenem Code/Artefakten.
- **Creation** Feature f9 (RL-Experimente & Regime-Filter) und Aufgabe A9 dokumentiert (Bericht `rl_trader/reports/v2_ml4t_1h_regime_filter.md`).
- **Creation** Feature f10 und Aufgaben A10–A12 dokumentiert (eval_3ways-Gewinner baseline_opt/sma_auto_opt/ml4t_opt mit Metriken).
- **Update** A13 abgeschlossen: RL V6 (neue Mean-Reversion-Mitte, 3 Varianten) — P0–P5, 45 Tests grün; bestes Ergebnis v6_mid_base/ratio OOT +11.93 % / Net 3579 $; Report `rl_trader/reports/v6_mid_1h.md`.
- **Update** A14 abgeschlossen: KO-/Hebel-Disziplin & Testsplit-Diagnose. v6_mid_ko_cap (60x): OOT +9.36 % / Net 2809 $ / MaxDD 10.14 % / KOs 43.2 %. v6_mid_safe_lev (30x): OOT -2.25 % / Net -674 $ / KOs 11.5 %. Fazit: reine Hebel-Deckelung löst Dilemma nicht; dynamisches KO-Management empfohlen. Report `rl_trader/reports/v6_mid_ko_1h.md`.
- **Creation** `features.md` und `aufgaben/index.md` auf den aktuellen Stand gebracht.
