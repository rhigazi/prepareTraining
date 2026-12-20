from __future__ import annotations

import csv
import hashlib
import json
import logging
import sys
import types
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

from vol_pipeline import (
    av_news_fetcher,
    demo_signals,
    news_ab_replay,
    news_validator,
    reporting,
    sec_edgar_events,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT_ROOT / "tests" / "fixtures"
NEWS_FIXTURES = FIXTURES / "news"
AV_FIXTURES = FIXTURES / "av"
SEC_FIXTURES = FIXTURES / "sec"
VALID_NEWS = NEWS_FIXTURES / "valid_news.csv"
MINIMAL_HEADER = ["timestamp", "ticker", "direction"]

SEC_CONFIG = {
    "news": {
        "sec_user_agent": "vol-pipeline-test/0.1 (test)",
        "sec_cache_dir": "artifacts/cache/sec",
        "sec_min_request_interval_seconds": 0.2,
        "alphavantage": {
            "enabled": False,
            "requests_per_minute": 60,
            "requests_per_day": 25,
        },
    }
}
AV_CONFIG = {
    "news": {
        "alphavantage": {
            "enabled": True,
            "requests_per_minute": 60,
            "requests_per_day": 25,
        }
    }
}


@pytest.fixture(autouse=True)
def _reset_rate_state() -> None:
    av_news_fetcher._reset_rate_state()
    sec_edgar_events._reset_pacing()


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path


def _valid_row(**overrides: str) -> list[str]:
    values = {
        "timestamp": "2026-07-30T13:30:00Z",
        "ticker": "AAPL",
        "direction": "1",
    }
    values.update(overrides)
    return [values[column] for column in MINIMAL_HEADER]


def _single_row_csv(path: Path, **overrides: str) -> Path:
    return _write_csv(
        path,
        MINIMAL_HEADER,
        [_valid_row(**overrides)],
    )


# --- T36.07 News-Validator: Exits 0/10/11/12/13 -----------------------------


def test_validator_valid_exit0() -> None:
    report = news_validator.validate_news_csv(VALID_NEWS)

    assert report.exit_code == 0
    assert report.errors == []
    assert report.row_count == 3
    assert report.duplicate_count == 0
    assert report.dropped_duplicates == 0
    assert report.news_frame is not None
    assert len(report.news_frame) == 3
    assert report.news_frame["direction"].tolist() == [1, 0, -1]
    assert report.news_frame["ticker"].tolist() == ["AAPL", "MSFT", "NVDA"]
    assert report.summary["row_count"] == 3


def test_validator_missing_file_exit10(tmp_path: Path) -> None:
    report = news_validator.validate_news_csv(tmp_path / "does_not_exist.csv")

    assert report.exit_code == 10
    assert report.errors
    assert report.news_frame is None


@pytest.mark.parametrize("missing_column", MINIMAL_HEADER)
def test_validator_missing_required_column_exit10(
    tmp_path: Path, missing_column: str
) -> None:
    header = [column for column in MINIMAL_HEADER if column != missing_column]
    rows = [["1", "2026-07-30T13:30:00Z", "AAPL"]]
    path = _write_csv(tmp_path / f"missing_{missing_column}.csv", header, rows)

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 10
    assert any(missing_column in message for message in report.errors)


def test_validator_empty_file_exit11(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


def test_validator_header_only_exit11(tmp_path: Path) -> None:
    path = _write_csv(tmp_path / "header_only.csv", MINIMAL_HEADER, [])

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


@pytest.mark.parametrize("direction", ["0.5", "1.0", '"0.5"', "true", ""])
def test_validator_invalid_direction_float_exit11(
    tmp_path: Path, direction: str
) -> None:
    path = _single_row_csv(tmp_path / "bad_direction.csv", direction=direction)

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


@pytest.mark.parametrize("direction", ["2", "-2"])
def test_validator_direction_out_of_range_exit11(
    tmp_path: Path, direction: str
) -> None:
    path = _single_row_csv(tmp_path / "direction_range.csv", direction=direction)

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


def test_validator_naive_timestamp_exit11(tmp_path: Path) -> None:
    path = _single_row_csv(
        tmp_path / "naive_timestamp.csv", timestamp="2026-07-30 13:30:00"
    )

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


def test_validator_naive_wrapper_not_supported() -> None:
    with pytest.raises(SystemExit) as exc:
        news_validator.main(["--news", str(VALID_NEWS), "--allow-naive-utc"])

    assert exc.value.code == 2


@pytest.mark.parametrize("sentiment", ["1.5", "-1.5", "not-a-number"])
def test_validator_sentiment_range_exit11(tmp_path: Path, sentiment: str) -> None:
    path = _write_csv(
        tmp_path / "sentiment.csv",
        MINIMAL_HEADER + ["sentiment"],
        [_valid_row() + [sentiment]],
    )

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


@pytest.mark.parametrize("confidence", ["1.5", "-0.1", "nope"])
def test_validator_confidence_range_exit11(tmp_path: Path, confidence: str) -> None:
    path = _write_csv(
        tmp_path / "confidence.csv",
        MINIMAL_HEADER + ["confidence"],
        [_valid_row() + [confidence]],
    )

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 11
    assert report.errors


def test_validator_duplicate_ticker_timestamp_exit12(tmp_path: Path) -> None:
    path = _write_csv(
        tmp_path / "duplicate.csv",
        MINIMAL_HEADER,
        [
            ["2026-07-30T13:30:00Z", "AAPL", "1"],
            ["2026-07-30T15:30:00+02:00", "AAPL", "1"],
        ],
    )

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 12
    assert report.duplicate_count == 1
    assert report.errors


def test_validator_allow_duplicates_ok(tmp_path: Path) -> None:
    path = _write_csv(
        tmp_path / "duplicate_ok.csv",
        MINIMAL_HEADER + ["headline"],
        [
            ["2026-07-30T13:30:00Z", "AAPL", "1", "first"],
            ["2026-07-30T15:30:00+02:00", "AAPL", "-1", "second"],
        ],
    )

    report = news_validator.validate_news_csv(path, allow_duplicates=True)

    assert report.exit_code == 0
    assert report.row_count == 2
    assert report.duplicate_count == 1
    assert report.dropped_duplicates == 1
    assert report.news_frame is not None
    assert len(report.news_frame) == 1
    assert report.news_frame["direction"].tolist() == [1]
    assert report.news_frame["headline"].tolist() == ["first"]


def test_validator_available_at_after_timestamp_exit13(tmp_path: Path) -> None:
    path = _write_csv(
        tmp_path / "lookahead.csv",
        MINIMAL_HEADER + ["available_at"],
        [_valid_row() + ["2026-07-30T13:35:00Z"]],
    )

    report = news_validator.validate_news_csv(path)

    assert report.exit_code == 13
    assert report.errors


def test_validator_news_after_last_signal_exit13(tmp_path: Path) -> None:
    news_path = _single_row_csv(
        tmp_path / "news_after_signal.csv",
        timestamp="2026-07-30T14:00:00Z",
    )
    signals_path = _write_csv(
        tmp_path / "signals.csv",
        ["timestamp", "ticker", "signal"],
        [["2026-07-30T13:00:00Z", "AAPL", "1"]],
    )

    by_file = news_validator.validate_news_csv(news_path, signals_path=signals_path)
    by_ts = news_validator.validate_news_csv(
        news_path,
        last_signal_ts=pd.Timestamp("2026-07-30T13:00:00Z"),
    )

    assert by_file.exit_code == 13
    assert by_file.errors
    assert by_ts.exit_code == 13
    assert by_ts.errors


def test_validator_no_match_ok_if_overlap_exists() -> None:
    report = news_validator.validate_news_csv(
        VALID_NEWS,
        last_signal_ts=pd.Timestamp("2026-07-30T15:00:00Z"),
    )

    assert report.exit_code == 0


def test_validator_cli_exit_codes_0_10_11_12_13(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty_path = tmp_path / "cli_empty.csv"
    empty_path.write_text("", encoding="utf-8")
    duplicate_path = _write_csv(
        tmp_path / "cli_duplicate.csv",
        MINIMAL_HEADER,
        [
            ["2026-07-30T13:30:00Z", "AAPL", "1"],
            ["2026-07-30T13:30:00Z", "AAPL", "1"],
        ],
    )
    lookahead_path = _write_csv(
        tmp_path / "cli_lookahead.csv",
        MINIMAL_HEADER + ["available_at"],
        [_valid_row() + ["2026-07-30T14:00:00Z"]],
    )

    assert news_validator.main(["--news", str(VALID_NEWS), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["exit_code"] == 0
    assert payload["summary"]["row_count"] == 3

    assert (
        news_validator.main(["--news", str(tmp_path / "missing.csv")]) == 10
    )
    assert news_validator.main(["--news", str(empty_path)]) == 11
    assert news_validator.main(["--news", str(duplicate_path)]) == 12
    assert news_validator.main(["--news", str(lookahead_path)]) == 13


# --- T36.08 SEC/AV: Exit 21, Key-Fallback, Secret-Hygiene -------------------


def _fixture_json_bytes(path: Path) -> bytes:
    return path.read_bytes()


def _fake_clock() -> tuple[list[float], object, object]:
    sleeps: list[float] = []
    state = {"now": 1000.0}

    def clock() -> float:
        return state["now"]

    def sleeper(seconds: float) -> None:
        sleeps.append(seconds)
        state["now"] += seconds

    return sleeps, clock, sleeper


def test_resolve_alphavantage_key_env_priority() -> None:
    assert (
        av_news_fetcher.resolve_alphavantage_key(
            env={
                "ALPHA_VANTAGE_API_KEY": "first",
                "ALPHAVANTAGE_API_KEY": "second",
            },
            colab_getter=lambda key: "colab",
        )
        == "first"
    )
    assert (
        av_news_fetcher.resolve_alphavantage_key(
            env={
                "ALPHA_VANTAGE_API_KEY": "  ",
                "ALPHAVANTAGE_API_KEY": " second ",
            },
            colab_getter=lambda key: "colab",
        )
        == "second"
    )
    assert (
        av_news_fetcher.resolve_alphavantage_key(
            env={}, colab_getter=lambda key: "colab-key"
        )
        == "colab-key"
    )


def test_resolve_alphavantage_key_colab_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_colab = types.ModuleType("google.colab")

    class _Userdata:
        @staticmethod
        def get(key: str) -> str | None:
            if key == "ALPHA_VANTAGE_API_KEY":
                return "colab-key-123"
            return None

    fake_colab.userdata = _Userdata()
    monkeypatch.setitem(sys.modules, "google.colab", fake_colab)
    monkeypatch.delitem(sys.modules, "google", raising=False)

    assert av_news_fetcher.resolve_alphavantage_key(env={}) == "colab-key-123"


def test_resolve_alphavantage_key_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    monkeypatch.delitem(sys.modules, "google", raising=False)

    assert av_news_fetcher.resolve_alphavantage_key(env={}) is None
    assert (
        av_news_fetcher.resolve_alphavantage_key(
            env={"ALPHA_VANTAGE_API_KEY": "", "ALPHAVANTAGE_API_KEY": " "}
        )
        is None
    )


def test_av_premium_information_exit21() -> None:
    payload = _fixture_json_bytes(AV_FIXTURES / "premium_information.json")
    secret = "AVSECRET-PREMIUM-123"

    with pytest.raises(av_news_fetcher.AVUnavailableError) as exc:
        av_news_fetcher.fetch_news_sentiment(
            "AAPL", secret, http_get=lambda url: payload
        )

    assert exc.value.exit_code == 21
    assert secret not in str(exc.value)
    assert secret not in exc.value.public_message


@pytest.mark.parametrize(
    "fixture_name", ["premium_note.json", "rate_limit.json"]
)
def test_av_premium_note_rate_limit_exit21(
    fixture_name: str, tmp_path: Path
) -> None:
    payload = _fixture_json_bytes(AV_FIXTURES / fixture_name)
    secret = "AVSECRET-LIMIT-456"
    out_csv = tmp_path / f"{fixture_name}.csv"

    rc = av_news_fetcher.run_av_fetch(
        AV_CONFIG,
        ["AAPL"],
        out_csv,
        env={"ALPHA_VANTAGE_API_KEY": secret},
        http_get=lambda url: payload,
    )

    assert rc == 21


def test_av_error_message_exit21() -> None:
    payload = _fixture_json_bytes(AV_FIXTURES / "error_message.json")
    secret = "AVSECRET-ERROR-789"

    with pytest.raises(av_news_fetcher.AVUnavailableError) as exc:
        av_news_fetcher.fetch_news_sentiment(
            "AAPL", secret, http_get=lambda url: payload
        )

    assert exc.value.exit_code == 21
    assert secret not in str(exc.value)


def test_av_missing_key_exit1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_csv = tmp_path / "av_news.csv"

    rc = av_news_fetcher.run_av_fetch(
        AV_CONFIG,
        ["AAPL"],
        out_csv,
        env={},
        colab_getter=lambda key: None,
    )

    assert rc == 1
    assert not out_csv.exists()
    captured = capsys.readouterr()
    assert "Exit 1" in captured.err or "key" in captured.err.lower()


@pytest.mark.parametrize(
    "ticker", ["AAPL,MSFT", "AAPL;MSFT", "AAPL MSFT", "", "   ", "AAPL, MSFT"]
)
def test_av_single_ticker_only_rejects_comma_or_batch(ticker: str) -> None:
    with pytest.raises(ValueError):
        av_news_fetcher.assert_single_ticker(ticker)


def test_av_no_bulk_batching_each_call_single_ticker(tmp_path: Path) -> None:
    payload = _fixture_json_bytes(AV_FIXTURES / "ok_news_sentiment.json")
    urls: list[str] = []

    def http_get(url: str) -> bytes:
        urls.append(url)
        return payload

    out_csv = tmp_path / "av_news.csv"
    sleeps, clock, sleeper = _fake_clock()
    rc = av_news_fetcher.run_av_fetch(
        AV_CONFIG,
        ["AAPL", "MSFT"],
        out_csv,
        env={"ALPHA_VANTAGE_API_KEY": "AVSECRET-BATCH-000"},
        http_get=http_get,
        sleeper=sleeper,
        clock=clock,
    )

    assert rc == 0
    assert len(urls) == 2
    requested: set[str] = set()
    for url in urls:
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        assert query["function"] == ["NEWS_SENTIMENT"]
        ticker_value = query["tickers"][0]
        assert "," not in ticker_value
        assert ";" not in ticker_value
        assert len(ticker_value.split()) == 1
        requested.add(ticker_value)
    assert requested == {"AAPL", "MSFT"}

    frame = pd.read_csv(out_csv, dtype=str, keep_default_na=False)
    assert set(frame["ticker"]) == {"AAPL", "MSFT"}
    assert len(frame) == 3


def test_av_secret_never_in_logs_errors_csv(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "AVSECRET-LEAK-CHECK-999"
    error_payload = _fixture_json_bytes(AV_FIXTURES / "error_message.json")
    ok_payload = _fixture_json_bytes(AV_FIXTURES / "ok_news_sentiment.json")
    sleeps, clock, sleeper = _fake_clock()

    with caplog.at_level(logging.DEBUG):
        rc = av_news_fetcher.run_av_fetch(
            AV_CONFIG,
            ["AAPL"],
            tmp_path / "error.csv",
            env={"ALPHA_VANTAGE_API_KEY": secret},
            http_get=lambda url: error_payload,
            sleeper=sleeper,
            clock=clock,
        )
    assert rc == 21
    captured = capsys.readouterr()
    assert secret not in caplog.text
    assert secret not in captured.out
    assert secret not in captured.err

    with pytest.raises(av_news_fetcher.AVUnavailableError) as exc:
        av_news_fetcher.fetch_news_sentiment(
            "AAPL",
            secret,
            http_get=lambda url: (_ for _ in ()).throw(
                OSError(f"network failed for apikey={secret} {secret}")
            ),
            sleeper=sleeper,
            clock=clock,
        )
    assert secret not in str(exc.value)
    assert secret not in exc.value.public_message
    assert f"apikey={secret}" not in str(exc.value)

    ok_csv = tmp_path / "ok.csv"
    with caplog.at_level(logging.DEBUG):
        rc_ok = av_news_fetcher.run_av_fetch(
            AV_CONFIG,
            ["AAPL"],
            ok_csv,
            env={"ALPHA_VANTAGE_API_KEY": secret},
            http_get=lambda url: ok_payload,
            sleeper=sleeper,
            clock=clock,
        )
    assert rc_ok == 0
    captured = capsys.readouterr()
    csv_text = ok_csv.read_text(encoding="utf-8")
    assert secret not in caplog.text
    assert secret not in captured.out
    assert secret not in captured.err
    assert secret not in csv_text
    assert "apikey" not in csv_text


def test_av_sanitize_secret_removes_apikey() -> None:
    secret = "AVSECRET-SANITIZE-111"
    text = f"GET https://www.alphavantage.co/query?function=NEWS&apikey={secret}&x=1 failed: {secret}"

    sanitized = av_news_fetcher.sanitize_secret(text, secret)

    assert secret not in sanitized
    assert "apikey=***" in sanitized
    assert "&x=1" in sanitized
    assert av_news_fetcher.sanitize_secret("plain text", None) == "plain text"


def test_av_network_error_exit21_mocked(tmp_path: Path) -> None:
    secret = "AVSECRET-NET-222"

    def failing_http_get(url: str) -> bytes:
        raise OSError("connection refused")

    sleeps, clock, sleeper = _fake_clock()
    with pytest.raises(av_news_fetcher.AVUnavailableError) as exc:
        av_news_fetcher.fetch_news_sentiment(
            "AAPL",
            secret,
            http_get=failing_http_get,
            sleeper=sleeper,
            clock=clock,
        )
    assert exc.value.exit_code == 21

    rc = av_news_fetcher.run_av_fetch(
        AV_CONFIG,
        ["AAPL"],
        tmp_path / "net.csv",
        env={"ALPHA_VANTAGE_API_KEY": secret},
        http_get=failing_http_get,
        sleeper=sleeper,
        clock=clock,
    )
    assert rc == 21


def test_av_no_real_network_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []

    def guard(*args: object, **kwargs: object) -> object:
        calls.append(args)
        raise AssertionError("echtes Netz verboten")

    monkeypatch.setattr(urllib.request, "urlopen", guard)

    rc = av_news_fetcher.run_av_fetch(
        AV_CONFIG,
        ["AAPL"],
        tmp_path / "guard.csv",
        env={"ALPHA_VANTAGE_API_KEY": "AVSECRET-GUARD-333"},
    )

    assert rc == 21
    assert calls


def test_sec_parse_company_tickers_cik_zfill() -> None:
    payload = json.loads(
        (SEC_FIXTURES / "company_tickers.json").read_text(encoding="utf-8")
    )

    mapping = sec_edgar_events.parse_company_tickers(payload)

    assert mapping == {"AAPL": "0000320193", "MSFT": "0000789019"}
    assert list(mapping) == sorted(mapping)


def test_sec_parse_submissions_filters_8k_202() -> None:
    payload = json.loads(
        (SEC_FIXTURES / "submissions_CIK0000320193.json").read_text(
            encoding="utf-8"
        )
    )

    events = sec_edgar_events.parse_submissions(payload, "AAPL")

    assert [event["timestamp"] for event in events] == [
        "2026-07-26T12:00:00Z",
        "2026-07-30T20:30:28Z",
    ]
    for event in events:
        assert event == {
            "timestamp": event["timestamp"],
            "ticker": "AAPL",
            "direction": 0,
            "sentiment": "",
            "event_type": "earnings_8k",
            "confidence": 1.0,
            "headline": "8-K Item 2.02",
        }


def test_sec_events_csv_contract_and_sorted_utc(tmp_path: Path) -> None:
    payload = json.loads(
        (SEC_FIXTURES / "submissions_CIK0000320193.json").read_text(
            encoding="utf-8"
        )
    )
    events = sec_edgar_events.parse_submissions(payload, "AAPL")

    frame = sec_edgar_events.build_events_dataframe(events)
    out_csv = tmp_path / "sec_events.csv"
    sec_edgar_events.write_news_csv(frame, out_csv)

    lines = out_csv.read_text(encoding="utf-8").splitlines()
    assert lines[0] == (
        "timestamp,ticker,direction,sentiment,event_type,confidence,headline"
    )
    with out_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["timestamp"] for row in rows] == [
        "2026-07-26T12:00:00Z",
        "2026-07-30T20:30:28Z",
    ]
    for row in rows:
        assert row["ticker"] == "AAPL"
        assert row["direction"] == "0"
        assert row["sentiment"] == ""
        assert row["event_type"] == "earnings_8k"
        assert float(row["confidence"]) == pytest.approx(1.0)
        assert row["headline"] == "8-K Item 2.02"
    assert news_validator.validate_news_csv(out_csv).exit_code == 0


def test_sec_user_agent_from_env_or_config() -> None:
    config = {"news": {"sec_user_agent": "config-agent"}}

    assert (
        sec_edgar_events.resolve_sec_user_agent(
            config,
            {"SEC_EDGAR_USER_AGENT": "env-primary", "SEC_USER_AGENT": "env-secondary"},
        )
        == "env-primary"
    )
    assert (
        sec_edgar_events.resolve_sec_user_agent(
            config,
            {"SEC_EDGAR_USER_AGENT": "  ", "SEC_USER_AGENT": " env-secondary "},
        )
        == "env-secondary"
    )
    assert sec_edgar_events.resolve_sec_user_agent(config, {}) == "config-agent"

    with pytest.raises(ValueError):
        sec_edgar_events.resolve_sec_user_agent(
            {"news": {"sec_user_agent": ""}}, {}
        )
    with pytest.raises(ValueError):
        sec_edgar_events.resolve_sec_user_agent(None, {})


def test_sec_cache_read_write_only_in_cache_dir(tmp_path: Path) -> None:
    company = (SEC_FIXTURES / "company_tickers.json").read_bytes()
    submissions = {
        "0000320193": (
            SEC_FIXTURES / "submissions_CIK0000320193.json"
        ).read_bytes(),
        "0000789019": (
            SEC_FIXTURES / "submissions_CIK0000789019.json"
        ).read_bytes(),
    }
    calls: list[tuple[str, dict[str, str]]] = []

    def getter(url: str, headers: dict[str, str]) -> bytes:
        calls.append((url, headers))
        if url.endswith("company_tickers.json"):
            return company
        for cik, payload in submissions.items():
            if f"CIK{cik}.json" in url:
                return payload
        raise KeyError(url)

    data_root = tmp_path / "data_root"
    cache_root = tmp_path / "cache_sec"
    out_csv = tmp_path / "sec_news.csv"
    sleeps, clock, sleeper = _fake_clock()

    rc = sec_edgar_events.run_sec_import(
        SEC_CONFIG,
        ["AAPL", "MSFT"],
        out_csv,
        data_root=data_root,
        getter=getter,
        cache_root=cache_root,
        sleeper=sleeper,
        clock=clock,
    )

    assert rc == 0
    assert len(calls) == 3
    assert out_csv.is_file()
    cache_files = sorted(
        path.relative_to(cache_root).as_posix()
        for path in cache_root.rglob("*")
        if path.is_file()
    )
    assert cache_files == [
        "company_tickers.json",
        "submissions_CIK0000320193.json",
        "submissions_CIK0000789019.json",
    ]
    allowed = {out_csv.resolve()} | {
        path.resolve() for path in cache_root.rglob("*") if path.is_file()
    }
    written = {path.resolve() for path in tmp_path.rglob("*") if path.is_file()}
    assert written <= allowed
    for url, headers in calls:
        assert headers["User-Agent"] == "vol-pipeline-test/0.1 (test)"
        assert headers["Accept-Encoding"] == "gzip, deflate"

    rc_again = sec_edgar_events.run_sec_import(
        SEC_CONFIG,
        ["AAPL", "MSFT"],
        tmp_path / "sec_news_again.csv",
        data_root=data_root,
        getter=getter,
        cache_root=cache_root,
        sleeper=sleeper,
        clock=clock,
    )
    assert rc_again == 0
    assert len(calls) == 3


def test_sec_rate_pacing_injected_sleeper(tmp_path: Path) -> None:
    sleeps, clock, sleeper = _fake_clock()
    seen_headers: list[dict[str, str]] = []

    def getter(url: str, headers: dict[str, str]) -> bytes:
        seen_headers.append(headers)
        return b'{"ok": true}'

    cache_a = tmp_path / "cache" / "a.json"
    cache_b = tmp_path / "cache" / "b.json"

    first = sec_edgar_events.fetch_json_cached(
        "https://example.test/a",
        cache_a,
        user_agent="ua-test",
        min_interval_seconds=0.2,
        getter=getter,
        sleeper=sleeper,
        clock=clock,
    )
    second = sec_edgar_events.fetch_json_cached(
        "https://example.test/b",
        cache_b,
        user_agent="ua-test",
        min_interval_seconds=0.2,
        getter=getter,
        sleeper=sleeper,
        clock=clock,
    )
    cached = sec_edgar_events.fetch_json_cached(
        "https://example.test/a",
        cache_a,
        user_agent="ua-test",
        min_interval_seconds=0.2,
        getter=lambda url, headers: (_ for _ in ()).throw(
            AssertionError("cache hit darf nicht fetchen")
        ),
        sleeper=sleeper,
        clock=clock,
    )

    assert first == {"ok": True}
    assert second == {"ok": True}
    assert cached == {"ok": True}
    assert len(sleeps) == 1
    assert sleeps[0] == pytest.approx(0.2)
    assert seen_headers[0] == {
        "User-Agent": "ua-test",
        "Accept-Encoding": "gzip, deflate",
    }
    assert len(seen_headers) == 2


def test_sec_import_no_real_network_mocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []

    def guard(*args: object, **kwargs: object) -> object:
        calls.append(args)
        raise AssertionError("echtes Netz verboten")

    monkeypatch.setattr(urllib.request, "urlopen", guard)

    sleeps, clock, sleeper = _fake_clock()
    out_getter = tmp_path / "with_getter.csv"
    rc_getter = sec_edgar_events.run_sec_import(
        SEC_CONFIG,
        ["AAPL"],
        out_getter,
        data_root=tmp_path / "data_getter",
        cache_root=tmp_path / "cache_getter",
        fixture_dir=SEC_FIXTURES,
        sleeper=sleeper,
        clock=clock,
    )
    assert rc_getter == 0
    assert not calls

    out_fixture = tmp_path / "with_fixture.csv"
    rc_fixture = sec_edgar_events.run_sec_import(
        SEC_CONFIG,
        ["AAPL", "MSFT"],
        out_fixture,
        data_root=tmp_path / "data_fixture",
        cache_root=tmp_path / "cache_fixture",
        fixture_dir=SEC_FIXTURES,
        sleeper=sleeper,
        clock=clock,
    )
    assert rc_fixture == 0
    assert not calls
    frame = pd.read_csv(out_fixture, dtype=str, keep_default_na=False)
    assert set(frame["ticker"]) == {"AAPL"}
    assert len(frame) == 2
    assert news_validator.validate_news_csv(out_fixture).exit_code == 0


# --- T36.09 Hybrid-Replay ---------------------------------------------------

REPLAY_CONFIG_PATH = PROJECT_ROOT / "config" / "orchestrator_config.yaml"
CONTRACT_PATH = PROJECT_ROOT / "config" / "scenario_contract.json"
REPLAY_CONFIG = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def _replay_config() -> dict:
    import yaml

    return yaml.safe_load(REPLAY_CONFIG_PATH.read_text(encoding="utf-8"))


def _signals_csv(
    tmp_path: Path, name: str, rows: list[list[str]], header: list[str] | None = None
) -> Path:
    return _write_csv(
        tmp_path / name,
        header or ["timestamp", "ticker", "signal"],
        rows,
    )


def _enriched(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    return frame


def test_signals_filter_signal_zero_stats(tmp_path: Path) -> None:
    path = _signals_csv(
        tmp_path,
        "signals.csv",
        [
            ["2026-07-30T13:00:00Z", "AAPL", "1"],
            ["2026-07-30T13:30:00Z", "AAPL", "0"],
            ["2026-07-30T14:00:00Z", "AAPL", "-1"],
            ["2026-07-30T14:30:00Z", "MSFT", "1"],
        ],
    )

    frame, stats = news_ab_replay.load_signals(path)

    assert stats == {
        "rows_before": 4,
        "rows_after": 3,
        "filtered_zero": 1,
        "filtered_confidence": 0,
    }
    assert frame["signal"].tolist() == [1, -1, 1]
    assert list(frame.columns[:3]) == ["timestamp", "ticker", "signal"]
    assert frame["split"].tolist() == ["all", "all", "all"]
    assert frame["timestamp"].dt.tz is not None


def test_signals_min_confidence_filters_and_stats(tmp_path: Path) -> None:
    path = _signals_csv(
        tmp_path,
        "signals_conf.csv",
        [
            ["2026-07-30T13:00:00Z", "AAPL", "1", "0.9"],
            ["2026-07-30T13:30:00Z", "AAPL", "0", "0.8"],
            ["2026-07-30T14:00:00Z", "AAPL", "-1", "0.2"],
            ["2026-07-30T14:30:00Z", "MSFT", "1", "0.5"],
        ],
        header=["timestamp", "ticker", "signal", "confidence"],
    )

    frame, stats = news_ab_replay.load_signals(path, min_confidence=0.5)

    assert stats == {
        "rows_before": 4,
        "rows_after": 2,
        "filtered_zero": 1,
        "filtered_confidence": 1,
    }
    assert frame["ticker"].tolist() == ["AAPL", "MSFT"]
    assert frame["confidence"].tolist() == pytest.approx([0.9, 0.5])

    no_conf = _signals_csv(
        tmp_path,
        "signals_no_conf.csv",
        [["2026-07-30T13:00:00Z", "AAPL", "1"]],
    )
    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.load_signals(no_conf, min_confidence=0.5)
    assert exc.value.exit_code == 1


@pytest.mark.parametrize("value", ["0.5", "1.0", "2", "", "true"])
def test_signals_invalid_direction_exit11(tmp_path: Path, value: str) -> None:
    path = _signals_csv(
        tmp_path,
        "bad_signal.csv",
        [["2026-07-30T13:00:00Z", "AAPL", value]],
    )
    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.load_signals(path)
    assert exc.value.exit_code == 11


def test_signals_duplicate_exit12(tmp_path: Path) -> None:
    path = _signals_csv(
        tmp_path,
        "duplicate_signals.csv",
        [
            ["2026-07-30T13:00:00Z", "AAPL", "1"],
            ["2026-07-30T15:00:00+02:00", "AAPL", "-1"],
        ],
    )
    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.load_signals(path)
    assert exc.value.exit_code == 12


def test_signals_missing_columns_exit10(tmp_path: Path) -> None:
    missing = _signals_csv(
        tmp_path,
        "missing_signal.csv",
        [["2026-07-30T13:00:00Z", "AAPL"]],
        header=["timestamp", "ticker"],
    )
    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.load_signals(missing)
    assert exc.value.exit_code == 10

    with pytest.raises(news_ab_replay.ReplayError) as exc_file:
        news_ab_replay.load_signals(tmp_path / "missing.csv")
    assert exc_file.value.exit_code == 10


def test_missing_metric_columns_stay_nan_no_win_derivation(tmp_path: Path) -> None:
    path = _signals_csv(
        tmp_path,
        "minimal_signals.csv",
        [
            ["2026-07-30T14:00:00Z", "AAPL", "1"],
            ["2026-07-30T14:10:00Z", "AAPL", "-1"],
        ],
    )
    summary, _ = news_ab_replay.replay(
        path, None, config=_replay_config(), by_ticker=False
    )

    assert "win_rate" in summary.columns
    assert "slippage_usd" in summary.columns
    assert summary["win_rate"].isna().all()
    assert summary["net_pnl_usd"].isna().all()
    assert summary["fees_usd"].isna().all()
    assert summary["gross_pnl_usd"].isna().all()
    assert summary["slippage_usd"].isna().all()
    assert summary["fee_to_gross_ratio"].isna().all()
    assert summary["max_dd_pct"].isna().all()
    assert summary["ko_rate"].isna().all()
    assert summary["signal_count"].sum() > 0


def test_merge_asof_backward_240_boundary() -> None:
    signals = _enriched(
        [
            {"timestamp": "2026-07-30T14:00:00Z", "ticker": "AAPL", "signal": 1},
            {"timestamp": "2026-07-30T14:01:00Z", "ticker": "MSFT", "signal": 1},
            {"timestamp": "2026-07-30T15:00:00Z", "ticker": "NVDA", "signal": 1},
            {"timestamp": "2026-07-30T15:30:00Z", "ticker": "GOOG", "signal": 1},
        ]
    )
    news = _enriched(
        [
            {
                "timestamp": "2026-07-30T10:00:00Z",
                "ticker": "AAPL",
                "direction": 1,
                "source": "manual_csv",
            },
            {
                "timestamp": "2026-07-30T10:00:00Z",
                "ticker": "MSFT",
                "direction": 1,
                "source": "manual_csv",
            },
            {
                "timestamp": "2026-07-30T15:00:00Z",
                "ticker": "NVDA",
                "direction": -1,
                "source": "sec_earnings",
            },
            {
                "timestamp": "2026-07-30T16:00:00Z",
                "ticker": "GOOG",
                "direction": 1,
                "source": "manual_csv",
            },
        ]
    )

    enriched = news_ab_replay.enrich_signals(
        signals, news, max_lookback_minutes=240, direction="backward"
    )

    by_ticker = enriched.set_index("ticker")
    assert by_ticker.loc["AAPL", "context_source"] == "manual_csv"
    assert by_ticker.loc["AAPL", "news_timestamp"] == pd.Timestamp(
        "2026-07-30T10:00:00Z"
    )
    assert by_ticker.loc["MSFT", "context_source"] == "session_proxy"
    assert pd.isna(by_ticker.loc["MSFT", "news_timestamp"])
    assert by_ticker.loc["NVDA", "context_source"] == "sec_earnings"
    assert by_ticker.loc["NVDA", "context_direction"] == -1
    assert by_ticker.loc["GOOG", "context_source"] == "session_proxy"
    assert pd.isna(by_ticker.loc["GOOG", "news_timestamp"])

    with pytest.raises(ValueError):
        news_ab_replay.enrich_signals(signals, news, direction="forward")


def test_news_takes_precedence_over_proxy() -> None:
    signals = _enriched(
        [{"timestamp": "2026-07-30T14:00:00Z", "ticker": "AAPL", "signal": 1}]
    )
    news = _enriched(
        [
            {
                "timestamp": "2026-07-30T13:55:00Z",
                "ticker": "AAPL",
                "direction": -1,
                "source": "manual_csv",
            }
        ]
    )

    enriched = news_ab_replay.enrich_signals(signals, news)

    row = enriched.iloc[0]
    assert row["context_source"] == "manual_csv"
    assert row["context_direction"] == -1
    assert row["news_timestamp"] == pd.Timestamp("2026-07-30T13:55:00Z")


def test_news_direction_zero_still_counts_as_news_source() -> None:
    signals = _enriched(
        [{"timestamp": "2026-07-30T14:00:00Z", "ticker": "AAPL", "signal": 1}]
    )
    news = _enriched(
        [
            {
                "timestamp": "2026-07-30T13:50:00Z",
                "ticker": "AAPL",
                "direction": 0,
                "source": "sec_earnings",
            }
        ]
    )

    enriched = news_ab_replay.enrich_signals(signals, news)

    row = enriched.iloc[0]
    assert row["context_source"] == "sec_earnings"
    assert row["context_direction"] == 0
    cohort = news_ab_replay.cohort_label(row["signal"], row["context_direction"])
    assert cohort == "out_of_or_against_context"


def test_proxy_session_weekday_in_window() -> None:
    timestamps = pd.Series(
        pd.to_datetime(
            [
                "2026-07-30T13:30:00Z",
                "2026-07-30T14:00:00Z",
                "2026-07-30T19:59:00Z",
            ],
            utc=True,
        )
    )
    signals = pd.Series([1, -1, 1])
    result = news_ab_replay.session_proxy_direction(timestamps, signals)
    assert result.tolist() == [1, -1, 1]


def test_proxy_session_outside_window_zero() -> None:
    timestamps = pd.Series(
        pd.to_datetime(
            [
                "2026-07-30T13:29:00Z",
                "2026-07-30T20:00:00Z",
            ],
            utc=True,
        )
    )
    signals = pd.Series([1, -1])
    result = news_ab_replay.session_proxy_direction(timestamps, signals)
    assert result.tolist() == [0, 0]


def test_proxy_session_dst_summer_winter() -> None:
    timestamps = pd.Series(
        pd.to_datetime(
            [
                "2026-07-30T13:30:00Z",
                "2026-01-15T14:30:00Z",
                "2026-01-15T13:30:00Z",
            ],
            utc=True,
        )
    )
    signals = pd.Series([1, 1, 1])
    result = news_ab_replay.session_proxy_direction(timestamps, signals)
    assert result.tolist() == [1, 1, 0]


def test_proxy_weekend_zero() -> None:
    timestamps = pd.Series(
        pd.to_datetime(["2026-08-01T14:00:00Z"], utc=True)
    )
    signals = pd.Series([1])
    result = news_ab_replay.session_proxy_direction(timestamps, signals)
    assert result.tolist() == [0]


def test_cohorts_separated_by_source_and_split(tmp_path: Path) -> None:
    signals_path = _signals_csv(
        tmp_path,
        "signals_cohort.csv",
        [
            ["2026-07-30T14:00:00Z", "AAPL", "1", "train"],
            ["2026-07-30T14:00:00Z", "MSFT", "1", "train"],
            ["2026-07-31T15:00:00Z", "AAPL", "-1", "test"],
        ],
        header=["timestamp", "ticker", "signal", "split"],
    )
    news_path = _write_csv(
        tmp_path / "news_cohort.csv",
        ["timestamp", "ticker", "direction", "source"],
        [
            ["2026-07-30T13:50:00Z", "AAPL", "0", "sec_earnings"],
            ["2026-07-30T13:50:00Z", "MSFT", "1", "manual_csv"],
        ],
    )

    summary, metadata = news_ab_replay.replay(
        signals_path, news_path, config=_replay_config(), by_ticker=False
    )

    def row_for(split: str, cohort: str, source: str) -> pd.Series:
        selected = summary[
            (summary["split"] == split)
            & (summary["cohort"] == cohort)
            & (summary["context_source"] == source)
        ]
        assert len(selected) == 1
        return selected.iloc[0]

    assert row_for("train", "raw_additive_signal", "all")["signal_count"] == 2
    assert row_for("train", "in_context_aligned", "manual_csv")["signal_count"] == 1
    assert (
        row_for("train", "out_of_or_against_context", "sec_earnings")[
            "signal_count"
        ]
        == 1
    )
    assert row_for("test", "raw_additive_signal", "all")["signal_count"] == 1
    assert row_for("test", "in_context_aligned", "session_proxy")[
        "signal_count"
    ] == 1
    assert metadata["source_mix"]["manual_csv"] == 1
    assert metadata["source_mix"]["sec_earnings"] == 1
    assert metadata["source_mix"]["session_proxy"] == 1


def test_by_ticker_breakdown(tmp_path: Path) -> None:
    signals_path = _signals_csv(
        tmp_path,
        "signals_tickers.csv",
        [
            ["2026-07-30T14:00:00Z", "AAPL", "1"],
            ["2026-07-30T14:00:00Z", "MSFT", "-1"],
        ],
    )
    config = _replay_config()
    with_ticker, _ = news_ab_replay.replay(
        signals_path, None, config=config, by_ticker=True
    )
    without_ticker, _ = news_ab_replay.replay(
        signals_path, None, config=config, by_ticker=False
    )

    assert "ticker" in with_ticker.columns
    assert "ticker" not in without_ticker.columns
    baseline = with_ticker[
        with_ticker["cohort"] == "raw_additive_signal"
    ].sort_values("ticker")
    assert baseline["ticker"].tolist() == ["AAPL", "MSFT"]
    assert baseline["signal_count"].tolist() == [1, 1]


def test_deltas_vs_raw_same_split_only() -> None:
    enriched = _enriched(
        [
            {
                "timestamp": "2026-07-30T14:00:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": 1,
                "context_source": "manual_csv",
                "win": 1,
                "net_pnl_usd": 40.0,
            },
            {
                "timestamp": "2026-07-30T14:10:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": -1,
                "context_source": "session_proxy",
                "win": 0,
                "net_pnl_usd": -10.0,
            },
            {
                "timestamp": "2026-07-31T14:00:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "test",
                "context_direction": 1,
                "context_source": "manual_csv",
                "win": 1,
                "net_pnl_usd": 20.0,
            },
        ]
    )

    summary = news_ab_replay.build_summary(
        enriched, config=_replay_config(), by_ticker=False
    )

    def get(split: str, cohort: str, source: str) -> pd.Series:
        selected = summary[
            (summary["split"] == split)
            & (summary["cohort"] == cohort)
            & (summary["context_source"] == source)
        ]
        assert len(selected) == 1
        return selected.iloc[0]

    raw_train = get("train", "raw_additive_signal", "all")
    assert raw_train["net_pnl_usd"] == pytest.approx(30.0)
    assert raw_train["win_rate"] == pytest.approx(50.0)
    assert raw_train["net_pnl_delta_vs_raw"] == 0.0

    aligned_train = get("train", "in_context_aligned", "manual_csv")
    assert aligned_train["net_pnl_usd"] == pytest.approx(40.0)
    assert aligned_train["net_pnl_delta_vs_raw"] == pytest.approx(10.0)
    assert aligned_train["win_rate_delta_vs_raw"] == pytest.approx(50.0)

    out_train = get("train", "out_of_or_against_context", "session_proxy")
    assert out_train["net_pnl_delta_vs_raw"] == pytest.approx(-40.0)
    assert out_train["win_rate_delta_vs_raw"] == pytest.approx(-50.0)

    aligned_test = get("test", "in_context_aligned", "manual_csv")
    assert aligned_test["net_pnl_usd"] == pytest.approx(20.0)
    assert aligned_test["net_pnl_delta_vs_raw"] == 0.0


def test_metrics_values_and_fee_to_gross_ratio() -> None:
    enriched = _enriched(
        [
            {
                "timestamp": "2026-07-30T14:00:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": 1,
                "context_source": "manual_csv",
                "win": 1,
                "fwd_return_pct": 0.5,
                "label_max_move_atr": 0.4,
                "holding_bars": 4,
                "gross_pnl_usd": 120.0,
                "fees_usd": 5.0,
                "slippage_usd": 1.0,
                "net_pnl_usd": 110.0,
                "is_ko": 0,
            },
            {
                "timestamp": "2026-07-30T14:10:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": 1,
                "context_source": "manual_csv",
                "win": 0,
                "fwd_return_pct": -0.2,
                "label_max_move_atr": 0.35,
                "holding_bars": 3,
                "gross_pnl_usd": -40.0,
                "fees_usd": 5.0,
                "slippage_usd": 2.0,
                "net_pnl_usd": -45.0,
                "is_ko": 1,
            },
            {
                "timestamp": "2026-07-31T14:00:00Z",
                "ticker": "MSFT",
                "signal": 1,
                "split": "negative",
                "context_direction": 1,
                "context_source": "manual_csv",
                "win": 0,
                "gross_pnl_usd": -10.0,
                "fees_usd": 2.0,
                "net_pnl_usd": -12.0,
                "is_ko": 0,
            },
        ]
    )

    summary = news_ab_replay.build_summary(
        enriched, config=_replay_config(), by_ticker=False
    )
    aligned = summary[
        (summary["split"] == "train")
        & (summary["cohort"] == "in_context_aligned")
        & (summary["context_source"] == "manual_csv")
    ].iloc[0]

    assert aligned["signal_count"] == 2
    assert aligned["coverage_pct"] == pytest.approx(100.0)
    assert aligned["win_rate"] == pytest.approx(50.0)
    assert aligned["avg_fwd_return_pct"] == pytest.approx(0.15)
    assert aligned["avg_label_max_move_atr"] == pytest.approx(0.375)
    assert aligned["median_holding_bars"] == pytest.approx(3.5)
    assert aligned["gross_pnl_usd"] == pytest.approx(80.0)
    assert aligned["fees_usd"] == pytest.approx(10.0)
    assert aligned["slippage_usd"] == pytest.approx(3.0)
    assert aligned["net_pnl_usd"] == pytest.approx(65.0)
    assert aligned["fee_to_gross_ratio"] == pytest.approx(0.125)
    assert aligned["max_dd_pct"] == pytest.approx(0.045)
    assert aligned["ko_count"] == pytest.approx(1.0)
    assert aligned["ko_rate"] == pytest.approx(50.0)

    negative = summary[
        (summary["split"] == "negative")
        & (summary["cohort"] == "in_context_aligned")
        & (summary["context_source"] == "manual_csv")
    ].iloc[0]
    assert pd.isna(negative["fee_to_gross_ratio"])
    assert negative["max_dd_pct"] == pytest.approx(0.012)


def test_optional_columns_only_existing_and_slippage_contract() -> None:
    enriched = _enriched(
        [
            {
                "timestamp": "2026-07-30T14:00:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": 1,
                "context_source": "manual_csv",
                "net_pnl_usd": 25.0,
            }
        ]
    )

    summary = news_ab_replay.build_summary(
        enriched, config=_replay_config(), by_ticker=False
    )

    assert "slippage_usd" in summary.columns
    assert summary["slippage_usd"].isna().all()
    assert summary["win_rate"].isna().all()
    assert summary["fees_usd"].isna().all()
    assert summary["gross_pnl_usd"].isna().all()
    assert summary["fee_to_gross_ratio"].isna().all()
    assert summary["ko_count"].isna().all()
    assert summary["max_dd_pct"].notna().all()


def test_summary_deterministic_sorting_and_columns() -> None:
    enriched = _enriched(
        [
            {
                "timestamp": "2026-07-31T15:00:00Z",
                "ticker": "MSFT",
                "signal": 1,
                "split": "test",
                "context_direction": 1,
                "context_source": "session_proxy",
            },
            {
                "timestamp": "2026-07-30T14:00:00Z",
                "ticker": "AAPL",
                "signal": 1,
                "split": "train",
                "context_direction": 1,
                "context_source": "manual_csv",
            },
            {
                "timestamp": "2026-07-30T14:00:00Z",
                "ticker": "MSFT",
                "signal": -1,
                "split": "train",
                "context_direction": 0,
                "context_source": "sec_earnings",
            },
        ]
    )
    config = _replay_config()
    first = news_ab_replay.build_summary(enriched, config=config, by_ticker=True)
    second = news_ab_replay.build_summary(
        enriched.sample(frac=1.0, random_state=1), config=config, by_ticker=True
    )

    summary_cfg = REPLAY_CONFIG["columns"]["scenario_summary"]
    expected_columns = (
        list(summary_cfg["group_keys"])
        + ["ticker"]
        + list(summary_cfg["metrics"].keys())
        + list(summary_cfg["deltas"].keys())
    )
    assert list(first.columns) == expected_columns
    assert first.drop(columns=[]).reset_index(drop=True).equals(
        second.drop(columns=[]).reset_index(drop=True)
    )
    keys = list(
        zip(
            first["split"],
            first["cohort"],
            first["context_source"],
            first["ticker"],
        )
    )
    cohort_order = {name: i for i, name in enumerate(REPLAY_CONFIG["cohorts"])}
    source_order = {
        name: i for i, name in enumerate(REPLAY_CONFIG["context_sources"])
    }
    expected_keys = sorted(
        keys,
        key=lambda item: (
            item[0],
            cohort_order.get(item[1], len(cohort_order)),
            source_order.get(item[2], len(source_order)),
            item[3],
        ),
    )
    assert keys == expected_keys


def test_replay_cli_exits_0_1_10_11_12_13(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    valid = _signals_csv(
        tmp_path,
        "cli_signals_ok.csv",
        [["2026-07-30T14:00:00Z", "AAPL", "1"]],
    )
    summary_out = tmp_path / "summary.csv"
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(valid),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(summary_out),
            ]
        )
        == 0
    )
    assert summary_out.is_file()
    assert summary_out.read_text(encoding="utf-8").splitlines()[0].startswith(
        "split,cohort,context_source"
    )

    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(valid),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(tmp_path / "no_conf.csv"),
                "--min-confidence",
                "0.5",
            ]
        )
        == 1
    )
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(tmp_path / "missing_signals.csv"),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(tmp_path / "missing.csv"),
            ]
        )
        == 10
    )
    invalid = _signals_csv(
        tmp_path,
        "cli_signals_invalid.csv",
        [["2026-07-30T14:00:00Z", "AAPL", "0.5"]],
    )
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(invalid),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(tmp_path / "invalid.csv"),
            ]
        )
        == 11
    )
    duplicate = _signals_csv(
        tmp_path,
        "cli_signals_duplicate.csv",
        [
            ["2026-07-30T14:00:00Z", "AAPL", "1"],
            ["2026-07-30T14:00:00Z", "AAPL", "-1"],
        ],
    )
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(duplicate),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(tmp_path / "duplicate.csv"),
            ]
        )
        == 12
    )
    lookahead_news = _write_csv(
        tmp_path / "cli_news_lookahead.csv",
        ["timestamp", "ticker", "direction", "available_at"],
        [["2026-07-30T13:00:00Z", "AAPL", "1", "2026-07-30T13:30:00Z"]],
    )
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(valid),
                "--news",
                str(lookahead_news),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                str(tmp_path / "lookahead.csv"),
            ]
        )
        == 13
    )
    capsys.readouterr()


