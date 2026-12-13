"""Aggregation for A30b (package E4).

Every group carries its denominators: shares always over ``n_einstiege``,
location values (mean/median/p10/p25/p75/p90, linear interpolation) only
over the stated subset — KO cases for durations/MFE/reversal windows,
confirmed-turn KO cases for turn lags — and are ``None`` when that subset
is empty. Trading minutes are never pooled across timeframes: primary and
by-ticker groups are always within one timeframe.
"""

from __future__ import annotations

import math

import numpy as np

import ko_exit_rules as exitrules
import ko_potential_curves as potcurves
import ko_timing_measure as tm


BARS_THRESHOLDS = (1, 5, 20, 60)
HOURS_THRESHOLDS = (1, 2, 4, 8, 24)
DAYS_CAL_THRESHOLDS = (1, 2, 3, 5)
DAYS_SESS_THRESHOLDS = (0.5, 1, 2, 3, 5)


def _stats(values, prefix):
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return {f"{prefix}_mean": None, f"{prefix}_median": None,
                f"{prefix}_p10": None, f"{prefix}_p25": None,
                f"{prefix}_p75": None, f"{prefix}_p90": None}
    arr = np.asarray(vals, dtype=float)
    return {
        f"{prefix}_mean": float(np.mean(arr)),
        f"{prefix}_median": float(np.median(arr)),
        f"{prefix}_p10": float(np.percentile(arr, 10)),
        f"{prefix}_p25": float(np.percentile(arr, 25)),
        f"{prefix}_p75": float(np.percentile(arr, 75)),
        f"{prefix}_p90": float(np.percentile(arr, 90)),
    }


def _groups(records, fields):
    groups: dict[tuple, list] = {}
    for record in records:
        key = tuple(record[f] for f in fields)
        groups.setdefault(key, []).append(record)
    return [groups[key] for key in sorted(groups, key=lambda k: tuple(str(x) for x in k))]


def _sort_key(row, fields):
    return tuple(row[f] for f in fields)


def _share(group, predicate):
    n = len(group)
    if n == 0:
        return None
    return sum(1 for r in group if predicate(r)) / n


def _base_counts(group):
    n = len(group)
    n_ko = sum(1 for r in group if r["ko"])
    return {
        "n_einstiege": n,
        "n_ko": n_ko,
        "n_censored": n - n_ko,
        "ko_share": (n_ko / n if n else None),
        "censored_share": ((n - n_ko) / n if n else None),
    }


def _timing_row(group, keys):
    ko_group = [r for r in group if r["ko"]]
    row = dict(keys)
    row.update(_base_counts(group))
    for th in BARS_THRESHOLDS:
        row[f"anteil_ko_le_{th}"] = _share(
            group, lambda r, t=th: r["ko"] and r["bars_to_ko"] is not None and r["bars_to_ko"] <= t)
    for th in HOURS_THRESHOLDS:
        row[f"anteil_ko_trading_hours_le_{th}"] = _share(
            group, lambda r, t=th: r["ko"] and r["ko_trading_hours"] is not None and r["ko_trading_hours"] <= t)
    for th in DAYS_CAL_THRESHOLDS:
        row[f"anteil_ko_trading_days_calendar_le_{th}"] = _share(
            group, lambda r, t=th: r["ko"] and r["trading_days_calendar"] is not None and r["trading_days_calendar"] <= t)
    for th in DAYS_SESS_THRESHOLDS:
        label = str(th).replace(".", "_")
        row[f"anteil_ko_trading_days_session_le_{label}"] = _share(
            group, lambda r, t=th: r["ko"] and r["trading_days_session"] is not None and r["trading_days_session"] <= t)
    for metric in ("bars_to_ko", "ko_trading_min", "ko_trading_hours",
                   "trading_days_calendar", "trading_days_session", "elapsed_min"):
        row.update(_stats([r.get(metric) for r in ko_group], metric))
    return row


