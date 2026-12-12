"""V6-Integration der KO-Umgebung (A13 / P2, Tests T2.1–T2.13).

Geprüft wird die neue Mean-Reversion-Mitte aus :mod:`mid_targets` in
``KOTradingEnv``: Serienfelder, Obs-Dim/Block (+8), fixiertes Ziel je Trade,
``mid_target``-Exit inklusive Gebühren, Ratio-Shaping, richtungsabhängiger
Edge-Filter, ``mid_ratio_no_block``, drei Größen-Tiers, Trade-Log-Felder,
Zähler und BC-Warmstart. Der Legacy-Modus bleibt bit-identisch (P0-Golden).

Alle Szenarien laufen auf der deterministischen Serie aus :mod:`helpers`
(``seed=0``, ``random_start=False``); Golden-Werte der Basislinie werden aus
:mod:`test_env_baseline` importiert, um doppelte Konstanten zu vermeiden.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

import env as env_mod
from env import MARKET_DIM, KOTradingEnv, SeriesData, build_series
from helpers import make_series
from test_env_baseline import (
    ENTRY_EDGE_GOLDEN,
    EPISODE_EQUITY,
    EPISODE_FEES,
    EPISODE_NET_PNL,
    EPISODE_SIGNATUR,
    EPISODE_TRADES,
)

# Einstieg bei Index 41 (erstes gültiges Fenster nach den Kreuzungen 38/41).
ENTRY_IDX = 41
# Long-Ziel 99.8748 wird beim Close von Index 42 überschritten.
LONG_HIT_IDX = 42
# Short-Ziel 98.7761 wird erst beim Close von Index 74 erreicht.
SHORT_HIT_IDX = 74


def _pool(profiles=("ml4t",)):
    series = make_series(profiles=profiles)
    return [(series, 0, len(series) - 1)]


def _env(mid_mode: str = "v6", **kwargs) -> KOTradingEnv:
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       mid_mode=mid_mode, **kwargs)
    env.reset(seed=0)
    return env


def _atr_fraction(series: SeriesData, idx: int) -> float:
    """ATR als Preisbruchteil (Spalte 3 der Marktfeatures, wie im Env)."""
    return abs(float(series.market[idx, 3])) / 100.0


def test_t21_seriesdata_v6_felder_defaults_und_build_series(monkeypatch):
    """T2.1: Felder defaulten auf ``None``; ``build_series`` füllt sie überall."""
    leer = SeriesData(
        ticker="X", timeframe="1Hour",
        t_ns=np.zeros(3, dtype=np.int64),
        open=np.zeros(3), high=np.zeros(3), low=np.zeros(3),
        close=np.zeros(3), volume=np.zeros(3),
        market=np.zeros((3, MARKET_DIM), dtype=np.float32),
        sma38=np.zeros(3, dtype=np.float32), sma80=np.zeros(3, dtype=np.float32),
        mid=np.zeros(3, dtype=np.float32), sma_cross=np.zeros(3, dtype=np.int8),
    )
    for feld in ("mid_long", "mid_short", "mid_ext_idx_long",
                 "mid_ext_idx_short", "mid_window_start"):
        assert getattr(leer, feld) is None

    # Modell-/Signalaufbau überspringen: hier zählt nur die Serienannotation.
    monkeypatch.setattr(env_mod, "_signals_for_profile", lambda *a, **k: {})
    # A29 M1: build_series ist default fail-closed; dieser Bestandstest prüft
    # bewusst den explizit deaktivierten Legacy-Fallback.
    serien = build_series(env_mod.DEFAULT_DATA_ROOT, profiles=("ml4t",),
                          timeframes=("1Hour",),
                          fail_on_missing_signals=False)
    assert serien
    for s in serien.values():
        assert s.mid_long is not None and s.mid_short is not None
        assert s.mid_ext_idx_long is not None and s.mid_ext_idx_short is not None
        assert s.mid_window_start is not None
        for feld in ("mid_long", "mid_short", "mid_ext_idx_long",
                     "mid_ext_idx_short", "mid_window_start"):
            assert len(getattr(s, feld)) == len(s)

    # Stichprobe gegen die Referenzfunktion aus P1.
    from mid_targets import mr_mid_targets
    probe = next(iter(serien.values()))
    referenz = mr_mid_targets(probe.high, probe.low, probe.close, probe.sma_cross)
    np.testing.assert_allclose(probe.mid_long, referenz.mid_long,
                               rtol=0.0, atol=0.0, equal_nan=True)
    np.testing.assert_allclose(probe.mid_short, referenz.mid_short,
                               rtol=0.0, atol=0.0, equal_nan=True)
    np.testing.assert_array_equal(probe.mid_ext_idx_long, referenz.ext_idx_long)
    np.testing.assert_array_equal(probe.mid_ext_idx_short, referenz.ext_idx_short)
    np.testing.assert_array_equal(probe.mid_window_start, referenz.window_start)


def test_t22_obs_dim_v6_und_legacy():
    """T2.2: ``v6`` erweitert die Obs um 8; ``legacy`` behält die P0-Werte."""
    faelle = [
        (("ml4t",), 60, 49),
        (("ml4t", "baseline", "sma_auto"), 76, 65),
    ]
    for profiles, legacy_erwartet, legacy_layout_erwartet in faelle:
        pool = _pool(profiles)
        v6 = KOTradingEnv(series_pool=pool, profiles=profiles, mid_mode="v6")
        assert v6.obs_dim == legacy_erwartet + 8
        assert v6.mid_obs_dim == 8
        assert v6.observation_space.shape == (legacy_erwartet + 8,)
        obs, _ = v6.reset(seed=0)
        assert obs.shape == (legacy_erwartet + 8,)

        legacy = KOTradingEnv(series_pool=pool, profiles=profiles,
                              mid_mode="legacy")
        assert legacy.obs_dim == legacy_erwartet
        assert legacy.observation_space.shape == (legacy_erwartet,)

        layout = KOTradingEnv(series_pool=pool, profiles=profiles,
                              mid_mode="legacy", legacy_obs_layout=True)
        assert layout.obs_dim == legacy_layout_erwartet

    with pytest.raises(ValueError):
        KOTradingEnv(series_pool=_pool(), profiles=("ml4t",), mid_mode="v7")


def test_t23_obs_block_acht_werte():
    """T2.3: Der V6-Block hängt 8 Werte an, der Legacy-Präfix bleibt gleich."""
    legacy = _env("legacy", episode_len=None)
    v6 = _env("v6", episode_len=None)
    obs_legacy, _ = legacy.reset(seed=0)
    obs_v6, _ = v6.reset(seed=0)
    assert v6.idx == legacy.idx == 0
    np.testing.assert_array_equal(obs_v6[:legacy.obs_dim], obs_legacy)
    np.testing.assert_array_equal(obs_v6[legacy.obs_dim:], np.zeros(8, np.float32))

    env = _env("v6", episode_len=None)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    ziel = float(series.mid_long[ENTRY_IDX])
    price = float(series.close[ENTRY_IDX])
    atr = price * _atr_fraction(series, ENTRY_IDX)
    ko_dist = price * (1.0 / 22.0 + env.ko_buffer)
    block = env._observation()[-8:]

    assert block[0] == pytest.approx(1.0)                     # Ziel aktiv
    assert block[1] == pytest.approx(min(abs(ziel - price) / atr / 10.0, 2.0))
    assert block[2] == pytest.approx(1.0)                     # voller Restweg
    assert block[3] == pytest.approx(0.0)                     # noch kein Fortschritt
    assert block[4] == pytest.approx(abs(ziel - price) / ko_dist / 5.0)
    assert block[5] == pytest.approx(
        (200.0 * 22.0 * (ziel / price - 1.0) - 20.0) / 200.0)
    assert block[6] == pytest.approx(1.0)                     # Long
    prev_price = float(series.close[ENTRY_IDX - 1])
    erwartet = np.sign(abs(ziel - price) - abs(ziel - prev_price))
    assert block[7] == pytest.approx(erwartet)


def test_t24_ziel_wird_beim_einstieg_fixiert():
    """T2.4: Long/Short übernehmen ihr richtungsabhängiges V6-Ziel."""
    env = _env("v6", episode_len=None)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX

    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    ziel_long = float(series.mid_long[ENTRY_IDX])
    entry = float(series.close[ENTRY_IDX])
    assert env.mid_target_active is True
    assert env.entry_mid_target == pytest.approx(ziel_long)
    assert env.entry_mid_target != pytest.approx(float(series.mid[ENTRY_IDX]))
    assert env.entry_mid_distance_pct == pytest.approx(
        abs(ziel_long - entry) / entry)
    ko_dist = entry * (1.0 / 22.0 + env.ko_buffer)
    assert env.entry_mr_ratio == pytest.approx(abs(ziel_long - entry) / ko_dist)
    assert env.entry_expected_net_usd == pytest.approx(
        200.0 * 22.0 * (ziel_long / entry - 1.0) - 20.0)
    assert env.mid_target_entries == 1

    env._close_position(ENTRY_IDX, reason="close")
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, -1, 0, 0)
    ziel_short = float(series.mid_short[ENTRY_IDX])
    assert env.mid_target_active is True
    assert env.entry_mid_target == pytest.approx(ziel_short)
    assert env.entry_mid_target < entry
    assert env.mid_target_entries == 2


def test_t25_ohne_fenster_kein_aktives_ziel():
    """T2.5: Ohne gültiges Fenster bleibt ``mid_target_active`` False."""
    basis = make_series()
    ohne = replace(
        basis,
        mid_long=np.full(len(basis), np.nan),
        mid_short=np.full(len(basis), np.nan),
        mid_ext_idx_long=np.full(len(basis), -1, dtype=np.int64),
        mid_ext_idx_short=np.full(len(basis), -1, dtype=np.int64),
        mid_window_start=np.full(len(basis), -1, dtype=np.int64),
    )
    env = KOTradingEnv(series_pool=[(ohne, 0, len(ohne) - 1)],
                       profiles=("ml4t",), mid_mode="v6",
                       mean_revert_target=True, seed=0, random_start=False)
    env.reset(seed=0)
    assert env._mid_target_for(ENTRY_IDX, 1) is None
    assert env._mid_target_for(ENTRY_IDX, -1) is None
    assert env._mid_target_price(ENTRY_IDX, 1) == float(ohne.mid[ENTRY_IDX])

    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 0, 0)
    assert env.mid_target_active is False
    assert env.entry_mid_target == 0.0
    assert env.entry_mid_distance_pct == 0.0
    assert env.mid_target_entries == 0
    assert env._observation()[-8:][0] == pytest.approx(0.0)

    # Trotz steigender Kurse und gesetztem mean_revert_target kein V6-Exit.
    env.idx = LONG_HIT_IDX
    env.step(0)
    assert all(t["exit_reason"] != "mid_target" for t in env.trade_log)
    assert env.mid_exit_count == 0


def test_t26_mid_target_exit_mit_gebuehren_und_zaehlern():
    """T2.6: Exit am fixierten Ziel, Grund ``mid_target``, Gebühren 1x Exit."""
    env = _env("v6", episode_len=None)
    env.reset(seed=0)
    series = env.series
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 3, 0)   # 80x, damit netto > 0

    env.idx = LONG_HIT_IDX
    _, reward, done, _, _ = env.step(0)
    assert not done
    trade = env.trade_log[-1]
    ziel = float(series.mid_long[ENTRY_IDX])
    exit_preis = float(series.close[LONG_HIT_IDX])
    assert exit_preis >= ziel
    assert trade["exit_reason"] == "mid_target"
    assert trade["mid_exit"] is True
    assert trade["exit_idx"] == LONG_HIT_IDX
    assert trade["exit_price"] == pytest.approx(exit_preis)
    assert trade["entry_mid_target"] == pytest.approx(ziel)
    assert trade["fees_usd"] == pytest.approx(env.trade_fee * 2.0)
    assert trade["mid_rest_frac_at_exit"] == pytest.approx(1.0)
    assert trade["max_mid_proximity"] == pytest.approx(1.0)
    assert env.mid_exit_count == 1
    assert env.position == 0
    assert np.isfinite(reward)

    # Short-Symmetrie: Ziel unter dem Einstieg, Exit bei Index 74.
    short = _env("v6", episode_len=None)
    short.reset(seed=0)
    short.idx = ENTRY_IDX
    assert short._open_position(ENTRY_IDX, -1, 3, 0)
    short.idx = SHORT_HIT_IDX
    short.step(0)
    trade_short = short.trade_log[-1]
    assert trade_short["exit_reason"] == "mid_target"
    assert float(series.close[SHORT_HIT_IDX]) <= float(series.mid_short[ENTRY_IDX])
    assert trade_short["fees_usd"] == pytest.approx(short.trade_fee * 2.0)
    assert short.mid_exit_count == 1

    # Mit vorherigem Partial-Take: Entry + Partial + 1x Exit, Rest 0.5.
    teile = _env("v6", episode_len=None, partial_target=True,
                 partial_fraction=0.5, partial_ko_multiple=0.15)
    teile.reset(seed=0)
    teile.idx = ENTRY_IDX
    assert teile._open_position(ENTRY_IDX, 1, 3, 0)
    assert teile.partial_target_price < float(series.mid_long[ENTRY_IDX])
    teile.idx = LONG_HIT_IDX
    teile.step(0)
    trade_teile = teile.trade_log[-1]
    assert trade_teile["partial_done"] is True
    assert trade_teile["exit_reason"] == "mid_target"
    assert trade_teile["fees_usd"] == pytest.approx(teile.trade_fee * 3.0)
    assert trade_teile["mid_rest_frac_at_exit"] == pytest.approx(0.5)
    assert teile.mid_exit_count == 1


def test_t27_ratio_shaping_belohnt_ziel_exit():
    """T2.7: ``mid_target``-Exits erhalten den Ratio-Bonus (target_bonus)."""
    belohnt = _env("v6", episode_len=None, target_bonus=0.2,
                   min_mr_ko_ratio=0.02)
    neutral = _env("v6", episode_len=None, target_bonus=0.0,
                   min_mr_ko_ratio=0.02)
    rewards = []
    for env in (neutral, belohnt):
        env.reset(seed=0)
        env.idx = ENTRY_IDX
        assert env._open_position(ENTRY_IDX, 1, 3, 0)
        env.idx = LONG_HIT_IDX
        _, reward, _, _, _ = env.step(0)
        rewards.append(reward)
        assert env.trade_log[-1]["exit_reason"] == "mid_target"

    trade = belohnt.trade_log[-1]
    fee_rt = belohnt.trade_fee * belohnt.fee_basis
    boost = 1.0 + belohnt.mr_ratio_bonus * max(
        0.0, trade["entry_mr_ratio"] - belohnt.min_mr_ko_ratio)
    erwartet = belohnt.target_bonus * min(
        1.0, trade["net_pnl_usd"] / fee_rt) * boost
    assert erwartet > 0.0
    assert rewards[1] - rewards[0] == pytest.approx(erwartet, rel=1e-9, abs=1e-12)


def test_t28_entry_edge_richtungsabhaengig_und_legacy_golden():
    """T2.8: ``_entry_edge`` nutzt mit Richtung die V6-Mitte, sonst P0-Werte."""
    env = _env("v6")
    series = env.series
    for (idx, cert_idx, size_idx), golden in ENTRY_EDGE_GOLDEN.items():
        # Ohne Richtung bleibt die Legacy-Mitte (und damit der Golden-Wert).
        assert env._entry_edge(idx, cert_idx, size_idx) == pytest.approx(
            golden, rel=1e-9, abs=1e-12)
        # Richtung wird im Legacy-Modus ignoriert.
        legacy = _env("legacy")
        assert legacy._entry_edge(idx, cert_idx, size_idx, 1) == pytest.approx(
            golden, rel=1e-9, abs=1e-12)

    price = float(series.close[ENTRY_IDX])
    for direction, ziel in ((1, float(series.mid_long[ENTRY_IDX])),
                            (-1, float(series.mid_short[ENTRY_IDX]))):
        ko_dist = price * (1.0 / 22.0 + env.ko_buffer)
        edge_fees, _ko_atr, ratio, net_fees = env._entry_edge(
            ENTRY_IDX, 0, 0, direction)
        dist = abs(ziel - price)
        assert ratio == pytest.approx(dist / ko_dist)
        assert edge_fees == pytest.approx(dist * 22.0 * 200.0 / price / 20.0)
        assert net_fees == pytest.approx((dist * 22.0 * 200.0 / price - 20.0) / 20.0)


def test_t29_edge_filter_richtungsabhaengig_und_no_block():
    """T2.9: Ratio-Gate prüft richtungsabhängig; ``mid_ratio_no_block`` hebt es auf."""
    env = _env("v6", min_mr_ko_ratio=0.1)
    ratio_long = env._entry_edge(ENTRY_IDX, 0, 0, 1)[2]
    ratio_short = env._entry_edge(ENTRY_IDX, 0, 0, -1)[2]
    assert ratio_long < 0.1 < ratio_short
    assert env.entry_edge_ok(ENTRY_IDX, 0, 0, 1) is False
    assert env.entry_edge_ok(ENTRY_IDX, 0, 0, -1) is True
    # Ohne Richtung gilt weiter die Legacy-Mitte (Ratio über der Schwelle).
    assert env.entry_edge_ok(ENTRY_IDX, 0, 0) is True

    frei = _env("v6", min_mr_ko_ratio=0.1, mid_ratio_no_block=True)
    assert frei.entry_edge_ok(ENTRY_IDX, 0, 0, 1) is True
    assert frei.entry_edge_ok(ENTRY_IDX, 0, 0, -1) is True

    # Andere Gates (Edge-/KO-Puffer) bleiben aktiv.
    streng = _env("v6", min_mr_ko_ratio=0.1, mid_ratio_no_block=True,
                  min_edge_ratio=10.0)
    assert streng.entry_edge_ok(ENTRY_IDX, 0, 0, 1) is False


def test_t210_drei_size_tiers_26_aktionen_bijektiv():
    """T2.10: Drei Größen -> 26 Aktionen, Decodierung bijektiv."""
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       size_fractions=(1.0, 0.6, 0.3), mid_mode="v6")
    assert env.n_sizes == 3
    assert env.n_actions == 26
    assert env.action_space.n == 26

    eintraege = []
    for action in range(env.n_actions):
        kind, direction, cert_idx, size_idx = env._decode_action(action)
        if kind != "entry":
            continue
        assert direction in (1, -1)
        assert 0 <= cert_idx < env.n_certs
        assert 0 <= size_idx < env.n_sizes
        eintraege.append((direction, cert_idx, size_idx))
    assert len(eintraege) == 2 * env.n_certs * env.n_sizes == 24
    assert len(set(eintraege)) == len(eintraege)

    # Rückweg über ``action_for_direction`` ist eindeutig.
    aktionen = {env.action_for_direction(d, cert_idx, size_idx)
                for d in (1, -1)
                for cert_idx in range(env.n_certs)
                for size_idx in range(env.n_sizes)}
    assert len(aktionen) == 24
    for action in aktionen:
        kind, _, _, _ = env._decode_action(action)
        assert kind == "entry"

    # Default-Palette (4 x 2) bleibt bei 18 Aktionen (P0).
    assert KOTradingEnv(series_pool=_pool(), profiles=("ml4t",)).n_actions == 18


def test_t211_trade_log_felder_und_zaehler_reset():
    """T2.11: Alle V6-Felder stehen im Trade-Log und werden zurückgesetzt."""
    env = _env("v6", episode_len=None)
    env.reset(seed=0)
    env.idx = ENTRY_IDX
    assert env._open_position(ENTRY_IDX, 1, 3, 0)
    env.idx = LONG_HIT_IDX
    env.step(0)
    trade = env.trade_log[-1]

    erwartete_felder = {
        "entry_mid_target": float,
        "entry_mid_distance_pct": float,
        "entry_mid_ratio": float,
        "entry_expected_net_usd": float,
        "mid_target_active": bool,
        "mid_exit": bool,
        "mid_rest_frac_at_exit": float,
        "max_mid_proximity": float,
        "exit_reason": str,
    }
    for feld, typ in erwartete_felder.items():
        assert feld in trade, feld
        assert isinstance(trade[feld], typ), (feld, type(trade[feld]))
    assert trade["exit_reason"] in {
        "close", "mid_target", "mean_revert", "sma_cross", "max_hold",
        "knockout", "eod"}
    assert trade["entry_mid_ratio"] == pytest.approx(trade["entry_mr_ratio"])
    assert env.mid_target_entries == 1
    assert env.mid_exit_count == 1

    # Ein normaler Close ist kein Mid-Exit (Ziel wird auf Bar 53 nicht erreicht).
    env.idx = 52
    assert env._open_position(52, 1, 0, 0)
    assert env.entry_mid_target > float(env.series.close[53])
    env.idx = 53
    env.step(1)   # Aktion "close"
    assert env.trade_log[-1]["exit_reason"] == "close"
    assert env.trade_log[-1]["mid_exit"] is False
    assert env.mid_exit_count == 1

    env.mid_target_entries = 7
    env.mid_exit_count = 7
    env.reset(seed=0)
    assert env.mid_target_entries == 0
    assert env.mid_exit_count == 0


def test_t212_bc_action_v6_gueltig_und_richtungsbewusst():
    """T2.12: BC-Warmstart liefert gültige, richtungstreue Aktionen."""
    env = _env("v6", episode_len=None)
    env.reset(seed=0)
    env.idx = 54          # filt-Signal +1, gültiges Fenster für beide Seiten
    assert env.current_signal() == 1

    aktion = env.bc_action(1, 0.9, 0.55)
    assert 0 <= aktion < env.n_actions
    kind, direction, _, _ = env._decode_action(aktion)
    assert (kind, direction) == ("entry", 1)
    assert env.bc_action(0, 0.9, 0.55) == 0

    ratio_long = env._entry_edge(54, 0, 0, 1)[2]
    ratio_short = env._entry_edge(54, 0, 0, -1)[2]
    schwelle = (ratio_long + ratio_short) / 2.0
    env.min_mr_ko_ratio = schwelle
    assert env.bc_action(1, 0.9, 0.55) == 0
    short_aktion = env.bc_action(-1, 0.9, 0.55)
    short_kind, short_direction, _, _ = env._decode_action(short_aktion)
    assert (short_kind, short_direction) == ("entry", -1)


def _legacy_episode_signatur():
    """200-Schritte-Episode im expliziten Legacy-Modus."""
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       episode_len=200, random_start=False, seed=0,
                       mid_mode="legacy")
    obs, _ = env.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        action = int(rng.integers(env.n_actions))
        obs, _reward, done, _truncated, _info = env.step(action)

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
    import hashlib
    signatur = hashlib.sha1("\n".join(zeilen).encode("utf-8")).hexdigest()
    return signatur, env, obs


def test_t213_legacy_ist_bit_identisch():
    """T2.13: ``mid_mode="legacy"`` reproduziert die P0-Golden-Werte exakt."""
    signatur, env, obs = _legacy_episode_signatur()
    assert signatur == EPISODE_SIGNATUR
    assert len(env.trade_log) == EPISODE_TRADES
    assert float(env.equity) == pytest.approx(EPISODE_EQUITY, rel=1e-9)
    assert float(env.net_pnl) == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
    assert float(env.total_fees) == pytest.approx(EPISODE_FEES, rel=1e-9)
    assert obs.shape == (60,)
    assert all(t["mid_exit"] is False for t in env.trade_log)
    assert env.mid_exit_count == 0

    # Default (ohne mid_mode) und explizites Legacy sind identisch.
    default = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                           episode_len=None, random_start=False, seed=0)
    legacy = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                          episode_len=None, random_start=False, seed=0,
                          mid_mode="legacy")
    obs_default, _ = default.reset(seed=0)
    obs_legacy, _ = legacy.reset(seed=0)
    assert default.obs_dim == legacy.obs_dim == 60
    np.testing.assert_array_equal(obs_default, obs_legacy)
