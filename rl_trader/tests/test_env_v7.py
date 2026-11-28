"""V7A Hebel-/Regime-Gate der KO-Umgebung (A15.001, Tests T7A.1–T7A.10).

Das Gate prüft Hochhebel-Einstiege (Default ab 80x) kausal gegen drei
Kriterien: KO-Abstand in ATR, ATR-Perzentil und Abstand zur SMA(80) in ATR.
Es löst die effektive Hebelstufe **vor** dem Edge-Filter auf: Passt die
angefragte Stufe nicht, greift die Kaskade 60x → 30x (jeweils mit eigenem
Edge-Check); ohne passenden Rückfall bleibt der Einstieg aus. Zähler und
Trade-Log dokumentieren Anfrage und Ergebnis.

``lev_gate=False`` (Default) bleibt bit-identisch zur P0-Golden-Episode.

Alle Szenarien laufen auf der deterministischen Serie aus :mod:`helpers`
(``seed=0``, ``random_start=False``).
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

# Einstiegsbar mit filt-Signal +1 und ruhigem Regime (ATR-Perzentil 0.073).
ENTRY_IDX = 54
# ATR-Perzentil 0.833 liegt über der Default-Schwelle 0.80.
HIGH_ATR_IDX = 71


def _pool(profiles=("ml4t",)):
    series = make_series(profiles=profiles)
    return [(series, 0, len(series) - 1)]


def _env(**kwargs) -> KOTradingEnv:
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    env = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",), **kwargs)
    env.reset(seed=0)
    return env


def test_t7a1_defaults_sind_neutral():
    """T7A.1: Defaults entsprechen dem Neutralzustand (Gate aus)."""
    env = _env()
    assert env.lev_gate is False
    assert env.gate_high_lev == 80.0
    assert env.gate_min_ko_atr == 2.0
    assert env.gate_max_atr_pct == 0.80
    assert env.gate_max_dist_atr == 3.0
    assert env.gate_fallback_certs == (60.0, 30.0)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    assert env.obs_dim == 60
    assert env.n_actions == 18

    # Scharfe Schwellen ohne Flag ändern nichts: 80x wird weiter gehandelt.
    neutral = _env(gate_min_ko_atr=99.0, gate_max_atr_pct=0.0,
                   gate_max_dist_atr=0.0)
    assert neutral._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    neutral.idx = ENTRY_IDX
    neutral.step(neutral.action_for_direction(1, cert_idx=3, size_idx=0))
    assert neutral.cert_idx == 3 and neutral.leverage == 80.0
    assert neutral.lev_gated == 0 and neutral.lev_blocked == 0


def test_t7a2_gate_laesst_80x_bei_ruhigem_regime_zu():
    """T7A.2: Erfüllt 80x alle Kriterien, wird unverändert eingestiegen."""
    env = _env(lev_gate=True, gate_min_ko_atr=1.0, gate_max_atr_pct=0.9,
               gate_max_dist_atr=10.0)
    ko_atr_80 = env._entry_edge(ENTRY_IDX, 3, 0, 1)[1]
    assert ko_atr_80 >= env.gate_min_ko_atr
    assert env._atr_percentile(ENTRY_IDX) <= env.gate_max_atr_pct
    assert abs(float(env.series.market[ENTRY_IDX, 5])) <= env.gate_max_dist_atr
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)

    env.idx = ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env.position == 1
    assert env.cert_idx == 3 and env.leverage == 80.0
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert info["lev_gated"] == 0 and info["lev_blocked"] == 0

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["cert_idx"] == 3
    assert trade["leverage"] == 80.0
    assert trade["requested_cert_idx"] == 3
    assert trade["requested_leverage"] == 80.0
    assert trade["lev_gated"] is False

    # Stufen unterhalb von gate_high_lev bleiben vom Gate unberührt.
    niedrig = _env(lev_gate=True, gate_min_ko_atr=99.0, gate_max_atr_pct=0.0,
                   gate_max_dist_atr=0.0)
    assert niedrig._resolve_lev_gate(ENTRY_IDX, 0, 0, 1) == (0, False, False)
    assert niedrig._resolve_lev_gate(ENTRY_IDX, 1, 0, 1) == (1, False, False)


def test_t7a3_zu_kleiner_ko_puffer_stuft_auf_60x_zurueck():
    """T7A.3: Default-Schwellen lehnen 80x ab; Kaskade nutzt 60x."""
    env = _env(lev_gate=True)
    ko_atr_80 = env._entry_edge(ENTRY_IDX, 3, 0, 1)[1]
    assert ko_atr_80 < env.gate_min_ko_atr
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (2, True, False)

    env.idx = ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env.position == 1
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_cert_idx == 3
    assert env.entry_requested_leverage == 80.0
    assert env.entry_lev_gated is True
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1 and info["lev_blocked"] == 0

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["cert_idx"] == 2
    assert trade["leverage"] == 60.0
    assert trade["requested_cert_idx"] == 3
    assert trade["requested_leverage"] == 80.0
    assert trade["lev_gated"] is True


def test_t7a4_ueberhitztes_regime_stuft_zurueck():
    """T7A.4: ATR-Perzentil über der Schwelle stuft die Hebelstufe zurück."""
    env = _env(lev_gate=True, gate_min_ko_atr=0.0, gate_max_dist_atr=99.0)
    assert env._atr_percentile(HIGH_ATR_IDX) > env.gate_max_atr_pct
    assert env._resolve_lev_gate(HIGH_ATR_IDX, 3, 0, 1) == (2, True, False)

    # Gelockerte Schwelle lässt dieselbe Situation zu.
    locker = _env(lev_gate=True, gate_min_ko_atr=0.0, gate_max_dist_atr=99.0,
                  gate_max_atr_pct=0.9)
    assert locker._resolve_lev_gate(HIGH_ATR_IDX, 3, 0, 1) == (3, False, False)

    locker.idx = HIGH_ATR_IDX
    locker.step(locker.action_for_direction(1, cert_idx=3, size_idx=0))
    assert locker.cert_idx == 3 and locker.lev_gated == 0


def test_t7a5_zu_grosse_sma80_distanz_stuft_zurueck():
    """T7A.5: ``|dist80|`` über der Schwelle stuft die Hebelstufe zurück."""
    env = _env(lev_gate=True, gate_min_ko_atr=0.0, gate_max_atr_pct=1.0)
    dist80 = abs(float(env.series.market[ENTRY_IDX, 5]))
    assert dist80 > env.gate_max_dist_atr
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (2, True, False)

    locker = _env(lev_gate=True, gate_min_ko_atr=0.0, gate_max_atr_pct=1.0,
                  gate_max_dist_atr=3.5)
    assert abs(float(locker.series.market[ENTRY_IDX, 5])) <= locker.gate_max_dist_atr
    assert locker._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)


def test_t7a6_kaskade_prueft_edge_je_stufe_bis_30x():
    """T7A.6: 60x scheitert am Edge-Filter der Stufe, 30x wird genutzt."""
    env = _env(lev_gate=True, min_ko_buffer_atr=3.0)
    assert env.entry_edge_ok(ENTRY_IDX, 2, 0, 1) is False
    assert env.entry_edge_ok(ENTRY_IDX, 1, 0, 1) is True
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (1, True, False)

    env.idx = ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env.position == 1
    assert env.cert_idx == 1 and env.leverage == 30.0
    assert env.entry_requested_cert_idx == 3
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1


def test_t7a7_ohne_passenden_rueckfall_kein_trade():
    """T7A.7: Ohne passenden Rückfall bleibt der Einstieg aus."""
    ohne = _env(lev_gate=True, gate_fallback_certs=())
    assert ohne.gate_fallback_certs is None
    assert ohne._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, True)

    env = _env(lev_gate=True, min_edge_ratio=20.0)
    # 80x würde den Edge-Filter bestehen, scheitert aber am KO-Puffer.
    assert env._entry_edge(ENTRY_IDX, 3, 0, 1)[0] >= env.min_edge_ratio
    assert env.entry_edge_ok(ENTRY_IDX, 2, 0, 1) is False
    assert env.entry_edge_ok(ENTRY_IDX, 1, 0, 1) is False
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, True)

    env.idx = ENTRY_IDX
    info = env.step(env.action_for_direction(-1, cert_idx=3, size_idx=0))[4]
    assert env.position == 0
    assert env.lev_blocked == 1 and env.lev_gated == 0
    assert env.filtered_entries == 0 and env.regime_filtered == 0
    assert env.trade_log == []
    assert info["lev_blocked"] == 1 and info["lev_gated"] == 0


def test_t7a8_kaskade_ueberspringt_fehlende_und_gesperrte_stufen():
    """T7A.8: Kaskade überspringt fehlende und selbst gegatete Stufen."""
    ohne_60 = _env(lev_gate=True, cert_leverages=(22.0, 30.0, 80.0))
    idx_80 = ohne_60._cert_idx_for_leverage(80.0)
    assert idx_80 == 2
    assert ohne_60._cert_idx_for_leverage(60.0) is None
    assert ohne_60._resolve_lev_gate(ENTRY_IDX, idx_80, 0, 1) == (1, True, False)

    # Mit gate_high_lev=60 ist auch 60x Hochhebel und als Rückfall gesperrt.
    ab_60 = _env(lev_gate=True, gate_high_lev=60.0)
    assert ab_60._cert_idx_for_leverage(60.0) == 2
    assert ab_60._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (1, True, False)
    assert ab_60._resolve_lev_gate(ENTRY_IDX, 2, 0, 1) == (1, True, False)


def test_t7a9_trade_log_felder_zaehler_reset_und_info():
    """T7A.9: Trade-Log-Felder, Zähler-Reset und ``info``-Einträge."""
    env = _env(lev_gate=True)
    env.idx = ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    env.step(1)
    trade = env.trade_log[-1]
    assert isinstance(trade["requested_cert_idx"], int)
    assert isinstance(trade["requested_leverage"], float)
    assert isinstance(trade["lev_gated"], bool)

    env.lev_gated = 3
    env.lev_blocked = 2
    env.reset(seed=0)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.entry_requested_cert_idx == 0
    assert env.entry_requested_leverage == 0.0
    assert env.entry_lev_gated is False

    info = env.step(0)[4]
    assert info["lev_gated"] == 0 and info["lev_blocked"] == 0


def test_t7a10_kausal_und_legacy_bit_identisch():
    """T7A.10: Keine Zukunft im Gate; ``lev_gate=False`` matcht P0-Golden."""
    basis = make_series()
    env = KOTradingEnv(series_pool=[(basis, 0, len(basis) - 1)],
                       profiles=("ml4t",), lev_gate=True, seed=0,
                       random_start=False)
    env.reset(seed=0)
    erwartet = env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1)
    pct_erwartet = env._atr_percentile(ENTRY_IDX)
    atr_erwartet = env._atr_at(ENTRY_IDX)

    markt = basis.market.copy()
    markt[ENTRY_IDX + 1:] = np.array(
        [9.0, -9.0, 9.0, 9.0, 9.0, -9.0, 9.0], dtype=np.float32)
    zukunft = np.arange(len(basis)) > ENTRY_IDX
    manipuliert = replace(
        basis,
        market=markt,
        close=np.where(zukunft, basis.close * 3.0, basis.close),
        high=np.where(zukunft, basis.high * 3.0, basis.high),
        low=np.where(zukunft, basis.low * 3.0, basis.low),
    )
    zukunft_env = KOTradingEnv(series_pool=[(manipuliert, 0, len(manipuliert) - 1)],
                               profiles=("ml4t",), lev_gate=True, seed=0,
                               random_start=False)
    zukunft_env.reset(seed=0)
    assert zukunft_env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == erwartet
    assert zukunft_env._atr_percentile(ENTRY_IDX) == pytest.approx(pct_erwartet)
    assert zukunft_env._atr_at(ENTRY_IDX) == pytest.approx(atr_erwartet)

    # P0-Golden: explizit ausgeschaltetes Gate reproduziert die Episode.
    gold = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                        episode_len=200, random_start=False, seed=0,
                        lev_gate=False)
    obs, _ = gold.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        obs, _reward, done, _truncated, _info = gold.step(int(rng.integers(gold.n_actions)))

    zeilen = []
    for trade in gold.trade_log:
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

    assert signatur == EPISODE_SIGNATUR
    assert len(gold.trade_log) == EPISODE_TRADES
    assert float(gold.equity) == pytest.approx(EPISODE_EQUITY, rel=1e-9)
    assert float(gold.net_pnl) == pytest.approx(EPISODE_NET_PNL, rel=1e-9)
    assert float(gold.total_fees) == pytest.approx(EPISODE_FEES, rel=1e-9)
    assert gold.lev_gated == 0 and gold.lev_blocked == 0
    assert all(t["lev_gated"] is False for t in gold.trade_log)
    assert all(t["requested_cert_idx"] == t["cert_idx"] for t in gold.trade_log)
    assert obs.shape == (60,)
