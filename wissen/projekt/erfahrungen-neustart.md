---
type: Concept
title: Erfahrungen & Neustart-Handbuch
description: Wie der PM nach einem Sitzungs-/Container-Neustart in Minuten wieder arbeitsfähig ist — Checkliste, Repo-Karte, Freigabe-Regeln (inkl. Chat-Freigabe ab 2026-12-13), Tool-Fallstricke und der gesicherte Stand vom 2026-12-13.
tags: [prozess, neustart, erfahrungen, freigabe, howto]
---

# Erfahrungen & Neustart-Handbuch

Zweck: Nach einem Neustart nicht bei Null anfangen. Diese Datei ist die
Kurzform; Details stehen in den verlinkten Dokumenten (nicht hier duplizieren).

## 1. Neustart-Checkliste (Reihenfolge!)

1. `git status` + `git log --oneline -10` — uncommittete/fremde Änderungen
   zuerst sehen, nichts überschreiben (siehe §7 zum Stand 2026-12-13).
2. Diese Datei, dann [Projekt-Log](/log.md) (Kopf), [Entscheidungslog](/entscheidungen/log.md)
   (Kopf), [Features](/features.md), [Aufgaben-Index](/aufgaben/index.md).
3. Wissensfragen: zuerst QMD (`python3 tools/qmd_wissen.py suche "…"`),
   nur Treffer lesen. Codefragen: Graphify (`graphify query/def/callers`),
   Fallback `rg`. Nicht pauschal `wissen/` oder den Codebaum lesen.
4. Offene Punkte aus §7 abarbeiten, dann erst beauftragen.

## 2. Repo-Karte (was wo liegt)

- `wissen/` = OKF-Wissensdatenbank (maßgeblich für Prozess/Wissen).
  Einstieg: [Index](/index.md). Historie: [log.md](/log.md) (neueste zuerst),
  Entscheidungen: [entscheidungen/log.md](/entscheidungen/log.md).
- `AGENTS.md` (Root) = verbindliche PM-Regeln (Freigabe, Push, Kennung, `aktuell`).
- `definitions/wissen-vorlage/` = Vorlage für neue Projekte; `definitions/verify.sh`.
  Achtung: Die vollständige pmTool-Quelle liegt in `/content/pmTool`
  (`definitions/setup.sh`, Single Source of Truth laut A33) — hier im Repo
  liegt nur die `wissen-vorlage`. Verteilungen laufen per
  `setup.sh --force` **ohne `--wissen`** (A33), damit `wissen/` geschützt bleibt.
- `app/` = pmTool/Doku-App (Aufgaben, Wellen, Freigabe-Endpunkt, Tests).
  `tools/` = QMD-Wrapper, Graphify-/Telegram-/Session-Tools.
- `.opencode/agents/` = Subagenten-Definitionen (planner, coder, reviewer,
  tester, documenter, experimenter). `.opencode/skills/` = Skills (qmd, graphify, okf).
- Trainingsdaten/Code: `raw_data/`, `prepared_data/`, `production_models/`,
  `rl_trader/` (Experimente unter `rl_trader/experiments/…`). Große Daten
  sind teils gitignored → für Sicherung Zip verwenden (§6), nicht blind committen.

## 3. PM-Workflow in Kürze

- Umsetzung nur über Subagenten (planner → coder → reviewer → tester →
  documenter), möglichst parallel über Aufgaben hinweg. Der PM steuert,
  protokolliert (`task_status`, `phase`, `aktuell: "<Rolle>: …"`), committet.
- Neue Aufgabe aus App/Ordner: sofort Kennung+Titel `A<N>: …` + Datei
  `a<N>-<slug>.md`, **sofort committen + pushen**, dann planen.
- Nach grünen Tests (tester PASS): sofort committen + pushen (Sicherungs-Push).

## 4. Freigabe — ab 2026-12-13 auch per Chat (NEU)

Vor jeder `coder`-Beauftragung: Aufgabe `freigabe: true` **und** (falls
zugeordnet) Welle `freigabe: true` (UND-Regel, fail-closed).

- Erlaubte Kanäle der Projektleitung: **App** (`POST /api/freigabe`) **oder Chat**
  (explizite, Aufgabe/Welle eindeutig benennende Nachricht in der Session).
- Bei Chat-Freigabe trägt der PM `freigabe: true` in die Datei ein und
  protokolliert sie im Entscheidungslog (Datum + Bezug). Gleiches gilt für Entzug.
- Vage Signale („ok“, „mach weiter“ ohne eindeutigen Bezug) sind **keine**
  Freigabe. Die KI setzt `freigabe` nie selbst; KI-Weg `POST /api/meta` = 403.
