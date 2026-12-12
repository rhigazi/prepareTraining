"""A31: C1-Auswertung test/oot (T31.01–T31.30).

Synthetische Fixtures wie in test_a29_reporting (keine echten Läufe);
Hand-/Formel-Erwartungswerte aus dem A31-Plan. Der Generator ist
read-only gegenüber den Eingaben (runs/ nur lesend).
"""
from __future__ import annotations

import json
import re

import pytest

import generate_a29_report as gen
from test_a29_reporting import _split_block, _write_eval_run
from test_eval_a29 import _fake_result, _trade


def _res(ticker, tf, trades, total_return=0.01, max_drawdown=0.05):
    return _fake_result(ticker, tf, trades,
                        total_return=total_return, max_drawdown=max_drawdown)


def _dummy(tf):
    return _res("NVDA", tf, [_trade(3, "close", 10.0, 30.0, holding=2)])


def _make_run(tmp_path, name, tf, results_by_split, a29_ratio=True):
    """Vollständiger Eval-Ordner für einen einstufigen Lauf (val/test/oot)."""
    runs_root = tmp_path / "runs"
    splits = {}
    for split in ("val", "test", "oot"):
        splits[split] = list(results_by_split.get(split) or [_dummy(tf)])
    eval_dir, _metrics = _write_eval_run(runs_root, name, splits, [tf])
    if not a29_ratio:
        pfad = eval_dir / "eval_metrics.json"
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        daten["a29_ratio"] = False
        pfad.write_text(json.dumps(daten), encoding="utf-8")
    return eval_dir


def _generate(tmp_path, eval_dirs):
    out_md = tmp_path / "reports" / "a29_report.md"
    out_png = tmp_path / "reports" / "a29_comparison.png"
    ergebnis = gen.generate_a29_report(
        eval_dirs=[str(p) for p in eval_dirs],
        out_md=str(out_md), out_png=str(out_png))
    text = out_md.read_text(encoding="utf-8") if out_md.is_file() else ""
    return ergebnis, text, out_md, out_png


def _cell(ergebnis, split, tf, ticker):
    return ergebnis["a31_cells"][f"{split}|{tf}|{ticker}"]


def _hints_text(ergebnis):
    return "\n".join(ergebnis.get("a31_hints") or [])


def _make_rich_run(tmp_path, name, tf, results_by_split):
    """Wie _make_run, aber mit vollständigen trades_/per_series_-CSVs.

    Alle Serien einer Split-Liste haben den Lauf-Timeframe (disjunkt),
    damit by_ticker-Zellen-Summen zum by_timeframe-Aggregat passen.
    """
    runs_root = tmp_path / "runs"
    splits = {}
    for split in ("val", "test", "oot"):
        splits[split] = list(results_by_split.get(split) or [_dummy(tf)])
    eval_dir, _metrics = _write_eval_run(runs_root, name, splits, [tf])
    # trades_/per_series_ mit allen für Gegenproben nötigen Spalten ersetzen.
    for split, results in splits.items():
        zeilen = ["ticker,timeframe,exit_idx,net_pnl_usd,gross_pnl_usd,fees_usd,"
                  "holding_bars,exit_reason,cert_idx,leverage,knockout"]
        for res in results:
            for n, trade in enumerate(res["trades"], start=1):
                zeilen.append(
                    f"{res['ticker']},{res['timeframe']},{n},"
                    f"{trade['net_pnl_usd']},{trade['gross_pnl_usd']},"
                    f"{trade['fees_usd']},{trade['holding_bars']},"
                    f"{trade['exit_reason']},{trade['cert_idx']},"
                    f"{trade['leverage']},{trade['knockout']}")
        (eval_dir / f"trades_{split}_rl_agent.csv").write_text(
            "\n".join(zeilen) + "\n", encoding="utf-8")
        pserien = ["split,method,ticker,timeframe,total_return,max_drawdown,"
                   "trade_count,win_rate,avg_holding_bars,gross_pnl_usd,"
                   "fees_usd,net_pnl_usd,ko_count,ko_rate"]
        for res in results:
            trades = res["trades"]
            n = len(trades)
            win = (sum(1 for t in trades if t["net_pnl_usd"] > 0) / n) if n else 0.0
            hold = (sum(t["holding_bars"] for t in trades) / n) if n else 0.0
            pserien.append(
                f"{split},rl_agent,{res['ticker']},{res['timeframe']},"
                f"{res['total_return']},{res['max_drawdown']},{n},{win},{hold},"
                f"{res['gross_pnl_usd']},{res['fees_usd']},"
                f"{res['net_pnl_usd']},{res['ko_count']},"
                f"{(res['ko_count'] / n) if n else 0.0}")
        (eval_dir / f"per_series_{split}_rl_agent.csv").write_text(
            "\n".join(pserien) + "\n", encoding="utf-8")
    return eval_dir


def _e1_result():
    """E1 = test/1Hour/NVDA (Plan): Gross −20, Fees 80, Net −100, Win 0.5, Hold 5."""
    return _res("NVDA", "1Hour", [
        _trade(3, "knockout", -220.0, -200.0, fees=20.0, holding=2, knockout=True),
        _trade(3, "mid_target", 100.0, 120.0, fees=20.0, holding=4),
        _trade(3, "close", 40.0, 60.0, fees=20.0, holding=6),
        _trade(3, "close", -20.0, 0.0, fees=20.0, holding=8),
    ], total_return=-0.05, max_drawdown=0.30)


def _e2_result():
    """E2 = oot/15Min/AMZN (Plan): Gross 105, Fees 60, Net 45, Win 1/3, Hold 5."""
    return _res("AMZN", "15Min", [
        _trade(2, "be_stop", -5.0, 15.0, fees=20.0, holding=3),
        _trade(3, "mid_target", 50.0, 70.0, fees=20.0, holding=5),
        _trade(3, "eod", 0.0, 20.0, fees=20.0, holding=7),
    ], total_return=0.03, max_drawdown=0.12)


