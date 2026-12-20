"""A26 V9.001–V9.004: Gezielte Einstiegs-/Kostenfilter der KO-Umgebung.

Getestet werden die V9-Schnittstelle, der setup-level MR-Block, das KO- und
Fee-Gate, der optionale Trade-Cap, BC-Verhalten, Zähler/Reset/Info,
Mid-Target-Vorrang, Kausalität und die Legacy-Bit-Identität.

Die synthetischen Golden-Geometrien aus :func:`test_env_v7._be_series` haben
bei ``ENTRY_IDX=54`` Close 100 und ein flaches Umfeld; mit ``mid_frac`` lässt
sich der Zielabstand und damit ``v9_mr_ratio_ref`` exakt einstellen (höchster
Hebel 80x: KO-Abstand 1.75 Preis-Einheiten, also ``ratio_ref = 100*mid_frac /
1.75``). Die Tests prüfen ausschließlich echtes Env-Verhalten über ``step``,
``bc_action`` und die V9-Helfer.
"""
from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pytest

from env import KOTradingEnv
from helpers import make_series
from test_env_baseline import (
    EPISODE_EQUITY,
    EPISODE_FEES,
    EPISODE_NET_PNL,
    EPISODE_SIGNATUR,
    EPISODE_TRADES,
)
from test_env_v7 import ENTRY_IDX, _be_series

V9_COUNTERS = (
    "v9_entries_allowed",
    "v9_mr_blocked",
    "v9_ko_blocked",
    "v9_fee_blocked",
    "v9_cap_blocked",
    "v9_entries_taken",
    "v9_blocked_total",
)
V9_BLOCK_COUNTERS = (
    "v9_mr_blocked",
    "v9_ko_blocked",
    "v9_fee_blocked",
    "v9_cap_blocked",
)


def _pool(profiles=("ml4t",)):
    series = make_series(profiles=profiles)
    return [(series, 0, len(series) - 1)]


def _v9_env(series=None, *, mid_frac: float = 0.03, **kwargs) -> KOTradingEnv:
    """Deterministische V6-Env; Default-Geometrie aus ``_be_series``."""
    if series is None:
        series = _be_series(mid_frac=mid_frac)
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    kwargs.setdefault("mid_mode", "v6")
    env = KOTradingEnv(
        series_pool=[(series, 0, len(series) - 1)],
        profiles=("ml4t",),
        **kwargs,
    )
    env.reset(seed=0)
    return env


def _enter(env: KOTradingEnv, idx: int = ENTRY_IDX, direction: int = 1,
           cert_idx: int = 3, size_idx: int = 0):
    """Führt eine Einstiegsaktion an ``idx`` aus und gibt das Step-Ergebnis zurück."""
    env.idx = idx
    return env.step(env.action_for_direction(
        direction, cert_idx=cert_idx, size_idx=size_idx))


def _counters(env: KOTradingEnv) -> dict:
    return {name: int(getattr(env, name)) for name in V9_COUNTERS}


def _assert_info_counters(env: KOTradingEnv, info: dict) -> None:
    for name in V9_COUNTERS:
        assert info[name] == getattr(env, name)


def _future_variant(series, after_idx: int):
    """Verändert nur Bars > ``after_idx`` inklusive Mid-/Markt-/SMA-Feldern."""
    future = np.arange(len(series)) > after_idx
    close = np.where(future, series.close * 2.5 + 7.0, series.close)
    market = series.market.copy()
    market[future] = np.array(
        [9.0, -9.0, 9.0, 9.0, 9.0, -9.0, 9.0], dtype=np.float32)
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


