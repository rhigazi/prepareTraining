---
type: Task
title: 'A32: BC-Dosierung, Stake-/Hebel-Verhältnisse & Reward-Gewichte (Sweep + Bericht/PNG)'
description: 'Gezielter Sweep der offenen Verhältnisse auf der bestehenden rl_trader-Pipeline (CLI-only): bc_samples-Dosierung (0/2k/5k/10k/20k), Stake-Stufen (50/100/200 $), Hebel-Mengen (22x/30x/60x/80x-Teilmengen), Reward-Gewichte (DD/KO/Trade-Strafe); getrennt 1Hour/15Min und Profile, Auswahl nur Validation, final Test/OOT, Bericht MD+PNG mit Fee/Gross und BC-Grenzen.'
task_status: geplant
phase: 2 Planung
priority: hoch
assigned_to: pm
user_story: /projekt/user-stories/us-11-bc-dosierung-stake-hebel-reward-sweep.md
feature: /features/f25-bc-dosierung-stake-hebel-reward-sweep.md
owner: ai
aktuell: "PM: TDD-Plan A32 abgeschlossen — wartet auf freigabe: true der Projektleitung (fail-closed)"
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

# Testfälle (TDD, geschärft — `planner`-Plan, §4)

Sequenziell, Red-Green-Refactor je Paket; alle neuen Dateien nur unter `rl_trader/experiments/20261212_a32_sweep001/` plus gitignored `rl_trader/runs/a32_*`; `env.py`/`train_rl.py`/`eval_rl.py` in keinem Paket geändert:

- **P0 Vorregistrierung & Inventur (hoch, hängt an Freigabe extern):** `sweep_registry_a32.md`, SHA-256 der 3 Module + Anker-`checkpoint.pt`, Dateninventur. **T1** Registry: 40+8+Smoke Namen eindeutig zählen, vollständige Flaglisten. **T2** Hash-Gegenprobe bytegleich. **T3** Anker-Beleg: 4 A28-Dokus `v8b_bc5k`/`v8b_ml4t` je TF vorhanden + transkribiert, fehlend = Stopp vor S1.
- **P1 Berichtsgenerator test-first nur lesend (hoch, nach P0):** `make_a32_report.py` + `tests/test_a32_report.py` synthetische Fixtures. **T4** Fee/Gross: `gross=0, fees>0` → MD `n/a`, Panel `n/a`; `gross=fees=0` → `n/a` Trade 0. **T5** Exit/Cert per Hebelwert nicht Index aggregiert, Exit-Zähler summieren auf `trade_count`. **T6** Fehlendes Artefakt → Kopf `UNVOLLSTÄNDIG`, Lücke, kein erfundener Wert. **T7** Determinismus: MD 2× SHA-identisch, PNG DPI 300 Panelzahl fix. **T8** Normalfall inkl. `eval_final` `test`+`oot` AAPL/AMZN `by_ticker` alle Pflichtabschnitte.
- **P2 Pre-Flight Suite/Guard/Smoke (hoch, nach P0+P1):** Smoke `--iterations 3 --bc-samples 512 --bc-epochs 2`, Eval `--splits val`. **T9** Suite `cd rl_trader && python3 -m pytest -q` Ergebnis/Baseline dokumentiert. **T10** Smoke-Steuerbarkeit: `train_meta` exakt, Log `BC dataset: 512`, `certs=(22.0, 30.0, 60.0, 80.0)`, `n_actions=18`. **T11** Overwrite-Guard: zweiter Train/Eval gleicher Name ohne Flag → `FileExistsError`, Hash unverändert. **T12** Bestandsschutz: SHA Bestands-Runs vor/nach unverändert, `git status` nur `a32`-Artefakte.
- **P3 S1 BC (hoch, nach P2):** 6 Läufe + Val-Eval. **T13** Log `BC dataset=<Soll>` und `collecting <Soll>`; Abweichung bei Soll>0 = Lauf ungültig (kein Neustart gleicher Name). **T14** Rangliste je TF nach Metrik/Tie-Break reproduzierbar, Flat sichtbar markiert.
- **P4 S2 Stake/Hebel (hoch, nach P3):** 10 Läufe. **T15** Hebel-Semantik: 30 ⇒ `n_actions` 6, Paare ⇒ 10, Eval-Log `certs=` Train, kein Eval-Override. **T16** Fee/Gross je Stake aus Aggregat, 200er-Basis aus S1 wiederverwendet.
- **P5 S3 Reward-OFAT (hoch, nach P4):** 16 Läufe, `trade_penalty` ausgeschlossen. **T17** OFAT-Reinheit: Config-Diff genau ein Reward-Flag. **T18** `hlk` nur ≥60-Hebel, sonst dokumentierter Skip.
- **P6 S4 Profil-Transfer (mittel-hoch, nach P5):** ≤8 Läufe. **T19** `profiles`-Liste in Meta je Profil (`all_3` alle drei), Serienzahlen >0 sonst Profil-Stopp + Lücke.
- **P7 Bestätigung + Final (hoch, nach P6):** 100 Iter. Seeds 42+7 je TF Gewinner + Referenz; ein `--splits test,oot` in `eval_final` Seed-42-Gewinner. **T20** Seed-Robustheit: Mittelwert Gewinner, Flat nicht geglättet. **T21** `eval_final` genau `test`+`oot`, `by_ticker` AAPL+AMZN, kein `test`/`oot` in Screening-Läufen.
- **P8 Bericht/Abnahme/Abschluss (hoch, nach P7):** MD+PNG, `summary_results.md`, Tester-Nachrechnung, PM Commit/Push, Telegram fehlt `config.json` → Chat. **T22** Stichprobe je Stufe Val/Fee/Exit aus `eval_metrics` gegen MD nachrechnen, Abweichung = Rücklauf `coder`. **T23** Code-Hashes == P0, Bestands-Hashes unverändert, kein `--allow-run-overwrite` in Log-Befehlen (Grep), git sauber bis vorgesehene Artefakte.

