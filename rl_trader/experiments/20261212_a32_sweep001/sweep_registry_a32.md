# A32 Sweep-Registry (P0, vorregistriert)

> Vorregistrierung vor dem ersten Screening-Lauf (S1–S4). Erstellt 2026-12-12
> (Paket P0, T1–T3) nach `wissen/aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md`
> (§1 Codebelege, §2 Referenz/Stop-Regeln, §3 Kandidatenmatrix, §5 Befehlsmuster).
> Einziger Trainingslauf in P0–P2 ist der P2-Smoke (`a32_smokeP2_ml4t_1h`, s. §8 unten);
> keine Screening-Läufe S1–S4 und keine Test/OOT-Sichtung in P0–P2.
> Alle neuen Läufe ausschliesslich unter `rl_trader/runs/a32_*` (gitignored);
> dieses Verzeichnis ist der Experimentbaum. Kein `--allow-run-overwrite` in keinem Befehl.
> `rl_trader/env.py`, `rl_trader/train_rl.py`, `rl_trader/eval_rl.py` werden nicht geändert (CLI-only).

## 1. Referenz R0 (§2)

Je Timeframe (TF), Profil `ml4t` = A28-Stufe-2-Gewinner-Konfiguration:

```
--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10
--position-size 200 --cert-leverages 22,30,60,80
--oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15
--bc-epochs 8 --bc-anchor 0.5 --variant v8b
--dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5
--high-lev-ko-penalty 0.05
```

Dazu je Lauf: `--profile <profil> --run-name <NAME> --timeframes <1Hour|15Min>
--bc-samples <n> --iterations <60|100> --seed <42|7>`.

### Auswahlmetrik und Tie-Breaks (vorregistriert)

- Auswahl **nur Validation**: `splits.val.aggregate.rl_agent.mean_return` (greedy Agent;
  in der Aufgabe §2 als `splits.val.aggregate.mean_return` bezeichnet).
- Tie-Breaks in dieser Reihenfolge: niedrigerer `mean_max_drawdown`
  (`splits.val.aggregate.rl_agent.mean_max_drawdown`), niedrigere `ko_rate`
  (`splits.val.aggregate.rl_agent.ko_rate`), dann Registry-Reihenfolge (diese Datei).
- Flat = `trade_count == 0` im Val-Aggregat (`rl_agent`).

### Stop-Regeln (§2, 6-h-Grenze)

1. BC-0 je TF nur diagnostisch; erneutes Flat löst keine Zusatz-Seeds aus.
2. Ist keine BC-Stufe einer TF handelnd (inkl. A28-Anker 5k/20k), stoppt diese TF vor S2.
3. Kein Test/OOT im Screening (`--splits val`); Test/OOT nur final für den Gewinner je TF
   (Seed-42-Lauf) in separatem `eval_final` (`--splits test,oot`).
4. Keine Matrix-Erweiterung/-Streichung nach Ergebnis-Sicht.
5. Projizierte Gesamtzeit nach erstem S1-Lauf > 6 h Wall-Clock ⇒ Stopp, Rückmeldung an den PM.
   Läufe strikt sequenziell (2 Kerne).

## 2. Kandidatenmatrix (§3, gestaffeltes OFAT)

| Stufe | Inhalt | Neu | Extern |
|---|---|---:|---|
| S1 BC-Dosierung | `bc {0, 2000, 10000}` neu je TF (ml4t, sonst R0); 5k/20k = A28-Anker (§5) | 6 | 4 Anker-Runs |
| S2 Stake/Hebel | Basis BC\* aus S1; Stake 50/100 (200 = Basislauf aus S1), Hebel {22,30}/{60,80}/{30} (voll = Basislauf) = 5/TF | 10 | Basisläufe S1 wiederverwendet |
| S3 Reward-OFAT | Basis BC\*/Stake\*/Hebel\*; `dd`/`ko`/`koev`/`hlk` je {0, 2×Ref} = 8/TF. `hlk` nur volle Hebelmenge; `trade_penalty` ausgeschlossen (No-Op-Lücke §7) | 16 | — |
| S4 Profil-Transfer | Gewinner W je TF auf `baseline`/`sma_auto`/`all_3` (+W/`ml4t`, falls neue Kombi) ≤ 4/TF | ≤ 8 (max. vorregistriert) | — |
| Bestätigung (C1) | 100 Iter., Seeds 42+7, je TF Gewinnerprofil (2×2) + Referenz R0/`ml4t` (2×2) | 8 | — |
| **Summe neue Serienläufe** | 40 Screening (60 Iter., Seed 42) + 8 Bestätigung | **48** | plus Smoke §8 (kein Serienlauf) |

