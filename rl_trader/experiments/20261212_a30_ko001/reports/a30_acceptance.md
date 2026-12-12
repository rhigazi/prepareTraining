# A30 — Abnahmeprotokoll Paket P7 (unabhängige Nachrechnung)

- **Datum:** 2026-12-12
- **Rolle:** `tester` für Aufgabe A30 (KO-Dauer je Hebel), ausschließlich Paket P7 (Abnahme/Nachrechnung)
- **Geändert durch den Tester:** kein Code aus P1–P6, keine Ergebnisartefakte, kein Commit. Neu erstellt wurden nur dieses Protokoll sowie das wegwerfbare Prüfskript `/tmp/opencode/a30_p7_check.py` mit Ausgabe `/tmp/opencode/a30_p7_check_output.json` (beide außerhalb der Ergebnisartefakte). Befunde gehen an den PM; korrigiert wurde nichts.
- **Prüfskript-Logik (unabhängig):** Eigene Implementierung ohne Imports aus P1–P6 (insbesondere kein Aufruf der P2-Messfunktion). Messung per `argmax` auf der Maske `(low <= barrier)` bzw. `(high >= barrier)` ab Einstieg, Summenprobe per eigener pandas-Zählung, Report-Abgleich per eigenem Markdown-Parser.
- **Wichtiger Vorbehalt — Paralleländerung während der Prüfung:** Während dieser Prüfung wurden `make_a30_report.py`, `tests/test_a30_report.py`, `reports/a30_ko_report.md` und die Figuren durch eine parallele Aktivität mehrfach geändert (Zeitstempel/Hashes je Prüfpunkt unten). Alle Urteile gelten für die je Punkt genannten Hashes/Zeitpunkte; der finale Prüflauf (Punkt 4) und der finale Testlauf (Punkt 7) liefen bei stabilen Hashes. Details als offener Befund B1.

## SHA-256 der Ergebnisartefakte (Stand der Prüfung)

| Datei | SHA-256 |
|---|---|
| `results/a30_per_entry.csv` | `0bfa435801f3d64781008bbae68360c2ad47d01d3ccd20c643d455ba6f544c49` |
| `results/a30_summary_primary.csv` | `19a9d80207ceef1ad77dcf51ea7d05c76d5f690c7fb07dc9f89de544cd7c51de` |
| `results/a30_summary_by_ticker.csv` | `4af73fbf163bfd4e9600f5acd643b57e121b36d903db0b05e3959e562118e04b` |
| `results/a30_summary_pooled_bars.csv` | `24d489eb637190c024289539778a2835e7a823835629b8527c10b123a4b25cfc` |
| `results/a30_survival_primary.csv` | `52c98eef139119afbf0f286ce5f7cc6a4e2ca70bdb2ab5473158b91e121a73fd` |
| `results/a30_survival_by_ticker_horizons.csv` | `6e8ece154d0b91ea022d7c70044b132705cc9c5399d22f1088d9bbbbafb071a5` |
| `data_manifest.json` | `f375e1e8533308645f2eb46dcca48842a703fe429c2dd6e3a91a36c95882048a` |

Zeilen (`wc -l`, inkl. Kopfzeile): `a30_per_entry.csv` 432.001, `a30_summary_primary.csv` 25, `a30_summary_by_ticker.csv` 217, `a30_summary_pooled_bars.csv` 9, `a30_survival_primary.csv` 46.945, `a30_survival_by_ticker_horizons.csv` 217.

## Punkt 1 — Inventur (T30.30)

- **Soll:** `raw_data/` (Projekt-Root `/content/prepareTraining/raw_data/`) enthält exakt 27 Dateien (9×3), je 2.000 Datenzeilen, SHA-256 deckungsgleich zu `data_manifest.json`, Zeitstempel strikt aufsteigend, 0 NaT/Duplikate.
- **Ist:** 27 Dateien gefunden (AAPL, AMZN, DIA, GOOG, JNJ, JPM, MSFT, NVDA, V × `5Min`/`15Min`/`1Hour`, jeweils `<Ticker>_<Zeitrahmen>_tool.csv`), keine fehlende, keine zusätzliche Datei. **Alle 27 Dateien vollständig geprüft** (keine Stichprobe): je 2.000 Datenzeilen (`len(df)`), NaT gesamt 0, Duplikate auf `t` gesamt 0, Zeitstempel je Datei strikt aufsteigend (`diff > 0` für alle Zeilen), `o/h/l` je Datei endlich und > 0, SHA-256 je Datei identisch zum Manifest, erster/letzter Zeitstempel je Datei identisch zum Manifest, Manifest-Zähler `rows_dropped_nat = 0` und `rows_dropped_duplicate_t = 0` je Datei; Manifest-Summen `n_files = 27`, `total_rows_raw = 54000`, `total_n_bars = 54000`, Drops gesamt 0. Beleg: Prüflauf-Ausgabe `n_csv_files_raw_dir = 27`, Probleme `[]`, NaT gesamt `0`, Duplikate gesamt `0`, `all_sha_match = True` (`/tmp/opencode/a30_p7_check_output.json`, Details je Datei inkl. Hashes).
- **Urteil Punkt 1: BESTANDEN**

