"""A29 Paket 2/3: Verhältnis-Features im State (T29.10–T29.16, T29.20–T29.25).

Der Ratio-Block ist opt-in (``ratio_features=True``, +8 Werte am Ende der
Observation). Legacy/v6 ohne das Flag bleiben bit-identisch (P0-Golden).
Handwerte werden aus der deterministischen Serie aus :mod:`helpers`
gerechnet (Stake 200 $, Round-Trip 20 $, ``ENTRY_IDX=41``).
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from env import KOTradingEnv
from helpers import make_series

ENTRY_IDX = 41


def _pool():
    series = make_series()
    return [(series, 0, len(series) - 1)]


def _env(ratio: bool = False, **kwargs):
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       mid_mode="v6", ratio_features=ratio, **kwargs)
    env.reset(seed=0)
    return env


def _atr(series, idx):
    return max(float(series.close[idx]) * abs(float(series.market[idx, 3])) / 100.0, 1e-9)


def test_t2910_legacy_identitaet_ohne_ratio():
    """T29.10: ratio aus → Dims 60 (legacy) / 68 (v6) und Werte wie Bestand."""
    pool = _pool()
    legacy = KOTradingEnv(series_pool=pool, profiles=("ml4t",), mid_mode="legacy")
    v6 = KOTradingEnv(series_pool=pool, profiles=("ml4t",), mid_mode="v6")
    assert legacy.obs_dim == 60 and v6.obs_dim == 68
    obs_legacy, _ = legacy.reset(seed=0)
    obs_v6, _ = v6.reset(seed=0)
    assert obs_legacy.shape == (60,) and obs_v6.shape == (68,)
    # v6-Präfix == legacy, v6-Block am Reset-Index 0 ist Null.
    np.testing.assert_array_equal(obs_v6[:60], obs_legacy)
    np.testing.assert_array_equal(obs_v6[60:], np.zeros(8, np.float32))

    # Explizites False == Default (kein Flag), mit Ratio = Basis + 8.
    aus = _env(ratio=False)
    obs_aus, _ = aus.reset(seed=0)
    np.testing.assert_array_equal(obs_aus, obs_v6)
    an = _env(ratio=True)
    assert an.obs_dim == 76
    obs_an, _ = an.reset(seed=0)
    assert obs_an.shape == (76,)
    np.testing.assert_array_equal(obs_an[:68], obs_v6)


def test_t2911_handwerte_ratio_block():
    """T29.11: alle 8 Ratio-Werte formelgenau bei ENTRY_IDX (Long 22x)."""
    env = _env(ratio=True)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)  # 22x, voller Stake
    price = float(series.close[ENTRY_IDX])
    atr = _atr(series, ENTRY_IDX)
    ziel = float(series.mid_long[ENTRY_IDX])
    ko_dist = price * (1.0 / 22.0 + env.ko_buffer)
    fee_rt = 20.0
    mid_dist = abs(ziel - price)
    mid_usd = mid_dist * 22.0 * 200.0 / price
    sma_usd = abs(float(series.sma38[ENTRY_IDX] - series.sma80[ENTRY_IDX])) * 22.0 * 200.0 / price

    raw = env._ratio_features(ENTRY_IDX)
    assert raw["ko_atr_ratio"] == pytest.approx(ko_dist / atr)
    assert raw["mid_rest_atr"] == pytest.approx(mid_dist / atr)
    assert raw["mid_rest_fees"] == pytest.approx(mid_usd / fee_rt)
    assert raw["sma_rest_fees"] == pytest.approx(sma_usd / fee_rt)
    # Unrealisierter PnL am Einstieg = 0 → Restweg-Fees == Mitte-Rest-Fees.
    assert raw["rest_minus_pnl_fees"] == pytest.approx(mid_usd / fee_rt)
    assert raw["hold_norm"] == pytest.approx(0.0)
    assert raw["drawdown"] == pytest.approx(0.0)
    assert raw["mid_progress"] == pytest.approx(0.0)

    block = env._observation()[-8:]
    assert block[0] == pytest.approx(min(ko_dist / atr / 10.0, 2.0))
    assert block[1] == pytest.approx(min(mid_dist / atr / 10.0, 20.0) if False else min(mid_dist / atr / 10.0, 2.0))
    assert block[2] == pytest.approx(min(mid_usd / fee_rt, 20.0))
    assert block[3] == pytest.approx(min(sma_usd / fee_rt, 20.0))
    assert block[4] == pytest.approx(np.clip(mid_usd / fee_rt, -20.0, 20.0))
    assert block[5] == pytest.approx(0.0)
    assert block[6] == pytest.approx(0.0)
    assert block[7] == pytest.approx(0.0)
    assert np.isfinite(env._observation()).all()


def test_t2912_kausalitaet_ratio_block():
    """T29.12: Manipulation aller Bars nach k ändert die Obs bei k nicht."""
    k = ENTRY_IDX
    env1 = _env(ratio=True)
    env1.reset(seed=0)
    env1.idx = k
    assert env1._open_position(k, 1, 0, 0)
    obs_vorher = env1._observation().copy()

    series2 = replace(env1.series)
    # Kopien der veränderbaren Arrays nach k massiv manipulieren.
    for feld in ("close", "high", "low", "open"):
        arr = np.array(getattr(series2, feld), dtype=float)
        arr[k + 1:] = arr[k + 1:] * 3.0 + 500.0
        setattr(series2, feld, arr)
    market = np.array(series2.market, dtype=np.float32)
    market[k + 1:] = 9.0
    series2 = replace(series2, market=market)
    for feld in ("mid_long", "mid_short", "sma38", "sma80", "mid"):
        arr = np.array(getattr(series2, feld), dtype=float)
        arr[k + 1:] = 9999.0
        setattr(series2, feld, arr.astype(np.float32) if feld in ("sma38", "sma80", "mid") else arr)

    env2 = KOTradingEnv(series_pool=[(series2, 0, len(series2) - 1)],
                        profiles=("ml4t",), mid_mode="v6", ratio_features=True,
                        seed=0, random_start=False)
    env2.reset(seed=0)
    env2.idx = k
    assert env2._open_position(k, 1, 0, 0)
    np.testing.assert_array_equal(env2._observation(), obs_vorher)


def test_t2913_reset_loescht_ratio_und_positionsstand():
    """T29.13: reset() setzt Holding/Peak/DD/Zähler/Cert-Zähler zurück."""
    env = _env(ratio=True)
    env.reset(seed=0)
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    env.equity = env.initial_cash * 0.5
    env.peak = env.initial_cash
    env.holding = 17
    env.step(0)
    obs, _ = env.reset(seed=0)
    assert env.holding == 0
    assert env.peak == env.initial_cash
    assert env.prev_dd == 0.0
    assert env.current_drawdown == 0.0
    assert env.closed_trade_count == 0 and env.open_at_end_count == 0
    assert env.cert_entry_counts == [0] * env.n_certs
    assert env.entry_mr_ratio == 0.0
    assert env.entry_expected_net_usd == 0.0
    assert env.min_ko_dist_atr == 999.0
    assert env.max_mid_proximity == 0.0
    assert obs.shape == (76,)


def test_t2914_mr_only_sma_ratio_informativ_kein_exit():
    """T29.14: mr_only nullt Legacy-SMA-Felder, Ratio liefert sma_rest_fees."""
    env = _env(ratio=True, mr_only=True)
    env.reset(seed=0)
    series = env.series
    # Index mit nichtverschwindendem SMA-Spread und ohne Cross-Exit suchen.
    spread = np.abs(series.sma38 - series.sma80)
    idx = int(np.argmax(spread > 1e-6))
    assert float(series.sma38[idx] - series.sma80[idx]) != 0.0
    env.idx = idx
    obs = env._observation()
    basis = 8 + 7  # 1 Profil-Signalblock + Marktfeatures
    assert obs[basis + 16] == pytest.approx(0.0)   # spread_norm (mr_only)
    assert obs[basis + 17] == pytest.approx(0.0)   # spread_change
    assert obs[basis + 18] == pytest.approx(0.0)   # sma_cross
    assert obs[basis + 24] == pytest.approx(0.0)   # sma_room_fees (legacy)
    raw = env._ratio_features(idx)
    assert raw["sma_rest_fees"] > 0.0
    # Kein SMA-Cross-Exit unter mr_only (auch mit Ratio-Block).
    env2 = _env(ratio=True, mr_only=True)
    env2.reset(seed=0)
    env2.idx = ENTRY_IDX
    assert env2._open_position(ENTRY_IDX, 1, 0, 0)
    kreuz_idx = [i for i in range(ENTRY_IDX + 1, len(env2.series))
                 if int(env2.series.sma_cross[i]) != 0]
    if kreuz_idx:
        env2.idx = kreuz_idx[0]
        env2.step(0)
        assert all(t["exit_reason"] != "sma_cross" for t in env2.trade_log)


def test_t2915_flat_proxy_und_offener_80x():
    """T29.15: flat = 30x-Proxy; offen 80x skaliert Fees exakt mit 80/22."""
    env = _env(ratio=True)
    env.reset(seed=0)
    series = env.series
    price = float(series.close[ENTRY_IDX])
    atr = _atr(series, ENTRY_IDX)
    # Flat: 30x-Proxy (cert_leverages[min(1, n-1)]), Stake 200 $.
    raw_flat = env._ratio_features(ENTRY_IDX)
    ko_proxy = price * (1.0 / 30.0 + env.ko_buffer)
    assert raw_flat["ko_atr_ratio"] == pytest.approx(ko_proxy / atr)
    assert raw_flat["hold_norm"] == pytest.approx(0.0)
    assert raw_flat["mid_progress"] == pytest.approx(0.0)

    # Offen 22x vs. 80x an derselben Bar (PnL am Einstieg 0).
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    raw22 = env._ratio_features(ENTRY_IDX)
    env._close_position(ENTRY_IDX, reason="close")
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 3, 0)
    raw80 = env._ratio_features(ENTRY_IDX)
    assert raw80["mid_rest_fees"] == pytest.approx(raw22["mid_rest_fees"] * (80.0 / 22.0))
    assert raw80["rest_minus_pnl_fees"] == pytest.approx(
        raw22["rest_minus_pnl_fees"] * (80.0 / 22.0))
    assert raw80["sma_rest_fees"] == pytest.approx(raw22["sma_rest_fees"] * (80.0 / 22.0))


# ---------------------------------------------------------------------------
# Paket 3 (T29.20–T29.25): Schein-Wahl & Reward — Bestand verifizieren
# ---------------------------------------------------------------------------
def test_t2920_action_schein_roundtrips():
    """T29.20: direction × cert_idx dekodiert exakt auf [22,30,60,80]."""
    env = _env(ratio=True)
    erwartet = [22.0, 30.0, 60.0, 80.0]
    for direction in (1, -1):
        for cert_idx in range(4):
            aktion = env.action_for_direction(direction, cert_idx=cert_idx, size_idx=0)
            kind, richtung, cert, size = env._decode_action(aktion)
            assert kind == "entry" and richtung == direction
            assert cert == cert_idx and size == 0
            assert env.cert_leverages[cert] == pytest.approx(erwartet[cert_idx])


def test_t2921_zaehlung_und_trade_log():
    """T29.21: 4 Scheine → cert_entry_counts [1,1,1,1] und Log-Felder passend."""
    env = _env(ratio=True)
    env.reset(seed=0)
    env.idx = ENTRY_IDX
    for cert_idx in range(4):
        assert env._open_position(ENTRY_IDX, 1, cert_idx, 0)
        env._close_position(ENTRY_IDX, reason="close")
        env.idx = ENTRY_IDX
    assert env.cert_entry_counts == [1, 1, 1, 1]
    assert sum(env.cert_entry_counts) == len(env.trade_log) == 4
    for cert_idx, trade in enumerate(env.trade_log):
        assert trade["cert_idx"] == cert_idx
        assert trade["leverage"] == pytest.approx(env.cert_leverages[cert_idx])
        assert trade["requested_leverage"] == pytest.approx(env.cert_leverages[cert_idx])
        assert trade["requested_cert_idx"] == cert_idx


def test_t2922_cert_block_im_state():
    """T29.22: Cert-Block (5 Werte/Schein) formelgenau im flachen State."""
    env = _env(ratio=True)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    price = float(series.close[ENTRY_IDX])
    atr = _atr(series, ENTRY_IDX)
    mid = float(series.mid[ENTRY_IDX])  # Legacy-Mitte wie im Cert-Block
    obs = env._observation()
    cert_block = obs[15 + 25:15 + 25 + 20]
    erwartet_netto = []
    for i, lev in enumerate(env.cert_leverages):
        dist_pct = 1.0 / lev + env.ko_buffer
        dist_atr = price * dist_pct / atr
        ratio = abs(price - mid) / (price * dist_pct)
        expected_net = abs(price - mid) * lev * env.position_size / price - 20.0
        erwartet_netto.append(expected_net)
        werte = cert_block[5 * i:5 * i + 5]
        assert werte[0] == pytest.approx(np.clip(lev / 100.0, 0.0, 1.5))
        assert werte[1] == pytest.approx(np.clip(dist_pct * 10.0, 0.0, 2.0))
        assert werte[2] == pytest.approx(np.clip(dist_atr / 10.0, 0.0, 2.0))
        assert werte[3] == pytest.approx(np.clip(ratio / 5.0, 0.0, 3.0))
        assert werte[4] == pytest.approx(np.clip(expected_net / 20.0 / 10.0, -1.0, 3.0))
    assert erwartet_netto == sorted(erwartet_netto)


def test_t2923_gebuehren_und_netto():
    """T29.23: Round-Trip 20 $ (10 $/Order), Netto = Gross − Fees, centgenau."""
    for size_idx, stake in ((0, 200.0), (1, 100.0)):
        env = _env(ratio=True)
        env.reset(seed=0)
        series = env.series
        env.idx = ENTRY_IDX
        assert env._open_position(ENTRY_IDX, 1, 0, size_idx)
        entry = float(series.close[ENTRY_IDX])
        exit_idx = ENTRY_IDX + 5
        env.idx = exit_idx
        env._close_position(exit_idx, reason="close")
        trade = env.trade_log[-1]
        exit_preis = float(series.close[exit_idx])
        gross = 1 * stake * 22.0 * (exit_preis / entry - 1.0)
        assert trade["fees_usd"] == pytest.approx(20.0, abs=1e-9)
        assert trade["gross_pnl_usd"] == pytest.approx(gross, rel=1e-9, abs=1e-9)
        assert trade["net_pnl_usd"] == pytest.approx(gross - 20.0, rel=1e-9, abs=1e-9)


def test_t2924_ratio_shaping_bonus_grenzfaelle():
    """T29.24: Bonus nur bei Ziel-Exit mit Netto > Round-Trip-Fee (20 $)."""
    # Fall 1: 80x, Netto > 20 $ → Bonusformel exakt (Muster T2.7).
    rewards = []
    for target_bonus in (0.0, 0.2):
        env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",), mid_mode="v6",
                           seed=0, random_start=False, target_bonus=target_bonus,
                           min_mr_ko_ratio=0.02)
        env.reset(seed=0)
        env.idx = ENTRY_IDX
        assert env._open_position(ENTRY_IDX, 1, 3, 0)
        env.idx = ENTRY_IDX + 1
        _, reward, _, _, _ = env.step(0)
        rewards.append(reward)
        trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    fee_rt = 20.0
    assert trade["net_pnl_usd"] > fee_rt
    boost = 1.0 + 0.25 * max(0.0, trade["entry_mr_ratio"] - 0.02)
    erwartet = 0.2 * min(1.0, trade["net_pnl_usd"] / fee_rt) * boost
    assert erwartet > 0.0
    assert rewards[1] - rewards[0] == pytest.approx(erwartet, rel=1e-9, abs=1e-12)

    # Fall 2: 22x an derselben Bar → Ziel-Exit mit Netto <= 20 $ → kein Bonus.
    rewards2 = []
    for target_bonus in (0.0, 0.2):
        env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",), mid_mode="v6",
                           seed=0, random_start=False, target_bonus=target_bonus,
                           min_mr_ko_ratio=0.02)
        env.reset(seed=0)
        env.idx = ENTRY_IDX
        assert env._open_position(ENTRY_IDX, 1, 0, 0)
        env.idx = ENTRY_IDX + 1
        _, reward, _, _, _ = env.step(0)
        rewards2.append(reward)
        trade2 = env.trade_log[-1]
    assert trade2["exit_reason"] == "mid_target"
    assert trade2["net_pnl_usd"] <= fee_rt
    assert rewards2[1] - rewards2[0] == pytest.approx(0.0, abs=1e-12)


def _ko_env(direction: int, ko_event_penalty: float):
    """Env mit manipulierter nächster Bar, die den KO der Richtung auslöst."""
    series = make_series()
    entry = float(series.close[ENTRY_IDX])
    lev = 22.0
    ko_level = entry * (1.0 - direction * (1.0 / lev + 0.005))
    high = np.array(series.high, dtype=float)
    low = np.array(series.low, dtype=float)
    if direction > 0:
        low[ENTRY_IDX + 1] = ko_level - 1.0
    else:
        high[ENTRY_IDX + 1] = ko_level + 1.0
    series = replace(series, high=high, low=low)
    env = KOTradingEnv(series_pool=[(series, 0, len(series) - 1)],
                       profiles=("ml4t",), mid_mode="v6", seed=0,
                       random_start=False, ko_event_penalty=ko_event_penalty)
    env.reset(seed=0)
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, direction, 0, 0)
    return env, ko_level


def test_t2925_ko_richtung_long_short():
    """T29.25: Long-KO über Low, Short-KO über High; Strafe exakt −Penalty."""
    for direction in (1, -1):
        rewards = []
        for penalty in (0.0, 0.5):
            env, ko_level = _ko_env(direction, penalty)
            _, reward, _, _, _ = env.step(0)
            rewards.append(reward)
            trade = env.trade_log[-1]
            assert trade["exit_reason"] == "knockout"
            assert trade["knockout"] is True
            assert env.ko_count == 1
            # KO-Verlust = voller Einsatz zzgl. Eintrittsgebühr (kein Exit-Fee).
            assert trade["gross_pnl_usd"] == pytest.approx(-200.0)
            assert trade["fees_usd"] == pytest.approx(10.0)
            assert trade["net_pnl_usd"] == pytest.approx(-210.0)
            assert trade["ko_level"] == pytest.approx(ko_level)
        # Nur der Event-Penalty-Term unterscheidet die beiden Rewards.
        assert rewards[0] - rewards[1] == pytest.approx(0.5, abs=1e-12)


def test_t2916_clipping_robustheit():
    """T29.16: ATR→0 / Extremwerte → Obs endlich und an den Clip-Grenzen."""
    env = _env(ratio=True)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    # ATR auf 0 zwingen (Marktspalte 3) und Ziel/SMA extrem entfernen.
    market = np.array(series.market, dtype=np.float32)
    market[ENTRY_IDX, 3] = 0.0
    series2 = replace(series, market=market)
    mid_long = np.array(series.mid_long, dtype=float)
    mid_long[ENTRY_IDX] = float(series.close[ENTRY_IDX]) + 100000.0
    sma38 = np.array(series.sma38, dtype=np.float32)
    sma38[ENTRY_IDX] = float(series.close[ENTRY_IDX]) + 100000.0
    series2 = replace(series2, mid_long=mid_long, sma38=sma38)
    env2 = KOTradingEnv(series_pool=[(series2, 0, len(series2) - 1)],
                        profiles=("ml4t",), mid_mode="v6", ratio_features=True,
                        seed=0, random_start=False)
    env2.reset(seed=0)
    env2.idx = ENTRY_IDX
    assert env2._open_position(ENTRY_IDX, 1, 0, 0)
    raw = env2._ratio_features(ENTRY_IDX)
    for wert in raw.values():
        assert np.isfinite(wert)
    obs = env2._observation()
    assert np.isfinite(obs).all()
    block = obs[-8:]
    assert block[0] == pytest.approx(2.0)    # ko_atr_ratio/10 geclippt
    assert block[1] == pytest.approx(2.0)    # mid_rest_atr/10 geclippt
    assert block[2] == pytest.approx(20.0)   # mid_rest_fees geclippt
    assert block[3] == pytest.approx(20.0)   # sma_rest_fees geclippt
    assert block[4] == pytest.approx(20.0)   # rest_minus_pnl_fees geclippt


def test_t2917_ratio_spaetere_bar_handwerte():
    """G2: Ratio-Semantik an Bar Entry+1 nach einem echten Schritt (Handwerte).

    Long 22× bei ENTRY_IDX eröffnet, ein Schritt (hold) nach Bar 42:
    Restweg gegen das *fixierte* Einstiegsziel, unrealisierter PnL zum
    Kurs von Bar 42, Haltedauer 1, Fortschritt 1 (Kurs am/über dem Ziel).
    """
    env = _env(ratio=True, episode_len=None)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    entry = float(series.close[ENTRY_IDX])
    ziel = float(series.mid_long[ENTRY_IDX])
    ko_level = entry * (1.0 - (1.0 / 22.0 + env.ko_buffer))
    env.step(0)  # hält die Position; danach steht die Env auf Bar 42
    idx = ENTRY_IDX + 1
    assert env.idx == idx and env.position == 1 and env.holding == 1

    price = float(series.close[idx])
    atr = _atr(series, idx)
    assert price >= ziel  # Fortschritt-Definition: Ziel erreicht
    mid_usd = abs(ziel - price) * 22.0 * 200.0 / price
    unreal = 200.0 * 22.0 * (price / entry - 1.0)
    sma_usd = (abs(float(series.sma38[idx] - series.sma80[idx]))
               * 22.0 * 200.0 / price)
    equity = 10000.0 - 200.0 - 10.0 + max(0.0, 200.0 + unreal)

    raw = env._ratio_features(idx)
    assert raw["ko_atr_ratio"] == pytest.approx((price - ko_level) / atr)
    assert raw["mid_rest_atr"] == pytest.approx(abs(ziel - price) / atr)
    assert raw["mid_rest_fees"] == pytest.approx(mid_usd / 20.0)
    assert raw["sma_rest_fees"] == pytest.approx(sma_usd / 20.0)
    assert raw["rest_minus_pnl_fees"] == pytest.approx((mid_usd - unreal) / 20.0)
    assert raw["hold_norm"] == pytest.approx(0.01)
    peak = max(10000.0, equity)  # Schritt hebt den Peak auf die neue Equity
    assert raw["drawdown"] == pytest.approx(1.0 - equity / peak)
    assert raw["mid_progress"] == pytest.approx(1.0)

    block = env._observation()[-8:]
    assert block[5] == pytest.approx(0.01)
    assert block[6] == pytest.approx(np.clip(1.0 - equity / peak, 0.0, 1.0))
    assert block[7] == pytest.approx(1.0)
