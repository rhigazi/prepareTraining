from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
import yaml

from vol_pipeline.sources import (
    alpaca_options_loader,
    common,
    dolt_options_loader,
    options_snapshot_collector,
    realized_vol_proxy,
    sec_earnings_loader,
    thesis_feasibility,
    yahoo_loader,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT_ROOT / "tests" / "fixtures" / "thesis"
DUMMY_KEY = "DUMMY_ALPACA_KEY_123"
DUMMY_SECRET = "DUMMY_ALPACA_SECRET_456"


def _fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _dolt_getter(urls_log: list[str] | None = None):
    def getter(url: str, headers: dict[str, str]) -> bytes:
        if urls_log is not None:
            urls_log.append(url)
        parsed = urllib.parse.urlparse(url)
        sql = urllib.parse.parse_qs(parsed.query).get("q", [""])[0]
        assert "act_symbol" in sql and "date" in sql
        assert "WHERE" in sql
        if "2024-02-16" in sql:
            return _fixture_bytes("dolthub_option_chain_aapl_20240216.json")
        if "2024-02-01" in sql:
            return _fixture_bytes("dolthub_option_chain_aapl_20240201.json")
        return json.dumps({"query_execution_status": "Success", "rows": []}).encode("utf-8")

    return getter


def _yahoo_getter(
    urls_log: list[str] | None = None,
    chart_fixture: str = "yahoo_chart_aapl.json",
):
    def getter(url: str, headers: dict[str, str]) -> bytes:
        if urls_log is not None:
            urls_log.append(url)
        if url == yahoo_loader.CBOE_VIX_URL:
            return _fixture_bytes("vix_history.csv")
        if "query1.finance.yahoo.com/v8/finance/chart" in url:
            return _fixture_bytes(chart_fixture)
        if "query2.finance.yahoo.com/v7/finance/options" in url:
            return _fixture_bytes("yahoo_options_aapl.json")
        raise AssertionError(f"unexpected url: {url}")

    return getter


def _sec_getter(urls_log: list[str] | None = None):
    def getter(url: str, headers: dict[str, str]) -> bytes:
        if urls_log is not None:
            urls_log.append(url)
        assert headers.get("User-Agent")
        if url == sec_earnings_loader.sec_edgar_events.DEFAULT_COMPANY_TICKERS_URL:
            return _fixture_bytes("sec_company_tickers.json")
        if url.endswith("submissions/CIK0000320193.json"):
            return _fixture_bytes("sec_submissions_CIK0000320193.json")
        if url.endswith("submissions/CIK0000320193-submissions-001.json"):
            return _fixture_bytes("sec_submissions_CIK0000320193-submissions-001.json")
        raise AssertionError(f"unexpected SEC url: {url}")

    return getter


def _alpaca_getter(urls_log: list[str] | None = None):
    def getter(url: str, headers: dict[str, str]) -> bytes:
        if urls_log is not None:
            urls_log.append(url)
        parsed = urllib.parse.urlparse(url)
        path = parsed.path
        if path == "/v2/options/contracts":
            payload = json.loads(_fixture_bytes("alpaca_contracts_aapl.json"))
            requested_expiry = urllib.parse.parse_qs(parsed.query).get("expiration_date", [""])[0]
            contracts = payload["option_contracts"]
            if requested_expiry:
                contracts = [c for c in contracts if c.get("expiration_date") == requested_expiry]
            payload["option_contracts"] = contracts
            payload["contracts"] = contracts
            return json.dumps(payload).encode("utf-8")
        if path == "/v1beta1/options/bars":
            payload = json.loads(_fixture_bytes("alpaca_bars_aapl.json"))
            requested = urllib.parse.parse_qs(parsed.query).get("symbols", [""])[0].split(",")
            payload["bars"] = {
                key: value
                for key, value in payload["bars"].items()
                if not requested or requested == [""] or key in requested
            }
            return json.dumps(payload).encode("utf-8")
        if path == "/v1beta1/options/trades":
            payload = json.loads(_fixture_bytes("alpaca_trades_aapl.json"))
            requested = urllib.parse.parse_qs(parsed.query).get("symbols", [""])[0].split(",")
            payload["trades"] = {
                key: value
                for key, value in payload["trades"].items()
                if not requested or requested == [""] or key in requested
            }
            return json.dumps(payload).encode("utf-8")
        if path.startswith("/v1beta1/options/snapshots/"):
            return _fixture_bytes("alpaca_snapshots_aapl.json")
        raise AssertionError(f"unexpected Alpaca url: {url}")

    return getter


def _combined_live_getter(urls_log: list[str] | None = None):
    dolt = _dolt_getter(urls_log)
    yahoo = _yahoo_getter(urls_log, chart_fixture="yahoo_chart_aapl_long.json")
    sec = _sec_getter(urls_log)
    alpaca = _alpaca_getter(urls_log)

    def getter(url: str, headers: dict[str, str]) -> bytes:
        if "dolthub.com" in url:
            return dolt(url, headers)
        if "sec.gov" in url:
            return sec(url, headers)
        if "cboe.com" in url or "finance.yahoo.com" in url:
            return yahoo(url, headers)
        if "alpaca.markets" in url:
            return alpaca(url, headers)
        raise AssertionError(f"unexpected url: {url}")

    return getter


def _all_files_text(directory: Path) -> str:
    return "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    )


# --- common -----------------------------------------------------------------


def test_common_manifest_deterministic_and_relative(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {"a": [2, 1], "b": [0.5, float("nan")], "note": ["x", "y"]}
    )
    manifest_a = common.write_source_artifacts(
        tmp_path / "a",
        {"data.csv": frame},
        source="unit",
        parameters={"z": 1, "a": [2, 1]},
    )
    manifest_b = common.write_source_artifacts(
        tmp_path / "b",
        {"data.csv": frame},
        source="unit",
        parameters={"a": [2, 1], "z": 1},
    )
    assert manifest_a == manifest_b
    assert (tmp_path / "a" / "manifest.json").read_bytes() == (
        tmp_path / "b" / "manifest.json"
    ).read_bytes()
    assert (tmp_path / "a" / "data.csv").read_bytes() == (
        tmp_path / "b" / "data.csv"
    ).read_bytes()
    artifacts = manifest_a["artifacts"]
    assert len(artifacts) == 1
    assert artifacts[0]["path"] == "data.csv"
    assert len(artifacts[0]["sha256"]) == 64
    assert artifacts[0]["rows"] == 2
    manifest_text = (tmp_path / "a" / "manifest.json").read_text(encoding="utf-8")
    assert "created_at" not in manifest_text
    assert "generated_at" not in manifest_text
    assert str(tmp_path) not in manifest_text
    outside = tmp_path / "outside.csv"
    outside.write_text("x\n1\n", encoding="utf-8")
    out_dir = tmp_path / "guard"
    out_dir.mkdir()
    with pytest.raises(ValueError):
        common.build_manifest(
            out_dir, {"../outside.csv": outside}, source="unit"
        )
    with pytest.raises(ValueError):
        common.build_manifest(out_dir, [outside], source="unit")


def test_common_secret_scrubbing_quotes_and_utc() -> None:
    text = common.scrub_text("APCA_API_SECRET_KEY=supersecret; api_key: abc")
    assert "supersecret" not in text
    assert "abc" not in text
    scrubbed = common.scrub_mapping(
        {
            "apca_api_secret_key": "s1",
            "token": "t1",
            "nested": {"normal": "api_key=hidden", "value": 3},
        }
    )
    assert scrubbed["apca_api_secret_key"] == "***"
    assert scrubbed["token"] == "***"
    assert "hidden" not in scrubbed["nested"]["normal"]
    assert scrubbed["nested"]["value"] == 3
    assert common.mid_price(2.0, 3.0) == pytest.approx(2.5)
    assert common.relative_spread(2.0, 3.0) == pytest.approx(0.4)
    assert pd.isna(common.mid_price(None, 3.0))
    assert pd.isna(common.relative_spread(0.0, 0.0))
    assert common.to_utc_iso("2024-02-01T16:30:00-05:00") == "2024-02-01T21:30:00Z"
    assert common.is_valid_iso_date("2024-02-16")
    assert not common.is_valid_iso_date("2024-2-16")


# --- DoltHub ----------------------------------------------------------------


def test_dolt_loader_fixture_artifacts_and_manifest(tmp_path: Path) -> None:
    urls: list[str] = []
    result = dolt_options_loader.run_dolt_options_loader(
        tmp_path / "dolt",
        tickers=["AAPL"],
        dates=["2024-02-16", "2024-02-01"],
        getter=_dolt_getter(urls),
    )
    frame = result["option_chain"]
    assert result["rows"] == len(frame) == 9
    assert list(frame.columns) == dolt_options_loader.OPTION_COLUMNS
    assert set(frame["source"]) == {"dolt_options"}
    assert set(frame["quote_type"]) == {"eod"}
    assert set(frame["iv_source"]) == {"dolt_vol"}
    assert frame["mid"].notna().sum() == 8
    assert frame["relative_spread"].notna().sum() == 8
    row = frame[
        (frame["expiration"] == "2024-03-15")
        & (frame["call_put"] == "put")
        & (frame["strike"] == 185.0)
    ].iloc[0]
    assert pd.isna(row["bid"])
    assert pd.isna(row["mid"])
    csv_path = tmp_path / "dolt" / "option_chain.csv"
    manifest_path = tmp_path / "dolt" / "manifest.json"
    assert csv_path.is_file() and manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["source"] == "dolt_options"
    assert manifest["artifacts"][0]["path"] == "option_chain.csv"
    assert manifest["artifacts"][0]["sha256"] == common.sha256_file(csv_path)
    assert "option_chain" in manifest["parameters"]["query_strategy"] or manifest[
        "parameters"
    ]["query_strategy"] == "per_act_symbol_date"
    assert len(urls) == 2
    for url in urls:
        decoded = urllib.parse.unquote_plus(url)
        assert "WHERE act_symbol = 'AAPL' AND date = '" in decoded
        assert f"LIMIT {dolt_options_loader.DEFAULT_QUERY_LIMIT}" in decoded
    # deterministischer zweiter Lauf
    dolt_options_loader.run_dolt_options_loader(
        tmp_path / "dolt2",
        tickers=["AAPL"],
        dates=["2024-02-01", "2024-02-16"],
        getter=_dolt_getter(),
    )
    assert csv_path.read_bytes() == (tmp_path / "dolt2" / "option_chain.csv").read_bytes()
    assert manifest_path.read_bytes() == (tmp_path / "dolt2" / "manifest.json").read_bytes()


def test_dolt_loader_cli_uses_default_getter_factory_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    urls: list[str] = []
    factory_timeouts: list[float] = []

    def fake_factory(timeout: float):
        factory_timeouts.append(timeout)
        return _dolt_getter(urls)

    def fail_urlopen(*args, **kwargs):
        raise AssertionError("network access is not allowed in CLI regression test")

    monkeypatch.setattr(dolt_options_loader, "_default_getter_factory", fake_factory)
    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)

    out_dir = tmp_path / "dolt-cli"
    exit_code = dolt_options_loader.main(
        [
            "--out-dir",
            str(out_dir),
            "--tickers",
            "AAPL",
            "--dates",
            "2024-02-16",
            "--timeout",
            "7.5",
        ]
    )

    assert exit_code == 0
    assert factory_timeouts == [7.5]
    assert len(urls) == 1
    assert "dolthub.com" in urls[0]
    assert (out_dir / "option_chain.csv").is_file()
    assert (out_dir / "manifest.json").is_file()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == "dolt_options"
    assert manifest["artifacts"][0]["path"] == "option_chain.csv"


