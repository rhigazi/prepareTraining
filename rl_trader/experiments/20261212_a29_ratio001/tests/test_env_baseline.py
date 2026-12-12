"""Baseline-Freeze der KO-Umgebung (A13 / P0, Tests T0.1–T0.5).

Charakterisierungstests, die das aktuelle Verhalten von ``env.py`` festschreiben,
bevor die V6-Mitte eingeführt wird. Es wird ausschließlich getestet, kein
Produktivcode angepasst.

Golden-Werte
------------
Alle Zahlen wurden **vor** dem ersten Eingriff mit einem Snippet erzeugt
(``make_series()`` aus :mod:`helpers`, danach ``KOTradingEnv``-Aufrufe mit
``seed=0``). Ablauf des Snippets (2026-11-28)::

    series = make_series()
    env = KOTradingEnv(series_pool=[(series, 0, 239)], profiles=("ml4t",),
                       seed=0, random_start=False)
    env.reset(seed=0)
    env._entry_edge(idx, cert_idx, size_idx)

Die Episode in T0.5 läuft 200 Schritte mit ``episode_len=200``,
``random_start=False`` und Aktionen aus ``np.random.default_rng(42)``; die
Signatur ist der SHA-1 über je eine Zeile pro Trade
(``entry_idx|exit_idx|direction|cert_idx|size_idx|exit_reason|net|gross|entry|exit``,
Preise/PNL mit sechs Nachkommastellen).
"""
from __future__ import annotations

import hashlib

import numpy as np
import pytest

from env import KOTradingEnv
from helpers import make_series

# Golden-Werte aus ``env._entry_edge`` für die synthetische Serie (Index, Cert, Size).
ENTRY_EDGE_GOLDEN = {
    (100, 0, 0): (5.071549539479249, 4.986688646177039,
                  0.45689635490804054, 4.071549539479249),
    (100, 2, 1): (6.915749372017158, 2.1414308600700203,
                  1.0639614418487935, 5.915749372017158),
    (150, 3, 0): (2.82039325992248, 1.9994462048483637,
                  0.09018637768859365, 0.26260928764031116),
    (60, 1, 1): (1.1327060476823962, 4.155130245010308,
                 0.19699235611867763, 0.1327060476823963),
}

# Golden-Werte aus ``env._decode_action`` (Standard: 4 Zertifikate x 2 Größen).
DECODE_ACTION_GOLDEN = {
    -1: ("hold", 0, 0, 0),
    0: ("hold", 0, 0, 0),
    1: ("close", 0, 0, 0),
    2: ("entry", 1, 0, 0),
    3: ("entry", 1, 0, 1),
    4: ("entry", 1, 1, 0),
    5: ("entry", 1, 1, 1),
    6: ("entry", 1, 2, 0),
    7: ("entry", 1, 2, 1),
    8: ("entry", 1, 3, 0),
    9: ("entry", 1, 3, 1),
    10: ("entry", -1, 0, 0),
    11: ("entry", -1, 0, 1),
    12: ("entry", -1, 1, 0),
    13: ("entry", -1, 1, 1),
    14: ("entry", -1, 2, 0),
    15: ("entry", -1, 2, 1),
    16: ("entry", -1, 3, 0),
    17: ("entry", -1, 3, 1),
    18: ("hold", 0, 0, 0),
    19: ("hold", 0, 0, 0),
}

# Golden-Werte aus ``env._causal_mid`` an Stichprobenindizes.
CAUSAL_MID_GOLDEN = {
    0: 100.0,
    5: 101.0678482055664,
    19: 102.22325897216797,
    20: 102.28535461425781,
    21: 102.30516815185547,
    59: 102.46536254882812,
    100: 102.54721069335938,
    150: 104.76519012451172,
    239: 106.62867736816406,
}

# Golden-Werte der geseedeten 200-Schritte-Episode (T0.5).
EPISODE_SIGNATUR = "9a98563646d172db456409c3d37c7c53b53af2ee"
EPISODE_TRADES = 170
EPISODE_EQUITY = 6393.774837543565
EPISODE_NET_PNL = -3606.225162456435
EPISODE_FEES = 3400.0
EPISODE_KOS = 0


def _pool(profiles=("ml4t",)):
    series = make_series(profiles=profiles)
    return [(series, 0, len(series) - 1)]