## Punkt 2 — Unabhängige Mess-Stichprobe

- **Soll:** Mindestens 1 komplette Realdatei mit eigener vektorisierter Logik für alle Einträge × 8 Kombinationen gegen `results/a30_per_entry.csv` nachrechnen (`bars_to_ko`, KO ja/nein, erste bruchende Kerze exakt); zusätzlich Stichprobe auf einer zweiten Datei.
- **Ist (Datei 1, vollständig):** `raw_data/AAPL_5Min_tool.csv`, alle 2.000 Einträge × 8 = **16.000** Kombinationen, eigene Logik (Barriere `entry*(1-1/Hebel)` long / `entry*(1+1/Hebel)` short, `argmax` auf Bruchmaske ab Eintritt). Abgleich gegen die auf `AAPL`/`5Min` gefilterten 16.000 Zeilen von `a30_per_entry.csv`: `ko`, `ko_idx` und `bars_to_ko` je Kombination **exakt übereinstimmend, 0 Abweichungen**, 0 fehlende Zeilen. Zusätzlich geprüfte Barrierepreise: max. absolute Differenz 5,68e-14 (reine Float-Darstellung). Beleg: `n_expected = 16000`, `n_per_entry_rows = 16000`, `n_deviations = 0`.
- **Ist (Datei 2, Stichprobe):** `raw_data/NVDA_1Hour_tool.csv`, Einträge **0, 1, 999, 1999** × 8 = **32** Kombinationen, gleiche eigene Logik gegen `a30_per_entry.csv` (`NVDA`/`1Hour`): **0 Abweichungen**, max. Barriere-Differenz 2,84e-14.
- **Urteil Punkt 2: BESTANDEN** (Abweichungen: keine)

## Punkt 3 — Summenprobe (T30.31)

- **Soll:** Aus `a30_per_entry.csv` neu aggregieren: je Primärgruppe (24) `n_einstiege`/`n_ko`/`n_censored` exakt und Anteile ≤1/5/20/60 innerhalb 1e-12 gegen `a30_summary_primary.csv`; Primär = Summe der Tickerwerte aus `a30_summary_by_ticker.csv`; Gesamtzeilen = 54.000×8.
- **Ist:** Eigene Zählung über alle 432.000 Zeilen von `a30_per_entry.csv` (Gruppierung `leverage × timeframe × direction`): 24 Gruppen; Zähler je Gruppe exakt gleich zur Primary-CSV (0 Probleme); Anteile je Gruppe neu berechnet als `#{ko und bars_to_ko <= Schwelle} / n_einstiege`, maximale absolute Differenz zur CSV 9,02e-17 (≤ 1e-12). Summe der Tickerwerte (`n_einstiege`/`n_ko`/`n_censored` je Schlüssel aus der By-Ticker-CSV, 216 Zeilen) je Primärgruppe exakt gleich der Primary-CSV (0 Probleme). Gesamtzeilen: 432.000 = 54.000×8 (`len(per_entry)` und Manifest-`total_n_bars = 54000`). Beleg: `problems_vs_primary = []`, `problems_ticker_sum = []`, `max_share_diff = 9,02e-17`.
- **Urteil Punkt 3: BESTANDEN**

## Punkt 4 — Report-Zahlen und „keine Zahl ohne Nenner"

