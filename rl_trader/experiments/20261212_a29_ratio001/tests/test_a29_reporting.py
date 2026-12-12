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


def _write_eval_run(runs_root, run_name, results_by_split, timeframes):
    """Schreibt einen vollständigen Eval-Ordner (Splits val/test/oot) unter runs_root."""
    eval_dir = runs_root / run_name / "eval"
    eval_dir.mkdir(parents=True)
    metrics = {
        "run_name": run_name,
        "env_type": "ko",
        "profiles": ["ml4t"],
        "timeframes": list(timeframes),
        "oot_tickers": ["AAPL", "AMZN"],
        "initial_cash": 10000.0,
        "cert_leverages": [22.0, 30.0, 60.0, 80.0],
        "a29_ratio": True,
        "splits": {split: _split_block(results)
                   for split, results in results_by_split.items()},
    }
    (eval_dir / "eval_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    (eval_dir / "eval_report.md").write_text("# eval\n", encoding="utf-8")
    for split, results in results_by_split.items():
        (eval_dir / f"by_ticker_{split}.csv").write_text("ticker,net_pnl_usd\n", encoding="utf-8")
        (eval_dir / f"by_timeframe_{split}.csv").write_text("timeframe,net_pnl_usd\n", encoding="utf-8")
        zeilen = ["ticker,timeframe,exit_idx,net_pnl_usd,fees_usd,gross_pnl_usd"]
        pserien = ["ticker,timeframe,total_return,gross_pnl_usd,fees_usd,net_pnl_usd"]
        idx = 0
        for res in results:
            pserien.append(
                f"{res['ticker']},{res['timeframe']},0,"
                f"{res['gross_pnl_usd']},{res['fees_usd']},{res['net_pnl_usd']}")
            for trade in res["trades"]:
                idx += 1
                zeilen.append(
                    f"{res['ticker']},{res['timeframe']},{idx},"
                    f"{trade['net_pnl_usd']},{trade['fees_usd']},{trade['gross_pnl_usd']}")
        (eval_dir / f"trades_{split}_rl_agent.csv").write_text(
            "\n".join(zeilen) + "\n", encoding="utf-8")
        (eval_dir / f"per_series_{split}_rl_agent.csv").write_text(
            "\n".join(pserien) + "\n", encoding="utf-8")
    return eval_dir, metrics


def _make_eval_dir(tmp_path, *, fee_gross_inf=False, omit=None):
    """Legt runs/a29_fixture/eval mit allen Pflichtartefakten (val/test/oot) an."""
    eval_dir = tmp_path / "runs" / "a29_fixture" / "eval"
    eval_dir.mkdir(parents=True, exist_ok=True)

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
            "val": _split_block(test_results[:2]),
            "test": _split_block(test_results),
            "oot": _split_block(oot_results),
        },
    }
    if fee_gross_inf:
        # Konsolidiert (Review K1) wird fee_to_gross aus Summen neu gerechnet:
        # Gesamt-Gross 0 bei Gebühren > 0 ergibt den Inf-Fall ehrlich.
        oot = metrics["splits"]["oot"]
        oot["aggregate"]["rl_agent"]["gross_pnl_usd"] = 0.0
        oot["aggregate"]["rl_agent"]["fee_to_gross"] = float("inf")
        for art in ("by_ticker", "by_timeframe"):
            for agg in oot[art]["rl_agent"].values():
                agg["gross_pnl_usd"] = 0.0
                agg["fee_to_gross"] = float("inf")
    (eval_dir / "eval_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    (eval_dir / "eval_report.md").write_text("# eval\n", encoding="utf-8")
    alle = {"val": test_results[:2], "test": test_results, "oot": oot_results}
    for split, trades in alle.items():
        (eval_dir / f"by_ticker_{split}.csv").write_text("ticker,net_pnl_usd\n", encoding="utf-8")
        (eval_dir / f"by_timeframe_{split}.csv").write_text("timeframe,net_pnl_usd\n", encoding="utf-8")
        zeilen = ["ticker,timeframe,exit_idx,net_pnl_usd,fees_usd,gross_pnl_usd"]
        pserien = ["ticker,timeframe,total_return,gross_pnl_usd,fees_usd,net_pnl_usd"]
        idx = 0
        for res in trades:
            pserien.append(
                f"{res['ticker']},{res['timeframe']},0,"
                f"{res['gross_pnl_usd']},{res['fees_usd']},{res['net_pnl_usd']}")
            for trade in res["trades"]:
                idx += 1
                zeilen.append(
                    f"{res['ticker']},{res['timeframe']},{idx},"
                    f"{trade['net_pnl_usd']},{trade['fees_usd']},{trade['gross_pnl_usd']}")
        (eval_dir / f"trades_{split}_rl_agent.csv").write_text(
            "\n".join(zeilen) + "\n", encoding="utf-8")
        (eval_dir / f"per_series_{split}_rl_agent.csv").write_text(
            "\n".join(pserien) + "\n", encoding="utf-8")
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
                   "closed_trade_count", "open_at_end_count", "Lücken"):
        assert marker in text, marker
    # OOT-Zeilen mit Zahlen statt Gedankenstrichen (Fixture vollständig).
    assert "| AAPL | 2 |" in text
    assert "| AMZN | 2 |" in text
    # G1: Umlaute durchgezogen, keine ASCII-Transliteration im deutschen Text.
    assert "Verhältnis" in text and "Gebühren" in text
    for transliteration in ("Gebuehren", "Verhaeltnis", "vollstaendig", "Luecken"):
        assert transliteration not in text, transliteration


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
    # M5 (geschärft): Exit-Tabelle zeigt „–" statt erfundener Nullen.
    assert "| MID_EXIT | – |" in text2
    assert "| BE_STOP | – |" in text2
    assert "| KNOCK_OUT | – |" in text2
    assert "| END_OPEN | – |" in text2
    assert "| MID_EXIT | 0 |" not in text2


