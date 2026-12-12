"""V7A Hebel-/Regime-Gate und V7B Break-Even/Trail der KO-Umgebung.

V7A (A15.001, Tests T7A.1–T7A.10)
--------------------------------
Das Gate prüft Hochhebel-Einstiege (Default ab 80x) kausal gegen drei
Kriterien: KO-Abstand in ATR, ATR-Perzentil und Abstand zur SMA(80) in ATR.
Es löst die effektive Hebelstufe **vor** dem Edge-Filter auf: Passt die
angefragte Stufe nicht, greift die Kaskade 60x → 30x (jeweils mit eigenem
Edge-Check); ohne passenden Rückfall bleibt der Einstieg aus. Zähler und
Trade-Log dokumentieren Anfrage und Ergebnis.

V7B (A15.002, Tests T7B.1–T7B.14)
--------------------------------
Ab dem Teilweg ``be_trigger_progress`` Richtung aktiver V6-Mitte wird ein
Break-Even-Stopp (Gebühren + Puffer) gesetzt, auf den aktuellen Kurs
geklemmt und per ``trail_atr`` monoton nachgezogen. Ein Treffer schließt mit
``exit_reason="be_stop"``; ein KO derselben Bar hat Vorrang, ein
Mid-Target-Exit verhindert das Arming.

``lev_gate=False`` bzw. ``be_trail=False`` (Defaults) bleiben bit-identisch
zur P0-Golden-Episode.

Alle Szenarien laufen auf der deterministischen Serie aus :mod:`helpers`
(``seed=0``, ``random_start=False``).
"""
from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pytest

from env import KOTradingEnv, be_stop_price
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


# ---------------------------------------------------------------------------
# V7B Break-Even/Trailing (A15.002, Tests T7B.1–T7B.14)
# ---------------------------------------------------------------------------
# Synthetische, flache Serie (Kurs 100) mit gezielten Bar-Überschreibungen:
# Einstieg immer an ``BE_ENTRY_IDX`` (Kurs 100, 22x, 200 $ Stake), V6-Ziel
# ``close * (1 + mid_frac)`` (long) bzw. ``close * (1 - mid_frac)`` (short).
BE_ENTRY_IDX = 54
BE_TARGET_FRAC = 0.03
# Gebühren eines Stopp-Exits: Entry 10 $ + Exit 10 $ (Default ``trade_fee``).
BE_FEES_USD = 20.0


def _be_series(levels=None, lows=None, highs=None, mid_frac=BE_TARGET_FRAC):
    """Flache Serie (Kurs 100) mit gezielten Close-/High-/Low-Überschreibungen."""
    basis = make_series()
    n = len(basis)
    close = np.full(n, 100.0, dtype=float)
    for i, price in (levels or {}).items():
        close[i] = float(price)
    high = close + 0.05
    low = close - 0.05
    for i, price in (lows or {}).items():
        low[i] = float(price)
    for i, price in (highs or {}).items():
        high[i] = float(price)
    return replace(
        basis,
        close=close,
        high=high,
        low=low,
        mid_long=close * (1.0 + mid_frac),
        mid_short=close * (1.0 - mid_frac),
    )


def _be_env(levels=None, lows=None, highs=None, mid_frac=BE_TARGET_FRAC,
            no_target=False, **kwargs) -> KOTradingEnv:
    kwargs.setdefault("seed", 0)
    kwargs.setdefault("random_start", False)
    kwargs.setdefault("mid_mode", "v6")
    series = _be_series(levels=levels, lows=lows, highs=highs, mid_frac=mid_frac)
    if no_target:
        n = len(series)
        series = replace(series, mid_long=np.full(n, np.nan),
                         mid_short=np.full(n, np.nan))
    env = KOTradingEnv(series_pool=[(series, 0, len(series) - 1)],
                       profiles=("ml4t",), **kwargs)
    env.reset(seed=0)
    return env


def _enter(env: KOTradingEnv, direction: int = 1) -> KOTradingEnv:
    """Einstieg zum Close von ``BE_ENTRY_IDX`` (22x, voller Stake)."""
    env.idx = BE_ENTRY_IDX
    env.step(env.action_for_direction(direction, cert_idx=0, size_idx=0))
    return env


def _be_level(env: KOTradingEnv) -> float:
    """Erwarteter Break-Even-Stopp des offenen Trades (ohne Klemmung)."""
    return be_stop_price(env.entry_price, env.leverage, env.stake,
                         env.entry_fee + env.partial_fees + env.trade_fee,
                         env.position, env.be_fee_cover_usd)


def test_t7b1_defaults_sind_neutral():
    """T7B.1: Defaults neutral, keine Arming/Ausstiege ohne ``be_trail``."""
    # Referenz-Env (Legacy-Obs): obs_dim bleibt bei 60.
    assert _env().obs_dim == 60

    env = _be_env()
    assert env.be_trail is False
    assert env.be_trigger_progress == 0.5
    assert env.be_fee_cover_usd == 20.0
    assert env.trail_atr == 1.0
    assert env.be_active is False and env.be_stop == 0.0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    assert env.obs_dim == 68
    assert env.n_actions == 18

    # Ohne Flag kein Arming, auch wenn der Kurs die Schwelle überschreitet.
    _enter(env)
    for j in (60, 61, 62):
        env.idx = j
        env.step(0)
    assert env.position == 1 and env.trade_log == []
    assert env.be_active is False and env.be_stop == 0.0

    env.be_armed_count = 2
    env.be_stop_count = 1
    env.trail_updates = 3
    env.reset(seed=0)
    assert env.be_active is False and env.be_stop == 0.0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    info = env.step(0)[4]
    assert info["be_armed_count"] == 0
    assert info["be_stop_count"] == 0
    assert info["trail_updates"] == 0


def test_t7b2_be_stop_price_long_short_und_sonderfaelle():
    """T7B.2: ``be_stop_price`` rechnet long/short gespiegelt und neutral."""
    long_stop = be_stop_price(100.0, 22.0, 200.0, 20.0, 1, 20.0)
    assert long_stop == pytest.approx(100.0 * (1.0 + 40.0 / (200.0 * 22.0)))
    assert long_stop > 100.0

    short_stop = be_stop_price(100.0, 22.0, 200.0, 20.0, -1, 20.0)
    assert short_stop == pytest.approx(100.0 * (1.0 - 40.0 / (200.0 * 22.0)))
    assert short_stop < 100.0
    # Beide Seiten liegen gleich weit vom Einstieg entfernt.
    assert (long_stop - 100.0) == pytest.approx(100.0 - short_stop)

    # Ohne Richtung, Hebel oder Stake bleibt der Einstiegspreis stehen.
    assert be_stop_price(100.0, 0.0, 200.0, 20.0, 1, 20.0) == 100.0
    assert be_stop_price(100.0, 22.0, 0.0, 20.0, -1, 20.0) == 100.0
    assert be_stop_price(100.0, 22.0, 200.0, 20.0, 0, 20.0) == 100.0

    # Größerer Stake/kleinerer Puffer -> kleinerer nötiger Kursabstand.
    assert (be_stop_price(100.0, 22.0, 400.0, 20.0, 1, 20.0) - 100.0
            < long_stop - 100.0)
    assert (be_stop_price(100.0, 22.0, 200.0, 20.0, 1, 0.0) - 100.0
            < long_stop - 100.0)


def test_t7b3_armt_ab_trigger_progress():
    """T7B.3: Ab ``be_trigger_progress`` wird der Break-Even-Stopp gesetzt."""
    env = _be_env(levels={60: 101.5}, lows={61: 101.2}, be_trail=True)
    _enter(env)
    assert env.mid_target_active is True
    assert env._mid_progress(101.5) == pytest.approx(0.5)

    env.idx = 60
    env.step(0)
    assert env.be_active is True
    assert env.be_armed_count == 1
    assert env.trail_updates == 0
    assert env.be_stop == pytest.approx(_be_level(env))
    assert env.be_stop > env.entry_price      # Break-Even inkl. Gebühren/Puffer
    assert env.be_stop < 101.5               # ... aber unter dem aktuellen Kurs
    assert env.position == 1