Laufzeit-Schätzung (§3): Screening ~68 min PPO + Bestätigung ~23 min + Evals ~25 min
(2 Kerne, 100 Iter. ~170 s); BC-Zeit in Referenz nicht gesondert ausgewiesen → 6-h-Grenze §1.

## 3. Vollständige Run-Namen (§5) und Zählung (T1)

TF-Kürzel in Namen: `1h` = 1Hour, `15m` = 15Min. Alle Namen sind vorregistriert;
kein Name wird nachträglich ergänzt, umbenannt oder gestrichen.

### S1 — BC-Dosierung (6)

```
a32_s1_bc0_ml4t_1h_s42
a32_s1_bc2k_ml4t_1h_s42
a32_s1_bc10k_ml4t_1h_s42
a32_s1_bc0_ml4t_15m_s42
a32_s1_bc2k_ml4t_15m_s42
a32_s1_bc10k_ml4t_15m_s42
```

### S2 — Stake/Hebel (10 = 4 Stake + 6 Hebel)

```
a32_s2_stake50_ml4t_1h_s42
a32_s2_stake100_ml4t_1h_s42
a32_s2_lev22-30_ml4t_1h_s42
a32_s2_lev60-80_ml4t_1h_s42
a32_s2_lev30_ml4t_1h_s42
a32_s2_stake50_ml4t_15m_s42
a32_s2_stake100_ml4t_15m_s42
a32_s2_lev22-30_ml4t_15m_s42
a32_s2_lev60-80_ml4t_15m_s42
a32_s2_lev30_ml4t_15m_s42
```

### S3 — Reward-OFAT (16)

```
a32_s3_dd0_ml4t_1h_s42
a32_s3_ddx2_ml4t_1h_s42
a32_s3_ko0_ml4t_1h_s42
a32_s3_kox2_ml4t_1h_s42
a32_s3_koev0_ml4t_1h_s42
a32_s3_koevx2_ml4t_1h_s42
a32_s3_hlk0_ml4t_1h_s42
a32_s3_hlkx2_ml4t_1h_s42
a32_s3_dd0_ml4t_15m_s42
a32_s3_ddx2_ml4t_15m_s42
a32_s3_ko0_ml4t_15m_s42
a32_s3_kox2_ml4t_15m_s42
a32_s3_koev0_ml4t_15m_s42
a32_s3_koevx2_ml4t_15m_s42
a32_s3_hlk0_ml4t_15m_s42
a32_s3_hlkx2_ml4t_15m_s42
```

### S4 — Profil-Transfer (8 vorregistriert, Ausführung ≤ 8)

`<prof>` = Zielprofil des Gewinners W. Maximalmenge (inkl. `ml4t`-Platzhalter für
„W auf ml4t, falls neue Kombi“):

```
a32_s4_win_baseline_1h_s42
a32_s4_win_sma_auto_1h_s42
a32_s4_win_all_3_1h_s42
a32_s4_win_ml4t_1h_s42
a32_s4_win_baseline_15m_s42
a32_s4_win_sma_auto_15m_s42
a32_s4_win_all_3_15m_s42
a32_s4_win_ml4t_15m_s42
```

### Bestätigung C1 (8)

`<winprof>` = Profil des Gewinners W je TF (erst nach S1–S4 festgelegt, Platzhalter
hier vorregistriert). `ref` = Referenz R0 auf `ml4t`.

