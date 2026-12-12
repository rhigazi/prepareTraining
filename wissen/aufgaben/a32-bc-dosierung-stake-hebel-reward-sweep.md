---
type: Task
title: 'A32: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte (Sweep + Bericht/PNG)'
description: 'Gezielter Sweep der offenen Verhältnisse auf der bestehenden rl_trader-Pipeline (CLI-only): bc_samples-Dosierung (0/2k/5k/10k/20k), Stake-Stufen (50/100/200 $), Hebel-Mengen (22x/30x/60x/80x-Teilmengen), Reward-Gewichte (DD/KO/Trade-Strafe); getrennt 1Hour/15Min und Profile, Auswahl nur Validation, final Test/OOT, Bericht MD+PNG mit Fee/Gross und BC-Grenzen.'
task_status: offen
phase: 1 Konzeption
priority: hoch
assigned_to: pm
user_story: /projekt/user-stories/us-11-bc-dosierung-stake-hebel-reward-sweep.md
feature: /features/f25-bc-dosierung-stake-hebel-reward-sweep.md
owner: ai
aktuell: "PM: Aufgabe angenommen, Push läuft; Planung folgt, Umsetzung erst nach Freigabe"
---

# Ziel

Auf der bestehenden, testgeprüften Pipeline (`rl_trader/train_rl.py` + `eval_rl.py`, `--env ko --mid-mode v6 --mr-only --mid-target-exit`) die in A28 Stufe 1/2, A29 und A31 offen gebliebenen **Parameter-Verhältnisse** systematisch prüfen — ohne Codeänderung an den Bestandsmodulen:

1. **BC-Dosierung:** `bc_samples` ∈ {0, 2000, 5000, 10000, 20000} — Wirkung auf Flat-Kollaps vs. RL-Lernen (Stufe 1: 0 = flat; Stufe 2: 5k/20k/50k nur an `v8b`/ml4t).
2. **Stake × Hebel:** Stake-Stufen {50, 100, 200 $} (`--position-size`) und Hebel-Mengen aus {22,30,60,80} (`--cert-leverages`-Teilmengen) — Wirkung auf Netto nach 10 $/Order (20 $ Round-Trip), KO-Rate, Schein-Verteilung.
3. **Reward-Gewichte:** Drawdown-/KO-/Trade-Strafen (`dd_penalty`, `ko_penalty`, `trade_penalty` u. a. — CLI-Verfügbarkeit im Plan zu verifizieren) als One-Factor-at-a-Time um die Referenz.
4. Getrennt nach **1Hour/15Min** und Profilen (`ml4t`, `baseline`, `sma_auto`, `all_3`), Basis `--trade-fee 10`; Auswahl **nur über Validation**, finale Auswertung Test + OOT (AAPL + AMZN) nur für Gewinner.

Nur historische Simulation, keine Live-Orders. Datenbasis wie A28 Stufe 2 (verifiziert vorhanden): `raw_data/`, `prepared_data/`, `runs/eval_3ways/_data/ml4t_tol2/`, `.../sma5_tol2/` (je 27 CSVs).

# Akzeptanzkriterien

- **Bestandsschutz/Isolation:** Alle neuen Läufe ausschließlich unter `rl_trader/runs/a32_*` (Config via `train_meta.json`, Log, Metriken, Trade-Logs, Charts je Run) plus Experiment-Doku unter `rl_trader/experiments/20261212_a32_sweep001/`. Bestehende Runs (`v2_*`–`v9_*`, `a28s_*`, `a28t_*`, `ko*`, `*_1h_15m`, A29-Baum) werden nie überschrieben; `--allow-run-overwrite` ist verboten (Overwrite-Guard `FileExistsError` muss greifen). Gemeinsame Module (`rl_trader/env.py`, `train_rl.py`, `eval_rl.py`) bleiben unverändert (CLI-only); Parallel-Aufgaben A26/A29/A30/A31 werden nicht berührt.
- **Kausalität (Bestand, zu verifizieren):** Strikt kausal (Aktion auf `close_t`, KO/Reward auf `t+1`, Long-KO über Low, Short über High); Smoke + relevante Tests vor der Serie grün, P0-Golden/Regressionen ungebrochen. Keine neuen State-Features in A32 (A29-Baum bleibt davon unberührt).
- **Vorregistrierung:** Kandidatenmenge (BC-Stufen × Stake × Hebel-Mengen × Reward-OFAT), Seeds, Iterationen, Auswahlmetrik (Validierung-Netto-Return nach Gebühren; Tie-Breaks) und Stop-Regel (erneutes Flat in der BC-0-/Niedrigstufe nur diagnostisch, keine Expansion) werden **vor dem ersten Lauf schriftlich fixiert** — keine Erweiterung/Streichung nach Ergebnis-Sicht, keine Test/OOT-Sichtung im Screening.
- **Bericht & Grafik (Pflicht):** Strukturierter Markdown-Report + hochauflösende PNG-Vergleichsgrafik (300 DPI), der darstellt: 1Hour vs. 15Min; Test vs. OOT (AAPL+AMZN, nur Gewinner final); bevorzugte Hebel-/Größen-/Exit-Verhältnisse (Schein-Verteilung, Exit-Gründe); Gebührenlast Fee/Gross je Konfiguration; Wirkung und Grenzen der BC-Dosierung. Fehlende Werte werden als Lücke ausgewiesen (keine erfundenen Zahlen); keine Profitabilitätsbehauptung — negative/flache Befunde werden berichtet.
- **Übergabe:** Ergebnisse committet + nach GitHub gepusht (Hash im Ergebnisprotokoll); Meldung per `tools/telegram_send.py`/`notify.sh`, fehlt `config.json` im Projektroot, wird das im Chat dokumentiert (Ist-Stand: fehlt).

