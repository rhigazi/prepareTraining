---
type: Task
title: 'A28: RL Mean-Reversion & systematische Parameter-Suche'
description: Entwickle und evaluiere eine reproduzierbare, breit angelegte Serie simulierter
  RL-Experimente auf vorhandenen CSV-Daten und den Signalprofilen ml4t_opt, basel…
task_status: im Review
phase: 5 Review
priority: hoch
assigned_to: pm
user_story: /projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md
feature: /features/f21-rl-mean-reversion-parameter-suche.md
owner: ai
aktuell: "PM: Stufe-2-Ergebnisse dokumentiert; Abnahme durch Projektleitung ausstehend"
freigabe: true
---

# Ziel

Entwickle und evaluiere eine reproduzierbare, breit angelegte Serie simulierter RL-Experimente auf vorhandenen CSV-Daten und den Signalprofilen ml4t_opt, baseline_opt, sma_auto_opt sowie all_3. Suche systematisch nach robusten, nach Gebühren positiven Mean-Reversion-Strategien. Jeder Code- und Experimentversuch wird isoliert versioniert; bestehende Dateien und Runs unter /content/rl_trader/ bleiben unangetastet. Es werden ausschließlich historische Simulationen ausgeführt, keine Live-Orders.

# Akzeptanzkriterien

- Jede Code-Änderung und jeder Experimentlauf liegt in einem eigenen, eindeutig benannten Versuchsverzeichnis mit unveränderlichem Konfigurations-Snapshot, Code-/Versionsnachweis, training_run.log, Metriken, Trade-Logs sowie Equity- und Drawdown-Charts; bestehende Runs werden weder überschrieben noch verändert.
- Alle freien Parameter sind über Config und/oder CLI steuerbar: `tickers`, `holdout_tickers`, `timeframes`, `profiles`, `episode_len`, `num_episodes`, `stake_usd`, `stake_choices`, `fee_per_order`, `leverages`, `tranche_weights`, `fixed_sizing`, `max_drawdown_halt`, `sl_buffer`, `algorithm`, `learning_rate`, `gamma`, `ent_coef`, `bc_warmup_steps`, `bc_decay` sowie Reward-Gewichte für Netto-PnL nach Gebühren, Drawdown/KO, Exit-/Halteanreize und Inaktivitäts-/Overtrading-Regulierung.
- Train-, Validation- und Test-Splits sind zeitlich getrennt; Out-of-Ticker-Evaluation umfasst AAPL sowie mindestens einen weiteren Ticker, die beide nicht im Training enthalten sind. Test- und Holdout-Daten werden nicht zur Parametersuche oder Auswahl verwendet.
- 1Hour und 15Min werden separat ausgewertet. Alle drei Einzelprofile und die kombinierte Variante all_3 werden berücksichtigt; verwendete Daten, Ticker und Profilzuordnung sind in jedem Lauf dokumentiert.
- Simulation berücksichtigt USD, konfigurierbare Einsätze (Standard 200 USD; u. a. 50/100/200 USD), Gebühren je Order (Standard 10 USD), konfigurierbare Hebel und Tranchen, fixed sizing/scaling, kausale KO-Prüfung (Long über Low, Short über High; KO = Verlust des jeweiligen Einsatzes), Drawdown-Halt sowie konfigurierbare Exits über Abstand zur Mean-Reversion-Mitte/Moving Average, SMA-Cross, Haltedauer und KO-Nähe.
- State- und Entscheidungsfeatures sind strikt kausal und decken mindestens Regime/Volatilität/ATR, Signalstärke, KO-Puffer, Zielweg relativ zu PnL und Gebühren, Haltedauer und Drawdown ab; automatisierte Tests weisen nach, dass zukünftige Bars Entscheidungen nicht beeinflussen.
- Vergleich umfasst RL-Läufe, einfache Regel-/Schwellen-Baselines und Buy-and-Hold nach denselben Kostenannahmen. Pro Lauf und Gesamtauswertung werden Netto-PnL/Return, Max Drawdown, Win-Rate, Trade-Anzahl, KO-Rate, Haltedauer, Exit-Gründe und Gebühren für Train, Val, Test und Holdout ausgewiesen.
- Der Abschlussbericht vergleicht 1Hour mit 15Min, benennt profitable und unprofitable Kombinationen und dokumentiert Unsicherheiten/Fehlschläge ohne Profitabilitätsgarantie oder Auswahl nach Test-/Holdout-Ergebnissen.
- Jeder neue Codeversuch erhält wie jeder Lauf ein eigenes isoliertes Verzeichnis mit Code-Snapshot/Versionsnachweis und Konfiguration; bestehender Code und vorhandene Runs werden nicht überschrieben oder verändert.
- Ergebnisse und Dokumentation sind im Repository rhigazi/prepareTraining committet und gepusht; Telegram-Meldung erfolgt über notify.sh, sofern verfügbar, andernfalls wird das Hindernis dokumentiert.

