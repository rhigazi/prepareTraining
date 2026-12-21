"""Evidenz-Gate und Statistik für die Smolinski-These (A40).

Das Modul stellt deterministische Bausteine für die abschließende
Evidenzprüfung bereit: Kennzahlen, Bootstrap-Konfidenzintervalle,
Vorzeichen-/Permutationstests, Multiple-Testing-Korrektur, Stichproben-Gate,
Stabilitätsmatrix, Single-Ticker-Bias-Erkennung sowie die strikte Trennung von
Explore-, Bestätigungs- und Out-of-Ticker-Holdout-Stichproben.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from vol_pipeline import thesis_rules
from vol_pipeline.sources import common

DEFAULT_SEED = 20261221
DEFAULT_N_BOOTSTRAP = 2000
DEFAULT_N_PERMUTATIONS = 2000
DEFAULT_CONFIDENCE = 0.95
DEFAULT_ALPHA = 0.05
MIN_EARNINGS_EVENTS = 100
MIN_TRADES_PER_STRATEGY_SPLIT = 30
SPLITS = ("explore", "validation", "test")
EVIDENCE_LEVELS = (
    "market_iv",
    "proxy_not_iv",
    "theoretical_model",
    "missing",
)
VERDICT_SUPPORTED = "gestützt"
VERDICT_REFUTED = "widerlegt"
VERDICT_INSUFFICIENT = "nicht prüfbar (Datenlage)"

_TRADE_REQUIRED = ("strategy", "split", "ticker", "realized_net_pnl_usd")
_EVENT_REQUIRED = (
    "event_id",
    "ticker",
    "split",
    "evidence_level",
    "ramp_rel",
    "crush_pct",
)
_ABS_UNIX_PATH_RE = re.compile(r"(^|[\s=:'\"(\[{,])/(?:[^\s'\"`,;()\[\]{}]+)")
_ABS_WIN_PATH_RE = re.compile(
    r"(^|[\s=:'\"(\[{,])[A-Za-z]:\\[^\s'\"`,;()\[\]{}]+", re.ASCII
)


class EvidenceError(Exception):
    """Fail-closed Fehler des Evidenz-Moduls."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        self.message = _scrub_text(str(message))
        self.exit_code = int(exit_code)
        super().__init__(self.message)

    @property
    def public_message(self) -> str:
        return self.message


# --- Text- und Wert-Helfer -------------------------------------------------


def _redact_absolute_paths(text: Any) -> str:
    redacted = _ABS_WIN_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", str(text)
    )
    return _ABS_UNIX_PATH_RE.sub(
        lambda match: f"{match.group(1)}<path>", redacted
    )


def _scrub_text(text: Any) -> str:
    return _redact_absolute_paths(common.scrub_text(str(text)))


def sanitize_recursive(value: Any) -> Any:
    """Redigiert Secrets und absolute Pfade rekursiv in JSON-artigen Daten."""
    cleaned = common.scrub_mapping(value)
    if isinstance(cleaned, Mapping):
        return {str(key): sanitize_recursive(item) for key, item in cleaned.items()}
    if isinstance(cleaned, (list, tuple)):
        return [sanitize_recursive(item) for item in cleaned]
    if isinstance(cleaned, str):
        return _redact_absolute_paths(cleaned)
    return cleaned


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return default
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ja"}:
        return True
    if text in {"false", "0", "no", "nein", ""}:
        return False
    return default


def _finite(value: Any) -> float:
    if value is None or isinstance(value, bool):
        return math.nan
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return math.nan
        try:
            number = float(text)
        except ValueError:
            return math.nan
    else:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return math.nan
    return number if math.isfinite(number) else math.nan


def _safe_ratio(numerator: float, denominator: float) -> float:
    if not math.isfinite(numerator) or not math.isfinite(denominator) or denominator == 0.0:
        return math.nan
    return numerator / denominator


def _quarter_from_date(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) >= 7 and text[4] == "-":
        try:
            month = int(text[5:7])
            year = int(text[:4])
            if 1 <= month <= 12:
                return f"{year:04d}-Q{((month - 1) // 3) + 1}"
        except ValueError:
            pass
    return "unknown"


def _numeric_series(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame[column], errors="coerce")


def enabled_strategies(rules: Mapping[str, Any] | None) -> list[str]:
    if isinstance(rules, Mapping):
        strategies = rules.get("strategies")
        if isinstance(strategies, Mapping):
            names = [
                str(name)
                for name, config in strategies.items()
                if str(name) != "S0"
                and isinstance(config, Mapping)
                and bool(config.get("enabled", False))
            ]
            if names:
                return sorted(names)
    return ["S1", "S2"]