def _canonical_e1_e2(tmp_path):
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_e1_result()],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    d2 = _make_rich_run(tmp_path, "a29_c1_15m", "15Min", {
        "oot": [_e2_result()],
        "test": [_res("NVDA", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    return d1, d2


def _abschnitt(text, anfang, ende=None):
    start = text.index(anfang)
    if ende is None:
        return text[start:]
    return text[start:text.index(ende, start)]


# ---------------------------------------------------------------------------
# Paket 1 (T31.01–T31.06): Zellmatrix-Ableitung
# ---------------------------------------------------------------------------

def test_t3101_disjunkte_tf_zellen_und_c0_filter(tmp_path):
    """T31.01: test/NVDA je TF getrennt (+100 / −40), kein +60; C0 (+999) ignoriert."""
    d1 = _make_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 100.0, 120.0, holding=2)])]})
    d2 = _make_run(tmp_path, "a29_c1_15m", "15Min", {
        "test": [_res("NVDA", "15Min", [_trade(3, "close", -40.0, -20.0, holding=2)])]})
    d0 = _make_run(tmp_path, "a29_c0_1h", "1Hour", {
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 999.0, 1019.0, holding=2)])]},
        a29_ratio=False)
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1, d2, d0])
    assert _cell(ergebnis, "test", "1Hour", "NVDA")["net_pnl_usd"] == pytest.approx(100.0)
    assert _cell(ergebnis, "test", "15Min", "NVDA")["net_pnl_usd"] == pytest.approx(-40.0)
    # Kein vermischter TF-Wert +60 in einer der beiden Zellen.
    assert _cell(ergebnis, "test", "1Hour", "NVDA")["net_pnl_usd"] != pytest.approx(60.0)
    assert _cell(ergebnis, "test", "15Min", "NVDA")["net_pnl_usd"] != pytest.approx(60.0)
    # Der C0-Lauf wird als Hinweis gelistet, nicht still summiert.
    assert "a29_c0_1h" in _hints_text(ergebnis)


def test_t3102_fehlende_zelle_ist_luecke(tmp_path):
    """T31.02: Lauf ohne test/GOOG → Zelle leer (keine 0), Lücke nennt Split/Ticker."""
    d1 = _make_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])]})
    ergebnis, text, _md, _png = _generate(tmp_path, [d1])
    zelle = _cell(ergebnis, "test", "1Hour", "GOOG")
    assert zelle == {}
    assert zelle.get("net_pnl_usd") is None  # ausdrücklich nicht 0
    assert "test/1Hour/GOOG" in _hints_text(ergebnis)
    assert "test/1Hour/GOOG" in text  # Lückenabschnitt im Bericht


def test_t3103_ticker_vollstaendigkeit_und_oot_im_testpool(tmp_path):
    """T31.03: test-Pool vollständig in _ordered_tickers-Reihenfolge; AAPL im test sichtbar."""
    ticker_werte = {}
    results = []
    for ticker in ("DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"):
        results.append(_res(ticker, "1Hour",
                            [_trade(3, "close", 10.0, 30.0, holding=2)]))
        ticker_werte[ticker] = 10.0
    results.append(_res("AAPL", "1Hour",
                        [_trade(3, "close", 70.0, 90.0, holding=2)]))
    d1 = _make_run(tmp_path, "a29_c1_1h", "1Hour", {"test": results})
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1])
    # Alle 7 Pool-Ticker + AAPL als test-Zellen vorhanden (nicht verworfen).
    for ticker in ("DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V", "AAPL"):
        assert _cell(ergebnis, "test", "1Hour", ticker) != {}, ticker
    assert _cell(ergebnis, "test", "1Hour", "AAPL")["net_pnl_usd"] == pytest.approx(70.0)
    # Reihenfolge = _ordered_tickers: PREFERRED (AAPL,NVDA,GOOG,V,MSFT) voran, Rest alpha.
    keys = [k for k in ergebnis["a31_cells"] if k.startswith("test|1Hour|")]
    reihenfolge = [k.split("|")[-1] for k in keys]
    erwartet = ["AAPL", "NVDA", "GOOG", "V", "MSFT", "DIA", "JNJ", "JPM"]
    assert [t for t in reihenfolge if t in erwartet] == erwartet
    assert "OOT-Ticker im test-Pool" in _hints_text(ergebnis)
    assert "AAPL" in _hints_text(ergebnis)


def test_t3104_return_maxdd_gewichtung(tmp_path):
    """T31.04: series_count-gewichtete Mittel (2.50 % / 15.00 %), Worst = Maximum (20 %)."""
    da = _make_run(tmp_path, "a29_c1_1h_a", "1Hour", {
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)],
                      total_return=0.10, max_drawdown=0.20)]})
    db = _make_run(tmp_path, "a29_c1_1h_b", "1Hour", {
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)],
                      total_return=-0.05, max_drawdown=0.10)]})
    ergebnis, _text, _md, _png = _generate(tmp_path, [da, db])
    zelle = _cell(ergebnis, "test", "1Hour", "NVDA")
    assert zelle["series_count"] == 2
    assert zelle["mean_return"] == pytest.approx(0.025)          # 2.50 %
    assert zelle["mean_max_drawdown"] == pytest.approx(0.15)     # 15.00 %
    assert zelle["worst_max_drawdown"] == pytest.approx(0.20)    # 20.00 %
    assert f"{zelle['mean_return'] * 100:.2f} %" == "2.50 %"


def test_t3105_hold_win_ko_gewichtung(tmp_path):
    """T31.05: ØHold 5.0 Bars, Winrate 0.40, KO-Rate 3/10 = 0.30 (trade_count-gewichtet)."""
    trades_a = [
        _trade(3, "knockout", -210.0, -200.0, fees=10.0, holding=2, knockout=True),
        _trade(3, "close", 10.0, 30.0, holding=2),
        _trade(3, "close", 10.0, 30.0, holding=2),
        _trade(3, "close", -10.0, 10.0, holding=2),
    ]
    trades_b = [
        _trade(3, "knockout", -210.0, -200.0, fees=10.0, holding=7, knockout=True),
        _trade(3, "knockout", -210.0, -200.0, fees=10.0, holding=7, knockout=True),
        _trade(3, "close", 10.0, 30.0, holding=7),
        _trade(3, "close", 10.0, 30.0, holding=7),
        _trade(3, "close", -10.0, 10.0, holding=7),
        _trade(3, "close", -10.0, 10.0, holding=7),
    ]
    da = _make_run(tmp_path, "a29_c1_1h_a", "1Hour", {
        "test": [_res("NVDA", "1Hour", trades_a)]})
    db = _make_run(tmp_path, "a29_c1_1h_b", "1Hour", {
        "test": [_res("NVDA", "1Hour", trades_b)]})
    ergebnis, _text, _md, _png = _generate(tmp_path, [da, db])
    zelle = _cell(ergebnis, "test", "1Hour", "NVDA")
    assert zelle["trade_count"] == 10
    assert zelle["avg_holding_bars"] == pytest.approx(5.0)
    assert zelle["win_rate"] == pytest.approx(0.40)
    assert zelle["ko_count"] == 3
    assert zelle["ko_rate"] == pytest.approx(0.30)


