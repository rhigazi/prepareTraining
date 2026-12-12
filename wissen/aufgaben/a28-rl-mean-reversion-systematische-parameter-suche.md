---
type: Task
title: 'A28: RL Mean-Reversion & systematische Parameter-Suche'
description: Entwickle und evaluiere eine reproduzierbare, breit angelegte Serie simulierter
  RL-Experimente auf vorhandenen CSV-Daten und den Signalprofilen ml4t_opt, basel…
task_status: in Umsetzung
phase: 4 Umsetzung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-7-rl-mean-reversion-parameter-suche.md
feature: /features/f21-rl-mean-reversion-parameter-suche.md
owner: ai
aktuell: "coder: Paket 0 — Inventur und Schutzgates"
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

- **Umfang:** Konfiguration und CLI für die vorgesehenen Experimente sowie isolierte, eindeutige Run-Verzeichnisse mit vollständigen unveränderlichen Snapshots. Regeln für CLI-Überschreibungen gegenüber Config festlegen.
- **Abhängigkeit:** Paket 0 abgeschlossen; nutzt dessen bestätigte Pfade und Befehle.
- **Aufwand:** M.
- **Akzeptanzkriterien:** Unterstützte Parameter sind über Config und/oder CLI steuerbar. CLI-vs-Config-Override ist eindeutig und durch Tests belegt. Jeder neue Versuch erhält einen vollständigen Snapshot und wird isoliert gespeichert. Bei Namenskollision wird vor jedem Schreiben abgebrochen. Bestehende Inhalte, insbesondere unter `/content/rl_trader/`, bleiben unverändert.
- **TDD-/Prüffälle:**
  1. Synthetische Config plus CLI-Override ergibt den dokumentierten effektiven Wert; nicht überschriebene Config-Werte bleiben erhalten.
  2. Der Snapshot enthält die vollständige effektive Konfiguration und ist nach Erstellung unveränderlich.
  3. Ein neuer eindeutiger Run wird getrennt angelegt; ein kollidierender Run-Namen-/Pfadversuch bricht vor dem ersten Schreiben ab.
  4. Ein Test mit vorbestehendem Inhalt weist nach, dass dieser weder überschrieben noch verändert wird.
- **Risiken:** Die tatsächliche Projektstruktur und bereits belegte Run-Namen sind vor Paket 0 nicht bekannt; Implementierungsziele bleiben bis zur Inventur offen.

## Paket 2 — Profile, Zeiteinheiten, Splits und Holdout

- **Umfang:** Verfügbarkeitsmatrix für Daten/Ticker/Zeiteinheiten/Profile, getrennte 1Hour-/15Min-Auswertung, zeitliche Splits und Out-of-Ticker-Holdout.
- **Abhängigkeit:** Paket 1 abgeschlossen; setzt die dort festgelegte Konfiguration und Run-Isolation voraus.
- **Aufwand:** M.
- **Akzeptanzkriterien:** Datenverfügbarkeit und Profilzuordnung werden je Lauf dokumentiert. Train, Validation und Test sind zeitlich geordnet und überschneiden sich nicht. Holdout umfasst AAPL und mindestens einen weiteren nicht trainierten Ticker. Keine Test-/Holdout-Metrik oder daraus abgeleitete Information steuert Kandidatenauswahl, Parameter oder Suche. Features/Zuordnungen sind kausal. Split-Grenzen und Auswahlregeln sind vor dem Sweep schriftlich festgelegt.
- **TDD-/Prüffälle:**
  1. Synthetische Zeitreihen ergeben chronologisch geordnete, nicht überlappende Train-/Validation-/Test-Splits.
  2. Split-Validierung weist fehlende, doppelte oder zeitlich überlappende Zuordnungen zurück.
  3. Holdout-Validierung verlangt AAPL plus mindestens einen weiteren Ticker außerhalb des Trainingssatzes.
  4. Verfügbarkeitsmatrix/Run-Metadaten bilden verfügbare Ticker, Zeiteinheiten und Profilzuordnungen ab; fehlende Kombinationen werden als nicht verfügbar und nicht als erfolgreiche Läufe ausgewiesen.
  5. Eine Perturbation von Test-/Holdout-Metriken ändert weder Auswahl noch Suchsteuerung.
  6. Eine Perturbation zukünftiger Bars ändert keine frühere Feature-/Entscheidungsgrundlage.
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

# Entscheidungen

- Run-Isolation, Kausalität, identische Kostenannahmen, Holdout-Schutz und menschliche Freigabe sind harte Gates, nicht optionale Qualitätsziele.
- Ein positiver Gewinn ist kein Akzeptanzkriterium; ein negatives oder nicht belastbares Ergebnis wird vollständig berichtet.
- **PM-Entscheidung zur Aufgabenstruktur:** Vorerst keine Unteraufgaben anlegen. Die fünf Umsetzungspakete plus Inventur bleiben als strikt abhängige Pakete in A28, da konkrete Dateigrenzen unbekannt sind und mehrere Schnittstellen geteilt werden.
