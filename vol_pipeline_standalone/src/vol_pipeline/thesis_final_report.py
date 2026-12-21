"""Abschlussbericht, Urteilslogik und Evidenz-Gate (A40).

Führt die Ergebnisse aus A37 (Datenfundament), A38 (Event-Study/Regeln) und
A39 (Journal/Simulation/Stress) zu einem deterministischen Abschlussbericht
zusammen. Je These-Element und Strategie wird ein explizites Urteil
(``gestützt`` / ``widerlegt`` / ``nicht prüfbar (Datenlage)``) mit Begründung,
Konfidenz, Stichprobe, Kostengrößen und Datenlimitationen erzeugt.

Es gibt keine Promotion-Empfehlung und keine Änderung an Produktionsmodellen:
jede Produktionsänderung setzt eine ausdrückliche menschliche Freigabe voraus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

import pandas as pd

from vol_pipeline import __version__, config_guard, thesis_evidence as ev, thesis_rules
from vol_pipeline.sources import common

DEFAULT_OUT_DIR = "artifacts/thesis"
FINAL_REPORT_MD = "final_report.md"
FINAL_SUMMARY_CSV = "final_summary.csv"
FINAL_MANIFEST_JSON = "final_manifest.json"
FINAL_EQUITY_PNG = "final_equity.png"
FINAL_DRAWDOWN_PNG = "final_drawdown.png"
FINAL_EXIT_REASONS_PNG = "final_exit_reasons.png"
FINAL_IV_PROXY_PNG = "final_iv_proxy_curves.png"
FINAL_COVERAGE_PNG = "final_coverage.png"
FINAL_PNGS = (
    FINAL_EQUITY_PNG,
    FINAL_DRAWDOWN_PNG,
    FINAL_EXIT_REASONS_PNG,
    FINAL_IV_PROXY_PNG,
    FINAL_COVERAGE_PNG,
)
FINAL_ARTIFACTS = (
    FINAL_SUMMARY_CSV,
    *FINAL_PNGS,
    FINAL_REPORT_MD,
    FINAL_MANIFEST_JSON,
)
SOFTWARE_METADATA = {"Software": "vol_pipeline_standalone"}

THESIS_ELEMENTS: dict[int, str] = {
    1: "Systematische Volatilitätsmuster (Pre-Earnings-IV-Ramp / Post-Earnings-IV-Crush)",
    2: "Prozessdisziplin & Law of Large Numbers (Stichprobenstabilität, kleine Positionsgrößen, Zyklusverteilung)",
    3: "Empirische Quantifizierung & regelbasierter Ausstieg (Quantify & Qualify, IV-Zeit-Stopp, Underlying-Stopp)",
    4: "Kontrolliertes Risiko durch Stresstesting (< 1 % Extremverlust, Circuit Breaker)",
}

FINAL_SUMMARY_COLUMNS = (
    "thesis_element",
    "element_title",
    "strategy",
    "verdict",
    "reason_code",
    "reason",
    "confidence",
    "data_basis",
    "split",
    "n_events_total",
    "n_trades_confirmation",
    "n_trades_exploration",
    "n_trades_validation",
    "n_trades_test",
    "n_trades_oot",
    "metric_name",
    "metric_mean",
    "metric_median",
    "metric_ci_lower",
    "metric_ci_upper",
    "mean_net_pnl_usd",
    "median_net_pnl_usd",
    "win_rate_pct",
    "payoff_ratio",
    "max_drawdown_pct",
    "stop_rate_pct",
    "iv_time_stop_rate_pct",
    "fees_usd",
    "slippage_usd",
    "fees_share_pct",
    "slippage_share_pct",
    "cost_drag_pct_of_gross",
    "p_value_raw",
    "p_value_adjusted",
    "p_adjust_method",
    "single_ticker_bias",
    "n_market_iv_events",
    "n_proxy_events",
    "alpha",
    "seed",
    "n_bootstrap",
    "n_permutations",
    "limitations",
)

_A37_LIMITATIONS = (
    "DoltHub-Optionsdaten sind EOD-Community-Daten (keine Intraday-/OPRA-Fills, keine echte Börsen-/OPRA-Lizenz; nur interne Forschung, keine Redistribution).",
    "Alpaca-Indicative ist ab 2024-02-01 verfügbar, kein OPRA-Feed, 15-Minuten-Verzögerung, kleinere Stichprobe — als Gegenprobe separat ausgewiesen.",
    "Wo keine echte IV-Historie vorliegt, werden nur Proxy-Ergebnisse (proxy_not_iv) und die getrennte Forward-Snapshot-Perspektive geführt; echte IV-Muster sind dann nicht historisch prüfbar mit freien Quellen.",
    "QuantLib-Theoriepreise (quantlib_theory) basieren auf Flat-IV-Annahmen (kein Skew/Term Structure) und sind ausdrücklich keine echten Fills.",
    "Die < 1 %-Extremverlust-Grenze und der Circuit Breaker sind Modell-/Simulationsannahmen, kein empirischer Datenbeleg.",
)


class EvidenceError(ev.EvidenceError):
    """Kompatibler Fehlertyp des Abschlussberichts."""


# --- Formatierung ----------------------------------------------------------


def _fmt_num(value: Any, digits: int = 6) -> str:
    if value is None:
        return "n/a"
    try:
        if isinstance(value, bool):
            return "true" if value else "false"
        number = float(value)
    except (TypeError, ValueError):
        return ev._scrub_text(value)
    if not math.isfinite(number):
        return "n/a"
    return f"{number:.{digits}f}"


def _fmt_pct(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if not math.isfinite(number):
        return "n/a"
    return f"{number:.2f} %"


def _table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def _frame_sha256(frame: pd.DataFrame) -> str:
    if frame is None or frame.empty:
        payload = ""
    else:
        payload = "\n".join(
            sorted(str(value) for value in frame.astype(str).values.ravel().tolist())
        )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _json_sha256(value: Any) -> str:
    text = json.dumps(
        ev.sanitize_recursive(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- Eingaben laden --------------------------------------------------------


def _load_rules(
    rules: Mapping[str, Any] | None,
    rules_path: Path | None,
    expected_rules_hash: str | None,
) -> tuple[dict[str, Any], str]:
    try:
        if rules is not None:
            resolved = dict(rules)
        elif rules_path is not None:
            resolved = thesis_rules.load_rules_checked(Path(rules_path))
        else:
            resolved = thesis_rules.load_rules_checked()
        rules_hash = thesis_rules.pre_registration_hash(resolved)
        if expected_rules_hash is not None:
            thesis_rules.assert_rules_frozen(resolved, str(expected_rules_hash))
    except thesis_rules.RulesError as exc:
        raise EvidenceError(exc.public_message, exc.exit_code or 1) from None
    return resolved, rules_hash


def _read_records(path: Path, *, label: str, exit_code: int = 10) -> pd.DataFrame:
    target = Path(path)
    if not target.is_file():
        raise EvidenceError(f"missing {label} input", exit_code)
    try:
        if target.suffix.lower() == ".json":
            payload = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(payload, Mapping):
                if isinstance(payload.get("trades"), list):
                    payload = payload["trades"]
                elif isinstance(payload.get("events"), list):
                    payload = payload["events"]
                elif isinstance(payload.get("records"), list):
                    payload = payload["records"]
            if not isinstance(payload, list):
                raise EvidenceError(f"{label} json must contain a list", 11)
            return pd.DataFrame(payload)
        return pd.read_csv(target)
    except EvidenceError:
        raise
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"{label} input unreadable", exit_code) from exc


def _read_meta(path: Path) -> dict[str, Any]:
    target = Path(path)
    if not target.is_file():
        raise EvidenceError("missing meta input", 10)
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise EvidenceError("meta input unreadable", 10) from exc
    if not isinstance(payload, Mapping):
        raise EvidenceError("meta json must contain an object", 11)
    return dict(payload)


# --- Urteilslogik ----------------------------------------------------------


def _strategy_sample_failures(gate: Mapping[str, Any], strategy: str) -> list[str]:
    failures: list[str] = []
    if int(gate["total_earnings_events"]) < int(gate["min_earnings_events"]):
        failures.append(
            f"earnings events {gate['total_earnings_events']} < {gate['min_earnings_events']}"
        )
    min_trades = int(gate["min_trades_per_strategy_split"])
    for split in gate["splits"]:
        count = int(gate["counts"].get(strategy, {}).get(split, 0))
        if count < min_trades:
            failures.append(f"{strategy}/{split} trades {count} < {min_trades}")
    return failures


def _sample_summary(
    trades_partition: Mapping[str, Any],
    events_partition: Mapping[str, Any],
    strategy: str,
    gate: Mapping[str, Any],
) -> dict[str, Any]:
    all_trades = trades_partition["all"]
    strategy_trades = all_trades[all_trades["strategy"] == strategy] if not all_trades.empty else all_trades
    counts_by_split = {}
    for split in ev.SPLITS:
        counts_by_split[split] = int((strategy_trades["split"] == split).sum()) if not strategy_trades.empty else 0
    confirmation_events = events_partition["confirmation"]
    market_iv = int(
        ((confirmation_events.get("evidence_level", pd.Series(dtype=str)) == "market_iv")).sum()
    ) if not confirmation_events.empty else 0
    proxy = int(
        ((confirmation_events.get("evidence_level", pd.Series(dtype=str)) == "proxy_not_iv")).sum()
    ) if not confirmation_events.empty else 0
    return {
        "n_events_total": int(gate["total_earnings_events"]),
        "n_trades_confirmation": counts_by_split["validation"] + counts_by_split["test"],
        "n_trades_exploration": counts_by_split["explore"],
        "n_trades_validation": counts_by_split["validation"],
        "n_trades_test": counts_by_split["test"],
        "n_trades_oot": int(strategy_trades["is_oot_ticker"].astype(bool).sum()) if not strategy_trades.empty else 0,
        "counts_by_split": counts_by_split,
        "n_market_iv_events": market_iv,
        "n_proxy_events": proxy,
    }


def _base_verdict(
    *,
    element: int,
    strategy: str,
    verdict: str,
    reason_code: str,
    reason: str,
    confidence: str,
    data_basis: str,
    split: str,
    sample: Mapping[str, Any],
    metrics: Mapping[str, Any],
    stability: Mapping[str, Any],
    limitations: Sequence[str],
    sources: Sequence[str],
    p_value_raw: float | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    record = {
        "thesis_element": int(element),
        "element_title": THESIS_ELEMENTS[int(element)],
        "strategy": str(strategy),
        "verdict": verdict,
        "reason_code": reason_code,
        "reason": reason,
        "confidence": confidence,
        "data_basis": data_basis,
        "split": split,
        "evidence_tag": "confirmation",
        "sample": dict(sample),
        "metrics": dict(metrics),
        "stability": dict(stability),
        "single_ticker_bias": bool(stability.get("single_ticker_bias", False)),
        "limitations": list(limitations),
        "sources": list(sources),
        "p_value_raw": p_value_raw,
        "p_value_adjusted": None,
        "p_adjust_method": None,
        "confidence_level": ev.DEFAULT_CONFIDENCE,
    }
    if extra:
        record.update(dict(extra))
    return record


def _confidence_label(n_effective: int, p_adjusted: float | None, significant: bool) -> str:
    if n_effective >= 60 and (p_adjusted is None or p_adjusted <= 0.01):
        return "hoch"
    if n_effective >= 30 and (p_adjusted is None or p_adjusted <= 0.05 or not significant):
        return "mittel"
    return "niedrig"


def _trade_metrics_with_ci(
    trades: pd.DataFrame,
    *,
    seed: int,
    n_bootstrap: int,
    n_permutations: int,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    metrics = ev.compute_trade_metrics(trades)
    pnls = trades["realized_net_pnl_usd"].tolist() if not trades.empty else []
    ci = ev.bootstrap_ci(pnls, n_bootstrap=n_bootstrap, seed=seed)
    permutation = ev.permutation_test(pnls, n_permutations=n_permutations, seed=seed)
    sign = ev.sign_test(pnls)
    metrics["ci_lower"] = ci["lower"]
    metrics["ci_upper"] = ci["upper"]
    metrics["bootstrap_seed"] = int(seed)
    metrics["n_bootstrap"] = int(n_bootstrap)
    metrics["p_value_permutation"] = permutation["p_value"]
    metrics["p_value_sign"] = sign["p_value"]
    return metrics, ci, permutation, sign


def evaluate_verdicts(
    *,
    trades: pd.DataFrame | None,
    events: pd.DataFrame | None,
    rules: Mapping[str, Any] | None,
    meta: Mapping[str, Any] | None = None,
    seed: int = ev.DEFAULT_SEED,
    n_bootstrap: int = ev.DEFAULT_N_BOOTSTRAP,
    n_permutations: int = ev.DEFAULT_N_PERMUTATIONS,
    alpha: float = ev.DEFAULT_ALPHA,
    min_events: int = ev.MIN_EARNINGS_EVENTS,
    min_trades: int = ev.MIN_TRADES_PER_STRATEGY_SPLIT,
) -> dict[str, Any]:
    """Berechnet Urteile je These-Element und Strategie deterministisch."""
    normalized_trades = ev.normalize_trades(trades, rules)
    normalized_events = ev.normalize_events(events, rules)
    trade_parts = ev.partition_trades(normalized_trades, rules)
    event_parts = ev.partition_events(normalized_events, rules)
    gate = ev.evaluate_sample_gate(
        normalized_trades,
        normalized_events,
        rules,
        min_events=min_events,
        min_trades=min_trades,
    )
    strategies = ev.enabled_strategies(rules)
    meta_map = dict(meta or {})
    verdicts: list[dict[str, Any]] = []
    stability_by_strategy: dict[str, dict[str, Any]] = {}
    oot_summary: dict[str, dict[str, Any]] = {}

    for strategy in strategies:
        confirmation = trade_parts["confirmation"]
        strategy_rows = (
            confirmation[confirmation["strategy"] == strategy].reset_index(drop=True)
            if not confirmation.empty
            else confirmation
        )
        all_strategy = (
            normalized_trades[normalized_trades["strategy"] == strategy].reset_index(drop=True)
            if not normalized_trades.empty
            else normalized_trades
        )
        oot_rows = (
            all_strategy[all_strategy["is_oot_ticker"].astype(bool)].reset_index(drop=True)
            if not all_strategy.empty
            else all_strategy
        )
        oot_summary[strategy] = {
            "n_trades": int(len(oot_rows)),
            "n_events": int(
                len(
                    event_parts["oot_holdout"].loc[
                        event_parts["oot_holdout"]["evidence_level"] == "market_iv"
                    ]
                )
            )
            if not event_parts["oot_holdout"].empty
            else 0,
            "mean_net_pnl_usd": (
                float(oot_rows["realized_net_pnl_usd"].mean())
                if not oot_rows.empty
                else None
            ),
            "total_net_pnl_usd": (
                float(oot_rows["realized_net_pnl_usd"].sum())
                if not oot_rows.empty
                else None
            ),
        }
        sample = _sample_summary(trade_parts, event_parts, strategy, gate)
        sample_failures = _strategy_sample_failures(gate, strategy)
        base_split = "confirmation (validation+test, ohne OOT-Holdout); Exploration nur Tuning"

        metrics, ci, permutation, sign = _trade_metrics_with_ci(
            strategy_rows,
            seed=seed,
            n_bootstrap=n_bootstrap,
            n_permutations=n_permutations,
        )
        matrix = ev.stability_matrix(strategy_rows, metric="realized_net_pnl_usd")
        bias = ev.detect_single_ticker_bias(strategy_rows, metric="realized_net_pnl_usd")
        stability_by_strategy[strategy] = {
            "matrix": matrix,
            "bias": bias,
            "sample": sample,
        }

        base_limits = list(_A37_LIMITATIONS)
        sources = [
            "A37: Thesis-Datenfundament & Machbarkeits-Gate (docs/THESIS_DATA_SOURCES.md)",
            "A38: IV-Event-Study & Regeldefinition (config/thesis_rules.yaml, Pre-Registration-Hash)",
            "A39: Optionsstruktur-, Journal- & Risikosimulation (docs/THESIS_SIMULATION.md)",
        ]

        # --- These-Element 1: Volatilitätsmuster (A38 Event-Study) ---------
        metric_name = "ramp_rel" if strategy == "S1" else "crush_pct"
        metric_label = "Pre-Earnings-IV-Ramp (ramp_rel)" if strategy == "S1" else "Post-Earnings-IV-Crush (crush_pct)"
        conf_events = event_parts["confirmation"]
        all_events = event_parts["all"]
        market_all = (
            all_events[all_events["evidence_level"] == "market_iv"]
            if not all_events.empty
            else all_events
        )
        market_conf = (
            conf_events[conf_events["evidence_level"] == "market_iv"]
            if not conf_events.empty
            else conf_events
        )
        proxy_all = (
            all_events[all_events["evidence_level"] == "proxy_not_iv"]
            if not all_events.empty
            else all_events
        )
        event_metrics: dict[str, Any] = {
            "metric_name": metric_name,
            "mean": None,
            "median": None,
            "ci_lower": None,
            "ci_upper": None,
            "p_value_permutation": None,
            "p_value_sign": None,
            "n_market_iv_events": int(len(market_conf)),
            "n_proxy_events": int(len(proxy_all)),
        }
        if normalized_events.empty:
            record = _base_verdict(
                element=1,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="no_event_study",
                reason="Keine A38-Event-Study-Events übergeben; Element 1 ist nicht prüfbar (Datenlage).",
                confidence="niedrig",
                data_basis="A38 Event-Study (fehlende Events)",
                split=base_split,
                sample=sample,
                metrics=event_metrics,
                stability={},
                limitations=base_limits,
                sources=sources,
            )
        elif market_all.empty:
            if not proxy_all.empty:
                reason_code = "proxy_only_no_market_iv"
                reason = (
                    "Es liegen keine Markt-IV-Events vor, nur Proxy-Ergebnisse (proxy_not_iv); "
                    "Element 1 ist nicht historisch prüfbar mit freien Quellen."
                )
                limits = [
                    *base_limits,
                    "Element 1: nicht historisch prüfbar mit freien Quellen — nur Proxy-Ergebnisse, keine echte IV-Historie.",
                ]
            elif not all_events[all_events["evidence_level"] == "theoretical_model"].empty:
                reason_code = "theoretical_only_no_market_iv"
                reason = "Es liegen nur theoretische Modell-Events vor, keine Markt-IV-Historie."
                limits = list(base_limits)
            else:
                reason_code = "missing_market_iv"
                reason = "Es liegen keine auswertbaren Markt-IV-Events vor."
                limits = list(base_limits)
            record = _base_verdict(
                element=1,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code=reason_code,
                reason=reason,
                confidence="niedrig",
                data_basis="A38 Event-Study (Proxy/Modell statt Markt-IV)",
                split=base_split,
                sample=sample,
                metrics=event_metrics,
                stability={},
                limitations=limits,
                sources=sources,
            )
        elif market_conf.empty:
            record = _base_verdict(
                element=1,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="no_confirmation_market_iv",
                reason=(
                    "Markt-IV-Events liegen nur außerhalb der Bestätigungsstichprobe "
                    "(Explore oder OOT) vor; Split-Trennung erlaubt kein Urteil aus Tuning-Daten."
                ),
                confidence="niedrig",
                data_basis="A38 Event-Study (Bestätigungs-Split ohne Markt-IV)",
                split=base_split,
                sample=sample,
                metrics=event_metrics,
                stability={},
                limitations=base_limits,
                sources=sources,
            )
        else:
            series_values = market_conf[metric_name].dropna().tolist()
            if len(series_values) < int(min_trades):
                record = _base_verdict(
                    element=1,
                    strategy=strategy,
                    verdict=ev.VERDICT_INSUFFICIENT,
                    reason_code="insufficient_market_iv_sample",
                    reason=(
                        f"Zu wenige Markt-IV-Events in der Bestätigungsstichprobe "
                        f"({len(series_values)} < {int(min_trades)}) für Element 1."
                    ),
                    confidence="niedrig",
                    data_basis="A38 Event-Study (Markt-IV, Bestätigungssplit)",
                    split=base_split,
                    sample=sample,
                    metrics=event_metrics,
                    stability={},
                    limitations=base_limits,
                    sources=sources,
                )
            else:
                event_metrics, event_ci, event_perm, event_sign = _trade_metrics_with_ci(
                    market_conf.assign(realized_net_pnl_usd=market_conf[metric_name]),
                    seed=seed,
                    n_bootstrap=n_bootstrap,
                    n_permutations=n_permutations,
                )
                event_metrics.update(
                    {
                        "metric_name": metric_name,
                        "mean": event_ci["mean"],
                        "median": float(market_conf[metric_name].median()),
                        "ci_lower": event_ci["lower"],
                        "ci_upper": event_ci["upper"],
                        "p_value_permutation": event_perm["p_value"],
                        "p_value_sign": event_sign["p_value"],
                        "n_market_iv_events": int(len(market_conf)),
                        "n_proxy_events": int(len(proxy_all)),
                    }
                )
                event_matrix = ev.stability_matrix(market_conf, metric=metric_name)
                event_bias = ev.detect_single_ticker_bias(market_conf, metric=metric_name)
                event_stability = {
                    "single_ticker_bias": event_bias["single_ticker_bias"],
                    "single_episode_bias": event_bias["single_episode_bias"],
                    "dominant_ticker": event_bias["dominant_ticker"],
                    "positive_tickers": event_bias["positive_tickers"],
                    "total_tickers": event_bias["total_tickers"],
                    "matrix": event_matrix.to_dict("records"),
                }
                mean_value = float(event_ci["mean"])
                lower = event_ci["lower"]
                upper = event_ci["upper"]
                limits = list(base_limits)
                if not proxy_all.empty:
                    limits.append(
                        "Proxy-Events (proxy_not_iv) sind getrennt ausgewiesen und ersetzen keine Markt-IV-Historie."
                    )
                if event_bias["single_ticker_bias"] or event_bias["single_episode_bias"]:
                    verdict = ev.VERDICT_REFUTED
                    reason_code = "single_ticker_bias"
                    reason = (
                        f"Positiver Befund für {metric_label} stammt nur aus einem Ticker/Quartal "
                        "→ nicht robust / single-ticker bias."
                    )
                elif mean_value <= 0.0 or (upper is not None and upper <= 0.0):
                    verdict = ev.VERDICT_REFUTED
                    reason_code = "negative_or_zero_expectation"
                    reason = (
                        f"Mittleres {metric_label} in der Bestätigungsstichprobe ist nicht positiv "
                        f"(mean={_fmt_num(mean_value)}, 95%-CI=[{_fmt_num(lower)}, {_fmt_num(upper)}])."
                    )
                else:
                    verdict = ev.VERDICT_SUPPORTED
                    reason_code = "positive_market_iv_pattern"
                    reason = (
                        f"Markt-IV-Muster {metric_label} ist positiv mit 95%-CI oberhalb 0 "
                        f"(mean={_fmt_num(mean_value)}, 95%-CI=[{_fmt_num(lower)}, {_fmt_num(upper)}]); "
                        "Signifikanz wird nach Holm-Korrektur geprüft."
                    )
                n_eff = int(len(market_conf))
                record = _base_verdict(
                    element=1,
                    strategy=strategy,
                    verdict=verdict,
                    reason_code=reason_code,
                    reason=reason,
                    confidence=_confidence_label(n_eff, None, verdict == ev.VERDICT_SUPPORTED),
                    data_basis=(
                        "A38 Event-Study: Markt-IV-Events (dolt_options_eod/alpaca_indicative/market_iv_snapshot); "
                        f"Proxy getrennt ({len(proxy_all)} Events)"
                    ),
                    split=base_split,
                    sample=sample,
                    metrics=event_metrics,
                    stability=event_stability,
                    limitations=limits,
                    sources=sources,
                    p_value_raw=float(event_perm["p_value"]),
                )
        verdicts.append(record)

        # --- These-Element 2: Prozessdisziplin & LLN -----------------------
        if sample_failures:
            record = _base_verdict(
                element=2,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="insufficient_sample",
                reason=(
                    "Mindeststichprobe nicht erreicht ("
                    + "; ".join(sample_failures)
                    + ") → Urteil nicht bestanden, Datenlage unzureichend."
                ),
                confidence="niedrig",
                data_basis="A39 Trade-Journal (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
                extra={"sample_failures": sample_failures},
            )
        elif bias["single_ticker_bias"] or bias["single_episode_bias"]:
            record = _base_verdict(
                element=2,
                strategy=strategy,
                verdict=ev.VERDICT_REFUTED,
                reason_code="single_ticker_bias",
                reason="Stichprobenstabilität nicht belegt: positiver Befund nur aus einem Ticker/Quartal.",
                confidence="mittel",
                data_basis="A39 Trade-Journal (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
            )
        elif not strategy_rows.empty and "risk_per_contract_usd" in strategy_rows.columns:
            risk_values = pd.to_numeric(
                strategy_rows["risk_per_contract_usd"], errors="coerce"
            )
            if risk_values.isna().all():
                record = _base_verdict(
                    element=2,
                    strategy=strategy,
                    verdict=ev.VERDICT_INSUFFICIENT,
                    reason_code="missing_position_sizing_evidence",
                    reason="Positionsgrößen-/Risikodaten fehlen im Journal; kleine Positionsgrößen nicht prüfbar.",
                    confidence="niedrig",
                    data_basis="A39 Trade-Journal (fehlende Risikodaten)",
                    split=base_split,
                    sample=sample,
                    metrics=metrics,
                    stability=bias,
                    limitations=base_limits,
                    sources=sources,
                )
            else:
                risk_pct = (
                    risk_values.astype(float)
                    * strategy_rows["contracts"].astype(float)
                    / strategy_rows["capital_usd"].astype(float)
                    * 100.0
                )
                max_risk_pct = float(risk_pct.max())
                ticker_count = int(strategy_rows["ticker"].nunique())
                quarter_count = int(strategy_rows["quarter"].nunique())
                metrics = {**metrics, "max_risk_per_trade_pct": max_risk_pct}
                if max_risk_pct <= 1.0 + 1e-9 and ticker_count >= 2 and quarter_count >= 2:
                    record = _base_verdict(
                        element=2,
                        strategy=strategy,
                        verdict=ev.VERDICT_SUPPORTED,
                        reason_code="sample_stable_small_positions",
                        reason=(
                            f"Mindeststichprobe erfüllt, Risiko je Trade <= 1 % "
                            f"(max {_fmt_num(max_risk_pct, 4)} %), {ticker_count} Ticker und "
                            f"{quarter_count} Quartale ohne Single-Ticker-Bias."
                        ),
                        confidence=_confidence_label(int(len(strategy_rows)), None, True),
                        data_basis="A39 Trade-Journal + Stress-/Positionsgrößenfelder (Bestätigungssplit, ohne OOT)",
                        split=base_split,
                        sample=sample,
                        metrics=metrics,
                        stability=bias,
                        limitations=base_limits,
                        sources=sources,
                    )
                else:
                    record = _base_verdict(
                        element=2,
                        strategy=strategy,
                        verdict=ev.VERDICT_REFUTED,
                        reason_code="position_or_cycle_concentration",
                        reason=(
                            f"Prozessdisziplin nicht belegt: max Risiko/Trade {_fmt_num(max_risk_pct, 4)} % "
                            f"(<=1 % gefordert), {ticker_count} Ticker, {quarter_count} Quartale."
                        ),
                        confidence="mittel",
                        data_basis="A39 Trade-Journal + Stress-/Positionsgrößenfelder (Bestätigungssplit, ohne OOT)",
                        split=base_split,
                        sample=sample,
                        metrics=metrics,
                        stability=bias,
                        limitations=base_limits,
                        sources=sources,
                    )
        else:
            record = _base_verdict(
                element=2,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="missing_position_sizing_evidence",
                reason="Keine Trades in der Bestätigungsstichprobe; Prozessdisziplin nicht prüfbar.",
                confidence="niedrig",
                data_basis="A39 Trade-Journal (leere Bestätigungsstichprobe)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
            )
        verdicts.append(record)

        # --- These-Element 3: Empirische Quantifizierung & Ausstieg --------
        if sample_failures:
            record = _base_verdict(
                element=3,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="insufficient_sample",
                reason=(
                    "Mindeststichprobe nicht erreicht ("
                    + "; ".join(sample_failures)
                    + ") → Urteil nicht bestanden, Datenlage unzureichend."
                ),
                confidence="niedrig",
                data_basis="A39 Trade-Journal (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
                extra={"sample_failures": sample_failures},
            )
        elif bias["single_ticker_bias"] or bias["single_episode_bias"]:
            record = _base_verdict(
                element=3,
                strategy=strategy,
                verdict=ev.VERDICT_REFUTED,
                reason_code="single_ticker_bias",
                reason="Positiver Befund stammt nur aus einem Ticker/Quartal → nicht robust / single-ticker bias.",
                confidence="mittel",
                data_basis="A39 Trade-Journal (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
                p_value_raw=float(permutation["p_value"]),
            )
        elif strategy_rows.empty:
            record = _base_verdict(
                element=3,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="insufficient_sample",
                reason="Keine Trades in der Bestätigungsstichprobe.",
                confidence="niedrig",
                data_basis="A39 Trade-Journal (leere Bestätigungsstichprobe)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
            )
        else:
            mean_value = float(metrics["mean_net_pnl_usd"])
            lower = metrics["ci_lower"]
            upper = metrics["ci_upper"]
            if mean_value <= 0.0 or (upper is not None and upper <= 0.0):
                verdict = ev.VERDICT_REFUTED
                reason_code = "negative_or_zero_expectation"
                reason = (
                    f"Kostenbereinigter Erwartungswert in der Bestätigungsstichprobe ist nicht positiv "
                    f"(mean={_fmt_num(mean_value)} USD, 95%-CI=[{_fmt_num(lower)}, {_fmt_num(upper)}])."
                )
            elif lower is not None and lower > 0.0:
                verdict = ev.VERDICT_SUPPORTED
                reason_code = "positive_after_cost_expectation"
                reason = (
                    f"Kostenbereinigter Erwartungswert positiv mit 95%-CI oberhalb 0 "
                    f"(mean={_fmt_num(mean_value)} USD, 95%-CI=[{_fmt_num(lower)}, {_fmt_num(upper)}]); "
                    "Signifikanz wird nach Holm-Korrektur geprüft."
                )
            else:
                verdict = ev.VERDICT_REFUTED
                reason_code = "no_significant_positive_edge"
                reason = (
                    f"95%-Bootstrap-Intervall schließt 0 ein oder liegt nicht oberhalb 0 "
                    f"(mean={_fmt_num(mean_value)} USD, 95%-CI=[{_fmt_num(lower)}, {_fmt_num(upper)}])."
                )
            n_eff = int(len(strategy_rows))
            record = _base_verdict(
                element=3,
                strategy=strategy,
                verdict=verdict,
                reason_code=reason_code,
                reason=reason,
                confidence=_confidence_label(n_eff, None, verdict == ev.VERDICT_SUPPORTED),
                data_basis="A39 Trade-Journal: kostenbereinigte P&L, Exit-Gründe, Gebühren/Slippage (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
                p_value_raw=float(permutation["p_value"]),
            )
        verdicts.append(record)

        # --- These-Element 4: Kontrolliertes Risiko / Stresstest -----------
        if sample_failures:
            record = _base_verdict(
                element=4,
                strategy=strategy,
                verdict=ev.VERDICT_INSUFFICIENT,
                reason_code="insufficient_sample",
                reason=(
                    "Mindeststichprobe nicht erreicht ("
                    + "; ".join(sample_failures)
                    + ") → Urteil nicht bestanden, Datenlage unzureichend."
                ),
                confidence="niedrig",
                data_basis="A39 Journal + Stress-Meta (Bestätigungssplit, ohne OOT)",
                split=base_split,
                sample=sample,
                metrics=metrics,
                stability=bias,
                limitations=base_limits,
                sources=sources,
                extra={"sample_failures": sample_failures},
            )
        else:
            breach_reasons: list[str] = []
            stress_meta = meta_map.get("stress") if isinstance(meta_map, Mapping) else None
            stress_checked = False
            structures_checked = 0
            if isinstance(stress_meta, Mapping) and stress_meta:
                stress_checked = True
                cap = ev._finite(stress_meta.get("max_extreme_event_loss_pct"))
                if math.isfinite(cap) and cap > 1.0 + 1e-9:
                    breach_reasons.append(
                        f"max_extreme_event_loss_pct {_fmt_num(cap, 4)} > 1.0"
                    )
                structures = stress_meta.get("structures")
                if isinstance(structures, list) and structures:
                    for entry in structures:
                        if not isinstance(entry, Mapping):
                            continue
                        structures_checked += 1
                        max_loss = ev._finite(entry.get("max_loss_pct"))
                        if math.isfinite(max_loss) and max_loss > 1.0 + 1e-9:
                            breach_reasons.append(
                                f"Struktur {entry.get('trade_id', '?')} max_loss_pct {_fmt_num(max_loss, 4)} > 1.0"
                            )
                        allowed = entry.get("allowed_contracts")
                        entered = entry.get("entered_contracts", 0)
                        if allowed is not None:
                            try:
                                if int(allowed) < 1:
                                    breach_reasons.append(
                                        f"Struktur {entry.get('trade_id', '?')} allowed_contracts < 1"
                                    )
                                if int(entered) > int(allowed):
                                    breach_reasons.append(
                                        f"Struktur {entry.get('trade_id', '?')} entered_contracts > allowed_contracts"
                                    )
                            except (TypeError, ValueError):
                                breach_reasons.append(
                                    f"Struktur {entry.get('trade_id', '?')} ungültige Kontraktzahlen"
                                )
            risk_known = False
            max_risk_pct = None
            if not strategy_rows.empty and "risk_per_contract_usd" in strategy_rows.columns:
                risk_values = pd.to_numeric(
                    strategy_rows["risk_per_contract_usd"], errors="coerce"
                )
                if risk_values.notna().any():
                    risk_known = True
                    risk_pct = (
                        risk_values.astype(float)
                        * strategy_rows["contracts"].astype(float)
                        / strategy_rows["capital_usd"].astype(float)
                        * 100.0
                    )
                    max_risk_pct = float(risk_pct.max())
                    if max_risk_pct > 1.0 + 1e-9:
                        breach_reasons.append(
                            f"max Risiko/Trade {_fmt_num(max_risk_pct, 4)} % > 1 %"
                        )
            if metrics["max_drawdown_pct"] > 12.0 + 1e-9:
                breach_reasons.append(
                    f"max Drawdown {_fmt_num(metrics['max_drawdown_pct'])} % > 12 % (Halt-Zone)"
                )
            metrics = {
                **metrics,
                "stress_checked": stress_checked,
                "stress_structures_checked": structures_checked,
                "max_risk_per_trade_pct": max_risk_pct,
                "breach_reasons": list(breach_reasons),
            }
            if breach_reasons:
                record = _base_verdict(
                    element=4,
                    strategy=strategy,
                    verdict=ev.VERDICT_REFUTED,
                    reason_code="risk_cap_breach",
                    reason="Risikogrenze verletzt: " + "; ".join(breach_reasons),
                    confidence="mittel",
                    data_basis="A39 Stress-Meta + Journal (Extremverlust, <1%-Cap, Circuit Breaker)",
                    split=base_split,
                    sample=sample,
                    metrics=metrics,
                    stability=bias,
                    limitations=base_limits,
                    sources=sources,
                )
            elif not stress_checked and not risk_known:
                record = _base_verdict(
                    element=4,
                    strategy=strategy,
                    verdict=ev.VERDICT_INSUFFICIENT,
                    reason_code="missing_stress_evidence",
                    reason="Keine Stress-Meta- oder Risikodaten übergeben; <1%-Cap nicht prüfbar.",
                    confidence="niedrig",
                    data_basis="A39 Stress-Meta/Journal (fehlende Risikodaten)",
                    split=base_split,
                    sample=sample,
                    metrics=metrics,
                    stability=bias,
                    limitations=base_limits,
                    sources=sources,
                )
            else:
                record = _base_verdict(
                    element=4,
                    strategy=strategy,
                    verdict=ev.VERDICT_SUPPORTED,
                    reason_code="stress_cap_and_circuit_breaker_ok",
                    reason=(
                        "Extremverlust-Cap <= 1 % und Circuit-Breaker-Grenzen eingehalten "
                        f"(Stress geprüft: {stress_checked}, Strukturen: {structures_checked}, "
                        f"max Risiko/Trade: {_fmt_num(max_risk_pct, 4)} %)."
                    ),
                    confidence="mittel",
                    data_basis="A39 Stress-Meta + Journal (Extremverlust, <1%-Cap, Circuit Breaker)",
                    split=base_split,
                    sample=sample,
                    metrics=metrics,
                    stability=bias,
                    limitations=base_limits,
                    sources=sources,
                )
        verdicts.append(record)

    # Multiple-Testing-Korrektur über alle statistisch getesteten Hypothesen.
    raw_by_key: dict[str, float] = {}
    for record in verdicts:
        if record["p_value_raw"] is not None:
            raw_by_key[f"{record['thesis_element']}:{record['strategy']}"] = float(
                record["p_value_raw"]
            )
    correction = ev.multiple_testing_correction(raw_by_key, method="holm", alpha=alpha)
    adjusted_by_key = {
        name: adjusted
        for name, adjusted in zip(
            correction["names"], correction["adjusted_p_values"], strict=True
        )
    }
    for record in verdicts:
        key = f"{record['thesis_element']}:{record['strategy']}"
        if key in adjusted_by_key:
            record["p_value_adjusted"] = float(adjusted_by_key[key])
            record["p_adjust_method"] = correction["method"]
            if (
                record["verdict"] == ev.VERDICT_SUPPORTED
                and record["reason_code"]
                in {"positive_market_iv_pattern", "positive_after_cost_expectation"}
                and float(adjusted_by_key[key]) > float(alpha)
            ):
                record["verdict"] = ev.VERDICT_REFUTED
                record["reason_code"] = "not_significant_after_multiple_testing"
                record["reason"] = (
                    record["reason"]
                    + f" Nach Holm-Korrektur p_adj={_fmt_num(adjusted_by_key[key])} > alpha={alpha}."
                )
        # Konfidenz nach finaler Entscheidung setzen.
        n_eff = int(
            record["metrics"].get("n_market_iv_events", 0)
            if record["thesis_element"] == 1
            else record["sample"].get("n_trades_confirmation", 0)
        )
        record["confidence"] = _confidence_label(
            n_eff,
            record.get("p_value_adjusted"),
            record["verdict"] == ev.VERDICT_SUPPORTED,
        )

    verdicts.sort(key=lambda item: (int(item["thesis_element"]), str(item["strategy"])))
    return {
        "verdicts": verdicts,
        "sample_gate": gate,
        "trade_partitions": trade_parts,
        "event_partitions": event_parts,
        "normalized_trades": normalized_trades,
        "normalized_events": normalized_events,
        "stability": stability_by_strategy,
        "oot_summary": oot_summary,
        "correction": correction,
        "alpha": float(alpha),
        "seed": int(seed),
        "n_bootstrap": int(n_bootstrap),
        "n_permutations": int(n_permutations),
    }


# --- Summary, Grafiken, Report ---------------------------------------------


def _summary_rows(context: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in context["verdicts"]:
        metrics = record.get("metrics", {})
        sample = record.get("sample", {})
        element = int(record["thesis_element"])
        if element == 1:
            metric_name = metrics.get("metric_name", "ramp_rel")
            metric_mean = metrics.get("mean")
            metric_median = metrics.get("median")
            metric_lower = metrics.get("ci_lower")
            metric_upper = metrics.get("ci_upper")
        else:
            metric_name = "realized_net_pnl_usd"
            metric_mean = metrics.get("mean_net_pnl_usd")
            metric_median = metrics.get("median_net_pnl_usd")
            metric_lower = metrics.get("ci_lower")
            metric_upper = metrics.get("ci_upper")
        row = {
            "thesis_element": element,
            "element_title": record["element_title"],
            "strategy": record["strategy"],
            "verdict": record["verdict"],
            "reason_code": record["reason_code"],
            "reason": record["reason"],
            "confidence": record["confidence"],
            "data_basis": record["data_basis"],
            "split": record["split"],
            "n_events_total": sample.get("n_events_total", 0),
            "n_trades_confirmation": sample.get("n_trades_confirmation", 0),
            "n_trades_exploration": sample.get("n_trades_exploration", 0),
            "n_trades_validation": sample.get("n_trades_validation", 0),
            "n_trades_test": sample.get("n_trades_test", 0),
            "n_trades_oot": sample.get("n_trades_oot", 0),
            "metric_name": metric_name,
            "metric_mean": metric_mean,
            "metric_median": metric_median,
            "metric_ci_lower": metric_lower,
            "metric_ci_upper": metric_upper,
            "mean_net_pnl_usd": metrics.get("mean_net_pnl_usd"),
            "median_net_pnl_usd": metrics.get("median_net_pnl_usd"),
            "win_rate_pct": metrics.get("win_rate_pct"),
            "payoff_ratio": metrics.get("payoff_ratio"),
            "max_drawdown_pct": metrics.get("max_drawdown_pct"),
            "stop_rate_pct": metrics.get("stop_rate_pct"),
            "iv_time_stop_rate_pct": metrics.get("iv_time_stop_rate_pct"),
            "fees_usd": metrics.get("fees_usd"),
            "slippage_usd": metrics.get("slippage_usd"),
            "fees_share_pct": metrics.get("fees_share_pct"),
            "slippage_share_pct": metrics.get("slippage_share_pct"),
            "cost_drag_pct_of_gross": metrics.get("cost_drag_pct_of_gross"),
            "p_value_raw": record.get("p_value_raw"),
            "p_value_adjusted": record.get("p_value_adjusted"),
            "p_adjust_method": record.get("p_adjust_method"),
            "single_ticker_bias": bool(record.get("single_ticker_bias", False)),
            "n_market_iv_events": sample.get("n_market_iv_events", metrics.get("n_market_iv_events", 0)),
            "n_proxy_events": sample.get("n_proxy_events", metrics.get("n_proxy_events", 0)),
            "alpha": context["alpha"],
            "seed": context["seed"],
            "n_bootstrap": context["n_bootstrap"],
            "n_permutations": context["n_permutations"],
            "limitations": " | ".join(record.get("limitations", [])),
        }
        rows.append(row)
    rows.sort(key=lambda item: (int(item["thesis_element"]), str(item["strategy"])))
    return rows


def write_final_pngs(
    out_dir: Path,
    *,
    trades: pd.DataFrame,
    events: pd.DataFrame,
) -> None:
    """Erzeugt die fünf deterministischen 300-DPI-Grafiken der Übersicht."""
    ordered = ev.order_trades(trades) if trades is not None and not trades.empty else trades
    for name in FINAL_PNGS:
        figure = Figure(figsize=(10, 6), dpi=300)
        axis = figure.add_subplot(111)
        if name == FINAL_EQUITY_PNG:
            if ordered is not None and not ordered.empty:
                cumulative = ordered["realized_net_pnl_usd"].astype(float).cumsum().tolist()
                axis.plot(range(1, len(cumulative) + 1), cumulative, color="#1f77b4", linewidth=1.5)
                axis.set_xlabel("Trade (sortiert)")
                axis.set_ylabel("Kumuliertes Netto nach Kosten (USD)")
            else:
                axis.text(0.5, 0.5, "Keine Trades", ha="center", va="center")
            axis.set_title("Equity / Netto nach Kosten")
        elif name == FINAL_DRAWDOWN_PNG:
            if ordered is not None and not ordered.empty:
                pnls = ordered["realized_net_pnl_usd"].astype(float).to_numpy()
                equity = 100000.0 + pnls.cumsum()
                peaks = pd.Series(equity).cummax().to_numpy()
                drawdown = (peaks - equity) / peaks * 100.0
                axis.plot(range(1, len(drawdown) + 1), drawdown, color="#d62728", linewidth=1.5)
                axis.set_xlabel("Trade (sortiert)")
                axis.set_ylabel("Drawdown (%)")
            else:
                axis.text(0.5, 0.5, "Keine Trades", ha="center", va="center")
            axis.set_title("Drawdown")
        elif name == FINAL_EXIT_REASONS_PNG:
            if ordered is not None and not ordered.empty:
                counts = ordered["exit_reason"].value_counts().sort_index()
                names = [str(index) for index in counts.index]
                axis.bar(names, [int(value) for value in counts.tolist()], color="#2ca02c")
                axis.set_ylabel("Trades")
                axis.tick_params(axis="x", rotation=30)
            else:
                axis.text(0.5, 0.5, "Keine Trades", ha="center", va="center")
            axis.set_title("Exit-Gründe")
        elif name == FINAL_IV_PROXY_PNG:
            if events is not None and not events.empty:
                plotted = False
                for level, color, linestyle in (
                    ("market_iv", "#1f77b4", "-"),
                    ("proxy_not_iv", "#ff7f0e", "--"),
                ):
                    subset = events[events["evidence_level"] == level]
                    if subset.empty:
                        continue
                    grouped = (
                        subset.groupby("quarter", sort=True)["ramp_rel"]
                        .mean()
                        .dropna()
                    )
                    if grouped.empty:
                        continue
                    axis.plot(
                        list(grouped.index),
                        grouped.tolist(),
                        color=color,
                        linestyle=linestyle,
                        marker="o",
                        label=level,
                    )
                    plotted = True
                if plotted:
                    axis.legend()
                    axis.set_ylabel("mittleres ramp_rel")
                    axis.tick_params(axis="x", rotation=45)
                else:
                    axis.text(0.5, 0.5, "Keine IV-/Proxy-Werte", ha="center", va="center")
            else:
                axis.text(0.5, 0.5, "Keine Event-Study-Events", ha="center", va="center")
            axis.set_title("IV-/Proxy-Kurven (Pre-Earnings-Ramp je Quartal)")
        else:
            if trades is not None and not trades.empty:
                grouped = trades.groupby(["split", "strategy"], sort=True).size()
                labels = [f"{split}/{strategy}" for split, strategy in grouped.index]
                axis.bar(labels, grouped.tolist(), color="#9467bd")
                axis.set_ylabel("Trades")
                axis.tick_params(axis="x", rotation=45)
            else:
                axis.text(0.5, 0.5, "Keine Trades", ha="center", va="center")
            axis.set_title("Coverage: Trades je Split und Strategie")
        figure.tight_layout()
        figure.savefig(out_dir / name, format="png", dpi=300, metadata=SOFTWARE_METADATA)


def render_final_report(
    *,
    run_date: str,
    rules_hash: str,
    context: Mapping[str, Any],
    input_hashes: Sequence[Mapping[str, Any]],
    artifact_hashes: Sequence[Mapping[str, Any]],
) -> str:
    """Rendert den deterministischen Abschlussbericht (Markdown)."""
    verdicts = context["verdicts"]
    gate = context["sample_gate"]
    lines = [
        "# A40 – Evidenz-Gate, Statistik & Abschlussbericht zur Smolinski-These",
        "",
        f"- Lauf-Kennung: {run_date} (kein Wall-Clock-Zeitstempel)",
        f"- Regel-Pre-Registration-Hash (A38): {rules_hash}",
        f"- Seed: {context['seed']} | Bootstrap: {context['n_bootstrap']} | "
        f"Permutationen: {context['n_permutations']} | Alpha: {context['alpha']} | "
        f"Multiple-Testing: {context['correction']['method']}",
        f"- Stichproben-Gate: {'erfüllt' if gate['passed'] else 'NICHT erfüllt'} "
        f"(Earnings-Events gesamt: {gate['total_earnings_events']} / Minimum {gate['min_earnings_events']}; "
        f"Trades je Strategie/Split Minimum {gate['min_trades_per_strategy_split']})",
        "",
        "## Kurzurteil",
        "",
    ]
    short_rows = [
        [
            f"These-Element {record['thesis_element']}",
            record["strategy"],
            record["verdict"],
            record["confidence"],
            record["reason"],
        ]
        for record in verdicts
    ]
    lines.extend(_table(["Element", "Strategie", "Urteil", "Konfidenz", "Begründung"], short_rows))
    lines.extend(["", "## Urteil je These-Element und Strategie", ""])

    for element in sorted(THESIS_ELEMENTS):
        lines.append(f"### These-Element {element}: {THESIS_ELEMENTS[element]}")
        lines.append("")
        element_rows = [record for record in verdicts if int(record["thesis_element"]) == element]
        if not element_rows:
            lines.append("_Kein Urteil verfügbar._")
            lines.append("")
            continue
        for record in element_rows:
            lines.append(f"#### Strategie {record['strategy']}: {record['verdict']}")
            lines.append("")
            lines.append(f"- **Urteil:** {record['verdict']} (`{record['reason_code']}`)")
            lines.append(f"- **Konfidenz:** {record['confidence']}")
            lines.append(f"- **Datenbasis:** {record['data_basis']}")
            sample = record["sample"]
            lines.append(
                "- **Stichprobe:** "
                f"Earnings-Events gesamt={sample.get('n_events_total', 0)}; "
                f"Bestätigungs-Trades={sample.get('n_trades_confirmation', 0)} "
                f"(validation={sample.get('n_trades_validation', 0)}, test={sample.get('n_trades_test', 0)}); "
                f"Exploration-Trades={sample.get('n_trades_exploration', 0)}; "
                f"OOT-Trades={sample.get('n_trades_oot', 0)}; "
                f"Markt-IV-Events(Bestätigung)={sample.get('n_market_iv_events', 0)}; "
                f"Proxy-Events(Bestätigung)={sample.get('n_proxy_events', 0)}. "
                f"Stichproben-Gate: {'erfüllt' if gate['passed'] else 'nicht erfüllt'}"
                + (f" ({'; '.join(gate['failures'])})" if gate["failures"] else "")
            )
            lines.append(f"- **Split:** {record['split']}")
            if element == 1:
                lines.append(
                    "- **Kosten:** keine direkten Handelskosten in der Event-Study; "
                    "Optionssimulationskosten (Gebühren/Slippage) werden in den Elementen 2–4 ausgewiesen."
                )
            else:
                metrics = record["metrics"]
                lines.append(
                    "- **Kosten:** "
                    f"Gebühren={_fmt_num(metrics.get('fees_usd'))} USD "
                    f"(Anteil {_fmt_pct(metrics.get('fees_share_pct'))}), "
                    f"Slippage={_fmt_num(metrics.get('slippage_usd'))} USD "
                    f"(Anteil {_fmt_pct(metrics.get('slippage_share_pct'))}), "
                    f"Kostenanteil am Bruttoergebnis={_fmt_pct(metrics.get('cost_drag_pct_of_gross'))}."
                )
            metrics = record["metrics"]
            if element == 1:
                stat_text = (
                    f"{metrics.get('metric_name', 'ramp_rel')}: mean={_fmt_num(metrics.get('mean'))}, "
                    f"median={_fmt_num(metrics.get('median'))}, "
                    f"95%-CI=[{_fmt_num(metrics.get('ci_lower'))}, {_fmt_num(metrics.get('ci_upper'))}], "
                    f"Permutations-p={_fmt_num(metrics.get('p_value_permutation'))}, "
                    f"Vorzeichen-p={_fmt_num(metrics.get('p_value_sign'))}"
                )
            else:
                stat_text = (
                    f"kostenbereinigtes Netto: mean={_fmt_num(metrics.get('mean_net_pnl_usd'))} USD, "
                    f"median={_fmt_num(metrics.get('median_net_pnl_usd'))} USD, "
                    f"95%-CI=[{_fmt_num(metrics.get('ci_lower'))}, {_fmt_num(metrics.get('ci_upper'))}], "
                    f"Trefferquote={_fmt_pct(metrics.get('win_rate_pct'))}, "
                    f"Payoff-Ratio={_fmt_num(metrics.get('payoff_ratio'))}, "
                    f"Max Drawdown={_fmt_pct(metrics.get('max_drawdown_pct'))}, "
                    f"KO-/Stop-Rate={_fmt_pct(metrics.get('stop_rate_pct'))}, "
                    f"IV-Zeit-Stopp-Rate={_fmt_pct(metrics.get('iv_time_stop_rate_pct'))}"
                )
                if element == 4:
                    stat_text += (
                        f", max Risiko/Trade={_fmt_pct(metrics.get('max_risk_per_trade_pct'))}, "
                        f"Stress geprüft={metrics.get('stress_checked')}, "
                        f"Strukturen={metrics.get('stress_structures_checked')}"
                    )
            lines.append(f"- **Statistik:** {stat_text}; "
                         f"p_roh={_fmt_num(record.get('p_value_raw'))}, "
                         f"p_adj({record.get('p_adjust_method') or 'holm'})="
                         f"{_fmt_num(record.get('p_value_adjusted'))}.")
            lines.append(
                "- **Datenlimitation:** "
                + " ".join(record.get("limitations", []))
            )
            lines.append(
                "- **Quellen:** " + "; ".join(record.get("sources", []))
            )
            lines.append(f"- **Begründung:** {record['reason']}")
            lines.append("")

    lines.extend(["## Stichproben-Gate", ""])
    lines.append(
        f"- Earnings-Events gesamt: {gate['total_earnings_events']} "
        f"(Minimum {gate['min_earnings_events']})"
    )
    gate_rows = []
    for strategy in gate["strategies"]:
        for split in gate["splits"]:
            count = int(gate["counts"].get(strategy, {}).get(split, 0))
            gate_rows.append(
                [
                    strategy,
                    split,
                    count,
                    gate["min_trades_per_strategy_split"],
                    "ja" if count >= gate["min_trades_per_strategy_split"] else "nein",
                ]
            )
    lines.extend(_table(["Strategie", "Split", "Trades", "Minimum", "erfüllt"], gate_rows))
    if gate["failures"]:
        lines.append("")
        lines.append("- Fehlschläge: " + "; ".join(gate["failures"]))
    lines.extend(["", "## Stabilität je Ticker, Quartal und Regime", ""])
    for strategy in sorted(context["stability"]):
        info = context["stability"][strategy]
        bias = info["bias"]
        lines.append(f"### Strategie {strategy}")
        lines.append("")
        lines.append(
            f"- Single-Ticker-Bias: {'ja' if bias.get('single_ticker_bias') else 'nein'} "
            f"(dominant={bias.get('dominant_ticker') or 'n/a'}, "
            f"positive Ticker={bias.get('positive_tickers', 0)}/{bias.get('total_tickers', 0)})"
        )
        matrix = info["matrix"]
        if matrix is not None and not matrix.empty:
            lines.extend(
                _table(
                    ["Dimension", "Wert", "n", "mean", "median", "Trefferquote %", "total"],
                    [
                        [
                            row["dimension"],
                            row["value"],
                            int(row["n_trades"]),
                            _fmt_num(row["mean_metric"]),
                            _fmt_num(row["median_metric"]),
                            _fmt_num(row["win_rate_pct"], 2),
                            _fmt_num(row["total_metric"]),
                        ]
                        for row in matrix.to_dict("records")
                    ],
                )
            )
        else:
            lines.append("_Keine Verteilungsdaten in der Bestätigungsstichprobe._")
        lines.append("")
    lines.extend(["## OOT-Holdout (AAPL, AMZN)", ""])
    lines.append(
        "Der Out-of-Ticker-Holdout wird separat ausgewiesen und nicht in die primäre "
        "Bestätigungsstichprobe eingerechnet; kein Tuning auf Test- oder OOT-Daten."
    )
    lines.append("")
    oot_rows = []
    for strategy in sorted(context["oot_summary"]):
        entry = context["oot_summary"][strategy]
        oot_rows.append(
            [
                strategy,
                int(entry.get("n_trades", 0)),
                int(entry.get("n_events", 0)),
                _fmt_num(entry.get("mean_net_pnl_usd")),
                _fmt_num(entry.get("total_net_pnl_usd")),
            ]
        )
    lines.extend(
        _table(
            ["Strategie", "OOT-Trades", "Markt-IV-Events (OOT)", "mean Netto USD", "Summe Netto USD"],
            oot_rows,
        )
    )
    lines.extend(
        [
            "",
            "## Datenlimitationen (A37)",
            "",
            *[f"- {item}" for item in _A37_LIMITATIONS],
            "",
            "## Trennung von Evidenz und Vermutung",
            "",
            "- **Evidenz:** Alle Urteile stammen aus den manifestierten A38/A39-Artefakten "
            "und den hier berechneten statistischen Tests mit festem Seed, Split-Trennung und OOT-Holdout.",
            "- **Vermutung:** Interpretationen zu Marktverhalten, zukünftiger Edge oder Skalierbarkeit "
            "sind keine Evidenz und nicht Teil der Urteilslogik.",
            "",
            "## Keine Promotion ohne menschliche Freigabe",
            "",
            "Dieser Bericht enthält keine Promotion-Empfehlung. Kein Live-Trading, keine Änderung an "
            "Produktionsmodellen oder Alt-Runs; jede Promotion oder Produktionsänderung setzt eine "
            "ausdrückliche menschliche Freigabe durch die Projektleitung voraus.",
            "",
            "## Reproduktionskommandos",
            "",
            "```bash",
            "cd vol_pipeline_standalone",
            "python -m pytest -q tests/test_thesis_evidence.py",
            "PYTHONPATH=src python -m vol_pipeline.thesis_final_report \\",
            "  --trades <thesis_trades.json> --events <event_study_events.csv> \\",
            "  --meta <thesis_meta.json> --out-dir artifacts/thesis \\",
            f"  --run-date {run_date} --seed {context['seed']} \\",
            f"  --n-bootstrap {context['n_bootstrap']} --n-permutations {context['n_permutations']}",
            "```",
            "",
            "## Offene Datenlücken und empfohlene nächste Schritte",
            "",
            "- Premium-IV-Daten mit echter intraday-Optionshistorie und OPRA-Fills beschaffen, "
            "um Element 1 historisch mit echter IV-Historie statt Proxy zu prüfen.",
            "- Längere Forward-Snapshot-Sammlung (Alpaca/Yahoo-Snapshots) für eine unabhängige "
            "Out-of-Sample-Perspektive und belastbarere kleine Stichproben.",
            "- Alpaca-Indicative-Intraday ab 2024-02-01 als separate Gegenprobe mit kleinerer "
            "Stichprobe weiter auswerten und nicht mit DoltHub-EOD mischen.",
            "- Intraday-Spreads/Ausführungsrealität (erste 30 Minuten, 15-Minuten-Verzögerung) "
            "und NYSE-Feiertagskalender für die Session-Klassifikation ergänzen.",
            "- Bei weiterer Evidenz die Stichproben-/Power-Regeln vorab dokumentieren und "
            "Test/OOT-Holdout unangetastet lassen.",
            "",
            "## Berührte und geschützte Pfade",
            "",
            "- **Berührt (neu/geändert):** `vol_pipeline_standalone/src/vol_pipeline/thesis_evidence.py`, "
            "`vol_pipeline_standalone/src/vol_pipeline/thesis_final_report.py`, "
            "`vol_pipeline_standalone/tests/test_thesis_evidence.py`, "
            "`vol_pipeline_standalone/docs/THESIS_EVIDENCE.md`, `vol_pipeline_standalone/README.md`, "
            "`wissen/aufgaben/a40-evidenz-gate-abschlussbericht.md`, `wissen/log.md`, "
            "`wissen/entscheidungen/log.md`.",
            "- **Geschützte Pfade (unverändert, 0 Änderungen):** `rl_trader/**`, `raw_data/**`, "
            "`prepared_data/**`, `runs/**`, `production_models/**`.",
            "- **Generierte Artefakte (gitignored):** `artifacts/thesis/final_report.md`, "
            "`final_summary.csv`, `final_manifest.json`, `final_equity.png`, `final_drawdown.png`, "
            "`final_exit_reasons.png`, `final_iv_proxy_curves.png`, `final_coverage.png`.",
            "",
            "## Quellen- und Manifest-Hashes",
            "",
        ]
    )
    lines.extend(
        _table(
            ["Quelle / Eingabe", "SHA-256", "Zeilen"],
            [
                [
                    entry.get("name", ""),
                    entry.get("sha256", ""),
                    entry.get("rows", ""),
                ]
                for entry in input_hashes
            ],
        )
    )
    lines.append("")
    lines.extend(
        _table(
            ["Artefakt", "SHA-256"],
            [
                [entry.get("path", ""), entry.get("sha256", "")]
                for entry in artifact_hashes
            ],
        )
    )
    lines.extend(
        [
            "",
            "Das vollständige Manifest mit allen Artefakt-Hashes, Parametern und "
            "Schutzpfadangaben liegt in `final_manifest.json` (ohne Selbst-Hash).",
            "",
        ]
    )
    return "\n".join(lines)


# --- Runner ----------------------------------------------------------------


def run_thesis_final_report(
    *,
    out_dir: Path,
    run_date: str,
    rules: Mapping[str, Any] | None = None,
    rules_path: Path | None = None,
    expected_rules_hash: str | None = None,
    trades: pd.DataFrame | None = None,
    trades_path: Path | None = None,
    events: pd.DataFrame | None = None,
    events_path: Path | None = None,
    meta: Mapping[str, Any] | None = None,
    meta_path: Path | None = None,
    seed: int = ev.DEFAULT_SEED,
    n_bootstrap: int = ev.DEFAULT_N_BOOTSTRAP,
    n_permutations: int = ev.DEFAULT_N_PERMUTATIONS,
    alpha: float = ev.DEFAULT_ALPHA,
    min_events: int = ev.MIN_EARNINGS_EVENTS,
    min_trades: int = ev.MIN_TRADES_PER_STRATEGY_SPLIT,
    core_root: Path | None = None,
) -> dict[str, Any]:
    """Führt das Evidenz-Gate aus und schreibt final_* Artefakte deterministisch."""
    if not common.is_valid_iso_date(run_date):
        raise EvidenceError("run_date must be YYYY-MM-DD", 1)
    if int(n_bootstrap) < 1 or int(n_permutations) < 1:
        raise EvidenceError("n_bootstrap and n_permutations must be >= 1", 1)
    if not (0.0 < float(alpha) < 1.0):
        raise EvidenceError("alpha must be between 0 and 1", 1)
    resolved_rules, rules_hash = _load_rules(rules, rules_path, expected_rules_hash)

    if trades is not None:
        trades_frame = trades
    elif trades_path is not None:
        trades_frame = _read_records(Path(trades_path), label="trades")
    else:
        raise EvidenceError("missing trades input", 10)
    if not isinstance(trades_frame, pd.DataFrame) or trades_frame.empty:
        raise EvidenceError("trades has 0 rows", 11)

    if events is not None:
        events_frame = events
    elif events_path is not None:
        events_frame = _read_records(Path(events_path), label="events")
    else:
        events_frame = pd.DataFrame(
            columns=[*ev._EVENT_REQUIRED, "quarter", "regime", "iv_source", "is_oot_ticker"]
        )
    if meta is not None:
        meta_map = dict(meta)
    elif meta_path is not None:
        meta_map = _read_meta(Path(meta_path))
    else:
        meta_map = {}

    target = Path(out_dir)
    base = Path(core_root) if core_root is not None else Path.cwd()
    try:
        config_guard.assert_writable_target(target, base)
        target.mkdir(parents=True, exist_ok=True)
    except config_guard.WritableTargetError as exc:
        raise EvidenceError(exc.public_message, 12) from None
    except OSError as exc:
        raise EvidenceError("could not create output directory", 12) from exc

    try:
        context = evaluate_verdicts(
            trades=trades_frame,
            events=events_frame,
            rules=resolved_rules,
            meta=meta_map,
            seed=int(seed),
            n_bootstrap=int(n_bootstrap),
            n_permutations=int(n_permutations),
            alpha=float(alpha),
            min_events=int(min_events),
            min_trades=int(min_trades),
        )
    except ev.EvidenceError as exc:
        raise EvidenceError(exc.public_message, exc.exit_code) from None

    summary_frame = pd.DataFrame(_summary_rows(context), columns=list(FINAL_SUMMARY_COLUMNS))
    common.write_dataframe_csv(summary_frame, target / FINAL_SUMMARY_CSV)
    try:
        write_final_pngs(
            target,
            trades=context["normalized_trades"],
            events=context["normalized_events"],
        )
    except OSError as exc:
        raise EvidenceError("could not write graphics", 12) from exc

    input_hashes = [
        {
            "name": "trades",
            "sha256": _frame_sha256(context["normalized_trades"]),
            "rows": int(len(context["normalized_trades"])),
        },
        {
            "name": "events",
            "sha256": _frame_sha256(context["normalized_events"]),
            "rows": int(len(context["normalized_events"])),
        },
        {
            "name": "meta",
            "sha256": _json_sha256(meta_map),
            "rows": 1,
        },
        {
            "name": "rules_pre_registration",
            "sha256": rules_hash,
            "rows": 1,
        },
    ]
    artifact_hashes = []
    for name in (FINAL_SUMMARY_CSV, *FINAL_PNGS):
        path = target / name
        if not path.is_file():
            raise EvidenceError(f"missing artifact after write: {name}", 10)
        artifact_hashes.append(
            {
                "path": name,
                "sha256": common.sha256_file(path),
                "bytes": int(path.stat().st_size),
            }
        )

    report_text = render_final_report(
        run_date=str(run_date),
        rules_hash=rules_hash,
        context=context,
        input_hashes=input_hashes,
        artifact_hashes=artifact_hashes,
    )
    (target / FINAL_REPORT_MD).write_text(
        ev._scrub_text(report_text), encoding="utf-8", newline="\n"
    )

    artifact_paths = [
        target / name
        for name in FINAL_ARTIFACTS
        if name != FINAL_MANIFEST_JSON
    ]
    manifest = common.build_manifest(
        target,
        artifact_paths,
        source="thesis_final_report",
        parameters={
            "run_date": str(run_date),
            "seed": int(seed),
            "n_bootstrap": int(n_bootstrap),
            "n_permutations": int(n_permutations),
            "alpha": float(alpha),
            "multiple_testing_method": "holm",
            "min_earnings_events": int(min_events),
            "min_trades_per_strategy_split": int(min_trades),
        },
        rows_by_path={FINAL_SUMMARY_CSV: len(context["verdicts"])},
    )
    manifest["rules_pre_registration_hash"] = rules_hash
    manifest["tool_version"] = __version__
    manifest["run_date"] = str(run_date)
    manifest["seed"] = int(seed)
    manifest["input_hashes"] = input_hashes
    manifest["verdicts"] = [
        {
            "thesis_element": int(record["thesis_element"]),
            "strategy": record["strategy"],
            "verdict": record["verdict"],
            "reason_code": record["reason_code"],
            "confidence": record["confidence"],
        }
        for record in context["verdicts"]
    ]
    manifest["sample_gate"] = context["sample_gate"]
    manifest["protected_paths_unchanged"] = [
        "rl_trader/**",
        "raw_data/**",
        "prepared_data/**",
        "runs/**",
        "production_models/**",
    ]
    manifest = ev.sanitize_recursive(manifest)
    manifest = {str(key): manifest[key] for key in sorted(manifest)}
    common.write_json_deterministic(manifest, target / FINAL_MANIFEST_JSON)

    return {
        "out_dir": str(target),
        "verdicts": context["verdicts"],
        "summary": summary_frame,
        "sample_gate": context["sample_gate"],
        "stability": context["stability"],
        "oot_summary": context["oot_summary"],
        "report": (target / FINAL_REPORT_MD).read_text(encoding="utf-8"),
        "manifest": manifest,
        "artifacts": sorted(FINAL_ARTIFACTS),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.thesis_final_report",
        description="Run the deterministic A40 thesis evidence gate and final report.",
    )
    parser.add_argument("--out-dir", type=Path, default=Path(DEFAULT_OUT_DIR))
    parser.add_argument("--run-date", required=True)
    parser.add_argument("--rules", type=Path, default=None)
    parser.add_argument("--expected-rules-hash", default=None)
    parser.add_argument("--trades", type=Path, required=True)
    parser.add_argument("--events", type=Path, default=None)
    parser.add_argument("--meta", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=ev.DEFAULT_SEED)
    parser.add_argument("--n-bootstrap", type=int, default=ev.DEFAULT_N_BOOTSTRAP)
    parser.add_argument("--n-permutations", type=int, default=ev.DEFAULT_N_PERMUTATIONS)
    parser.add_argument("--core-root", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_thesis_final_report(
            out_dir=args.out_dir,
            run_date=args.run_date,
            rules_path=args.rules,
            expected_rules_hash=args.expected_rules_hash,
            trades_path=args.trades,
            events_path=args.events,
            meta_path=args.meta,
            seed=args.seed,
            n_bootstrap=args.n_bootstrap,
            n_permutations=args.n_permutations,
            core_root=args.core_root,
        )
    except EvidenceError as exc:
        sys.stderr.write(
            f"thesis_final_report error: {ev._scrub_text(exc.public_message)}\n"
        )
        return exc.exit_code
    except OSError:
        sys.stderr.write("thesis_final_report error: input or target unreadable/unwritable\n")
        return 10
    except Exception:  # noqa: BLE001 - CLI exit ohne Traceback
        sys.stderr.write("thesis_final_report error: final report failed\n")
        return 1
    sys.stdout.write(
        f"thesis_final_report_ok artifacts={len(result['artifacts'])} "
        f"verdicts={len(result['verdicts'])}\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
