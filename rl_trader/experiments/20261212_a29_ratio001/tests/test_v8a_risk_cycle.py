"""A23.T1–A23.T22: V8A-Gate, Risiko-/Zyklus-Diagnose und Wiring.

Die Tests nutzen die deterministischen Synthetic-Serien und Golden-Geometrien
aus den bestehenden Env-, Train- und Eval-Tests. Diese Testmodul-Imports bleiben
bestehen, damit keine gemeinsamen Testdateien für einen Helper-Umzug geändert
werden müssen. Das neutrale/Legacy-Layout bleibt bei ``obs_dim=60``;
``mid_mode="v6"`` hat zusätzlich acht Mid-Obs und damit ``obs_dim=68``. Die
Risikodiagnose erweitert das Layout nicht.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace

import numpy as np
import pytest
import torch

import eval_rl
import train_rl
from env import KOTradingEnv
from helpers import make_series
from test_env_baseline import (
    EPISODE_EQUITY,
    EPISODE_FEES,
    EPISODE_NET_PNL,
    EPISODE_SIGNATUR,
    EPISODE_TRADES,
)
from test_env_v7 import ENTRY_IDX, _be_series, _env
from test_eval_v7 import V7_CONFIG, _agg as _eval_agg, _run_eval
from test_train_rl_v7 import _run_main, _smoke_argv

RISK_COUNTERS = (
    "consec_loss_streak",
    "consec_ko_streak",
    "bars_since_peak",
    "max_loss_streak",
    "max_ko_streak",
    "max_bars_since_peak",
    "current_drawdown",
)
SNAPSHOT_TYPES = {
    "loss_streak_before": int,
    "ko_streak_before": int,
    "bars_since_peak_at_entry": int,
    "drawdown_at_entry": float,
}
V8A_CONFIG = {
    **V7_CONFIG,
    "variant": "v8a",
    "gate_max_mr_ratio": 2.0,
    "gate_block_mr_ratio": 2.67,
    "be_trail": False,
    "risk_cycle": True,
}
LEGACY_EXIT_COLUMNS = (
    "method", "close", "eod", "KO", "smaX", "meanRev", "maxHold",
    "holdClose", "holdKO", "holdTarget",
)
RISK_REPORT_FIELDS = {
    "lossStreak": "consec_loss_streak",
    "koStreak": "consec_ko_streak",
    "barsPeak": "bars_since_peak",
    "maxLoss": "max_loss_streak",
    "maxKO": "max_ko_streak",
    "maxBars": "max_bars_since_peak",
    "closed": "closed_trade_count",
    "openEnd": "open_at_end_count",
}


def _structured_values(text: str, keys) -> dict:
    """Liest key=value/key: value/key value ohne feste Prosaformatierung."""
    wert = r"(?:True|False|[-+]?(?:\d+(?:\.\d*)?|\.\d+))"
    gefunden = {}
    for key in keys:
        muster = [
            rf"\b{re.escape(key)}\b\s*(?:=|:)\s*`?({wert})`?",
            rf"\b{re.escape(key)}\b\s+`?({wert})`?",
        ]
        treffer = []
        for pattern in muster:
            treffer.extend(re.findall(pattern, text, flags=re.IGNORECASE))
        gefunden[key] = treffer
    return gefunden


def _has_structured_value(text: str, key: str, expected) -> bool:
    for raw in _structured_values(text, (key,))[key]:
        if isinstance(expected, bool):
            if raw.lower() == str(expected).lower():
                return True
        elif float(raw) == pytest.approx(expected):
            return True
    return False


def _has_v8a_marker(text: str) -> bool:
    """V8A muss im Inhalt auftauchen, nicht bloß als Ausgabepfad."""
    return any(
        "Artifacts written to" not in line
        and re.search(r"\bv8a\b", line, flags=re.IGNORECASE)
        for line in text.splitlines()
    )


def _table_row(text: str, header_marker: str, row_name: str) -> dict:
    """Liest eine Zeile der durch ``header_marker`` identifizierten Tabelle."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if header_marker not in line or not line.strip().startswith("method"):
            continue
        header = line.split()
        for candidate in lines[index + 1:]:
            stripped = candidate.strip()
            if not stripped or stripped.startswith("```"):
                break
            parts = candidate.split()
            if parts and parts[0] == row_name:
                return dict(zip(header, parts))
    raise AssertionError(f"Zeile {row_name!r} mit Spalte {header_marker!r} fehlt")


def _labeled_result(env: KOTradingEnv, ticker: str, timeframe: str) -> dict:
    """Reales Env-Ergebnis mit unabhängiger Ticker-/Timeframe-Zuordnung."""
    env.series = replace(env.series, ticker=ticker, timeframe=timeframe)
    return eval_rl.ko_env_result(env)


def _pool():
    series = make_series(profiles=("ml4t",))
    return [(series, 0, len(series) - 1)]