def test_t3106_summenprobe_closed_open(tmp_path):
    """T31.06: closed+open=trade ok; sonst Hinweis, gespeicherte Werte unverändert."""
    trades = [
        _trade(3, "close", 10.0, 30.0, holding=2),
        _trade(3, "close", 10.0, 30.0, holding=2),
        _trade(3, "eod", -20.0, 0.0, holding=2),
    ]
    d1 = _make_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_res("NVDA", "1Hour", trades)]})
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1])
    zelle = _cell(ergebnis, "test", "1Hour", "NVDA")
    assert (zelle["closed_trade_count"], zelle["open_at_end_count"],
            zelle["trade_count"]) == (2, 1, 3)
    assert "closed_trade_count+open_at_end_count" not in _hints_text(ergebnis)

    # Verfälschte trade_count (4 statt 3) in der JSON-Zelle: Probe schlägt an.
    pfad = d1 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["splits"]["test"]["by_ticker"]["rl_agent"]["NVDA"]["trade_count"] = 4
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, text2, _md2, _png2 = _generate(tmp_path, [d1])
    zelle2 = _cell(ergebnis2, "test", "1Hour", "NVDA")
    assert "Summenprobe fehlgeschlagen" in _hints_text(ergebnis2)
    assert "closed_trade_count+open_at_end_count" in _hints_text(ergebnis2)
    assert "test/1Hour/NVDA" in _hints_text(ergebnis2)
    assert "Summenprobe fehlgeschlagen" in text2
    # Gespeicherte Werte bleiben unverändert sichtbar (keine Korrektur auf 3).
    assert zelle2["trade_count"] == 4
    assert zelle2["closed_trade_count"] == 2
    assert zelle2["open_at_end_count"] == 1


# ---------------------------------------------------------------------------
# Paket 2 (T31.07–T31.12): Kennzahlenmatrix + Quellen-Legende
# ---------------------------------------------------------------------------

def test_t3107_matrix_e1_handwerte(tmp_path):
    """T31.07: E1 Gross −20 / Fees 80 / Net −100, Fee/Gross 4.00 + Fußnote, Raten/Schein."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    test_block = _abschnitt(text, "A31-Kennzahlenmatrix (test)",
                            "A31-Kennzahlenmatrix (oot)")
    assert "| 1Hour | NVDA | 1 | 4 | -100.00 | -20.00 | 80.00 | 4.00 | 4 | 0 |" in test_block
    assert ("| 1Hour | NVDA | -5.00 % | 30.00 % | 30.00 % | 0.500 | 5.0 | 1 | "
            "0.250 | 1 | 0 | 0/0/0/4 | "
            "0.00/0.00/0.00/100.00 % (Nenner 4) |") in test_block
    # G1 (Rücklauf): die Fee/Gross-Fußnote steht nur EINMAL im Bericht –
    # nach allen Split-Blöcken, hier im oot-/Aggregat-Übergang.
    oot_block = _abschnitt(text, "A31-Kennzahlenmatrix (oot)",
                           "A31 Split×TF-Aggregate")
    assert "Gross ≤ 0" in oot_block
    assert "nicht interpretierbar" in oot_block
    assert text.count("Hinweis zu Fee/Gross: Bei Gross ≤ 0") == 1


def test_t3108_matrix_e2_handwerte(tmp_path):
    """T31.08: E2 Gross 105 / Fees 60 / Net 45, Fee/Gross 0.57, Win 0.333, Hold 5.0."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    oot_block = _abschnitt(text, "A31-Kennzahlenmatrix (oot)",
                           "A31 Split×TF-Aggregate")
    assert "| 15Min | AMZN | 1 | 3 | 45.00 | 105.00 | 60.00 | 0.57 | 2 | 1 |" in oot_block
    assert ("| 15Min | AMZN | 3.00 % | 12.00 % | 12.00 % | 0.333 | 5.0 | 0 | "
            "0.000 | 1 | 1 | 0/0/1/2 | "
            "0.00/0.00/33.33/66.67 % (Nenner 3) |") in oot_block


def test_t3109_aggregat_gegenprobe(tmp_path):
    """T31.09: Summe Ticker-Zellen = Split×TF-Aggregat (+60); Abweichung → Lückenhinweis."""
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [
            _res("NVDA", "1Hour", [_trade(3, "close", 100.0, 120.0, holding=2)]),
            _res("MSFT", "1Hour", [_trade(3, "close", -40.0, -20.0, holding=2)]),
        ],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    ergebnis, text, _md, _png = _generate(tmp_path, [d1])
    agg_block = _abschnitt(text, "A31 Split×TF-Aggregate", "Quellen-Legende")
    assert "| test | 1Hour |" in agg_block and "| 60.00 |" in agg_block
    assert "Aggregat-Gegenprobe (Lücke)" not in _hints_text(ergebnis)

    pfad = d1 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["splits"]["test"]["by_timeframe"]["rl_agent"]["1Hour"][
        "net_pnl_usd"] = 999.0
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, text2, _md2, _png2 = _generate(tmp_path, [d1])
    assert "Aggregat-Gegenprobe (Lücke)" in _hints_text(ergebnis2)
    assert "test/1Hour" in _hints_text(ergebnis2)
    assert "Aggregat-Gegenprobe (Lücke)" in text2
    # Kein Ausgleich: Matrix-Zelle NVDA bleibt +100.00.
    assert _cell(ergebnis2, "test", "1Hour", "NVDA")["net_pnl_usd"] == pytest.approx(100.0)


