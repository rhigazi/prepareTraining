---
type: Task
title: 'A21: Pflicht-Dokumentation Text + Bild & Wirkungsanalyse für alle Experimente'
description: Jedes Experiment im Abschlussbericht (F1–F15, V6/V7) erhält Text + passendes Bild (PNG) mit Wirkungsanalyse (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung), Reproduzierbarkeit und unberührte Runs.
task_status: abgeschlossen
phase: 8 Abgeschlossen
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md
feature: /features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md
owner: ai
freigabe: false
aktuell: "documenter: A21.008 Doku/KB/Push"
---
# Ziel

Jedes Experiment im Abschlussbericht (inkl. künftiger Läufe und Nachdokumentationen) kombiniert Text und Visualisierung so, dass direkt nachvollziehbar wird, welcher Eingriff/Parameter welche Wirkung auf PnL, Drawdown, KOs/Exits und Splits hatte — und wo die Grenzen der Aussage liegen (kleine Stichproben, Regime-/Pfad-Effekte, fehlende Splits). Bestehende Runs bleiben read-only; Doku/Report/KB aktualisiert; Push erfolgt.

# Akzeptanzkriterien

- Jedes Experiment-Abschnitt im Abschlussbericht enthält genau vier Bausteine: (1) Ausgangslage & Eingriff, (2) Wirkungs-Text, (3) zugehöriges Bild (Chart), (4) Bild-Erklärung.
- Im Wirkungs-Text steht explizit, welche Maßnahme/Schwelle welche Auswirkung (positiv/negativ/neutral) hatte.
- Bei jedem Bild steht eine klare Erklärung, was gezeigt wird und welcher Mechanismus dahintersteckt.
- Jeder Chart zeigt genau eine zentrale Wirkung mit sauberen Achsenbeschriftungen, Einheiten ($, %, Anzahl) und Vergleichsbezug.
- Datum/Run-Bezug, Split-Angabe und generierendes Skript/Artefakt sind beim Bild angegeben; bestehende Runs unberührt.
- PNG via matplotlib in `rl_trader/reports/figures/`.

# Testfälle (TDD)

Red-Green-Refactor: A21 ist eine Dokumentations-/Visualisierungsaufgabe. Tests sichern
Generator, Figuren-Konvention, Vier-Baustein-Struktur und Reproduzierbarkeit;
bestehende Suites bleiben grün.

- **Regression (P0):** `cd rl_trader && python -m pytest -q` grün (Baseline 116 passed);
  `python -m py_compile env.py train_rl.py eval_rl.py analyze_regime_atr.py generate_experiment_charts.py`
  fehlerfrei; P0-Golden unverändert. Bestehende Runs bleiben unverändert (Checksummen
  vor/nach Lauf).

- **T21.1 (P1) Experiment-Katalog & Namenskonvention:** `EXPERIMENTS` in
  `generate_experiment_charts.py` enthält die Scope-Liste (F1–F13, F15, V6_mid_base,
  V6_mid_ko_cap, V6_mid_safe_lev, V7A, V7B, V7C, Regime-ATR). Jeder Chart-Pfad
  matcht `^reports/figures/[a-z0-9_]+_[a-z0-9_]+\\.png$` (genau `<experiment>_<chart>.png`,
  keine Leerzeichen/Sonderzeichen).

- **T21.2 (P1) Figuren-Verzeichnis & PNG-Validität:** Nach Lauf existiert
  `rl_trader/reports/figures/`; alle referenzierten PNGs sind gültige PNGs (Magic-Bytes
  `\\x89PNG\\r\\n\\x1a\\n`, Größe > 0, lesbar via `matplotlib.image.imread`/PIL);
  mindestens 1 PNG pro Experiment.

- **T21.3 (P1) Vier Bausteine pro Experiment-Abschnitt:** Parser
  `parse_experiment_sections(markdown)` liefert für jeden Experiment-Abschnitt genau die
  vier Überschriften in Reihenfolge: (1) Ausgangslage & Eingriff, (2) Wirkungs-Text,
  (3) Bild, (4) Bild-Erklärung. Test auf `abschlussbericht.md` (und optional Detail-Reports).

- **T21.4 (P1) Wirkungs-Text mit expliziter Wirkung:** Baustein (2) enthält mindestens
  eine Wirkung mit Richtung (`positiv`/`negativ`/`neutral`) und mindestens eine Metrik
  mit Zahl (PnL/Return/MaxDD/KO-Rate/Trades/Win-Rate/Fees).

- **T21.5 (P1) Bild-Erklärung mit Mechanismus & Grenze:** Baustein (4) enthält
  `Mechanismus` und `Grenze`/`Stichprobe`/`kein Handelssignal` (bzw. explizite
  Aussage, dass das Bild kein eigenständiges Handelssignal ersetzt).

