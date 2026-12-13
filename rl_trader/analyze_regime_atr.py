"""Lesende Regime-/ATR-Analyse für NVDA und V (Aufgabe A19).

Das Modul liest ausschließlich bereits erzeugte Run-Artefakte unter
``<runs-root>/<run-name>/eval/`` (by_ticker_*.csv, trades_*_rl_agent.csv,
eval_metrics.json) und erzeugt eine Markdown-Ausgabe mit Kennzahlen,
ATR-Perzentil-/MR-Ratio-Verteilungen, KO-vs-Non-KO-Statistiken und
Regime-Linse-Hypothesen. Es verändert keine Run-Verzeichnisse und führt
keine Trainings-/Eval-Läufe aus.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd


REQUIRED_TRADE_COLS = [
    "entry_atr_pct", "entry_mr_ratio", "min_ko_dist_atr", "knockout",
    "exit_reason", "be_stop_hit", "holding_bars", "net_pnl_usd",
]

TRADE_COLS = [
    "ticker", "timeframe", "entry_idx", "exit_idx", "entry_t", "exit_t",
    "direction", "cert_idx", "leverage", "requested_leverage", "size_idx",
    "size_fraction", "stake_usd", "remaining_stake_usd", "entry_price",
    "exit_price", "ko_level", "gross_pnl_usd", "fees_usd", "net_pnl_usd",
    "holding_bars", "knockout", "exit_reason", "be_stop_hit",
    "entry_mr_ratio", "entry_atr_pct", "min_ko_dist_atr", "entry_mid_target",
]

HERE = Path(__file__).resolve().parent
DEFAULT_REPORTS_DIR = HERE / "reports"


# ---------------------------------------------------------------------------
# Pfade / Loader
# ---------------------------------------------------------------------------

def _eval_dir(run_dir) -> Path:
    run_dir = Path(run_dir)
    if (run_dir / "eval").is_dir():
        return run_dir / "eval"
    return run_dir


def run_artifact_inventory(run_dir, splits=None) -> dict:
    """Inventar der Run-Artefakte je Split."""
    if splits is None:
        splits = ["val", "test", "oot"]
    eval_dir = _eval_dir(run_dir)
    out = {}
    for sp in splits:
        missing = []
        for name in (f"by_ticker_{sp}.csv", f"trades_{sp}_rl_agent.csv"):
            if not (eval_dir / name).exists():
                missing.append(name)
        # eval_metrics optional but checked
        if not (eval_dir / "eval_metrics.json").exists():
            missing.append("eval_metrics.json")
        out[sp] = {"present": len(missing) == 0, "missing": missing}
    return out


def validate_trade_schema(df: pd.DataFrame) -> dict:
    """Prüft Pflichtspalten und NaN-Zählungen."""
    missing = [c for c in REQUIRED_TRADE_COLS if c not in df.columns]
    nan_counts = {}
    for c in REQUIRED_TRADE_COLS:
        if c in df.columns:
            nan_counts[c] = int(df[c].isna().sum())
    return {"missing": missing, "nan_counts": nan_counts}


def load_trades(run_dir, split: str, method: str = "rl_agent") -> pd.DataFrame:
    eval_dir = _eval_dir(run_dir)
    path = eval_dir / f"trades_{split}_{method}.csv"
    if not path.exists():
        # fallback: trades_{split}.csv
        path2 = eval_dir / f"trades_{split}.csv"
        if path2.exists():
            path = path2
    df = pd.read_csv(path)
    return df


def load_by_ticker(run_dir, split: str) -> pd.DataFrame:
    eval_dir = _eval_dir(run_dir)
    path = eval_dir / f"by_ticker_{split}.csv"
    return pd.read_csv(path)


def aggregate_ticker_metrics(run_dir, split: str, ticker: str,
                             method: str = "rl_agent") -> dict:
    """Aggregiert AK-Metriken für einen Ticker aus by_ticker-CSV."""
    zero = {
        "ticker": ticker,
        "split": split,
        "method": method,
        "trade_count": 0,
        "return_pct": 0.0,
        "maxdd_pct": 0.0,
        "win_rate": 0.0,
        "ko_count": 0,
        "ko_rate": 0.0,
        "be_stop_count": 0,
        "be_stop_rate": 0.0,
        "fees_usd": 0.0,
        "gross_pnl_usd": 0.0,
        "net_pnl_usd": 0.0,
        "fee_to_gross": 0.0,
        "avg_holding_bars": 0.0,
    }
    try:
        bt = load_by_ticker(run_dir, split)
    except FileNotFoundError:
        return zero
    if bt is None or bt.empty:
        return zero
    sub = bt
    if "method" in sub.columns:
        sub = sub[sub["method"] == method]
    sub = sub[sub["ticker"] == ticker]
    if sub.empty:
        return zero
    r = sub.iloc[0]
    trades = int(r.get("trade_count", 0) or 0)
    kos = int(r.get("ko_count", 0) or 0)
    fees = float(r.get("fees_usd", 0.0) or 0.0)
    gross = float(r.get("gross_pnl_usd", 0.0) or 0.0)
    net = float(r.get("net_pnl_usd", 0.0) or 0.0)
    ftg = (fees / abs(gross)) if abs(gross) > 1e-9 else 0.0
    return {
        "ticker": ticker,
        "split": split,
        "method": method,
        "trade_count": trades,
        "win_rate": float(r.get("win_rate", 0.0) or 0.0),
        "ko_count": kos,
        "ko_rate": float(r.get("ko_rate", 0.0) or 0.0),
        "be_stop_count": int(r.get("be_stop_count", 0) or 0),
        "be_stop_rate": float(r.get("be_stop_rate", 0.0) or 0.0),
        "fees_usd": fees,
        "gross_pnl_usd": gross,
        "net_pnl_usd": net,
        "fee_to_gross": float(r.get("fee_to_gross", ftg) or ftg),
        "avg_holding_bars": float(r.get("avg_holding_bars", 0.0) or 0.0),
        "return_pct": float(r.get("mean_return", 0.0) or 0.0) * 100.0,
        "maxdd_pct": float(r.get("mean_max_drawdown", 0.0) or 0.0) * 100.0,
    }


# ---------------------------------------------------------------------------
# Bins / Statistik
# ---------------------------------------------------------------------------

def atr_pct_bins(df: pd.DataFrame):
    bins = [0.0, 0.25, 0.5, 0.75, 1.0, float("inf")]
    labels = ["[0.00, 0.25)", "[0.25, 0.50)", "[0.50, 0.75)", "[0.75, 1.00)", "[1.00, ∞)"]
    rows = []
    if df is None or (hasattr(df, "empty") and df.empty):
        for lab in labels:
            rows.append({"bin": lab, "trades": 0, "kos": 0, "ko_rate": 0.0,
                         "avg_hold": 0.0, "avg_net": 0.0})
        return pd.DataFrame(rows)
    for i in range(len(bins) - 1):
        lo, hi = bins[i], bins[i + 1]
        mask = (df["entry_atr_pct"] >= lo) & (df["entry_atr_pct"] < hi)
        g = df[mask]
        kos = int(g["knockout"].sum()) if "knockout" in g.columns else 0
        n = len(g)
        rows.append({
            "bin": labels[i],
            "trades": n,
            "kos": kos,
            "ko_rate": (kos / n) if n else 0.0,
            "avg_hold": float(g["holding_bars"].mean()) if (n and "holding_bars" in g.columns) else 0.0,
            "avg_net": float(g["net_pnl_usd"].mean()) if (n and "net_pnl_usd" in g.columns) else 0.0,
        })
    return pd.DataFrame(rows)


def mr_ratio_bins(df: pd.DataFrame):
    bins = [float("-inf"), 1.0, 2.0, 3.0, float("inf")]
    labels = ["(-∞, 1.0)", "[1.0, 2.0)", "[2.0, 3.0)", "[3.0, ∞)"]
    rows = []
    if df is None or (hasattr(df, "empty") and df.empty):
        for lab in labels:
            rows.append({"bin": lab, "trades": 0, "kos": 0, "ko_rate": 0.0,
                         "avg_hold": 0.0, "avg_net": 0.0})
        return pd.DataFrame(rows)
    for i in range(len(bins) - 1):
        lo, hi = bins[i], bins[i + 1]
        if lo == float("-inf"):
            mask = df["entry_mr_ratio"] < hi
        elif hi == float("inf"):
            mask = df["entry_mr_ratio"] >= lo
        else:
            mask = (df["entry_mr_ratio"] >= lo) & (df["entry_mr_ratio"] < hi)
        g = df[mask]
        kos = int(g["knockout"].sum()) if "knockout" in g.columns else 0
        n = len(g)
        rows.append({
            "bin": labels[i],
            "trades": n,
            "kos": kos,
            "ko_rate": (kos / n) if n else 0.0,
            "avg_hold": float(g["holding_bars"].mean()) if (n and "holding_bars" in g.columns) else 0.0,
            "avg_net": float(g["net_pnl_usd"].mean()) if (n and "net_pnl_usd" in g.columns) else 0.0,
        })
    return pd.DataFrame(rows)


def _group_stats(g: pd.DataFrame) -> dict:
    fields = ["entry_atr_pct", "entry_mr_ratio", "min_ko_dist_atr",
              "holding_bars", "entry_mid_target", "net_pnl_usd"]
    out = {"n": len(g)}
    for f in fields:
        if f in g.columns and len(g):
            out[f] = float(g[f].mean())
            out[f + "_mean"] = float(g[f].mean())
            out[f + "_median"] = float(g[f].median())
        else:
            out[f] = 0.0
            out[f + "_mean"] = 0.0
            out[f + "_median"] = 0.0
    return out


def ko_vs_nonko_summary(df: pd.DataFrame) -> dict:
    if df is None or (hasattr(df, "empty") and df.empty):
        empty = _group_stats(pd.DataFrame())
        return {"ko": dict(empty), "nonko": dict(empty)}
    ko_mask = df["knockout"].astype(bool) if "knockout" in df.columns else pd.Series(False, index=df.index)
    ko_g = df[ko_mask]
    nonko_g = df[~ko_mask]
    return {"ko": _group_stats(ko_g), "nonko": _group_stats(nonko_g)}


def classify_regime(atr_pct, dist80) -> str:
    try:
        a = float(atr_pct)
    except (TypeError, ValueError):
        a = 0.5
    try:
        d = float(dist80)
    except (TypeError, ValueError):
        d = 0.0
    if abs(d) > 3.0:
        return "erratic"
    if a <= 0.25:
        return "low_vol"
    if a > 0.8:
        return "high_vol"
    return "normal"


def ko_nonko_by_ticker(df: pd.DataFrame, tickers: Iterable[str]) -> pd.DataFrame:
    rows = []
    if df is None or (hasattr(df, "empty") and df.empty):
        for t in tickers:
            rows.append({"ticker": t, "n": 0, "n_ko": 0, "n_nonko": 0, "ko_rate": 0.0})
        # include unknown? no
        return pd.DataFrame(rows)
    for t in tickers:
        sub = df[df["ticker"] == t] if "ticker" in df.columns else df.iloc[0:0]
        ko = int(sub["knockout"].sum()) if (not sub.empty and "knockout" in sub.columns) else 0
        n = len(sub)
        rows.append({
            "ticker": t,
            "n": n,
            "n_ko": ko,
            "n_nonko": n - ko,
            "ko_rate": (ko / n) if n else 0.0,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# A19.A: Haltedauer-Kontext gegen A30/A30b-Horizonte (rein lesend)
# ---------------------------------------------------------------------------

# A30b-Befunde (1Hour, aktive Handelsstunden; hypothetische Einstiege
# je Bar, Hebel 20/30/40/50, ohne Kosten — keine 80x-Messung):
# - ko_trading_hours_p25: Lev40 long 14h / short 15h, Lev30 long 23h / short 24h
# - trading_hours_mfe_to_ko_p25 (Lev40 1Hour): 8h (Peak->KO-Fenster)
# - E7-1 empfohlene max_hold-Caps (Grid, brutto): Lev20/30 1Hour = 20 Kerzen,
#   Lev40/50 1Hour = 5 Kerzen
A30B_HORIZON_LABELS = {
    5: "E7-Grid-Cap Lev40/50 1Hour",
    8: "MFE->KO p25 Lev40 1Hour (Peak-Fenster)",
    14: "KO p25 Lev40 long 1Hour",
    15: "KO p25 Lev40 short 1Hour",
    20: "E7-1-Cap Lev20/30 1Hour (A19.A max_hold-Kandidat)",
    24: "KO p25 Lev30 short 1Hour",
}
DEFAULT_A30B_HORIZONS = sorted(A30B_HORIZON_LABELS)

_A30B_EMPTY_STATS = {"n": 0, "mean": None, "median": None, "min": None, "max": None}


def _hold_stats(values) -> dict:
    vals = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna()
    if vals.empty:
        return dict(_A30B_EMPTY_STATS)
    return {
        "n": int(len(vals)),
        "mean": float(vals.mean()),
        "median": float(vals.median()),
        "min": float(vals.min()),
        "max": float(vals.max()),
    }


def _direction_label(value) -> Optional[str]:
    if isinstance(value, str):
        v = value.strip().lower()
        if v.startswith("l") or v == "1":
            return "long"
        if v.startswith("s") or v == "-1":
            return "short"
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f > 0:
        return "long"
    if f < 0:
        return "short"
    return None


def hold_vs_a30b_context(trades_df, horizons=None) -> dict:
    """Haltedauer (``holding_bars``) KO vs. Non-KO im A30/A30b-Kontext.

    Rein lesend und fehlertolerant: fehlende Spalten/Daten liefern
    ``available=False`` plus dokumentierte ``gap`` statt Absturz oder
    stillschweigendem Fallback. Auf ``1Hour`` gilt 1 Bar = 1 aktive
    Handelsstunde (A30b: ``ko_trading_hours = bars * TF-Minuten / 60``);
    Kalenderzeit (Nacht/Wochenende inklusive) ist davon zu trennen.
    """
    if horizons is None:
        horizon_list = list(DEFAULT_A30B_HORIZONS)
    elif isinstance(horizons, dict):
        horizon_list = sorted(int(h) for h in horizons)
    else:
        horizon_list = sorted(int(h) for h in horizons)
    base = {
        "available": False,
        "gap": None,
        "overall": dict(_A30B_EMPTY_STATS),
        "ko": dict(_A30B_EMPTY_STATS),
        "non_ko": dict(_A30B_EMPTY_STATS),
        "by_ticker": {},
        "by_direction": {},
        "shares_over_horizons": {
            h: {"horizon_hours": h, "label": A30B_HORIZON_LABELS.get(h, ""),
                "n": 0, "n_over": 0, "share_over": 0.0,
                "ko_n": 0, "ko_n_over": 0, "ko_share_over": 0.0}
            for h in horizon_list
        },
        "horizons": {h: A30B_HORIZON_LABELS.get(h, "") for h in horizon_list},
        "notes": [
            "1Hour: 1 Bar = 1 aktive Handelsstunde (A30b ko_trading_hours); "
            "Kalenderzeit inkl. Nacht/Wochenende ist separat und nicht gleichzusetzen.",
            "A30b misst hypothetische Einstiege (Hebel 20-50, ohne Kosten/Spread); "
            "80x-Zertifikate sind dort nicht gemessen - Horizonte sind Anker, keine Garantie.",
            "Kurze Stichproben (n je Gruppe im Report): Regime-/Horizont-Aussagen "
            "sind Risiko-Linse, kein statistisch gesichertes Timing-Signal.",
        ],
    }
    if trades_df is None or not isinstance(trades_df, pd.DataFrame):
        base["gap"] = "kein Trade-DataFrame verfuegbar (None / falscher Typ)"
        return base
    missing = [c for c in ("holding_bars", "knockout") if c not in trades_df.columns]
    if missing:
        base["gap"] = f"fehlende Pflichtspalte(n): {', '.join(missing)}"
        return base

    holds = pd.to_numeric(trades_df["holding_bars"], errors="coerce")
    mask = holds.notna()
    df = trades_df.loc[mask].assign(_hold=holds[mask])
    ko_mask = df["knockout"].astype(bool)
    base["available"] = True
    base["overall"] = _hold_stats(df["_hold"])
    base["ko"] = _hold_stats(df.loc[ko_mask, "_hold"])
    base["non_ko"] = _hold_stats(df.loc[~ko_mask, "_hold"])

    if "ticker" in df.columns:
        for t in sorted(str(x) for x in df["ticker"].dropna().unique()):
            sub = df[df["ticker"].astype(str) == t]
            sub_ko = sub["knockout"].astype(bool)
            base["by_ticker"][t] = {
                "n": int(len(sub)),
                "overall": _hold_stats(sub["_hold"]),
                "ko": _hold_stats(sub.loc[sub_ko, "_hold"]),
                "non_ko": _hold_stats(sub.loc[~sub_ko, "_hold"]),
            }
    if "direction" in df.columns:
        labels = df["direction"].map(_direction_label)
        by_dir = {}
        for lab in ("long", "short"):
            sub = df[labels == lab]
            sub_ko = sub["knockout"].astype(bool)
            by_dir[lab] = {
                "n": int(len(sub)),
                "overall": _hold_stats(sub["_hold"]),
                "ko": _hold_stats(sub.loc[sub_ko, "_hold"]),
                "non_ko": _hold_stats(sub.loc[~sub_ko, "_hold"]),
            }
        base["by_direction"] = by_dir

    n_all = int(len(df))
    n_ko = int(ko_mask.sum())
    ko_holds = df.loc[ko_mask, "_hold"]
    for h in horizon_list:
        n_over = int((df["_hold"] > h).sum())
        ko_over = int((ko_holds > h).sum())
        base["shares_over_horizons"][h] = {
            "horizon_hours": h,
            "label": A30B_HORIZON_LABELS.get(h, ""),
            "n": n_all,
            "n_over": n_over,
            "share_over": (n_over / n_all) if n_all else 0.0,
            "ko_n": n_ko,
            "ko_n_over": ko_over,
            "ko_share_over": (ko_over / n_ko) if n_ko else 0.0,
        }
    return base


def _fmt_hold_stats(stats) -> str:
    def _f(v):
        return "-" if v is None else f"{float(v):.1f}"
    return (f"n={int(stats.get('n', 0))} | mean {_f(stats.get('mean'))} | "
            f"median {_f(stats.get('median'))} | min {_f(stats.get('min'))} | "
            f"max {_f(stats.get('max'))}")


def _a30b_context_lines(ctx: dict) -> list:
    lines = []
    lines.append("## A19.A: Haltedauer & A30/A30b-Kontext")
    lines.append("")
    lines.append("Handelsstunden statt Kalenderzeit (A30b): auf 1Hour ist 1 Bar = "
                 "1 aktive Handelsstunde; Nacht-/Wochenendluecken zaehlen nicht. "
                 "A30b-Horizonte stammen aus hypothetischen Einstiege (Hebel 20-50, "
                 "ohne Kosten); 80x ist dort nicht gemessen.")
    lines.append("")
    if not ctx.get("available"):
        lines.append(f"- Luecke (nicht verfuegbar): {ctx.get('gap')}")
        lines.append("")
        return lines
    lines.append("| Gruppe | Haltedauer (Bars = aktive Handelsstunden) |")
    lines.append("|---|---|")
    lines.append(f"| Gesamt | {_fmt_hold_stats(ctx['overall'])} |")
    lines.append(f"| KO | {_fmt_hold_stats(ctx['ko'])} |")
    lines.append(f"| Non-KO | {_fmt_hold_stats(ctx['non_ko'])} |")
    for t in sorted(ctx.get("by_ticker", {})):
        g = ctx["by_ticker"][t]
        lines.append(f"| {t} gesamt | {_fmt_hold_stats(g['overall'])} |")
        lines.append(f"| {t} KO | {_fmt_hold_stats(g['ko'])} |")
        lines.append(f"| {t} Non-KO | {_fmt_hold_stats(g['non_ko'])} |")
    lines.append("")
    lines.append("| Horizont (h) | A30b-Anker | n ueber Horizont | Anteil ueber | KO-Anteil ueber |")
    lines.append("|---:|---|---:|---:|---:|")
    for h in sorted(ctx.get("shares_over_horizons", {})):
        s = ctx["shares_over_horizons"][h]
        lines.append(f"| {h} | {s.get('label', '')} | {s['n_over']} | "
                     f"{s['share_over']:.3f} | {s['ko_share_over']:.3f} |")
    lines.append("")
    lines.append("- **max_hold-Kandidat (A19.A):** 20 aktive Handelsstunden "
                 "(E7-1-Cap Lev20/30 1Hour; KO-p25 Lev30 = 23/24h). Der "
                 "E7-Grid-Cap 5h fuer Lev40/50 wird nicht blind uebernommen "
                 "(hypothetische Einstiege ohne Gebuehren/Edge).")
    lines.append("- **Peak-/Giveback-Fenster:** MFE->KO p25 (Lev40 1Hour) = 8h; "
                 "wer den Peak verpasst, knockt bei einem Viertel der KO-Faelle "
                 "schon innerhalb dieses Fensters. Weder blind aussitzen noch "
                 "uebereng exiten: E7-Giveback-Regel ist brutto ohne Kosten "
                 "gerechnet und braucht die Fee-Pruefung im RL-Lauf.")
    lines.append("- **Asymmetrisches KO-Risiko:** 1Hour/Short und hohe Hebel "
                 "bleiben auch mit Giveback-Regel die KO-gefaehrdetsten Gruppen "
                 "(A30b E7-2); Regime-Labels sind Risiko-Linse, kein Timing-Signal.")
    lines.append("- **Stichproben-Vorsicht:** Kleine n (z. B. NVDA/V Test in v7b) "
                 "nicht als gesichertes Timing lesen; n je Gruppe steht oben.")
    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def _run_dir_from_name(runs_root, run_name):
    return Path(runs_root) / run_name


def write_analysis_outputs(df_or_run, output, tickers=None, include_hypotheses=False,
                          run_name=None, splits=None, runs_root=None,
                          include_a30b_context=False):
    """Flexibel: akzeptiert entweder ein Trades-DataFrame (tests) oder Run-Parameter."""
    # Determine if first arg is DataFrame
    if isinstance(df_or_run, pd.DataFrame):
        trades = df_or_run
        tickers = tickers or ["NVDA", "V"]
        # optional filter by ticker
        # Build markdown
        lines = []
        lines.append("# Regime- & ATR-Analyse")
        lines.append("")
        # overall ko summary
        s = ko_vs_nonko_summary(trades)
        lines.append("## KO vs. Non-KO (gesamt)")
        lines.append("")
        lines.append("| Gruppe | n | entry_atr_pct (mean) |")
        lines.append("|---|---:|---:|")
        lines.append(f"| KO | {s['ko']['n']} | {s['ko'].get('entry_atr_pct', 0.0):.3f} |")
        lines.append(f"| Non-KO | {s['nonko']['n']} | {s['nonko'].get('entry_atr_pct', 0.0):.3f} |")
        lines.append("")
        # per ticker
        if tickers:
            lines.append("## Ticker")
            lines.append("")
            for t in tickers:
                sub = trades[trades["ticker"] == t] if ("ticker" in trades.columns) else trades
                bins = atr_pct_bins(sub)
                lines.append(f"### {t}")
                lines.append("")
                lines.append("| Bin | Trades | KOs | KO-Rate |")
                lines.append("|---|---:|---:|---:|")
                for _, b in bins.iterrows():
                    lines.append(f"| {b['bin']} | {int(b['trades'])} | {int(b['kos'])} | {b['ko_rate']:.3f} |")
                lines.append("")
        if include_hypotheses:
            lines.append("## Regime-Linse & Schwellen-Hypothesen")
            lines.append("")
            lines.append("1. V7A Gate: gate_max_atr_pct 0.80→0.60, gate_min_ko_atr 1.0→1.5, "
                         "gate_max_dist_atr 3.0→2.5.")
            lines.append("2. V7B BE/Trail: be_trigger_progress 0.50→0.33, trail_atr 1.0→0.75, "
                         "be_fee_cover_usd 20→30.")
            lines.append("3. V7C Kombination: verschärfte Gate-Schwellen + schnellerer BE/Trail + "
                         "ticker-spezifischer Regime-Filter.")
            lines.append("")
        if include_a30b_context:
            lines.extend(_a30b_context_lines(hold_vs_a30b_context(trades)))
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text("\n".join(lines), encoding="utf-8")
        return Path(output)

    # Run-based mode
    runs_root = runs_root or HERE / "runs"
    run_name = run_name or "v7b_v6mid_1h"
    splits = splits or ["val", "test"]
    tickers = tickers or ["NVDA", "V", "GOOG", "MSFT", "AMZN", "AAPL"]
    run_dir = _run_dir_from_name(runs_root, run_name)
    # Build report like before (concise)
    lines = []
    lines.append(f"# Regime- & ATR-Analyse — Run `{run_name}`")
    lines.append("")
    # inventory
    lines.append("## 1. Dateninventur")
    lines.append("")
    inv = run_artifact_inventory(run_dir, splits=splits)
    for sp in splits:
        lines.append(f"- {sp}: present={inv[sp]['present']}, missing={inv[sp]['missing']}")
    lines.append("")
    lines.append("## 2. Kennzahlen je Ticker (rl_agent)")
    lines.append("")
    for sp in splits:
        lines.append(f"### {sp}")
        lines.append("")
        lines.append("| Ticker | Return % | MaxDD % | Trades | Win% | ØHold | KOs | KO% | BE-Stops | Fees $ | Gross $ | Net $ | Fee/Gross |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for t in tickers:
            m = aggregate_ticker_metrics(run_dir, sp, t)
            lines.append(
                f"| {t} | {m['return_pct']:.2f} | {m['maxdd_pct']:.2f} | {m['trade_count']} | "
                f"{m['win_rate']*100:.1f} | {m['avg_holding_bars']:.1f} | {m['ko_count']} | "
                f"{m['ko_rate']*100:.1f} | {m['be_stop_count']} | {m['fees_usd']:.0f} | "
                f"{m['gross_pnl_usd']:.0f} | {m['net_pnl_usd']:.0f} | {m['fee_to_gross']:.2f} |")
        lines.append("")
    # ATR bins for NVDA, V
    for t in ["NVDA", "V"]:
        if t not in tickers:
            continue
        lines.append(f"## 3. {t}: ATR-Perzentil-Verteilung (KO vs. Non-KO)")
        lines.append("")
        for sp in splits:
            try:
                tr = load_trades(run_dir, sp)
            except Exception:
                continue
            sub = tr[tr["ticker"] == t] if (tr is not None and not tr.empty) else None
            lines.append(f"### {sp}")
            lines.append("")
            lines.append("**ATR-Perzentil-Bins (entry_atr_pct):**")
            lines.append("")
            lines.append("| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |")
            lines.append("|---|---:|---:|---:|---:|---:|")
            for _, b in atr_pct_bins(sub).iterrows():
                lines.append(f"| {b['bin']} | {int(b['trades'])} | {int(b['kos'])} | {b['ko_rate']:.3f} | "
                             f"{b['avg_hold']:.1f} | {b['avg_net']:.0f} |")
            lines.append("")
            lines.append("**MR-Ratio-Bins (entry_mr_ratio):**")
            lines.append("")
            lines.append("| Bin | Trades | KOs | KO-Rate | ØHold | ØNet $ |")
            lines.append("|---|---:|---:|---:|---:|---:|")
            for _, b in mr_ratio_bins(sub).iterrows():
                lines.append(f"| {b['bin']} | {int(b['trades'])} | {int(b['kos'])} | {b['ko_rate']:.3f} | "
                             f"{b['avg_hold']:.1f} | {b['avg_net']:.0f} |")
            lines.append("")
            s = ko_vs_nonko_summary(sub)
            lines.append("**KO vs. Non-KO:**")
            lines.append("")
            lines.append(f"| Kennzahl | KO (n={s['ko']['n']}) | Non-KO (n={s['nonko']['n']}) |")
            lines.append("|---|---:|---:|")
            for f in ["entry_atr_pct", "entry_mr_ratio", "min_ko_dist_atr", "holding_bars"]:
                lines.append(f"| {f} (mean) | {s['ko'].get(f+'_mean', s['ko'].get(f,0.0)):.3f} | "
                             f"{s['nonko'].get(f+'_mean', s['nonko'].get(f,0.0)):.3f} |")
            lines.append("")
    if include_hypotheses:
        lines.append("## 4. Regime-Linse & Schwellen-Hypothesen")
        lines.append("")
        lines.append("1. V7A Gate (NVDA/V): gate_max_atr_pct 0.80→0.60; gate_min_ko_atr 1.0→1.5; "
                     "gate_max_dist_atr 3.0→2.5.")
        lines.append("2. V7B BE/Trail (NVDA/V): be_trigger_progress 0.50→0.33; trail_atr 1.0→0.75; "
                     "be_fee_cover_usd 20→30.")
        lines.append("3. V7C Kombination: verschärfte Gate-Schwellen + schnellerer BE/Trail + "
                     "ticker-spezifischer Regime-Filter.")
        lines.append("")
    if include_a30b_context:
        _ctx_frames = []
        for sp in splits:
            try:
                _t = load_trades(run_dir, sp)
            except Exception:
                continue
            if _t is not None and not _t.empty:
                _ctx_frames.append(_t)
        _ctx_df = pd.concat(_ctx_frames, ignore_index=True) if _ctx_frames else None
        lines.extend(_a30b_context_lines(hold_vs_a30b_context(_ctx_df)))
    lines.append("## 5. Lücken / Hinweise")
    lines.append("")
    lines.append("- v6_mid_base-Run ist in `rl_trader/runs/` nicht vorhanden; Vergleich nutzt Report-Aggregate (A15).")
    lines.append("- v7c-Run `v7c_v6mid_1h` hat keinen `eval/`-Ordner; OOT für NVDA/V liegt nicht vor.")
    lines.append("- Stichproben klein (NVDA n=24 Trades Val+Test); Aussagen vorsichtig interpretieren.")
    lines.append("")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(lines), encoding="utf-8")
    return Path(output)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Regime-/ATR-Analyse (A19)")
    parser.add_argument("--run-name", default="v7b_v6mid_1h")
    parser.add_argument("--runs-root", default=None)
    parser.add_argument("--splits", default="val,test")
    parser.add_argument("--tickers", default="NVDA,V,GOOG,MSFT,AMZN,AAPL")
    parser.add_argument("--output", default=None)
    parser.add_argument("--include-a30b-context", action="store_true",
                        help="A19.A-Abschnitt: Haltedauer vs. A30/A30b-Horizonte (max_hold, MFE/Giveback).")
    args = parser.parse_args()

    runs_root = Path(args.runs_root) if args.runs_root else (HERE / "runs")
    splits = [s.strip() for s in args.splits.split(",") if s.strip()]
    tickers = [t.strip() for t in args.tickers.split(",") if t.strip()]
    if args.output:
        output = Path(args.output)
    else:
        output = HERE / "reports" / "v7_regime_atr_nvda_v.md"
    write_analysis_outputs(
        None, output, tickers=tickers, include_hypotheses=True,
        run_name=args.run_name, splits=splits, runs_root=runs_root,
        include_a30b_context=args.include_a30b_context)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()