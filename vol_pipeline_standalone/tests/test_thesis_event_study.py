from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from vol_pipeline import (
    __version__,
    config_guard,
    thesis_event_study,
    thesis_rules,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
RULES_PATH = CONFIG_DIR / "thesis_rules.yaml"
SCHEMA_PATH = CONFIG_DIR / "thesis_rules.schema.json"
DATA_SOURCES_PATH = CONFIG_DIR / "data_sources.yaml"
FIXTURES = PROJECT_ROOT / "tests" / "fixtures" / "thesis"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DUMMY_SECRET = "DUMMY_SECRET_A38_XYZ"


# --- Hilfsfunktionen ---------------------------------------------------------


def _rules() -> dict:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def _schema() -> dict:
    return config_guard.load_schema(SCHEMA_PATH)


def _frozen_hash() -> str:
    return thesis_rules.validate_rules_file(RULES_PATH).pre_registration_hash


def _fixture(name: str) -> pd.DataFrame:
    return pd.read_csv(FIXTURES / name)


def _copy_fixture_csv(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def _option_chain_from_market_iv() -> pd.DataFrame:
    market = _fixture("event_study_market_iv.csv")
    rows: list[dict[str, Any]] = []
    for _, item in market.iterrows():
        date = str(item["date"])
        ticker = str(item["ticker"])
        iv_source = str(item["iv_source"])
        iv_value = float(item["iv_value"])
        for delta, vol, call_put in ((0.50, iv_value, "call"), (0.10, 1.5, "put")):
            rows.append(
                {
                    "date": date,
                    "act_symbol": ticker,
                    "expiration": date,
                    "strike": 100.0,
                    "call_put": call_put,
                    "bid": 1.0,
                    "ask": 1.1,
                    "vol": vol,
                    "delta": delta,
                    "gamma": 0.01,
                    "theta": -0.01,
                    "vega": 0.1,
                    "rho": 0.01,
                    "mid": 1.05,
                    "relative_spread": 0.1,
                    "source": "dolt_options",
                    "quote_type": "eod",
                    "iv_source": iv_source,
                }
            )
    frame = pd.DataFrame(rows)
    return frame.sort_values(
        ["date", "act_symbol", "call_put", "delta"], kind="mergesort"
    ).reset_index(drop=True)


def _make_sources(tmp_path: Path, *, include_dolt: bool = True) -> Path:
    sources = tmp_path / "sources"
    _copy_fixture_csv(
        FIXTURES / "event_study_earnings_events.csv",
        sources / "sec_earnings" / "earnings_events.csv",
    )
    _copy_fixture_csv(
        FIXTURES / "event_study_ohlcv.csv", sources / "yahoo" / "ohlcv.csv"
    )
    _copy_fixture_csv(
        FIXTURES / "event_study_proxy.csv",
        sources / "realized_vol_proxy" / "realized_vol_proxy.csv",
    )
    _copy_fixture_csv(
        FIXTURES / "event_study_vix.csv", sources / "cboe_vix" / "vix.csv"
    )
    if include_dolt:
        option_path = sources / "dolt_options" / "option_chain.csv"
        option_path.parent.mkdir(parents=True, exist_ok=True)
        _option_chain_from_market_iv().to_csv(
            option_path, index=False, lineterminator="\n", float_format="%.6f"
        )
    return sources


def _ohlcv_frame(dates: list[str], ticker: str = "AAPL") -> pd.DataFrame:
    rows = []
    for index, date in enumerate(dates):
        close = 100.0 + float(index) * 0.1
        rows.append(
            {
                "timestamp": f"{date}T14:30:00Z",
                "ticker": ticker,
                "open": close - 0.1,
                "high": close + 0.5,
                "low": close - 0.5,
                "close": close,
                "adj_close": close,
                "volume": 1000.0,
            }
        )
    return pd.DataFrame(rows)


def _events_frame(
    events: list[tuple[str, str, str]],
) -> pd.DataFrame:
    """events: (timestamp, ticker, session)"""
    return pd.DataFrame(
        [
            {
                "timestamp": timestamp,
                "ticker": ticker,
                "direction": 0,
                "sentiment": "",
                "event_type": "earnings_8k",
                "confidence": 1.0,
                "headline": "8-K Item 2.02",
                "session": session,
            }
            for timestamp, ticker, session in events
        ]
    )


def _market_iv_frame(
    dates: list[str],
    ticker: str = "AAPL",
    value: float = 0.30,
    iv_source: str = "dolt_options_eod",
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "date": date,
                "ticker": ticker,
                "iv_source": iv_source,
                "iv_value": value,
            }
            for date in dates
        ]
    )


def _proxy_frame(
    dates: list[str],
    ticker: str = "AAPL",
    value: float = 0.20,
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "timestamp": f"{date}T14:30:00Z",
                "ticker": ticker,
                "open": 100.0,
                "high": 101.0,
                "low": 99.0,
                "close": 100.0,
                "log_return": 0.0,
                "rv_cc_20": value,
                "parkinson_20": value * 1.05,
                "garman_klass_20": value * 1.10,
                "gap_pct": 0.0,
                "gap_abs_pct": 0.0,
                "proxy_not_iv": "true",
            }
            for date in dates
        ]
    )


def _metric_row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "event_id": "EV1",
        "ticker": "AAPL",
        "event_timestamp": "2024-02-01T21:05:00Z",
        "event_date": "2024-02-01",
        "t0_date": "2024-02-02",
        "quarter": "2024-Q1",
        "split": "explore",
        "is_oot_ticker": True,
        "vol_regime": "low_vol",
        "risk_regime": "risk_on",
        "regime": "low_vol/risk_on",
        "iv_source": "dolt_options_eod",
        "evidence_level": "market_iv",
        "ramp_abs": math.nan,
        "ramp_rel": math.nan,
        "ramp_slope_per_day": math.nan,
        "ramp_positive_days_share": math.nan,
        "crush_pct": math.nan,
        "crush_drop_abs": math.nan,
        "crush_half_life_days": math.nan,
        "expected_move_pct": math.nan,
        "realized_move_pct": math.nan,
        "earnings_gap_pct": math.nan,
        "realized_vs_expected_ratio": math.nan,
        "n_obs_pre": 0,
        "n_obs_post": 0,
        "coverage_pre_pct": 0.0,
        "coverage_post_pct": 0.0,
    }
    row.update(overrides)
    return row


def _timeline_records(
    offsets_and_values: list[tuple[int, float]],
    *,
    event_id: str = "EV1",
    ticker: str = "AAPL",
    evidence_level: str = "market_iv",
    iv_source: str = "dolt_options_eod",
    event_timestamp: str = "2024-02-01T21:05:00Z",
    event_date: str = "2024-02-01",
    t0_date: str = "2024-02-02",
    quarter: str = "2024-Q1",
    split: str = "explore",
    is_oot_ticker: bool = True,
    vol_regime: str = "low_vol",
    risk_regime: str = "risk_on",
    underlying_close: dict[int, float] | None = None,
    underlying_open: dict[int, float] | None = None,
) -> list[dict[str, Any]]:
    value_column = {
        "market_iv": "iv_value",
        "proxy_not_iv": "proxy_value",
        "theoretical_model": "model_value",
    }[evidence_level]
    records: list[dict[str, Any]] = []
    for offset, value in offsets_and_values:
        record: dict[str, Any] = {
            "event_id": event_id,
            "ticker": ticker,
            "event_timestamp": event_timestamp,
            "event_date": event_date,
            "t0_date": t0_date,
            "quarter": quarter,
            "split": split,
            "is_oot_ticker": is_oot_ticker,
            "offset": int(offset),
            "trading_date": f"2024-02-{2 + offset:02d}",
            "vol_regime": vol_regime,
            "risk_regime": risk_regime,
            "regime": f"{vol_regime}/{risk_regime}",
            "iv_source": iv_source if evidence_level == "market_iv" else evidence_level,
            "evidence_level": evidence_level,
            "iv_value": math.nan,
            "proxy_value": math.nan,
            "model_value": math.nan,
            "underlying_open": 100.0,
            "underlying_close": 100.0,
            "gap_pct": 0.0,
        }
        record[value_column] = float(value)
        if underlying_close is not None:
            record["underlying_close"] = underlying_close.get(offset, 100.0)
        if underlying_open is not None:
            record["underlying_open"] = underlying_open.get(offset, 100.0)
        records.append(record)
    return records