def test_t3110_quellen_legende_und_csv_gegenprobe_luecke(tmp_path):
    """T31.10: Quellen je Kennzahl benannt; fehlende trades_-Datei → nur Probe ist Lücke."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    for marker in (
            "eval_metrics.json: splits.<split>.by_ticker.rl_agent",
            "cert_counts", "cert_stats", "exit_reason_counts", "be_stop_count",
            "trades_<split>_rl_agent.csv", "per_series_<split>_rl_agent.csv",
            "splits.<split>.by_timeframe.rl_agent"):
        assert marker in text, marker

    (d1 / "trades_test_rl_agent.csv").unlink()
    ergebnis2, text2, _md2, _png2 = _generate(tmp_path, [d1, d2])
    assert ergebnis2["complete"] is False  # Pflichtdatei fehlt (Bestand)
    # JSON-Werte bleiben in der Matrix, die Probe ist als Lücke beschriftet.
    assert "| 1Hour | NVDA | 1 | 4 | -100.00 |" in text2
    assert "Gegenprobe (Lücke)" in _hints_text(ergebnis2)
    assert "trades_test_rl_agent.csv" in _hints_text(ergebnis2)
    assert "JSON-Werte bleiben" in _hints_text(ergebnis2)


def test_t3111_fee_gross_raender(tmp_path):
    """T31.11: Gross 0/Fees>0 → n/a; Gross 0/Fees 0 → 0.00; 0 Trades → „–“."""
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [
            _res("NVDA", "1Hour", [_trade(3, "close", -20.0, 0.0, fees=20.0, holding=2)]),
            _res("MSFT", "1Hour", [_trade(3, "close", 0.0, 0.0, fees=0.0, holding=2)]),
            _res("GOOG", "1Hour", [], total_return=0.0, max_drawdown=0.0),
        ],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1])
    assert "| 1Hour | NVDA | 1 | 1 | -20.00 | 0.00 | 20.00 | n/a |" in text
    assert "| 1Hour | MSFT | 1 | 1 | 0.00 | 0.00 | 0.00 | 0.00 |" in text
    assert "| 1Hour | GOOG | 1 | 0 | 0.00 | 0.00 | 0.00 | – |" in text
    assert re.search(r"\binf\b", text, flags=re.IGNORECASE) is None


def test_t3112_schein_verteilung_je_zelle(tmp_path):
    """T31.12: Anteile mit Nenner trade_count; cert-Summe ≠ Trades → Summenprobe meldet."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    assert "0/0/0/4 | 0.00/0.00/0.00/100.00 % (Nenner 4)" in text
    assert "0/0/1/2 | 0.00/0.00/33.33/66.67 % (Nenner 3)" in text

    pfad = d1 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["splits"]["test"]["by_ticker"]["rl_agent"]["NVDA"][
        "cert_counts"] = [0, 0, 0, 3]
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, _text2, _md2, _png2 = _generate(tmp_path, [d1, d2])
    # Nenner bleibt trade_count (4), Anteil daher 75.00 % statt 100 %.
    assert "0/0/0/3 | 0.00/0.00/0.00/75.00 % (Nenner 4)" in _text2
    assert "cert_counts-Summe" in _hints_text(ergebnis2)
    assert "test/1Hour/NVDA" in _hints_text(ergebnis2)


# ---------------------------------------------------------------------------
# Paket 3 (T31.13–T31.18): Diagnose (a) 80x & BE-Stops mit Nennern
# ---------------------------------------------------------------------------

def _diagnose_a(text):
    if "A31 Diagnose (b)" in text:
        return _abschnitt(text, "A31 Diagnose (a)", "A31 Diagnose (b)")
    start = text.index("A31 Diagnose (a)")
    naechster = text.find("\n## ", start + 1)
    return text[start:naechster if naechster != -1 else None]


def _zeile(block, *fragmente):
    for zeile in block.splitlines():
        if all(f in zeile for f in fragmente):
            return zeile
    raise AssertionError(f"keine Zeile mit {fragmente!r} gefunden")


def test_t3113_80x_anteil_mit_nenner(tmp_path):
    """T31.13: E1 4/4=100.00 %, E2 2/3=66.67 % (kein 100 % für E2); 0 Trades → „–“."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_a(text)
    assert ("| test | 1Hour | NVDA | 4 | 4/4 | 100.00 % | 0/4 | "
            "1/4 = 25.00 % | 30.00 % / 30.00 % | 20.00 $ |") in diag
    assert ("| oot | 15Min | AMZN | 3 | 2/3 | 66.67 % | 1/3 | "
            "0/3 = 0.00 % | 12.00 % / 12.00 % | 20.00 $ |") in diag
    assert "100.00 %" not in _zeile(diag, "| oot |", "15Min", "AMZN")

    basis = tmp_path / "nullfall"
    d0 = _make_rich_run(basis, "a29_c1_1h", "1Hour", {
        "test": [_res("GOOG", "1Hour", [], total_return=0.0, max_drawdown=0.0)],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _e2, text2, _m2, _p2 = _generate(basis, [d0])
    goog_zeile = _zeile(_diagnose_a(text2), "| test |", "1Hour", "GOOG")
    assert "0 | – | – |" in goog_zeile
    assert "100.00 %" not in goog_zeile


def test_t3114_be_null_vs_fehlend(tmp_path):
    """T31.14: gespeicherte BE=0 ist echte Null (0/4); fehlendes Feld → „keine Angabe“."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_a(text)
    assert "0/4" in _zeile(diag, "| test |", "1Hour", "NVDA")

    pfad = d1 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    del daten["splits"]["test"]["by_ticker"]["rl_agent"]["NVDA"]["be_stop_count"]
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, text2, _md2, _png2 = _generate(tmp_path, [d1, d2])
    diag2 = _diagnose_a(text2)
    assert "– (keine Angabe)" in _zeile(diag2, "| test |", "1Hour", "NVDA")
    assert "keine Angabe zu BE_STOP" in diag2


def _aapl_amzn_run(basis, name, aapl_ko, amzn_ko):
    """OOT/1Hour: AAPL Netto +100, AMZN Netto −50; je genau 4 Trades."""
    def serie4(ticker, kos, netto_ziel):
        trades = [_trade(3, "knockout", -210.0, -200.0, fees=10.0,
                         holding=2, knockout=True) for _i in range(kos)]
        rest = netto_ziel + 210.0 * kos
        offene = 4 - kos
        for _i in range(offene):
            trades.append(_trade(3, "close", rest / offene,
                                 rest / offene + 20.0, holding=2))
        return _res(ticker, "1Hour", trades)
    return _make_rich_run(basis, name, "1Hour", {
        "oot": [serie4("AAPL", aapl_ko, 100.0), serie4("AMZN", amzn_ko, -50.0)],
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })


def test_t3115_aapl_vs_amzn_oot(tmp_path):
    """T31.15: beide Netto-Werte + KO-Raten 25 % vs. 50 %; höhere Rate wird gerechnet."""
    d1 = _aapl_amzn_run(tmp_path, "a29_c1_1h", aapl_ko=1, amzn_ko=2)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1])
    diag = _diagnose_a(text)
    assert "+100.00 $" in diag and "-50.00 $" in diag
    assert "25.00 %" in diag and "50.00 %" in diag
    assert "AMZN hat die höhere KO-Rate" in diag

    basis2 = tmp_path / "umgekehrt"
    d2 = _aapl_amzn_run(basis2, "a29_c1_1h", aapl_ko=2, amzn_ko=1)
    _e2, text2, _m2, _p2 = _generate(basis2, [d2])
    diag2 = _diagnose_a(text2)
    assert "AAPL hat die höhere KO-Rate" in diag2
    assert "AMZN hat die höhere KO-Rate" not in diag2