def _risk_env(series=None, *, risk_cycle=True, **kwargs) -> KOTradingEnv:
    """Deterministische V6-Env mit optional vorgegebener Golden-Geometrie."""
    series = _be_series() if series is None else series
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    env = KOTradingEnv(
        series_pool=[(series, 0, len(series) - 1)],
        profiles=("ml4t",),
        mid_mode="v6",
        risk_cycle=risk_cycle,
        **kwargs,
    )
    env.reset(seed=0)
    return env


def _enter_long(env: KOTradingEnv, idx: int, cert_idx: int = 0):
    """Long-Einstieg zum Close von ``idx``; gibt das Step-Ergebnis zurück."""
    env.idx = idx
    return env.step(env.action_for_direction(1, cert_idx=cert_idx, size_idx=0))


def _two_ko_env(series=None, *, risk_cycle=True) -> KOTradingEnv:
    """Zwei echte 22x-KO-Abschlüsse auf den Bars 55 und 56."""
    series = _be_series(lows={55: 90.0, 56: 90.0}) if series is None else series
    env = _risk_env(series, risk_cycle=risk_cycle)
    for _ in range(54):
        env.step(0)
    _enter_long(env, 54)
    _enter_long(env, 55)
    assert [t["exit_reason"] for t in env.trade_log] == ["knockout", "knockout"]
    return env


def _closed_and_eod_env() -> KOTradingEnv:
    """Ein manueller Close und ein am Episodenende erzwungener EOD-Abschluss."""
    env = _risk_env(episode_len=61)
    _enter_long(env, 54)
    env.step(1)
    _enter_long(env, 58)
    done = False
    info = None
    while not done:
        _obs, _reward, done, _truncated, info = env.step(0)
    assert [t["exit_reason"] for t in env.trade_log] == ["close", "eod"]
    return env, info


def _future_variant(series, after_idx: int):
    """Verändert nur Bars > ``after_idx`` inklusive Mid- und Marktfeatures."""
    future = np.arange(len(series)) > after_idx
    close = np.where(future, series.close * 2.5 + 7.0, series.close)
    market = series.market.copy()
    market[future] = np.array(
        [9.0, -9.0, 9.0, 9.0, 9.0, -9.0, 9.0], dtype=np.float32
    )
    return replace(
        series,
        close=close,
        high=np.where(future, series.high * 3.0 + 10.0, series.high),
        low=np.where(future, series.low * 0.2, series.low),
        mid=np.where(future, series.mid * 1.7 + 5.0, series.mid),
        mid_long=np.where(future, close * 1.01, series.mid_long),
        mid_short=np.where(future, close * 0.99, series.mid_short),
        sma38=np.where(future, series.sma38 * 1.4, series.sma38),
        sma80=np.where(future, series.sma80 * 0.6, series.sma80),
        sma_cross=np.where(future, 1, series.sma_cross).astype(np.int8),
        market=market,
    )


def _trade_signature(trades) -> str:
    """P0-Signatur über die von A23 unverändert zu haltenden Trade-Felder."""
    rows = []
    for trade in trades:
        rows.append("|".join([
            str(trade["entry_idx"]),
            str(trade["exit_idx"]),
            str(trade["direction"]),
            str(trade["cert_idx"]),
            str(trade["size_idx"]),
            trade["exit_reason"],
            f'{trade["net_pnl_usd"]:.6f}',
            f'{trade["gross_pnl_usd"]:.6f}',
            f'{trade["entry_price"]:.6f}',
            f'{trade["exit_price"]:.6f}',
        ]))
    return hashlib.sha1("\n".join(rows).encode("utf-8")).hexdigest()


def _seeded_episode(risk_cycle: bool):
    """P0-Episode mit optionaler Diagnose samt Obs-/Reward-Trace."""
    env = KOTradingEnv(
        series_pool=_pool(),
        profiles=("ml4t",),
        episode_len=200,
        random_start=False,
        seed=0,
        risk_cycle=risk_cycle,
    )
    obs, _ = env.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    trace = []
    while not done:
        action = int(rng.integers(env.n_actions))
        obs, reward, done, _truncated, _info = env.step(action)
        trace.append((obs.copy(), float(reward), action, bool(done)))
    return env, obs, trace


# ---------------------------------------------------------------------------
# A23.T1–T4 — gezieltes MR-/KO-Gate
# ---------------------------------------------------------------------------
def test_a23_t1_v8a_gate_defaults_neutral():
    """A23.T1: MR-Gate-Defaults sind neutral; Legacy obs=60, V6 obs=68."""
    env = _env()
    assert env.gate_max_mr_ratio == 99.0
    assert env.gate_block_mr_ratio == 99.0
    assert env.lev_gate is False
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.obs_dim == 60
    assert env.observation_space.shape == (60,)

    v6 = _env(mid_mode="v6")
    assert v6.gate_max_mr_ratio == 99.0
    assert v6.gate_block_mr_ratio == 99.0
    assert v6._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    assert v6.obs_dim == 68
    assert v6.observation_space.shape == (68,)