def _group_keys(group, fields):
    return {f: group[0][f] for f in fields}


def summarize_primary(records):
    fields = ("leverage", "timeframe", "direction")
    rows = [_timing_row(g, _group_keys(g, fields)) for g in _groups(records, fields)]
    return sorted(rows, key=lambda r: _sort_key(r, fields))


def summarize_by_ticker(records):
    fields = ("ticker", "leverage", "timeframe", "direction")
    rows = []
    for g in _groups(records, fields):
        row = _timing_row(g, _group_keys(g, fields))
        sessions = {r["session_hours_per_day"] for r in g}
        row["session_hours_per_day"] = sessions.pop() if len(sessions) == 1 else None
        rows.append(row)
    return sorted(rows, key=lambda r: _sort_key(r, fields))


def _reversal_row(group, keys):
    ko_group = [r for r in group if r["ko"]]
    turn_ko = [r for r in ko_group if r.get("turn_confirmed")]
    row = dict(keys)
    row.update(_base_counts(group))
    row["n_turn_confirmed_ko"] = len(turn_ko)
    row["anteil_turn_confirmed_ko"] = (len(turn_ko) / len(ko_group)) if ko_group else None
    row["n_turn_retracement_ko"] = sum(
        1 for r in ko_group if r.get("turn_kind") == "retracement")
    row["n_turn_no_new_extreme_ko"] = sum(
        1 for r in ko_group if r.get("turn_kind") == "no_new_extreme_k")
    for metric in ("mfe_pct", "mfe_atr", "bars_to_mfe", "trading_hours_to_mfe",
                   "trading_days_calendar_to_mfe", "trading_days_session_to_mfe",
                   "bars_mfe_to_ko", "trading_hours_mfe_to_ko",
                   "trading_days_calendar_mfe_to_ko", "trading_days_session_mfe_to_ko"):
        for key, value in _stats([r.get(metric) for r in ko_group], metric).items():
            row[f"{key}_ko"] = value
    for metric in ("bars_mfe_to_turn", "trading_hours_mfe_to_turn"):
        for key, value in _stats([r.get(metric) for r in turn_ko], metric).items():
            row[f"{key}_turnko"] = value
    return row


def summarize_reversal_primary(records):
    fields = ("leverage", "timeframe", "direction")
    rows = [_reversal_row(g, _group_keys(g, fields)) for g in _groups(records, fields)]
    return sorted(rows, key=lambda r: _sort_key(r, fields))


def summarize_reversal_by_ticker(records):
    fields = ("ticker", "leverage", "timeframe", "direction")
    rows = [_reversal_row(g, _group_keys(g, fields)) for g in _groups(records, fields)]
    return sorted(rows, key=lambda r: _sort_key(r, fields))


def _fields_of(rows, preferred):
    if rows:
        return list(rows[0].keys())
    return list(preferred)


POTENTIAL_METRICS = (
    "mfe_underlying_pct",
    "mfe_leveraged_pct_gross",
    "giveback_underlying_pct",
    "giveback_leveraged_pct_gross",
    "mfe_vs_ko_ratio",
)


def _potential_summary_row(group, keys):
    ko_group = [r for r in group if r["ko"]]
    row = {"record_type": "summary"}
    row.update(keys)
    row.update(_base_counts(group))
    for subset_name, subset in (("all", group), ("ko", ko_group)):
        for metric in POTENTIAL_METRICS:
            for key, value in _stats([r.get(metric) for r in subset], metric).items():
                row[f"{key}_{subset_name}"] = value
    leverage = float(group[0]["leverage"])
    ko_dist = 100.0 / leverage
    for th in potcurves.THRESHOLDS_PCT:
        label = f"{th:.1f}".replace(".", "_")
        row[f"anteil_mfe_ge_{label}pct"] = _share(
            group, lambda r, t=th: r.get("mfe_underlying_pct") is not None and r["mfe_underlying_pct"] >= t)
    for mult in potcurves.THRESHOLDS_KO_MULT:
        label = f"{mult:.2f}".replace(".", "_")
        threshold = mult * ko_dist
        row[f"anteil_mfe_ge_{label}x_ko_dist"] = _share(
            group, lambda r, t=threshold: r.get("mfe_underlying_pct") is not None and r["mfe_underlying_pct"] >= t)
    row["horizon_bars"] = None
    row["horizon_trading_hours"] = None
    row["mfe_horizon_mean_all"] = None
    row["mfe_horizon_median_all"] = None
    row["cum_ko_share"] = None
    row["n_ko_by_horizon"] = None
    return row


