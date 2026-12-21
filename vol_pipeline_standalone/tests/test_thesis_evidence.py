"""A40: Evidenz-Gate, Statistik, Urteilslogik und Abschlussbericht."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import pandas as pd
import pytest

from vol_pipeline import thesis_evidence as ev
from vol_pipeline import thesis_final_report as fin
from vol_pipeline import thesis_rules

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TICKERS = ("NVDA", "MSFT", "GOOG")


def _rules() -> dict:
    return thesis_rules.load_rules_checked(CONFIG_DIR / "thesis_rules.yaml")


def _make_trades(
    *,
    strategies: tuple[str, ...] = ("S1", "S2"),
    per_split: int = 36,
    splits: tuple[str, ...] = ("explore", "validation", "test"),
    tickers: tuple[str, ...] = TICKERS,
    pnl_fn=None,
    risk_per_contract_usd: float = 100.0,
    contracts: int = 1,
    capital_usd: float = 100_000.0,
    fees_usd: float = 0.65,
    slippage_usd: float = 0.05,
    exit_reason: str = "iv_time_stop",
) -> pd.DataFrame:
    if pnl_fn is None:
        pnl_fn = lambda i, j, strategy, split: 100.0 + 10.0 * (j % 5)
    rows: list[dict] = []
    index = 0
    for strategy in strategies:
        for split in splits:
            year = {"explore": 2023, "validation": 2025, "test": 2026}[split]
            for j in range(per_split):
                ticker = tickers[j % len(tickers)]
                month = 1 + (j % 12)
                day = 10 + (j % 10)
                earnings_date = f"{year:04d}-{month:02d}-{day:02d}"
                pnl = float(pnl_fn(index, j, strategy, split))
                rows.append(
                    {
                        "trade_id": f"{strategy}-{split}-{j:04d}",
                        "ticker": ticker,
                        "earnings_date": earnings_date,
                        "entry_date": earnings_date,
                        "exit_date": earnings_date,
                        "strategy": strategy,
                        "split": split,
                        "evidence_tag": (
                            "exploration" if split == "explore" else "confirmation"
                        ),
                        "regime_tag": "low_vol",
                        "exit_reason": exit_reason,
                        "realized_net_pnl_usd": pnl,
                        "gross_pnl_usd": pnl + fees_usd + slippage_usd,
                        "fees_usd": fees_usd,
                        "slippage_usd": slippage_usd,
                        "contracts": contracts,
                        "capital_usd": capital_usd,
                        "risk_per_contract_usd": risk_per_contract_usd,
                        "pricing_source": "dolt_options",
                    }
                )
                index += 1
    return pd.DataFrame(rows)


def _make_events(
    *,
    n: int = 120,
    evidence_level: str = "market_iv",
    ramp: float = 0.06,
    crush: float = 0.14,
    tickers: tuple[str, ...] = TICKERS,
) -> pd.DataFrame:
    rows: list[dict] = []
    for index in range(n):
        if index < n // 3:
            split = "explore"
            year = 2023
        elif index < (2 * n) // 3:
            split = "validation"
            year = 2025
        else:
            split = "test"
            year = 2026
        ticker = tickers[index % len(tickers)]
        month = 1 + (index % 12)
        day = 10 + (index % 10)
        rows.append(
            {
                "event_id": f"EV{index:04d}",
                "ticker": ticker,
                "event_date": f"{year:04d}-{month:02d}-{day:02d}",
                "split": split,
                "is_oot_ticker": False,
                "regime": "low_vol",
                "iv_source": (
                    "dolt_options_eod"
                    if evidence_level == "market_iv"
                    else "proxy_not_iv"
                ),
                "evidence_level": evidence_level,
                "ramp_rel": ramp + 0.001 * (index % 5),
                "crush_pct": crush + 0.001 * (index % 7),
            }
        )
    return pd.DataFrame(rows)


def _meta(max_loss_pct: float = 0.5) -> dict:
    return {
        "run_date": "2026-12-21",
        "pricing_mode": "quantlib_theory",
        "stress": {
            "max_extreme_event_loss_pct": 1.0,
            "ex_ante_only_data_until_entry": True,
            "structures": [
                {
                    "trade_id": "T1",
                    "max_loss_pct": max_loss_pct,
                    "allowed_contracts": 5,
                    "entered_contracts": 1,
                }
            ],
        },
        "portfolio": {"max_drawdown_pct": 0.5},
    }


def _run(
    tmp_path: Path,
    name: str,
    *,
    trades: pd.DataFrame,
    events: pd.DataFrame,
    meta: dict | None = None,
    n_bootstrap: int = 200,
    n_permutations: int = 300,
) -> dict:
    return fin.run_thesis_final_report(
        out_dir=tmp_path / name,
        run_date="2026-12-21",
        rules=_rules(),
        trades=trades,
        events=events,
        meta=_meta() if meta is None else meta,
        seed=1234,
        n_bootstrap=n_bootstrap,
        n_permutations=n_permutations,
        core_root=PROJECT_ROOT,
    )


def _verdict(result: dict, element: int, strategy: str) -> dict:
    for row in result["verdicts"]:
        if row["thesis_element"] == element and row["strategy"] == strategy:
            return row
    raise AssertionError(f"verdict missing: element={element} strategy={strategy}")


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


# --- Statistik-Modul -------------------------------------------------------


def test_trade_metrics_hand_computed() -> None:
    frame = pd.DataFrame(
        [
            {
                "trade_id": "t1",
                "entry_date": "2025-01-02",
                "exit_date": "2025-01-03",
                "realized_net_pnl_usd": 100.0,
                "gross_pnl_usd": 110.0,
                "fees_usd": 6.0,
                "slippage_usd": 4.0,
                "exit_reason": "underlying_stop",
            },
            {
                "trade_id": "t2",
                "entry_date": "2025-01-04",
                "exit_date": "2025-01-05",
                "realized_net_pnl_usd": -50.0,
                "gross_pnl_usd": -44.0,
                "fees_usd": 4.0,
                "slippage_usd": 2.0,
                "exit_reason": "target",
            },
            {
                "trade_id": "t3",
                "entry_date": "2025-01-06",
                "exit_date": "2025-01-07",
                "realized_net_pnl_usd": 200.0,
                "gross_pnl_usd": 210.0,
                "fees_usd": 6.0,
                "slippage_usd": 4.0,
                "exit_reason": "iv_time_stop",
            },
            {
                "trade_id": "t4",
                "entry_date": "2025-01-08",
                "exit_date": "2025-01-09",
                "realized_net_pnl_usd": -25.0,
                "gross_pnl_usd": -20.0,
                "fees_usd": 3.0,
                "slippage_usd": 2.0,
                "exit_reason": "risk_halt",
            },
        ]
    )
    metrics = ev.compute_trade_metrics(frame, initial_capital_usd=1000.0)
    assert metrics["n_trades"] == 4
    assert metrics["mean_net_pnl_usd"] == pytest.approx(56.25)
    assert metrics["win_rate_pct"] == pytest.approx(50.0)
    assert metrics["payoff_ratio"] == pytest.approx(150.0 / 37.5)
    assert metrics["max_drawdown_pct"] == pytest.approx(50.0 / 1100.0 * 100.0)
    assert metrics["stop_rate_pct"] == pytest.approx(50.0)
    assert metrics["iv_time_stop_rate_pct"] == pytest.approx(25.0)
    assert metrics["fees_usd"] == pytest.approx(19.0)
    assert metrics["slippage_usd"] == pytest.approx(12.0)
    assert metrics["fees_share_pct"] == pytest.approx(19.0 / 31.0 * 100.0)
    assert metrics["slippage_share_pct"] == pytest.approx(12.0 / 31.0 * 100.0)


def test_bootstrap_ci_deterministic_bounds_and_seed() -> None:
    values = [10.0, 20.0, 30.0, 40.0, 50.0, 25.0, 35.0, 15.0]
    first = ev.bootstrap_ci(values, n_bootstrap=300, seed=7)
    second = ev.bootstrap_ci(values, n_bootstrap=300, seed=7)
    assert first == second
    assert first["n"] == len(values)
    assert first["mean"] == pytest.approx(28.125)
    assert first["lower"] <= first["mean"] <= first["upper"]
    assert first["confidence"] == pytest.approx(0.95)
    other = ev.bootstrap_ci(values, n_bootstrap=300, seed=8)
    assert other["lower"] <= other["mean"] <= other["upper"]
    empty = ev.bootstrap_ci([], n_bootstrap=50, seed=1)
    assert empty["n"] == 0
    assert empty["lower"] is None and empty["upper"] is None


def test_sign_and_permutation_tests_deterministic() -> None:
    positives = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0]
    sign = ev.sign_test(positives)
    assert sign["positive"] == 8
    assert sign["negative"] == 0
    assert sign["p_value"] == pytest.approx(2.0 / 256.0)
    perm_first = ev.permutation_test(
        positives, n_permutations=250, seed=42
    )
    perm_second = ev.permutation_test(
        positives, n_permutations=250, seed=42
    )
    assert perm_first == perm_second
    assert 0.0 < perm_first["p_value"] <= 0.02
    mixed = ev.permutation_test([-1.0, 1.0], n_permutations=50, seed=1)
    assert mixed["p_value"] == pytest.approx(1.0)
    assert ev.sign_test([-1.0, 1.0])["p_value"] == pytest.approx(1.0)


def test_multiple_testing_correction_holm_and_bh() -> None:
    raw = [0.01, 0.04, 0.03, 0.005]
    holm = ev.multiple_testing_correction(raw, method="holm", alpha=0.05)
    assert holm["adjusted_p_values"] == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert holm["rejected"] == [True, False, False, True]
    bh = ev.multiple_testing_correction(raw, method="bh", alpha=0.05)
    assert bh["adjusted_p_values"] == pytest.approx([0.02, 0.04, 0.04, 0.02])
    assert all(bh["rejected"])
    named = ev.multiple_testing_correction({"a": 0.02, "b": 0.01}, method="holm")
    assert named["names"] == ["a", "b"]
    assert named["adjusted_p_values"] == pytest.approx([0.02, 0.02])
    with pytest.raises(ev.EvidenceError):
        ev.multiple_testing_correction([0.1, 1.5])
    with pytest.raises(ev.EvidenceError):
        ev.multiple_testing_correction([0.1], method="unknown")


def test_stability_matrix_and_single_ticker_bias() -> None:
    trades = _make_trades(strategies=("S1",), per_split=6)
    matrix = ev.stability_matrix(trades, metric="realized_net_pnl_usd")
    assert set(matrix["dimension"]) == {"ticker", "quarter", "regime"}
    ticker_rows = matrix[matrix["dimension"] == "ticker"]
    assert sorted(ticker_rows["value"]) == sorted(TICKERS)
    assert int(ticker_rows["n_trades"].sum()) == len(trades)
    bias = ev.detect_single_ticker_bias(trades)
    assert bias["single_ticker_bias"] is False

    single = trades.copy()
    single["ticker"] = "NVDA"
    single_bias = ev.detect_single_ticker_bias(single)
    assert single_bias["single_ticker_bias"] is True
    assert single_bias["dominant_ticker"] == "NVDA"
    assert single_bias["positive_tickers"] == 1


def test_sample_gate_events_and_trades() -> None:
    trades = _make_trades(strategies=("S1",), per_split=36)
    events = _make_events(n=120)
    gate = ev.evaluate_sample_gate(trades, events, _rules(), strategies=("S1",))
    assert gate["passed"] is True
    assert gate["total_earnings_events"] == 120
    assert gate["counts"]["S1"]["validation"] == 36
    assert gate["failures"] == []

    too_few_trades = _make_trades(strategies=("S1",), per_split=29)
    gate_small = ev.evaluate_sample_gate(too_few_trades, events, _rules(), strategies=("S1",))
    assert gate_small["passed"] is False
    assert any("trades" in failure for failure in gate_small["failures"])

    too_few_events = _make_events(n=99)
    gate_events = ev.evaluate_sample_gate(trades, too_few_events, _rules(), strategies=("S1",))
    assert gate_events["passed"] is False
    assert any("earnings events" in failure for failure in gate_events["failures"])


def test_split_and_oot_partition_protection() -> None:
    rules = _rules()
    trades = _make_trades(strategies=("S1",), per_split=6)
    oot = trades.iloc[[0]].copy()
    oot["ticker"] = "AAPL"
    oot["trade_id"] = "oot-1"
    combined = pd.concat([trades, oot], ignore_index=True)
    parts = ev.partition_trades(combined, rules)
    assert "oot-1" in set(parts["oot_holdout"]["trade_id"])
    assert "oot-1" not in set(parts["confirmation"]["trade_id"])
    assert "oot-1" not in set(parts["exploration"]["trade_id"])
    assert set(parts["confirmation"]["split"]) <= {"validation", "test"}
    assert set(parts["exploration"]["split"]) == {"explore"}

    ev.assert_tuning_scope(["explore", "validation"], [False, False])
    with pytest.raises(ev.EvidenceError):
        ev.assert_tuning_scope(["explore", "test"], [False, False])
    with pytest.raises(ev.EvidenceError):
        ev.assert_tuning_scope(["explore"], [True])

    bad = trades.copy()
    bad.loc[0, "evidence_tag"] = "confirmation"
    bad.loc[0, "split"] = "explore"
    with pytest.raises(ev.EvidenceError):
        ev.normalize_trades(bad, rules)
    unknown = trades.copy()
    unknown.loc[0, "split"] = "oos"
    with pytest.raises(ev.EvidenceError):
        ev.normalize_trades(unknown, rules)
    wrong_oot = trades.copy()
    wrong_oot["is_oot_ticker"] = True
    with pytest.raises(ev.EvidenceError):
        ev.normalize_trades(wrong_oot, rules)


# --- Urteilslogik & Abschlussbericht ---------------------------------------


def test_verdict_supported_across_elements_and_strategies(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "supported",
        trades=_make_trades(strategies=("S1", "S2"), per_split=36),
        events=_make_events(n=120),
    )
    assert len(result["verdicts"]) == 8
    for row in result["verdicts"]:
        assert row["verdict"] == ev.VERDICT_SUPPORTED, row
        assert row["reason"]
        assert row["confidence"] in {"hoch", "mittel", "niedrig"}
        assert row["data_basis"]
        assert row["limitations"]
        assert row["sources"]


def test_verdict_refuted_negative_expectation(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "refuted",
        trades=_make_trades(
            strategies=("S1",),
            per_split=36,
            pnl_fn=lambda i, j, strategy, split: -100.0 - 5.0 * (j % 4),
            exit_reason="underlying_stop",
        ),
        events=_make_events(n=120, ramp=-0.05, crush=-0.10),
    )
    element1 = _verdict(result, 1, "S1")
    element3 = _verdict(result, 3, "S1")
    assert element1["verdict"] == ev.VERDICT_REFUTED
    assert element3["verdict"] == ev.VERDICT_REFUTED
    assert element3["metrics"]["mean_net_pnl_usd"] < 0
    assert element3["metrics"]["stop_rate_pct"] == pytest.approx(100.0)


def test_verdict_insufficient_sample_not_passed(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "insufficient",
        trades=_make_trades(strategies=("S1",), per_split=10),
        events=_make_events(n=40),
    )
    for row in result["verdicts"]:
        if row["strategy"] == "S1":
            assert row["verdict"] == ev.VERDICT_INSUFFICIENT
            assert "stichprobe" in row["reason"].lower() or "datenlage" in row["reason"].lower()
    assert result["sample_gate"]["passed"] is False


def test_verdict_single_ticker_bias_is_not_robust(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "single_ticker",
        trades=_make_trades(
            strategies=("S1",), per_split=36, tickers=("NVDA",)
        ),
        events=_make_events(n=120, tickers=("NVDA",)),
    )
    for element in (1, 2, 3):
        row = _verdict(result, element, "S1")
        assert row["verdict"] == ev.VERDICT_REFUTED
        assert row["reason_code"] == "single_ticker_bias"
        assert row["single_ticker_bias"] is True


def test_element1_proxy_only_marks_historical_iv_gap(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "proxy_only",
        trades=_make_trades(strategies=("S1",), per_split=36),
        events=_make_events(n=120, evidence_level="proxy_not_iv"),
    )
    row = _verdict(result, 1, "S1")
    assert row["verdict"] == ev.VERDICT_INSUFFICIENT
    assert row["reason_code"] == "proxy_only_no_market_iv"
    assert any("nicht historisch prüfbar mit freien Quellen" in text for text in row["limitations"])
    report = (tmp_path / "proxy_only" / fin.FINAL_REPORT_MD).read_text()
    assert "nicht historisch prüfbar mit freien Quellen" in report


def test_element4_stress_cap_breach_refuted(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "cap_breach",
        trades=_make_trades(strategies=("S1",), per_split=36),
        events=_make_events(n=120),
        meta=_meta(max_loss_pct=1.5),
    )
    row = _verdict(result, 4, "S1")
    assert row["verdict"] == ev.VERDICT_REFUTED
    assert row["reason_code"] == "risk_cap_breach"


def test_final_report_artifacts_byte_identical_manifest_and_pngs(tmp_path: Path) -> None:
    trades = _make_trades(strategies=("S1", "S2"), per_split=36)
    events = _make_events(n=120)
    first = _run(tmp_path, "lauf_a", trades=trades, events=events)
    second = _run(tmp_path, "lauf_b", trades=trades, events=events)
    assert first["verdicts"] == second["verdicts"]
    for name in (
        fin.FINAL_SUMMARY_CSV,
        fin.FINAL_REPORT_MD,
        fin.FINAL_MANIFEST_JSON,
    ):
        left = tmp_path / "lauf_a" / name
        right = tmp_path / "lauf_b" / name
        assert left.is_file(), name
        assert left.read_bytes() == right.read_bytes(), name
    for name in fin.FINAL_ARTIFACTS:
        assert (tmp_path / "lauf_a" / name).is_file(), name
        assert (tmp_path / "lauf_a" / name).read_bytes() == (tmp_path / "lauf_b" / name).read_bytes(), name

    manifest = json.loads(
        (tmp_path / "lauf_a" / fin.FINAL_MANIFEST_JSON).read_text()
    )
    assert list(manifest) == sorted(manifest)
    assert HEX64.match(manifest["rules_pre_registration_hash"])
    assert manifest["seed"] == 1234
    assert manifest["parameters"]["n_bootstrap"] == 200
    hashes = {entry["path"]: entry["sha256"] for entry in manifest["artifacts"]}
    assert fin.FINAL_SUMMARY_CSV in hashes
    assert fin.FINAL_REPORT_MD in hashes
    for name, digest in hashes.items():
        assert HEX64.match(digest)
        assert digest == hashlib.sha256(
            (tmp_path / "lauf_a" / name).read_bytes()
        ).hexdigest()
    assert any(
        entry["name"] == "trades" and HEX64.match(entry["sha256"])
        for entry in manifest["input_hashes"]
    )
    for name in fin.FINAL_PNGS:
        png = tmp_path / "lauf_a" / name
        assert png.stat().st_size > 5 * 1024
        assert _png_dpi(png) == (300, 300)
        assert b"vol_pipeline_standalone" in png.read_bytes()

    report = (tmp_path / "lauf_a" / fin.FINAL_REPORT_MD).read_text()
    for required in (
        "These-Element 1",
        "These-Element 2",
        "These-Element 3",
        "These-Element 4",
        "gestützt",
        "Datenbasis",
        "Stichprobe",
        "Split",
        "Kosten",
        "Datenlimitation",
        "Quellen",
        "nicht historisch prüfbar mit freien Quellen",
        "Keine Promotion",
        "Reproduktionskommandos",
        "Offene Datenlücken",
        "Berührte und geschützte Pfade",
        "OOT-Holdout",
    ):
        assert required in report, required
    assert str(tmp_path) not in report
    for name in fin.FINAL_ARTIFACTS:
        if name.endswith((".csv", ".md", ".json")):
            assert str(tmp_path) not in (tmp_path / "lauf_a" / name).read_text()

    summary = pd.read_csv(
        tmp_path / "lauf_a" / fin.FINAL_SUMMARY_CSV
    )
    assert list(summary.columns) == list(fin.FINAL_SUMMARY_COLUMNS)
    assert len(summary) == 8
    assert set(summary["verdict"]) == {ev.VERDICT_SUPPORTED}


def test_cli_exit_codes_and_protected_target(tmp_path: Path) -> None:
    trades = _make_trades(strategies=("S1",), per_split=36)
    events = _make_events(n=120)
    trades_path = tmp_path / "trades.json"
    events_path = tmp_path / "events.csv"
    meta_path = tmp_path / "meta.json"
    trades_path.write_text(json.dumps(trades.to_dict("records")), encoding="utf-8")
    events.to_csv(events_path, index=False, lineterminator="\n")
    meta_path.write_text(json.dumps(_meta()), encoding="utf-8")
    out = tmp_path / "cli_out"
    code = fin.main(
        [
            "--trades",
            str(trades_path),
            "--events",
            str(events_path),
            "--meta",
            str(meta_path),
            "--out-dir",
            str(out),
            "--run-date",
            "2026-12-21",
            "--seed",
            "1234",
            "--n-bootstrap",
            "100",
            "--n-permutations",
            "150",
            "--core-root",
            str(PROJECT_ROOT),
        ]
    )
    assert code == 0
    assert (out / fin.FINAL_REPORT_MD).is_file()
    bad_hash = fin.main(
        [
            "--trades",
            str(trades_path),
            "--events",
            str(events_path),
            "--out-dir",
            str(tmp_path / "bad_hash"),
            "--run-date",
            "2026-12-21",
            "--expected-rules-hash",
            "0" * 64,
            "--core-root",
            str(PROJECT_ROOT),
        ]
    )
    assert bad_hash == 1
    assert not (tmp_path / "bad_hash" / fin.FINAL_REPORT_MD).exists()
    missing = fin.main(
        [
            "--trades",
            str(tmp_path / "missing.json"),
            "--events",
            str(events_path),
            "--out-dir",
            str(tmp_path / "missing_out"),
            "--run-date",
            "2026-12-21",
            "--core-root",
            str(PROJECT_ROOT),
        ]
    )
    assert missing == 10
    protected = fin.main(
        [
            "--trades",
            str(trades_path),
            "--events",
            str(events_path),
            "--out-dir",
            str(PROJECT_ROOT / "raw_data" / "final_should_fail"),
            "--run-date",
            "2026-12-21",
            "--core-root",
            str(PROJECT_ROOT),
        ]
    )
    assert protected == 12
    assert not (PROJECT_ROOT / "raw_data" / "final_should_fail").exists()