```
a32_c1_win_<winprof>_1h_s42_i100
a32_c1_ref_ml4t_1h_s42_i100
a32_c1_win_<winprof>_1h_s7_i100
a32_c1_ref_ml4t_1h_s7_i100
a32_c1_win_<winprof>_15m_s42_i100
a32_c1_ref_ml4t_15m_s42_i100
a32_c1_win_<winprof>_15m_s7_i100
a32_c1_ref_ml4t_15m_s7_i100
```

### Smoke P2 (1, kein Serienlauf)

```
a32_smokeP2_ml4t_1h
```

### Zählung (ausgeführte Enumeration, T1-Beleg)

Per Skript enumeriert (TF × Stufenwerte, `<winprof>` als ein Token):

- S1: 3 BC-Werte × 2 TF = **6**
- S2: (2 Stake + 3 Hebelmengen) × 2 TF = **10**
- S3: 4 Reward-Faktoren × 2 Werte {0, x2} × 2 TF = **16**
- S4 (Maximum): 4 Profile × 2 TF = **8**
- Screening gesamt: 6 + 10 + 16 + 8 = **40**
- Bestätigung C1: (`win` + `ref`) × 2 TF × 2 Seeds = **8**
- Neue Serienläufe: 40 + 8 = **48**
- Gelistete Namen inkl. Smoke: 48 + 1 = **49**
- Eindeutigkeit: 49 gelistete Namen, 49 distinkt, **0 Duplikate**
  (`total=49 unique=49 dup=0`; Stufenzähler S1=6, S2=10, S3=16, S4=8, C1=8, Smoke=1).
  Die Enumeration wurde beim Erstellen dieser Registry ausgeführt (Python-Liste
  aus den §5-Mustern, Gegenprobe `len(set(names))`).

Korrigierte vollständige gelistete Namensmenge (massgeblich; je eine Zeile):

```
a32_s1_bc0_ml4t_1h_s42, a32_s1_bc2k_ml4t_1h_s42, a32_s1_bc10k_ml4t_1h_s42,
a32_s1_bc0_ml4t_15m_s42, a32_s1_bc2k_ml4t_15m_s42, a32_s1_bc10k_ml4t_15m_s42,
a32_s2_stake50_ml4t_1h_s42, a32_s2_stake100_ml4t_1h_s42,
a32_s2_lev22-30_ml4t_1h_s42, a32_s2_lev60-80_ml4t_1h_s42, a32_s2_lev30_ml4t_1h_s42,
a32_s2_stake50_ml4t_15m_s42, a32_s2_stake100_ml4t_15m_s42,
a32_s2_lev22-30_ml4t_15m_s42, a32_s2_lev60-80_ml4t_15m_s42, a32_s2_lev30_ml4t_15m_s42,
a32_s3_dd0_ml4t_1h_s42, a32_s3_ddx2_ml4t_1h_s42, a32_s3_ko0_ml4t_1h_s42,
a32_s3_kox2_ml4t_1h_s42, a32_s3_koev0_ml4t_1h_s42, a32_s3_koevx2_ml4t_1h_s42,
a32_s3_hlk0_ml4t_1h_s42, a32_s3_hlkx2_ml4t_1h_s42,
a32_s3_dd0_ml4t_15m_s42, a32_s3_ddx2_ml4t_15m_s42, a32_s3_ko0_ml4t_15m_s42,
a32_s3_kox2_ml4t_15m_s42, a32_s3_koev0_ml4t_15m_s42, a32_s3_koevx2_ml4t_15m_s42,
a32_s3_hlk0_ml4t_15m_s42, a32_s3_hlkx2_ml4t_15m_s42,
a32_s4_win_baseline_1h_s42, a32_s4_win_sma_auto_1h_s42, a32_s4_win_all_3_1h_s42,
a32_s4_win_ml4t_1h_s42, a32_s4_win_baseline_15m_s42, a32_s4_win_sma_auto_15m_s42,
a32_s4_win_all_3_15m_s42, a32_s4_win_ml4t_15m_s42,
a32_c1_win_<winprof>_1h_s42_i100, a32_c1_ref_ml4t_1h_s42_i100,
a32_c1_win_<winprof>_1h_s7_i100, a32_c1_ref_ml4t_1h_s7_i100,
a32_c1_win_<winprof>_15m_s42_i100, a32_c1_ref_ml4t_15m_s42_i100,
a32_c1_win_<winprof>_15m_s7_i100, a32_c1_ref_ml4t_15m_s7_i100,
a32_smokeP2_ml4t_1h
```