# Plan und Umsetzungspakete

Die Umsetzung erfolgt in sechs strikt sequenziellen TDD-Paketen innerhalb A28. Jedes Paket muss seine Akzeptanzkriterien und Tests erfüllen, bevor das nächste beginnt. Alle Tests verwenden synthetische Fixtures; vollständige Experiment-Sweeps sind keine Tests.

## Harte Gates für alle Pakete

- Vor Implementierung bzw. Experimenten werden die tatsächlich vorhandenen Code-, Test-, CSV- und Run-Pfade sowie verfügbare Ticker und Zeiteinheiten inventarisiert.
- Test- und Holdout-Daten beeinflussen niemals Parameter-/Modellauswahl oder Suchsteuerung. Holdout umfasst AAPL und mindestens einen weiteren Ticker, die nicht im Training enthalten sind.
- Bestehende Inhalte unter `/content/rl_trader/` werden nicht überschrieben oder verändert.
- Es werden keine Live-Orders ausgelöst; die Aufgabe bleibt auf historische Simulationen beschränkt.
- Ein positives Ergebnis ist nicht garantiert; negative, unvollständige oder nicht belastbare Ergebnisse werden berichtet.
- Die konkreten Split-Grenzen, Auswahlmetrik, Sweep-Umfang, Kandidatenwerte, Seeds, Wiederholungen und Tie-Break-Regel sind in der Spec nicht festgelegt. Sie müssen schriftlich vor dem Sweep fixiert werden, ohne Test- oder Holdout-Ergebnisse einzusehen. Eine Erweiterung des Sweeps nach Sichtung seiner Ergebnisse ist ausgeschlossen.
- Der Planner konnte konkrete Implementierungs-/Daten-/Testpfade und tatsächliche Testbefehle nicht belegen. Diese werden nicht vorweggenommen oder erfunden; Paket 0 muss sie feststellen.

## Paket 0 — Inventur und Schutzgates

- **Umfang:** Vorhandene Code-, Test-, CSV- und Run-Pfade sowie verfügbare Ticker/Zeiteinheiten ermitteln. Tatsächliche Build- und Testbefehle feststellen und die Schutzgates für Run-Isolation, Split-Trennung und historische Simulation dokumentieren. Keine Implementierung und keine Trainings-, Evaluations- oder Suchläufe.
- **Abhängigkeit:** Keine; Startpaket und Voraussetzung für Paket 1.
- **Aufwand:** S.
- **Akzeptanzkriterien:** Die Inventur hält konkrete, im Repository bestätigte Pfade und tatsächlich verifizierte Build-/Testbefehle fest; verfügbare Ticker und Zeiteinheiten sind belegt. Unbekanntes wird ausdrücklich als offen markiert. Es wurde kein Experimentlauf gestartet und kein Inhalt unter `/content/rl_trader/` verändert.
- **TDD-/Prüffälle:**
  1. Inventur-Ergebnis nennt nur nachgeprüfte Code-, Test-, CSV- und Run-Pfade; nicht auffindbare Ressourcen werden als fehlend/unbekannt gekennzeichnet.
  2. Die dokumentierte Ticker-/Zeiteinheiten-Matrix lässt sich auf vorhandene Daten zurückführen.
  3. Build- und Testbefehle sind als tatsächlich ausgeführt/verifiziert oder als noch unbestätigt gekennzeichnet; es werden keine Befehle als Tatsache angenommen.
  4. Vorher-/Nachher-Prüfung bestätigt, dass kein Lauf gestartet und `/content/rl_trader/` nicht verändert wurde.
- **Risiken:** Daten können fehlen oder nicht eindeutig einem Profil/Zeitrahmen zugeordnet sein; tatsächliche Testbefehle sind derzeit unbekannt. Bei fehlender Evidenz bleibt das jeweilige Gate offen.

## Paket 1 — Config/CLI und Run-Isolation

