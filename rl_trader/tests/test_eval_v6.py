"""V6-Evaluierung (A13 / P4, Tests T4.1–T4.7).

Geprüft werden die V6-Metriken in :mod:`eval_rl`: ``ko_env_result`` und
``ko_aggregate`` (neue Felder, konsistente Formeln), die CSV-/Report-Erweiterung,
der reine Telegram-Zusammenfassungstext (:func:`eval_rl.format_summary_text`)
sowie ``--splits``/``--oot-tickers`` inklusive V6-Reportblock.

Die Episoden laufen auf der deterministischen Serie aus :mod:`helpers`; die
Einstiegsindizes stammen aus :mod:`test_env_v6` (dort dokumentiert), damit die
Golden-Geometrie der synthetischen Serie nur an einer Stelle steht.
"""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

import eval_rl
from env import KOTradingEnv
from helpers import make_series
from test_env_baseline import EPISODE_FEES, EPISODE_NET_PNL, EPISODE_TRADES
from test_env_v6 import ENTRY_IDX, LONG_HIT_IDX

# Einstieg/Exit eines normalen Close-Trades (Ziel liegt oberhalb von Bar 53).
CLOSE_ENTRY_IDX = 52
CLOSE_EXIT_IDX = 53

MID_FELDER = (
    "mid_exit_count",
    "mid_exit_rate",
    "mid_hit_rate",
    "avg_entry_mid_ratio",
    "avg_entry_expected_net_usd",
    "avg_mid_rest_frac_at_exit",
    "avg_max_mid_proximity",
    "mid_realized_vs_expected",
)


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------
def _v6_env(**kwargs) -> KOTradingEnv:
    series = make_series(profiles=("ml4t",))
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    kwargs.setdefault("episode_len", None)
    env = KOTradingEnv(series_pool=[(series, 0, len(series) - 1)],
                       profiles=("ml4t",), mid_mode="v6", **kwargs)
    env.reset(seed=0)
    return env


def _mid_exit_episode(**kwargs) -> KOTradingEnv:
    """Ein Trade, der am fixierten V6-Ziel endet (``mid_target``)."""
    env = _v6_env(**kwargs)
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 3, 0)
    env.idx = LONG_HIT_IDX
    env.step(0)
    return env


def _close_only_episode() -> KOTradingEnv:
    """Ein Trade, der per Aktion ``close`` endet (kein Mid-Exit)."""
    env = _v6_env()
    env.idx = CLOSE_ENTRY_IDX
    assert env._open_position(CLOSE_ENTRY_IDX, 1, 0, 0)
    assert env.entry_mid_target > float(env.series.close[CLOSE_EXIT_IDX])
    env.idx = CLOSE_EXIT_IDX
    env.step(1)
    return env


def _legacy_episode() -> KOTradingEnv:
    """P0-Episode: 200 Schritte, Aktionen aus ``rng(42)``, Legacy-Modus."""
    series = make_series(profiles=("ml4t",))
    env = KOTradingEnv(series_pool=[(series, 0, len(series) - 1)],
                       profiles=("ml4t",), episode_len=200,
                       random_start=False, seed=0)
    env.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        _obs, _reward, done, _trunc, _info = env.step(int(rng.integers(env.n_actions)))
    return env