def test_dolt_client_retry_backoff_and_timeout_configuration() -> None:
    attempts = {"count": 0}
    sleeps: list[float] = []

    def flaky_getter(url: str, headers: dict[str, str]) -> bytes:
        attempts["count"] += 1
        if attempts["count"] <= 2:
            raise TimeoutError("simulated timeout")
        return _fixture_bytes("dolthub_option_chain_aapl_20240216.json")

    client = dolt_options_loader.DoltClient(
        getter=flaky_getter,
        timeout=5.0,
        max_retries=3,
        backoff_seconds=0.1,
        sleeper=sleeps.append,
    )
    rows = client.fetch_option_chain("AAPL", "2024-02-16")
    assert len(rows) == 6
    assert attempts["count"] == 3
    assert sleeps == [pytest.approx(0.1), pytest.approx(0.2)]
    with pytest.raises(dolt_options_loader.DoltError):
        dolt_options_loader.build_option_chain_query("AAPL'; DROP TABLE x;--", "2024-02-16")


def test_dolt_query_builders_have_bounded_validated_limit() -> None:
    option_sql = dolt_options_loader.build_option_chain_query("AAPL", "2024-02-16")
    history_sql = dolt_options_loader.build_volatility_history_query(
        "AAPL", "2021-01-01", "2024-12-31"
    )
    assert option_sql.endswith(f"LIMIT {dolt_options_loader.DEFAULT_QUERY_LIMIT}")
    assert history_sql.endswith(f"LIMIT {dolt_options_loader.DEFAULT_QUERY_LIMIT}")
    assert dolt_options_loader.DEFAULT_QUERY_LIMIT == 10000
    assert "LIMIT 250" in dolt_options_loader.build_option_chain_query(
        "AAPL", "2024-02-16", limit=250
    )
    assert "LIMIT 250" in dolt_options_loader.build_volatility_history_query(
        "AAPL", limit=250
    )
    max_limit = dolt_options_loader.MAX_QUERY_LIMIT
    assert f"LIMIT {max_limit}" in dolt_options_loader.build_option_chain_query(
        "AAPL", "2024-02-16", limit=max_limit
    )
    default_history = dolt_options_loader.build_volatility_history_query("AAPL")
    assert "date >= '2021-01-01'" in default_history
    assert "date <= '2026-11-04'" in default_history
    assert default_history.endswith(
        f"LIMIT {dolt_options_loader.DEFAULT_QUERY_LIMIT}"
    )
    captured: list[str] = []

    def history_getter(url: str, headers: dict[str, str]) -> bytes:
        captured.append(url)
        return b'{"query_execution_status":"Success","rows":[]}'

    client = dolt_options_loader.DoltClient(getter=history_getter, max_retries=0)
    assert client.fetch_volatility_history("AAPL") == []
    decoded_history = urllib.parse.unquote_plus(captured[0])
    assert "date >= '2021-01-01'" in decoded_history
    assert "date <= '2026-11-04'" in decoded_history
    assert "LIMIT 10000" in decoded_history
    invalid_limits = [0, -1, max_limit + 1, True, "10; DROP TABLE option_chain"]
    for bad_limit in invalid_limits:
        with pytest.raises(dolt_options_loader.DoltError):
            dolt_options_loader.build_option_chain_query(
                "AAPL", "2024-02-16", limit=bad_limit
            )
        with pytest.raises(dolt_options_loader.DoltError):
            dolt_options_loader.build_volatility_history_query(
                "AAPL", "2021-01-01", "2024-12-31", limit=bad_limit
            )