def _episode_signatur(env: KOTradingEnv):
    """Spielt die P0-Episode wie in ``test_env_baseline`` und signiert die Trades."""
    obs, _ = env.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    info = {}
    while not done:
        action = int(rng.integers(env.n_actions))
        obs, _reward, done, _truncated, info = env.step(action)
    zeilen = []
    for trade in env.trade_log:
        zeilen.append("|".join([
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
    signatur = hashlib.sha1("\n".join(zeilen).encode("utf-8")).hexdigest()
    return signatur, env, obs, info


# ---------------------------------------------------------------------------
# V9.001: Schnittstelle, Neutralität, Reset, Legacy-Bit-Identität
# ---------------------------------------------------------------------------
def test_v9_t1_defaults_neutral():
    """V9.T1: Defaults sind neutral; Obs/Aktionen unverändert, Zähler null."""
    legacy = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                          seed=0, random_start=False)
    assert legacy.v9_filter is False
    assert legacy.v9_block_mr_ratio == 2.67
    assert legacy.v9_min_ko_atr == 0.0
    assert legacy.v9_min_expected_net_usd == 0.0
    assert legacy.v9_max_trades_per_episode == 0
    assert _counters(legacy) == {name: 0 for name in V9_COUNTERS}
    assert legacy.entry_ko_dist_atr == 0.0
    assert legacy.entry_v9_mr_ratio_ref == 0.0
    assert legacy.obs_dim == 60
    assert legacy.observation_space.shape == (60,)
    assert legacy.n_actions == 18

    obs, _ = legacy.reset(seed=0)
    assert obs.shape == (60,)
    info = legacy.step(0)[4]
    assert legacy.trade_log == []
    assert legacy.position == 0
    _assert_info_counters(legacy, info)
    assert info["v9_blocked_total"] == 0
    assert all(info[name] == 0 for name in V9_COUNTERS)

    v6 = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                      mid_mode="v6", seed=0, random_start=False)
    assert v6.v9_filter is False
    assert v6.obs_dim == 68
    assert v6.observation_space.shape == (68,)
    assert v6.n_actions == 18
    v6_obs, _ = v6.reset(seed=0)
    assert v6_obs.shape == (68,)
    v6_info = v6.step(0)[4]
    _assert_info_counters(v6, v6_info)
    assert all(v6_info[name] == 0 for name in V9_COUNTERS)


def test_v9_t1b_filter_off_extreme_thresholds_allow_trade():
    """V9.T1b: Filter aus → extreme Schwellen greifen nicht, Trade findet statt."""
    env = _v9_env(mid_frac=0.05, v9_filter=False,
                  v9_block_mr_ratio=0.0, v9_min_ko_atr=99.0,
                  v9_min_expected_net_usd=1e9,
                  v9_max_trades_per_episode=1)
    assert env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1) > 2.67
    info = _enter(env, cert_idx=3, size_idx=0)[4]
    assert env.position == 1
    assert env.cert_idx == 3 and env.leverage == 80.0
    assert env.trade_log == []
    assert all(info[name] == 0 for name in V9_COUNTERS)
    _assert_info_counters(env, info)

    env.step(1)
    assert len(env.trade_log) == 1
    trade = env.trade_log[0]
    assert trade["exit_reason"] == "close"
    assert trade["v9_filter"] is False
    assert all(getattr(env, name) == 0 for name in V9_COUNTERS)
    info2 = env.step(0)[4]
    assert all(info2[name] == 0 for name in V9_COUNTERS)


def test_v9_t9_reset_clears():
    """V9.T9: ``reset()`` nullt alle V9-Zähler, Snapshots und den Trade-Log."""
    env = _v9_env(mid_frac=0.03, v9_filter=True)
    _enter(env, cert_idx=3, size_idx=0)
    assert env.entry_ko_dist_atr > 0.0
    assert env.entry_v9_mr_ratio_ref > 0.0
    env.step(1)
    assert env.v9_entries_allowed == 1
    assert env.v9_entries_taken == 1

    # Zusätzlich einen echten MR-Block erzeugen, damit Blockzähler > 0 sind.
    env.v9_block_mr_ratio = 0.0
    blocked_info = _enter(env, idx=56, cert_idx=3, size_idx=0)[4]
    assert env.position == 0
    assert env.v9_mr_blocked == 1 and env.v9_blocked_total == 1
    assert env.filtered_entries == 1
    assert blocked_info["v9_mr_blocked"] == 1
    assert env.entry_ko_dist_atr > 0.0
    assert env.entry_v9_mr_ratio_ref > 0.0
    assert len(env.trade_log) == 1

    env.reset(seed=0)
    assert env.v9_filter is True  # Konfigurationsflag bleibt erhalten
    assert all(getattr(env, name) == 0 for name in V9_COUNTERS)
    assert env.entry_ko_dist_atr == 0.0
    assert env.entry_v9_mr_ratio_ref == 0.0
    assert env.trade_log == []
    assert env.closed_trade_count == 0
    assert env.open_at_end_count == 0
    info = env.step(0)[4]
    assert all(info[name] == 0 for name in V9_COUNTERS)
    _assert_info_counters(env, info)


def test_v9_t10_legacy_bit_identity():
    """V9.T10: ``v9_filter=False`` reproduziert die P0-Golden-Episode exakt."""
    env = KOTradingEnv(
        series_pool=_pool(), profiles=("ml4t",), episode_len=200,
        random_start=False, seed=0, v9_filter=False,
        v9_block_mr_ratio=0.0, v9_min_ko_atr=99.0,
        v9_min_expected_net_usd=1e9, v9_max_trades_per_episode=1,
    )
    signatur, env, obs, info = _episode_signatur(env)
    assert signatur == EPISODE_SIGNATUR
    assert len(env.trade_log) == EPISODE_TRADES
    assert float(env.equity) == pytest.approx(EPISODE_EQUITY, rel=1e-9)
    assert float(env.net_pnl) == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
    assert float(env.total_fees) == pytest.approx(EPISODE_FEES, rel=1e-9)
    assert int(env.ko_count) == 0
    assert obs.shape == (60,)
    assert all(getattr(env, name) == 0 for name in V9_COUNTERS)
    assert all(info[name] == 0 for name in V9_COUNTERS)
    assert all(t["v9_filter"] is False for t in env.trade_log)
    assert all(isinstance(t["entry_ko_dist_atr"], float)
               and isinstance(t["v9_mr_ratio_ref"], float)
               for t in env.trade_log)


