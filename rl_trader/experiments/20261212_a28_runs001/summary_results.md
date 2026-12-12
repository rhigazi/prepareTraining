# A28 — Sweep Stufe 1 (Zweiphasen-Plan): Ergebnisse

Ausgeführt am 2026-12-12, strikt sequenziell (2 CPU-Kerne, kein Parallel-Training),
nur historische Simulation, keine Live-Orders. Grundlage:
`sweep_registry.md` in diesem Verzeichnis (inkl. Abschnitt „Änderung vor dem
ersten Lauf“) — unverändert. Auswahl ausschließlich über Validation-Netto-Return
(Tie-Break: niedrigerer Val-MaxDD, dann weniger KOs). Test/OOT wurden im
Screening weder erzeugt noch gesichtet; finale Test/OOT-Evaluation nur für die
Gewinner je Zeiteinheit, ohne Rückkopplung in die Auswahl.

**Gesamtbefund vorab:** Alle 48 Sweep-Läufe (Phase A 16, Phase B 20,
Bestätigung 12) enden in der deterministischen (greedy) Validation-Evaluation
mit **0 Trades, Return 0,00 %, MaxDD 0,00 %, 0 KOs, 0 $ Gebühren** — die
gelernte Policy wählt durchgehend die Flat-Aktion. Es gibt daher **keinen**
profitablen oder sonst unterscheidbaren Kandidaten; die formalen
„Gewinner“ werden über einen dokumentierten deterministischen Fallback
(Registry-Reihenfolge) bestimmt. **Keine Profitabilitätsbehauptung.**

## 1. Datenzählung (vor dem ersten Lauf geprüft)

| Verzeichnis | Erwartet | Gefunden |
|---|---|---|
| `runs/eval_3ways/_data/ml4t_tol2/` | 27 CSVs | **27** |
| `runs/eval_3ways/_data/sma5_tol2/` | 27 CSVs | **27** |
| `prepared_data/` (baseline) | 27 CSVs | **27** |
| `raw_data/` | 27 CSVs | **27** |

Alle vier Profile (`baseline`, `ml4t`, `sma_auto`, `all_3`) konnten gestartet
werden; kein Profil musste wegen fehlender Daten blockiert werden.

## 2. Smoke-Test und Screening-Iterationen

- Smoke: cfg `base`, Profil `baseline`, `1Hour`, `--iterations 5`, Seed 42,
  Run `a28s_smoke_1h` (Doku: `exp_a28s_smoke_1h.md`).
- Training 5 Iterationen: 10,8 s (Log) / 16 s Wandzeit; Eval `--splits val`
  6,2 s (Log) / 14 s Wandzeit.
- Hochrechnung 60 Iterationen ≈ 70–90 s ≪ 15 min → **Screening-Iterationen
  = 60** für alle Screening-Läufe (kein Wechsel auf 40; Regel der Registry
  eingehalten).
- Smoke-Val (nur zur Plausibilität, keine Auswahl): Return −2,90 %,
  Net −2029 $, MaxDD 13,10 %, 94 Trades, 54 KOs (57,4 %) — die nicht
  konvergierte Policy handelt noch; nach 60 Iterationen nicht mehr (s. u.).
- Gemessene Laufzeiten real: Screening-Training je Lauf ≈ 69–95 s,
  Confirmation-Training (150 Iter.) ≈ 173–318 s, Eval je Lauf ≈ 11–24 s.

## 3. Gemeinsame Basis aller Läufe

```
python3 rl_trader/train_rl.py --env ko --mid-mode v6 --mr-only --mid-target-exit \
  --trade-fee 10 --position-size 200 --oot-tickers AAPL,AMZN \
  --train-frac 0.70 --val-frac 0.15 --profile <PROFIL> --timeframes <TF> \
  --run-name <RUN> --iterations <ITER> --seed <SEED> <CFG-EXTRA>
python3 rl_trader/eval_rl.py --run-name <RUN> --splits val
```

Niemals `--allow-run-overwrite` verwendet; nichts Bestehendes gelöscht oder
überschrieben; bestehende Module unter `rl_trader/` unverändert.
Run-Namen: `a28s_<cfg>_<prof>_<tf>` (prof: `base`/`ml4t`/`sma`/`all3`;
tf: `1h`/`15m`), Bestätigung mit `_conf42`/`_conf7`. Je Lauf eine Doku-Datei
`exp_<run>.md` in diesem Verzeichnis (49 Dokumente inkl. Smoke).

## 4. Phase A — Profil-Screening (cfg `base`/`v8b` × 4 Profile, Seed 42, 60 Iter.)

### 1Hour