def _png_dpi(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    position = 8
    while position < len(data):
        length = int.from_bytes(data[position : position + 4], "big")
        chunk_type = data[position + 4 : position + 8]
        chunk = data[position + 8 : position + 8 + length]
        if chunk_type == b"pHYs":
            ppux = int.from_bytes(chunk[0:4], "big")
            ppuy = int.from_bytes(chunk[4:8], "big")
            unit = chunk[8]
            assert unit == 1
            return (
                int(round(ppux * 0.0254)),
                int(round(ppuy * 0.0254)),
            )
        position += 12 + length
    raise AssertionError("pHYs chunk fehlt")


def _all_text_artifacts(directory: Path) -> str:
    parts = []
    for path in sorted(directory.rglob("*")):
        if path.is_file() and path.suffix in {".csv", ".md", ".json"}:
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


# --- P1: Rules/Schema/Pre-Registration (Tests 1-9) --------------------------


def test_rules_yaml_valid_and_schema_complete() -> None:
    result = thesis_rules.validate_rules_file(RULES_PATH)
    assert result.ok, result.errors
    assert result.errors == []
    assert result.config is not None
    for section in ("metadata", "pre_registration", "splits", "universe",
                    "event_study", "strategies"):
        assert section in result.config
    for strategy in ("S0", "S1", "S2"):
        assert strategy in result.config["strategies"]
    assert result.pre_registration_hash is not None
    assert HEX64.match(result.pre_registration_hash)
    assert result.rules_file_sha256 is not None
    assert HEX64.match(result.rules_file_sha256)


def test_rules_schema_rejects_missing_unknown_and_invalid_values() -> None:
    schema = _schema()
    base = _rules()

    def check(mutate, expected_fragment: str) -> None:
        payload = copy.deepcopy(base)
        mutate(payload)
        result = thesis_rules.validate_rules(payload, schema)
        assert not result.ok
        assert any(expected_fragment in error for error in result.errors), result.errors

    check(lambda p: p["strategies"]["S1"].pop("entry_window"), "entry_window")
    check(lambda p: p["strategies"]["S1"].__setitem__("bogus_field", 1), "bogus_field")
    check(
        lambda p: p["strategies"]["S1"]["costs"].__setitem__(
            "commission_per_order_usd", -0.01
        ),
        "commission_per_order_usd",
    )
    check(lambda p: p["strategies"]["S1"]["dte"].__setitem__("min", 45), "dte")
    check(lambda p: p["splits"]["explore"].__setitem__("start", "2020-01-01"), "splits")


def test_rules_splits_match_data_sources_and_oot_holdout() -> None:
    rules = _rules()
    data_sources = yaml.safe_load(DATA_SOURCES_PATH.read_text(encoding="utf-8"))
    raw_splits = data_sources["defaults"]["splits"]
    expected = {
        name: tuple(str(value).split("..")) for name, value in raw_splits.items()
    }
    assert thesis_rules.split_bounds(rules) == expected
    assert expected == {
        "explore": ("2021-01-01", "2024-12-31"),
        "validation": ("2025-01-01", "2025-12-31"),
        "test": ("2026-01-01", "2026-11-04"),
    }
    assert thesis_rules.oot_tickers(rules) == ("AAPL", "AMZN")
    assert rules["pre_registration"]["tuning_split"] == "explore"


def test_rules_rejects_tuning_on_test_or_oot() -> None:
    schema = _schema()
    base = _rules()
    for value in ("test", "oot"):
        payload = copy.deepcopy(base)
        payload["pre_registration"]["tuning_split"] = value
        result = thesis_rules.validate_rules(payload, schema)
        assert not result.ok
        assert any("tuning_split" in error for error in result.errors), result.errors
    payload = copy.deepcopy(base)
    payload["pre_registration"].pop("evaluation_only_splits")
    result = thesis_rules.validate_rules(payload, schema)
    assert not result.ok
    assert any(
        "evaluation_only_splits" in error for error in result.errors
    ), result.errors


def test_pre_registration_hash_deterministic_canonical(tmp_path: Path) -> None:
    rules = _rules()
    first = thesis_rules.pre_registration_hash(rules)

    metadata_changed = copy.deepcopy(rules)
    metadata_changed["metadata"]["title"] = "Geaenderter Titel"
    metadata_changed["metadata"]["pre_registered_at"] = "2030-01-01"
    assert thesis_rules.pre_registration_hash(metadata_changed) == first

    reordered = {key: rules[key] for key in reversed(list(rules))}
    assert thesis_rules.pre_registration_hash(reordered) == first

    commented_path = tmp_path / "rules_commented.yaml"
    yaml_text = "# Kommentar, der den Hash nicht aendert\n" + RULES_PATH.read_text(
        encoding="utf-8"
    )
    commented_path.write_text(yaml_text, encoding="utf-8")
    commented = config_guard.load_yaml(commented_path)
    assert thesis_rules.pre_registration_hash(commented) == first

    body = {key: value for key, value in rules.items() if key != "metadata"}
    canonical = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    assert first == hashlib.sha256(canonical).hexdigest()
    assert len(first) == 64


def test_pre_registration_hash_changes_with_any_rule_parameter() -> None:
    base = _rules()
    original = thesis_rules.pre_registration_hash(base)
    mutations = [
        lambda p: p["strategies"]["S1"]["entry_window"].__setitem__("start_offset", -13),
        lambda p: p["strategies"]["S2"]["dte_variants"][0].__setitem__("max", 15),
        lambda p: p["strategies"]["S1"]["costs"].__setitem__(
            "commission_per_order_usd", 0.70
        ),
        lambda p: p["event_study"]["regimes"].__setitem__("vix_low_max", 21.0),
        lambda p: p["splits"]["explore"].__setitem__("end", "2024-12-30"),
        lambda p: p["pre_registration"]["oot_ticker_holdout"].append("NVDA"),
    ]
    for mutate in mutations:
        payload = copy.deepcopy(base)
        mutate(payload)
        assert thesis_rules.pre_registration_hash(payload) != original


def test_assert_rules_frozen_rejects_changed_hash() -> None:
    rules = _rules()
    frozen = thesis_rules.pre_registration_hash(rules)
    thesis_rules.assert_rules_frozen(rules, frozen)
    with pytest.raises(thesis_rules.RulesError) as exc:
        thesis_rules.assert_rules_frozen(rules, "0" * 64)
    assert exc.value.exit_code == 1


def test_split_for_date_boundaries() -> None:
    rules = _rules()
    cases = [
        ("2020-12-31", "outside"),
        ("2021-01-01", "explore"),
        ("2024-12-31", "explore"),
        ("2025-01-01", "validation"),
        ("2025-12-31", "validation"),
        ("2026-01-01", "test"),
        ("2026-11-04", "test"),
        ("2026-11-05", "outside"),
    ]
    for date, expected in cases:
        assert thesis_rules.split_for_date(date, rules) == expected, date


def test_rules_invalid_yaml_missing_schema_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = tmp_path / "broken_rules.yaml"
    broken.write_text("strategies: [unclosed\n", encoding="utf-8")
    result = thesis_rules.validate_rules_file(broken)
    assert not result.ok
    assert result.errors
    with pytest.raises(thesis_rules.RulesError) as exc:
        thesis_rules.load_rules_checked(broken)
    assert exc.value.exit_code == 1

    missing_schema = tmp_path / "fehlt.schema.json"
    with pytest.raises(thesis_rules.RulesError):
        thesis_rules.load_rules_checked(RULES_PATH, schema_path=missing_schema)

    exit_code = thesis_rules.main(["--rules", str(RULES_PATH)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "rules_ok" in captured.out
    assert "pre_registration_hash" in captured.out
    assert re.search(r"[0-9a-f]{64}", captured.out)

    exit_bad = thesis_rules.main(["--rules", str(broken)])
    captured_bad = capsys.readouterr()
    assert exit_bad == 1
    assert captured_bad.err.strip()
    assert "Traceback" not in captured_bad.err
    assert str(tmp_path) not in captured_bad.err


# --- P2: Event-Zeitachse & Datenmodus-Trennung (Tests 10-19) ----------------


def test_timeline_offsets_t_minus_14_to_t_plus_5() -> None:
    rules = _rules()
    events = _fixture("event_study_earnings_events.csv")
    ohlcv = _fixture("event_study_ohlcv.csv")
    market_iv = _fixture("event_study_market_iv.csv")
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=market_iv, rules=rules
    )
    assert list(timeline.columns) == list(thesis_event_study.TIMELINE_COLUMNS)

    event = timeline[
        (timeline["ticker"] == "AAPL")
        & (timeline["event_timestamp"] == "2024-02-01T21:05:00Z")
    ]
    assert not event.empty
    assert event["t0_date"].unique().tolist() == ["2024-02-02"]
    assert sorted(event["offset"].unique().tolist()) == list(range(-14, 6))

    calendar = thesis_event_study.build_trading_calendar(ohlcv)["AAPL"]
    t0_index = calendar.index("2024-02-02")
    by_offset = event.drop_duplicates("offset").set_index("offset")["trading_date"]
    assert by_offset.loc[-14] == calendar[t0_index - 14]
    assert by_offset.loc[-1] == calendar[t0_index - 1] == "2024-02-01"
    assert by_offset.loc[0] == calendar[t0_index] == "2024-02-02"
    assert by_offset.loc[5] == calendar[t0_index + 5]

    for trading_date in event["trading_date"].unique():
        assert pd.Timestamp(trading_date).weekday() < 5
    assert not event.duplicated(
        subset=["event_id", "evidence_level", "offset"]
    ).any()


def test_timeline_t0_session_rules() -> None:
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-01")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame(
        [
            ("2024-03-05T12:00:00Z", "AAPL", "pre_market"),
            ("2024-03-05T15:00:00Z", "AAPL", "during_market"),
            ("2024-03-05T21:00:00Z", "AAPL", "after_market"),
            ("2024-03-02T12:00:00Z", "AAPL", "non_trading_day"),
        ]
    )
    offsets = thesis_event_study.assign_event_offsets(
        events, ohlcv, pre=1, post=1
    )
    mapping = {
        row["event_timestamp"]: row["t0_date"]
        for _, row in offsets.drop_duplicates("event_timestamp").iterrows()
    }
    assert mapping["2024-03-05T12:00:00Z"] == "2024-03-05"
    assert mapping["2024-03-05T15:00:00Z"] == "2024-03-05"
    assert mapping["2024-03-05T21:00:00Z"] == "2024-03-06"
    assert mapping["2024-03-02T12:00:00Z"] == "2024-03-04"


def test_timeline_incomplete_window_coverage() -> None:
    rules = _rules()
    dates = [
        "2024-03-01",
        "2024-03-04",
        "2024-03-05",
        "2024-03-06",
        "2024-03-07",
        "2024-03-08",
    ]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-06T12:00:00Z", "AAPL", "pre_market")])
    market_iv = _market_iv_frame(
        dates, value=0.25, iv_source="dolt_options_eod"
    )
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=market_iv, rules=rules
    )
    assert sorted(timeline["offset"].unique().tolist()) == [-3, -2, -1, 0, 1, 2]

    metrics = thesis_event_study.compute_event_metrics(timeline, rules)
    assert len(metrics) == 1
    row = metrics.iloc[0]
    assert int(row["n_obs_pre"]) == 3
    assert int(row["n_obs_post"]) == 3
    assert row["coverage_pre_pct"] == pytest.approx(3 / 14 * 100)
    assert row["coverage_post_pct"] == pytest.approx(3 / 6 * 100)
    assert math.isnan(row["ramp_abs"])


