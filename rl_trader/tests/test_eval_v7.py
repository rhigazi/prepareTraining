"""V7-Evaluierung (A15.005, Tests T81–T87).

Geprüft werden die V7-Erweiterungen in :mod:`eval_rl`:

* Übernahme von ``lev_gate``/``be_trail`` samt Schwellen aus
  ``checkpoint["config"]`` in die Env-Kwargs (T81),
* die neuen Zähler in :func:`eval_rl.ko_env_result` (T82) und
  :func:`eval_rl.ko_aggregate` (T83),
* ``be_stop_count``/``lev_gated`` in den Ticker-/Timeframe-Aggregaten (T84),
* die V7-Spalte ``beStop`` der Exit-Diagnose, die nur bei echten Treffern
  erscheint (T85),
* die neuen Spalten der Trades- und Ticker-CSVs (T86),
* die Dokumentation der Flags in ``eval_metrics.json``/``eval_report.md``
  (T87).

Die Episoden nutzen dieselbe deterministische Geometrie wie die Env-Tests:
die Gate-Episode stammt aus :mod:`test_env_v7` (``ENTRY_IDX``), der
Break-Even-Treffer aus dem dortigen ``_be_env``-Szenario. Damit steht jede
Golden-Geometrie nur an einer Stelle.
"""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from types import SimpleNamespace

import pytest

import eval_rl
from env import KOTradingEnv
from helpers import make_series
from test_env_v7 import (
    BE_ENTRY_IDX,
    V8C_BLOCK_MID,
    _be_env,
    _enter,
    _v8c_enter,
    _v8c_env,
)
from test_env_v9 import _enter as _v9_enter, _v9_env

# Einstiegsbar mit filt-Signal +1; Default-Schwellen stufen 80x auf 60x zurück.
GATE_ENTRY_IDX = 54


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------
def _gate_episode() -> KOTradingEnv:
    """Ein Einstieg, den das Gate von 80x auf 60x herabstuft."""
    series = make_series(profiles=("ml4t",))
    env = KOTradingEnv(series_pool=[(series, 0, len(series) - 1)],
                       profiles=("ml4t",), lev_gate=True, seed=0,
                       random_start=False)
    env.reset(seed=0)
    env.idx = GATE_ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    env.step(1)
    assert env.lev_gated == 1 and env.lev_blocked == 0
    return env