# --- T36.11 Reporting/Determinismus + Demo-Signale --------------------------


def _sample_summary() -> pd.DataFrame:
    summary_cfg = REPLAY_CONFIG["columns"]["scenario_summary"]
    metrics = list(summary_cfg["metrics"].keys())
    deltas = list(summary_cfg["deltas"].keys())
    columns = (
        list(summary_cfg["group_keys"]) + ["ticker"] + metrics + deltas
    )
    first = {
        "split": "train",
        "cohort": "raw_additive_signal",
        "context_source": "all",
        "ticker": "AAPL",
        "signal_count": 2,
        "coverage_pct": 100.0,
        "win_rate": 50.0,
        "avg_fwd_return_pct": 1.23456789,
        "avg_label_max_move_atr": 0.375,
        "median_holding_bars": 3.5,
        "gross_pnl_usd": 80.0,
        "fees_usd": 10.0,
        "slippage_usd": float("nan"),
        "net_pnl_usd": 65.0,
        "fee_to_gross_ratio": 0.125,
        "max_dd_pct": 0.045,
        "ko_count": 1.0,
        "ko_rate": 50.0,
        "net_pnl_delta_vs_raw": 0.0,
        "win_rate_delta_vs_raw": 0.0,
        "ko_rate_delta_vs_raw": 0.0,
    }
    second = {
        "split": "test",
        "cohort": "in_context_aligned",
        "context_source": "manual_csv",
        "ticker": "MSFT",
        "signal_count": 1,
        "coverage_pct": 100.0,
        "win_rate": float("nan"),
        "avg_fwd_return_pct": float("nan"),
        "avg_label_max_move_atr": float("nan"),
        "median_holding_bars": float("nan"),
        "gross_pnl_usd": float("nan"),
        "fees_usd": float("nan"),
        "slippage_usd": float("nan"),
        "net_pnl_usd": 0.0,
        "fee_to_gross_ratio": float("nan"),
        "max_dd_pct": 0.0,
        "ko_count": float("nan"),
        "ko_rate": float("nan"),
        "net_pnl_delta_vs_raw": 0.0,
        "win_rate_delta_vs_raw": float("nan"),
        "ko_rate_delta_vs_raw": float("nan"),
    }
    frame = pd.DataFrame([second, first], columns=columns)
    return frame