# Kontext

- Vorgänger: [A28](/aufgaben/a28-rl-mean-reversion-systematische-parameter-suche.md) Stufe 1 (flat ohne BC) + Stufe 2 (BC 5k/20k/50k an `v8b`/ml4t; Gewinner 1Hour `v8b`/ml4t Val +1,72 %, Test −0,59 %, OOT +20,23 %; 15Min negativ) — Belege `rl_trader/experiments/20261212_a28_runs001|002/`; [A29](/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md) (Ratio-Features im isolierten Baum, abgeschlossen/zur Abnahme, Bericht+Grafik vorhanden) und [A31](/aufgaben/a31-c1-auswertung-test-oot-uebernahme.md) (C1-Test/OOT-Auswertung, Gate 1 freigegeben) — A32 dupliziert deren Inhalte nicht, sondern nutzt die bestehende Pipeline lesend/CLI-only.
- User Story: [US-11](/projekt/user-stories/us-11-bc-dosierung-stake-hebel-reward-sweep.md); Feature: [F25](/features/f25-bc-dosierung-stake-hebel-reward-sweep.md).
- Technische Spec: Abschnitt RL-Experimentserie A28 in [/projekt/technische-spec.md](/projekt/technische-spec.md) (Kosten-, KO-, Split- und Auswahlregeln gelten sinngemäß).
- **Offene Punkte für den `planner`:** konkrete Kandidatenmatrix (endliche OFAT-Menge je TF/Profil mit Laufzeitbudget auf 2 Kernen), CLI-Verfügbarkeit der Reward-Gewichte verifizieren, Panel-Definition der PNG, exakte Befehle/Run-Namen. — **Erledigt (planner-Plan 2026-12-12):** siehe Abschnitte `# Codebelege (§1)`, `# Referenz & Stop-Regeln (§2)`, `# Kandidatenmatrix / Vorregistrierung + Stop-Regeln (§3)`, `# Pakete/Testfälle (§4)` (oben), `# Befehlsmuster & Run-Namen (§5)`, `# Bericht/Grafik-Plan (§5)` und `# Belegte Lücken (§1.3)` unten.

# Betroffene Dateien

- Neu/zu erzeugen: `rl_trader/runs/a32_*` (gitignored Lauffartefakte), `rl_trader/experiments/20261212_a32_sweep001/` (Registry, Lauf-Dokus, Summary, Report-Generator-Ausgaben MD/PNG), ggf. `rl_trader/reports/a32_*` (Bericht/Grafik, falls Generator dort ausgibt — Planer legt fest).
- Nur lesend zu nutzen: `rl_trader/train_rl.py`, `rl_trader/eval_rl.py`, `rl_trader/env.py` (keine Änderung), Datenverzeichnisse s. Ziel.
- Wissen: diese Aufgabe, [/aufgaben/index.md](/aufgaben/index.md), [/features.md](/features.md), [Entscheidungslog](/entscheidungen/log.md).

