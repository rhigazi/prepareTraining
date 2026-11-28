# Entscheidungslog

Alle Projektentscheidungen, neueste zuerst. Format: `## YYYY-MM-DD: Titel` mit **Entscheidung**, **Begründung** und **Auswirkung**.

## 2026-11-28: Neue Mean-Reversion-Mitte (Einstieg→Gegenextrem, Fenster der letzten zwei SMA-Crosses)

**Entscheidung:** Die bisherige bewegte Mitte (`SeriesData.mid` = rollierender Mittelwert) wird für V6 durch eine beim Einstieg fixierte Mitte ersetzt: rückwärts in das Zeitfenster der letzten zwei SMA-Schnittpunkte (`cross[-2]`..`cross[-1]`), bei Hoch-/oberem Extremum das Tief (Low) suchen, bei Tief-/unterem Extremum das Hoch (High); Ziel-Mitte = halber Abstand zwischen Einstieg und Gegenextrem. Die Legacy-Mitte bleibt im `legacy`-Modus unangetastet (D4).

**Begründung:** Die bewegte Mitte wandert mit dem Preis und ist kein stabiles Ziel. Die Einstieg-zu-Gegenextrem-Mitte ist kausal, fixiert und richtungsabhängig; sie nutzt bereits vorhandene Cross-Indizes ohne neue Indikatorik.

**Auswirkung:** Neues Modul `rl_trader/mid_targets.py`; Env-Erweiterung (Obs +8 im V6-Modus, fixiertes Ziel, `mid_target`-Exit, Ratio-Shaping); drei RL-Varianten (v6_mid_base/ratio/sizing). OOT-Ergebnis verbessert (+6.80 % → +11.93 %, Net 2039 $ → 3579 $), aber höhere KO-Rate (80x) und negativer Testsplit. Defaults D1–D6 im Plan dokumentiert.

## 2026-11-28: KO-/Hebel-Disziplin (A14) — Hebel-Deckelung vs. dynamisches KO-Management

**Entscheidung:** Reine Hebel-Deckelung (60x/30x) löst das Ertrag-vs-Sicherheit-Dilemma nicht: 60x senkt MaxDD leicht (12.18→10.14 %) aber Netto sinkt (3579→2809 $); 30x senkt KOs drastisch (45.4→11.5 %) aber OOT wird negativ (-2.25 %). Empfehlung: dynamisches KO-Management (Hebel nur bei ausreichendem KO-Puffer in ATR) statt starrer Deckelung, plus separate Regime-Analyse für den Testsplit.

**Begründung:** Diagnose zeigt, dass alle Trades 80x nutzen (certPref 80x:100 %). Der 80x-Hebel ist für den hohen OOT-Ertrag nötig, verursacht aber die hohen KOs. Eine reine Hebel-Deckelung opfert Ertrag für Sicherheit oder umgekehrt.

**Auswirkung:** Zwei neue Varianten (v6_mid_ko_cap, v6_mid_safe_lev) unter `rl_trader/runs/`. Report `rl_trader/reports/v6_mid_ko_1h.md`. Nächster Schritt: dynamisches KO-Management und Regime-Filter für Testsplit.