def _agg(**overrides) -> dict:
    base = dict(
        mean_return=0.1234, mean_max_drawdown=0.0567, trade_count=42,
        win_rate=0.5238, avg_holding_bars=7.5, ko_count=3, ko_rate=0.0714,
        fees_usd=840.0, gross_pnl_usd=1200.0, net_pnl_usd=360.0,
        fee_to_gross=0.70, cert_counts=[10, 20, 5, 7], size_counts=[30, 12],
        exit_reason_counts={"close": 20, "mid_target": 12, "knockout": 3},
        avg_trade_usd=8.6,
    )
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# T4.1 — ko_env_result: neue V6-Felder, konsistente Formeln
# ---------------------------------------------------------------------------
def test_t41_ko_env_result_mid_felder():
    """T4.1: ``ko_env_result`` liefert alle V6-Felder mit den Trade-Formeln."""
    env = _mid_exit_episode()
    res = eval_rl.ko_env_result(env)
    trades = env.trade_log
    assert len(trades) == 1

    for feld in MID_FELDER:
        assert feld in res, feld

    trade = trades[0]
    assert trade["exit_reason"] == "mid_target"
    assert res["mid_exit_count"] == 1
    assert res["mid_exit_rate"] == pytest.approx(1.0)
    assert res["mid_hit_rate"] == pytest.approx(1.0)
    assert res["avg_entry_mid_ratio"] == pytest.approx(trade["entry_mid_ratio"])
    assert res["avg_entry_expected_net_usd"] == pytest.approx(
        trade["entry_expected_net_usd"])
    assert res["avg_mid_rest_frac_at_exit"] == pytest.approx(
        trade["mid_rest_frac_at_exit"])
    assert res["avg_mid_rest_frac_at_exit"] == pytest.approx(1.0)
    assert res["avg_max_mid_proximity"] == pytest.approx(trade["max_mid_proximity"])
    assert res["avg_max_mid_proximity"] == pytest.approx(1.0)
    assert res["mid_realized_vs_expected"] == pytest.approx(
        trade["net_pnl_usd"] / trade["entry_expected_net_usd"])

    # Mehrere Trades: Raten und Mittelwerte über das ganze Log.
    env2 = _mid_exit_episode()
    env2.idx = CLOSE_ENTRY_IDX
    assert env2._open_position(CLOSE_ENTRY_IDX, 1, 0, 0)
    env2.idx = CLOSE_EXIT_IDX
    env2.step(1)
    res2 = eval_rl.ko_env_result(env2)
    trades2 = env2.trade_log
    assert [t["exit_reason"] for t in trades2] == ["mid_target", "close"]

    assert res2["mid_exit_count"] == 1
    assert res2["mid_exit_rate"] == pytest.approx(0.5)
    assert res2["mid_hit_rate"] == pytest.approx(0.5)
    assert res2["avg_entry_mid_ratio"] == pytest.approx(
        np.mean([t["entry_mid_ratio"] for t in trades2]))
    assert res2["avg_entry_expected_net_usd"] == pytest.approx(
        np.mean([t["entry_expected_net_usd"] for t in trades2]))
    assert res2["avg_mid_rest_frac_at_exit"] == pytest.approx(
        np.mean([t["mid_rest_frac_at_exit"] for t in trades2]))
    assert res2["avg_max_mid_proximity"] == pytest.approx(
        np.mean([t["max_mid_proximity"] for t in trades2]))
    aktiv = [t for t in trades2 if t["mid_target_active"]]
    assert len(aktiv) == 2
    assert res2["mid_realized_vs_expected"] == pytest.approx(
        sum(t["net_pnl_usd"] for t in aktiv)
        / sum(t["entry_expected_net_usd"] for t in aktiv))

    # Bestehende Felder bleiben unverändert definiert.
    assert res2["fee_to_gross"] == pytest.approx(
        res2["fees_usd"] / abs(res2["gross_pnl_usd"]))
    assert res2["ko_count"] == 0
    assert res2["trade_count"] == 2