- **Umfang:** Konfiguration und CLI für die vorgesehenen Experimente sowie isolierte, eindeutige Run-Verzeichnisse mit vollständigen unveränderlichen Snapshots. Regeln für CLI-Überschreibungen gegenüber Config festlegen. Weil `/content/rl_trader/` fehlt, neue Versuchs-/Codeverzeichnisse nur als repository-lokale Spiegelung unter `rl_trader/experiments/<exp_id>/` anlegen; gemeinsame Module wie `rl_trader/env.py`, `train_rl.py` und `eval_rl.py` bleiben unangetastet.
- **Abhängigkeit:** Paket 0 abgeschlossen; nutzt dessen bestätigte Pfade und Befehle.
- **Aufwand:** M.
- **Akzeptanzkriterien:** Unterstützte Parameter sind über Config und/oder CLI steuerbar. CLI-vs-Config-Override ist eindeutig und durch Tests belegt. Jeder neue Codeversuch erhält ein eigenes Verzeichnis nach dem Schema `rl_trader/experiments/<timestamp>_a28_<paket>_<config-id>/` mit Code-/Versions-Snapshot und Konfiguration. Jeder spätere Experimentlauf erhält ebenfalls ein eigenes Verzeichnis mit Logs, Metriken und Artefakten. Bei Namenskollision wird vor jedem Schreiben abgebrochen. Bestehende gemeinsame Module und Runs bleiben unverändert; der fehlende externe `/content/rl_trader/`-Pfad wird nicht angelegt oder beschrieben.
- **TDD-/Prüffälle:**
  1. Synthetische Config plus CLI-Override ergibt den dokumentierten effektiven Wert; nicht überschriebene Config-Werte bleiben erhalten.
  2. Der Snapshot enthält die vollständige effektive Konfiguration und ist nach Erstellung unveränderlich.
  3. Ein neuer eindeutiger Run wird getrennt angelegt; ein kollidierender Run-Namen-/Pfadversuch bricht vor dem ersten Schreiben ab.
  4. Ein Test mit vorbestehendem Inhalt weist nach, dass dieser weder überschrieben noch verändert wird.
- **Risiken:** Die tatsächliche Projektstruktur und bereits belegte Run-Namen sind vor Paket 0 nicht bekannt; Implementierungsziele bleiben bis zur Inventur offen.

## Paket 2 — Profile, Zeiteinheiten, Splits und Holdout

- **Umfang:** Verfügbarkeitsmatrix für Daten/Ticker/Zeiteinheiten/Profile, sichere Erzeugung fehlender ML4T-/SMA-Profil-Datensätze innerhalb eines isolierten Versuchsverzeichnisses, getrennte 1Hour-/15Min-Auswertung, zeitliche Splits und Out-of-Ticker-Holdout.
- **Abhängigkeit:** Paket 1 abgeschlossen; setzt die dort festgelegte Konfiguration und Run-Isolation voraus.
- **Aufwand:** M.
- **Akzeptanzkriterien:** Datenverfügbarkeit und Profilzuordnung werden je Lauf dokumentiert. Fehlende ML4T-/SMA-Features werden ausschließlich in einem neuen, kollisionsgeschützten Experimentverzeichnis erzeugt; unvollständige Profile oder Signale brechen fail-closed ab und werden nicht als neutrale/erfolgreiche Reihen gewertet. Kein Generator darf bestehende Ziele löschen oder überschreiben. Train, Validation und Test sind zeitlich geordnet und überschneiden sich nicht. Holdout umfasst AAPL und mindestens einen weiteren nicht trainierten Ticker. Keine Test-/Holdout-Metrik oder daraus abgeleitete Information steuert Kandidatenauswahl, Parameter oder Suche. Features/Zuordnungen sind kausal. Split-Grenzen und Auswahlregeln sind vor dem Sweep schriftlich festgelegt.
- **TDD-/Prüffälle:**
  1. Synthetische Zeitreihen ergeben chronologisch geordnete, nicht überlappende Train-/Validation-/Test-Splits.
  2. Split-Validierung weist fehlende, doppelte oder zeitlich überlappende Zuordnungen zurück.
  3. Holdout-Validierung verlangt AAPL plus mindestens einen weiteren Ticker außerhalb des Trainingssatzes.
   4. Verfügbarkeitsmatrix/Run-Metadaten bilden verfügbare Ticker, Zeiteinheiten und Profilzuordnungen ab; fehlende Kombinationen werden als nicht verfügbar und nicht als erfolgreiche Läufe ausgewiesen.
   5. Eine Perturbation von Test-/Holdout-Metriken ändert weder Auswahl noch Suchsteuerung.
   6. Eine Perturbation zukünftiger Bars ändert keine frühere Feature-/Entscheidungsgrundlage.
   7. ML4T-/SMA-Feature-Erzeugung schreibt nur in ein neues Experimentziel; ein kollidierendes Ziel wird ohne Lösch-/Überschreiboperation abgelehnt.
   8. Fehlende Pflichtfeatures führen zu einem klaren Fehler statt neutraler Signale; erzeugte Profil-Datensätze enthalten die vollständigen konfigurierten Featurelisten.
- **Risiken:** Dateninventur kann nicht alle gewünschten Zeiteinheiten, Ticker oder Profile bestätigen. Die genaue Split-Grenze ist noch nicht spezifiziert und muss vor dem Sweep vorab registriert werden.

## Paket 3 — Simulator: Kosten, KO, Tranchen, Sizing und Exits

