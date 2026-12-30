#!/usr/bin/env python3
"""A48 (Methoden-Korrektur): Isoliertes Experiment SMA5/SMA10-Segmente + SMA38/80.

Korrigierte Methode (Projektleitung, Chat 2026-12-30):
* SMA5/SMA10-Segmente definieren lokale Highs (SMA5>SMA10: hoechstes High) und
  Lows (SMA5<SMA10: tiefstes Low), bestaetigt erst am naechsten Cross.
* Benachbarte Highs/Lows -> HH/LH/EQ bzw. HL/LL/EQ; Strukturvergleich.
* Richtung ausschliesslich SMA38/SMA80 (Cross = Richtungswechsel).
* 33 CSVs, Splits 70/15/15 + OOT AAPL, 5+1 bps, Auswahl nur Validation,
  Test/OOT einmalig, Negativkontrolle, ehrliches Urteil.
"""
from __future__ import annotations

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

from marktstruktur import (
    BacktestConfig,
    COST_BPS,
    DEFAULT_ATR_PERIOD,
    DEFAULT_HORIZON,
    DEFAULT_LABEL_RULE,
    DEFAULT_SMA5,
    DEFAULT_SMA10,
    DEFAULT_SMA38,
    DEFAULT_SMA80,
    MarktstrukturConfigError,
    SLIPPAGE_BPS,
    aggregate_backtests,
    aggregate_relevance,
    atr_wilder,
    classify_structure,
    combined_direction,
    concordance_metrics,
    detect_segments,
    evaluate_relevance,
    run_backtest,
    shift_array,
    shuffle_array,
    sma_context,
    swing_labels,
    validate_sma_periods,
)

EXPERIMENT_ID = "20261230_a48_marktstruktur_sma005"
BASE_SEED = 42
DEFAULT_SEEDS = (42, 43, 44)
SELECTION_SPLIT = "val"
SPLIT_NAMES = ("train", "val", "test", "oot")
DEFAULT_EXIT_GRID = (
    {"max_hold_bars": None, "atr_stop_mult": 0.0},
    {"max_hold_bars": 50, "atr_stop_mult": 0.0},
    {"max_hold_bars": None, "atr_stop_mult": 2.0},
    {"max_hold_bars": 50, "atr_stop_mult": 2.0},
)
NEGATIVE_SHIFT_BARS = 50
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
            f"Zielordner nicht leer, Overwrite-Guard aktiv: {path}")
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
class SeriesData:
    ticker: str
    timeframe: str
    t_ns: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    sma: Dict[str, Any]
    segments: Dict[str, Any]
    atr: np.ndarray
    structures: Dict[bool, Dict[str, Any]] = field(default_factory=dict)

    @property
    def key(self) -> Tuple[str, str]:
        return (self.ticker, self.timeframe)

    def get_structure(self, causal: bool = True) -> Dict[str, Any]:
        key = bool(causal)
        if key not in self.structures:
            self.structures[key] = classify_structure(
                self.close, self.high, self.low,
                sma5=int(self.sma["params"]["sma5"]),
                sma10=int(self.sma["params"]["sma10"]),
                sma38=int(self.sma["params"]["sma38"]),
                sma80=int(self.sma["params"]["sma80"]),
                causal=causal, ctx=self.sma, segments=self.segments)
        return self.structures[key]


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


def build_series(frames: Mapping[Tuple[str, str], RawFrame],
                 sma5: int = DEFAULT_SMA5, sma10: int = DEFAULT_SMA10,
                 sma38: int = DEFAULT_SMA38, sma80: int = DEFAULT_SMA80
                 ) -> Dict[Tuple[str, str], SeriesData]:
    sma5, sma10, sma38, sma80 = validate_sma_periods(sma5, sma10, sma38, sma80)
    out: Dict[Tuple[str, str], SeriesData] = {}
    for key, f in sorted(frames.items()):
        ctx = sma_context(f.close, f.high, f.low,
                          sma5=sma5, sma10=sma10, sma38=sma38, sma80=sma80)
        segs = detect_segments(f.close, f.high, f.low,
                               sma5=sma5, sma10=sma10, sma38=sma38, sma80=sma80, ctx=ctx)
        atr = atr_wilder(f.high, f.low, f.close, DEFAULT_ATR_PERIOD)
        out[key] = SeriesData(
            ticker=f.ticker, timeframe=f.timeframe, t_ns=f.t_ns,
            high=f.high, low=f.low, close=f.close, sma=ctx, segments=segs,
            atr=atr)
    return out


def split_ranges(n: int, ticker: str, train_frac: float = 0.70,
                 val_frac: float = 0.15, min_idx: int = 100,
                 oot_tickers: Sequence[str] = ("AAPL",)) -> Dict[str, Tuple[int, int]]:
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


def split_pools(series_map: Mapping[Tuple[str, str], SeriesData],
                train_frac: float = 0.70, val_frac: float = 0.15,
                min_idx: int = 100, oot_tickers: Sequence[str] = ("AAPL",)
                ) -> Dict[str, List[Tuple[SeriesData, int, int]]]:
    pools: Dict[str, List[Tuple[SeriesData, int, int]]] = {k: [] for k in SPLIT_NAMES}
    for _, s in sorted(series_map.items()):
        for split, (start, end) in split_ranges(
                len(s.close), s.ticker, train_frac, val_frac, min_idx, oot_tickers).items():
            if end > start:
                pools[split].append((s, int(start), int(end)))
    return pools