| Profil | cfg | Val-Netto-Return | Val-Netto-PnL | Val-MaxDD | Trades | KOs | Gebühren |
|---|---|---|---|---|---|---|---|
| baseline | base | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| baseline | v8b | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| ml4t | base | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| ml4t | v8b | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| sma_auto | base | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| sma_auto | v8b | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| all_3 | base | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |
| all_3 | v8b | 0,00 % | 0 $ | 0,00 % | 0 | 0 | 0 $ |

### 15Min

Identische Tabelle: alle 8 Läufe Val-Netto-Return 0,00 %, MaxDD 0,00 %,
0 Trades, 0 KOs, 0 $ Gebühren.

**Bestes Profil je Zeiteinheit:** vollständiger Tie über alle Profile
(Return, MaxDD und KOs exakt gleich). Die vorregistrierte Tie-Break-Kette
ist erschöpft. **Dokumentierter deterministischer Fallback:** Profil gemäß
Registry-Reihenfolge, also **`baseline`** für Phase B in beiden
Zeiteinheiten. (Abweichung nur in der Auflösung eines nicht vorregistrierten
Rest-Ties; keine Test/OOT-Information verwendet.)

## 5. Phase B — Parameter-Screening auf Profil `baseline` (12 Kandidaten, Seed 42, 60 Iter.)

Hinweis: `base`/`v8b` stammen aus Phase A (gleiche Parameter, nicht neu
trainiert); die übrigen 10 Kandidaten wurden neu gefahren.

### Rangfolge 1Hour (alle gleichauf, Rang 1)

| Rang (Tie) | cfg | Val-Netto-Return | Val-MaxDD | KOs | Trades |
|---|---|---|---|---|---|
| 1 = | base | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v7a | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v7b | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_lr1e4 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_lr6e4 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_gamma95 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_ent003 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_cap60 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_be05 | 0,00 % | 0,00 % | 0 | 0 |
| 1 = | v8b_be08 | 0,00 % | 0,00 % | 0 | 0 |

### Rangfolge 15Min

Identisch: alle 12 Kandidaten 0,00 % / MaxDD 0,00 % / 0 KOs / 0 Trades.

## 6. Bestätigung (Top 3, 150 Iterationen, Seeds 42 und 7)

Top-3-Auswahl bei vollständigem Tie: deterministischer Fallback
Registry-Reihenfolge → `base`, `v7a`, `v7b` (je Zeiteinheit).

| TF | cfg | Seed 42: Val-Return | Seed 7: Val-Return | Mittelwert | max. Val-MaxDD | KOs |
|---|---|---|---|---|---|---|
| 1Hour | base | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |
| 1Hour | v7a | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |
| 1Hour | v7b | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |
| 15Min | base | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |
| 15Min | v7a | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |
| 15Min | v7b | 0,00 % | 0,00 % | 0,00 % | 0,00 % | 0 |

Alle 12 Confirm-Läufe: 0 Trades in der Val-Evaluation.

## 7. Gewinner je Zeiteinheit und finale Auswertung (Test/OOT)

Gewinnerregel: höchster Mittelwert Val-Netto über beide Confirm-Seeds;
Tie-Break niedrigerer max. Val-MaxDD — erneut vollständiger Tie →
Fallback Registry-Reihenfolge: **`base`** (Profil `baseline`) in beiden
Zeiteinheiten. Finale Evaluation auf dem Confirm-Checkpoint Seed 42 mit
`--splits test,oot` in separates `--out-dir …/eval_final` (kein Overwrite,
kein `--allow-run-overwrite`; keine Rückkopplung in die Auswahl):

| TF | Gewinner-Run | Split | Return | MaxDD | Trades | KOs | Fees | Net |
|---|---|---|---|---|---|---|---|---|
| 1Hour | `a28s_base_base_1h_conf42` | Test (7 Serien) | +0,00 % | 0,00 % | 0 | 0 | 0 $ | 0 $ |
| 1Hour | `a28s_base_base_1h_conf42` | OOT (2 Serien) | +0,00 % | 0,00 % | 0 | 0 | 0 $ | 0 $ |
| 15Min | `a28s_base_base_15m_conf42` | Test (7 Serien) | +0,00 % | 0,00 % | 0 | 0 | 0 $ | 0 $ |

Pro Ticker (OOT, beide TF): AAPL +0,00 % / 0 Trades / Net 0 $;
AMZN +0,00 % / 0 Trades / Net 0 $. Train-Werte werden von der Pipeline in
diesem Eval-Modus nicht ausgewiesen (nur Val/Test/OOT); für die
Gewinner-Configs ist Val = 0,00 % (s. o.). Exit-Gründe/Haltedauer: keine
Trades, daher keine Exits.

## 8. 1Hour-vs-15Min-Vergleich und bestes Gesamt-Parameter-Set

- 1Hour und 15Min sind im Screening **identisch flach** (alle Läufe 0 Trades).
  Ein Zeitvor- oder Zeitnachteil ist aus diesen Läufen nicht ableitbar.