- **Umfang:** Historische Ausführung mit Gebühren und Sizing, Tranchen, KO-Logik, Drawdown-Halt und konfigurierbaren Exit-Regeln; kausale Feature-/Entscheidungsgrundlage.
- **Abhängigkeit:** Paket 2 abgeschlossen; benötigt die festgelegten Splits und Datenzuordnungen.
- **Aufwand:** L.
- **Akzeptanzkriterien:** Beträge werden in USD geführt. Gebühren werden je Order berechnet (Entry, Exit und Flip). Long-KO wird mit Low, Short-KO mit High geprüft; KO entspricht dem Verlust des jeweiligen Einsatzes. Drawdown-Halt, Tranchen, fixed sizing/scaling und Exit-Regeln sind konfigurierbar. Zukünftige Bars beeinflussen keine gegenwärtige Entscheidung. Kein Live-Handel.
- **TDD-/Prüffälle:**
  1. Synthetische Orderfolgen belegen die Gebührenberechnung für Entry, Exit und Flip je Order.
  2. Synthetische Bars lösen Long-KO über Low und Short-KO über High aus; der KO-Verlust entspricht dem jeweiligen Einsatz.
  3. Fälle knapp oberhalb/unterhalb einer KO-Schwelle prüfen die Richtung und Grenzbehandlung anhand der vorab festgelegten Regel.
  4. Synthetische Tranchen-/Sizing-Fälle prüfen fixed sizing und scaling einschließlich konfigurierter Einsätze.
  5. Ein Drawdown oberhalb der konfigurierten Halt-Schwelle stoppt weitere Aktivität gemäß Regel; ein Fall darunter tut dies nicht.
  6. Future-Bar-Perturbationstest bestätigt, dass frühere Aktionen, Features und Ausführungen unverändert bleiben.
  7. Exit-Regeln werden mit synthetischen Fällen für die konfigurierten Exit-Gründe geprüft.
- **Risiken:** Ausführungsdetails und bestehende Simulator-Komponenten sind erst nach der Inventur bekannt. Unklare Grenzfallsemantik muss vor Umsetzung in Regeln und Tests festgelegt werden.

## Paket 4 — RL, Baselines und vorab registrierter endlicher Sweep

- **Umfang:** RL-Varianten, Regel-/Schwellen-Baselines und Buy-and-Hold unter identischen Kosten-/Ausführungsannahmen. Endliche Kandidatenmenge und Seeds reproduzierbar festlegen; Auswahl ausschließlich anhand Train/Validation.
- **Abhängigkeit:** Paket 3 abgeschlossen; benötigt getestete Simulator- und Kostenlogik.
- **Aufwand:** L.
- **Akzeptanzkriterien:** Kandidatenmenge, Sweep-Umfang, Werte, Seeds, Wiederholungen, Auswahlmetrik und Tie-Break sind vor dem Sweep schriftlich vorab fixiert. Kandidaten und Ergebnisse sind reproduzierbar. Auswahl verwendet nur Train/Validation. Baselines und RL verwenden dieselben Kosten-/Ausführungsannahmen. Nach Sichtung der Ergebnisse wird der Sweep nicht erweitert. Test/Holdout bleiben außerhalb der Suchsteuerung; Voll-Sweeps sind keine Tests.
- **TDD-/Prüffälle:**
  1. Gleiche vorregistrierte Konfiguration und Seeds erzeugen dieselbe Kandidatenliste und reproduzierbare Auswahlresultate im vorgesehenen Testumfang.
  2. Auswahl erhält ausschließlich Train-/Validation-Metriken; Veränderung von Test-/Holdout-Metriken ändert Kandidatenrangfolge und Auswahl nicht.
  3. RL- und Baseline-Konfigurationen verwenden nachweislich identische Kosten- und Ausführungsannahmen.
  4. Ein nachträglicher Kandidat außerhalb der vorregistrierten endlichen Menge wird abgewiesen.
  5. Auswahlmetrik und Tie-Break werden gemäß vorab fixierter Regel angewandt; fehlende Festlegung verhindert den Sweep.
- **Risiken:** Die Spec legt weder Kandidatenwerte/-umfang noch Seeds, Wiederholungen, Auswahlmetrik oder Tie-Break fest. Ohne schriftliche Vorabregistrierung startet kein Sweep. Es gibt keine Profitabilitätsgarantie.

## Paket 5 — Reports, Charts und finale Holdout-Auswertung

