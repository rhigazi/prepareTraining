# A28 — Vorregistrierter Sweep Stufe 1 (baseline)

Festgelegt am 2026-12-12 **vor** Einsicht in irgendein Ergebnis dieses Sweeps
(Entscheidungslog `wissen/entscheidungen/log.md`, Eintrag „A28 — Laufpause
aufgehoben, Sweep Stufe 1 vorregistriert“). Nachträgliche Erweiterungen,
Streichungen oder Parameter-Zusätze nach Sichtung von Ergebnissen sind
ausgeschlossen. Abweichungen sind als solche zu dokumentieren.

## Gemeinsame Basis (alle Läufe)

- Pipeline: `rl_trader/train_rl.py` → `rl_trader/eval_rl.py` (bestehende Module
  werden nur lesend/verwendend genutzt, nicht verändert)
- `--env ko --mid-mode v6 --profile baseline --trade-fee 10 --position-size 200`
- `--oot-tickers AAPL,AMZN` (Wahl nur nach Datenverfügbarkeit; AMZN-Daten in
  `raw_data/` und `prepared_data/` vorhanden)
- `--seed 42`, `--train-frac 0.70 --val-frac 0.15` (Defaults, chronologisch)
- Zeiteinheiten getrennt: erst `1Hour`, danach `15Min` (identische Kandidatenmenge)
- Screening: `--iterations 60`. Nur wenn der Zeit-Smoke-Test (vor jeder
  Ergebnis-Sicht) eine Laufzeit > 15 min für 60 Iterationen ergibt:
  `--iterations 40` für alle Screening-Läufe. Die Wahl wird im Summary vermerkt.
- Profil-Gate: `ml4t_opt`/`sma_auto_opt`/`all_3` werden **nicht** gestartet —
  ihre Feature-CSVs (`runs/eval_3ways/_data/ml4t_tol2`, `.../sma5_tol2`) fehlen
  in diesem Container; die bestehende Env würde sonst neutrale Signale liefern.
- Run-Namen: `a28s_<cfg>_<tf>` unter `rl_trader/runs/` (z. B. `a28s_v8b_1h`);
  bestehende Runs werden nie überschrieben (`--allow-run-overwrite` verboten).

## Kandidatenmenge (12 je Zeiteinheit, endlich)

| # | cfg-ID | Parameter über Basis hinaus |
|---|--------|-----------------------------|
| 1 | `base` | — (v6_mid_base-Analog) |
| 2 | `v7a` | `--variant v7a` |
| 3 | `v7b` | `--variant v7b` |
| 4 | `v8b` | `--variant v8b` |
| 5 | `v8` | `--variant v8` |
| 6 | `v8b_lr1e4` | `--variant v8b --lr 0.0001` |
| 7 | `v8b_lr6e4` | `--variant v8b --lr 0.0006` |
| 8 | `v8b_gamma95` | `--variant v8b --gamma 0.95` |
| 9 | `v8b_ent003` | `--variant v8b --ent-coef 0.03` |
| 10 | `v8b_cap60` | `--variant v8b --cert-leverages 22,30,60` |
| 11 | `v8b_be05` | `--variant v8b --be-trigger-progress 0.5` |
| 12 | `v8b_be08` | `--variant v8b --be-trigger-progress 0.8` |

Explizite Flags gewinnen gegen Presets (bestehende CLI-Semantik).

## Auswahlregel (vorregistriert)

- Screening-Auswertung je Lauf: `eval_rl.py --splits val` (nur Validation).
- **Primärmetrik („höchster Output“): Validation-Netto-Return nach Gebühren.**
  Höchster Wert gewinnt. **Tie-Break** (Differenz < 0,1 Prozentpunkte):
  niedrigerer Val-MaxDD, danach weniger KOs.
- Test- und OOT-Metriken werden im Screening **nicht** erzeugt/gesichtet und
  fließen in keine Auswahl ein.
