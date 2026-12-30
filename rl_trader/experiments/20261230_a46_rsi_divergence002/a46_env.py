#!/usr/bin/env python3
"""A45: Kausale Trading-Umgebung auf Basis von rl_trader (ohne Signalmodelle).

Baut die Markt-/Volatilitaetsfeatures direkt kausal aus ``raw_data/*.csv`` und
ergaenzt optional einen Divergenz-Feature-Block. Baseline (ohne Divergenz)
nutzt exakt dieselben Daten, Seeds und Splits.
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from rsi_divergence import DivergenceConfig, detect_divergences, rsi_wilder

HERE = os.path.dirname(os.path.abspath(__file__))

MARKET_DIM = 11
DIVERGENCE_DIM = 6
ACCOUNT_DIM = 4
SIGNAL_DIM = 4


def _find_data_root() -> str:
    env_root = os.environ.get("RL_DATA_ROOT")
    if env_root:
        return os.path.abspath(env_root)
    candidates = [os.path.abspath(os.path.join(HERE, "..", "..", "..")), os.getcwd()]
    for cand in candidates:
        if os.path.isdir(os.path.join(cand, "raw_data")):
            return cand
    return candidates[0]


DEFAULT_DATA_ROOT = _find_data_root()


def _rolling_mean(x: np.ndarray, window: int) -> np.ndarray:
    return pd.Series(x).rolling(window, min_periods=1).mean().to_numpy(dtype=float)


def _rolling_std(x: np.ndarray, window: int) -> np.ndarray:
    return pd.Series(x).rolling(window, min_periods=2).std().to_numpy(dtype=float)


def parse_csv_path(path: str) -> Tuple[str, str]:
    base = os.path.basename(path).replace(".csv", "")
    parts = base.split("_")
    if len(parts) < 2:
        raise ValueError(f"Dateiname nicht parsebar: {path}")
    return parts[0], parts[1]


@dataclass
class SeriesData:
    ticker: str
    timeframe: str
    t_ns: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    market: np.ndarray                 # (n, 8) float32
    rsi: np.ndarray                    # (n,) float
    divergence: Optional[np.ndarray]   # (n, 6) float32
    signals: np.ndarray                # (n,) int8
    signal_strength: np.ndarray        # (n,) float32

    def __len__(self) -> int:
        return len(self.close)


def _market_features(df: pd.DataFrame, rsi_period: int = 14,
                     sma_fast: int = 38, sma_slow: int = 80) -> Tuple[np.ndarray, np.ndarray]:
    c = df["c"].to_numpy(dtype=float)
    h = df["h"].to_numpy(dtype=float)
    l = df["l"].to_numpy(dtype=float)
    n = len(c)
    c_prev = np.concatenate([[c[0]], c[:-1]])
    c_prev5 = np.concatenate([np.repeat(c[0], min(5, n)), c[:-5]]) if n > 5 else np.repeat(c[0], n)
    ret1 = np.log(np.maximum(c, 1e-12) / np.maximum(c_prev, 1e-12))
    ret5 = np.log(np.maximum(c, 1e-12) / np.maximum(c_prev5, 1e-12))
    tr = np.maximum.reduce([h - l, np.abs(h - c_prev), np.abs(l - c_prev)])
    atr = _rolling_mean(tr, 14)
    atr = np.where(atr <= 0, np.nan, atr)
    sma_f = pd.Series(c).rolling(sma_fast, min_periods=sma_fast).mean().to_numpy(dtype=float)
    sma_s = pd.Series(c).rolling(sma_slow, min_periods=sma_slow).mean().to_numpy(dtype=float)
    range_norm = (h - l) / np.maximum(c, 1e-12)
    atr_norm = atr / np.maximum(c, 1e-12)
    dist_f = (c - sma_f) / atr
    dist_s = (c - sma_s) / atr
    vol20 = _rolling_std(ret1, 20)
    rsi = rsi_wilder(c, rsi_period)
    rsi_norm = np.where(np.isfinite(rsi), rsi / 100.0, 0.5)
    # Kausale SMA-Cross-Features: nur Bars <= i.
    cross = np.zeros(n, dtype=np.int8)
    for t in range(1, n):
        if not (np.isfinite(sma_f[t - 1]) and np.isfinite(sma_s[t - 1])
                and np.isfinite(sma_f[t]) and np.isfinite(sma_s[t])):
            continue
        pdiff = sma_f[t - 1] - sma_s[t - 1]
        diff = sma_f[t] - sma_s[t]
        if pdiff <= 0.0 and diff > 0.0:
            cross[t] = 1
        elif pdiff >= 0.0 and diff < 0.0:
            cross[t] = -1
    bars_since = np.full(n, 100.0, dtype=float)
    last_dir = np.zeros(n, dtype=float)
    last = -1000
    cur_dir = 0.0
    for i in range(n):
        if cross[i] != 0:
            last = i
            cur_dir = float(cross[i])
        bars_since[i] = min(i - last, 100)
        last_dir[i] = cur_dir
    spread = (sma_f - sma_s) / atr
    feats = np.column_stack([
        ret1 * 100.0, ret5 * 100.0, range_norm * 100.0, atr_norm * 100.0,
        dist_f, dist_s, vol20 * 100.0, rsi_norm,
        bars_since / 50.0, spread, last_dir,
    ])
    feats = np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0)
    feats = np.clip(feats, -10.0, 10.0)
    return feats.astype(np.float32), rsi


def _divergence_features(res, close: np.ndarray) -> np.ndarray:
    n = len(close)
    out = np.zeros((n, DIVERGENCE_DIM), dtype=np.float32)
    bars_since = np.full(n, 100.0, dtype=float)
    last = -1000
    for i in range(n):
        if res.signals[i] != 0:
            last = i
        bars_since[i] = min(i - last, 100)
    out[:, 0] = res.signals.astype(np.float32)
    out[:, 1] = np.where(res.bullish, 1.0, 0.0)
    out[:, 2] = np.where(res.bearish, 1.0, 0.0)
    out[:, 3] = np.clip(np.abs(res.strength) / 20.0, 0.0, 1.0)
    out[:, 4] = np.where(res.regular, 1.0, 0.0) * (res.signals != 0)
    out[:, 5] = np.clip(bars_since / 50.0, 0.0, 1.0)
    return out


def load_series(data_root: str = DEFAULT_DATA_ROOT,
                divergence_config: Optional[DivergenceConfig] = None,
                include_divergence: bool = False,
                shuffle_divergence_seed: Optional[int] = None,
                shift_divergence: int = 0) -> Dict[Tuple[str, str], SeriesData]:
    raw_dir = os.path.join(data_root, "raw_data")
    if not os.path.isdir(raw_dir):
        raise FileNotFoundError(f"raw_data fehlt: {raw_dir}")
    paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    if not paths:
        raise FileNotFoundError(f"keine CSVs in {raw_dir}")
    series: Dict[Tuple[str, str], SeriesData] = {}
    for path in paths:
        ticker, timeframe = parse_csv_path(path)
        df = pd.read_csv(path)
        df = df.copy()
        df["_t"] = pd.to_datetime(df["t"], utc=True, errors="coerce")
        df = df[df["_t"].notna()].sort_values("_t", kind="mergesort")
        df = df.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
        t_ns = pd.to_datetime(df["_t"], utc=True).values.astype("datetime64[ns]").astype(np.int64)
        close = df["c"].to_numpy(dtype=float)
        high = df["h"].to_numpy(dtype=float)
        low = df["l"].to_numpy(dtype=float)
        cfg = divergence_config or DivergenceConfig()
        market, rsi = _market_features(df, sma_fast=cfg.sma_fast,
                                       sma_slow=cfg.sma_slow)
        res = detect_divergences(high, low, close, cfg)
        signals = res.signals.copy()
        strength = res.strength.copy()
        if shuffle_divergence_seed is not None:
            rng = np.random.default_rng(int(shuffle_divergence_seed))
            perm = rng.permutation(len(signals))
            signals = signals[perm]
            strength = strength[perm]
            res = type(res)(signals=signals, bullish=signals > 0, bearish=signals < 0,
                            strength=strength, regular=res.regular, pivot_idx=res.pivot_idx,
                            rsi=res.rsi, config=res.config)
        if shift_divergence:
            sh = int(shift_divergence)
            signals = np.zeros_like(signals)
            strength = np.zeros_like(strength)
            if sh > 0:
                signals[sh:] = res.signals[:-sh]
                strength[sh:] = res.strength[:-sh]
            else:
                signals[:sh] = res.signals[-sh:]
                strength[:sh] = res.strength[-sh:]
            res = type(res)(signals=signals, bullish=signals > 0, bearish=signals < 0,
                            strength=strength, regular=res.regular, pivot_idx=res.pivot_idx,
                            rsi=res.rsi, config=res.config)
        div_feats = _divergence_features(res, close) if include_divergence else None
        series[(ticker, timeframe)] = SeriesData(
            ticker=ticker, timeframe=timeframe, t_ns=t_ns,
            open=df["o"].to_numpy(dtype=float), high=high, low=low, close=close,
            volume=df["v"].to_numpy(dtype=float), market=market, rsi=rsi,
            divergence=div_feats, signals=signals, signal_strength=strength.astype(np.float32),
        )
    return series


@dataclass
class SplitPools:
    train: List[Tuple[SeriesData, int, int]]
    val: List[Tuple[SeriesData, int, int]]
    test: List[Tuple[SeriesData, int, int]]
    oot: List[Tuple[SeriesData, int, int]]


def build_pools(series: Dict[Tuple[str, str], SeriesData],
                train_frac: float = 0.70, val_frac: float = 0.15,
                min_idx: int = 100,
                oot_tickers: Sequence[str] = ("AAPL",)) -> SplitPools:
    oot_set = set(oot_tickers) if oot_tickers else {"AAPL"}
    pools = SplitPools(train=[], val=[], test=[], oot=[])
    for (ticker, _tf), s in sorted(series.items()):
        n = len(s)
        if n <= min_idx + 20:
            continue
        train_end = max(min_idx + 10, int(n * train_frac))
        val_end = max(train_end + 10, int(n * (train_frac + val_frac)))
        val_end = min(val_end, n - 1)
        train_end = min(train_end, val_end - 1)
        if ticker in oot_set:
            pools.oot.append((s, min_idx, n - 1))
        else:
            pools.train.append((s, min_idx, train_end))
            pools.val.append((s, train_end, val_end))
            pools.test.append((s, val_end, n - 1))
    return pools


class DivergenceTradingEnv:
    """Kausale Trading-Umgebung (4 Aktionen, Kosten in bps)."""

    def __init__(self, series_pool: Sequence[Tuple[SeriesData, int, int]],
                 use_divergence: bool = True, episode_len: Optional[int] = 256,
                 random_start: bool = True, cost_bps: float = 5.0,
                 slippage_bps: float = 1.0, reward_scale: float = 100.0,
                 dd_penalty: float = 0.10, trade_penalty: float = 0.01,
                 seed: int = 0):
        if not series_pool:
            raise ValueError("series_pool darf nicht leer sein")
        self.series_pool = list(series_pool)
        self.use_divergence = bool(use_divergence)
        self.episode_len = episode_len
        self.random_start = random_start
        self.cost_rate = float(cost_bps + slippage_bps) / 10_000.0
        self.reward_scale = float(reward_scale)
        self.dd_penalty = float(dd_penalty)
        self.trade_penalty = float(trade_penalty)
        self.rng = np.random.default_rng(seed)
        self.obs_dim = (MARKET_DIM + (DIVERGENCE_DIM if self.use_divergence else 0)
                        + ACCOUNT_DIM)
        self.action_dim = 4
        self.series: Optional[SeriesData] = None
        self.start = self.end = self.idx = 0
        self.position = 0
        self.equity = 1.0
        self.peak = 1.0
        self.entry_price: Optional[float] = None
        self.holding = 0
        self.trade_count = 0
        self.equity_curve: List[float] = []
        self._reset_state()

    def _reset_state(self) -> None:
        self.position = 0
        self.equity = 1.0
        self.peak = 1.0
        self.entry_price = None
        self.holding = 0
        self.trade_count = 0
        self.equity_curve = [1.0]

    def reset(self, *, seed: Optional[int] = None, options: Optional[dict] = None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        series, start, end = self.series_pool[int(self.rng.integers(len(self.series_pool)))]
        end = min(end, len(series) - 1)
        if self.episode_len is not None:
            if self.random_start and end - start > self.episode_len:
                start = int(self.rng.integers(start, end - self.episode_len + 1))
                end = start + self.episode_len
            else:
                end = min(start + self.episode_len, end)
        if end <= start:
            end = min(start + 2, len(series) - 1)
        self.series = series
        self.start, self.end = int(start), int(end)
        self.idx = self.start
        self._reset_state()
        return self._observation(), {}

    def _observation(self) -> np.ndarray:
        s = self.series
        assert s is not None
        idx = self.idx
        market = s.market[idx]
        parts = [market]
        if self.use_divergence:
            assert s.divergence is not None
            parts.append(s.divergence[idx])
        close = float(s.close[idx])
        unreal = 0.0
        if self.position != 0 and self.entry_price:
            unreal = self.position * (close / self.entry_price - 1.0)
        unreal = float(np.clip(unreal * 10.0, -1.0, 1.0))
        holding_norm = float(np.clip(self.holding / 50.0, 0.0, 1.0))
        dd = float(np.clip(1.0 - self.equity / max(self.peak, 1e-9), 0.0, 1.0))
        account = np.array([self.position, unreal, holding_norm, dd], dtype=np.float32)
        parts.append(account)
        return np.concatenate(parts).astype(np.float32)

    def current_signal(self) -> int:
        s = self.series
        assert s is not None
        if self.use_divergence and s.signals[self.idx] != 0:
            return int(s.signals[self.idx])
        # Einfache RSI-Regel aus den Marktfeatures (auch Baseline verfuegbar).
        rsi = float(s.rsi[self.idx]) if np.isfinite(s.rsi[self.idx]) else 50.0
        if rsi <= 30.0:
            return 1
        if rsi >= 70.0:
            return -1
        return 0

    def current_signal_conf(self) -> float:
        s = self.series
        assert s is not None
        if self.use_divergence and s.signals[self.idx] != 0:
            return float(np.clip(0.6 + abs(float(s.signal_strength[self.idx])) / 50.0,
                                 0.0, 1.0))
        rsi = float(s.rsi[self.idx]) if np.isfinite(s.rsi[self.idx]) else 50.0
        if rsi <= 30.0:
            return float(np.clip(0.6 + (30.0 - rsi) / 50.0, 0.0, 1.0))
        if rsi >= 70.0:
            return float(np.clip(0.6 + (rsi - 70.0) / 50.0, 0.0, 1.0))
        return 0.0

    def action_for_direction(self, direction: int) -> int:
        if direction > 0:
            return 1
        if direction < 0:
            return 2
        return 3

    def step(self, action: int):
        s = self.series
        assert s is not None
        idx = self.idx
        target = {0: self.position, 1: 1, 2: -1, 3: 0}[int(action)]
        prev_pos = self.position
        delta = abs(target - prev_pos)
        cost = self.cost_rate * delta
        if delta:
            self.trade_count += 1
            if target == 0:
                self.entry_price = None
            else:
                self.entry_price = float(s.close[idx])
        self.position = target
        self.holding = self.holding + 1 if target != 0 else 0
        if idx + 1 >= len(s.close):
            next_ret = 0.0
        else:
            next_ret = float(np.log(max(s.close[idx + 1], 1e-12) / max(s.close[idx], 1e-12)))
        net = self.position * next_ret - cost
        prev_dd = 1.0 - self.equity / max(self.peak, 1e-9)
        self.equity *= (1.0 + net)
        self.peak = max(self.peak, self.equity)
        new_dd = 1.0 - self.equity / max(self.peak, 1e-9)
        reward = (self.reward_scale * net
                  - self.dd_penalty * self.reward_scale * max(0.0, new_dd - prev_dd)
                  - self.trade_penalty * delta)
        self.equity_curve.append(self.equity)
        self.idx += 1
        done = self.idx >= self.end or self.idx >= len(s.close) - 1
        info = {
            "equity": self.equity,
            "trade_count": self.trade_count,
            "net_return": self.equity - 1.0,
            "max_drawdown": 0.0,
            "ko_rate": 0.0,
        }
        if done:
            peak_curve = np.maximum.accumulate(self.equity_curve)
            dd_curve = 1.0 - np.array(self.equity_curve) / np.maximum(peak_curve, 1e-9)
            info["max_drawdown"] = float(np.max(dd_curve)) if len(dd_curve) else 0.0
        return self._observation(), float(reward), done, False, info


def evaluate_policy(env_cls, pool, policy_fn, use_divergence: bool,
                    cost_bps: float = 5.0, slippage_bps: float = 1.0) -> Dict[str, float]:
    """Bewertet eine deterministische Policy auf allen Serien des Pools."""
    rows = []
    equities = []
    trades = []
    dds = []
    for series, start, end in pool:
        env = env_cls([(series, start, end)], use_divergence=use_divergence,
                      episode_len=None, random_start=False,
                      cost_bps=cost_bps, slippage_bps=slippage_bps,
                      seed=0)
        env.series, env.start, env.end = series, int(start), int(end)
        env.idx = int(start)
        env._reset_state()
        obs = env._observation()
        done = False
        info = {"equity": 1.0, "trade_count": 0, "net_return": 0.0,
                "max_drawdown": 0.0, "ko_rate": 0.0}
        while not done:
            action = policy_fn(obs, env)
            obs, _r, done, _t, info = env.step(int(action))
        rows.append(info)
        equities.append(float(info["equity"]))
        trades.append(int(info["trade_count"]))
        dds.append(float(info["max_drawdown"]))
    n = max(len(rows), 1)
    return {
        "n_series": len(rows),
        "mean_net_return": float(np.mean([e - 1.0 for e in equities])) if rows else 0.0,
        "median_net_return": float(np.median([e - 1.0 for e in equities])) if rows else 0.0,
        "mean_trades": float(np.mean(trades)) if trades else 0.0,
        "total_trades": int(np.sum(trades)) if trades else 0,
        "mean_max_drawdown": float(np.mean(dds)) if dds else 0.0,
        "ko_rate": 0.0,
        "cost_bps": float(cost_bps),
        "slippage_bps": float(slippage_bps),
    }
