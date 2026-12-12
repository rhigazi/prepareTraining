---
type: Task
title: 'A28: RL Mean-Reversion & systematische Parameter-Suche'
description: Entwickle und evaluiere eine reproduzierbare, breit angelegte Serie simulierter
  RL-Experimente auf vorhandenen CSV-Daten und den Signalprofilen ml4t_opt, basel…
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
owner: ai
freigabe: false
---

# Ziel

Entwickle und evaluiere eine reproduzierbare, breit angelegte Serie simulierter RL-Experimente auf vorhandenen CSV-Daten und den Signalprofilen ml4t_opt, baseline_opt, sma_auto_opt sowie all_3. Suche systematisch nach robusten, nach Gebühren positiven Mean-Reversion-Strategien. Jeder Code- und Experimentversuch wird isoliert versioniert; bestehende Dateien und Runs unter /content/rl_trader/ bleiben unangetastet. Es werden ausschließlich historische Simulationen ausgeführt, keine Live-Orders.

# Akzeptanzkriterien

- Jede Code-Änderung und jeder Experimentlauf liegt in einem eigenen, eindeutig benannten Versuchsverzeichnis mit unveränderlichem Konfigurations-Snapshot, Code-/Versionsnachweis, training_run.log, Metriken, Trade-Logs sowie Equity- und Drawdown-Charts; bestehende Runs werden weder überschrieben noch verändert.
- Alle freien Parameter sind über Config und/oder CLI steuerbar: Ticker, Holdout-Ticker, 1Hour/15Min, Profile, Episoden, Stake/Stake-Auswahl, Gebühren, Hebel, Tranchen, Sizing, Drawdown-/KO-Schwellen, Algorithmus, Lernrate, Gamma, Entropie, BC-Warmup/Decay und Reward-Komponenten.
- Train-, Validation- und Test-Splits sind zeitlich getrennt; Out-of-Ticker-Evaluation umfasst AAPL sowie mindestens einen weiteren Ticker, die beide nicht im Training enthalten sind. Test- und Holdout-Daten werden nicht zur Parametersuche oder Auswahl verwendet.
- 1Hour und 15Min werden separat ausgewertet. Alle drei Einzelprofile und die kombinierte Variante all_3 werden berücksichtigt; verwendete Daten, Ticker und Profilzuordnung sind in jedem Lauf dokumentiert.
- Simulation berücksichtigt USD, konfigurierbare Einsätze (Standard 200 USD; u. a. 50/100/200 USD), Gebühren je Order (Standard 10 USD), konfigurierbare Hebel und Tranchen, fixed sizing/scaling, kausale KO-Prüfung (Long über Low, Short über High; KO = Verlust des jeweiligen Einsatzes), Drawdown-Halt sowie konfigurierbare Exit-Regeln.
- State- und Entscheidungsfeatures sind strikt kausal und decken mindestens Regime/Volatilität/ATR, Signalstärke, KO-Puffer, Zielweg relativ zu PnL und Gebühren, Haltedauer und Drawdown ab; automatisierte Tests weisen nach, dass zukünftige Bars Entscheidungen nicht beeinflussen.
- Vergleich umfasst RL-Läufe, einfache Regel-/Schwellen-Baselines und Buy-and-Hold nach denselben Kostenannahmen. Pro Lauf und Gesamtauswertung werden Netto-PnL/Return, Max Drawdown, Win-Rate, Trade-Anzahl, KO-Rate, Haltedauer, Exit-Gründe und Gebühren für Train, Val, Test und Holdout ausgewiesen.
- Der Abschlussbericht vergleicht 1Hour mit 15Min, benennt profitable und unprofitable Kombinationen und dokumentiert Unsicherheiten/Fehlschläge ohne Profitabilitätsgarantie oder Auswahl nach Test-/Holdout-Ergebnissen.
- Ergebnisse und Dokumentation sind im Repository rhigazi/prepareTraining committet und gepusht; Telegram-Meldung erfolgt über notify.sh, sofern verfügbar, andernfalls wird das Hindernis dokumentiert.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

Kein zusätzlicher Kontext angegeben.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