# ---------------------------------------------------------------------------
# V9.002: MR-Block setup-level, gute Setups, BC
# ---------------------------------------------------------------------------
def test_v9_t2_blocks_extreme_mr():
    """V9.T2: ``ratio_ref=2.857`` blockiert MR; Zähler/Info/Trade-Log korrekt."""
    env = _v9_env(mid_frac=0.05, v9_filter=True)
    ratio_ref = env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1)
    assert ratio_ref == pytest.approx(2.8571428571428568)
    assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "mr"
    # Reine Prüfung darf keine Zähler verändern.
    assert all(value == 0 for value in _counters(env).values())

    info = _enter(env, cert_idx=3, size_idx=0)[4]
    assert env.position == 0
    assert env.trade_log == []
    assert env.filtered_entries == 1
    assert env.v9_mr_blocked == 1
    assert env.v9_entries_allowed == 0
    assert env.v9_entries_taken == 0
    assert env.v9_blocked_total == 1
    assert all(getattr(env, name) == 0 for name in
               ("v9_ko_blocked", "v9_fee_blocked", "v9_cap_blocked"))
    _assert_info_counters(env, info)
    assert info["v9_mr_blocked"] == 1
    assert info["v9_blocked_total"] == 1

    # Priorität MR vor KO/Fee: alle drei Gates würden blockieren, MR zählt.
    prior = _v9_env(mid_frac=0.05, v9_filter=True,
                    v9_min_ko_atr=99.0, v9_min_expected_net_usd=1e12)
    assert prior._entry_edge(ENTRY_IDX, 3, 0, 1)[1] < prior.v9_min_ko_atr
    assert prior._v9_expected_net_usd(ENTRY_IDX, 3, 0, 1) <= prior.v9_min_expected_net_usd
    assert prior._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "mr"
    info_prior = _enter(prior, cert_idx=3, size_idx=0)[4]
    assert prior.position == 0 and prior.trade_log == []
    assert prior.v9_mr_blocked == 1 and prior.v9_blocked_total == 1
    assert prior.v9_ko_blocked == 0 and prior.v9_fee_blocked == 0
    _assert_info_counters(prior, info_prior)
    assert info_prior["v9_mr_blocked"] == 1
    assert info_prior["v9_ko_blocked"] == 0
    assert info_prior["v9_fee_blocked"] == 0


def test_v9_t2_60x_no_loophole():
    """V9.T2-60x: gleiche Geometrie, Cert 2 (60x) wird ebenfalls geblockt."""
    env = _v9_env(mid_frac=0.05, v9_filter=True)
    # Der Setup-Level-Wert liegt über 2.67, der 60x-Einzelwert darunter.
    assert env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1) == pytest.approx(2.8571428571428568)
    ratio_60 = env._entry_edge(ENTRY_IDX, 2, 0, 1)[2]
    assert ratio_60 == pytest.approx(2.3076923076923075)
    assert ratio_60 < 2.67
    assert env._v9_entry_block(ENTRY_IDX, 1, 2, 0) == "mr"

    info = _enter(env, cert_idx=2, size_idx=0)[4]
    assert env.position == 0
    assert env.trade_log == []
    assert env.v9_mr_blocked == 1
    assert env.v9_blocked_total == 1
    assert env.v9_entries_taken == 0
    assert info["v9_mr_blocked"] == 1
    assert info["v9_blocked_total"] == 1


def test_v9_t2_counterproof_threshold_99_allows_80x():
    """V9.T2-Gegenprobe: Schwelle 99 → kein Block, Trade mit 80x."""
    env = _v9_env(mid_frac=0.05, v9_filter=True, v9_block_mr_ratio=99.0)
    assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    info = _enter(env, cert_idx=3, size_idx=0)[4]
    assert env.position == 1
    assert env.cert_idx == 3 and env.leverage == 80.0
    assert env.v9_mr_blocked == 0
    assert env.v9_blocked_total == 0
    assert env.v9_entries_allowed == 1
    assert env.v9_entries_taken == 1
    assert env.trade_log == []
    _assert_info_counters(env, info)
    assert info["v9_mr_blocked"] == 0

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["cert_idx"] == 3 and trade["leverage"] == 80.0
    assert trade["v9_filter"] is True
    assert trade["v9_mr_ratio_ref"] == pytest.approx(2.8571428571428568)