def _potential_time_row(group, keys, horizon_bars):
    row = {field: None for field in POTENTIAL_CURVE_FIELDS}
    row["record_type"] = "time_curve"
    row.update(keys)
    row.update(_base_counts(group))
    field = potcurves.horizon_field(horizon_bars)
    values = [r.get(field) for r in group]
    vals = [float(v) for v in values if v is not None]
    row["horizon_bars"] = int(horizon_bars)
    tf_min = tm.TIMEFRAME_MINUTES[group[0]["timeframe"]]
    row["horizon_trading_hours"] = float(horizon_bars * tf_min / 60.0)
    row["mfe_horizon_mean_all"] = float(np.mean(vals)) if vals else None
    row["mfe_horizon_median_all"] = float(np.median(vals)) if vals else None
    n_ko_by = sum(1 for r in group if r["ko"] and r.get("bars_to_ko") is not None and r["bars_to_ko"] <= horizon_bars)
    row["n_ko_by_horizon"] = n_ko_by
    row["cum_ko_share"] = (n_ko_by / len(group)) if group else None
    return row


def summarize_potential_curves(records):
    """E6 decision-curve rows: summary (primary + by-ticker) and time-curve points.

    Summary location values are given for subset ``all`` (denominator
    ``n_einstiege``) and subset ``ko`` (denominator ``n_ko``); threshold
    shares always use ``n_einstiege``. Time-curve rows (primary only) carry
    horizon mean/median MFE over all entries and the cumulative KO share
    (``n_ko_by_horizon / n_einstiege``).
    """
    rows = []
    primary_fields = ("leverage", "timeframe", "direction")
    primary_groups = _groups(records, primary_fields)
    for g in primary_groups:
        keys = {"group_level": "primary", "ticker": None}
        keys.update(_group_keys(g, primary_fields))
        rows.append(_potential_summary_row(g, keys))
    ticker_fields = ("ticker", "leverage", "timeframe", "direction")
    for g in _groups(records, ticker_fields):
        keys = {"group_level": "by_ticker"}
        keys.update(_group_keys(g, ticker_fields))
        rows.append(_potential_summary_row(g, keys))
    for g in primary_groups:
        keys = {"group_level": "primary", "ticker": None}
        keys.update(_group_keys(g, primary_fields))
        for horizon in potcurves.HORIZONS_BARS:
            rows.append(_potential_time_row(g, dict(keys), horizon))
    return rows


POTENTIAL_CURVE_FIELDS = (
    ["record_type", "group_level", "ticker", "leverage", "timeframe", "direction",
     "n_einstiege", "n_ko", "n_censored", "ko_share", "censored_share"]
    + [f"{metric}_{stat}_{subset}"
       for subset in ("all", "ko")
       for metric in POTENTIAL_METRICS
       for stat in ("mean", "median", "p10", "p25", "p75", "p90")]
    + [f"anteil_mfe_ge_{th:.1f}".replace(".", "_") + "pct" for th in potcurves.THRESHOLDS_PCT]
    + [f"anteil_mfe_ge_{m:.2f}".replace(".", "_") + "x_ko_dist" for m in potcurves.THRESHOLDS_KO_MULT]
    + ["horizon_bars", "horizon_trading_hours", "mfe_horizon_mean_all",
       "mfe_horizon_median_all", "cum_ko_share", "n_ko_by_horizon"]
)


