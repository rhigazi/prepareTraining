"""A29 Paket 4/5 (Eval): Overwrite-Guard, OOT-Pools, Aggregate (T29.35, T29.40–T29.45)."""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace

import numpy as np
import pytest

import eval_rl
from env import build_pools
from helpers import make_series


def _sha256(pfad) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def test_t2935_overwrite_guard_eval_und_oot_pools(tmp_path):
    """T29.35: ensure_eval_dir schützt Artefakte; OOT-Pools disjunkt (AAPL+AMZN)."""
    out_dir = tmp_path / "eval"
    out_dir.mkdir()
    artefakt = out_dir / "eval_metrics.json"
    artefakt.write_text('{"sentinel": true}\n')
    hash_vorher = _sha256(artefakt)

    with pytest.raises(FileExistsError) as fehler:
        eval_rl.ensure_eval_dir(str(out_dir))
    assert "allow-run-overwrite" in str(fehler.value)
    assert _sha256(artefakt) == hash_vorher

    assert eval_rl.ensure_eval_dir(str(out_dir), allow_overwrite=True) == str(out_dir)
    assert _sha256(artefakt) == hash_vorher

    # OOT-Pools: AAPL+AMZN nur in oot, beide Timeframes; Train/Val/Test ohne sie.
    basis = make_series()
    serien = {}
    for ticker in ("AAPL", "AMZN", "SYN"):
        for tf in ("1Hour", "15Min"):
            serien[(ticker, tf)] = replace(basis, ticker=ticker, timeframe=tf)
    pools = build_pools(serien, min_idx=20, oot_tickers=("AAPL", "AMZN"))
    oot_ticker_tf = {(s.ticker, s.timeframe) for s, _, _ in pools.oot}
    assert oot_ticker_tf == {(t, tf) for t in ("AAPL", "AMZN")
                             for tf in ("1Hour", "15Min")}
    for pool in (pools.train, pools.val, pools.test):
        assert {s.ticker for s, _, _ in pool} == {"SYN"}
    mengen = [{s.ticker for s, _, _ in p}
              for p in (pools.train, pools.val, pools.test, pools.oot)]
    assert mengen[0].isdisjoint(mengen[3])
    assert pools.train and pools.val and pools.test and pools.oot


# ---------------------------------------------------------------------------
# Paket 5 (T29.40–T29.45): Aggregate je Ticker/Timeframe, Closed/Open, Scheine
# ---------------------------------------------------------------------------
_LEVERAGES = (22.0, 30.0, 60.0, 80.0)


def _trade(cert_idx, exit_reason, net, gross, fees=20.0, holding=5,
           knockout=False, stake=200.0):
    return {
        "cert_idx": cert_idx, "leverage": _LEVERAGES[cert_idx], "size_idx": 0,
        "stake_usd": stake, "net_pnl_usd": float(net),
        "gross_pnl_usd": float(gross), "fees_usd": float(fees),
        "holding_bars": int(holding), "knockout": bool(knockout),
        "exit_reason": exit_reason,
        "mid_exit": exit_reason == "mid_target",
        "mid_target_active": exit_reason == "mid_target",
        "entry_mr_ratio": 1.0, "entry_mid_ratio": 1.0,
        "entry_expected_net_usd": 50.0,
        "mid_rest_frac_at_exit": 0.0, "max_mid_proximity": 1.0,
    }