# --- Alpaca -----------------------------------------------------------------


def test_alpaca_credentials_error_does_not_leak_values(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(common.SourceError) as exc:
        alpaca_options_loader.resolve_alpaca_credentials(env={}, dotenv_path=None)
    message = str(exc.value)
    assert "APCA_API_KEY_ID" in message
    assert "APCA_API_SECRET_KEY" in message
    assert "DUMMY" not in message


def test_alpaca_loader_fixture_artifacts_no_secret_no_feed_on_bars(tmp_path: Path) -> None:
    urls: list[str] = []
    client = alpaca_options_loader.AlpacaClient(
        DUMMY_KEY,
        DUMMY_SECRET,
        getter=_alpaca_getter(urls),
        min_interval_seconds=0.0,
        sleeper=lambda _s: None,
    )
    result = alpaca_options_loader.run_alpaca_options_loader(
        tmp_path / "alpaca",
        ticker="AAPL",
        start="2024-02-16T14:30:00Z",
        end="2024-02-16T21:00:00Z",
        client=client,
        expiration_date="2024-02-16",
        include_trades=True,
        include_snapshots=True,
        snapshot_time="2024-02-16T21:05:00Z",
    )
    assert result["rows"] == len(result["bars"]) == 4
    contracts = result["contracts"]
    assert len(contracts) == 3
    assert set(contracts["status"]) == {"inactive"}
    out_dir = tmp_path / "alpaca"
    for name in ("contracts.csv", "bars.csv", "trades.csv", "snapshots.csv", "manifest.json"):
        assert (out_dir / name).is_file(), name
    bars = pd.read_csv(out_dir / "bars.csv")
    assert set(bars["source"]) == {"alpaca_indicative"}
    assert set(bars["quote_type"]) == {"bar"}
    assert {"underlying_symbol", "expiration_date", "strike", "call_put"}.issubset(bars.columns)
    snapshots = pd.read_csv(out_dir / "snapshots.csv")
    assert set(snapshots["quote_type"]) == {"intraday"}
    assert snapshots["mid"].notna().all()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    paths = {entry["path"] for entry in manifest["artifacts"]}
    assert {"contracts.csv", "bars.csv", "trades.csv", "snapshots.csv"} <= paths
    for url in urls:
        if "/v1beta1/options/bars" in url or "/v1beta1/options/trades" in url:
            assert "feed=" not in url
        if "/v1beta1/options/snapshots/" in url:
            assert "feed=indicative" in url
    all_text = _all_files_text(out_dir)
    assert DUMMY_KEY not in all_text
    assert DUMMY_SECRET not in all_text
    assert alpaca_options_loader.MAX_REQUESTS_PER_MINUTE == 200
    assert alpaca_options_loader.MIN_REQUEST_INTERVAL_SECONDS == pytest.approx(0.3)
    _ = result["manifest"]


def test_alpaca_pagination_and_pacing() -> None:
    requested_urls: list[str] = []

    def paginated_getter(url: str, headers: dict[str, str]) -> bytes:
        requested_urls.append(url)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "/v2/options/contracts" in url:
            if "page_token" not in query:
                payload = {
                    "option_contracts": [
                        {
                            "symbol": "AAPL240216C00182500",
                            "underlying_symbol": "AAPL",
                            "expiration_date": "2024-02-16",
                            "strike_price": 182.5,
                            "type": "call",
                            "status": "inactive",
                        }
                    ],
                    "next_page_token": "tok-1",
                }
            else:
                assert query["page_token"][0] == "tok-1"
                payload = {
                    "option_contracts": [
                        {
                            "symbol": "AAPL240216P00182500",
                            "underlying_symbol": "AAPL",
                            "expiration_date": "2024-02-16",
                            "strike_price": 182.5,
                            "type": "put",
                            "status": "inactive",
                        }
                    ],
                    "next_page_token": None,
                }
            return json.dumps(payload).encode("utf-8")
        if "/v1beta1/options/bars" in url:
            if "page_token" not in query:
                payload = {
                    "bars": {
                        "AAPL240216C00182500": [
                            {"t": 1708093800, "o": 2.5, "h": 2.6, "l": 2.4, "c": 2.55, "v": 1, "n": 1, "vw": 2.5}
                        ]
                    },
                    "next_page_token": "bars-2",
                }
            else:
                assert query["page_token"][0] == "bars-2"
                payload = {
                    "bars": {
                        "AAPL240216C00182500": [
                            {"t": 1708094100, "o": 2.55, "h": 2.7, "l": 2.5, "c": 2.65, "v": 2, "n": 1, "vw": 2.6}
                        ]
                    },
                    "next_page_token": None,
                }
            return json.dumps(payload).encode("utf-8")
        raise AssertionError(f"unexpected url: {url}")

    now = [100.0]
    sleeps: list[float] = []

    def clock() -> float:
        return now[0]

    def sleeper(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    client = alpaca_options_loader.AlpacaClient(
        DUMMY_KEY,
        DUMMY_SECRET,
        getter=paginated_getter,
        min_interval_seconds=0.3,
        clock=clock,
        sleeper=sleeper,
        max_retries=0,
    )
    contracts, first_payload = client.list_contracts(
        "AAPL", status="inactive", max_pages=3
    )
    assert len(contracts) == 2
    assert first_payload.get("next_page_token") == "tok-1"
    assert len(requested_urls) == 2
    assert sleeps == [pytest.approx(0.3)]
    bars, _ = client.fetch_bars(
        ["AAPL240216C00182500"],
        start="2024-02-16T14:30:00Z",
        end="2024-02-16T21:00:00Z",
        max_pages=3,
    )
    assert len(bars["AAPL240216C00182500"]) == 2
    assert sum("page_token" in url for url in requested_urls) == 2
    assert len(requested_urls) == 4
    assert sleeps == [pytest.approx(0.3)] * 3  # Pacing greift auch fuer paginierte Requests


# --- Yahoo / CBOE -----------------------------------------------------------


def test_yahoo_loader_fixture_artifacts_adjusted_flag_and_vix(tmp_path: Path) -> None:
    result = yahoo_loader.run_yahoo_loader(
        tmp_path / "yahoo",
        ticker="AAPL",
        start="2024-02-12",
        end="2024-02-17",
        interval="1d",
        adjusted=False,
        getter=_yahoo_getter(),
        include_vix=True,
    )
    frame = result["ohlcv"]
    assert len(frame) == 5
    assert list(frame.columns) == yahoo_loader.YAHOO_OHLCV_COLUMNS
    assert set(frame["ticker"]) == {"AAPL"}
    assert set(frame["timeframe"]) == {"1d"}
    assert bool(frame["adjusted"].iloc[0]) is False
    assert frame["timestamp"].iloc[0] == "2024-02-12T05:00:00Z"
    query = urllib.parse.parse_qs(
        urllib.parse.urlparse(
            yahoo_loader.build_chart_url("AAPL", start="2024-02-12", end="2024-02-16")
        ).query
    )
    assert int(query["period2"][0]) == int(
        datetime(2024, 2, 17, 0, 0, tzinfo=timezone.utc).timestamp()
    )
    assert frame["close"].iloc[-1] == pytest.approx(182.5)
    vix = pd.read_csv(tmp_path / "yahoo" / "vix.csv")
    assert len(vix) == 4
    assert vix["date"].iloc[0] == "1990-01-02"
    assert vix["date"].iloc[-1] == "2024-02-16"
    manifest = json.loads((tmp_path / "yahoo" / "manifest.json").read_text(encoding="utf-8"))
    assert {entry["path"] for entry in manifest["artifacts"]} == {"ohlcv.csv", "vix.csv"}
    yahoo_loader.run_yahoo_loader(
        tmp_path / "yahoo_adj",
        ticker="AAPL",
        start="2024-02-12",
        end="2024-02-17",
        adjusted=True,
        getter=_yahoo_getter(),
    )
    adjusted = pd.read_csv(tmp_path / "yahoo_adj" / "ohlcv.csv")
    assert bool(adjusted["adjusted"].iloc[0]) is True
    assert adjusted["close"].iloc[0] == pytest.approx(184.8)
    assert adjusted["adj_close"].iloc[0] == pytest.approx(184.8)
    factor = 184.8 / 185.0
    assert adjusted["open"].iloc[0] == pytest.approx(186.0 * factor)
    assert adjusted["high"].iloc[0] == pytest.approx(187.0 * factor)
    assert adjusted["low"].iloc[0] == pytest.approx(184.5 * factor)
    assert adjusted["volume"].iloc[0] == pytest.approx(1000000.0)
    assert adjusted["low"].iloc[0] <= adjusted["close"].iloc[0] <= adjusted["high"].iloc[0]


def test_yahoo_chart_url_end_inclusive_and_vix_retry_without_sleeper(tmp_path: Path) -> None:
    url = yahoo_loader.build_chart_url("AAPL", start="2024-02-12", end="2024-02-16")
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    expected_end = int(
        datetime(2024, 2, 17, 0, 0, tzinfo=timezone.utc).timestamp()
    )
    assert int(query["period2"][0]) == expected_end
    assert int(query["period1"][0]) == int(
        datetime(2024, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp()
    )
    calls = {"vix": 0}

    def flaky_getter(url: str, headers: dict[str, str]) -> bytes:
        if url == yahoo_loader.CBOE_VIX_URL:
            calls["vix"] += 1
            if calls["vix"] == 1:
                raise TimeoutError("simulated VIX timeout")
            return _fixture_bytes("vix_history.csv")
        return _fixture_bytes("yahoo_chart_aapl.json")

    result = yahoo_loader.run_yahoo_loader(
        tmp_path / "yahoo_retry",
        ticker="AAPL",
        start="2024-02-12",
        end="2024-02-16",
        getter=flaky_getter,
        include_vix=True,
        max_retries=1,
        backoff_seconds=0.01,
        sleeper=None,
    )
    assert result["rows"] == 5
    assert calls["vix"] == 2
    vix = pd.read_csv(tmp_path / "yahoo_retry" / "vix.csv")
    assert len(vix) == 4


# --- SEC Earnings -----------------------------------------------------------


def test_sec_earnings_loader_fixture_multi_year_and_sessions(tmp_path: Path) -> None:
    result = sec_earnings_loader.run_sec_earnings_loader(
        tmp_path / "sec",
        tickers=["AAPL"],
        getter=_sec_getter(),
        user_agent="test-agent 0.1 (contact: test@example.invalid)",
        min_interval_seconds=0.0,
        max_archive_files=3,
        sleeper=lambda _s: None,
    )
    frame = result["events"]
    assert result["rows"] == len(frame) == 6
    assert list(frame.columns) == sec_earnings_loader.EVENT_COLUMNS
    assert "available_at" in frame.columns
    assert (frame["available_at"] == frame["timestamp"]).all()
    assert set(frame["event_type"]) == {"earnings_8k"}
    assert (frame["direction"] == 0).all()
    assert (frame["confidence"] == 1.0).all()
    assert "2026-11-17T21:20:51Z" not in set(frame["timestamp"])
    assert "2019-01-29T21:30:00Z" not in set(frame["timestamp"])
    sessions = dict(zip(frame["timestamp"], frame["session"], strict=False))
    assert sessions["2021-01-28T21:30:00Z"] == "after_market"
    assert sessions["2023-02-02T17:30:00Z"] == "during_market"
    assert sessions["2024-11-01T10:30:00Z"] == "pre_market"
    assert sessions["2024-02-01T21:30:00Z"] == "after_market"
    assert "2024-08-15T20:05:00Z" not in sessions
    out_dir = tmp_path / "sec"
    assert (out_dir / "earnings_events.csv").is_file()
    assert (out_dir / "cache" / "company_tickers.json").is_file()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    manifest_paths = {entry["path"] for entry in manifest["artifacts"]}
    assert "earnings_events.csv" in manifest_paths
    assert "cache/company_tickers.json" in manifest_paths
    assert any(path.startswith("cache/submissions_CIK0000320193") for path in manifest_paths)
    assert manifest["parameters"]["start_date"] == "2021-01-01"
    assert manifest["parameters"]["end_date"] == "2026-11-04"
    assert manifest["parameters"]["available_at_column"].startswith("available_at")
    assert result["stats"]["events_outside_window"] >= 2
    custom = sec_earnings_loader.run_sec_earnings_loader(
        tmp_path / "sec_custom",
        tickers=["AAPL"],
        getter=_sec_getter(),
        user_agent="test-agent 0.1 (contact: test@example.invalid)",
        min_interval_seconds=0.0,
        max_archive_files=3,
        start_date="2024-01-01",
        end_date="2024-12-31",
        sleeper=lambda _s: None,
    )
    assert custom["rows"] == 3
    custom_manifest = json.loads(
        (tmp_path / "sec_custom" / "manifest.json").read_text(encoding="utf-8")
    )
    assert custom_manifest["parameters"]["start_date"] == "2024-01-01"
    assert custom_manifest["parameters"]["end_date"] == "2024-12-31"


def test_sec_earnings_rejects_unsafe_archive_filename(tmp_path: Path) -> None:
    base_getter = _sec_getter()

    def malicious_getter(url: str, headers: dict[str, str]) -> bytes:
        assert "evil" not in url
        if url.endswith("submissions/CIK0000320193.json"):
            payload = json.loads(base_getter(url, headers))
            payload["filings"]["files"] = [
                {"name": "../evil.json"},
                {"name": "CIK0000320193-submissions-001.json"},
                {"name": "/etc/passwd"},
                {"name": "CIK0000320193-submissions-01.json"},
            ]
            return json.dumps(payload).encode("utf-8")
        return base_getter(url, headers)

    result = sec_earnings_loader.run_sec_earnings_loader(
        tmp_path / "sec_safe",
        tickers=["AAPL"],
        getter=malicious_getter,
        user_agent="test-agent 0.1 (contact: test@example.invalid)",
        min_interval_seconds=0.0,
        max_archive_files=5,
        sleeper=lambda _s: None,
    )
    assert result["rows"] == 6
    assert result["stats"]["archive_files_rejected"] == 3
    assert not (tmp_path / "sec_safe" / "evil.json").exists()
    assert not (tmp_path / "evil.json").exists()


# --- Snapshot Collector -----------------------------------------------------


def test_options_snapshot_collector_fixture_dated_dir_and_manifest(tmp_path: Path) -> None:
    client = alpaca_options_loader.AlpacaClient(
        DUMMY_KEY,
        DUMMY_SECRET,
        getter=_alpaca_getter(),
        min_interval_seconds=0.0,
        sleeper=lambda _s: None,
    )
    result = options_snapshot_collector.run_snapshot_collector(
        tmp_path / "snapshots",
        snapshot_time="2024-02-16T21:05:00Z",
        yahoo_tickers=["AAPL"],
        alpaca_tickers=["AAPL"],
        alpaca_client=client,
        getter=_yahoo_getter(),
    )
    out_dir = tmp_path / "snapshots" / "2024-02-16"
    assert result["out_dir"] == out_dir
    frame = result["snapshots"]
    assert len(frame) == 4
    assert list(frame.columns) == alpaca_options_loader.SNAPSHOT_COLUMNS
    assert set(frame["snapshot_time"]) == {"2024-02-16T21:05:00Z"}
    assert set(frame["source"]) == {"alpaca_indicative", "yahoo_options"}
    assert frame["mid"].notna().all()
    assert frame["relative_spread"].notna().all()
    alpaca_rows = frame[frame["source"] == "alpaca_indicative"]
    assert alpaca_rows["implied_volatility"].notna().sum() == 1
    assert alpaca_rows["delta"].notna().sum() == 1
    yahoo_rows = frame[frame["source"] == "yahoo_options"]
    assert yahoo_rows["delta"].isna().all()
    assert yahoo_rows["open_interest"].notna().all()
    assert (out_dir / "snapshots.csv").is_file()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["parameters"]["snapshot_time"] == "2024-02-16T21:05:00Z"
    assert manifest["artifacts"][0]["path"] == "snapshots.csv"


# --- Realized-Vol Proxy -----------------------------------------------------


def _synthetic_ohlcv(rows: int = 30) -> pd.DataFrame:
    records = []
    price = 100.0
    for index in range(rows):
        open_price = price
        close_price = price * (1.0 + (0.01 if index % 2 == 0 else -0.005))
        high = max(open_price, close_price) * 1.015
        low = min(open_price, close_price) * 0.985
        records.append(
            {
                "timestamp": f"2024-01-{index + 1:02d}T21:00:00Z",
                "ticker": "AAPL",
                "open": open_price,
                "high": high,
                "low": low,
                "close": close_price,
                "volume": 1000 + index,
            }
        )
        price = close_price
    return pd.DataFrame(records)


def test_realized_vol_proxy_causal_formula_and_artifacts(tmp_path: Path) -> None:
    ohlcv = _synthetic_ohlcv(30)
    base = realized_vol_proxy.compute_realized_vol_proxy(ohlcv)
    assert list(base.columns) == realized_vol_proxy.PROXY_COLUMNS
    assert base["proxy_not_iv"].all()
    assert base["rv_cc_20"].iloc[:20].isna().all()
    assert base["rv_cc_20"].iloc[20:].notna().all()
    assert base["parkinson_20"].iloc[20:].notna().all()
    assert base["garman_klass_20"].iloc[20:].notna().all()
    assert base["gap_pct"].iloc[0] != base["gap_pct"].iloc[0]  # NaN Tag 0
    mutated = ohlcv.copy()
    mutated.loc[25:, ["open", "high", "low", "close"]] = mutated.loc[
        25:, ["open", "high", "low", "close"]
    ] * 3.0
    future = realized_vol_proxy.compute_realized_vol_proxy(mutated)
    columns = [column for column in base.columns if column != "timestamp"]
    pd.testing.assert_frame_equal(
        base.loc[:24, columns].reset_index(drop=True),
        future.loc[:24, columns].reset_index(drop=True),
    )
    result = realized_vol_proxy.write_proxy_artifacts(tmp_path / "proxy", base)
    assert result["rows"] == 30
    csv_path = tmp_path / "proxy" / "realized_vol_proxy.csv"
    manifest = json.loads((tmp_path / "proxy" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == "realized_vol_proxy"
    assert manifest["parameters"]["proxy_not_iv"] is True
    assert manifest["parameters"]["window"] == 20
    assert manifest["artifacts"][0]["sha256"] == common.sha256_file(csv_path)
    csv_text = csv_path.read_text(encoding="utf-8")
    assert "proxy_not_iv" in csv_text
    assert "true" in csv_text


def test_realized_vol_proxy_reference_values_and_cli_window_manifest(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {
            "timestamp": [
                "2024-01-01T21:00:00Z",
                "2024-01-02T21:00:00Z",
                "2024-01-03T21:00:00Z",
            ],
            "ticker": ["AAPL", "AAPL", "AAPL"],
            "open": [100.0, 100.0, 100.0],
            "high": [110.0, 110.0, 110.0],
            "low": [90.0, 90.0, 90.0],
            "close": [100.0, 101.0, 100.0],
            "volume": [1000.0, 1000.0, 1000.0],
        }
    )
    computed = realized_vol_proxy.compute_realized_vol_proxy(
        frame, window=2, min_periods=1, annualization=252
    )
    hl = math.log(110.0 / 90.0)
    expected_parkinson = math.sqrt((hl**2 / (4.0 * math.log(2.0))) * 252.0)
    expected_gk = math.sqrt((0.5 * hl**2) * 252.0)
    assert computed["parkinson_20"].iloc[0] == pytest.approx(expected_parkinson, rel=1e-12)
    assert computed["garman_klass_20"].iloc[0] == pytest.approx(expected_gk, rel=1e-12)
    returns = pd.Series([math.log(101.0 / 100.0), math.log(100.0 / 101.0)])
    expected_rv = float(returns.std(ddof=1) * math.sqrt(252.0))
    computed_strict = realized_vol_proxy.compute_realized_vol_proxy(
        frame, window=2, min_periods=2, annualization=252
    )
    assert pd.isna(computed_strict["rv_cc_20"].iloc[1])
    assert computed_strict["rv_cc_20"].iloc[2] == pytest.approx(expected_rv, rel=1e-12)

    input_path = tmp_path / "ohlcv.csv"
    common.write_dataframe_csv(_synthetic_ohlcv(40), input_path)
    out_dir = tmp_path / "proxy_cli"
    exit_code = realized_vol_proxy.main(
        [
            "--ohlcv-csv",
            str(input_path),
            "--out-dir",
            str(out_dir),
            "--window",
            "30",
            "--annualization",
            "252",
        ]
    )
    assert exit_code == 0
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    params = manifest["parameters"]
    assert params["window"] == 30
    assert params["min_periods"] == 30
    assert params["annualization_days"] == 252
    assert "window=30" in params["rv_cc"]
    assert "window=30" in params["parkinson"]
    assert "window=30" in params["garman_klass"]
    assert params["source_ohlcv_sha256"] == common.sha256_file(input_path)


# --- Feasibility Gate -------------------------------------------------------


def _prepare_loader_artifacts(sources_dir: Path) -> None:
    dolt_options_loader.run_dolt_options_loader(
        sources_dir / "dolt_options",
        tickers=["AAPL"],
        dates=["2024-02-01", "2024-02-16"],
        getter=_dolt_getter(),
    )
    yahoo_loader.run_yahoo_loader(
        sources_dir / "yahoo",
        ticker="AAPL",
        start="2024-02-12",
        end="2024-02-17",
        getter=_yahoo_getter(),
    )
    sec_earnings_loader.run_sec_earnings_loader(
        sources_dir / "sec_earnings",
        tickers=["AAPL"],
        getter=_sec_getter(),
        user_agent="test-agent 0.1 (contact: test@example.invalid)",
        min_interval_seconds=0.0,
        max_archive_files=3,
        sleeper=lambda _s: None,
    )
    proxy = realized_vol_proxy.compute_realized_vol_proxy(_synthetic_ohlcv(30))
    realized_vol_proxy.write_proxy_artifacts(sources_dir / "realized_vol_proxy", proxy)


def test_gate_offline_reads_artifacts_is_deterministic_and_verdicts(tmp_path: Path) -> None:
    sources_dir = tmp_path / "sources"
    _prepare_loader_artifacts(sources_dir)
    out_a = tmp_path / "report_a.md"
    out_b = tmp_path / "report_b.md"
    result_a = thesis_feasibility.run_feasibility_gate(
        out_path=out_a,
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=False,
    )
    result_b = thesis_feasibility.run_feasibility_gate(
        out_path=out_b,
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=False,
    )
    assert out_a.read_text(encoding="utf-8") == out_b.read_text(encoding="utf-8")
    assert result_a["verdicts"] == result_b["verdicts"]
    verdicts = {entry["element"]: entry["verdict"] for entry in result_a["verdicts"]}
    assert set(verdicts) == {"1", "2", "3", "4"}
    for element in ("1", "2", "3", "4"):
        assert verdicts[element] == thesis_feasibility.VERDICT_CHECKABLE
    report = out_a.read_text(encoding="utf-8")
    assert "prüfbar" in report
    assert "nur Proxy" in report  # Legende/kanonische Urteilsform im Urteilsabschnitt
    assert "nicht historisch prüfbar mit freien Quellen" in report
    assert "Herkunft, Lizenz und ToS" in report
    assert "NICHT ausdruecklich dokumentiert" in report
    assert "nur interne Forschung" in report or "Nur interne Forschung" in report
    assert "DoltHub" in report
    assert "Alpaca Basic/Indicative" in report
    assert "DoltHub-Query-Strategie" in report
    assert "u. a. 2024-02-01" not in report
    assert "2021-01-01..2026-11-04" in report
    assert "available_at" in report
    assert result_a["metrics"]["rows"] == 9
    assert result_a["metrics"]["null_bid"] == 1
    assert result_a["metrics"]["iv_nonpositive"] == 1
    assert result_a["metrics"]["spread_median"] is not None
    assert result_a["artifacts"]["dolt_options"]["manifest"]["verified"] is True
    assert result_a["artifacts"]["sec_earnings"]["manifest"]["verified"] is True
    assert result_a["counts"]["proxy_rows"] == 30


def test_gate_rederives_proxy_on_changed_yahoo_input_hash(tmp_path: Path) -> None:
    sources_dir = tmp_path / "sources"
    yahoo_frame = _synthetic_ohlcv(30)
    common.write_source_artifacts(
        sources_dir / "yahoo",
        {"ohlcv.csv": yahoo_frame},
        source="yahoo",
        parameters={"tickers": ["AAPL"]},
    )
    yahoo_csv = sources_dir / "yahoo" / "ohlcv.csv"
    proxy = realized_vol_proxy.compute_realized_vol_proxy(yahoo_frame)
    realized_vol_proxy.write_proxy_artifacts(
        sources_dir / "realized_vol_proxy",
        proxy,
        source_ohlcv_sha256="stale-hash",
    )
    first = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "report1.md",
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=False,
    )
    manifest_path = sources_dir / "realized_vol_proxy" / "manifest.json"
    manifest_first = json.loads(manifest_path.read_text(encoding="utf-8"))
    current_hash = common.sha256_file(yahoo_csv)
    assert manifest_first["parameters"]["source_ohlcv_sha256"] == current_hash
    assert first["counts"]["proxy_rows"] == 30
    proxy_csv_first = (sources_dir / "realized_vol_proxy" / "realized_vol_proxy.csv").read_bytes()

    stable = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "report2.md",
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=False,
    )
    assert stable["report"] == (tmp_path / "report2.md").read_text(encoding="utf-8")
    assert manifest_path.read_bytes() == json.dumps(
        manifest_first, sort_keys=True, indent=2, ensure_ascii=False
    ).encode("utf-8") + b"\n"

    changed = yahoo_frame.copy()
    changed["close"] = changed["close"] * 1.5
    common.write_source_artifacts(
        sources_dir / "yahoo",
        {"ohlcv.csv": changed},
        source="yahoo",
        parameters={"tickers": ["AAPL"]},
    )
    changed_hash = common.sha256_file(yahoo_csv)
    assert changed_hash != current_hash
    second = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "report3.md",
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=False,
    )
    manifest_second = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_second["parameters"]["source_ohlcv_sha256"] == changed_hash
    assert second["counts"]["proxy_rows"] == 30
    assert (sources_dir / "realized_vol_proxy" / "realized_vol_proxy.csv").read_bytes() != proxy_csv_first


def test_gate_offline_without_artifacts_marks_not_checkable(tmp_path: Path) -> None:
    result = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "report.md",
        run_date="2026-12-20",
        sources_dir=tmp_path / "missing",
        live=False,
    )
    verdicts = {entry["element"]: entry["verdict"] for entry in result["verdicts"]}
    assert verdicts["1"] == thesis_feasibility.VERDICT_NOT_CHECKABLE
    assert verdicts["2"] == thesis_feasibility.VERDICT_NOT_CHECKABLE
    assert verdicts["3"] == thesis_feasibility.VERDICT_NOT_CHECKABLE
    assert verdicts["4"] == thesis_feasibility.VERDICT_NOT_CHECKABLE
    assert result["counts"] == {
        "dolt_rows": 0,
        "proxy_rows": 0,
        "sec_rows": 0,
        "yahoo_rows": 0,
    }
    proxy_only = thesis_feasibility.build_verdicts(
        dolt_rows=0,
        proxy_rows=10,
        sec_rows=6,
        yahoo_rows=20,
        dolt_status="unavailable",
    )
    proxy_map = {entry["element"]: entry["verdict"] for entry in proxy_only}
    assert proxy_map["1"] == thesis_feasibility.VERDICT_PROXY_ONLY
    assert proxy_map["2"] == thesis_feasibility.VERDICT_CHECKABLE
    assert proxy_map["3"] == thesis_feasibility.VERDICT_PROXY_ONLY
    assert proxy_map["4"] == thesis_feasibility.VERDICT_PROXY_ONLY


def test_gate_live_fixture_getter_all_sources_no_secret_leak(tmp_path: Path) -> None:
    urls: list[str] = []
    sources_dir = tmp_path / "sources"
    result = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "feasibility_report.md",
        run_date="2026-12-20",
        sources_dir=sources_dir,
        live=True,
        getter=_combined_live_getter(urls),
        env={
            "APCA_API_KEY_ID": DUMMY_KEY,
            "APCA_API_SECRET_KEY": DUMMY_SECRET,
        },
        dotenv_path=None,
        sec_user_agent="test-agent 0.1 (contact: test@example.invalid)",
        ticker="AAPL",
        dolt_dates=["2024-02-01", "2024-02-16"],
        sec_tickers=["AAPL"],
        sec_max_archive_files=3,
        yahoo_start="2024-02-12",
        yahoo_end="2024-02-17",
        sec_min_interval_seconds=0.0,
        alpaca_min_interval_seconds=0.0,
        sleeper=lambda _s: None,
        clock=lambda: 1000.0,
    )
    probes = result["probes"]
    assert probes["dolthub"]["status"] == "ok"
    assert probes["dolthub"]["rows"] == 9
    assert probes["dolthub"].get("artifacts_persisted") is True
    assert probes["sec_edgar"]["status"] == "ok"
    assert probes["sec_edgar"]["rows"] == 6
    assert probes["sec_edgar"]["start_date"] == "2021-01-01"
    assert probes["sec_edgar"]["end_date"] == "2026-11-04"
    assert probes["sec_edgar"]["available_at_column"] is True
    assert probes["cboe_vix"]["status"] == "ok"
    assert probes["yahoo"]["status"] == "ok"
    assert probes["yahoo"]["rows"] == 25
    assert probes["yahoo"]["date_max"].startswith("2024-02-16")
    alpaca = probes["alpaca_indicative"]
    assert alpaca["status"] == "ok"
    assert alpaca["endpoints"]["contracts"]["status"] == "ok"
    assert alpaca["endpoints"]["bars"]["status"] == "ok"
    assert alpaca["endpoints"]["trades"]["status"] in {"ok", "empty"}
    assert alpaca["endpoints"]["snapshots"]["status"] == "ok"
    assert alpaca["comparison"]["status"] == "ok"
    assert alpaca["comparison"]["dolt_mid"] == pytest.approx(3.175)
    assert alpaca["comparison"]["alpaca_last_bar_close"] == pytest.approx(3.17)
    assert alpaca["endpoints"]["trades"]["feed_parameter"] == "omitted"
    assert alpaca.get("artifacts_persisted") is True
    assert (sources_dir / "dolt_options" / "option_chain.csv").is_file()
    assert (sources_dir / "dolt_options" / "manifest.json").is_file()
    assert (sources_dir / "alpaca_indicative" / "manifest.json").is_file()
    for name in ("contracts.csv", "bars.csv", "trades.csv", "snapshots.csv"):
        assert (sources_dir / "alpaca_indicative" / name).is_file(), name
    dolt_manifest = json.loads(
        (sources_dir / "dolt_options" / "manifest.json").read_text(encoding="utf-8")
    )
    assert dolt_manifest["parameters"]["query_limit"] == 10000
    assert dolt_manifest["parameters"]["query_strategy"] == "per_act_symbol_date"
    assert result["counts"]["dolt_rows"] == 9
    assert result["counts"]["proxy_rows"] == 25
    proxy_manifest = json.loads(
        (sources_dir / "realized_vol_proxy" / "manifest.json").read_text(encoding="utf-8")
    )
    assert proxy_manifest["parameters"]["source_ohlcv_sha256"] == common.sha256_file(
        sources_dir / "yahoo" / "ohlcv.csv"
    )
    report = (tmp_path / "feasibility_report.md").read_text(encoding="utf-8")
    assert DUMMY_KEY not in report
    assert DUMMY_SECRET not in report
    assert "Status=ok" in report
    assert "Alpaca Basic/Indicative (getrennt)" in report
    assert "feed=indicative" in report
    assert "kein feed-Parameter" in report
    assert "Artefakte persistiert: dolt_options/option_chain.csv + manifest.json" in report
    assert "Artefakte persistiert: alpaca_indicative/" in report
    assert "| dolt_options |" in report
    assert "| alpaca_indicative |" in report
    assert "available_at_column=true" in report
    assert "DoltHub-Query-Strategie" in report
    for url in urls:
        if "/v1beta1/options/bars" in url or "/v1beta1/options/trades" in url:
            assert "feed=" not in url
    assert "kein feed-Parameter (API lehnt feed ab); Indicative-Feed im Basic-Pfad" in report
    all_text = _all_files_text(sources_dir) + report
    assert DUMMY_KEY not in all_text
    assert DUMMY_SECRET not in all_text


