#!/usr/bin/env python3
"""A46 Stufe 1: Parametergitter-Relevanz + SMA(38/80)-Cross-Abstandsstatistik."""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from a46_experiment import EXPERIMENT_ID, GRID_LOOKBACKS, GRID_RSI_PERIODS, ensure_output_dir
from rsi_divergence import (
    aggregate_relevance,
    aggregate_sma_cross_blocks,
    analyze_sma_cross_distances,
    detect_divergences,
    evaluate_divergence,
    sma_crosses,
    validate_a46_params,
)

OOT_TICKERS = ("AAPL",)
MIN_IDX = 100
PROXIMITY = (5, 10, 20)

_WORKER_SERIES: List[Dict[str, Any]] = []
_WORKER_CROSSES: Dict[str, np.ndarray] = {}


def load_all_series(data_root: str) -> List[Dict[str, Any]]:
    raw_dir = Path(data_root) / "raw_data"
    paths = sorted(raw_dir.glob("*.csv"))
    if len(paths) != 33:
        raise RuntimeError(f"Erwartet 33 CSVs in raw_data, gefunden {len(paths)}")
    out = []
    for path in paths:
        df = pd.read_csv(path)
        df["_t"] = pd.to_datetime(df["t"], utc=True, errors="coerce")
        df = df[df["_t"].notna()].sort_values("_t", kind="mergesort")
        df = df.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
        parts = path.name.replace("_tool.csv", "").replace(".csv", "").split("_")
        ticker, timeframe = parts[0], parts[1]
        high = df["h"].to_numpy(float)
        low = df["l"].to_numpy(float)
        close = df["c"].to_numpy(float)
        n = len(close)
        train_end = max(MIN_IDX + 10, int(n * 0.70))
        val_end = max(train_end + 10, int(n * 0.85))
        val_end = min(val_end, n - 1)
        train_end = min(train_end, val_end - 1)
        out.append({
            "path": path, "file": path.name, "ticker": ticker,
            "timeframe": timeframe, "high": high, "low": low, "close": close,
            "n": n, "train_end": train_end, "val_end": val_end,
            "is_oot": ticker in OOT_TICKERS,
        })
    return out


def _grid_configs() -> List[Dict[str, Any]]:
    base = {
        "min_gap": 5, "mode": "regular", "tolerance": 2.0,
        "price_tolerance_atr": 0.0, "atr_period": 14,
        "sma_fast": 38, "sma_slow": 80,
    }
    configs = []
    for rsi in GRID_RSI_PERIODS:
        for lb in GRID_LOOKBACKS:
            configs.append(validate_a46_params(
                {"rsi_period": int(rsi), "lookback": int(lb), **base}).to_dict())
    return configs


def _cross_summary_row(sig: np.ndarray, cross: np.ndarray,
                       valid: np.ndarray) -> Dict[str, Any]:
    block = analyze_sma_cross_distances(sig, cross, valid, proximity=PROXIMITY)
    row = {
        "cross_n_crosses": block["n_crosses"],
        "cross_n_crosses_bull": block["n_crosses_bull"],
        "cross_n_crosses_bear": block["n_crosses_bear"],
        "cross_lead_median_all": block["all"]["lead_before_cross"]["median"],
        "cross_lead_iqr_all": block["all"]["lead_before_cross"]["iqr"],
        "cross_lead_median_bull": block["bull"]["lead_before_cross"]["median"],
        "cross_lead_median_bear": block["bear"]["lead_before_cross"]["median"],
        "cross_nearest_median_all": block["all"]["nearest_distance"]["median"],
        "cross_base_nearest_median": block["all"]["base_nearest_distance"]["median"],
    }
    for k in PROXIMITY:
        pr = block["all"]["proximity"][str(k)]
        row[f"cross_within_{k}_rate"] = pr["rate"]
        row[f"cross_within_{k}_base_rate"] = pr["base_rate"]
        row[f"cross_within_{k}_ratio"] = pr["ratio"]
        for grp in ("bull", "bear"):
            row[f"cross_within_{k}_{grp}_rate"] = block[grp]["proximity"][str(k)]["rate"]
    return row


def _init_worker(data_root: str) -> None:
    global _WORKER_SERIES, _WORKER_CROSSES
    _WORKER_SERIES = load_all_series(data_root)
    _WORKER_CROSSES = {}
    for s in _WORKER_SERIES:
        cr = sma_crosses(s["close"], 38, 80)
        _WORKER_CROSSES[s["file"]] = cr["cross"]
        s["cross_valid"] = cr["valid"]