def _fake_result(ticker, tf, trades, total_return=0.0, max_drawdown=0.0):
    """Serien-Ergebnis wie ``ko_env_result`` (Felder mechanisch aus Trades)."""
    n = len(trades)
    ko = sum(1 for t in trades if t["knockout"])
    cert_counts = [sum(1 for t in trades if t["cert_idx"] == i) for i in range(4)]
    cert_stats = []
    for i, lev in enumerate(_LEVERAGES):
        ts = [t for t in trades if t["cert_idx"] == i]
        cert_stats.append({
            "cert_idx": i, "leverage": lev, "trades": len(ts),
            "wins": sum(1 for t in ts if t["net_pnl_usd"] > 0),
            "kos": sum(1 for t in ts if t["knockout"]),
            "win_rate": float(np.mean([t["net_pnl_usd"] > 0 for t in ts])) if ts else 0.0,
            "avg_net_usd": float(np.mean([t["net_pnl_usd"] for t in ts])) if ts else 0.0,
            "avg_holding_bars": float(np.mean([t["holding_bars"] for t in ts])) if ts else 0.0,
            "fees_usd": float(sum(t["fees_usd"] for t in ts)),
            "share": len(ts) / n if n else 0.0,
        })
    reasons = {}
    holds = {}
    for t in trades:
        reasons[t["exit_reason"]] = reasons.get(t["exit_reason"], 0) + 1
        holds.setdefault(t["exit_reason"], []).append(t["holding_bars"])
    gross = float(sum(t["gross_pnl_usd"] for t in trades))
    fees = float(sum(t["fees_usd"] for t in trades))
    return {
        "ticker": ticker, "timeframe": tf,
        "total_return": float(total_return), "max_drawdown": float(max_drawdown),
        "sharpe": 0.0, "trades": trades, "trade_count": n,
        "gross_pnl_usd": gross, "fees_usd": fees,
        "net_pnl_usd": float(sum(t["net_pnl_usd"] for t in trades)),
        "fee_to_gross": fees / abs(gross) if abs(gross) > 1e-9 else (0.0 if fees == 0 else float("inf")),
        "ko_count": ko, "ko_rate": ko / n if n else 0.0,
        "be_armed_count": 0,
        "be_stop_count": reasons.get("be_stop", 0),
        "lev_gated": 0, "lev_blocked": 0,
        "closed_trade_count": sum(1 for t in trades if t["exit_reason"] != "eod"),
        "open_at_end_count": sum(1 for t in trades if t["exit_reason"] == "eod"),
        "close_count": reasons.get("close", 0),
        "eod_count": reasons.get("eod", 0),
        "target_exit_count": reasons.get("mean_revert", 0) + reasons.get("sma_cross", 0) + reasons.get("max_hold", 0),
        "sma_cross_count": reasons.get("sma_cross", 0),
        "mean_revert_count": reasons.get("mean_revert", 0),
        "max_hold_count": reasons.get("max_hold", 0),
        "exit_reason_counts": reasons,
        "avg_holding_by_exit": {r: float(np.mean(v)) for r, v in holds.items()},
        "avg_holding_close": 0.0, "avg_holding_ko": 0.0, "avg_holding_target": 0.0,
        "cert_stats": cert_stats, "cert_counts": cert_counts,
        "size_counts": [n, 0],
        "partial_count": 0, "filtered_entries": 0, "regime_filtered": 0,
        "signals_total": 0, "signals_used": 0, "signals_ignored": 0,
        "standalone_trades": 0,
    }


def _fixture_results():
    aapl_1h = _fake_result("AAPL", "1Hour", [
        _trade(3, "mid_target", 100.0, 120.0, holding=4),
        _trade(0, "knockout", -210.0, -200.0, fees=10.0, holding=2, knockout=True),
        _trade(1, "eod", -20.0, 0.0, holding=9),
    ], total_return=0.10, max_drawdown=0.20)
    amzn_1h = _fake_result("AMZN", "1Hour", [
        _trade(3, "knockout", -210.0, -200.0, fees=10.0, holding=3, knockout=True),
        _trade(3, "close", 30.0, 50.0, holding=6),
    ], total_return=-0.20, max_drawdown=0.40)
    aapl_15m = _fake_result("AAPL", "15Min", [
        _trade(2, "close", 10.0, 30.0, holding=5),
        _trade(2, "be_stop", -5.0, 15.0, holding=7),
        _trade(0, "eod", 0.0, 20.0, holding=1),
    ], total_return=0.05, max_drawdown=0.10)
    return [aapl_1h, amzn_1h, aapl_15m]