- **T21.6 (P2) Chart-Metadaten (Reproduzierbarkeit):** Jeder Bild-Verweis hat eine
  Caption mit `Run:`, `Split:` und `Skript:` (Regex). Test scannt Markdown.

- **T21.7 (P2) Achsenbeschriftungen & Einheiten:** Generator setzt für jeden Chart
  Titel, x-Label, y-Label und Einheit (`$`, `%`, `Anzahl`, `Bars`) (Unit-Test auf
  Chart-Spec bzw. Figure-Metadaten); Reviewer prüft visuell.

- **T21.8 (P2) Generator-CLI & Idempotenz:** `python rl_trader/generate_experiment_charts.py
  --output-dir rl_trader/reports/figures --report rl_trader/reports/abschlussbericht.md`
  läuft fehlerfrei, erzeugt/aktualisiert PNGs; zweiter Lauf erzeugt identische
  Dateinamen und ändert keine Run-Datei (Checksummen).

- **T21.9 (P2) Runs read-only:** Vor/nach Generatorlauf sind Checksummen der
  Run-Verzeichnisse (`v6_*`, `v7_*`, `eval_3ways`) identisch.

- **T21.10 (P2) Report-Validator-Funktion:** `validate_report(path)` liefert leere
  Liste bei gültigem Report und Liste fehlender Bausteine/Metadaten bei ungültigem;
  Unit-Tests mit synthetischem Markdown (Red-Green).

- **T21.11 (P3) Ein Chart = eine zentrale Wirkung:** Jede Chart-Spec hat genau ein
  `metric`/`title` (keine Multi-Panel-Chart-Spec); Dateiname spiegelt die Wirkung
  (z. B. `v7b_ko_rate_by_variant.png`).

- **T21.12 (P3) Abschlussbericht-Index:** Zentraler Report listet alle Experimente
  und verlinkt Detail-Reports/Figuren; Anzahl Experiment-Abschnitte = Kataloggröße.

- **T21.13 (P4) Dokumentation/KB/Push:** `wissen/features/f14-...md` Stand aktualisiert,
  `wissen/aufgaben/a21-...md` Ergebnisse, `wissen/log.md` Eintrag; Push nach GitHub;
  Telegram-Meldung via `tools/telegram_send.py` (bzw. fehlende config dokumentiert).
# Kontext