# Codebelege (§1)

- **`train_rl.py` Flags:** `--bc-samples 0`, `--bc-epochs 15` / `--bc-conf-min 0.60` / `--bc-lr 1e-3` / `--bc-anchor 0.0` / `--bc-entry-frac 0.0`; `--position-size 200.0`; `--trade-fee 10.0`; `--cert-leverages "22,30,60,80"` CSV; `--size-fractions "1.0,0.5"`; `--dd-penalty 0.10`; `--trade-penalty 0.01` (aber No-Op s. u.); `--ko-penalty 0.05` / `--ko-event-penalty 0.5` / `--high-lev-ko-penalty 0.05` / `--high-lev-threshold 60.0`; `--target-bonus 0.2` / `--avoid-ko-bonus 0.1` / `--signal-bonus 0.02` (`--signal-conf-min 0.55`); `--reward-scale-usd 100.0`; `--iterations 60` / `--seed 42` / `--profile ml4t` / `--timeframes None` / `--oot-tickers "AAPL"`; `--env classic` / `--mid-mode legacy` / `--mr-only False` / `--mid-target-exit False` / `--variant None`.
- **`eval_rl.py`:** `--splits` Default `val,test,oot`; `--out-dir <run>/eval`; Overrides `--position-size` / `--cert-leverages` / `--trade-fee` Default `None` = Checkpoint-Config; kein `dd`/`trade-penalty`-Flag.
- **Semantik:** BC collect in 8er-Schritten bis >=`n_samples`; alle Stufen {0, 2000, 5000, 10000, 20000} durch 8 teilbar, Log „BC dataset: <X> transitions“ exakt = Soll. `--bc-entry-frac` bleibt 0.0.
- **Hebel:** `cert_leverages` Float-Tupel; `n_actions = 2 + 2*n_certs*n_sizes` (voll 18, Paar 10, einzeln 6 bei `size_fractions` 2). Obs-Cert-Block fest 4 Slots null-gepolstert, positional. `mr_ko_ratios` nach `cert_idx` indiziert → A32 hält `--mr-ko-ratios` Default `None` / `--min-mr-ko-ratio 0.0`.
- **Belege:** `train_meta.json` `config=vars(args)` (`cert_leverages` CSV-String); Checkpoint Top-Level `position_size` / `trade_fee` / `cert_leverages`; Log „certs= stake= fee=“.
- **Overwrite-Guards:** Train `ensure_run_dir` `FileExistsError`, wenn `checkpoint.pt` existiert ohne `--allow-run-overwrite` (vor Log-Öffnung). Eval `ensure_eval_dir` schützt Artefakte im Ausgabeverzeichnis; `checkpoint.pt` ist Eingabe. Final-Eval in separates `--out-dir .../eval_final`.
- **Fee/Gross:** `fee/|gross|`; `|gross| <= 1e-9`: 0.0 falls `fees=0` sonst `inf`. Exit-/Cert-Zähler je Split in `eval_metrics.json`.

# Belegte Lücken (§1.3)

Als Lücken ausweisen, nicht erfinden:

1. **`--trade-penalty` stiller No-Op im KO-Pfad** (nur classic-Zweig übergibt ihn; KO-Zweig nicht; `KOTradingEnv` ohne `trade_penalty`-Parameter). Folge: kein `trade_penalty`-OFAT unter `--env ko`. Wirksame KO-Gewichte: `dd_penalty`, `ko_penalty`, `ko_event_penalty`, `high_lev_ko_penalty` (+threshold), Bonusse eingefroren auf Defaults.
2. **`--mid-target-exit` protokollierend, nicht verändernd;** trotzdem explizit in Basisbefehlen führen (Meta-Vergleichbarkeit A28).
3. **`--reward-scale` vs. `--reward-scale-usd`:** KO nur Letzteres (100). Stake-OFAT bündelt Ökonomie + Reward-Skale — Grenze im Bericht benennen.
4. **`high_lev_ko_penalty` wirkt nur ab Hebel >= 60** (`high_lev_threshold`) → Reward-OFAT nur auf voller Hebelmenge.