def _mean_median(values):
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return None, None
    arr = np.asarray(vals, dtype=float)
    return float(np.mean(arr)), float(np.median(arr))


def _cum_ko_by_cap(group):
    n = len(group)
    out = {}
    for h in exitrules.MAX_HOLD_CANDIDATES:
        cnt = sum(1 for r in group if r["ko"] and r.get("bars_to_ko") is not None and r["bars_to_ko"] <= h)
        out[h] = (cnt / n) if n else None
    return out


def _curve_stats(group, horizon):
    """Capped-window stats at one max_hold candidate (E6 horizon fields)."""
    field = potcurves.horizon_field(horizon)
    ko_group = [r for r in group if r["ko"]]
    capped_all = [r.get(field) for r in group]
    capped_ko = [r.get(field) for r in ko_group]
    unused_all = [
        (float(r["mfe_underlying_pct"]) - float(r[field]))
        for r in group
        if r.get("mfe_underlying_pct") is not None and r.get(field) is not None
    ]
    lev = float(group[0]["leverage"]) if group else 0.0
    c_mean, c_med = _mean_median(capped_all)
    _, c_med_ko = _mean_median(capped_ko)
    u_mean, u_med = _mean_median(unused_all)
    return {
        "mfe_capped_underlying_mean_all": c_mean,
        "mfe_capped_underlying_median_all": c_med,
        "mfe_capped_underlying_median_ko": c_med_ko,
        "mfe_capped_leveraged_median_all": (lev * c_med if c_med is not None else None),
        "unused_potential_mean_all": u_mean,
        "unused_potential_median_all": u_med,
    }


def _exit_summary_row(group, keys):
    row = {field: None for field in EXIT_RULE_FIELDS}
    row["record_type"] = "summary"
    row.update(keys)
    row.update(_base_counts(group))
    ko_group = [r for r in group if r["ko"]]
    n = len(group); n_ko = len(ko_group)
    n_early = sum(1 for r in group if r.get("e7_exit_type") == "giveback_exit")
    n_early_ko = sum(1 for r in ko_group if r.get("e7_exit_type") == "giveback_exit")
    n_ko_rule = sum(1 for r in group if r.get("e7_exit_type") == "ko")
    row["n_early_exit"] = n_early
    row["anteil_early_exit_all"] = (n_early / n) if n else None
    row["n_early_exit_before_ko"] = n_early_ko
    row["anteil_early_exit_before_ko_ko"] = (n_early_ko / n_ko) if n_ko else None
    row["n_ko_after_rule"] = n_ko_rule
    row["anteil_ko_after_rule_all"] = (n_ko_rule / n) if n else None
    row["anteil_ko_after_rule_ko"] = (n_ko_rule / n_ko) if n_ko else None
    row["n_end_hold"] = sum(1 for r in group if r.get("e7_exit_type") == "end")

    def paired(r):
        if r.get("e7_ret_leveraged_pct_gross") is None or r.get("e7_passive_ret_leveraged_pct_gross") is None:
            return None
        return float(r["e7_ret_leveraged_pct_gross"]) - float(r["e7_passive_ret_leveraged_pct_gross"])

    for subset_name, subset in (("all", group), ("ko", ko_group)):
        for field, prefix in (
            ("e7_ret_underlying_pct", "e7_ret_underlying"),
            ("e7_ret_leveraged_pct_gross", "e7_ret_leveraged"),
            ("e7_passive_ret_leveraged_pct_gross", "e7_passive_ret_leveraged"),
        ):
            mean_v, med_v = _mean_median([r.get(field) for r in subset])
            row[f"{prefix}_mean_{subset_name}"] = mean_v
            row[f"{prefix}_median_{subset_name}"] = med_v
        d_mean, d_med = _mean_median([paired(r) for r in subset])
        row[f"paired_diff_leveraged_mean_{subset_name}"] = d_mean
        row[f"paired_diff_leveraged_median_{subset_name}"] = d_med
        beats = [r for r in subset if paired(r) is not None]
        row[f"anteil_rule_beats_passive_{subset_name}"] = (
            sum(1 for r in beats if paired(r) > 0) / len(subset)
            if subset else None)
    _, expost_med = _mean_median([r.get("mfe_leveraged_pct_gross") for r in group])
    row["expost_mfe_leveraged_median_all"] = expost_med

    cum = _cum_ko_by_cap(group)
    rec = exitrules.recommend_max_hold(cum)
    rec_stats = _curve_stats(group, rec)
    row["recommended_max_hold_bars"] = int(rec)
    tf_min = tm.TIMEFRAME_MINUTES[group[0]["timeframe"]] if group else 0
    row["recommended_max_hold_trading_hours"] = float(rec * tf_min / 60.0)
    row["rec_cum_ko_share"] = cum.get(rec)
    row["rec_anteil_ko_avoided_all"] = (
        (row["n_ko"] - round(cum[rec] * n)) / n
        if (cum.get(rec) is not None and n) else None)
    row["rec_mfe_capped_underlying_median_all"] = rec_stats["mfe_capped_underlying_median_all"]
    row["rec_unused_potential_median_all"] = rec_stats["unused_potential_median_all"]
    row["giveback_pct_param"] = exitrules.GIVEBACK_PCT
    row["giveback_atr_mult_param"] = exitrules.GIVEBACK_ATR_MULT
    row["max_hold_ko_share_target"] = exitrules.MAX_HOLD_KO_SHARE_TARGET
    return row


