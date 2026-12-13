"""Tests für analyze_regime_atr (A19).

Synthetische Fixtures; keine echten Runs erforderlich (echte Runs werden
optional geprüft, falls vorhanden).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RL_DIR = Path(__file__).resolve().parents[1]
if str(RL_DIR) not in sys.path:
    sys.path.insert(0, str(RL_DIR))

import analyze_regime_atr as ara  # noqa: E402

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


def _make_trades_df(n: int = 20, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        ko = bool(rng.random() < 0.35)
        rows.append({
            "ticker": "NVDA" if i % 2 == 0 else "V",
            "timeframe": "1Hour",
            "entry_idx": i * 10,
            "exit_idx": i * 10 + 5,
            "entry_t": 1700000000000000000 + i * 3600 * 10**9,
            "exit_t": 1700000000000000000 + (i + 5) * 3600 * 10**9,
            "direction": 1 if i % 3 else -1,
            "cert_idx": 1,
            "leverage": 30.0,
            "requested_leverage": 30.0,
            "size_idx": 0,
            "size_fraction": 1.0,
            "stake_usd": 100.0,
            "remaining_stake_usd": 100.0,
            "entry_price": 100.0 + rng.random(),
            "exit_price": 100.0 + rng.random(),
            "ko_level": 95.0,
            "gross_pnl_usd": float(rng.normal(20, 40)),
            "fees_usd": 10.0,
            "net_pnl_usd": 0.0,
            "holding_bars": int(rng.integers(1, 30)),
            "knockout": ko,
            "exit_reason": "knockout" if ko else ("be_stop" if rng.random() < 0.2 else "mid_target"),
            "be_stop_hit": bool(rng.random() < 0.2),
            "entry_mr_ratio": float(rng.uniform(0.5, 4.0)),
            "entry_atr_pct": float(rng.random()),
            "min_ko_dist_atr": float(rng.uniform(0.5, 3.0)),
            "entry_mid_target": float(100 + rng.normal(0, 2)),
        })
    df = pd.DataFrame(rows)
    df["net_pnl_usd"] = df["gross_pnl_usd"] - df["fees_usd"]
    # be_stop_hit consistency: only non-ko maybe
    return df


def _make_by_ticker_row(ticker, trades_df):
    sub = trades_df[trades_df["ticker"] == ticker]
    n = len(sub)
    wins = int((sub["net_pnl_usd"] > 0).sum())
    kos = int(sub["knockout"].sum()) if "knockout" in sub else 0
    gross = float(sub["gross_pnl_usd"].sum())
    fees = float(sub["fees_usd"].sum())
    net = float(sub["net_pnl_usd"].sum())
    fee_to_gross = fees / abs(gross) if abs(gross) > 1e-9 else 0.0
    return {
        "split": "val",
        "method": "rl_agent",
        "ticker": ticker,
        "series_count": 1,
        "mean_return": 0.01,
        "median_return": 0.01,
        "worst_return": -0.01,
        "mean_max_drawdown": 0.02,
        "mean_sharpe": 0.5,
        "trade_count": n,
        "win_rate": (wins / n) if n else 0.0,
        "avg_holding_bars": float(sub["holding_bars"].mean()) if n else 0.0,
        "avg_trade_usd": float(sub["net_pnl_usd"].mean()) if n else 0.0,
        "avg_stake_usd": 100.0,
        "gross_pnl_usd": gross,
        "fees_usd": fees,
        "net_pnl_usd": net,
        "fee_to_gross": fee_to_gross,
        "ko_count": kos,
        "ko_rate": (kos / n) if n else 0.0,
        "be_stop_count": int(sub["be_stop_hit"].sum()),
        "be_stop_rate": (int(sub["be_stop_hit"].sum()) / n) if n else 0.0,
    }


def _make_run_dir(tmp_path, name="synth_run", splits=("val",), tickers=("NVDA", "V")):
    run_dir = tmp_path / name
    eval_dir = run_dir / "eval"
    eval_dir.mkdir(parents=True)
    (eval_dir / "eval_metrics.json").write_text(json.dumps({"run_name": name}))
    trades_all = _make_trades_df(40, seed=1)
    # filter tickers present
    for split in splits:
        # by_ticker
        bt_rows = []
        for t in tickers:
            sub = trades_all[trades_all["ticker"] == t].copy()
            if sub.empty:
                sub = trades_all.head(0).copy()
                sub["ticker"] = t
            row = _make_by_ticker_row(t, trades_all[trades_all["ticker"] == t] if (trades_all["ticker"] == t).any() else trades_all.head(0))
            # ensure ticker label
            row["ticker"] = t
            bt_rows.append(row)
        bt_df = pd.DataFrame(bt_rows)
        bt_path = eval_dir / f"by_ticker_{split}.csv"
        bt_df.to_csv(bt_path, index=False)
        # trades
        tr = trades_all.copy()
        tr_path = eval_dir / f"trades_{split}_rl_agent.csv"
        # ensure columns
        for c in TRADE_COLS:
            if c not in tr.columns:
                tr[c] = 0
        tr[TRADE_COLS].to_csv(tr_path, index=False)
    return run_dir


# ---------------- T19.1 ----------------

def test_t19_1_required_columns_constant():
    assert set(REQUIRED_TRADE_COLS).issubset(set(ara.REQUIRED_TRADE_COLS))


def test_t19_1_inventory_detects_present_and_missing(tmp_path):
    run_dir = _make_run_dir(tmp_path)
    inv = ara.run_artifact_inventory(run_dir, splits=["val"])
    assert "val" in inv
    assert inv["val"]["present"], "expected present artifacts"
    # missing split
    inv2 = ara.run_artifact_inventory(run_dir, splits=["test"])
    assert not inv2["test"]["present"] or inv2["test"]["missing"]


def test_t19_1_validate_trade_schema_ok_and_nan(tmp_path):
    df = _make_trades_df(10)
    # inject NaN in entry_atr_pct
    df.loc[0, "entry_atr_pct"] = np.nan
    # validate_schema should report nan count but not raise? 
    report = ara.validate_trade_schema(df)
    assert report["missing"] == []
    assert report["nan_counts"]["entry_atr_pct"] >= 1


def test_t19_1_load_trades_deterministic(tmp_path):
    run_dir = _make_run_dir(tmp_path)
    df1 = ara.load_trades(run_dir, "val")
    df2 = ara.load_trades(run_dir, "val")
    pd.testing.assert_frame_equal(df1, df2)


# ---------------- T19.2 ----------------

def test_t19_2_aggregate_ticker_metrics_matches_by_ticker(tmp_path):
    run_dir = _make_run_dir(tmp_path)
    # build trades with known ticker NVDA
    # Re-create by_ticker consistent: use NVDA subset
    trades = ara.load_trades(run_dir, "val")
    # compute expected from by_ticker csv
    bt = ara.load_by_ticker(run_dir, "val")
    for _, row in bt.iterrows():
        tk = row["ticker"]
        got = ara.aggregate_ticker_metrics(run_dir, "val", tk)
        # compare key metrics ±1e-6
        assert got["trade_count"] == int(row["trade_count"])
        assert got["ko_count"] == int(row["ko_count"])
        assert abs(got["net_pnl_usd"] - float(row["net_pnl_usd"])) < 1e-6
        assert abs(got["gross_pnl_usd"] - float(row["gross_pnl_usd"])) < 1e-6
        assert abs(got["fees_usd"] - float(row["fees_usd"])) < 1e-6


def test_t19_2_empty_ticker_no_zerodiv(tmp_path):
    run_dir = _make_run_dir(tmp_path, tickers=("NVDA", "V"))
    got = ara.aggregate_ticker_metrics(run_dir, "val", "AAPL")
    assert got["trade_count"] == 0
    assert got["ko_rate"] == 0.0
    assert got["win_rate"] == 0.0
    assert got["fee_to_gross"] == 0.0


# ---------------- T19.3 ----------------

def test_t19_3_atr_bins_sum_and_range():
    df = _make_trades_df(50, seed=2)
    bins = ara.atr_pct_bins(df)
    # bins as DataFrame or list of dict
    if isinstance(bins, pd.DataFrame):
        total = int(bins["trades"].sum())
        rates = bins["ko_rate"].tolist()
    else:
        total = sum(b["trades"] for b in bins)
        rates = [b["ko_rate"] for b in bins]
    assert total == len(df)
    for r in rates:
        assert 0.0 <= r <= 1.0
    # no NaN
    if isinstance(bins, pd.DataFrame):
        assert not bins.isna().any().any()


def test_t19_3_atr_bins_deterministic():
    df = _make_trades_df(50, seed=2)
    b1 = ara.atr_pct_bins(df)
    b2 = ara.atr_pct_bins(df)
    if isinstance(b1, pd.DataFrame):
        pd.testing.assert_frame_equal(b1, b2)
    else:
        assert b1 == b2


# ---------------- T19.4 ----------------

def test_t19_4_mr_ratio_bins_sum():
    df = _make_trades_df(50, seed=3)
    bins = ara.mr_ratio_bins(df)
    if isinstance(bins, pd.DataFrame):
        total = int(bins["trades"].sum())
    else:
        total = sum(b["trades"] for b in bins)
    assert total == len(df)


def test_t19_4_ko_vs_nonko_summary():
    df = _make_trades_df(50, seed=4)
    s = ara.ko_vs_nonko_summary(df)
    assert "ko" in s and "nonko" in s
    for g in ("ko", "nonko"):
        assert "n" in s[g]
        assert "entry_atr_pct" in s[g]


# ---------------- T19.5 ----------------

def test_t19_5_classify_regime():
    assert ara.classify_regime(0.1, 1.0) == "low_vol"
    assert ara.classify_regime(0.9, 1.0) == "high_vol"
    assert ara.classify_regime(0.5, 5.0) == "erratic"
    assert ara.classify_regime(0.5, 1.0) == "normal"


# ---------------- T19.6 ----------------

def test_t19_6_ko_nonko_by_ticker():
    df = _make_trades_df(50, seed=5)
    out = ara.ko_nonko_by_ticker(df, ["NVDA", "V", "GOOG"])
    # stable columns
    assert isinstance(out, pd.DataFrame)
    assert "ticker" in out.columns
    # empty group present
    goog = out[out["ticker"] == "GOOG"]
    assert len(goog) == 1
    assert int(goog["n"].iloc[0]) == 0 or int(goog["n_ko"].iloc[0]) + int(goog["n_nonko"].iloc[0]) == 0


# ---------------- T19.7 ----------------

def test_t19_7_write_analysis_outputs(tmp_path):
    df = _make_trades_df(50, seed=6)
    out_path = tmp_path / "out.md"
    ara.write_analysis_outputs(df, out_path, tickers=["NVDA", "V"])
    assert out_path.exists()
    txt = out_path.read_text()
    assert "Ticker" in txt or "ticker" in txt.lower()


# ---------------- T19.8 ----------------

def test_t19_8_cli_smoke(tmp_path):
    run_dir = _make_run_dir(tmp_path)
    out_path = tmp_path / "cli_out.md"
    cmd = [sys.executable, str(RL_DIR / "analyze_regime_atr.py"),
           "--run-name", run_dir.name, "--runs-root", str(tmp_path),
           "--splits", "val", "--tickers", "NVDA,V",
           "--output", str(out_path)]
    # need cwd rl_trader? script resolves; pass runs-root
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(RL_DIR))
    assert res.returncode == 0, res.stderr
    assert out_path.exists()


# ---------------- T19.9 ----------------

def test_t19_9_hypotheses_section(tmp_path):
    df = _make_trades_df(50, seed=7)
    out_path = tmp_path / "out2.md"
    ara.write_analysis_outputs(df, out_path, tickers=["NVDA", "V"], include_hypotheses=True)
    txt = out_path.read_text()
    assert "Regime-Linse" in txt or "Schwellen" in txt or "Hypothes" in txt


# ---------------- T19.A1: A30b-Haltedauer-Kontext ----------------

def _a19a_trades_df() -> pd.DataFrame:
    base = _make_trades_df(6, seed=11)
    # Deterministische Haltedauern: KO [30, 40], Non-KO [2, 4, 6, 24]
    base["holding_bars"] = [30, 2, 40, 4, 6, 24]
    base["knockout"] = [True, False, True, False, False, False]
    base["ticker"] = ["NVDA", "NVDA", "NVDA", "V", "V", "V"]
    base["direction"] = [1, 1, -1, 1, -1, -1]
    return base


def test_t19_a1_hold_context_groups_and_n():
    ctx = ara.hold_vs_a30b_context(_a19a_trades_df())
    assert ctx["available"] is True
    assert ctx["gap"] is None
    assert ctx["overall"]["n"] == 6
    assert ctx["ko"]["n"] == 2
    assert ctx["non_ko"]["n"] == 4
    assert ctx["ko"]["median"] == 35.0
    assert ctx["non_ko"]["mean"] == 9.0
    assert ctx["ko"]["min"] == 30 and ctx["ko"]["max"] == 40
    # Stichproben-Ausweis je Ticker
    assert ctx["by_ticker"]["NVDA"]["n"] == 3
    assert ctx["by_ticker"]["NVDA"]["ko"]["n"] == 2
    assert ctx["by_ticker"]["V"]["ko"]["n"] == 0
    assert ctx["by_ticker"]["V"]["ko"]["median"] is None
    # Richtungs-Ausweis (Short-Risiko-Linse A30b)
    assert ctx["by_direction"]["short"]["n"] == 3
    assert ctx["by_direction"]["long"]["n"] == 3


def test_t19_a1_hold_context_horizon_shares():
    ctx = ara.hold_vs_a30b_context(_a19a_trades_df())
    shares = ctx["shares_over_horizons"]
    # Default-Horizonte inkl. E7-Cap 20h und p25-Anker 14/24h
    assert 20 in shares and 24 in shares and 14 in shares
    assert shares[20]["n_over"] == 3  # 30, 40, 24
    assert shares[20]["share_over"] == 0.5
    assert shares[24]["share_over"] == 2 / 6
    assert shares[20]["ko_share_over"] == 1.0  # beide KOs ueber 20h
    assert shares[20]["n"] == 6


def test_t19_a1_hold_context_empty_and_missing_no_crash():
    empty = _a19a_trades_df().iloc[0:0]
    ctx = ara.hold_vs_a30b_context(empty)
    assert ctx["overall"]["n"] == 0
    assert ctx["overall"]["mean"] is None
    assert ctx["shares_over_horizons"][20]["share_over"] == 0.0

    df = _a19a_trades_df().drop(columns=["holding_bars"])
    ctx2 = ara.hold_vs_a30b_context(df)
    assert ctx2["available"] is False
    assert "holding_bars" in ctx2["gap"]

    df3 = _a19a_trades_df().drop(columns=["knockout"])
    ctx3 = ara.hold_vs_a30b_context(df3)
    assert ctx3["available"] is False
    assert "knockout" in ctx3["gap"]

    ctx4 = ara.hold_vs_a30b_context(None)
    assert ctx4["available"] is False
    assert ctx4["overall"]["n"] == 0


# ---------------- T19.A2: Idempotenz & Run-Checksummen ----------------

def _hash_tree(path: Path) -> dict:
    import hashlib
    out = {}
    for p in sorted(path.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(path))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_t19_a2_idempotent_and_run_unchanged(tmp_path):
    run_dir = _make_run_dir(tmp_path, name="a19a_synth_run")
    before = _hash_tree(run_dir)
    out1 = tmp_path / "report1.md"
    out2 = tmp_path / "report2.md"
    kw = dict(tickers=["NVDA", "V"], include_hypotheses=True,
              include_a30b_context=True, run_name=run_dir.name,
              splits=["val"], runs_root=tmp_path)
    ara.write_analysis_outputs(None, out1, **kw)
    ara.write_analysis_outputs(None, out2, **kw)
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")
    assert _hash_tree(run_dir) == before


# ---------------- T19.A3: Report enthaelt Regime- + A30b-Abschnitt ----------------

def test_t19_a3_report_contains_a30b_context(tmp_path):
    df = _make_trades_df(50, seed=12)
    out_path = tmp_path / "out_a19a.md"
    ara.write_analysis_outputs(df, out_path, tickers=["NVDA", "V"],
                               include_hypotheses=True, include_a30b_context=True)
    txt = out_path.read_text(encoding="utf-8")
    assert "Regime-Linse" in txt
    assert "A30" in txt
    assert "max_hold" in txt
    assert "Giveback" in txt
    assert "MFE" in txt
    assert "Stichprobe" in txt or "n=" in txt or "| n |" in txt