- **Soll:** Mindestens 6 Zahlen aus `reports/a30_ko_report.md` (darunter 50x/`1Hour`/Short 17.116/18.000, Median 28 Kerzen; `5Min`/Long 20x vs. 50x) direkt aus den Summary-CSVs nachlesen; Kerntabellen müssen `n_einstiege`/`n_ko` führen.
- **Ist (finaler, stabiler Snapshot):** Report SHA-256 `6a94cbcc3af0b92e0bb642ea375e69f7e5d3cfa8db5e265df2a49ffd4fc63ad3`, 298 Zeilen (`wc -l`), geprüft 2026-12-12T14:33:07Z–14:33:26Z bei vor/nach gleichem Hash. 8 Stichproben-Zahlen, alle CSV-gleich und im Report vorhanden:
  - Hebel 50, `1Hour`, Short: `n_einstiege = 18000`, `n_ko = 17116`, `bars_to_ko_median = 28.0` (Report-Tabellenzeile und Text „17.116 zum KO", Median 28 Kerzen).
  - Hebel 20, `5Min`, Long: `n_einstiege = 18000`, `n_ko = 7336`, Median `508.0`.
  - Hebel 50, `5Min`, Long: `n_einstiege = 18000`, `n_ko = 10991`, Median `173.0` (20x-vs.-50x-Gegenüberstellung im Report-Text §5.1 mit „7.336 KO von 18.000 … Median 508 Kerzen" gegenüber „10.991 KO von 18.000 … Median 173 Kerzen" vorhanden).
  - Hebel 20, `1Hour`, Short: `15517/18000`, Median `117.0`; Hebel 40, `1Hour`, Long: `14408/18000`, Median `37.0`; Hebel 30, `5Min`, Short: `11487/18000`, Median `337.0`.
- **Kerntabellen (alle Zeilen per Parser gegen CSV geprüft, keine Probleme):** Tabelle 4.1 (Header in Report-Zeile 59, 24 Datenzeilen) führt `n_einstiege` und `n_ko`; Tabelle 4.2 (Header Zeile 92, 8 Zeilen) ebenso; Tabelle 4.3 (Header Zeile 109, 54 Zeilen, Hebel 50) ebenso und zeilenweise CSV-gleich zur By-Ticker-CSV; Tabelle 5.1 Env-Einordnung (Überschrift Zeile 203, Header Zeile 207, 8 Zeilen) ebenso und CSV-gleich zur Primary-CSV. Geprüft wurden je Tabellenzeile `n_einstiege`, `n_ko` und Median Kerzen.
- **Zwischenstand (offengelegt):** Derselbe Prüfschritt lief zuvor gegen zwei ältere Report-Fassungen derselben Parallelaktion: Fassung mit 293 Zeilen (mtime 2026-12-12 14:20:20 UTC, Hash `05a12f74f91cfabf1e2170f7e838efda0d3d1faa4e1538fc6708f17f3371015b`) ebenfalls BESTANDEN; eine Zwischenfassung mit 277 Zeilen (mtime 14:27:22 UTC, Hash `42d3e405239b0c4aeac04ad5bfbd66336a79d368d3381a4dd7160f7ff984023e`) ohne §5.1-Tabelle ergab NICHT BESTANDEN (Kernzahlen selbst waren auch dort CSV-gleich). Maßgeblich ist das Urteil oben zur finalen Fassung (298 Zeilen).
- **Urteil Punkt 4: BESTANDEN** (auf den finalen Snapshot oben bezogen; siehe Befunde B1/B2)

## Punkt 5 — Determinismus (T30.32)

- **Soll:** Zweiter Voll-Lauf nach `/tmp/opencode/a30_p7_out` mit Manifest `/tmp/opencode/a30_p7_manifest.json`; alle 6 CSVs + Manifest byte-identisch (SHA-256) zu `results/` + `data_manifest.json`.
- **Ist:** Befehl `python3 rl_trader/experiments/20261212_a30_ko001/run_a30_ko.py --output-dir /tmp/opencode/a30_p7_out --manifest /tmp/opencode/a30_p7_manifest.json` (Repo-Root `/content/prepareTraining`, Standard-Daten-Root), Exit 0, Laufzeit real 1m35.884s, Ausgabe: 27 Dateien, 432.000 Per-Entry-Zeilen, 24/216/8 Summaries, 46.944 Survival-Primärzeilen, 216 Horizonte je Ticker. SHA-256-Vergleich je Datei **byte-identisch**: `a30_per_entry.csv` `0bfa4358…`, `a30_summary_primary.csv` `19a9d802…`, `a30_summary_by_ticker.csv` `4af73fbf…`, `a30_summary_pooled_bars.csv` `24d489eb…`, `a30_survival_primary.csv` `52c98eef…`, `a30_survival_by_ticker_horizons.csv` `6e8ece15…`, `data_manifest.json` `f375e1e8…` (volle Hashes in der Tabelle oben; zusätzlich `cmp` für Primary-CSV und Manifest ohne Differenz).
- **Urteil Punkt 5: BESTANDEN** (Determinismus byte-identisch: ja, 7/7 Dateien)

## Punkt 6 — Isolation

- **Soll:** `git status`/`git diff`: nur neues Experimentverzeichnis (untracked) plus vorbestehende `wissen/`-Änderungen (parallele Aufgaben, nicht A30); `git diff -- rl_trader/env.py rl_trader/train_rl.py rl_trader/eval_rl.py` leer.
- **Ist (Snapshot 2026-12-12T14:32:59Z, erneut geprüft 14:33:32Z):** `git diff -- rl_trader/env.py rl_trader/train_rl.py rl_trader/eval_rl.py` = **0 Bytes** (leer). `git diff --stat`: 12 Dateien, 258 Insertions / 32 Deletions — ausschließlich `wissen/` (Aufgaben A26/A28/A29/A30/A31/A32, Index, Entscheidungen, Features, Log) plus `rl_trader/experiments/20261212_a28_p1_cfg001/source_manifest.json` (parallele A28-Aktivität, nicht A30). Untracked im A30-Baum: `make_a30_report.py`, `reports/a30_ko_report.md`, `reports/figs/a30_fig_ko_share.png`, `a30_fig_median_bars.png`, `a30_fig_median_minutes.png`, `a30_fig_survival.png`, `results/a30_per_entry.csv`, `tests/test_a30_report.py` (dieses Protokoll `reports/a30_acceptance.md` kommt hinzu). Übrige A30-Dateien aus P1–P5 sind bereits getrackt (`git ls-files`, u. a. `ko_data.py`, `ko_measure.py`, `ko_aggregate.py`, `ko_survival.py`, `run_a30_ko.py`, Summaries, Manifest). Zusätzlich untracked aus paralleler A32-Aktivität: `rl_trader/experiments/20261212_a32_sweep001/…` (nicht A30). Keine A30-Änderung außerhalb des Experimentverzeichnisses gefunden; die `wissen/`-Änderungen zur A30-Aufgabendatei betreffen den PM-gepflegten Aufgabenstatus.
- **Urteil Punkt 6: BESTANDEN**

## Punkt 7 — Tests

- **Soll:** Alle 39 A30-Tests einmal selbst ausführen (Discover wie in `README.md`); Umfang der Gesamtsuite nicht eigenmächtig festlegen.
- **Ist:** Befehl `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s rl_trader/experiments/20261212_a30_ko001/tests -p 'test_*.py' -v`.
  - Ausgangslage zu Prüfungsbeginn: 39 Tests in 5 Dateien (PM-Angabe), im ersten Discover-Lauf bestätigt als Teilmenge.
  - Während der Prüfung erschien eine 6. Testdatei `tests/test_a30_report.py` (erste Version mtime 2026-12-12 14:22:17 UTC) plus Änderungen an `make_a30_report.py` (u. a. mtimes 14:24:47, 14:26:10 und 14:30:50 UTC). Zwei Discover-Läufe **während** dieser parallelen Edits waren rot (zuerst 4 Fehler `module 'make_a30_report' has no attribute 'run_report'`, danach 1 Failure zur NBSP-Schreibweise in der erwarteten Report-Zeile) — beide Läufe liefen gegen noch nicht stabile Dateien und sind durch den finalen Lauf überholt.
  - **Finaler Lauf (maßgeblich):** 2026-12-12T14:31:30Z–14:32:55Z bei vor/nach stabilen Hashes (`make_a30_report.py` `516d36daf6a488292c82853b4b54044d44027837b05b5e9e83821348f2e650d4`, `tests/test_a30_report.py` `8fddf31376a0ec698d27a20422ab3dfa8327bfedd14716739936966f8e81720d`): **Ran 43 tests in 77.287s — OK**, Exit 0 (Log `/tmp/opencode/a30_p7_tests2.log`). Die 39 Bestandstests sind darin enthalten und grün; hinzu kommen die 4 neuen Report-Tests.
- **Urteil Punkt 7: BESTANDEN** (43/43 OK im finalen stabilen Lauf; Gesamtsuite darüber hinaus nicht geprüft — Umfangsmeldung an den PM wie beauftragt)

## Gesamturteil

| Prüfpunkt | Urteil |
|---|---|
| 1 Inventur (T30.30) | BESTANDEN |
| 2 Mess-Stichprobe (unabhängig) | BESTANDEN |
| 3 Summenprobe (T30.31) | BESTANDEN |
| 4 Report-Zahlen/Kerntabellen | BESTANDEN (finaler Snapshot, s. B1/B2) |
| 5 Determinismus (T30.32) | BESTANDEN (byte-identisch) |
| 6 Isolation | BESTANDEN |
| 7 Tests (A30-Suite) | BESTANDEN (43 OK, finaler Lauf) |

## Offene Befunde an den PM

- **B1 — Parallele Änderungen während P7 (keine Korrektur durch Tester):** `make_a30_report.py` (Hashes u. a. `8423699da96f424b…` bei mtime 14:26:10 UTC, danach `516d36daf6a48829…` ab 14:30:50 UTC), `tests/test_a30_report.py` (mtime 14:22:17 → 14:26:13 UTC) und `reports/a30_ko_report.md` (293 Zeilen/14:20:20 → 277 Zeilen/14:27:22 → 298 Zeilen, Hash `6a94cbcc…`) sowie die Figuren wurden während der Prüfung mehrfach geändert. Die Urteile oben sind an die genannten Hashes/Zeitpunkte gebunden. Empfehlung an den PM: nach Stillstand der Parallelaktivität Punkte 4 und 7 gegen die dann aktuellen Hashes kurz gegenprüfen (die Mess-/Ergebnisartefakte aus P5 blieben davon unberührt: CSV-Hashes oben in allen Läufen konstant).
- **B2 — Report-Fassung abweichend von der PM-Ausgangslage:** Die geprüfte finale Fassung hat 298 Zeilen und 4 Figuren (zusätzlich `reports/figs/a30_fig_median_minutes.png`, Hash `fe6528b1d699b1ae2b28809161dfe4e2319600e2a86729cc57027cfcc46b5d88`) statt der Ausgangslage „293 Zeilen, 3 Figuren". Alle Kernzahlen dieser Fassung sind CSV-gleich (Punkt 4); ob die neue Fassung das Soll ist, entscheidet der PM. Die Entfernung des §5.1 in der Zwischenfassung (277 Zeilen) war nur transient und ist in der finalen Fassung (298 Zeilen, §5.1 ab Zeile 203) wieder enthalten.
- **Keine fachlichen Abweichungen** in Inventur, Mess-Stichprobe, Summenprobe, Determinismus oder Isolation gefunden. Kein P1–P6-Code durch den Tester geändert, kein Commit erstellt.

## PM-Re-Baseline zu B1/B2 (2026-12-12, nach Stillstand der Parallelaktivität)

- **Entscheidung:** Die finale Report-Fassung (298 Zeilen, SHA-256 `6a94cbcc3af0b92e0bb642ea375e69f7e5d3cfa8db5e265df2a49ffd4fc63ad3`, 4 Figuren inkl. `a30_fig_median_minutes.png`) ist das Soll; die Ausgangslage „293 Zeilen, 3 Figuren" ist damit ersetzt. Die neue Median-Minuten-Grafik ist im Report (Abb. 3) mit `elapsed_min_median`, AN3-Vorbehalt (Kalender-Minuten inkl. Nacht/Wochenende) und Nenner-Verweis §4.1 beschriftet — fachlich konsistent, Punkt 4 bleibt BESTANDEN.
- **Nachprüfung durch den PM:** `make_a30_report.py` erneut ausgeführt → Report SHA-256 unverändert `6a94cbcc…` (byte-identisch, 4 Figuren @300 DPI neu geschrieben), Summenprobe im Generatorlauf OK (432.000 Zeilen, 24 Gruppen). Gesamtsuite danach erneut gefahren: **43 tests OK** (inkl. der 4 neuen Tests in `tests/test_a30_report.py`). Punkte 4 und 7 damit gegen die finalen Hashes `make_a30_report.py` `516d36da…` / Report `6a94cbcc…` bestätigt; B1/B2 erledigt.
- **Gesamturteil P7:** BESTANDEN (7/7). A30 ist damit abnahmebereit für die Projektleitung; der Commit trägt die Hashes aus der Tabelle oben. `results/a30_per_entry.csv` bleibt — wie die Run-Artefakte in A28/A29 — uncommitted lokal (54 MB), seine Identität ist über den oben protokollierten SHA-256 gesichert.