### Externe A28-Anker (nicht neu, nicht in den 48 enthalten)

| TF | bc_samples | Run-Name (extern) | Doku |
|---|---:|---|---|
| 1Hour | 5000 | `a28t_v8b_bc5k_ml4t_1h` | `exp_a28t_v8b_bc5k_ml4t_1h.md` (§6) |
| 1Hour | 20000 | `a28t_v8b_ml4t_1h` | `exp_a28t_v8b_ml4t_1h.md` (§6) |
| 15Min | 5000 | `a28t_v8b_bc5k_ml4t_15m` | `exp_a28t_v8b_bc5k_ml4t_15m.md` (§6) |
| 15Min | 20000 | `a28t_v8b_ml4t_15m` | `exp_a28t_v8b_ml4t_15m.md` (§6) |

Seed 42, 60 Iterationen, `v8b`/`ml4t`. Im Bericht als „extern (A28-Anker)“ markiert.

## 4. Vollständige Flaglisten je Stufe (§5)

### Train-Muster (alle Serienläufe)

```
python3 rl_trader/train_rl.py --profile <ml4t|baseline|sma_auto|all_3> \
  --run-name <NAME> --timeframes <1Hour|15Min> --env ko --mid-mode v6 \
  --mr-only --mid-target-exit --trade-fee 10 --position-size <50|100|200> \
  --cert-leverages <csv> --oot-tickers AAPL,AMZN --train-frac 0.70 \
  --val-frac 0.15 --bc-samples <n> --bc-epochs 8 --bc-anchor 0.5 \
  --dd-penalty <..> --ko-penalty <..> --ko-event-penalty <..> \
  --high-lev-ko-penalty <..> --variant v8b --iterations <60|100> --seed <42|7>
```

Kein Befehl enthält `--allow-run-overwrite`. `--mr-ko-ratios` bleibt Default `None`,
`--min-mr-ko-ratio` Default `0.0` (§1: Cert-Index-Semantik würde sonst brechen).

### Stufenwerte (alles Übrige = R0 bzw. Basis der vorherigen Stufe)

| Stufe | Variiert | Fixiert |
|---|---|---|
| S1 | `--bc-samples ∈ {0, 2000, 10000}` (neu); 5000/20000 extern | Profil `ml4t`, sonst R0, 60 Iter., Seed 42, Stake 200, Hebel `22,30,60,80`, Reward-Defaults R0 |
| S2 | Stake: `--position-size ∈ {50, 100}` (200 = S1-Basislauf BC\*); Hebel: `--cert-leverages ∈ {22,30 / 60,80 / 30}` (voll `22,30,60,80` = Basislauf). Jeweils OFAT um BC\* | `bc-samples = BC*` (S1-Gewinner je TF), Profil `ml4t`, sonst R0, 60 Iter., Seed 42 |
| S3 | Genau ein Reward-Flag je Lauf: `--dd-penalty ∈ {0, 0.20}`, `--ko-penalty ∈ {0, 0.10}`, `--ko-event-penalty ∈ {0, 1.0}`, `--high-lev-ko-penalty ∈ {0, 0.10}` (Referenzen 0.10/0.05/0.5/0.05) | BC\*/Stake\*/Hebel\* aus S1/S2, Profil `ml4t`, 60 Iter., Seed 42. `hlk` nur bei voller Hebelmenge `22,30,60,80`; sonst dokumentierter Skip (kein Ersatzlauf) |
| S4 | `--profile ∈ {baseline, sma_auto, all_3}` (+ Zielprofil `ml4t`, falls W dort neue Kombi ist) | Gesamtkonfiguration W je TF (BC\*/Stake\*/Hebel\*/Reward\*), 60 Iter., Seed 42 |
| C1 | `--iterations 100 --seed ∈ {42, 7}`; `win` = W je TF, `ref` = R0/`ml4t` | Je TF zwei Konfigurationen (W, R0), sonst wie W/R0 |
| Smoke P2 | `--bc-samples 512 --bc-epochs 2 --iterations 3 --seed 42`, Profil `ml4t`, TF `1Hour`, sonst R0 (§8) | kein Screening-Lauf |