def test_timeline_joins_market_iv_and_proxy_separately() -> None:
    rules = _rules()
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-01")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-05T21:00:00Z", "AAPL", "after_market")])
    market_iv = _market_iv_frame(dates, value=0.30, iv_source="dolt_vol")
    proxy = _proxy_frame(dates, value=0.20)
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=market_iv, proxy=proxy, rules=rules
    )
    assert list(timeline.columns) == list(thesis_event_study.TIMELINE_COLUMNS)
    at_t0 = timeline[timeline["offset"] == 0].set_index("evidence_level")
    assert set(at_t0.index) == {"market_iv", "proxy_not_iv"}

    market_row = at_t0.loc["market_iv"]
    assert market_row["iv_source"] == "dolt_options_eod"
    assert market_row["iv_value"] == pytest.approx(0.30)
    assert pd.isna(market_row["proxy_value"])

    proxy_row = at_t0.loc["proxy_not_iv"]
    assert proxy_row["iv_source"] == "proxy_not_iv"
    assert proxy_row["iv_value"] != proxy_row["iv_value"]  # NaN
    assert proxy_row["proxy_value"] == pytest.approx(0.20)


def test_proxy_never_classified_as_market_iv() -> None:
    rules = _rules()
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-01")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-05T21:00:00Z", "AAPL", "after_market")])
    proxy = _proxy_frame(dates, value=0.20)
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, proxy=proxy, rules=rules
    )
    assert set(timeline["iv_source"]) == {"proxy_not_iv"}
    assert set(timeline["evidence_level"]) == {"proxy_not_iv"}
    assert timeline["iv_value"].isna().all()
    assert timeline["proxy_value"].notna().all()
    thesis_event_study.assert_no_proxy_as_iv(timeline)

    manipulated = timeline.copy()
    manipulated.loc[manipulated.index[0], "iv_value"] = 0.25
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.assert_no_proxy_as_iv(manipulated)
    assert exc.value.exit_code == 1

    mislabeled = timeline.copy()
    mislabeled.loc[mislabeled.index[0], "evidence_level"] = "market_iv"
    with pytest.raises(thesis_event_study.EventStudyError) as exc2:
        thesis_event_study.assert_no_proxy_as_iv(mislabeled)
    assert exc2.value.exit_code == 1


def test_unknown_iv_source_rejected() -> None:
    assert thesis_event_study.normalize_iv_source("dolt_vol") == "dolt_options_eod"
    assert thesis_event_study.evidence_level_for_source("dolt_vol") == "market_iv"
    assert thesis_event_study.normalize_iv_source("alpaca_indicative") == "alpaca_indicative"
    assert thesis_event_study.evidence_level_for_source("proxy_not_iv") == "proxy_not_iv"
    assert thesis_event_study.evidence_level_for_source("theoretical_model") == "theoretical_model"
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.normalize_iv_source("made_up")
    assert exc.value.exit_code == 1

    rules = _rules()
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-01")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-05T21:00:00Z", "AAPL", "after_market")])
    bad = _market_iv_frame(dates, value=0.30, iv_source="made_up")
    with pytest.raises(thesis_event_study.EventStudyError) as exc2:
        thesis_event_study.build_event_timeline(
            events, ohlcv, market_iv=bad, rules=rules
        )
    assert exc2.value.exit_code == 1


def test_source_priority_selection() -> None:
    rules = _rules()
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-01")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-05T21:00:00Z", "AAPL", "after_market")])
    dolt = _market_iv_frame(dates, value=0.25, iv_source="dolt_options_eod")
    alpaca = _market_iv_frame(dates, value=0.40, iv_source="alpaca_indicative")
    combined = pd.concat([alpaca, dolt], ignore_index=True)
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=combined, rules=rules
    )
    market_rows = timeline[timeline["evidence_level"] == "market_iv"]
    assert set(market_rows["iv_source"]) == {"dolt_options_eod"}
    assert market_rows["iv_value"].round(6).eq(0.25).all()

    reversed_timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=combined.iloc[::-1], rules=rules
    )
    pd.testing.assert_frame_equal(timeline, reversed_timeline)

    # fehlt dolt an einem Tag, greift Alpaca an diesem Tag deterministisch
    t0_date = "2024-03-06"
    partial_dolt = dolt[dolt["date"] != t0_date]
    combined_partial = pd.concat([alpaca, partial_dolt], ignore_index=True)
    fallback_timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=combined_partial, rules=rules
    )
    at_t0 = fallback_timeline[
        (fallback_timeline["offset"] == 0)
        & (fallback_timeline["evidence_level"] == "market_iv")
    ]
    assert len(at_t0) == 1
    assert at_t0.iloc[0]["iv_source"] == "alpaca_indicative"
    assert at_t0.iloc[0]["iv_value"] == pytest.approx(0.40)


def test_timeline_causal_no_future_leakage() -> None:
    rules = _rules()
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-02-01", "2024-04-30")]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-14T21:00:00Z", "AAPL", "after_market")])
    t0_date = "2024-03-15"
    market_iv = _market_iv_frame(dates, value=0.30, iv_source="dolt_options_eod")
    proxy = _proxy_frame(dates, value=0.20)

    base_timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=market_iv, proxy=proxy, rules=rules
    )
    base_metrics = thesis_event_study.compute_event_metrics(base_timeline, rules)

    future_ohlcv = ohlcv.copy()
    mask_ohlcv = future_ohlcv["timestamp"].str.slice(0, 10) > t0_date
    for column in ("open", "high", "low", "close"):
        future_ohlcv.loc[mask_ohlcv, column] = future_ohlcv.loc[mask_ohlcv, column] * 2.0
    future_market = market_iv.copy()
    future_market.loc[future_market["date"] > t0_date, "iv_value"] = 9.0
    future_proxy = proxy.copy()
    future_proxy.loc[future_proxy["timestamp"].str.slice(0, 10) > t0_date, "rv_cc_20"] = 9.0

    mutated_timeline = thesis_event_study.build_event_timeline(
        events, future_ohlcv, market_iv=future_market, proxy=future_proxy, rules=rules
    )
    mutated_metrics = thesis_event_study.compute_event_metrics(mutated_timeline, rules)

    columns = [
        "offset",
        "evidence_level",
        "iv_source",
        "iv_value",
        "proxy_value",
        "underlying_open",
        "underlying_close",
        "gap_pct",
    ]
    base_past = base_timeline[base_timeline["offset"] <= 0].sort_values(
        ["evidence_level", "offset"], kind="mergesort"
    )[columns].reset_index(drop=True)
    mutated_past = mutated_timeline[mutated_timeline["offset"] <= 0].sort_values(
        ["evidence_level", "offset"], kind="mergesort"
    )[columns].reset_index(drop=True)
    pd.testing.assert_frame_equal(base_past, mutated_past)

    ramp_columns = [
        "evidence_level",
        "ramp_abs",
        "ramp_rel",
        "ramp_slope_per_day",
        "ramp_positive_days_share",
    ]
    base_ramp = base_metrics[ramp_columns].sort_values(
        "evidence_level", kind="mergesort"
    ).reset_index(drop=True)
    mutated_ramp = mutated_metrics[ramp_columns].sort_values(
        "evidence_level", kind="mergesort"
    ).reset_index(drop=True)
    pd.testing.assert_frame_equal(base_ramp, mutated_ramp)