def test_v9_t2b_bc_respects_filter():
    """V9.T2b: BC überspringt/blendet V9-Blocks aus, ohne Zähler zu ändern."""
    for mr_only, erwartet_ohne_filter in ((True, 9), (False, 4)):
        env = _v9_env(mid_frac=0.05, v9_filter=True, mr_only=mr_only)
        env.idx = ENTRY_IDX
        signal = env.current_signal()
        conf = 0.9
        assert signal == 1

        # Alle Kandidaten scheitern setup-level am MR-Block → BC darf nicht
        # einsteigen und verändert keine Zähler.
        assert env._v9_entry_block(ENTRY_IDX, signal, 3, 0) == "mr"
        assert env.bc_action(signal, conf, 0.55) == 0
        assert all(value == 0 for value in _counters(env).values())
        assert env.filtered_entries == 0

        # Gegenprobe: ohne V9-Filter bzw. mit Schwelle 99 wählt BC wieder ein
        # Setup (>=2 = Einstiegsaktion).
        ohne_filter = _v9_env(mid_frac=0.05, v9_filter=False, mr_only=mr_only)
        ohne_filter.idx = ENTRY_IDX
        aktion_alt = ohne_filter.bc_action(signal, conf, 0.55)
        assert aktion_alt == erwartet_ohne_filter
        assert aktion_alt >= 2

        gelockert = _v9_env(mid_frac=0.05, v9_filter=True, mr_only=mr_only,
                            v9_block_mr_ratio=99.0)
        gelockert.idx = ENTRY_IDX
        aktion = gelockert.bc_action(signal, conf, 0.55)
        assert aktion == erwartet_ohne_filter
        assert aktion >= 2
        kind, direction, cert_idx, size_idx = gelockert._decode_action(aktion)
        assert (kind, direction) == ("entry", 1)
        assert gelockert._v9_entry_block(
            ENTRY_IDX, signal, cert_idx, size_idx) is None
        assert all(value == 0 for value in _counters(gelockert).values())


def test_v9_t3_keeps_good_setups():
    """V9.T3: Ratio 2.286 zwischen 2.0 und 2.67 bleibt 80x, kein BE/Trail."""
    env = _v9_env(mid_frac=0.04, v9_filter=True)
    ratio_ref = env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1)
    assert ratio_ref == pytest.approx(2.2857142857142856)
    assert 2.0 <= ratio_ref < 2.67
    assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None

    info = _enter(env, cert_idx=3, size_idx=0)[4]
    assert env.position == 1
    assert env.cert_idx == 3 and env.leverage == 80.0
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.v9_entries_allowed == 1 and env.v9_entries_taken == 1
    assert all(getattr(env, name) == 0 for name in V9_BLOCK_COUNTERS)
    assert env.v9_blocked_total == 0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    _assert_info_counters(env, info)

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["cert_idx"] == 3 and trade["leverage"] == 80.0
    assert trade["exit_reason"] == "close"
    assert trade["be_armed"] is False and trade["be_stop_hit"] is False
    assert trade["mid_exit"] is False
    assert env.mid_exit_count == 0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0


def test_v9_t3b_threshold_boundary_inclusive():
    """V9.T3b: Grenze ``>=``: 2.6686 erlaubt, 2.6743 blockiert; Gleichheit blockt."""
    unter = _v9_env(mid_frac=0.0467, v9_filter=True)
    ratio_unter = unter._v9_mr_ratio_ref(ENTRY_IDX, 0, 1)
    assert ratio_unter == pytest.approx(2.668571428571429)
    assert ratio_unter < 2.67
    assert unter._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    unter_info = _enter(unter, cert_idx=3, size_idx=0)[4]
    assert unter.position == 1
    assert unter.v9_entries_taken == 1
    assert unter.v9_mr_blocked == 0
    assert unter_info["v9_mr_blocked"] == 0

    ueber = _v9_env(mid_frac=0.0468, v9_filter=True)
    ratio_ueber = ueber._v9_mr_ratio_ref(ENTRY_IDX, 0, 1)
    assert ratio_ueber == pytest.approx(2.67428571428571)
    assert ratio_ueber >= 2.67
    assert ueber._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "mr"
    ueber_info = _enter(ueber, cert_idx=3, size_idx=0)[4]
    assert ueber.position == 0
    assert ueber.trade_log == []
    assert ueber.v9_mr_blocked == 1
    assert ueber.v9_blocked_total == 1
    assert ueber_info["v9_mr_blocked"] == 1

    # Exakte Gleichheit: Schwelle == beobachtete Ratio blockiert (`>=`),
    # knapp darüber lässt dasselbe Setup durch.
    exakt = _v9_env(mid_frac=0.0467, v9_filter=True,
                    v9_block_mr_ratio=ratio_unter)
    assert exakt._v9_mr_ratio_ref(ENTRY_IDX, 0, 1) == ratio_unter
    assert exakt._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "mr"
    knapp_darueber = _v9_env(
        mid_frac=0.0467, v9_filter=True,
        v9_block_mr_ratio=ratio_unter + 1e-9)
    assert knapp_darueber._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    info_knapp = _enter(knapp_darueber, cert_idx=3, size_idx=0)[4]
    assert knapp_darueber.position == 1
    assert knapp_darueber.v9_entries_taken == 1
    assert knapp_darueber.v9_mr_blocked == 0
    assert info_knapp["v9_mr_blocked"] == 0


