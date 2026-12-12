---
type: User Story
title: 'US-11: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte systematisch testen'
description: 'Als Projektleitung möchte ich wissen, wie sich BC-Dosierung, Einsatzgröße, Hebel-Menge und Reward-Gewichte auf Netto-Ertrag nach Gebühren, KO-Raten und Gebührenlast auswirken — getrennt nach 1Hour/15Min und Profil, Auswahl nur über Validation.'
tags: [rl, sweep, bc, hebel, stake, reward]
---

# User Story US-11

Als **Projektleitung** möchte ich, dass die offenen Parameter-Verhältnisse aus A28 Stufe 2 und A29 gezielt geprüft werden:

1. **BC-Dosierung:** welche `bc_samples`-Stufe (0/2.000/5.000/10.000/20.000) löst den Flat-Kollaps ohne das RL-Lernen zu übersteuern?
2. **Einsatz/Hebel:** wie wirken Stake-Stufen (z. B. 50/100/200 $) und Hebel-Mengen (22x/30x/60x/80x-Teilmengen) auf Netto-Ertrag nach 10 $ Gebühr/Order, KO-Rate und Schein-Verteilung?
3. **Reward-Gewichte:** wie wirken Drawdown-/KO-/Trade-Strafe im Reward auf Ertrag vs. Risiko?

## Akzeptanz (Kurzform)

- Jeder Lauf isoliert (`a32_*`), Bestandsschutz, kein Overwrite-Guard-Bypass.
- Sweep vorregistriert, Auswahl nur über Validation; Test/OOT erst final für Gewinner.
- Bericht (Markdown + PNG) mit 1Hour-vs-15Min, Test-vs-OOT, Hebel-/Größen-/Exit-Verhältnissen, Fee/Gross und BC-Wirkung/-Grenzen.
- Umgesetzt über Aufgabe [A32](/aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md) / Feature F25.