def test_quarter_split_regime_tags() -> None:
    rules = _rules()
    events = _fixture("event_study_earnings_events.csv")
    ohlcv = _fixture("event_study_ohlcv.csv")
    market_iv = _fixture("event_study_market_iv.csv")
    vix = _fixture("event_study_vix.csv")
    timeline = thesis_event_study.build_event_timeline(
        events, ohlcv, market_iv=market_iv, vix=vix, rules=rules
    )
    metrics = thesis_event_study.compute_event_metrics(timeline, rules)
    by_timestamp = metrics.drop_duplicates("event_timestamp").set_index(
        "event_timestamp"
    )

    expected = {
        "2024-02-01T21:05:00Z": ("2024-Q1", "explore", True, "low_vol/risk_on"),
        "2024-02-15T21:10:00Z": ("2024-Q1", "explore", False, "high_vol/risk_off"),
        "2024-05-02T20:30:00Z": ("2024-Q2", "explore", True, "low_vol/risk_off"),
        "2025-02-06T12:00:00Z": ("2025-Q1", "validation", False, "high_vol/risk_on"),
    }
    for timestamp, (quarter, split, is_oot, regime) in expected.items():
        row = by_timestamp.loc[timestamp]
        assert row["quarter"] == quarter
        assert row["split"] == split
        assert bool(row["is_oot_ticker"]) is is_oot
        assert row["regime"] == regime

    # Schwellen: vix_low_max exakt 20.0 -> high_vol; 5-Tage-Aenderung exakt 0.10 -> risk_off
    dates = [ts.strftime("%Y-%m-%d") for ts in pd.bdate_range("2024-01-01", "2024-04-30")]
    ohlcv_small = _ohlcv_frame(dates)
    events_small = _events_frame([("2024-03-15T12:00:00Z", "AAPL", "pre_market")])
    market_small = _market_iv_frame(dates, value=0.30)
    vix_dates = pd.bdate_range("2024-01-01", "2024-04-30")
    t0_pos = list(vix_dates.strftime("%Y-%m-%d")).index("2024-03-15")
    vix_values = {date: 19.0 for date in vix_dates.strftime("%Y-%m-%d")}
    vix_values["2024-03-14"] = 20.0
    vix_values[list(vix_dates.strftime("%Y-%m-%d"))[t0_pos - 6]] = 18.0
    vix_frame = pd.DataFrame(
        [
            {
                "timestamp": f"{date}T00:00:00Z",
                "date": date,
                "ticker": "VIX",
                "close": value,
            }
            for date, value in sorted(vix_values.items())
        ]
    )
    timeline_small = thesis_event_study.build_event_timeline(
        events_small, ohlcv_small, market_iv=market_small, vix=vix_frame, rules=rules
    )
    row = timeline_small.iloc[0]
    assert row["vol_regime"] == "high_vol"
    assert row["risk_regime"] == "risk_off"
    assert row["regime"] == "high_vol/risk_off"

    missing_vix_timeline = thesis_event_study.build_event_timeline(
        events_small, ohlcv_small, market_iv=market_small, vix=None, rules=rules
    )
    missing_row = missing_vix_timeline.iloc[0]
    assert missing_row["vol_regime"] == "unknown"
    assert missing_row["risk_regime"] == "unknown"
    assert missing_row["regime"] == "unknown/unknown"


def test_aggregate_market_iv_daily_delta_filter() -> None:
    rules = _rules()
    rows = [
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": 0.30, "delta": 0.50, "iv_source": "dolt_vol"},
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": 0.40, "delta": -0.60, "iv_source": "dolt_vol"},
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": 0.99, "delta": 0.10, "iv_source": "dolt_vol"},
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": 0.00, "delta": 0.50, "iv_source": "dolt_vol"},
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": 5.50, "delta": 0.50, "iv_source": "dolt_vol"},
        {"date": "2024-02-01", "act_symbol": "AAPL", "vol": math.nan, "delta": 0.50, "iv_source": "dolt_vol"},
        {"date": "2024-02-02", "act_symbol": "AAPL", "vol": 0.20, "delta": 0.05, "iv_source": "dolt_vol"},
        {"date": "2024-02-02", "act_symbol": "AAPL", "vol": 0.40, "delta": 0.95, "iv_source": "dolt_vol"},
        {"date": "2024-02-03", "act_symbol": "AAPL", "vol": 9.00, "delta": 0.50, "iv_source": "dolt_vol"},
    ]
    aggregated = thesis_event_study.aggregate_market_iv(pd.DataFrame(rows), rules)
    assert list(aggregated.columns) == ["date", "ticker", "iv_source", "iv_value"]
    by_date = aggregated.set_index("date")
    assert set(by_date.index) == {"2024-02-01", "2024-02-02"}
    assert by_date.loc["2024-02-01", "iv_value"] == pytest.approx(0.35)
    assert by_date.loc["2024-02-01", "iv_source"] == "dolt_options_eod"
    assert by_date.loc["2024-02-02", "iv_value"] == pytest.approx(0.30)


# --- P3: Kennzahlen (Tests 20-23) -------------------------------------------


def test_pre_earnings_ramp_metrics_hand_computed() -> None:
    rules = _rules()
    offsets = list(range(-14, -1)) + [-1]
    rising_values = [0.20 + (offset + 14) * (0.10 / 13.0) for offset in offsets]
    rising = _timeline_records(list(zip(offsets, rising_values, strict=True)))
    falling_values = [0.30 - (offset + 14) * (0.10 / 13.0) for offset in offsets]
    falling = _timeline_records(
        list(zip(offsets, falling_values, strict=True)),
        event_id="EV2",
        event_timestamp="2024-05-02T20:30:00Z",
        event_date="2024-05-02",
        t0_date="2024-05-03",
        quarter="2024-Q2",
    )
    metrics = thesis_event_study.compute_event_metrics(
        pd.DataFrame(rising + falling), rules
    )
    up = metrics[metrics["event_id"] == "EV1"].iloc[0]
    assert up["ramp_abs"] == pytest.approx(0.10)
    assert up["ramp_rel"] == pytest.approx(0.50)
    assert up["ramp_slope_per_day"] == pytest.approx(0.10 / 13.0)
    assert up["ramp_positive_days_share"] == pytest.approx(1.0)

    down = metrics[metrics["event_id"] == "EV2"].iloc[0]
    assert down["ramp_abs"] == pytest.approx(-0.10)
    assert down["ramp_rel"] == pytest.approx(-0.10 / 0.30)
    assert down["ramp_slope_per_day"] == pytest.approx(-0.10 / 13.0)
    assert down["ramp_positive_days_share"] == pytest.approx(0.0)


def test_post_earnings_crush_metrics_hand_computed() -> None:
    rules = _rules()
    recovery_values = [0.40, 0.20, 0.25, 0.31, 0.31, 0.31, 0.31]
    recovery = _timeline_records(
        list(zip(range(-1, 6), recovery_values, strict=True))
    )
    no_recovery_values = [0.40, 0.20, 0.21, 0.22, 0.23, 0.24, 0.25]
    no_recovery = _timeline_records(
        list(zip(range(-1, 6), no_recovery_values, strict=True)),
        event_id="EV2",
        event_timestamp="2024-05-02T20:30:00Z",
        event_date="2024-05-02",
        t0_date="2024-05-03",
        quarter="2024-Q2",
    )
    metrics = thesis_event_study.compute_event_metrics(
        pd.DataFrame(recovery + no_recovery), rules
    )
    first = metrics[metrics["event_id"] == "EV1"].iloc[0]
    assert first["crush_drop_abs"] == pytest.approx(0.20)
    assert first["crush_pct"] == pytest.approx(0.50)
    assert first["crush_half_life_days"] == 2

    second = metrics[metrics["event_id"] == "EV2"].iloc[0]
    assert second["crush_drop_abs"] == pytest.approx(0.20)
    assert second["crush_pct"] == pytest.approx(0.50)
    assert math.isnan(second["crush_half_life_days"])


def test_expected_move_realized_move_gap() -> None:
    rules = _rules()
    base = _timeline_records(
        [(-1, 0.30), (0, 0.20)],
        underlying_close={-1: 100.0, 0: 92.0},
        underlying_open={-1: 100.0, 0: 95.0},
    )
    missing_open = _timeline_records(
        [(-1, 0.30), (0, 0.20)],
        event_id="EV2",
        event_timestamp="2024-05-02T20:30:00Z",
        event_date="2024-05-02",
        t0_date="2024-05-03",
        quarter="2024-Q2",
        underlying_close={-1: 100.0, 0: 92.0},
        underlying_open={-1: 100.0, 0: math.nan},
    )
    metrics = thesis_event_study.compute_event_metrics(
        pd.DataFrame(base + missing_open), rules
    )
    first = metrics[metrics["event_id"] == "EV1"].iloc[0]
    assert first["earnings_gap_pct"] == pytest.approx(-0.05)
    assert first["realized_move_pct"] == pytest.approx(0.08)
    expected = 0.30 / math.sqrt(252)
    assert first["expected_move_pct"] == pytest.approx(expected)
    assert first["realized_vs_expected_ratio"] == pytest.approx(0.08 / expected)

    second = metrics[metrics["event_id"] == "EV2"].iloc[0]
    assert second["earnings_gap_pct"] == pytest.approx(-0.08)
    assert second["realized_move_pct"] == pytest.approx(0.08)