# ---------------------------------------------------------------------------
# Auswertung
# ---------------------------------------------------------------------------
def check_selection_split(split: str) -> None:
    if split not in ("train", "val"):
        raise ValueError(
            f"Auswahl nur auf train/val erlaubt, nicht auf {split!r} (Split-Guard)")


def evaluate_pool(pool: Sequence[Tuple[SeriesData, int, int]],
                  targets: Mapping[Tuple[str, str], np.ndarray],
                  config: BacktestConfig) -> Dict[str, Any]:
    rows = []
    for s, start, end in pool:
        tgt = np.asarray(targets[s.key], dtype=int)[start:end]
        # ATR einmal je Gesamtserie berechnet und je Split geslict durchreichen
        # (kein Warmup-Sprung an der Split-Grenze).
        res = run_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end], tgt,
            atr=s.atr[start:end], config=config, include_trades=False)
        rows.append(res)
    return aggregate_backtests(rows)


def method_targets(series_map: Mapping[Tuple[str, str], SeriesData]
                   ) -> Dict[str, Dict[Tuple[str, str], np.ndarray]]:
    out: Dict[str, Dict[Tuple[str, str], np.ndarray]] = {
        "buy_hold": {}, "flat": {}, "structure": {}, "sma": {}, "combination": {},
    }
    for key, s in sorted(series_map.items()):
        n = len(s.close)
        struct = s.get_structure(causal=True)["trend"]
        sma_trend = s.sma["trend"]
        out["buy_hold"][key] = np.ones(n, dtype=np.int8)
        out["flat"][key] = np.zeros(n, dtype=np.int8)
        out["structure"][key] = struct
        out["sma"][key] = sma_trend
        out["combination"][key] = combined_direction(struct, sma_trend)
    return out