def _process_combo(cfg_dict: Dict[str, Any]) -> Tuple[str, Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    cfg = validate_a46_params(cfg_dict)
    name = f"rsi{cfg.rsi_period}_lb{cfg.lookback}"
    per_file_stats = []
    per_tf: Dict[str, List[Dict[str, Any]]] = {}
    per_ticker: Dict[str, List[Dict[str, Any]]] = {}
    val_items = []
    cross_blocks = []
    cross_by_tf: Dict[str, List[Dict[str, Any]]] = {}
    cross_by_ticker: Dict[str, List[Dict[str, Any]]] = {}
    local_file_rows: List[Dict[str, Any]] = []
    local_tf_rows: List[Dict[str, Any]] = []
    for s in _WORKER_SERIES:
        cross = _WORKER_CROSSES[s["file"]]
        res = detect_divergences(s["high"], s["low"], s["close"], cfg)
        stats = evaluate_divergence(s["high"], s["low"], s["close"], cfg,
                                    divergence=res)
        stats["ticker"] = s["ticker"]
        stats["timeframe"] = s["timeframe"]
        stats["file"] = s["file"]
        stats["bars"] = s["n"]
        per_file_stats.append(stats)
        per_tf.setdefault(s["timeframe"], []).append(stats)
        per_ticker.setdefault(s["ticker"], []).append(stats)
        cross_block = analyze_sma_cross_distances(
            res.signals, cross, s["cross_valid"], proximity=PROXIMITY)
        cross_blocks.append(cross_block)
        cross_by_tf.setdefault(s["timeframe"], []).append(cross_block)
        cross_by_ticker.setdefault(s["ticker"], []).append(cross_block)
        row = {
            "combo": name, "rsi_period": cfg.rsi_period,
            "lookback": cfg.lookback, "file": s["file"],
            "ticker": s["ticker"], "timeframe": s["timeframe"],
            "bars": s["n"], "n_bars_evaluated": stats["n_bars_evaluated"],
            "n_signals": stats["n_signals"], "n_bull": stats["n_bull"],
            "n_bear": stats["n_bear"], "hits": stats["hits"],
            "hit_rate": stats["hit_rate"], "base_rate": stats["base_rate"],
            "lift": stats["lift"], "pr_auc": stats["pr_auc"],
        }
        row.update(_cross_summary_row(res.signals, cross, s["cross_valid"]))
        local_file_rows.append(row)
        if not s["is_oot"] and s["val_end"] > s["train_end"]:
            sl = slice(s["train_end"], s["val_end"])
            vstats = evaluate_divergence(
                s["high"][sl], s["low"][sl], s["close"][sl], cfg)
            vstats["ticker"] = s["ticker"]
            vstats["timeframe"] = s["timeframe"]
            val_items.append(vstats)
    pooled = aggregate_relevance(per_file_stats)
    by_tf = {tf: aggregate_relevance(items) for tf, items in sorted(per_tf.items())}
    by_ticker = {tk: aggregate_relevance(items)
                 for tk, items in sorted(per_ticker.items())}
    val_pooled = aggregate_relevance(val_items)
    cross_summary = {
        "pooled": aggregate_sma_cross_blocks(cross_blocks),
        "by_timeframe": {tf: aggregate_sma_cross_blocks(items)
                         for tf, items in sorted(cross_by_tf.items())},
        "by_ticker": {tk: aggregate_sma_cross_blocks(items)
                      for tk, items in sorted(cross_by_ticker.items())},
    }
    combo = {
        "params": cfg.to_a46_dict(),
        "pooled": pooled,
        "pooled_validation": val_pooled,
        "by_timeframe": by_tf,
        "by_ticker": by_ticker,
        "sma_cross": cross_summary,
    }
    for tf, agg in by_tf.items():
        local_tf_rows.append({
            "combo": name, "rsi_period": cfg.rsi_period,
            "lookback": cfg.lookback, "timeframe": tf,
            "n_signals": agg["n_signals"], "n_bull": agg["n_bull"],
            "n_bear": agg["n_bear"], "hit_rate": agg["hit_rate"],
            "base_rate": agg["base_rate"], "lift": agg["lift"],
            "pr_auc": agg["pr_auc"], "n_bars": agg["n_bars_evaluated"],
        })
    return name, combo, local_file_rows, local_tf_rows


def run_grid(exp_dir: Path, data_root: str, out_dir: Path,
             allow_overwrite: bool = False, workers: int = 0, log=print) -> Dict[str, Any]:
    out_dir = ensure_output_dir(out_dir, allow_overwrite=allow_overwrite)
    series = load_all_series(data_root)
    configs = _grid_configs()
    n_workers = workers or min(2, os.cpu_count() or 1)
    log(f"A46 Gitter: {len(configs)} Kombinationen x {len(series)} CSVs "
        f"(workers={n_workers}) ...")
    combos: Dict[str, Any] = {}
    file_rows: List[Dict[str, Any]] = []
    tf_rows: List[Dict[str, Any]] = []
    if n_workers > 1:
        ctx = multiprocessing.get_context("fork")
        with ctx.Pool(processes=n_workers, initializer=_init_worker,
                      initargs=(data_root,)) as pool:
            results = pool.imap(_process_combo, configs)
            for i, (name, combo, rows, trows) in enumerate(results, 1):
                combos[name] = combo
                file_rows.extend(rows)
                tf_rows.extend(trows)
                if i % 5 == 0 or i == len(configs):
                    log(f"  {i}/{len(configs)} fertig ({name})")
    else:
        _init_worker(data_root)
        for i, cfg_dict in enumerate(configs, 1):
            name, combo, rows, trows = _process_combo(cfg_dict)
            combos[name] = combo
            file_rows.extend(rows)
            tf_rows.extend(trows)
            if i % 5 == 0 or i == len(configs):
                log(f"  {i}/{len(configs)} fertig ({name})")

    ranking = sorted(
        (
            {
                "combo": name,
                "params": data["params"],
                "val_hit_rate": data["pooled_validation"]["hit_rate"],
                "val_base_rate": data["pooled_validation"]["base_rate"],
                "val_lift": data["pooled_validation"]["lift"],
                "val_pr_auc": data["pooled_validation"]["pr_auc"],
                "val_n_signals": data["pooled_validation"]["n_signals"],
                "pooled_lift": data["pooled"]["lift"],
                "pooled_pr_auc": data["pooled"]["pr_auc"],
                "pooled_hit_rate": data["pooled"]["hit_rate"],
                "pooled_n_signals": data["pooled"]["n_signals"],
            }
            for name, data in combos.items()
        ),
        key=lambda r: (
            (r["val_lift"] if r["val_lift"] is not None else -1.0),
            r["val_pr_auc"], r["val_hit_rate"], r["combo"],
        ),
        reverse=True,
    )
    output = {
        "experiment_id": EXPERIMENT_ID,
        "n_csv": len(series),
        "grid": {
            "lookbacks": list(GRID_LOOKBACKS),
            "rsi_periods": list(GRID_RSI_PERIODS),
            "sma_fast": 38, "sma_slow": 80,
        },
        "ranking_validation": ranking,
        "combos": combos,
    }
    (out_dir / "grid_pooled.json").write_text(
        json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_csv(out_dir / "grid_by_file.csv", file_rows)
    _write_csv(out_dir / "grid_by_timeframe.csv", tf_rows)
    report_path = out_dir.parent / "reports" / "a46_grid_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_render_grid_report(output), encoding="utf-8")
    return output


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _render_grid_report(output: Dict[str, Any]) -> str:
    lines = [
        "# A46 – Parametergitter: Relevanz und Auswahl auf Validation",
        "",
        f"- Datenbasis: {output['n_csv']} CSVs (11 Ticker × 5Min/15Min/1Hour).",
        f"- Gitter: lookback {output['grid']['lookbacks']}, "
        f"rsi_period {output['grid']['rsi_periods']}, mode regular, tolerance 2.0, "
        "SMA 38/80.",
        "- Auswahl ausschließlich auf **Validation** (OOT-Ticker AAPL ausgeschlossen);",
        "  Test/OOT dienen nur der einmaligen Bewertung.",
        "",
        "## Top-Kombinationen (validiert nach Lift, PR-AUC, Trefferquote)",
        "",
        "| Rang | Kombination | Val Signale | Val Treffer | Val Basis | Val Lift | Val PR-AUC | Pooled Signale | Pooled Lift | Pooled PR-AUC |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in enumerate(output["ranking_validation"][:15], 1):
        lift = "–" if r["val_lift"] is None else f"{r['val_lift']:.3f}"
        lines.append(
            f"| {i} | {r['combo']} | {r['val_n_signals']} | "
            f"{r['val_hit_rate']:.2%} | {r['val_base_rate']:.2%} | {lift} | "
            f"{r['val_pr_auc']:.3f} | {r['pooled_n_signals']} | "
            f"{r['pooled_lift']:.3f} | {r['pooled_pr_auc']:.3f} |"
        )
    lines += [
        "",
        "## SMA(38/80)-Cross-Abstand (gepoolt über alle 33 CSVs, je Kombination)",
        "",
        "| Kombination | Crosses | ±5 Bars | ±10 Bars | ±20 Bars | Basis ±10 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, data in list(output["combos"].items()):
        pr = data["sma_cross"]["pooled"]["proximity"]
        lines.append(
            f"| {name} | {data['sma_cross']['pooled']['n_crosses']} | "
            f"{pr['5']['all']['rate']:.2%} | "
            f"{pr['10']['all']['rate']:.2%} | {pr['20']['all']['rate']:.2%} | "
            f"{pr['10']['all']['base_rate']:.2%} |"
        )
    lines += [
        "",
        "## Hinweise",
        "",
        "- Vollständige Dateien: `grid_pooled.json`, `grid_by_file.csv`, "
        "`grid_by_timeframe.csv`.",
        "- Exakte gepoolte Lead-Verteilungen (Median/IQR/Perzentile/Bins) je "
        "bester Konfiguration: siehe `a46_sma_cross_report.md`.",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A46 Parametergitter-Relevanz")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--data-root", default=os.path.abspath(
        os.path.join(Path(__file__).resolve().parent, "..", "..", "..")))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(argv)
    exp_dir = Path(args.exp_dir)
    out_dir = Path(args.out_dir) if args.out_dir else exp_dir / "results" / "grid"
    res = run_grid(exp_dir, args.data_root, out_dir,
                   allow_overwrite=args.allow_overwrite, workers=args.workers)
    top = res["ranking_validation"][0]
    print(f"A46 Gitter fertig: {len(res['combos'])} Kombinationen; "
          f"Top-Validation: {top['combo']} lift={top['val_lift']} "
          f"pr_auc={top['val_pr_auc']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