def test_t7b4_kein_arming_unter_trigger_progress():
    """T7B.4: Unterhalb der Schwelle bleibt der Stopp aus (kein ``be_stop``)."""
    env = _be_env(levels={60: 101.4, 61: 100.6}, be_trail=True)
    _enter(env)
    assert env._mid_progress(101.4) < env.be_trigger_progress

    env.idx = 60
    env.step(0)
    assert env.be_active is False and env.be_armed_count == 0
    assert env.be_stop == 0.0

    env.idx = 61
    env.step(0)
    assert env.position == 1
    assert env.trade_log == []
    assert env.be_stop_count == 0


def test_t7b5_kein_arming_ohne_mid_ziel():
    """T7B.5: Ohne aktives V6-Ziel wird nicht armiert."""
    env = _be_env(levels={60: 101.5, 61: 102.0}, be_trail=True, no_target=True)
    _enter(env)
    assert env.mid_target_active is False
    for j in (60, 61):
        env.idx = j
        env.step(0)
    assert env.be_active is False and env.be_armed_count == 0
    assert env.position == 1 and env.trade_log == []


def test_t7b6_arming_klemmt_auf_aktuellen_kurs():
    """T7B.6: Liegt das Break-Even-Level über dem Kurs, wird geklemmt."""
    env = _be_env(levels={60: 100.5}, lows={61: 100.52}, mid_frac=0.01,
                  be_trail=True)
    _enter(env)
    roh = _be_level(env)
    assert roh > 100.5                        # Level liegt über dem Kurs

    env.idx = 60
    env.step(0)
    assert env.be_active is True
    assert env.be_stop == pytest.approx(100.5)
    assert env.be_stop <= float(env.series.close[60])


def test_t7b7_treffer_schliesst_mit_be_stop():
    """T7B.7: Stopp-Treffer schließt zum Stopp-Level mit Grund ``be_stop``."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8}, be_trail=True)
    _enter(env)
    env.idx = 60
    env.step(0)
    stopp = env.be_stop

    env.idx = 61
    info = env.step(0)[4]
    assert env.position == 0
    assert env.be_stop_count == 1
    assert info["be_stop_count"] == 1

    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "be_stop"
    assert trade["exit_idx"] == 62
    assert trade["exit_price"] == pytest.approx(stopp)
    assert trade["knockout"] is False
    assert trade["be_armed"] is True
    assert trade["be_stop_hit"] is True
    assert trade["be_stop_price"] == pytest.approx(stopp)
    assert trade["net_pnl_usd"] > 0.0          # inkl. Gebühren gedeckt
    assert env.be_active is False and env.be_stop == 0.0


def test_t7b8_ohne_flag_kein_be_stop_ausstieg():
    """T7B.8: ``be_trail=False`` erzeugt keinen ``be_stop``-Ausstieg."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8}, be_trail=False)
    _enter(env)
    for j in (60, 61):
        env.idx = j
        env.step(0)
    assert env.position == 1
    assert env.trade_log == []
    assert env.be_active is False and env.be_stop == 0.0
    assert env.be_armed_count == 0 and env.be_stop_count == 0