def test_v9_t3c_60x_band_stays_60x():
    """V9.T3c: 60x bleibt 60x; ratio_ref ≈ 2.286, entry_mr_ratio ≈ 1.846."""
    env = _v9_env(mid_frac=0.04, v9_filter=True)
    assert env._entry_edge(ENTRY_IDX, 2, 0, 1)[2] == pytest.approx(
        1.8461538461538458)
    info = _enter(env, cert_idx=2, size_idx=0)[4]
    assert env.position == 1
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_cert_idx == 2
    assert env.entry_requested_leverage == 60.0
    assert env.entry_lev_gated is False
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.v9_entries_taken == 1
    assert info["v9_entries_taken"] == 1

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["cert_idx"] == 2 and trade["leverage"] == 60.0
    assert trade["lev_gated"] is False
    assert trade["v9_mr_ratio_ref"] == pytest.approx(2.2857142857142856)
    assert trade["entry_mr_ratio"] == pytest.approx(1.8461538461538458)
    assert trade["entry_ko_dist_atr"] == pytest.approx(
        env._entry_edge(ENTRY_IDX, 2, 0, 1)[1])


# ---------------------------------------------------------------------------
# V9.003: KO-/Fee-Gate und Kausalität
# ---------------------------------------------------------------------------
def test_v9_t4_ko_dist_gate():
    """V9.T4: ko_atr 1.947 < 2.0 blockiert; Schwelle 1.9 erlaubt; kausal."""
    env = _v9_env(mid_frac=0.03, v9_filter=True, v9_min_ko_atr=2.0)
    ko_atr = env._entry_edge(ENTRY_IDX, 3, 0, 1)[1]
    assert ko_atr == pytest.approx(1.9473847585704456)
    assert ko_atr < 2.0
    # MR/Fee wären erlaubt; nur das KO-Gate blockiert.
    assert env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1) < env.v9_block_mr_ratio
    assert env._v9_expected_net_usd(ENTRY_IDX, 3, 0, 1) > env.v9_min_expected_net_usd
    assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "ko"
    info = _enter(env, cert_idx=3, size_idx=0)[4]
    assert env.position == 0
    assert env.trade_log == []
    assert env.filtered_entries == 1
    assert env.v9_ko_blocked == 1
    assert env.v9_blocked_total == 1
    assert env.v9_entries_allowed == 0 and env.v9_entries_taken == 0
    assert all(getattr(env, name) == 0 for name in
               ("v9_mr_blocked", "v9_fee_blocked", "v9_cap_blocked"))
    _assert_info_counters(env, info)
    assert info["v9_ko_blocked"] == 1

    gelockert = _v9_env(mid_frac=0.03, v9_filter=True, v9_min_ko_atr=1.9)
    assert gelockert._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    info2 = _enter(gelockert, cert_idx=3, size_idx=0)[4]
    assert gelockert.position == 1
    assert gelockert.cert_idx == 3 and gelockert.leverage == 80.0
    assert gelockert.v9_ko_blocked == 0
    assert gelockert.v9_entries_allowed == 1
    assert gelockert.v9_entries_taken == 1
    _assert_info_counters(gelockert, info2)

    # Genau an der Schwelle (ko_atr == Schwelle) erlaubt das strikte `<`.
    grenze = _v9_env(mid_frac=0.03, v9_filter=True, v9_min_ko_atr=ko_atr)
    assert grenze._entry_edge(ENTRY_IDX, 3, 0, 1)[1] == ko_atr
    assert grenze._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    info_grenze = _enter(grenze, cert_idx=3, size_idx=0)[4]
    assert grenze.position == 1
    assert grenze.v9_ko_blocked == 0
    assert grenze.v9_entries_taken == 1
    _assert_info_counters(grenze, info_grenze)
    assert info_grenze["v9_ko_blocked"] == 0

    # Kausalität: Nur Bars > ENTRY_IDX verändern, KO-Gate am Entry bleibt.
    basis = _be_series(mid_frac=0.03)
    zukunft = _future_variant(basis, ENTRY_IDX)
    zukunft_env = _v9_env(zukunft, v9_filter=True, v9_min_ko_atr=2.0)
    assert zukunft_env._entry_edge(ENTRY_IDX, 3, 0, 1)[1] == pytest.approx(ko_atr)
    assert zukunft_env._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "ko"


