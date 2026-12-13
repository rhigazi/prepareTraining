---
type: User Story
title: 'US-8: Strategie- & Verhältnis-Optimierung (1Hour vs. 15Min & Out-of-Ticker) mit Reporting-Lauf & Grafik'
description: Der RL-Agent lernt auf Basis von v6_mid_base über Verhältnisgrößen im State zügige Ziel-Exits an Mitte/SMA-Cross, begrenzt KOs/Drawdowns bei anfälligen Titeln und wird getrennt nach 1Hour/15Min sowie auf Out-of-Ticker (AAPL plus weiterem Ticker) mit Pflicht-Reporting (Text + Grafik) geprüft.
story_status: offen
priority: hoch
---

# Story

Als Projektleitung möchte ich eine RL-Aufgabe A29 umgesetzt sehen, die Verhältnisgrößen (KO-Puffer zu ATR, Restweg zu Mitte/SMA-Cross im Verhältnis zu PnL und 10-$ Ordergebühren, Haltedauer, Drawdown) kausal im State nutzt, damit der Agent Ziel-Exits lernt, ohne Trades durch 20 $ Round-Trip-Gebühren oder falschen Schutz zu entwerten — und die Ergebnisse belastbar nach Timeframe und Out-of-Ticker getrennt berichtet werden.

# Akzeptanzkriterien

- Bestehende Runs (`v2_*` bis `v9_*`, `ko*`, `*_1h_15m`) bleiben unberührt (Overwrite-Guard `FileExistsError` ohne `--allow-run-overwrite`); P0-Golden (170 Trades, Equity 6393.77, Net −3606.23, Fees 3400.0), Legacy-Verhalten bei deaktivierten Flags und bestehende Tests bleiben grün. Neue Artefakte nur unter `rl_trader/runs/a29_*`.
- Alle State-Features, KO-Checks (Low bei Long, High bei Short) und Exit-Entscheidungen arbeiten strikt kausal; `reset()` setzt alle Serien-, Peak-, Drawdown- und Positionszähler sauber zurück.
- Auswertung gesamt, je Ticker (AAPL, NVDA, MSFT, GOOG, V plus weitere Out-of-Ticker-Werte) und getrennt nach Timeframe (`1Hour` vs. `15Min`): Return, MaxDD, Trades, Win-Rate, Ø Hold, KOs, KO-Rate, Mid-Exits, BE-Stops, Fees, Gross, Net, Fee/Gross, Schein-Verteilung, `closed_trade_count` vs. `open_at_end_count` (inkl. `exit_reason == "eod"`).
- Pflicht-Reporting: `rl_trader/reports/a29_report.md` (Text + Wirkungs-/Mechanik-Erklärung, Lücken offen) und `rl_trader/reports/a29_comparison.png` (300 DPI, 3 Panels: Equity-Verläufe; Netto-PnL/Gebührenlast je Ticker/Timeframe; Exit-Gründe/Hebelverteilung).
- `cd rl_trader && python -m pytest -q` und `python -m py_compile env.py train_rl.py eval_rl.py` grün; alle Run-Artefakte (`checkpoint.pt`, `train_meta.json`, `learning_curve.*`, `training_run.log`, `eval/*`) vorhanden; Stand committet/gepusht, Telegram-Meldung bzw. fehlende Konfiguration dokumentiert.

# Technische Hinweise

- Basis: `v6_mid_base` (`ml4t`, 200 $ Einsatz, 10 $/Order, `--mid-mode v6 --mid-target-exit --mr-only`, BC-Warmstart nur gegen „Flat-Kollaps“, danach RL-Lernen).
- Schein-/Hebelwahl u. a. 22x/30x/60x/80x bzw. konfigurierte Scheine; Verhältnis-Features: KO-Puffer/ATR, Restweg zu Mitte bzw. SMA-Cross relativ zu aktuellem PnL und 10-$ Gebühren, Haltedauer, Drawdown.
- Out-of-Ticker: AAPL plus mindestens ein weiterer, im Training nicht enthaltener Ticker (Vorschlag AMZN nach Datenverfügbarkeit, analog A28-Entscheidung; `planner` fixiert vor den Läufen, niemals nach Test-/Holdout-Performance).
- Meldung: `tools/telegram_send.py` mit `config.json` im Projektroot; fehlt die Konfiguration, wird dies im Chat dokumentiert.
- Offene Punkte (vom `planner` zu klären, nicht zu erfinden): bereits vorbestimmte Schwellen/Presets für A29 im Repo, zweite OOT-Ticker-Festlegung, Verfügbarkeit der 15Min-/ml4t-Daten je Split.
