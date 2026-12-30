#!/usr/bin/env python3
"""A46 Stufe 3: Detaillierte SMA-Cross-Abstandsanalyse (Bins/Median/IQR/Basisrate)."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from a46_experiment import ensure_output_dir
from run_grid import load_all_series, PROXIMITY
from rsi_divergence import (
    analyze_sma_cross_distances,
    detect_divergences,
    sma_crosses,
    validate_a46_params,
)

LEAD_BINS = ((0, 5, "0-5"), (6, 10, "6-10"), (11, 20, "11-20"),
             (21, None, ">20"))


def _stats(values: List[int]) -> Dict[str, Any]:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return {"n": 0, "mean": None, "median": None, "q1": None,
                "q3": None, "iqr": None, "p10": None, "p25": None,
                "p50": None, "p75": None, "p90": None}
    q = np.percentile(arr, [10, 25, 50, 75, 90])
    return {
        "n": int(arr.size), "mean": float(np.mean(arr)),
        "median": float(q[2]), "q1": float(q[1]), "q3": float(q[3]),
        "iqr": float(q[3] - q[1]), "p10": float(q[0]), "p25": float(q[1]),
        "p50": float(q[2]), "p75": float(q[3]), "p90": float(q[4]),
    }


def _bins(values: List[int]) -> Dict[str, Dict[str, Any]]:
    arr = np.asarray(values, dtype=float)
    total = int(arr.size)
    out = {}
    for lo, hi, label in LEAD_BINS:
        if total == 0:
            count = 0
        elif hi is None:
            count = int(np.sum(arr >= lo))
        else:
            count = int(np.sum((arr >= lo) & (arr <= hi)))
        out[label] = {"count": count, "rate": float(count / total) if total else 0.0}
    return out


def _collect_for_series(high, low, close, cfg, cross) -> Dict[str, Any]:
    res = detect_divergences(high, low, close, cfg)
    n = len(close)
    cross_idx_all = np.where(cross != 0)[0]
    cross_idx_bull = np.where(cross == 1)[0]
    cross_idx_bear = np.where(cross == -1)[0]
    valid_idx = np.where(
        np.isfinite(np.asarray(res.rsi, dtype=float))) [0]
    # Einheitliche Basis: alle Bars ab genug Warmup (SMA-Cross gueltig).
    valid_idx = np.where(sma_crosses(close, cfg.sma_fast, cfg.sma_slow)["valid"])[0]

    def next_idx(t, idxs):
        pos = int(np.searchsorted(idxs, t, side="left"))
        return int(idxs[pos]) if pos < len(idxs) else None

    def prev_idx(t, idxs):
        pos = int(np.searchsorted(idxs, t, side="right")) - 1
        return int(idxs[pos]) if pos >= 0 else None

    def collect(idxs, cross_idx):
        leads, lags, near = [], [], []
        for t in idxs:
            t = int(t)
            nx = next_idx(t, cross_idx)
            pv = prev_idx(t, cross_idx)
            if nx is not None:
                leads.append(nx - t)
            if pv is not None:
                lags.append(t - pv)
            ds = []
            if nx is not None:
                ds.append(abs(nx - t))
            if pv is not None:
                ds.append(abs(t - pv))
            if ds:
                near.append(min(ds))
        return {"n": int(len(idxs)), "lead": leads, "lag": lags, "near": near}

    sig = res.signals
    bull_idx = np.where(sig > 0)[0]
    bear_idx = np.where(sig < 0)[0]
    sig_idx = np.where(sig != 0)[0]
    data = {
        "all": collect(sig_idx, cross_idx_all),
        "bull": collect(bull_idx, cross_idx_all),
        "bear": collect(bear_idx, cross_idx_all),
        "bull_matched": collect(bull_idx, cross_idx_bull),
        "bear_matched": collect(bear_idx, cross_idx_bear),
        "base": collect(valid_idx, cross_idx_all),
        "valid_bars": int(len(valid_idx)),
        "n_crosses": int(len(cross_idx_all)),
        "n_crosses_bull": int(len(cross_idx_bull)),
        "n_crosses_bear": int(len(cross_idx_bear)),
    }
    return data


def _empty_accum():
    groups = ("all", "bull", "bear", "bull_matched", "bear_matched", "base")
    return {
        **{group: {"n": 0, "lead": [], "lag": [], "near": []}
           for group in groups},
        "valid_bars": 0, "n_crosses": 0, "n_crosses_bull": 0,
        "n_crosses_bear": 0,
    }


def _accum(acc, data):
    for group in ("all", "bull", "bear", "bull_matched", "bear_matched", "base"):
        acc[group]["n"] += data[group]["n"]
        for key in ("lead", "lag", "near"):
            acc[group][key].extend(data[group][key])
    acc["valid_bars"] += data["valid_bars"]
    acc["n_crosses"] += data["n_crosses"]
    acc["n_crosses_bull"] += data["n_crosses_bull"]
    acc["n_crosses_bear"] += data["n_crosses_bear"]


def _finalize(acc) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "n_bars_valid": acc["valid_bars"],
        "n_crosses": acc["n_crosses"],
        "n_crosses_bull": acc["n_crosses_bull"],
        "n_crosses_bear": acc["n_crosses_bear"],
        "n_signals": int(acc["all"]["n"]),
        "proximity_bars": list(PROXIMITY),
        "groups": {},
    }
    base_near = acc["base"]["near"]
    for group in ("all", "bull", "bear", "bull_matched", "bear_matched"):
        near = acc[group]["near"]
        lead = acc[group]["lead"]
        prox = {}
        for k in PROXIMITY:
            hit = sum(1 for d in near if d <= k)
            rate = float(hit / len(near)) if near else 0.0
            base_hit = sum(1 for d in base_near if d <= k)
            base_rate = float(base_hit / len(base_near)) if base_near else 0.0
            prox[str(k)] = {
                "n": int(hit), "rate": rate, "base_rate": base_rate,
                "ratio": float(rate / base_rate) if base_rate > 0 else None,
            }
        out["groups"][group] = {
            "n_signals": int(acc[group]["n"]),
            "lead_before_cross": _stats(lead),
            "lag_since_cross": _stats(acc[group]["lag"]),
            "nearest_distance": _stats(near),
            "lead_bins": _bins(lead),
            "proximity": prox,
        }
    out["base"] = {
        "lead_before_cross": _stats(acc["base"]["lead"]),
        "nearest_distance": _stats(acc["base"]["near"]),
        "lead_bins": _bins(acc["base"]["lead"]),
        "proximity": {
            str(k): {
                "n": int(sum(1 for d in base_near if d <= k)),
                "rate": float(sum(1 for d in base_near if d <= k) / len(base_near))
                if base_near else 0.0,
            } for k in PROXIMITY
        },
    }
    return out


def run_sma_report(data_root: str, out_dir: Path, params: Dict[str, Any],
                   allow_overwrite: bool = False, log=print) -> Dict[str, Any]:
    out_dir = ensure_output_dir(out_dir, allow_overwrite=allow_overwrite)
    cfg = validate_a46_params(params)
    series = load_all_series(data_root)
    pooled = _empty_accum()
    by_tf: Dict[str, Any] = {}
    by_ticker: Dict[str, Any] = {}
    per_file = []
    for s in series:
        cr = sma_crosses(s["close"], cfg.sma_fast, cfg.sma_slow)
        data = _collect_for_series(s["high"], s["low"], s["close"], cfg, cr["cross"])
        _accum(pooled, data)
        _accum(by_tf.setdefault(s["timeframe"], _empty_accum()), data)
        _accum(by_ticker.setdefault(s["ticker"], _empty_accum()), data)
        block = analyze_sma_cross_distances(
            detect_divergences(s["high"], s["low"], s["close"], cfg).signals,
            cr["cross"], cr["valid"], proximity=PROXIMITY)
        per_file.append({
            "file": s["file"], "ticker": s["ticker"],
            "timeframe": s["timeframe"], "analysis": block,
        })
    result = {
        "params": cfg.to_a46_dict(),
        "sma_fast": cfg.sma_fast, "sma_slow": cfg.sma_slow,
        "n_csv": len(series),
        "pooled": _finalize(pooled),
        "by_timeframe": {tf: _finalize(acc) for tf, acc in sorted(by_tf.items())},
        "by_ticker": {tk: _finalize(acc) for tk, acc in sorted(by_ticker.items())},
        "per_file": per_file,
    }
    (out_dir / "sma_cross_report.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report_path = out_dir.parent / "reports" / "a46_sma_cross_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_render(result), encoding="utf-8")
    return result


def _fmt(v):
    return "–" if v is None else f"{v:.1f}"


def _render(result: Dict[str, Any]) -> str:
    p = result["params"]
    lines = [
        "# A46 – SMA-Cross-Abstandsanalyse zu RSI-Divergenzen",
        "",
        f"- Parameter: `{json.dumps(p, ensure_ascii=False)}`",
        f"- Datenbasis: {result['n_csv']} CSVs (11 Ticker × 5Min/15Min/1Hour), "
        f"SMA({result['sma_fast']}/{result['sma_slow']}), Crossovers kausal aus Bars ≤ t.",
        "- Abstand: `lead_before_cross = cross_index - signal_index` "
        "(positiv = Divergenz tritt **vor** dem Cross auf; 0 = gleiche Bar).",
        "- `nearest` = Abstand zum nächsten Cross in beide Richtungen; "
        "Basisrate = gleiche Verteilung über alle auswertbaren Bars ohne Signalbezug.",
        "- Ex-post-Zuordnung Signal→Cross ist zulässig; die Cross-Reihe selbst ist kausal.",
        "",
        "## Gepoolt (alle 33 CSVs)",
        "",
        "| Gruppe | n | Lead Median | IQR | P25 | P75 | ±5 Bars | ±10 Bars | ±20 Bars | Basis ±10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    pooled = result["pooled"]
    for grp, label in (("all", "Alle"), ("bull", "Bullisch"),
                       ("bear", "Bärisch"), ("bull_matched", "Bullisch (golden)"),
                       ("bear_matched", "Bärisch (death)")):
        g = pooled["groups"][grp]
        prox = g["proximity"]
        lines.append(
            f"| {label} | {g['n_signals']} | {_fmt(g['lead_before_cross']['median'])} | "
            f"{_fmt(g['lead_before_cross']['iqr'])} | "
            f"{_fmt(g['lead_before_cross']['p25'])} | "
            f"{_fmt(g['lead_before_cross']['p75'])} | "
            f"{prox['5']['rate']:.2%} | {prox['10']['rate']:.2%} | "
            f"{prox['20']['rate']:.2%} | {prox['10']['base_rate']:.2%} |"
        )
    lines += [
        "",
        "### Lead-Bins (Bars vor dem nächsten Cross), gepoolt",
        "",
        "| Gruppe | 0–5 | 6–10 | 11–20 | >20 |",
        "|---|---:|---:|---:|---:|",
    ]
    for grp, label in (("all", "Alle"), ("bull", "Bullisch"),
                       ("bear", "Bärisch"), ("bull_matched", "Bullisch (golden)"),
                       ("bear_matched", "Bärisch (death)")):
        bins = pooled["groups"][grp]["lead_bins"]
        lines.append(
            f"| {label} | {bins['0-5']['rate']:.2%} ({bins['0-5']['count']}) | "
            f"{bins['6-10']['rate']:.2%} ({bins['6-10']['count']}) | "
            f"{bins['11-20']['rate']:.2%} ({bins['11-20']['count']}) | "
            f"{bins['>20']['rate']:.2%} ({bins['>20']['count']}) |"
        )
    base_bins = pooled["base"]["lead_bins"]
    lines.append(
        f"| Basis (alle Bars) | {base_bins['0-5']['rate']:.2%} | "
        f"{base_bins['6-10']['rate']:.2%} | {base_bins['11-20']['rate']:.2%} | "
        f"{base_bins['>20']['rate']:.2%} |"
    )
    lines += [
        "",
        "## Pro Timeframe (alle Signale, ±Bars und Lead-Median)",
        "",
        "| Timeframe | Signale | Lead Median | IQR | ±5 | ±10 | ±20 | Basis ±10 | Ratio ±10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for tf, data in result["by_timeframe"].items():
        g = data["groups"]["all"]
        pr = g["proximity"]["10"]
        ratio = "–" if pr["ratio"] is None else f"{pr['ratio']:.2f}"
        lines.append(
            f"| {tf} | {g['n_signals']} | {_fmt(g['lead_before_cross']['median'])} | "
            f"{_fmt(g['lead_before_cross']['iqr'])} | "
            f"{g['proximity']['5']['rate']:.2%} | {pr['rate']:.2%} | "
            f"{g['proximity']['20']['rate']:.2%} | {pr['base_rate']:.2%} | {ratio} |"
        )
    lines += [
        "",
        "## Pro Ticker (alle Signale)",
        "",
        "| Ticker | Signale | Bull | Bär | Lead Median | IQR | ±10 | Basis ±10 | Ratio ±10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for tk, data in result["by_ticker"].items():
        ga = data["groups"]["all"]
        pr = ga["proximity"]["10"]
        ratio = "–" if pr["ratio"] is None else f"{pr['ratio']:.2f}"
        lines.append(
            f"| {tk} | {ga['n_signals']} | {data['groups']['bull']['n_signals']} | "
            f"{data['groups']['bear']['n_signals']} | "
            f"{_fmt(ga['lead_before_cross']['median'])} | "
            f"{_fmt(ga['lead_before_cross']['iqr'])} | {pr['rate']:.2%} | "
            f"{pr['base_rate']:.2%} | {ratio} |"
        )
    lines += [
        "",
        "Vollständige Einzeldatei-Auswertung: `sma_cross_report.json` (`per_file`).",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A46 SMA-Cross-Detailreport")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--data-root", default=os.path.abspath(
        os.path.join(Path(__file__).resolve().parent, "..", "..", "..")))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--params-json", default=None)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(argv)
    exp_dir = Path(args.exp_dir)
    out_dir = Path(args.out_dir) if args.out_dir else exp_dir / "results" / "sma_cross"
    params = None
    if args.params_json:
        data = json.loads(Path(args.params_json).read_text(encoding="utf-8"))
        params = data.get("params", data)
    if params is None:
        best = exp_dir / "results" / "run001" / "best_params.json"
        if best.is_file():
            params = json.loads(best.read_text(encoding="utf-8")).get("params")
    if params is None:
        params = {"rsi_period": 14, "lookback": 20, "min_gap": 5,
                  "mode": "regular", "tolerance": 2.0,
                  "price_tolerance_atr": 0.0, "atr_period": 14,
                  "sma_fast": 38, "sma_slow": 80}
    res = run_sma_report(args.data_root, out_dir, params,
                         allow_overwrite=args.allow_overwrite)
    print("A46 SMA-Cross-Report:", json.dumps(res["pooled"]["groups"]["all"]["proximity"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