def test_v9_t5_fee_aware_entry():
    """V9.T5: Erwarteter Netto 12/20 $ blockt (``<=``), 28 $ handelt; Fallback."""
    erwartungen = {0.002: 12.0, 0.0025: 20.0, 0.003: 28.0}
    for mid_frac, erwartet in erwartungen.items():
        env = _v9_env(mid_frac=mid_frac, v9_filter=True,
                      v9_min_expected_net_usd=20.0)
        netto = env._v9_expected_net_usd(ENTRY_IDX, 3, 0, 1)
        assert netto == pytest.approx(erwartet, abs=1e-9)
        assert env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1) < env.v9_block_mr_ratio
        assert env._entry_edge(ENTRY_IDX, 3, 0, 1)[1] > env.v9_min_ko_atr

        if erwartet <= env.v9_min_expected_net_usd:
            assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "fee"
            info = _enter(env, cert_idx=3, size_idx=0)[4]
            assert env.position == 0
            assert env.trade_log == []
            assert env.filtered_entries == 1
            assert env.v9_fee_blocked == 1
            assert env.v9_blocked_total == 1
            assert env.v9_entries_allowed == 0 and env.v9_entries_taken == 0
            assert all(getattr(env, name) == 0 for name in
                       ("v9_mr_blocked", "v9_ko_blocked", "v9_cap_blocked"))
            assert info["v9_fee_blocked"] == 1
            _assert_info_counters(env, info)
        else:
            assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
            info = _enter(env, cert_idx=3, size_idx=0)[4]
            assert env.position == 1
            assert env.cert_idx == 3 and env.leverage == 80.0
            assert env.v9_fee_blocked == 0
            assert env.v9_entries_allowed == 1
            assert env.v9_entries_taken == 1
            assert env.v9_blocked_total == 0
            assert info["v9_fee_blocked"] == 0
            _assert_info_counters(env, info)

    # Gegenprobe Schwelle 0.0 = Fee-Gate aus: auch negativer erwarteter Netto
    # (hier 22x, Ziel nur +0.2 % → 8.8 $ Brutto − 20 $ Gebühren = −11.2 $)
    # wird nicht als "fee" geblockt; der Einstieg ist möglich.
    env_aus = _v9_env(mid_frac=0.002, v9_filter=True,
                      v9_min_expected_net_usd=0.0)
    netto_negativ = env_aus._v9_expected_net_usd(ENTRY_IDX, 0, 0, 1)
    assert netto_negativ == pytest.approx(-11.2, abs=1e-9)
    assert netto_negativ < 0.0
    assert env_aus.v9_min_expected_net_usd == 0.0
    assert env_aus._v9_entry_block(ENTRY_IDX, 1, 0, 0) is None
    info_aus = _enter(env_aus, cert_idx=0, size_idx=0)[4]
    assert env_aus.position == 1
    assert env_aus.cert_idx == 0 and env_aus.leverage == 22.0
    assert env_aus.v9_fee_blocked == 0
    assert env_aus.v9_blocked_total == 0
    assert env_aus.v9_entries_allowed == 1
    assert env_aus.v9_entries_taken == 1
    assert info_aus["v9_fee_blocked"] == 0
    _assert_info_counters(env_aus, info_aus)

    # Fallback ohne gueltiges V6-Ziel nutzt den Edge-Faktor * Roundtrip-Gebuehr.
    basis = _be_series(mid_frac=0.03)
    ohne_ziel = replace(
        basis,
        mid_long=np.full(len(basis), np.nan),
        mid_short=np.full(len(basis), np.nan),
    )
    env_ohne = _v9_env(ohne_ziel, v9_filter=True)
    ziel, _, _ = env_ohne._mid_metrics(ENTRY_IDX, 1, 3, 0)
    assert ziel is None
    roundtrip = max(env_ohne.trade_fee * env_ohne.fee_basis, 1e-9)
    erwartet_fallback = (
        env_ohne._entry_edge(ENTRY_IDX, 3, 0, 1)[3] * roundtrip)
    assert env_ohne._v9_expected_net_usd(ENTRY_IDX, 3, 0, 1) == pytest.approx(
        erwartet_fallback)