def test_t2940_aggregate_je_ticker_und_timeframe():
    """T29.40: Aggregate getrennt je Ticker/Timeframe, ohne Vermischung."""
    results = _fixture_results()
    by_ticker = eval_rl.ko_aggregate_by_ticker(results)
    by_tf = eval_rl.ko_aggregate_by_timeframe(results)
    assert set(by_ticker) == {"AAPL", "AMZN"}
    assert set(by_tf) == {"1Hour", "15Min"}
    # AAPL: 3 + 3 Trades, 1 KO; AMZN: 2 Trades, 1 KO.
    assert by_ticker["AAPL"]["trade_count"] == 6
    assert by_ticker["AAPL"]["ko_count"] == 1
    assert by_ticker["AMZN"]["trade_count"] == 2
    assert by_ticker["AMZN"]["ko_count"] == 1
    # Serien-Mittelwerte (mean_return ist ein Serien-Mittel, kein Kumulativ).
    assert by_ticker["AAPL"]["mean_return"] == pytest.approx((0.10 + 0.05) / 2)
    assert by_ticker["AMZN"]["mean_return"] == pytest.approx(-0.20)
    # 15Min enthält nur die drei 15Min-Trades; 1Hour die anderen fünf.
    assert by_tf["15Min"]["trade_count"] == 3
    assert by_tf["15Min"]["ko_count"] == 0
    assert by_tf["15Min"]["net_pnl_usd"] == pytest.approx(5.0)
    assert by_tf["1Hour"]["trade_count"] == 5
    assert by_tf["1Hour"]["ko_count"] == 2
    assert by_tf["1Hour"]["net_pnl_usd"] == pytest.approx(-310.0)
    assert by_tf["1Hour"]["fees_usd"] == pytest.approx(80.0)
    assert by_tf["1Hour"]["gross_pnl_usd"] == pytest.approx(-230.0)
    assert by_tf["1Hour"]["mean_return"] == pytest.approx((0.10 - 0.20) / 2)


def test_t2941_closed_vs_open_je_ebene():
    """T29.41: closed+open == trade_count; open zählt nur eod."""
    results = _fixture_results()
    ebenen = [eval_rl.ko_aggregate(results)]
    ebenen += list(eval_rl.ko_aggregate_by_ticker(results).values())
    ebenen += list(eval_rl.ko_aggregate_by_timeframe(results).values())
    for agg in ebenen:
        assert agg["closed_trade_count"] + agg["open_at_end_count"] == agg["trade_count"]
    gesamt = ebenen[0]
    assert (gesamt["closed_trade_count"], gesamt["open_at_end_count"],
            gesamt["trade_count"]) == (6, 2, 8)
    by_ticker = eval_rl.ko_aggregate_by_ticker(results)
    assert (by_ticker["AAPL"]["closed_trade_count"],
            by_ticker["AAPL"]["open_at_end_count"]) == (4, 2)
    assert (by_ticker["AMZN"]["closed_trade_count"],
            by_ticker["AMZN"]["open_at_end_count"]) == (2, 0)
    by_tf = eval_rl.ko_aggregate_by_timeframe(results)
    assert (by_tf["1Hour"]["closed_trade_count"],
            by_tf["1Hour"]["open_at_end_count"]) == (4, 1)
    assert (by_tf["15Min"]["closed_trade_count"],
            by_tf["15Min"]["open_at_end_count"]) == (2, 1)


def test_t2942_schein_verteilung():
    """T29.42: cert_counts summieren auf trade_count je Ebene, Shares auf 1."""
    results = _fixture_results()
    gesamt = eval_rl.ko_aggregate(results)
    assert gesamt["cert_counts"] == [2, 1, 2, 3]
    assert sum(gesamt["cert_counts"]) == gesamt["trade_count"] == 8
    assert sum(cs["share"] for cs in gesamt["cert_stats"]) == pytest.approx(1.0)
    assert [cs["trades"] for cs in gesamt["cert_stats"]] == [2, 1, 2, 3]

    by_ticker = eval_rl.ko_aggregate_by_ticker(results)
    assert by_ticker["AAPL"]["cert_counts"] == [2, 1, 2, 1]
    assert by_ticker["AMZN"]["cert_counts"] == [0, 0, 0, 2]
    by_tf = eval_rl.ko_aggregate_by_timeframe(results)
    assert by_tf["1Hour"]["cert_counts"] == [1, 1, 0, 3]
    assert by_tf["15Min"]["cert_counts"] == [1, 0, 2, 0]
    # Disjunkte TF-Summe == Gesamt (keine Doppelzählung über Timeframes).
    summe = [a + b for a, b in zip(by_tf["1Hour"]["cert_counts"],
                                   by_tf["15Min"]["cert_counts"])]
    assert summe == gesamt["cert_counts"]