def test_metrics_computed_per_evidence_series() -> None:
    rules = _rules()
    offsets = list(range(-14, 6))
    market_values = [0.20 + (offset + 14) * (0.10 / 13.0) for offset in range(-14, 0)] + [
        0.18, 0.21, 0.25, 0.27, 0.28, 0.29
    ]
    proxy_values = [0.10 + (offset + 14) * (0.05 / 13.0) for offset in range(-14, 0)] + [
        0.14, 0.16, 0.19, 0.21, 0.23, 0.24
    ]
    records = _timeline_records(
        list(zip(offsets, market_values, strict=True)),
        evidence_level="market_iv",
        iv_source="dolt_options_eod",
    )
    records += _timeline_records(
        list(zip(offsets, proxy_values, strict=True)),
        evidence_level="proxy_not_iv",
        iv_source="proxy_not_iv",
    )
    # zu wenige Beobachtungen: nur T-1, T0, T+1
    insufficient = _timeline_records(
        [(-1, 0.30), (0, 0.20), (1, 0.22)],
        event_id="EV2",
        event_timestamp="2024-05-02T20:30:00Z",
        event_date="2024-05-02",
        t0_date="2024-05-03",
        quarter="2024-Q2",
    )
    metrics = thesis_event_study.compute_event_metrics(
        pd.DataFrame(records + insufficient), rules
    )
    event1 = metrics[metrics["event_id"] == "EV1"]
    assert len(event1) == 2
    assert set(event1["evidence_level"]) == {"market_iv", "proxy_not_iv"}
    market_row = event1[event1["evidence_level"] == "market_iv"].iloc[0]
    proxy_row = event1[event1["evidence_level"] == "proxy_not_iv"].iloc[0]
    assert market_row["iv_source"] == "dolt_options_eod"
    assert proxy_row["iv_source"] == "proxy_not_iv"
    assert market_row["ramp_abs"] == pytest.approx(0.10)
    assert proxy_row["ramp_abs"] == pytest.approx(0.05)

    event2 = metrics[metrics["event_id"] == "EV2"].iloc[0]
    assert int(event2["n_obs_pre"]) == 1
    assert int(event2["n_obs_post"]) == 2
    assert event2["coverage_pre_pct"] == pytest.approx(1 / 14 * 100)
    assert event2["coverage_post_pct"] == pytest.approx(2 / 6 * 100)
    assert math.isnan(event2["ramp_abs"])
    assert math.isnan(event2["ramp_rel"])
    assert math.isnan(event2["ramp_slope_per_day"])
    assert math.isnan(event2["ramp_positive_days_share"])


# --- P4: Summary, Report, Grafiken, Manifest (Tests 24-29) ------------------


def _summary_events() -> pd.DataFrame:
    rows = [
        _metric_row(
            event_id="E1",
            ticker="AAPL",
            event_timestamp="2024-02-01T21:05:00Z",
            quarter="2024-Q1",
            split="explore",
            regime="low_vol/risk_on",
            vol_regime="low_vol",
            risk_regime="risk_on",
            ramp_abs=0.10,
        ),
        _metric_row(
            event_id="E2",
            ticker="AAPL",
            event_timestamp="2024-05-02T20:30:00Z",
            quarter="2024-Q1",
            split="explore",
            regime="low_vol/risk_on",
            vol_regime="low_vol",
            risk_regime="risk_on",
            ramp_abs=0.20,
        ),
        _metric_row(
            event_id="E3",
            ticker="MSFT",
            event_timestamp="2026-02-01T21:05:00Z",
            event_date="2026-02-01",
            t0_date="2026-02-02",
            quarter="2025-Q1",
            split="test",
            is_oot_ticker=False,
            regime="high_vol/risk_off",
            vol_regime="high_vol",
            risk_regime="risk_off",
            ramp_abs=0.30,
        ),
        _metric_row(
            event_id="E4",
            ticker="MSFT",
            event_timestamp="2026-05-02T20:30:00Z",
            event_date="2026-05-02",
            t0_date="2026-05-03",
            quarter="2025-Q1",
            split="test",
            is_oot_ticker=False,
            regime="high_vol/risk_off",
            vol_regime="high_vol",
            risk_regime="risk_off",
            ramp_abs=math.nan,
        ),
    ]
    return pd.DataFrame(rows)


def test_summary_statistics_coverage_and_rollups() -> None:
    rules = _rules()
    events = _summary_events()
    summary = thesis_event_study.summarize_event_study(events, rules)
    assert list(summary.columns) == list(thesis_event_study.SUMMARY_COLUMNS)
    again = thesis_event_study.summarize_event_study(events, rules)
    pd.testing.assert_frame_equal(summary, again)

    def get_row(**criteria: Any) -> pd.Series:
        mask = pd.Series(True, index=summary.index)
        for key, value in criteria.items():
            mask &= summary[key] == value
        matched = summary[mask]
        assert len(matched) == 1, (criteria, matched)
        return matched.iloc[0]

    leaf = get_row(
        split="explore",
        ticker="AAPL",
        quarter="2024-Q1",
        regime="low_vol/risk_on",
        iv_source="dolt_options_eod",
        evidence_level="market_iv",
        metric="pre_earnings_ramp_abs",
    )
    assert int(leaf["n_events"]) == 2
    assert int(leaf["n_obs"]) == 2
    assert leaf["coverage_pct"] == pytest.approx(100.0)
    assert leaf["mean"] == pytest.approx(0.15)
    assert leaf["median"] == pytest.approx(0.15)
    assert leaf["p10"] == pytest.approx(0.11)
    assert leaf["p25"] == pytest.approx(0.125)
    assert leaf["p75"] == pytest.approx(0.175)
    assert leaf["p90"] == pytest.approx(0.19)
    assert leaf["min"] == pytest.approx(0.10)
    assert leaf["max"] == pytest.approx(0.20)
    assert leaf["event_window"] == "T-14..T-1"
    assert leaf["unit"] == "vol_points"
    assert leaf["notes"] == "skipna_without_zero_imputation"

    test_leaf = get_row(
        split="test",
        ticker="MSFT",
        quarter="2025-Q1",
        regime="high_vol/risk_off",
        iv_source="dolt_options_eod",
        evidence_level="market_iv",
        metric="pre_earnings_ramp_abs",
    )
    assert int(test_leaf["n_events"]) == 2
    assert int(test_leaf["n_obs"]) == 1
    assert test_leaf["coverage_pct"] == pytest.approx(50.0)
    assert test_leaf["mean"] == pytest.approx(0.30)
    assert test_leaf["median"] == pytest.approx(0.30)

    empty_cell = get_row(
        split="explore",
        ticker="AAPL",
        quarter="2024-Q1",
        regime="low_vol/risk_on",
        iv_source="dolt_options_eod",
        evidence_level="market_iv",
        metric="post_earnings_crush_pct",
    )
    assert int(empty_cell["n_events"]) == 2
    assert int(empty_cell["n_obs"]) == 0
    assert empty_cell["coverage_pct"] == pytest.approx(0.0)
    for column in ("mean", "median", "p10", "p25", "p75", "p90", "min", "max"):
        assert pd.isna(empty_cell[column])

    for ticker, quarter, regime in (
        ("AAPL", "ALL", "low_vol/risk_on"),
        ("ALL", "ALL", "low_vol/risk_on"),
        ("ALL", "ALL", "ALL"),
    ):
        assert len(
            summary[
                (summary["split"] == "explore")
                & (summary["ticker"] == ticker)
                & (summary["quarter"] == quarter)
                & (summary["regime"] == regime)
                & (summary["metric"] == "pre_earnings_ramp_abs")
                & (summary["evidence_level"] == "market_iv")
            ]
        ) == 1

    rollup = get_row(
        split="explore",
        ticker="ALL",
        quarter="ALL",
        regime="ALL",
        iv_source="dolt_options_eod",
        evidence_level="market_iv",
        metric="pre_earnings_ramp_abs",
    )
    assert int(rollup["n_events"]) == 2
    assert rollup["mean"] == pytest.approx(0.15)

    # deterministische Sortierung: explore vor test
    assert list(dict.fromkeys(summary["split"].tolist())) == ["explore", "test"]


