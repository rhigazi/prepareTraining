# Entscheidungslog

Alle Projektentscheidungen, neueste zuerst. Format: `## YYYY-MM-DD: Titel` mit **Entscheidung**, **Begründung** und **Auswirkung**.

## 2026-11-28: Neue Mean-Reversion-Mitte (Einstieg→Gegenextrem, Fenster der letzten zwei SMA-Crosses)

**Entscheidung:** Die bisherige bewegte Mitte (`SeriesData.mid` = rollierender Mittelwert) wird für V6 durch eine beim Einstieg fixierte Mitte ersetzt: rückwärts in das Zeitfenster der letzten zwei SMA-Schnittpunkte (`cross[-2]`..`cross[-1]`), bei Hoch-/oberem Extremum das Tief (Low) suchen, bei Tief-/unterem Extremum das Hoch (High); Ziel-Mitte = halber Abstand zwischen Einstieg und Gegenextrem. Die Legacy-Mitte bleibt im `legacy`-Modus unangetastet (D4).

**Begründung:** Die bewegte Mitte wandert mit dem Preis und ist kein stabiles Ziel. Die Einstieg-zu-Gegenextrem-Mitte ist kausal, fixiert und richtungsabhängig; sie nutzt bereits vorhandene Cross-Indizes ohne neue Indikatorik.

**Auswirkung:** Neues Modul `rl_trader/mid_targets.py`; Env-Erweiterung (Obs +8 im V6-Modus, fixiertes Ziel, `mid_target`-Exit, Ratio-Shaping); drei RL-Varianten (v6_mid_base/ratio/sizing). OOT-Ergebnis verbessert (+6.80 % → +11.93 %, Net 2039 $ → 3579 $), aber höhere KO-Rate (80x) und negativer Testsplit. Defaults D1–D6 im Plan dokumentiert.
