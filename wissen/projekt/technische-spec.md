---
type: Specification
title: Technische Spec
description: Architektur, Technologien, Datenmodell und Schnittstellen — wird vom Projektmanager aus den Anforderungen abgeleitet.
tags: [projekt, spezifikation, architektur]
status: draft
---

# Überblick

Noch offen — wird vom Projektmanager aus den Anforderungen abgeleitet.

# Architektur

Noch offen.

# Technologien & Werkzeuge

Noch offen.

# OpenCode-Agenten

- Projektdefinierte Subagenten liegen unter `.opencode/agents/*.md`; ihr Modell wird im jeweiligen Agent-Frontmatter über `model: <provider>/<model>` gesetzt.
- Das Hauptagent-Modell wird separat in `opencode.jsonc` über `model` festgelegt.
- A27 ändert ausschließlich das Modell der fünf Projekt-Subagenten auf `opencode-go/gpt-6-luna`; das Hauptagent-Modell bleibt unberührt.

# Build-, Start- & Test-Befehle

Noch offen — Pflichtinhalt, bevor die Testphase startet: Wie wird die Anwendung gebaut, gestartet und getestet.

# Datenmodell

Noch offen.

# Schnittstellen

Noch offen.

# Nicht-funktionale Anforderungen

Noch offen.

# RL-Experimentserie A28

- **Datenfluss:** vorhandene historische CSV-Daten plus die Signalprofile `ml4t_opt`, `baseline_opt`, `sma_auto_opt` und `all_3`; reale Verfügbarkeit von Ticker-/Zeiteinheiten ist vor dem Lauf zu inventarisieren und im Run-Manifest festzuhalten.
- **Evaluation:** strikt zeitliche Train-/Validation-/Test-Splits und separate Holdout-Out-of-Ticker-Ticker einschließlich AAPL plus mindestens ein weiterer, im Training nicht verwendeter Ticker. Holdout/Test-Metriken dürfen nicht zur Parametersuche oder Auswahl herangezogen werden.
- **Experimentdimensionen:** `tickers`, `holdout_tickers`, `timeframes`, `profiles`, `episode_len`, `num_episodes`, `stake_usd`, `stake_choices`, `fee_per_order`, `leverages`, `tranche_weights`, `fixed_sizing`, `max_drawdown_halt`, `sl_buffer`, `algorithm`, `learning_rate`, `gamma`, `ent_coef`, `bc_warmup_steps`, `bc_decay` und Reward-Gewichte für Netto-PnL nach Gebühren, Drawdown/KO, Exit-/Halteanreize sowie Inaktivitäts-/Overtrading-Regulierung müssen konfigurierbar sein.
- **Exit-Mechanik:** konfigurierbare Exits umfassen Mean-Reversion-Mitte/Moving-Average-Abstand, SMA-Cross, Haltedauer und KO-Nähe.
- **Kausalität:** Features und Ausführungsentscheidungen verwenden ausschließlich Informationen, die zum Entscheidungszeitpunkt verfügbar sind. Long-KO wird mit `Low`, Short-KO mit `High` geprüft; Knock-out führt zum Verlust des jeweiligen Einsatzes. Zukünftige Bars dürfen die aktuelle Aktion nicht beeinflussen.
- **Kosten:** Beträge in USD; Gebühr fällt je Order für Entry, Exit und Flip an. Vergleiche mit Baselines benutzen identische Gebühren- und Ausführungsannahmen.
- **Isolation/Reproduzierbarkeit:** jeder Codeversuch und Lauf erhält ein eigenes eindeutiges Verzeichnis mit Konfigurations-Snapshot, Versions-/Code-Nachweis, Logs, Metriken, Trades und Charts. Vorhandener Code und bestehende `/content/rl_trader/`-Runs werden nie überschrieben oder verändert.
- **Laufart:** historische Simulation und Evaluation ausschließlich; keine Broker-Verbindung und keine Live-Orders. Jede Umsetzung und Ausführung bleibt bis zu `freigabe: true` der Projektleitung gesperrt.
- **Nachweis:** Unit-/Integrationstests für Kausalität, KO-Richtung, Kosten, Run-Isolation, CLI-/Config-Überschreibungen und Split-Trennung; Berichte weisen Netto-PnL/Return, MaxDD, Win-Rate, Trade-/KO-Raten, Haltedauer, Exit-Gründe und Gebühren für jeden Split sowie Profil, Zeiteinheit und Ticker aus.
- **Inventur (2026-12-12):** Der angeforderte externe Pfad `/content/rl_trader/` fehlt in der Ausführungsumgebung. Die Projektkopie liegt unter `/content/prepareTraining/rl_trader/`; deren `runs/` und `experiments/` fehlen ebenfalls. Weil die Aufgabenanforderung einen sauberen Spiegel ausdrücklich zulässt, liegen neue Code-/Run-Versuche ausschließlich in einem neuen `rl_trader/experiments/<exp_id>/` im Repository. Bestehende gemeinsame Module und Runs werden nicht geändert; jede Versuchsmappe enthält eigene Codekopie/-version, Konfiguration und Artefakte.
- **Daten-/Profilinventur:** `raw_data/` und `prepared_data/` enthalten je 27 CSVs für AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA und V in 5Min/15Min/1Hour. `baseline_opt`-Featuredaten sind in `prepared_data/` vollständig vorhanden. Für `ml4t_opt` (18 erwartete Features) und `sma_auto_opt` (11 Features) sind dort jeweils nur zwei Modellfeatures vorhanden; deren erwartete Profil-Datensätze fehlen. `all_3` benötigt alle drei Profilquellen. Generatorcode ist vorhanden, aber nicht ausgeführt oder verifiziert. Jede künftige Erzeugung muss mit kollisionsgeschütztem Ziel innerhalb eines neuen Experimentverzeichnisses erfolgen; bekannte Pfade mit löschender Zielpfadsemantik dürfen nicht verwendet werden.
- **Holdout-Festlegung:** AAPL und AMZN sind als OOT-Holdout vorgesehen (AMZN ist zusätzlich zu AAPL in der vorhandenen Ticker-Matrix). Falls AMZN nach sicherer Profilaufbereitung keine vollständige Abdeckung besitzt, wird vor jedem Training deterministisch der alphabetisch nächste Nicht-AAPL-Ticker mit vollständiger Profil-/Zeiteinheitenabdeckung gewählt. Diese Auswahl beruht ausschließlich auf Datenverfügbarkeit, nie auf Ergebniskennzahlen; beide Holdout-Ticker bleiben aus dem Training ausgeschlossen.
- **Testbefehle:** `pytest` und Testdateien sind vorhanden, aber kein ausgeführter oder dokumentierter Projekt-Testbefehl wurde bei der Inventur belegt. Testkommando bleibt bis zur sicheren Verifikation offen. Trainings-/Evaluationsbeispiele aus READMEs wurden nicht ausgeführt.