def test_report_sections_disclosures_and_nan() -> None:
    rules = _rules()
    events = _summary_events()
    summary = thesis_event_study.summarize_event_study(events, rules)
    meta = {
        "run_date": "2026-12-20",
        "splits": {
            "explore": {"start": "2021-01-01", "end": "2024-12-31"},
            "validation": {"start": "2025-01-01", "end": "2025-12-31"},
            "test": {"start": "2026-01-01", "end": "2026-11-04"},
        },
        "universe": {
            "earnings_tickers": ["AAPL", "MSFT"],
            "etf_reference_tickers": ["SPY", "QQQ"],
        },
        "oot_ticker_holdout": ["AAPL", "AMZN"],
        "rules_file_sha256": "a" * 64,
        "pre_registration_hash": "b" * 64,
        "hash_scope": "canonical_json_without_metadata",
        "tool_version": __version__,
    }
    report = thesis_event_study.render_event_study_report(summary, events, meta)
    assert "\r\n" not in report
    assert report.endswith("\n")

    headings = [
        "# Thesis Event-Study (A38)",
        "## Meta",
        "## Datenmodus & Feasibility",
        "## Coverage & Stichprobe",
        "## Summary je Kennzahl",
        "## Ticker-Aufschluesselung",
        "## Regime-Aufschluesselung",
        "## Quartal-Aufschluesselung",
        "## Limitationen",
        "## Determinismus & NaN-Politik",
    ]
    positions = [report.index(heading) for heading in headings]
    assert positions == sorted(positions)

    for token in (
        "2026-12-20",
        "2021-01-01",
        "AAPL",
        "AMZN",
        "a" * 64,
        "b" * 64,
        "canonical_json_without_metadata",
        __version__,
        "market_iv",
        "proxy_not_iv",
        "n/a",
        "Community-EOD",
        "Indicative-Feed",
        "Volatilitaets-/Gap-Kennzahl",
        "A40",
        "Test/OOT",
        "coverage",
    ):
        assert token in report, token
    assert " NaN " not in report


def test_report_marks_proxy_only_as_not_checkable() -> None:
    rules = _rules()
    meta = {
        "run_date": "2026-12-20",
        "splits": {},
        "universe": {},
        "oot_ticker_holdout": ["AAPL", "AMZN"],
        "rules_file_sha256": "a" * 64,
        "pre_registration_hash": "b" * 64,
        "hash_scope": "canonical_json_without_metadata",
        "tool_version": __version__,
    }
    proxy_events = pd.DataFrame(
        [
            _metric_row(
                evidence_level="proxy_not_iv",
                iv_source="proxy_not_iv",
                ramp_abs=0.10,
            )
        ]
    )
    proxy_summary = thesis_event_study.summarize_event_study(proxy_events, rules)
    proxy_report = thesis_event_study.render_event_study_report(
        proxy_summary, proxy_events, meta
    )
    assert "proxy_not_iv" in proxy_report
    assert "nicht historisch prüfbar mit freien Quellen" in proxy_report
    assert "proxy_not_iv ist keine IV" in proxy_report
    table_lines = [line for line in proxy_report.splitlines() if line.startswith("|")]
    assert table_lines
    assert not any("market_iv" in line for line in table_lines)

    market_events = pd.DataFrame([_metric_row(ramp_abs=0.10)])
    market_summary = thesis_event_study.summarize_event_study(market_events, rules)
    market_report = thesis_event_study.render_event_study_report(
        market_summary, market_events, meta
    )
    assert "prüfbar" in market_report
    assert any(
        "market_iv" in line
        for line in market_report.splitlines()
        if line.startswith("|")
    )


def test_deterministic_reports_and_manifest(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    frozen = _frozen_hash()
    results = []
    for name in ("a", "b"):
        out_dir = tmp_path / f"out_{name}"
        out_dir.mkdir()
        sentinel = out_dir / "feasibility_report.md"
        sentinel.write_text("A37 Feasibility Sentinel\n", encoding="utf-8")
        result = thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            sources_dir=sources,
            expected_rules_hash=frozen,
        )
        results.append((out_dir, result, sentinel.read_bytes()))

    out_a, result_a, sentinel_bytes = results[0]
    out_b, _result_b, _ = results[1]
    assert sentinel_bytes == b"A37 Feasibility Sentinel\n"
    expected_files = list(thesis_event_study.ARTIFACTS) + [
        "event_study_manifest.json"
    ]
    for name in expected_files:
        assert (out_a / name).is_file(), name
        assert (out_b / name).is_file(), name
        assert (out_a / name).read_bytes() == (out_b / name).read_bytes(), name

    manifest_path = out_a / "event_study_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert list(manifest.keys()) == sorted(manifest.keys())
    assert manifest["manifest_version"] == "1.0"
    assert manifest["run_date"] == "2026-12-20"
    assert manifest["rules"]["pre_registration_hash"] == frozen
    assert manifest["tool_version"] == __version__
    artifact_names = sorted(entry["name"] for entry in manifest["artifacts"])
    assert artifact_names == sorted(thesis_event_study.ARTIFACTS)
    for entry in manifest["artifacts"]:
        path = out_a / entry["name"]
        assert entry["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert entry["bytes"] == path.stat().st_size
    assert "event_study_manifest.json" not in artifact_names

    assert manifest["input_hashes"]
    for entry in manifest["input_hashes"]:
        assert not entry["path"].startswith("/")
        assert ".." not in Path(entry["path"]).parts
        assert isinstance(entry["rows"], int) and entry["rows"] > 0
    manifest_text = manifest_path.read_text(encoding="utf-8")
    assert str(tmp_path) not in manifest_text
    assert "created_at" not in manifest_text
    assert "generated_at" not in manifest_text
    assert str(tmp_path) not in (out_a / "event_study_report.md").read_text(
        encoding="utf-8"
    )
    assert result_a["manifest"]["rules"]["pre_registration_hash"] == frozen


def test_png_graphics_300_dpi_and_deterministic(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    frozen = _frozen_hash()
    out_dir = tmp_path / "run"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        sources_dir=sources,
        expected_rules_hash=frozen,
    )
    dir_a = tmp_path / "png_a"
    dir_b = tmp_path / "png_b"
    names_a = thesis_event_study.write_event_study_pngs(
        result["timeline"], result["events"], dir_a
    )
    names_b = thesis_event_study.write_event_study_pngs(
        result["timeline"], result["events"], dir_b
    )
    assert names_a == names_b
    assert sorted(names_a) == [
        "event_study_crush_distribution.png",
        "event_study_ramp_curves.png",
    ]
    for name in names_a:
        path_a = dir_a / name
        path_b = dir_b / name
        assert path_a.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert path_a.stat().st_size > 5 * 1024
        assert _png_dpi(path_a) == (300, 300)
        assert path_a.read_bytes() == path_b.read_bytes()
        assert b"vol_pipeline_standalone" in path_a.read_bytes()


def test_output_protected_path_and_secret_scrubbing(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    frozen = _frozen_hash()
    for relative in (
        Path("rl_trader") / "reports" / "event_study",
        Path("raw_data") / "event_study",
    ):
        target = tmp_path / relative
        with pytest.raises(thesis_event_study.EventStudyError) as exc:
            thesis_event_study.run_event_study(
                out_dir=target,
                run_date="2026-12-20",
                sources_dir=sources,
                expected_rules_hash=frozen,
                core_root=tmp_path,
            )
        assert exc.value.exit_code == 12
        assert not target.exists()

    # Secret/Absolutpfad ueber metadata.title (nicht Teil des Hashes) einschleusen
    rules_payload = _rules()
    rules_payload["metadata"]["title"] = (
        f"token={DUMMY_SECRET} path={tmp_path}/leak"
    )
    leaky_rules_path = tmp_path / "thesis_rules_leaky.yaml"
    leaky_rules_path.write_text(
        yaml.safe_dump(rules_payload, sort_keys=False), encoding="utf-8"
    )
    out_dir = tmp_path / "out_scrub"
    thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        sources_dir=sources,
        rules_path=leaky_rules_path,
        expected_rules_hash=frozen,
        core_root=tmp_path,
    )
    all_text = _all_text_artifacts(out_dir)
    assert all_text
    assert DUMMY_SECRET not in all_text
    assert str(tmp_path) not in all_text


# --- P5: Offline-Runner/CLI & AK-Abschluss (Tests 30-35) --------------------


def test_offline_fixture_run_event_study_end_to_end(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    frozen = _frozen_hash()
    out_a = tmp_path / "out_a"
    result = thesis_event_study.run_event_study(
        out_dir=out_a,
        run_date="2026-12-20",
        sources_dir=sources,
        expected_rules_hash=frozen,
    )
    for name in list(thesis_event_study.ARTIFACTS) + ["event_study_manifest.json"]:
        assert (out_a / name).is_file(), name
    assert result["pre_registration_hash"] == frozen

    summary = result["summary"]
    events = result["events"]
    assert list(summary.columns) == list(thesis_event_study.SUMMARY_COLUMNS)
    assert (summary["split"] == "explore").any()
    assert {"market_iv", "proxy_not_iv"}.issubset(set(summary["evidence_level"]))
    assert {
        "market_iv",
        "proxy_not_iv",
    }.issubset(set(events["evidence_level"]))

    aapl = events[events["ticker"] == "AAPL"]
    msft = events[events["ticker"] == "MSFT"]
    assert not aapl.empty and not msft.empty
    assert aapl["is_oot_ticker"].all()
    assert not msft["is_oot_ticker"].any()

    out_b = tmp_path / "out_b"
    thesis_event_study.run_event_study(
        out_dir=out_b,
        run_date="2026-12-20",
        sources_dir=sources,
        expected_rules_hash=frozen,
    )
    for name in list(thesis_event_study.ARTIFACTS) + ["event_study_manifest.json"]:
        assert (out_a / name).read_bytes() == (out_b / name).read_bytes(), name


def test_offline_proxy_only_run_reports_limitation(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path, include_dolt=False)
    frozen = _frozen_hash()
    out_dir = tmp_path / "out_proxy"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        sources_dir=sources,
        expected_rules_hash=frozen,
    )
    assert set(result["events"]["evidence_level"]) == {"proxy_not_iv"}
    assert set(result["summary"]["evidence_level"]) == {"proxy_not_iv"}
    report_text = (out_dir / "event_study_report.md").read_text(encoding="utf-8")
    assert "nicht historisch prüfbar mit freien Quellen" in report_text
    assert "proxy_not_iv" in report_text
    table_lines = [line for line in report_text.splitlines() if line.startswith("|")]
    assert not any("market_iv" in line for line in table_lines)


def test_offline_run_missing_required_sources_and_bad_columns(
    tmp_path: Path,
) -> None:
    frozen = _frozen_hash()
    # fehlende earnings
    sources_missing_earnings = _make_sources(tmp_path / "case1")
    (sources_missing_earnings / "sec_earnings" / "earnings_events.csv").unlink()
    out_dir = tmp_path / "out1"
    out_dir.mkdir()
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            sources_dir=sources_missing_earnings,
            expected_rules_hash=frozen,
        )
    assert exc.value.exit_code == 10
    assert list(out_dir.iterdir()) == []

    # fehlende ohlcv
    sources_missing_ohlcv = _make_sources(tmp_path / "case2")
    (sources_missing_ohlcv / "yahoo" / "ohlcv.csv").unlink()
    out_dir2 = tmp_path / "out2"
    out_dir2.mkdir()
    with pytest.raises(thesis_event_study.EventStudyError) as exc2:
        thesis_event_study.run_event_study(
            out_dir=out_dir2,
            run_date="2026-12-20",
            sources_dir=sources_missing_ohlcv,
            expected_rules_hash=frozen,
        )
    assert exc2.value.exit_code == 10
    assert list(out_dir2.iterdir()) == []

    # fehlende Pflichtspalte earnings
    sources_bad_earnings = _make_sources(tmp_path / "case3")
    bad_earnings = sources_bad_earnings / "sec_earnings" / "earnings_events.csv"
    bad_earnings.write_text("timestamp,session\n2024-02-01T21:05:00Z,after_market\n", encoding="utf-8")
    out_dir3 = tmp_path / "out3"
    out_dir3.mkdir()
    with pytest.raises(thesis_event_study.EventStudyError) as exc3:
        thesis_event_study.run_event_study(
            out_dir=out_dir3,
            run_date="2026-12-20",
            sources_dir=sources_bad_earnings,
            expected_rules_hash=frozen,
        )
    assert exc3.value.exit_code == 11
    assert list(out_dir3.iterdir()) == []

    # fehlende Pflichtspalte ohlcv
    sources_bad_ohlcv = _make_sources(tmp_path / "case4")
    bad_ohlcv = sources_bad_ohlcv / "yahoo" / "ohlcv.csv"
    frame = pd.read_csv(bad_ohlcv).drop(columns=["close"])
    frame.to_csv(bad_ohlcv, index=False, lineterminator="\n")
    out_dir4 = tmp_path / "out4"
    out_dir4.mkdir()
    with pytest.raises(thesis_event_study.EventStudyError) as exc4:
        thesis_event_study.run_event_study(
            out_dir=out_dir4,
            run_date="2026-12-20",
            sources_dir=sources_bad_ohlcv,
            expected_rules_hash=frozen,
        )
    assert exc4.value.exit_code == 11
    assert list(out_dir4.iterdir()) == []