def test_t2963_exit_mapping_und_inf_darstellung(tmp_path):
    """T29.63: Exit-Mapping mit Summenprobe; Sonstige separat; Inf wird zu n/a."""
    eval_dir, metrics = _make_eval_dir(tmp_path, fee_gross_inf=True)
    ergebnis, out_md, _ = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    # OOT-Aggregat: 2× mid_target, 1× be_stop, 1× knockout, 2× eod, 1× close.
    agg = metrics["splits"]["oot"]["aggregate"]["rl_agent"]
    counts = gen._mapped_exit_counts(agg)
    assert counts == {"MID_EXIT": 2, "BE_STOP": 1, "KNOCK_OUT": 1,
                      "END_OPEN": 2, "SONSTIGE": 1}
    assert gen._other_exit_reasons(agg) == {"close": 1}
    for label in ("MID_EXIT", "BE_STOP", "KNOCK_OUT", "END_OPEN"):
        assert f"| {label} | {counts[label]} |" in text
    # M2: unbekannter Grund als eigene Kategorie ausgewiesen, nicht verschluckt.
    assert "| SONSTIGE (close) | 1 |" in text
    assert gen.format_fee_to_gross(float("inf")) == "n/a"
    assert "n/a" in text
    assert re.search(r"\binf\b", text, flags=re.IGNORECASE) is None
    # M2: Panel 3 hat getrennte Beschriftungen für Exits und Hebel-Anteile.
    assert "Trades (Anzahl)" in ergebnis["axes_labels"]
    assert "Schein-Anteil %" in ergebnis["axes_labels"]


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


def test_t2966_korruptes_json_wird_fehlstelle(tmp_path):
    """G3: korruptes eval_metrics.json → Fehlstelle im Bericht, kein Traceback."""
    eval_dir, _ = _make_eval_dir(tmp_path)
    (eval_dir / "eval_metrics.json").write_text("{kaputt", encoding="utf-8")
    ergebnis, out_md, out_png = _run(tmp_path, eval_dir)
    text = out_md.read_text(encoding="utf-8")
    assert ergebnis["complete"] is False
    assert any("eval_metrics.json" in eintrag and "korrupt" in eintrag.lower()
               for eintrag in ergebnis["missing"])
    assert "UNVOLLSTÄNDIG" in text
    assert out_png.is_file()


def _tf_results(tf, trades_by_ticker):
    return [
        _fake_result(ticker, tf, trades, total_return=0.01, max_drawdown=0.05)
        for ticker, trades in trades_by_ticker
    ]