def test_a23_t2_v8a_mr_downgrade():
    """A23.T2: Tatsächliches MR-Ratio über der Max-Schwelle stuft 80x auf 60x."""
    env = _env(
        mid_mode="v6",
        lev_gate=True,
        gate_min_ko_atr=0.0,
        gate_max_atr_pct=1.0,
        gate_max_dist_atr=99.0,
    )
    ratio = env._entry_edge(ENTRY_IDX, 3, 0, 1)[2]
    env.gate_max_mr_ratio = ratio - 1e-6
    env.gate_block_mr_ratio = 99.0

    assert ratio > env.gate_max_mr_ratio
    assert env._lev_gate_allows(ENTRY_IDX, 3, 0, 1) is False
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (2, True, False)

    info = _enter_long(env, ENTRY_IDX, cert_idx=3)[4]
    assert env.position == 1
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_leverage == 80.0
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1 and info["lev_blocked"] == 0
    env.step(1)
    assert env.trade_log[-1]["lev_gated"] is True
    assert env.trade_log[-1]["leverage"] == 60.0


def test_a23_t3_v8a_mr_block_extreme(monkeypatch):
    """A23.T3: Block bei Ratio >= Schwelle ohne Fallback, Zähler und leerer Log."""
    env = _env(
        mid_mode="v6",
        lev_gate=True,
        gate_min_ko_atr=0.0,
        gate_max_atr_pct=1.0,
        gate_max_dist_atr=99.0,
        gate_fallback_certs=(60.0, 30.0),
    )
    ratio = env._entry_edge(ENTRY_IDX, 3, 0, 1)[2]
    env.gate_max_mr_ratio = ratio + 1.0
    env.gate_block_mr_ratio = ratio

    def fallback_darf_nicht_laufen(*_args, **_kwargs):
        raise AssertionError("Extremer MR-Block darf keinen Fallback prüfen")

    monkeypatch.setattr(env, "entry_edge_ok", fallback_darf_nicht_laufen)
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, True)
    info = _enter_long(env, ENTRY_IDX, cert_idx=3)[4]
    assert env.position == 0
    assert env.lev_blocked == 1 and env.lev_gated == 0
    assert env.trade_log == []
    assert info["lev_blocked"] == 1 and info["lev_gated"] == 0


def test_a23_t4_v8a_mr_gate_kausal():
    """A23.T4: Zukunft in OHLC/Mid/Markt ändert Gate und Entry-Edge nicht."""
    basis = make_series()
    kwargs = dict(
        mid_mode="v6",
        lev_gate=True,
        gate_min_ko_atr=0.0,
        gate_max_atr_pct=1.0,
        gate_max_dist_atr=99.0,
        seed=0,
        random_start=False,
    )
    env = KOTradingEnv(series_pool=[(basis, 0, len(basis) - 1)],
                       profiles=("ml4t",), **kwargs)
    env.reset(seed=0)
    ratio = env._entry_edge(ENTRY_IDX, 3, 0, 1)[2]
    env.gate_max_mr_ratio = ratio - 1e-6
    expected_edge = env._entry_edge(ENTRY_IDX, 3, 0, 1)
    expected_allows = env._lev_gate_allows(ENTRY_IDX, 3, 0, 1)
    expected_resolve = env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1)
    assert expected_resolve == (2, True, False)

    manipulated = _future_variant(basis, ENTRY_IDX)
    future_env = KOTradingEnv(
        series_pool=[(manipulated, 0, len(manipulated) - 1)],
        profiles=("ml4t",),
        **kwargs,
    )
    future_env.reset(seed=0)
    future_env.gate_max_mr_ratio = ratio - 1e-6
    assert future_env._entry_edge(ENTRY_IDX, 3, 0, 1) == pytest.approx(expected_edge)
    assert future_env._lev_gate_allows(ENTRY_IDX, 3, 0, 1) is expected_allows
    assert future_env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == expected_resolve
    assert future_env.obs_dim == 68


# ---------------------------------------------------------------------------
# A23.T5–T14 — Zustandsbehaftete Risiko-/Zyklus-Diagnose
# ---------------------------------------------------------------------------
def test_a23_t5_risk_cycle_defaults_neutral():
    """A23.T5: Diagnose standardmäßig aus, Zähler null, keine Obs-Erweiterung."""
    legacy = _env()
    assert legacy.risk_cycle is False
    assert all(getattr(legacy, feld) == 0 for feld in RISK_COUNTERS)
    assert legacy.obs_dim == 60
    info = legacy.step(0)[4]
    assert all(info[feld] == 0 for feld in RISK_COUNTERS)

    v6 = _env(mid_mode="v6", risk_cycle=False)
    assert v6.risk_cycle is False
    assert all(getattr(v6, feld) == 0 for feld in RISK_COUNTERS)
    assert v6.obs_dim == 68