- Bestätigung je Zeiteinheit: Top 3 nach Screening → erneutes Training mit
  `--iterations 150`, Seeds 42 und 7. Gewinner = höchster Mittelwert des
  Val-Netto-Returns über beide Seeds; Tie-Break wie oben (max. MaxDD).
- Finale Auswertung: nur der Gewinner je Zeiteinheit wird zusätzlich auf
  `test` und `oot` evaluiert und im Abschlussbericht mit Train/Val/Test/OOT,
  MaxDD, Win-Rate, Trade-Anzahl, KO-Rate, Haltedauer, Exit-Gründen und
  Gebühren berichtet — ohne Rückkopplung in die Auswahl.
- Fehlgeschlagene Läufe (Crash) werden dokumentiert; maximal ein
  identischer Wiederholungsversuch, keine Parameteränderung.
- Eine positive Rendite ist keine Erwartung und kein Akzeptanzkriterium;
  auch der schlechteste Kandidat wird berichtet.

## Ausführung

- Sequenziell, ein Lauf zurzeit (2 CPU-Kerne; keine Parallel-Trainings).
- Je Kandidat eine Experiment-Datei `exp_a28s_<cfg>_<tf>.md` in diesem
  Verzeichnis: exakter Befehl, Dauer, Seed, Val-Metriken, Beobachtung.
- Abschluss: `summary_results.md` mit Rangfolge je Zeiteinheit,
  Bestätigungsstufe und finaler Gewinner-Auswertung (inkl. 1Hour-vs-15Min-Vergleich).

---

## Änderung vor dem ersten Lauf (2026-12-12, vor Einsicht in Ergebnisse)

Der erste `experimenter`-Start ist ohne jeden Lauf am nicht verfügbaren
Agenten-Modell gescheitert; es wurden keine Ergebnisse gesehen. Auf
ausdrückliche Anweisung der Projektleitung („hole dir, was du brauchst“)
wurden die fehlenden Daten aus `prepareTraining_all_20261129_0729.zip`
wiederhergestellt: `runs/eval_3ways/_data/ml4t_tol2/` und
`runs/eval_3ways/_data/sma5_tol2/` (je 27 CSVs). Verifiziert am 2026-12-12:
`ml4t` 18/18, `sma_auto` 11/11, `baseline` 16/16 Modell-Features in den
CSV-Headern vorhanden. Das Profil-Gate ist damit für alle vier Profile
geöffnet. Zusätzlich zwei Präzisierungen vor dem ersten Lauf:

1. **Basis-Flags:** `--mr-only --mid-target-exit` gehören zur bewährten
   V6-Basis (so in `train_meta.json` der ZIP-Runs `v7a/v7b/v8b_v6mid_1h`
   belegt) und werden in die gemeinsame Basis aufgenommen.
2. **Zweiphasiger Ablauf** (ersetzt die Profil-Beschränkung oben):
   - *Phase A (Profil-Screening), je Zeiteinheit:* cfg `base` und `v8b` ×
     Profile `baseline`, `ml4t`, `sma_auto`, `all_3` = 8 Läufe (16 gesamt),
     Screening-Iterationen wie oben, Seed 42, Auswahl nur per Val.
   - *Phase B (Parameter-Screening):* je Zeiteinheit das Profil mit dem
     höchsten Phase-A-Val-Netto-Return (Tie-Break: niedrigerer MaxDD) trägt
     die volle 12er-Kandidatenmenge; `base`/`v8b` daraus sind die
     Phase-A-Läufe (gleiche Parameter/Seeds, keine Wiederholung nötig).
   - Bestätigung und finale Auswertung wie oben, auf dem jeweiligen
     Phase-B-Profil. Run-Namen: `a28s_<cfg>_<prof>_<tf>`
     (prof ∈ `base|ml4t|sma|all3`, tf ∈ `1h|15m`).

Alle übrigen Regeln (Auswahl nur über Validation, Tie-Breaks,
kein `--allow-run-overwrite`, keine Test/OOT-Sichtung vor der finalen
Auswertung, keine Erweiterung nach Ergebnis-Sicht) bleiben unverändert.