def _sample_meta(**overrides: object) -> dict:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    inputs = overrides.pop(
        "input_hashes",
        [
            {"path": "raw_data/MSFT_5Min_tool.csv", "sha256": "b" * 64, "bytes": 20},
            {"path": "raw_data/AAPL_5Min_tool.csv", "sha256": "a" * 64, "bytes": 10},
        ],
    )
    kwargs = {
        "config_hash": "c" * 64,
        "input_hashes": inputs,
        "counts": {
            "raw_files": 2,
            "ml4t_files": 2,
            "signals": 3,
            "news_events": 2,
            "summary_rows": 2,
        },
        "source_mix": {"all": 3, "manual_csv": 2, "session_proxy": 1},
        "single_ticker_bias": False,
        "signal_origin": "demo_sma_cross",
        "contract": contract,
        "core_files": {"rl_trader/env.py": "d" * 64},
        "core_pre_dirty_note": "note",
        "exit_status": 0,
    }
    kwargs.update(overrides)
    return reporting.build_meta(**kwargs)


def _parse_png_phys_dpi(png_bytes: bytes) -> float:
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    index = png_bytes.find(b"pHYs")
    assert index != -1
    chunk = png_bytes[index + 4 : index + 13]
    x_ppm = int.from_bytes(chunk[0:4], "big")
    unit = chunk[8]
    assert unit == 1
    return x_ppm * 0.0254