def test_t2967_multi_run_happy_path_je_tf(tmp_path):
    """K1/M3/M4: zwei Läufe (je ein TF, Splits val/test/oot) → vollständig.

    Beide Ordner werden aggregiert (keiner als Fehlstelle), 1Hour/15Min
    getrennt ausgewiesen, Datenquellen je TF benannt, Panel 2 je
    (Ticker, TF)-Gruppe.
    """
    runs_root = tmp_path / "runs"
    trenner_1h = [
        _trade(0, "close", 10.0, 30.0),
    ]
    trenner_15m = [
        _trade(1, "eod", -20.0, 0.0, holding=3),
    ]
    test_1h = _tf_results("1Hour", [
        ("AAPL", [_trade(0, "close", 10.0, 30.0)]),
        ("NVDA", [_trade(3, "mid_target", 90.0, 110.0)]),
    ])
    test_15m = _tf_results("15Min", [
        ("AAPL", [_trade(1, "eod", -20.0, 0.0, holding=3)]),
        ("AMZN", [_trade(2, "close", 60.0, 80.0)]),
    ])
    oot_1h = _tf_results("1Hour", [
        ("AAPL", [_trade(3, "mid_target", 100.0, 120.0)]),
        ("AMZN", [_trade(0, "knockout", -210.0, -200.0, fees=10.0, knockout=True)]),
    ])
    oot_15m = _tf_results("15Min", [
        ("AAPL", [_trade(1, "close", 15.0, 35.0)]),
        ("AMZN", [_trade(2, "be_stop", -5.0, 15.0)]),
    ])
    dir_1h, _ = _write_eval_run(
        runs_root, "a29_run_1h",
        {"val": _tf_results("1Hour", [("NVDA", trenner_1h)]),
         "test": test_1h, "oot": oot_1h}, ["1Hour"])
    dir_15m, _ = _write_eval_run(
        runs_root, "a29_run_15m",
        {"val": _tf_results("15Min", [("NVDA", trenner_15m)]),
         "test": test_15m, "oot": oot_15m}, ["15Min"])

    out_md = tmp_path / "reports" / "a29_report.md"
    out_png = tmp_path / "reports" / "a29_comparison.png"
    ergebnis = gen.generate_a29_report(
        eval_dirs=[str(dir_1h), str(dir_15m)],
        out_md=str(out_md), out_png=str(out_png))
    text = out_md.read_text(encoding="utf-8")

    # K1: vollständig, kein Ordner als Fehlstelle, Quellen je TF benannt.
    assert ergebnis["complete"] is True
    assert ergebnis["missing"] == []
    assert ergebnis["not_evaluated"] == []
    assert "a29_run_1h" in text and "a29_run_15m" in text
    assert "| 1Hour |" in text and "| 15Min |" in text
    # Getrennte TF-Summen im Test-Split: 1Hour Netto +100, 15Min Netto +40.
    assert "| 1Hour | 2 | 2 | 100 |" in text
    assert "| 15Min | 2 | 2 | 40 |" in text

    # M3: Panel 2 je (Ticker, TF) aus dem OOT-per_series der beiden Läufe.
    panel2 = {eintrag["label"]: eintrag for eintrag in ergebnis["panel2"]}
    assert set(panel2) == {"AAPL/1Hour", "AMZN/1Hour", "AAPL/15Min", "AMZN/15Min"}
    assert panel2["AAPL/1Hour"]["net"] == pytest.approx(100.0)
    assert panel2["AMZN/1Hour"]["net"] == pytest.approx(-210.0)
    assert panel2["AAPL/15Min"]["net"] == pytest.approx(15.0)
    assert panel2["AMZN/15Min"]["net"] == pytest.approx(-5.0)


def test_t2968_erwartete_splits_und_panel1_je_serie(tmp_path):
    """M4: fehlender Split (Datei oder JSON) → Fehlstelle. K2: Panel 1 je Serie."""
    # M4a: Pflichtdatei eines erwarteten Splits fehlt.
    eval_dir, _ = _make_eval_dir(tmp_path, omit="by_timeframe_val.csv")
    ergebnis, _, _ = _run(tmp_path, eval_dir)
    assert ergebnis["complete"] is False
    assert any("by_timeframe_val.csv" in eintrag for eintrag in ergebnis["missing"])

    # M4b: Split fehlt in eval_metrics.json selbst.
    eval_dir2, metrics2 = _make_eval_dir(tmp_path / "zwei")
    del metrics2["splits"]["val"]
    (eval_dir2 / "eval_metrics.json").write_text(json.dumps(metrics2), encoding="utf-8")
    ergebnis2, _, _ = _run(tmp_path / "zwei", eval_dir2)
    assert ergebnis2["complete"] is False
    assert any("val" in eintrag and "fehlt" in eintrag for eintrag in ergebnis2["missing"])

    # K2: kumuliertes Netto je Serie (Ticker/TF), keine verketteten Accounts.
    eval_dir3, _ = _make_eval_dir(tmp_path / "drei")
    ergebnis3, _, _ = _run(tmp_path / "drei", eval_dir3)
    kurven = ergebnis3["series_curves"]
    assert kurven["AAPL/1Hour"]["final"] == pytest.approx(-130.0)
    assert kurven["AAPL/1Hour"]["points"] == [(0, 0.0), (1, 100.0), (2, -110.0), (3, -130.0)]
    # AMZN/1Hour ist eine eigene Serie (ein eod-Trade mit Netto 0), kein Anschluss.
    assert kurven["AMZN/1Hour"]["final"] == pytest.approx(0.0)
    assert kurven["AMZN/1Hour"]["points"][0] == (0, 0.0)
    assert kurven["AAPL/15Min"]["final"] == pytest.approx(10.0)
    assert kurven["AMZN/15Min"]["final"] == pytest.approx(45.0)
    assert "kumuliertes Netto je Serie $" in ergebnis3["axes_labels"]