def test_run_rejects_pre_registration_hash_mismatch(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    out_dir = tmp_path / "out_mismatch"
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            sources_dir=sources,
            expected_rules_hash="0" * 64,
        )
    assert exc.value.exit_code == 1
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_no_parameter_derivation_from_test_or_oot(tmp_path: Path) -> None:
    before_bytes = RULES_PATH.read_bytes()
    before_hash = hashlib.sha256(before_bytes).hexdigest()
    frozen = thesis_rules.pre_registration_hash(
        yaml.safe_load(before_bytes.decode("utf-8"))
    )

    dates = [
        ts.strftime("%Y-%m-%d")
        for ts in pd.bdate_range("2026-04-01", "2026-07-31")
    ]
    ohlcv = _ohlcv_frame(dates, ticker="AAPL")
    earnings = _events_frame([("2026-06-15T12:00:00Z", "AAPL", "pre_market")])
    market_iv = _market_iv_frame(dates, ticker="AAPL", value=0.25)
    out_dir = tmp_path / "out_test_split"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        rules_path=RULES_PATH,
        expected_rules_hash=frozen,
        earnings=earnings,
        ohlcv=ohlcv,
        market_iv=market_iv,
    )
    assert RULES_PATH.read_bytes() == before_bytes
    assert hashlib.sha256(RULES_PATH.read_bytes()).hexdigest() == before_hash
    assert result["pre_registration_hash"] == frozen
    assert result["manifest"]["rules"]["pre_registration_hash"] == frozen
    assert result["manifest"]["rules"]["file_sha256"] == before_hash

    events = result["events"]
    assert set(events["split"]) == {"test"}
    assert events["is_oot_ticker"].all()

    rules_payload = yaml.safe_load(before_bytes.decode("utf-8"))
    event_cfg = rules_payload["event_study"]
    parameters = result["manifest"]["parameters"]
    assert parameters["window_pre"] == event_cfg["window_pre"] == 14
    assert parameters["window_post"] == event_cfg["window_post"] == 5
    assert parameters["percentiles"] == event_cfg["statistics"]["percentiles"]
    assert (
        parameters["vix_low_max"] == event_cfg["regimes"]["vix_low_max"]
    )
    assert (
        parameters["risk_off_vix_change_5d_pct"]
        == event_cfg["regimes"]["risk_off_vix_change_5d_pct"]
    )