- **Umfang:** Lauf- und Gesamtberichte sowie Charts und Metriken für jeden Split, Ticker, Profil und Zeiteinheit; finale Auswertung des Holdouts ohne Rückkopplung in die Auswahl.
- **Abhängigkeit:** Paket 4 abgeschlossen; benötigt ausgewählte Kandidaten und gespeicherte Laufdaten. Holdout wird erst für die finale Auswertung herangezogen.
- **Aufwand:** M.
- **Akzeptanzkriterien:** Berichte weisen Netto-PnL/Return, Max Drawdown, Win-Rate, Trade-Anzahl, KO-Rate, Haltedauer, Exit-Gründe und Gebühren für Train, Val, Test und Holdout aus, jeweils mit Profil, Zeiteinheit und Ticker. Vorgesehene Charts umfassen Equity und Drawdown. Fehlende Daten oder Ausgaben werden explizit als unvollständig markiert und nicht als erfolgreiche Auswertung dargestellt. Holdout-Ergebnisse werden ausschließlich final berichtet und führen nicht zu Parameter-/Modellauswahl oder einer Sweep-Erweiterung.
- **TDD-/Prüffälle:**
  1. Synthetische Laufdaten erzeugen die erforderlichen Metriken je vorhandenem Split/Ticker/Profil/Zeiteinheit.
  2. Fehlende Metriken, Splits, Ticker oder Charts kennzeichnen den Bericht sichtbar als unvollständig.
  3. Bericht und Manifest erlauben die Zuordnung aller ausgewiesenen Werte zur jeweiligen Konfiguration und zum Lauf.
  4. Holdout-Werte erscheinen in der finalen Auswertung, werden aber nicht an Auswahl-/Suchlogik zurückgegeben.
  5. Bericht vergleicht 1Hour und 15Min, benennt profitable und unprofitable Kombinationen und hält Unsicherheiten/Fehlschläge fest, ohne Erfolg zu versprechen.
- **Risiken:** Fehlende Daten oder Laufartefakte können vollständige Vergleiche verhindern. In diesem Fall muss die Ausgabe die Lücken ausdrücklich ausweisen.

## Vor Umsetzung zu inventarisieren

1. Tatsächlich vorhandene Codepfade für RL, Baselines, Simulator, Profile und Ausführung.
2. Tatsächliche Testpfade, Test-Framework und ausführbare Testbefehle; außerdem Build-/Startbefehle, soweit vorhanden.
3. Vorhandene CSV-Dateien und ihre Ticker-, Zeitstempel-, Zeiteinheiten- und Profilzuordnungen.
4. Verfügbare Ticker und Zeiteinheiten, insbesondere ob 1Hour und 15Min vorliegen.
5. Vorhandene Run-Verzeichnisse und Inhalte unter `/content/rl_trader/`, um Kollisionen und Schreibschutz zu gewährleisten.
6. Tatsächliche Profilquellen/-zuordnungen für `ml4t_opt`, `baseline_opt`, `sma_auto_opt` und `all_3`.
7. Vor Sweep-Beginn schriftliche Festlegung von Split-Grenzen, Auswahlmetrik, Sweep-Umfang, Kandidatenwerten, Seeds, Wiederholungen und Tie-Break-Regel. Diese Festlegung erfolgt ohne Sichtung von Test-/Holdout-Ergebnissen.

# Wissensquellen und bekannte Dateien

- [Technische Spec](/projekt/technische-spec.md), Abschnitt „RL-Experimentserie A28“.
- [US-7](/projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md).
- [Feature F21](/features/f21-rl-mean-reversion-parameter-suche.md).
- Diese Aufgabe: `wissen/aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md`.
- Aufgabenübersicht: `wissen/aufgaben/index.md`.
- Konkrete Implementierungs-, Daten-, Test- und Run-Pfade sowie ausführbare Testbefehle sind durch den Planner nicht belegt; sie werden in Paket 0 inventarisiert und hier nicht als bekannt ausgegeben.

# Testfälle (TDD)

Die messbaren Paket-Akzeptanz- und TDD-Fälle stehen unter den jeweiligen Paketüberschriften. Es wurden noch keine Tests ausgeführt; Paket 0 muss zuerst die tatsächlichen Testbefehle feststellen.

# Kontext

- User Story: [US-7](/projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md)
- Feature: [F21](/features/f21-rl-mean-reversion-parameter-suche.md)
- Technische Randbedingungen: [Technische Spec](/projekt/technische-spec.md), Abschnitt „RL-Experimentserie A28“.
- A28 ist eine Forschungs-/Simulationsaufgabe; reale Handelsorders sind ausgeschlossen. Die Dateninventur muss verfügbare Ticker und Zeiteinheiten nachweisen. Test und Holdout bleiben bis zur finalen, nicht optimierenden Auswertung unangetastet.

# Betroffene Dateien

Die oben aufgeführten Wissensquellen sind bekannte Planungs-/Kontextdateien. Konkrete Code-, Daten-, Test- und Run-Dateien sind noch nicht belegt und werden in Paket 0 inventarisiert. Daraus folgt keine Freigabe zur Umsetzung.

# Ergebnisse

## 2026-12-12 — planner

