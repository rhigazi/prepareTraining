# A28 — Sweep Stufe 2 (mit BC-Warmstart): Ergebnisse

Ausgeführt am 2026-12-12, strikt sequenziell (ein Trainingslauf zurzeit, 2 CPU-Kerne),
nur historische Simulation, keine Live-Orders. Grundlage: `sweep_registry_stufe2.md` in diesem
Verzeichnis — unverändert. Auswahl ausschließlich über Validation-Netto-Return
(Tie-Breaks s. Registry/Prompt). Test/OOT wurden vor der finalen Auswertung weder erzeugt
noch gesichtet; finale Test/OOT-Evaluation nur für die Gewinner je Zeiteinheit, ohne
Rückkopplung in die Auswahl. **Keine Profitabilitätsbehauptung.**

**Gesamtbefund vorab:** Der BC-Warmstart (`--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5`)
beseitigt den Stufe-1-Flat-Kollaps vollständig: **alle 52 Läufe** (Phase A2: 16, Phase B2 neu: 24,
Bestätigung: 12) handeln greedy in Validation (25–187 Trades je Screening-Lauf; Bestätigung
43–55 Trades), BC-Datensatzgröße wurde in **jedem** Trainings-Log exakt in der angeforderten
Größe reportiert (20000 bzw. 5000/50000 bei den BC-Varianten). Die STOP-Regel (alle 16 A2-Läufe
bei 0 Trades/0,00 %) ist damit **nicht** ausgelöst; Phase B2 und Bestätigung wurden wie vorregistriert
ausgeführt. In 1Hour sind die meisten Kandidaten in Val positiv, in 15Min fast alle negativ —
der formale 15Min-„Gewinner“ ist ein negativer Kandidat und keine Empfehlung.

## 1. Datenzählung (vor dem ersten Lauf geprüft)

| Verzeichnis | Erwartet | Gefunden |
|---|---|---|
| `runs/eval_3ways/_data/ml4t_tol2/` | 27 CSVs | **27** |
| `runs/eval_3ways/_data/sma5_tol2/` | 27 CSVs | **27** |
| `prepared_data/` (baseline) | 27 CSVs | **27** |
| `raw_data/` | 27 CSVs | **27** |

Alle vier Profile (`baseline`, `ml4t`, `sma_auto`, `all_3`) konnten gestartet werden; kein
Profil musste wegen fehlender Daten blockiert werden.

## 2. Gemeinsame Basis, Pipeline und Laufzeiten

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit \
  --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN \
  --train-frac 0.70 --val-frac 0.15 \
  --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 \
  --profile <PROFIL> --timeframes <TF> --run-name <RUN> --iterations <ITER> --seed <SEED> <CFG-EXTRA>