def _exit_curve_row(group, keys, horizon):
    row = {field: None for field in EXIT_RULE_FIELDS}
    row["record_type"] = "max_hold_curve"
    row.update(keys)
    row.update(_base_counts(group))
    n = len(group)
    n_ko_by = sum(1 for r in group if r["ko"] and r.get("bars_to_ko") is not None and r["bars_to_ko"] <= horizon)
    tf_min = tm.TIMEFRAME_MINUTES[group[0]["timeframe"]]
    row["max_hold_bars"] = int(horizon)
    row["max_hold_trading_hours"] = float(horizon * tf_min / 60.0)
    row["n_ko_by_cap"] = n_ko_by
    row["cum_ko_share"] = (n_ko_by / n) if n else None
    row["n_ko_avoided_by_cap"] = row["n_ko"] - n_ko_by
    row["anteil_ko_avoided_all"] = (row["n_ko_avoided_by_cap"] / n) if n else None
    row.update(_curve_stats(group, horizon))
    row["giveback_pct_param"] = exitrules.GIVEBACK_PCT
    row["giveback_atr_mult_param"] = exitrules.GIVEBACK_ATR_MULT
    row["max_hold_ko_share_target"] = exitrules.MAX_HOLD_KO_SHARE_TARGET
    return row


def summarize_exit_rules(records):
    """E7 rows: giveback-rule summaries (primary + by-ticker) with the
    recommended max_hold, plus primary max_hold-curve points per candidate."""
    rows = []
    primary_fields = ("leverage", "timeframe", "direction")
    primary_groups = _groups(records, primary_fields)
    for g in primary_groups:
        keys = {"group_level": "primary", "ticker": None}
        keys.update(_group_keys(g, primary_fields))
        rows.append(_exit_summary_row(g, keys))
    ticker_fields = ("ticker", "leverage", "timeframe", "direction")
    for g in _groups(records, ticker_fields):
        keys = {"group_level": "by_ticker"}
        keys.update(_group_keys(g, ticker_fields))
        rows.append(_exit_summary_row(g, keys))
    for g in primary_groups:
        keys = {"group_level": "primary", "ticker": None}
        keys.update(_group_keys(g, primary_fields))
        for horizon in exitrules.MAX_HOLD_CANDIDATES:
            rows.append(_exit_curve_row(g, dict(keys), horizon))
    return rows


