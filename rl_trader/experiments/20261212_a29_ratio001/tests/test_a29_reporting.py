"""A29 Paket 7: Reporting-Generator (T29.60–T29.65).

Synthetische Eval-Fixtures (``eval_metrics.json`` + CSVs daneben) in tmp;
der Generator ist read-only gegenüber den Eingaben und schreibt
deterministisches Markdown plus ein 3-Panel-PNG mit 300 DPI.
"""
from __future__ import annotations

import hashlib
import json
import re

import pytest
from PIL import Image

import eval_rl
import generate_a29_report as gen
from test_eval_a29 import _fake_result, _trade


def _split_block(results_by_key):
    """Splits-Eintrag wie in eval_metrics.json (rl_agent-Aggregate)."""
    results = list(results_by_key)
    return {
        "aggregate": {"rl_agent": eval_rl.ko_aggregate(results)},
        "by_ticker": {"rl_agent": eval_rl.ko_aggregate_by_ticker(results)},
        "by_timeframe": {"rl_agent": eval_rl.ko_aggregate_by_timeframe(results)},
        "series_count": len(results),
    }


def _make_eval_dir(tmp_path, *, fee_gross_inf=False, omit=None):
    """Legt runs/a29_fixture/eval mit allen Pflichtartefakten an."""
    eval_dir = tmp_path / "runs" / "a29_fixture" / "eval"
    eval_dir.mkdir(parents=True)

    test_results = [
        _fake_result("NVDA", "1Hour", [
            _trade(0, "knockout", -210.0, -200.0, fees=10.0, knockout=True),
            _trade(1, "close", 40.0, 60.0),
        ], total_return=-0.05, max_drawdown=0.30),
        _fake_result("GOOG", "1Hour", [
            _trade(1, "close", -10.0, 10.0),
        ], total_return=0.01, max_drawdown=0.10),
        _fake_result("V", "15Min", [
            _trade(2, "close", 5.0, 25.0),
        ], total_return=0.02, max_drawdown=0.08),
        _fake_result("MSFT", "1Hour", [
            _trade(3, "mid_target", 90.0, 110.0),
        ], total_return=0.07, max_drawdown=0.06),
    ]
    oot_results = [
        _fake_result("AAPL", "1Hour", [
            _trade(3, "mid_target", 100.0, 120.0),
            _trade(0, "knockout", -210.0, -200.0, fees=10.0, knockout=True),
            _trade(1, "eod", -20.0, 0.0, holding=9),
        ], total_return=0.10, max_drawdown=0.20),
        _fake_result("AMZN", "15Min", [
            _trade(2, "be_stop", -5.0, 15.0),
            _trade(3, "mid_target", 50.0, 70.0),
        ], total_return=0.03, max_drawdown=0.12),
        _fake_result("AAPL", "15Min", [
            _trade(2, "close", 10.0, 30.0),
        ], total_return=0.04, max_drawdown=0.09),
        _fake_result("AMZN", "1Hour", [
            _trade(0, "eod", 0.0, 20.0, holding=1),
        ], total_return=-0.01, max_drawdown=0.05),
    ]
    metrics = {
        "run_name": "a29_fixture",
        "env_type": "ko",
        "profiles": ["ml4t"],
        "timeframes": ["1Hour"],
        "oot_tickers": ["AAPL", "AMZN"],
        "initial_cash": 10000.0,
        "cert_leverages": [22.0, 30.0, 60.0, 80.0],
        "a29_ratio": True,
        "splits": {
            "test": _split_block(test_results),
            "oot": _split_block(oot_results),
        },
    }
    if fee_gross_inf:
        metrics["splits"]["oot"]["aggregate"]["rl_agent"]["fee_to_gross"] = float("inf")
        metrics["splits"]["oot"]["by_ticker"]["rl_agent"]["AAPL"]["fee_to_gross"] = float("inf")
    (eval_dir / "eval_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    (eval_dir / "eval_report.md").write_text("# eval\n", encoding="utf-8")
    for split in ("test", "oot"):
        (eval_dir / f"by_ticker_{split}.csv").write_text("ticker,net_pnl_usd\n", encoding="utf-8")
        (eval_dir / f"by_timeframe_{split}.csv").write_text("timeframe,net_pnl_usd\n", encoding="utf-8")
        trades = {"test": test_results, "oot": oot_results}[split]
        zeilen = ["ticker,timeframe,exit_idx,net_pnl_usd"]
        idx = 0
        for res in trades:
            for trade in res["trades"]:
                idx += 1
                zeilen.append(f"{res['ticker']},{res['timeframe']},{idx},{trade['net_pnl_usd']}")
        (eval_dir / f"trades_{split}_rl_agent.csv").write_text(
            "\n".join(zeilen) + "\n", encoding="utf-8")
    if omit:
        (eval_dir / omit).unlink()
    return eval_dir, metrics


def _run(tmp_path, eval_dir):
    out_md = tmp_path / "reports" / "a29_report.md"
    out_png = tmp_path / "reports" / "a29_comparison.png"
    ergebnis = gen.generate_a29_report(
        eval_dirs=[str(eval_dir)], out_md=str(out_md), out_png=str(out_png))
    return ergebnis, out_md, out_png


def test_t2960_happy_path_panel_und_dpi(tmp_path):
    """T29.60: MD+PNG entstehen; PNG 300 DPI (±1), 3 Panels, $-Achsen."""
    eval_dir, _ = _make_eval_dir(tmp_path)
    ergebnis, out_md, out_png = _run(tmp_path, eval_dir)
    assert ergebnis["complete"] is True
    assert ergebnis["missing"] == []
    assert out_md.is_file() and out_png.is_file() and out_png.stat().st_size > 0
    assert ergebnis["panel_count"] == 3
    with Image.open(out_png) as bild:
        dpi = bild.info.get("dpi", (0, 0))
    assert dpi[0] == pytest.approx(300, abs=1)
    assert dpi[1] == pytest.approx(300, abs=1)
    assert any("$" in label for label in ergebnis["axes_labels"])


def test_t2961_berichtsvollstaendigkeit_inhalt(tmp_path):
    """T29.61: Pflichtabschnitte/-tabellen (Ausgangslage … Lücken) vorhanden."""
    eval_dir, _ = _make_eval_dir(tmp_path)
    _, out_md, _ = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    for marker in ("Ausgangslage", "Kernergebnisse", "Vergleich 1Hour vs. 15Min",
                   "Out-of-Ticker", "AAPL", "AMZN", "Einordnung NVDA/GOOG/V",
                   "NVDA", "GOOG", "| V |", "Closed/Open je Ticker",
                   "closed_trade_count", "open_at_end_count", "Luecken"):
        assert marker in text, marker
    # OOT-Zeilen mit Zahlen statt Gedankenstrichen (Fixture vollständig).
    assert "| AAPL | 2 |" in text
    assert "| AMZN | 2 |" in text


def test_t2962_unvollstaendigkeit_statt_scheitern(tmp_path):
    """T29.62: fehlendes Artefakt → UNVOLLSTÄNDIG + Pfad + „–“ statt 0/Erfindung."""
    eval_dir, _ = _make_eval_dir(tmp_path, omit="by_ticker_oot.csv")
    ergebnis, out_md, out_png = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    assert ergebnis["complete"] is False
    assert "UNVOLLSTÄNDIG" in text
    assert "by_ticker_oot.csv" in text
    assert "–" in text
    assert out_png.is_file()

    # Komplett leerer Eingang: Bericht statt Abbruch, alle Zahlen „–“.
    leer = tmp_path / "leer"
    leer.mkdir()
    out_md2 = tmp_path / "reports" / "leer.md"
    out_png2 = tmp_path / "reports" / "leer.png"
    ergebnis2 = gen.generate_a29_report(
        eval_dirs=[str(leer)], out_md=str(out_md2), out_png=str(out_png2))
    text2 = out_md2.read_text(encoding="utf-8")
    assert ergebnis2["complete"] is False and "UNVOLLSTÄNDIG" in text2
    assert "eval_metrics.json" in text2 and "–" in text2


def test_t2963_exit_mapping_und_inf_darstellung(tmp_path):
    """T29.63: Exit-Mapping mit Summenprobe; fee_to_gross=Inf wird zu n/a."""
    eval_dir, metrics = _make_eval_dir(tmp_path, fee_gross_inf=True)
    _, out_md, _ = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    # OOT-Aggregat: 2× mid_target, 1× be_stop, 1× knockout, 2× eod.
    agg = metrics["splits"]["oot"]["aggregate"]["rl_agent"]
    counts = gen._mapped_exit_counts(agg)
    assert counts == {"MID_EXIT": 2, "BE_STOP": 1, "KNOCK_OUT": 1, "END_OPEN": 2}
    for label, anzahl in counts.items():
        assert f"| {label} | {anzahl} |" in text
    assert "n/a" in text
    assert re.search(r"\binf\b", text, flags=re.IGNORECASE) is None


def _hashes(eval_dir):
    ergebnis = {}
    for pfad in sorted(eval_dir.rglob("*")):
        if pfad.is_file():
            ergebnis[str(pfad)] = hashlib.sha256(pfad.read_bytes()).hexdigest()
    return ergebnis


def test_t2964_read_only_und_determinismus(tmp_path):
    """T29.64: Eingaben-Hashes gleich nach Lauf; MD bei Wiederholung identisch."""
    eval_dir, _ = _make_eval_dir(tmp_path)
    hashes_vorher = _hashes(eval_dir)
    _, out_md, _ = _run(tmp_path, eval_dir)
    md1 = out_md.read_bytes()
    assert _hashes(eval_dir) == hashes_vorher
    _, out_md, _ = _run(tmp_path, eval_dir)
    assert out_md.read_bytes() == md1
    assert _hashes(eval_dir) == hashes_vorher


def test_t2965_keine_schein_genauigkeit(tmp_path):
    """T29.65: Mechanik-Text + Nenner (series_count/trade_count) statt nur %."""
    eval_dir, _ = _make_eval_dir(tmp_path)
    _, out_md, _ = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    assert "Verteilung ≠ Kausalität" in text
    assert "series_count" in text and "trade_count" in text
    # Nenner als Zahlen in den Tabellen (OOT: 4 Serien, 6 Trades; Test: 4/5).
    assert "| AAPL | 2 | 4 |" in text
    assert "6 Trades" in text or "| 1Hour | 2 |" in text