### Eval-Muster

```
# Screening (keine Overrides, nur Val):
python3 rl_trader/eval_rl.py --run-name <NAME> --splits val
# Final (nur Gewinner je TF, Seed-42-Lauf, separates Ausgabeverzeichnis):
python3 rl_trader/eval_rl.py --run-name <WINNER_s42> --splits test,oot \
  --out-dir rl_trader/runs/<WINNER_s42>/eval_final
```

## 5. SHA-256 der Bestandsmodule und Gegenprobe-Regel (T2)

Eingefroren in P0 (2026-12-12, vor jedem A32-Lauf):

| Datei | SHA-256 |
|---|---|
| `rl_trader/env.py` | `09e92f1b14197312f201a27c7d73ff22bb2e0a65121497c8755200212353894b` |
| `rl_trader/train_rl.py` | `626f1d7efc38d804088090fff115184fff345e1f44627ce246291d0aff50a3a9` |
| `rl_trader/eval_rl.py` | `e20ec2aafc56369e60da2895aaf48996345d81841ecdca8d5ef32b6ca57bc2c7` |

**Gegenprobe-Regel (T2, für die ganze Serie):** Zu Serienstart (vor S1) und vor jeder
weiteren Stufe die drei Hashes erneut berechnen; sie müssen **bytegleich** zu dieser
Tabelle sein. Abweichung = Drift (z. B. A26/A31-Edits, §9) ⇒ Stopp und Rückmeldung
an den PM, keine Läufe auf driftendem Code. Zusätzlich P8/T23: End-Hashes == P0-Hashes.

## 6. Anker-Inventur: Checkpoints und A28-Dokus (T3)

### Checkpoint-Prüfung (Ist-Stand P0, verifiziert)

| Pfad | Status | SHA-256 |
|---|---|---|
| `rl_trader/runs/a28t_v8b_bc5k_ml4t_1h/checkpoint.pt` | **fehlt** (Run-Verzeichnis fehlt) | — |
| `rl_trader/runs/a28t_v8b_bc5k_ml4t_15m/checkpoint.pt` | **fehlt** (Run-Verzeichnis fehlt) | — |
| `rl_trader/runs/a28t_v8b_ml4t_1h/checkpoint.pt` | **fehlt** (Run-Verzeichnis fehlt) | — |
| `rl_trader/runs/a28t_v8b_ml4t_15m/checkpoint.pt` | **fehlt** (Run-Verzeichnis fehlt) | — |
| `rl_trader/runs/a28s_*/checkpoint.pt` (alle) | **fehlt** (kein `a28s_*`-Verzeichnis vorhanden, Glob leer) | — |
| `rl_trader/runs/v8b_v6mid_1h/checkpoint.pt` | vorhanden | `00e01d9afaee5074f0497500fe5c73cd91fadb20767c143fe4f80f269d2f943a` |

Lücke (ausgewiesen, nichts erfunden): Die vier A28-Anker-Checkpoints (5k/20k je TF)
und alle `a28s_*`-Checkpoints liegen in diesem Container **nicht** vor; auch die
Run-Verzeichnisse `a28t_*`/`a28s_*` unter `rl_trader/runs/` existieren nicht
(dort liegen nur `_smoke_*`, `v7a_*`, `v7b_*`, `v7c_*`, `v8_*`, `v8a_*`, `v8b_v6mid_1h`,
`v8c_v6mid_1h`). Folge: Anker-Werte sind nur aus den Dokus (§6 unten) transkribierbar,
nicht per Checkpoint-Re-Eval verifizierbar. Kein STOP nach T3, weil T3 auf die
**Dokus** zielt (alle vier vorhanden, s. u.); die Checkpoint-Lücke ist im
Abschlussbericht an den PM als offene Lücke zu führen. Der vorhandene
`v8b_v6mid_1h`-Checkpoint ist **kein** A32-Anker (100 Iter., nur AAPL-OOT) und dient
hier nur als Bestandsschutz-Stichprobe (T12).