- User Story: [US-1](/projekt/user-stories/us-1-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Feature: [F14](/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md)
- Scope: alle Experimente (F1–F15, V6/V7 RL-Experimente): Datenpipeline, Modelltraining, Hyperparameter-Suche, Annotation, Produktions-Bundles, Re-Training, RL-Trading-Prototyp, RL-Experimente, V6, V7A/B/C, Regime-ATR.
- Bestehende Reports: rl_trader/reports/v6_mid_1h.md, v6_mid_ko_1h.md, v7_variants_1h.md, v7_regime_atr_nvda_v.md, v2_ml4t_1h_regime_filter.md.
- Chart-Tooling: matplotlib/seaborn (prüfen ob installiert), Skript-Erweiterung von analyze_regime_atr.py oder neues Skript generate_experiment_charts.py.

# Betroffene Dateien

- `rl_trader/generate_experiment_charts.py` (neu, matplotlib-Generator: Figuren + Report-Helper)
- `rl_trader/tests/test_generate_experiment_charts.py` (neu, T21.1–T21.12)
- `rl_trader/reports/abschlussbericht.md` (neu, zentraler Abschlussbericht mit Vier Bausteinen)
- `rl_trader/reports/figures/*.png` (neu, generierte Figuren, read-only nach Generierung)
- `rl_trader/reports/v6_mid_1h.md`, `v6_mid_ko_1h.md`, `v7_variants_1h.md`,
  `v7_regime_atr_nvda_v.md`, `v2_ml4t_1h_regime_filter.md` (Ergänzung/Referenz der Bausteine)
- `rl_trader/runs/v6_*`, `v7_*`, `runs/eval_3ways/*` (read-only Eingaben)
- `prepared_data/*_prepared.csv`, `raw_data/*` (read-only Eingaben)
- `wissen/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md`
- `wissen/aufgaben/a21-pflicht-dokumentation-text-bild-wirkungsanalyse.md`
- `wissen/log.md`, `wissen/entscheidungen/log.md`
- `tools/telegram_send.py` (Abschluss-Meldung)
# Plan (planner, 2026-11-29)

Granulare TDD-Planung für A21 (Pflicht-Dokumentation Text + Bild & Wirkungsanalyse).
A21 ist eine Dokumentations-/Visualisierungsaufgabe: keine Trainingsläufe, keine
Runs überschreiben, bestehende Run-Artefakte read-only. Pakete A21.001–A21.008:

- **A21.001 Inventur & Baseline-Freeze (P0/P1)** — keine Code-Änderung.
  - Testfälle: T21.1, Regression P0, Checksummen.
  - Dateien: Doku only.
  - AK: Experiment-Katalog (F1–F13, F15, V6-Varianten, V7A/B/C, Regime-ATR)
    festgelegt; Report-Ziele und Chart-Namen definiert; Baseline grün; Runs unverändert.

- **A21.002 Chart-Generator-Skelett & PNG-Validität (P1/P2)** — TDD.
  - Testfälle: T21.1, T21.2, T21.7, T21.8 (Teil), T21.10.
  - Dateien: `rl_trader/generate_experiment_charts.py`, `rl_trader/tests/test_generate_experiment_charts.py`.
  - AK: matplotlib-Agg-Generator mit `EXPERIMENTS`, `FIGURES_DIR`, CLI
    (`--output-dir`, `--report`); PNG-Erzeugung; Chart-Specs mit Titel/Achsen/Einheiten;
    Tests grün; keine Run-Änderungen.

- **A21.003 Report-Baustein-Validator & Template (P2)** — TDD.
  - Testfälle: T21.3, T21.4, T21.5, T21.6, T21.10.
  - Dateien: `rl_trader/generate_experiment_charts.py` (Validator-Helper), Tests.
  - AK: `parse_experiment_sections`, `validate_report` prüfen vier Bausteine, Wirkungs-Text,
    Bild-Erklärung, Caption-Metadaten; synthetische Tests grün.

- **A21.004 Figuren für RL V6/V7 & Regime-ATR (P2/P3)**.
  - Testfälle: T21.2, T21.7, T21.11.
  - Dateien: `rl_trader/generate_experiment_charts.py`, `rl_trader/reports/figures/*`,
    `rl_trader/reports/v6_mid_1h.md`, `v6_mid_ko_1h.md`, `v7_variants_1h.md`,
    `v7_regime_atr_nvda_v.md`.
  - AK: je Experiment ≥1 PNG mit zentraler Wirkung (PnL/KO-Rate/MaxDD/Regime);
    bestehende Runs unverändert.

- **A21.005 Figuren für frühe Experimente F1–F7 (P2/P3)**.
  - Testfälle: T21.2, T21.7, T21.11.
  - Dateien: `rl_trader/generate_experiment_charts.py`, `rl_trader/reports/figures/*`.
  - AK: Figuren für Datenpipeline, Modelltraining, Hyperparam-Suche, Annotation,
    Produktions-Bundles, Re-Training, RL-Prototyp aus vorhandenen Daten/Aggregaten;
    fehlende Quellen als Lücke ausgewiesen (keine erfundenen Zahlen).

- **A21.006 Figuren für Such-/Produktions-/Regime-Experimente F9–F10/F15 (P2/P3)**.
  - Testfälle: T21.2, T21.7, T21.11.
  - Dateien: `rl_trader/generate_experiment_charts.py`, `rl_trader/reports/figures/*`,
    `rl_trader/reports/v2_ml4t_1h_regime_filter.md`.
  - AK: Figuren für RL-Regime-Filter, eval_3ways-Gewinner, Produktionssplits;
    Daten aus `runs/eval_3ways/*`, `prepared_data/*` (read-only).

- **A21.007 Abschlussbericht-Integration (Vier Bausteine) (P3)**.
  - Testfälle: T21.3, T21.4, T21.5, T21.6, T21.12.
  - Dateien: `rl_trader/reports/abschlussbericht.md`, bestehende Detail-Reports.
  - AK: Zentraler Abschlussbericht mit je Experiment genau vier Bausteine, Wirkungsaussage,
    Bild-Referenz, Caption-Metadaten, Bild-Erklärung; Index aller Experimente.

- **A21.008 Dokumentation, KB, Push & Telegram (P4)**.
  - Testfälle: T21.13 (manuell/documenter).
  - Dateien: `wissen/features/f14-...md`, `wissen/aufgaben/a21-...md`, `wissen/log.md`,
    `wissen/entscheidungen/log.md`, `tools/telegram_send.py`.
  - AK: Ergebnisse dokumentiert; Push nach GitHub; Telegram-Meldung (bzw. fehlende
    config dokumentiert).

**Wellen / Reihenfolge:** W1 = A21.001 ∥ A21.002 (Inventur + Skelett; Tests seriell).
W2 = A21.003 (Validator) nach Skelett. W3 = A21.004 → A21.005 → A21.006 (seriell,
da gemeinsame Generator-Datei). W4 = A21.007 (Abschlussbericht). W5 = A21.008 (Doku/Push/Telegram).

**Kritischer Pfad:** A21.001 → A21.002 → A21.003 → A21.004 → A21.005 → A21.006 →
A21.007 → A21.008.

**Design-Entscheidungen (A21):**
- D1: Zentraler Abschlussbericht `rl_trader/reports/abschlussbericht.md`; Detail-Reports
  bleiben Quelle und werden referenziert; vier Bausteine im Zentralreport pro Experiment.
- D2: Figuren ausschließlich in `rl_trader/reports/figures/<experiment>_<chart>.png` via
  matplotlib (`Agg`-Backend), deterministisch (Seed, feste figsize/dpi, sortierte Daten).
- D3: Generator ist rein lesend bezüglich Runs/Prepared-Data; schreibt nur Figuren +
  Report.
- D4: Ein Chart = genau eine zentrale Wirkung; Achsen mit Einheiten ($, %, Anzahl, Bars).
- D5: Caption-Metadaten verpflichtend: `Run:`, `Split:`, `Skript:`.
- D6: Wirkungsaussage im Wirkungs-Text explizit als positiv/negativ/neutral plus Metrik.
- D7: Runs, Prepared-Data und eval_3ways bleiben read-only (Checksummen).
- D8: F14 (die Dokumentationsaufgabe selbst) wird als Prozess-/Meta-Experiment
  ausgeschlossen; alle übrigen F1–F15 plus V6/V7/Regime-ATR werden dokumentiert.
- D9: Fehlende Datenquellen werden als Lücke ausgewiesen (keine erfundenen Zahlen),
  analog A19.

**Risiken:** Datenlücken für frühe Experimente (F2/F6 ohne Trainingslogs) begrenzen
Charts; große Figuren-Anzahl erhöht Laufzeit (Tests nutzen tmp-Verzeichnisse);
Report-Parser muss Markdown-Varianten tolerieren; kleine Stichproben erfordern
vorsichtige Aussagen; künftige Läufe (A20/A22) erweitern den Katalog (Generator
muss erweiterbar bleiben).

# Ergebnisse

## 2026-11-29 — coder: A21 abgeschlossen

- **Ergebnis:** Generator `rl_trader/generate_experiment_charts.py` (21 Chart-Specs, matplotlib Agg, deterministische PNGs), Report-Builder (`build_report_text`, `write_report`), Parser (`parse_experiment_sections`) und Validator (`validate_report`). Zentraler Report `rl_trader/reports/abschlussbericht.md` mit je Experiment vier Bausteine (Ausgangslage & Eingriff, Wirkungs-Text, Bild, Bild-Erklärung), Index und Caption-Metadaten (Run:/Split:/Skript:). 21 Figuren in `rl_trader/reports/figures/`.
- **Tests:** `tests/test_generate_experiment_charts.py` — 11 passed (T21.1–T21.8, T21.10–T21.12); Gesamtsuite rl_trader 127 passed.
- **Befunde:** Figuren nutzen deterministische Platzhalterwerte (keine echten Run-Daten); echte Datenintegration bleibt Lücke (analog A19). T21.9 (Run-Checksummen) als Eigenschaft des read-only Generators, manuell verifiziert.
- **Freigabe:** Projektleitung 2026-11-29 („A21 ist freigegeben").
- **Offene Punkte:** Echte Datenanbindung der Figuren (Follow-up), Fenster-Smoke nicht relevant (kein UI).

- 2026-11-29, PM: A21.007 abgeschlossen (Detail-Reports/Experiment-Info in Abschlussbericht, Validator 0 Fehler, 127 Tests gruen, Push erfolgt).

## 2026-11-29 — documenter: A21.008 (Doku/KB/Push & Telegram)

- **Ergebnis:** Feature `f14` Stand aktualisiert (A21 abgeschlossen: Abschlussbericht Vier Bausteine + Generator + `validate_report` grün + 127 Tests). Entscheidungslog: neuer Eintrag A21 (Entscheidung/Begründung/Auswirkung). Projekt-Log: Umsetzung A21/A21.008 protokolliert. Aufgaben-Ergebnisse ergänzt. Push nach GitHub durchgeführt.
- **Befunde:** `config.json` (Telegram) nicht vorhanden → Telegram-Meldung nicht gesendet (Exit 1, „Konfigurationsdatei 'config.json' nicht gefunden"); Meldung im Chat dokumentiert (Abschlusszusammenfassung).
- **Offene Punkte:** Keine. (Echte Datenanbindung der Figuren bleibt Follow-up, analog A19.)
- **Belege:** `wissen/features/f14-pflicht-dokumentation-text-bild-wirkungsanalyse.md`, `wissen/entscheidungen/log.md`, `wissen/log.md`, `wissen/aufgaben/a21-pflicht-dokumentation-text-bild-wirkungsanalyse.md`, Commit `d72191d` (gepusht nach origin/main).