def test_reporting_two_runs_byte_identical_summary_meta_report_manifest(
    tmp_path: Path,
) -> None:
    summary = _sample_summary()
    meta = _sample_meta()
    out_one = tmp_path / "report_one"
    out_two = tmp_path / "report_two"
    reporting.write_reports(summary, out_dir=out_one, meta=meta)
    reporting.write_reports(summary, out_dir=out_two, meta=meta)

    for name in (
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
    ):
        assert (out_one / name).read_bytes() == (out_two / name).read_bytes(), name


def test_reporting_no_wall_clock_or_absolute_paths_or_secrets(
    tmp_path: Path,
) -> None:
    summary = _sample_summary()
    meta = _sample_meta()
    out_dir = tmp_path / "report_clean"
    reporting.write_reports(summary, out_dir=out_dir, meta=meta)

    for name in (
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
    ):
        text = (out_dir / name).read_text(encoding="utf-8")
        assert str(tmp_path) not in text
        assert "\r" not in text
        assert "apikey=" not in text.lower()


def test_reporting_summary_csv_float_format_and_nan_empty(tmp_path: Path) -> None:
    summary = _sample_summary()
    out_dir = tmp_path / "report_csv"
    reporting.write_reports(summary, out_dir=out_dir, meta=_sample_meta())

    raw = (out_dir / "scenario_summary.csv").read_text(encoding="utf-8")
    assert "\r" not in raw
    lines = raw.splitlines()
    header = lines[0].split(",")
    assert header[:4] == ["split", "cohort", "context_source", "ticker"]
    assert "signal_count" in header
    assert "avg_fwd_return_pct" in header
    with (out_dir / "scenario_summary.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    train = next(row for row in rows if row["split"] == "train")
    assert train["signal_count"] == "2"
    assert train["avg_fwd_return_pct"] == "1.234568"
    assert train["slippage_usd"] == ""
    test_row = next(row for row in rows if row["split"] == "test")
    assert test_row["win_rate"] == ""
    assert test_row["signal_count"] == "1"
    # deterministische Sortierung: split lexikografisch
    assert [row["split"] for row in rows] == sorted(
        [row["split"] for row in rows]
    )


def test_reporting_meta_required_keys_hashes_and_source_mix(tmp_path: Path) -> None:
    contract = REPLAY_CONFIG
    meta = _sample_meta()
    for key in contract["meta_required_keys"]:
        assert key in meta
    assert meta["tool_version"] == "0.1.0"
    assert [entry["path"] for entry in meta["input_hashes"]] == [
        "raw_data/AAPL_5Min_tool.csv",
        "raw_data/MSFT_5Min_tool.csv",
    ]
    assert all("bytes" not in entry for entry in meta["input_hashes"])
    assert meta["source_mix"] == {
        "all": 3,
        "manual_csv": 2,
        "session_proxy": 1,
    }
    assert meta["nan_policy"] == contract["nan_policy"]
    assert meta["cohorts"] == contract["cohorts"]
    assert meta["context_sources"] == contract["context_sources"]

    out_dir = tmp_path / "report_meta"
    reporting.write_reports(_sample_summary(), out_dir=out_dir, meta=meta)
    written = json.loads(
        (out_dir / "scenario_meta.json").read_text(encoding="utf-8")
    )
    for key in contract["meta_required_keys"]:
        assert key in written
    assert written["config_hash"] == "c" * 64


def test_reporting_manifest_hashes_match_files_sorted(tmp_path: Path) -> None:
    meta = _sample_meta()
    out_dir = tmp_path / "report_manifest"
    result = reporting.write_reports(
        _sample_summary(), out_dir=out_dir, meta=meta
    )

    manifest = json.loads(
        (out_dir / "scenario_manifest.json").read_text(encoding="utf-8")
    )
    contract = REPLAY_CONFIG
    assert set(manifest) == set(contract["manifest_fields"])
    assert manifest["manifest_version"] == "1.0"
    assert manifest["tool_version"] == "0.1.0"
    assert manifest["config_hash"] == meta["config_hash"]
    assert manifest["input_hashes"] == meta["input_hashes"]
    names = [entry["name"] for entry in manifest["artifacts"]]
    assert names == sorted(names)
    assert names == [
        "scenario_comparison.png",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_summary.csv",
    ]
    for entry in manifest["artifacts"]:
        artifact = out_dir / entry["name"]
        assert artifact.is_file()
        assert artifact.stat().st_size == entry["bytes"]
        assert hashlib.sha256(artifact.read_bytes()).hexdigest() == entry["sha256"]
    assert set(result) == set(names) | {"scenario_manifest.json"}
    for name, info in result.items():
        artifact = out_dir / name
        assert info["bytes"] == artifact.stat().st_size
        assert info["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()


def test_reporting_png_exists_valid_signature_dpi_300_size(tmp_path: Path) -> None:
    out_dir = tmp_path / "report_png"
    reporting.write_reports(_sample_summary(), out_dir=out_dir, meta=_sample_meta())
    png_path = out_dir / "scenario_comparison.png"
    png_bytes = png_path.read_bytes()
    assert len(png_bytes) > 5 * 1024
    assert round(_parse_png_phys_dpi(png_bytes)) == 300


def test_reporting_markdown_sections_and_n_a(tmp_path: Path) -> None:
    meta = _sample_meta()
    text = reporting.render_report_markdown(
        _sample_summary(), meta, REPLAY_CONFIG
    )
    assert "\r" not in text
    headings = [
        "# Scenario Report",
        "## Meta",
        "## Source Mix",
        "## Summary",
        "## Bias/Findings",
        "## Determinismus/NaN-Politik",
    ]
    positions = [text.index(heading) for heading in headings]
    assert positions == sorted(positions)
    assert "n/a" in text
    assert "| " in text
    assert meta["core_pre_dirty_note"] in text
    assert "| train |" in text or "|train|" in text
    assert "1.234568" in text


def test_reporting_target_exists_exit12(tmp_path: Path) -> None:
    summary = _sample_summary()
    meta = _sample_meta()
    for kind in ("empty_dir", "dir_with_file", "file"):
        target = tmp_path / f"existing_{kind}"
        if kind == "empty_dir":
            target.mkdir()
        elif kind == "dir_with_file":
            target.mkdir()
            (target / "keep.txt").write_text("keep", encoding="utf-8")
        else:
            target.write_text("keep", encoding="utf-8")
        with pytest.raises(reporting.ReportingError) as exc:
            reporting.write_reports(summary, out_dir=target, meta=meta)
        assert exc.value.exit_code == 12
        if kind != "empty_dir":
            if target.is_dir():
                assert (target / "keep.txt").read_text(encoding="utf-8") == "keep"
            else:
                assert target.read_text(encoding="utf-8") == "keep"


def test_reporting_secret_scrub_guard(tmp_path: Path) -> None:
    meta = _sample_meta()
    meta["leaked"] = "apikey=TOPSECRET123&x=1"
    meta["nested"] = {"api_key": "SECRET456", "note": "token=SECRET789"}
    out_dir = tmp_path / "report_secret"
    reporting.write_reports(_sample_summary(), out_dir=out_dir, meta=meta)

    combined = ""
    for name in (
        "scenario_summary.csv",
        "scenario_meta.json",
        "scenario_report.md",
        "scenario_manifest.json",
    ):
        combined += (out_dir / name).read_text(encoding="utf-8")
    assert "TOPSECRET123" not in combined
    assert "SECRET456" not in combined
    assert "SECRET789" not in combined
    assert "apikey=***" in combined or "***" in combined


def test_reporting_cli_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = _sample_summary()
    summary_path = tmp_path / "summary.csv"
    summary.to_csv(summary_path, index=False, lineterminator="\n")
    meta = _sample_meta()
    meta_path = tmp_path / "meta.json"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    out_dir = tmp_path / "cli_out"
    assert (
        reporting.main(
            [
                "--summary",
                str(summary_path),
                "--meta-json",
                str(meta_path),
                "--out-dir",
                str(out_dir),
                "--contract",
                str(CONTRACT_PATH),
            ]
        )
        == 0
    )
    assert (out_dir / "scenario_summary.csv").is_file()

    assert (
        reporting.main(
            [
                "--summary",
                str(tmp_path / "missing_summary.csv"),
                "--meta-json",
                str(meta_path),
                "--out-dir",
                str(tmp_path / "cli_missing"),
            ]
        )
        == 10
    )
    empty_summary = tmp_path / "empty_summary.csv"
    empty_summary.write_text("", encoding="utf-8")
    assert (
        reporting.main(
            [
                "--summary",
                str(empty_summary),
                "--meta-json",
                str(meta_path),
                "--out-dir",
                str(tmp_path / "cli_empty"),
            ]
        )
        == 11
    )
    assert (
        reporting.main(
            [
                "--summary",
                str(summary_path),
                "--meta-json",
                str(meta_path),
                "--out-dir",
                str(out_dir),
            ]
        )
        == 12
    )
    invalid_meta = tmp_path / "bad_meta.json"
    invalid_meta.write_text("{not-json", encoding="utf-8")
    assert (
        reporting.main(
            [
                "--summary",
                str(summary_path),
                "--meta-json",
                str(invalid_meta),
                "--out-dir",
                str(tmp_path / "cli_bad_meta"),
            ]
        )
        == 11
    )
    capsys.readouterr()


def _demo_raw_csv(tmp_path: Path) -> Path:
    rows = []
    for index in range(70):
        if index < 15:
            price = 100.0
        elif index < 35:
            price = 100.0 - float(index - 14)
        else:
            price = 80.0 + float(index - 34)
        timestamp = pd.Timestamp("2026-07-30 09:30:00") + pd.Timedelta(
            minutes=index
        )
        rows.append(
            [
                timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                f"{price:.2f}",
                f"{price + 0.2:.2f}",
                f"{price - 0.2:.2f}",
                f"{price:.2f}",
            ]
        )
    return _write_csv(
        tmp_path / "raw_demo.csv",
        ["t", "o", "h", "l", "c"],
        rows,
    )


def test_demo_signals_deterministic_sma_cross(tmp_path: Path) -> None:
    raw_path = _demo_raw_csv(tmp_path)
    before = hashlib.sha256(raw_path.read_bytes()).hexdigest()

    first = demo_signals.generate_demo_signals(
        raw_path, ticker="AAPL", timeframe="5Min", fast=5, slow=10
    )
    second = demo_signals.generate_demo_signals(
        raw_path, ticker="AAPL", timeframe="5Min", fast=5, slow=10
    )

    assert list(first.columns) == [
        "timestamp",
        "ticker",
        "signal",
        "signal_origin",
    ]
    assert first.equals(second)
    assert len(first) >= 2
    assert set(first["signal"]).issubset({-1, 1})
    assert (first["signal_origin"] == "demo_sma_cross").all()
    assert (first["ticker"] == "AAPL").all()
    assert all(str(ts).endswith("Z") for ts in first["timestamp"])
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == before


def test_demo_signals_demo_marker_and_readonly_raw(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw_path = _demo_raw_csv(tmp_path)
    before = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    out_csv = tmp_path / "demo_signals.csv"

    code = demo_signals.main(
        [
            "--raw-csv",
            str(raw_path),
            "--ticker",
            "AAPL",
            "--timeframe",
            "5Min",
            "--out",
            str(out_csv),
            "--fast",
            "5",
            "--slow",
            "10",
        ]
    )

    assert code == 0
    captured = capsys.readouterr()
    assert "DEMO SMA-CROSS SIGNALS — kein Handelsedge" in captured.out
    frame = pd.read_csv(out_csv)
    assert (frame["signal_origin"] == "demo_sma_cross").all()
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == before

    first_bytes = out_csv.read_bytes()
    out_again = tmp_path / "demo_signals_again.csv"
    code_again = demo_signals.main(
        [
            "--raw-csv",
            str(raw_path),
            "--ticker",
            "AAPL",
            "--timeframe",
            "5Min",
            "--out",
            str(out_again),
            "--fast",
            "5",
            "--slow",
            "10",
        ]
    )
    assert code_again == 0
    assert out_again.read_bytes() == first_bytes


def test_demo_signals_invalid_inputs_exit1_10_11(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw_path = _demo_raw_csv(tmp_path)
    out_csv = tmp_path / "demo_invalid.csv"

    assert (
        demo_signals.main(
            [
                "--raw-csv",
                str(raw_path),
                "--ticker",
                "AAPL",
                "--timeframe",
                "5Min",
                "--out",
                str(out_csv),
                "--fast",
                "10",
                "--slow",
                "5",
            ]
        )
        == 1
    )
    missing_cols = _write_csv(
        tmp_path / "raw_missing_cols.csv",
        ["t", "o"],
        [["2026-07-30 09:30:00", "1.0"]],
    )
    assert (
        demo_signals.main(
            [
                "--raw-csv",
                str(missing_cols),
                "--ticker",
                "AAPL",
                "--timeframe",
                "5Min",
                "--out",
                str(out_csv),
            ]
        )
        == 10
    )
    assert (
        demo_signals.main(
            [
                "--raw-csv",
                str(tmp_path / "missing_raw.csv"),
                "--ticker",
                "AAPL",
                "--timeframe",
                "5Min",
                "--out",
                str(out_csv),
            ]
        )
        == 10
    )
    invalid_time = _write_csv(
        tmp_path / "raw_invalid_time.csv",
        ["t", "c"],
        [["not-a-time", "100.0"]],
    )
    assert (
        demo_signals.main(
            [
                "--raw-csv",
                str(invalid_time),
                "--ticker",
                "AAPL",
                "--timeframe",
                "5Min",
                "--out",
                str(out_csv),
            ]
        )
        == 11
    )
    capsys.readouterr()


# --- Regressionstests Reviewer-Befunde M1/M3/M4 -----------------------------


def test_av_premium_word_in_headline_not_error() -> None:
    payload = json.loads(
        _fixture_json_bytes(AV_FIXTURES / "ok_news_sentiment.json").decode("utf-8")
    )
    payload["feed"][0]["title"] = "Premium endpoint and rate limit discussion"
    payload["feed"][1]["title"] = "premium subscriber growth"
    sleeps, clock, sleeper = _fake_clock()

    frame = av_news_fetcher.fetch_news_sentiment(
        "AAPL",
        "AVSECRET-PREMIUMWORD-123",
        http_get=lambda url: json.dumps(payload).encode("utf-8"),
        clock=clock,
        sleeper=sleeper,
    )

    assert len(frame) == 2
    assert frame["headline"].str.contains("Premium").any()


def test_signals_is_ko_bool_parsed(tmp_path: Path) -> None:
    path = _signals_csv(
        tmp_path,
        "signals_is_ko_bool.csv",
        [
            ["2026-07-30T14:00:00Z", "AAPL", "1", "train", "1", "10.0", "true"],
            ["2026-07-30T14:10:00Z", "AAPL", "1", "train", "0", "-5.0", "false"],
        ],
        header=[
            "timestamp",
            "ticker",
            "signal",
            "split",
            "win",
            "net_pnl_usd",
            "is_ko",
        ],
    )

    frame, _ = news_ab_replay.load_signals(path)
    assert frame["is_ko"].tolist() == pytest.approx([1.0, 0.0])

    summary, _ = news_ab_replay.replay(
        path, None, config=_replay_config(), by_ticker=False
    )
    raw = summary[
        (summary["split"] == "train")
        & (summary["cohort"] == "raw_additive_signal")
        & (summary["context_source"] == "all")
    ].iloc[0]
    assert raw["ko_count"] == pytest.approx(1.0)
    assert raw["ko_rate"] == pytest.approx(50.0)

    invalid = _signals_csv(
        tmp_path,
        "signals_is_ko_invalid.csv",
        [["2026-07-30T14:00:00Z", "AAPL", "1", "maybe"]],
        header=["timestamp", "ticker", "signal", "is_ko"],
    )
    with pytest.raises(news_ab_replay.ReplayError) as exc:
        news_ab_replay.load_signals(invalid)
    assert exc.value.exit_code == 11


def test_write_guards_reject_protected_targets_exit12(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import yaml

    monkeypatch.chdir(tmp_path)

    summary = _sample_summary()
    summary_path = tmp_path / "guard_summary.csv"
    summary.to_csv(summary_path, index=False, lineterminator="\n")
    meta_path = tmp_path / "guard_meta.json"
    meta_path.write_text(json.dumps(_sample_meta()), encoding="utf-8")

    reporting_out = tmp_path / "raw_data" / "report_out"
    assert (
        reporting.main(
            [
                "--summary",
                str(summary_path),
                "--meta-json",
                str(meta_path),
                "--out-dir",
                "raw_data/report_out",
                "--contract",
                str(CONTRACT_PATH),
            ]
        )
        == 12
    )
    assert not reporting_out.exists()

    raw_path = _demo_raw_csv(tmp_path)
    assert (
        demo_signals.main(
            [
                "--raw-csv",
                str(raw_path),
                "--ticker",
                "AAPL",
                "--timeframe",
                "5Min",
                "--out",
                "raw_data/demo_out.csv",
            ]
        )
        == 12
    )
    assert not (tmp_path / "raw_data" / "demo_out.csv").exists()

    valid_signals = _signals_csv(
        tmp_path,
        "guard_signals.csv",
        [["2026-07-30T14:00:00Z", "AAPL", "1"]],
    )
    assert (
        news_ab_replay.main(
            [
                "--signals",
                str(valid_signals),
                "--config",
                str(REPLAY_CONFIG_PATH),
                "--summary-out",
                "runs/guard_summary.csv",
            ]
        )
        == 12
    )
    assert not (tmp_path / "runs" / "guard_summary.csv").exists()

    data_root = tmp_path / "data_root"
    data_root.mkdir()
    sec_out = data_root / "raw_data" / "sec_out.csv"
    assert (
        sec_edgar_events.run_sec_import(
            SEC_CONFIG,
            ["AAPL"],
            sec_out,
            data_root=data_root,
            cache_root=tmp_path / "cache_guard_ok",
            fixture_dir=SEC_FIXTURES,
            sleeper=lambda seconds: None,
            clock=lambda: 1000.0,
        )
        == 12
    )
    assert not sec_out.exists()
    assert not (tmp_path / "cache_guard_ok").exists()

    sec_ok_out = tmp_path / "sec_ok_out.csv"
    sec_cache = data_root / "raw_data" / "cache_guard"
    assert (
        sec_edgar_events.run_sec_import(
            SEC_CONFIG,
            ["AAPL"],
            sec_ok_out,
            data_root=data_root,
            cache_root=sec_cache,
            fixture_dir=SEC_FIXTURES,
            sleeper=lambda seconds: None,
            clock=lambda: 1000.0,
        )
        == 12
    )
    assert not sec_cache.exists()
    assert not sec_ok_out.exists()

    av_calls: list[str] = []

    def http_get(url: str) -> bytes:
        av_calls.append(url)
        return b"{}"

    av_out = tmp_path / "raw_data" / "av_out.csv"
    assert (
        av_news_fetcher.run_av_fetch(
            AV_CONFIG,
            ["AAPL"],
            av_out,
            env={"ALPHA_VANTAGE_API_KEY": "AVSECRET-GUARD-999"},
            http_get=http_get,
        )
        == 12
    )
    assert not av_calls
    assert not av_out.exists()

    av_config_path = tmp_path / "guard_av_config.yaml"
    av_config_path.write_text(yaml.safe_dump(AV_CONFIG), encoding="utf-8")
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "AVSECRET-GUARD-999")
    assert (
        av_news_fetcher.main(
            [
                "--config",
                str(av_config_path),
                "--ticker",
                "AAPL",
                "--out",
                "raw_data/av_cli_out.csv",
            ]
        )
        == 12
    )
    assert not (tmp_path / "raw_data" / "av_cli_out.csv").exists()
    capsys.readouterr()