def select_candidate_on_validation(series_map: Mapping[Tuple[str, str], SeriesData],
                                   pools: Mapping[str, Sequence[Tuple[SeriesData, int, int]]],
                                   exit_grid: Sequence[Mapping[str, Any]] = DEFAULT_EXIT_GRID,
                                   log: Optional[List[str]] = None
                                   ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    check_selection_split(SELECTION_SPLIT)
    candidate_log: List[Dict[str, Any]] = []
    targets = method_targets(series_map)["combination"]
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    for ex in exit_grid:
        cfg = BacktestConfig(
            cost_bps=COST_BPS, slippage_bps=SLIPPAGE_BPS,
            max_hold_bars=ex.get("max_hold_bars"),
            atr_stop_mult=float(ex.get("atr_stop_mult", 0.0)),
            atr_period=DEFAULT_ATR_PERIOD).validate()
        metrics = evaluate_pool(pools[SELECTION_SPLIT], targets, cfg)
        score = float(metrics["mean_net_return"])
        entry = {
            "max_hold_bars": cfg.max_hold_bars,
            "atr_stop_mult": cfg.atr_stop_mult,
            "val_mean_net_return": score,
            "val_total_trades": metrics["total_trades"],
            "val_mean_max_drawdown": metrics["mean_max_drawdown"],
        }
        candidate_log.append(entry)
        if best is None or score > best[0] + 1e-12 or (
                abs(score - best[0]) <= 1e-12
                and metrics["total_trades"] < best[1].get("val_total_trades", 10**9)):
            best = (score, entry)
    if best is None:
        raise MarktstrukturConfigError("kein gueltiger Kandidat im Exit-Gitter")
    selected = dict(best[1])
    selected["selection_split"] = SELECTION_SPLIT
    if log is not None:
        log(f"bester Exit-Kandidat (val): max_hold={selected['max_hold_bars']} "
            f"atr_stop={selected['atr_stop_mult']} "
            f"val_net={selected['val_mean_net_return']:+.4%}")
    return selected, candidate_log


def _events_from_structure(struct: Mapping[str, Any],
                           sma_trend: Optional[np.ndarray] = None,
                           require_concordant: bool = False) -> np.ndarray:
    sig = np.zeros(len(struct["trend"]), dtype=np.int8)
    up = struct["switch_up"].copy()
    down = struct["switch_down"].copy()
    if require_concordant and sma_trend is not None:
        up = up & (sma_trend == 1)
        down = down & (sma_trend == -1)
    sig[up] = 1
    sig[down] = -1
    return sig


def compute_relevance(series_map: Mapping[Tuple[str, str], SeriesData],
                      horizon: int = DEFAULT_HORIZON,
                      label_rule: Optional[Mapping[str, Any]] = None,
                      log: Optional[List[str]] = None) -> Dict[str, Any]:
    rule = dict(DEFAULT_LABEL_RULE)
    if label_rule:
        rule.update(dict(label_rule))
    per_series: Dict[str, Dict[str, Any]] = {}
    for _, s in sorted(series_map.items()):
        labels, evaluated = swing_labels(
            s.high, s.low, s.close,
            window_left=int(rule["window_left"]),
            window_right=int(rule["window_right"]),
            min_move_atr=float(rule["min_move_atr"]),
            atr_period=int(rule["atr_period"]))
        struct = s.get_structure(causal=True)
        struct_xp = s.get_structure(causal=False)
        signals = {
            "structure": _events_from_structure(struct),
            "structure_expost": _events_from_structure(struct_xp),
            "combination": _events_from_structure(
                struct, s.sma["trend"], require_concordant=True),
            "sma_cross": s.sma["cross"].astype(np.int8),
        }
        per_series[f"{s.ticker}_{s.timeframe}"] = {
            name: evaluate_relevance(sig, labels, evaluated, horizon=horizon)
            for name, sig in signals.items()
        }
    methods = sorted({m for d in per_series.values() for m in d})
    overall = {m: aggregate_relevance([d[m] for d in per_series.values() if m in d])
               for m in methods}
    by_tf: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    by_ticker: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for name, d in per_series.items():
        ticker, tf = name.split("_", 1)
        by_tf.setdefault(tf, {m: [] for m in methods})
        by_ticker.setdefault(ticker, {m: [] for m in methods})
        for m in methods:
            by_tf[tf][m].append(d[m])
            by_ticker[ticker][m].append(d[m])
    return {
        "horizon": int(horizon), "label_rule": rule,
        "pr_auc_score": "binary |signal| (0/1); Ties gruppiert",
        "pr_auc_weighting": "arithmetic mean over series weighted by n_bars_evaluated",
        "overall": overall,
        "by_timeframe": {tf: {m: aggregate_relevance(v) for m, v in d.items()}
                         for tf, d in sorted(by_tf.items())},
        "by_ticker": {tk: {m: aggregate_relevance(v) for m, v in d.items()}
                      for tk, d in sorted(by_ticker.items())},
        "per_series": per_series,
    }


def aggregate_concordance(items: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(items)
    n_valid = sum(int(r.get("n_valid", 0)) for r in rows)
    n_both = sum(int(r.get("n_both_directional", 0)) for r in rows)
    n_agree = sum(int(r.get("n_agree", 0)) for r in rows)
    n_disagree = sum(int(r.get("n_disagree", 0)) for r in rows)
    out: Dict[str, Any] = {
        "n_series": len(rows), "n_valid": n_valid,
        "n_both_directional": n_both, "n_agree": n_agree, "n_disagree": n_disagree,
        "concordance_rate": float(n_agree / n_both) if n_both else 0.0,
        "disagreement_rate": float(n_disagree / n_both) if n_both else 0.0,
    }
    for field in ("structure_to_next_sma", "sma_to_next_structure"):
        blocks = [r.get(field) for r in rows if isinstance(r.get(field), dict)]
        if field == "structure_to_next_sma" and blocks:
            for direction in ("up", "down"):
                ns = [int(b[direction]["n"]) for b in blocks
                      if direction in b and b[direction].get("n")]
                means = [float(b[direction]["mean"]) for b in blocks
                         if direction in b and b[direction].get("n")]
                out.setdefault(field, {})[direction] = {
                    "n": int(sum(ns)),
                    "mean_weighted": (float(sum(n * m for n, m in zip(ns, means)) / sum(ns))
                                      if sum(ns) else None),
                }
        elif field == "sma_to_next_structure" and blocks:
            ns = [int(b["n"]) for b in blocks if b.get("n")]
            means = [float(b["mean"]) for b in blocks if b.get("n")]
            out[field] = {
                "n": int(sum(ns)),
                "mean_weighted": (float(sum(n * m for n, m in zip(ns, means)) / sum(ns))
                                  if sum(ns) else None),
            }
    return out


def compute_concordance(series_map: Mapping[Tuple[str, str], SeriesData]) -> Dict[str, Any]:
    per_series: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for key, s in sorted(series_map.items()):
        struct = s.get_structure(causal=True)
        per_series[key] = concordance_metrics(
            struct["trend"], s.sma["trend"],
            structure_switch_up=struct["switch_up"],
            structure_switch_down=struct["switch_down"],
            sma_cross=s.sma["cross"], valid=s.sma["valid_trend"], max_bars=50)
    rows = list(per_series.values())
    by_tf: Dict[str, List[Dict[str, Any]]] = {}
    by_ticker: Dict[str, List[Dict[str, Any]]] = {}
    for (ticker, tf), cm in per_series.items():
        by_tf.setdefault(tf, []).append(cm)
        by_ticker.setdefault(ticker, []).append(cm)
    return {
        "overall": aggregate_concordance(rows),
        "by_timeframe": {tf: aggregate_concordance(v) for tf, v in sorted(by_tf.items())},
        "by_ticker": {tk: aggregate_concordance(v) for tk, v in sorted(by_ticker.items())},
        "per_series": {f"{tk}_{tf}": v for (tk, tf), v in sorted(per_series.items())},
    }


def _average_metric_list(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not items:
        return {}
    out: Dict[str, Any] = {}
    for key in ("n_series", "mean_net_return", "median_net_return", "mean_trades",
                "total_trades", "mean_position_changes", "total_position_changes",
                "mean_max_drawdown", "hit_rate"):
        vals = [float(x.get(key, 0.0)) for x in items]
        out[key] = float(np.mean(vals))
    pfs = [x.get("mean_profit_factor") for x in items if x.get("mean_profit_factor") is not None]
    out["mean_profit_factor"] = float(np.mean(pfs)) if pfs else None
    return out


def evaluate_negative_controls(series_map: Mapping[Tuple[str, str], SeriesData],
                               pools: Mapping[str, Sequence[Tuple[SeriesData, int, int]]],
                               config: BacktestConfig,
                               seeds: Sequence[int] = DEFAULT_SEEDS,
                               shift_bars: int = NEGATIVE_SHIFT_BARS) -> Dict[str, Any]:
    base_targets = method_targets(series_map)
    clean = {split: evaluate_pool(pools[split], base_targets["combination"], config)
             for split in SPLIT_NAMES}
    controls: Dict[str, Dict[str, Any]] = {}
    for method_key in ("combination", "structure", "sma"):
        shuf: Dict[str, Any] = {}
        shift: Dict[str, Any] = {}
        for split in SPLIT_NAMES:
            seed_metrics = []
            for seed in seeds:
                shuf_targets = {
                    key: shuffle_array(arr, int(seed) + idx)
                    for idx, (key, arr) in enumerate(sorted(base_targets[method_key].items()))
                }
                seed_metrics.append(evaluate_pool(pools[split], shuf_targets, config))
            shuf[split] = _average_metric_list(seed_metrics)
            shift_targets = {key: shift_array(arr, int(shift_bars), fill=0)
                             for key, arr in base_targets[method_key].items()}
            shift[split] = evaluate_pool(pools[split], shift_targets, config)
        controls[f"{method_key}_shuffled"] = shuf
        controls[f"{method_key}_shifted"] = shift
    return {
        "seeds": [int(x) for x in seeds],
        "shift_bars": int(shift_bars),
        "clean_combination": clean,
        "controls": controls,
    }


def summarize_negative_control(clean: Mapping[str, Any], shuffled: Mapping[str, Any],
                               shifted: Mapping[str, Any], baseline: Mapping[str, Any],
                               tol: float = 0.005) -> Dict[str, Any]:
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


def judge_hypothesis(relevance_overall: Mapping[str, Any],
                     concordance_overall: Mapping[str, Any],
                     backtests: Mapping[str, Any],
                     negative_control: Mapping[str, Any]) -> Dict[str, Any]:
    splits = ("val", "test", "oot")
    combo = backtests["combination"]
    struct = backtests["structure"]
    sma = backtests["sma"]
    buy_hold = backtests["buy_hold"]
    flat = backtests["flat"]

    def net(block: Mapping[str, Any], split: str) -> float:
        return float(block[split].get("mean_net_return", 0.0))

    combo_positive_all = all(net(combo, s) > 0.0 for s in splits)
    combo_beats_single_all = all(
        net(combo, s) > net(struct, s) and net(combo, s) > net(sma, s)
        for s in splits)
    combo_beats_buyhold_all = all(net(combo, s) > net(buy_hold, s) for s in splits)
    combo_beats_flat_all = all(net(combo, s) > net(flat, s) for s in splits)
    neg_ok = bool(negative_control.get("ok", False))
    causal_advantage = bool(combo_positive_all and combo_beats_single_all
                            and combo_beats_buyhold_all and combo_beats_flat_all
                            and neg_ok)

    conc_rate = float(concordance_overall.get("concordance_rate", 0.0))
    rel_combo = relevance_overall.get("combination", {})
    rel_lift = rel_combo.get("lift")
    rel_supported = rel_lift is not None and float(rel_lift) > 1.0
    concordance_supported = conc_rate > 0.5
    method_proven = bool(concordance_supported and rel_supported)

    if method_proven and causal_advantage:
        verdict = ("bestätigt: Struktur und SMA sind mehrheitlich konkordant, "
                   "die Kombination trifft Richtungswechsel besser als die Basisrate "
                   "und liefert netto einen kausalen Vorteil über Validation, Test und OOT.")
        answer_method = "ja – mehrheitlich konkordant und relevanzstärker als die Basisrate."
        answer_profit = "ja – kausaler Netto-Vorteil über alle Splits nach Kosten."
    elif method_proven and not causal_advantage:
        verdict = ("methodisch teilweise: Konkordanz/Relevanz der Kombination sind positiv, "
                   "aber kein kausaler Netto-Vorteil über alle Splits – als handelbare Regel nicht bestätigt.")
        answer_method = "teilweise – mehrheitlich konkordant und Relevanzlift > 1, aber nicht durchgängig robust."
        answer_profit = "nein – kein kausaler Netto-Vorteil über Validation, Test und OOT."
    elif causal_advantage and not method_proven:
        verdict = ("teilweise: kausaler Netto-Vorteil über alle Splits, aber die Methode "
                   "ist nicht durch Konkordanz und Relevanzlift durchgängig bestätigt.")
        answer_method = "nein/teilweise – Konkordanz oder Relevanzlift nicht ausreichend bestätigt."
        answer_profit = "ja – kausaler Netto-Vorteil über alle Splits nach Kosten."
    elif concordance_supported and not rel_supported and not causal_advantage:
        verdict = ("teilweise/nicht bestätigt: Struktur und SMA sind mehrheitlich konkordant, "
                   "aber die Kombination trifft Richtungswechsel nicht besser als die "
                   "Basisrate (Lift < 1) und liefert keinen kausalen Netto-Vorteil über "
                   "alle Splits.")
        answer_method = ("teilweise – mehrheitlich konkordant, aber Relevanzlift der "
                         "Kombination < 1; als Methode nicht durchgängig bestätigt.")
        answer_profit = "nein – kein kausaler Netto-Vorteil über Validation, Test und OOT."
    else:
        verdict = ("widerlegt/nicht bestätigt: weder positive Konkordanz/Relevanz "
                   "noch kausaler Netto-Vorteil über alle Splits.")
        answer_method = "nein – Konkordanz/Relevanz der Kombination nicht belastbar bestätigt."
        answer_profit = "nein – kein kausaler Netto-Vorteil über Validation, Test und OOT."
    return {
        "verdict": verdict,
        "answer_method": answer_method,
        "answer_profitability": answer_profit,
        "method_proven": method_proven,
        "concordance_rate": conc_rate,
        "concordance_supported": concordance_supported,
        "combination_relevance_lift": rel_lift,
        "relevance_supported": rel_supported,
        "combination_positive_all_splits": bool(combo_positive_all),
        "combination_beats_structure_and_sma_all_splits": bool(combo_beats_single_all),
        "combination_beats_buy_hold_all_splits": bool(combo_beats_buyhold_all),
        "combination_beats_flat_all_splits": bool(combo_beats_flat_all),
        "negative_control_ok": neg_ok,
        "causal_tradeable_advantage": causal_advantage,
        "export_package": causal_advantage,
    }


# ---------------------------------------------------------------------------
# Report/Lauf
# ---------------------------------------------------------------------------
def _fmt_pf(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):.2f}"


def _comparison_csv(result: Mapping[str, Any]) -> str:
    lines = ["method,split,mean_net_return,median_net_return,mean_trades,total_trades,"
             "mean_max_drawdown,hit_rate,mean_profit_factor"]
    for method, splits in result["backtests"].items():
        for split in SPLIT_NAMES:
            m = splits[split]
            pf = m.get("mean_profit_factor")
            pf_txt = "" if pf is None else f"{float(pf):.6f}"
            lines.append(
                f"{method},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f},{pf_txt}")
    for key, splits in result["negative_control"]["controls"].items():
        for split in SPLIT_NAMES:
            m = splits[split]
            pf = m.get("mean_profit_factor")
            pf_txt = "" if pf is None else f"{float(pf):.6f}"
            lines.append(
                f"{key},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f},{pf_txt}")
    return "\n".join(lines) + "\n"


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):+.3%}"