def test_t7b9_ko_hat_vorrang_vor_be_stop():
    """T7B.9: Trifft dieselbe Bar KO und Stopp, zählt der Knock-out."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 90.0}, be_trail=True)
    _enter(env)
    env.idx = 60
    env.step(0)
    assert env.be_active is True

    env.idx = 61
    env.step(0)
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "knockout"
    assert trade["knockout"] is True
    assert trade["be_stop_hit"] is False
    assert trade["be_armed"] is True           # Stopp war armiert, KO gewinnt
    assert env.ko_count == 1
    assert env.be_stop_count == 0


def test_t7b10_mid_target_hat_vorrang_vor_arming():
    """T7B.10: Mid-Target-Exit derselben Bar verhindert das Arming."""
    env = _be_env(levels={60: 103.0}, be_trail=True)
    _enter(env)
    env.idx = 60
    env.step(0)

    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    assert trade["be_armed"] is False
    assert trade["be_stop_price"] == 0.0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.be_active is False


def test_t7b11_trail_long_monoton_steigend():
    """T7B.11: Long-Trail fällt nie und bleibt unter dem Kurs."""
    env = _be_env(levels={60: 101.5, 61: 101.9, 62: 102.5, 63: 102.2, 64: 102.3},
                  lows={61: 101.3, 62: 101.8, 63: 101.6, 64: 102.0},
                  be_trail=True)
    _enter(env)
    env.idx = 60
    env.step(0)

    stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        stops.append(env.be_stop)
        assert env.be_stop <= float(env.series.close[j])

    assert all(b >= a for a, b in zip(stops, stops[1:]))
    assert stops[-1] > stops[0]
    assert env.trail_updates == sum(1 for a, b in zip(stops, stops[1:]) if b > a)
    assert env.be_armed_count == 1
    assert env.position == 1


def test_t7b12_trail_short_monoton_fallend():
    """T7B.12: Short-Trail steigt nie und bleibt über dem Kurs."""
    env = _be_env(levels={60: 98.5, 61: 98.1, 62: 97.6, 63: 97.9},
                  highs={61: 98.7, 62: 98.3, 63: 98.2, 64: 98.4},
                  be_trail=True)
    _enter(env, direction=-1)
    env.idx = 60
    env.step(0)
    assert env.be_active is True

    stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        stops.append(env.be_stop)
        assert env.be_stop >= float(env.series.close[j])

    assert all(b <= a for a, b in zip(stops, stops[1:]))
    assert stops[-1] < stops[0]
    assert env.trail_updates == sum(1 for a, b in zip(stops, stops[1:]) if b < a)
    assert env.position == -1


def test_t7b13_trail_atr_null_schaltet_trail_ab():
    """T7B.13: ``trail_atr=0.0`` lässt den Stopp auf dem Break-Even-Level."""
    env = _be_env(levels={60: 101.5, 61: 101.9, 62: 102.4, 63: 102.8},
                  lows={61: 101.3, 62: 101.8, 63: 102.2, 64: 102.5},
                  be_trail=True, trail_atr=0.0)
    _enter(env)
    env.idx = 60
    env.step(0)
    stopp = env.be_stop

    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        assert env.be_stop == pytest.approx(stopp)

    assert env.trail_updates == 0
    assert env.be_active is True and env.position == 1


def test_t7b14_legacy_bit_identisch_und_log_typen():
    """T7B.14: ``be_trail=False`` matcht P0-Golden; Log-Felder typisiert."""
    gold = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                        episode_len=200, random_start=False, seed=0)
    obs, _ = gold.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        obs, _reward, done, _truncated, _info = gold.step(
            int(rng.integers(gold.n_actions)))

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
    assert gold.be_armed_count == 0 and gold.be_stop_count == 0
    assert gold.trail_updates == 0
    assert all(t["be_armed"] is False for t in gold.trade_log)
    assert all(t["be_stop_hit"] is False for t in gold.trade_log)
    assert all(t["be_stop_price"] == 0.0 for t in gold.trade_log)
    assert obs.shape == (60,)

    # Log-Typen bei aktivem Break-Even-Stopp.
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8}, be_trail=True)
    _enter(env)
    for j in (60, 61):
        env.idx = j
        env.step(0)
    trade = env.trade_log[-1]
    assert isinstance(trade["be_armed"], bool)
    assert isinstance(trade["be_stop_price"], float)
    assert isinstance(trade["be_stop_hit"], bool)


# ---------------------------------------------------------------------------
# A16.T1–A16.T3: isolierte Regressions-Tests für das V7A-Hebel-Gate
# ---------------------------------------------------------------------------
def test_a16_t1_cert_idx_for_leverage():
    """A16.T1: Index für 22/30/60/80, None für fehlende Stufe; keine Mutation."""
    env = _env(lev_gate=True)
    assert env._cert_idx_for_leverage(22.0) == 0
    assert env._cert_idx_for_leverage(30.0) == 1
    assert env._cert_idx_for_leverage(60.0) == 2
    assert env._cert_idx_for_leverage(80.0) == 3
    assert env._cert_idx_for_leverage(50.0) is None
    assert env._cert_idx_for_leverage(42.0) is None

    # Fehlende Stufe in einer reduzierten Zertifikatspalette.
    red = _env(lev_gate=True, cert_leverages=(22.0, 80.0))
    assert red._cert_idx_for_leverage(22.0) == 0
    assert red._cert_idx_for_leverage(80.0) == 1
    assert red._cert_idx_for_leverage(30.0) is None
    assert red._cert_idx_for_leverage(60.0) is None

    # Keine Mutation des Env-State.
    before = (env.lev_gated, env.lev_blocked, env.idx, env.cert_idx,
              env.leverage, len(env.trade_log))
    env._cert_idx_for_leverage(50.0)
    env._cert_idx_for_leverage(80.0)
    after = (env.lev_gated, env.lev_blocked, env.idx, env.cert_idx,
             env.leverage, len(env.trade_log))
    assert before == after


def test_a16_t2_lev_gate_allows_drei_kriterien():
    """A16.T2: Jedes der drei Kriterien für sich kann den Einstieg sperren."""
    ENTRY = ENTRY_IDX
    env = _env(lev_gate=True, gate_min_ko_atr=0.0,
               gate_max_atr_pct=1.0, gate_max_dist_atr=99.0)
    ko_atr = env._entry_edge(ENTRY, 3, 0, 1)[1]

    # KO-ATR: zu kleiner Puffer sperrt, ausreichender lässt zu.
    strict = _env(lev_gate=True, gate_min_ko_atr=ko_atr + 1e-6,
                  gate_max_atr_pct=1.0, gate_max_dist_atr=99.0)
    loose = _env(lev_gate=True, gate_min_ko_atr=0.0,
                 gate_max_atr_pct=1.0, gate_max_dist_atr=99.0)
    assert strict._lev_gate_allows(ENTRY, 3) is False
    assert loose._lev_gate_allows(ENTRY, 3) is True

    # ATR-Perzentil: Überhitzung sperrt, gelockerte Schwelle lässt zu.
    pct = _env(lev_gate=True)._atr_percentile(HIGH_ATR_IDX)
    strict2 = _env(lev_gate=True, gate_min_ko_atr=0.0,
                   gate_max_atr_pct=pct - 1e-9, gate_max_dist_atr=99.0)
    loose2 = _env(lev_gate=True, gate_min_ko_atr=0.0,
                  gate_max_atr_pct=pct + 1e-9, gate_max_dist_atr=99.0)
    assert strict2._lev_gate_allows(HIGH_ATR_IDX, 3) is False
    assert loose2._lev_gate_allows(HIGH_ATR_IDX, 3) is True

    # |dist80|: zu große Distanz sperrt, ausreichende lässt zu.
    dist = abs(float(env.series.market[ENTRY, 5]))
    strict3 = _env(lev_gate=True, gate_min_ko_atr=0.0,
                   gate_max_atr_pct=1.0, gate_max_dist_atr=dist - 1e-9)
    loose3 = _env(lev_gate=True, gate_min_ko_atr=0.0,
                  gate_max_atr_pct=1.0, gate_max_dist_atr=dist + 1e-9)
    assert strict3._lev_gate_allows(ENTRY, 3) is False
    assert loose3._lev_gate_allows(ENTRY, 3) is True


def test_a16_t2_lev_gate_allows_kausal():
    """A16.T2: Manipulation zukünftiger Bars ändert das Ergebnis nicht."""
    basis = make_series()
    env = KOTradingEnv(series_pool=[(basis, 0, len(basis) - 1)],
                       profiles=("ml4t",), lev_gate=True, seed=0,
                       random_start=False)
    env.reset(seed=0)
    erwartet = env._lev_gate_allows(ENTRY_IDX, 3)
    atr_erwartet = env._atr_at(ENTRY_IDX)
    pct_erwartet = env._atr_percentile(ENTRY_IDX)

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
    zukunft_env = KOTradingEnv(
        series_pool=[(manipuliert, 0, len(manipuliert) - 1)],
        profiles=("ml4t",), lev_gate=True, seed=0, random_start=False)
    zukunft_env.reset(seed=0)
    assert zukunft_env._lev_gate_allows(ENTRY_IDX, 3) == erwartet
    assert zukunft_env._atr_at(ENTRY_IDX) == pytest.approx(atr_erwartet)
    assert zukunft_env._atr_percentile(ENTRY_IDX) == pytest.approx(pct_erwartet)


def test_a16_t3_resolve_lev_gate_kaskade():
    """A16.T3: Kaskade 80→60→30→blocked inkl. Edge-Check je Stufe."""
    # 60x scheitert am Edge-Filter der Stufe, 30x wird genutzt.
    env = _env(lev_gate=True, min_ko_buffer_atr=3.0)
    assert env.entry_edge_ok(ENTRY_IDX, 2, 0, 1) is False
    assert env.entry_edge_ok(ENTRY_IDX, 1, 0, 1) is True
    assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (1, True, False)

    # Ohne passenden Rückfall bleibt der Einstieg blockiert.
    env2 = _env(lev_gate=True, min_edge_ratio=20.0)
    assert env2._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, True)

    # Fehlende Stufen werden übersprungen.
    ohne_60 = _env(lev_gate=True, cert_leverages=(22.0, 30.0, 80.0))
    idx_80 = ohne_60._cert_idx_for_leverage(80.0)
    assert idx_80 == 2
    assert ohne_60._cert_idx_for_leverage(60.0) is None
    assert ohne_60._resolve_lev_gate(ENTRY_IDX, idx_80, 0, 1) == (1, True, False)

    # Stufen unterhalb von gate_high_lev bleiben vom Gate unberührt.
    niedrig = _env(lev_gate=True, gate_min_ko_atr=99.0,
                   gate_max_atr_pct=0.0, gate_max_dist_atr=0.0)
    assert niedrig._resolve_lev_gate(ENTRY_IDX, 0, 0, 1) == (0, False, False)
    assert niedrig._resolve_lev_gate(ENTRY_IDX, 1, 0, 1) == (1, False, False)


def test_a16_t3_zaehler_reset_und_trade_log_typen():
    """A16.T3: Zähler-Reset bei reset(); Trade-Log-Felder typisiert."""
    env = _env(lev_gate=True)
    env.lev_gated = 3
    env.lev_blocked = 2
    env.reset(seed=0)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.entry_requested_cert_idx == 0
    assert env.entry_requested_leverage == 0.0
    assert env.entry_lev_gated is False

    # Gated Trade: Zähler und Log-Felder.
    env.idx = ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    env.step(1)
    trade = env.trade_log[-1]
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1 and info["lev_blocked"] == 0
    assert isinstance(trade["requested_cert_idx"], int)
    assert isinstance(trade["requested_leverage"], float)
    assert isinstance(trade["lev_gated"], bool)
    assert trade["requested_cert_idx"] == 3
    assert trade["requested_leverage"] == 80.0
    assert trade["lev_gated"] is True

    # Blocked Trade: Zähler.
    env2 = _env(lev_gate=True, gate_fallback_certs=())
    env2.idx = ENTRY_IDX
    info2 = env2.step(env2.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env2.lev_blocked == 1 and env2.lev_gated == 0
    assert info2["lev_blocked"] == 1 and info2["lev_gated"] == 0
    assert env2.trade_log == []


# ---------------------------------------------------------------------------
# A18.T1–A18.T8: Kombination Gate (V7A) + Break-Even/Trail (V7B)
# ---------------------------------------------------------------------------
def test_a18_t1_combined_downgrade_arms_be():
    """A18.T1: Gate stuft 80x->60x herab; BE armiert bei 50% Fortschritt."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8},
                  lev_gate=True, be_trail=True)
    assert env._resolve_lev_gate(BE_ENTRY_IDX, 3, 0, 1) == (2, True, False)

    env.idx = BE_ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env.position == 1
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_cert_idx == 3
    assert env.entry_requested_leverage == 80.0
    assert env.entry_lev_gated is True
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1

    while env.idx < 60 and env.position != 0:
        env.step(0)
    env.step(0)
    assert env.be_active is True
    assert env.be_armed_count == 1

    env.step(1)
    trade = env.trade_log[-1]
    assert trade["requested_cert_idx"] == 3
    assert trade["requested_leverage"] == 80.0
    assert trade["cert_idx"] == 2
    assert trade["leverage"] == 60.0
    assert trade["lev_gated"] is True
    assert trade["be_armed"] is True