def test_t3116_fees_trade_und_20_relation(tmp_path):
    """T31.16: E1 Fees/Trade 20.00 $ mit Nominal-Zusatz; Ist 10.00 $ als Abweichung."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_a(text)
    assert "20.00 $" in _zeile(diag, "| test |", "1Hour", "NVDA")
    assert "nominaler Round-Trip 20 $ (10 $/Order × 2)" in diag

    basis = tmp_path / "fee10"
    d3 = _make_rich_run(basis, "a29_c1_1h", "1Hour", {
        "test": [_res("NVDA", "1Hour",
                      [_trade(3, "close", 10.0, 20.0, fees=10.0, holding=2)])],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _e3, text3, _m3, _p3 = _generate(basis, [d3])
    zeile3 = _zeile(_diagnose_a(text3), "| test |", "1Hour", "NVDA")
    assert "10.00 $" in zeile3
    assert "Abweichung" in zeile3
    assert "20.00 $" not in zeile3


def test_t3117_kausalitaets_guard(tmp_path):
    """T31.17: Abschnitt verbietet Kausalclaim und spricht von gleichzeitigem Auftreten."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_a(text)
    assert "Verteilung ≠ Kausalität" in diag
    assert "kein Kausalnachweis" in diag
    assert "gleichzeitiges Auftreten" in diag