def _fmt_lift(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):.3f}"


def _render_report(result: Mapping[str, Any]) -> str:
    sel = result["selected"]
    cfg = result["config"]
    v = result["verdict"]
    rel = result["relevance"]["overall"]
    conc = result["concordance"]["overall"]
    bt = result["backtests"]
    neg = result["negative_control"]
    params = cfg["sma"]
    lines = [
        "# A48 – Marktstruktur (SMA5/SMA10-Segmente) + SMA(38/80): Bericht (Methoden-Korrektur)",
        "",
        f"- Experiment-ID: `{result['experiment_id']}` (ersetzt die überholte Mappe `..._sma004`)",
        f"- SMAs auf Close: SMA{params['sma5']}/SMA{params['sma10']} für Segmente, "
        f"SMA{params['sma38']}/SMA{params['sma80']} für die Richtung.",
        "- Segmente: SMA5>SMA10 → lokales High = höchstes High; SMA5<SMA10 → lokales Low "
        "= tiefstes Low; Bestätigung erst am nächsten SMA5/SMA10-Cross (Cross-Bar).",
        f"- Seeds (Negativkontrolle): {result['seeds']}; deterministischer Backtest",
        "- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.",
        f"- Kosten: {cfg['backtest']['cost_bps']} bps Kommission + "
        f"{cfg['backtest']['slippage_bps']} bps Slippage pro Positionswechsel.",
        f"- Auswahl auf Validation: `max_hold_bars={sel['max_hold_bars']}`, "
        f"`atr_stop_mult={sel['atr_stop_mult']}`.",
        f"- Dauer: {result['duration_s']:.1f}s",
        "",
        "## Urteil",
        "",
        f"**{v['verdict']}**",
        "",
        f"- (a) Ist die Kombination als Methode zur Richtungsbestimmung bewährt? {v['answer_method']}",
        f"- (b) Lässt sie sich netto gewinnbringend ausnutzen? {v['answer_profitability']}",
        f"- Kausaler Netto-Vorteil / Paket-Export: `{v['export_package']}` "
        "(Export-Kriterium: netto positiv über alle Splits, besser als Struktur/SMA "
        "allein, Buy & Hold und Flat, Negativkontrolle bestanden; bestehende "
        "RHCharting-Pakete unverändert, kein neues Paket ohne bestätigten Vorteil).",
        "",
        "## Methodenvergleich: Konkordanz & Abstände (kausal)",
        "",
        f"- Gültige Bars gesamt: {conc['n_valid']}, beidseitig gerichtet: {conc['n_both_directional']}",
        f"- Übereinstimmung: {conc['n_agree']} ({conc['concordance_rate']:.2%}), "
        f"Widerspruch: {conc['n_disagree']} ({conc['disagreement_rate']:.2%})",
    ]
    nxt = conc.get("structure_to_next_sma", {})
    for direction in ("up", "down"):
        d = nxt.get(direction, {})
        mean_val = d.get("mean_weighted")
        mean_txt = f"{mean_val:.2f}" if mean_val is not None else "–"
        lines.append(
            f"- Bars bis zum nächsten gleichgerichteten SMA38/80-Cross "
            f"(Struktur→SMA, {direction}): n={d.get('n',0)}, Mittel {mean_txt}")
    sma_nxt = conc.get("sma_to_next_structure", {})
    sma_mean = sma_nxt.get("mean_weighted")
    sma_mean_txt = f"{sma_mean:.2f}" if sma_mean is not None else "–"
    lines.append(
        f"- Bars bis zum nächsten gleichgerichteten Strukturereignis "
        f"(SMA→Struktur): n={sma_nxt.get('n',0)}, Mittel {sma_mean_txt}")
    lines.append(
        "- Beide Abstandsmaße sind nicht vorzeichenbehaftet und asymmetrisch "
        "(jeweils nächstes gleichgerichtetes Gegenereignis ab t, Wert >= 0); "
        "daraus ist keine Vorlauf-/Nachlauf- oder Frühindikator-Aussage ableitbar.")
    lines += [
        "",
        "### Konkordanz je Timeframe",
        "",
        "| Timeframe | n beidseitig | Übereinstimmung | Widerspruch |",
        "|---|---:|---:|---:|",
    ]
    for tf, c in result["concordance"]["by_timeframe"].items():
        lines.append(
            f"| {tf} | {c['n_both_directional']} | {c['concordance_rate']:.2%} | "
            f"{c['disagreement_rate']:.2%} |")
    lines += [
        "",
        "## Relevanzstatistik (kausal, H=" + str(result["relevance"]["horizon"]) + ")",
        "",
        "Trefferquote/Basisrate/Lift/PR-AUC für Richtungswechsel-Signale gegen "
        "Wendepunkt-Labels (`swing_high_low`); Ex-post-Struktur (`causal=False`) "
        "ist als Lookahead-Obergrenze klar getrennt und nicht handelbar.",
        "",
        "| Methode | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for method in sorted(rel):
        r = rel[method]
        ci = r.get("hit_rate_ci", {})
        ci_txt = (f"{ci.get('low',0):.2%}–{ci.get('high',0):.2%}"
                  if ci.get("low") is not None else "–")
        lines.append(
            f"| {method} | {r['n_signals']} | {r['hit_rate']:.2%} ({ci_txt}) | "
            f"{r['base_rate']:.2%} | {_fmt_lift(r.get('lift'))} | {r['pr_auc']:.3f} |")
    lines += [
        "",
        "### Relevanz Aufwärts/Abwärts (kausal)",
        "",
        "| Methode | n bull | Treffer bull | Basis bull | Lift bull | PR-AUC bull | "
        "n bear | Treffer bear | Basis bear | Lift bear | PR-AUC bear |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method in sorted(rel):
        r = rel[method]
        lines.append(
            f"| {method} | {r.get('n_bull',0)} | {r.get('bull_hit_rate',0.0):.2%} | "
            f"{r.get('bull_base_rate',0.0):.2%} | {_fmt_lift(r.get('bull_lift'))} | "
            f"{r.get('pr_auc_bull',0.0):.3f} | {r.get('n_bear',0)} | "
            f"{r.get('bear_hit_rate',0.0):.2%} | {r.get('bear_base_rate',0.0):.2%} | "
            f"{_fmt_lift(r.get('bear_lift'))} | {r.get('pr_auc_bear',0.0):.3f} |")
    lines += [
        "",
        "### Relevanz je Timeframe (Kombination)",
        "",
        "| Timeframe | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for tf, methods in result["relevance"]["by_timeframe"].items():
        r = methods.get("combination", {})
        ci = r.get("hit_rate_ci", {})
        ci_txt = (f"{ci.get('low',0):.2%}–{ci.get('high',0):.2%}"
                  if ci.get("low") is not None else "–")
        lines.append(
            f"| {tf} | {r.get('n_signals',0)} | {r.get('hit_rate',0.0):.2%} ({ci_txt}) | "
            f"{r.get('base_rate',0.0):.2%} | {_fmt_lift(r.get('lift'))} | "
            f"{r.get('pr_auc',0.0):.3f} |")
    lines += [
        "",
        "### Relevanz je Ticker (Kombination)",
        "",
        "| Ticker | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for ticker, methods in result["relevance"]["by_ticker"].items():
        r = methods.get("combination", {})
        ci = r.get("hit_rate_ci", {})
        ci_txt = (f"{ci.get('low',0):.2%}–{ci.get('high',0):.2%}"
                  if ci.get("low") is not None else "–")
        lines.append(
            f"| {ticker} | {r.get('n_signals',0)} | {r.get('hit_rate',0.0):.2%} ({ci_txt}) | "
            f"{r.get('base_rate',0.0):.2%} | {_fmt_lift(r.get('lift'))} | "
            f"{r.get('pr_auc',0.0):.3f} |")
    lines += [
        "",
        "## Backtest netto nach Kosten (5+1 bps pro Positionswechsel)",
        "",
        "| Methode | Split | Ø Rendite | Median | Ø Trades | Max DD | Trefferquote | Profit-Faktor |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method in sorted(bt):
        for split in ("val", "test", "oot"):
            m = bt[method][split]
            lines.append(
                f"| {method} | {split} | {_fmt_pct(m.get('mean_net_return'))} | "
                f"{_fmt_pct(m.get('median_net_return'))} | {m.get('mean_trades',0.0):.1f} | "
                f"{m.get('mean_max_drawdown',0.0):.2%} | {m.get('hit_rate',0.0):.2%} | "
                f"{_fmt_pf(m.get('mean_profit_factor'))} |")
    lines += [
        "",
        "- Profit-Faktor = Mittel über Serien-PFs (nur Serien mit Trades); "
        "`comparison.csv` enthält dieselbe Spalte `mean_profit_factor`.",
        "",
        "## Negativkontrolle",
        "",
        "| Kontrolle | Split | Ø Rendite | Ø Trades |",
        "|---|---|---:|---:|",
    ]
    for key, splits in sorted(neg["controls"].items()):
        for split in SPLIT_NAMES:
            m = splits[split]
            lines.append(
                f"| {key} | {split} | {_fmt_pct(m.get('mean_net_return'))} | "
                f"{m.get('mean_trades',0.0):.1f} |")
    expost_lift = _fmt_lift(rel.get("structure_expost", {}).get("lift"))
    causal_struct_lift = _fmt_lift(rel.get("structure", {}).get("lift"))
    lines += [
        "",
        f"- Negativkontrolle ok (kein systematischer Vorteil): `{neg['summary']['ok']}` "
        "– `ok` prüft alle vier Splits (train/val/test/oot); systematischer Vorteil "
        "nur, wenn geshuffelt UND verschoben die Buy-&-Hold-Baseline um die Toleranz "
        "(0,5 %) schlagen und mindestens eine Kontrolle die saubere Variante erreicht.",
        "",
        "## Grenzen & Einordnung",
        "",
        "- Segment-Extrema sind erst am nächsten SMA5/SMA10-Cross bestätigt und daher "
        "verzögert; die Ex-post-Variante (Extrem am tatsächlichen Extrempunkt) ist "
        f"Lookahead-Obergrenze (Lift {expost_lift} vs. kausal {causal_struct_lift}) und "
        "nicht handelbar.",
        "- EQ-Vergleich benachbarter Highs/Lows nutzt relative Toleranz 1e-12; bei "
        "EQ/Mischung bleibt die vorherige Strukturrichtung erhalten (Hysterese).",
        "- Die Abstandsmaße Struktur→SMA und SMA→Struktur sind nicht vorzeichenbehaftet "
        "und asymmetrisch (nächstes gleichgerichtetes Gegenereignis ab t innerhalb "
        "max. 50 Bars, Wert >= 0); sie belegen keinen Vorlauf und rechtfertigen keine "
        "Frühindikator-Aussage.",
        "- PR-AUC nutzt einen binären Score `|signal|` (0/1), keine kontinuierliche "
        "Signalstärke; die Aussagekraft ist damit begrenzt (im Wesentlichen "
        "Precision/Recall der Ereignismenge, Ties gruppiert). Aggregierte PR-AUC ist "
        "nach `n_bars_evaluated` gewichtet (dokumentiert in `aggregate_relevance`).",
        "- ATR wird einmal je Gesamtserie berechnet und je Split geslict an den "
        "Backtest durchgereicht (kein Warmup-Sprung an der Split-Grenze).",
        "- ATR-Stop wird exakt zum Stop-Preis gefüllt (keine Gaps/Slippage darüber "
        "hinaus; die 5+1 bps pro Positionswechsel werden zusätzlich berechnet).",
        "- 33 CSVs (11 Ticker × 5Min/15Min/1Hour); die Tests sind keine Anlageberatung, "
        "und ein positives Einzelergebnis wäre kein Profitabilitätsversprechen.",
        "- Keine Optimierung auf Test/OOT; Parameterwahl ausschließlich auf Validation.",
        "",
        "## Reproduktion",
        "",
        "```bash",
        f"python3 rl_trader/experiments/{EXPERIMENT_ID}/run_a48.py "
        f"--out-dir rl_trader/experiments/{EXPERIMENT_ID}/results/run001",
        "```",
        "",
        f"- Datenmanifest combined_sha256: `{result['data_manifest']['combined_sha256']}`",
        f"- Dateien im Datenmanifest: {result['data_manifest']['n_files']}",
    ]
    return "\n".join(lines) + "\n"


def run_experiment(exp_dir: Path, out_dir: Path, data_root: str = DEFAULT_DATA_ROOT,
                   seeds: Sequence[int] = DEFAULT_SEEDS,
                   allow_overwrite: bool = False,
                   exit_grid: Sequence[Mapping[str, Any]] = DEFAULT_EXIT_GRID,
                   horizon: int = DEFAULT_HORIZON) -> Dict[str, Any]:
    exp_dir = Path(exp_dir)
    validate_exp_id(exp_dir.name)
    out_dir = ensure_output_dir(Path(out_dir), allow_overwrite=allow_overwrite)
    t0 = time.time()
    logs: List[str] = []
    seed_list = [int(x) for x in seeds]
    write_source_manifest(exp_dir, seed=seed_list[0] if seed_list else BASE_SEED)

    def log(msg: str) -> None:
        logs.append(msg)
        print(msg, flush=True)

    frames = load_raw_frames(data_root)
    series_map = build_series(frames)
    pools = split_pools(series_map)
    log(f"{len(series_map)} Serien geladen; Pools: "
        + ", ".join(f"{k}={len(v)}" for k, v in pools.items()))

    selected, candidate_log = select_candidate_on_validation(
        series_map, pools, exit_grid=exit_grid, log=log)
    bt_cfg = BacktestConfig(
        cost_bps=COST_BPS, slippage_bps=SLIPPAGE_BPS,
        max_hold_bars=selected["max_hold_bars"],
        atr_stop_mult=float(selected["atr_stop_mult"]),
        atr_period=DEFAULT_ATR_PERIOD).validate()

    targets = method_targets(series_map)
    backtests: Dict[str, Dict[str, Any]] = {}
    for name in ("buy_hold", "flat", "structure", "sma", "combination"):
        backtests[name] = {
            split: evaluate_pool(pools[split], targets[name], bt_cfg)
            for split in SPLIT_NAMES
        }
    log("Backtests abgeschlossen; Urteil wird berechnet.")

    relevance = compute_relevance(series_map, horizon=horizon, log=logs)
    concordance = compute_concordance(series_map)
    negative = evaluate_negative_controls(
        series_map, pools, bt_cfg, seeds=seed_list)
    neg_summary_by_split = {}
    for split in SPLIT_NAMES:
        neg_summary_by_split[split] = summarize_negative_control(
            negative["clean_combination"][split],
            negative["controls"]["combination_shuffled"][split],
            negative["controls"]["combination_shifted"][split],
            backtests["buy_hold"][split],
        )
    negative["summary"] = {
        "ok": all(v["ok"] for v in neg_summary_by_split.values()),
        "by_split": neg_summary_by_split,
    }
    verdict = judge_hypothesis(
        relevance["overall"], concordance["overall"], backtests, negative["summary"])

    params = series_map[ sorted(series_map.keys())[0] ].sma["params"] if series_map else {
        "sma5": DEFAULT_SMA5, "sma10": DEFAULT_SMA10,
        "sma38": DEFAULT_SMA38, "sma80": DEFAULT_SMA80,
    }
    result: Dict[str, Any] = {
        "experiment_id": EXPERIMENT_ID,
        "method": "sma5_sma10_segments_confirmed_at_cross__direction_sma38_sma80",
        "seeds": seed_list, "seed": seed_list[0],
        "data_root_hint": "raw_data (33 CSVs)",
        "config": {
            "seeds": seed_list, "selection_split": SELECTION_SPLIT,
            "split_fracs": {"train": 0.70, "val": 0.15, "test": 0.15},
            "oot_tickers": ["AAPL"], "min_idx": 100,
            "sma": {
                "sma5": int(params["sma5"]), "sma10": int(params["sma10"]),
                "sma38": int(params["sma38"]), "sma80": int(params["sma80"]),
                "atr_period": int(params.get("atr_period", DEFAULT_ATR_PERIOD)),
            },
            "exit_grid": [dict(x) for x in exit_grid],
            "backtest": {
                "cost_bps": bt_cfg.cost_bps, "slippage_bps": bt_cfg.slippage_bps,
                "max_hold_bars": bt_cfg.max_hold_bars,
                "atr_stop_mult": bt_cfg.atr_stop_mult,
                "atr_period": bt_cfg.atr_period,
            },
            "negative_control": {"seeds": seed_list, "shift_bars": NEGATIVE_SHIFT_BARS},
        },
        "data_manifest": data_manifest(data_root),
        "source_manifest": snapshot_files(exp_dir),
        "candidate_validation": candidate_log,
        "selected": selected,
        "relevance": relevance,
        "concordance": concordance,
        "backtests": backtests,
        "negative_control": negative,
        "verdict": verdict,
        "log": logs,
        "duration_s": time.time() - t0,
    }
    (out_dir / "results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    (out_dir / "selected_params.json").write_text(
        json.dumps({
            "experiment_id": EXPERIMENT_ID,
            "seed": seed_list[0], "seeds": seed_list,
            "selected": selected, "selection_split": SELECTION_SPLIT,
            "sma": result["config"]["sma"],
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "comparison.csv").write_text(_comparison_csv(result), encoding="utf-8")
    reports_dir = out_dir.parent / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "a48_marktstruktur_sma_report.md"
    report_path.write_text(_render_report(result), encoding="utf-8")
    log(f"A48 (sma005) fertig in {result['duration_s']:.1f}s; Urteil: {verdict['verdict']}")
    return result