python3 rl_trader/eval_rl.py --run-name <RUN> --splits val
```

Ausnahmen nur: `v8b_bc5k` mit `--bc-samples 5000`, `v8b_bc50k` mit `--bc-samples 50000`
(jeweils statt 20000, sonst Basis inkl. `--bc-epochs 8 --bc-anchor 0.5`).
BC-Datensatzgröße je Lauf wurde im Trainings-Log geprüft (`BC dataset: N transitions`) und
in jede Lauf-Doku übernommen; Soll/Ist stimmten in allen 52 Läufen überein
(5000 ×3 Läufe inkl. 2 Confirm, 50000 ×2 Läufe, 20000 ×47 Läufe).
Niemals `--allow-run-overwrite` verwendet; nichts Bestehendes gelöscht/überschrieben;
bestehende Module unter `rl_trader/` unverändert. Run-Namen `a28t_<cfg>_<prof>_<tf>`
(prof: `base`/`ml4t`/`sma`/`all3`; tf: `1h`/`15m`), Bestätigung `_conf42`/`_conf7`.
Je Lauf eine Doku-Datei `exp_<run>.md` in diesem Verzeichnis (52 Dokumente).

Gemessene Wandzeiten (Trainingslaufzeit laut Runner-Messung): Screening (60 Iter.)
87–317 s (Mittel 136 s; die hohen Werte zu Beginn traten unter Parallel-Last anderer
Container-Prozesse auf, spätere ml4t-Läufe lagen bei ca. 88–118 s), Bestätigung
(150 Iter.) 193–222 s (Mittel 202 s), Eval (val) je Lauf 12–45 s, finale Eval 21–25 s.


## 3. Phase A2 — Profil-Screening (cfg `base`/`v8b` × 4 Profile, Seed 42, 60 Iter.)

### 1Hour

| Profil | cfg | Val-Netto-Return | Val-Netto-PnL | Val-MaxDD | Trades | KOs | Gebühren |
|---|---|---|---|---|---|---|---|
| baseline | base | +1,15 % | 802 $ | 5,71 % | 153 | 34 | 2720 $ |
| baseline | v8b | +2,40 % | 1677 $ | 5,44 % | 156 | 32 | 2800 $ |
| ml4t | base | +1,90 % | 1332 $ | 4,21 % | 49 | 17 | 810 $ |
| ml4t | v8b | +2,83 % | 1983 $ | 3,86 % | 53 | 15 | 910 $ |
| sma_auto | base | +0,30 % | 210 $ | 4,50 % | 42 | 19 | 650 $ |
| sma_auto | v8b | +0,93 % | 652 $ | 3,12 % | 35 | 10 | 600 $ |
| all_3 | base | +1,12 % | 784 $ | 6,39 % | 184 | 42 | 3260 $ |
| all_3 | v8b | +1,59 % | 1114 $ | 6,08 % | 187 | 42 | 3320 $ |

### 15Min

| Profil | cfg | Val-Netto-Return | Val-Netto-PnL | Val-MaxDD | Trades | KOs | Gebühren |
|---|---|---|---|---|---|---|---|
| baseline | base | +0,10 % | 67 $ | 3,64 % | 115 | 4 | 2260 $ |
| baseline | v8b | -0,84 % | -585 $ | 3,95 % | 117 | 3 | 2310 $ |
| ml4t | base | +0,21 % | 146 $ | 3,74 % | 48 | 11 | 850 $ |
| ml4t | v8b | -0,98 % | -686 $ | 3,74 % | 50 | 12 | 880 $ |
| sma_auto | base | -0,73 % | -508 $ | 2,92 % | 25 | 4 | 460 $ |
| sma_auto | v8b | -1,12 % | -783 $ | 2,59 % | 27 | 4 | 500 $ |
| all_3 | base | -0,47 % | -328 $ | 3,96 % | 111 | 9 | 2130 $ |
| all_3 | v8b | -1,91 % | -1337 $ | 4,70 % | 125 | 9 | 2410 $ |

**Handelsfähigkeit in A2:** Alle 16 Läufe mit Trades > 0 (1Hour: 35–187 Trades; 15Min: 25–125 Trades).
**STOP-Entscheidung:** Nicht ausgelöst (weder alle 16 bei 0 Trades noch bei 0,00 % Val). Phase B2 wurde fortgesetzt.

**Bestes Profil je Zeiteinheit (aus Phase A2):** Profil des A2-Laufs mit dem höchsten
Val-Netto-Return (Tie-Breaks der Registry wurden nicht benötigt, kein Tie an der Spitze):
- 1Hour: **`ml4t`** — bester A2-Lauf `v8b_ml4t_1h` mit +2,83 % (nächster: `v8b_base_1h`, Profil baseline, +2,40 %).
- 15Min: **`ml4t`** — bester A2-Lauf `base_ml4t_15m` mit +0,21 % (nächster: `base_base_15m`, Profil baseline, +0,10 %).

Hinweis zur Lesart: Die Registry formuliert das beste Profil über das höchste A2-Val-Return
(einzelner Lauf); ein Mittelwert über die beiden cfg je Profil wurde nicht vorregistriert
(anders als in der Bestätigung, wo ausdrücklich der Mittelwert über beide Seeds gilt).
Zur Sensitivität: Nach Profil-Mittelwert über base+v8b ergäbe sich für 1Hour ebenfalls
`ml4t` (+2,37 % vs. baseline +1,77 %), für 15Min dagegen knapp `baseline` (−0,37 %) statt
`ml4t` (−0,39 %) — Differenz 0,02 Prozentpunkte. Die gewählte Lesart ist oben dokumentiert;
die 15Min-Profilwahl ist damit unsicherheitsbehaftet (s. Abschnitt 9).


## 4. Phase B2 — Parameter-Rangfolgen auf Profil `ml4t` (14 Kandidaten, Seed 42, 60 Iter.)

`base`/`v8b` stammen aus Phase A2 (gleiche Parameter, nicht neu trainiert); die übrigen
12 Kandidaten je Zeiteinheit wurden neu gefahren (inkl. `v8b_bc5k`/`v8b_bc50k` mit
Logging der BC-Datensatzgrößen 5000 bzw. 50000). Alle 28 Kandidaten-Läufe handeln (33–56 Trades).


### Rangfolge 1Hour (nach Val-Netto-Return)

| Rang | cfg | Val-Netto-Return | Val-Netto-PnL | Val-MaxDD | Trades | KOs | Gebühren |
|---|---|---|---|---|---|---|---|
| 1 | v8b_lr1e4 | +2,85 % | 1995 $ | 3,48 % | 44 | 15 | 730 $ |
| 2 | v8b | +2,83 % | 1983 $ | 3,86 % | 53 | 15 | 910 $ |
| 3 | v8b_ent003 | +2,11 % | 1477 $ | 3,82 % | 52 | 15 | 890 $ |
| 4 | base | +1,90 % | 1332 $ | 4,21 % | 49 | 17 | 810 $ |
| 5 | v8b_gamma95 | +1,77 % | 1236 $ | 4,18 % | 47 | 16 | 780 $ |
| 6 | v8b_bc50k | +1,70 % | 1188 $ | 4,05 % | 49 | 20 | 780 $ |
| 7 | v8b_be08 | +1,38 % | 964 $ | 4,22 % | 49 | 19 | 790 $ |
| 8 | v8b_be05 | +1,13 % | 794 $ | 4,24 % | 43 | 15 | 710 $ |
| 9 | v8b_lr6e4 | +1,12 % | 786 $ | 4,42 % | 56 | 20 | 920 $ |
| 10 | v7b | +1,05 % | 735 $ | 4,29 % | 43 | 14 | 720 $ |
| 11 | v7a | +0,98 % | 686 $ | 4,08 % | 44 | 14 | 740 $ |
| 12 | v8 | +0,43 % | 304 $ | 2,44 % | 33 | 9 | 570 $ |
| 13 | v8b_bc5k | +0,33 % | 230 $ | 4,20 % | 40 | 18 | 620 $ |
| 14 | v8b_cap60 | -1,20 % | -842 $ | 4,31 % | 46 | 15 | 770 $ |


### Rangfolge 15Min (nach Val-Netto-Return)

| Rang | cfg | Val-Netto-Return | Val-Netto-PnL | Val-MaxDD | Trades | KOs | Gebühren |
|---|---|---|---|---|---|---|---|
| 1 | base | +0,21 % | 146 $ | 3,74 % | 48 | 11 | 850 $ |
| 2 | v7a | -0,36 % | -250 $ | 2,85 % | 46 | 9 | 830 $ |
| 3 | v8b_bc5k | -0,72 % | -505 $ | 2,71 % | 34 | 6 | 620 $ |
| 4 | v8b_be05 | -0,94 % | -658 $ | 3,42 % | 48 | 11 | 850 $ |
| 5 | v8b_bc50k | -0,96 % | -674 $ | 3,93 % | 54 | 10 | 980 $ |
| 6 | v8b | -0,98 % | -686 $ | 3,74 % | 50 | 12 | 880 $ |
| 7 | v8 | -1,08 % | -758 $ | 2,65 % | 40 | 7 | 730 $ |
| 8 | v8b_gamma95 | -1,14 % | -795 $ | 3,75 % | 49 | 12 | 860 $ |
| 9 | v8b_be08 | -1,16 % | -809 $ | 4,16 % | 50 | 10 | 900 $ |
| 10 | v8b_cap60 | -1,22 % | -857 $ | 2,96 % | 44 | 7 | 810 $ |
| 11 | v8b_lr1e4 | -1,36 % | -950 $ | 3,88 % | 47 | 12 | 820 $ |
| 12 | v8b_lr6e4 | -1,38 % | -967 $ | 3,96 % | 54 | 13 | 950 $ |
| 13 | v7b | -1,68 % | -1174 $ | 4,00 % | 51 | 12 | 900 $ |
| 14 | v8b_ent003 | -1,82 % | -1277 $ | 4,14 % | 48 | 12 | 840 $ |

## 5. Bestätigung (Top 3 je Zeiteinheit, 150 Iterationen, Seeds 42 und 7)

Top-3-Auswahl nach Phase-B2-Val-Netto-Return (keine Auswahl nach Test/OOT):
1Hour: `v8b_lr1e4`, `v8b`, `v8b_ent003`; 15Min: `base`, `v7a`, `v8b_bc5k`.


### 1Hour

| cfg | Seed 42 Val-Return | Seed 7 Val-Return | Mittelwert | max. Val-MaxDD | KOs (42+7) | Trades (42+7) |
|---|---|---|---|---|---|---|
| v8b | +2,42 % | +1,03 % | **+1,72 %** | 4,33 % | 39 | 108 |
| v8b_lr1e4 | +1,20 % | +1,36 % | **+1,28 %** | 4,41 % | 40 | 105 |
| v8b_ent003 | +1,15 % | +1,21 % | **+1,18 %** | 4,32 % | 39 | 108 |


### 15Min

| cfg | Seed 42 Val-Return | Seed 7 Val-Return | Mittelwert | max. Val-MaxDD | KOs (42+7) | Trades (42+7) |
|---|---|---|---|---|---|---|
| v8b_bc5k | -1,02 % | -0,74 % | **-0,88 %** | 3,73 % | 23 | 90 |
| base | -1,13 % | -0,66 % | **-0,90 %** | 4,50 % | 25 | 105 |
| v7a | -0,72 % | -1,30 % | **-1,01 %** | 3,67 % | 17 | 100 |

Alle 12 Confirm-Läufe handeln in Val (43–55 Trades je Lauf).
Gewinnerregel: höchster Mittelwert Val-Netto über beide Confirm-Seeds; Tie-Break niedrigerer
max. Val-MaxDD, dann weniger KOs. Kein exakter Tie an der Spitze in beiden Zeiteinheiten:

- 1Hour: **`v8b`** (Profil `ml4t`) — Mittel +1,72 % (Seed 42: +2,42 %, Seed 7: +1,03 %);
  klar vor `v8b_lr1e4` (+1,28 %) und `v8b_ent003` (+1,18 %).
- 15Min: **`v8b_bc5k`** (Profil `ml4t`, `--bc-samples 5000`) — Mittel −0,88 %
  (Seed 42: −1,02 %, Seed 7: −0,74 %); nur 0,02 Prozentpunkte vor `base` (−0,90 %).
  Beim Tie-Break läge `v8b_bc5k` ebenfalls vorn (max. MaxDD 3,73 % vs. 4,50 % bei `base`;
  KOs gesamt 23 vs. 25) — die Wahl ist gegenüber der Tie-Break-Lesart robust,
  der Mittelwert-Vorsprung selbst ist jedoch winzig.


## 6. Gewinner je Zeiteinheit und finale Auswertung (Test/OOT)

Finale Evaluation nur der Gewinner (Seed-42-Confirm-Checkpoint) mit `--splits test,oot`
in separates `--out-dir …/eval_final` (kein Overwrite, kein `--allow-run-overwrite`,
keine Rückkopplung in die Auswahl):

| TF | Gewinner-Run | Split | Return | MaxDD | Trades | Win-Rate | KOs | Gebühren | Net |
|---|---|---|---|---|---|---|---|---|---|
| 1Hour | `a28t_v8b_ml4t_1h_conf42` | TEST (7 Serien) | -0,59 % | 5,99 % | 66 | 40.9 % | 28 (42.4 %) | 1040 $ | -411 $ |
| 1Hour | `a28t_v8b_ml4t_1h_conf42` | OOT (2 Serien) | +20,23 % | 7,97 % | 71 | 43.7 % | 30 (42.3 %) | 1120 $ | 4047 $ |
| 15Min | `a28t_v8b_bc5k_ml4t_15m_conf42` | TEST (7 Serien) | -0,99 % | 3,24 % | 35 | 37.1 % | 7 (20.0 %) | 630 $ | -695 $ |
| 15Min | `a28t_v8b_bc5k_ml4t_15m_conf42` | OOT (2 Serien) | -3,18 % | 8,48 % | 60 | 48.3 % | 7 (11.7 %) | 1130 $ | -636 $ |

Pro Ticker (OOT):
- 1Hour (`v8b`): AAPL +16,91 % / 33 Trades / Net 1691 $ / MaxDD 8,71 % / KOs 13; AMZN +23,55 % / 38 Trades / Net 2355 $ / MaxDD 7,23 % / KOs 17.
- 15Min (`v8b_bc5k`): AAPL +1,59 % / 24 Trades / Net 159 $ / MaxDD 7,31 % / KOs 2; AMZN -7,95 % / 36 Trades / Net -795 $ / MaxDD 9,65 % / KOs 5.

Exit-Gründe final (Test/OOT): 1Hour-Gewinner Test: knockout 28, close 13, be_stop 13,
mid_target 11, eod 1; OOT: knockout 30, mid_target 15, close 14, be_stop 12.
15Min-Gewinner Test: close 13, be_stop 8, knockout 7, mid_target 4, eod 3;
OOT: close 25, be_stop 15, mid_target 12, knockout 7, eod 1. KO-Raten in Val/Test/OOT
bleiben hoch (1Hour-Gewinner: Val 37–39 %, Test 42,4 %, OOT 42,3 % der Trades).
Train-Werte weist die Pipeline in diesem Eval-Modus (`--splits val` bzw. `test,oot`)
nicht aus; für die Gewinner-Configs ist Val oben dokumentiert.

## 7. Profilvergleich und 1Hour-vs-15Min-Vergleich

- **Profile (Phase A2):** In 1Hour sind alle Profile in Val positiv; ml4t führt
  (base +1,90 %, v8b +2,83 %), gefolgt von baseline (+1,15 %/+2,40 %), all_3 (+1,12 %/+1,59 %)
  und sma_auto (+0,30 %/+0,93 %). In 15Min ist dagegen nur je ein Lauf von baseline
  (`base` +0,10 %) und ml4t (`base` +0,21 %) positiv; alle v8b-Läufe und alle
  sma_auto-/all_3-Läufe sind negativ. ml4t handelt in beiden TF deutlich seltener
  (1Hour 49/53 Trades; 15Min 48/50) als baseline/all_3 (bis 187 Trades) bei
  gleichzeitig niedrigerem MaxDD in 1Hour — Profilwahl wirkt hier vor allem über
  Trade-Frequenz und Selektivität.
- **1Hour vs. 15Min:** Klare Asymmetrie. In Phase B2 (ml4t) sind 13/14 Kandidaten
  in 1Hour positiv (Ausnahme `v8b_cap60` −1,20 %); in 15Min nur 1/14 (`base` +0,21 %),
  alle übrigen −0,36 % bis −1,83 %. Auch in der Bestätigung bleibt das Bild: 1Hour-
  Gewinner-Mittel +1,72 % gegenüber 15Min-Gewinner-Mittel −0,88 % (alle drei
  15Min-Kandidaten negativ im Mittel). Final ist der 1Hour-Gewinner im Test
  (−0,59 %) negativ, aber im OOT stark positiv (+20,23 % Mittel aus AAPL +16,91 %
  und AMZN +23,55 %); der 15Min-Gewinner ist in Test (−0,99 %) und OOT (−3,18 %)
  negativ. Aus diesen Läufen ist **kein** belastbarer Zeitvorteil ableitbar — nur,
  dass 1Hour in Val auf ml4t durchgehend freundlicher aussieht als 15Min.
- **BC-Größe (nur v8b-Varianten, ml4t):** 1Hour: bc5k +0,33 % < bc20k (v8b) +2,83 % >
  bc50k +1,70 %; 15Min: bc5k −0,72 % > bc20k −0,98 % ≈ bc50k −0,96 %. Ein monotoner
  BC-Größen-Effekt ist nicht sichtbar; 5000 ist in 15Min nur um ~0,25 Prozentpunkte
  besser als 20000/50000 — innerhalb der hier beobachteten Seed-Streuung (s. u.).

## 8. Kontextvergleich zu den ZIP-Referenzruns (nicht direkt vergleichbar)

Die Referenz-Checkpoints `v7a/v7b/v8b_v6mid_1h` (Profil `ml4t`, nur `1Hour`,
OOT nur AAPL, 100 Iterationen, BC-Warmstart 20000/8/0.5) handeln in ihrer Evaluation
(z. B. `v8b_v6mid_1h`: Val +1,69 % / 66 Trades / MaxDD 4,16 %, Test −0,29 %,
OOT-AAPL +21,04 % / 39 Trades; `v7b_v6mid_1h`: Val +2,20 % / 62 Trades,
OOT-AAPL +25,59 % / 33 Trades) und sind mit diesem Sweep **nicht direkt vergleichbar**
(anderes OOT-Set AAPL+AMZN statt nur AAPL, andere Iterationszahl 60/150 statt 100,
andere Confirm-Seeds, Val-Serienzahl 7 statt 8). Rein als Größenordnung: Der hiesige
1Hour-`v8b`-Screening-Lauf (60 Iter., +2,83 % Val / 53 Trades) und sein Confirm-Seed-42-
Lauf (150 Iter., +2,42 % Val / 54 Trades, final OOT-AAPL +16,91 % / 33 Trades) liegen in
derselben Val-/AAPL-Größenordnung wie die Referenz (+1,69 % Val; AAPL-OOT +21,04 %),
ohne dass daraus eine Gleichwertigkeit folgt. Entscheidend ist der qualitative
Kontrast zu Stufe 1: Ohne BC endeten dort alle Läufe flat; mit BC-Warmstart wie in
den Referenz-Runs handelt die Policy in allen 52 Stufe-2-Läufen. Die Hypothese
„BC-Warmstart verhindert den Flat-Kollaps in dieser Pipeline“ ist durch Stufe 2 gestützt;
eine Profitabilitätsaussage ist damit nicht verbunden (15Min durchgehend negativ,
1Hour-Test des Gewinners negativ, hohe KO-Raten).

## 9. Beobachtungen, Unsicherheiten, Fehlschläge

- **Kein Flat-Kollaps mehr:** Alle 52 Läufe handeln greedy in Val. Im stochastischen
  Training liegt die letzte Iteration je nach Run bei trades≈4–24 (Sampling-Policy);
  die berichteten Metriken beschreiben die deterministische Eval-Policy.
- **Keine Crashes:** Alle 52 Läufe erfolgreich trainiert und evaluiert; kein
  Wiederholungsversuch nötig; keine Parameteränderung nach Start.
- **Seed-Streuung ist groß:** Bestätigungs-Seeds 42 vs. 7 unterscheiden sich z. B. bei
  `v8b` 1Hour um 1,38 Prozentpunkte (+2,42 % vs. +1,03 %) und bei `base` 15Min um
  0,47 Prozentpunkte. Rangfolgen auf Screening-Einzel-Seeds (v. a. 15Min, wo die
  Top-Werte innerhalb weniger Zehntel-Prozentpunkte liegen) und der 15Min-Gewinner-
  Vorsprung von 0,02 Prozentpunkten sind daher fragil.
- **15Min-Profilwahl-Lesart:** s. Abschnitt 3 (Einzel-Lauf-max vs. Profil-Mittelwert);
  bei der alternativen Lesart wäre auf `baseline` statt `ml4t` expandiert worden.
  Die Registry Stufe 2 legt diese Aggregation nicht explizit fest; die hier gewählte
  Lesart wurde vor Phase B2 dokumentiert und nicht nachträglich geändert.
- **Hohe KO-Raten:** Trotz BC-Warmstart bleiben KO-Anteile hoch (z. B. 1Hour-Gewinner
  final OOT 30/71 Trades = 42,3 %; viele Screening-Läufe 25–45 %). Positive Val-Returns
  in 1Hour koexistieren mit dieser KO-Last und sind keine Robustheitsgarantie.
- **Nur Val-Auswahl:** Test/OOT wurden nur final für die zwei Gewinner gesichtet.
  Der 1Hour-Gewinner ist im Test negativ (−0,59 %) und nur im OOT stark positiv;
  diese Streuung zwischen Splits/Tickern ist Teil des Befunds, keine Auswahlgrundlage.
- **Unsicherheiten:** Aussagen gelten nur für diese Pipeline (u. a. Splits 70/15/15,
  OOT AAPL+AMZN, Fee 10 $, Stake 200 $, Seed 42 im Screening, 42+7 in der Bestätigung,
  BC-Defaults des Codes neben samples/epochs/anchor). Ob der BC-Effekt über die
  Regel-Policy-Initialisierung, die Anchor-Gewichtung oder schlicht über mehr
  effektive Trainings-Samples wirkt, ist mit diesen Läufen nicht trennbar; ebenso
  wenig, ob andere Konfigurationen (z. B. kürzere Trainingsdauer, Reward-Änderung) ohne BC
  nicht-flat wären — das war nicht Teil der vorregistrierten Hypothese.
- **Offene nächste Schritte (Vorschlag, neue Vorregistrierung nötig):** Replikation
  der 1Hour-Top-Kandidaten mit weiteren Seeds vor jeder weiteren Selektion; gesonderte
  Untersuchung der KO-Last (zertifikat-/gate-seitig); 15Min nur mit neuer Hypothese
  (z. B. Profil-Mittelwert-Lesart oder andere Datenbasis) erneut angehen. Hier wurde
  der Sweep nach Registry exakt beendet, nicht erweitert.

## 10. Artefakte

- Runs: `rl_trader/runs/a28t_*` (52 Verzeichnisse; je mit `checkpoint.pt`, `train_meta.json`,
  `eval/`; die beiden Gewinner-Conf42-Runs zusätzlich `eval_final/` mit Test/OOT).
- Dokumente: `rl_trader/experiments/20261212_a28_runs002/exp_a28t_*.md` (52 Dateien) +
  diese `summary_results.md`; Registry unverändert.
- Nichts unter `wissen/` geändert, nichts committet (durch PM zu steuern).