def test_t2943_pflichtkennzahlen_vollstaendigkeit():
    """T29.43: alle Pflichtschlüssel in jeder Aggregat-Ebene vorhanden."""
    results = _fixture_results()
    pflicht = ("mean_return", "mean_max_drawdown", "trade_count", "win_rate",
               "avg_holding_bars", "ko_count", "ko_rate", "mid_exit_count",
               "be_stop_count", "fees_usd", "gross_pnl_usd", "net_pnl_usd",
               "fee_to_gross", "cert_stats", "closed_trade_count",
               "open_at_end_count")
    ebenen = [eval_rl.ko_aggregate(results)]
    ebenen += list(eval_rl.ko_aggregate_by_ticker(results).values())
    ebenen += list(eval_rl.ko_aggregate_by_timeframe(results).values())
    for agg in ebenen:
        for schluessel in pflicht:
            assert schluessel in agg, schluessel


def test_t2944_fee_gross_raender():
    """T29.44: gross=0/fees>0 → inf; gross=0/fees=0 → 0.0 (Bestandsverhalten)."""
    nur_fees = _fake_result("AAPL", "1Hour", [_trade(0, "close", -20.0, 0.0)])
    agg = eval_rl.ko_aggregate([nur_fees])
    assert agg["gross_pnl_usd"] == pytest.approx(0.0)
    assert agg["fees_usd"] == pytest.approx(20.0)
    assert agg["fee_to_gross"] == float("inf")

    weder_noch = _fake_result("AAPL", "1Hour", [_trade(0, "close", 0.0, 0.0, fees=0.0)])
    agg2 = eval_rl.ko_aggregate([weder_noch])
    assert agg2["fee_to_gross"] == 0.0


def test_t2945_split_disjunktheit_und_reihenfolge_im_eval(monkeypatch, tmp_path):
    """T29.45: Eval-Run mit A29-Checkpoint: OOT nur AAPL/AMZN, Reihenfolge fix."""
    monkeypatch.setattr(eval_rl, "RUNS_DIR", str(tmp_path / "runs"))
    run_dir = tmp_path / "runs" / "a29_run"
    run_dir.mkdir(parents=True)
    (run_dir / "checkpoint.pt").write_bytes(b"checkpoint")
    basis = make_series()
    serien = {}
    for tk in ("META", "NVDA", "AAPL", "AMZN"):
        for tf in ("1Hour", "15Min"):
            serien[(tk, tf)] = replace(basis, ticker=tk, timeframe=tf)
    monkeypatch.setattr(eval_rl, "build_series", lambda *a, **k: dict(serien))
    ckpt = {
        "obs_dim": 76, "n_actions": 18, "profiles": ["ml4t"], "env_type": "ko",
        "timeframes": None, "oot_tickers": ["AAPL", "AMZN"],
        "config": {"mid_mode": "v6", "a29_ratio": True, "mr_only": True},
    }
    monkeypatch.setattr(eval_rl, "load_agent",
                        lambda run_dir, device="cpu": (object(), ckpt))
    monkeypatch.setattr(eval_rl, "make_agent_policy", lambda agent: eval_rl.flat_policy)
    monkeypatch.setattr(eval_rl, "plot_split", lambda *a, **k: None)
    captured = []

    from env import KOTradingEnv

    class RecordingEnv(KOTradingEnv):
        def __init__(self, *args, **kwargs):
            captured.append(dict(kwargs))
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(eval_rl, "KOTradingEnv", RecordingEnv)
    out_dir = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "eval_rl.py", "--run-name", "a29_run", "--splits", "val,test,oot",
        "--out-dir", str(out_dir)])
    eval_rl.main()
    report = json.loads((out_dir / "eval_metrics.json").read_text())
    assert report["a29_ratio"] is True
    assert captured and all(k.get("ratio_features") is True for k in captured)
    oot_ticker = set(report["splits"]["oot"]["by_ticker"]["rl_agent"])
    assert oot_ticker == {"AAPL", "AMZN"}
    for split in ("val", "test"):
        ticker_split = set(report["splits"][split]["by_ticker"]["rl_agent"])
        assert ticker_split == {"META", "NVDA"}
        assert not (ticker_split & {"AAPL", "AMZN"})
    # Deterministische Reihenfolge: Checkpoint-OOT zuerst, Rest sortiert.
    assert eval_rl._ordered_tickers(
        ["AAPL", "AMZN"], {"AMZN": {}, "ZZZ": {}, "AAPL": {}}) == ["AAPL", "AMZN", "ZZZ"]