# ---------------------------------------------------------------------------
# T4.2 — Legacy-Eval unverändert (P0-Regression)
# ---------------------------------------------------------------------------
def test_t42_legacy_unveraendert():
    """T4.2: Legacy-Modus behält die P0-Werte; Mid-Felder bleiben neutral."""
    env = _legacy_episode()
    res = eval_rl.ko_env_result(env)

    # P0-Golden-Werte der bestehenden Kennzahlen.
    assert res["trade_count"] == EPISODE_TRADES
    assert res["net_pnl_usd"] == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
    assert res["fees_usd"] == pytest.approx(EPISODE_FEES, rel=1e-9)
    assert res["ko_count"] == 0
    assert res["fee_to_gross"] == pytest.approx(
        res["fees_usd"] / abs(res["gross_pnl_usd"]))

    # Keine Mid-Exits, keine Proximity, aber die Felder existieren.
    assert res["mid_exit_count"] == 0
    assert res["mid_exit_rate"] == 0.0
    assert res["mid_hit_rate"] == 0.0
    assert res["avg_max_mid_proximity"] == 0.0
    assert res["avg_mid_rest_frac_at_exit"] == pytest.approx(1.0)
    assert res["avg_entry_mid_ratio"] == pytest.approx(res["avg_mr_ko_ratio"])
    trades = env.trade_log
    aktiv = [t for t in trades if t["mid_target_active"]]
    erwartet = (sum(t["net_pnl_usd"] for t in aktiv)
                / sum(t["entry_expected_net_usd"] for t in aktiv)) if aktiv else 0.0
    assert res["mid_realized_vs_expected"] == pytest.approx(erwartet)
    assert all(t["mid_exit"] is False for t in trades)


# ---------------------------------------------------------------------------
# T4.3 — ko_aggregate: Zähler summiert, Mittelwerte gewichtet
# ---------------------------------------------------------------------------
def test_t43_ko_aggregate_zaehler_und_gewichte():
    """T4.3: Aggregat = Flachrechnung über alle Trades; fee_to_gross unverändert."""
    res_mid = eval_rl.ko_env_result(_mid_exit_episode())
    res_close = eval_rl.ko_env_result(_close_only_episode())
    agg = eval_rl.ko_aggregate([res_mid, res_close])
    trades = res_mid["trades"] + res_close["trades"]

    assert agg["trade_count"] == 2
    assert agg["mid_exit_count"] == 1
    assert agg["mid_exit_rate"] == pytest.approx(0.5)
    assert agg["mid_hit_rate"] == pytest.approx(0.5)
    assert agg["avg_entry_mid_ratio"] == pytest.approx(
        np.mean([t["entry_mid_ratio"] for t in trades]))
    assert agg["avg_entry_expected_net_usd"] == pytest.approx(
        np.mean([t["entry_expected_net_usd"] for t in trades]))
    assert agg["avg_mid_rest_frac_at_exit"] == pytest.approx(
        np.mean([t["mid_rest_frac_at_exit"] for t in trades]))
    assert agg["avg_max_mid_proximity"] == pytest.approx(
        np.mean([t["max_mid_proximity"] for t in trades]))

    # Gewichtetes Mittel der Einzelwerte == Mittel über alle Trades.
    gewichtet = ((res_mid["avg_entry_mid_ratio"] * res_mid["trade_count"]
                  + res_close["avg_entry_mid_ratio"] * res_close["trade_count"])
                 / agg["trade_count"])
    assert agg["avg_entry_mid_ratio"] == pytest.approx(gewichtet)

    aktiv = [t for t in trades if t["mid_target_active"]]
    assert agg["mid_realized_vs_expected"] == pytest.approx(
        sum(t["net_pnl_usd"] for t in aktiv)
        / sum(t["entry_expected_net_usd"] for t in aktiv))

    # Bestehende Aggregat-Felder unverändert.
    fees = res_mid["fees_usd"] + res_close["fees_usd"]
    gross = res_mid["gross_pnl_usd"] + res_close["gross_pnl_usd"]
    assert agg["fees_usd"] == pytest.approx(fees)
    assert agg["gross_pnl_usd"] == pytest.approx(gross)
    assert agg["fee_to_gross"] == pytest.approx(fees / abs(gross))
    assert agg["ko_count"] == 0
    assert agg["cert_counts"] == [1, 0, 0, 1]   # Mid-Trade 80x, Close-Trade 22x


