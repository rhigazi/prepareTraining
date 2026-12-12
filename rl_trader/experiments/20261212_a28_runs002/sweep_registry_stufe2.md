# A28 — Vorregistrierter Sweep Stufe 2 (mit BC-Warmstart)

Festgelegt am 2026-12-12 vor Einsicht in irgendein Stufe-2-Ergebnis.
Grundlage ist der Befund aus Stufe 1 (`../20261212_a28_runs001/summary_results.md`):
**alle 48 Läufe ohne BC-Warmstart endeten greedy-flat (0 Trades)** — kein
Kandidat war unterscheidbar, die „Gewinner“ waren Fallback-Artefakte.
Ursachenprüfung per `train_meta.json`-Diff (Referenz `v8b_v6mid_1h` vs.
`a28s_v8b_ml4t_1h`): die Referenz-Runs nutzten `--bc-samples 20000
--bc-epochs 8 --bc-anchor 0.5`; Stufe 1 den Default `bc_samples=0`. Alle
übrigen Config-Werte waren gleich. Stufe 2 ist damit eine neue, vorab
fixierte Hypothese („BC-Warmstart wie in den Referenz-Runs“), keine
nachträgliche Erweiterung von Stufe 1. Auswahl weiterhin **nur** über
Validation; keine Test/OOT-Sichtung vor der finalen Auswertung.

## Gemeinsame Basis (alle Stufe-2-Läufe)

Wie Stufe-1-Registry, plus BC-Warmstart mit den Referenz-Werten:

```
--env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 \
--position-size 200 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 \
--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5
```

Seed 42 im Screening, Screening `--iterations 60`, Bestätigung 150 mit
Seeds 42+7. Run-Namen `a28t_<cfg>_<prof>_<tf>` (Confirm `_conf42`/`_conf7`),
niemals `--allow-run-overwrite`, sequenziell, eine Eval `--splits val` je Lauf.

## Ablauf (endlich, vorregistriert)

1. **Phase A2 (Profil-Screening) je Zeiteinheit (1Hour, dann 15Min):**
   cfg `base` und `v8b` × Profile `baseline`, `ml4t`, `sma_auto`, `all_3`
   = 8 Läufe/Zeiteinheit (16 gesamt).
   **Stop-Regel:** Sind alle 16 Phase-A2-Läufe erneut bei 0 Trades/0 %
   Val-Return, wird NICHT in Phase B2 expandiert. Stattdessen Abbruch mit
   dokumentierter Diagnose (BC-Datensatzgrößen aus den Logs, Vergleich mit
   den Referenz-Metadaten) und Rückmeldung an den PM.
2. **Phase B2 je Zeiteinheit:** bestes Profil = höchstes Phase-A2-Val-
   Netto-Return (Tie-Break: niedrigerer MaxDD, dann Registry-Reihenfolge
   `ml4t` vor `baseline` vor `sma_auto` vor `all_3` — ml4t ist das
   Referenz-Profil). Auf diesem Profil laufen die übrigen Kandidaten der
   Stufe-1-Registry (cfg `v7a`, `v7b`, `v8`, `v8b_lr1e4`, `v8b_lr6e4`,
   `v8b_gamma95`, `v8b_ent003`, `v8b_cap60`, `v8b_be05`, `v8b_be08`) plus
   zwei BC-Größenvarianten von `v8b` (`--bc-samples 5000`, `--bc-samples 50000`;
   cfg-IDs `v8b_bc5k`, `v8b_bc50k`). `base`/`v8b` aus Phase A2 werden
   wiederverwendet. Gesamt je Zeiteinheit: 14 Kandidaten.
3. **Bestätigung:** Top 3 je Zeiteinheit nach Val-Netto-Return →
   `--iterations 150`, Seeds 42+7. Gewinner = höchster Mittelwert
   Val-Netto-Return (Tie-Break: niedrigerer max. Val-MaxDD, dann weniger KOs).
4. **Finale Auswertung:** nur der Gewinner je Zeiteinheit (Seed-42-Confirm)
   zusätzlich `--splits test,oot` (separates `--out-dir eval_final`).
   Keine Rückkopplung in die Auswahl; keine Erweiterung nach Sichtung.

## Dokumentation

- Diese Datei unverändert lassen.
- Je Lauf `exp_a28t_<cfg>_<prof>_<tf>.md` (Confirm mit `_conf<seed>`) in
  diesem Verzeichnis: exakte Befehle, Parameter inkl. BC-Werte, Seed, Dauer,
  Val-Metriken, Beobachtung (insbesondere: steht die Policy? Trade-Zahl).
- `summary_results.md`: Phase-A2-Tabelle, Phase-B2-Rangfolgen je TF,
  Bestätigung, Gewinner inkl. finaler Test/OOT-Werte, 1Hour-vs-15Min- und
  Profilvergleich, ehrliche Unsicherheiten (auch wenn weiterhin flat).