### Die 4 massgeblichen A28-Dokus (T3-Beleg)

Alle vier vorhanden unter `rl_trader/experiments/20261212_a28_runs002/`:

| # | Datei | SHA-256 (P0) | TF | bc_samples |
|---|---|---|---|---:|
| 1 | `exp_a28t_v8b_bc5k_ml4t_1h.md` | `129903eae34dfdb147c39e4d16afa105ab3330b099f6d7d329fd8c1fdc420e8b` | 1Hour | 5000 |
| 2 | `exp_a28t_v8b_bc5k_ml4t_15m.md` | `d4dea269690b338f56258a2a2c29b15734807a2cd901cfe85eaf158cdc35e8db` | 15Min | 5000 |
| 3 | `exp_a28t_v8b_ml4t_1h.md` | `c3da775976bb2ee94bbc5767272a1b155869122ce0ce18a3b46557a32e152dc9` | 1Hour | 20000 |
| 4 | `exp_a28t_v8b_ml4t_15m.md` | `3d3846858502339a6d35b7854e1959310712739e81e1ecd6ec3a88a4b0dfd456` | 15Min | 20000 |

„`v8b_ml4t`“ ohne BC-Präfix ist in `a28runs002` der 20k-Lauf (Befehl: `--bc-samples 20000`,
**nicht** der BC-lose `a28s`-Lauf in `20261212_a28_runs001`). Die `a28s`-Dokus sind keine
A32-Anker.

### Transkribierte Anker-Werte (Val, greedy; Quelle = obige Dokus)

Gemeinsame, in allen vier Befehlen explizit geführte Flags: `--env ko --mid-mode v6
--mr-only --mid-target-exit --trade-fee 10 --position-size 200
--oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8
--bc-anchor 0.5 --profile ml4t --variant v8b --iterations 60 --seed 42`.
**Nicht** im Befehl explizit geführt (daher §1-Code-Defaults, keine Doku-Aussage):
`--cert-leverages` (Default `22,30,60,80`; Cert-Verteilung je Doku `[0,0,0,N]` belegt
4 Slots mit allen Trades auf 80x), `--dd-penalty 0.10`, `--ko-penalty 0.05`,
`--ko-event-penalty 0.5`, `--high-lev-ko-penalty 0.05`.

**1Hour**

| Anker | Val-Netto-Return (Mittel) | Netto-PnL | MaxDD (Mittel) | Win-Rate | Trades | KO | Gebühren (Gross; Fee/Gross) |
|---|---:|---:|---:|---:|---:|---:|---|
| `v8b_bc5k` (5k) | +0.33 % | 229.88 $ | 4.20 % | 35.00 % | 40 | 18 / 45.00 % | 620.00 $ (849.88 $; 0.7295) |
| `v8b_ml4t` (20k) | +2.83 % | 1982.55 $ | 3.86 % | 47.17 % | 53 | 15 / 28.30 % | 910.00 $ (2892.55 $; 0.3146) |

**15Min**

| Anker | Val-Netto-Return (Mittel) | Netto-PnL | MaxDD (Mittel) | Win-Rate | Trades | KO | Gebühren (Gross; Fee/Gross) |
|---|---:|---:|---:|---:|---:|---:|---|
| `v8b_bc5k` (5k) | −0.72 % | −505.24 $ | 2.71 % | 38.24 % | 34 | 6 / 17.65 % | 620.00 $ (114.76 $; 5.4027) |
| `v8b_ml4t` (20k) | −0.98 % | −685.52 $ | 3.74 % | 48.00 % | 50 | 12 / 24.00 % | 880.00 $ (194.48 $; 4.5248) |

