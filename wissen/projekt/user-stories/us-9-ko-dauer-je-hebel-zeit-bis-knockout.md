---
type: User Story
title: 'US-9: Zeit bis zum Knockout je Hebel (20/30/40/50) über alle Zeitrahmen'
description: Messen, wie lange es von einem hypothetischen Einstieg (je Kerze, Long und Short getrennt) bis zum Knockout dauert — je Hebel 20/30/40/50 und je Zeitrahmen (5Min/15Min/1Hour) auf den CSV-Testdaten.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich wissen, wie lange ein Einstieg mit Hebel 20, 30, 40 oder 50 im statistischen Mittel (und in der Verteilung) bis zum Knockout überlebt — getrennt nach Zeitrahmen (5Min, 15Min, 1Hour) und Richtung (Long/Short) —, damit ich Hebelwahl und Haltedauer realistisch einschätzen kann, statt nur die reine KO-Distanz (5 % / 3,33 % / 2,5 % / 2 %) zu kennen.

# Akzeptanzkriterien

- Je Hebel (20/30/40/50), Zeitrahmen (5Min/15Min/1Hour) und Richtung (Long/Short) sind Median, Mittelwert, p10/p90 der Zeit bis zum KO (in Kerzen und in Minuten) sowie der Anteil der Einstiege mit KO nach ≤1/5/20/60 Kerzen ausgewiesen.
- Datenbasis sind alle 27 CSV-Rohdateien (9 Ticker × 3 Zeitrahmen) aus `raw_data/`; Einstiege ohne KO bis zum Datenende werden als zensiert/überlebt ausgewiesen, nicht weggelassen.
- Eine Überlebenskurve je Hebel × Zeitrahmen zeigt den Anteil der Einstiege, die nach k Kerzen noch keinen KO hatten.

# Technische Hinweise

- Siehe Technische Spec, Aufgabe [/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md](/aufgaben/a30-ko-dauer-je-hebel-zeit-bis-knockout.md) und Feature [/features/f23-ko-dauer-je-hebel.md](/features/f23-ko-dauer-je-hebel.md).
- Reine Preisbarriere (Abstand 1/Hebel), keine Gebühren/Spread/SL/TP/BE-Logik, keine Änderung am bestehenden `KOTradingEnv`.