# Referenz & Stop-Regeln (§2)

- **R0 je TF, Profil `ml4t` = A28-Stufe-2-Gewinner:** `--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05`. (D1: `v8b` per PM-Entscheidung bestätigt.)
- **Auswahlmetrik vorregistriert:** `splits.val.aggregate.mean_return` (greedy). Tie-Breaks: niedrigerer `mean_max_drawdown`, niedrigere `ko_rate`, Registry-Reihenfolge. Flat = `trade_count == 0` im Val-Aggregat.
- **Stop-Regeln:** BC-0 je TF nur diagnostisch; erneutes Flat löst keine Zusatz-Seeds aus. Ist keine BC-Stufe einer TF handelnd (inkl. A28-Anker 5k/20k), stoppt TF vor S2. Kein Test/OOT im Screening (`--splits val`); Test/OOT nur final Gewinner je TF (Seed-42) in `eval_final`. Keine Matrix-Erweiterung nach Ergebnis-Sicht. Projizierte Gesamtzeit nach erstem S1-Lauf > 6 h Wall-Clock ⇒ Stopp, Rückmeldung PM.

# Kandidatenmatrix / Vorregistrierung + Stop-Regeln (§3, gestaffeltes OFAT)

- **S1 BC-Dosierung (ml4t, sonst R0):** `bc {0, 2000, 10000}` neu je TF = 6; 5k/20k = A28-Anker extern (`v8b`/`ml4t` seed42/60), nicht neu, als extern markiert.
- **S2 Stake & Hebel (Basis BC\* aus S1):** Stake 50/100 (200 = Basislauf), Hebel {22,30} / {60,80} / {30} (voll = Basislauf) = 5/TF, 10 gesamt.
- **S3 Reward-OFAT (Basis BC\*/Stake\*/Hebel\*):** `dd`/`ko`/`ko_event`/`high_lev_ko` je {0, 2×Ref} = `dd 0/0.20`, `ko 0/0.10`, `koev 0/1.0`, `hlk 0/0.10`; 8/TF, 16 gesamt. `hlk` nur volle Hebelmenge.
- **S4 Profil-Transfer (Gewinner W je TF):** W auf `baseline`/`sma_auto`/`all_3` (+W/`ml4t` falls neue Kombi) ≤ 4/TF, ≤ 8 gesamt.
- **Bestätigung:** 100 Iter., Seeds 42+7, je TF Gewinnerprofil (2) + Referenz R0/`ml4t` (2) = 8.
- **Summe:** 40 Screening (60 Iter. Seed 42) + 8 Bestätigung = 48 neue Läufe.
- **Laufzeit (2 Kerne, 100 Iter. ~170 s):** Screening ~68 min PPO + Bestätigung ~23 min + Evals reserviert ~25 min; BC-Zeit in Referenz nicht gesondert ausgewiesen → 6h-Grenze s. o. Läufe strikt sequenziell.
- Vorregistriert sind damit Kandidatenmenge, Auswahlmetrik und Stop-Regeln aus §2; keine Erweiterung/Streichung nach Ergebnis-Sicht.

# Befehlsmuster & Run-Namen (§5)

- **Train-Muster:** `python3 rl_trader/train_rl.py --profile <ml4t|baseline|sma_auto|all_3> --run-name <NAME> --timeframes <1Hour|15Min> --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size <50|100|200> --cert-leverages <csv> --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples <n> --bc-epochs 8 --bc-anchor 0.5 --dd-penalty <..> --ko-penalty <..> --ko-event-penalty <..> --high-lev-ko-penalty <..> --variant v8b --iterations <60|100> --seed <42|7>`
- **Eval Screening:** `python3 rl_trader/eval_rl.py --run-name <NAME> --splits val` (keine Overrides). **Eval final:** `--splits test,oot --out-dir rl_trader/runs/<WINNER_s42>/eval_final`
- **Run-Namen:** `a32_s1_bc{0|2k|10k}_ml4t_<1h|15m>_s42`, `a32_s2_stake{50|100}_ml4t_<tf>_s42`, `a32_s2_lev{22-30|60-80|30}_ml4t_<tf>_s42`, `a32_s3_{dd|ko|koev|hlk}{0|x2}_ml4t_<tf>_s42`, `a32_s4_win_<prof>_<tf>_s42`, `a32_c1_{win|ref}_<prof>_<tf>_s<42|7>_i100`, Smoke `a32_smokeP2_ml4t_1h`. Kein `--allow-run-overwrite` in keinem Befehl.
- **Berichtspfad:** `rl_trader/experiments/20261212_a32_sweep001/reports/a32_report.md` + `a32_sweep.png` (KEIN `rl_trader/reports/a32_*`).