def test_t3118_exit_summenprobe(tmp_path):
    """T31.18: E2 Exit-Summe 3 = Trades ohne Meldung; Summe 2 → Hinweis, Zähler bleiben."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1, d2])
    assert not [h for h in (ergebnis.get("a31_hints") or [])
                if h.startswith("Exit-Summenprobe") and "oot/15Min/AMZN" in h]

    pfad = d2 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["splits"]["oot"]["by_ticker"]["rl_agent"]["AMZN"][
        "exit_reason_counts"] = {"be_stop": 1, "mid_target": 1}
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, text2, _md2, _png2 = _generate(tmp_path, [d1, d2])
    treffer = [h for h in (ergebnis2.get("a31_hints") or [])
               if h.startswith("Exit-Summenprobe") and "oot/15Min/AMZN" in h]
    assert treffer
    assert "Exit-Summenprobe fehlgeschlagen" in text2
    # MID/BE-Zähler der Zelle bleiben in der Matrix sichtbar (1 / 1).
    assert ("| 15Min | AMZN | 3.00 % | 12.00 % | 12.00 % | 0.333 | 5.0 | 0 | "
            "0.000 | 1 | 1 |") in text2


# ---------------------------------------------------------------------------
# Paket 4 (T31.19–T31.22): Diagnose (b) TF-Vergleich vor val-C1
# ---------------------------------------------------------------------------

def _diagnose_b(text):
    start = text.index("A31 Diagnose (b)")
    naechster = text.find("\n## ", start + 1)
    return text[start:naechster if naechster != -1 else None]


def _val_anker_runs(basis, test_1h_netto, test_15m_netto):
    d1 = _make_rich_run(basis, "a29_c1_1h", "1Hour", {
        "val": [_res("NVDA", "1Hour",
                     [_trade(3, "close", 2146.69, 2166.69, fees=20.0, holding=2)])],
        "test": [_res("NVDA", "1Hour",
                      [_trade(3, "close", test_1h_netto, test_1h_netto + 20.0,
                              fees=20.0, holding=2)])],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    d2 = _make_rich_run(basis, "a29_c1_15m", "15Min", {
        "val": [_res("NVDA", "15Min",
                     [_trade(3, "close", -349.18, -329.18, fees=20.0, holding=2)])],
        "test": [_res("NVDA", "15Min",
                      [_trade(3, "close", test_15m_netto, test_15m_netto + 20.0,
                              fees=20.0, holding=2)])],
        "oot": [_res("AAPL", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    return d1, d2


def test_t3119_val_anker_und_delta(tmp_path):
    """T31.19: val-Anker +2146.69 / −349.18 (1Hour vor 15Min), Δ 2495.87 mit Vorzeichen."""
    d1, d2 = _val_anker_runs(tmp_path, -100.0, 50.0)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_b(text)
    assert "+2146.69 $" in diag
    assert "-349.18 $" in diag
    assert diag.index("+2146.69") < diag.index("-349.18")
    delta_zeile = _zeile(diag, "Δ val")
    assert "2495.87" in delta_zeile
    assert "+2495.87 $" in delta_zeile


def test_t3120_keine_auswahl_nach_test_oot(tmp_path):
    """T31.20: Umgekehrtes test-Vorzeichen lässt val-Anker/Δ/Reihenfolge unverändert."""
    d1, d2 = _val_anker_runs(tmp_path, -100.0, 50.0)
    _e1, text1, _m1, _p1 = _generate(tmp_path, [d1, d2])
    basis2 = tmp_path / "umgekehrt"
    e1, e2 = _val_anker_runs(basis2, 100.0, -50.0)
    _e2, text2, _m2, _p2 = _generate(basis2, [e1, e2])
    diag1, diag2 = _diagnose_b(text1), _diagnose_b(text2)
    anker1 = [z for z in diag1.splitlines() if z.startswith("- val-Anker")]
    anker2 = [z for z in diag2.splitlines()
              if z.startswith("- val-Anker") or "Δ val" in z]
    assert ([z for z in diag1.splitlines()
             if z.startswith("- val-Anker") or "Δ val" in z] == anker2)
    assert anker1 and "+2146.69" in anker1[0]
    for diag in (diag1, diag2):
        assert "keine Auswahl und keine Parameteränderung nach test/oot" in diag


def test_t3121_ticker_risiko_test(tmp_path):
    """T31.21: NVDA/GOOG/V mit KO 70/20/10 %; NVDA rechnerisch höchste KO-Rate."""
    def serie(ticker, kos):
        trades = [_trade(3, "knockout", -210.0, -200.0, fees=10.0,
                         holding=2, knockout=True) for _i in range(kos)]
        trades += [_trade(3, "close", 10.0, 30.0, holding=2)
                   for _i in range(10 - kos)]
        return _res(ticker, "1Hour", trades, total_return=0.01, max_drawdown=0.10)
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [serie("NVDA", 7), serie("GOOG", 2), serie("V", 1)],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    d2 = _make_rich_run(tmp_path, "a29_c1_15m", "15Min", {
        "test": [_res("NVDA", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
        "oot": [_res("AAPL", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_b(text)
    assert "7/10 = 70.00 %" in diag
    assert "2/10 = 20.00 %" in diag
    assert "1/10 = 10.00 %" in diag
    assert "13.00 $" in _zeile(diag, "1Hour", "NVDA")  # Fees/Trade NVDA: 130/10
    hoechste = _zeile(diag, "Rechnerisch höchste KO-Rate")
    assert "NVDA" in hoechste
    assert "Übrige vorhandene test-Ticker" in diag
    # Alle 7 test-Ticker erscheinen in der Matrix (Paket 2).
    for ticker in ("DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V"):
        assert f"| 1Hour | {ticker} |" in text, ticker


def test_t3122_tf_ticker_kreuz_oot(tmp_path):
    """T31.22: vier OOT-Zellen AAPL/AMZN je TF getrennt, nicht nur konsolidiert."""
    def zelle(ticker, tf, netto):
        return _res(ticker, tf, [_trade(3, "close", netto, netto + 20.0, holding=2)])
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "oot": [zelle("AAPL", "1Hour", 100.0), zelle("AMZN", "1Hour", -20.0)],
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    d2 = _make_rich_run(tmp_path, "a29_c1_15m", "15Min", {
        "oot": [zelle("AAPL", "15Min", -30.0), zelle("AMZN", "15Min", 40.0)],
        "test": [_res("NVDA", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag = _diagnose_b(text)
    for zeile in ("| 1Hour | AAPL | 100.00 |", "| 15Min | AAPL | -30.00 |",
                  "| 1Hour | AMZN | -20.00 |", "| 15Min | AMZN | 40.00 |"):
        assert zeile in diag, zeile
    assert "TF-übergreifend" in diag


# ---------------------------------------------------------------------------
# Paket 5 (T31.23–T31.26): Grafik 300 DPI, 3 Panels, Panels 1–2 split-erweitert
# ---------------------------------------------------------------------------

def test_t3123_dpi_panels_einheiten(tmp_path):
    """T31.23: PNG ≈300 DPI, panel_count==3, Achsenlabels mit $, %, Trades, Bars."""
    from PIL import Image
    d1, d2 = _canonical_e1_e2(tmp_path)
    ergebnis, _text, _md, out_png = _generate(tmp_path, [d1, d2])
    assert ergebnis["panel_count"] == 3
    with Image.open(out_png) as bild:
        dpi = bild.info.get("dpi", (0, 0))
    assert dpi[0] == pytest.approx(300, abs=1)
    assert dpi[1] == pytest.approx(300, abs=1)
    labels = " | ".join(ergebnis["axes_labels"])
    for einheit in ("$", "%", "Trades", "Bars"):
        assert einheit in labels, einheit


def test_t3124_panel1_split_getrennt(tmp_path):
    """T31.24: Panel-1-Serien je Split getrennt; keine Summe beider Splits als Kurve."""
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_e1_result()],
        "oot": [_res("AAPL", "1Hour",
                     [_trade(3, "close", 30.0, 50.0, holding=2)])],
    })
    d2 = _make_rich_run(tmp_path, "a29_c1_15m", "15Min", {
        "test": [_res("NVDA", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
        "oot": [_res("AAPL", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1, d2])
    kurven = ergebnis["series_curves_a31"]
    assert kurven["test:NVDA/1Hour"]["final"] == pytest.approx(-100.0)
    assert kurven["test:NVDA/1Hour"]["split"] == "test"
    assert kurven["oot:AAPL/1Hour"]["final"] == pytest.approx(30.0)
    assert kurven["oot:AAPL/1Hour"]["split"] == "oot"
    assert "NVDA/1Hour" not in kurven  # A31-Labels tragen den Split-Präfix
    assert not any(abs(d["final"] - (-70.0)) < 1e-9 for d in kurven.values())
    # Bestand (T29.68-Vertrag) bleibt: Primär-Split-Kurven ohne Präfix.
    assert ergebnis["series_curves"]["AAPL/1Hour"]["final"] == pytest.approx(30.0)


def test_t3125_panel2_split_getrennt(tmp_path):
    """T31.25: panel2_a31 mit test:/oot:-Gruppen und Handwerten; Bestand unverändert."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    ergebnis, _text, _md, _png = _generate(tmp_path, [d1, d2])
    panel2 = {e["label"]: e for e in ergebnis["panel2_a31"]}
    assert panel2["test:NVDA/1Hour"]["net"] == pytest.approx(-100.0)
    assert panel2["test:NVDA/1Hour"]["fees"] == pytest.approx(80.0)
    assert panel2["test:NVDA/1Hour"]["gross"] == pytest.approx(-20.0)
    assert panel2["test:NVDA/1Hour"]["split"] == "test"
    assert panel2["oot:AMZN/15Min"]["net"] == pytest.approx(45.0)
    assert panel2["oot:AMZN/15Min"]["fees"] == pytest.approx(60.0)
    assert panel2["oot:AMZN/15Min"]["gross"] == pytest.approx(105.0)
    assert panel2["oot:AMZN/15Min"]["split"] == "oot"
    # Bestand (T29.67-Vertrag): panel2 = Primär-Split-Gruppen ohne Präfix.
    alte_labels = {e["label"] for e in ergebnis["panel2"]}
    assert "AMZN/15Min" in alte_labels and "AAPL/1Hour" in alte_labels