- **Ergebnis:** Sechs strikt sequenzielle TDD-Pakete (Inventur/Schutzgates, Config/CLI/Run-Isolation, Profile/Splits/Holdout, Simulator, RL/Baselines/vorab registrierter Sweep, Reports/finale Holdout-Auswertung) mit Abhängigkeiten, Umfang, Aufwand, Akzeptanzkriterien, TDD-Fällen und Risiken dokumentiert.
- **Befunde:** Konkrete Code-/Daten-/Testpfade und tatsächliche Testbefehle konnten nicht belegt werden; Paket 0 muss sie vor Umsetzung inventarisieren. Split-Grenzen, Auswahlmetrik, Sweep-Umfang, Kandidatenwerte, Seeds, Wiederholungen und Tie-Break sind vor dem Sweep schriftlich festzulegen, ohne Test-/Holdout-Sichtung. Tests sollen synthetische Fixtures verwenden; Voll-Sweeps sind keine Tests.
- **Offene Punkte:** Vor Umsetzung sind die Inventur und die genannten Vorabfestlegungen erforderlich. A28.001–A28.005 wurden als mögliche Subtasks vorgeschlagen, aber nicht angelegt.
- **Belege:** Planungsbefund des `planner`; [Technische Spec](/projekt/technische-spec.md), Abschnitt „RL-Experimentserie A28“; [US-7](/projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md).

## 2026-12-12 — coder — Paket 0 Inventur

- **Ergebnis:** Paket-0-Inventur abgeschlossen. Code-, Daten-, Profil-, Test- und Split-Befunde sowie Schutzgrenzen sind festgehalten. Es wurden keine Dateien verändert.
- **Bestätigt:**
  - Der extern genannte Pfad `/content/rl_trader/` fehlt in diesem Container. Im Repository liegen stattdessen `/content/prepareTraining/rl_trader/` mit `env.py`, `train_rl.py`, `eval_rl.py`, `mid_targets.py`, README, Tests und Reports.
  - `/content/prepareTraining/raw_data/` und `/content/prepareTraining/prepared_data/` enthalten je 27 CSVs für AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA und V in 5Min, 15Min und 1Hour. Dateinamen/Zeitintervalle sowie `meta_ticker` und `meta_timeframe` in Beispieldateien bestätigen die Zuordnungen.
  - `baseline_opt` ist durch `prepared_data/` und `production_models/baseline_opt/active/model_config.json` abgedeckt; die 16 Modellfeatures sind vorhanden. Profilaliase sind im Registry belegt: `ml4t_opt → ml4t`, `baseline_opt → baseline`, `sma_auto_opt → sma_auto`.
  - Die geprüfte Split-Mechanik in `build_pools` teilt chronologisch 70/15/15 und trennt OOT-Ticker. Standard-OOT umfasst nur AAPL; A28 benötigt zusätzlich einen Ticker.
  - Laut geprüfter RL-README/Umgebung handelt es sich um historische CSV-Simulation. Im geprüften Python-Code wurden keine Broker-/Live-Order-Referenzen gefunden. Diese Aussage bezieht sich nicht auf den fehlenden externen `/content/rl_trader/`-Pfad.
  - Vorhandene pytest-Tests liegen in `/content/prepareTraining/rl_trader/tests/` (13 Module plus `conftest`); pytest ist belegt.
- **Fehlend/offen:**
  - `rl_trader/runs/`, das Repository-Root-`runs/` und repo-lokales `rl_trader/experiments/` fehlen aktuell; vorhandene Run-Pfade sind nicht belegt.
  - `ml4t_opt` erwartet 18 Profilfeatures und `sma_auto_opt` 11. In `prepared_data/` sind für diese Profile jeweils nur `feat_stoch_k` und `feat_stoch_d` vorhanden. Die erzeugten Datenpfade `runs/eval_3ways/_data/ml4t_tol2/` und `runs/eval_3ways/_data/sma5_tol2/` fehlen. Daher bleibt das Daten-/Profil-Gate für `ml4t_opt`, `sma_auto_opt` und `all_3` offen; `all_3` kombiniert alle drei Profile und benötigt ebenfalls die fehlenden Features.
  - Generatorcode (`ml4t_features.py`, `prepare_sma5_data.py`, `run_eval_3ways.py`, `production_common.py`) ist vorhanden. Eine isolierte, kollisionsgeschützte Feature-Erzeugung muss erst verifiziert werden. `run_eval_3ways.py` startet nach der Vorbereitung Trainings-/Evaluationsläufe und ist kein reiner Daten-Generator. `production_common.prepare_profile_data()` kann das Ziel mit `shutil.rmtree` löschen und darf nicht mit bestehenden oder ungeprüften Zielen aufgerufen werden.
  - Fehlende Feature-Daten könnten in `env.py` wie neutrale Signalsreihen wirken.
  - Auswahlregel für den zweiten OOT-Holdout-Ticker und den Sweep ist vorab festzulegen, nicht anhand von Test-/Holdout-Performance.