def test_gate_live_reports_missing_alpaca_credentials(tmp_path: Path) -> None:
    result = thesis_feasibility.run_feasibility_gate(
        out_path=tmp_path / "report.md",
        run_date="2026-12-20",
        sources_dir=tmp_path / "sources",
        live=True,
        getter=_combined_live_getter(),
        env={},
        dotenv_path=None,
        sec_user_agent="test-agent 0.1 (contact: test@example.invalid)",
        dolt_dates=["2024-02-16"],
        sec_tickers=["AAPL"],
        sec_max_archive_files=1,
        yahoo_start="2024-02-12",
        yahoo_end="2024-02-17",
        sec_min_interval_seconds=0.0,
        alpaca_min_interval_seconds=0.0,
        sleeper=lambda _s: None,
        clock=lambda: 1000.0,
    )
    alpaca = result["probes"]["alpaca_indicative"]
    assert alpaca["status"] == "missing_credentials"
    assert "APCA_API_KEY_ID" in alpaca["error"]
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Alpaca Basic/Indicative (getrennt): Status=missing_credentials" in report


# --- Config Register --------------------------------------------------------


def test_data_sources_yaml_register_complete_and_secret_free() -> None:
    path = PROJECT_ROOT / "config" / "data_sources.yaml"
    assert path.is_file()
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0"
    period = payload["defaults"]["period"]
    assert common.default_study_period() == (period["start"], period["end"])
    sources = payload["sources"]
    for key in (
        "dolt_options",
        "alpaca_indicative",
        "yahoo",
        "sec_edgar",
        "cboe_vix",
        "optionale_vergleichsquellen",
    ):
        assert key in sources
    dolt = sources["dolt_options"]
    assert dolt["access"]["auth"] == "none"
    assert dolt["provenance"]["license"] == "not_explicitly_documented"
    assert dolt["provenance"]["redistribution"] == "not_allowed"
    assert dolt["normalization"]["source"] == "dolt_options"
    assert dolt["normalization"]["quote_type"] == "eod"
    assert dolt["normalization"]["iv_source"] == "dolt_vol"
    alpaca = sources["alpaca_indicative"]
    assert alpaca["access"]["env_vars"] == ["APCA_API_KEY_ID", "APCA_API_SECRET_KEY"]
    assert alpaca["access"]["feed"] == "indicative"
    assert alpaca["access"]["rate_limit_per_minute"] == 200
    assert alpaca["endpoints"]["bars"]["feed_parameter"] is False
    assert alpaca["endpoints"]["quotes"]["status_verified"] == 404
    assert sources["sec_edgar"]["event_contract"]["event_type"] == "earnings_8k"
    assert sources["sec_edgar"]["event_contract"]["direction"] == 0
    assert sources["sec_edgar"]["event_contract"]["confidence"] == 1.0
    text = path.read_text(encoding="utf-8")
    assert DUMMY_KEY not in text and DUMMY_SECRET not in text
    assert "secret_value" not in text.lower()