def test_t3126_panel3_basis_transparent(tmp_path):
    """T31.26: Fußnote nennt den tatsächlichen Basis-Split; ohne oot folgt `test`."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    assert ergebnis["panel3_basis_split"] == "oot"
    assert "Panel 3: Basis-Split `oot`" in text

    basis2 = tmp_path / "ohne_oot"
    d3 = _make_rich_run(basis2, "a29_c1_1h", "1Hour", {
        "test": [_e1_result()],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    pfad = d3 / "eval_metrics.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    del daten["splits"]["oot"]
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    ergebnis2, text2, _md2, _png2 = _generate(basis2, [d3])
    assert ergebnis2["panel3_basis_split"] == "test"
    assert "Panel 3: Basis-Split `test`" in text2
    assert "Panel 3: Basis-Split `oot`" not in text2


# ---------------------------------------------------------------------------
# Paket 6 (T31.27–T31.30): Pflichtbausteine, UNVOLLSTÄNDIG, Determinismus, Guard
# ---------------------------------------------------------------------------

def _hashes(eval_dir):
    import hashlib
    ergebnis = {}
    for pfad in sorted(eval_dir.rglob("*")):
        if pfad.is_file():
            ergebnis[str(pfad)] = hashlib.sha256(pfad.read_bytes()).hexdigest()
    return ergebnis


def test_t3127_vier_pflichtbausteine(tmp_path):
    """T31.27: vier Pflichtbausteine als Abschnitte; Wirkungs-Vorzeichen aus der Fixture."""
    d1, d2 = _val_anker_runs(tmp_path, -100.0, 50.0)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    for marker in ("Ausgangslage & Eingriff", "Wirkung auf test/oot",
                   "Mechanik-Erklärung"):
        assert marker in text, marker
    assert "v6_mid_base" in text and "Seed 42" in text
    assert "100 Iterationen" in text
    bild = _abschnitt(text, "A31 Bild mit Einheiten", "A31 Bild-/Mechanik")
    assert "+2146.69" in bild and "-349.18" in bild  # val-Anker als Vergleichsbezug
    assert "Bars" in bild and "Trades" in bild and "%" in bild
    wirkung = _abschnitt(text, "A31 Wirkung auf test/oot",
                         "A31 Bild mit Einheiten")
    zeile = _zeile(wirkung, "test/1Hour")
    assert "geschadet" in zeile  # Fixture: test/1Hour Netto −100

    basis2 = tmp_path / "umgekehrt"
    e1, e2 = _val_anker_runs(basis2, 100.0, -50.0)
    _e2, text2, _m2, _p2 = _generate(basis2, [e1, e2])
    wirkung2 = _abschnitt(text2, "A31 Wirkung auf test/oot",
                          "A31 Bild mit Einheiten")
    zeile2 = _zeile(wirkung2, "test/1Hour")
    assert "geholfen" in zeile2 and "geschadet" not in zeile2


def test_t3128_unvollstaendig_propagiert(tmp_path):
    """T31.28: by_ticker_test.csv fehlt → UNVOLLSTÄNDIG, test-Zellen „–“, oot bleibt."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    (d1 / "by_ticker_test.csv").unlink()
    ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    assert ergebnis["complete"] is False
    assert "UNVOLLSTÄNDIG" in text
    assert "by_ticker_test.csv" in text  # Fehlstellenliste
    assert _cell(ergebnis, "test", "1Hour", "NVDA") == {}
    test_block = _abschnitt(text, "A31-Kennzahlenmatrix (test)",
                            "A31-Kennzahlenmatrix (oot)")
    assert "| 1Hour | NVDA | – | – | – |" in test_block
    # oot-Zellen weiterhin mit Werten (E2).
    assert _cell(ergebnis, "oot", "15Min", "AMZN")["net_pnl_usd"] == pytest.approx(45.0)

    # Leere Eval-Dirs: alle A31-Zellen „–“, kein Traceback.
    leer = tmp_path / "leer"
    leer.mkdir()
    out_md = tmp_path / "reports_leer" / "a29_report.md"
    out_png = tmp_path / "reports_leer" / "a29_comparison.png"
    ergebnis2 = gen.generate_a29_report(
        eval_dirs=[str(leer)], out_md=str(out_md), out_png=str(out_png))
    text2 = out_md.read_text(encoding="utf-8")
    assert ergebnis2["complete"] is False and "UNVOLLSTÄNDIG" in text2
    assert ergebnis2["a31_cells"] and all(
        not c for c in ergebnis2["a31_cells"].values())
    assert "| 1Hour | NVDA | – |" in text2


def test_t3129_determinismus(tmp_path):
    """T31.29: Wiederholung + umgekehrte eval-dir-Reihenfolge → MD byte-identisch."""
    from PIL import Image
    d1, d2 = _canonical_e1_e2(tmp_path)
    _e1, _t1, md1, _p1 = _generate(tmp_path, [d1, d2])
    bytes1 = md1.read_bytes()
    _e2, _t2, _m2, _p2 = _generate(tmp_path, [d1, d2])
    assert md1.read_bytes() == bytes1
    _e3, _t3, md3, png3 = _generate(tmp_path, [d2, d1])
    assert md3.read_bytes() == bytes1
    assert png3.is_file()
    with Image.open(png3) as bild:
        assert bild.info.get("dpi", (0, 0))[0] == pytest.approx(300, abs=1)