- **Nicht ausgeführt:**
  - Es wurden keine Tests, Trainings-, Evaluations- oder Suchläufe ausgeführt. README-Beispiele für Training/Evaluation starten Läufe und wurden nicht ausgeführt.
  - Es wurde kein dokumentierter oder ausgeführter Testbefehl gefunden. pytest ist zwar belegt, aber jeder konkrete Testbefehl bleibt bis zu einer sicheren Testausführung nach der Inventur unbestätigt. Ein Buildsystem oder Build-Befehl ist nicht belegt.
  - Die Feature-Generierung wurde nicht ausgeführt und ist nicht verifiziert.
- **Offene Punkte:** Profil-Daten-Gate für `ml4t_opt`, `sma_auto_opt` und `all_3` bis zur verifizierten isolierten, kollisionsgeschützten Feature-Erzeugung geschlossen halten. Vor Sweep-Beginn zweiten OOT-Ticker und Sweep-Regeln festlegen, ohne Test-/Holdout-Performance heranzuziehen.
- **Belege:** Inventurberichte des `coder`; `/content/prepareTraining/rl_trader/` einschließlich der genannten Dateien und Tests; `/content/prepareTraining/raw_data/`; `/content/prepareTraining/prepared_data/`; `production_models/baseline_opt/active/model_config.json`; geprüfte Registry-, Generator-, Split- und Profilpfade.

## 2026-12-12 — Abschluss Paket 1

- **Ergebnis:** Config/CLI mit allen A28-Parametern, CLI-Overrides und Validierung sowie Run-Isolation ausschließlich unter `rl_trader/experiments/20261212_a28_p1_cfg001/` umgesetzt. Die Isolation umfasst Pfad-/Symlinkschutz, atomare No-Replace-Staging, vollständigen Code-Snapshot, SHA-256-Manifest und fail-closed Prüfung statischer Manifest-Hashes vor dem Schreiben.
- **Review:** Nach zwei Nachbesserungsrunden sind alle codebezogenen Befunde geschlossen. Die PM-Prüfung bestätigte repositoryweit keine getrackten Änderungen außerhalb des Paketverzeichnisses; Paketdateien sind gepusht committed. Das Profil-Daten-Gate bleibt offen.
- **Tester:** PASS mit `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s rl_trader/experiments/20261212_a28_p1_cfg001/tests -p 'test_*.py' -v` — 21 Tests bestanden. Die Seiteneffektkontrolle ergab keine Änderungen außerhalb des Paketverzeichnisses und keine Artefaktleichen.
- **Commit:** Codeänderung in `e2a3177` (`Add isolated A28 config and run isolation package`). Vorherige reine Statusdokumentation wurde in Folgecommits gepusht; als Codebeleg gilt ausschließlich `e2a3177`.
- **Abgrenzung/offene Punkte:** Es wurden keine Trainings-, Evaluations-, Daten-/Feature-Generierungs-, Parameter-Such- oder Experimentläufe ausgeführt. Gemäß zusätzlicher bindender Nutzeranweisung wird die Programmierung fortgesetzt und danach angehalten; bis zu weiterer ausdrücklicher menschlicher Anweisung bleiben reale Daten-/Feature-Generierungen und Trainings-/Eval-/Sweep-/Experimentläufe ausgesetzt. Synthetische Unit-Tests bleiben zulässig; `freigabe: true` hebt diese Laufpause nicht auf.
- **Belege:** Review- und Testerberichte zu Paket 1; Codecommit `e2a3177`.

# Entscheidungen

- Run-Isolation, Kausalität, identische Kostenannahmen, Holdout-Schutz und menschliche Freigabe sind harte Gates, nicht optionale Qualitätsziele.
- Ein positiver Gewinn ist kein Akzeptanzkriterium; ein negatives oder nicht belastbares Ergebnis wird vollständig berichtet.
- **PM-Entscheidung zur Aufgabenstruktur:** Vorerst keine Unteraufgaben anlegen. Die fünf Umsetzungspakete plus Inventur bleiben als strikt abhängige Pakete in A28, da konkrete Dateigrenzen unbekannt sind und mehrere Schnittstellen geteilt werden.
- **PM-Entscheidung zum Spiegelpfad:** Da `/content/rl_trader/` fehlt und die Anforderung eine saubere Spiegelung erlaubt, neue Code-/Run-Versuche ausschließlich unter `rl_trader/experiments/<exp_id>/` im Repository anlegen. Bestehende gemeinsame Module nicht ändern.
- **PM-Entscheidung zum OOT:** AAPL + AMZN, falls AMZN vollständige Profil-/Zeiteinheitenabdeckung hat; sonst vor Training den alphabetisch nächsten vollständig verfügbaren Nicht-AAPL-Ticker wählen. Auswahl nur nach Datenabdeckung, nie nach Performance.
- **Paketstatus:** Paket-0-Inventur und Paket 1 (Config/CLI/Run-Isolation) sind abgeschlossen. Das Daten-/Profil-Gate für `ml4t_opt`, `sma_auto_opt` und `all_3` bleibt offen. Paket 2 darf als isolierte Code-Implementierung mit synthetischen Tests fortgesetzt werden; reale Feature-Generierung, Datenauswertung, Simulationen und alle Experimente bleiben bis zu neuer menschlicher Anweisung pausiert.
- **Zusätzliche Nutzeranweisung:** Programmierung darf bis zum Abschluss der geplanten Pakete fortgesetzt werden; danach anhalten. Bis zu einer weiteren ausdrücklichen menschlichen Anweisung keine reale Daten-/Feature-Generierung, Trainings-, Evaluations-, Sweep- oder Experimentläufe starten. Isolierte Unit-Tests mit synthetischen Fixtures bleiben zulässig. Die bestehende Aufgabenfreigabe `true` hebt diese zusätzliche Laufpause nicht auf.