def test_a18_t2_combined_be_stop_uses_effective_leverage():
    """A18.T2: BE-Stopp nutzt effektiven 60x-Hebel, nicht 80x."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 100.8},
                  lev_gate=True, be_trail=True, trail_atr=0.0)
    env.idx = BE_ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    while env.idx < 60 and env.position != 0:
        env.step(0)
    env.step(0)
    assert env.be_active is True

    eff = be_stop_price(env.entry_price, 60.0, env.stake,
                        env.entry_fee + env.partial_fees + env.trade_fee,
                        env.position, env.be_fee_cover_usd)
    req = be_stop_price(env.entry_price, 80.0, env.stake,
                        env.entry_fee + env.partial_fees + env.trade_fee,
                        env.position, env.be_fee_cover_usd)
    assert env.be_stop == pytest.approx(eff)
    assert env.be_stop != pytest.approx(req)


def test_a18_t3_combined_blocked_entry_no_be():
    """A18.T3: Gate-Blockade verhindert Einstieg und damit BE."""
    env = _be_env(levels={60: 101.5}, lows={61: 101.2},
                  lev_gate=True, be_trail=True, gate_fallback_certs=())
    assert env.gate_fallback_certs is None
    assert env._resolve_lev_gate(BE_ENTRY_IDX, 3, 0, 1) == (3, False, True)

    env.idx = BE_ENTRY_IDX
    info = env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))[4]
    assert env.position == 0
    assert env.lev_blocked == 1 and env.lev_gated == 0
    assert env.trade_log == []
    assert info["lev_blocked"] == 1
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    assert env.be_active is False and env.be_stop == 0.0


def test_a18_t4_combined_mid_target_precedence():
    """A18.T4: Mid-Target-Exit derselben Bar hat Vorrang vor BE-Arming."""
    env = _be_env(levels={60: 103.0}, lev_gate=True, be_trail=True)
    env.idx = BE_ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    while env.idx < 60 and env.position != 0:
        env.step(0)
    env.step(0)
    assert env.position == 0
    assert len(env.trade_log) == 1
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    assert trade["be_armed"] is False
    assert trade["be_stop_price"] == 0.0
    assert trade["be_stop_hit"] is False
    assert trade["lev_gated"] is True
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.lev_gated == 1


def test_a18_t5_combined_ko_precedence():
    """A18.T5: KO hat Vorrang vor BE-Stopp derselben Bar."""
    env = _be_env(levels={60: 101.5, 61: 101.6},
                  lows={61: 101.2, 62: 90.0},
                  lev_gate=True, be_trail=True)
    env.idx = BE_ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    while env.idx < 60 and env.position != 0:
        env.step(0)
    env.step(0)
    assert env.be_active is True
    env.step(0)
    assert env.position == 0
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "knockout"
    assert trade["knockout"] is True
    assert trade["be_stop_hit"] is False
    assert trade["be_armed"] is True
    assert env.ko_count == 1
    assert env.be_stop_count == 0
    assert env.be_armed_count == 1


def test_a18_t6_combined_trail_monotonicity():
    """A18.T6: Trail monoton in Gewinnrichtung auf herabgestuftem (60x) Trade."""
    env = _be_env(levels={60: 101.5, 61: 101.9, 62: 102.5, 63: 102.2, 64: 102.3},
                  lows={61: 101.3, 62: 101.8, 63: 101.6, 64: 102.0},
                  lev_gate=True, be_trail=True)
    env.idx = BE_ENTRY_IDX
    env.step(env.action_for_direction(1, cert_idx=3, size_idx=0))
    while env.idx < 60 and env.position != 0:
        env.step(0)
    env.step(0)
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_cert_idx == 3

    stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        stops.append(env.be_stop)
        assert env.be_stop <= float(env.series.close[j])
    assert all(b >= a for a, b in zip(stops, stops[1:]))
    assert stops[-1] > stops[0]
    assert env.trail_updates > 0
    assert env.be_armed_count == 1
    assert env.position == 1


def test_a18_t7_combined_reset_clears_all_counters():
    """A18.T7: reset() leert alle Gate- und BE-Zähler."""
    env = _be_env(levels={60: 101.5}, lows={61: 101.2},
                  lev_gate=True, be_trail=True)
    env.lev_gated = 3
    env.lev_blocked = 2
    env.be_armed_count = 4
    env.be_stop_count = 5
    env.trail_updates = 6
    env.entry_requested_cert_idx = 3
    env.entry_requested_leverage = 80.0
    env.entry_lev_gated = True
    env.be_active = True
    env.be_stop = 123.0

    env.reset(seed=0)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    assert env.entry_requested_cert_idx == 0
    assert env.entry_requested_leverage == 0.0
    assert env.entry_lev_gated is False
    assert env.be_active is False and env.be_stop == 0.0


def test_a18_t8_combined_legacy_bit_identity():
    """A18.T8: lev_gate=False, be_trail=False reproduziert P0-Golden."""
    import hashlib

    gold = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                        episode_len=200, random_start=False, seed=0,
                        lev_gate=False, be_trail=False)
    obs, _ = gold.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        obs, _reward, done, _truncated, _info = gold.step(
            int(rng.integers(gold.n_actions)))

    assert gold._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    assert gold.be_stop_count == 0 and gold.be_armed_count == 0
    assert gold.trail_updates == 0
    assert gold.be_active is False and gold.be_stop == 0.0
    assert all(t["be_armed"] is False for t in gold.trade_log)
    assert all(t["be_stop_hit"] is False for t in gold.trade_log)
    assert all(t["be_stop_price"] == 0.0 for t in gold.trade_log)
    assert all(t["lev_gated"] is False for t in gold.trade_log)
    assert all(t["requested_cert_idx"] == t["cert_idx"] for t in gold.trade_log)
    assert obs.shape == (60,)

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


# ---------------------------------------------------------------------------
# A24.T1–A24.T11: V8B späterer/moderaterer BE/Trail (A24.002)
# ---------------------------------------------------------------------------
# V8B verwendet die vorhandene BE/Trail-Infrastruktur mit späteren bzw.
# moderateren Schwellen: ``be_trigger_progress=0.65``,
# ``be_fee_cover_usd=15.0``, ``trail_atr=1.5`` und ``lev_gate=False``.
V8B_TRIGGER_PROGRESS = 0.65
V8B_FEE_COVER_USD = 15.0
V8B_TRAIL_ATR = 1.5


def _v8b_env(**kwargs) -> KOTradingEnv:
    """V6-Ziel-Env mit den V8B-Schwellen (später/moderater, ohne Gate)."""
    kwargs.setdefault("be_trail", True)
    kwargs.setdefault("be_trigger_progress", V8B_TRIGGER_PROGRESS)
    kwargs.setdefault("be_fee_cover_usd", V8B_FEE_COVER_USD)
    kwargs.setdefault("trail_atr", V8B_TRAIL_ATR)
    kwargs.setdefault("lev_gate", False)
    return _be_env(**kwargs)


def test_a24_t1_v8b_defaults_neutral():
    """A24.T1: Defaults neutral, BE/Trail-Flags ändern die Obs nicht."""
    env = _be_env()
    assert env.be_trail is False
    assert env.be_trigger_progress == 0.5
    assert env.be_fee_cover_usd == 20.0
    assert env.trail_atr == 1.0
    assert env.lev_gate is False
    assert env.be_active is False and env.be_stop == 0.0
    assert (env.be_armed_count, env.be_stop_count, env.trail_updates) == (0, 0, 0)

    legacy = _env()
    assert legacy.obs_dim == 60
    assert legacy._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)

    v8b = _v8b_env()
    assert v8b.be_trail is True
    assert v8b.be_trigger_progress == V8B_TRIGGER_PROGRESS
    assert v8b.be_fee_cover_usd == V8B_FEE_COVER_USD
    assert v8b.trail_atr == V8B_TRAIL_ATR
    assert v8b.lev_gate is False
    # Nur der V6-Zielblock (8 Werte) wächst; BE/Trail selbst bleibt obs-neutral.
    assert v8b.obs_dim == 68
    assert v8b.obs_dim == _be_env(be_trail=False).obs_dim
    assert v8b._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)


def test_a24_t2_v8b_later_arming():
    """A24.T2: Bei 50 % kein Arming, ab 65 % Fortschritt wird armiert."""
    env = _v8b_env(levels={60: 101.5, 61: 102.0, 62: 102.1})
    _enter(env)
    assert env._mid_progress(101.5) == pytest.approx(0.5)
    assert env._mid_progress(102.0) >= env.be_trigger_progress

    env.idx = 60
    env.step(0)
    assert env.be_active is False and env.be_armed_count == 0
    assert env.be_stop == 0.0

    env.idx = 61
    env.step(0)
    assert env.position == 1 and env.trade_log == []
    assert env.be_active is True
    assert env.be_armed_count == 1
    assert env.trail_updates == 0          # Arming-Level liegt über dem Trail
    assert env.be_stop == pytest.approx(_be_level(env))
    assert env.entry_price < env.be_stop <= float(env.series.close[61])


def test_a24_t3_v8b_no_arming_below_threshold():
    """A24.T3: Fortschritt unter 0.65 armiert nicht (auch knapp darunter)."""
    env = _v8b_env(levels={60: 101.4, 61: 101.92, 62: 101.0})
    _enter(env)
    for j, price in ((60, 101.4), (61, 101.92)):
        assert env._mid_progress(price) < env.be_trigger_progress
        env.idx = j
        env.step(0)
        assert env.be_active is False
        assert env.be_armed_count == 0
        assert env.be_stop == 0.0

    assert env.position == 1 and env.trade_log == []
    assert env.be_stop_count == 0 and env.trail_updates == 0


def test_a24_t4_v8b_moderate_cover():
    """A24.T4: 15 $ Cover ergibt einen kleineren BE-Puffer als 20/30 $."""
    stops = {}
    for cover in (V8B_FEE_COVER_USD, 20.0, 30.0):
        env = _v8b_env(levels={60: 102.0, 61: 102.0}, trail_atr=0.0,
                       be_fee_cover_usd=cover)
        _enter(env)
        env.idx = 60
        env.step(0)
        assert env.be_active is True and env.be_armed_count == 1
        stops[cover] = env.be_stop
        # Der Clamp greift nicht: Stopp ist exakt das Rechenniveau.
        assert env.be_stop == pytest.approx(_be_level(env))
        assert env.be_stop > env.entry_price

    assert stops[V8B_FEE_COVER_USD] < stops[20.0] < stops[30.0]
    assert (stops[V8B_FEE_COVER_USD] - 100.0) < (stops[20.0] - 100.0)
    # Direkte Rechnung bestätigt das monotone Puffer-Verhalten.
    direkt = [be_stop_price(100.0, 22.0, 200.0, 20.0, 1, cover)
              for cover in (15.0, 20.0, 30.0)]
    assert direkt[0] < direkt[1] < direkt[2]


def test_a24_t5_v8b_wider_trail():
    """A24.T5: 1.5 ATR trailen weiter als 1.0 ATR; ``trail_updates`` zählt."""
    levels = {60: 107.0, 61: 107.5, 62: 108.0, 63: 108.2}
    stops = {}
    for trail in (V8B_TRAIL_ATR, 1.0):
        env = _v8b_env(levels=levels, mid_frac=0.10, trail_atr=trail)
        _enter(env)
        env.idx = 60
        env.step(0)
        assert env.be_active is True and env.be_armed_count == 1
        assert env.trail_updates == 1      # Arming zieht sofort nach

        s = [env.be_stop]
        for j in (61, 62):
            env.idx = j
            env.step(0)
            s.append(env.be_stop)
            assert env.be_stop <= float(env.series.close[j])

        stops[trail] = s
        assert env.position == 1 and env.trade_log == []
        assert all(b >= a for a, b in zip(s, s[1:]))
        assert s[-1] > s[0]
        # Arming plus jeder echte Anstieg zählt genau eine Aktualisierung.
        assert env.trail_updates == 1 + sum(1 for a, b in zip(s, s[1:]) if b > a)

    assert all(w < n for w, n in zip(stops[V8B_TRAIL_ATR], stops[1.0]))


def test_a24_t6_v8b_monotonic_trail():
    """A24.T6: Long steigt nur, Short fällt nur; ``trail_atr=0`` friert ein."""
    long_levels = {60: 106.6, 61: 107.5, 62: 107.2, 63: 108.0, 64: 108.2}
    env = _v8b_env(levels=long_levels, mid_frac=0.10)
    _enter(env)
    env.idx = 60
    env.step(0)
    long_stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        long_stops.append(env.be_stop)
        assert env.be_stop <= float(env.series.close[j])
    assert all(b >= a for a, b in zip(long_stops, long_stops[1:]))
    assert long_stops[-1] > long_stops[0]
    assert env.trail_updates == 1 + sum(
        1 for a, b in zip(long_stops, long_stops[1:]) if b > a)
    assert env.position == 1

    short_levels = {60: 93.4, 61: 92.8, 62: 93.0, 63: 92.5, 64: 92.3}
    env = _v8b_env(levels=short_levels, mid_frac=0.10)
    _enter(env, direction=-1)
    env.idx = 60
    env.step(0)
    short_stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        short_stops.append(env.be_stop)
        assert env.be_stop >= float(env.series.close[j])
    assert all(b <= a for a, b in zip(short_stops, short_stops[1:]))
    assert short_stops[-1] < short_stops[0]
    assert env.trail_updates == 1 + sum(
        1 for a, b in zip(short_stops, short_stops[1:]) if b < a)
    assert env.position == -1

    # ``trail_atr=0.0`` schaltet das Nachziehen ab: Stopp bleibt auf BE-Level.
    flat = _v8b_env(levels={60: 106.6, 61: 107.5, 62: 108.0, 63: 108.2},
                    mid_frac=0.10, trail_atr=0.0)
    _enter(flat)
    flat.idx = 60
    flat.step(0)
    level = flat.be_stop
    assert level == pytest.approx(_be_level(flat))
    for j in (61, 62):
        flat.idx = j
        flat.step(0)
        assert flat.be_stop == pytest.approx(level)
    assert flat.trail_updates == 0
    assert flat.be_active is True and flat.position == 1


def test_a24_t7_v8b_ko_precedence():
    """A24.T7: KO und BE-Stopp derselben Bar -> KO gewinnt, kein BE-Zähler."""
    env = _v8b_env(levels={60: 102.0, 61: 102.1},
                   lows={61: 101.9, 62: 90.0})
    _enter(env)
    env.idx = 60
    env.step(0)
    assert env.be_active is True and env.be_armed_count == 1

    env.idx = 61
    info = env.step(0)[4]
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "knockout"
    assert trade["knockout"] is True
    assert trade["be_stop_hit"] is False
    assert trade["be_armed"] is True       # Stopp war armiert, KO gewinnt
    assert env.ko_count == 1
    assert env.be_stop_count == 0
    assert info["knockout_count"] == 1
    assert info["be_stop_count"] == 0
    assert info["be_armed_count"] == 1


def test_a24_t8_v8b_mid_target_precedence():
    """A24.T8: Mid-Target-Exit derselben Bar verhindert das Arming."""
    env = _v8b_env(levels={60: 103.0})
    _enter(env)
    assert env._mid_progress(103.0) >= env.be_trigger_progress

    env.idx = 60
    env.step(0)
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    assert trade["mid_exit"] is True
    assert trade["be_armed"] is False
    assert trade["be_stop_price"] == 0.0
    assert trade["be_stop_hit"] is False
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.be_active is False and env.be_stop == 0.0


def test_a24_t9_v8b_reset_clears():
    """A24.T9: ``reset()`` setzt BE-Zähler und -Zustand zurück."""
    env = _v8b_env(levels={60: 102.0, 61: 102.0})
    _enter(env)
    env.idx = 60
    env.step(0)
    assert env.be_active is True
    assert env.be_stop > 0.0 and env.be_armed_count == 1

    env.be_stop_count = 2
    env.trail_updates = 3
    env.reset(seed=0)
    assert (env.be_armed_count, env.be_stop_count, env.trail_updates) == (0, 0, 0)
    assert env.be_active is False and env.be_stop == 0.0

    info = env.step(0)[4]
    assert info["be_armed_count"] == 0
    assert info["be_stop_count"] == 0
    assert info["trail_updates"] == 0


def test_a24_t10_v8b_legacy_bit_identity():
    """A24.T10: ``be_trail=False`` (trotz V8B-Schwellen) reproduziert P0."""
    gold = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                        episode_len=200, random_start=False, seed=0,
                        lev_gate=False, be_trail=False,
                        be_trigger_progress=V8B_TRIGGER_PROGRESS,
                        be_fee_cover_usd=V8B_FEE_COVER_USD,
                        trail_atr=V8B_TRAIL_ATR)
    obs, _ = gold.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        obs, _reward, done, _truncated, _info = gold.step(
            int(rng.integers(gold.n_actions)))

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
    assert gold.be_armed_count == 0 and gold.be_stop_count == 0
    assert gold.trail_updates == 0
    assert all(t["be_armed"] is False for t in gold.trade_log)
    assert all(t["be_stop_price"] == 0.0 for t in gold.trade_log)
    assert all(t["be_stop_hit"] is False for t in gold.trade_log)
    assert obs.shape == (60,)


def test_a24_t11_v8b_no_gate_counters():
    """A24.T11: ``lev_gate=False`` zählt nicht und loggt keine Gate-Effekte."""
    for direction in (1, -1):
        env = _env(lev_gate=False)
        assert env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)

        env.idx = ENTRY_IDX
        info = env.step(
            env.action_for_direction(direction, cert_idx=3, size_idx=0))[4]
        assert env.position == direction
        assert env.cert_idx == 3 and env.leverage == 80.0
        assert env.lev_gated == 0 and env.lev_blocked == 0
        assert info["lev_gated"] == 0 and info["lev_blocked"] == 0

        env.step(1)
        trade = env.trade_log[-1]
        assert trade["leverage"] == 80.0
        assert trade["cert_idx"] == trade["requested_cert_idx"] == 3
        assert trade["lev_gated"] is False
        # Ohne Gate bleiben die Gate-Werte neutral (keine Umstufung).
        assert trade["requested_leverage"] == pytest.approx(80.0)
        assert env.lev_gated == 0 and env.lev_blocked == 0


# ---------------------------------------------------------------------------
# A25.T1–A25.T12: V8C Kombination gezieltes Gate (V8A) + späterer BE/Trail (V8B)
# ---------------------------------------------------------------------------
# V8C vereinigt das gezielte MR-/KO-Gate aus V8A (``gate_max_mr_ratio=2.0``,
# ``gate_block_mr_ratio=2.67``, V7-Gate 1.0/0.8/3.0, Fallback 60→30) mit dem
# späteren/moderateren BE-/Trail-Schutz aus V8B
# (``be_trigger_progress=0.65``, ``be_fee_cover_usd=15.0``, ``trail_atr=1.5``).
V8C_GATE_MAX_MR_RATIO = 2.0
V8C_GATE_BLOCK_MR_RATIO = 2.67
V8C_TRIGGER_PROGRESS = 0.65
V8C_FEE_COVER_USD = 15.0
V8C_TRAIL_ATR = 1.5
# Bei flacher Serie (Kurs 100, ``ko_buffer=0.005``) ist der 80x-``entry_mr_ratio``
# ``mid_frac / 0.0175``: 0.04 -> 2.29 (Downgrade-Bereich), 0.05 -> 2.86 (Block).
V8C_DOWNGRADE_MID = 0.04
V8C_BLOCK_MID = 0.05


def _v8c_env(mid_frac: float = V8C_DOWNGRADE_MID, **kwargs) -> KOTradingEnv:
    """V6-Ziel-Env mit den V8C-Schwellen (Gate + späterer/moderater BE/Trail)."""
    kwargs.setdefault("lev_gate", True)
    kwargs.setdefault("gate_min_ko_atr", 1.0)
    kwargs.setdefault("gate_max_atr_pct", 0.8)
    kwargs.setdefault("gate_max_dist_atr", 3.0)
    kwargs.setdefault("gate_fallback_certs", (60.0, 30.0))
    kwargs.setdefault("gate_max_mr_ratio", V8C_GATE_MAX_MR_RATIO)
    kwargs.setdefault("gate_block_mr_ratio", V8C_GATE_BLOCK_MR_RATIO)
    kwargs.setdefault("risk_cycle", True)
    kwargs.setdefault("be_trail", True)
    kwargs.setdefault("be_trigger_progress", V8C_TRIGGER_PROGRESS)
    kwargs.setdefault("be_fee_cover_usd", V8C_FEE_COVER_USD)
    kwargs.setdefault("trail_atr", V8C_TRAIL_ATR)
    return _be_env(mid_frac=mid_frac, **kwargs)


def _v8c_enter(env: KOTradingEnv, direction: int = 1):
    """Einstieg zum Close von ``BE_ENTRY_IDX`` mit angefragtem 80x (cert 3)."""
    env.idx = BE_ENTRY_IDX
    return env.step(env.action_for_direction(direction, cert_idx=3, size_idx=0))[4]


def test_a25_t1_v8c_downgrade_arms_later_be():
    """A25.T1: MR-Gate stuft 80x->60x; BE armiert erst ab 0.65, nicht bei 0.5."""
    env = _v8c_env(levels={60: 102.0, 61: 102.8, 62: 102.8},
                   gate_min_ko_atr=0.0, gate_max_atr_pct=1.0,
                   gate_max_dist_atr=99.0)
    ratio = env._entry_edge(BE_ENTRY_IDX, 3, 0, 1)[2]
    assert env.gate_max_mr_ratio < ratio < env.gate_block_mr_ratio
    # Nur das MR-Kriterium scheitert; die anderen V8A-Kriterien sind gelockert.
    assert env._lev_gate_allows(BE_ENTRY_IDX, 3, 0, 1) is False
    assert env._resolve_lev_gate(BE_ENTRY_IDX, 3, 0, 1) == (2, True, False)

    info = _v8c_enter(env)
    assert env.position == 1
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_cert_idx == 3
    assert env.entry_requested_leverage == 80.0
    assert env.entry_lev_gated is True
    assert env.lev_gated == 1 and env.lev_blocked == 0
    assert info["lev_gated"] == 1 and info["lev_blocked"] == 0

    env.idx = 60
    env.step(0)
    assert env._mid_progress(102.0) == pytest.approx(0.5)
    assert env.be_active is False and env.be_armed_count == 0
    assert env.be_stop == 0.0

    env.idx = 61
    env.step(0)
    assert env._mid_progress(102.8) >= env.be_trigger_progress
    assert env.be_active is True and env.be_armed_count == 1
    assert env.be_stop > env.entry_price

    env.idx = 62
    env.step(1)
    trade = env.trade_log[-1]
    assert trade["requested_cert_idx"] == 3
    assert trade["requested_leverage"] == 80.0
    assert trade["cert_idx"] == 2
    assert trade["leverage"] == 60.0
    assert trade["lev_gated"] is True
    assert trade["be_armed"] is True


def test_a25_t2_v8c_blocked_entry_no_be():
    """A25.T2: Blockschwelle verhindert den Trade; kein BE, keine Zähler."""
    env = _v8c_env(mid_frac=V8C_BLOCK_MID, levels={60: 102.0, 61: 102.0})
    ratio = env._entry_edge(BE_ENTRY_IDX, 3, 0, 1)[2]
    assert ratio >= env.gate_block_mr_ratio
    assert env.gate_fallback_certs == (60.0, 30.0)   # Fallback vorhanden
    assert env._resolve_lev_gate(BE_ENTRY_IDX, 3, 0, 1) == (3, False, True)

    # Gegenprobe zum Kurzschluss: 80x scheitert am MR-Gate
    # (``ratio > gate_max_mr_ratio``); ohne ``gate_block_mr_ratio`` würde der
    # 60x-Fallback die Edge-Prüfung bestehen und real handeln. Genau diesen
    # Fallback verhindert die Blockschwelle im Original oben.
    kontrolle = _v8c_env(mid_frac=V8C_BLOCK_MID, levels={60: 102.0, 61: 102.0},
                         gate_block_mr_ratio=99.0)
    assert kontrolle._entry_edge(BE_ENTRY_IDX, 3, 0, 1)[2] == pytest.approx(ratio)
    assert kontrolle._lev_gate_allows(BE_ENTRY_IDX, 3, 0, 1) is False
    assert kontrolle.entry_edge_ok(BE_ENTRY_IDX, 2, 0, 1) is True
    assert kontrolle._resolve_lev_gate(BE_ENTRY_IDX, 3, 0, 1) == (2, True, False)
    kontrolle_info = _v8c_enter(kontrolle)
    assert kontrolle.position == 1
    assert kontrolle.cert_idx == 2 and kontrolle.leverage == 60.0
    assert kontrolle.lev_gated == 1 and kontrolle.lev_blocked == 0
    assert kontrolle_info["lev_gated"] == 1
    assert kontrolle_info["lev_blocked"] == 0

    vorher = (env.consec_loss_streak, env.consec_ko_streak,
              env.bars_since_peak, env.current_drawdown)
    info = _v8c_enter(env)
    assert env.position == 0
    assert env.lev_blocked == 1 and env.lev_gated == 0
    assert info["lev_blocked"] == 1 and info["lev_gated"] == 0
    assert env.trade_log == []
    assert env.be_active is False and env.be_stop == 0.0
    assert (env.be_armed_count, env.be_stop_count, env.trail_updates) == (0, 0, 0)
    assert info["be_armed_count"] == 0 and info["be_stop_count"] == 0
    assert (env.consec_loss_streak, env.consec_ko_streak,
            env.bars_since_peak, env.current_drawdown) == vorher


def test_a25_t3_v8c_later_arming_threshold():
    """A25.T3: 0.65-Schwelle verschiebt das Arming; 15 $ Cover senkt das BE-Level."""
    stops = {}
    for cover in (V8C_FEE_COVER_USD, 20.0):
        env = _v8c_env(levels={60: 102.0, 61: 102.8, 62: 102.8},
                       be_fee_cover_usd=cover, trail_atr=0.0)
        _v8c_enter(env)
        env.idx = 60
        env.step(0)
        assert env._mid_progress(102.0) < env.be_trigger_progress
        assert env.be_active is False and env.be_armed_count == 0

        env.idx = 61
        env.step(0)
        assert env._mid_progress(102.8) >= env.be_trigger_progress
        assert env.be_active is True and env.be_armed_count == 1
        assert env.be_stop == pytest.approx(_be_level(env))
        stops[cover] = env.be_stop

    assert (stops[V8C_FEE_COVER_USD] - 100.0) < (stops[20.0] - 100.0)
    # Direkte Rechnung bestätigt den kleineren 15 $-Puffer am 60x-Level.
    direkt = [be_stop_price(100.0, 60.0, 200.0, 20.0, 1, cover)
              for cover in (V8C_FEE_COVER_USD, 20.0)]
    assert direkt[0] < direkt[1]
    assert stops[V8C_FEE_COVER_USD] == pytest.approx(direkt[0])


def test_a25_t4_v8c_less_aggressive_trail():
    """A25.T4: 1.5-ATR-Trail zieht weiter als 1.0 ATR (herabgestufter 60x-Trade)."""
    levels = {60: 102.8, 61: 103.1, 62: 103.5, 63: 103.5, 64: 103.5}
    stops = {}
    for trail in (V8C_TRAIL_ATR, 1.0):
        env = _v8c_env(levels=levels, trail_atr=trail)
        _v8c_enter(env)
        assert env.cert_idx == 2 and env.leverage == 60.0
        env.idx = 60
        env.step(0)
        assert env.be_active is True and env.be_armed_count == 1

        s = [env.be_stop]
        for j in (61, 62, 63):
            env.idx = j
            env.step(0)
            assert env.position == 1 and env.trade_log == []
            s.append(env.be_stop)
            assert env.be_stop <= float(env.series.close[j])
        assert all(b >= a for a, b in zip(s, s[1:]))
        assert s[-1] > s[0]
        assert env.trail_updates > 0
        stops[trail] = s

    # Weiterer Trail bleibt unter dem engeren 1.0-ATR-Stopp (weniger Treffer).
    assert all(w <= n for w, n in zip(stops[V8C_TRAIL_ATR], stops[1.0]))
    assert stops[V8C_TRAIL_ATR][-1] < stops[1.0][-1]


def test_a25_t5_v8c_be_stop_uses_effective_leverage():
    """A25.T5: BE-Stopp nutzt den effektiven 60x-Hebel, nicht das angefragte 80x."""
    env = _v8c_env(levels={60: 102.8, 61: 102.8}, trail_atr=0.0)
    _v8c_enter(env)
    env.idx = 60
    env.step(0)
    assert env.be_active is True and env.be_armed_count == 1
    assert env.leverage == 60.0 and env.entry_requested_leverage == 80.0

    gebuehren = env.entry_fee + env.partial_fees + env.trade_fee
    effektiv = be_stop_price(env.entry_price, 60.0, env.stake, gebuehren,
                             env.position, env.be_fee_cover_usd)
    angefragt = be_stop_price(env.entry_price, 80.0, env.stake, gebuehren,
                              env.position, env.be_fee_cover_usd)
    assert env.be_stop == pytest.approx(effektiv)
    assert env.be_stop != pytest.approx(angefragt)
    assert angefragt < effektiv          # 80x bräuchte weniger Kursabstand


def test_a25_t6_v8c_mid_target_precedence():
    """A25.T6: Mid-Target-Exit derselben Bar hat Vorrang, kein BE-Arming."""
    env = _v8c_env(levels={60: 104.0})
    _v8c_enter(env)
    env.idx = 60
    env.step(0)
    assert env.position == 0
    assert len(env.trade_log) == 1

    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "mid_target"
    assert trade["mid_exit"] is True
    assert trade["be_armed"] is False
    assert trade["be_stop_price"] == 0.0
    assert trade["be_stop_hit"] is False
    # Das Gate bleibt wirksam (Downgrade dokumentiert), das Arming aber nicht.
    assert trade["lev_gated"] is True
    assert env.lev_gated == 1
    assert (env.be_armed_count, env.be_stop_count) == (0, 0)
    assert env.be_active is False and env.be_stop == 0.0


def test_a25_t7_v8c_ko_precedence():
    """A25.T7: KO und BE-Stopp derselben Bar -> KO gewinnt."""
    env = _v8c_env(levels={60: 102.8, 61: 102.9},
                   lows={61: 102.4, 62: 90.0})
    _v8c_enter(env)
    env.idx = 60
    env.step(0)
    assert env.be_active is True and env.be_armed_count == 1
    assert env.leverage == 60.0

    env.idx = 61
    info = env.step(0)[4]
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "knockout"
    assert trade["knockout"] is True
    assert trade["be_stop_hit"] is False
    assert trade["be_armed"] is True       # Stopp war armiert, KO gewinnt
    assert env.ko_count == 1
    assert env.be_stop_count == 0
    assert env.be_armed_count == 1
    assert info["knockout_count"] == 1
    assert info["be_stop_count"] == 0


def test_a25_t8_v8c_trail_monotonicity():
    """A25.T8: Trail steigt monoton, bleibt geklemmt, auf herabgestuftem 60x-Trade."""
    env = _v8c_env(levels={60: 102.8, 61: 103.1, 62: 103.5, 63: 103.2, 64: 103.4})
    _v8c_enter(env)
    assert env.cert_idx == 2 and env.leverage == 60.0
    assert env.entry_requested_leverage == 80.0

    env.idx = 60
    env.step(0)
    assert env.be_active is True
    stops = [env.be_stop]
    for j in (61, 62, 63):
        env.idx = j
        env.step(0)
        stops.append(env.be_stop)
        assert env.be_stop <= float(env.series.close[j])
    assert all(b >= a for a, b in zip(stops, stops[1:]))
    assert stops[-1] > stops[0]
    assert env.trail_updates > 0
    assert env.be_armed_count == 1
    assert env.position == 1
    assert env.trade_log == []


def test_a25_t9_v8c_reset_clears_all():
    """A25.T9: reset() leert Gate-, BE- und Risiko-/Zyklus-Zähler."""
    env = _v8c_env(levels={60: 102.0, 61: 102.8, 62: 102.8})
    _v8c_enter(env)
    env.idx = 60
    env.step(0)
    env.idx = 61
    env.step(0)
    assert env.lev_gated == 1 and env.be_active is True

    env.lev_blocked = 2
    env.be_stop_count = 3
    env.trail_updates = 4
    env.consec_loss_streak = 2
    env.consec_ko_streak = 1
    env.bars_since_peak = 7
    env.max_loss_streak = 2
    env.max_ko_streak = 1
    env.max_bars_since_peak = 9
    env.current_drawdown = 0.123

    env.reset(seed=0)
    assert env.lev_gated == 0 and env.lev_blocked == 0
    assert env.be_armed_count == 0 and env.be_stop_count == 0
    assert env.trail_updates == 0
    assert env.entry_requested_cert_idx == 0
    assert env.entry_requested_leverage == 0.0
    assert env.entry_lev_gated is False
    assert env.be_active is False and env.be_stop == 0.0
    assert env.consec_loss_streak == 0 and env.consec_ko_streak == 0
    assert env.bars_since_peak == 0
    assert env.max_loss_streak == 0 and env.max_ko_streak == 0
    assert env.max_bars_since_peak == 0
    assert env.current_drawdown == 0.0

    info = env.step(0)[4]
    assert info["lev_gated"] == 0 and info["lev_blocked"] == 0
    assert info["consec_loss_streak"] == 0 and info["bars_since_peak"] == 0


def test_a25_t10_v8c_legacy_bit_identity():
    """A25.T10: lev_gate=False, be_trail=False reproduziert P0-Golden."""
    gold = KOTradingEnv(series_pool=_pool(), profiles=("ml4t",),
                        episode_len=200, random_start=False, seed=0,
                        lev_gate=False, be_trail=False,
                        gate_max_mr_ratio=V8C_GATE_MAX_MR_RATIO,
                        gate_block_mr_ratio=V8C_GATE_BLOCK_MR_RATIO,
                        gate_min_ko_atr=1.0, gate_max_atr_pct=0.8,
                        gate_max_dist_atr=3.0,
                        be_trigger_progress=V8C_TRIGGER_PROGRESS,
                        be_fee_cover_usd=V8C_FEE_COVER_USD,
                        trail_atr=V8C_TRAIL_ATR)
    obs, _ = gold.reset(seed=0)
    rng = np.random.default_rng(42)
    done = False
    while not done:
        obs, _reward, done, _truncated, _info = gold.step(
            int(rng.integers(gold.n_actions)))

    assert gold._resolve_lev_gate(ENTRY_IDX, 3, 0, 1) == (3, False, False)
    assert gold.lev_gated == 0 and gold.lev_blocked == 0
    assert gold.be_armed_count == 0 and gold.be_stop_count == 0
    assert gold.trail_updates == 0
    assert all(t["be_armed"] is False for t in gold.trade_log)
    assert all(t["be_stop_hit"] is False for t in gold.trade_log)
    assert all(t["be_stop_price"] == 0.0 for t in gold.trade_log)
    assert all(t["lev_gated"] is False for t in gold.trade_log)
    assert all(t["requested_cert_idx"] == t["cert_idx"] for t in gold.trade_log)
    assert obs.shape == (60,)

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


def test_a25_t11_v8c_risk_cycle_causality():
    """A25.T11: Gate und Risiko-/Zyklus-Diagnose nutzen keine Zukunftsdaten."""
    basis = make_series()
    aktionen = {30: ("entry", 1, 3), 38: ("close", 0, 0), 42: ("entry", 1, 3)}

    def _bau(serie):
        env = KOTradingEnv(
            series_pool=[(serie, 0, len(serie) - 1)], profiles=("ml4t",),
            mid_mode="v6", lev_gate=True, gate_min_ko_atr=1.0,
            gate_max_atr_pct=0.8, gate_max_dist_atr=3.0,
            gate_max_mr_ratio=V8C_GATE_MAX_MR_RATIO,
            gate_block_mr_ratio=V8C_GATE_BLOCK_MR_RATIO,
            risk_cycle=True, be_trail=True,
            be_trigger_progress=V8C_TRIGGER_PROGRESS,
            be_fee_cover_usd=V8C_FEE_COVER_USD, trail_atr=V8C_TRAIL_ATR,
            seed=0, random_start=False)
        env.reset(seed=0)
        return env

    def _fahren(env):
        for j in range(30, ENTRY_IDX):
            env.idx = j
            eintrag = aktionen.get(j)
            if eintrag is None:
                aktion = 0
            elif eintrag[0] == "close":
                aktion = 1
            else:
                aktion = env.action_for_direction(
                    eintrag[1], cert_idx=eintrag[2], size_idx=0)
            env.step(aktion)
        return env

    basis_env = _fahren(_bau(basis))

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
    zukunft_env = _fahren(_bau(manipuliert))

    # Bis einschließlich ``ENTRY_IDX`` ist der Zustand identisch (kausal).
    assert len(basis_env.trade_log) == len(zukunft_env.trade_log)
    assert len(basis_env.trade_log) >= 1
    assert any(t["lev_gated"] for t in basis_env.trade_log)
    assert basis_env.entry_risk_snapshot is not None

    assert (basis_env._entry_edge(ENTRY_IDX, 3, 0, 1)
            == pytest.approx(zukunft_env._entry_edge(ENTRY_IDX, 3, 0, 1)))
    assert (basis_env._lev_gate_allows(ENTRY_IDX, 3, 0, 1)
            == zukunft_env._lev_gate_allows(ENTRY_IDX, 3, 0, 1))
    assert (basis_env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1)
            == zukunft_env._resolve_lev_gate(ENTRY_IDX, 3, 0, 1))
    assert basis_env.entry_risk_snapshot == zukunft_env.entry_risk_snapshot

    for feld in ("consec_loss_streak", "consec_ko_streak", "bars_since_peak",
                 "max_loss_streak", "max_ko_streak", "max_bars_since_peak",
                 "lev_gated", "lev_blocked"):
        assert getattr(basis_env, feld) == getattr(zukunft_env, feld)
    assert basis_env.current_drawdown == pytest.approx(
        zukunft_env.current_drawdown)


def test_a25_t12_v8c_risk_cycle_counters():
    """A25.T12: Verlust-/KO-Serien und Drawdown-Zähler laufen, reset() leert sie."""
    env = _be_env(levels={60: 99.0, 61: 99.0, 62: 99.0, 63: 99.0,
                          64: 99.0, 65: 99.0},
                  lows={66: 90.0}, be_trail=False, risk_cycle=True)
    _enter(env)
    assert env.position == 1
    assert env.entry_risk_snapshot == (0, 0, 0, 0.0)

    # Verlusttrade 1: Einstieg 100, Ausstieg 99 (22x, 200 $).
    env.idx = 60
    env.step(0)
    env.idx = 61
    env.step(1)
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "close"
    assert trade["net_pnl_usd"] < 0.0
    assert trade["loss_streak_before"] == 0
    assert env.consec_loss_streak == 1
    assert env.max_loss_streak == 1
    assert env.bars_since_peak > 0
    assert env.current_drawdown > 0.0
    assert env.consec_ko_streak == 0

    # Verlusttrade 2: Verlustserie wächst.
    env.idx = 62
    env.step(env.action_for_direction(1, cert_idx=0, size_idx=0))
    env.idx = 63
    env.step(0)
    env.idx = 64
    env.step(1)
    assert env.trade_log[-1]["net_pnl_usd"] <= 0.0
    assert env.consec_loss_streak == 2
    assert env.max_loss_streak == 2
    assert env.trade_log[-1]["loss_streak_before"] == 1

    # KO-Trade: KO-Serie steigt, Verlustserie läuft weiter, Drawdown wächst.
    env.idx = 64
    env.step(env.action_for_direction(1, cert_idx=0, size_idx=0))
    assert env.position == 1
    env.idx = 65
    env.step(0)
    trade = env.trade_log[-1]
    assert trade["exit_reason"] == "knockout"
    assert env.ko_count == 1
    assert env.consec_ko_streak == 1
    assert env.max_ko_streak == 1
    assert env.consec_loss_streak == 3
    assert env.max_bars_since_peak >= env.bars_since_peak > 0
    assert trade["ko_streak_before"] == 0
    assert trade["bars_since_peak_at_entry"] >= 0

    env.reset(seed=0)
    assert env.consec_loss_streak == 0 and env.consec_ko_streak == 0
    assert env.bars_since_peak == 0
    assert env.max_loss_streak == 0 and env.max_ko_streak == 0
    assert env.max_bars_since_peak == 0
    assert env.current_drawdown == 0.0
    assert env.ko_count == 0