def _oot_set(rules: Mapping[str, Any] | None) -> set[str]:
    if not isinstance(rules, Mapping):
        return set()
    try:
        return {str(item).strip().upper() for item in thesis_rules.oot_tickers(dict(rules))}
    except thesis_rules.RulesError:
        return set()


# --- Normalisierung & Schutz -----------------------------------------------


def normalize_trades(
    frame: pd.DataFrame | None,
    rules: Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    """Validiert und normalisiert den A39-Trade-Journal-Ausschnitt fail-closed."""
    if frame is None or not isinstance(frame, pd.DataFrame):
        raise EvidenceError("missing trades dataframe", 11)
    missing = [column for column in _TRADE_REQUIRED if column not in frame.columns]
    if missing:
        raise EvidenceError(f"trades missing columns: {', '.join(sorted(missing))}", 11)
    result = frame.copy()
    if result.empty:
        for column, default in (
            ("evidence_tag", ""),
            ("quarter", "unknown"),
            ("regime_tag", "unknown"),
            ("is_oot_ticker", False),
            ("exit_reason", "unknown"),
            ("fees_usd", 0.0),
            ("slippage_usd", 0.0),
            ("gross_pnl_usd", 0.0),
            ("contracts", 1),
            ("capital_usd", 100000.0),
            ("risk_per_contract_usd", math.nan),
        ):
            if column not in result.columns:
                result[column] = pd.Series(dtype=type(default))
        return result

    result["split"] = result["split"].astype(str).str.strip().str.lower()
    bad_splits = sorted(set(result["split"]) - set(SPLITS))
    if bad_splits:
        raise EvidenceError(f"trades contain unknown split: {', '.join(bad_splits)}", 11)

    result["strategy"] = result["strategy"].astype(str).str.strip()
    result["ticker"] = result["ticker"].astype(str).str.strip().str.upper()
    if (result["ticker"] == "").any():
        raise EvidenceError("trades contain empty ticker", 11)

    pnl = _numeric_series(result, "realized_net_pnl_usd")
    if pnl.isna().any():
        raise EvidenceError("trades contain non-numeric realized_net_pnl_usd", 11)
    result["realized_net_pnl_usd"] = pnl.astype(float)

    expected_tag = np.where(result["split"] == "explore", "exploration", "confirmation")
    if "evidence_tag" in result.columns:
        provided = result["evidence_tag"].fillna("").astype(str).str.strip().str.lower()
        expected_series = pd.Series(expected_tag, index=result.index)
        provided = provided.where(provided != "", expected_series)
        mismatch = provided != expected_series
        if mismatch.any():
            raise EvidenceError("trades evidence_tag conflicts with split", 11)
        result["evidence_tag"] = provided
    else:
        result["evidence_tag"] = expected_tag

    for column in ("fees_usd", "slippage_usd"):
        if column in result.columns:
            values = _numeric_series(result, column).fillna(0.0)
            if (values < 0.0).any():
                raise EvidenceError(f"trades {column} must be non-negative", 11)
            result[column] = values.astype(float)
        else:
            result[column] = 0.0
    if "gross_pnl_usd" in result.columns:
        result["gross_pnl_usd"] = _numeric_series(result, "gross_pnl_usd").fillna(
            result["realized_net_pnl_usd"]
        )
    else:
        result["gross_pnl_usd"] = (
            result["realized_net_pnl_usd"]
            + result["fees_usd"]
            + result["slippage_usd"]
        )
    if "exit_reason" in result.columns:
        result["exit_reason"] = result["exit_reason"].fillna("unknown").astype(str)
    else:
        result["exit_reason"] = "unknown"
    if "contracts" in result.columns:
        contracts = _numeric_series(result, "contracts")
        if contracts.isna().any() or (contracts < 1).any():
            raise EvidenceError("trades contracts must be integers >= 1", 11)
        result["contracts"] = contracts.astype(int)
    else:
        result["contracts"] = 1
    if "capital_usd" in result.columns:
        capital = _numeric_series(result, "capital_usd")
        if capital.isna().any() or (capital <= 0.0).any():
            raise EvidenceError("trades capital_usd must be positive", 11)
        result["capital_usd"] = capital.astype(float)
    else:
        result["capital_usd"] = 100000.0
    if "risk_per_contract_usd" in result.columns:
        result["risk_per_contract_usd"] = _numeric_series(
            result, "risk_per_contract_usd"
        ).astype(float)
    else:
        result["risk_per_contract_usd"] = math.nan

    if "quarter" not in result.columns or result["quarter"].fillna("").astype(str).str.strip().eq("").any():
        date_col = "earnings_date" if "earnings_date" in result.columns else (
            "entry_date" if "entry_date" in result.columns else None
        )
        derived = (
            result[date_col].map(_quarter_from_date)
            if date_col is not None
            else pd.Series("unknown", index=result.index)
        )
        if "quarter" in result.columns:
            existing = result["quarter"].fillna("").astype(str).str.strip()
            result["quarter"] = existing.where(existing != "", derived)
        else:
            result["quarter"] = derived
    else:
        result["quarter"] = result["quarter"].astype(str).str.strip()

    if "regime_tag" in result.columns:
        result["regime_tag"] = result["regime_tag"].fillna("unknown").astype(str)
    elif "regime" in result.columns:
        result["regime_tag"] = result["regime"].fillna("unknown").astype(str)
    else:
        result["regime_tag"] = "unknown"

    oot_tickers = _oot_set(rules)
    expected_oot = result["ticker"].isin(oot_tickers)
    if "is_oot_ticker" in result.columns:
        provided_oot = result["is_oot_ticker"].map(_as_bool)
        mismatch = provided_oot != expected_oot
        if mismatch.any():
            raise EvidenceError("trades is_oot_ticker conflicts with rules", 11)
        result["is_oot_ticker"] = provided_oot.astype(bool)
    else:
        result["is_oot_ticker"] = expected_oot.astype(bool)

    if "pricing_source" in result.columns:
        result["pricing_source"] = result["pricing_source"].fillna("unknown").astype(str)
    else:
        result["pricing_source"] = "unknown"

    return order_trades(result)


def normalize_events(
    frame: pd.DataFrame | None,
    rules: Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    """Validiert und normalisiert A38-Event-Study-Events fail-closed."""
    if frame is None:
        return pd.DataFrame(
            columns=[*_EVENT_REQUIRED, "quarter", "regime", "iv_source", "is_oot_ticker"]
        )
    if not isinstance(frame, pd.DataFrame):
        raise EvidenceError("events must be a dataframe", 11)
    if frame.empty:
        result = frame.copy()
        for column in (*_EVENT_REQUIRED, "quarter", "regime", "iv_source", "is_oot_ticker"):
            if column not in result.columns:
                result[column] = pd.Series(dtype=object)
        return result
    missing = [column for column in _EVENT_REQUIRED if column not in frame.columns]
    if missing:
        raise EvidenceError(f"events missing columns: {', '.join(sorted(missing))}", 11)
    result = frame.copy()
    result["split"] = result["split"].astype(str).str.strip().str.lower()
    bad_splits = sorted(set(result["split"]) - set(SPLITS))
    if bad_splits:
        raise EvidenceError(f"events contain unknown split: {', '.join(bad_splits)}", 11)
    result["event_id"] = result["event_id"].astype(str).str.strip()
    result["ticker"] = result["ticker"].astype(str).str.strip().str.upper()
    result["evidence_level"] = result["evidence_level"].astype(str).str.strip().str.lower()
    bad_levels = sorted(set(result["evidence_level"]) - set(EVIDENCE_LEVELS))
    if bad_levels:
        raise EvidenceError(
            f"events contain unknown evidence_level: {', '.join(bad_levels)}", 11
        )
    for column in ("ramp_rel", "crush_pct"):
        result[column] = _numeric_series(result, column).astype(float)
    oot_tickers = _oot_set(rules)
    expected_oot = result["ticker"].isin(oot_tickers)
    if "is_oot_ticker" in result.columns:
        provided = result["is_oot_ticker"].map(_as_bool)
        mismatch = provided != expected_oot
        if mismatch.any():
            raise EvidenceError("events is_oot_ticker conflicts with rules", 11)
        result["is_oot_ticker"] = provided.astype(bool)
    else:
        result["is_oot_ticker"] = expected_oot.astype(bool)
    if "quarter" not in result.columns or result["quarter"].fillna("").astype(str).str.strip().eq("").any():
        date_col = "event_date" if "event_date" in result.columns else None
        derived = (
            result[date_col].map(_quarter_from_date)
            if date_col is not None
            else pd.Series("unknown", index=result.index)
        )
        if "quarter" in result.columns:
            existing = result["quarter"].fillna("").astype(str).str.strip()
            result["quarter"] = existing.where(existing != "", derived)
        else:
            result["quarter"] = derived
    else:
        result["quarter"] = result["quarter"].astype(str).str.strip()
    if "regime" in result.columns:
        result["regime"] = result["regime"].fillna("unknown").astype(str)
    elif "vol_regime" in result.columns:
        result["regime"] = result["vol_regime"].fillna("unknown").astype(str)
    else:
        result["regime"] = "unknown"
    if "iv_source" in result.columns:
        result["iv_source"] = result["iv_source"].fillna("unknown").astype(str)
    else:
        result["iv_source"] = "unknown"
    return result.sort_values(
        ["event_id", "ticker", "split", "evidence_level"], kind="mergesort"
    ).reset_index(drop=True)


def order_trades(frame: pd.DataFrame) -> pd.DataFrame:
    sort_columns = [
        column
        for column in ("entry_date", "exit_date", "earnings_date", "trade_id")
        if column in frame.columns
    ]
    if not sort_columns:
        return frame.reset_index(drop=True)
    return frame.sort_values(sort_columns, kind="mergesort").reset_index(drop=True)


def assert_tuning_scope(
    splits: Sequence[str],
    is_oot: Sequence[bool],
) -> None:
    """Verhindert Tuning auf Test- oder OOT-Daten (fail-closed)."""
    if len(splits) != len(is_oot):
        raise EvidenceError("splits and is_oot lengths differ", 1)
    for split, oot in zip(splits, is_oot, strict=True):
        split_text = str(split).strip().lower()
        if split_text not in SPLITS:
            raise EvidenceError(f"unknown split in tuning scope: {split_text}", 1)
        if split_text == "test" or bool(oot):
            raise EvidenceError("tuning on test or OOT data is forbidden", 1)


def partition_trades(
    frame: pd.DataFrame | None,
    rules: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Teilt Trades in Exploration, Bestätigung und OOT-Holdout."""
    normalized = normalize_trades(frame, rules)
    oot_mask = normalized["is_oot_ticker"].astype(bool)
    explore_mask = normalized["split"] == "explore"
    confirmation_mask = normalized["split"].isin(["validation", "test"])
    exploration = normalized[explore_mask & ~oot_mask].reset_index(drop=True)
    confirmation = normalized[confirmation_mask & ~oot_mask].reset_index(drop=True)
    validation = normalized[(normalized["split"] == "validation") & ~oot_mask].reset_index(drop=True)
    test = normalized[(normalized["split"] == "test") & ~oot_mask].reset_index(drop=True)
    oot = normalized[oot_mask].reset_index(drop=True)
    return {
        "all": normalized,
        "exploration": exploration,
        "confirmation": confirmation,
        "confirmation_validation": validation,
        "confirmation_test": test,
        "oot_holdout": oot,
        "counts": {
            "all": int(len(normalized)),
            "exploration": int(len(exploration)),
            "confirmation": int(len(confirmation)),
            "validation": int(len(validation)),
            "test": int(len(test)),
            "oot_holdout": int(len(oot)),
        },
    }


def partition_events(
    frame: pd.DataFrame | None,
    rules: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    normalized = normalize_events(frame, rules)
    if normalized.empty:
        return {
            "all": normalized,
            "exploration": normalized.copy(),
            "confirmation": normalized.copy(),
            "oot_holdout": normalized.copy(),
            "counts": {
                "all": 0,
                "exploration": 0,
                "confirmation": 0,
                "oot_holdout": 0,
            },
        }
    oot_mask = normalized["is_oot_ticker"].astype(bool)
    explore_mask = normalized["split"] == "explore"
    confirmation_mask = normalized["split"].isin(["validation", "test"])
    return {
        "all": normalized,
        "exploration": normalized[explore_mask & ~oot_mask].reset_index(drop=True),
        "confirmation": normalized[confirmation_mask & ~oot_mask].reset_index(drop=True),
        "oot_holdout": normalized[oot_mask].reset_index(drop=True),
        "counts": {
            "all": int(len(normalized)),
            "exploration": int((explore_mask & ~oot_mask).sum()),
            "confirmation": int((confirmation_mask & ~oot_mask).sum()),
            "oot_holdout": int(oot_mask.sum()),
        },
    }


def evaluate_sample_gate(
    trades: pd.DataFrame | None,
    events: pd.DataFrame | None,
    rules: Mapping[str, Any] | None = None,
    *,
    min_events: int = MIN_EARNINGS_EVENTS,
    min_trades: int = MIN_TRADES_PER_STRATEGY_SPLIT,
    strategies: Sequence[str] | None = None,
    splits: Sequence[str] = SPLITS,
) -> dict[str, Any]:
    """Prüft Mindeststichprobe: >=100 Earnings-Events und >=30 Trades je Strategie/Split."""
    normalized_trades = normalize_trades(trades, rules)
    normalized_events = normalize_events(events, rules)
    if not normalized_events.empty:
        total_events = int(normalized_events["event_id"].nunique())
    elif not normalized_trades.empty and "earnings_date" in normalized_trades.columns:
        total_events = int(
            normalized_trades[["ticker", "earnings_date"]]
            .drop_duplicates()
            .shape[0]
        )
    else:
        total_events = 0
    strategy_names = (
        [str(name) for name in strategies]
        if strategies is not None
        else enabled_strategies(rules)
    )
    counts: dict[str, dict[str, int]] = {}
    failures: list[str] = []
    if total_events < int(min_events):
        failures.append(f"earnings events {total_events} < {int(min_events)}")
    for strategy in strategy_names:
        counts[strategy] = {}
        for split in splits:
            count = int(
                (
                    (normalized_trades["strategy"] == strategy)
                    & (normalized_trades["split"] == split)
                ).sum()
            ) if not normalized_trades.empty else 0
            counts[strategy][str(split)] = count
            if count < int(min_trades):
                failures.append(
                    f"{strategy}/{split} trades {count} < {int(min_trades)}"
                )
    return {
        "passed": not failures,
        "total_earnings_events": total_events,
        "min_earnings_events": int(min_events),
        "min_trades_per_strategy_split": int(min_trades),
        "strategies": strategy_names,
        "splits": [str(split) for split in splits],
        "counts": counts,
        "failures": failures,
    }


# --- Statistik -------------------------------------------------------------


def compute_trade_metrics(
    trades: pd.DataFrame | Sequence[float],
    *,
    initial_capital_usd: float = 100000.0,
) -> dict[str, Any]:
    """Kostenbereinigte Kennzahlen, Drawdown, Stop-Raten und Kostenanteile."""
    if isinstance(trades, pd.DataFrame):
        frame = trades.copy()
        if "realized_net_pnl_usd" not in frame.columns:
            raise EvidenceError("trades missing realized_net_pnl_usd", 11)
        if "entry_date" in frame.columns or "trade_id" in frame.columns:
            frame = order_trades(frame)
        pnls = _numeric_series(frame, "realized_net_pnl_usd").dropna().to_numpy(dtype=float)
        if "gross_pnl_usd" in frame.columns:
            gross = float(_numeric_series(frame, "gross_pnl_usd").fillna(0.0).sum())
        else:
            gross = float(pnls.sum())
        fees = float(_numeric_series(frame, "fees_usd").fillna(0.0).sum()) if "fees_usd" in frame.columns else 0.0
        slippage = float(
            _numeric_series(frame, "slippage_usd").fillna(0.0).sum()
        ) if "slippage_usd" in frame.columns else 0.0
        exits = (
            frame.get("exit_reason", pd.Series("unknown", index=frame.index))
            .fillna("unknown")
            .astype(str)
        )
    else:
        values = [_finite(value) for value in trades]
        pnls = np.asarray([value for value in values if math.isfinite(value)], dtype=float)
        gross = float(pnls.sum())
        fees = 0.0
        slippage = 0.0
        exits = pd.Series(["unknown"] * len(pnls))

    n = int(pnls.size)
    if n == 0:
        return {
            "n_trades": 0,
            "mean_net_pnl_usd": None,
            "median_net_pnl_usd": None,
            "total_net_pnl_usd": 0.0,
            "gross_pnl_usd": 0.0,
            "fees_usd": 0.0,
            "slippage_usd": 0.0,
            "total_costs_usd": 0.0,
            "win_rate_pct": 0.0,
            "payoff_ratio": None,
            "max_drawdown_pct": 0.0,
            "stop_rate_pct": 0.0,
            "iv_time_stop_rate_pct": 0.0,
            "target_rate_pct": 0.0,
            "time_exit_rate_pct": 0.0,
            "earnings_exit_rate_pct": 0.0,
            "risk_halt_rate_pct": 0.0,
            "fees_share_pct": 0.0,
            "slippage_share_pct": 0.0,
            "cost_drag_pct_of_gross": 0.0,
        }

    wins = pnls[pnls > 0.0]
    losses = pnls[pnls < 0.0]
    avg_win = float(wins.mean()) if wins.size else math.nan
    avg_loss = float(losses.mean()) if losses.size else math.nan
    if wins.size and losses.size:
        payoff = _safe_ratio(avg_win, abs(avg_loss))
    elif wins.size:
        payoff = None
    elif losses.size:
        payoff = 0.0
    else:
        payoff = None
    cumulative = np.cumsum(pnls)
    equity = float(initial_capital_usd) + cumulative
    peaks = np.maximum.accumulate(np.concatenate([[float(initial_capital_usd)], equity]))[1:]
    drawdowns = np.where(peaks > 0.0, (peaks - equity) / peaks * 100.0, 0.0)
    total_costs = fees + slippage
    exit_counts = exits.value_counts()

    def _rate(reasons: Sequence[str]) -> float:
        return 100.0 * sum(int(exit_counts.get(reason, 0)) for reason in reasons) / n

    return {
        "n_trades": n,
        "mean_net_pnl_usd": float(pnls.mean()),
        "median_net_pnl_usd": float(np.median(pnls)),
        "total_net_pnl_usd": float(pnls.sum()),
        "gross_pnl_usd": gross,
        "fees_usd": fees,
        "slippage_usd": slippage,
        "total_costs_usd": total_costs,
        "win_rate_pct": 100.0 * float(wins.size) / n,
        "payoff_ratio": payoff,
        "max_drawdown_pct": float(drawdowns.max()) if drawdowns.size else 0.0,
        "stop_rate_pct": _rate(("underlying_stop", "risk_halt")),
        "iv_time_stop_rate_pct": _rate(("iv_time_stop",)),
        "target_rate_pct": _rate(("target",)),
        "time_exit_rate_pct": _rate(("time_exit",)),
        "earnings_exit_rate_pct": _rate(("earnings_exit",)),
        "risk_halt_rate_pct": _rate(("risk_halt",)),
        "fees_share_pct": (
            _safe_ratio(fees, total_costs) * 100.0 if total_costs > 0.0 else 0.0
        ),
        "slippage_share_pct": (
            _safe_ratio(slippage, total_costs) * 100.0 if total_costs > 0.0 else 0.0
        ),
        "cost_drag_pct_of_gross": (
            100.0 * total_costs / abs(gross) if abs(gross) > 1e-12 else 0.0
        ),
    }


def bootstrap_ci(
    values: Sequence[float],
    *,
    n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
    seed: int = DEFAULT_SEED,
    confidence: float = DEFAULT_CONFIDENCE,
) -> dict[str, Any]:
    """Deterministisches Bootstrap-Konfidenzintervall des Mittelwerts."""
    if int(n_bootstrap) < 1:
        raise EvidenceError("n_bootstrap must be >= 1", 1)
    if not (0.0 < float(confidence) < 1.0):
        raise EvidenceError("confidence must be between 0 and 1", 1)
    cleaned = np.asarray(
        [value for value in (_finite(item) for item in values) if math.isfinite(value)],
        dtype=float,
    )
    if cleaned.size == 0:
        return {
            "n": 0,
            "mean": None,
            "lower": None,
            "upper": None,
            "confidence": float(confidence),
            "n_bootstrap": int(n_bootstrap),
            "seed": int(seed),
        }
    cleaned = np.sort(cleaned)
    rng = np.random.default_rng(int(seed))
    indices = rng.integers(0, cleaned.size, size=(int(n_bootstrap), cleaned.size))
    means = cleaned[indices].mean(axis=1)
    alpha = 1.0 - float(confidence)
    lower, upper = np.percentile(
        means, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)]
    )
    return {
        "n": int(cleaned.size),
        "mean": float(cleaned.mean()),
        "std_error": float(means.std(ddof=1)) if means.size > 1 else 0.0,
        "lower": float(lower),
        "upper": float(upper),
        "confidence": float(confidence),
        "n_bootstrap": int(n_bootstrap),
        "seed": int(seed),
    }


def sign_test(values: Sequence[float]) -> dict[str, Any]:
    """Exakter zweiseitiger Vorzeichentest (Nullhypothese Median = 0)."""
    cleaned = [
        value for value in (_finite(item) for item in values) if math.isfinite(value)
    ]
    positives = sum(1 for value in cleaned if value > 0.0)
    negatives = sum(1 for value in cleaned if value < 0.0)
    zeros = len(cleaned) - positives - negatives
    n = positives + negatives
    if n == 0:
        p_value = 1.0
    else:
        tail = sum(math.comb(n, k) for k in range(0, min(positives, negatives) + 1))
        p_value = min(1.0, 2.0 * tail / (2.0 ** n))
    return {
        "n": n,
        "positive": positives,
        "negative": negatives,
        "zeros": zeros,
        "p_value": float(p_value),
    }


def permutation_test(
    values: Sequence[float],
    *,
    n_permutations: int = DEFAULT_N_PERMUTATIONS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Zweiseitiger Vorzeichen-Permutationstest des Mittelwerts."""
    if int(n_permutations) < 1:
        raise EvidenceError("n_permutations must be >= 1", 1)
    cleaned = np.asarray(
        [value for value in (_finite(item) for item in values) if math.isfinite(value)],
        dtype=float,
    )
    if cleaned.size == 0:
        return {
            "n": 0,
            "observed_mean": None,
            "p_value": 1.0,
            "n_permutations": int(n_permutations),
            "seed": int(seed),
        }
    cleaned = np.sort(cleaned)
    observed = float(cleaned.mean())
    rng = np.random.default_rng(int(seed))
    count = 0
    remaining = int(n_permutations)
    chunk_size = 1000
    threshold = abs(observed)
    while remaining > 0:
        size = min(chunk_size, remaining)
        signs = rng.integers(0, 2, size=(size, cleaned.size)) * 2 - 1
        perm_means = (signs * cleaned).mean(axis=1)
        count += int(np.count_nonzero(np.abs(perm_means) >= threshold - 1e-12))
        remaining -= size
    p_value = (count + 1.0) / (int(n_permutations) + 1.0)
    return {
        "n": int(cleaned.size),
        "observed_mean": observed,
        "p_value": float(p_value),
        "n_permutations": int(n_permutations),
        "seed": int(seed),
    }


def multiple_testing_correction(
    p_values: Sequence[float] | Mapping[str, float],
    *,
    method: str = "holm",
    alpha: float = DEFAULT_ALPHA,
) -> dict[str, Any]:
    """Holm-Bonferroni- oder Benjamini-Hochberg-Korrektur, deterministisch."""
    method_key = str(method).strip().lower()
    if method_key in {"bh", "benjamini-hochberg", "fdr_bh"}:
        method_key = "benjamini-hochberg"
    elif method_key == "holm":
        method_key = "holm"
    else:
        raise EvidenceError(f"unknown multiple testing method: {method}", 1)
    if isinstance(p_values, Mapping):
        names = [str(key) for key in p_values.keys()]
        raw = [float(p_values[key]) for key in p_values.keys()]
    else:
        raw = [float(value) for value in p_values]
        names = [str(index) for index in range(len(raw))]
    if any(not math.isfinite(value) or value < 0.0 or value > 1.0 for value in raw):
        raise EvidenceError("p_values must be finite and within [0, 1]", 1)
    m = len(raw)
    if m == 0:
        return {
            "method": method_key,
            "alpha": float(alpha),
            "names": [],
            "p_values": [],
            "adjusted_p_values": [],
            "rejected": [],
        }
    order = sorted(range(m), key=lambda index: (raw[index], index))
    adjusted_sorted = [0.0] * m
    if method_key == "holm":
        running = 0.0
        for rank, index in enumerate(order):
            candidate = min(1.0, (m - rank) * raw[index])
            running = max(running, candidate)
            adjusted_sorted[rank] = running
    else:
        running = 1.0
        for rank in range(m - 1, -1, -1):
            index = order[rank]
            candidate = min(1.0, raw[index] * m / (rank + 1))
            running = min(running, candidate)
            adjusted_sorted[rank] = running
    adjusted = [0.0] * m
    for rank, index in enumerate(order):
        adjusted[index] = adjusted_sorted[rank]
    return {
        "method": method_key,
        "alpha": float(alpha),
        "names": names,
        "p_values": raw,
        "adjusted_p_values": [float(value) for value in adjusted],
        "rejected": [bool(value <= float(alpha)) for value in adjusted],
    }


def stability_matrix(
    frame: pd.DataFrame | None,
    *,
    metric: str = "realized_net_pnl_usd",
) -> pd.DataFrame:
    """Ergebnis je Ticker, Quartal und Regime als deterministische Matrix."""
    columns = [
        "dimension",
        "value",
        "n_trades",
        "mean_metric",
        "median_metric",
        "win_rate_pct",
        "total_metric",
    ]
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return pd.DataFrame(columns=columns)
    if metric not in frame.columns:
        raise EvidenceError(f"stability matrix missing metric column: {metric}", 11)
    working = frame.copy()
    if "quarter" not in working.columns:
        date_col = next(
            (
                column
                for column in ("earnings_date", "event_date", "entry_date", "exit_date")
                if column in working.columns
            ),
            None,
        )
        working["quarter"] = (
            working[date_col].map(_quarter_from_date)
            if date_col is not None
            else "unknown"
        )
    working["_metric"] = _numeric_series(working, metric)
    working = working[working["_metric"].notna()]
    if working.empty:
        return pd.DataFrame(columns=columns)
    dimensions = []
    if "ticker" in working.columns:
        dimensions.append(("ticker", working["ticker"].astype(str)))
    if "quarter" in working.columns:
        dimensions.append(("quarter", working["quarter"].astype(str)))
    if "regime_tag" in working.columns:
        dimensions.append(("regime", working["regime_tag"].astype(str)))
    elif "regime" in working.columns:
        dimensions.append(("regime", working["regime"].astype(str)))
    rows: list[dict[str, Any]] = []
    for dimension, series in dimensions:
        working["_value"] = series
        for value in sorted(set(working["_value"])):
            subset = working.loc[working["_value"] == value, "_metric"].to_numpy(dtype=float)
            rows.append(
                {
                    "dimension": dimension,
                    "value": value,
                    "n_trades": int(subset.size),
                    "mean_metric": float(subset.mean()),
                    "median_metric": float(np.median(subset)),
                    "win_rate_pct": 100.0 * float(np.count_nonzero(subset > 0.0)) / subset.size,
                    "total_metric": float(subset.sum()),
                }
            )
    result = pd.DataFrame(rows, columns=columns)
    if result.empty:
        return result
    dimension_order = {"ticker": 0, "quarter": 1, "regime": 2}
    result["_order"] = result["dimension"].map(dimension_order).fillna(9)
    result = result.sort_values(["_order", "value"], kind="mergesort").drop(columns="_order")
    return result.reset_index(drop=True)


def detect_single_ticker_bias(
    frame: pd.DataFrame | None,
    *,
    metric: str = "realized_net_pnl_usd",
) -> dict[str, Any]:
    """Erkennt positive Befunde, die nur aus einem Ticker/Quartal stammen."""
    empty = {
        "single_ticker_bias": False,
        "single_episode_bias": False,
        "dominant_ticker": "",
        "dominant_ticker_share_pct": 0.0,
        "positive_tickers": 0,
        "total_tickers": 0,
        "ticker_means": {},
    }
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return empty
    if metric not in frame.columns or "ticker" not in frame.columns:
        return empty
    working = frame.copy()
    working["_metric"] = _numeric_series(working, metric)
    working = working[working["_metric"].notna()]
    if working.empty:
        return empty
    ticker_totals = working.groupby("ticker", sort=True)["_metric"].sum()
    ticker_means = working.groupby("ticker", sort=True)["_metric"].mean()
    total = float(working["_metric"].sum())
    positive = ticker_totals[ticker_totals > 0.0]
    dominant = str(ticker_totals.idxmax()) if not ticker_totals.empty else ""
    positive_sum = float(positive.sum())
    dominant_share = (
        100.0 * float(ticker_totals.max()) / positive_sum
        if positive_sum > 0.0 and float(ticker_totals.max()) > 0.0
        else 0.0
    )
    single_ticker = bool(total > 0.0 and int(positive.size) <= 1)
    single_episode = False
    if "quarter" in working.columns:
        quarter_totals = working.groupby("quarter", sort=True)["_metric"].sum()
        single_episode = bool(total > 0.0 and int((quarter_totals > 0.0).sum()) <= 1)
    return {
        "single_ticker_bias": single_ticker,
        "single_episode_bias": single_episode,
        "dominant_ticker": dominant,
        "dominant_ticker_share_pct": float(dominant_share),
        "positive_tickers": int(positive.size),
        "total_tickers": int(ticker_totals.size),
        "ticker_means": {
            str(ticker): float(value) for ticker, value in ticker_means.items()
        },
    }


__all__ = [
    "DEFAULT_ALPHA",
    "DEFAULT_CONFIDENCE",
    "DEFAULT_N_BOOTSTRAP",
    "DEFAULT_N_PERMUTATIONS",
    "DEFAULT_SEED",
    "EVIDENCE_LEVELS",
    "EvidenceError",
    "MIN_EARNINGS_EVENTS",
    "MIN_TRADES_PER_STRATEGY_SPLIT",
    "SPLITS",
    "VERDICT_INSUFFICIENT",
    "VERDICT_REFUTED",
    "VERDICT_SUPPORTED",
    "assert_tuning_scope",
    "bootstrap_ci",
    "compute_trade_metrics",
    "detect_single_ticker_bias",
    "enabled_strategies",
    "evaluate_sample_gate",
    "multiple_testing_correction",
    "normalize_events",
    "normalize_trades",
    "order_trades",
    "partition_events",
    "partition_trades",
    "permutation_test",
    "sanitize_recursive",
    "sign_test",
    "stability_matrix",
]