Exit-Gründe/Cert-Verteilung je Doku (Kurzform; vollständig in den Doku-Dateien):
1Hour/5k: `knockout 18, be_stop 6, close 7, mid_target 6, eod 3`, Cert `[0,0,0,40]`;
1Hour/20k: `knockout 15, be_stop 7, mid_target 13, eod 6, close 12`, Cert `[0,0,0,53]`;
15Min/5k: `knockout 6, close 12, eod 6, be_stop 6, mid_target 4`, Cert `[0,0,0,34]`;
15Min/20k: `be_stop 12, mid_target 7, eod 4, knockout 12, close 15`, Cert `[0,0,0,50]`.

**T3-Urteil:** Alle 4 Doku-Anker vorhanden ⇒ kein STOP-Vor-S1 nach T3. Die fehlenden
Anker-Checkpoints (§6 oben) bleiben eine ausgewiesene Lücke für den PM-Entscheid.

## 7. Dateninventur (P0, verifizierte echte Pfade)

Pfade relativ zum Projektroot (`/content/prepareTraining`). Achtung: Die
`eval_3ways`-Daten liegen unter `runs/…` im **Projektroot**, nicht unter
`rl_trader/runs/…` (dorthin existiert kein Pfad; geprüft).

| Verzeichnis | CSVs | Bemerkung |
|---|---:|---|
| `raw_data/` | 27 | 9 Ticker × 3 TF (`<Ticker>_<TF>_tool.csv`) |
| `prepared_data/` | 27 | entsprechend |
| `runs/eval_3ways/_data/ml4t_tol2/` | 27 | A28-Datenbasis (ml4t, tol2) |
| `runs/eval_3ways/_data/sma5_tol2/` | 27 | A28-Datenbasis (sma5, tol2) |
| `rl_trader/runs/eval_3ways/_data/ml4t_tol2/` | — | **existiert nicht** (nur Projektroot-`runs/` zählt) |
| `rl_trader/runs/eval_3ways/_data/sma5_tol2/` | — | **existiert nicht** |

[Known gap: §1.3] `--trade-penalty` ist im KO-Pfad ein stiller No-Op → kein
`trade_penalty`-OFAT in S3; `--mid-target-exit` nur protokollierend (trotzdem in R0
geführt); Stake-OFAT bündelt Ökonomie + Reward-Skala (`--reward-scale-usd 100`);
`--high-lev-ko-penalty` wirkt nur ab Hebel ≥ 60. Diese Grenzen gehören in den Bericht.

## 8. P2-Smoke (einziger Lauf in P0–P2)

```
python3 rl_trader/train_rl.py --run-name a32_smokeP2_ml4t_1h --profile ml4t \
  --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit \
  --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 \
  --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 \
  --bc-samples 512 --bc-epochs 2 --bc-anchor 0.5 --variant v8b \
  --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 \
  --high-lev-ko-penalty 0.05 --iterations 3 --seed 42
python3 rl_trader/eval_rl.py --run-name a32_smokeP2_ml4t_1h --splits val
```

## 9. Abgrenzung/Konflikte (§6), Berichtsplan

- A26/A31 ändern ggf. `env`/`train`/`eval`: Serienstart erst bei ruhendem Code;
  Drift gegen §5-Hashes = Stopp/PM. A30 parallel konfliktfrei (nur CPU sequenzieren).
  A32 schreibt nichts in den A29-Baum.
- Bericht (P1-Generator/P8): `reports/a32_report.md` + `reports/a32_sweep.png` (300 DPI)
  in diesem Baum; MD-Abschnitte 1–10 + Anhang und PNG-Panels A–G fix nach §5 der Aufgabe.
  Fehlende Läufe = Platzhalter `missing: <run>`; A28-Anker extern markiert;
  keine Profitabilitätsbehauptung; `trade_penalty`-Lücke ausweisen.

---
*Ende der Vorregistrierung (P0). Änderungen an dieser Matrix sind ab hier nur per
neuer, datierter Registry-Version mit PM-Freigabe zulässig.*