- Bestes Parameter-Set nach Val: **keines unterscheidbar**. Formaler
  Gewinner per Fallback: cfg `base`, Profil `baseline`, in beiden TF —
  das ist eine Flat-/No-Trade-Policy mit Return 0, **kein** profitables
  Set und keine Empfehlung. Der schlechteste Kandidat (alle gleich) steht
  in den Phase-B-Tabellen.

## 9. Kontextnotiz zu den ZIP-Referenzruns (nicht direkt vergleichbar)

Die Referenz-Checkpoints `rl_trader/runs/v7*`/`v8*` (nur Profil `ml4t`,
nur `1Hour`, OOT = AAPL, 100 Iterationen) handeln in ihrer Evaluation
(z. B. `v8b_v6mid_1h`: Val +1,69 % / 66 Trades; `v7b_v6mid_1h`: Val
+2,20 % / 62 Trades) und sind mit diesem Sweep **nicht direkt
vergleichbar** (anderes OOT-Set, andere Iterationszahl/Seeds). Ein
abgeleiteter, rein diagnostischer Befund aus dem Config-Vergleich der
`train_meta.json` (keine Auswahlentscheidung): Die effektive Config der
Referenzruns enthält einen **BC-Warmstart** (`bc_samples=20000`,
`bc_anchor=0.5`, `bc_epochs=8`); der aktuelle Code-Default ist
`bc_samples=0` und die vorregistrierte Sweep-Basis enthält keine
BC-Flags. Ohne BC-Warmstart kollabiert die greedy Policy in diesem Sweep
in allen Läufen auf Flat. Ob ein BC-Warmstart (oder eine andere
vorregistrierte Änderung wie weniger Iterationen/ein anderer Reward)
das Verhalten ändert, wäre eine **neue** Hypothese und dürfte nur in
einem neuen, vorab registrierten Sweep geprüft werden — hier wurde
nichts nachträglich geändert.

## 10. Beobachtungen, Unsicherheiten, Fehlschläge

- **Flat-Kollaps im greedy Eval:** Im stochastischen Training handeln die
  Episoden zu Iterationsende noch (Trainingslogs zeigen je nach Run
  trades≈7–70 in der letzten Iteration, teils 0 in Alternate-Iterationen);
  die deterministische Eval-Policy wählt dagegen stets Flat. Die
  berichteten Val/Test/OOT-Metriken beschreiben diese greedy Policy.
- Schon der Smoke-Lauf (5 Iter.) handelte greedy (94 Trades, −2,90 %);
  bei 60 und 150 Iterationen ist das Bild einheitlich flat. Ein non-flat
  Fenster kurzer Trainingsdauer existiert offenbar, ist aber nicht der
  vorregistrierte Screening-Punkt und wurde nicht optimiert.
- **Keine Crashes:** alle 48 Sweep-Läufe plus Smoke erfolgreich trainiert
  und evaluiert; kein Wiederholungsversuch nötig; keine Parameteränderung.
- **Abweichungen/Klärungen (nur Tie-Auflösung):** (1) Profilwahl Phase B,
  (2) Top-3-Bestätigungsmenge, (3) Gewinnerbestimmung — jeweils
  vollständiger Tie in der vorregistrierten Metrik-Kette; Auflösung
  deterministisch in Registry-Reihenfolge, ohne Test/OOT-Sicht.
  Finale Eval über separates `--out-dir` statt Overwrite.
- **Unsicherheiten:** Aussagen gelten nur für diese Pipeline-Defaults
  (u. a. kein BC), die Splits 70/15/15, OOT AAPL+AMZN, Fee 10 $, Stake
  200 $ und Seeds 42/7. Ob Flat-Kollaps vom BC-Fehlens, von Reward/
  Aktionsraum oder von der Datenlage getrieben wird, ist mit diesen
  Läufen nicht trennbar.
- **Offene nächste Schritte (Vorschlag, neue Vorregistrierung nötig):**
  BC-Warmstart als eigener Kandidat; alternativ kürzere Screening-
  Iterationen mit vorab definierter Begründung; oder stochastische
  Eval-Policy als Metrik — jeweils vor dem ersten Lauf zu fixieren.

## 11. Artefakte

- Runs: `rl_trader/runs/a28s_*` (49 Verzeichnisse inkl. Smoke; je mit
  `checkpoint.pt`, `train_meta.json`, `eval/`; Gewinner-Conf42 zusätzlich
  `eval_final/` mit Test/OOT).
- Dokumente: `rl_trader/experiments/20261212_a28_runs001/exp_a28s_*.md`
  (49 Dateien) + diese `summary_results.md`; Registry unverändert.
- Nichts unter `wissen/` geändert, nichts committet (durch PM zu steuern).