def test_v9_t11_causality():
    """V9.T11: Zukunft > idx ändert Entscheidung/Zähler nicht; idx-Mutation schon."""
    basis = _be_series(mid_frac=0.05)
    env = _v9_env(basis, v9_filter=True)
    env.idx = ENTRY_IDX
    ratio = env._v9_mr_ratio_ref(ENTRY_IDX, 0, 1)
    netto = env._v9_expected_net_usd(ENTRY_IDX, 3, 0, 1)
    block = env._v9_entry_block(ENTRY_IDX, 1, 3, 0)
    assert block == "mr"

    zukunft = _future_variant(basis, ENTRY_IDX)
    zukunft_env = _v9_env(zukunft, v9_filter=True)
    zukunft_env.idx = ENTRY_IDX
    assert zukunft_env._v9_mr_ratio_ref(
        ENTRY_IDX, 0, 1) == pytest.approx(ratio)
    assert zukunft_env._v9_expected_net_usd(
        ENTRY_IDX, 3, 0, 1) == pytest.approx(netto)
    assert zukunft_env._v9_entry_block(ENTRY_IDX, 1, 3, 0) == block

    def _entscheidung(e: KOTradingEnv):
        e.idx = ENTRY_IDX
        e.step(e.action_for_direction(1, cert_idx=3, size_idx=0))
        return (e.position, len(e.trade_log), _counters(e))

    assert _entscheidung(zukunft_env) == _entscheidung(env)
    assert env.v9_mr_blocked == 1 and env.v9_blocked_total == 1
    assert zukunft_env.v9_mr_blocked == 1
    assert zukunft_env.v9_blocked_total == 1
    assert env.position == zukunft_env.position == 0
    assert env.trade_log == zukunft_env.trade_log == []

    # Sensitivität an idx: gute Geometrie (2.286) wird durch eine Mutation
    # nur an ENTRY_IDX (Zielabstand 5 → Ratio 2.857) zum MR-Block.
    gut = _be_series(mid_frac=0.04)
    env_gut = _v9_env(gut, v9_filter=True)
    assert env_gut._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    info_gut = _enter(env_gut, cert_idx=3, size_idx=0)[4]
    assert env_gut.position == 1
    assert env_gut.v9_entries_taken == 1
    assert env_gut.v9_mr_blocked == 0
    assert info_gut["v9_entries_taken"] == 1

    mid_long = np.array(gut.mid_long, copy=True)
    mid_long[ENTRY_IDX] = float(gut.close[ENTRY_IDX]) * 1.05
    sensibel = replace(gut, mid_long=mid_long)
    env_sens = _v9_env(sensibel, v9_filter=True)
    assert env_sens._v9_mr_ratio_ref(
        ENTRY_IDX, 0, 1) > env_sens.v9_block_mr_ratio
    assert env_sens._v9_entry_block(ENTRY_IDX, 1, 3, 0) == "mr"
    info_sens = _enter(env_sens, cert_idx=3, size_idx=0)[4]
    assert env_sens.position == 0
    assert env_sens.trade_log == []
    assert env_sens.v9_mr_blocked == 1
    assert env_sens.v9_blocked_total == 1
    assert env_sens.v9_entries_allowed == 0
    assert env_sens.v9_entries_taken == 0
    _assert_info_counters(env_sens, info_sens)
    assert env_sens._v9_entry_block(ENTRY_IDX, 1, 3, 0) != \
        env_gut._v9_entry_block(ENTRY_IDX, 1, 3, 0)