def test_a23_t6_risk_cycle_tracks_loss_streak():
    """A23.T6: Null-Netto zählt als Verlust; zwei Verluste halten das Maximum."""
    # 128 -> 129 bei 12.8x/200 $ ergibt exakt 20 $ Gross und 20 $ Fees.
    series = _be_series(levels={54: 128.0, 55: 129.0, 56: 128.0, 57: 130.0})
    env = _risk_env(series, cert_leverages=(12.8,), size_fractions=(1.0,))

    _enter_long(env, 54)
    env.step(1)
    assert env.trade_log[-1]["net_pnl_usd"] == 0.0
    assert env.consec_loss_streak == 1
    assert env.max_loss_streak == 1

    _enter_long(env, 55)
    env.step(1)
    assert env.trade_log[-1]["net_pnl_usd"] < 0.0
    assert env.consec_loss_streak == 2
    assert env.max_loss_streak == 2

    _enter_long(env, 56)
    env.step(1)
    assert env.trade_log[-1]["net_pnl_usd"] > 0.0
    assert env.consec_loss_streak == 0
    assert env.max_loss_streak == 2
    assert env.trade_log[-1]["loss_streak_before"] == 2


def test_a23_t7_risk_cycle_tracks_ko_streak():
    """A23.T7: Zwei KOs erhöhen die Serie; ein Nicht-KO-Close setzt sie zurück."""
    env = _two_ko_env()
    assert env.consec_ko_streak == 2
    assert env.max_ko_streak == 2
    assert [t["knockout"] for t in env.trade_log] == [True, True]

    _enter_long(env, 56)
    env.step(1)
    assert env.trade_log[-1]["exit_reason"] == "close"
    assert env.trade_log[-1]["knockout"] is False
    assert env.consec_ko_streak == 0
    assert env.max_ko_streak == 2


def test_a23_t8_risk_cycle_bars_since_peak():
    """A23.T8: Bars unter Peak zählen; ein neuer Equity-Peak setzt auf null."""
    env = _risk_env(_be_series(levels={60: 102.0}))
    _enter_long(env, 54)
    env.step(1)
    assert env.equity < env.peak
    assert env.bars_since_peak == 2

    for idx, expected in ((56, 3), (57, 4), (58, 5)):
        env.idx = idx
        info = env.step(0)[4]
        assert env.equity < env.peak
        assert env.bars_since_peak == expected
        assert env.max_bars_since_peak == expected
        assert info["bars_since_peak"] == expected
        assert info["max_bars_since_peak"] == expected

    info = _enter_long(env, 59)[4]
    assert env.equity > 10_000.0
    assert env.bars_since_peak == 0
    assert env.max_bars_since_peak == 5
    assert info["bars_since_peak"] == 0
    assert info["max_bars_since_peak"] == 5


def test_a23_t9_risk_cycle_drawdown_state():
    """A23.T9: Drawdown folgt kausal aus Equity-Peak bis zum aktuellen Bar."""
    basis = _be_series(lows={55: 90.0, 56: 90.0})
    env = _two_ko_env(basis)
    equity = np.asarray(env.equity_curve, dtype=float)
    running_peak = np.maximum.accumulate(equity)
    expected_dd = 1.0 - equity / np.maximum(running_peak, 1e-9)

    assert len(equity) - 1 == env.idx - env.start
    assert env.peak == pytest.approx(running_peak[-1])
    assert env.current_drawdown >= 0.0
    assert env.current_drawdown == pytest.approx(expected_dd[-1])
    assert env.current_drawdown == pytest.approx(0.042)

    future_env = _two_ko_env(_future_variant(basis, env.idx))
    assert future_env.current_drawdown == pytest.approx(env.current_drawdown)


def test_a23_t10_risk_cycle_entry_snapshot():
    """A23.T10: Trade-Log hält die Risikowerte unmittelbar vor dem Einstieg fest."""
    env = _two_ko_env()
    before = (
        env.consec_loss_streak,
        env.consec_ko_streak,
        env.bars_since_peak,
        env.current_drawdown,
    )
    assert before == (2, 2, 2, pytest.approx(0.042))
    _enter_long(env, 56)
    env.step(1)
    trade = env.trade_log[-1]
    assert tuple(trade[feld] for feld in SNAPSHOT_TYPES) == before
    for feld, typ in SNAPSHOT_TYPES.items():
        assert type(trade[feld]) is typ

    neutral = _two_ko_env(risk_cycle=False)
    _enter_long(neutral, 56)
    neutral.step(1)
    assert all(feld not in neutral.trade_log[-1] for feld in SNAPSHOT_TYPES)