# Bericht/Grafik-Plan (§5)

- **MD-Struktur:** 1 Kopf / `UNVOLLSTÄNDIG`-Banner, 2 Methode R0/Hashes/Inventur, 3 BC-Kurve inkl. externer Anker, 4 Stake/Hebel, 5 Reward inkl. `trade_penalty`-Lücke, 6 Profilvergleich je TF, 7 Bestätigung Seeds 42/7, 8 Finale Test/OOT nur Gewinner AAPL+AMZN getrennt, 9 Fee/Gross + Exit, 10 Grenzen/negative Befunde, keine Profitbehauptung, Anhang Lauf-Registry.
- **PNG-Panels (300 DPI, feste Reihenfolge, fehlend = Platzhalter „missing: <run>“):** A BC-Stufen Val-Netto% je TF (extern = Anker), B Stake/Hebel Val-Netto%, C Reward gruppiert Val-Netto%, D Fee vs. Gross (vorzeichenbehaftete Gross+Fee, `fee/gross` Annotation `n/a` bei 0), E Exit-Gründe gestapelt 100 % Gewinner je TF, F Cert-Verteilung nach Hebelwert + KO-Rate, G Final Test vs. OOT AAPL/AMZN nur Gewinner.

# Konfliktmarkierung A26/A30/A31 (§6)

- **A26** ändert `env`/`train`/`eval`: keine Dateikollision mit A32, aber Sequenzierungs-Zwang: A32 friert SHA in P0, A26-Änderungen während A32-Serie = inkomparabel → Serienstart erst, wenn A26 dort nicht aktiv editiert; Drift während Serie = Stopp PM.
- **A30** eigener Baum, Module unverändert: konfliktfrei parallel bis auf CPU (2 Kerne sequenzieren).
- **A31** lesend A29-Baum, Gate 2 würde Module berühren: wie A26 sequenzieren/Hash-Gate. A32 schreibt nichts in A29-Baum.

# Entscheidungen (§7) & Status (§8)

- PM hat alle per Eintrag 2026-12-12 im Entscheidungslog so entschieden (Planner-Empfehlungen): **D1** `v8b`, **D2** `trade_penalty`-Ausschluss, **D3** gestaffelt 48 statt ~144, **D4** Screening 60, **D5** Hebel {22,30} / {60,80} / {30}. **D6** Freigabe nur Projektleitung, unverändert offen.
- **Statusvorschlag (§8, umgesetzt nur `task_status`/`phase`):** `geplant` / `2 Planung`. `aktuell` setzt der PM selbst, nicht der `documenter`. Freigabe nicht setzen.

# Ergebnisse

- **2026-12-12 — planner/documenter:** TDD-Plan fertig (P0–P8, T1–T23), per Codebelege (§1) verifiziert. D1–D5 nach Planner-Empfehlung entschieden (siehe Entscheidungslog, neuer Eintrag 2026-12-12). Keine Freigabe gesetzt, keine Läufe ausgeführt; Umsetzung erst nach `freigabe: true` durch die Projektleitung. `task_status: geplant`, `phase: 2 Planung` gesetzt (nur diese Frontmatter-Felder geändert).
- **2026-12-12 — PM (Anlage):** Aufgabe A32 aus der kopierbaren Aufgabenbeschreibung der Projektleitung angenommen (nächste freie Kennung — A31 ist die C1-Auswertung), dazu US-11 und F25. Abgrenzung zu A28 Stufe 2/A29/A31 im Entscheidungslog festgehalten. **Keine Freigabe gesetzt** (fail-closed; Feld fehlt) — Planung durch den `planner` läuft, Umsetzung/Experimente erst nach `freigabe: true` durch die Projektleitung. Telegram-`config.json` fehlt im Projektroot → Meldung im Chat.