def test_t01_obs_dim_defaults_bleiben_stabil():
    """T0.1: Obs-Dimension ist für 1 und 3 Profile (und legacy) gepinnt."""
    faelle = [
        (("ml4t",), 60, 49),
        (("ml4t", "baseline", "sma_auto"), 76, 65),
    ]
    for profiles, erwartet, legacy_erwartet in faelle:
        pool = _pool(profiles)
        env = KOTradingEnv(series_pool=pool, profiles=profiles)
        assert env.obs_dim == erwartet
        assert env.observation_space.shape == (erwartet,)

        obs, _ = env.reset(seed=0)
        assert obs.shape == (erwartet,)

        legacy = KOTradingEnv(series_pool=pool, profiles=profiles,
                              legacy_obs_layout=True)
        assert legacy.obs_dim == legacy_erwartet
        assert legacy.observation_space.shape == (legacy_erwartet,)
        legacy_obs, _ = legacy.reset(seed=0)
        assert legacy_obs.shape == (legacy_erwartet,)


def test_t02_kreuzungen_und_mitte_bleiben_stabil():
    """T0.2: SMA-Kreuzungen und kausale Mitte entsprechen den Golden-Werten."""
    series = make_series()
    ereignisse = [(i, int(v)) for i, v in enumerate(series.sma_cross) if v != 0]
    assert ereignisse == [(38, 1), (41, -1), (68, 1)]

    for idx, wert in CAUSAL_MID_GOLDEN.items():
        assert float(series.mid[idx]) == pytest.approx(wert, rel=1e-6, abs=1e-6)


def test_t03_entry_edge_bleibt_stabil():
    """T0.3: ``_entry_edge`` liefert unveränderte Kosten-/KO-/Ratio-Kennzahlen."""
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       seed=0, random_start=False)
    env.reset(seed=0)

    for (idx, cert_idx, size_idx), erwartet in ENTRY_EDGE_GOLDEN.items():
        ist = env._entry_edge(idx, cert_idx, size_idx)
        assert ist == pytest.approx(erwartet, rel=1e-9, abs=1e-12)


def test_t04_decode_action_bleibt_stabil():
    """T0.4: Aktionsdecodierung (Standard und 2x1-Palette) bleibt unverändert."""
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",))
    assert env.n_actions == 18
    for action, erwartet in DECODE_ACTION_GOLDEN.items():
        assert env._decode_action(action) == erwartet

    klein = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                         cert_leverages=(30.0, 60.0), size_fractions=(1.0,))
    assert klein.n_actions == 6
    klein_erwartet = {
        0: ("hold", 0, 0, 0),
        1: ("close", 0, 0, 0),
        2: ("entry", 1, 0, 0),
        3: ("entry", 1, 1, 0),
        4: ("entry", -1, 0, 0),
        5: ("entry", -1, 1, 0),
        6: ("hold", 0, 0, 0),
    }
    for action, erwartet in klein_erwartet.items():
        assert klein._decode_action(action) == erwartet


def _episode_signatur():
    """Spielt die geseedete 200-Schritte-Episode und liefert Signatur + Env."""
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                       episode_len=200, random_start=False, seed=0)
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
    signatur = hashlib.sha1("\n".join(zeilen).encode("utf-8")).hexdigest()
    return signatur, env, obs


def test_t05_geseedete_episode_reproduzierbar():
    """T0.5: 200-Schritte-Episode ist reproduzierbar und matcht die Signatur."""
    signatur_1, env_1, obs_1 = _episode_signatur()
    signatur_2, env_2, obs_2 = _episode_signatur()

    assert signatur_1 == signatur_2
    assert signatur_1 == EPISODE_SIGNATUR

    assert len(env_1.trade_log) == EPISODE_TRADES
    assert len(env_2.trade_log) == EPISODE_TRADES
    assert float(env_1.equity) == pytest.approx(EPISODE_EQUITY, rel=1e-9)
    assert float(env_1.net_pnl) == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
    assert float(env_1.total_fees) == pytest.approx(EPISODE_FEES, rel=1e-9)
    assert int(env_1.ko_count) == EPISODE_KOS
    assert obs_1.shape == obs_2.shape == (60,)
    assert float(obs_1.sum()) == pytest.approx(float(obs_2.sum()), rel=1e-12)
