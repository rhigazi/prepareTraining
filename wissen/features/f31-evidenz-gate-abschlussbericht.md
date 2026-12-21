---
type: Feature
title: 'F31: Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These'
description: Deterministisches Evidenz-Gate mit Stichproben-/Power-Regeln, Bootstrap-/Permutationstests, Holm-Korrektur, chronologischen Splits und OOT-Holdout, Stabilitätsmatrix je Ticker/Quartal/Regime, Urteilslogik je These-Element und Strategie sowie Abschlussbericht mit Manifest und 300-DPI-Grafiken.
status: umgesetzt
priority: hoch
---
# Ziel
Die Ergebnisse aus A37/A38/A39 in eine belastbare, gegen Overfitting und Zufallstreffer abgesicherte Evidenzprüfung der Smolinski-These überführen und ein abschließendes Urteil je These-Element dokumentieren.

# Umfang
- **Statistik (`thesis_evidence.py`):** kostenbereinigte Kennzahlen (Mean/Median, Trefferquote, Payoff-Ratio, Max Drawdown, KO-/Stop-Raten, Gebühren-/Slippage-Anteile), Bootstrap-95%-CI, exakter Vorzeichentest, Permutationstest, Holm-/BH-Korrektur, Stichproben-Gate (>=100 Earnings-Events, >=30 Trades je Strategie/Split), Stabilitätsmatrix (Ticker/Quartal/Regime), Single-Ticker-/Episode-Bias, strikte Normalisierung und Split-/OOT-Schutz (`explore`/`validation`/`test`, OOT `AAPL, AMZN` getrennt, Tuning auf Test/OOT verboten).
- **Urteilslogik & Bericht (`thesis_final_report.py`):** je These-Element 1–4 und Strategie S1/S2 Urteil `gestützt` / `widerlegt` / `nicht prüfbar (Datenlage)` mit Begründung, `reason_code`, Konfidenz, Datenbasis, Stichprobe, Split, Kosten, Datenlimitation, Quellen; `proxy_not_iv`-only für Element 1 → `nicht prüfbar (Datenlage)` mit „nicht historisch prüfbar mit freien Quellen“; keine Promotion-Empfehlung ohne menschliche Freigabe.
- **Artefakte:** `artifacts/thesis/final_report.md`, `final_summary.csv`, `final_manifest.json` und fünf 300-DPI-PNGs (`final_equity.png`, `final_drawdown.png`, `final_exit_reasons.png`, `final_iv_proxy_curves.png`, `final_coverage.png`); feste Seeds, byte-identische Wiederholungsläufe; Manifest mit SHA-256, Pre-Registration-Hash, Eingabe-Hashes und geschützten unveränderten Pfaden.
- **Doku/Tests:** `docs/THESIS_EVIDENCE.md`; **15 fokussierte Tests** in `tests/test_thesis_evidence.py` (Bootstrap/CI, Permutation, Multiple-Testing, Stichproben-Gate, Split-/OOT-Schutz, Urteilsfixtures gestützt/widerlegt/unzureichend/Single-Ticker-Bias, Byte-Identität, 300 DPI, CLI-Exit-Codes), Gesamtsuite **308 passed** (Stand 2026-12-21), keine Netzaufrufe.

# Abgrenzung
- Keine Promotion, keine Änderung an Produktionsmodellen/Alt-Runs; `rl_trader/**`, `raw_data/**`, `prepared_data/**`, `runs/**`, `production_models/**` bleiben unverändert.
- Fixture-basierter Offline-Lauf in `artifacts/thesis/` (gitignored) weist wegen kleiner Stichprobe ehrlich `nicht prüfbar (Datenlage)` aus; reale Daten folgen mit A42.

# Verweise
- Aufgabe: [/aufgaben/a40-evidenz-gate-abschlussbericht.md](/aufgaben/a40-evidenz-gate-abschlussbericht.md)
- Betriebsdoku: [THESIS_EVIDENCE.md](../../vol_pipeline_standalone/docs/THESIS_EVIDENCE.md)
- Vorgänger: [F28](/features/f28-thesis-datenfundament-machbarkeits-gate.md), [F29](/features/f29-iv-event-study-regeldefinition.md), [F30](/features/f30-optionsstruktur-journal-risikosimulation.md)