- Historische Einträge (log.md, alte Aufgaben) werden nicht umgeschrieben —
  neue Regeln ersetzen sie ab Datum (siehe Entscheidung 2026-12-13).

## 5. Tool-Erfahrungen / Fallstricke

- **QMD:** `suche` (BM25) ist der schnelle, verlässliche Primärweg.
  `frage` hängt auf dieser 1-Kern-CPU im Reranking (Modell fehlt) — A35 soll
  `--no-rerank` + Auto-Fallback bringen; bis dahin `qmd … --no-rerank` direkt
  nutzen oder `suche`. Nach `wissen/`-Änderungen `tools/qmd_wissen.py update`
  (aktualisiert sich vor Suche meist selbst). Frontmatter: `title:`/`description:`
  mit `'` im Wert single-quoten (A34), sonst YAML-/Metadata-Fehler.
  Achtung: `update` indexiert auch dirty/neue Bestandsdateien gleich mit.
- **pmTool-Verteilung (A33):** `setup.sh --force` ohne `--wissen`; vorher
  Hash-Snapshot von `wissen/`, nachher nur erlaubte Dateien dürfen abweichen.
  Fremdartefakte (z. B. `opencode.jsonc.bak`) per `coder` bereinigen lassen.
- **Graphify:** vor Codefragen `graphify-out/graph.json` nutzen;
  nach Codeänderungen `graphify update .`.
- **Telegram:** `tools/telegram_send.py` nur mit `config.json` (gitignored);
  fehlt sie (Stand 2026-12-13: fehlt), normal im Chat berichten.
- **RL-Arbeit:** Experimente isoliert mit SHA-256-Bestandsschutz fahren
  (kein Overwrite von Core/Reports); Ergebnisse in Aufgabe + [log.md](/log.md)
  + Entscheidungslog festhalten. Details je Aufgabe unter `aufgaben/`.

## 6. Sicherung von Trainingsdaten (Zip)

Große/untracked Daten gehören nicht in Git. Bei Limit-/Reset-Gefahr Zip
aller Trainingsordner erstellen und Prüfsumme notieren:

- Stand 2026-12-13: `/tmp/opencode/prepareTraining_sicherung_2026-12-13.zip`
  (+ Kopie `/content/prepareTraining_sicherung_2026-12-13.zip`),
  77,8 MB, 658 Einträge (314,3 MB unkomprimiert), `testzip` OK,
  SHA256 `e277b66570fcfcc5d0cf962e3443d6a582abe2dd8d540a7c148f3c3fca6fbfc8`.
  Enthält `raw_data/ prepared_data/ production_models/ rl_trader/ wissen/
  app/ tools/ definitions/ .opencode/` + Manifest; ohne `.git`, `graphify-out/`, `__pycache__`.
- Code/Wissen zusätzlich per Git committen+pushen (Zip ersetzt das nicht).

## 7. Stand & offene Punkte (2026-12-13, Limit fast erreicht)

- **Neu geregelt:** Freigabe per Chat (oben) — Entscheidung + Einträge am
  2026-12-13 in Entscheidungslog, Projekt-Log, AGENTS.md, phasen.md (live +
  Vorlage), QMD-Skill. App-UI-/Docstring-Texte („über die App“) sind noch
  nicht angefasst — sie sind nicht exklusiv formuliert, bei Gelegenheit schärfen.
- **Bekannte Spannung:** `phasen.md` sagt „keine fachliche Freigabe-Phase …
  ohne erneute Freigabe“, AGENTS.md verlangt das Freigabe-Gate vor `coder`.
  In der nächsten Regelrunde (geplante Aufgabe A36+ / planner) sauber
  miteinander versöhnen, statt stillschweigend eins zu übergehen.
- **Offen:** A35 (QMD `--no-rerank`) — `task_status: offen`, Phase 2 Planung,
  noch keine `freigabe: true` (Stand beim Lesen). A33-Abnahme durch
  Projektleitung laut Log ausstehend; A34 als abgeschlossen/abgenommen im Git.
- **Uncommittet beim Neustart vorgefunden (nicht ohne Rückfrage anfassen):**
  `status: Geschlossen` in `wissen/projekt/konzept.md` +
  `technische-spec.md` (Herkunft klären); untracked
  `rl_trader/experiments/20261213_a30b_ko_timing/results/a30b_per_entry.csv`
  (in Zip §6 enthalten). `phasen.md` trug dieselbe `status:`-Zeile bereits
  vor — sie kam mit dem Regel-Commit mit (hiermit ausgewiesen).
- Nächste Schritte: (1) A35-Freigabe klären (App/Chat), (2) Regelrunde
  A36: phasen-Spannung + App-Texte + diese Datei fortschreiben,
  (3) `status: Geschlossen`-Herkunft mit Projektleitung klären.
