"""A29 Paket 1: Dateninventur & fail-closed Guard (T29.01–T29.04).

Die ml4t-Quelle ist ``runs/eval_3ways/_data/ml4t_tol2`` (18/18 Spalten),
nicht ``prepared_data/`` (nur 2/18). Fehlende Spalten müssen als Fehler
gemeldet werden — kein stiller Null-Signal-Fallback.
"""
from __future__ import annotations

import os

import pandas as pd
import pytest

import inspect

import env as env_mod
from env import (
    DEFAULT_DATA_ROOT,
    PROFILE_SPECS,
    build_series,
    check_feature_columns,
    missing_feature_columns,
    ml4t_feature_cols,
    validate_ml4t_inventory,
)

TICKERS = ("AAPL", "AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "V")
TIMEFRAMES = ("1Hour", "15Min")


def _ml4t_dir() -> str:
    return os.path.join(DEFAULT_DATA_ROOT, PROFILE_SPECS["ml4t"]["data_dir"])


def test_t2901_ml4t_vollstaendigkeit_alle_ticker_timeframes():
    """T29.01: 18/18 ml4t-Spalten für alle 9 Ticker × {1Hour, 15Min}."""
    feature_cols = ml4t_feature_cols(DEFAULT_DATA_ROOT)
    assert len(feature_cols) == 18
    inventar = validate_ml4t_inventory(DEFAULT_DATA_ROOT)
    assert inventar["feature_cols"] == feature_cols
    assert len(inventar["files"]) == len(TICKERS) * len(TIMEFRAMES)
    for eintrag in inventar["files"]:
        assert eintrag["rows"] > 0
        assert eintrag["missing"] == []
        assert set(feature_cols) <= set(eintrag["header"])


def test_t2902_prepared_data_ist_keine_ml4t_quelle(tmp_path):
    """T29.02: Header wie prepared_data → exakt die 16 fehlenden Spalten."""
    feature_cols = ml4t_feature_cols(DEFAULT_DATA_ROOT)
    # Fixture-Header wie prepared_data/: nur feat_stoch_k/feat_stoch_d von 18.
    header = ["meta_t", "meta_ticker", "meta_timeframe",
              "feat_stoch_k", "feat_stoch_d", "label_turn"]
    pfad = tmp_path / "AAPL_15Min_tool_prepared.csv"
    pd.DataFrame(columns=header).to_csv(pfad, index=False)
    gelesener_header = list(pd.read_csv(pfad, nrows=0).columns)

    erwartet = [c for c in feature_cols
                if c not in ("feat_stoch_k", "feat_stoch_d")]
    assert len(erwartet) == 16
    assert missing_feature_columns(gelesener_header, feature_cols) == erwartet
    with pytest.raises(ValueError) as fehler:
        check_feature_columns(gelesener_header, feature_cols, path=str(pfad))
    for spalte in erwartet:
        assert spalte in str(fehler.value)


def test_t2903_oot_verfuegbarkeit_aapl_amzn():
    """T29.03: AAPL+AMZN × beide TFs in ml4t_tol2 und raw_data vorhanden."""
    inventar = validate_ml4t_inventory(
        DEFAULT_DATA_ROOT, tickers=("AAPL", "AMZN"))
    assert {(e["ticker"], e["timeframe"]) for e in inventar["files"]} == {
        (t, tf) for t in ("AAPL", "AMZN") for tf in TIMEFRAMES}
    for eintrag in inventar["files"]:
        assert eintrag["rows"] > 120
        roh = os.path.join(
            DEFAULT_DATA_ROOT, "raw_data",
            f"{eintrag['ticker']}_{eintrag['timeframe']}_tool.csv")
        zeilen = sum(1 for _ in open(roh, encoding="utf-8")) - 1
        assert zeilen > 120, roh


def test_t2904_meta_konsistenz_je_datei():
    """T29.04: meta_ticker/meta_timeframe konsistent, meta_t strikt monoton."""
    for ticker in TICKERS:
        for tf in TIMEFRAMES:
            pfad = os.path.join(_ml4t_dir(), f"{ticker}_{tf}_tool_prepared.csv")
            df = pd.read_csv(pfad, usecols=["meta_t", "meta_ticker", "meta_timeframe"])
            assert (df["meta_ticker"] == ticker).all(), pfad
            assert (df["meta_timeframe"] == tf).all(), pfad
            zeiten = pd.to_datetime(df["meta_t"], utc=True)
            assert zeiten.is_monotonic_increasing, pfad
            assert not zeiten.duplicated().any(), pfad
            assert zeiten.notna().all(), pfad
    # Die Guard-Funktion kennt die Quelle und lehnt prepared_data ab.
    assert "ml4t_tol2" in PROFILE_SPECS["ml4t"]["data_dir"]
    assert DEFAULT_DATA_ROOT and os.path.isdir(_ml4t_dir())
    assert env_mod.PROFILE_SPECS["ml4t"]["data_dir"].endswith("ml4t_tol2")


def test_t2905_build_series_default_fail_closed(monkeypatch):
    """M1: Default ist fail-closed; fehlende Signale werfen statt Null-Fallback."""
    assert inspect.signature(build_series).parameters[
        "fail_on_missing_signals"].default is True
    monkeypatch.setattr(env_mod, "_signals_for_profile", lambda *a, **k: {})
    with pytest.raises(FileNotFoundError, match="fail-closed"):
        build_series(DEFAULT_DATA_ROOT, profiles=("ml4t",),
                     timeframes=("1Hour",))
