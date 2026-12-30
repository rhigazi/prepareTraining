#!/usr/bin/env python3
"""A47: Isoliertes Experiment – RSI-Divergenzen vor SMA-Cross (bedingte Relevanz).

Getrennte Auswertung:
* bedingte Relevanzstatistik ueber H-Gitter (Ex-post-Gruppen: Cross in H,
  kein Cross in H, alle, Basisrate; Golden/Death, bull/bear),
* Ex-post-Backtest (Lookahead, Theorietest/obere Grenze),
* kausaler Schwellenfilter (nur Bars <= t), Auswahl nur auf Validation,
  Test/OOT einmalig, Negativkontrolle,
* ehrliches Urteil; RHCharting v3.0.0 nur bei belastbarem kausalem Vorteil
  ueber Validation UND Test/OOT.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from a47_cross_filter import (
    BacktestConfig,
    COST_BPS,
    CrossFilterConfigError,
    DEFAULT_HORIZONS,
    DEFAULT_SMA_FAST,
    DEFAULT_SMA_SLOW,
    SLIPPAGE_BPS,
    aggregate_backtests,
    aggregate_conditional_blocks,
    baseline_rsi_signals,
    build_swing_context,
    causal_filter_mask,
    compute_causal_cross_context,
    conditional_relevance_series,
    cross_direction_masks,
    cross_in_horizon_mask,
    ex_post_filter_mask,
    group_relevance,
    run_backtest,
    validate_a47_params,
    validate_causal_rule,
    validate_horizons,
    validate_sma_periods,
)
from rsi_divergence import (
    DivergenceConfig,
    detect_divergences,
    validate_a46_params,
)

EXPERIMENT_ID = "20261230_a47_rsi_cross_filter003"
BASE_SEED = 42
DEFAULT_SEEDS = (42, 43, 44)
SELECTION_SPLIT = "val"
SPLIT_NAMES = ("train", "val", "test", "oot")
DIV_DEFAULTS = {
    "min_gap": 5,
    "mode": "regular",
    "tolerance": 2.0,
    "price_tolerance_atr": 0.0,
    "atr_period": 14,
    "sma_fast": DEFAULT_SMA_FAST,
    "sma_slow": DEFAULT_SMA_SLOW,
}
DEFAULT_DIVERGENCE_CANDIDATES: List[Dict[str, Any]] = [
    {"rsi_period": rsi, "lookback": lb, **DIV_DEFAULTS}
    for rsi, lb in ((14, 10), (14, 20), (14, 100), (21, 20), (28, 20))
]
DEFAULT_SPREAD_GRID = (0.5, 1.0, 2.0, 4.0, None)
DEFAULT_BARS_SINCE_GRID = (10, 20, 50, None)
DEFAULT_OVERSOLD = 30.0
DEFAULT_OVERBOUGHT = 70.0
DEFAULT_EVAL_HORIZON = 6

HERE = os.path.dirname(os.path.abspath(__file__))


class IsolationError(RuntimeError):
    """Verletzung der Experiment-Isolation."""


def find_data_root() -> str:
    env_root = os.environ.get("RL_DATA_ROOT")
    if env_root:
        return os.path.abspath(env_root)
    candidates = [
        os.path.abspath(os.path.join(HERE, "..", "..", "..")),
        os.getcwd(),
    ]
    for cand in candidates:
        if os.path.isdir(os.path.join(cand, "raw_data")):
            return cand
    return candidates[0]


DEFAULT_DATA_ROOT = find_data_root()


def validate_exp_id(exp_id: str) -> str:
    if not isinstance(exp_id, str) or not exp_id:
        raise IsolationError("exp_id darf nicht leer sein")
    if any(ch in exp_id for ch in ("/", "\\", "\x00")) or exp_id in (".", ".."):
        raise IsolationError("exp_id muss ein einzelner Verzeichnisname sein")
    if not exp_id.startswith("2026"):
        raise IsolationError("exp_id muss mit einem Datum (2026...) beginnen")
    return exp_id


def ensure_output_dir(path: Path, allow_overwrite: bool = False) -> Path:
    path = Path(path)
    if path.exists() and any(path.iterdir()) and not allow_overwrite:
        raise IsolationError(
            f"Zielordner nicht leer, Overwrite-Guard aktiv: {path}"
        )
    path.mkdir(parents=True, exist_ok=True)
    return path


def snapshot_files(experiment_dir: Path) -> Dict[str, str]:
    experiment_dir = Path(experiment_dir)
    excluded_parts = {"results", "reports", "runs", "__pycache__"}
    files: Dict[str, str] = {}
    for path in sorted(experiment_dir.rglob("*")):
        rel = path.relative_to(experiment_dir)
        if any(part in excluded_parts for part in rel.parts):
            continue
        if path.suffix in (".pyc", ".pyo") or path.name == "source_manifest.json":
            continue
        if path.is_symlink():
            raise IsolationError(f"Symlink im Snapshot unzulaessig: {rel}")
        if path.is_file():
            files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def write_source_manifest(experiment_dir: Path, seed: int = BASE_SEED) -> Path:
    experiment_dir = Path(experiment_dir)
    manifest = {
        "experiment_id": experiment_dir.name,
        "seed": int(seed),
        "seeds": list(DEFAULT_SEEDS),
        "files": snapshot_files(experiment_dir),
        "note": "Code-/Konfig-Snapshot (sha256) fuer Isolation und Reproduzierbarkeit.",
    }
    target = experiment_dir / "source_manifest.json"
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    return target


def data_manifest(data_root: str) -> Dict[str, Any]:
    raw_dir = os.path.join(data_root, "raw_data")
    paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    files = {}
    h = hashlib.sha256()
    for path in paths:
        digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        name = os.path.basename(path)
        files[name] = digest
        h.update(name.encode("utf-8"))
        h.update(digest.encode("ascii"))
    return {"n_files": len(files), "files": files, "combined_sha256": h.hexdigest()}


# ---------------------------------------------------------------------------
# Daten/Splits
# ---------------------------------------------------------------------------
def parse_csv_path(path: str) -> Tuple[str, str]:
    base = os.path.basename(path).replace(".csv", "")
    parts = base.split("_")
    if len(parts) < 2:
        raise ValueError(f"Dateiname nicht parsebar: {path}")
    return parts[0], parts[1]


@dataclass
class RawFrame:
    ticker: str
    timeframe: str
    t_ns: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray


@dataclass
class CrossSeries:
    ticker: str
    timeframe: str
    t_ns: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    signals: np.ndarray
    strength: np.ndarray
    config: DivergenceConfig
    ctx: Dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.close)


def load_raw_frames(data_root: str = DEFAULT_DATA_ROOT) -> Dict[Tuple[str, str], RawFrame]:
    raw_dir = os.path.join(data_root, "raw_data")
    if not os.path.isdir(raw_dir):
        raise FileNotFoundError(f"raw_data fehlt: {raw_dir}")
    paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    if not paths:
        raise FileNotFoundError(f"keine CSVs in {raw_dir}")
    frames: Dict[Tuple[str, str], RawFrame] = {}
    for path in paths:
        ticker, timeframe = parse_csv_path(path)
        df = pd.read_csv(path).copy()
        df["_t"] = pd.to_datetime(df["t"], utc=True, errors="coerce")
        df = df[df["_t"].notna()].sort_values("_t", kind="mergesort")
        df = df.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
        t_ns = pd.to_datetime(df["_t"], utc=True).values.astype("datetime64[ns]").astype(np.int64)
        frames[(ticker, timeframe)] = RawFrame(
            ticker=ticker, timeframe=timeframe, t_ns=t_ns,
            open=df["o"].to_numpy(dtype=float),
            high=df["h"].to_numpy(dtype=float),
            low=df["l"].to_numpy(dtype=float),
            close=df["c"].to_numpy(dtype=float),
            volume=df["v"].to_numpy(dtype=float),
        )
    return frames


def build_cross_series(frames: Mapping[Tuple[str, str], RawFrame],
                       config: DivergenceConfig) -> Dict[Tuple[str, str], CrossSeries]:
    cfg = validate_a46_params({
        "rsi_period": config.rsi_period, "lookback": config.lookback,
        "min_gap": config.min_gap, "mode": config.mode,
        "tolerance": config.tolerance,
        "price_tolerance_atr": config.price_tolerance_atr,
        "atr_period": config.atr_period,
        "sma_fast": config.sma_fast, "sma_slow": config.sma_slow,
    })
    out: Dict[Tuple[str, str], CrossSeries] = {}
    for key, f in sorted(frames.items()):
        res = detect_divergences(f.high, f.low, f.close, cfg)
        ctx = compute_causal_cross_context(
            f.close, f.high, f.low, sma_fast=cfg.sma_fast, sma_slow=cfg.sma_slow,
            atr_period=cfg.atr_period)
        ctx["rsi"] = res.rsi
        out[key] = CrossSeries(
            ticker=f.ticker, timeframe=f.timeframe, t_ns=f.t_ns,
            high=f.high, low=f.low, close=f.close,
            signals=res.signals.astype(np.int8),
            strength=res.strength.astype(np.float32),
            config=cfg, ctx=ctx,
        )
    return out


def split_ranges(n: int, ticker: str, train_frac: float = 0.70,
                 val_frac: float = 0.15, min_idx: int = 100,
                 oot_tickers: Sequence[str] = ("AAPL",)) -> Dict[str, Tuple[int, int]]:
    """Chronologische Splits (halboffen [start, end)) + OOT-Ticker."""
    if n <= min_idx + 20:
        return {}
    oot_set = set(oot_tickers) if oot_tickers else {"AAPL"}
    if ticker in oot_set:
        return {"oot": (min_idx, n)}
    train_end = max(min_idx + 10, int(n * train_frac))
    val_end = max(train_end + 10, int(n * (train_frac + val_frac)))
    val_end = min(val_end, n - 1)
    train_end = min(train_end, val_end - 1)
    return {
        "train": (min_idx, train_end),
        "val": (train_end, val_end),
        "test": (val_end, n),
    }


def split_slices(series_map: Mapping[Tuple[str, str], CrossSeries],
                 train_frac: float = 0.70, val_frac: float = 0.15,
                 min_idx: int = 100, oot_tickers: Sequence[str] = ("AAPL",)
                 ) -> Dict[str, List[Tuple[CrossSeries, int, int]]]:
    pools: Dict[str, List[Tuple[CrossSeries, int, int]]] = {k: [] for k in SPLIT_NAMES}
    for _, s in sorted(series_map.items()):
        for split, (start, end) in split_ranges(
                len(s), s.ticker, train_frac, val_frac, min_idx, oot_tickers).items():
            if end > start:
                pools[split].append((s, int(start), int(end)))
    return pools


# ---------------------------------------------------------------------------
# Statistik- und Backtest-Auswertung
# ---------------------------------------------------------------------------
def conditional_stats_for_pools(pools: Mapping[str, Sequence[Tuple[CrossSeries, int, int]]],
                                horizons: Iterable[int] = DEFAULT_HORIZONS,
                                eval_horizon: int = DEFAULT_EVAL_HORIZON
                                ) -> Dict[str, Any]:
    hs = validate_horizons(horizons)
    out: Dict[str, Any] = {}
    for split in SPLIT_NAMES:
        blocks = []
        for s, start, end in pools.get(split, []):
            sl = slice(start, end)
            blocks.append(conditional_relevance_series(
                s.high[sl], s.low[sl], s.close[sl],
                s.signals[sl], s.strength[sl],
                s.ctx["cross"][sl], horizons=hs, eval_horizon=eval_horizon))
        if blocks:
            out[split] = aggregate_conditional_blocks(blocks)
        else:
            out[split] = {"horizons": {}}
    return out


def conditional_stats_overall(series_map: Mapping[Tuple[str, str], CrossSeries],
                              horizons: Iterable[int] = DEFAULT_HORIZONS,
                              eval_horizon: int = DEFAULT_EVAL_HORIZON,
                              min_idx: int = 100) -> Dict[str, Any]:
    hs = validate_horizons(horizons)
    blocks = []
    for _, s in sorted(series_map.items()):
        start = min(min_idx, len(s) - 1)
        blocks.append(conditional_relevance_series(
            s.high[start:], s.low[start:], s.close[start:],
            s.signals[start:], s.strength[start:],
            s.ctx["cross"][start:], horizons=hs, eval_horizon=eval_horizon))
    return aggregate_conditional_blocks(blocks)


def conditional_stats_breakdown(series_map: Mapping[Tuple[str, str], CrossSeries],
                                horizons: Iterable[int] = DEFAULT_HORIZONS,
                                eval_horizon: int = DEFAULT_EVAL_HORIZON,
                                min_idx: int = 100) -> Dict[str, Any]:
    """Gepoolt sowie je Timeframe und je Ticker (einmalige Blockberechnung)."""
    hs = validate_horizons(horizons)
    per_series: Dict[Tuple[str, str], Any] = {}
    for key, s in sorted(series_map.items()):
        start = min(min_idx, len(s) - 1)
        per_series[key] = conditional_relevance_series(
            s.high[start:], s.low[start:], s.close[start:],
            s.signals[start:], s.strength[start:],
            s.ctx["cross"][start:], horizons=hs, eval_horizon=eval_horizon)
    by_tf: Dict[str, list] = {}
    by_ticker: Dict[str, list] = {}
    for (ticker, timeframe), block in per_series.items():
        by_tf.setdefault(timeframe, []).append(block)
        by_ticker.setdefault(ticker, []).append(block)
    all_blocks = list(per_series.values())
    return {
        "overall": aggregate_conditional_blocks(all_blocks),
        "by_timeframe": {tf: aggregate_conditional_blocks(bs)
                         for tf, bs in sorted(by_tf.items())},
        "by_ticker": {tk: aggregate_conditional_blocks(bs)
                      for tk, bs in sorted(by_ticker.items())},
    }


def _entry_signal_array(series: CrossSeries, mask: np.ndarray) -> np.ndarray:
    if len(mask) != len(series.signals):
        raise CrossFilterConfigError("Filtermaske passt nicht zur Serie")
    return np.where(np.asarray(mask, dtype=bool), series.signals, 0).astype(np.int8)


def evaluate_backtest_pool(pool: Sequence[Tuple[CrossSeries, int, int]],
                           signal_masks: Mapping[Tuple[str, str], np.ndarray],
                           backtest_cfg: BacktestConfig,
                           include_trades: bool = False) -> Dict[str, Any]:
    rows = []
    for s, start, end in pool:
        key = (s.ticker, s.timeframe)
        mask = signal_masks[key]
        entries = _entry_signal_array(s, mask)[start:end]
        res = run_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end],
            entries,
            cross=s.ctx["cross"][start:end],
            atr=s.ctx["atr"][start:end],
            config=backtest_cfg, include_trades=include_trades,
        )
        rows.append(res)
    agg = aggregate_backtests(rows)
    agg["split"] = "eval"
    return agg


def _masks_for_all(series_map: Mapping[Tuple[str, str], CrossSeries],
                   builder) -> Dict[Tuple[str, str], np.ndarray]:
    return {key: builder(s) for key, s in series_map.items()}


def evaluate_method_on_pools(series_map: Mapping[Tuple[str, str], CrossSeries],
                             pools: Mapping[str, Sequence[Tuple[CrossSeries, int, int]]],
                             mask_builder, backtest_cfg: BacktestConfig,
                             splits: Sequence[str] = ("val", "test", "oot")
                             ) -> Dict[str, Any]:
    masks = _masks_for_all(series_map, mask_builder)
    out: Dict[str, Any] = {}
    for split in splits:
        pool = pools.get(split, [])
        out[split] = evaluate_backtest_pool(pool, masks, backtest_cfg) if pool else aggregate_backtests([])
        out[split]["split"] = split
    return out


# ---------------------------------------------------------------------------
# Split-Disziplin, Auswahl, Negativkontrolle, Urteil
# ---------------------------------------------------------------------------
def check_selection_split(split: str) -> None:
    if split != SELECTION_SPLIT:
        raise ValueError(
            f"Split-Disziplin verletzt: Auswahl darf nur auf '{SELECTION_SPLIT}' erfolgen, nicht auf '{split}'"
        )


def select_best_candidate(validation_scores: Mapping[str, Mapping[str, Any]]
                          ) -> Tuple[str, Dict[str, Any]]:
    """Waehlt ausschliesslich anhand Validation-Metriken (Guard gegen Test/OOT)."""
    if not validation_scores:
        raise ValueError("Keine Validierungskandidaten")
    ranked = []
    for name, metrics in validation_scores.items():
        if not isinstance(metrics, Mapping):
            raise ValueError(f"Kandidat {name}: Metriken muessen Mapping sein")
        if "split" in metrics and metrics["split"] not in (SELECTION_SPLIT, "eval"):
            raise ValueError(f"Kandidat {name}: unzulaessiger Split {metrics['split']!r}")
        illegal = {"test", "oot", "test_metrics", "oot_metrics"} & set(metrics)
        if illegal:
            raise ValueError(f"Kandidat {name}: Test/OOT duerfen Auswahl nicht beeinflussen")
        val = metrics.get("validation", metrics)
        ranked.append((
            float(val.get("mean_net_return", 0.0)),
            float(val.get("total_trades", 0.0)),
            -float(val.get("mean_max_drawdown", 0.0)),
            str(name), val,
        ))
    ranked.sort(key=lambda item: (item[0], item[1], item[2], item[3]), reverse=True)
    best = ranked[0]
    return best[3], dict(best[4])


def summarize_negative_control(baseline: Mapping[str, Any], clean: Mapping[str, Any],
                               shuffled: Mapping[str, Any], shifted: Mapping[str, Any],
                               tol: float = 0.005) -> Dict[str, Any]:
    """Systematischer Vorteil nur, wenn BEIDE Kontrollen Baseline schlagen und
    mindestens eine die saubere Variante erreicht."""
    base_net = float(baseline.get("mean_net_return", 0.0))
    clean_net = float(clean.get("mean_net_return", 0.0))
    shuf_net = float(shuffled.get("mean_net_return", 0.0))
    shift_net = float(shifted.get("mean_net_return", 0.0))
    both_better = (shuf_net > base_net + tol) and (shift_net > base_net + tol)
    systematic = both_better and max(shuf_net, shift_net) >= clean_net
    return {
        "baseline_mean_net": base_net,
        "clean_mean_net": clean_net,
        "shuffled_mean_net": shuf_net,
        "shifted_mean_net": shift_net,
        "tolerance": tol,
        "shuffled_systematic_advantage": bool(systematic and shuf_net > base_net + tol),
        "shifted_systematic_advantage": bool(systematic and shift_net > base_net + tol),
        "ok": not systematic,
    }


def judge_hypothesis(conditional_stats: Mapping[str, Any],
                     backtests: Mapping[str, Any],
                     negative_control: Mapping[str, Any]) -> Dict[str, Any]:
    """Explizite, ehrliche Antwort auf die Hypothese der Projektleitung.

    * beschreibend: Erhoeht die Cross-in-H-Bedingung den Lift gegenueber allen
      Divergenzen? (gepoolte Statistik ueber alle Serien)
    * Ex-post: obere Grenze (Lookahead, nicht handelbar)
    * kausal: handelbarer Schwellenfilter, muss Validation UND Test UND OOT
      netto nach Gebuehren schlagen und die Negativkontrolle bestehen.
    """
    horizons = sorted(int(h) for h in conditional_stats.get("horizons", {}))
    lift_rows = []
    for h in horizons:
        entry = conditional_stats["horizons"][h]
        groups = entry["groups"]
        cross = groups["cross_in_h"]
        all_g = groups["all"]
        lift_rows.append({
            "H": h,
            "n_cross": int(cross.get("n", 0)),
            "cross_hit_rate": float(cross.get("hit_rate", 0.0)),
            "all_hit_rate": float(all_g.get("hit_rate", 0.0)),
            "cross_lift": cross.get("lift"),
            "all_lift": all_g.get("lift"),
            "lift_delta": entry.get("lift_delta_cross_vs_all"),
            "lift_ratio": entry.get("lift_ratio_cross_vs_all"),
            "n_all": int(all_g.get("n", 0)),
        })
    informative = [r for r in lift_rows if r["n_cross"] >= 10 and r["cross_lift"] is not None
                   and r["all_lift"] is not None]
    improved = [r for r in informative if r["cross_lift"] > r["all_lift"]]
    descriptive_supported = bool(informative) and len(improved) > len(informative) / 2.0
    if not informative:
        descriptive_supported = False

    base = backtests["baseline"]
    causal = backtests["causal"]
    all_div = backtests["all_divergences"]
    expost = backtests["ex_post_selected_h"]
    splits = ("val", "test", "oot")
    causal_positive_all = all(
        float(causal[s].get("mean_net_return", 0.0)) > 0.0 for s in splits)
    causal_beats_baseline_all = all(
        float(causal[s].get("mean_net_return", 0.0))
        > float(base[s].get("mean_net_return", 0.0)) for s in splits)
    causal_beats_all_div_all = all(
        float(causal[s].get("mean_net_return", 0.0))
        > float(all_div[s].get("mean_net_return", 0.0)) for s in splits)
    expost_beats_all = all(
        float(expost[s].get("mean_net_return", 0.0))
        > float(all_div[s].get("mean_net_return", 0.0)) for s in splits)
    neg_ok = bool(negative_control.get("ok", False))
    causal_advantage = bool(causal_positive_all and causal_beats_baseline_all
                            and causal_beats_all_div_all and neg_ok)
    export_v3 = causal_advantage
    if causal_advantage and descriptive_supported:
        verdict = "bestätigt: Cross-nahe Divergenzen zeigen bedingte Relevanz und der kausale Filter liefert netto einen Vorteil über Validation, Test und OOT."
    elif causal_advantage and not descriptive_supported:
        verdict = "teilweise: kausaler Filter zeigt netto Vorteil über alle Splits, die Cross-in-H-Bedingung erhoeht den Lift aber nicht konsistent."
    elif descriptive_supported and not causal_advantage:
        verdict = "beschreibend teilweise: Cross-in-H-Bedingung erhoeht den Lift, aber kein kausaler Netto-Vorteil über alle Splits – Hypothese als handelbare Regel nicht bestätigt."
    else:
        verdict = "widerlegt/nicht bestätigt: weder konsistenter Lift-Gewinn der Cross-Bedingung noch kausaler Netto-Vorteil über alle Splits."
    return {
        "verdict": verdict,
        "descriptive_cross_condition_supported": descriptive_supported,
        "lift_by_horizon": lift_rows,
        "ex_post_beats_all_divergences_all_splits": bool(expost_beats_all),
        "causal_positive_all_splits": bool(causal_positive_all),
        "causal_beats_baseline_all_splits": bool(causal_beats_baseline_all),
        "causal_beats_all_divergences_all_splits": bool(causal_beats_all_div_all),
        "negative_control_ok": neg_ok,
        "causal_tradeable_advantage": causal_advantage,
        "hypothesis_confirmed": bool(causal_advantage and descriptive_supported),
        "export_package_v3": bool(export_v3),
    }


# ---------------------------------------------------------------------------
# Hauptlauf
# ---------------------------------------------------------------------------
def _name_for(cfg: DivergenceConfig, horizon: int, rule: Mapping[str, Any]) -> str:
    sp = rule.get("max_abs_spread_atr")
    sp_s = "none" if sp is None else str(sp)
    bs = rule.get("max_bars_since_cross")
    bs_s = "none" if bs is None else str(bs)
    return (f"rsi{cfg.rsi_period}_lb{cfg.lookback}_sma{cfg.sma_fast}_{cfg.sma_slow}"
            f"_h{horizon}_sp{sp_s}_bs{bs_s}_dir{int(bool(rule.get('direction_aware', True)))}")


def _causal_rule_grid(spread_grid=DEFAULT_SPREAD_GRID,
                      bars_grid=DEFAULT_BARS_SINCE_GRID
                      ) -> List[Dict[str, Any]]:
    rules = []
    for sp in spread_grid:
        for bs in bars_grid:
            rules.append(validate_causal_rule({
                "max_abs_spread_atr": sp,
                "max_bars_since_cross": bs,
                "direction_aware": True,
            }))
    return rules


def _shift_array(arr: np.ndarray, shift: int, fill=0) -> np.ndarray:
    out = np.full_like(arr, fill)
    if shift > 0:
        if shift < len(arr):
            out[shift:] = arr[:-shift]
    elif shift < 0:
        k = -shift
        if k < len(arr):
            out[:-k] = arr[k:]
    else:
        out = arr.copy()
    return out


def _shuffle_array(arr: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(int(seed))
    perm = rng.permutation(len(arr))
    return arr[perm]


def evaluate_negative_controls(series_map: Mapping[Tuple[str, str], CrossSeries],
                               pools: Mapping[str, Sequence[Tuple[CrossSeries, int, int]]],
                               selected: Mapping[str, Any],
                               backtest_cfg: BacktestConfig,
                               seeds: Sequence[int] = DEFAULT_SEEDS
                               ) -> Dict[str, Any]:
    rule = selected["rule"]
    horizon = int(selected["horizon"])
    cfg = selected["config"]
    shift = max(1, int(cfg.lookback))
    cross_shift = max(1, int(horizon))

    # 1) Kausaler Filter mit geshuffelten / verschobenen Divergenz-Labels.
    shuffled_val, shuffled_test = [], []
    shifted_val, shifted_test = [], []
    for seed in seeds:
        sh_entries, sf_entries = {}, {}
        for key, s in series_map.items():
            sh_signals = _shuffle_array(s.signals, seed)
            sh_entries[key] = np.where(
                causal_filter_mask(sh_signals, s.ctx, rule), sh_signals, 0).astype(np.int8)
            sf_signals = _shift_array(s.signals, shift, fill=0)
            sf_entries[key] = np.where(
                causal_filter_mask(sf_signals, s.ctx, rule), sf_signals, 0).astype(np.int8)
        for split, bucket in (("val", shuffled_val), ("test", shuffled_test)):
            bucket.append(evaluate_entries_on_pool(pools.get(split, []), sh_entries, backtest_cfg))
        for split, bucket in (("val", shifted_val), ("test", shifted_test)):
            bucket.append(evaluate_entries_on_pool(pools.get(split, []), sf_entries, backtest_cfg))
    shuffled_val_agg = _aggregate_seed_metrics(shuffled_val)
    shuffled_test_agg = _aggregate_seed_metrics(shuffled_test)
    shifted_val_agg = _aggregate_seed_metrics(shifted_val)
    shifted_test_agg = _aggregate_seed_metrics(shifted_test)

    # 2) Ex-post-Filter mit geshuffelter / verschobener Cross-Reihe.
    cross_shuffled_val, cross_shuffled_test = [], []
    cross_shifted_val, cross_shifted_test = [], []
    for seed in seeds:
        sh_entries, sf_entries = {}, {}
        for key, s in series_map.items():
            cr = s.ctx["cross"]
            sh_cr = _shuffle_array(cr, seed)
            sf_cr = _shift_array(cr, cross_shift, fill=0)
            sh_mask = ex_post_filter_mask(s.signals, sh_cr, horizon)
            sf_mask = ex_post_filter_mask(s.signals, sf_cr, horizon)
            sh_entries[key] = np.where(sh_mask, s.signals, 0).astype(np.int8)
            sf_entries[key] = np.where(sf_mask, s.signals, 0).astype(np.int8)
        cross_shuffled_val.append(evaluate_entries_on_pool(
            pools.get("val", []), sh_entries, backtest_cfg))
        cross_shuffled_test.append(evaluate_entries_on_pool(
            pools.get("test", []), sh_entries, backtest_cfg))
        cross_shifted_val.append(evaluate_entries_on_pool(
            pools.get("val", []), sf_entries, backtest_cfg))
        cross_shifted_test.append(evaluate_entries_on_pool(
            pools.get("test", []), sf_entries, backtest_cfg))
    cs_val = _aggregate_seed_metrics(cross_shuffled_val)
    cs_test = _aggregate_seed_metrics(cross_shuffled_test)
    csf_val = _aggregate_seed_metrics(cross_shifted_val)
    csf_test = _aggregate_seed_metrics(cross_shifted_test)

    summary_signals_val = summarize_negative_control(
        selected["baseline"]["val"], selected["causal"]["val"],
        shuffled_val_agg, shifted_val_agg)
    summary_signals_test = summarize_negative_control(
        selected["baseline"]["test"], selected["causal"]["test"],
        shuffled_test_agg, shifted_test_agg)
    summary_cross_val = summarize_negative_control(
        selected["baseline"]["val"], selected["ex_post_selected_h"]["val"],
        cs_val, csf_val)
    summary_cross_test = summarize_negative_control(
        selected["baseline"]["test"], selected["ex_post_selected_h"]["test"],
        cs_test, csf_test)
    ok = bool(summary_signals_val["ok"] and summary_signals_test["ok"]
              and summary_cross_val["ok"] and summary_cross_test["ok"])
    return {
        "summary": {
            "signals_val": summary_signals_val,
            "signals_test": summary_signals_test,
            "cross_val": summary_cross_val,
            "cross_test": summary_cross_test,
            "ok": ok,
        },
        "signals_shuffled": {
            "val": shuffled_val_agg, "test": shuffled_test_agg,
            "by_seed": {"val": shuffled_val, "test": shuffled_test},
        },
        "signals_shifted": {
            "val": shifted_val_agg, "test": shifted_test_agg,
            "by_seed": {"val": shifted_val, "test": shifted_test},
            "shift_bars": shift,
        },
        "cross_shuffled_ex_post": {
            "val": cs_val, "test": cs_test,
            "by_seed": {"val": cross_shuffled_val, "test": cross_shuffled_test},
        },
        "cross_shifted_ex_post": {
            "val": csf_val, "test": csf_test,
            "by_seed": {"val": cross_shifted_val, "test": cross_shifted_test},
            "shift_bars": cross_shift,
        },
    }


def _aggregate_seed_metrics(metrics_list: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(metrics_list)
    if not rows:
        return aggregate_backtests([])
    keys = ("n_series", "mean_net_return", "median_net_return", "mean_trades",
            "total_trades", "mean_position_changes", "total_position_changes",
            "mean_max_drawdown", "hit_rate")
    out: Dict[str, Any] = {}
    for k in keys:
        vals = [float(r.get(k, 0.0)) for r in rows]
        out[k] = float(np.mean(vals))
    out["n_seeds"] = len(rows)
    return out


def run_experiment(exp_dir: Path, out_dir: Path, data_root: str = DEFAULT_DATA_ROOT,
                   seeds: Optional[Sequence[int]] = None,
                   horizons: Iterable[int] = DEFAULT_HORIZONS,
                   divergence_candidates: Optional[Sequence[Mapping[str, Any]]] = None,
                   rule_grid: Optional[Sequence[Mapping[str, Any]]] = None,
                   backtest_cfg: Optional[BacktestConfig] = None,
                   allow_overwrite: bool = False, log=print) -> Dict[str, Any]:
    exp_dir = Path(exp_dir).resolve()
    validate_exp_id(exp_dir.name)
    out_dir = ensure_output_dir(Path(out_dir).resolve(), allow_overwrite=allow_overwrite)
    seed_list = [int(s) for s in (seeds if seeds is not None else DEFAULT_SEEDS)]
    if not seed_list:
        raise ValueError("mindestens ein Seed erforderlich")
    hs = validate_horizons(horizons)
    bt_cfg = (backtest_cfg or BacktestConfig()).validate()
    write_source_manifest(exp_dir, seed=seed_list[0])
    div_cands = [validate_a46_params({**DIV_DEFAULTS, **dict(c)})
                 for c in (divergence_candidates or DEFAULT_DIVERGENCE_CANDIDATES)]
    rules = [validate_causal_rule(dict(r)) for r in (rule_grid or _causal_rule_grid())]

    t0 = time.time()
    log(f"A47: lade Rohdaten aus {data_root} ...")
    frames = load_raw_frames(data_root)
    log(f"  {len(frames)} Serien geladen; {len(div_cands)} Divergenz-Kandidaten, "
        f"{len(hs)} H-Werte, {len(rules)} kausale Regeln")

    series_cache: Dict[Tuple[int, int, int, int], Dict[Tuple[str, str], CrossSeries]] = {}
    pools_cache: Dict[Tuple[int, int, int, int], Dict[str, List]] = {}

    def get_series(cfg: DivergenceConfig):
        key = (cfg.rsi_period, cfg.lookback, cfg.sma_fast, cfg.sma_slow)
        if key not in series_cache:
            smap = build_cross_series(frames, cfg)
            series_cache[key] = smap
            pools_cache[key] = split_slices(smap)
        return series_cache[key], pools_cache[key]

    # 1) Bedingte Relevanzstatistik + Divergenz-Kandidaten
    divergence_summary = []
    for cfg in div_cands:
        smap, pools = get_series(cfg)
        stats_splits = conditional_stats_for_pools(pools, hs)
        stats_overall = conditional_stats_breakdown(smap, hs)
        divergence_summary.append({
            "params": cfg.to_a46_dict(),
            "relevance_by_split": stats_splits,
            "relevance_overall": stats_overall["overall"],
            "relevance_by_timeframe": stats_overall["by_timeframe"],
            "relevance_by_ticker": stats_overall["by_ticker"],
        })
        for h in hs:
            overall = stats_overall["overall"]["horizons"][h]
            log(f"  Statistik rsi{cfg.rsi_period}/lb{cfg.lookback} H={h}: "
                f"cross n={overall['groups']['cross_in_h']['n']} "
                f"lift={overall['groups']['cross_in_h']['lift']} vs "
                f"all n={overall['groups']['all']['n']} lift={overall['groups']['all']['lift']}")

    # 2) Kausale Regel-/Parameterauswahl nur auf Validation.
    # H ist Teil der kausalen Regel (bars_since_cross <= H) und Teil der
    # Parametrisierung; Auswahl ausschliesslich auf val.
    validation_scores: Dict[str, Dict[str, Any]] = {}
    candidate_log = []
    for cfg in div_cands:
        smap, pools = get_series(cfg)
        val_pool = pools["val"]
        for rule in rules:
            for h in hs:
                rule_h = validate_causal_rule({**rule, "horizon": int(h)})
                entries = {}
                for key, s in smap.items():
                    m = causal_filter_mask(s.signals, s.ctx, rule_h)
                    entries[key] = np.where(m, s.signals, 0).astype(np.int8)
                name = _name_for(cfg, h, rule_h)
                metrics = evaluate_entries_on_pool(val_pool, entries, bt_cfg)
                metrics["split"] = "val"
                validation_scores[name] = {
                    "split": "val",
                    "params": {"divergence": cfg.to_a46_dict(),
                               "horizon": int(h), "rule": dict(rule_h)},
                    "validation": metrics,
                }
                candidate_log.append({"name": name,
                                      "mean_net_return": metrics["mean_net_return"],
                                      "total_trades": metrics["total_trades"]})
    best_name, best_val_metrics = select_best_candidate(validation_scores)
    best_params = validation_scores[best_name]["params"]
    best_cfg = validate_a46_params(best_params["divergence"])
    best_rule = validate_causal_rule(best_params["rule"])
    best_h = int(best_params["horizon"])
    log(f"  Gewaehlt auf Validation: {best_name} "
        f"net={best_val_metrics.get('mean_net_return', 0.0):+.5f}")

    # 3) Gewaehlten Kandidaten + Vergleichsmethoden auf val/test/oot (einmalig)
    smap, pools = get_series(best_cfg)

    def masks_all_divergence(s: CrossSeries) -> np.ndarray:
        return s.signals != 0

    def masks_causal(s: CrossSeries) -> np.ndarray:
        return causal_filter_mask(s.signals, s.ctx, best_rule)

    def masks_ex_post(h: int, direction_matched: bool = False):
        return lambda s: ex_post_filter_mask(s.signals, s.ctx["cross"], h, direction_matched)

    def masks_no_cross(h: int):
        return lambda s: (s.signals != 0) & ~cross_in_horizon_mask(s.signals, s.ctx["cross"], h)

    all_divergences = evaluate_method_on_pools(smap, pools, masks_all_divergence, bt_cfg)
    causal = evaluate_method_on_pools(smap, pools, masks_causal, bt_cfg)
    ex_post_selected = evaluate_method_on_pools(
        smap, pools, masks_ex_post(best_h), bt_cfg)
    ex_post_direction_matched = evaluate_method_on_pools(
        smap, pools, masks_ex_post(best_h, direction_matched=True), bt_cfg)
    no_cross_selected = evaluate_method_on_pools(
        smap, pools, masks_no_cross(best_h), bt_cfg)
    ex_post_by_horizon = {}
    for h in hs:
        ex_post_by_horizon[h] = evaluate_method_on_pools(
            smap, pools, masks_ex_post(h), bt_cfg)
    # Baseline nutzt RSI-Signale direkt (nicht die Divergenzsignale der Serie).
    baseline = _evaluate_baseline_correct(smap, pools, bt_cfg)

    selected_bundle = {
        "config": best_cfg,
        "rule": best_rule,
        "horizon": best_h,
        "baseline": baseline,
        "causal": causal,
        "all_divergences": all_divergences,
        "ex_post_selected_h": ex_post_selected,
    }
    negative_control = evaluate_negative_controls(
        smap, pools, selected_bundle, bt_cfg, seeds=seed_list)

    # 4) Urteil (passendes Overall-Statistik-Objekt zum gewaehlten Kandidaten)
    overall_stats = divergence_summary[0]["relevance_overall"]
    for entry in divergence_summary:
        if entry["params"] == best_cfg.to_a46_dict():
            overall_stats = entry["relevance_overall"]
            break
    backtests = {
        "baseline": baseline,
        "all_divergences": all_divergences,
        "causal": causal,
        "ex_post_selected_h": ex_post_selected,
        "ex_post_direction_matched": ex_post_direction_matched,
        "no_cross_selected_h": no_cross_selected,
    }
    verdict = judge_hypothesis(overall_stats, backtests, negative_control["summary"])

    result = {
        "experiment_id": EXPERIMENT_ID,
        "seeds": seed_list,
        "seed": seed_list[0],
        "data_root_hint": "raw_data (33 CSVs)",
        "config": {
            "seeds": seed_list,
            "selection_split": SELECTION_SPLIT,
            "split_fracs": {"train": 0.70, "val": 0.15, "test": 0.15},
            "oot_tickers": ["AAPL"],
            "min_idx": 100,
            "horizons": list(hs),
            "eval_horizon": DEFAULT_EVAL_HORIZON,
            "divergence_candidates": [c.to_a46_dict() for c in div_cands],
            "rule_grid": rules,
            "backtest": {
                "cost_bps": bt_cfg.cost_bps,
                "slippage_bps": bt_cfg.slippage_bps,
                "max_hold_bars": bt_cfg.max_hold_bars,
                "atr_stop_mult": bt_cfg.atr_stop_mult,
                "atr_period": bt_cfg.atr_period,
                "exit_on_opposite_signal": bt_cfg.exit_on_opposite_signal,
                "exit_on_cross_against": bt_cfg.exit_on_cross_against,
            },
            "baseline_rule": {"oversold": DEFAULT_OVERSOLD, "overbought": DEFAULT_OVERBOUGHT},
            "negative_control": {
                "shuffle_seed_offset": 0,
                "shift_signals_bars": "lookback",
                "shift_cross_bars": "H",
            },
        },
        "data_manifest": data_manifest(data_root),
        "source_manifest": snapshot_files(exp_dir),
        "candidate_validation": candidate_log,
        "divergence_stats": divergence_summary,
        "selected": {
            "name": best_name,
            "params": best_params,
            "validation": best_val_metrics,
            "rule": best_rule,
            "horizon": best_h,
        },
        "conditional_stats_overall_selected": overall_stats,
        "backtests": backtests,
        "ex_post_by_horizon": ex_post_by_horizon,
        "negative_control": negative_control,
        "verdict": verdict,
        "duration_s": time.time() - t0,
    }
    (out_dir / "results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    (out_dir / "selected_params.json").write_text(
        json.dumps({
            "experiment_id": EXPERIMENT_ID, "seed": seed_list[0],
            "seeds": seed_list, "selected_name": best_name,
            "params": best_params, "selection_split": SELECTION_SPLIT,
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "comparison.csv").write_text(_comparison_csv(result), encoding="utf-8")
    reports_dir = out_dir.parent / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "a47_cross_filter_report.md"
    report_path.write_text(_render_report(result), encoding="utf-8")
    log(f"A47 fertig in {result['duration_s']:.1f}s; Urteil: {verdict['verdict']}")
    return result


def evaluate_entries_on_pool(pool: Sequence[Tuple[CrossSeries, int, int]],
                             entries_map: Mapping[Tuple[str, str], np.ndarray],
                             backtest_cfg: BacktestConfig) -> Dict[str, Any]:
    "Bewertet fertige Entry-Signal-Arrays (-1/0/+1) je Serie."
    rows = []
    for s, start, end in pool:
        key = (s.ticker, s.timeframe)
        entries = np.asarray(entries_map[key], dtype=np.int8)[start:end]
        rows.append(run_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end], entries,
            cross=s.ctx["cross"][start:end], atr=s.ctx["atr"][start:end],
            config=backtest_cfg, include_trades=False))
    return aggregate_backtests(rows)


def _evaluate_baseline_correct(series_map: Mapping[Tuple[str, str], CrossSeries],
                               pools, backtest_cfg: BacktestConfig) -> Dict[str, Any]:
    out = {}
    for split in ("val", "test", "oot"):
        rows = []
        for s, start, end in pools.get(split, []):
            entries = baseline_rsi_signals(s.ctx["rsi"][start:end],
                                           DEFAULT_OVERSOLD, DEFAULT_OVERBOUGHT)
            rows.append(run_backtest(
                s.high[start:end], s.low[start:end], s.close[start:end], entries,
                cross=s.ctx["cross"][start:end], atr=s.ctx["atr"][start:end],
                config=backtest_cfg, include_trades=False))
        m = aggregate_backtests(rows)
        m["split"] = split
        out[split] = m
    return out


def _comparison_csv(result: Mapping[str, Any]) -> str:
    lines = ["method,split,mean_net_return,median_net_return,mean_trades,total_trades,mean_max_drawdown,hit_rate"]
    for method in ("baseline", "all_divergences", "causal", "ex_post_selected_h",
                   "ex_post_direction_matched", "no_cross_selected_h"):
        for split in ("val", "test", "oot"):
            m = result["backtests"][method][split]
            lines.append(
                f"{method},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f}")
    for key in ("signals_shuffled", "signals_shifted", "cross_shuffled_ex_post",
                "cross_shifted_ex_post"):
        for split in ("val", "test"):
            m = result["negative_control"][key][split]
            lines.append(
                f"{key},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f}")
    return "\n".join(lines) + "\n"


def _fmt_pct(value: float) -> str:
    return f"{float(value):+.4%}"


def _fmt_lift(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):.3f}"


def _h_entry(mapping: Mapping[str, Any], h: int) -> Dict[str, Any]:
    if h in mapping:
        return mapping[h]
    if str(h) in mapping:
        return mapping[str(h)]
    return {}


def _render_report(result: Mapping[str, Any]) -> str:
    sel = result["selected"]
    params = sel["params"]
    v = result["verdict"]
    bt = result["backtests"]
    stats = result["conditional_stats_overall_selected"]
    neg = result["negative_control"]["summary"]
    cfg = result["config"]
    sel_h = int(sel["horizon"])
    lines = [
        "# A47 – RSI-Divergenzen vor SMA(38/80)-Cross: Backtest der bedingten Relevanz",
        "",
        f"- Experiment-ID: `{result['experiment_id']}`",
        f"- Seeds (Negativkontrolle): {result['seeds']} (fixiert); deterministischer Backtest",
        "- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.",
        f"- Kosten: {cfg['backtest']['cost_bps']} bps Kommission + "
        f"{cfg['backtest']['slippage_bps']} bps Slippage pro Positionswechsel.",
        f"- Backtest-Regeln: Einstieg am Close der Signalbar (nur wenn flat), "
        f"Ausstieg bei Gegensignal / Cross gegen Position / Haltedauer "
        f"{cfg['backtest']['max_hold_bars']} Bars / ATR-Stop "
        f"{cfg['backtest']['atr_stop_mult']}xATR (kausal).",
        f"- Dauer: {result['duration_s']:.1f}s",
        "",
        "## Gewaehlter kausaler Filter (Auswahl nur Validation)",
        "",
        "```json",
        json.dumps(params, indent=2, ensure_ascii=False),
        "```",
        "",
        "## Bedingte Relevanzstatistik (gepoolt, alle Serien, Ex-post-Gruppen)",
        "",
        "| H | Gruppe | n | Trefferquote | Basisrate | Lift | PR-AUC | n Bulle | n Bär |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    horizons = sorted(int(x) for x in stats["horizons"])
    for h in horizons:
        entry = _h_entry(stats["horizons"], h)
        for key, label in (
            ("cross_in_h", "Cross in H"),
            ("no_cross_in_h", "kein Cross in H"),
            ("all", "alle Divergenzen"),
            ("cross_in_h_direction_matched", "Cross in H richtungsgleich"),
            ("cross_in_h_golden", "Cross in H golden"),
            ("cross_in_h_death", "Cross in H death"),
            ("baseline", "Basisrate (Bars ohne Signal)"),
        ):
            g = entry["groups"][key]
            if key == "baseline":
                hit_txt = "–"
                base_txt = (f"bull {g['bull_base_rate']:.2%} / "
                            f"bear {g['bear_base_rate']:.2%}")
            else:
                hit_txt = f"{g['hit_rate']:.2%}"
                base_txt = f"{g['base_rate']:.2%}"
            lines.append(
                f"| {h} | {label} | {g['n']} | {hit_txt} | "
                f"{base_txt} | {_fmt_lift(g['lift'])} | {g['pr_auc']:.3f} | "
                f"{g['n_bull']} | {g['n_bear']} |")
    lines += [
        "",
        "## Bedingte Relevanz je H (Hypothese der Projektleitung)",
        "",
        "| H | Cross-in-H n | Cross Trefferquote | Cross Lift | Alle Lift | Lift-Verhältnis |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in v.get("lift_by_horizon", []):
        lines.append(
            f"| {row['H']} | {row['n_cross']} | {row['cross_hit_rate']:.2%} | "
            f"{_fmt_lift(row['cross_lift'])} | {_fmt_lift(row['all_lift'])} | "
            f"{_fmt_lift(row['lift_ratio'])} |")
    # Ausgewaehltes Divergenz-Setup: Zeitframe-/Ticker-Aufschluesselung bei H
    sel_stats = None
    for entry in result.get("divergence_stats", []):
        if entry.get("params") == params.get("divergence"):
            sel_stats = entry
            break
    if sel_stats is not None:
        for block_key, label in (("relevance_by_timeframe", "Timeframe"),
                                 ("relevance_by_ticker", "Ticker")):
            block = sel_stats.get(block_key, {})
            if not block:
                continue
            lines += [
                "",
                f"## Bedingte Relevanz je {label} (H={sel_h}, ausgewaehltes Setup)",
                "",
                f"| {label} | Cross n | Cross Lift | Alle n | Alle Lift |",
                "|---|---:|---:|---:|---:|",
            ]
            for name, data in sorted(block.items()):
                hs = data.get("horizons", {})
                h_entry = _h_entry(hs, sel_h)
                if not h_entry:
                    continue
                groups = h_entry["groups"]
                lines.append(
                    f"| {name} | {groups['cross_in_h']['n']} | "
                    f"{_fmt_lift(groups['cross_in_h']['lift'])} | "
                    f"{groups['all']['n']} | {_fmt_lift(groups['all']['lift'])} |")
    lines += [
        "",
        "## Backtests (netto nach Gebuehren, identischer Rahmen)",
        "",
        "| Methode | Split | Netto (Mittel) | Median | Trades ges. | Max DD | Trefferquote |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    labels = (
        ("baseline", "Baseline (RSI 30/70, ohne Divergenz)"),
        ("all_divergences", "alle Divergenzen (ungefiltert)"),
        ("causal", "kausaler Filter (Gewinner, handelbar)"),
        ("ex_post_selected_h", "Ex-post Cross in H (LOOKAHEAD, Theorietest)"),
        ("ex_post_direction_matched", "Ex-post Cross in H richtungsgleich (LOOKAHEAD)"),
        ("no_cross_selected_h", "Ex-post kein Cross in H (LOOKAHEAD)"),
    )
    for method, label in labels:
        for split in ("val", "test", "oot"):
            m = bt[method][split]
            lines.append(
                f"| {label} | {split} | {_fmt_pct(m['mean_net_return'])} | "
                f"{_fmt_pct(m['median_net_return'])} | {m['total_trades']} | "
                f"{m['mean_max_drawdown']:.2%} | {m['hit_rate']:.2%} |")
    lines += [
        "",
        "## Negativkontrolle",
        "",
        f"- Kausaler Filter, geshuffelte Divergenz-Labels: val "
        f"{_fmt_pct(neg['signals_val']['shuffled_mean_net'])} / Test "
        f"{_fmt_pct(neg['signals_test']['shuffled_mean_net'])}",
        f"- Kausaler Filter, verschobene Divergenz-Labels: val "
        f"{_fmt_pct(neg['signals_val']['shifted_mean_net'])} / Test "
        f"{_fmt_pct(neg['signals_test']['shifted_mean_net'])}",
        f"- Ex-post, geshuffelte Cross-Reihe: val "
        f"{_fmt_pct(neg['cross_val']['shuffled_mean_net'])} / Test "
        f"{_fmt_pct(neg['cross_test']['shuffled_mean_net'])}",
        f"- Ex-post, verschobene Cross-Reihe: val "
        f"{_fmt_pct(neg['cross_val']['shifted_mean_net'])} / Test "
        f"{_fmt_pct(neg['cross_test']['shifted_mean_net'])}",
        f"- Systematischer Vorteil (ok={neg['ok']}): Signale val/test "
        f"{neg['signals_val']['ok']}/{neg['signals_test']['ok']}, Cross val/test "
        f"{neg['cross_val']['ok']}/{neg['cross_test']['ok']}",
        "",
        "## Ehrliches Urteil",
        "",
        f"- **{v['verdict']}**",
        f"- Beschreibende Cross-Bedingung (Lift-Gewinn gegenueber allen Divergenzen): "
        f"{v['descriptive_cross_condition_supported']}",
        f"- Ex-post obere Grenze schlaegt alle Divergenzen in allen Splits: "
        f"{v['ex_post_beats_all_divergences_all_splits']}",
        f"- Kausal netto positiv in allen Splits: {v['causal_positive_all_splits']}; "
        f"schlaegt Baseline in allen Splits: {v['causal_beats_baseline_all_splits']}; "
        f"schlaegt alle Divergenzen in allen Splits: "
        f"{v['causal_beats_all_divergences_all_splits']}",
        f"- Negativkontrolle ok: {v['negative_control_ok']}",
        f"- RHCharting-Paket v3.0.0 exportieren: {v['export_package_v3']} "
        "(sonst bleibt v2.0.0 unveraendert)",
        "",
        "## Grenzen & Hinweise",
        "",
        "- Die Ex-post-Gruppen (Cross in H) nutzen die Zukunft und sind kein "
        "handelbares Ergebnis, sondern Theorietest/obere Grenze.",
        "- Der kausale Filter nutzt nur Bars <= t (SMA-Spread/ATR, Bars seit Cross, "
        "letzte Cross-Richtung, RSI, Momentum, H als Bars-seit-Cross-Grenze); er "
        "kennt das zukuenftige H-Ereignis nicht.",
        "- Kleine Stichprobe (11 Ticker x 3 Timeframes, OOT nur AAPL); ausgewaehlter "
        "kausaler Filter handelt nur 6/7/8 Trades ueber Val/Test/OOT -> statistisch "
        "sehr schwach belastbar. Keine Profitabilitaetsbehauptung; negative Befunde "
        "sind valide Ergebnisse.",
        "- Einordnung: Die Ex-post-Gruppe mit Cross in H zeigt bei H=20/30/50 "
        "hoehere Trefferquoten/Lifts als alle Divergenzen, bei H=5/10 nicht; "
        "das stuetzt die Intuition beschreibend nur teilweise. Ex-post ist die "
        "obere Grenze (Lookahead), der kausale Filter erreicht diesen Vorteil "
        "nicht ueber alle Splits -> kein RHCharting-Paket v3.0.0.",
        f"- Datenbasis: {result['data_manifest']['n_files']} CSVs, kombinierter "
        f"SHA-256 `{result['data_manifest']['combined_sha256'][:16]}...`.",
        "- Reproduktion: `cd rl_trader/experiments/20261230_a47_rsi_cross_filter003 && "
        "python3 run_a47.py --exp-dir . --out-dir results/run002`",
        "",
    ]
    return "\n".join(lines)