def test_t3130_hashschutz_und_ausgabepfad_guard(tmp_path):
    """T31.30: Eingaben hashgleich nach Lauf; Ausgabe in eval/runs → Fehler vor Schreiben."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    hashes_vorher = {str(d): _hashes(d) for d in (d1, d2)}
    _ergebnis, _text, _md, _png = _generate(tmp_path, [d1, d2])
    assert {str(d): _hashes(d) for d in (d1, d2)} == hashes_vorher

    boese_md = d1 / "a29_report.md"  # innerhalb eines Eingabe-eval/-Ordners
    boese_png = tmp_path / "reports_guard" / "a29_comparison.png"
    with pytest.raises(ValueError):
        gen.generate_a29_report(eval_dirs=[str(d1), str(d2)],
                                out_md=str(boese_md), out_png=str(boese_png))
    assert not boese_md.exists()
    assert not boese_png.exists()
    assert {str(d): _hashes(d) for d in (d1, d2)} == hashes_vorher

    runs_md = tmp_path / "runs" / "reports" / "a29_report.md"
    with pytest.raises(ValueError):
        gen.generate_a29_report(eval_dirs=[str(d1), str(d2)],
                                out_md=str(runs_md), out_png=str(boese_png))
    assert not runs_md.exists()
    assert {str(d): _hashes(d) for d in (d1, d2)} == hashes_vorher


# ---------------------------------------------------------------------------
# Rücklauf (Reviewer M1/M2 + G1/G2): Regressionstests
# ---------------------------------------------------------------------------

def _oot_einzelle(ticker, tf, netto):
    return _res(ticker, tf, [_trade(3, "close", netto, netto + 20.0, holding=2)])


def test_r31_m1_diagnose_keine_teilsumme_bei_fehlender_tf(tmp_path):
    """M1: nur 1Hour-Zellen (15Min fehlt) → Diagnose (a) UND (b) ohne
    „Summe beider TFs“/Teilsumme, stattdessen „keine Angabe
    (mindestens eine TF-Zelle fehlt)“."""
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "oot": [_oot_einzelle("AAPL", "1Hour", 100.0),
                _oot_einzelle("AMZN", "1Hour", -50.0)],
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1])
    diag_a = _diagnose_a(text)
    diag_b = _diagnose_b(text)
    for diag in (diag_a, diag_b):
        assert "keine Angabe (mindestens eine TF-Zelle fehlt)" in diag
        assert "Summe beider TFs" not in diag
    # Die 1Hour-Werte stehen weiter in den getrennten TF-Z/labeln (kein Verlust).
    assert "| 1Hour | AAPL | 100.00 |" in diag_b
    assert "| 1Hour | AMZN | -50.00 |" in diag_b


def test_r31_m1_diagnose_summe_bei_beiden_tfs(tmp_path):
    """M1 (Gegenprobe): beide TFs vollständig → Summe wie bisher in (a) und (b)."""
    d1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "oot": [_oot_einzelle("AAPL", "1Hour", 100.0),
                _oot_einzelle("AMZN", "1Hour", -20.0)],
        "test": [_res("NVDA", "1Hour", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    d2 = _make_rich_run(tmp_path, "a29_c1_15m", "15Min", {
        "oot": [_oot_einzelle("AAPL", "15Min", -30.0),
                _oot_einzelle("AMZN", "15Min", 40.0)],
        "test": [_res("NVDA", "15Min", [_trade(3, "close", 10.0, 30.0, holding=2)])],
    })
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    diag_a = _diagnose_a(text)
    diag_b = _diagnose_b(text)
    zeile_a = _zeile(diag_a, "Summe beider TFs")
    assert "+70.00 $" in zeile_a and "+20.00 $" in zeile_a  # AAPL 100−30, AMZN −20+40
    zeile_b = _zeile(diag_b, "Summe beider TFs")
    assert "AAPL Netto +70.00 $" in zeile_b
    assert "AMZN Netto +20.00 $" in zeile_b
    assert "keine Angabe (mindestens eine TF-Zelle fehlt)" not in zeile_a
    assert "keine Angabe (mindestens eine TF-Zelle fehlt)" not in zeile_b


def test_r31_m2_a31_plotdaten_nur_aus_c1(tmp_path):
    """M2: C0-Lauf (a29_ratio=False) darf in series_curves_a31/panel2_a31
    nicht auftauchen; C1-Handwerte unverändert; Bestand darf C0 enthalten."""
    d_c1 = _make_rich_run(tmp_path, "a29_c1_1h", "1Hour", {
        "test": [_e1_result()],
        "oot": [_res("AAPL", "1Hour", [_trade(3, "close", 30.0, 50.0, holding=2)])],
    })
    d_c0 = _make_run(tmp_path, "a29_c0_1h", "1Hour", {
        "test": [_res("GOOG", "1Hour", [_trade(3, "close", 999.0, 1019.0, holding=2)])],
        "oot": [_res("AMZN", "1Hour", [_trade(3, "close", 555.0, 575.0, holding=2)])],
    }, a29_ratio=False)
    ergebnis, _text, _md, _png = _generate(tmp_path, [d_c1, d_c0])
    kurven_a31 = ergebnis["series_curves_a31"]
    panel2_a31 = {e["label"]: e for e in ergebnis["panel2_a31"]}
    # Keine C0-Kurve/-Gruppe in den A31-Schlüsseln.
    assert "test:GOOG/1Hour" not in kurven_a31
    assert "oot:AMZN/1Hour" not in kurven_a31
    assert "test:GOOG/1Hour" not in panel2_a31
    assert "oot:AMZN/1Hour" not in panel2_a31
    assert not any(d.get("run") == "a29_c0_1h"
                   for d in kurven_a31.values())
    # C1-Handwerte unverändert.
    assert kurven_a31["test:NVDA/1Hour"]["final"] == pytest.approx(-100.0)
    assert kurven_a31["oot:AAPL/1Hour"]["final"] == pytest.approx(30.0)
    assert panel2_a31["test:NVDA/1Hour"]["net"] == pytest.approx(-100.0)
    assert panel2_a31["test:NVDA/1Hour"]["fees"] == pytest.approx(80.0)
    assert panel2_a31["test:NVDA/1Hour"]["gross"] == pytest.approx(-20.0)
    assert panel2_a31["oot:AAPL/1Hour"]["net"] == pytest.approx(30.0)
    assert panel2_a31["oot:AAPL/1Hour"]["fees"] == pytest.approx(20.0)
    assert panel2_a31["oot:AAPL/1Hour"]["gross"] == pytest.approx(50.0)
    # Bestandsschlüssel (Primär-Split oot) dürfen C0 weiterhin enthalten.
    assert ergebnis["series_curves"]["AMZN/1Hour"]["final"] == pytest.approx(555.0)
    assert "AMZN/1Hour" in {e["label"] for e in ergebnis["panel2"]}


def test_r31_g1_fussnote_und_nominalsatz_je_einmal(tmp_path):
    """G1: Fee/Gross-Fußnote und Nominal-Satz je genau EINMAL im Bericht."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    _ergebnis, text, _md, _png = _generate(tmp_path, [d1, d2])
    assert text.count("Hinweis zu Fee/Gross: Bei Gross ≤ 0 $ ist Fee/Gross") == 1
    assert text.count("nicht interpretierbar (Fußnote zu `fee_to_gross`)") == 1
    assert text.count("Vergleichsmaßstab ist") == 1
    assert "nominale Round-Trip 20 $ (nominaler Round-Trip 20 $" not in text
    assert ("Vergleichsmaßstab ist ein nominaler Round-Trip 20 $ "
            "(10 $/Order × 2), fee_basis 2.") in text


def test_r31_g2_ausgabepfad_guard_symlink(tmp_path):
    """G2: Symlink auf einen Eingabe-eval/-Ordner (und auf runs/) wird vom
    Ausgabepfad-Guard gefangen (realpath), bevor geschrieben wird."""
    d1, d2 = _canonical_e1_e2(tmp_path)
    hashes_vorher = {str(d): _hashes(d) for d in (d1, d2)}
    link_eval = tmp_path / "link_auf_eval"
    link_eval.symlink_to(d1, target_is_directory=True)
    boese_md = link_eval / "a29_report.md"
    boese_png = tmp_path / "reports_link" / "a29_comparison.png"
    with pytest.raises(ValueError):
        gen.generate_a29_report(eval_dirs=[str(d1), str(d2)],
                                out_md=str(boese_md), out_png=str(boese_png))
    assert not boese_md.exists()
    assert not boese_png.exists()
    assert {str(d): _hashes(d) for d in (d1, d2)} == hashes_vorher

    link_runs = tmp_path / "link_auf_runs"
    link_runs.symlink_to(tmp_path / "runs", target_is_directory=True)
    runs_md = link_runs / "reports" / "a29_report.md"
    with pytest.raises(ValueError):
        gen.generate_a29_report(eval_dirs=[str(d1), str(d2)],
                                out_md=str(runs_md), out_png=str(boese_png))
    assert not runs_md.exists()
    assert {str(d): _hashes(d) for d in (d1, d2)} == hashes_vorher
