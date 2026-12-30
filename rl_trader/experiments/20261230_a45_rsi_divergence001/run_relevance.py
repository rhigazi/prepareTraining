#!/usr/bin/env python3
"""A45 Stufe 1: Relevanzstatistik ueber alle 33 Rohdaten-CSVs."""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from a45_experiment import DEFAULT_CANDIDATES, EXPERIMENT_ID, ensure_output_dir
from rsi_divergence import (
    DivergenceConfig,
    aggregate_relevance,
    detect_divergences,
    evaluate_divergence,
    validate_params,
)


def load_csv_ohlc(path: str):
    df = pd.read_csv(path)
    df["_t"] = pd.to_datetime(df["t"], utc=True, errors="coerce")
    df = df[df["_t"].notna()].sort_values("_t", kind="mergesort")
    df = df.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
    return (df["h"].to_numpy(float), df["l"].to_numpy(float),
            df["c"].to_numpy(float), len(df))


def run_relevance(exp_dir: Path, data_root: str, out_dir: Path,
                  allow_overwrite: bool = False) -> Dict[str, Any]:
    out_dir = ensure_output_dir(out_dir, allow_overwrite=allow_overwrite)
    raw_dir = os.path.join(data_root, "raw_data")
    paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    if len(paths) != 33:
        raise RuntimeError(f"Erwartet 33 CSVs in raw_data, gefunden {len(paths)}")
    candidates = [validate_params(dict(c)) for c in DEFAULT_CANDIDATES]
    all_results: Dict[str, Any] = {"experiment_id": EXPERIMENT_ID,
                                   "n_csv": len(paths), "candidates": {}}
    csv_rows: List[Dict[str, Any]] = []
    md_lines = [
        "# A45 – Relevanz von RSI-Divergenzen an Umkehrpunkten",
        "",
        "Wendepunkt-Definition: `swing_high_low` (window_left/right=6, "
        "min_move_atr=1.5, atr_period=14, Horizont=6 Bars).",
        "Alle 33 CSVs (11 Ticker × 5Min/15Min/1Hour), keine Rohdatenänderung.",
        "",
    ]
    for idx, cfg in enumerate(candidates):
        name = f"cand{idx}_{cfg.rsi_period}_{cfg.lookback}_{cfg.mode}"
        per_file = []
        per_tf: Dict[str, List[Dict[str, Any]]] = {}
        per_ticker: Dict[str, List[Dict[str, Any]]] = {}
        for path in paths:
            base = os.path.basename(path).replace("_tool.csv", "").replace(".csv", "")
            ticker, timeframe = base.split("_")[0], base.split("_")[1]
            high, low, close, n = load_csv_ohlc(path)
            stats = evaluate_divergence(high, low, close, cfg)
            stats["ticker"] = ticker
            stats["timeframe"] = timeframe
            stats["file"] = os.path.basename(path)
            stats["bars"] = n
            per_file.append(stats)
            per_tf.setdefault(timeframe, []).append(stats)
            per_ticker.setdefault(ticker, []).append(stats)
            csv_rows.append({
                "candidate": name, "file": os.path.basename(path),
                "ticker": ticker, "timeframe": timeframe, "bars": n,
                "n_bars_evaluated": stats["n_bars_evaluated"],
                "n_signals": stats["n_signals"], "n_bull": stats["n_bull"],
                "n_bear": stats["n_bear"], "hits": stats["hits"],
                "hit_rate": stats["hit_rate"], "base_rate": stats["base_rate"],
                "lift": stats["lift"], "pr_auc": stats["pr_auc"],
            })
        pooled = aggregate_relevance(per_file)
        by_tf = {tf: aggregate_relevance(items) for tf, items in sorted(per_tf.items())}
        by_ticker = {tk: aggregate_relevance(items)
                     for tk, items in sorted(per_ticker.items())}
        all_results["candidates"][name] = {
            "params": cfg.to_dict(), "pooled": pooled,
            "by_timeframe": by_tf, "by_ticker": by_ticker,
            "per_file": per_file,
        }
        lift_str = "–" if pooled["lift"] is None else f"{pooled['lift']:.3f}"
        md_lines += [
            f"## {name}",
            "",
            f"Parameter: `{json.dumps(cfg.to_dict(), ensure_ascii=False)}`",
            "",
            f"- Gepoolt: n_signals={pooled['n_signals']} (bull {pooled['n_bull']}, "
            f"bear {pooled['n_bear']}), Trefferquote={pooled['hit_rate']:.2%}, "
            f"Basisrate={pooled['base_rate']:.2%}, Lift={lift_str}, "
            f"PR-AUC={pooled['pr_auc']:.3f}, n_bars={pooled['n_bars_evaluated']}",
            "",
            "| Timeframe | Signale | Trefferquote | Basisrate | Lift | PR-AUC |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for tf, agg in by_tf.items():
            lf = "–" if agg["lift"] is None else f"{agg['lift']:.3f}"
            md_lines.append(
                f"| {tf} | {agg['n_signals']} | {agg['hit_rate']:.2%} | "
                f"{agg['base_rate']:.2%} | {lf} | {agg['pr_auc']:.3f} |")
        md_lines.append("")
    (out_dir / "relevance_pooled.json").write_text(
        json.dumps(all_results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with open(out_dir / "relevance_by_file.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    report_path = out_dir.parent / "reports" / "a45_relevance_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return all_results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A45 Relevanzstatistik ueber 33 CSVs")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--data-root", default=os.path.abspath(
        os.path.join(Path(__file__).resolve().parent, "..", "..", "..")))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(argv)
    exp_dir = Path(args.exp_dir)
    out_dir = Path(args.out_dir) if args.out_dir else exp_dir / "results" / "relevance"
    res = run_relevance(exp_dir, args.data_root, out_dir,
                        allow_overwrite=args.allow_overwrite)
    for name, data in res["candidates"].items():
        p = data["pooled"]
        print(f"{name}: n={p['n_signals']} hit={p['hit_rate']:.3f} "
              f"base={p['base_rate']:.3f} lift={p['lift']} pr_auc={p['pr_auc']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
