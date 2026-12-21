"""A39: QuantLib-Pricing, Journal-Vertrag, Exit-Regeln, Stress und Simulation."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from vol_pipeline import config_guard, thesis_journal, thesis_rules, thesis_stress
from vol_pipeline import thesis_simulation as sim
from vol_pipeline import thesis_structures as structures
from vol_pipeline.pricing import quantlib_pricer as qlp

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _rules() -> dict:
    return thesis_rules.load_rules_checked(CONFIG_DIR / "thesis_rules.yaml")


def _calendar(start: str = "2025-01-02", count: int = 60) -> list[str]:
    days: list[str] = []
    current = date.fromisoformat(start)
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def _ohlcv(days: list[str], ticker: str = "NVDA") -> pd.DataFrame:
    rows = []
    for index, day in enumerate(days):
        spot = 100.0 + 0.25 * index + 1.5 * math.sin(index / 3.0)
        rows.append(
            {
                "timestamp": f"{day}T00:00:00Z",
                "ticker": ticker,
                "timeframe": "1d",
                "adjusted": True,
                "open": round(spot * 0.995, 6),
                "high": round(spot * 1.01, 6),
                "low": round(spot * 0.99, 6),
                "close": round(spot, 6),
                "volume": 1_000_000,
                "source": "yahoo",
            }
        )
    return pd.DataFrame(rows)


def _events(days: list[str], ticker: str = "NVDA") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "timestamp": f"{days[30]}T14:30:00Z",
                "ticker": ticker,
                "direction": 0,
                "event_type": "earnings_8k",
                "confidence": 1.0,
                "session": "pre_market",
            }
        ]
    )


def _vix(days: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"date": day, "close": 18.0 + 0.01 * (index % 3), "source": "cboe"}
            for index, day in enumerate(days)
        ]
    )


def _structure(rules: dict, strategy: str = "S1", structure_type: str = "long_straddle"):
    low, high = structures.dte_bounds(rules, strategy, variant=0)
    dte = int(round((low + high) / 2.0))
    valuation_date = "2025-01-16"
    return structures.build_structure(
        structure_type,
        strategy=strategy,
        ticker="NVDA",
        valuation_date=valuation_date,
        spot=100.0,
        rules=rules,
        expiry=(date.fromisoformat(valuation_date) + timedelta(days=dte)).isoformat(),
        pricing_mode="quantlib_theory",
        iv=0.20,
    )


def _mark(structure, day: str = "2025-01-17", spot: float = 101.0, iv: float = 0.18):
    return structures.mark_structure(
        structure, valuation_date=day, spot=spot, iv=iv, pricing_mode="quantlib_theory"
    )


def _trade_record(structure=None, mark=None, **overrides):
    rules = _rules()
    structure = structure or _structure(rules)
    mark = mark or _mark(structure)
    payload = {
        "trade_id": "NVDA|2025-02-13T14:30:00Z|S1|long_straddle|0001",
        "structure": structure,
        "exit_mark": mark,
        "earnings_date": "2025-02-13",
        "split": "validation",
        "regime_tag": "low_vol",
        "signal_timestamp": "2025-02-13T14:30:00Z",
        "iv_rank": 50.0,
        "iv_percentile": 50.0,
        "iv_source": "quantlib_theory",
        "expected_move": 0.0,
        "underlying_status": "low_vol",
        "portfolio_phase": "Normal",
        "drawdown_pct": 0.0,
        "open_risk_pct": 0.5,
        "capital_usd": 100_000.0,
        "exit_reason": "iv_time_stop",
        "entry_date": structure.valuation_date,
        "exit_date": "2025-01-17",
        "holding_trading_days": 1,
        "contracts": 1,
        "risk_per_contract_usd": 250.0,
        "price_history": [
            {
                "date": structure.valuation_date,
                "spot": 100.0,
                "iv": 0.20,
                "structure_value_usd": structure.entry_mid_usd,
                "net_pnl_usd": 0.0,
            }
        ],
        "exit_iv": 0.18,
    }
    payload.update(overrides)
    return thesis_journal.build_trade_record(**payload)


def _png_dpi(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    index = 8
    while index < len(data):
        length = int.from_bytes(data[index : index + 4], "big")
        kind = data[index + 4 : index + 8]
        if kind == b"pHYs":
            x = int.from_bytes(data[index + 8 : index + 12], "big")
            y = int.from_bytes(data[index + 12 : index + 16], "big")
            return int(x / 39.3701 + 0.5), int(y / 39.3701 + 0.5)
        index += 12 + length
    raise AssertionError("PNG ohne pHYs")


# --- Pricing ---------------------------------------------------------------


def test_quantlib_version_and_fail_closed_import(monkeypatch) -> None:
    assert qlp.quantlib_version() == "1.44.1"
    assert qlp.require_quantlib() is not None

    class _FakeQuantLib:
        __version__ = "0.0.0"

    monkeypatch.setitem(sys.modules, "QuantLib", _FakeQuantLib())
    monkeypatch.setattr(qlp, "_quantlib_cache", None)
    with pytest.raises(qlp.PricingError, match="1.44.1"):
        qlp.require_quantlib()


def test_reference_price_put_call_parity_and_greeks() -> None:
    assumptions = qlp.MarketAssumptions(valuation_date="2025-01-02")
    call = qlp.OptionSpec("call", 100.0, "2025-02-01")
    put = qlp.OptionSpec("put", 100.0, "2025-02-01")
    call_price = qlp.price_option(call, 100.0, 0.20, assumptions)
    put_price = qlp.price_option(put, 100.0, 0.20, assumptions)
    assert call_price == pytest.approx(2.4512622091842364, abs=1e-10)
    expiry_years = qlp.option_greeks(call, 100.0, 0.20, assumptions)["expiry_years"]
    parity = 100.0 * math.exp(-0.0 * expiry_years) - 100.0 * math.exp(
        -0.04 * expiry_years
    )
    assert call_price - put_price == pytest.approx(parity, abs=1e-6)

    greeks = qlp.option_greeks(call, 100.0, 0.20, assumptions)
    assert 0.0 < greeks["delta"] < 1.0
    assert greeks["gamma"] > 0.0
    assert greeks["vega"] > 0.0
    assert greeks["theta_per_day"] < 0.0


def test_implied_volatility_roundtrip() -> None:
    assumptions = qlp.MarketAssumptions(valuation_date="2025-01-02")
    spec = qlp.OptionSpec("put", 95.0, "2025-03-01")
    price = qlp.price_option(spec, 100.0, 0.27, assumptions)
    recovered = qlp.implied_volatility(price, spec, 100.0, assumptions)
    assert recovered == pytest.approx(0.27, abs=1e-7)


# --- Strukturen & Journal --------------------------------------------------


def test_pricing_modes_strictly_separated() -> None:
    rules = _rules()
    structure = _structure(rules)
    assert structure.pricing_mode == "quantlib_theory"
    assert structure.pricing_source == "quantlib_theory"
    assert structure.fill_is_theoretical is True
    with pytest.raises(structures.StructureError) as exc:
        structures.build_structure(
            "long_straddle",
            strategy="S1",
            ticker="NVDA",
            valuation_date="2025-01-16",
            spot=100.0,
            rules=rules,
            pricing_mode="market_mid",
        )
    assert exc.value.exit_code == 10


def test_short_structure_requires_stress_gate() -> None:
    rules = _rules()
    with pytest.raises(structures.StructureError) as exc:
        structures.build_structure(
            "short_straddle",
            strategy="S2",
            ticker="NVDA",
            valuation_date="2025-02-13",
            spot=100.0,
            rules=rules,
            expiry="2025-02-24",
            iv=0.20,
            pricing_mode="quantlib_theory",
        )
    assert exc.value.exit_code == 20
    structure = structures.build_structure(
        "short_straddle",
        strategy="S2",
        ticker="NVDA",
        valuation_date="2025-02-13",
        spot=100.0,
        rules=rules,
        expiry="2025-02-24",
        iv=0.20,
        pricing_mode="quantlib_theory",
        for_stress_test=True,
    )
    assert structure.is_short_premium is True


def test_journal_contract_complete_and_fail_closed() -> None:
    record = _trade_record()
    schema = thesis_journal.load_journal_schema()
    missing = [name for name in schema["required"] if name not in record]
    assert missing == []
    assert len(record["legs"]) == 2
    assert all("entry_fill" in leg and "exit_fill" in leg for leg in record["legs"])
    thesis_journal.validate_trade_record(record)
    broken = dict(record)
    broken["fees_usd"] = float(broken["fees_usd"]) + 1.0
    with pytest.raises(thesis_journal.JournalError):
        thesis_journal.validate_trade_record(broken)


def test_iv_time_stop_fires_independent_of_pnl() -> None:
    policy = thesis_journal.ExitPolicy.from_rules(_rules(), "S1")
    state = {
        "portfolio_phase": "Normal",
        "holding_trading_days": 3,
        "iv_change_pct": 0.0,
        "pnl_pct_of_credit": 500.0,
    }
    assert (
        thesis_journal.evaluate_exit(state, strategy="S1", policy=policy)
        == "iv_time_stop"
    )
    neutral = replace(policy, max_holding_days=None)
    state["iv_change_pct"] = 5.0
    assert thesis_journal.evaluate_exit(state, strategy="S1", policy=neutral) is None


def test_underlying_stop_fires_on_atr_move() -> None:
    policy = thesis_journal.ExitPolicy.from_rules(_rules(), "S1")
    state = {
        "portfolio_phase": "Normal",
        "holding_trading_days": 1,
        "iv_change_pct": 10.0,
        "underlying_move_usd": 400.0,
        "atr": 200.0,
    }
    assert (
        thesis_journal.evaluate_exit(state, strategy="S1", policy=policy)
        == "underlying_stop"
    )
    neutral = replace(policy, max_holding_days=None)
    state["underlying_move_usd"] = 10.0
    assert thesis_journal.evaluate_exit(state, strategy="S1", policy=neutral) is None


# --- Stress & Sizing -------------------------------------------------------


def test_stress_reports_max_loss_allowed_contracts_and_cap() -> None:
    rules = _rules()
    days = _calendar()
    structure = _structure(rules)
    events = _events(days)
    profile = thesis_stress.extract_extreme_moves(_ohlcv(days), events, "NVDA")
    stress = thesis_stress.stress_test_structure(structure, profile)
    assert stress.extreme_loss_per_contract_usd > 0.0
    assert stress.scenario_results
    gate = thesis_stress.evaluate_stress_gate(
        stress.extreme_loss_per_contract_usd, portfolio_usd=100_000.0
    )
    expected = math.floor(100_000.0 * 1.0 / 100.0 / stress.extreme_loss_per_contract_usd)
    assert gate.allowed_contracts == expected
    assert gate.max_loss_pct <= 1.0 + 1e-9


def test_one_contract_breach_is_fail_closed() -> None:
    portfolio = 5_000.0
    loss = 200.0
    gate = thesis_stress.evaluate_stress_gate(
        loss, portfolio_usd=portfolio, max_extreme_event_loss_pct=1.0
    )
    assert gate.allowed_contracts == 0
    assert gate.breach is True
    assert gate.exit_code == 20
    with pytest.raises(thesis_stress.StressError):
        thesis_stress.assert_short_structure_allowed(gate)


def test_circuit_breaker_zones() -> None:
    assert thesis_stress.circuit_breaker_zone(1.0)[0] == "Normal"
    zone, factor = thesis_stress.circuit_breaker_zone(8.0)
    assert zone == "Caution" and 0.0 < factor < 1.0
    assert thesis_stress.circuit_breaker_zone(12.0)[0] == "Halt"


def test_portfolio_path_halt_blocks_entries() -> None:
    candidates = [
        {
            "trade_id": "t1",
            "entry_date": "2025-01-02",
            "exit_date": "2025-01-03",
            "extreme_loss_per_contract_usd": 5.0,
            "net_pnl_per_contract_usd": 10.0,
        },
        {
            "trade_id": "t2",
            "entry_date": "2025-01-06",
            "exit_date": "2025-01-07",
            "extreme_loss_per_contract_usd": 5.0,
            "net_pnl_per_contract_usd": -400.0,
        },
        {
            "trade_id": "t3",
            "entry_date": "2025-01-08",
            "exit_date": "2025-01-09",
            "extreme_loss_per_contract_usd": 5.0,
            "net_pnl_per_contract_usd": 10.0,
        },
    ]
    _, summary = thesis_stress.simulate_portfolio_path(
        candidates, initial_capital_usd=1_000.0
    )
    assert summary["entered_trades"] == 2
    assert summary["halt_blocked"] is True
    assert any(entry["trade_id"] == "t3" and entry["action"] == "blocked" for entry in summary["decisions"])


# --- Simulation & Artefakte ------------------------------------------------


def _run(tmp_path: Path, name: str) -> dict:
    days = _calendar()
    rules = _rules()
    return sim.run_thesis_simulation(
        out_dir=tmp_path / name,
        run_date="2026-12-21",
        rules=rules,
        earnings=_events(days),
        ohlcv=_ohlcv(days),
        quotes=pd.DataFrame(),
        vix=_vix(days),
        pricing_mode="quantlib_theory",
        initial_capital_usd=100_000.0,
        core_root=PROJECT_ROOT,
    )


def test_simulation_artifacts_and_byte_identity(tmp_path: Path) -> None:
    first = _run(tmp_path, "lauf_a")
    second = _run(tmp_path, "lauf_b")
    assert first["trades"] == second["trades"]
    assert first["trades"] > 0
    for name in sim.SIMULATION_ARTIFACTS:
        left = tmp_path / "lauf_a" / name
        right = tmp_path / "lauf_b" / name
        assert left.is_file(), name
        assert left.read_bytes() == right.read_bytes(), name

    manifest = json.loads((tmp_path / "lauf_a" / sim.MANIFEST_JSON).read_text())
    assert list(manifest) == sorted(manifest)
    assert HEX64.match(manifest["rules_pre_registration_hash"])
    hashes = {entry["path"]: entry["sha256"] for entry in manifest["artifacts"]}
    assert sim.META_JSON in hashes
    for name, digest in hashes.items():
        assert HEX64.match(digest)
        assert digest == hashlib.sha256((tmp_path / "lauf_a" / name).read_bytes()).hexdigest()

    for name in sim.PNGS:
        png = tmp_path / "lauf_a" / name
        assert png.stat().st_size > 5 * 1024
        assert _png_dpi(png) == (300, 300)
        assert b"vol_pipeline_standalone" in png.read_bytes()


def test_simulation_journal_and_no_absolute_paths(tmp_path: Path) -> None:
    result = _run(tmp_path, "lauf_c")
    journal = json.loads((tmp_path / "lauf_c" / sim.TRADES_JSON).read_text())
    schema = thesis_journal.load_journal_schema()
    assert journal
    for record in journal:
        assert [field for field in schema["required"] if field not in record] == []
        assert record["exit_reason"] in thesis_journal.EXIT_REASONS
        assert record["fill_is_theoretical"] is True
        assert record["contracts"] >= 1
    raw = (tmp_path / "lauf_c" / sim.TRADES_CSV).read_text()
    assert "trade_id" in raw
    assert "exit_reason" in raw
    assert "realized_net_pnl_usd" in raw
    text = "".join(
        (tmp_path / "lauf_c" / name).read_text()
        for name in sim.SIMULATION_ARTIFACTS
        if name.endswith((".csv", ".json", ".md"))
    )
    assert str(tmp_path) not in text
    meta = json.loads((tmp_path / "lauf_c" / sim.META_JSON).read_text())
    assert meta["quantlib_version"] == "1.44.1"
    assert meta["pricing_mode"] == "quantlib_theory"
    assert meta["source_mix"]["quantlib_theory"] == result["trades"]


def test_s1_max_holding_days_derived_from_exit_window() -> None:
    policy = thesis_journal.ExitPolicy.from_rules(_rules(), "S1")
    # T-14 (fruehester Entry) bis T-1 (spaetester Exit) = 13 Handelstage;
    # der alte Bug lieferte 1 und machte den IV-Zeit-Stopp unreachable.
    assert policy.max_holding_days == 13


def test_simulation_stress_meta_and_exits(tmp_path: Path) -> None:
    result = _run(tmp_path, "lauf_stress")
    journal = json.loads((tmp_path / "lauf_stress" / sim.TRADES_JSON).read_text())
    s1 = [record for record in journal if record["strategy"] == "S1"]
    assert s1
    assert all(record["exit_reason"] == "iv_time_stop" for record in s1)
    assert all(record["holding_trading_days"] >= 3 for record in s1)
    meta = json.loads((tmp_path / "lauf_stress" / sim.META_JSON).read_text())
    assert meta["stress"]["ex_ante_only_data_until_entry"] is True
    entries = meta["stress"]["structures"]
    assert entries
    for entry in entries:
        assert entry["worst_scenario"] != ""
        assert entry["max_loss_pct"] > 0.0
        assert entry["allowed_contracts"] >= 1
        assert "entered_contracts" in entry
    assert result["trades"] == len(journal)


def test_iv_rank_uses_history_until_entry_only() -> None:
    quotes = pd.DataFrame(
        [
            {
                "ticker": "NVDA",
                "date": day,
                "expiry": "2025-02-01",
                "option_type": "call",
                "strike": 100.0,
                "iv": iv,
                "source": "dolt_options",
            }
            for day, iv in zip(
                ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07"],
                [0.10, 0.30, 0.20, 0.50, 0.60],
                strict=True,
            )
        ]
    )
    rank, percentile, source = sim._iv_history(quotes, "NVDA", "2025-01-03")
    assert rank == percentile == pytest.approx(200.0 / 3.0, abs=1e-6)
    assert source == "dolt_options"


def test_day_count_mapping_uses_existing_quantlib_counters() -> None:
    import QuantLib as ql

    assert qlp.REQUIRED_QUANTLIB_VERSION == "1.44.1"
    for name, counter in qlp._DAY_COUNTS.items():
        assert hasattr(ql, counter), f"{name} -> {counter} existiert nicht"


def test_simulation_rejects_market_mid_without_quotes(tmp_path: Path) -> None:
    days = _calendar()
    with pytest.raises(sim.SimulationError):
        sim.run_thesis_simulation(
            out_dir=tmp_path / "ohne_quotes",
            run_date="2026-12-21",
            rules=_rules(),
            earnings=_events(days),
            ohlcv=_ohlcv(days),
            quotes=pd.DataFrame(),
            vix=_vix(days),
            pricing_mode="market_mid",
            core_root=PROJECT_ROOT,
        )


def test_simulation_market_mid_skips_candidates_without_entry_quotes(
    tmp_path: Path,
) -> None:
    days = _calendar()
    quotes = pd.DataFrame(
        [
            {
                "ticker": "MSFT",
                "date": days[0],
                "expiry": "2025-03-01",
                "option_type": "call",
                "strike": 100.0,
                "bid": 1.0,
                "ask": 1.2,
                "iv": 0.20,
                "source": "dolt_options",
            }
        ]
    )
    result = sim.run_thesis_simulation(
        out_dir=tmp_path / "market_mid_skip",
        run_date="2026-12-21",
        rules=_rules(),
        earnings=_events(days),
        ohlcv=_ohlcv(days),
        quotes=quotes,
        vix=_vix(days),
        pricing_mode="market_mid",
        initial_capital_usd=100_000.0,
        core_root=PROJECT_ROOT,
    )
    assert result["trades"] == 0
    meta = json.loads((tmp_path / "market_mid_skip" / sim.META_JSON).read_text())
    skipped = meta["skipped"]
    assert skipped
    assert all(entry["action"] == "skipped" for entry in skipped)
    assert all(entry["reason"] == "market_mid_requires_quotes" for entry in skipped)
    assert all(entry["trade_id"] for entry in skipped)
    assert meta["counts"]["skipped"] == len(skipped)
    report = (tmp_path / "market_mid_skip" / sim.REPORT_MD).read_text()
    assert "market_mid_requires_quotes" in report
    for entry in skipped:
        assert entry["trade_id"] in report


def test_simulation_event_after_calendar_does_not_break_unpacking(
    tmp_path: Path,
) -> None:
    days = _calendar()
    events = pd.DataFrame(
        [
            {
                "timestamp": "2030-01-02T14:30:00Z",
                "ticker": "NVDA",
                "direction": 0,
                "event_type": "earnings_8k",
                "confidence": 1.0,
                "session": "pre_market",
            }
        ]
    )
    result = sim.run_thesis_simulation(
        out_dir=tmp_path / "event_nach_kalender",
        run_date="2026-12-21",
        rules=_rules(),
        earnings=events,
        ohlcv=_ohlcv(days),
        quotes=pd.DataFrame(),
        vix=_vix(days),
        pricing_mode="quantlib_theory",
        initial_capital_usd=100_000.0,
        core_root=PROJECT_ROOT,
    )
    assert result["trades"] == 0
    meta = json.loads((tmp_path / "event_nach_kalender" / sim.META_JSON).read_text())
    assert meta["counts"]["candidates"] == 0
    assert meta["counts"]["skipped"] == 0
    assert meta["skipped"] == []
