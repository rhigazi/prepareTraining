---
type: Feature
title: "RL Mean-Reversion & systematische Parameter-Suche"
description: Isolierte, konfigurierbare historische RL- und Baseline-Experimente vergleichen Mean-Reversion-Methoden nach Kosten und Risiko auf mehreren Profilen und Zeiteinheiten.
status: umgesetzt
priority: hoch
---

# Ziel

Eine reproduzierbare Experimentserie für Mean-Reversion-RL auf vorhandenen historischen CSV-Daten und den Signalprofilen `ml4t_opt`, `baseline_opt`, `sma_auto_opt` und `all_3` ermöglichen. Untersucht werden Handelsmethode, Positionsgröße, Hebel, Tranchen, Exit-Logik und Lernparameter unter realistischen Kosten, Drawdown- und Knock-out-Risiken.

# Umfang

- CLI-/Config-gesteuerte Daten-, Split-, Profil-, Handels-, Risiko-, RL- und Reward-Parameter.
- Zeitlich getrennte Train-/Validation-/Test-Auswertung und Holdout-Out-of-Ticker-Auswertung auf AAPL plus mindestens einem weiteren nicht im Training verwendeten Ticker.
- Separater Vergleich von `1Hour` und `15Min`; RL gegen Regel-/Schwellen-Baselines und Buy-and-Hold nach Kosten.
- Strikt kausale Features und KO-Prüfung; keine Test-/Holdout-Optimierung und keine Live-Orders.
- Isolierte, versionierte Code-/Run-Artefakte, Metriken, Trade-Logs, Trainingslogs und Equity-/Drawdown-Charts.
- Bericht mit Netto-Ergebnis und Risiko je Lauf sowie einer vorsichtigen Gesamteinordnung; Profitabilität ist keine Annahme oder Garantie.

# Schutzregeln

- Bestehender Inhalt unter `/content/rl_trader/` bleibt unangetastet; neue Experimente verwenden eigene eindeutige Verzeichnisse.
- Es werden ausschließlich historische Simulationen ausgeführt.
- Freigabe der Projektleitung ist Voraussetzung für jede Umsetzung und jeden Experimentlauf.

# Verweise

- Aufgabe: [A28](/aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md)
- User Story: [US-7](/projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md)