# ---------------------------------------------------------------------------
# T4.4 — CSV-Erweiterung
# ---------------------------------------------------------------------------
def test_t44_csv_spalten(tmp_path):
    """T4.4: trades_*/by_ticker_*/by_timeframe_* enthalten die V6-Spalten."""
    res = eval_rl.ko_env_result(_mid_exit_episode())
    results = [res]
    agg = eval_rl.ko_aggregate(results)

    trades_path = tmp_path / "trades_test_rl_agent.csv"
    eval_rl.write_ko_trades_csv(str(trades_path), results)
    with open(trades_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rows = list(reader)
    for spalte in ("mid_exit", "mid_rest_frac_at_exit", "max_mid_proximity",
                   "entry_expected_net_usd", "entry_mid_target",
                   "mid_target_active"):
        assert spalte in header, spalte
    assert len(rows) == 1
    assert rows[0]["mid_exit"] == "True"
    assert rows[0]["mid_target_active"] == "True"
    assert float(rows[0]["mid_rest_frac_at_exit"]) == pytest.approx(1.0)

    ticker_path = tmp_path / "by_ticker_test.csv"
    eval_rl.write_ko_by_ticker_csv(str(ticker_path), "test",
                                   {"rl_agent": {"SYN": agg}})
    with open(ticker_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        row = next(reader)
    for spalte in MID_FELDER:
        assert spalte in header, spalte
    assert row["ticker"] == "SYN"
    assert int(float(row["mid_exit_count"])) == 1

    timeframe_path = tmp_path / "by_timeframe_test.csv"
    eval_rl.write_ko_by_timeframe_csv(str(timeframe_path), "test",
                                      {"rl_agent": {"1Hour": agg}})
    with open(timeframe_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        row = next(reader)
    for spalte in MID_FELDER:
        assert spalte in header, spalte
    assert row["timeframe"] == "1Hour"
    assert float(row["mid_exit_rate"]) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# T4.5 — Telegram-Zusammenfassung (pure Funktion)
# ---------------------------------------------------------------------------
def test_t45_format_summary_text():
    """T4.5: Summary enthält alle Kennzahlen und je OOT-Ticker eine Zeile."""
    report = {
        "run_name": "v6_mid_base_1h",
        "env_type": "ko",
        "oot_tickers": ["AAPL", "NVDA", "MSFT"],
        "cert_leverages": [22.0, 30.0, 60.0, 80.0],
        "size_fractions": [1.0, 0.5],
        "splits": {
            "test": {
                "series_count": 6,
                "aggregate": {"rl_agent": _agg()},
                "by_ticker": {"rl_agent": {"META": _agg()}},
            },
            "oot": {
                "series_count": 3,
                "aggregate": {"rl_agent": _agg(mean_return=-0.021, ko_count=4,
                                               ko_rate=0.1, net_pnl_usd=-40.0,
                                               gross_pnl_usd=300.0, fees_usd=340.0)},
                "by_ticker": {"rl_agent": {
                    "AAPL": _agg(mean_return=0.05, trade_count=12,
                                 net_pnl_usd=90.0),
                    "NVDA": _agg(mean_return=-0.08, trade_count=10,
                                 net_pnl_usd=-120.0),
                    "MSFT": _agg(mean_return=-0.05, trade_count=20,
                                 net_pnl_usd=-10.0),
                }},
            },
        },
    }
    text = eval_rl.format_summary_text(report)

    assert "RL-Eval v6_mid_base_1h (ko)" in text
    assert "[TEST] 6 Serien" in text
    assert "[OOT] 3 Serien" in text
    assert "Return +12.34%" in text
    assert "MaxDD 5.67%" in text
    assert "Trades 42" in text
    assert "Win 52.4%" in text
    assert "Ø Hold 7.5" in text
    assert "KOs 3 (7.1%)" in text
    assert "Fees $840" in text
    assert "Gross $1200" in text
    assert "Net $360" in text
    assert "Fee/Gross 0.70" in text
    assert "Scheine 22x:10/30x:20/60x:5/80x:7" in text
    assert "Größen 100%:30/50%:12" in text
    assert "Exits:" in text and "mid_target 12" in text

    # Je OOT-Ticker genau eine Zeile, in Report-Reihenfolge.
    zeilen = [ln for ln in text.splitlines() if ln.startswith("  ")]
    assert len(zeilen) == 3
    assert zeilen[0].startswith("  AAPL: Return +5.00%")
    assert zeilen[1].startswith("  NVDA: Return -8.00%")
    assert zeilen[2].startswith("  MSFT: Return -5.00%")

    # Pure Funktion: kein I/O, deterministisch.
    import builtins

    def _kein_io(*_args, **_kwargs):
        raise AssertionError("format_summary_text darf keine Dateien öffnen")

    original_open = builtins.open
    builtins.open = _kein_io
    try:
        assert eval_rl.format_summary_text(report) == text
    finally:
        builtins.open = original_open


# ---------------------------------------------------------------------------
# T4.6 — Report-/Log-Block der V6-Mitte
# ---------------------------------------------------------------------------
def test_t46_v6_reportblock():
    """T4.6: V6-Block erscheint nur im V6-Modus und zeigt alle Mid-Metriken."""
    aggs = {"rl_agent": _agg(mid_exit_count=2, mid_exit_rate=0.25,
                             mid_hit_rate=0.5, avg_entry_mid_ratio=0.80,
                             avg_entry_expected_net_usd=12.5,
                             avg_mid_rest_frac_at_exit=0.75,
                             avg_max_mid_proximity=0.90,
                             mid_realized_vs_expected=1.20)}
    tabelle = eval_rl.format_ko_mid_table("test", aggs)
    assert "V6-Mitte" in tabelle
    for spalte in ("midExits", "exit%", "hit%", "entryRatio", "expNet$",
                   "restFrac", "maxProx", "real/exp"):
        assert spalte in tabelle, spalte
    zeile = tabelle.splitlines()[-1]
    assert "2" in zeile
    assert "25.0%" in zeile
    assert "50.0%" in zeile
    assert "0.80" in zeile
    assert "12.5" in zeile
    assert "0.75" in zeile
    assert "0.90" in zeile
    assert "1.20" in zeile

    # Legacy: Report bleibt unverändert (kein Block).
    assert eval_rl.v6_report_block("test", aggs, "legacy") == []
    block = eval_rl.v6_report_block("test", aggs, "v6")
    assert block[0] == "```"
    assert "V6-Mitte" in block[1]
    assert block[2] == "```"

    # Leere Aggregation: nur Titel und Kopfzeile, keine Ausnahme.
    leer = eval_rl.format_ko_mid_table("oot", {})
    assert "rl_agent" not in leer
    assert len(leer.splitlines()) == 3


# ---------------------------------------------------------------------------
# T4.7 — CLI und End-to-End (test,oot + AAPL,NVDA,MSFT)
# ---------------------------------------------------------------------------
def test_t47_cli_splits_und_oot_tickers(monkeypatch):
    """T4.7a: ``--splits``/``--oot-tickers``/``--mid-mode`` werden geparst."""
    monkeypatch.setattr(sys, "argv", [
        "eval_rl.py", "--splits", "test,oot",
        "--oot-tickers", "AAPL,NVDA,MSFT",
    ])
    args = eval_rl.parse_args()
    assert args.splits == "test,oot"
    assert args.oot_tickers == "AAPL,NVDA,MSFT"
    assert args.mid_mode is None                    # Default kommt aus dem Checkpoint
    assert args.mid_ratio_no_block is None
    assert [s.strip() for s in args.splits.split(",") if s.strip()] == ["test", "oot"]
    assert tuple(v.strip() for v in args.oot_tickers.split(",")
                 if v.strip()) == ("AAPL", "NVDA", "MSFT")

    monkeypatch.setattr(sys, "argv", ["eval_rl.py", "--mid-mode", "v6",
                                      "--mid-ratio-no-block"])
    args_v6 = eval_rl.parse_args()
    assert args_v6.mid_mode == "v6"
    assert args_v6.mid_ratio_no_block is True


def test_t47_eval_lauf_test_oot(monkeypatch, tmp_path):
    """T4.7b: Eval-Lauf mit ``test,oot`` und drei OOT-Tickern schreibt Artefakte."""
    monkeypatch.setattr(eval_rl, "RUNS_DIR", str(tmp_path / "runs"))
    run_dir = tmp_path / "runs" / "v6_mid_base_1h"
    run_dir.mkdir(parents=True)
    (run_dir / "checkpoint.pt").write_bytes(b"checkpoint")

    basis = make_series(n_bars=120, profiles=("ml4t",))
    serien = {(tk, "1Hour"): replace(basis, ticker=tk)
              for tk in ("META", "AAPL", "NVDA", "MSFT")}

    monkeypatch.setattr(eval_rl, "build_series",
                        lambda *a, **k: dict(serien))

    def fake_pools(series, timeframes=None, oot_tickers=("AAPL",)):
        oot_set = set(oot_tickers)
        return SimpleNamespace(
            train=[],
            val=[],
            test=[(s, 0, len(s) - 1) for (tk, _tf), s in series.items()
                  if tk not in oot_set],
            oot=[(s, 0, len(s) - 1) for (tk, _tf), s in series.items()
                 if tk in oot_set],
        )

    monkeypatch.setattr(eval_rl, "build_pools", fake_pools)
    ckpt = {
        "obs_dim": 68,
        "n_actions": 18,
        "profiles": ["ml4t"],
        "env_type": "ko",
        "timeframes": None,
        "oot_tickers": ["AAPL"],
        "config": {
            "mid_mode": "v6",
            "trade_fee": 10.0,
            "position_size": 200.0,
            "initial_cash": 10_000.0,
            "fee_basis": 2.0,
            "cert_leverages": (22.0, 30.0, 60.0, 80.0),
            "size_fractions": (1.0, 0.5),
        },
    }
    monkeypatch.setattr(eval_rl, "load_agent",
                        lambda run_dir, device="cpu": (object(), ckpt))
    monkeypatch.setattr(eval_rl, "make_agent_policy",
                        lambda agent: eval_rl.flat_policy)
    monkeypatch.setattr(eval_rl, "plot_split", lambda *a, **k: None)

    out_dir = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "eval_rl.py", "--run-name", "v6_mid_base_1h",
        "--splits", "test,oot",
        "--oot-tickers", "AAPL,NVDA,MSFT",
        "--mid-mode", "v6",
        "--out-dir", str(out_dir),
    ])
    eval_rl.main()

    with open(out_dir / "eval_metrics.json") as f:
        report = json.load(f)
    assert list(report["splits"]) == ["test", "oot"]
    assert report["oot_tickers"] == ["AAPL", "NVDA", "MSFT"]
    assert report["mid_mode"] == "v6"
    assert set(report["splits"]["oot"]["by_ticker"]["rl_agent"]) == {
        "AAPL", "NVDA", "MSFT"}
    assert set(report["splits"]["test"]["by_ticker"]["rl_agent"]) == {"META"}
    assert report["splits"]["oot"]["series_count"] == 3

    for name in ("trades_test_rl_agent.csv", "trades_oot_rl_agent.csv",
                 "by_ticker_test.csv", "by_ticker_oot.csv",
                 "by_timeframe_test.csv", "by_timeframe_oot.csv",
                 "eval_report.md", "eval_summary.txt"):
        assert (out_dir / name).is_file(), name

    zusammenfassung = (out_dir / "eval_summary.txt").read_text()
    for ticker in ("AAPL", "NVDA", "MSFT"):
        assert f"  {ticker}:" in zusammenfassung
    bericht = (out_dir / "eval_report.md").read_text()
    assert "V6-Mitte" in bericht
