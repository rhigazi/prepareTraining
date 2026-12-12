# A28 Paket 2 — Profile, Splits und Holdout

Dieses Verzeichnis enthält ausschließlich isolierte Paket-2-Code-, Metadaten-
und Unit-Testdateien. Es importiert keine Paket-1-Hilfen und ändert keine
gemeinsamen `rl_trader/`-Module.

## Profile und Pflichtfeatures

`profile_schema_snapshot.json` ist ein statischer, hashbelegter Ausschnitt der
`feature_list`-Angaben aus den drei vorhandenen `model_config.json`-Schemas:

- `ml4t_opt` → `ml4t` (18 Pflichtfeatures)
- `baseline_opt` → `baseline` (16 Pflichtfeatures)
- `sma_auto_opt` → `sma_auto` (11 Pflichtfeatures)
- `all_3` → alle drei kanonischen Profile; fehlende Quelle oder Featureliste
  eines Bestandteils macht die Kombination ungültig.

Die Quellen werden nicht zur Laufzeit nachgeladen. `validate_profile_features`
und `validate_profile_frames` lehnen fehlende Pflichtfeatures bzw. Quellen mit
`ProfileDataError` ab; es gibt keinen Neutral-Signal-Fallback.

## Coverage- und Verfügbarkeitsmetadaten

`inventory_metadata.json` hält die neun in Paket 0 inventarisierten Ticker und
die für A28 vorgesehenen Zeiteinheiten `1Hour`/`15Min` fest. Die Coverage-Matrix
führt alle vier Config-Profile (`ml4t_opt`, `baseline_opt`, `sma_auto_opt`,
`all_3`); `all_3` wird ausschließlich aus der vollständigen Abdeckung der drei
Einzelprofile abgeleitet. Die Matrix kann nur aus expliziten Coverage-Einträgen
aufgebaut werden; alle nicht angegebenen Kombinationen bleiben `false`
(= nicht als verfügbar bestätigt). Das bedeutet nicht, dass reale Daten fehlen.

Das Profil-/Feature-Gate bleibt offen: `ml4t_opt`, `sma_auto_opt` und `all_3`
sind ausdrücklich `open_unverified`. Auch `baseline_opt` ist hier nicht als
vollständig verifiziert markiert. Es wurden für diese Implementierung keine
CSV-Dateien gelesen oder verarbeitet und keine Features generiert.

## Splits und OOT-Regel

`split_timeline` verlangt streng aufsteigende, eindeutige Zeitpunkte und gibt
zusammenhängende halboffene Indexbereiche zurück. Standard sind 70/15/15;
Train/Val/Test sind disjunkt und chronologisch geordnet. Holdout-Ticker erhalten
stattdessen ausschließlich eine OOT-Zuordnung und werden nicht in die
Trainings-Ticker aufgenommen.

`select_oot_tickers` akzeptiert ausschließlich Coverage-Metadaten. Es verlangt
vollständige Abdeckung für AAPL und wählt AMZN, wenn AMZN dieselben Profile und
Zeiteinheiten vollständig abdeckt; andernfalls den alphabetisch ersten
vollständig abgedeckten Nicht-AAPL-Ticker. Es gibt keinen Performance-, PnL-
oder Metrik-Eingang.

`build_manifest` stellt Profilabhängigkeiten, Coverage-Matrix,
Split-Metadaten und Holdout-Begründung als JSON-kompatible Datenstrukturen
bereit.

## Kausale States und Generator-Adapter

`build_causal_state` verwendet für jeden Index nur den aktuellen und frühere
Bars. `existing_feature_generators` bindet bei expliziter Verwendung nur die
in-memory APIs `annotate_extremes.compute_features`,
`ml4t_features.compute_features` und `prepare_sma5_data.compute_features`.
`generate_profile_artifacts` prüft das Ziel vor Generatoraufrufen und legt
Artefakte ausschließlich in einem neuen `generated/<target_id>`-Verzeichnis
innerhalb dieses Pakets an. Verzeichnisse und Dateien werden exklusiv erstellt;
vorhandene Ziele werden abgelehnt und nie gelöscht/überschrieben.

`run_eval_3ways.py` und `production_common.prepare_profile_data()` werden nicht
verwendet. Die letztere API hat destruktive Zielsemantik. Ein realer
Generierungsaufruf ist in dieser Pause nicht erfolgt; ein künftiger Aufrufer
muss reale Eingaben und eine ausdrückliche Freigabe außerhalb dieses Pakets
separat sicherstellen.

## Isolierter Test

Aus dem Repository-Root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s rl_trader/experiments/20261212_a28_p2_data001/tests \
  -p 'test_*.py' -v
```

Tests nutzen synthetische Fixtures und temporäre Verzeichnisse. Es werden keine
Trainings-, Evaluations-, Benchmark-, Sweep-, Simulations- oder Experimentläufe
gestartet.