def _be_stop_episode() -> KOTradingEnv:
    """Ein Trade, der am Break-Even-Stopp endet (``exit_reason="be_stop"``)."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8}, be_trail=True)
    _enter(env)
    env.idx = 60
    env.step(0)
    env.idx = 61
    env.step(0)
    assert env.be_stop_count == 1
    assert env.trade_log[-1]["exit_reason"] == "be_stop"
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


def _run_eval(monkeypatch, tmp_path, config, out_name="out", splits="test",
              captured=None, extra_args=()):
    """Führt :func:`eval_rl.main` auf einer synthetischen Serie aus.

    ``config`` landet in ``checkpoint["config"]``; ``captured`` sammelt (falls
    gesetzt) die Env-Kwargs jeder konstruierten KO-Umgebung.
    """
    monkeypatch.setattr(eval_rl, "RUNS_DIR", str(tmp_path / "runs"))
    run_dir = tmp_path / "runs" / "v7_run_1h"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "checkpoint.pt").write_bytes(b"checkpoint")

    basis = make_series(n_bars=120, profiles=("ml4t",))
    serien = {(tk, "1Hour"): replace(basis, ticker=tk)
              for tk in ("META", "NVDA", "AAPL")}

    monkeypatch.setattr(eval_rl, "build_series", lambda *a, **k: dict(serien))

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
        "config": config,
    }
    monkeypatch.setattr(eval_rl, "load_agent",
                        lambda run_dir, device="cpu": (object(), ckpt))
    monkeypatch.setattr(eval_rl, "make_agent_policy",
                        lambda agent: eval_rl.flat_policy)
    monkeypatch.setattr(eval_rl, "plot_split", lambda *a, **k: None)

    if captured is not None:
        class RecordingEnv(KOTradingEnv):
            def __init__(self, *args, **kwargs):
                captured.append(dict(kwargs))
                super().__init__(*args, **kwargs)

        monkeypatch.setattr(eval_rl, "KOTradingEnv", RecordingEnv)

    out_dir = tmp_path / out_name
    monkeypatch.setattr(sys, "argv", [
        "eval_rl.py", "--run-name", "v7_run_1h",
        "--splits", splits,
        "--out-dir", str(out_dir),
        *extra_args,
    ])
    eval_rl.main()
    with open(out_dir / "eval_metrics.json") as f:
        report = json.load(f)
    return report, out_dir


V7_CONFIG = {
    "variant": "v7b",
    "mid_mode": "v6",
    "trade_fee": 10.0,
    "position_size": 200.0,
    "initial_cash": 10_000.0,
    "cert_leverages": [22.0, 30.0, 60.0, 80.0],
    "size_fractions": [1.0, 0.5],
    "lev_gate": True,
    "gate_high_lev": 80.0,
    "gate_min_ko_atr": 1.0,
    "gate_max_atr_pct": 0.85,
    "gate_max_dist_atr": 2.5,
    "gate_fallback_certs": ["60.0", "30.0"],
    "be_trail": True,
    "be_trigger_progress": 0.4,
    "be_fee_cover_usd": 25.0,
    "trail_atr": 1.5,
}


# ---------------------------------------------------------------------------
# T81 — V7-Flags aus dem Checkpoint in den Env-Kwargs
# ---------------------------------------------------------------------------
def test_t81_flags_aus_checkpoint_in_env_kwargs(monkeypatch, tmp_path):
    """T81: ``lev_gate``/``be_trail`` und alle Schwellen kommen aus dem Checkpoint."""
    captured = []
    _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG), out_name="v7",
              captured=captured)

    assert captured, "keine Umgebung konstruiert"
    for kwargs in captured:
        assert kwargs["lev_gate"] is True
        assert kwargs["gate_high_lev"] == pytest.approx(80.0)
        assert kwargs["gate_min_ko_atr"] == pytest.approx(1.0)
        assert kwargs["gate_max_atr_pct"] == pytest.approx(0.85)
        assert kwargs["gate_max_dist_atr"] == pytest.approx(2.5)
        assert kwargs["gate_fallback_certs"] == (60.0, 30.0)
        assert kwargs["be_trail"] is True
        assert kwargs["be_trigger_progress"] == pytest.approx(0.4)
        assert kwargs["be_fee_cover_usd"] == pytest.approx(25.0)
        assert kwargs["trail_atr"] == pytest.approx(1.5)

    # Legacy-Checkpoint ohne V7-Schlüssel: neutrale Defaults, Gate/BE aus.
    legacy = []
    _run_eval(monkeypatch, tmp_path, {"mid_mode": "v6"}, out_name="legacy",
              captured=legacy)
    assert legacy
    for kwargs in legacy:
        assert kwargs["lev_gate"] is False
        assert kwargs["gate_high_lev"] == pytest.approx(80.0)
        assert kwargs["gate_min_ko_atr"] == pytest.approx(2.0)
        assert kwargs["gate_max_atr_pct"] == pytest.approx(0.80)
        assert kwargs["gate_max_dist_atr"] == pytest.approx(3.0)
        assert kwargs["gate_fallback_certs"] == (60.0, 30.0)
        assert kwargs["be_trail"] is False
        assert kwargs["be_trigger_progress"] == pytest.approx(0.5)
        assert kwargs["be_fee_cover_usd"] == pytest.approx(20.0)
        assert kwargs["trail_atr"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# T82 — ko_env_result: V7-Zähler und Raten
# ---------------------------------------------------------------------------
def test_t82_ko_env_result_be_und_gate_zaehler():
    """T82: ``be_*``/``lev_*`` werden aus der Episode gezählt und geraten."""
    res = eval_rl.ko_env_result(_gate_episode())
    assert res["trade_count"] == 1
    assert res["lev_gated"] == 1
    assert res["lev_blocked"] == 0
    assert res["lev_gated_rate"] == pytest.approx(1.0)
    assert res["be_armed_count"] == 0
    assert res["be_stop_count"] == 0
    assert res["be_stop_rate"] == 0.0
    assert res["trades"][0]["lev_gated"] is True

    be = eval_rl.ko_env_result(_be_stop_episode())
    assert be["trade_count"] == 1
    assert be["be_armed_count"] == 1
    assert be["be_stop_count"] == 1
    assert be["be_stop_rate"] == pytest.approx(1.0)
    assert be["lev_gated"] == 0
    assert be["lev_blocked"] == 0
    assert be["lev_gated_rate"] == 0.0
    assert be["trades"][0]["be_stop_hit"] is True


# ---------------------------------------------------------------------------
# T83 — ko_aggregate: Zähler summiert, Raten über alle Trades
# ---------------------------------------------------------------------------
def test_t83_ko_aggregate_v7_zaehler():
    """T83: Aggregat summiert ``be_stop_count``/``lev_gated``; Raten über alle Trades."""
    res_gate = eval_rl.ko_env_result(_gate_episode())
    res_be = eval_rl.ko_env_result(_be_stop_episode())
    agg = eval_rl.ko_aggregate([res_gate, res_be])

    assert agg["trade_count"] == 2
    assert agg["be_armed_count"] == 1
    assert agg["be_stop_count"] == 1
    assert agg["be_stop_rate"] == pytest.approx(0.5)
    assert agg["lev_gated"] == 1
    assert agg["lev_blocked"] == 0
    assert agg["lev_gated_rate"] == pytest.approx(0.5)

    # Summen == Summe der Einzelwerte (keine Gewichtung nötig).
    assert agg["be_stop_count"] == res_gate["be_stop_count"] + res_be["be_stop_count"]
    assert agg["lev_gated"] == res_gate["lev_gated"] + res_be["lev_gated"]

    # Leere Aggregation bleibt neutral.
    leer = eval_rl.ko_aggregate([])
    assert leer == {}


# ---------------------------------------------------------------------------
# T84 — Ticker-/Timeframe-Aggregate enthalten die V7-Zähler
# ---------------------------------------------------------------------------
def test_t84_aggregate_by_ticker_und_timeframe():
    """T84: ``ko_aggregate_by_ticker``/``_by_timeframe`` führen be_stop_count/lev_gated."""
    res_be = eval_rl.ko_env_result(_be_stop_episode())
    res_gate = eval_rl.ko_env_result(_gate_episode())

    by_tk = eval_rl.ko_aggregate_by_ticker([res_be, res_gate])
    assert list(by_tk) == ["SYN"]
    assert by_tk["SYN"]["be_stop_count"] == 1
    assert by_tk["SYN"]["lev_gated"] == 1
    assert by_tk["SYN"]["be_stop_rate"] == pytest.approx(0.5)
    assert by_tk["SYN"]["lev_gated_rate"] == pytest.approx(0.5)

    by_tf = eval_rl.ko_aggregate_by_timeframe([res_be, res_gate])
    assert list(by_tf) == ["1Hour"]
    assert by_tf["1Hour"]["be_stop_count"] == 1
    assert by_tf["1Hour"]["lev_gated"] == 1


# ---------------------------------------------------------------------------
# T85 — Exit-Diagnose: beStop nur bei echten Treffern
# ---------------------------------------------------------------------------
def test_t85_exit_tabelle_bestop_nur_bei_treffern():
    """T85: Die Spalte ``beStop`` erscheint nur, wenn eine Methode Treffer zählt."""
    legacy = eval_rl.format_ko_exit_table("test", {"rl_agent": _agg()})
    assert "beStop" not in legacy
    kopf = [ln for ln in legacy.splitlines() if ln.strip().startswith("method")][0]
    assert len(kopf.split()) == 10               # Legacy-Spalten unverändert

    v7 = eval_rl.format_ko_exit_table(
        "test", {"rl_agent": _agg(be_stop_count=2, ko_count=1)})
    assert "beStop" in v7
    kopf_v7 = [ln for ln in v7.splitlines() if ln.strip().startswith("method")][0]
    assert len(kopf_v7.split()) == 11
    zeile = v7.splitlines()[-1]
    assert zeile.startswith("rl_agent")
    assert " 2 " in zeile or zeile.rstrip().split()[4] == "2"

    # Gemischte Methoden: eine Methode mit Treffern genügt für die Spalte.
    gemischt = eval_rl.format_ko_exit_table(
        "test", {"rl_agent": _agg(be_stop_count=1), "blind": _agg()})
    assert "beStop" in gemischt


# ---------------------------------------------------------------------------
# T86 — CSV-Spalten der V7-Metriken
# ---------------------------------------------------------------------------
def test_t86_csv_spalten_v7(tmp_path):
    """T86: Trades-CSV und Ticker-CSV führen die V7-Spalten."""
    results = [eval_rl.ko_env_result(_be_stop_episode())]

    trades_path = tmp_path / "trades_test_rl_agent.csv"
    eval_rl.write_ko_trades_csv(str(trades_path), results)
    with open(trades_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rows = list(reader)
    for spalte in ("requested_leverage", "be_armed", "be_stop_price", "be_stop_hit"):
        assert spalte in header, spalte
    assert len(rows) == 1
    assert rows[0]["be_armed"] == "True"
    assert rows[0]["be_stop_hit"] == "True"
    assert float(rows[0]["be_stop_price"]) > 0.0
    assert float(rows[0]["requested_leverage"]) == pytest.approx(22.0)

    agg = eval_rl.ko_aggregate(results)
    ticker_path = tmp_path / "by_ticker_test.csv"
    eval_rl.write_ko_by_ticker_csv(str(ticker_path), "test",
                                   {"rl_agent": {"SYN": agg}})
    with open(ticker_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        row = next(reader)
    for spalte in ("be_stop_count", "lev_gated"):
        assert spalte in header, spalte
    assert int(float(row["be_stop_count"])) == 1
    assert int(float(row["lev_gated"])) == 0

    timeframe_path = tmp_path / "by_timeframe_test.csv"
    eval_rl.write_ko_by_timeframe_csv(str(timeframe_path), "test",
                                      {"rl_agent": {"1Hour": agg}})
    with open(timeframe_path, newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        row = next(reader)
    for spalte in ("be_stop_count", "lev_gated"):
        assert spalte in header, spalte
    assert int(float(row["be_stop_count"])) == 1


# ---------------------------------------------------------------------------
# T87 — Metriken und Report dokumentieren die V7-Flags
# ---------------------------------------------------------------------------
def test_t87_metriken_und_report_dokumentieren_v7(monkeypatch, tmp_path):
    """T87: ``eval_metrics.json``/``eval_report.md`` weisen die V7-Flags aus."""
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
                                out_name="v7")
    assert report["lev_gate"] is True
    assert report["be_trail"] is True
    assert report["gate_high_lev"] == pytest.approx(80.0)
    assert report["gate_min_ko_atr"] == pytest.approx(1.0)
    assert report["gate_max_atr_pct"] == pytest.approx(0.85)
    assert report["gate_max_dist_atr"] == pytest.approx(2.5)
    assert report["gate_fallback_certs"] == [60.0, 30.0]
    assert report["be_trigger_progress"] == pytest.approx(0.4)
    assert report["be_fee_cover_usd"] == pytest.approx(25.0)
    assert report["trail_atr"] == pytest.approx(1.5)

    agg = report["splits"]["test"]["aggregate"]["rl_agent"]
    for feld in ("be_armed_count", "be_stop_count", "be_stop_rate",
                 "lev_gated", "lev_blocked", "lev_gated_rate"):
        assert feld in agg, feld

    bericht = (out_dir / "eval_report.md").read_text()
    assert "- V7 gate:" in bericht and "lev_gate True" in bericht
    assert "- V7 break-even:" in bericht and "be_trail True" in bericht
    assert "V7 Gate/BE" in bericht
    assert "beStop" in bericht               # blind/high_conf treffen den Stopp

    # Legacy bleibt unverändert: keine V7-Schlüssel, kein V7-Block.
    legacy_report, legacy_dir = _run_eval(monkeypatch, tmp_path,
                                          {"mid_mode": "v6"}, out_name="legacy")
    for feld in ("lev_gate", "be_trail", "gate_min_ko_atr", "trail_atr"):
        assert feld not in legacy_report, feld
    legacy_bericht = (legacy_dir / "eval_report.md").read_text()
    assert "V7" not in legacy_bericht


def test_a18_t10_combined_eval_flags_and_report(monkeypatch, tmp_path):
    """A18.T10: Eval übernimmt beide Flag-Sets; Report enthält V7-Blöcke."""
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
                                out_name="v7c")
    assert report["lev_gate"] is True
    assert report["be_trail"] is True
    assert report["gate_high_lev"] == pytest.approx(80.0)
    assert report["gate_min_ko_atr"] == pytest.approx(1.0)
    assert report["gate_max_atr_pct"] == pytest.approx(0.85)
    assert report["gate_max_dist_atr"] == pytest.approx(2.5)
    assert report["gate_fallback_certs"] == [60.0, 30.0]
    assert report["be_trigger_progress"] == pytest.approx(0.4)
    assert report["be_fee_cover_usd"] == pytest.approx(25.0)
    assert report["trail_atr"] == pytest.approx(1.5)

    agg = report["splits"]["test"]["aggregate"]["rl_agent"]
    for feld in ("be_armed_count", "be_stop_count", "be_stop_rate",
                 "lev_gated", "lev_blocked", "lev_gated_rate"):
        assert feld in agg, feld

    bericht = (out_dir / "eval_report.md").read_text()
    assert "- V7 gate:" in bericht and "lev_gate True" in bericht
    assert "- V7 break-even:" in bericht and "be_trail True" in bericht
    assert "V7 Gate/BE" in bericht


def test_a18_t11_combined_aggregate_both_counters():
    """A18.T11: Kombinierter Lauf hat Gate- und BE-Zähler gleichzeitig."""
    res_gate = eval_rl.ko_env_result(_gate_episode())
    res_be = eval_rl.ko_env_result(_be_stop_episode())
    agg = eval_rl.ko_aggregate([res_gate, res_be])

    assert agg["trade_count"] == 2
    assert agg["lev_gated"] > 0
    assert agg["be_stop_count"] > 0
    assert agg["lev_gated_rate"] > 0
    assert agg["be_stop_rate"] > 0

    by_tk = eval_rl.ko_aggregate_by_ticker([res_gate, res_be])
    assert by_tk["SYN"]["lev_gated"] > 0
    assert by_tk["SYN"]["be_stop_count"] > 0
    assert by_tk["SYN"]["lev_gated_rate"] > 0
    assert by_tk["SYN"]["be_stop_rate"] > 0

    by_tf = eval_rl.ko_aggregate_by_timeframe([res_gate, res_be])
    assert by_tf["1Hour"]["lev_gated"] > 0
    assert by_tf["1Hour"]["be_stop_count"] > 0

    table = eval_rl.format_ko_exit_table(
        "test", {"rl_agent": _agg(be_stop_count=1, ko_count=1)})
    assert "beStop" in table


# ---------------------------------------------------------------------------
# A24.T16–T19 — V8B: späterer/moderaterer BE/Trail im Eval
# ---------------------------------------------------------------------------
V8B_CONFIG = {
    "variant": "v8b",
    "mid_mode": "v6",
    "trade_fee": 10.0,
    "position_size": 200.0,
    "initial_cash": 10_000.0,
    "cert_leverages": [22.0, 30.0, 60.0, 80.0],
    "size_fractions": [1.0, 0.5],
    "lev_gate": False,
    "be_trail": True,
    "be_trigger_progress": 0.65,
    "be_fee_cover_usd": 15.0,
    "trail_atr": 1.5,
}


def _v8b_methode_mit_treffern(agg: dict) -> str:
    """Erste Methode mit Armen und Stopps im V8B-Aggregat."""
    for method, a in agg.items():
        if a.get("be_armed_count", 0) > 0 and a.get("be_stop_count", 0) > 0:
            return method
    raise AssertionError(f"kein BE-Treffer im V8B-Aggregat: {list(agg)}")


def test_a24_t16_v8b_eval_loads_be_params(monkeypatch, tmp_path):
    """A24.T16: Eval lädt die V8B-BE-Schwellen und weist sie in Log/Report aus."""
    captured = []
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8B_CONFIG),
                                out_name="v8b", captured=captured)

    assert captured, "keine Umgebung konstruiert"
    for kwargs in captured:
        assert kwargs["lev_gate"] is False
        assert kwargs["be_trail"] is True
        assert kwargs["be_trigger_progress"] == pytest.approx(0.65)
        assert kwargs["be_fee_cover_usd"] == pytest.approx(15.0)
        assert kwargs["trail_atr"] == pytest.approx(1.5)

    assert report["be_trail"] is True
    assert report["lev_gate"] is False
    assert report["be_trigger_progress"] == pytest.approx(0.65)
    assert report["be_fee_cover_usd"] == pytest.approx(15.0)
    assert report["trail_atr"] == pytest.approx(1.5)

    log_text = (out_dir / "eval_run.log").read_text()
    assert "V8B" in log_text
    assert "be_trigger_progress=0.65" in log_text
    assert "be_fee_cover_usd=$15" in log_text
    assert "trail_atr=1.50" in log_text
    assert "lev_gate=False" in log_text

    bericht = (out_dir / "eval_report.md").read_text()
    assert "V8B" in bericht
    assert "trigger 0.65" in bericht
    assert "fee-cover $15" in bericht
    assert "trail 1.50 ATR" in bericht
    assert "lev_gate False" in bericht


def test_a24_t17_v8b_eval_aggregates(monkeypatch, tmp_path):
    """A24.T17: BE-Zähler stehen im Gesamt- und je Ticker-/Timeframe-Aggregat."""
    report, _out_dir = _run_eval(monkeypatch, tmp_path, dict(V8B_CONFIG),
                                 out_name="v8b_agg")
    split = report["splits"]["test"]
    gesamt = split["aggregate"]
    methode = _v8b_methode_mit_treffern(gesamt)

    assert gesamt[methode]["be_armed_count"] > 0
    assert gesamt[methode]["be_stop_count"] > 0
    assert gesamt[methode]["lev_gated"] == 0
    assert gesamt[methode]["lev_blocked"] == 0

    # Mindestens zwei Nicht-OOT-Ticker (META, NVDA) im Test-Split, damit
    # „je Ticker" nicht nur eine einzelne Gruppe prüft.
    assert split["series_count"] >= 2
    ticker = split["by_ticker"][methode]
    assert {"META", "NVDA"} <= set(ticker), ticker
    for key, agg in ticker.items():
        assert agg["be_armed_count"] > 0, key
        assert agg["be_stop_count"] > 0, key
        assert agg["lev_gated"] == 0, key
        assert agg["lev_blocked"] == 0, key
    # Keine Fehlzuordnung auf die erste Gruppe: die Gruppenzähler summieren
    # exakt auf den Gesamtwert.
    assert (sum(a["be_armed_count"] for a in ticker.values())
            == gesamt[methode]["be_armed_count"])
    assert (sum(a["be_stop_count"] for a in ticker.values())
            == gesamt[methode]["be_stop_count"])

    timeframe = split["by_timeframe"][methode]
    assert "1Hour" in timeframe, timeframe
    assert (sum(a["be_armed_count"] for a in timeframe.values())
            == gesamt[methode]["be_armed_count"])
    assert (sum(a["be_stop_count"] for a in timeframe.values())
            == gesamt[methode]["be_stop_count"])

    # Auch die Methoden ohne Treffer führen die Felder neutral.
    for method, a in gesamt.items():
        assert "be_armed_count" in a and "be_stop_count" in a, method
        assert a["lev_gated"] == 0 and a["lev_blocked"] == 0, method


def test_a24_t18_v8b_eval_be_stop_column(monkeypatch, tmp_path):
    """A24.T18: Die ``beStop``-Spalte erscheint bei V8B-Treffern mit Zähler."""
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8B_CONFIG),
                                out_name="v8b_stop")
    gesamt = report["splits"]["test"]["aggregate"]
    methode = _v8b_methode_mit_treffern(gesamt)

    tabelle = eval_rl.format_ko_exit_table("test", gesamt)
    assert "beStop" in tabelle
    kopf = [ln for ln in tabelle.splitlines() if ln.strip().startswith("method")][0]
    spalten = kopf.split()
    assert len(spalten) == 11
    idx = spalten.index("beStop")
    zeile = [ln for ln in tabelle.splitlines() if ln.startswith(methode)][0]
    assert int(zeile.split()[idx]) == gesamt[methode]["be_stop_count"]

    bericht = (out_dir / "eval_report.md").read_text()
    assert "beStop" in bericht

    # Ohne Treffer bleibt die Spalte weg (Legacy-Spalten unverändert).
    ohne = eval_rl.format_ko_exit_table("test", {"rl_agent": _agg()})
    assert "beStop" not in ohne


def test_a24_t20_v7_run_ohne_v8b_block(monkeypatch, tmp_path):
    """Gegenprobe zu T16: ein V7-Lauf (``variant=v7b``) bleibt ohne V8B-Block.

    ``be_trail`` allein darf nicht als V8B gelten: Log und Report zeigen
    ausschließlich die V7-Schwellen (0.40/25/1.5) und keine V8B-Zeile.
    """
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
                                out_name="v7b_gegenprobe")

    assert report["be_trigger_progress"] == pytest.approx(0.4)
    assert report["be_fee_cover_usd"] == pytest.approx(25.0)
    assert report["trail_atr"] == pytest.approx(1.5)

    log_text = (out_dir / "eval_run.log").read_text()
    assert "V8B" not in log_text
    assert "trigger=0.40" in log_text

    bericht = (out_dir / "eval_report.md").read_text()
    assert "V8B" not in bericht
    assert "V7 Gate/BE" in bericht
    assert "Trigger 0.40" in bericht
    assert "Fee-Cover $25" in bericht
    assert "Trail 1.50 ATR" in bericht


def test_a24_t19_v8b_eval_overwrite_guard(monkeypatch, tmp_path):
    """A24.T19: vorhandene Eval-Artefakte brechen ohne Flag mit ``FileExistsError`` ab.

    ``checkpoint.pt`` im Run-Verzeichnis ist Eingabe der Eval und bleibt
    unberührt; der Guard schützt die Eval-Ausgaben (``eval_metrics.json`` etc.),
    die ein zweiter Lauf sonst überschreiben würde.
    """
    _report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8B_CONFIG),
                                 out_name="v8b_guard")
    metrics = out_dir / "eval_metrics.json"
    assert metrics.is_file()
    vorher = metrics.read_bytes()
    log_datei = out_dir / "eval_run.log"
    assert log_datei.is_file()
    log_vorher = log_datei.read_bytes()

    with pytest.raises(FileExistsError) as fehler:
        _run_eval(monkeypatch, tmp_path, dict(V8B_CONFIG), out_name="v8b_guard")
    meldung = str(fehler.value)
    assert "eval_metrics.json" in meldung
    assert "eval_run.log" in meldung
    assert "nicht überschrieben" in meldung
    assert "allow-run-overwrite" in meldung
    assert metrics.read_bytes() == vorher
    # Der Guard greift vor dem Öffnen/Truncaten des Logs.
    assert log_datei.read_bytes() == log_vorher

    # Explizites Überschreiben: CLI-Flag und Helfer erlauben den zweiten Lauf.
    monkeypatch.setattr(sys, "argv", ["eval_rl.py", "--allow-run-overwrite"])
    assert eval_rl.parse_args().allow_run_overwrite is True
    assert eval_rl.ensure_eval_dir(str(out_dir), allow_overwrite=True) == str(out_dir)

    # Der Checkpoint der Eval-Eingabe bleibt byte-gleich.
    checkpoint = tmp_path / "runs" / "v7_run_1h" / "checkpoint.pt"
    assert checkpoint.read_bytes() == b"checkpoint"


# ---------------------------------------------------------------------------
# A25.T16–T19 — V8C: Kombination V8A-Gate + V8B-BE/Trail im Eval
# ---------------------------------------------------------------------------
V8C_CONFIG = {
    "variant": "v8c",
    "mid_mode": "v6",
    "trade_fee": 10.0,
    "position_size": 200.0,
    "initial_cash": 10_000.0,
    "cert_leverages": [22.0, 30.0, 60.0, 80.0],
    "size_fractions": [1.0, 0.5],
    "lev_gate": True,
    "gate_high_lev": 80.0,
    "gate_min_ko_atr": 1.0,
    "gate_max_atr_pct": 0.8,
    "gate_max_dist_atr": 3.0,
    "gate_fallback_certs": ["60.0", "30.0"],
    "gate_max_mr_ratio": 2.0,
    "gate_block_mr_ratio": 2.67,
    "risk_cycle": True,
    "be_trail": True,
    "be_trigger_progress": 0.65,
    "be_fee_cover_usd": 15.0,
    "trail_atr": 1.5,
}

# 80x -> 60x (MR-Ratio im Downgrade-Bereich); der Kurs läuft über 65 % des
# Wegs zur V6-Mitte, der Trail-Stopp wird bei 60x getroffen.
V8C_GATE_LEVELS = {60: 102.0, 61: 102.8, 62: 102.8}
V8C_GATE_LOWS = {62: 100.4, 63: 100.2, 64: 100.0}


def _v8c_gated_be_stop_episode() -> KOTradingEnv:
    """Gegateter Trade (80x -> 60x), der nach spätem Arming am BE-Stopp endet."""
    env = _v8c_env(levels=V8C_GATE_LEVELS, lows=V8C_GATE_LOWS,
                   gate_min_ko_atr=0.0, gate_max_atr_pct=1.0,
                   gate_max_dist_atr=99.0)
    _v8c_enter(env)
    for i in (60, 61, 62):
        env.idx = i
        env.step(0)
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert env.be_stop_count == 1
    assert env.trade_log[-1]["exit_reason"] == "be_stop"
    return env


def _v8c_blocked_episode() -> KOTradingEnv:
    """80x wird durch die V8C-Blockschwelle abgewiesen (kein Trade)."""
    env = _v8c_env(mid_frac=V8C_BLOCK_MID)
    _v8c_enter(env)
    assert env.lev_blocked == 1 and env.lev_gated == 0
    assert env.trade_log == []
    return env


def _v8c_gated_close_episode() -> KOTradingEnv:
    """80x -> 60x herabgestuft, vor dem BE-Arming regulär geschlossen."""
    env = _v8c_env(levels={60: 102.0}, gate_min_ko_atr=0.0,
                   gate_max_atr_pct=1.0, gate_max_dist_atr=99.0)
    _v8c_enter(env)
    assert env.lev_gated == 1 and env.lev_blocked == 0
    env.idx = 60
    env.step(1)
    assert env.trade_log and env.trade_log[-1]["exit_reason"] == "close"
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    return env


def _retag(env: KOTradingEnv, ticker: str,
           timeframe: str = "1Hour") -> KOTradingEnv:
    """Setzt nur die Gruppierungsschlüssel; Geometrie und Zähler bleiben gleich."""
    env.series = replace(env.series, ticker=ticker, timeframe=timeframe)
    return env


def test_a25_t16_v8c_eval_loads_thresholds(monkeypatch, tmp_path):
    """A25.T16: Eval lädt alle V8C-Schwellen und weist sie in Log/Report aus."""
    captured = []
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8C_CONFIG),
                                out_name="v8c", captured=captured)

    assert captured, "keine Umgebung konstruiert"
    for kwargs in captured:
        assert kwargs["lev_gate"] is True
        assert kwargs["be_trail"] is True
        assert kwargs["risk_cycle"] is True
        assert kwargs["gate_max_mr_ratio"] == pytest.approx(2.0)
        assert kwargs["gate_block_mr_ratio"] == pytest.approx(2.67)
        assert kwargs["gate_min_ko_atr"] == pytest.approx(1.0)
        assert kwargs["gate_max_atr_pct"] == pytest.approx(0.8)
        assert kwargs["gate_max_dist_atr"] == pytest.approx(3.0)
        assert kwargs["gate_fallback_certs"] == (60.0, 30.0)
        assert kwargs["be_trigger_progress"] == pytest.approx(0.65)
        assert kwargs["be_fee_cover_usd"] == pytest.approx(15.0)
        assert kwargs["trail_atr"] == pytest.approx(1.5)

    assert report["gate_max_mr_ratio"] == pytest.approx(2.0)
    assert report["gate_block_mr_ratio"] == pytest.approx(2.67)
    assert report["gate_min_ko_atr"] == pytest.approx(1.0)
    assert report["gate_max_atr_pct"] == pytest.approx(0.8)
    assert report["gate_max_dist_atr"] == pytest.approx(3.0)
    assert report["risk_cycle"] is True
    assert report["be_trigger_progress"] == pytest.approx(0.65)
    assert report["be_fee_cover_usd"] == pytest.approx(15.0)
    assert report["trail_atr"] == pytest.approx(1.5)

    log_text = (out_dir / "eval_run.log").read_text()
    assert "V8C:" in log_text
    assert "mr_ratio=2.00/2.67" in log_text
    assert "gate=1.00/0.80/3.00" in log_text
    assert "risk_cycle=True" in log_text
    assert "trigger=0.65" in log_text
    assert "cover=$15" in log_text
    assert "trail_atr=1.50" in log_text
    # V8C ist nicht V8B: kein zweiter, irreführender Variantenblock.
    assert "V8B:" not in log_text

    bericht = (out_dir / "eval_report.md").read_text()
    assert "V8C Kombination Gate+BE/Trail" in bericht
    assert "MR-Gate 2.00/block 2.67" in bericht
    assert "KO/ATR 1.00" in bericht
    assert "ATR-Perzentil 0.80" in bericht
    assert "|dist80|/ATR 3.00" in bericht
    assert "risk_cycle True" in bericht
    assert "trigger 0.65" in bericht
    assert "fee-cover $15" in bericht
    assert "trail 1.50 ATR" in bericht
    assert "V8B" not in bericht

    # Gegenprobe: ein V7-Lauf bleibt ohne V8C-Block.
    _v7, v7_dir = _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
                            out_name="v7_ohne_v8c")
    assert "V8C" not in (v7_dir / "eval_report.md").read_text()
    assert "V8C:" not in (v7_dir / "eval_run.log").read_text()


def test_a25_t17_v8c_eval_combined_counters():
    """A25.T17: Gate-/BE-Zähler je Ticker/Timeframe, Summen == Gesamtzeile."""
    results = [
        eval_rl.ko_env_result(_retag(_v8c_gated_be_stop_episode(), "META")),
        eval_rl.ko_env_result(_retag(_v8c_blocked_episode(), "NVDA", "15Min")),
        eval_rl.ko_env_result(_retag(_v8c_gated_close_episode(), "AAPL")),
    ]
    agg = eval_rl.ko_aggregate(results)

    assert agg["trade_count"] == 2              # Blockierter Einstieg handelt nicht.
    assert agg["lev_gated"] == 2
    assert agg["lev_blocked"] == 1
    assert agg["be_armed_count"] == 1
    assert agg["be_stop_count"] == 1
    assert agg["lev_gated_rate"] == pytest.approx(1.0)
    assert agg["be_stop_rate"] == pytest.approx(0.5)

    felder = ("lev_gated", "lev_blocked", "be_armed_count", "be_stop_count")
    by_tk = eval_rl.ko_aggregate_by_ticker(results)
    assert set(by_tk) == {"META", "NVDA", "AAPL"}
    erwartet_tk = {
        "META": {"trade_count": 1, "lev_gated": 1, "lev_blocked": 0,
                 "be_armed_count": 1, "be_stop_count": 1},
        "NVDA": {"trade_count": 0, "lev_gated": 0, "lev_blocked": 1,
                 "be_armed_count": 0, "be_stop_count": 0},
        "AAPL": {"trade_count": 1, "lev_gated": 1, "lev_blocked": 0,
                 "be_armed_count": 0, "be_stop_count": 0},
    }
    for tk, soll in erwartet_tk.items():
        for feld, wert in soll.items():
            assert by_tk[tk][feld] == wert, (tk, feld)
    # Keine Gruppe ist deckungsgleich mit der Gesamtzeile (nicht trivial).
    for tk in by_tk:
        assert any(by_tk[tk][feld] != agg[feld] for feld in felder), tk
    for feld in felder:
        assert sum(by_tk[tk][feld] for tk in by_tk) == agg[feld], feld

    by_tf = eval_rl.ko_aggregate_by_timeframe(results)
    assert set(by_tf) == {"1Hour", "15Min"}
    erwartet_tf = {
        "1Hour": {"trade_count": 2, "lev_gated": 2, "lev_blocked": 0,
                  "be_armed_count": 1, "be_stop_count": 1},
        "15Min": {"trade_count": 0, "lev_gated": 0, "lev_blocked": 1,
                  "be_armed_count": 0, "be_stop_count": 0},
    }
    for tf, soll in erwartet_tf.items():
        for feld, wert in soll.items():
            assert by_tf[tf][feld] == wert, (tf, feld)
    for feld in felder:
        assert sum(by_tf[tf][feld] for tf in by_tf) == agg[feld], feld


def test_a25_t18_v8c_eval_risk_cycle(monkeypatch, tmp_path):
    """A25.T18: V8A-Risiko-/Zyklus-Diagnose erscheint in Aggregat, Log und Report."""
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8C_CONFIG),
                                out_name="v8c_risk")

    assert report["risk_cycle"] is True
    gesamt = report["splits"]["test"]["aggregate"]
    for method, a in gesamt.items():
        for feld in ("consec_loss_streak", "consec_ko_streak", "bars_since_peak",
                     "max_loss_streak", "max_ko_streak", "max_bars_since_peak",
                     "current_drawdown", "closed_trade_count", "open_at_end_count"):
            assert feld in a, (method, feld)

    log_text = (out_dir / "eval_run.log").read_text()
    assert "V8A Risiko/Zyklus (KO)" in log_text
    bericht = (out_dir / "eval_report.md").read_text()
    assert "V8A Risiko-/Zyklus-Diagnose" in bericht
    assert "V8A Risiko/Zyklus (KO)" in bericht
    assert "lossStreak" in bericht and "barsPeak" in bericht

    # Ohne V8A-Flag bleibt die Diagnose aus (Abgrenzung, keine Tautologie).
    ohne, ohne_dir = _run_eval(monkeypatch, tmp_path,
                               {**V8C_CONFIG, "risk_cycle": False},
                               out_name="v8c_ohne_risk")
    assert ohne["risk_cycle"] is False
    assert "V8A Risiko/Zyklus" not in (ohne_dir / "eval_report.md").read_text()


def test_a25_t19_v8c_report_be_stop_column(monkeypatch, tmp_path):
    """A25.T19: Die ``beStop``-Spalte erscheint bei V8C-Treffern mit Zähler."""
    # Deterministischer Treffer: gegateter Trade endet am 60x-BE-Stopp.
    res = eval_rl.ko_env_result(_v8c_gated_be_stop_episode())
    agg = eval_rl.ko_aggregate([res])
    tabelle = eval_rl.format_ko_exit_table("test", {"rl_agent": agg})

    assert "beStop" in tabelle
    kopf = [ln for ln in tabelle.splitlines() if ln.strip().startswith("method")][0]
    spalten = kopf.split()
    # Spalten per Name prüfen (keine feste Anzahl: ``openAtEnd`` darf dazukommen).
    assert spalten[0] == "method"
    assert spalten.count("beStop") == 1
    assert {"close", "KO", "beStop", "holdTarget"} <= set(spalten)
    idx = spalten.index("beStop")
    zeile = [ln for ln in tabelle.splitlines() if ln.startswith("rl_agent")][0]
    werte = zeile.split()
    assert len(werte) == len(spalten)
    assert int(werte[idx]) == agg["be_stop_count"] == 1

    ohne = eval_rl.format_ko_exit_table("test", {"rl_agent": _agg()})
    assert "beStop" not in ohne

    # Auch der geschriebene V8C-Report führt die Spalte, sobald eine Methode trifft.
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V8C_CONFIG),
                                out_name="v8c_stop")
    gesamt = report["splits"]["test"]["aggregate"]
    treffer = [a for a in gesamt.values() if a.get("be_stop_count", 0) > 0]
    assert treffer, f"kein BE-Treffer im V8C-Report: {list(gesamt)}"
    bericht = (out_dir / "eval_report.md").read_text()
    assert "beStop" in bericht


# ---------------------------------------------------------------------------
# A26.T16–T19 — V9: Einstiegs-/Kostenfilter im Eval
# ---------------------------------------------------------------------------
V9_CONFIG = {
    "variant": "v9",
    "mid_mode": "v6",
    "trade_fee": 10.0,
    "position_size": 200.0,
    "initial_cash": 10_000.0,
    "cert_leverages": [22.0, 30.0, 60.0, 80.0],
    "size_fractions": [1.0, 0.5],
    "lev_gate": False,
    "be_trail": False,
    "v9_filter": True,
    "v9_block_mr_ratio": 2.67,
    "v9_min_ko_atr": 1.0,
    "v9_min_expected_net_usd": 20.0,
    "v9_max_trades_per_episode": 0,
}

V9_EVAL_COUNTERS = (
    "v9_entries_allowed",
    "v9_mr_blocked",
    "v9_ko_blocked",
    "v9_fee_blocked",
    "v9_cap_blocked",
    "v9_entries_taken",
    "v9_blocked_total",
)


def _v9_blocked_episode(ticker="NVDA", timeframe="15Min") -> KOTradingEnv:
    """V9-Block-Szenario: MR 2.86 >= 2.67 blockiert den Einstieg."""
    env = _v9_env(mid_frac=0.05, v9_filter=True)
    _v9_enter(env, cert_idx=3, size_idx=0)
    assert env.v9_mr_blocked == 1
    assert env.v9_entries_allowed == 0
    assert env.v9_blocked_total == 1
    assert env.trade_log == []
    env.series = replace(env.series, ticker=ticker, timeframe=timeframe)
    return env


def _v9_allowed_closed_episode(ticker="META",
                               timeframe="1Hour") -> KOTradingEnv:
    """V9-Allow-Szenario: ein Einstieg, regulär geschlossen."""
    env = _v9_env(mid_frac=0.03, v9_filter=True, episode_len=61)
    _v9_enter(env, cert_idx=3, size_idx=0)
    env.step(1)
    assert len(env.trade_log) == 1
    assert env.trade_log[-1]["exit_reason"] == "close"
    assert env.closed_trade_count == 1 and env.open_at_end_count == 0
    env.series = replace(env.series, ticker=ticker, timeframe=timeframe)
    return env


def _v9_closed_open_episode(ticker="AAPL",
                            timeframe="1Hour") -> KOTradingEnv:
    """V9-Szenario mit geschlossenem und am EOD offenem Trade."""
    env = _v9_env(mid_frac=0.03, v9_filter=True, episode_len=61)
    _v9_enter(env, idx=54, cert_idx=3, size_idx=0)
    env.step(1)
    _v9_enter(env, idx=58, cert_idx=3, size_idx=0)
    done = False
    while not done:
        _obs, _reward, done, _trunc, _info = env.step(0)
    assert [t["exit_reason"] for t in env.trade_log] == ["close", "eod"]
    assert env.closed_trade_count == 1 and env.open_at_end_count == 1
    env.series = replace(env.series, ticker=ticker, timeframe=timeframe)
    return env


def test_v9_t16_eval_loads_thresholds(monkeypatch, tmp_path):
    """V9.T16: Eval lädt V9-Schwellen in Env-Kwargs, Log und Report."""
    captured = []
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                                out_name="v9", captured=captured)

    assert captured, "keine Umgebung konstruiert"
    for kwargs in captured:
        assert kwargs["v9_filter"] is True
        assert kwargs["v9_block_mr_ratio"] == pytest.approx(2.67)
        assert kwargs["v9_min_ko_atr"] == pytest.approx(1.0)
        assert kwargs["v9_min_expected_net_usd"] == pytest.approx(20.0)
        assert kwargs["v9_max_trades_per_episode"] == 0

    assert report["v9_filter"] is True
    assert report["v9_block_mr_ratio"] == pytest.approx(2.67)
    assert report["v9_min_ko_atr"] == pytest.approx(1.0)
    assert report["v9_min_expected_net_usd"] == pytest.approx(20.0)
    assert report["v9_max_trades_per_episode"] == 0

    log_text = (out_dir / "eval_run.log").read_text()
    assert "V9:" in log_text
    assert "filter=True" in log_text
    assert "2.67" in log_text and "1.00" in log_text
    assert "20" in log_text and "max_trades_per_episode=0" in log_text
    assert "V8B" not in log_text and "V8C" not in log_text

    bericht = (out_dir / "eval_report.md").read_text()
    assert "V9" in bericht
    assert "2.67" in bericht and "1.00" in bericht and "20" in bericht
    assert "max_trades_per_episode=0" in bericht
    assert "V8B" not in bericht and "V8C" not in bericht

    # Legacy-Checkpoint: V9 bleibt aus, keine V9-Zeile/-Block im Report.
    legacy_cap = []
    _run_eval(monkeypatch, tmp_path, {"mid_mode": "v6"},
              out_name="v9_legacy", captured=legacy_cap)
    assert legacy_cap
    for kwargs in legacy_cap:
        assert kwargs["v9_filter"] is False
        assert kwargs["v9_block_mr_ratio"] == pytest.approx(2.67)
        assert kwargs["v9_min_ko_atr"] == pytest.approx(0.0)
        assert kwargs["v9_min_expected_net_usd"] == pytest.approx(0.0)
        assert kwargs["v9_max_trades_per_episode"] == 0
    assert "V9" not in (tmp_path / "v9_legacy" / "eval_report.md").read_text()
    assert "V9:" not in (tmp_path / "v9_legacy" / "eval_run.log").read_text()

    # V7-Lauf bleibt ohne V9-Filter (variant != v9).
    v7_cap = []
    _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
              out_name="v9_v7_probe", captured=v7_cap)
    assert v7_cap
    for kwargs in v7_cap:
        assert kwargs["v9_filter"] is False


def test_v9_t17_eval_counters(monkeypatch, tmp_path):
    """V9.T17: Zähler in Ergebnissen/Aggregaten/JSON/CSV, Summen konsistent."""
    res_block = eval_rl.ko_env_result(_v9_blocked_episode())
    res_ok = eval_rl.ko_env_result(_v9_allowed_closed_episode())
    res_open = eval_rl.ko_env_result(_v9_closed_open_episode())

    for res in (res_block, res_ok, res_open):
        for feld in V9_EVAL_COUNTERS + ("closed_trade_count", "open_at_end_count"):
            assert feld in res, feld
        assert res["closed_trade_count"] + res["open_at_end_count"] == \
            res["trade_count"]

    # Block-Szenario: kein Einstieg erlaubt, alle Versuche blockiert.
    assert res_block["v9_mr_blocked"] > 0
    assert res_block["v9_entries_allowed"] == 0
    assert res_block["v9_entries_taken"] == 0
    assert res_block["v9_blocked_total"] == res_block["v9_attempts"] == 1
    assert res_block["attempts"] == res_block["v9_blocked_total"]

    results = [res_block, res_ok, res_open]
    agg = eval_rl.ko_aggregate(results)
    assert agg["closed_trade_count"] + agg["open_at_end_count"] == \
        agg["trade_count"]
    for feld in V9_EVAL_COUNTERS + ("closed_trade_count", "open_at_end_count"):
        assert agg[feld] == sum(r[feld] for r in results), feld

    by_tk = eval_rl.ko_aggregate_by_ticker(results)
    assert set(by_tk) == {"NVDA", "META", "AAPL"}
    by_tf = eval_rl.ko_aggregate_by_timeframe(results)
    assert set(by_tf) == {"15Min", "1Hour"}
    for gruppen in (by_tk, by_tf):
        for feld in V9_EVAL_COUNTERS + ("closed_trade_count",
                                        "open_at_end_count"):
            assert sum(a[feld] for a in gruppen.values()) == agg[feld], feld
        for a in gruppen.values():
            assert a["closed_trade_count"] + a["open_at_end_count"] == \
                a["trade_count"]

    # Eval-Lauf: JSON und CSV führen die V9-Zähler.
    m_ok = eval_rl.ko_env_result(_v9_allowed_closed_episode("META", "1Hour"))
    m_block = eval_rl.ko_env_result(_v9_blocked_episode("NVDA", "1Hour"))
    pro_ticker = {"META": m_ok, "NVDA": m_block}

    def _fake_run(env, _policy):
        return pro_ticker[env.series_pool[0][0].ticker]

    monkeypatch.setattr(eval_rl, "run_ko_episode", _fake_run)
    report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                                out_name="v9_counters")
    gesamt = report["splits"]["test"]["aggregate"]["rl_agent"]
    assert gesamt["v9_mr_blocked"] == 1
    assert gesamt["v9_entries_allowed"] == 1
    assert gesamt["v9_blocked_total"] == 1
    assert gesamt["v9_attempts"] == 2
    assert gesamt["closed_trade_count"] + gesamt["open_at_end_count"] == \
        gesamt["trade_count"]
    for feld in V9_EVAL_COUNTERS + ("closed_trade_count", "open_at_end_count"):
        assert feld in gesamt, feld

    g_by_tk = report["splits"]["test"]["by_ticker"]["rl_agent"]
    assert {"META", "NVDA"} <= set(g_by_tk)
    for feld in V9_EVAL_COUNTERS + ("closed_trade_count", "open_at_end_count"):
        assert sum(a[feld] for a in g_by_tk.values()) == gesamt[feld], feld

    for name in ("by_ticker_test.csv", "by_timeframe_test.csv"):
        with open(out_dir / name, newline="") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            rows = list(reader)
        for spalte in V9_EVAL_COUNTERS + ("closed_trade_count",
                                          "open_at_end_count"):
            assert spalte in header, (name, spalte)
        for feld in V9_EVAL_COUNTERS + ("closed_trade_count",
                                        "open_at_end_count"):
            summe = sum(int(float(r[feld])) for r in rows
                        if r["method"] == "rl_agent")
            assert summe == gesamt[feld], (name, feld)

    with open(out_dir / "by_ticker_test.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["method"] == "rl_agent"]
    werte = {r["ticker"]: int(float(r["v9_mr_blocked"])) for r in rows}
    assert werte["NVDA"] == 1 and werte["META"] == 0


def test_v9_t18_eval_report_block(monkeypatch, tmp_path):
    """V9.T18: V9-Report enthält Schwellen/Zähler; V7-Report enthält kein V9."""
    _report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                                 out_name="v9_report")
    bericht = (out_dir / "eval_report.md").read_text()
    assert "V9 Einstiegs-/Kostenfilter" in bericht
    for token in ("2.67", "1.00", "20", "v9_mr_blocked",
                  "v9_entries_allowed", "v9_blocked_total",
                  "v9_entries_taken", "v9_attempts"):
        assert token in bericht, token

    block = eval_rl.v9_report_block("test", True, {
        "v9_filter": True,
        "v9_block_mr_ratio": 2.67,
        "v9_min_ko_atr": 1.0,
        "v9_min_expected_net_usd": 20.0,
        "v9_max_trades_per_episode": 0,
        "aggs": {"rl_agent": {
            "v9_entries_allowed": 0,
            "v9_mr_blocked": 2,
            "v9_ko_blocked": 0,
            "v9_fee_blocked": 0,
            "v9_cap_blocked": 0,
            "v9_entries_taken": 0,
            "v9_blocked_total": 2,
            "v9_attempts": 2,
        }},
    })
    text = "\n".join(block)
    assert "2.67" in text and "1.00" in text and "20.00" in text
    assert "v9_mr_blocked" in text and "v9_blocked_total" in text
    assert "rl_agent" in text
    assert eval_rl.v9_report_block("test", False, {
        "v9_filter": True, "v9_block_mr_ratio": 2.67}) == []

    _v7, v7_dir = _run_eval(monkeypatch, tmp_path, dict(V7_CONFIG),
                            out_name="v9_report_v7")
    v7_text = (v7_dir / "eval_report.md").read_text()
    assert "V9" not in v7_text
    assert "V9" not in (v7_dir / "eval_run.log").read_text()


def test_v9_t19_eval_overwrite_guard(monkeypatch, tmp_path):
    """V9.T19: zweiter Lauf ohne Flag → FileExistsError, Bytes unverändert."""
    _report, out_dir = _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                                 out_name="v9_guard")
    dateien = {name: (out_dir / name)
               for name in ("eval_metrics.json", "eval_report.md",
                            "eval_run.log")}
    vorher = {name: p.read_bytes() for name, p in dateien.items()}
    assert all(p.is_file() for p in dateien.values())

    with pytest.raises(FileExistsError) as fehler:
        _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                  out_name="v9_guard")
    meldung = str(fehler.value)
    assert "eval_metrics.json" in meldung
    assert "eval_run.log" in meldung
    assert "nicht überschrieben" in meldung
    assert "allow-run-overwrite" in meldung
    for name, p in dateien.items():
        assert p.read_bytes() == vorher[name], name

    # Explizites Flag erlaubt den zweiten Lauf.
    _report2, _out2 = _run_eval(monkeypatch, tmp_path, dict(V9_CONFIG),
                                out_name="v9_guard",
                                extra_args=["--allow-run-overwrite"])
    assert all(p.is_file() for p in dateien.values())
    assert json.loads(dateien["eval_metrics.json"].read_text())["v9_filter"]