## 2026-12-12 — experimenter — Sweep Stufe 1 (vollständig, Negativbefund)

- **Ergebnis:** 48 Sweep-Läufe (Phase A: `base`/`v8b` × 4 Profile × 2 Zeiteinheiten; Phase B: 10 weitere cfg auf Fallback-Profil `baseline`; Bestätigung: Top-3-Fallback `base`/`v7a`/`v7b`, 150 Iterationen, Seeds 42+7) plus Smoke — **alle greedy-flat (0 Trades, 0,00 %, 0 KOs)**. Keine Crashes, keine Wiederholungen, nie `--allow-run-overwrite`, Test/OOT nur final für die Fallback-„Gewinner“ (ebenfalls 0 Trades). Kein profitables Parameter-Set gefunden; keine Profitabilitätsbehauptung.
- **Ursache (PM-verifiziert per `train_meta.json`-Diff):** Referenz-Runs nutzten BC-Warmstart (`bc_samples=20000`, `bc_epochs=8`, `bc_anchor=0.5`), Stufe 1 Default `bc_samples=0`; alle übrigen Werte identisch. Ohne BC kollabiert die Policy auf Flat (Smoke bei 5 Iterationen handelte noch mit 94 Val-Trades).
- **Folge:** Stufe 2 mit BC-Warmstart vorregistriert (`rl_trader/experiments/20261212_a28_runs002/sweep_registry_stufe2.md`) inkl. Stop-Regel bei erneut durchgehendem Flat.
- **Belege:** `rl_trader/experiments/20261212_a28_runs001/summary_results.md`, 49 `exp_a28s_*.md`-Dokus, Runs `rl_trader/runs/a28s_*`.

## 2026-12-12 — experimenter — Sweep Stufe 2 mit BC-Warmstart (abgeschlossen)

- **Ergebnis:** 52 Läufe (Phase A2 16, Phase B2 neu 24, Bestätigung 12), keine Crashes/Wiederholungen, nie `--allow-run-overwrite`, BC-Datensatzgrößen in allen Logs gegen Soll geprüft. Alle A2-Läufe handeln greedy in Validation (anders als Stufe 1). Bestes Profil je Zeiteinheit: `ml4t`.
- **1Hour Top (Val, 60 Iter.):** `v8b_lr1e4` +2,85 % &gt; `v8b` +2,83 % &gt; `v8b_ent003` +2,11 % &gt; `base` +1,90 %. **Bestätigung (150 Iter., Mittel Seeds 42/7): Gewinner `v8b`/ml4t mit +1,72 %** (Seed 42: +2,42 %, Seed 7: +1,03 %). Final: Test −0,59 % / MaxDD 5,99 % / 66 Trades / 28 KOs (42,4 %) / Net −411 $; OOT (AAPL+AMZN) +20,23 % / MaxDD 7,97 % / 71 Trades / Net +4.047 $ (AAPL +16,91 %, AMZN +23,55 %).
- **15Min:** Alle Kandidaten im Val-Mittel negativ. **Gewinner `v8b_bc5k`/ml4t mit −0,88 %** (knapp vor `base` −0,90 %). Final: Test −0,99 % / −695 $; OOT −3,18 % / −636 $ (AAPL +1,59 %, AMZN −7,95 %). Keine Empfehlung.
- **Gesamt:** Höchster Val-Output = 1Hour `v8b`/ml4t. Wegen negativem finalen Test und KO-Raten ≈42 % kein robuster Profitnachweis; keine Profitabilitätsbehauptung. Sensitivität dokumentiert: Profilwahl per Einzel-A2-Bestwert (Mittelwert-Regel hätte 15Min knapp `baseline` gegeben).
- **Belege:** `rl_trader/experiments/20261212_a28_runs002/summary_results.md`, 52 `exp_a28t_*.md`-Dokus, Runs `rl_trader/runs/a28t_*` (Gewinner mit `eval_final/`).