def test_a23_t11_risk_cycle_reset_clears():
    """A23.T11: Reset leert Risiko-, Close/Open- und V7/V8-Zustand vollständig."""
    env = _risk_env(lev_gate=True, be_trail=True)
    for feld in RISK_COUNTERS:
        setattr(env, feld, 7.5 if feld == "current_drawdown" else 7)
    env.closed_trade_count = 3
    env.open_at_end_count = 2
    env.entry_risk_snapshot = (2, 1, 4, 0.25)
    env.lev_gated = 3
    env.lev_blocked = 2
    env.be_armed_count = 4
    env.be_stop_count = 5
    env.trail_updates = 6

    env.reset(seed=0)
    assert all(getattr(env, feld) == 0 for feld in RISK_COUNTERS)
    assert env.closed_trade_count == 0 and env.open_at_end_count == 0
    assert env.entry_risk_snapshot is None
    assert env.trade_log == []
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    info = env.step(0)[4]
    assert all(info[feld] == 0 for feld in RISK_COUNTERS)
    assert info["closed_trade_count"] == 0 and info["open_at_end_count"] == 0


def test_a23_t12_risk_cycle_causal():
    """A23.T12: Zukunft ändert Verlust-/KO-Serie, Bars seit Peak und Drawdown nicht."""
    basis = _be_series(lows={55: 90.0, 56: 90.0})
    env = _two_ko_env(basis)
    future_env = _two_ko_env(_future_variant(basis, env.idx))
    expected = {feld: getattr(env, feld) for feld in RISK_COUNTERS}
    assert expected["consec_loss_streak"] == 2
    assert expected["consec_ko_streak"] == 2
    assert expected["bars_since_peak"] > 0
    assert expected["current_drawdown"] > 0.0
    for feld, wert in expected.items():
        assert getattr(future_env, feld) == pytest.approx(wert)


def test_a23_t13_risk_cycle_trade_log_types():
    """A23.T13: Snapshot-Felder sind exakt int/int/int/float, KO ist bool."""
    env = _two_ko_env()
    _enter_long(env, 56)
    env.step(1)
    assert len(env.trade_log) == 3
    for trade in env.trade_log:
        assert type(trade["knockout"]) is bool
        for feld, typ in SNAPSHOT_TYPES.items():
            assert type(trade[feld]) is typ, (feld, type(trade[feld]))


def test_a23_t14_risk_cycle_legacy_bit_identity():
    """A23.T14: Diagnose ändert weder P0-Golden noch Obs, Reward oder Aktion."""
    legacy, legacy_obs, legacy_trace = _seeded_episode(risk_cycle=False)
    diagnostic, diagnostic_obs, diagnostic_trace = _seeded_episode(risk_cycle=True)

    for env, obs in ((legacy, legacy_obs), (diagnostic, diagnostic_obs)):
        assert _trade_signature(env.trade_log) == EPISODE_SIGNATUR
        assert len(env.trade_log) == EPISODE_TRADES
        assert float(env.equity) == pytest.approx(EPISODE_EQUITY, rel=1e-9)
        assert float(env.net_pnl) == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
        assert float(env.total_fees) == pytest.approx(EPISODE_FEES, rel=1e-9)
        assert obs.shape == (60,)

    assert len(legacy_trace) == len(diagnostic_trace)
    for (obs_a, reward_a, action_a, done_a), (obs_b, reward_b, action_b, done_b) in zip(
            legacy_trace, diagnostic_trace):
        np.testing.assert_array_equal(obs_a, obs_b)
        assert reward_a == reward_b
        assert action_a == action_b
        assert done_a == done_b
    assert all(feld not in trade for trade in legacy.trade_log for feld in SNAPSHOT_TYPES)
    assert all(feld in trade for trade in diagnostic.trade_log for feld in SNAPSHOT_TYPES)

    assert len(legacy.trade_log) == len(diagnostic.trade_log)
    for trade_legacy, trade_diagnostic in zip(legacy.trade_log, diagnostic.trade_log):
        gemeinsame_legacy = {
            key: value for key, value in trade_legacy.items() if key not in SNAPSHOT_TYPES
        }
        gemeinsame_diagnose = {
            key: value for key, value in trade_diagnostic.items()
            if key not in SNAPSHOT_TYPES
        }
        assert gemeinsame_legacy == gemeinsame_diagnose
    assert legacy.equity == diagnostic.equity
    assert legacy.net_pnl == diagnostic.net_pnl
    assert legacy.total_fees == diagnostic.total_fees
    np.testing.assert_array_equal(legacy.equity_curve, diagnostic.equity_curve)


