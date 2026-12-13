#!/usr/bin/env python3
"""A19.A-Vergleichsbericht: Lauf ``a19a_v7b_1h`` vs. Legacy ``v7b_v6mid_1h`` (A19).

Rein lesend gegenueber Bestands-Runs/-Reports. Legacy-Zahlen (Val/Test je
Ticker) stammen aus ``rl_trader/reports/v7_regime_atr_nvda_v.md`` (A19) und
werden hier als dokumentierte Konstanten gefuehrt, weil der v7b-Run-Ordner
in diesem Checkout nicht vorliegt (runs/ ist gitignored). Fehlende neue
Artefakte werden als Luecke ausgewiesen statt erfunden.

Ausgaben (deterministisch, keine Zeitstempel):
- reports/a19a_comparison_report.md
- results/a19a_hold_summary.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RL_DIR = HERE.parents[1]
REPO_ROOT = RL_DIR.parent
if str(RL_DIR) not in sys.path:
    sys.path.insert(0, str(RL_DIR))

import analyze_regime_atr as ara  # noqa: E402

TICKERS = ["NVDA", "V", "GOOG", "MSFT", "AMZN", "AAPL"]
SPLITS = ["val", "test", "oot"]

# A19-Legacy (v7b_v6mid_1h, rl_agent) aus v7_regime_atr_nvda_v.md:
# (return_pct, maxdd_pct, n, win_pct, avg_hold, ko, ko_rate_pct, be, fees, gross, net, fee/gross)
LEGACY_V7B = {
    "val": {
        "NVDA": (-3.84, 7.96, 12, 16.7, 11.0, 6, 50.0, 0, 180, -204, -384, 0.88),
        "V": (2.71, 3.37, 7, 57.1, 20.0, 0, 0.0, 2, 140, 411, 271, 0.34),
        "GOOG": (4.38, 3.00, 8, 50.0, 17.9, 4, 50.0, 1, 120, 558, 438, 0.22),
        "MSFT": (-1.03, 3.78, 8, 25.0, 10.4, 2, 25.0, 0, 140, 37, -103, 3.76),
        "AMZN": (7.85, 3.13, 9, 55.6, 15.2, 1, 11.1, 2, 170, 955, 785, 0.18),
        "AAPL": (0.0, 0.0, 0, 0.0, 0.0, 0, 0.0, 0, 0, 0, 0, 0.0),
    },
    "test": {
        "NVDA": (-7.27, 11.35, 12, 16.7, 15.2, 7, 58.3, 2, 170, -557, -727, 0.31),
        "V": (-4.94, 6.21, 9, 33.3, 9.6, 4, 44.4, 1, 140, -354, -494, 0.40),
        "GOOG": (-2.72, 5.43, 11, 36.4, 8.5, 3, 27.3, 2, 190, -82, -272, 2.32),
        "MSFT": (9.47, 2.68, 9, 88.9, 11.9, 0, 0.0, 6, 180, 1127, 947, 0.16),
        "AMZN": (7.24, 3.53, 10, 50.0, 11.8, 2, 20.0, 2, 180, 904, 724, 0.20),
        "AAPL": (0.0, 0.0, 0, 0.0, 0, 0.0, 0, 0, 0, 0, 0.0),
    },
}
# v7_variants_1h.md Abschnitt 4 (OOT-Net je Ticker, nur AAPL/NVDA/MSFT)
LEGACY_OOT_NET = {"AAPL": 1125, "NVDA": -245, "MSFT": 2251}

SMALL_N = 15


def _fmt(v, nd=2) -> str:
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return "-"


def _new_metrics(run_dir: Path, split: str, ticker: str):
    """(metrics|None, gap|None) — fehlende Splits bleiben Luecke."""
    inv = ara.run_artifact_inventory(run_dir, splits=[split])
    if not inv.get(split, {}).get("present"):
        # aggregate_ticker_metrics liefert bei fehlendem by_ticker Nullen;
        # deshalb vorher explizit pruefen (kein stiller Fallback).
        bt = run_dir / "eval" / f"by_ticker_{split}.csv"
        if str(run_dir / "eval") == str(run_dir) or not (run_dir / "eval").is_dir():
            alt = run_dir / f"by_ticker_{split}.csv"
            bt = alt if alt.exists() else bt
        if not bt.exists():
            return None, f"by_ticker_{split}.csv fehlt"
    try:
        return ara.aggregate_ticker_metrics(run_dir, split, ticker), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _hold_rows(run_dir: Path):
    rows = []
    for split in SPLITS:
        try:
            trades = ara.load_trades(run_dir, split)
        except Exception:
            continue
        ctx = ara.hold_vs_a30b_context(trades)
        groups = {
            "gesamt": ctx["overall"],
            "KO": ctx["ko"],
            "Non-KO": ctx["non_ko"],
        }
        for t in sorted(ctx.get("by_ticker", {})):
            g = ctx["by_ticker"][t]
            groups[f"{t} gesamt"] = g["overall"]
            groups[f"{t} KO"] = g["ko"]
            groups[f"{t} Non-KO"] = g["non_ko"]
        for name, s in groups.items():
            row = {"split": split, "gruppe": name, "n": s.get("n", 0),
                   "mean_hold": s.get("mean"), "median_hold": s.get("median"),
                   "min_hold": s.get("min"), "max_hold": s.get("max")}
            for h in (5, 8, 14, 20, 24):
                row[f"share_over_{h}h"] = ""
            rows.append((row, ctx))
        # Horizon-Anteile je Split (gesamt) als eigene Zeilen
        for h in sorted(ctx.get("shares_over_horizons", {})):
            s = ctx["shares_over_horizons"][h]
            rows.append(({"split": split, "gruppe": f"Anteil >{h}h ({s.get('label','')})",
                          "n": s.get("n", 0), "mean_hold": "",
                          "median_hold": "", "min_hold": "", "max_hold": "",
                          "share_over": s.get("share_over"),
                          "ko_share_over": s.get("ko_share_over"),
                          "n_over": s.get("n_over")}, ctx))
    return rows


def build_report(run_name: str = "a19a_v7b_1h", runs_root: Path | None = None) -> str:
    runs_root = runs_root or (RL_DIR / "runs")
    run_dir = runs_root / run_name
    lines = []
    lines.append(f"# A19.A: RL-Lauf `{run_name}` (v7b-Basis + A30/A30b) vs. Legacy `v7b_v6mid_1h` (A19)")
    lines.append("")
    lines.append("Isoliertes Experiment `rl_trader/experiments/20261213_a19a_rl_v7_a30b/`; "
                 "Core-Dateien (`env.py`, `train_rl.py`, `eval_rl.py`) und Bestands-Runs/-Reports "
                 "unveraendert (Nachweis: `verify_checksums.py`). Legacy-Zahlen Val/Test stammen "
                 "aus `rl_trader/reports/v7_regime_atr_nvda_v.md` (A19), OOT-Net aus "
                 "`v7_variants_1h.md` Abschnitt 4, weil die Run-Ordner in diesem Checkout "
                 "nicht vorliegen (`runs/` gitignored) — explizite Luecke, keine Rekonstruktion.")
    lines.append("")
    lines.append("## 1. Was im A19.A-Lauf anders ist (gegen v7b)")
    lines.append("")
    lines.append("- `max_hold_bars=20` aktive Handelsstunden auf 1Hour (A30b E7-1-Cap Lev20/30; "
                 "KO-p25 Lev30 = 23/24h) statt unbegrenzt.")
    lines.append("- Peak-/Giveback-Schutz schaerfer: `be_trigger_progress 0,33`, `trail_atr 0,75`, "
                 "`be_fee_cover_usd 30` (A19-H2; MFE->KO-p25 Lev40 1Hour = 8h).")
    lines.append("- Regime-Risiko-Linse als Gate: `gate_max_atr_pct 0,60`, `gate_min_ko_atr 1,5`, "
                 "`gate_max_dist_atr 2,5` mit Fallback 60x/30x (A19-H1).")
    lines.append("- Kombinierter Kandidaten-Lauf: Einzel-Effekte (Cap vs. BE vs. Gate) sind "
                 "nicht attribuierbar. Kein Richtungs-Flag in der Core-Env - Short-Risiko nur "
                 "deskriptiv ueber Gate/Cap adressiert.")
    lines.append("- Uebrigens wie v7b: `1Hour, ml4t, 200 $, 10 $/Order`, Mid-V6, BC-Warmstart, "
                 "100 Iterationen, Seed 42, Zertifikate 22/30/60/80.")
    lines.append("")

    run_exists = run_dir.is_dir()
    lines.append("## 2. Kennzahlen je Ticker & Split: A19.A neu vs. v7b Legacy")
    lines.append("")
    if not run_exists:
        lines.append(f"- Luecke: Neuer Run `{run_dir}` nicht vorhanden (Train/Eval noch nicht "
                     "ausgefuehrt oder anderer `--runs-root`). Neue Spalten daher 'n/v'.")
        lines.append("")
    for split in SPLITS:
        lines.append(f"### {split}")
        lines.append("")
        lines.append("| Ticker | n (neu/alt) | Net $ neu | Net $ alt | ΔNet $ | KO% neu | KO% alt | ØHold neu | ØHold alt | MaxDD% neu | Fees $ neu | Gross $ neu | Fee/Gross neu | Hinweis |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for t in TICKERS:
            legacy = LEGACY_V7B.get(split, {}).get(t)
            metrics, gap = (None, "Run fehlt") if not run_exists else _new_metrics(run_dir, split, t)
            if split == "oot" and metrics is not None:
                # AAPL ist OOT-Ticker des neuen Laufs; andere Ticker haben n=0-Zeilen.
                pass
            if metrics is None:
                alt_net = legacy[10] if legacy else LEGACY_OOT_NET.get(t, "n/v")
                alt_ko = f"{legacy[6]:.1f}" if legacy else "-"
                alt_hold = f"{legacy[4]:.1f}" if legacy else "-"
                lines.append(
                    f"| {t} | n/v | n/v | {alt_net} | n/v | n/v | {alt_ko} | - | {alt_hold} | "
                    f"- | - | - | - | Luecke: {gap} |")
                continue
            n_new = int(metrics["trade_count"])
            hint = "kleine Stichprobe" if 0 < n_new < SMALL_N else (
                "keine Trades/OOT-Luecke" if n_new == 0 else "")
            if legacy:
                d_net = metrics["net_pnl_usd"] - legacy[10]
                lines.append(
                    f"| {t} | {n_new}/{legacy[2]} | {metrics['net_pnl_usd']:.0f} | {legacy[10]} | "
                    f"{d_net:+.0f} | {metrics['ko_rate']*100:.1f} | {legacy[6]:.1f} | "
                    f"{metrics['avg_holding_bars']:.1f} | {legacy[4]:.1f} | "
                    f"{metrics['maxdd_pct']:.2f} | {metrics['fees_usd']:.0f} | "
                    f"{metrics['gross_pnl_usd']:.0f} | {metrics['fee_to_gross']:.2f} | {hint} |")
            else:
                alt_net = LEGACY_OOT_NET.get(t)
                lines.append(
                    f"| {t} | {n_new}/n/v | {metrics['net_pnl_usd']:.0f} | "
                    f"{alt_net if alt_net is not None else 'n/v'} | n/v | "
                    f"{metrics['ko_rate']*100:.1f} | - | {metrics['avg_holding_bars']:.1f} | - | "
                    f"{metrics['maxdd_pct']:.2f} | {metrics['fees_usd']:.0f} | "
                    f"{metrics['gross_pnl_usd']:.0f} | {metrics['fee_to_gross']:.2f} | {hint} |")
        lines.append("")

    lines.append("## 3. A30/A30b-Abgleich: Haltedauer, max_hold, Giveback/MFE, Short-Risiko")
    lines.append("")
    lines.append("- A30b-Anker (1Hour, aktive Handelsstunden): KO-p25 Lev40 long/short = 14/15h, "
                 "Lev30 = 23/24h; MFE->KO-p25 Lev40 = 8h; E7-1-Caps Lev20/30 = 20h, Lev40/50 = 5h "
                 "(Grid brutto ohne Kosten; 80x nicht gemessen).")
    lines.append("- Im neuen Lauf ist `holding_bars` per Konstruktion auf <=20 begrenzt "
                 "(`max_hold`-Exits in den Trade-Logs pruefbar); Anteile >14/>15/>24h sind "
                 "deshalb strukturelle Nullen fuer >20h und nur fuer <=20h interpretierbar.")
    lines.append("- Giveback-Warnung (A30b E7): Giveback-Regel schlaegt passives Halten brutto "
                 "deutlich, ist aber ohne Kosten gerechnet; im RL-Lauf mit 10 $/Order und "
                 "BE-Fee-Cover 30 $ gegenpruefen (Fee/Gross in Tabelle 2), kein blindes "
                 "Aussitzen und kein ueberenger Exit ohne diese Kostenpruefung.")
    lines.append("- Asymmetrie: 1Hour/Short und hohe Hebel bleiben A30b zufolge die "
                 "KO-gefaehrdetsten Gruppen; Richtungs-Splits der Haltedauer stehen in "
                 "`results/a19a_hold_summary.csv` bzw. im A19.A-Abschnitt von "
                 "`reports/a19a_hold_context.md` (analyze_regime_atr --include-a30b-context).")
    lines.append("")

    if run_exists:
        lines.append("### Haltedauer-Ausschnitt (gesamt, je Split)")
        lines.append("")
        lines.append("| Split | n | KO n | ØHold | Median | KO-ØHold | Anteil >14h | Anteil >20h |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for split in SPLITS:
            try:
                trades = ara.load_trades(run_dir, split)
            except Exception:
                lines.append(f"| {split} | n/v | n/v | n/v | n/v | n/v | n/v | n/v |")
                continue
            ctx = ara.hold_vs_a30b_context(trades)
            s14 = ctx["shares_over_horizons"].get(14, {})
            s20 = ctx["shares_over_horizons"].get(20, {})
            lines.append(
                f"| {split} | {ctx['overall']['n']} | {ctx['ko']['n']} | "
                f"{_fmt(ctx['overall']['mean'], 1)} | {_fmt(ctx['overall']['median'], 1)} | "
                f"{_fmt(ctx['ko']['mean'], 1)} | {_fmt(s14.get('share_over'), 3)} | "
                f"{_fmt(s20.get('share_over'), 3)} |")
        lines.append("")
        # Exit-Grund-Zaehler (max_hold-Wirkung direkt belegen)
        for split in ["test"]:
            try:
                trades = ara.load_trades(run_dir, split)
                counts = trades["exit_reason"].value_counts().to_dict() if "exit_reason" in trades else {}
                lines.append(f"- Exit-Gruende {split}: "
                             + ", ".join(f"`{k}`={int(v)}" for k, v in sorted(counts.items()))
                             + " (max_hold-Exits = direkt durch Cap 20h erzwungen).")
                lines.append("")
            except Exception:
                pass

    lines.append("## 4. Stichproben- & Risiko-Hinweis")
    lines.append("")
    lines.append("- Kleine n: NVDA/V je Split liegen im ein-/zweistelligen Bereich "
                 "(Legacy Test: NVDA n=12, V n=9). KO-Raten/ØHold sind Risiko-Linse und "
                 "beschreibend - keine statistisch gesicherten Timing-Signale; "
                 "Ticker ohne Trades (n=0) und fehlende Splits sind als Luecke markiert.")
    lines.append("- Legacy A19-Kernzahlen bleiben unveraendert Referenz: NVDA Test Net -727 $, "
                 "KO 7/12 = 58,3 %, Ø ATR-Pct KO 0,64 vs. Non-KO 0,41; V Test Net -494 $, "
                 "KO 4/9 = 44,4 %, Ø ATR-Pct KO 0,70 vs. Non-KO 0,50.")
    lines.append("- Serien-Zusammensetzung beachten: Legacy-v7b-Test = 6 Serien, "
                 "A19.A-Test/Val = 8 Serien (ohne OOT-Ticker AAPL, inkl. DIA/JNJ/JPM) - "
                 "Gesamt-Aggregate sind daher nicht 1:1 vergleichbar; massgeblich ist der "
                 "Per-Ticker-Vergleich in Abschnitt 2.")
    lines.append("")

    lines.append("## 5. Datenluecken (explizit, kein stiller Fallback)")
    lines.append("")
    lines.append("- `rl_trader/runs/` lag in diesem Checkout vor Start nicht vor "
                 "(`v7b_v6mid_1h`, `v7a_v6mid_1h`, `v7c_v6mid_1h`, `v6_mid_base` fehlen als "
                 "Run-Ordner) - Legacy-Vergleich ueber A19-Report-Aggregate.")
    lines.append("- v7c ohne `eval/` (A19-Befund). OOT-Widerspruch dokumentiert: "
                 "`v7_variants_1h.md` fuehrt OOT fuer AAPL/NVDA/MSFT (v7b-Net +1125/-245/+2251 $), "
                 "der A19-Report vermerkt 'OOT in v7b nur AAPL' - ohne Run-Ordner nicht "
                 "aufloesbar; A19.A-OOT ist nur AAPL (OOT-Default).")
    lines.append("- A30b deckt Hebel 20-50 ab; 80x-Horizonte werden extrapoliert/als Anker "
                 "genutzt, nicht als gemessene 80x-Werte.")
    lines.append("")

    lines.append("## 6. Reproduzierbarkeit & Zero-Touch")
    lines.append("")
    lines.append("```bash")
    lines.append("cd rl_trader && RL_DATA_ROOT=/tmp/opencode/a19a_data_root \\")
    lines.append("  python train_rl.py --env ko --profile ml4t --run-name a19a_v7b_1h \\")
    lines.append("    --timeframes 1Hour --mid-mode v6 --mid-target-exit --mr-only --variant v7b \\")
    lines.append("    --lev-gate --gate-min-ko-atr 1.5 --gate-max-atr-pct 0.6 --gate-max-dist-atr 2.5 \\")
    lines.append("    --be-trigger-progress 0.33 --be-fee-cover-usd 30 --trail-atr 0.75 --max-hold-bars 20 \\")
    lines.append("    --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --iterations 100 \\")
    lines.append("    --n-envs 8 --rollout 128 --episode-len 256 --seed 42 \\")
    lines.append("    --position-size 200 --trade-fee 10")
    lines.append("cd rl_trader && RL_DATA_ROOT=/tmp/opencode/a19a_data_root \\")
    lines.append("  python eval_rl.py --run-name a19a_v7b_1h --splits val,test,oot")
    lines.append("python rl_trader/experiments/20261213_a19a_rl_v7_a30b/make_a19a_report.py")
    lines.append("python rl_trader/experiments/20261213_a19a_rl_v7_a30b/verify_checksums.py")
    lines.append("cd rl_trader && python -m pytest -q")
    lines.append("```")
    lines.append("")
    lines.append("- Datenquelle isoliert: `ml4t_tol2` + `ml4t_opt/active` aus lokalem "
                 "`prepareTraining_all_20261129_0729.zip` nach `/tmp/opencode/a19a_data_root` "
                 "extrahiert (`raw_data` dorthin symlinkt, nur lesend genutzt).")
    lines.append("- Ohne `--allow-run-overwrite` bricht ein zweiter Train-Lauf auf denselben "
                 "Run-Namen ab (Overwrite-Guard der Core-CLI).")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A19.A-Vergleichsbericht (isoliert, lesend)")
    parser.add_argument("--run-name", default="a19a_v7b_1h")
    parser.add_argument("--runs-root", default=None)
    parser.add_argument("--output", default=str(HERE / "reports" / "a19a_comparison_report.md"))
    parser.add_argument("--hold-csv", default=str(HERE / "results" / "a19a_hold_summary.csv"))
    args = parser.parse_args(argv)

    runs_root = Path(args.runs_root) if args.runs_root else (RL_DIR / "runs")
    run_dir = runs_root / args.run_name
    report = build_report(args.run_name, runs_root)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")

    rows = _hold_rows(run_dir) if run_dir.is_dir() else []
    csv_path = Path(args.hold_csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["split", "gruppe", "n", "mean_hold", "median_hold", "min_hold",
                  "max_hold", "share_over", "ko_share_over", "n_over",
                  "share_over_5h", "share_over_8h", "share_over_14h",
                  "share_over_20h", "share_over_24h"]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row, _ctx in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    print(f"Wrote {out} and {csv_path} ({len(rows)} hold rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