# Testfälle (TDD, vorläufig — der `planner` schärft)

A32 ist eine Experiment-/Bericht-Aufgabe ohne Env-Codeänderung; Tests sichern Steuerbarkeit, Isolation und Berichtskette mit synthetischen Fixtures ab (Voll-Sweeps sind keine Tests):

1. **CLI-Steuerbarkeit:** Synthetische Config/CLI belegt, dass `bc_samples`, `position_size` (Stake), `cert_leverages` (Hebel-Menge) und Reward-Gewichte die effektiven `train_meta.json`-Werte setzen (Defaults unverändert).
2. **BC-Nachweis:** Train-Log/`train_meta.json` belegt die BC-Datensatzgröße je Lauf = Soll der Stufe (0/2k/5k/10k/20k); fehlender BC bei Soll>0 = Lauf ungültig (kein stiller Flat).
3. **Isolation:** Kollidierender `a32_*`-Runname bricht vor Schreiben ab; Bestands-Runs-Hashes vorher/nachher unverändert.
4. **Fee/Gross & Exit-Auswertung:** Synthetische Eval-Fixtures ergeben Fee/Gross, Exit-Grund-Zähler und Schein-Verteilung je TF/Profil deterministisch; `gross=0`-Ränder als Lücke/`n/a`, nie als 0-Ertrag verkauft.
5. **Bericht/Grafik:** Generator (lesend) erzeugt MD + PNG (300 DPI, Pflichtpanels) aus Fixtures; fehlende Artefakte → Bericht sichtbar `UNVOLLSTÄNDIG`; MD zweimal laufgleich (Determinismus).
6. **Smoke/Regression:** Smoke-Lauf (wenige Iterationen, echte Daten, eigener `a32_*`-Name) + bestehende Suite (`python3 -m pytest -q` in `rl_trader/`, soweit im Baum/Original lauffähig) vor Serienstart grün dokumentieren.

# Kontext

- Vorgänger: [A28](/aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md) Stufe 1 (flat ohne BC) + Stufe 2 (BC 5k/20k/50k an `v8b`/ml4t; Gewinner 1Hour `v8b`/ml4t Val +1,72 %, Test −0,59 %, OOT +20,23 %; 15Min negativ) — Belege `rl_trader/experiments/20261212_a28_runs001|002/`; [A29](/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md) (Ratio-Features im isolierten Baum, abgeschlossen/zur Abnahme, Bericht+Grafik vorhanden) und [A31](/aufgaben/a31-c1-auswertung-test-oot-uebernahme.md) (C1-Test/OOT-Auswertung, Gate 1 freigegeben) — A32 dupliziert deren Inhalte nicht, sondern nutzt die bestehende Pipeline lesend/CLI-only.
- User Story: [US-11](/projekt/user-stories/us-11-bc-dosierung-stake-hebel-reward-sweep.md); Feature: [F25](/features/f25-bc-dosierung-stake-hebel-reward-sweep.md).
- Technische Spec: Abschnitt RL-Experimentserie A28 in [/projekt/technische-spec.md](/projekt/technische-spec.md) (Kosten-, KO-, Split- und Auswahlregeln gelten sinngemäß).
- **Offene Punkte für den `planner`:** konkrete Kandidatenmatrix (endliche OFAT-Menge je TF/Profil mit Laufzeitbudget auf 2 Kernen), CLI-Verfügbarkeit der Reward-Gewichte verifizieren, Panel-Definition der PNG, exakte Befehle/Run-Namen.

# Betroffene Dateien

- Neu/zu erzeugen: `rl_trader/runs/a32_*` (gitignored Lauffartefakte), `rl_trader/experiments/20261212_a32_sweep001/` (Registry, Lauf-Dokus, Summary, Report-Generator-Ausgaben MD/PNG), ggf. `rl_trader/reports/a32_*` (Bericht/Grafik, falls Generator dort ausgibt — Planer legt fest).
- Nur lesend zu nutzen: `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, `rl_trader/env.py` (keine Änderung), Datenverzeichnisse s. Ziel.
- Wissen: diese Aufgabe, [/aufgaben/index.md](/aufgaben/index.md), [/features.md](/features.md), [Entscheidungslog](/entscheidungen/log.md).

# Ergebnisse

- **2026-12-12 — PM (Anlage):** Aufgabe A32 aus der kopierbaren Aufgabenbeschreibung der Projektleitung angenommen (nächste freie Kennung — A31 ist die C1-Auswertung), dazu US-11 und F25. Abgrenzung zu A28 Stufe 2/A29/A31 im Entscheidungslog festgehalten. **Keine Freigabe gesetzt** (fail-closed; Feld fehlt) — Planung durch den `planner` läuft, Umsetzung/Experimente erst nach `freigabe: true` durch die Projektleitung. Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.