# ---------------------------------------------------------------------------
# A23.T15 — geschlossene vs. am Ende offene Positionen
# ---------------------------------------------------------------------------
def test_a23_t15_closed_vs_open_at_end_counts():
    """A23.T15: Close, KO, Mid- und BE-Exits sind geschlossen; nur EOD ist offen."""
    ko_env = _two_ko_env()
    ko_info = ko_env.step(0)[4]

    mid_env = _risk_env(_be_series(levels={60: 103.0}))
    _enter_long(mid_env, 54)
    mid_env.idx = 60
    mid_info = mid_env.step(0)[4]

    be_env = _risk_env(
        _be_series(levels={60: 101.5, 61: 101.6},
                   lows={61: 101.2, 62: 100.8}),
        be_trail=True,
    )
    _enter_long(be_env, 54)
    be_env.idx = 60
    be_env.step(0)
    be_info = be_env.step(0)[4]

    for env, info, reason, expected_closed in (
            (ko_env, ko_info, "knockout", 2),
            (mid_env, mid_info, "mid_target", 1),
            (be_env, be_info, "be_stop", 1)):
        assert env.trade_log[-1]["exit_reason"] == reason
        assert all(trade["exit_reason"] != "eod" for trade in env.trade_log)
        assert env.closed_trade_count == expected_closed
        assert env.open_at_end_count == 0
        assert env.closed_trade_count + env.open_at_end_count == len(env.trade_log)
        assert info["closed_trade_count"] == expected_closed
        assert info["open_at_end_count"] == 0
        assert info["trade_count"] == len(env.trade_log)

    env, info = _closed_and_eod_env()
    assert env.closed_trade_count == 1
    assert env.open_at_end_count == 1
    assert env.closed_trade_count + env.open_at_end_count == len(env.trade_log) == 2
    assert info["closed_trade_count"] == 1
    assert info["open_at_end_count"] == 1
    assert info["trade_count"] == 2

    env.reset(seed=0)
    assert env.closed_trade_count == 0 and env.open_at_end_count == 0
    info = env.step(0)[4]
    assert info["closed_trade_count"] == 0 and info["open_at_end_count"] == 0


# ---------------------------------------------------------------------------
# A23.T16–T18 — Train-Wiring
# ---------------------------------------------------------------------------
def test_a23_t16_v8a_variant_smoke(monkeypatch, tmp_path):
    """A23.T16: --variant v8a schreibt Artefakte und das geforderte Config-Bündel."""
    _run_main(monkeypatch, tmp_path, _smoke_argv("v8a_a23_t16", ["--variant", "v8a"]))
    run_dir = tmp_path / "runs" / "v8a_a23_t16"
    for name in ("checkpoint.pt", "train_meta.json", "learning_curve.csv",
                 "learning_curve.png", "training_run.log"):
        assert (run_dir / name).is_file(), name

    checkpoint = torch.load(run_dir / "checkpoint.pt", weights_only=False)
    meta = json.loads((run_dir / "train_meta.json").read_text())
    for cfg in (checkpoint["config"], meta["config"]):
        assert cfg["variant"] == "v8a"
        assert cfg["lev_gate"] is True
        assert cfg["risk_cycle"] is True
        assert cfg["gate_max_mr_ratio"] == pytest.approx(2.0)
        assert cfg["gate_block_mr_ratio"] == pytest.approx(2.67)
        assert cfg["be_trail"] is False
    assert checkpoint["obs_dim"] == 68

    log_text = (run_dir / "training_run.log").read_text()
    log_abweichungen = []
    if not _has_v8a_marker(log_text):
        log_abweichungen.append("training_run.log: V8A-Kennung fehlt")
    for key, expected in (
            ("risk_cycle", True),
            ("gate_max_mr_ratio", 2.0),
            ("gate_block_mr_ratio", 2.67)):
        if not _has_structured_value(log_text, key, expected):
            log_abweichungen.append(
                f"training_run.log: {key}={expected!r} fehlt oder weicht ab"
            )
    assert not log_abweichungen, "\n".join(log_abweichungen)


def test_a23_t17_v8a_cli_flags(monkeypatch):
    """A23.T17: --risk-cycle und beide MR-Schwellen werden geparst und weitergereicht."""
    monkeypatch.setattr("sys.argv", ["train_rl.py", "--env", "ko"])
    defaults = train_rl.parse_args()
    assert defaults.risk_cycle is None
    assert train_rl.resolve_v7_flags(defaults)["risk_cycle"] is False

    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--risk-cycle",
        "--gate-max-mr-ratio", "1.75", "--gate-block-mr-ratio", "2.5",
    ])
    args = train_rl.parse_args()
    assert args.risk_cycle is True
    assert args.gate_max_mr_ratio == pytest.approx(1.75)
    assert args.gate_block_mr_ratio == pytest.approx(2.5)
    resolved = train_rl.resolve_v7_flags(args)
    kwargs = train_rl.v7_env_kwargs(args, train_rl.KOTradingEnv)
    assert resolved["risk_cycle"] is True
    assert kwargs["risk_cycle"] is True
    assert kwargs["gate_max_mr_ratio"] == pytest.approx(1.75)
    assert kwargs["gate_block_mr_ratio"] == pytest.approx(2.5)
    assert train_rl.unused_v7_flags(train_rl.KOTradingEnv) == []


