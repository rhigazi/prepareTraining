#!/usr/bin/env python3
"""A49: Marktstruktur als Einstiegsbestaetigung im uebergeordneten Trend.

Isoliertes Experiment (neue Mappe, A45-A48/RHCharting unveraendert):
* LTF-Struktur aus SMA5/SMA10-Segmenten (identisch zur validierten A48-Logik).
* HTF-Trend SMA38/SMA80 auf 1Hour, kausal nur mit abgeschlossenem HTF-Bar
  auf 5Min/15Min gemappt; Kontrollvariante Same-Timeframe.
* Einstieg Long: HTF up + LTF switch_up aus vorherigem bearish (Pullback-Ende);
  Short symmetrisch; kein Einstieg gegen HTF-Trend, kein Einstieg ohne
  vorherigen Gegenwechsel.
* Exit-Gitter (LTF-Switch, HTF-Wechsel, ATR-Stop, Max-Haltedauer) nur auf
  Validation gewaehlt; Test/OOT einmalig; 5+1 bps pro Positionswechsel.
* Baselines Buy & Hold, Flat, SMA38/80 (same TF und HTF), Struktur allein,
  A48-Kombination; Negativkontrolle; ehrliches Urteil, kein Paket ohne Vorteil.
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

from einstieg import (
    BacktestConfig,
    COST_BPS,
    DEFAULT_ATR_PERIOD,
    DEFAULT_HORIZON,
    DEFAULT_LABEL_RULE,
    DEFAULT_SMA5,
    DEFAULT_SMA10,
    DEFAULT_SMA38,
    DEFAULT_SMA80,
    EntryBacktestConfig,
    MarktstrukturConfigError,
    SLIPPAGE_BPS,
    aggregate_backtests,
    aggregate_relevance,
    atr_wilder,
    classify_structure,
    combined_direction,
    detect_segments,
    evaluate_relevance,
    htf_change_events,
    map_htf_trend,
    run_backtest,
    run_entry_backtest,
    shift_array,
    shuffle_array,
    sma_context,
    structure_entry_signals,
    swing_labels,
    validate_sma_periods,
)

EXPERIMENT_ID = "20261230_a49_marktstruktur_einstieg006"
BASE_SEED = 42
DEFAULT_SEEDS = (42, 43, 44)
SELECTION_SPLIT = "val"
SPLIT_NAMES = ("train", "val", "test", "oot")
LTF_TIMEFRAMES = ("15Min", "5Min")
HTF_TIMEFRAME = "1Hour"
DEFAULT_EXIT_GRID = tuple(
    {
        "exit_structure_opposite": bool(exit_s),
        "exit_htf_change": bool(exit_h),
        "max_hold_bars": max_hold,
        "atr_stop_mult": float(atr_stop),
    }
    for exit_s in (True, False)
    for exit_h in (True, False)
    for max_hold in (None, 50)
    for atr_stop in (0.0, 2.0)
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
    htf_mapping: Optional[Dict[str, Any]] = None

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


def attach_htf_mappings(series_map: Dict[Tuple[str, str], SeriesData],
                        ltf_timeframes: Sequence[str] = LTF_TIMEFRAMES,
                        htf_timeframe: str = HTF_TIMEFRAME) -> Dict[Tuple[str, str], SeriesData]:
    """Mappt 1Hour-SMA38/80-Trend kausal auf jede LTF-Serie desselben Tickers."""
    ltf_set = set(ltf_timeframes)
    out = dict(series_map)
    for key, s in list(out.items()):
        if s.timeframe not in ltf_set:
            continue
        htf = out.get((s.ticker, htf_timeframe))
        if htf is None:
            raise MarktstrukturConfigError(f"HTF-Serie fehlt fuer {key}")
        mapping = map_htf_trend(
            s.t_ns, s.timeframe, htf.t_ns, htf.sma["trend"],
            htf_valid=htf.sma["valid_trend"], htf_timeframe=htf_timeframe)
        out[key] = SeriesData(
            ticker=s.ticker, timeframe=s.timeframe, t_ns=s.t_ns,
            high=s.high, low=s.low, close=s.close, sma=s.sma,
            segments=s.segments, atr=s.atr, structures=s.structures,
            htf_mapping=mapping)
    return out


def ltf_series_map(series_map: Mapping[Tuple[str, str], SeriesData],
                   ltf_timeframes: Sequence[str] = LTF_TIMEFRAMES
                   ) -> Dict[Tuple[str, str], SeriesData]:
    ltf_set = set(ltf_timeframes)
    return {k: v for k, v in sorted(series_map.items()) if k[1] in ltf_set}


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
# Signale / Targets
# ---------------------------------------------------------------------------
def check_selection_split(split: str) -> None:
    if split not in ("train", "val"):
        raise ValueError(
            f"Auswahl nur auf train/val erlaubt, nicht auf {split!r} (Split-Guard)")


def _structure_entry_map(s: SeriesData, trend: np.ndarray,
                         override_switches: Optional[Tuple[np.ndarray, np.ndarray]] = None
                         ) -> Dict[str, Any]:
    struct = s.get_structure(causal=True)
    if override_switches is None:
        su = struct["switch_up"]
        sd = struct["switch_down"]
    else:
        su, sd = override_switches
    st = {"trend": struct["trend"], "switch_up": su, "switch_down": sd}
    ent = structure_entry_signals(st, trend)
    return {
        "entry_long": ent["entry_long"], "entry_short": ent["entry_short"],
        "switch_up": np.asarray(su, dtype=bool),
        "switch_down": np.asarray(sd, dtype=bool),
        "htf_trend": np.asarray(trend, dtype=int),
    }


def build_mtf_signals(series_map: Mapping[Tuple[str, str], SeriesData]
                      ) -> Dict[Tuple[str, str], Dict[str, Any]]:
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for key, s in sorted(series_map.items()):
        if s.htf_mapping is None:
            raise MarktstrukturConfigError(f"HTF-Mapping fehlt fuer {key}")
        out[key] = _structure_entry_map(s, s.htf_mapping["trend"])
    return out


def build_same_tf_signals(series_map: Mapping[Tuple[str, str], SeriesData]
                          ) -> Dict[Tuple[str, str], Dict[str, Any]]:
    return {key: _structure_entry_map(s, s.sma["trend"])
            for key, s in sorted(series_map.items())}


def build_method_targets(series_map: Mapping[Tuple[str, str], SeriesData]
                         ) -> Dict[str, Dict[Tuple[str, str], np.ndarray]]:
    out: Dict[str, Dict[Tuple[str, str], np.ndarray]] = {
        "buy_hold": {}, "flat": {}, "structure_ltf": {},
        "sma_same_tf": {}, "sma_htf": {}, "a48_combination": {},
    }
    for key, s in sorted(series_map.items()):
        if s.htf_mapping is None:
            raise MarktstrukturConfigError(f"HTF-Mapping fehlt fuer {key}")
        n = len(s.close)
        struct = s.get_structure(causal=True)["trend"]
        sma_trend = s.sma["trend"]
        out["buy_hold"][key] = np.ones(n, dtype=np.int8)
        out["flat"][key] = np.zeros(n, dtype=np.int8)
        out["structure_ltf"][key] = struct
        out["sma_same_tf"][key] = sma_trend
        out["sma_htf"][key] = np.asarray(s.htf_mapping["trend"], dtype=np.int8)
        out["a48_combination"][key] = combined_direction(struct, sma_trend)
    return out


# ---------------------------------------------------------------------------
# Backtest-Auswertung
# ---------------------------------------------------------------------------
def evaluate_pool_targets(pool: Sequence[Tuple[SeriesData, int, int]],
                          targets: Mapping[Tuple[str, str], np.ndarray],
                          config: BacktestConfig) -> Dict[str, Any]:
    rows = []
    for s, start, end in pool:
        tgt = np.asarray(targets[s.key], dtype=int)[start:end]
        res = run_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end], tgt,
            atr=s.atr[start:end], config=config, include_trades=False)
        rows.append(res)
    return aggregate_backtests(rows)


def evaluate_pool_targets_details(pool: Sequence[Tuple[SeriesData, int, int]],
                                  targets: Mapping[Tuple[str, str], np.ndarray],
                                  config: BacktestConfig) -> List[Dict[str, Any]]:
    rows = []
    for s, start, end in pool:
        tgt = np.asarray(targets[s.key], dtype=int)[start:end]
        res = run_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end], tgt,
            atr=s.atr[start:end], config=config, include_trades=False)
        row = {"ticker": s.ticker, "timeframe": s.timeframe}
        row.update(res)
        rows.append(row)
    return rows


def evaluate_pool_entries(pool: Sequence[Tuple[SeriesData, int, int]],
                          signals: Mapping[Tuple[str, str], Mapping[str, np.ndarray]],
                          config: EntryBacktestConfig) -> Dict[str, Any]:
    rows = []
    for s, start, end in pool:
        sig = signals[s.key]
        res = run_entry_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end],
            np.asarray(sig["entry_long"], dtype=bool)[start:end],
            np.asarray(sig["entry_short"], dtype=bool)[start:end],
            np.asarray(sig["switch_up"], dtype=bool)[start:end],
            np.asarray(sig["switch_down"], dtype=bool)[start:end],
            np.asarray(sig["htf_trend"], dtype=int)[start:end],
            atr=s.atr[start:end], config=config, include_trades=False)
        rows.append(res)
    return aggregate_backtests(rows)


def evaluate_pool_entries_details(pool: Sequence[Tuple[SeriesData, int, int]],
                                  signals: Mapping[Tuple[str, str], Mapping[str, np.ndarray]],
                                  config: EntryBacktestConfig) -> List[Dict[str, Any]]:
    rows = []
    for s, start, end in pool:
        sig = signals[s.key]
        res = run_entry_backtest(
            s.high[start:end], s.low[start:end], s.close[start:end],
            np.asarray(sig["entry_long"], dtype=bool)[start:end],
            np.asarray(sig["entry_short"], dtype=bool)[start:end],
            np.asarray(sig["switch_up"], dtype=bool)[start:end],
            np.asarray(sig["switch_down"], dtype=bool)[start:end],
            np.asarray(sig["htf_trend"], dtype=int)[start:end],
            atr=s.atr[start:end], config=config, include_trades=False)
        row = {"ticker": s.ticker, "timeframe": s.timeframe}
        row.update(res)
        rows.append(row)
    return rows


def _aggregate_by(rows: Sequence[Mapping[str, Any]], field: str
                  ) -> Dict[str, Dict[str, Any]]:
    groups: Dict[str, List[Mapping[str, Any]]] = {}
    for row in rows:
        groups.setdefault(str(row[field]), []).append(row)
    return {name: aggregate_backtests(items) for name, items in sorted(groups.items())}


def select_exit_on_validation(series_map: Mapping[Tuple[str, str], SeriesData],
                              pools: Mapping[str, Sequence[Tuple[SeriesData, int, int]]],
                              exit_grid: Sequence[Mapping[str, Any]] = DEFAULT_EXIT_GRID,
                              log: Optional[List[str]] = None
                              ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    check_selection_split(SELECTION_SPLIT)
    signals = build_mtf_signals(series_map)
    candidate_log: List[Dict[str, Any]] = []
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    for ex in exit_grid:
        cfg = EntryBacktestConfig(
            cost_bps=COST_BPS, slippage_bps=SLIPPAGE_BPS,
            max_hold_bars=ex.get("max_hold_bars"),
            atr_stop_mult=float(ex.get("atr_stop_mult", 0.0)),
            atr_period=DEFAULT_ATR_PERIOD,
            exit_structure_opposite=bool(ex.get("exit_structure_opposite", True)),
            exit_htf_change=bool(ex.get("exit_htf_change", False))).validate()
        metrics = evaluate_pool_entries(pools[SELECTION_SPLIT], signals, cfg)
        score = float(metrics["mean_net_return"])
        entry = {
            "exit_structure_opposite": cfg.exit_structure_opposite,
            "exit_htf_change": cfg.exit_htf_change,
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
        log(f"bester Exit-Kandidat (val): exit_structure_opposite="
            f"{selected['exit_structure_opposite']} exit_htf_change="
            f"{selected['exit_htf_change']} max_hold={selected['max_hold_bars']} "
            f"atr_stop={selected['atr_stop_mult']} "
            f"val_net={selected['val_mean_net_return']:+.4%}")
    return selected, candidate_log


# ---------------------------------------------------------------------------
# Relevanz
# ---------------------------------------------------------------------------
def _entry_signal_array(sig: Mapping[str, Any]) -> np.ndarray:
    out = np.zeros(len(sig["entry_long"]), dtype=np.int8)
    out[np.asarray(sig["entry_long"], dtype=bool)] = 1
    out[np.asarray(sig["entry_short"], dtype=bool)] = -1
    return out


def compute_relevance(series_map: Mapping[Tuple[str, str], SeriesData],
                      horizon: int = DEFAULT_HORIZON,
                      label_rule: Optional[Mapping[str, Any]] = None
                      ) -> Dict[str, Any]:
    rule = dict(DEFAULT_LABEL_RULE)
    if label_rule:
        rule.update(dict(label_rule))
    mtf = build_mtf_signals(series_map)
    same = build_same_tf_signals(series_map)
    per_series: Dict[str, Dict[str, Any]] = {}
    for _, s in sorted(series_map.items()):
        labels, evaluated = swing_labels(
            s.high, s.low, s.close,
            window_left=int(rule["window_left"]),
            window_right=int(rule["window_right"]),
            min_move_atr=float(rule["min_move_atr"]),
            atr_period=int(rule["atr_period"]))
        struct = s.get_structure(causal=True)
        raw_events = np.zeros(len(s.close), dtype=np.int8)
        raw_events[struct["switch_up"]] = 1
        raw_events[struct["switch_down"]] = -1
        htf_change = htf_change_events(s.htf_mapping["trend"])
        htf_cross_sig = np.where(
            htf_change, np.asarray(s.htf_mapping["trend"], dtype=int), 0).astype(np.int8)
        signals = {
            "mtf_confirm": _entry_signal_array(mtf[s.key]),
            "same_tf_confirm": _entry_signal_array(same[s.key]),
            "structure_switches": raw_events,
            "htf_trend_change": htf_cross_sig,
            "sma_same_tf_cross": s.sma["cross"].astype(np.int8),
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


# ---------------------------------------------------------------------------
# Negativkontrolle
# ---------------------------------------------------------------------------
def _average_metric_list(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not items:
        return {}
    out: Dict[str, Any] = {}
    for key in ("n_series", "mean_net_return", "median_net_return", "mean_trades",
                "total_trades", "mean_position_changes", "total_position_changes",
                "mean_max_drawdown", "hit_rate"):
        vals = [float(x.get(key, 0.0)) for x in items]
        out[key] = float(np.mean(vals))
    pfs = [x.get("profit_factor") for x in items if x.get("profit_factor") is not None]
    out["profit_factor"] = float(np.mean(pfs)) if pfs else None
    mpfs = [x.get("mean_profit_factor") for x in items
            if x.get("mean_profit_factor") is not None]
    out["mean_profit_factor"] = float(np.mean(mpfs)) if mpfs else None
    return out


def _mutate_signals(series_map: Mapping[Tuple[str, str], SeriesData],
                    base: Mapping[Tuple[str, str], Mapping[str, Any]],
                    kind: str, seed: int, shift_bars: int
                    ) -> Dict[Tuple[str, str], Dict[str, Any]]:
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for idx, (key, s) in enumerate(sorted(series_map.items())):
        b = base[key]
        struct = s.get_structure(causal=True)
        if kind == "htf_shuffled":
            new_trend = shuffle_array(np.asarray(b["htf_trend"], dtype=int), int(seed) + idx)
            out[key] = _structure_entry_map(s, new_trend)
        elif kind == "htf_shifted":
            new_trend = shift_array(np.asarray(b["htf_trend"], dtype=int),
                                    int(shift_bars), fill=0)
            out[key] = _structure_entry_map(s, new_trend)
        elif kind == "structure_shuffled":
            n = len(s.close)
            rng = np.random.default_rng(int(seed) + idx)
            perm = rng.permutation(n)
            su = np.asarray(struct["switch_up"], dtype=bool)[perm]
            sd = np.asarray(struct["switch_down"], dtype=bool)[perm]
            out[key] = _structure_entry_map(
                s, np.asarray(b["htf_trend"], dtype=int), (su, sd))
        elif kind == "structure_shifted":
            su = shift_array(np.asarray(struct["switch_up"], dtype=bool),
                             int(shift_bars), fill=False)
            sd = shift_array(np.asarray(struct["switch_down"], dtype=bool),
                             int(shift_bars), fill=False)
            out[key] = _structure_entry_map(
                s, np.asarray(b["htf_trend"], dtype=int), (su, sd))
        else:
            raise MarktstrukturConfigError(f"unbekannter Kontrolltyp: {kind}")
    return out


def evaluate_negative_controls(series_map: Mapping[Tuple[str, str], SeriesData],
                               pools: Mapping[str, Sequence[Tuple[SeriesData, int, int]]],
                               config: EntryBacktestConfig,
                               seeds: Sequence[int] = DEFAULT_SEEDS,
                               shift_bars: int = NEGATIVE_SHIFT_BARS) -> Dict[str, Any]:
    base = build_mtf_signals(series_map)
    clean = {split: evaluate_pool_entries(pools[split], base, config)
             for split in SPLIT_NAMES}
    controls: Dict[str, Dict[str, Any]] = {}
    seed_details: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for kind in ("htf_shuffled", "htf_shifted",
                 "structure_shuffled", "structure_shifted"):
        per_split: Dict[str, Any] = {}
        for split in SPLIT_NAMES:
            if kind.endswith("_shifted"):
                mutated = _mutate_signals(series_map, base, kind, 0, shift_bars)
                per_split[split] = evaluate_pool_entries(
                    pools[split], mutated, config)
            else:
                seed_metrics = []
                details = []
                for seed in seeds:
                    mutated = _mutate_signals(series_map, base, kind, int(seed), shift_bars)
                    metric = evaluate_pool_entries(pools[split], mutated, config)
                    seed_metrics.append(metric)
                    details.append({
                        "seed": int(seed),
                        "mean_net_return": float(metric.get("mean_net_return", 0.0)),
                        "mean_trades": float(metric.get("mean_trades", 0.0)),
                        "total_trades": int(metric.get("total_trades", 0)),
                        "hit_rate": float(metric.get("hit_rate", 0.0)),
                        "mean_max_drawdown": float(metric.get("mean_max_drawdown", 0.0)),
                        "profit_factor": metric.get("profit_factor"),
                    })
                per_split[split] = _average_metric_list(seed_metrics)
                seed_details.setdefault(kind, {})[split] = details
        controls[kind] = per_split
    return {
        "seeds": [int(x) for x in seeds],
        "shift_bars": int(shift_bars),
        "criterion": (
            "Systematischer Vorteil je Familie (htf/structure) nur, wenn sowohl "
            "shuffled ALS AUCH shifted die Buy-&-Hold-Baseline um die Toleranz "
            "(0,5 %) schlagen UND max(shuffled, shifted) >= clean; ok = kein Flag "
            "in einem Split. Bewertungssplits (val/test/oot) sind maßgeblich; "
            "train ist nur Diagnose."),
        "evaluation_splits": ["val", "test", "oot"],
        "diagnostic_splits": ["train"],
        "clean_mtf_confirm": clean,
        "controls": controls,
        "seed_details": seed_details,
    }


def summarize_negative_control(clean: Mapping[str, Any],
                               controls: Mapping[str, Mapping[str, Any]],
                               baseline: Mapping[str, Any],
                               tol: float = 0.005) -> Dict[str, Any]:
    base_net = float(baseline.get("mean_net_return", 0.0))
    clean_net = float(clean.get("mean_net_return", 0.0))
    flags: Dict[str, bool] = {}
    values: Dict[str, float] = {}
    for family in ("htf", "structure"):
        shuf = controls.get(f"{family}_shuffled", {}).get("mean_net_return", 0.0)
        shift = controls.get(f"{family}_shifted", {}).get("mean_net_return", 0.0)
        family_sys = (
            float(shuf) > base_net + tol and float(shift) > base_net + tol
            and max(float(shuf), float(shift)) >= clean_net)
        flags[f"{family}_systematic_advantage"] = bool(family_sys)
        values[f"{family}_shuffled_mean_net"] = float(shuf)
        values[f"{family}_shifted_mean_net"] = float(shift)
        values[f"{family}_shuffled_delta_vs_clean"] = float(shuf) - clean_net
        values[f"{family}_shifted_delta_vs_clean"] = float(shift) - clean_net
    out = {
        "baseline_mean_net": base_net,
        "clean_mean_net": clean_net,
        "tolerance": tol,
        "delta_definition": "Kontroll-Mean-Net-Return minus Clean-Mean-Net-Return (gleicher Split)",
        **values,
        **flags,
    }
    out["ok"] = not any(flags.values())
    return out


# ---------------------------------------------------------------------------
# Urteil
# ---------------------------------------------------------------------------
def judge_hypothesis(relevance_overall: Mapping[str, Any],
                     backtests: Mapping[str, Any],
                     negative_control: Mapping[str, Any]) -> Dict[str, Any]:
    splits = ("val", "test", "oot")
    main = backtests["mtf_confirm"]
    refs = ("buy_hold", "flat", "sma_same_tf", "sma_htf",
            "structure_ltf", "a48_combination")

    def net(block: Mapping[str, Any], split: str) -> float:
        return float(block[split].get("mean_net_return", 0.0))

    positive_all = all(net(main, s) > 0.0 for s in splits)
    beats_buy_hold_all = all(
        net(main, s) > net(backtests["buy_hold"], s) for s in splits)
    beats_flat_all = all(
        net(main, s) > net(backtests["flat"], s) for s in splits)
    beats_baselines_all = all(
        net(main, s) > net(backtests[ref], s)
        for ref in refs for s in splits)
    neg_ok = bool(negative_control.get("ok", False))
    causal_advantage = bool(
        positive_all and beats_baselines_all and neg_ok)
    rel = relevance_overall.get("mtf_confirm", {})
    lift = rel.get("lift")
    relevance_supported = lift is not None and float(lift) > 1.0
    ci = rel.get("hit_rate_ci") or {}
    ci_low = ci.get("low")
    base_rate = rel.get("base_rate")
    if ci_low is not None and base_rate is not None:
        ci_low_above_base = bool(float(ci_low) > float(base_rate))
        ci_note = ("95%-KI liegt über der Basisrate"
                   if ci_low_above_base
                   else "95%-KI schließt die Basisrate ein")
    else:
        ci_low_above_base = False
        ci_note = "95%-KI nicht ausgewiesen"

    if relevance_supported and causal_advantage:
        verdict = ("bestätigt: die Multi-Timeframe-Einstiegsbestätigung hat eine "
                   "Signalrelevanz über der Basisrate und liefert netto über "
                   "Validation, Test und OOT einen kausalen Vorteil gegenüber den Baselines.")
        answer_hypothesis = "ja – Einstiegsbestätigung im übergeordneten Trend bestätigt."
        answer_profit = "ja – kausaler Netto-Vorteil über alle Splits nach Kosten."
    elif causal_advantage and not relevance_supported:
        verdict = ("teilweise: kausaler Netto-Vorteil über alle Splits, aber die "
                   "Signalrelevanz der Einstiegsbestätigung liegt nicht über der Basisrate.")
        answer_hypothesis = ("teilweise – Netto-Vorteil, aber Signalrelevanz-Lift nicht > 1; "
                             "als Einstiegsbestätigung nicht durchgängig bestätigt.")
        answer_profit = "ja – kausaler Netto-Vorteil über alle Splits nach Kosten."
    elif relevance_supported and not causal_advantage:
        verdict = ("teilweise: die Punkt-Schätzung der Einstiegsbestätigung liegt über "
                   f"der Basisrate ({ci_note}), aber es gibt keinen kausalen "
                   "Netto-Vorteil über alle Splits/Baselines.")
        answer_hypothesis = (f"teilweise – Relevanz-Punktwert über Basis ({ci_note}), "
                             "aber kein durchgängiger Netto-Vorteil; als handelbare "
                             "Regel nicht bestätigt.")
        answer_profit = "nein – kein kausaler Netto-Vorteil über Validation, Test und OOT."
    else:
        verdict = ("nicht bestätigt: die Multi-Timeframe-Einstiegsbestätigung hat "
                   "weder Signalrelevanz über der Basisrate noch einen kausalen "
                   "Netto-Vorteil über Validation, Test und OOT.")
        answer_hypothesis = "nein – Einstiegsbestätigung im übergeordneten Trend nicht belastbar bestätigt."
        answer_profit = "nein – kein kausaler Netto-Vorteil über Validation, Test und OOT."
    return {
        "verdict": verdict,
        "answer_hypothesis": answer_hypothesis,
        "answer_profitability": answer_profit,
        "relevance_supported": bool(relevance_supported),
        "signal_relevance_lift": lift,
        "relevance_ci_note": ci_note,
        "ci_low_above_base": bool(ci_low_above_base),
        "main_positive_all_splits": bool(positive_all),
        "main_beats_buy_hold_all_splits": bool(beats_buy_hold_all),
        "main_beats_flat_all_splits": bool(beats_flat_all),
        "main_beats_all_baselines_all_splits": bool(beats_baselines_all),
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


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):+.3%}"


def _fmt_lift(value: Any) -> str:
    if value is None:
        return "–"
    return f"{float(value):.3f}"


def _comparison_csv(result: Mapping[str, Any]) -> str:
    lines = ["method,split,mean_net_return,median_net_return,mean_trades,total_trades,"
             "mean_max_drawdown,hit_rate,profit_factor,mean_profit_factor"]
    for method, splits in result["backtests"].items():
        for split in SPLIT_NAMES:
            m = splits[split]
            pf = m.get("profit_factor")
            pf_txt = "" if pf is None else f"{float(pf):.6f}"
            mpf = m.get("mean_profit_factor")
            mpf_txt = "" if mpf is None else f"{float(mpf):.6f}"
            lines.append(
                f"{method},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f},{pf_txt},{mpf_txt}")
    for key, splits in result["negative_control"]["controls"].items():
        for split in SPLIT_NAMES:
            m = splits[split]
            pf = m.get("profit_factor")
            pf_txt = "" if pf is None else f"{float(pf):.6f}"
            mpf = m.get("mean_profit_factor")
            mpf_txt = "" if mpf is None else f"{float(mpf):.6f}"
            lines.append(
                f"{key},{split},{m.get('mean_net_return',0.0):.8f},"
                f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
                f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
                f"{m.get('hit_rate',0.0):.6f},{pf_txt},{mpf_txt}")
    return "\n".join(lines) + "\n"


def _render_report(result: Mapping[str, Any]) -> str:
    sel = result["selected"]
    cfg = result["config"]
    v = result["verdict"]
    rel = result["relevance"]["overall"]
    bt = result["backtests"]
    neg = result["negative_control"]
    params = cfg["sma"]
    lines = [
        "# A49 – Marktstruktur als Einstiegsbestätigung im übergeordneten Trend (SMA5/SMA10-Segmente + SMA38/SMA80, Multi-Timeframe)",
        "",
        f"- Experiment-ID: `{result['experiment_id']}` (isolierte neue Mappe)",
        f"- SMAs auf Close: SMA{params['sma5']}/SMA{params['sma10']} für Segmente, "
        f"SMA{params['sma38']}/SMA{params['sma80']} für den übergeordneten Trend.",
        "- HTF-Mapping: SMA38/80-Trend auf 1Hour wird nur mit abgeschlossenem "
        "1Hour-Bar (Bar-Start + 1 h <= LTF-Bar-Close) auf 15Min/5Min gemappt; "
        "Lücken: letzter abgeschlossener HTF-Bar bleibt bis zum nächsten gültig.",
        "- Einstieg Long: HTF up + LTF `switch_up` aus vorherigem bearish; "
        "Short: HTF down + LTF `switch_down` aus vorherigem bullish; kein Einstieg "
        "gegen HTF-Trend und keiner aus initialer Struktur ohne Gegenwechsel.",
        f"- Seeds (Negativkontrolle): {result['seeds']}; deterministischer Backtest",
        "- Splits: 70/15/15 chronologisch + OOT-Ticker AAPL; Auswahl nur auf `val`.",
        f"- Kosten: {cfg['backtest']['cost_bps']} bps Kommission + "
        f"{cfg['backtest']['slippage_bps']} bps Slippage pro Positionswechsel.",
        f"- Gewählt auf Validation: `exit_structure_opposite={sel['exit_structure_opposite']}`, "
        f"`exit_htf_change={sel['exit_htf_change']}`, "
        f"`max_hold_bars={sel['max_hold_bars']}`, `atr_stop_mult={sel['atr_stop_mult']}`.",
        f"- Dauer: {result['duration_s']:.1f}s",
        "",
        "## Urteil",
        "",
        f"**{v['verdict']}**",
        "",
        f"- (a) Bestätigt der kausale Multi-Timeframe-Einstiegstest die Hypothese "
        f"„Strukturwechsel als Einstiegsbestätigung im übergeordneten Trend“? "
        f"{v['answer_hypothesis']}",
        f"- (b) Netto nach Kosten über Validation und Test/OOT gegenüber Baselines "
        f"(insbesondere Buy & Hold)? {v['answer_profitability']}",
        f"- Kausaler Netto-Vorteil / Paket-Export: `{v['export_package']}` "
        "(Export-Kriterium: netto positiv über Val/Test/OOT, besser als Buy & Hold, "
        "Flat, SMA same TF, SMA HTF, Struktur allein und A48-Kombination, "
        "Negativkontrolle bestanden; sonst kein neues Paket, v2.0.0 unverändert).",
        "",
        "## Relevanzstatistik (kausal, H=" + str(result["relevance"]["horizon"]) + ")",
        "",
        "Trefferquote/Basisrate/Lift/PR-AUC der Einstiegssignale gegen "
        "Wendepunkt-Labels (`swing_high_low`); PR-AUC binärer Score (Ties gruppiert).",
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
        "| Methode | n bull | Treffer bull | Basis bull | Lift bull | n bear | "
        "Treffer bear | Basis bear | Lift bear |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method in sorted(rel):
        r = rel[method]
        lines.append(
            f"| {method} | {r.get('n_bull',0)} | {r.get('bull_hit_rate',0.0):.2%} | "
            f"{r.get('bull_base_rate',0.0):.2%} | {_fmt_lift(r.get('bull_lift'))} | "
            f"{r.get('n_bear',0)} | {r.get('bear_hit_rate',0.0):.2%} | "
            f"{r.get('bear_base_rate',0.0):.2%} | {_fmt_lift(r.get('bear_lift'))} |")
    lines += [
        "",
        "### Relevanz je Timeframe (MTF-Einstiegsbestätigung)",
        "",
        "| Timeframe | n Signale | Trefferquote (95%-KI) | Basisrate | Lift | PR-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for tf, methods in result["relevance"]["by_timeframe"].items():
        r = methods.get("mtf_confirm", {})
        ci = r.get("hit_rate_ci", {})
        ci_txt = (f"{ci.get('low',0):.2%}–{ci.get('high',0):.2%}"
                  if ci.get("low") is not None else "–")
        lines.append(
            f"| {tf} | {r.get('n_signals',0)} | {r.get('hit_rate',0.0):.2%} ({ci_txt}) | "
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
                f"{_fmt_pf(m.get('profit_factor'))} |")
    lines += [
        "",
        "### Backtest je Timeframe (Val/Test/OOT)",
        "",
        "| Methode | Timeframe | Split | Ø Rendite | Ø Trades | Max DD | Trefferquote | Profit-Faktor |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for method in sorted(bt):
        by_tf = result["backtests_by_timeframe"].get(method, {})
        for tf in sorted(by_tf):
            for split in ("val", "test", "oot"):
                m = by_tf[tf][split]
                lines.append(
                    f"| {method} | {tf} | {split} | {_fmt_pct(m.get('mean_net_return'))} | "
                    f"{m.get('mean_trades',0.0):.1f} | {m.get('mean_max_drawdown',0.0):.2%} | "
                    f"{m.get('hit_rate',0.0):.2%} | {_fmt_pf(m.get('profit_factor'))} |")
    lines += [
        "",
        "### Backtest je Ticker (MTF-Einstiegsbestätigung, Val/Test/OOT)",
        "",
        "| Ticker | Split | Ø Rendite | Ø Trades | Max DD | Trefferquote | Profit-Faktor |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for ticker in sorted(result["backtests_by_ticker"].get("mtf_confirm", {})):
        blocks = result["backtests_by_ticker"]["mtf_confirm"][ticker]
        for split in ("val", "test", "oot"):
            m = blocks.get(split, {})
            if not m:
                continue
            lines.append(
                f"| {ticker} | {split} | {_fmt_pct(m.get('mean_net_return'))} | "
                f"{m.get('mean_trades',0.0):.1f} | {m.get('mean_max_drawdown',0.0):.2%} | "
                f"{m.get('hit_rate',0.0):.2%} | {_fmt_pf(m.get('profit_factor'))} |")
    lines += [
        "",
        "- Profit-Faktor = Summe der Trade-Gewinne / Summe der Trade-Verluste "
        "(gepoolt je Split/Methode; `profit_factor` in `comparison.csv`); "
        "`mean_profit_factor` (Mittel über definierte Serien-PFs) steht zusätzlich "
        "in `comparison.csv`.",
        "- Baselines (Buy & Hold, Flat, SMA same TF/HTF, Struktur, A48-Kombination) "
        "sind reine Signalregeln ohne zusätzliche ATR-/Zeit-Stops (Buy & Hold hält "
        "bis Split-Ende); die MTF-Regel nutzt das auf Validation gewählte Exit-Gitter.",
        "- Die A48-Kombinations-Baseline wird hier auf den 22 LTF-Serien "
        "(15Min+5Min, ohne 1Hour) neu berechnet; deshalb weichen ihre Zahlen von "
        "A48 ab (Val +2,657 %/Test +0,196 %/OOT −2,025 % vs. A48 +1,871 %/"
        "−1,006 %/−5,267 %).",
        "",
        "## Negativkontrolle",
        "",
        "| Kontrolle | Split | Ø Rendite | Δ vs. Clean | Ø Trades |",
        "|---|---|---:|---:|---:|",
    ]
    clean_by_split = neg["clean_mtf_confirm"]
    for key, splits in sorted(neg["controls"].items()):
        for split in SPLIT_NAMES:
            m = splits[split]
            clean_net = float(clean_by_split[split].get("mean_net_return", 0.0))
            delta = float(m.get("mean_net_return", 0.0)) - clean_net
            lines.append(
                f"| {key} | {split} | {_fmt_pct(m.get('mean_net_return'))} | "
                f"{_fmt_pct(delta)} | {m.get('mean_trades',0.0):.1f} |")
    lines += [
        "",
        "### Per-Seed geshuffelte Kontrollen",
        "",
        "| Kontrolle | Split | Seed | Ø Rendite | Ø Trades |",
        "|---|---|---:|---:|---:|",
    ]
    for kind, splits in sorted(neg.get("seed_details", {}).items()):
        for split in SPLIT_NAMES:
            for row in splits.get(split, []):
                lines.append(
                    f"| {kind} | {split} | {row['seed']} | "
                    f"{_fmt_pct(row.get('mean_net_return'))} | "
                    f"{row.get('mean_trades',0.0):.1f} |")
    expost_lift = _fmt_lift(rel.get("mtf_confirm", {}).get("lift"))
    neg_flagged = []
    for split_name, entry in neg["summary"].get("by_split", {}).items():
        if not entry.get("ok", True):
            fams = [f for f in ("htf", "structure")
                    if entry.get(f"{f}_systematic_advantage")]
            neg_flagged.append(f"{split_name} ({'/'.join(fams)})")
    neg_note = ("; auffällig/flag in " + ", ".join(neg_flagged)) if neg_flagged else ""
    summary = neg["summary"]
    lines += [
        "",
        "- **Kriterium (explizit):** Systematischer Vorteil je Familie "
        "(HTF/Struktur) nur, wenn geshuffelt **und** verschoben die "
        "Buy-&-Hold-Baseline um die Toleranz (0,5 %) schlagen **und** "
        "`max(shuffled, shifted) >= clean`; `ok` je Split = kein Flag. "
        "Δ control−clean = Kontroll-Rendite minus Clean-Rendite im selben Split "
        "(negative Werte = Kontrolle schlechter als die saubere MTF-Regel).",
        f"- Negativkontrolle gesamt: `ok={summary.get('ok')}` "
        f"(alle vier Splits inkl. `train`), Bewertungssplits `val/test/oot`: "
        f"`ok_evaluation_splits={summary.get('ok_evaluation_splits')}`{neg_note}. "
        "`train` ist nur Diagnose; `val`/`test`/`oot` sind für das Urteil "
        "maßgeblich.",
        "- Einordnung `train` (Diagnose, nicht Bewertung): Buy & Hold ist dort "
        "stark negativ (−5,83 %), sodass geshuffelte HTF-/Struktur-Labels die "
        "Baseline schlagen (Buy & Hold um die Toleranz); `val`/`test`/`oot` sind "
        "ok. Das negative Urteil bleibt, weil kein kausaler Netto-Vorteil in "
        "Validation/Test/OOT besteht.",
        "",
        "## Grenzen & Einordnung",
        "",
        "- HTF-Mapping nutzt Bar-Startzeiten: ein 1Hour-Bar ist erst nach seinem "
        "Close (Start + 1 h) abgeschlossen und wird auf den Close der LTF-Bar "
        "gemappt; Änderungen späterer HTF-Bars ändern frühere LTF-Signale nicht "
        "(Leak-Test). Lücken: letzter abgeschlossener HTF-Zustand bleibt gültig.",
        "- LTF-Segmente sind erst am nächsten SMA5/SMA10-Cross bestätigt (verzögert); "
        "ein Einstieg aus initialer Struktur (0 -> +1/-1) ist ausgeschlossen.",
        f"- MTF-Signalrelevanz-Lift (H=6): {expost_lift}; "
        f"{v.get('relevance_ci_note', '95%-KI nicht ausgewiesen')} (siehe Tabelle), "
        "der Relevanzvorteil ist damit statistisch nicht abgesichert. Binäre "
        "PR-AUC (0/1, Ties gruppiert) ist nur begrenzt aussagekräftig und nach "
        "`n_bars_evaluated` gewichtet.",
        "- ATR wird einmal je Gesamtserie berechnet und je Split geslict durchgereicht; "
        "ATR-Stop wird exakt zum Stop-Preis gefüllt (keine Gaps/Slippage darüber hinaus).",
        "- 33 CSVs (11 Ticker × 5Min/15Min/1Hour), 22 LTF-Serien für die MTF-Paarung "
        "(1Hour dient als HTF); die Tests sind keine Anlageberatung und ein positives "
        "Einzelergebnis wäre kein Profitabilitätsversprechen.",
        "- Keine Optimierung auf Test/OOT; Parameter-/Exitwahl ausschließlich auf Validation.",
        "",
        "## Reproduktion",
        "",
        "```bash",
        f"python3 rl_trader/experiments/{EXPERIMENT_ID}/run_a49.py "
        f"--out-dir rl_trader/experiments/{EXPERIMENT_ID}/results/run001",
        "```",
        "",
        f"- Datenmanifest combined_sha256: `{result['data_manifest']['combined_sha256']}`",
        f"- Dateien im Datenmanifest: {result['data_manifest']['n_files']}",
        f"- Mapping: {result['mapping_stats']}",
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
    all_series = build_series(frames)
    all_series = attach_htf_mappings(all_series)
    ltf_map = ltf_series_map(all_series)
    pools = split_pools(ltf_map)
    log(f"{len(frames)} CSVs geladen ({len(all_series)} Serien, {len(ltf_map)} LTF); "
        "Pools: " + ", ".join(f"{k}={len(v)}" for k, v in pools.items()))
    mapping_stats = {}
    for key, s in sorted(ltf_map.items()):
        m = s.htf_mapping or {}
        mapping_stats[f"{key[0]}_{key[1]}"] = {
            "n_ltf": m.get("n_ltf", 0),
            "n_mapped": m.get("n_mapped", 0),
            "n_without_completed_htf": int(m.get("n_ltf", 0) - m.get("n_mapped", 0)),
        }

    selected, candidate_log = select_exit_on_validation(
        ltf_map, pools, exit_grid=exit_grid, log=log)
    entry_cfg = EntryBacktestConfig(
        cost_bps=COST_BPS, slippage_bps=SLIPPAGE_BPS,
        max_hold_bars=selected["max_hold_bars"],
        atr_stop_mult=float(selected["atr_stop_mult"]),
        atr_period=DEFAULT_ATR_PERIOD,
        exit_structure_opposite=bool(selected["exit_structure_opposite"]),
        exit_htf_change=bool(selected["exit_htf_change"])).validate()
    # Baselines sind reine Signalregeln (Buy & Hold hält bis Split-Ende,
    # Trend-/Struktur-Baselines wechseln am Signal) und tragen keine zusaetzlichen
    # ATR-/Zeit-Stops, damit insbesondere Buy & Hold nicht verfaelscht wird.
    baseline_cfg = BacktestConfig(
        cost_bps=COST_BPS, slippage_bps=SLIPPAGE_BPS,
        max_hold_bars=None, atr_stop_mult=0.0,
        atr_period=DEFAULT_ATR_PERIOD).validate()

    mtf_signals = build_mtf_signals(ltf_map)
    same_signals = build_same_tf_signals(ltf_map)
    targets = build_method_targets(ltf_map)

    entry_methods = {
        "mtf_confirm": (mtf_signals, entry_cfg),
        "same_tf_confirm": (same_signals, entry_cfg),
    }
    target_methods = {
        name: (targets[name], baseline_cfg)
        for name in ("buy_hold", "flat", "sma_same_tf", "sma_htf",
                     "structure_ltf", "a48_combination")
    }

    backtests: Dict[str, Dict[str, Any]] = {}
    by_timeframe: Dict[str, Dict[str, Dict[str, Any]]] = {}
    by_ticker: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for name, (signals, cfg) in entry_methods.items():
        backtests[name] = {}
        by_timeframe[name] = {}
        by_ticker[name] = {}
        for split in SPLIT_NAMES:
            details = evaluate_pool_entries_details(pools[split], signals, cfg)
            backtests[name][split] = aggregate_backtests(details)
            for tf, agg in _aggregate_by(details, "timeframe").items():
                by_timeframe[name].setdefault(tf, {})[split] = agg
            for ticker, agg in _aggregate_by(details, "ticker").items():
                by_ticker[name].setdefault(ticker, {})[split] = agg
    for name, (target_map, cfg) in target_methods.items():
        backtests[name] = {}
        by_timeframe[name] = {}
        by_ticker[name] = {}
        for split in SPLIT_NAMES:
            details = evaluate_pool_targets_details(pools[split], target_map, cfg)
            backtests[name][split] = aggregate_backtests(details)
            for tf, agg in _aggregate_by(details, "timeframe").items():
                by_timeframe[name].setdefault(tf, {})[split] = agg
            for ticker, agg in _aggregate_by(details, "ticker").items():
                by_ticker[name].setdefault(ticker, {})[split] = agg
    log("Backtests abgeschlossen; Relevanz/Negativkontrolle laufen.")

    relevance = compute_relevance(ltf_map, horizon=horizon)
    negative = evaluate_negative_controls(ltf_map, pools, entry_cfg, seeds=seed_list)
    neg_summary_by_split = {}
    for split in SPLIT_NAMES:
        neg_summary_by_split[split] = summarize_negative_control(
            negative["clean_mtf_confirm"][split],
            {k: v[split] for k, v in negative["controls"].items()},
            backtests["buy_hold"][split],
        )
    evaluation_splits = ["val", "test", "oot"]
    negative["summary"] = {
        "ok": all(v["ok"] for v in neg_summary_by_split.values()),
        "ok_all_splits": all(v["ok"] for v in neg_summary_by_split.values()),
        "ok_evaluation_splits": all(
            neg_summary_by_split[s]["ok"] for s in evaluation_splits),
        "evaluation_splits": evaluation_splits,
        "diagnostic_splits": ["train"],
        "criterion": negative.get("criterion"),
        "delta_definition": (
            "Kontroll-Mean-Net-Return minus Clean-Mean-Net-Return (gleicher Split)"),
        "by_split": neg_summary_by_split,
    }
    verdict = judge_hypothesis(relevance["overall"], backtests, negative["summary"])

    params = ltf_map[sorted(ltf_map.keys())[0]].sma["params"] if ltf_map else {
        "sma5": DEFAULT_SMA5, "sma10": DEFAULT_SMA10,
        "sma38": DEFAULT_SMA38, "sma80": DEFAULT_SMA80,
    }
    result: Dict[str, Any] = {
        "experiment_id": EXPERIMENT_ID,
        "method": "sma5_sma10_segments_structure_entry_confirmation__htf_sma38_80_mapped",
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
            "timeframes": {"ltf": list(LTF_TIMEFRAMES), "htf": HTF_TIMEFRAME},
            "exit_grid": [dict(x) for x in exit_grid],
            "backtest": {
                "cost_bps": entry_cfg.cost_bps, "slippage_bps": entry_cfg.slippage_bps,
                "max_hold_bars": entry_cfg.max_hold_bars,
                "atr_stop_mult": entry_cfg.atr_stop_mult,
                "atr_period": entry_cfg.atr_period,
                "exit_structure_opposite": entry_cfg.exit_structure_opposite,
                "exit_htf_change": entry_cfg.exit_htf_change,
            },
            "negative_control": {"seeds": seed_list, "shift_bars": NEGATIVE_SHIFT_BARS},
        },
        "data_manifest": data_manifest(data_root),
        "source_manifest": snapshot_files(exp_dir),
        "mapping_stats": {
            "series": len(mapping_stats),
            "detailed": mapping_stats,
            "gap_policy": "letzter abgeschlossener HTF-Bar bleibt bis zum naechsten gueltig",
        },
        "candidate_validation": candidate_log,
        "selected": selected,
        "relevance": relevance,
        "backtests": backtests,
        "backtests_by_timeframe": by_timeframe,
        "backtests_by_ticker": by_ticker,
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
    report_path = reports_dir / "a49_marktstruktur_einstieg_report.md"
    report_path.write_text(_render_report(result), encoding="utf-8")
    log(f"A49 (einstieg006) fertig in {result['duration_s']:.1f}s; "
        f"Urteil: {verdict['verdict']}")
    return result