def test_cli_offline_exit_codes_and_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sources = _make_sources(tmp_path)
    frozen = _frozen_hash()
    out_dir = tmp_path / "cli_out"
    exit_code = thesis_event_study.main(
        [
            "--out-dir",
            str(out_dir),
            "--run-date",
            "2026-12-20",
            "--sources-dir",
            str(sources),
            "--rules",
            str(RULES_PATH),
            "--expected-rules-hash",
            frozen,
            "--core-root",
            str(tmp_path),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert "event_study_ok" in captured.out
    assert (out_dir / "event_study_report.md").is_file()

    bad_rules = tmp_path / "bad_rules.yaml"
    bad_rules.write_text("strategies: [unclosed\n", encoding="utf-8")
    bad_out = tmp_path / "cli_bad_rules"
    exit_bad = thesis_event_study.main(
        [
            "--out-dir",
            str(bad_out),
            "--run-date",
            "2026-12-20",
            "--sources-dir",
            str(sources),
            "--rules",
            str(bad_rules),
        ]
    )
    captured_bad = capsys.readouterr()
    assert exit_bad == 1
    assert captured_bad.err.strip()
    assert "Traceback" not in captured_bad.err
    assert not (bad_out / "event_study_report.md").exists()

    empty_sources = tmp_path / "empty_sources"
    empty_sources.mkdir()
    missing_out = tmp_path / "cli_missing"
    exit_missing = thesis_event_study.main(
        [
            "--out-dir",
            str(missing_out),
            "--run-date",
            "2026-12-20",
            "--sources-dir",
            str(empty_sources),
            "--rules",
            str(RULES_PATH),
        ]
    )
    captured_missing = capsys.readouterr()
    assert exit_missing == 10
    assert captured_missing.err.strip()
    assert "Traceback" not in captured_missing.err
    assert not (missing_out / "event_study_report.md").exists()


# --- Nachbesserungen Review A38 ----------------------------------------------


def test_manifest_marks_inline_rules_dict(tmp_path: Path) -> None:
    rules_payload = _rules()
    rules_payload["strategies"]["S1"]["costs"][
        "commission_per_order_usd"
    ] = 0.70
    sources = _make_sources(tmp_path)
    out_dir = tmp_path / "out_inline"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        sources_dir=sources,
        rules=rules_payload,
    )
    expected_sha = hashlib.sha256(
        config_guard.canonical_config_json(rules_payload).encode("utf-8")
    ).hexdigest()
    expected_pre_hash = thesis_rules.pre_registration_hash(rules_payload)
    rules_section = result["manifest"]["rules"]
    assert rules_section["path"] == "inline_rules"
    assert rules_section["file_sha256"] == expected_sha
    assert rules_section["pre_registration_hash"] == expected_pre_hash
    assert result["pre_registration_hash"] == expected_pre_hash
    assert expected_pre_hash != _frozen_hash()
    disk_manifest = json.loads(
        (out_dir / "event_study_manifest.json").read_text(encoding="utf-8")
    )
    assert disk_manifest["rules"] == rules_section


def test_report_verdict_handles_empty_and_theoretical_only() -> None:
    meta = {
        "run_date": "2026-12-20",
        "tool_version": __version__,
        "rules_file_sha256": "a" * 64,
        "pre_registration_hash": "b" * 64,
        "hash_scope": "canonical_json_without_metadata",
    }
    empty_summary = pd.DataFrame(columns=list(thesis_event_study.SUMMARY_COLUMNS))
    empty_events = pd.DataFrame(columns=list(thesis_event_study.EVENTS_COLUMNS))
    empty_report = thesis_event_study.render_event_study_report(
        empty_summary, empty_events, meta
    )
    empty_verdicts = [
        line
        for line in empty_report.splitlines()
        if line.startswith("- Feasibility-Urteil:")
    ]
    assert len(empty_verdicts) == 1
    assert "nicht historisch prüfbar mit freien Quellen" in empty_verdicts[0]
    assert "nur Proxy" not in empty_verdicts[0]
    assert "Keine Evidenz-Serie vorhanden" in empty_report

    theoretical_events = pd.DataFrame(
        [
            _metric_row(
                evidence_level="theoretical_model",
                iv_source="theoretical_model",
                ramp_abs=0.10,
            )
        ]
    )
    theoretical_summary = thesis_event_study.summarize_event_study(
        theoretical_events, _rules()
    )
    theoretical_report = thesis_event_study.render_event_study_report(
        theoretical_summary, theoretical_events, meta
    )
    verdicts = [
        line
        for line in theoretical_report.splitlines()
        if line.startswith("- Feasibility-Urteil:")
    ]
    assert len(verdicts) == 1
    assert "nicht historisch prüfbar mit freien Quellen" in verdicts[0]
    assert "nur Proxy" not in verdicts[0]
    assert "theoretical_model: Modell-Evidenz" in theoretical_report
    table_lines = [
        line
        for line in theoretical_report.splitlines()
        if line.startswith("| ")
    ]
    assert any("theoretical_model" in line for line in table_lines)


def test_proxy_flag_false_rejected(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    proxy_path = (
        sources / "realized_vol_proxy" / "realized_vol_proxy.csv"
    )
    frame = pd.read_csv(proxy_path, dtype=str)
    frame.loc[0, "proxy_not_iv"] = "false"
    frame.to_csv(proxy_path, index=False, lineterminator="\n")
    out_dir = tmp_path / "out_proxy_false"
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            sources_dir=sources,
            expected_rules_hash=_frozen_hash(),
        )
    assert exc.value.exit_code == 11
    assert "proxy_not_iv" in exc.value.public_message
    assert not out_dir.exists() or list(out_dir.iterdir()) == []

    dates = [
        ts.strftime("%Y-%m-%d")
        for ts in pd.bdate_range("2024-02-01", "2024-04-01")
    ]
    ohlcv = _ohlcv_frame(dates)
    events = _events_frame([("2024-03-05T21:00:00Z", "AAPL", "after_market")])
    proxy = _proxy_frame(dates, value=0.20)
    proxy.loc[proxy.index[0], "proxy_not_iv"] = False
    with pytest.raises(thesis_event_study.EventStudyError) as exc2:
        thesis_event_study.build_event_timeline(
            events, ohlcv, proxy=proxy, rules=_rules()
        )
    assert exc2.value.exit_code == 11


def test_earnings_missing_session_column_rejected(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    earnings_path = sources / "sec_earnings" / "earnings_events.csv"
    frame = pd.read_csv(earnings_path, dtype=str).drop(columns=["session"])
    frame.to_csv(earnings_path, index=False, lineterminator="\n")
    out_dir = tmp_path / "out_no_session"
    out_dir.mkdir()
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            sources_dir=sources,
            expected_rules_hash=_frozen_hash(),
        )
    assert exc.value.exit_code == 11
    assert "session" in exc.value.public_message
    assert list(out_dir.iterdir()) == []


def test_direct_earnings_missing_session_column_rejected(
    tmp_path: Path,
) -> None:
    dates = [
        ts.strftime("%Y-%m-%d")
        for ts in pd.bdate_range("2024-02-01", "2024-04-01")
    ]
    ohlcv = _ohlcv_frame(dates)
    earnings = _events_frame(
        [("2024-03-05T21:00:00Z", "AAPL", "after_market")]
    ).drop(columns=["session"])
    out_dir = tmp_path / "out_direct_no_session"
    with pytest.raises(thesis_event_study.EventStudyError) as exc:
        thesis_event_study.run_event_study(
            out_dir=out_dir,
            run_date="2026-12-20",
            earnings=earnings,
            ohlcv=ohlcv,
        )
    assert exc.value.exit_code == 11
    assert "session" in exc.value.public_message
    assert not out_dir.exists()

    with pytest.raises(thesis_event_study.EventStudyError) as direct:
        thesis_event_study.build_event_timeline(
            earnings, ohlcv, rules=_rules()
        )
    assert direct.value.exit_code == 11
    assert "session" in direct.value.public_message


def test_ohlcv_missing_open_falls_back_to_close(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path)
    ohlcv_path = sources / "yahoo" / "ohlcv.csv"
    frame = pd.read_csv(ohlcv_path).drop(columns=["open"])
    frame.to_csv(
        ohlcv_path, index=False, lineterminator="\n", float_format="%.6f"
    )
    out_dir = tmp_path / "out_no_open"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        sources_dir=sources,
        expected_rules_hash=_frozen_hash(),
    )
    timeline = result["timeline"]
    assert timeline["underlying_open"].isna().all()
    events = result["events"]
    rows = events[
        (events["ticker"] == "AAPL")
        & (events["event_timestamp"] == "2024-02-01T21:05:00Z")
    ]
    assert not rows.empty
    assert all(
        abs(float(value) - (-0.08)) < 1e-9
        for value in rows["earnings_gap_pct"].tolist()
    )
    assert all(
        abs(float(value) - 0.08) < 1e-9
        for value in rows["realized_move_pct"].tolist()
    )


def test_event_without_evidence_series_visible_as_missing(
    tmp_path: Path,
) -> None:
    dates = [
        ts.strftime("%Y-%m-%d")
        for ts in pd.bdate_range("2024-02-01", "2024-04-01")
    ]
    ohlcv = _ohlcv_frame(dates)
    earnings = _events_frame(
        [("2024-03-05T21:00:00Z", "AAPL", "after_market")]
    )
    out_dir = tmp_path / "out_missing_evidence"
    result = thesis_event_study.run_event_study(
        out_dir=out_dir,
        run_date="2026-12-20",
        earnings=earnings,
        ohlcv=ohlcv,
    )
    timeline = result["timeline"]
    assert not timeline.empty
    assert set(timeline["evidence_level"]) == {"missing"}
    assert timeline["iv_value"].isna().all()
    assert timeline["proxy_value"].isna().all()

    events = result["events"]
    assert len(events) == 1
    row = events.iloc[0]
    assert row["evidence_level"] == "missing"
    assert int(row["n_obs_pre"]) == 0
    assert int(row["n_obs_post"]) == 0
    assert float(row["coverage_pre_pct"]) == 0.0
    assert float(row["coverage_post_pct"]) == 0.0
    assert math.isnan(row["ramp_abs"])

    summary = result["summary"]
    assert set(summary["evidence_level"]) == {"missing"}
    cell = summary[
        (summary["ticker"] == "AAPL")
        & (summary["quarter"] == "2024-Q1")
        & (summary["metric"] == "pre_earnings_ramp_abs")
        & (summary["iv_source"] == "")
    ]
    assert len(cell) == 1
    assert int(cell.iloc[0]["n_events"]) == 1
    assert int(cell.iloc[0]["n_obs"]) == 0
    rollup = summary[
        (summary["ticker"] == "ALL")
        & (summary["quarter"] == "ALL")
        & (summary["regime"] == "ALL")
        & (summary["metric"] == "pre_earnings_ramp_abs")
    ]
    assert len(rollup) == 1
    assert int(rollup.iloc[0]["n_events"]) == 1

    report = (out_dir / "event_study_report.md").read_text(encoding="utf-8")
    assert "missing" in report
    assert "AAPL" in report
    assert "nicht historisch prüfbar mit freien Quellen" in report


def test_load_event_study_sources_vix_falls_back_to_yahoo(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path / "case")
    shutil.move(
        str(sources / "cboe_vix" / "vix.csv"),
        str(sources / "yahoo" / "vix.csv"),
    )
    loaded = thesis_event_study.load_event_study_sources(sources)
    vix = loaded["vix"]
    expected = pd.read_csv(sources / "yahoo" / "vix.csv")
    assert not vix.empty
    assert "close" in vix.columns
    assert len(vix) == len(expected)
    assert list(vix["close"]) == list(expected["close"])


def test_load_event_study_sources_prefers_cboe_vix(tmp_path: Path) -> None:
    sources = _make_sources(tmp_path / "case")
    cboe_frame = pd.read_csv(sources / "cboe_vix" / "vix.csv")
    yahoo_frame = cboe_frame.copy()
    yahoo_frame["close"] = yahoo_frame["close"] + 5.0
    yahoo_frame.to_csv(
        sources / "yahoo" / "vix.csv", index=False, lineterminator="\n"
    )
    loaded = thesis_event_study.load_event_study_sources(sources)
    vix = loaded["vix"]
    assert not vix.empty
    assert list(vix["close"]) == list(cboe_frame["close"])