def test_a23_t18_v8a_flag_override(monkeypatch):
    """A23.T18: Explizite Schwellen und --be-trail gewinnen gegen das V8A-Preset."""
    monkeypatch.setattr("sys.argv", [
        "train_rl.py", "--env", "ko", "--variant", "v8a",
        "--gate-max-mr-ratio", "1.25", "--gate-block-mr-ratio", "3.1",
        "--be-trail",
    ])
    args = train_rl.parse_args()
    resolved = train_rl.resolve_v7_flags(args)
    assert args.variant == "v8a"
    assert args.lev_gate is True
    assert args.risk_cycle is True
    assert args.be_trail is True
    assert args.gate_max_mr_ratio == pytest.approx(1.25)
    assert args.gate_block_mr_ratio == pytest.approx(3.1)
    assert resolved["be_trail"] is True
    assert resolved["gate_max_mr_ratio"] == pytest.approx(1.25)
    assert resolved["gate_block_mr_ratio"] == pytest.approx(3.1)


# ---------------------------------------------------------------------------
# A23.T19–T22 — Eval-Wiring, Aggregate und Report
# ---------------------------------------------------------------------------
def test_a23_t19_v8a_eval_loads_risk_cycle(monkeypatch, tmp_path):
    """A23.T19: Eval lädt Risiko/MR-Parameter, Default False, und weist sie aus."""
    captured = []
    report, out_dir = _run_eval(
        monkeypatch, tmp_path, dict(V8A_CONFIG), out_name="v8a", captured=captured
    )
    assert captured
    for kwargs in captured:
        assert kwargs["risk_cycle"] is True
        assert kwargs["gate_max_mr_ratio"] == pytest.approx(2.0)
        assert kwargs["gate_block_mr_ratio"] == pytest.approx(2.67)
        assert kwargs["be_trail"] is False

    legacy = []
    _run_eval(monkeypatch, tmp_path, {"mid_mode": "v6"},
              out_name="legacy", captured=legacy)
    assert legacy
    assert all(kwargs["risk_cycle"] is False for kwargs in legacy)

    expected = {
        "risk_cycle": True,
        "gate_max_mr_ratio": 2.0,
        "gate_block_mr_ratio": 2.67,
    }
    abweichungen = []
    for key, wert in expected.items():
        if key not in report:
            abweichungen.append(f"eval_metrics.json: {key} fehlt")
        elif isinstance(wert, bool):
            if report[key] is not wert:
                abweichungen.append(
                    f"eval_metrics.json: {key}={report[key]!r}, erwartet {wert!r}"
                )
        elif float(report[key]) != pytest.approx(wert):
            abweichungen.append(
                f"eval_metrics.json: {key}={report[key]!r}, erwartet {wert!r}"
            )

    for source, text in (
            ("eval_run.log", (out_dir / "eval_run.log").read_text()),
            ("eval_report.md", (out_dir / "eval_report.md").read_text())):
        if not _has_v8a_marker(text):
            abweichungen.append(f"{source}: V8A-Kennung fehlt")
        for key, wert in expected.items():
            if not _has_structured_value(text, key, wert):
                abweichungen.append(f"{source}: {key}={wert!r} fehlt oder weicht ab")

    assert not abweichungen, "\n".join(abweichungen)


