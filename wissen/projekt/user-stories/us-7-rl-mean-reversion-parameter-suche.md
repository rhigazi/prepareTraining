---
type: User Story
title: "US-7: RL Mean-Reversion & systematische Parameter-Suche"
description: Historische RL-Experimente sollen reproduzierbar und isoliert vergleichbar sein, um robuste Mean-Reversion-Strategien nach realistischen Kosten und Risiken zu untersuchen.
story_status: offen
priority: hoch
---

# Story

Als Forschender möchte ich RL- und regelbasierte Mean-Reversion-Experimente über Datenprofile, Zeiteinheiten und frei konfigurierbare Handelsparameter systematisch vergleichen, damit belastbare Netto-Ergebnisse einschließlich Out-of-Ticker-Verhalten sichtbar werden.

# Akzeptanzkriterien

- Jedes Code-Experiment und jeder Lauf ist isoliert, reproduzierbar und überschreibt keine vorhandenen Dateien oder Läufe.
- Alle experimentrelevanten Daten-, Handels-, Risiko- und Lernparameter sind über Config und/oder CLI steuerbar.
- Zeitliche Train-/Validation-/Test-Splits sowie ein davon getrenntes Out-of-Ticker-Set (AAPL und mindestens ein weiterer Ticker, beide nicht im Training) verhindern Lookahead und Holdout-Tuning.
- Profile `ml4t_opt`, `baseline_opt`, `sma_auto_opt` und `all_3` sowie `1Hour` und `15Min` werden getrennt nachvollziehbar evaluiert.
- Kosten, Hebel, Knock-outs, Positionsgrößen/Tranchen und Exits werden in der Simulation realitätsnah und kausal abgebildet.
- RL-Ergebnisse werden gegen Regel-/Schwellen-Baselines und Buy-and-Hold mit gleichen Kosten verglichen.
- Bericht und Artefakte weisen Netto-Ergebnis, Risiko, Trades, Gebühren und Exit-Gründe je Lauf, Split, Ticker, Profil und Zeiteinheit aus; ein positives Ergebnis wird nicht vorausgesetzt.
- Es werden keine Live-Orders ausgelöst.

# Technische Hinweise

- Zugehörige Aufgabe: [A28](/aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md)
- Zugehöriges Feature: [F21](/features/f21-rl-mean-reversion-parameter-suche.md)
- Technische Randbedingungen und Schutzregeln: [Technische Spec](/projekt/technische-spec.md), Abschnitt „RL-Experimentserie A28“.