EXIT_RULE_FIELDS = [
    "record_type", "group_level", "ticker", "leverage", "timeframe", "direction",
    "n_einstiege", "n_ko", "n_censored", "ko_share", "censored_share",
    "n_early_exit", "anteil_early_exit_all", "n_early_exit_before_ko",
    "anteil_early_exit_before_ko_ko", "n_ko_after_rule",
    "anteil_ko_after_rule_all", "anteil_ko_after_rule_ko", "n_end_hold",
    "e7_ret_underlying_mean_all", "e7_ret_underlying_median_all",
    "e7_ret_underlying_mean_ko", "e7_ret_underlying_median_ko",
    "e7_ret_leveraged_mean_all", "e7_ret_leveraged_median_all",
    "e7_ret_leveraged_mean_ko", "e7_ret_leveraged_median_ko",
    "e7_passive_ret_leveraged_mean_all", "e7_passive_ret_leveraged_median_all",
    "e7_passive_ret_leveraged_mean_ko", "e7_passive_ret_leveraged_median_ko",
    "paired_diff_leveraged_mean_all", "paired_diff_leveraged_median_all",
    "paired_diff_leveraged_mean_ko", "paired_diff_leveraged_median_ko",
    "anteil_rule_beats_passive_all", "anteil_rule_beats_passive_ko",
    "expost_mfe_leveraged_median_all",
    "recommended_max_hold_bars", "recommended_max_hold_trading_hours",
    "rec_cum_ko_share", "rec_anteil_ko_avoided_all",
    "rec_mfe_capped_underlying_median_all", "rec_unused_potential_median_all",
    "giveback_pct_param", "giveback_atr_mult_param", "max_hold_ko_share_target",
    "max_hold_bars", "max_hold_trading_hours", "n_ko_by_cap", "cum_ko_share",
    "n_ko_avoided_by_cap", "anteil_ko_avoided_all",
    "mfe_capped_underlying_mean_all", "mfe_capped_underlying_median_all",
    "mfe_capped_underlying_median_ko", "mfe_capped_leveraged_median_all",
    "unused_potential_mean_all", "unused_potential_median_all",
]


# Canonical field orders (built from a probe row so they cannot drift).
def _probe_fields():
    probe = _timing_row(
        [{"ko": True, "censored": False, "bars_to_ko": 1, "ko_trading_min": 60,
          "ko_trading_hours": 1.0, "trading_days_calendar": 1,
          "trading_days_session": 1.0, "elapsed_min": 60.0}],
        {"leverage": 20, "timeframe": "1Hour", "direction": "long"})
    return list(probe.keys())


PRIMARY_FIELDS = _probe_fields()
BY_TICKER_FIELDS = ["ticker"] + [f for f in PRIMARY_FIELDS if f != "ticker"] + ["session_hours_per_day"]


def _probe_reversal_fields():
    probe = _reversal_row(
        [{"ko": True, "censored": False, "turn_confirmed": True,
          "mfe_pct": 1.0, "mfe_atr": 1.0, "bars_to_mfe": 1,
          "trading_hours_to_mfe": 1.0, "trading_days_calendar_to_mfe": 1,
          "trading_days_session_to_mfe": 1.0, "bars_mfe_to_ko": 1,
          "trading_hours_mfe_to_ko": 1.0, "trading_days_calendar_mfe_to_ko": 0,
          "trading_days_session_mfe_to_ko": 1.0, "bars_mfe_to_turn": 1,
          "trading_hours_mfe_to_turn": 1.0}],
        {"leverage": 20, "timeframe": "1Hour", "direction": "long"})
    return list(probe.keys())


REVERSAL_PRIMARY_FIELDS = _probe_reversal_fields()
REVERSAL_BY_TICKER_FIELDS = ["ticker"] + [f for f in REVERSAL_PRIMARY_FIELDS if f != "ticker"]