def test_a23_t20_v8a_eval_risk_counters(monkeypatch, tmp_path):
    """A23.T20: Max-Felder werden maximiert, Zähler summiert; alle Gruppen geprüft."""
    closed_env, _last_info = _closed_and_eod_env()
    one_ko_env = _risk_env(_be_series(lows={55: 90.0}))
    _enter_long(one_ko_env, 54)
    three_loss_env = _risk_env(_be_series())
    for idx in (54, 55, 56):
        _enter_long(three_loss_env, idx)
        three_loss_env.step(1)

    results = [
        _labeled_result(_two_ko_env(), "AAA", "1Hour"),
        _labeled_result(closed_env, "BBB", "1Hour"),
        _labeled_result(one_ko_env, "AAA", "15Min"),
        _labeled_result(three_loss_env, "BBB", "5Min"),
    ]
    felder = (
        "consec_loss_streak", "max_loss_streak", "max_ko_streak",
        "max_bars_since_peak", "closed_trade_count", "open_at_end_count",
    )
    abweichungen = []
    agg = eval_rl.ko_aggregate(results)
    expected_all = {
        "trade_count": 8,
        "max_loss_streak": 3,
        "max_ko_streak": 2,
        "max_bars_since_peak": 6,
        "closed_trade_count": 7,
        "open_at_end_count": 1,
    }
    for feld in felder:
        if feld not in agg:
            abweichungen.append(f"gesamt: {feld} fehlt")
    for feld, wert in expected_all.items():
        if agg.get(feld) != wert:
            abweichungen.append(f"gesamt: {feld}={agg.get(feld)!r}, erwartet {wert}")
    if agg.get("closed_trade_count", 0) + agg.get("open_at_end_count", 0) \
            != agg.get("trade_count"):
        abweichungen.append("gesamt: closed + open != trade_count")

    expected_ticker = {
        "AAA": {"trade_count": 3, "max_loss_streak": 2, "max_ko_streak": 2,
                "max_bars_since_peak": 2, "closed_trade_count": 3,
                "open_at_end_count": 0},
        "BBB": {"trade_count": 5, "max_loss_streak": 3, "max_ko_streak": 0,
                "max_bars_since_peak": 6, "closed_trade_count": 4,
                "open_at_end_count": 1},
    }
    expected_timeframe = {
        "1Hour": {"trade_count": 4, "max_loss_streak": 2, "max_ko_streak": 2,
                  "max_bars_since_peak": 5, "closed_trade_count": 3,
                  "open_at_end_count": 1},
        "15Min": {"trade_count": 1, "max_loss_streak": 1, "max_ko_streak": 1,
                  "max_bars_since_peak": 1, "closed_trade_count": 1,
                  "open_at_end_count": 0},
        "5Min": {"trade_count": 3, "max_loss_streak": 3, "max_ko_streak": 0,
                 "max_bars_since_peak": 6, "closed_trade_count": 3,
                 "open_at_end_count": 0},
    }
    for gruppenname, grouped, expected in (
            ("ticker", eval_rl.ko_aggregate_by_ticker(results), expected_ticker),
            ("timeframe", eval_rl.ko_aggregate_by_timeframe(results),
             expected_timeframe)):
        if set(grouped) != set(expected):
            abweichungen.append(
                f"{gruppenname}: Gruppen {sorted(grouped)}, erwartet {sorted(expected)}"
            )
        for name, values in grouped.items():
            for feld in felder:
                if feld not in values:
                    abweichungen.append(f"{gruppenname} {name}: {feld} fehlt")
            for feld, wert in expected.get(name, {}).items():
                if values.get(feld) != wert:
                    abweichungen.append(
                        f"{gruppenname} {name}: {feld}={values.get(feld)!r}, "
                        f"erwartet {wert}"
                    )
            if values.get("closed_trade_count", 0) + values.get("open_at_end_count", 0) \
                    != values.get("trade_count"):
                abweichungen.append(
                    f"{gruppenname} {name}: closed + open != trade_count"
                )

    report, _out_dir = _run_eval(
        monkeypatch, tmp_path, dict(V8A_CONFIG), out_name="v8a_aggregate"
    )
    split = report["splits"]["test"]
    aggregate_values = list(split["aggregate"].values())
    for grouped in (split["by_ticker"], split["by_timeframe"]):
        for method_map in grouped.values():
            aggregate_values.extend(method_map.values())
    for values in aggregate_values:
        assert all(feld in values for feld in felder)
        assert values["closed_trade_count"] + values["open_at_end_count"] \
            == values["trade_count"]

    assert not abweichungen, "\n".join(abweichungen)


def test_a23_t21_v8a_eval_open_closed_column():
    """A23.T21: openAtEnd erscheint bei Treffern; andere Methoden zeigen 0."""
    legacy = eval_rl.format_ko_exit_table("test", {"rl_agent": _eval_agg()})
    assert "openAtEnd" not in legacy
    legacy_header = next(line for line in legacy.splitlines()
                         if line.strip().startswith("method"))
    assert tuple(legacy_header.split()) == LEGACY_EXIT_COLUMNS

    table = eval_rl.format_ko_exit_table(
        "test", {"rl_agent": _eval_agg(open_at_end_count=2)}
    )
    assert "openAtEnd" in table
    assert _table_row(table, "holdTarget", "rl_agent")["openAtEnd"] == "2"

    mixed = eval_rl.format_ko_exit_table(
        "test", {"rl_agent": _eval_agg(open_at_end_count=1), "blind": _eval_agg()}
    )
    assert "openAtEnd" in mixed
    assert _table_row(mixed, "holdTarget", "rl_agent")["openAtEnd"] == "1"
    assert _table_row(mixed, "holdTarget", "blind")["openAtEnd"] == "0"


def test_a23_t22_v8a_report_risk_block(monkeypatch, tmp_path):
    """A23.T22: Report-Risikozeilen stimmen exakt mit eval_metrics.json überein."""
    _report, out_dir = _run_eval(
        monkeypatch, tmp_path, dict(V8A_CONFIG), out_name="v8a_report"
    )
    metrics = json.loads((out_dir / "eval_metrics.json").read_text())
    bericht = (out_dir / "eval_report.md").read_text()
    assert "V8A Risiko-/Zyklus-Diagnose (V8A)" in bericht
    assert "V8A Risiko/Zyklus (KO)" in bericht

    aggregates = metrics["splits"]["test"]["aggregate"]
    for method, values in aggregates.items():
        row = _table_row(bericht, "lossStreak", method)
        for spalte, key in RISK_REPORT_FIELDS.items():
            assert int(row[spalte]) == values[key], (method, spalte, row[spalte], values[key])
        assert int(row["closed"]) + int(row["openEnd"]) == values["trade_count"]

    _legacy_report, legacy_dir = _run_eval(
        monkeypatch, tmp_path, {"mid_mode": "v6"}, out_name="legacy_report"
    )
    legacy_bericht = (legacy_dir / "eval_report.md").read_text()
    assert "V8A Risiko-/Zyklus-Diagnose" not in legacy_bericht
    assert "V8A Risiko/Zyklus" not in legacy_bericht