# ---------------------------------------------------------------------------
# V9.004: Optionaler Cap, closed/open, Mid-Target-Vorrang
# ---------------------------------------------------------------------------
def test_v9_t6_overtrading_cap():
    """V9.T6: Cap 1 blockiert den zweiten Einstieg; Cap 0 begrenzt nicht."""
    env = _v9_env(mid_frac=0.03, v9_filter=True,
                  v9_max_trades_per_episode=1)
    info1 = _enter(env, idx=54, cert_idx=3, size_idx=0)[4]
    assert env.position == 1
    assert env.v9_entries_allowed == 1 and env.v9_entries_taken == 1
    assert info1["v9_entries_taken"] == 1
    env.step(1)  # schließt bei idx55
    assert len(env.trade_log) == 1
    assert env.trade_log[-1]["exit_reason"] == "close"

    # Cap hat Vorrang vor MR/KO/Fee, wenn das Limit erreicht ist.
    env.v9_block_mr_ratio = -1.0
    env.v9_min_ko_atr = 99.0
    env.v9_min_expected_net_usd = 1e12
    assert env._v9_entry_block(56, 1, 3, 0) == "cap"
    info2 = _enter(env, idx=56, cert_idx=3, size_idx=0)[4]
    assert env.position == 0
    assert len(env.trade_log) == 1
    assert env.filtered_entries == 1
    assert env.v9_cap_blocked == 1
    assert env.v9_blocked_total == 1
    assert env.v9_entries_allowed == 1 and env.v9_entries_taken == 1
    assert all(getattr(env, name) == 0 for name in
               ("v9_mr_blocked", "v9_ko_blocked", "v9_fee_blocked"))
    _assert_info_counters(env, info2)
    assert info2["v9_cap_blocked"] == 1

    # Cap 0 (aus): derselbe zweite Einstieg wird ausgeführt.
    frei = _v9_env(mid_frac=0.03, v9_filter=True,
                   v9_max_trades_per_episode=0)
    _enter(frei, idx=54, cert_idx=3, size_idx=0)
    assert frei.position == 1 and frei.v9_entries_taken == 1
    frei.step(1)
    assert len(frei.trade_log) == 1
    info3 = _enter(frei, idx=56, cert_idx=3, size_idx=0)[4]
    assert frei.position == 1
    assert frei.cert_idx == 3 and frei.leverage == 80.0
    assert frei.v9_entries_taken == 2
    assert frei.v9_entries_allowed == 2
    assert frei.v9_cap_blocked == 0
    assert frei.v9_blocked_total == 0
    assert info3["v9_entries_taken"] == 2
    assert info3["v9_cap_blocked"] == 0
    _assert_info_counters(frei, info3)
    frei.step(1)
    assert len(frei.trade_log) == 2


def test_v9_t7_closed_open_counters():
    """V9.T7: closed + open == len(trade_log); EOD zählt offen; reset nullt."""
    env = _v9_env(mid_frac=0.03, v9_filter=True, episode_len=61)
    _enter(env, idx=54, cert_idx=3, size_idx=0)
    env.step(1)  # Close bei idx55
    assert len(env.trade_log) == 1
    assert env.trade_log[-1]["exit_reason"] == "close"
    assert env.closed_trade_count == 1
    assert env.open_at_end_count == 0
    assert env.closed_trade_count + env.open_at_end_count == len(env.trade_log)

    _enter(env, idx=58, cert_idx=3, size_idx=0)
    assert env.position == 1
    done = False
    info = {}
    while not done:
        _obs, _reward, done, _truncated, info = env.step(0)
    assert [t["exit_reason"] for t in env.trade_log] == ["close", "eod"]
    assert env.position == 0
    assert env.closed_trade_count == 1
    assert env.open_at_end_count == 1
    assert env.closed_trade_count + env.open_at_end_count == len(env.trade_log)
    assert info["closed_trade_count"] == 1
    assert info["open_at_end_count"] == 1
    # V9 greift nur beim Einstieg; die Zähler bleiben unberührt vom EOD.
    assert env.v9_entries_allowed == 2 and env.v9_entries_taken == 2
    assert env.v9_blocked_total == 0

    env.reset(seed=0)
    assert env.closed_trade_count == 0
    assert env.open_at_end_count == 0
    assert env.trade_log == []
    assert all(getattr(env, name) == 0 for name in V9_COUNTERS)
    info_reset = env.step(0)[4]
    assert info_reset["closed_trade_count"] == 0
    assert info_reset["open_at_end_count"] == 0


def test_v9_t8_mid_target_precedence():
    """V9.T8: Mid-Target schließt vorrangig; kein V9-Block, kein BE-Stop."""
    series = _be_series(levels={55: 104.0}, mid_frac=0.03)
    env = _v9_env(series, v9_filter=True, be_trail=True)
    assert env._v9_entry_block(ENTRY_IDX, 1, 3, 0) is None
    _enter(env, idx=54, cert_idx=3, size_idx=0)
    assert env.position == 1
    assert env.mid_target_active is True
    assert env.entry_mid_target == pytest.approx(103.0)
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.v9_entries_allowed == 1 and env.v9_entries_taken == 1

    info = env.step(0)[4]  # Close von idx55 = 104 erreicht das Ziel 103
    assert env.position == 0
    assert len(env.trade_log) == 1
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    assert trade["exit_idx"] == 55
    assert trade["mid_exit"] is True
    assert trade["be_armed"] is False and trade["be_stop_hit"] is False
    assert trade["v9_filter"] is True
    assert env.mid_exit_count == 1
    assert info["trade_count"] == 1
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    assert env.ko_count == 0
    assert all(getattr(env, name) == 0 for name in V9_BLOCK_COUNTERS)
    assert env.v9_blocked_total == 0
    assert env.v9_entries_allowed == 1 and env.v9_entries_taken == 1
    _assert_info_counters(env, info)
